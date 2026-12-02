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
# app.py - the SnowAir window: lists nearby networks and joins them,
# including WPA2/WPA3 "mixed mode" networks that Snow Leopard can't join by
# itself.  Built with the Python 2.6 and PyObjC that ship with Mac OS X 10.6;
# the Wi-Fi work is done by snowair.py.

from __future__ import print_function

import os
import sys
import time
import pipes
import binascii
import tempfile
import subprocess

RES = os.path.dirname(os.path.abspath(__file__))
BUNDLE = os.path.dirname(os.path.dirname(RES))
CORE = os.path.join(RES, 'snowair.py')
sys.path.insert(0, RES)
import snowair as core  # noqa: E402  (lives next to this file)

try:
    import objc
except ImportError:
    sys.path.append('/System/Library/Frameworks/Python.framework/Versions/'
                    '2.6/Extras/lib/python/PyObjC')
    import objc
from Foundation import (NSObject, NSMakeRect, NSTimer, NSThread,  # noqa: E402
                        NSAutoreleasePool)
from AppKit import (NSApplication, NSWindow, NSMenu, NSMenuItem,  # noqa: E402
                    NSImage, NSImageView, NSImageCell, NSTextField,
                    NSSecureTextField, NSButton, NSScrollView, NSTableView,
                    NSTableColumn, NSProgressIndicator, NSFont, NSColor,
                    NSBezierPath, NSAlert, NSWorkspace)
from PyObjCTools import AppHelper  # noqa: E402

# AppKit constants (literal values, so nothing depends on PyObjC metadata)
TITLED, CLOSABLE, MINIATURIZABLE, RESIZABLE = 1, 2, 4, 8
BUFFERED = 2
ROUNDED_BEZEL, TEXTURED_ROUNDED_BEZEL = 1, 11
SPINNING, SMALL_CONTROL = 1, 1
W_SIZABLE, H_SIZABLE = 2, 16
MIN_X, MAX_X, MIN_Y, MAX_Y = 1, 4, 8, 32
NO_BORDER, BEZEL_BORDER = 0, 2
FIRST_BUTTON = 1000

PROJECT_URL = 'https://github.com/cloropiscinafff/SnowAir'

# leftovers of pre-release builds, which ran as a background service
OLD_DAEMON = '/Library/LaunchDaemons/com.snowair.daemon.plist'
OLD_AGENT = '/Library/LaunchAgents/com.snowair.menu.plist'

SECURITY = {
    'mixed': u'WPA2/WPA3 Personal',
    'wpa2': u'WPA2 Personal',
    'wpa': u'WPA Personal',
    'wep': u'WEP',
    'open': u'None',
    'wpa3': u'WPA3 only',
    'pmf': u'WPA2 + required PMF',
    'enterprise': u'WPA2 Enterprise',
    'unsupported': u'Unknown',
}
BLOCKED = ('wpa3', 'pmf', 'enterprise', 'unsupported')
EXPLAIN = {
    'wpa3': u'This router is set to WPA3 only, which Snow Leopard’s Wi-Fi '
            u'driver can’t do.\n\nIn the router’s settings choose '
            u'“WPA2/WPA3” (mixed or transition mode), or turn on a '
            u'WPA2 guest network, and SnowAir will join it.',
    'pmf': u'This router requires Protected Management Frames (802.11w), which '
           u'Snow Leopard’s Wi-Fi driver can’t do.\n\nIn the '
           u'router’s settings set PMF to “optional”.',
    'enterprise': u'This network uses a company login (802.1X). Join it from '
                  u'the AirPort menu in the menu bar.',
    'unsupported': u'This network uses a kind of security SnowAir doesn’t '
                   u'recognise.',
}
RESULT = {
    'notfound': u'The network is no longer in range.',
    'off': u'AirPort is turned off.',
    'failed': u'Check the password and try again.',
    'error': u'Something went wrong. Choose Help › Save Troubleshooting '
             u'Report to see why.',
}


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def enc(s):
    return s if isinstance(s, bytes) else s.encode('utf-8')


