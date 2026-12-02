"""Draw an illustration of the SnowAir window, styled after Mac OS X 10.6.

Layout follows src/app.py; network names are made up.  It is an
illustration, not a screenshot.

    python3 tools/preview_app.py ICON_128.png OUT.png
"""
import base64
import math
import subprocess
import sys
import tempfile

W, H, TB = 480, 430, 22
FONT = "'Lucida Grande', 'DejaVu Sans', sans-serif"
ROWS = [  # name, security, bars, locked, state
    ('Home', 'WPA2/WPA3 Personal', 3, True, 'current'),
    ('Studio', 'WPA2/WPA3 Personal', 3, True, 'selected'),
    ('Library Guest', 'None', 2, False, ''),
    ('Apartment 4B', 'WPA2 Personal', 2, True, ''),
    ('Neighbour', 'WPA2/WPA3 Personal', 1, True, ''),
    ('Office', 'WPA3 only', 1, True, 'blocked'),
]


def fan(x, y, bars, color):
    cx, cy, out = x + 8, y + 14, []
    for i, r in enumerate((3.6, 6.8, 10.0)):
        a0, a1 = math.radians(-135), math.radians(-45)
        out.append('<path d="M%.2f %.2f A %.1f %.1f 0 0 1 %.2f %.2f" stroke="%s" stroke-opacity="%s" '
                   'stroke-width="1.7" fill="none" stroke-linecap="round"/>'
                   % (cx + r * math.cos(a0), cy + r * math.sin(a0), r, r,
                      cx + r * math.cos(a1), cy + r * math.sin(a1), color, '1' if bars > i else '0.25'))
    out.append('<circle cx="%.1f" cy="%.1f" r="1.3" fill="%s"/>' % (cx, cy, color))
    return ''.join(out)


def lock(x, y, color):
    return ('<rect x="%.1f" y="%.1f" width="8" height="6.5" rx="1" fill="%s"/>'
            '<path d="M%.1f %.1f v-2.3 a2.3 2.3 0 0 1 4.6 0 v2.3" stroke="%s" '
            'stroke-width="1.3" fill="none"/>'
            % (x, y + 6.5, color, x + 1.7, y + 6.5, color))


def light(cx, cy, top, bottom, ring):
    gid = 'tl%d' % cx
    return ('<radialGradient id="%s" cx="50%%" cy="70%%" r="65%%"><stop offset="0" stop-color="%s"/>'
            '<stop offset="1" stop-color="%s"/></radialGradient>'
            '<circle cx="%d" cy="%d" r="6.5" fill="url(#%s)" stroke="%s" stroke-width="0.8"/>'
            '<ellipse cx="%d" cy="%.1f" rx="4" ry="2.4" fill="#fff" opacity="0.75"/>'
            % (gid, top, bottom, cx, cy, gid, ring, cx, cy - 3))


