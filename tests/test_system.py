"""Reading Snow Leopard's own tools: airport -I, ipconfig, networksetup."""
import io

import pytest

from conftest import load_core

s = load_core()


class Out(io.StringIO):
    def close(self):
        pass


def fake_popen(outputs):
    def popen(cmd):
        for key, text in outputs.items():
            if key in cmd:
                return Out(text)
        return Out('')
    return popen


RUNNING = ('     agrCtlRSSI: -52\n          state: running\n        op mode: station \n'
           '          BSSID: 0:11:22:33:44:55\n           SSID: Casa Mia\n')


@pytest.mark.parametrize('air,ip,want', [
    (RUNNING, '192.168.1.7\n', 'up'),
    (RUNNING, '', 'stuck'),
    (RUNNING, '169.254.3.4\n', 'stuck'),                     # self-assigned
    (RUNNING.replace('running', 'authenticating'), '192.168.1.7\n', 'stuck'),
    ('AirPort: Off\n', '', 'off'),
    ('     state: init\n', '', 'down'),
])
def test_link_status(monkeypatch, air, ip, want):
    monkeypatch.setattr(s.os, 'popen', fake_popen({'airport': air, 'ipconfig': ip}))
    assert s.link_status('en1')[0] == want


def test_airport_info(monkeypatch):
    monkeypatch.setattr(s.os, 'popen', fake_popen({'airport': RUNNING}))
    assert s.airport_info() == (True, b'Casa Mia', -52)


def test_networksetup_parsing(monkeypatch):
    monkeypatch.setattr(s.os, 'popen', fake_popen({
        '-listallhardwareports': 'Hardware Port: Ethernet\nDevice: en0\n\n'
                                 'Hardware Port: AirPort\nDevice: en1\n',
        '-listpreferredwirelessnetworks': 'Preferred networks on en1:\n\tCasa Mia\n\tCaffè\n'}))
    assert s.airport_device() == 'en1'
    assert s.apple_remembered() == [b'Casa Mia', 'Caffè'.encode('utf-8')]
