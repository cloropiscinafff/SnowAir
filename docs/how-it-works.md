# How SnowAir works

## The problem

A Wi-Fi router describes its security in the **RSN information element** (element 48)
of its beacons. A router in **WPA2/WPA3 transition mode** typically sends:

```
30 18              RSN element, 24 bytes
01 00              version 1
00 0f ac 04        group cipher: CCMP (AES)
01 00 00 0f ac 04  1 pairwise cipher: CCMP
02 00              2 key-management suites:
   00 0f ac 02       PSK   (WPA2-Personal)
   00 0f ac 08       SAE   (WPA3-Personal)
80 00              capabilities: MFPC = management frame protection capable
```

often followed by a group-management cipher and an **RSNX** element (244) with WPA3
extras.

The transition-mode rules say a WPA2 client may simply pick PSK and ignore the rest,
and the router must accept it. Mac OS X 10.6, written years before WPA3, doesn't pick
anything: its AirPort software sees an unknown suite and decides the network is an
**enterprise (802.1X)** network. You get a user-name and password box, sometimes labelled
"WAN password", and the join never succeeds.

## The fix

SnowAir doesn't replace any part of Mac OS X. It works the way Apple's own `airport`
tool does, through the private **Apple80211** framework
(`/System/Library/PrivateFrameworks/Apple80211.framework`):

1. **Scan.** `Apple80211Scan` returns one dictionary per access point: SSID, BSSID,
   signal, channel, the raw information elements (`IE`) and a parsed copy of the RSN
   element (`RSN_IE`).
2. **Classify.** `snowair.py` parses the RSN element itself and sorts each network into
   one of: `wpa2`, `mixed`, `wpa3`, `pmf` (PSK but PMF *required*), `enterprise`, `wpa`,
   `wep`, `open`, `unsupported`.
3. **Rewrite.** For `wpa2` and `mixed` networks it makes a copy of the scan record in
   which the RSN element reads exactly like a classic WPA2-Personal router:

   ```
   30 14 01 00 00 0f ac 04 01 00 00 0f ac 04 01 00 00 0f ac 02 00 00
         version   group     1 × CCMP          1 × PSK         no PMF
   ```

   The parsed `RSN_IE` dictionary is edited to match. The suite list becomes `[2]`, the
   MFP flags are cleared, and PMKID and management-cipher fields are removed. The RSNX
   element is dropped.
4. **Join.** The edited record and the password go to Apple's own
   `Apple80211Associate`. From here on it is an ordinary Mac OS X WPA2 join: the driver
   derives the key from the password, does the 4-way handshake with the router,
   encrypts with AES, and the system gets an address by DHCP as usual.
5. **Fallbacks.** If the edited record is refused, SnowAir tries the unchanged record. It
   also tries up to three access points with the same name (mesh systems, repeaters),
   strongest first.

Nothing here weakens the connection compared with any WPA2 device: the router runs the
same WPA2-PSK/AES handshake it offers every older phone or laptop.

### What can't be fixed

- **WPA3-only** networks need SAE, a different handshake that the 10.6 Broadcom/Atheros
  drivers don't implement.
- **PMF required** (802.11w): the 10.6 drivers can't protect management frames, and the
  router won't talk to a client that doesn't.

SnowAir recognises both and explains them instead of trying.

## The app

- `src/app.py` is the window, written with **PyObjC**, the Python-to-Cocoa bridge that ships
  with Mac OS X 10.6. It uses standard AppKit controls only: `NSTableView`, `NSAlert`,
  `NSSecureTextField`, `NSProgressIndicator`. That's why it looks native, follows the
  system's appearance, and supports keyboard navigation and copy and paste in the password
  field.
- Scans run on a background thread and refresh every 20 seconds while the window is
  visible. Joins run on a background thread too, so the window never freezes.
- **Passwords** are kept in the user's login keychain (service `SnowAir`, account = SSID
  in hex) with the system `security` tool.

## Privileges

Joining a network needs root. SnowAir doesn't install a privileged helper. For each join
it runs

```
/usr/bin/python …/snowair.py connect --ssid-hex <hex> --pwfile <file>
```

through AppleScript's `do shell script … with administrator privileges`, which shows Mac
OS X's standard authentication dialog. Mac OS X remembers the authorisation for about five
minutes. The password file is created with `mkstemp` (mode 600) in the user's private
temporary folder, and the helper deletes it as soon as it has read it. The SSID travels
hex-encoded, so no network name can break out of the command line.

The helper logs to `/var/log/snowair.log` (network names, error codes, never passwords).

## Why it says "SnowAir" in the menu bar

A Python script normally appears as "Python" in the menu bar. `Contents/MacOS/SnowAir` is a
tiny shell script that starts Snow Leopard's own Python **through a link inside the app**
(`Contents/MacOS/python` → the system's `Python.app` binary). Mac OS X then attributes
the process to SnowAir.app: its name, icon and Dock tile. If the link is missing, the
launcher falls back to `/usr/bin/python`.

## Leftovers from pre-release builds

Early test builds ran as a background service (`/Library/LaunchDaemons/com.snowair.daemon.plist`).
If SnowAir finds one, it offers once to remove it.