def run(args, stdin=None):
    p = subprocess.Popen([enc(a) for a in args], stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE)
    out, err = p.communicate()
    return p.returncode, out, err


def admin(cmd):
    """Run a shell command as root via the standard password dialog.
    -> output, or None if cancelled / failed."""
    rc, out, err = run(['/usr/bin/osascript', '-e', 'on run argv', '-e',
                        'do shell script (item 1 of argv) with administrator '
                        'privileges', '-e', 'end run', cmd])
    if rc != 0:
        return None
    return out.decode('utf-8', 'replace').strip()


# Remembered passwords live in the user's own login keychain
# (service "SnowAir", account = network name in hex).

def kc_get(hx):
    rc, out, err = run(['/usr/bin/security', 'find-generic-password', '-s',
                        'SnowAir', '-a', hx, '-g'])
    if rc != 0:
        return None
    for line in err.splitlines():
        if line.startswith(b'password: '):
            v = line[10:].strip()
            if v.startswith(b'"') and v.endswith(b'"'):
                return v[1:-1]
            if v.startswith(b'0x'):
                try:
                    return binascii.unhexlify(v[2:].split()[0])
                except (TypeError, ValueError):
                    return None
    return None


def kc_set(hx, name, pw):
    run(['/usr/bin/security', 'delete-generic-password', '-s', 'SnowAir',
         '-a', hx])
    run(['/usr/bin/security', 'add-generic-password', '-s', 'SnowAir', '-a',
         hx, '-l', u'SnowAir: ' + name, '-w', pw])


def kc_del(hx):
    run(['/usr/bin/security', 'delete-generic-password', '-s', 'SnowAir',
         '-a', hx])


def fan_image(bars, color):
    """Wi-Fi fan icon: bars 0-3 lit."""
    img = NSImage.alloc().initWithSize_((16.0, 14.0))
    img.lockFocus()
    cx, cy = 8.0, 2.5
    faint = color.colorWithAlphaComponent_(0.22)
    for i, r in enumerate((4.0, 7.4, 10.8)):
        (color if bars > i else faint).set()
        p = NSBezierPath.bezierPath()
        p.appendBezierPathWithArcWithCenter_radius_startAngle_endAngle_(
            (cx, cy), r, 42.0, 138.0)
        p.setLineWidth_(1.8)
        p.setLineCapStyle_(1)
        p.stroke()
    color.set()
    NSBezierPath.bezierPathWithOvalInRect_(((cx - 1.4, cy - 1.4),
                                            (2.8, 2.8))).fill()
    img.unlockFocus()
    return img


def bars_for(rssi):
    if rssi >= -60:
        return 3
    if rssi >= -72:
        return 2
    return 1


def airport_icon():
    for p in ('/Applications/Utilities/AirPort Utility.app',
              '/System/Library/PreferencePanes/Network.prefPane'):
        if os.path.exists(p):
            return NSWorkspace.sharedWorkspace().iconForFile_(p)
    return None


def app_icon():
    """The system's own AirPort icon. Copied into the app on first launch so
    the Finder and Dock show it too (Apple's icon can't ship with SnowAir)."""
    p = os.path.join(RES, 'SnowAir.icns')
    if not os.path.exists(p):
        import glob
        import shutil
        for pat in ('/Applications/Utilities/AirPort Utility.app/Contents/Resources/*.icns',
                    '/System/Library/PreferencePanes/Network.prefPane/Contents/Resources/*.icns'):
            found = [f for f in glob.glob(pat) if 'airport' in f.lower()] or glob.glob(pat)
            if found:
                try:
                    shutil.copyfile(sorted(found)[0], p)
                    os.utime(BUNDLE, None)
                    NSWorkspace.sharedWorkspace().noteFileSystemChanged_(BUNDLE)
                except (IOError, OSError):
                    pass
                break
    if os.path.exists(p):
        img = NSImage.alloc().initWithContentsOfFile_(p)
        if img is not None:
            return img
    return airport_icon()


