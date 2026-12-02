# Contributing to SnowAir

Thanks for helping keep old Macs online.

## Reporting a problem

Open an [issue](../../issues/new/choose) and attach **SnowAir report.txt**
(*Help › Save Troubleshooting Report…* in the app). It holds no passwords, and it says what
your Mac and your router actually do, which is usually the whole answer. Please include:

- your Mac model and Mac OS X version (also in the report)
- your router or ISP box, and its Wi-Fi security setting
- what you expected and what happened

**Reports of what works are just as useful.** Tell us your Mac and router, and we'll add
them to a compatibility list.

## Changing the code

```sh
pip install -r requirements-dev.txt
make check        # tests + style
make dmg          # build the disk image
```

Ground rules:

- **The app must run on the stock Python 2.6 of Mac OS X 10.6.** No f-strings, set
  literals, dict comprehensions, `'{}'.format`, `argparse`, `subprocess.check_output`,
  `bytes.hex()`… `tests/test_compat.py` catches most of these. Nothing that needs
  installing on the Mac.
- **Keep it native.** Standard AppKit controls, Apple's wording and layout conventions,
  no custom chrome.
- **Stay light in the background.** The only background part is the optional reconnect job,
  which must exit straight away when the Mac is online.
- **Never log or report passwords.**
- Add a test for every behaviour change. The window logic can be tested with the
  AppKit stand-ins in `tests/stubs/`.
- Code style: `pycodestyle` (see `setup.cfg`).

If you can test on a real Snow Leopard Mac, say which one in the pull request. That's the
part the test suite can't do.

## Licence

By contributing you agree that your contributions are licensed under the
[GNU GPL v3](LICENSE).
