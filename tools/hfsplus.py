"""Minimal read-only HFS+ reader, used to check the finished disk image.

Finds the HFS+ volume inside an image (plain or hybrid ISO), walks the
catalog B-tree and returns every file and folder with its catalog node ID,
permissions, type/creator, size and dates.  Enough to verify a DMG built on
a machine that can't mount HFS+, and to look up the IDs that Finder
aliases need.

    python3 tools/hfsplus.py image.dmg          # list the volume
"""
import struct
import sys

FOLDER, FILE = 1, 2


class Volume(object):
    def __init__(self, path):
        self.f = open(path, 'rb')
        self.data = self.f.read()
        self.base = self._find_header()
        h = self.data[self.base + 1024:self.base + 1024 + 512]
        (self.create_date, self.modify_date) = struct.unpack('>II', h[16:24])
        self.file_count, self.folder_count, self.block_size = struct.unpack('>III', h[32:44])
        self.catalog_fork = self._fork(h[272:352])
        self.entries = self._read_catalog()

    def _find_header(self):
        pos = 0
        while True:
            pos = self.data.find(b'H+\x00\x04', pos)
            if pos < 0:
                raise ValueError('no HFS+ volume found')
            if pos >= 1024 and (pos - 1024) % 512 == 0:
                bs = struct.unpack('>I', self.data[pos + 40:pos + 44])[0]
                if bs >= 512 and bs & (bs - 1) == 0:
                    return pos - 1024
            pos += 2

    @staticmethod
    def _fork(raw):
        size = struct.unpack('>Q', raw[:8])[0]
        ext = [struct.unpack('>II', raw[16 + 8 * i:24 + 8 * i]) for i in range(8)]
        return size, [e for e in ext if e[1]]

    def read_fork(self, fork):
        size, extents = fork
        out = b''.join(self.data[self.base + s * self.block_size:
                                 self.base + (s + n) * self.block_size]
                       for s, n in extents)
        return out[:size]

    def _read_catalog(self):
        cat = self.read_fork(self.catalog_fork)
        node_size = struct.unpack('>H', cat[32:34])[0]
        first_leaf = struct.unpack('>I', cat[24:28])[0]
        entries = {}
        node = first_leaf
        while node:
            nd = cat[node * node_size:(node + 1) * node_size]
            flink, _, kind, _, nrec = struct.unpack('>IIbBH', nd[:12])
            offs = [struct.unpack('>H', nd[node_size - 2 * (i + 1):node_size - 2 * i])[0]
                    for i in range(nrec)]
            for off in offs:
                klen = struct.unpack('>H', nd[off:off + 2])[0]
                parent = struct.unpack('>I', nd[off + 2:off + 6])[0]
                nlen = struct.unpack('>H', nd[off + 6:off + 8])[0]
                name = nd[off + 8:off + 8 + 2 * nlen].decode('utf-16-be')
                r = off + 2 + klen
                r += r % 2
                rtype = struct.unpack('>h', nd[r:r + 2])[0]
                if rtype in (FOLDER, FILE):
                    cnid = struct.unpack('>I', nd[r + 8:r + 12])[0]
                    create = struct.unpack('>I', nd[r + 12:r + 16])[0]
                    owner, group, aflags, oflags, mode = struct.unpack('>IIBBH', nd[r + 32:r + 44])
                    finfo = nd[r + 48:r + 64]
                    e = {'type': 'dir' if rtype == FOLDER else 'file', 'cnid': cnid,
                         'flags_offset': (self.catalog_offset(node * node_size + r + 56)),
                         'parent': parent, 'name': name, 'mode': mode, 'owner': owner,
                         'group': group, 'create': create,
                         'finder_flags': struct.unpack('>H', finfo[8:10])[0]}
                    if rtype == FILE:
                        e['ftype'], e['creator'] = finfo[:4], finfo[4:8]
                        e['data'] = self._fork(nd[r + 88:r + 168])
                        e['size'] = e['data'][0]
                    entries[cnid] = e
            node = flink
        return entries

    def catalog_offset(self, pos):
        """Byte offset in the image of byte `pos` of the catalog file."""
        size, extents = self.catalog_fork
        for start, count in extents:
            span = count * self.block_size
            if pos < span:
                return self.base + start * self.block_size + pos
            pos -= span
        raise ValueError('offset outside the catalog')

    def path(self, cnid):
        parts = []
        while cnid in self.entries and cnid != 2:
            parts.insert(0, self.entries[cnid]['name'])
            cnid = self.entries[cnid]['parent']
        return '/' + '/'.join(parts)

    def walk(self):
        return sorted(((self.path(c), e) for c, e in self.entries.items()), key=lambda x: x[0])

    def lookup(self, path):
        for p, e in self.walk():
            if p == path:
                return e
        return None

    def contents(self, e):
        return self.read_fork(e['data'])

    def is_symlink(self, e):
        return e['type'] == 'file' and e['ftype'] == b'slnk' and e['creator'] == b'rhap'


def set_finder_flags(image_path, flags):
    """Patch Finder flags in place: flags = {path: bits to set}.
    e.g. {'/': 0x0400} gives the volume its custom icon (.VolumeIcon.icns)."""
    v = Volume(image_path)
    with open(image_path, 'r+b') as f:
        for path, bits in flags.items():
            e = v.lookup(path)
            if e is None:
                raise KeyError(path)
            f.seek(e['flags_offset'])
            cur = struct.unpack('>H', f.read(2))[0]
            f.seek(e['flags_offset'])
            f.write(struct.pack('>H', cur | bits))


def main(path):
    v = Volume(path)
    root = v.entries.get(2, {})
    print('volume "%s"  block %d  files %d  folders %d' % (
        root.get('name'), v.block_size, v.file_count, v.folder_count))
    for p, e in v.walk():
        extra = ''
        if v.is_symlink(e):
            extra = ' -> ' + v.contents(e).decode('utf-8')
        elif e['type'] == 'file':
            extra = '  %d bytes' % e['size']
        print('%-7s %06o cnid %-4d flags %04x %s%s'
              % (e['type'], e['mode'], e['cnid'], e['finder_flags'], p, extra))


if __name__ == '__main__':
    main(sys.argv[1])
