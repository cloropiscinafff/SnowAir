"""Icon and disk image: built for real and read back (needs rsvg-convert, xorriso)."""
import os
import shutil
import sys

import pytest

from conftest import ROOT

sys.path.insert(0, os.path.join(ROOT, 'tools'))
needs = pytest.mark.skipif(not (shutil.which('rsvg-convert') and shutil.which('xorriso')),
                           reason='rsvg-convert and xorriso are needed')


@needs
def test_icns_round_trip(tmp_path):
    import make_icns
    from PIL import IcnsImagePlugin, Image
    out = tmp_path / 'SnowAir.icns'
    pngs = make_icns.build(str(out), str(tmp_path / 'png'))
    with open(out, 'rb') as f:
        icns = IcnsImagePlugin.IcnsFile(f)
        for size in (16, 32, 48, 128, 256, 512):
            got = icns.getimage((size, size, 1)).convert('RGBA')
            ref = Image.open(pngs[size]).convert('RGBA')
            visible = [(p, q) for p, q in zip(ref.get_flattened_data(), got.get_flattened_data()) if p[3]]
            assert all(p == q for p, q in visible), size


@needs
def test_dmg(tmp_path):
    import build_app
    import build_dmg
    import make_icns
    icns = str(tmp_path / 'SnowAir.icns')
    make_icns.build(icns)
    app = build_app.build(str(tmp_path), icns)
    dmg = str(tmp_path / 'SnowAir.dmg')
    build_dmg.build(app, icns, dmg)            # builds, then verifies itself
    vol, n = build_dmg.verify(dmg, app)
    assert n >= 6
