#!/usr/bin/python
# -*- coding: utf-8 -*-
#
# SnowAir - Wi-Fi for Mac OS X 10.6 Snow Leopard
# Copyright (C) 2026 The SnowAir contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU General Public License as published by the Free
# Software Foundation, either version 3 of the License, or (at your option)
# any later version.  See the LICENSE file for details.
#
# snowair.py - the Wi-Fi engine used by SnowAir.app.
#
# Why Snow Leopard can't join modern routers
#   A router in "WPA2/WPA3" (transition) mode advertises two key-management
#   suites at once: PSK (WPA2) and SAE (WPA3), and usually the
#   "management frame protection capable" flag.  The 10.6 AirPort software
#   doesn't know the new values, decides the network must be an enterprise
#   (802.1X) network and asks for a user name.  The router itself would
#   happily accept a plain WPA2 client.
#
# What this module does
#   It scans with Apple's own (private) Apple80211 framework, takes the
#   router's scan record, rewrites the advertised security so it reads as
#   plain WPA2-Personal (AES/CCMP, no PMF), and hands that record to Apple's
#   own join function.  The WPA2 handshake itself is then done by Apple's
#   driver exactly as for any WPA2 network.
#
#   Works:       WPA2 and WPA2/WPA3 mixed (transition) networks, open networks.
#   Can't work:  WPA3-only networks and networks that *require* protected
#                management frames - the 10.6 driver can do neither.
#
# Command line (joining needs root; SnowAir.app asks for it):
#   snowair.py scan                                list networks + security
#   snowair.py connect --ssid-hex HEX --pwfile F [--remember]
#                                                  join (F is deleted); --remember also
#                                                  saves it for automatic reconnect
#   snowair.py reconnect                           launchd job: rejoin a saved network
#   snowair.py forget --ssid-hex HEX               drop a saved network
#   snowair.py auto --set on|off                   turn automatic reconnect on/off
#   snowair.py dump --out FILE                     troubleshooting report
#   snowair.py version
#
# Written for the Python 2.6 that ships with Mac OS X 10.6 - no extra
# modules.  The pure functions also run on Python 3, for the test suite.

from __future__ import print_function

import os
import sys
import time
import binascii

VERSION = '1.0'
LOG = '/var/log/snowair.log'
LOG_MAX = 256 * 1024
# Automatic reconnect (optional; turned on from the app)
STORE_DIR = '/Library/Application Support/SnowAir'
STORE = STORE_DIR + '/networks.plist'          # root-only (600): ssid-hex -> password-hex
STATE = STORE_DIR + '/state.plist'             # last failed attempt per network
HELPER = STORE_DIR + '/snowair.py'             # copy of this file run by launchd
LABEL = 'com.snowair.reconnect'
DAEMON = '/Library/LaunchDaemons/%s.plist' % LABEL
RETRY_AFTER = 60
STUCK_GRACE = 25
AIRPORT = ('/System/Library/PrivateFrameworks/Apple80211.framework/'
           'Versions/Current/Resources/airport')

try:
    text_type = unicode          # Python 2
    int_types = (int, long)
except NameError:                # Python 3 (tests)
    text_type = str
    int_types = (int,)

# ---------------------------------------------------------------------------
# 802.11 information elements (pure Python, unit-tested)
# ---------------------------------------------------------------------------

EID_RSN = 48
EID_RSNX = 244
OUI = bytearray(b'\x00\x0f\xac')
CIPHER_CCMP = 4
AKM_8021X, AKM_PSK, AKM_FT_8021X, AKM_FT_PSK = 1, 2, 3, 4
AKM_8021X_SHA256, AKM_PSK_SHA256, AKM_SAE, AKM_FT_SAE = 5, 6, 8, 9
CAP_MFPR, CAP_MFPC = 0x0040, 0x0080


def parse_ies(blob):
    """Split a raw IE blob into a list of (id, bytearray)."""
    b = bytearray(blob)
    out = []
    i = 0
    while i + 2 <= len(b):
        eid, ln = b[i], b[i + 1]
        if i + 2 + ln > len(b):
            break
        out.append((eid, b[i + 2:i + 2 + ln]))
        i += 2 + ln
    return out


def build_ies(ies):
    b = bytearray()
    for eid, body in ies:
        body = bytearray(body)
        b += bytearray([eid, len(body)]) + body
    return bytes(b)


def _u16(b, i):
    return b[i] | (b[i + 1] << 8)


def parse_rsn(body):
    """Parse the body of an RSN element. Missing optional fields -> None."""
    b = bytearray(body)
    r = {'version': None, 'group': None, 'pairwise': [], 'akms': [],
         'caps': None}
    if len(b) < 2:
        return r
    r['version'] = _u16(b, 0)
    i = 2
    if len(b) >= i + 4:
        r['group'] = b[i:i + 4]
        i += 4
    else:
        return r
    if len(b) >= i + 2:
        n = _u16(b, i)
        i += 2
        for _ in range(n):
            if len(b) < i + 4:
                return r
            r['pairwise'].append(b[i:i + 4])
            i += 4
    else:
        return r
    if len(b) >= i + 2:
        n = _u16(b, i)
        i += 2
        for _ in range(n):
            if len(b) < i + 4:
                return r
            r['akms'].append(b[i:i + 4])
            i += 4
    else:
        return r
    if len(b) >= i + 2:
        r['caps'] = _u16(b, i)
    return r


