"""Joining: which records are tried, in which order, with which password."""
from conftest import load_core

s = load_core()
connected = [None]
s.wait_connected = lambda ssid, t: connected[0] == ssid
s.current_ssid = lambda: connected[0]
s.log = lambda m: None


class FakeWifi(object):
    def __init__(self, accept):
        self.accept, self.calls = accept, []

    def sanitized(self, ref):
        return ('as-wpa2', ref)

    def associate(self, rec, pw):
        self.calls.append((rec, pw))
        if self.accept(rec):
            connected[0] = b'Casa'
            return 0
        return -3905


def net(cls, rssi, ref):
    return {'ssid': b'Casa', 'class': cls, 'rssi': rssi, 'channel': 6, 'ref': ref}


def setup_function(_):
    connected[0] = None


def test_mixed_network_joined_as_wpa2_first():
    w = FakeWifi(lambda r: isinstance(r, tuple))
    assert s.join_network(w, [net('mixed', -50, 'A')], b'Casa', b'pw') == 'ok'
    assert w.calls == [(('as-wpa2', 'A'), b'pw')]


def test_falls_back_to_unchanged_record():
    w = FakeWifi(lambda r: r == 'A')
    assert s.join_network(w, [net('mixed', -50, 'A')], b'Casa', b'pw') == 'ok'
    assert len(w.calls) == 2


def test_tries_each_access_point_then_gives_up():
    w = FakeWifi(lambda r: False)
    nets = [net('mixed', -50, 'A'), net('mixed', -70, 'B')]
    assert s.join_network(w, nets, b'Casa', b'pw') == 'failed'
    assert len(w.calls) == 4


def test_wpa3_only_is_not_attempted():
    w = FakeWifi(lambda r: True)
    assert s.join_network(w, [net('wpa3', -50, 'A')], b'Casa', b'pw') == 'wpa3'
    assert w.calls == []


def test_open_network_no_password():
    w = FakeWifi(lambda r: True)
    assert s.join_network(w, [net('open', -50, 'A')], b'Casa', b'x') == 'ok'
    assert w.calls == [('A', None)]


def test_not_in_range():
    assert s.join_network(FakeWifi(lambda r: True), [], b'Casa', b'x') == 'notfound'