def label(frame, text, font, color=None):
    t = NSTextField.alloc().initWithFrame_(frame)
    t.setStringValue_(text)
    t.setBezeled_(False)
    t.setDrawsBackground_(False)
    t.setEditable_(False)
    t.setSelectable_(False)
    t.setFont_(font)
    if color is not None:
        t.setTextColor_(color)
    return t


def button(frame, title, target, action, style=ROUNDED_BEZEL):
    b = NSButton.alloc().initWithFrame_(frame)
    b.setBezelStyle_(style)
    b.setTitle_(title)
    b.setTarget_(target)
    b.setAction_(action)
    return b


# ---------------------------------------------------------------------------
# the app
# ---------------------------------------------------------------------------

class SnowAir(NSObject):

    def init(self):
        self = super(SnowAir, self).init()
        if self is None:
            return None
        self.rows = []            # network dicts shown in the table
        self.current = None       # SSID (bytes) we're connected to
        self.power = True
        self.scanning = False
        self.joining = None       # (network, password, from_keychain)
        self.result = None
        self.scan_error = None
        self.saved = set()
        self.kc_cache = {}        # hex -> has a remembered password
        return self

    # ----- setup --------------------------------------------------------
    def applicationDidFinishLaunching_(self, note):
        self.icon = app_icon()
        if self.icon is not None:
            NSApplication.sharedApplication().setApplicationIconImage_(self.icon)
        self.fans = {}
        for b in (1, 2, 3):
            self.fans[b] = fan_image(b, NSColor.darkGrayColor())
        self.lock = NSImage.imageNamed_(u'NSLockLockedTemplate')
        self.check = NSImage.imageNamed_(u'NSMenuOnStateTemplate')
        self.build_menu()
        self.build_window()
        NSApplication.sharedApplication().activateIgnoringOtherApps_(True)
        self.remove_old_service()
        self.refresh_(None)
        self.timer = NSTimer.\
            scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
                20.0, self, 'autoRefresh:', None, True)

    def applicationShouldTerminateAfterLastWindowClosed_(self, app):
        return True

    def build_menu(self):
        main = NSMenu.alloc().init()

        def submenu(title, items):
            it = NSMenuItem.alloc().init()
            m = NSMenu.alloc().initWithTitle_(title)
            for entry in items:
                if entry is None:
                    m.addItem_(NSMenuItem.separatorItem())
                    continue
                t, action, key, target = entry
                mi = m.addItemWithTitle_action_keyEquivalent_(t, action, key)
                if target is not None:
                    mi.setTarget_(target)
            it.setSubmenu_(m)
            main.addItem_(it)

        submenu(u'SnowAir', [
            (u'About SnowAir', 'about:', u'', self),
            None,
            (u'Hide SnowAir', 'hide:', u'h', None),
            (u'Quit SnowAir', 'terminate:', u'q', None)])
        submenu(u'Edit', [
            (u'Cut', 'cut:', u'x', None),
            (u'Copy', 'copy:', u'c', None),
            (u'Paste', 'paste:', u'v', None),
            (u'Select All', 'selectAll:', u'a', None)])
        submenu(u'Network', [
            (u'Join', 'join:', u'', self),
            (u'Forget This Network…', 'forget:', u'', self),
            None,
            (u'Refresh', 'refresh:', u'r', self),
            (u'Turn AirPort On', 'turnOn:', u'', self),
            None,
            (u'Open Network Preferences…', 'openPrefs:', u'', self)])
        submenu(u'Window', [
            (u'Minimize', 'performMiniaturize:', u'm', None),
            (u'Close', 'performClose:', u'w', None)])
        submenu(u'Help', [
            (u'SnowAir Website', 'website:', u'', self),
            None,
            (u'Show Log', 'showLog:', u'', self),
            (u'Save Troubleshooting Report…', 'report:', u'', self)])
        NSApplication.sharedApplication().setMainMenu_(main)

    def build_window(self):
        W, H = 480.0, 430.0
        win = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(0, 0, W, H), TITLED | CLOSABLE | MINIATURIZABLE |
            RESIZABLE, BUFFERED, False)
        win.setTitle_(u'SnowAir')
        win.setMinSize_((420.0, 330.0))
        cv = win.contentView()

        iv = NSImageView.alloc().initWithFrame_(NSMakeRect(18, H - 78, 64, 64))
        if self.icon is not None:
            iv.setImage_(self.icon)
        iv.setAutoresizingMask_(MIN_Y)
        cv.addSubview_(iv)

        self.title = label(NSMakeRect(92, H - 44, W - 200, 20),
                           u'Wi-Fi Networks', NSFont.boldSystemFontOfSize_(14))
        self.title.setAutoresizingMask_(MIN_Y | W_SIZABLE)
        cv.addSubview_(self.title)
        self.status = label(NSMakeRect(92, H - 66, W - 200, 18),
                            u'Looking for networks…',
                            NSFont.systemFontOfSize_(11),
                            NSColor.disabledControlTextColor())
        self.status.setAutoresizingMask_(MIN_Y | W_SIZABLE)
        cv.addSubview_(self.status)

        self.spinner = NSProgressIndicator.alloc().initWithFrame_(
            NSMakeRect(W - 106, H - 50, 16, 16))
        self.spinner.setStyle_(SPINNING)
        self.spinner.setControlSize_(SMALL_CONTROL)
        self.spinner.setDisplayedWhenStopped_(False)
        self.spinner.setAutoresizingMask_(MIN_X | MIN_Y)
        cv.addSubview_(self.spinner)

        self.refreshButton = button(NSMakeRect(W - 84, H - 56, 66, 28),
                                    u'Refresh', self, 'refresh:',
                                    TEXTURED_ROUNDED_BEZEL)
        self.refreshButton.setAutoresizingMask_(MIN_X | MIN_Y)
        cv.addSubview_(self.refreshButton)

        sv = NSScrollView.alloc().initWithFrame_(
            NSMakeRect(18, 62, W - 36, H - 152))
        sv.setHasVerticalScroller_(True)
        sv.setBorderType_(BEZEL_BORDER)
        sv.setAutoresizingMask_(W_SIZABLE | H_SIZABLE)
        tv = NSTableView.alloc().initWithFrame_(sv.contentView().bounds())
        tv.setUsesAlternatingRowBackgroundColors_(True)
        tv.setRowHeight_(20.0)
        tv.setAllowsEmptySelection_(True)
        tv.setAllowsMultipleSelection_(False)
        tv.setColumnAutoresizingStyle_(4)   # last column fills
        for ident, title, width, image in (
                ('check', u'', 18, True),
                ('signal', u'', 24, True),
                ('name', u'Network', 220, False),
                ('lock', u'', 18, True),
                ('security', u'Security', 150, False)):
            col = NSTableColumn.alloc().initWithIdentifier_(ident)
            col.headerCell().setStringValue_(title)
            col.setWidth_(width)
            col.setEditable_(False)
            if image:
                col.setDataCell_(NSImageCell.alloc().init())
                col.setResizingMask_(0)
                col.setMinWidth_(width)
                col.setMaxWidth_(width)
            tv.addTableColumn_(col)
        tv.setDataSource_(self)
        tv.setDelegate_(self)
        tv.setTarget_(self)
        tv.setDoubleAction_('join:')
        sv.setDocumentView_(tv)
        cv.addSubview_(sv)
        self.table = tv

        self.forgetButton = button(NSMakeRect(14, 14, 100, 32), u'Forget',
                                   self, 'forget:')
        self.forgetButton.setAutoresizingMask_(MAX_X | MAX_Y)
        cv.addSubview_(self.forgetButton)
        self.joinButton = button(NSMakeRect(W - 114, 14, 100, 32), u'Join',
                                 self, 'join:')
        self.joinButton.setKeyEquivalent_(u'\r')
        self.joinButton.setAutoresizingMask_(MIN_X | MAX_Y)
        cv.addSubview_(self.joinButton)
        self.autoBox = NSButton.alloc().initWithFrame_(NSMakeRect(124, 20, 210, 20))
        self.autoBox.setButtonType_(3)                    # checkbox
        self.autoBox.setTitle_(u'Reconnect automatically')
        self.autoBox.setFont_(NSFont.systemFontOfSize_(12))
        self.autoBox.setTarget_(self)
        self.autoBox.setAction_('toggleAuto:')
        self.autoBox.setState_(1 if self.auto_wanted() else 0)
        self.autoBox.setAutoresizingMask_(MAX_X | MAX_Y)
        cv.addSubview_(self.autoBox)
        self.powerButton = button(NSMakeRect(W - 254, 14, 140, 32),
                                  u'Turn AirPort On', self, 'turnOn:')
        self.powerButton.setAutoresizingMask_(MIN_X | MAX_Y)
        self.powerButton.setHidden_(True)
        cv.addSubview_(self.powerButton)

        win.center()
        win.setFrameAutosaveName_(u'SnowAirMain')
        win.makeKeyAndOrderFront_(None)
        self.window = win
        self.update_buttons()

    # ----- automatic reconnect ----------------------------------------
    def auto_wanted(self):
        from Foundation import NSUserDefaults
        d = NSUserDefaults.standardUserDefaults()
        v = d.objectForKey_(u'AutoReconnect')
        return True if v is None else bool(v)

    def auto_on(self):
        return os.path.exists(core.DAEMON)

    def toggleAuto_(self, sender):
        from Foundation import NSUserDefaults
        want = bool(self.autoBox.state())
        out = admin('/usr/bin/python %s auto --set %s'
                    % (pipes.quote(CORE), 'on' if want else 'off'))
        if out is None:                                   # cancelled
            self.autoBox.setState_(0 if want else 1)
            return
        NSUserDefaults.standardUserDefaults().setBool_forKey_(want, u'AutoReconnect')
        self.update_status()
        if want and self.current:
            self.alert(u'Automatic reconnect is on',
                       u'Click Join once more on the networks you use, so SnowAir '
                       u'can reconnect to them after sleep.')

    # ----- table --------------------------------------------------------
    def numberOfRowsInTableView_(self, tv):
        return len(self.rows)

    def tableView_objectValueForTableColumn_row_(self, tv, col, row):
        if row < 0 or row >= len(self.rows):
            return None
        n = self.rows[row]
        ident = col.identifier()
        if ident == 'check':
            return self.check if n['ssid'] == self.current else None
        if ident == 'signal':
            return self.fans[bars_for(n['rssi'])]
        if ident == 'name':
            return n['name']
        if ident == 'lock':
            return self.lock if n['class'] != 'open' else None
        if ident == 'security':
            return SECURITY.get(n['class'], n['class'])
        return None

    def tableView_willDisplayCell_forTableColumn_row_(self, tv, cell, col,
                                                      row):
        if col.identifier() in ('name', 'security') and 0 <= row < len(
                self.rows):
            blocked = self.rows[row]['class'] in BLOCKED
            selected = tv.selectedRow() == row
            if selected:
                cell.setTextColor_(NSColor.selectedControlTextColor())
            elif blocked or col.identifier() == 'security':
                cell.setTextColor_(NSColor.disabledControlTextColor())
            else:
                cell.setTextColor_(NSColor.controlTextColor())
            if col.identifier() == 'name' and self.rows[row]['ssid'] == \
                    self.current:
                cell.setFont_(NSFont.boldSystemFontOfSize_(12))
            else:
                cell.setFont_(NSFont.systemFontOfSize_(12))

    def tableViewSelectionDidChange_(self, note):
        self.update_buttons()

    def selected(self):
        r = self.table.selectedRow()
        if 0 <= r < len(self.rows):
            return self.rows[r]
        return None

    def update_buttons(self):
        n = self.selected()
        busy = self.joining is not None
        self.joinButton.setEnabled_(bool(n) and not busy and self.power
                                    and n['ssid'] != self.current)
        self.forgetButton.setEnabled_(bool(n) and not busy and (
            n['hex'] in self.saved))
        self.refreshButton.setEnabled_(not busy and self.power)
        self.powerButton.setHidden_(self.power)
        if busy or self.scanning:
            self.spinner.startAnimation_(None)
        else:
            self.spinner.stopAnimation_(None)

    def validateMenuItem_(self, item):
        a = item.action()
        n = self.selected()
        if a == 'join:':
            return bool(n) and self.joining is None and self.power
        if a == 'forget:':
            return bool(n) and n['hex'] in self.saved
        if a == 'turnOn:':
            return not self.power
        return True

    # ----- scanning -----------------------------------------------------
    def autoRefresh_(self, timer):
        if self.window.isVisible() and not self.window.isMiniaturized():
            self.refresh_(None)

    def refresh_(self, sender):
        if self.scanning or self.joining is not None:
            return
        self.scanning = True
        self.update_buttons()
        NSThread.detachNewThreadSelector_toTarget_withObject_(
            'scanWorker:', self, None)

    def scanWorker_(self, _):
        pool = NSAutoreleasePool.alloc().init()
        rows, err, power, cur = None, None, True, None
        try:
            power, cur, rssi = core.airport_info()
            if power:
                w = core.Wifi()
                try:
                    found = w.scan()
                finally:
                    w.close()
                rows, seen = [], []
                for n in found:
                    if not n['ssid'] or n['ssid'] in seen:
                        continue
                    seen.append(n['ssid'])
                    h = core.hexs(n['ssid'])
                    if h not in self.kc_cache:
                        self.kc_cache[h] = kc_get(h) is not None
                    rows.append({'ssid': n['ssid'], 'hex': h,
                                 'name': core.show(n['ssid']),
                                 'class': n['class'], 'rssi': n['rssi'],
                                 'saved': self.kc_cache[h]})
            else:
                rows = []
        except Exception as e:
            err = str(e)
        self.scan_result = (rows, err, power, cur)
        self.performSelectorOnMainThread_withObject_waitUntilDone_(
            'scanDone:', None, False)
        del pool

    def scanDone_(self, _):
        rows, err, power, cur = self.scan_result
        self.scanning = False
        self.power = power
        self.current = cur
        if rows is not None:
            self.saved = set([n['hex'] for n in rows if n['saved']])
            keep = self.selected()
            rows.sort(key=lambda n: (n['ssid'] != cur, -n['rssi']))
            self.rows = rows
            self.table.reloadData()
            if keep is not None:
                for i, n in enumerate(rows):
                    if n['ssid'] == keep['ssid']:
                        self.table.selectRowIndexes_byExtendingSelection_(
                            self.index_set(i), False)
        self.update_status(err)
        self.update_buttons()

    def index_set(self, i):
        from Foundation import NSIndexSet
        return NSIndexSet.indexSetWithIndex_(i)

    def update_status(self, err=None):
        if self.joining is not None:
            self.status.setStringValue_(u'Joining “%s”…'
                                        % self.joining[0]['name'])
        elif not self.power:
            self.status.setStringValue_(u'AirPort is turned off.')
        elif err:
            if isinstance(err, bytes):
                err = err.decode('utf-8', 'replace')
            self.status.setStringValue_(u'Couldn’t look for networks: '
                                        + err)
        elif self.current:
            self.status.setStringValue_(u'Connected to “%s”%s'
                                        % (core.show(self.current),
                                           u' — reconnects automatically after sleep'
                                           if self.auto_on() else u''))
        else:
            self.status.setStringValue_(u'Not connected — %d network%s '
                                        u'found' % (len(self.rows),
                                                    u'' if len(self.rows) == 1
                                                    else u's'))

    # ----- dialogs ------------------------------------------------------
    def alert(self, title, text):
        a = NSAlert.alloc().init()
        a.setMessageText_(title)
        a.setInformativeText_(text)
        if self.icon is not None:
            a.setIcon_(self.icon)
        a.addButtonWithTitle_(u'OK')
        a.runModal()

    def ask_password(self, n, wrong=False):
        a = NSAlert.alloc().init()
        if wrong:
            a.setMessageText_(u'Couldn’t join “%s”.' % n['name'])
            a.setInformativeText_(u'Check the password and try again.')
        else:
            a.setMessageText_(u'The network “%s” requires a '
                              u'password.' % n['name'])
            a.setInformativeText_(u'Security: %s' %
                                  SECURITY.get(n['class'], n['class']))
        if self.icon is not None:
            a.setIcon_(self.icon)
        a.addButtonWithTitle_(u'Join')
        a.addButtonWithTitle_(u'Cancel')
        field = NSSecureTextField.alloc().initWithFrame_(
            NSMakeRect(0, 0, 260, 22))
        a.setAccessoryView_(field)
        a.window().setInitialFirstResponder_(field)
        while True:
            if a.runModal() != FIRST_BUTTON:
                return None
            pw = field.stringValue() or u''
            if len(pw) == 64 or 8 <= len(pw) <= 63:
                return pw.encode('utf-8')
            a.setMessageText_(u'The password must be 8 to 63 characters.')

    # ----- joining ------------------------------------------------------
    def join_(self, sender):
        n = self.selected()
        if n is None or self.joining is not None or not self.power:
            return
        if n['class'] in BLOCKED:
            self.alert(u'Can’t join “%s”' % n['name'],
                       EXPLAIN[n['class']])
            return
        if n['class'] == 'open':
            self.start_join(n, b'', False)
            return
        pw = kc_get(n['hex'])
        if pw is not None:
            self.start_join(n, pw, True)
            return
        pw = self.ask_password(n)
        if pw is not None:
            self.start_join(n, pw, False)

    def start_join(self, n, pw, from_keychain):
        self.joining = (n, pw, from_keychain)
        self.update_status()
        self.update_buttons()
        NSThread.detachNewThreadSelector_toTarget_withObject_(
            'joinWorker:', self, None)

    def joinWorker_(self, _):
        pool = NSAutoreleasePool.alloc().init()
        n, pw, _k = self.joining
        word = 'error'
        path = None
        try:
            fd, path = tempfile.mkstemp(prefix='snowair')
            os.write(fd, pw)
            os.close(fd)
            out = admin('/usr/bin/python %s connect --ssid-hex %s --pwfile %s%s'
                        % (pipes.quote(CORE), n['hex'], pipes.quote(path),
                           ' --remember' if self.auto_wanted() else ''))
            if out is None:
                word = 'cancelled'
            elif out:
                word = out.splitlines()[-1].strip()
        except Exception as e:
            core.sys.stderr.write('join: %s\n' % e)
        if path and os.path.exists(path):
            os.remove(path)
        self.result = word
        self.performSelectorOnMainThread_withObject_waitUntilDone_(
            'joinDone:', None, False)
        del pool

    def joinDone_(self, _):
        n, pw, from_keychain = self.joining
        self.joining = None
        word = self.result
        if word == 'ok':
            if n['class'] != 'open':
                kc_set(n['hex'], n['name'], pw)
                self.saved.add(n['hex'])
                self.kc_cache[n['hex']] = True
            self.current = n['ssid']
            self.table.reloadData()
        self.update_status()
        self.update_buttons()
        self.refresh_(None)
        if word in ('ok', 'cancelled'):
            return
        if word == 'failed':
            pw = self.ask_password(n, wrong=True)
            if pw is not None:
                self.start_join(n, pw, False)
            return
        if word in EXPLAIN:
            self.alert(u'Can’t join “%s”' % n['name'],
                       EXPLAIN[word])
        else:
            self.alert(u'Couldn’t join “%s”' % n['name'],
                       RESULT.get(word, RESULT['error']))

    # ----- other actions ------------------------------------------------
    def forget_(self, sender):
        n = self.selected()
        if n is None:
            return
        a = NSAlert.alloc().init()
        a.setMessageText_(u'Forget “%s”?' % n['name'])
        a.setInformativeText_(u'SnowAir will no longer remember its password.')
        if self.icon is not None:
            a.setIcon_(self.icon)
        a.addButtonWithTitle_(u'Forget')
        a.addButtonWithTitle_(u'Cancel')
        if a.runModal() != FIRST_BUTTON:
            return
        kc_del(n['hex'])
        self.saved.discard(n['hex'])
        self.kc_cache[n['hex']] = False
        cmd = '/usr/bin/python %s forget --ssid-hex %s' % (pipes.quote(CORE), n['hex'])
        if n['ssid'] in core.apple_remembered():
            cmd += ('; /usr/sbin/networksetup -removepreferredwirelessnetwork %s %s'
                    % (core.airport_device(), pipes.quote(n['name'])))
        admin(cmd)
        self.update_buttons()

    def turnOn_(self, sender):
        admin('/usr/sbin/networksetup -setairportpower %s on'
              % core.airport_device())
        self.refresh_(None)

    def about_(self, sender):
        from Foundation import NSAttributedString
        credits = NSAttributedString.alloc().initWithString_(
            u'Joins WPA2/WPA3 networks that Snow Leopard can’t.\n\n'
            u'Free software under the GNU GPL v3.\n' + PROJECT_URL)
        app = NSApplication.sharedApplication()
        app.activateIgnoringOtherApps_(True)
        opts = {u'ApplicationName': u'SnowAir',
                u'Version': core.VERSION,
                u'ApplicationVersion': u'Version ' + core.VERSION,
                u'Copyright': u'© 2026 The SnowAir contributors',
                u'Credits': credits}
        if self.icon is not None:
            opts[u'ApplicationIcon'] = self.icon
        app.orderFrontStandardAboutPanelWithOptions_(opts)

    def showLog_(self, sender):
        """Open SnowAir's log in Console: every join, reconnect and error."""
        if os.path.exists(core.LOG):
            run(['/usr/bin/open', '-a', 'Console', core.LOG])
        else:
            self.alert(u'Nothing logged yet',
                       u'SnowAir writes a line here each time it joins or reconnects.')

    def website_(self, sender):
        from Foundation import NSURL
        NSWorkspace.sharedWorkspace().openURL_(
            NSURL.URLWithString_(PROJECT_URL))

    def openPrefs_(self, sender):
        NSWorkspace.sharedWorkspace().openFile_(
            u'/System/Library/PreferencePanes/Network.prefPane')

    def report_(self, sender):
        path = os.path.expanduser('~/Desktop/SnowAir report.txt')
        admin('/usr/bin/python %s dump --out %s; chown %d %s'
              % (pipes.quote(CORE), pipes.quote(path), os.getuid(),
                 pipes.quote(path)))
        if os.path.exists(path):
            self.alert(u'Report saved',
                       u'“SnowAir report.txt” is on your Desktop. '
                       u'It contains no passwords.')

    def remove_old_service(self):
        """Earlier SnowAir builds ran in the background; offer to remove."""
        if not (os.path.exists(OLD_DAEMON) or os.path.exists(OLD_AGENT)):
            return
        a = NSAlert.alloc().init()
        a.setMessageText_(u'Remove the old SnowAir background service?')
        a.setInformativeText_(u'SnowAir is now a regular app, so the '
                              u'background service from the earlier version '
                              u'isn’t needed any more.')
        if self.icon is not None:
            a.setIcon_(self.icon)
        a.addButtonWithTitle_(u'Remove')
        a.addButtonWithTitle_(u'Not Now')
        if a.runModal() != FIRST_BUTTON:
            return
        admin('launchctl unload %s 2>/dev/null; rm -f %s %s; '
              'rm -rf /Library/SnowAir; rm -f /var/log/snowair.log.old; true'
              % (OLD_DAEMON, OLD_DAEMON, OLD_AGENT))
        run(['/bin/launchctl', 'remove', 'com.snowair.menu'])


def main():
    app = NSApplication.sharedApplication()
    delegate = SnowAir.alloc().init()
    app.setDelegate_(delegate)
    AppHelper.runEventLoop()


if __name__ == '__main__':
    main()