def suite_types(suites):
    """00-0F-AC:n -> n; vendor suites -> -1."""
    out = []
    for s in suites:
        if s[:3] == OUI:
            out.append(s[3])
        else:
            out.append(-1)
    return out


def classify(akm_types, caps, has_rsn=True, has_wpa1=False, privacy=True):
    """Return one of: wpa2 mixed wpa3 pmf enterprise wpa wep open unsupported."""
    if not has_rsn:
        if has_wpa1:
            return 'wpa'
        return 'wep' if privacy else 'open'
    t = list(akm_types)
    caps = caps or 0
    if AKM_PSK in t:
        if caps & CAP_MFPR:
            return 'pmf'
        others = [x for x in t if x not in (AKM_PSK, AKM_FT_PSK)]
        return 'mixed' if (others or caps & CAP_MFPC) else 'wpa2'
    if [x for x in t if x in (AKM_8021X, AKM_FT_8021X, AKM_8021X_SHA256)]:
        return 'enterprise'
    if [x for x in t if x in (AKM_SAE, AKM_FT_SAE, AKM_PSK_SHA256, 24, 25)]:
        return 'wpa3'
    return 'unsupported'


def sanitize_rsn(body):
    """Rewrite an RSN element so it reads as plain WPA2-PSK, no PMF."""
    r = parse_rsn(body)
    version = r['version'] if r['version'] is not None else 1
    group = r['group'] or (OUI + bytearray([CIPHER_CCMP]))
    pairwise = [s for s in r['pairwise'] if s == OUI + bytearray([CIPHER_CCMP])]
    if not pairwise:
        pairwise = r['pairwise'] or [OUI + bytearray([CIPHER_CCMP])]
    caps = (r['caps'] or 0) & ~(CAP_MFPR | CAP_MFPC) & 0xFFFF
    out = bytearray([version & 0xFF, version >> 8])
    out += group
    out += bytearray([len(pairwise) & 0xFF, len(pairwise) >> 8])
    for s in pairwise:
        out += s
    out += bytearray([1, 0]) + OUI + bytearray([AKM_PSK])
    out += bytearray([caps & 0xFF, caps >> 8])
    return out


def sanitize_ies(blob):
    """Rewrite the RSN element and drop the WPA3 extension element."""
    out = []
    for eid, body in parse_ies(blob):
        if eid == EID_RSN:
            out.append((eid, sanitize_rsn(body)))
        elif eid == EID_RSNX:
            continue
        else:
            out.append((eid, body))
    return build_ies(out)


def analyze_ies(blob):
    """-> (has_rsn, akm_types, caps, has_wpa1) from a raw IE blob."""
    has_rsn, akms, caps, wpa1 = False, [], None, False
    for eid, body in parse_ies(blob):
        if eid == EID_RSN:
            r = parse_rsn(body)
            has_rsn, akms, caps = True, suite_types(r['akms']), r['caps']
        elif eid == 221 and body[:4] == bytearray(b'\x00\x50\xf2\x01'):
            wpa1 = True
    return has_rsn, akms, caps, wpa1


def norm_suite(x):
    """AKM/cipher number as 10.6 may store it: 2, 0x000FAC02 or 0x02AC0F00."""
    x = int(x)
    if 0 <= x < 256:
        return x
    if (x >> 8) == 0x000FAC:
        return x & 0xFF
    if (x & 0xFFFFFF) == 0xAC0F00:
        return (x >> 24) & 0xFF
    return -1


def dict_caps(caps):
    """RSN capabilities from the parsed dictionary form -> int or None."""
    if isinstance(caps, int_types):
        return int(caps)
    if not isinstance(caps, dict):
        return None
    v = 0
    for k, x in caps.items():
        k = k or u''
        if 'RSN_CAPABILITIES' in k and isinstance(x, int_types):
            return int(x)
        if 'MFP' in k and x:
            v |= CAP_MFPR if 'REQ' in k else CAP_MFPC
    return v


# ---------------------------------------------------------------------------
# CoreFoundation + Apple80211 through ctypes (runs only on the Mac)
# ---------------------------------------------------------------------------

_cf = None
_a11 = None
UTF8 = 0x08000100
MACROMAN = 0


