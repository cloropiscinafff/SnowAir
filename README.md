<p align="center">
  <img src="docs/images/icon.png" width="128" alt="SnowAir icon: a blue snowflake on a white disc">
</p>

<h1 align="center">SnowAir</h1>

<p align="center">
  <b>Join modern Wi-Fi networks from Mac OS X 10.6 Snow Leopard.</b><br>
  A small, native-looking Aqua app for the WPA2/WPA3 routers that Snow Leopard can't join on its own.
</p>

<p align="center">
  <img alt="Platform: Mac OS X 10.6" src="https://img.shields.io/badge/Mac%20OS%20X-10.6%20Snow%20Leopard-4b8fd6">
  <img alt="Licence: GPL v3" src="https://img.shields.io/badge/licence-GPL%20v3-2f6ccc">
  <img alt="No dependencies" src="https://img.shields.io/badge/dependencies-none-5aa9e6">
</p>

<p align="center">
  <a href="../../releases/latest"><b>Download the latest release</b></a> ·
  <a href="docs/how-it-works.md">How it works</a> ·
  <a href="docs/troubleshooting.md">Troubleshooting</a> ·
  <a href="docs/building.md">Building</a>
</p>


<p align="center">
  <img src="docs/images/screenshot.png" width="560" alt="The SnowAir window on Mac OS X Snow Leopard: Wi-Fi networks with signal bars, lock icons and security type; Forget and Join buttons and a Reconnect automatically checkbox">
  <br><sub>Illustration of the SnowAir window.</sub>
</p>

---

## Why SnowAir?

Most new routers ship in **WPA2/WPA3 mixed mode** (also called *transition mode*).
They welcome old WPA2 devices, but they announce themselves in a way Snow Leopard
doesn't understand: it decides the network must be a company (802.1X) network and asks
for a **user name**, or a "WAN password", and never connects.

SnowAir reads the router's announcement, rewrites it the way a WPA2 router would have
written it, and hands it to Apple's own Wi-Fi software. The actual connection, encryption
included, is still made by Mac OS X itself, as plain WPA2-Personal with AES.

## Features

- **Joins WPA2/WPA3 mixed-mode networks** that Snow Leopard refuses, plus ordinary WPA2, WPA and open networks.
- **Feels like part of the system.** It's a real Aqua window with a live network list, signal bars, lock icons, a checkmark on your current network and a pulsing blue **Join** button.
- **Remembers passwords** in your own login keychain, so the next time it's a single click.
- **Says why it can't join** instead of failing silently: WPA3-only routers, routers that require PMF, company networks.
- **Reconnects by itself** after sleep (closing the lid) or whenever the Mac drops off Wi-Fi, within about 10–20 seconds. The window tells you when this is on, and one checkbox turns it off. No menu-bar extras, no login items.
- **No dependencies.** It uses the Python 2.6 and PyObjC that come with Mac OS X 10.6. Nothing to install besides the app.
- **Troubleshooting report** built in (*Help › Save Troubleshooting Report*), with no passwords in it.
- **Free software** under the GNU GPL v3.

## Install

1. Download **`SnowAir-1.0.dmg`** from the [latest release](../../releases/latest).
   If Safari on 10.6 can't open GitHub, download it on another computer and copy it over
   with a USB stick.
2. Open the disk image. Its window shows SnowAir, an arrow and your Applications folder:
   drag **SnowAir** onto **Applications**.
3. Open SnowAir from your Applications folder. The first time, Mac OS X asks whether you
   want to open an application downloaded from the Internet: click **Open**.

To uninstall, untick **Reconnect automatically**, then drag SnowAir to the Trash. To also remove remembered passwords, open
*Keychain Access* and delete the items named **SnowAir: …**.

## Using SnowAir

1. Open SnowAir. Networks around you appear within a few seconds, strongest first.
2. Select a network and click **Join** (or just double-click it).
3. Type the **network password**, then your **Mac password** when asked. Joining a network
   changes system network settings, so Mac OS X asks for an administrator.

That's all. With **Reconnect automatically** ticked (the default), the Mac rejoins the network
by itself after sleep or a dropout, even with SnowAir closed. The status line shows
*…reconnects automatically after sleep* when this is on.

| Button / menu | What it does |
|---|---|
| **Join** | Joins the selected network. |
| **Forget** | Deletes the remembered password, stops reconnecting to it, and removes the network's entry in Mac OS X's own list. |
| **Reconnect automatically** | Rejoins saved networks after sleep or a dropout. Untick it to turn this off completely. |
| **Refresh** (⌘R) | Scans again. The list also refreshes itself every 20 seconds. |
| **Network › Open Network Preferences…** | Opens System Preferences › Network. |
| **Help › Show Log** | Opens SnowAir's log in Console: every join, reconnect and error, with times. |
| **Help › Save Troubleshooting Report…** | Puts *SnowAir report.txt* on your Desktop. |

