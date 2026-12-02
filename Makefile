# SnowAir build. Needs: python3 (+ Pillow, ds_store, mac_alias), rsvg-convert, xorriso.
# Works on Linux and on macOS; nothing here needs Snow Leopard itself.

VERSION := $(shell sed -n "s/^VERSION = '\(.*\)'/\1/p" src/snowair.py)
DIST    := dist
APP     := $(DIST)/SnowAir.app
ICNS    := $(DIST)/SnowAir.icns
DMG     := $(DIST)/SnowAir-$(VERSION).dmg
PYTHON  ?= python3

.PHONY: all app dmg icon docs-images test check clean deps

all: dmg

$(DIST):
	mkdir -p $(DIST)

$(ICNS): art/icon.py tools/make_icns.py | $(DIST)
	$(PYTHON) tools/make_icns.py $(ICNS) $(DIST)/icon-png

icon: $(ICNS)

$(APP): $(ICNS) $(wildcard src/*)
	$(PYTHON) tools/build_app.py $(DIST) $(ICNS)

app: $(APP)

$(DMG): $(APP) art/dmg_background.py tools/build_dmg.py tools/hfsplus.py
	$(PYTHON) tools/build_dmg.py $(APP) $(ICNS) $(DMG)
	cd $(DIST) && shasum -a 256 SnowAir-$(VERSION).dmg > SnowAir-$(VERSION).dmg.sha256 2>/dev/null \
	  || sha256sum SnowAir-$(VERSION).dmg > SnowAir-$(VERSION).dmg.sha256

dmg: $(DMG)

# pictures used by README.md
docs-images: $(ICNS)
	cp $(DIST)/icon-png/icon_512.png docs/images/icon.png
	$(PYTHON) tools/preview_app.py $(DIST)/icon-png/icon_128.png docs/images/screenshot.png

test:
	$(PYTHON) -m pytest -q tests

check: test
	$(PYTHON) -m pycodestyle src tools tests
	$(PYTHON) -m pycodestyle --max-line-length=170 art

deps:
	$(PYTHON) -m pip install -r requirements-dev.txt

clean:
	rm -rf $(DIST)