def _load():
    global _cf, _a11
    if _cf is not None:
        return
    import ctypes
    from ctypes import (c_void_p, c_long, c_ulong, c_uint32, c_ubyte,
                        c_char_p, POINTER)
    vp = c_void_p
    cf = ctypes.cdll.LoadLibrary(
        '/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation')
    a11 = None
    for p in ('/System/Library/PrivateFrameworks/Apple80211.framework/'
              'Versions/A/Apple80211',
              '/System/Library/PrivateFrameworks/Apple80211.framework/'
              'Apple80211'):
        if os.path.exists(p):
            a11 = ctypes.cdll.LoadLibrary(p)
            break
    if a11 is None:
        raise RuntimeError('Apple80211 framework not found')

    def proto(lib, name, res, args):
        f = getattr(lib, name)
        f.restype = res
        f.argtypes = args

    proto(cf, 'CFRelease', None, [vp])
    proto(cf, 'CFGetTypeID', c_ulong, [vp])
    for n in ('CFStringGetTypeID', 'CFNumberGetTypeID', 'CFBooleanGetTypeID',
              'CFDataGetTypeID', 'CFArrayGetTypeID', 'CFDictionaryGetTypeID'):
        proto(cf, n, c_ulong, [])
    proto(cf, 'CFStringCreateWithBytes', vp,
          [vp, c_char_p, c_long, c_uint32, c_ubyte])
    proto(cf, 'CFStringGetLength', c_long, [vp])
    proto(cf, 'CFStringGetMaximumSizeForEncoding', c_long, [c_long, c_uint32])
    proto(cf, 'CFStringGetCString', c_ubyte, [vp, c_char_p, c_long, c_uint32])
    proto(cf, 'CFNumberCreate', vp, [vp, c_long, vp])
    proto(cf, 'CFNumberGetValue', c_ubyte, [vp, c_long, vp])
    proto(cf, 'CFNumberIsFloatType', c_ubyte, [vp])
    proto(cf, 'CFBooleanGetValue', c_ubyte, [vp])
    proto(cf, 'CFDataCreate', vp, [vp, c_char_p, c_long])
    proto(cf, 'CFDataGetLength', c_long, [vp])
    proto(cf, 'CFDataGetBytePtr', vp, [vp])
    proto(cf, 'CFArrayCreate', vp, [vp, vp, c_long, vp])
    proto(cf, 'CFArrayGetCount', c_long, [vp])
    proto(cf, 'CFArrayGetValueAtIndex', vp, [vp, c_long])
    proto(cf, 'CFDictionaryGetValue', vp, [vp, vp])
    proto(cf, 'CFDictionaryGetCount', c_long, [vp])
    proto(cf, 'CFDictionaryGetKeysAndValues', None, [vp, vp, vp])
    proto(cf, 'CFDictionaryCreateMutableCopy', vp, [vp, c_long, vp])
    proto(cf, 'CFDictionarySetValue', None, [vp, vp, vp])
    proto(cf, 'CFDictionaryRemoveValue', None, [vp, vp])

    proto(a11, 'Apple80211Open', ctypes.c_int, [POINTER(vp)])
    proto(a11, 'Apple80211Close', ctypes.c_int, [vp])
    proto(a11, 'Apple80211GetIfListCopy', ctypes.c_int, [vp, POINTER(vp)])
    proto(a11, 'Apple80211BindToInterface', ctypes.c_int, [vp, vp])
    proto(a11, 'Apple80211GetPower', ctypes.c_int, [vp, POINTER(c_ubyte)])
    proto(a11, 'Apple80211Scan', ctypes.c_int, [vp, POINTER(vp), vp])
    proto(a11, 'Apple80211Associate', ctypes.c_int, [vp, vp, vp])
    _cf, _a11 = cf, a11


class CF(object):
    """Small helpers around CoreFoundation objects."""

    def __init__(self):
        _load()
        import ctypes
        self.ct = ctypes
        self.cf = _cf
        self.T_STR = _cf.CFStringGetTypeID()
        self.T_NUM = _cf.CFNumberGetTypeID()
        self.T_BOOL = _cf.CFBooleanGetTypeID()
        self.T_DATA = _cf.CFDataGetTypeID()
        self.T_ARR = _cf.CFArrayGetTypeID()
        self.T_DICT = _cf.CFDictionaryGetTypeID()
        self.TRUE = ctypes.c_void_p.in_dll(_cf, 'kCFBooleanTrue').value
        self.FALSE = ctypes.c_void_p.in_dll(_cf, 'kCFBooleanFalse').value
        self.ARRAY_CB = ctypes.addressof(
            ctypes.c_char.in_dll(_cf, 'kCFTypeArrayCallBacks'))
        self._keys = {}

    def key(self, name):
        """Cached CFString for a dictionary key (never released)."""
        if name not in self._keys:
            self._keys[name] = self.string(name.encode('ascii'))
        return self._keys[name]

    def string(self, b):
        b = bytes(b)
        s = self.cf.CFStringCreateWithBytes(None, b, len(b), UTF8, 0)
        if not s:
            s = self.cf.CFStringCreateWithBytes(None, b, len(b), MACROMAN, 0)
        return s

    def number(self, v):
        x = self.ct.c_int64(int(v))
        return self.cf.CFNumberCreate(None, 4, self.ct.c_void_p(
            self.ct.addressof(x)))        # 4 = kCFNumberSInt64Type

    def data(self, b):
        b = bytes(b)
        return self.cf.CFDataCreate(None, b, len(b))

    def array(self, refs):
        n = len(refs)
        arr = (self.ct.c_void_p * max(n, 1))(*refs)
        return self.cf.CFArrayCreate(None, self.ct.addressof(arr), n,
                                     self.ARRAY_CB)

    def get(self, d, name):
        if not d:
            return None
        return self.cf.CFDictionaryGetValue(d, self.key(name))

    def type(self, ref):
        return self.cf.CFGetTypeID(ref) if ref else None

    def items(self, d):
        n = self.cf.CFDictionaryGetCount(d)
        ks = (self.ct.c_void_p * max(n, 1))()
        vs = (self.ct.c_void_p * max(n, 1))()
        self.cf.CFDictionaryGetKeysAndValues(
            d, self.ct.addressof(ks), self.ct.addressof(vs))
        return [(ks[i], vs[i]) for i in range(n)]

    def to_py(self, ref, depth=0):
        """Convert a CF property-list object to Python (for reading/dumps)."""
        if not ref or depth > 8:
            return None
        t = self.type(ref)
        cf, ct = self.cf, self.ct
        if t == self.T_STR:
            n = cf.CFStringGetLength(ref)
            size = cf.CFStringGetMaximumSizeForEncoding(n, UTF8) + 1
            buf = ct.create_string_buffer(size)
            if cf.CFStringGetCString(ref, buf, size, UTF8):
                return buf.value.decode('utf-8', 'replace')
            return u''
        if t == self.T_BOOL:
            return bool(cf.CFBooleanGetValue(ref))
        if t == self.T_NUM:
            if cf.CFNumberIsFloatType(ref):
                x = ct.c_double()
                cf.CFNumberGetValue(ref, 13, ct.c_void_p(ct.addressof(x)))
            else:
                x = ct.c_int64()
                cf.CFNumberGetValue(ref, 4, ct.c_void_p(ct.addressof(x)))
            return x.value
        if t == self.T_DATA:
            n = cf.CFDataGetLength(ref)
            p = cf.CFDataGetBytePtr(ref)
            return ct.string_at(p, n) if (p and n) else b''
        if t == self.T_ARR:
            return [self.to_py(cf.CFArrayGetValueAtIndex(ref, i), depth + 1)
                    for i in range(cf.CFArrayGetCount(ref))]
        if t == self.T_DICT:
            out = {}
            for k, v in self.items(ref):
                out[self.to_py(k, depth + 1)] = self.to_py(v, depth + 1)
            return out
        return '<cf type %s>' % t


