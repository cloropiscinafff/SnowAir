# Changelog

All notable changes to SnowAir. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and versions follow
[Semantic Versioning](https://semver.org/).

## [1.0] – 2026-12-02

First public release.

### Added
- Aqua window listing nearby Wi-Fi networks: signal bars, lock icons, security type,
  checkmark on the current network, automatic refresh every 20 seconds.
- Joins **WPA2/WPA3 mixed-mode (transition-mode)** networks that Mac OS X 10.6 can't join
  by itself, by presenting them to Apple's own join function as plain WPA2-Personal.
- Also joins WPA2, WPA, WEP and open networks.
- Clear explanations for networks that 10.6 can't join: WPA3-only, PMF required,
  enterprise (802.1X).
- Automatic reconnect after sleep or a dropout. It waits while the Mac is still getting an
  address, never runs at the same time as a join from the window, and takes WPA2/WPA3
  networks it looks after out of Snow Leopard's own list so its user-name box stops
  interfering. Joins retry once with a fresh scan when the network was missed or the card
  was busy.
- *Help › Show Log* opens SnowAir's log in Console.
- Automatic reconnect (a small launchd job, on by default,
  one checkbox to turn it off), with the state shown in the window.
- Network passwords remembered in the user's login keychain; **Forget** removes them, and
  Snow Leopard's own entry for the network.
- *Help › Save Troubleshooting Report…*: a password-free report on the Desktop.
- App icon in the style of Mac OS X's AirPort icon, with a snowflake; styled disk image
  with a drag-to-Applications window.
- Offers to remove the background service left by pre-release test builds.
- Build system that makes the icon, app and disk image on Linux or macOS, and a test suite
  covering the Wi-Fi logic, the window logic, Python 2.6 compatibility, the icon file and
  the disk image.
