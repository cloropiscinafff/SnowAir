# Building SnowAir

The release disk image builds on **Linux or macOS**. You don't need a Snow Leopard Mac,
Xcode or Apple's tools.

## Requirements

| Tool | Why | Install |
|---|---|---|
| Python 3.8+ | build scripts and tests | system |
| Pillow, ds_store, mac_alias, pytest, pycodestyle | see `requirements-dev.txt` | `pip install -r requirements-dev.txt` |
| `rsvg-convert` | renders the SVG artwork | `apt install librsvg2-bin` · `brew install librsvg` |
| `xorriso` | writes the HFS+ disk image | `apt install xorriso` · `brew install xorriso` |

## Make targets

| Command | Result |
|---|---|
| `make test` | runs the test suite |
| `make check` | tests + code style (`pycodestyle`) |
| `make app` | `dist/SnowAir.app` |
| `make dmg` (default) | `dist/SnowAir-<version>.dmg` and its `.sha256` |
| `make docs-images` | regenerates the pictures in `docs/images/` |
| `make clean` | removes `dist/` |

The version comes from `VERSION` in `src/snowair.py`. Keep `CFBundleShortVersionString` and
`CFBundleVersion` in `src/Info.plist` the same; a test checks this.

## What each step does

### App: `tools/build_app.py`

Copies `src/` into a standard bundle:

```
SnowAir.app/Contents/
  Info.plist  PkgInfo
  MacOS/SnowAir          ← src/launcher.sh
  MacOS/python           → /System/Library/Frameworks/Python.framework/Versions/2.6/Resources/Python.app/Contents/MacOS/Python
  Resources/app.py  snowair.py   (SnowAir.icns is copied from the system's AirPort icon on first launch)
```

### Disk image: `tools/build_dmg.py`

1. Prepares the volume: `SnowAir.app`, an `Applications` link and
   `.background/background.png` (from `art/dmg_background.py`).
2. Runs `xorriso -as mkisofs -hfsplus …`, which writes an **HFS+** volume (with an Apple
   partition map) that keeps Unix permissions and symbolic links.
3. Reads the image back with `tools/hfsplus.py` to learn the file IDs the volume gave
   `.background/background.png`, and builds the Finder **alias** to it.
4. Writes `.DS_Store` with `ds_store`: window size and position, no toolbar or sidebar,
   128-pixel icons, icon positions and the background alias. Then it builds the image again.
   File IDs are deterministic, and the build checks they didn't change.
5. Sets the *invisible* Finder flag on the support files directly in the HFS+ catalog.
6. **Verifies** the image: every file of the app is present with identical content and
   permissions, the launcher is executable, both links point to the right place, the
   `.DS_Store` positions are correct and the alias targets the right file.

`SOURCE_DATE_EPOCH` fixes the file dates, so builds are reproducible.

To look inside any image:

```sh
python3 tools/hfsplus.py dist/SnowAir-1.0.dmg
```

## Releasing

1. Update `VERSION` (in `src/snowair.py`), `src/Info.plist` and `CHANGELOG.md`. On the first
   release, also set `PROJECT_URL` in `src/app.py` to your repository's address; the app's
   *Help › SnowAir Website* opens it.
2. `make check dmg`
3. Push. The GitHub workflow runs the tests and builds the DMG as a downloadable artifact.
4. Test the DMG on a Snow Leopard Mac, then create a release for tag `v<version>` and attach
   `SnowAir-<version>.dmg` and its `.sha256`.

## Working on the app

The app runs on the Python 2.6 that comes with Mac OS X 10.6. `tests/test_compat.py`
rejects newer syntax and modules: f-strings, set literals, dict comprehensions,
`'{}'.format`, `argparse`, `subprocess.check_output` and so on. The window logic is tested
under Python 3 against simple stand-ins for AppKit in `tests/stubs/`.

To try changes on a Mac without rebuilding the DMG, edit the files inside
`SnowAir.app/Contents/Resources/` and start the app from Terminal so you see errors:

```sh
/Applications/SnowAir.app/Contents/MacOS/SnowAir
```