class Wifi(object):
    """Apple's private Apple80211 API, bound to the AirPort interface."""

    def __init__(self):
        self.c = CF()
        ct = self.c.ct
        self.ref = ct.c_void_p()
        err = _a11.Apple80211Open(ct.byref(self.ref))
        if err or not self.ref:
            raise RuntimeError('Apple80211Open failed (%d)' % err)
        self.ifname = self._ifname()
        err = _a11.Apple80211BindToInterface(
            self.ref, self.c.string(self.ifname.encode('ascii')))
        if err:
            raise RuntimeError('cannot bind to %s (%d)' % (self.ifname, err))
        self._scan = None
        self._owned = []

    def _ifname(self):
        ct = self.c.ct
        lst = ct.c_void_p()
        try:
            if _a11.Apple80211GetIfListCopy(self.ref, ct.byref(lst)) == 0 \
                    and lst.value:
                names = self.c.to_py(lst.value)
                _cf.CFRelease(lst.value)
                if names:
                    return str(names[0])
        except Exception:
            pass
        return 'en1'

    def power(self):
        ct = self.c.ct
        p = ct.c_ubyte(0)
        if _a11.Apple80211GetPower(self.ref, ct.byref(p)) != 0:
            return True      # unknown: assume on, scan will tell
        return bool(p.value)

    def scan(self, tries=3):
        """-> list of network dicts (strongest signal first, all BSSIDs)."""
        ct = self.c.ct
        last = 0
        for n in range(tries):
            arr = ct.c_void_p()
            last = _a11.Apple80211Scan(self.ref, ct.byref(arr), None)
            if last == 0 and arr.value:
                if self._scan:
                    _cf.CFRelease(self._scan)
                self._scan = arr.value
                nets = []
                for i in range(_cf.CFArrayGetCount(arr.value)):
                    rec = _cf.CFArrayGetValueAtIndex(arr.value, i)
                    nets.append(self.describe(rec))
                nets.sort(key=lambda x: -x['rssi'])
                return nets
            time.sleep(1.5)
        raise RuntimeError('scan failed (%d)' % last)

    def describe(self, rec):
        c = self.c
        ssid = c.to_py(c.get(rec, 'SSID'))
        if not isinstance(ssid, bytes) or not ssid:
            s = c.to_py(c.get(rec, 'SSID_STR')) or u''
            ssid = s.encode('utf-8')
        rssi = c.to_py(c.get(rec, 'RSSI'))
        chan = c.to_py(c.get(rec, 'CHANNEL'))
        if isinstance(chan, dict):
            chan = chan.get('CHANNEL', '?')
        capab = c.to_py(c.get(rec, 'CAPABILITIES'))
        privacy = bool(capab & 0x10) if isinstance(capab, int_types) else True
        ie = c.to_py(c.get(rec, 'IE'))
        rsn_dict = c.to_py(c.get(rec, 'RSN_IE'))
        wpa_dict = c.to_py(c.get(rec, 'WPA_IE'))
        if isinstance(ie, bytes) and ie:
            has_rsn, akms, caps, wpa1 = analyze_ies(ie)
        else:
            has_rsn, akms, caps, wpa1 = False, [], None, False
        if not has_rsn and isinstance(rsn_dict, dict) and rsn_dict:
            has_rsn = True
            akms = [norm_suite(x) for x in
                    (rsn_dict.get('IE_KEY_RSN_AUTHSELS') or [])
                    if isinstance(x, int_types)]
            caps = dict_caps(rsn_dict.get('IE_KEY_RSN_CAPS'))
        if isinstance(wpa_dict, dict) and wpa_dict:
            wpa1 = True
        return {'ref': rec, 'ssid': ssid,
                'rssi': int(rssi) if isinstance(rssi, int_types) else -100,
                'channel': chan, 'akms': akms, 'caps': caps,
                'class': classify(akms, caps, has_rsn, wpa1, privacy),
                'ie': ie if isinstance(ie, bytes) else None,
                'rsn_dict': rsn_dict}

    def sanitized(self, rec):
        """Copy of a scan record that advertises plain WPA2-PSK only."""
        c = self.c
        cf = _cf
        out = cf.CFDictionaryCreateMutableCopy(None, 0, rec)
        self._owned.append(out)
        ie = c.to_py(c.get(rec, 'IE'))
        if isinstance(ie, bytes) and ie:
            d = c.data(sanitize_ies(ie))
            cf.CFDictionarySetValue(out, c.key('IE'), d)
            cf.CFRelease(d)
        rsn = c.get(rec, 'RSN_IE')
        if rsn and c.type(rsn) == c.T_DICT:
            m = cf.CFDictionaryCreateMutableCopy(None, 0, rsn)
            two = c.number(AKM_PSK)
            arr = c.array([two])
            cf.CFDictionarySetValue(m, c.key('IE_KEY_RSN_AUTHSELS'), arr)
            cf.CFRelease(arr)
            cf.CFRelease(two)
            uc = c.to_py(c.get(rsn, 'IE_KEY_RSN_UCIPHERS'))
            if isinstance(uc, list) and CIPHER_CCMP in uc and len(uc) > 1:
                four = c.number(CIPHER_CCMP)
                arr = c.array([four])
                cf.CFDictionarySetValue(m, c.key('IE_KEY_RSN_UCIPHERS'), arr)
                cf.CFRelease(arr)
                cf.CFRelease(four)
            for k, v in c.items(rsn):
                name = c.to_py(k) or u''
                if 'PMKID' in name or 'MGMT' in name:
                    cf.CFDictionaryRemoveValue(m, k)
            caps = c.get(rsn, 'IE_KEY_RSN_CAPS')
            if caps and c.type(caps) == c.T_DICT:
                mc = cf.CFDictionaryCreateMutableCopy(None, 0, caps)
                for k, v in c.items(caps):
                    name = c.to_py(k) or u''
                    t = c.type(v)
                    if 'MFP' in name:
                        if t == c.T_BOOL:
                            cf.CFDictionarySetValue(mc, k, c.FALSE)
                        elif t == c.T_NUM:
                            z = c.number(0)
                            cf.CFDictionarySetValue(mc, k, z)
                            cf.CFRelease(z)
                    elif t == c.T_NUM and 'RSN_CAPABILITIES' in name:
                        z = c.number((c.to_py(v) or 0) & ~(CAP_MFPR | CAP_MFPC))
                        cf.CFDictionarySetValue(mc, k, z)
                        cf.CFRelease(z)
                cf.CFDictionarySetValue(m, c.key('IE_KEY_RSN_CAPS'), mc)
                cf.CFRelease(mc)
            elif caps and c.type(caps) == c.T_NUM:
                z = c.number((c.to_py(caps) or 0) & ~(CAP_MFPR | CAP_MFPC))
                cf.CFDictionarySetValue(m, c.key('IE_KEY_RSN_CAPS'), z)
                cf.CFRelease(z)
            cf.CFDictionarySetValue(out, c.key('RSN_IE'), m)
            cf.CFRelease(m)
        return out

    def associate(self, rec, password):
        pw = self.c.string(password) if password else None
        try:
            return _a11.Apple80211Associate(self.ref, rec, pw)
        finally:
            if pw:
                _cf.CFRelease(pw)

    def close(self):
        for o in self._owned:
            _cf.CFRelease(o)
        self._owned = []
        if self._scan:
            _cf.CFRelease(self._scan)
            self._scan = None
        if self.ref:
            _a11.Apple80211Close(self.ref)
            self.ref = None


