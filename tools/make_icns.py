"""Render the SnowAir icon and pack it into a Mac OS X 10.6-compatible .icns.

The icon is drawn by art/icon.py as SVG and rendered with rsvg-convert.
16 and 32 px use the simplified drawing; 48 px and up use the detailed one.
Snow Leopard reads the classic RLE formats (is32/il32/ih32/it32 + masks) for
the small sizes and PNG for 256/512 (ic08/ic09).

    python3 tools/make_icns.py OUT.icns [PNG_DIR]
"""
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'art'))
import icon  # noqa: E402  (art/icon.py)

from PIL import Image  # noqa: E402

LEGACY = ((16, b'is32', b's8mk'), (32, b'il32', b'l8mk'),
          (48, b'ih32', b'h8mk'), (128, b'it32', b't8mk'))
PNG = ((256, b'ic08'), (512, b'ic09'))


def rle(channel):
    """Apple's per-channel RLE: 0x00-0x7F = n+1 literal bytes follow,
    0x80-0xFF = the next byte repeated n-125 times."""
    out = bytearray()
    i, n = 0, len(channel)
    while i < n:
        j = i
        while j < n and j - i < 130 and channel[j] == channel[i]:
            j += 1
        if j - i >= 3:
            out += bytes([0x80 + (j - i) - 3, channel[i]])
            i = j
            continue
        lit = bytearray()
        while i < n and len(lit) < 128:
            if i + 2 < n and channel[i] == channel[i + 1] == channel[i + 2]:
                break
            lit.append(channel[i])
            i += 1
        out.append(len(lit) - 1)
        out += lit
    return bytes(out)


def chunk(kind, data):
    return kind + struct.pack('>I', len(data) + 8) + data


def render(svg_text, size, path):
    with tempfile.NamedTemporaryFile('w', suffix='.svg', delete=False) as f:
        f.write(svg_text)
    subprocess.check_call(['rsvg-convert', '-w', str(size), '-h', str(size), f.name, '-o', path])
    os.remove(f.name)


def build(out_path, png_dir=None):
    png_dir = png_dir or tempfile.mkdtemp()
    if not os.path.isdir(png_dir):
        os.makedirs(png_dir)
    detailed, simple = icon.svg(True), icon.svg(False)
    pngs = {}
    for size in (16, 32, 48, 128, 256, 512):
        p = os.path.join(png_dir, 'icon_%d.png' % size)
        render(simple if size <= 32 else detailed, size, p)
        pngs[size] = p
    parts = []
    for size, color_type, mask_type in LEGACY:
        img = Image.open(pngs[size]).convert('RGBA')
        r, g, b, a = img.split()
        data = b''.join(rle(c.tobytes()) for c in (r, g, b))
        if color_type == b'it32':
            data = b'\0\0\0\0' + data
        parts += [chunk(color_type, data), chunk(mask_type, a.tobytes())]
    for size, kind in PNG:
        with open(pngs[size], 'rb') as f:
            parts.append(chunk(kind, f.read()))
    body = b''.join(parts)
    with open(out_path, 'wb') as f:
        f.write(b'icns' + struct.pack('>I', len(body) + 8) + body)
    return pngs


if __name__ == '__main__':
    build(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
