"""Draw an illustration of the SnowAir window for the documentation.

The layout follows src/app.py (positions, columns, buttons, labels); the
network names are made up.  It is an illustration, not a screenshot.

    python3 tools/preview_app.py OUT.png
"""
import base64
import math
import subprocess
import sys
import tempfile

W, H, TB = 480, 430, 22
FONT = "'Lucida Grande', 'Fira Sans', 'DejaVu Sans', sans-serif"
ROWS = [  # name, security, bars, lock, state
    (u'Casa Mia', u'WPA2/WPA3 Personal', 3, True, 'current'),
    (u'Vodafone-A1B2C3', u'WPA2/WPA3 Personal', 2, True, 'selected'),
    (u'FASTWEB-1-K7ZT', u'WPA2 Personal', 2, True, ''),
    (u'Bar Centrale', u'None', 2, False, ''),
    (u'TIM-28745519', u'WPA2/WPA3 Personal', 1, True, ''),
    (u'Ufficio-WPA3', u'WPA3 only', 1, True, 'blocked'),
]


def fan(x, y, bars, color):
    out = []
    cx, cy = x + 8, y + 12.5
    for i, r in enumerate((4.0, 7.4, 10.8)):
        a0, a1 = math.radians(-138), math.radians(-42)
        p = 'M%.2f %.2f A %.1f %.1f 0 0 1 %.2f %.2f' % (cx + r * math.cos(a0), cy + r * math.sin(a0),
                                                        r, r, cx + r * math.cos(a1), cy + r * math.sin(a1))
        out.append('<path d="%s" stroke="%s" stroke-opacity="%s" stroke-width="1.8" fill="none" '
                   'stroke-linecap="round"/>' % (p, color, '1' if bars > i else '0.22'))
    out.append('<circle cx="%.1f" cy="%.1f" r="1.4" fill="%s"/>' % (cx, cy, color))
    return ''.join(out)


def lock(x, y, color):
    return ('<rect x="%.1f" y="%.1f" width="9" height="7" rx="1.2" fill="%s"/>'
            '<path d="M%.1f %.1f v-2.5 a2.6 2.6 0 0 1 5.2 0 v2.5" stroke="%s" stroke-width="1.4" '
            'fill="none"/>' % (x, y + 7, color, x + 1.9, y + 7, color))


def svg(icon_b64):
    top = TB
    rows = []
    tx, ty, tw, th = 18, top + 90, W - 36, 278
    for i in range(int((th - 17) / 20) + 1):
        y = ty + 17 + i * 20
        if y + 20 > ty + th:
            break
        rows.append('<rect x="%d" y="%d" width="%d" height="20" fill="%s"/>'
                    % (tx + 1, y, tw - 2, '#ffffff' if i % 2 == 0 else '#edf3fe'))
    for i, (name, sec, bars, locked, state) in enumerate(ROWS):
        y = ty + 17 + i * 20
        sel = state == 'selected'
        if sel:
            rows.append('<rect x="%d" y="%d" width="%d" height="20" fill="url(#sel)"/>' % (tx + 1, y, tw - 2))
        ink = '#ffffff' if sel else ('#a0a0a0' if state == 'blocked' else '#111111')
        if state == 'current':
            rows.append('<path d="M%d %d l3.5 4 l6.5 -9" stroke="#111" stroke-width="2" fill="none" '
                        'stroke-linecap="round" stroke-linejoin="round"/>' % (tx + 5, y + 10))
        rows.append(fan(tx + 22, y, bars, '#ffffff' if sel else '#444444'))
        rows.append('<text x="%d" y="%d" font-family="%s" font-size="12"%s fill="%s">%s</text>'
                    % (tx + 46, y + 14.5, FONT, ' font-weight="bold"' if state == 'current' else '',
                       ink, name))
        if locked:
            rows.append(lock(tx + 268, y + 4, '#ffffff' if sel else '#555555'))
        rows.append('<text x="%d" y="%d" font-family="%s" font-size="12" fill="%s">%s</text>'
                    % (tx + 290, y + 14.5, FONT, '#ffffff' if sel else '#8a8a8a', sec))
    return u'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"
     width="{OW}" height="{OH}" viewBox="0 0 {OW} {OH}">
<defs>
  <linearGradient id="title" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#e8e8e8"/><stop offset="1" stop-color="#b8b8b8"/></linearGradient>
  <linearGradient id="win" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#ececec"/><stop offset="1" stop-color="#e2e2e2"/></linearGradient>
  <linearGradient id="sel" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#6ea2e6"/><stop offset="1" stop-color="#2f6ccc"/></linearGradient>
  <linearGradient id="hdr" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#e3e3e3"/></linearGradient>
  <linearGradient id="btn" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#ffffff"/><stop offset="0.5" stop-color="#f3f3f3"/>
    <stop offset="0.51" stop-color="#e6e6e6"/><stop offset="1" stop-color="#fafafa"/></linearGradient>
  <linearGradient id="aqua" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#bcdcfb"/><stop offset="0.5" stop-color="#6fb0f2"/>
    <stop offset="0.51" stop-color="#3d8ee8"/><stop offset="1" stop-color="#9ccdfb"/></linearGradient>
  <linearGradient id="tex" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#fbfbfb"/><stop offset="1" stop-color="#cfcfcf"/></linearGradient>
  <filter id="shadow" x="-10%" y="-10%" width="120%" height="130%">
    <feGaussianBlur in="SourceAlpha" stdDeviation="12"/><feOffset dy="10"/>
    <feComponentTransfer><feFuncA type="linear" slope="0.45"/></feComponentTransfer>
    <feMerge><feMergeNode/><feMergeNode in="SourceGraphic"/></feMerge>
  </filter>