# ---------------------------------------------------------------------------
# System state, helpers, logging
# ---------------------------------------------------------------------------

def hexs(b):
    return binascii.hexlify(bytes(b)).decode('ascii')


def unhex(s):
    return binascii.unhexlify(s.strip().encode('ascii'))


def show(ssid):
    return ssid.decode('utf-8', 'replace')


def log(msg):
    if not isinstance(msg, text_type):
        msg = str(msg).decode('utf-8', 'replace')
    line = u'%s snowair: %s\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), msg)
    line = line.encode('utf-8')
    if os.geteuid() != 0:
        return
    try:
        if os.path.exists(LOG) and os.path.getsize(LOG) > LOG_MAX:
            os.rename(LOG, LOG + '.old')
        f = open(LOG, 'ab')
        f.write(line)
        f.close()
        os.chmod(LOG, 420)    # 0644
    except Exception:
        pass


def airport_info():
    """-> (power_on, ssid or None, rssi or None). One call to `airport -I`."""
    try:
        f = os.popen(AIRPORT + ' -I 2>/dev/null')
        out = f.read()
        f.close()
    except Exception:
        return True, None, None
    if not isinstance(out, bytes):
        out = out.encode('utf-8')
    power, ssid, rssi = True, None, None
    for line in out.splitlines():
        s = line.strip()
        if s.startswith(b'AirPort: Off'):
            return False, None, None
        if s.startswith(b'SSID:'):
            ssid = s[5:].strip() or None
        elif s.startswith(b'agrCtlRSSI:'):
            try:
                rssi = int(s[11:].strip())
            except ValueError:
                pass
    if ssid is None:
        rssi = None
    return power, ssid, rssi


def airport_state():
    return airport_info()[:2]


