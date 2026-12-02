"""Automatic reconnect: the launchd job that rejoins saved networks after sleep."""
from conftest import load_core


def setup(tmp_path):
    s = load_core()
    s.STORE_DIR = str(tmp_path)
    s.STORE, s.STATE = str(tmp_path / 'n.plist'), str(tmp_path / 's.plist')
    s.log = lambda m: None
    s.keep_out_of_snow_leopard = lambda ssid, cls: None
    s.airport_device = lambda: 'en1'
    import plistlib
    plistlib.readPlist = lambda p: plistlib.load(open(p, 'rb'))
    plistlib.writePlist = lambda d, p: plistlib.dump(d, open(p, 'wb'))
    return s


class W(object):
    def scan(self):
        return [{'ssid': b'Casa', 'class': 'mixed', 'rssi': -50, 'ref': 1, 'channel': 6},
                {'ssid': b'Altro', 'class': 'wpa2', 'rssi': -40, 'ref': 2, 'channel': 1}]

    def close(self):
        pass


def test_rejoins_saved_network_with_backoff(tmp_path):
    s = setup(tmp_path)
    joined = []
    s.join_network = lambda w, nets, ssid, pw: joined.append((ssid, pw)) or 'failed'
    assert s.reconnect(lambda d: ('down', None), W) == 'nothing saved'
    s.remember(b'Casa', b'secret123')
    assert s.reconnect(lambda d: ('up', b'Casa'), W) == 'up'           # online: nothing to do
    assert s.reconnect(lambda d: ('off', None), W) == 'off'            # AirPort off: leave it
    # associated without an address: wait (DHCP may still be running), then act
    assert s.reconnect(lambda d: ('stuck', b'Casa'), W, now=990) == 'waiting'
    assert s.reconnect(lambda d: ('stuck', b'Casa'), W, now=1000) == 'waiting'
    assert s.reconnect(lambda d: ('stuck', b'Casa'), W, now=1020) == 'nothing joined'
    assert joined == [(b'Casa', b'secret123')]                         # only saved networks
    s.reconnect(lambda d: ('down', None), W, now=1030)                 # within 60 s: wait
    assert len(joined) == 1
    s.join_network = lambda w, nets, ssid, pw: 'ok'
    assert s.reconnect(lambda d: ('down', None), W, now=1100) == 'ok'


def test_daemon_plist_is_valid():
    import plistlib
    s = load_core()
    d = plistlib.loads(s.DAEMON_PLIST.encode())
    assert d['Label'] == s.LABEL and d['ProgramArguments'][-1] == 'reconnect'


def test_reconnect_skips_while_app_is_joining(tmp_path):
    s = setup(tmp_path)
    s.remember(b'Casa', b'secret123')
    with s.Lock():
        assert s.reconnect(lambda d: ('down', None), W) == 'busy'


def test_do_join_rescans_when_network_missing(tmp_path):
    s = setup(tmp_path)
    s.airport_off = lambda: False
    scans = []

    class Flaky(W):
        def scan(self):
            scans.append(1)
            return [] if len(scans) == 1 else W.scan(self)
    s.join_network = lambda w, nets, ssid, pw: 'ok' if nets else 'notfound'
    assert s.do_join(b'Casa', b'pw', Flaky, sleep=lambda t: None) == 'ok'
    assert len(scans) == 2 and s.LAST_CLASS[0] == 'mixed'


def test_wrong_password_after_slow_tries_is_not_repeated(tmp_path, monkeypatch):
    s = setup(tmp_path)
    s.airport_off = lambda: False
    calls = []
    t = [0]
    monkeypatch.setattr(s.time, 'time', lambda: t[0])

    def slow_fail(w, nets, ssid, pw):
        calls.append(1)
        t[0] += 30
        return 'failed'
    s.join_network = slow_fail
    assert s.do_join(b'Casa', b'pw', W, sleep=lambda x: None) == 'failed'
    assert len(calls) == 1