def svg(icon_b64):
    tx, ty, tw, th = 18, TB + 90, W - 36, 270
    rows = []
    for i in range(13):
        y = ty + 17 + i * 19
        if y + 19 > ty + th:
            break
        rows.append('<rect x="%d" y="%d" width="%d" height="19" fill="%s"/>'
                    % (tx + 1, y, tw - 2, '#ffffff' if i % 2 == 0 else '#edf3fe'))
    for i, (name, sec, bars, locked, state) in enumerate(ROWS):
        y = ty + 17 + i * 19
        sel = state == 'selected'
        if sel:
            rows.append('<rect x="%d" y="%d" width="%d" height="19" fill="#3875d7"/>' % (tx + 1, y, tw - 2))
        ink = '#ffffff' if sel else ('#9b9b9b' if state == 'blocked' else '#000000')
        if state == 'current':
            rows.append('<path d="M%d %d l3 3.5 l6 -8" stroke="#000" stroke-width="1.8" fill="none" '
                        'stroke-linecap="round" stroke-linejoin="round"/>' % (tx + 5, y + 10))
        rows.append(fan(tx + 21, y, bars, '#ffffff' if sel else '#3a3a3a'))
        rows.append('<text x="%d" y="%.1f" font-family="%s" font-size="12" fill="%s"%s>%s</text>'
                    % (tx + 46, y + 14, FONT, ink,
                       ' font-weight="bold"' if state == 'current' else '', name))
        if locked:
            rows.append(lock(tx + 268, y + 3.5, '#ffffff' if sel else '#4a4a4a'))
        rows.append('<text x="%d" y="%.1f" font-family="%s" font-size="12" fill="%s">%s</text>'
                    % (tx + 290, y + 14, FONT, '#ffffff' if sel else '#7f7f7f', sec))
    return '''<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"
     width="{OW}" height="{OH}" viewBox="0 0 {OW} {OH}">
<defs>
  <linearGradient id="title" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#e9e9e9"/><stop offset="1" stop-color="#c8c8c8"/></linearGradient>
  <linearGradient id="hdr" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#ffffff"/><stop offset="0.5" stop-color="#f3f3f3"/>
    <stop offset="0.51" stop-color="#e8e8e8"/><stop offset="1" stop-color="#f4f4f4"/></linearGradient>
  <linearGradient id="btn" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#ffffff"/><stop offset="0.5" stop-color="#f1f1f1"/>
    <stop offset="0.51" stop-color="#e2e2e2"/><stop offset="1" stop-color="#fbfbfb"/></linearGradient>
  <linearGradient id="aqua" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#c3e0fd"/><stop offset="0.5" stop-color="#7ab6f4"/>
    <stop offset="0.51" stop-color="#3f8fe9"/><stop offset="1" stop-color="#a8d4fc"/></linearGradient>
  <linearGradient id="tex" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#fdfdfd"/><stop offset="1" stop-color="#d4d4d4"/></linearGradient>
  <filter id="shadow" x="-15%" y="-10%" width="130%" height="135%">
    <feGaussianBlur in="SourceAlpha" stdDeviation="14"/><feOffset dy="12"/>
    <feComponentTransfer><feFuncA type="linear" slope="0.5"/></feComponentTransfer>
    <feMerge><feMergeNode/><feMergeNode in="SourceGraphic"/></feMerge>
  </filter>
  {LIGHTDEFS}
</defs>
<g transform="translate(40 30)" filter="url(#shadow)">
  <rect width="{W}" height="{WH}" rx="5" fill="#ededed"/>
  <path d="M0 5 a5 5 0 0 1 5 -5 h{TW} a5 5 0 0 1 5 5 v17 h-{W} z" fill="url(#title)"/>
  <line x1="0" y1="21.5" x2="{W}" y2="21.5" stroke="#9a9a9a"/>
  <text x="{CX}" y="15.5" text-anchor="middle" font-family="{F}" font-size="13" fill="#2b2b2b">SnowAir</text>

  <image x="18" y="{IY}" width="64" height="64" xlink:href="data:image/png;base64,{ICON}"/>
  <text x="92" y="{T1}" font-family="{F}" font-size="14" font-weight="bold" fill="#000">Wi-Fi Networks</text>
  <text x="92" y="{T2}" font-family="{F}" font-size="11" fill="#808080">{STATUS}</text>
  <rect x="{RX}" y="{RY}" width="66" height="22" rx="3" fill="url(#tex)" stroke="#8c8c8c"/>
  <text x="{RTX}" y="{RTY}" text-anchor="middle"
        font-family="{F}" font-size="11.5" fill="#1a1a1a">Refresh</text>

  <rect x="{TX}" y="{TY}" width="{TWW}" height="{TH}" fill="#fff" stroke="#8e8e8e"/>
  {ROWS}
  <rect x="{TX1}" y="{TY1}" width="{TWW2}" height="16" fill="url(#hdr)"/>
  <line x1="{TX1}" y1="{HY}" x2="{TXR}" y2="{HY}" stroke="#a8a8a8"/>
  <line x1="{L1}" y1="{TY1}" x2="{L1}" y2="{HY}" stroke="#c8c8c8"/>
  <line x1="{L2}" y1="{TY1}" x2="{L2}" y2="{HY}" stroke="#c8c8c8"/>
  <text x="{NX}" y="{HTY}" font-family="{F}" font-size="11" fill="#1a1a1a">Network</text>
  <text x="{SX}" y="{HTY}" font-family="{F}" font-size="11" fill="#1a1a1a">Security</text>

  <rect x="20" y="{BY}" width="86" height="21" rx="10.5" fill="url(#btn)" stroke="#8a8a8a"/>
  <text x="63" y="{BTY}" text-anchor="middle" font-family="{F}" font-size="13" fill="#000">Forget</text>
  <rect x="126" y="{CBY}" width="13" height="13" rx="2.5" fill="url(#aqua)" stroke="#4a7ec0"/>
  <path d="M129 {CK1} l3 3 l5 -7" stroke="#0d2a55" stroke-width="1.8" fill="none"
        stroke-linecap="round" stroke-linejoin="round"/>
  <text x="145" y="{CBT}" font-family="{F}" font-size="12" fill="#000">Reconnect automatically</text>
  <rect x="{JX}" y="{BY}" width="86" height="21" rx="10.5" fill="url(#aqua)" stroke="#3567a8"/>
  <rect x="{JX2}" y="{BY2}" width="76" height="8" rx="4" fill="#fff" opacity="0.5"/>
  <text x="{JTX}" y="{BTY}" text-anchor="middle" font-family="{F}" font-size="13" fill="#000">Join</text>
  {LIGHTS}
</g>
</svg>'''.format(
        OW=W + 80, OH=H + TB + 80, W=W, WH=H + TB, TW=W - 10, CX=W / 2, F=FONT, ICON=icon_b64,
        IY=TB + 14, T1=TB + 40, T2=TB + 61, RX=W - 84, RY=TB + 30, RTX=W - 51, RTY=TB + 45,
        TX=tx, TY=ty, TWW=tw, TH=th, TX1=tx + 1, TY1=ty + 1, TWW2=tw - 2, HY=ty + 17, TXR=tx + tw - 1,
        HTY=ty + 13, NX=tx + 46, SX=tx + 290, L1=tx + 42, L2=tx + 284, ROWS=''.join(rows),
        BY=TB + 389, BTY=TB + 404, BY2=TB + 390, JX=W - 106, JX2=W - 101, JTX=W - 63,
        CBY=TB + 393, CK1=TB + 399, CBT=TB + 404,
        STATUS=u'Connected to \u201cHome\u201d \u2014 reconnects automatically after sleep',
        LIGHTDEFS='', LIGHTS=light(14, 11, '#ff8f85', '#d9382e', '#9c2a22') +
        light(34, 11, '#ffd97a', '#e0a21d', '#9a7213') + light(54, 11, '#a6ec8c', '#4fa83a', '#33762a'))


def main(icon_png, out_png):
    with open(icon_png, 'rb') as f:
        b64 = base64.b64encode(f.read()).decode('ascii')
    with tempfile.NamedTemporaryFile('w', suffix='.svg', delete=False, encoding='utf-8') as f:
        f.write(svg(b64))
    subprocess.check_call(['rsvg-convert', '-z', '2', f.name, '-o', out_png])


if __name__ == '__main__':
    main(*sys.argv[1:3])
