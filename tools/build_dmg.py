"""Build the SnowAir disk image (dist/SnowAir-<version>.dmg).

The image is a read-only HFS+ volume (made with xorriso, so it can be built
on Linux as well as on a Mac) containing:

    SnowAir.app
    Applications -> /Applications
    .background/background.png   window artwork (art/dmg_background.py)
    .VolumeIcon.icns             the volume's icon
    .DS_Store                    window size, icon positions, background

The Finder finds the background through an alias, which records the file IDs
the volume gives the picture, so the image is built twice: once to learn the
IDs and once with the finished .DS_Store.  Finally the image is read back
with tools/hfsplus.py and checked.

    python3 tools/build_dmg.py dist/SnowAir.app dist/SnowAir.icns dist/SnowAir-1.0.dmg
"""
import datetime
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'art'))
import hfsplus  # noqa: E402
import dmg_background  # noqa: E402

from ds_store import DSStore  # noqa: E402
from mac_alias import Alias, VolumeInfo, TargetInfo, ALIAS_KIND_FILE, ALIAS_FIXED_DISK  # noqa: E402
from mac_alias.utils import mac_epoch  # noqa: E402

VOLUME = 'SnowAir'
WINDOW = (200, 120, 640, 400)            # x, y, content width, content height
TITLEBAR = 22
ICON_SIZE = 128
POSITIONS = {'SnowAir.app': dmg_background.APP, 'Applications': dmg_background.APPS}
INVISIBLE, CUSTOM_ICON = 0x4000, 0x0400
EPOCH = os.environ.get('SOURCE_DATE_EPOCH', '1796169600')   # 2026-12-02: reproducible dates


def xorriso(stage, out):
    env = dict(os.environ, SOURCE_DATE_EPOCH=EPOCH)
    if os.path.exists(out):
        os.remove(out)
    subprocess.check_call(
        ['xorriso', '-as', 'mkisofs', '-quiet', '-hfsplus', '-apm-block-size', '2048',
         '-V', VOLUME, '-R', '-o', out, stage], env=env)


def background_alias(vol):
    folder = vol.lookup('/.background')
    pic = vol.lookup('/.background/background.png')
    a = Alias()
    a.volume = VolumeInfo(VOLUME.encode('utf-8'),
                          mac_epoch + datetime.timedelta(seconds=vol.create_date),
                          b'H+', ALIAS_FIXED_DISK, 0, b'\0\0')
    a.volume.posix_path = ('/Volumes/' + VOLUME).encode('utf-8')
    a.target = TargetInfo(ALIAS_KIND_FILE, b'background.png', folder['cnid'], pic['cnid'],
                          mac_epoch + datetime.timedelta(seconds=pic['create']),
                          b'\0\0\0\0', b'\0\0\0\0')
    a.target.folder_name = b'.background'
    a.target.cnid_path = [folder['cnid']]
    a.target.carbon_path = (VOLUME + ':.background:\0background.png').encode('utf-8')
    a.target.posix_path = b'/.background/background.png'
    return a.to_bytes()


def write_ds_store(path, alias_bytes):
    x, y, w, h = WINDOW
    if os.path.exists(path):
        os.remove(path)
    with DSStore.open(path, 'w+') as d:
        d['.']['vSrn'] = ('long', 1)
        d['.']['bwsp'] = {
            'WindowBounds': '{{%d, %d}, {%d, %d}}' % (x, y, w, h + TITLEBAR),
            'ShowToolbar': False, 'ShowSidebar': False, 'ShowStatusBar': False,
            'ShowPathbar': False, 'ShowTabView': False, 'ContainerShowSidebar': False,
            'SidebarWidth': 0, 'PreviewPaneVisibility': False}
        d['.']['icvp'] = {
            'viewOptionsVersion': 1, 'arrangeBy': 'none', 'iconSize': float(ICON_SIZE),
            'textSize': 13.0, 'labelOnBottom': True, 'showItemInfo': False,
            'showIconPreview': False, 'gridSpacing': 100.0, 'gridOffsetX': 0.0,
            'gridOffsetY': 0.0, 'scrollPositionX': 0.0, 'scrollPositionY': 0.0,
            'backgroundType': 2, 'backgroundColorRed': 1.0, 'backgroundColorGreen': 1.0,
            'backgroundColorBlue': 1.0, 'backgroundImageAlias': alias_bytes}
        for name, pos in POSITIONS.items():
            d[name]['Iloc'] = pos