## What can it join?

| Router security | Shown as | SnowAir |
|---|---|---|
| WPA2/WPA3 mixed (transition) mode | *WPA2/WPA3 Personal* | ✅ joins as WPA2 (that's the point) |
| WPA2 Personal | *WPA2 Personal* | ✅ |
| WPA Personal, WEP, open | *WPA Personal*, *WEP*, *None* | ✅ |
| WPA3 **only** | *WPA3 only* | ❌ the 10.6 driver can't do WPA3. Set the router to *WPA2/WPA3*, or use a WPA2 guest network |
| WPA2 with PMF **required** (802.11w) | *WPA2 + required PMF* | ❌ the 10.6 driver can't do PMF. Set PMF to *optional* |
| WPA2 Enterprise (802.1X) | *WPA2 Enterprise* | ➖ use the AirPort menu; Snow Leopard handles these itself |
| Hidden networks | not listed | ➖ use *Join Other Network…* in the AirPort menu |

## Requirements

- Mac OS X **10.6** Snow Leopard (10.6.8 recommended) on an Intel Mac
- An administrator account (needed to join networks)
- Any built-in AirPort card. Joining as WPA2 needs nothing newer.

## Privacy and security

- **Passwords** are stored only in *your* login keychain (service `SnowAir`), the same
  place Mac OS X keeps its own.
- **Administrator rights** are asked for through Mac OS X's standard password dialog when you
  join, forget, or turn automatic reconnect on or off.
- **Automatic reconnect** is a small system job (`/Library/LaunchDaemons/com.snowair.reconnect.plist`)
  that checks the connection every 10 seconds and exits straight away when you're online.
  To reconnect without you, it keeps the passwords of the networks you joined in
  `/Library/Application Support/SnowAir/networks.plist`, readable only by the system (root).
  Unticking the checkbox removes the job.
- While joining, the network password is passed to the root helper in a private temporary
  file (mode 600) that is deleted right away. It never appears on a command line.
- SnowAir talks to nothing on the Internet. The only network activity is scanning and joining.
- The troubleshooting report contains network names and technical details, but never passwords.

See [SECURITY.md](SECURITY.md) for details and for reporting problems.

## How it works, briefly

A mixed-mode router lists two key-management suites in its RSN information element,
**PSK** (WPA2) and **SAE** (WPA3), and sets *management frame protection capable*.
Snow Leopard's AirPort software doesn't recognise SAE and misreads the network.
SnowAir scans through Apple's private `Apple80211` framework, rewrites the scan record's
RSN element to *PSK only, CCMP, no PMF*, and passes the edited record to Apple's own
`Apple80211Associate`. The router accepts the WPA2 client, as the WPA3 transition-mode
specification requires.

The full story, with byte-level examples, is in **[docs/how-it-works.md](docs/how-it-works.md)**.

## Building from source

Everything builds on **Linux or macOS**; you don't need Snow Leopard to make a release.

```sh
sudo apt install librsvg2-bin xorriso        # or: brew install librsvg xorriso
pip install -r requirements-dev.txt
make test        # Wi-Fi logic, window logic, Python 2.6 compatibility, icon, DMG
make dmg         # dist/SnowAir-1.0.dmg (+ .sha256)
```

The disk image is built with `xorriso` as a read-only HFS+ volume, laid out with a
`.DS_Store` written by `ds_store`, then read back and checked file by file by
`tools/hfsplus.py`. Details are in [docs/building.md](docs/building.md).

## Project layout

```
src/            the app: app.py (window), snowair.py (Wi-Fi engine), launcher.sh, Info.plist
art/            dmg_background.py (disk-image window artwork)
tools/          make_icns.py, build_app.py, build_dmg.py, hfsplus.py, preview_app.py
tests/          pytest suite (+ stand-ins for PyObjC in tests/stubs)
docs/           how-it-works.md, troubleshooting.md, building.md, images/
```

## Contributing

Bug reports, especially from Macs and routers other than ours, are very welcome. Please
attach the troubleshooting report. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Licence

SnowAir is free software, released under the [GNU General Public License v3](LICENSE).

*SnowAir is not affiliated with or endorsed by Apple Inc. Mac, Mac OS X, AirPort and Snow
Leopard are trademarks of Apple Inc. SnowAir uses Apple80211, a private framework of Mac
OS X; it works on 10.6 and is not guaranteed to work on other versions.*