def airport_details():
    """power, ssid, link state ('running', 'init', ...) from airport -I."""
    d = {'power': True, 'ssid': None, 'state': None}
    try:
        f = os.popen(AIRPORT + ' -I 2>/dev/null')
        out = f.read()
        f.close()
    except Exception:
        return d
    if not isinstance(out, bytes):
        out = out.encode('utf-8')
    for line in out.splitlines():
        t = line.strip()
        if t.startswith(b'AirPort: Off'):
            d['power'] = False
        elif t.startswith(b'SSID:'):
            d['ssid'] = t[5:].strip() or None
        elif t.startswith(b'state:'):
            d['state'] = t[6:].strip().decode('ascii', 'replace')
    return d


def interface_ip(dev):
    try:
        f = os.popen('/usr/sbin/ipconfig getifaddr %s 2>/dev/null' % dev)
        ip = f.read().strip()
        f.close()
    except Exception:
        return None
    if not isinstance(ip, text_type):
        ip = ip.decode('ascii', 'replace')
    if not ip or ip.startswith('169.254.'):
        return None
    return ip


def link_status(dev):
    """-> ('off'|'up'|'stuck'|'down', ssid).  'up' means associated AND a
    real IP address; 'stuck' means associated (often Snow Leopard stuck on
    its user-name login) but no address."""
    d = airport_details()
    if not d['power']:
        return 'off', None
    if not d['ssid']:
        return 'down', None
    if d['state'] == 'running' and interface_ip(dev):
        return 'up', d['ssid']
    return 'stuck', d['ssid']


def current_ssid():
    return airport_state()[1]


def airport_off():
    return not airport_state()[0]


def wait_connected(ssid, seconds):
    end = time.time() + seconds
    while time.time() < end:
        if current_ssid() == ssid:
            return True
        time.sleep(1)
    return False


def airport_device():
    """BSD name of the AirPort interface (en1 on a MacBook Pro 7,1)."""
    try:
        f = os.popen('/usr/sbin/networksetup -listallhardwareports 2>/dev/null')
        out = f.read()
        f.close()
        lines = out.splitlines()
        for i, line in enumerate(lines):
            if line.strip() in ('Hardware Port: AirPort', 'Hardware Port: Wi-Fi'):
                for nxt in lines[i + 1:i + 3]:
                    if nxt.strip().startswith('Device:'):
                        return nxt.split(':', 1)[1].strip()
    except Exception:
        pass
    return 'en1'


def apple_remembered():
    """SSIDs (bytes) in Snow Leopard's own preferred-networks list."""
    found = []
    try:
        f = os.popen('/usr/sbin/networksetup -listpreferredwirelessnetworks '
                     '%s 2>/dev/null' % airport_device())
        out = f.read()
        f.close()
    except Exception:
        return found
    if not isinstance(out, bytes):
        out = out.encode('utf-8')
    for line in out.splitlines():
        if line.startswith(b'\t'):
            name = line.strip()
            if name:
                found.append(name)
    return found


# ---------------------------------------------------------------------------
# Joining
# ---------------------------------------------------------------------------

JOINABLE = ('wpa2', 'mixed', 'open', 'wpa', 'wep')


def join_network(w, nets, ssid, password):
    """Try every visible BSSID of `ssid`, strongest first. -> result word."""
    cands = [n for n in nets if n['ssid'] == ssid]
    if not cands:
        log('%s: not in range' % show(ssid))
        return 'notfound'
    best_cls = cands[0]['class']
    cands = [n for n in cands if n['class'] in JOINABLE]
    if not cands:
        log('%s: %s network, cannot join' % (show(ssid), best_cls))
        return best_cls
    for n in cands[:3]:
        tries = []
        if n['class'] in ('wpa2', 'mixed'):
            tries.append(('as WPA2', w.sanitized(n['ref'])))
        tries.append(('unchanged', n['ref']))
        pw = None if n['class'] == 'open' else password
        for label, rec in tries:
            err = w.associate(rec, pw)
            log('%s (%s, ch %s, %d dBm): join %s -> %d' % (
                show(ssid), n['class'], n['channel'], n['rssi'], label, err))
            if err == 0 and wait_connected(ssid, 20):
                log('%s: connected' % show(ssid))
                return 'ok'
            if current_ssid() == ssid:
                log('%s: connected' % show(ssid))
                return 'ok'
    return 'failed'


LAST_CLASS = [None]       # security class of the network last joined


def do_join(ssid, password, wifi_fn=None, sleep=time.sleep):
    """Scan and join.  A network missing from the scan (common just after
    waking) or failing fast (the card was busy) gets one more round after a
    fresh scan."""
    if airport_off():
        return 'off'
    w = (wifi_fn or Wifi)()
    try:
        word = 'failed'
        for attempt in (1, 2):
            start = time.time()
            nets = w.scan()
            for n in nets:
                if n['ssid'] == ssid:
                    LAST_CLASS[0] = n['class']
                    break
            word = join_network(w, nets, ssid, password)
            quick = time.time() - start < 10
            if word == 'ok' or not (word == 'notfound' or (word == 'failed' and quick)):
                return word
            if attempt == 1:
                log('%s: %s, trying again with a fresh scan' % (show(ssid), word))
                sleep(2)
        return word
    finally:
        w.close()


