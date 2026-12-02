# Security and privacy

## What SnowAir does with your data

| Data | Where it goes |
|---|---|
| Wi-Fi passwords | Your login keychain, service `SnowAir`. With automatic reconnect on, also `/Library/Application Support/SnowAir/networks.plist`, readable only by root, so the Mac can rejoin without you. |
| Wi-Fi password while joining | A temporary file readable only by you (mode 600), read once by the root helper and deleted at once. Never on a command line, never logged. |
| Your Mac password | Only typed into Mac OS X's own authentication dialog; SnowAir never sees it. |
| Network names, signal, error codes | `/var/log/snowair.log` (kept under 256 KB) and, if you make one, the troubleshooting report. |

SnowAir makes no Internet connections of its own and has no updater, analytics or
telemetry.

## Privileges

Joining a network needs administrator rights. SnowAir asks for them on each join
through the standard *do shell script … with administrator privileges* mechanism, which
Mac OS X caches for a few minutes. Only if automatic reconnect is on, it installs one launchd job
(`com.snowair.reconnect`), which runs a root-owned copy of `snowair.py`; unticking the
checkbox removes it. Network names are passed to the root helper hex-encoded, so a crafted network
name can't inject shell commands.

## Connection security

SnowAir joins WPA2/WPA3 networks **as WPA2-Personal with AES (CCMP)**, the same way every
pre-2019 phone and laptop joins them. It doesn't weaken the router's settings, and the
router decides what it accepts. WPA2 is weaker than WPA3 against offline password guessing,
so use a long Wi-Fi password.

## Reporting a vulnerability

Please don't open a public issue for security problems. Use GitHub's
**[private vulnerability reporting](../../security/advisories/new)** for this repository.
