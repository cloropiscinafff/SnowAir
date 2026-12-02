"""Parsing, classifying and rewriting the RSN (WPA2/WPA3) information element."""
import pytest

from conftest import load_core

s = load_core()


def rsn(akms, caps, pmkid=False, gmgmt=False, pairwise=(4,), group=4):
    b = bytearray([1, 0]) + s.OUI + bytearray([group])
    b += bytearray([len(pairwise), 0])
    for p in pairwise:
        b += s.OUI + bytearray([p])
    b += bytearray([len(akms), 0])
    for a in akms:
        b += s.OUI + bytearray([a])
    b += bytearray([caps & 0xff, caps >> 8])
    if pmkid or gmgmt:
        b += bytearray([0, 0])
    if gmgmt:
        b += s.OUI + bytearray([6])
    return bytes(bytearray([48, len(b)]) + b)


SSID = bytes(bytearray([0, 4]) + bytearray(b'Casa'))
RSNX = bytes(bytearray([244, 1, 0x20]))
HT = bytes(bytearray([45, 2, 1, 2]))
PLAIN_WPA2 = '30140100000fac040100000fac040100000fac02'


def classify(blob):
    has_rsn, akms, caps, wpa1 = s.analyze_ies(blob)
    return s.classify(akms, caps, has_rsn, wpa1)


@pytest.mark.parametrize('akms,caps,want', [
    ([2, 8], 0x80, 'mixed'),            # typical WPA2/WPA3 transition router
    ([2, 6, 8], 0x80, 'mixed'),
    ([2], 0x0c, 'wpa2'),
    ([2], 0x80, 'mixed'),               # WPA2 with optional PMF
    ([2, 6], 0xc0, 'pmf'),              # PMF required: impossible on 10.6
    ([8], 0xc0, 'wpa3'),
    ([1], 0, 'enterprise'),
    ([99], 0, 'unsupported'),
])
def test_classify_and_sanitize(akms, caps, want):
    blob = SSID + rsn(akms, caps, gmgmt=bool(caps & 0x40)) + HT + RSNX
    assert classify(blob) == want
    new = s.sanitize_ies(blob)
    ies = s.parse_ies(new)
    assert [e for e, _ in ies] == [0, 48, 45]               # RSNX dropped, order kept
    assert ies[0][1] == bytearray(b'Casa') and ies[2][1] == bytearray([1, 2])
    r = s.parse_rsn(ies[1][1])
    assert s.suite_types(r['akms']) == [2]                  # PSK only
    assert r['caps'] & 0xc0 == 0                            # no PMF bits
    assert r['caps'] & 0x0c == caps & 0x0c                  # other bits kept
    assert new[6:6 + 20].hex() == PLAIN_WPA2                # textbook WPA2-PSK-CCMP


def test_ccmp_preferred_tkip_group_kept():
    blob = rsn([2, 8], 0x80, pairwise=(2, 4), group=2)
    r = s.parse_rsn(s.parse_ies(s.sanitize_ies(blob))[0][1])
    assert s.suite_types(r['pairwise']) == [4] and r['group'][3] == 2


def test_other_security_types():
    wpa1 = bytes(bytearray([221, 4, 0, 0x50, 0xf2, 1]))
    assert classify(SSID + wpa1) == 'wpa'
    assert s.classify([], None, False, False, False) == 'open'
    assert s.classify([], None, False, False, True) == 'wep'


@pytest.mark.parametrize('junk', [b'', b'\x30', b'\x30\x02\x01',
                                  b'\x30\x08\x01\x00\x00\x0f\xac\x04\x05\x00',
                                  bytes(range(256))])
def test_garbage_never_crashes(junk):
    s.sanitize_ies(junk)
    s.analyze_ies(junk)


def test_dictionary_forms():
    assert s.dict_caps({'MFP_CAPABLE': True, 'MFP_REQUIRED': False}) == 0x80
    assert s.dict_caps({'MFP_CAPABLE': 1, 'MFP_REQUIRED': 1}) == 0xc0
    assert s.dict_caps(12) == 12 and s.dict_caps(None) is None
    assert [s.norm_suite(x) for x in (2, 0x000FAC08, 0x02AC0F00, 0x0050F202)] == [2, 8, 2, -1]