def keep_out_of_snow_leopard(ssid, cls):
    """Snow Leopard's own auto-join misreads WPA2/WPA3 networks, shows its
    user-name box and gets in the way after waking.  Once SnowAir looks after
    such a network, take it out of Snow Leopard's preferred list."""
    if cls != 'mixed' or ssid not in apple_remembered():
        return
    import subprocess
    devnull = open('/dev/null', 'w')
    try:
        subprocess.call(['/usr/sbin/networksetup', '-removepreferredwirelessnetwork',
                         airport_device(), ssid], stdout=devnull, stderr=devnull)
    finally:
        devnull.close()
    log('%s: removed from Snow Leopard\'s own list (SnowAir reconnects it)' % show(ssid))


class Lock(object):
    """One join at a time: the app and the reconnect job never overlap."""

    def __init__(self, wait=True):
        self.wait = wait
        self.f = None

    def __enter__(self):
        import fcntl
        if not os.path.isdir(STORE_DIR):
            os.makedirs(STORE_DIR)
        self.f = open(STORE_DIR + '/lock', 'w')
        try:
            fcntl.flock(self.f, fcntl.LOCK_EX | (0 if self.wait else fcntl.LOCK_NB))
            return True
        except IOError:
            return False

    def __exit__(self, *exc):
        self.f.close()


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

def need_root():
    if os.geteuid() != 0:
        print('error: must run as root')
        sys.exit(1)


def opt(args, name):
    if name in args:
        i = args.index(name)
        if i + 1 < len(args):
            return args[i + 1]
    return None


def cmd_scan():
    w = Wifi()
    try:
        nets = w.scan()
    finally:
        w.close()
    seen = []
    for n in nets:
        if not n['ssid'] or n['ssid'] in seen:
            continue
        seen.append(n['ssid'])
        print('%s\t%d\t%s\t%s\t%s' % (hexs(n['ssid']), n['rssi'], n['class'],
                                      n['channel'], show(n['ssid'])))


def cmd_connect(args):
    """Join once. The password comes from a file that is deleted at once."""
    need_root()
    ssid = unhex(opt(args, '--ssid-hex') or '')
    pw = read_pwfile(args)
    with Lock():
        try:
            word = do_join(ssid, pw)
        except Exception as e:
            log('%s: error %s' % (show(ssid), e))
            word = 'error'
        if word == 'ok' and '--remember' in args:
            remember(ssid, pw)
            install_daemon()
            keep_out_of_snow_leopard(ssid, LAST_CLASS[0])
    print(word)


# ---------------------------------------------------------------------------
# Automatic reconnect: a launchd job that rejoins saved networks after sleep
# or whenever the Mac drops off Wi-Fi.  Runs every 15 s and on network changes;
# when the Mac is online it does one quick check and exits.
# ---------------------------------------------------------------------------

DAEMON_PLIST = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>%s</string>
  <key>ProgramArguments</key>
  <array><string>/usr/bin/python</string><string>-S</string><string>%s</string><string>reconnect</string></array>
  <key>RunAtLoad</key><true/>
  <key>StartInterval</key><integer>10</integer>
  <key>WatchPaths</key><array><string>/var/run/resolv.conf</string></array>
  <key>ThrottleInterval</key><integer>5</integer>
  <key>Nice</key><integer>10</integer>
  <key>LowPriorityIO</key><true/>
