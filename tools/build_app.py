"""Assemble SnowAir.app from src/ (plus the icon) into the given directory.

    python3 tools/build_app.py dist/        ->  dist/SnowAir.app
"""
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, 'src')
# Snow Leopard's own Python. The app starts it through a link inside the
# bundle so the menu bar and Dock say "SnowAir" (src/launcher.sh falls back
# to /usr/bin/python if the link is missing).
SYSTEM_PYTHON = ('/System/Library/Frameworks/Python.framework/Versions/2.6/'
                 'Resources/Python.app/Contents/MacOS/Python')


def build(out_dir, icns):
    app = os.path.join(out_dir, 'SnowAir.app')
    if os.path.exists(app):
        shutil.rmtree(app)
    contents = os.path.join(app, 'Contents')
    macos = os.path.join(contents, 'MacOS')
    res = os.path.join(contents, 'Resources')
    for d in (macos, res):
        os.makedirs(d)
    shutil.copyfile(os.path.join(SRC, 'Info.plist'), os.path.join(contents, 'Info.plist'))
    with open(os.path.join(contents, 'PkgInfo'), 'w') as f:
        f.write('APPL????')
    shutil.copyfile(os.path.join(SRC, 'launcher.sh'), os.path.join(macos, 'SnowAir'))
    os.chmod(os.path.join(macos, 'SnowAir'), 0o755)
    os.symlink(SYSTEM_PYTHON, os.path.join(macos, 'python'))
    for name in ('app.py', 'snowair.py'):
        shutil.copyfile(os.path.join(SRC, name), os.path.join(res, name))
        os.chmod(os.path.join(res, name), 0o644)
    shutil.copyfile(icns, os.path.join(res, 'SnowAir.icns'))
    for dirpath, dirnames, filenames in os.walk(app):
        os.chmod(dirpath, 0o755)
    return app


if __name__ == '__main__':
    build(sys.argv[1], sys.argv[2])