def stage_volume(app, icns, stage):
    shutil.copytree(app, os.path.join(stage, 'SnowAir.app'), symlinks=True)
    os.symlink('/Applications', os.path.join(stage, 'Applications'))
    bg = os.path.join(stage, '.background')
    os.makedirs(bg)
    svg = os.path.join(stage, 'bg.svg')
    with open(svg, 'w') as f:
        f.write(dmg_background.svg())
    subprocess.check_call(['rsvg-convert', svg, '-o', os.path.join(bg, 'background.png')])
    os.remove(svg)
    shutil.copyfile(icns, os.path.join(stage, '.VolumeIcon.icns'))
    open(os.path.join(stage, '.DS_Store'), 'wb').close()      # placeholder, pass 1


def pin_dates(stage):
    """Give every file the release date, so rebuilding gives an identical image."""
    t = int(EPOCH)
    for dirpath, dirnames, filenames in os.walk(stage):
        for name in dirnames + filenames:
            os.utime(os.path.join(dirpath, name), (t, t), follow_symlinks=False)
    os.utime(stage, (t, t))


def verify(dmg, app):
    vol = hfsplus.Volume(dmg)
    root = vol.entries[2]
    assert root['name'] == VOLUME, root['name']
    assert root['finder_flags'] & CUSTOM_ICON, 'volume icon flag missing'
    apps = vol.lookup('/Applications')
    assert vol.is_symlink(apps) and vol.contents(apps) == b'/Applications'
    n = 0
    for dirpath, dirnames, filenames in os.walk(app):
        for name in filenames:
            local = os.path.join(dirpath, name)
            rel = '/SnowAir.app/' + os.path.relpath(local, app)
            e = vol.lookup(rel)
            assert e is not None, 'missing ' + rel
            if os.path.islink(local):
                assert vol.is_symlink(e) and vol.contents(e) == os.readlink(local).encode()
            else:
                with open(local, 'rb') as f:
                    assert vol.contents(e) == f.read(), 'content differs: ' + rel
                assert e['mode'] & 0o777 == os.stat(local).st_mode & 0o777, 'mode: ' + rel
            n += 1
    launcher = vol.lookup('/SnowAir.app/Contents/MacOS/SnowAir')
    assert launcher['mode'] & 0o111, 'launcher not executable'
    with tempfile.NamedTemporaryFile(delete=False) as f:
        f.write(vol.contents(vol.lookup('/.DS_Store')))
    with DSStore.open(f.name, 'r') as d:
        alias = Alias.from_bytes(d['.']['icvp']['backgroundImageAlias'])
        locs = dict((k, d[k]['Iloc']) for k in POSITIONS)
    os.remove(f.name)
    pic = vol.lookup('/.background/background.png')
    assert alias.target.cnid == pic['cnid'] and alias.target.folder_cnid == pic['parent']
    assert locs == POSITIONS, locs
    return vol, n


def build(app, icns, out):
    stage_root = tempfile.mkdtemp()
    stage = os.path.join(stage_root, VOLUME)
    os.makedirs(stage)
    try:
        stage_volume(app, icns, stage)
        pin_dates(stage)
        xorriso(stage, out)                                   # pass 1: learn IDs
        alias = background_alias(hfsplus.Volume(out))
        write_ds_store(os.path.join(stage, '.DS_Store'), alias)
        pin_dates(stage)
        xorriso(stage, out)                                   # pass 2: final
        if background_alias(hfsplus.Volume(out)) != alias:
            raise RuntimeError('file IDs changed between passes')
        hfsplus.set_finder_flags(out, {'/': CUSTOM_ICON, '/.background': INVISIBLE,
                                       '/.DS_Store': INVISIBLE,
                                       '/.VolumeIcon.icns': INVISIBLE})
    finally:
        shutil.rmtree(stage_root)
    vol, n = verify(out, app)
    print('%s: %d bytes, %d app files verified' % (out, os.path.getsize(out), n))


if __name__ == '__main__':
    build(*sys.argv[1:4])