</defs>
<g transform="translate(40 30)" filter="url(#shadow)">
  <rect width="{W}" height="{WH}" rx="5" fill="url(#win)"/>
  <path d="M0 5 a5 5 0 0 1 5 -5 h{TW} a5 5 0 0 1 5 5 v17 h-{W} z" fill="url(#title)"/>
  <line x1="0" y1="22.5" x2="{W}" y2="22.5" stroke="#8c8c8c"/>
  <circle cx="15" cy="11" r="6" fill="#ed5f57" stroke="#9e3b35" stroke-width="0.7"/>
  <circle cx="35" cy="11" r="6" fill="#e3b142" stroke="#9a7425" stroke-width="0.7"/>
  <circle cx="55" cy="11" r="6" fill="#64c34b" stroke="#3f8230" stroke-width="0.7"/>
  <text x="{CX}" y="15.5" text-anchor="middle" font-family="{F}" font-size="13" fill="#262626">SnowAir</text>

  <text x="18" y="{T1}" font-family="{F}" font-size="14" font-weight="bold" fill="#111">Wi-Fi Networks</text>
  <text x="18" y="{T2}" font-family="{F}" font-size="11" fill="#808080">Connected to “Casa Mia”</text>
  <rect x="{RX}" y="{RY}" width="64" height="23" rx="4" fill="url(#tex)" stroke="#8a8a8a"/>
  <text x="{RTX}" y="{RTY}" text-anchor="middle" font-family="{F}" font-size="12" fill="#222">Refresh</text>

  <rect x="{TX}" y="{TY}" width="{TWW}" height="{TH}" fill="#fff" stroke="#9a9a9a"/>
  {ROWS}
  <rect x="{TX1}" y="{TY}" width="{TWW2}" height="17" fill="url(#hdr)"/>
  <line x1="{TX}" y1="{HY}" x2="{TXR}" y2="{HY}" stroke="#b5b5b5"/>
  <text x="{NX}" y="{HTY}" font-family="{F}" font-size="11" fill="#222">Network</text>
  <text x="{SX}" y="{HTY}" font-family="{F}" font-size="11" fill="#222">Security</text>
  <line x1="{L1}" y1="{TY}" x2="{L1}" y2="{HY}" stroke="#c8c8c8"/>
  <line x1="{L2}" y1="{TY}" x2="{L2}" y2="{HY}" stroke="#c8c8c8"/>

  <rect x="20" y="{BY}" width="88" height="21" rx="10.5" fill="url(#btn)" stroke="#8d8d8d"/>
  <text x="64" y="{BTY}" text-anchor="middle" font-family="{F}" font-size="13" fill="#222">Forget</text>
  <rect x="{JX}" y="{BY}" width="88" height="21" rx="10.5" fill="url(#aqua)" stroke="#2e5f9f"/>
  <rect x="{JX2}" y="{BY2}" width="80" height="8" rx="4" fill="#fff" opacity="0.45"/>
  <text x="{JTX}" y="{BTY}" text-anchor="middle" font-family="{F}" font-size="13" fill="#0c1f3a">Join</text>
</g>
</svg>'''.format(
        OW=W + 80, OH=H + TB + 80, W=W, WH=H + TB, TW=W - 10, CX=W / 2, F=FONT, ICON=icon_b64,
        IY=top + 14, T1=top + 40, T2=top + 61, RX=W - 84, RY=top + 30, RTX=W - 52, RTY=top + 46,
        TX=tx, TY=ty, TWW=tw, TH=th, TX1=tx + 1, TWW2=tw - 2, HY=ty + 17, TXR=tx + tw, HTY=ty + 12.5,
        NX=tx + 46, SX=tx + 290, L1=tx + 42, L2=tx + 284, ROWS=''.join(rows),
        BY=top + 389, BTY=top + 404, JX=W - 108, JX2=W - 104, BY2=top + 390, JTX=W - 64)


def main(out_png):
    b64 = ''
    with tempfile.NamedTemporaryFile('w', suffix='.svg', delete=False, encoding='utf-8') as f:
        f.write(svg(b64))
    subprocess.check_call(['rsvg-convert', '-z', '2', f.name, '-o', out_png])


if __name__ == '__main__':
    main(sys.argv[1])
