"""The window's logic, run against stand-ins for AppKit (tests/stubs)."""
import os
import plistlib
import sys

import pytest

from conftest import SRC, load, load_core

STUBS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'stubs')


@pytest.fixture()
def env():
    sys.path.insert(0, STUBS)
    from fake import Fake
    core = load_core()
    core.airport_info = lambda: (True, None, None)
    core.apple_remembered = lambda: [b'Casa']
    core.airport_device = lambda: 'en1'

    class W(object):
        def scan(self):
            return [{'ssid': b'Casa', 'class': 'mixed', 'rssi': -50},
                    {'ssid': b'Casa', 'class': 'mixed', 'rssi': -80},
                    {'ssid': b'Bar', 'class': 'wpa3', 'rssi': -40},
                    {'ssid': b'Free', 'class': 'open', 'rssi': -70},
                    {'ssid': b'', 'class': 'open', 'rssi': -1}]

        def close(self):
            pass
    core.Wifi = W
    app = load('app', os.path.join(SRC, 'app.py'))
    kc, admins, answers = {}, [], []
    app.kc_get = lambda h: kc.get(h)
    app.kc_set = lambda h, n, p: kc.__setitem__(h, p)
    app.kc_del = lambda h: kc.pop(h, None)

    def admin(cmd):
        admins.append(cmd)
        if ' connect ' in cmd:
            with open(cmd.split('--pwfile ')[1].split()[0].strip("'"), 'rb') as f:
                pw = f.read()
            return answers.pop(0) if answers else ('ok' if pw in (b'secret123', b'') else 'failed')
        return ''
    app.admin = admin
    d = app.SnowAir.alloc().init()
    d.applicationDidFinishLaunching_(None)
    yield app, core, d, kc, admins, Fake, W
    sys.path.remove(STUBS)


def col(app, ident):
    return app.NSTableColumn.alloc().initWithIdentifier_(ident)


def test_list_sorted_deduplicated(env):
    app, core, d, kc, admins, Fake, W = env
    assert [n['name'] for n in d.rows] == ['Bar', 'Casa', 'Free']
    row = 1
    assert d.tableView_objectValueForTableColumn_row_(d.table, col(app, 'name'), row) == 'Casa'
    assert d.tableView_objectValueForTableColumn_row_(
        d.table, col(app, 'security'), row) == 'WPA2/WPA3 Personal'
    assert d.tableView_objectValueForTableColumn_row_(d.table, col(app, 'lock'), 2) is None
    d.tableView_willDisplayCell_forTableColumn_row_(d.table, Fake(), col(app, 'name'), row)


def test_join_asks_password_and_remembers_it(env):
    app, core, d, kc, admins, Fake, W = env
    d.table._sel = 1
    Fake.modal, Fake.typed = [1000], [u'secret123']
    d.join_(None)
    assert any('connect --ssid-hex ' + core.hexs(b'Casa') in a and '--remember' in a for a in admins)
    assert kc[core.hexs(b'Casa')] == b'secret123'
    # next time: no prompt, keychain password used
    del admins[:]
    Fake.modal = []
    d.current = None
    d.join_(None)
    assert len(admins) == 1


def test_wrong_saved_password_asks_again(env):
    app, core, d, kc, admins, Fake, W = env
    d.table._sel = 1
    kc[core.hexs(b'Casa')] = b'oldpass99'
    Fake.modal, Fake.typed = [1000], [u'secret123']
    d.join_(None)
    assert len(admins) == 2 and kc[core.hexs(b'Casa')] == b'secret123'


def test_short_password_rejected_then_cancel(env):
    app, core, d, kc, admins, Fake, W = env
    d.table._sel = 1
    Fake.modal, Fake.typed = [1000, 1001], [u'short']
    d.join_(None)
    assert admins == []


def test_wpa3_only_explained_not_joined(env):
    app, core, d, kc, admins, Fake, W = env
    d.table._sel = 0
    Fake.modal = []
    d.join_(None)
    assert admins == []


def test_open_network_joins_without_prompt(env):
    app, core, d, kc, admins, Fake, W = env
    d.table._sel = 2
    d.join_(None)
    assert len(admins) == 1


def test_forget_removes_keychain_and_system_entry(env):
    app, core, d, kc, admins, Fake, W = env
    h = core.hexs(b'Casa')
    kc[h] = b'secret123'
    d.saved.add(h)
    d.table._sel = 1
    Fake.modal = [1000]
    d.forget_(None)
    assert h not in kc
    assert any(' forget --ssid-hex ' + h in a and 'removepreferredwirelessnetwork en1' in a
               for a in admins)


def test_states_and_menu(env):
    app, core, d, kc, admins, Fake, W = env

    class Item(object):
        def __init__(self, a):
            self.a = a

        def action(self):
            return self.a
    assert d.validateMenuItem_(Item('turnOn:')) is False
    core.airport_info = lambda: (False, None, None)
    d.refresh_(None)
    assert d.power is False and d.rows == []

    def boom(self):
        raise RuntimeError('scan failed (-3905)')
    core.airport_info = lambda: (True, None, None)
    W.scan = boom
    d.refresh_(None)
    d.toggleAuto_(None)
    for action in (d.report_, d.showLog_, d.turnOn_, d.openPrefs_, d.autoRefresh_, d.about_, d.website_):
        action(None)


def test_info_plist():
    with open(os.path.join(SRC, 'Info.plist'), 'rb') as f:
        info = plistlib.load(f)
    core = load_core()
    assert info['CFBundleShortVersionString'] == core.VERSION
    assert info['CFBundleExecutable'] == 'SnowAir' and info['CFBundleIconFile'] == 'SnowAir'