</dict>
</plist>
""" % (LABEL, HELPER)


def read_plist(path):
    import plistlib
    try:
        return dict(plistlib.readPlist(path))
    except Exception:
        return {}


def write_plist(path, data, mode):
    import plistlib
    if not os.path.isdir(STORE_DIR):
        os.makedirs(STORE_DIR)
        os.chmod(STORE_DIR, 493)                 # 0755
    tmp = path + '.tmp'
    old = os.umask(0o077)
    try:
        plistlib.writePlist(data, tmp)
    finally:
        os.umask(old)
    os.chmod(tmp, mode)
    os.rename(tmp, path)


def read_pwfile(args):
    pw = b''
    pwfile = opt(args, '--pwfile')
    if pwfile:
        f = open(pwfile, 'rb')
        pw = f.read()
        f.close()
        try:
            os.remove(pwfile)
        except OSError:
            pass
    return pw


def remember(ssid, pw):
    store = read_plist(STORE)
    store[hexs(ssid)] = hexs(pw)
    write_plist(STORE, store, 384)               # 0600


def install_daemon():
    """(Re)install the reconnect job, running a private copy of this file."""
    import shutil
    if not os.path.isdir(STORE_DIR):
        os.makedirs(STORE_DIR)
    src = os.path.abspath(__file__)
    if src.endswith('.pyc'):
        src = src[:-1]
    if os.path.abspath(src) != HELPER:
        shutil.copyfile(src, HELPER)
        os.chmod(HELPER, 420)                    # 0644
    f = open(DAEMON, 'w')
    f.write(DAEMON_PLIST)
    f.close()
    os.chmod(DAEMON, 420)
    os.system('/bin/launchctl unload %s >/dev/null 2>&1; '
              '/bin/launchctl load -w %s' % (DAEMON, DAEMON))
    log('automatic reconnect on')


def uninstall_daemon():
    os.system('/bin/launchctl unload %s >/dev/null 2>&1' % DAEMON)
    for p in (DAEMON, HELPER, STATE):
        if os.path.exists(p):
            os.remove(p)
    log('automatic reconnect off')


def reconnect(status_fn=None, wifi_fn=None, now=None):
    """One launchd run: if offline, join the strongest saved network in range."""
    store = read_plist(STORE)
    if not store:
        return 'nothing saved'
    st = (status_fn or link_status)(airport_device())[0]
    now = now or time.time()
    state = read_plist(STATE)
    if st in ('up', 'off'):
        if state.pop('stuck_since', None) is not None:
            write_plist(STATE, state, 420)
        return st
    if st == 'stuck':
        # associated but no address yet: give DHCP time before interfering
        since = float(state.get('stuck_since') or 0)
        if not since:
            state['stuck_since'] = now
            write_plist(STATE, state, 420)
            return 'waiting'
        if now - since < STUCK_GRACE:
            return 'waiting'
    if state.pop('stuck_since', None) is not None:
        write_plist(STATE, state, 420)
    lock = Lock(wait=False)
    if not lock.__enter__():
        return 'busy'
    try:
        return _reconnect(store, state, now, wifi_fn)
    finally:
        lock.__exit__()


def _reconnect(store, state, now, wifi_fn):
    w = (wifi_fn or Wifi)()
    try:
        nets = w.scan()
        seen = []
        for n in nets:
            h = hexs(n['ssid'])
            if h in store and n['ssid'] not in seen:
                seen.append(n['ssid'])
        for ssid in seen:
            h = hexs(ssid)
            if now - float(state.get(h, 0)) < RETRY_AFTER:
                continue
            if join_network(w, nets, ssid, unhex(store[h])) == 'ok':
                cls = [n['class'] for n in nets if n['ssid'] == ssid][0]
                keep_out_of_snow_leopard(ssid, cls)
                state.pop(h, None)
                write_plist(STATE, state, 420)
                return 'ok'
            state[h] = now
            write_plist(STATE, state, 420)
        return 'nothing joined'
    finally:
        w.close()


def cmd_dump(path):
    """Troubleshooting report. Contains no passwords."""
    lines = ['SnowAir %s report - %s' % (VERSION, time.ctime())]

    def sh(cmd):
        try:
            f = os.popen(cmd + ' 2>&1')
            out = f.read()
            f.close()
            return out if isinstance(out, text_type) else out.decode(
                'utf-8', 'replace')
        except Exception as e:
            return 'ERROR %s' % e

    lines.append(sh('/usr/bin/sw_vers'))
    lines.append(sh('/usr/sbin/sysctl -n hw.model'))
    lines.append(sh(AIRPORT + ' -I'))
    try:
        dev = airport_device()
        lines.append('device %s  link %s  ip %s' % (dev, link_status(dev),
                                                    interface_ip(dev)))
        lines.append('Snow Leopard preferred networks: %r'
                     % ([show(x) for x in apple_remembered()],))
        lines.append('automatic reconnect: %s; saved networks: %r; state: %r' % (
            'on' if os.path.exists(DAEMON) else 'off',
            [show(unhex(k)) for k in read_plist(STORE)], read_plist(STATE)))
        lines.append(sh('/bin/launchctl list ' + LABEL))
    except Exception as e:
        lines.append('ERROR %s' % e)
    try:
        w = Wifi()
        lines.append('interface %s, power %s' % (w.ifname, w.power()))
        try:
            for n in w.scan():
                lines.append('--- %r  rssi %s  ch %s  class %s  akms %s  '
                             'caps %s' % (show(n['ssid']), n['rssi'],
                                          n['channel'], n['class'], n['akms'],
                                          n['caps']))
                if n['ie']:
                    lines.append('IE %s' % hexs(n['ie']))
                    lines.append('IE as WPA2 %s' % hexs(sanitize_ies(n['ie'])))
                lines.append('RSN_IE %r' % (n['rsn_dict'],))
                keys = w.c.to_py(n['ref'])
                if isinstance(keys, dict):
                    lines.append('keys %s' % sorted(keys.keys()))
        finally:
            w.close()
    except Exception as e:
        lines.append('ERROR %s' % e)
    for lp in (LOG + '.old', LOG):
        if os.path.exists(lp):
            try:
                lines.append('--- log %s' % lp)
                lines.extend(open(lp).read().splitlines()[-120:])
            except Exception:
                pass
    out = u'\n'.join([x if isinstance(x, text_type) else
                      x.decode('utf-8', 'replace') for x in lines])
    f = open(path, 'wb')
    f.write(out.encode('utf-8'))
    f.close()
    print('saved')


def main(args):
    c = args[0] if args else ''
    if c == 'scan':
        cmd_scan()
    elif c == 'connect':
        cmd_connect(args)
    elif c == 'dump':
        cmd_dump(opt(args, '--out') or '/tmp/SnowAir report.txt')
    elif c == 'reconnect':
        need_root()
        try:
            reconnect()
        except Exception as e:
            log('reconnect error: %s' % e)
    elif c == 'forget':
        need_root()
        store = read_plist(STORE)
        store.pop(opt(args, '--ssid-hex') or '', None)
        write_plist(STORE, store, 384)
        print('ok')
    elif c == 'auto':
        need_root()
        if opt(args, '--set') == 'off':
            uninstall_daemon()
        else:
            install_daemon()
        print('ok')
    elif c == 'version':
        print(VERSION)
    else:
        print('usage: snowair.py scan | connect --ssid-hex HEX --pwfile FILE [--remember]'
              ' | reconnect | forget --ssid-hex HEX | auto --set on|off | dump --out FILE'
              ' | version')
        sys.exit(2)


if __name__ == '__main__':
    main(sys.argv[1:])
