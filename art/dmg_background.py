"""Background artwork for the SnowAir disk-image window (640 x 400 points).

Frosted, snowy backdrop with an embossed title, a glossy Aqua arrow from the
app (left) to the Applications folder (right) and short instructions.
Icon centres used by tools/build_dmg.py: app (160, 205), Applications (480, 205).

    python3 art/dmg_background.py out.svg
"""
import math
import random
import sys

W, H = 640, 400
APP, APPS = (160, 205), (480, 205)
FONT = "'Lucida Grande', 'Fira Sans', 'DejaVu Sans', sans-serif"


def flake(cx, cy, r, rot, width, opacity):
    d = []
    for k in range(6):
        a = math.radians(rot + 60 * k)
        ux, uy = math.cos(a), math.sin(a)
        d.append('M%.1f %.1f L%.1f %.1f' % (cx, cy, cx + r * ux, cy + r * uy))
        for t, L in ((0.45, 0.3), (0.72, 0.22)):
            bx, by = cx + r * t * ux, cy + r * t * uy
            for s in (-1, 1):
                b = a + s * math.radians(58)
                d.append('M%.1f %.1f L%.1f %.1f' % (bx, by, bx + r * L * math.cos(b),
                                                    by + r * L * math.sin(b)))
    return ('<path d="%s" stroke="#ffffff" stroke-width="%.1f" stroke-linecap="round" '
            'fill="none" opacity="%.2f"/>' % (' '.join(d), width, opacity))


def svg():
    random.seed(3)
    flakes = [flake(58, 52, 46, 8, 7, 0.55), flake(590, 350, 64, 20, 9, 0.5),
              flake(600, 58, 26, 0, 4, 0.45), flake(36, 360, 30, 14, 5, 0.45),
              flake(330, 372, 16, 5, 3, 0.4)]
    snow = []
    for _ in range(90):
        x, y = random.uniform(0, W), random.uniform(0, H)
        r = random.choice([1.2, 1.5, 2, 2.5, 3])
        snow.append('<circle cx="%.0f" cy="%.0f" r="%.1f" fill="#fff" opacity="%.2f"/>'
                    % (x, y, r, random.uniform(0.5, 0.95)))
    # arrow between the icons: a gentle arc with a glossy Aqua fill
    x0, x1, y = APP[0] + 92, APPS[0] - 96, APP[1] - 8
    arrow = ('M{x0} {y1} C {c1x} {c1y}, {c2x} {c1y}, {hx} {y1} L {hx} {hy0} L {x1} {ytip} '
             'L {hx} {hy1} L {hx} {y2} C {c2x} {c2y}, {c1x} {c2y}, {x0} {y2} Z').format(
        x0=x0, x1=x1, y1=y - 6, y2=y + 8, hx=x1 - 30, hy0=y - 22, hy1=y + 24,
        ytip=y + 1, c1x=x0 + 40, c2x=x1 - 70, c1y=y - 30, c2y=y - 16)
    return '''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<defs>
  <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#f7fbfe"/>
    <stop offset="0.55" stop-color="#e9f2f9"/>
    <stop offset="1" stop-color="#d3e3f0"/>
  </linearGradient>
  <radialGradient id="vignette" cx="50%" cy="45%" r="75%">
    <stop offset="0.6" stop-color="#5a7896" stop-opacity="0"/>
    <stop offset="1" stop-color="#5a7896" stop-opacity="0.22"/>
  </radialGradient>
  <linearGradient id="arrowFill" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#8fd3ff"/>
    <stop offset="0.5" stop-color="#3d9cf0"/>
    <stop offset="1" stop-color="#1663c7"/>
  </linearGradient>
  <linearGradient id="arrowGloss" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#fff" stop-opacity="0.9"/>
    <stop offset="1" stop-color="#fff" stop-opacity="0.05"/>
  </linearGradient>
  <linearGradient id="well" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#c7d8e6" stop-opacity="0.55"/>
    <stop offset="1" stop-color="#ffffff" stop-opacity="0.35"/>
  </linearGradient>
  <filter id="frost" x="0" y="0" width="100%" height="100%">
    <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed="9" result="n"/>
    <feColorMatrix in="n" type="matrix" values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 0.9 -0.42"/>
  </filter>
  <mask id="topHalf"><rect x="0" y="0" width="{W}" height="{gy}" fill="#fff"/></mask>
  <filter id="soft"><feGaussianBlur stdDeviation="2.5"/></filter>
  <filter id="shadow" x="-20%" y="-40%" width="140%" height="180%">
    <feGaussianBlur in="SourceAlpha" stdDeviation="3"/>
    <feOffset dy="3" result="s"/>
    <feComponentTransfer in="s" result="s2"><feFuncA type="linear" slope="0.35"/></feComponentTransfer>
    <feMerge><feMergeNode in="s2"/><feMergeNode in="SourceGraphic"/></feMerge>
  </filter>
</defs>
<rect width="{W}" height="{H}" fill="url(#bg)"/>
<rect width="{W}" height="{H}" filter="url(#frost)" opacity="0.5"/>
{flakes}
{snow}
<rect width="{W}" height="{H}" fill="url(#vignette)"/>

<!-- embossed title -->
<text x="320" y="73" text-anchor="middle" font-family="{FONT}" font-size="38" font-weight="600"
      fill="#ffffff" opacity="0.9">SnowAir</text>
<text x="320" y="71" text-anchor="middle" font-family="{FONT}" font-size="38" font-weight="600"
      fill="#3b5670">SnowAir</text>
<text x="320" y="99" text-anchor="middle" font-family="{FONT}" font-size="13.5"
      fill="#ffffff">Wi-Fi for Mac OS X Snow Leopard</text>
<text x="320" y="98" text-anchor="middle" font-family="{FONT}" font-size="13.5"
      fill="#6a8299">Wi-Fi for Mac OS X Snow Leopard</text>

<!-- soft wells under the two icons -->
<ellipse cx="{ax}" cy="{wy}" rx="82" ry="14" fill="#6d8aa6" opacity="0.18" filter="url(#soft)"/>
<ellipse cx="{bx}" cy="{wy}" rx="82" ry="14" fill="#6d8aa6" opacity="0.18" filter="url(#soft)"/>

<!-- glossy arrow -->
<g filter="url(#shadow)">
  <path d="{arrow}" fill="url(#arrowFill)" stroke="#0f4f9e" stroke-width="1.5" stroke-linejoin="round"/>
  <path d="{arrow}" fill="url(#arrowGloss)" opacity="0.7" mask="url(#topHalf)"/>
</g>

<!-- instructions -->
<text x="320" y="347" text-anchor="middle" font-family="{FONT}" font-size="14.5" font-weight="600"
      fill="#ffffff">Drag SnowAir to your Applications folder</text>
<text x="320" y="346" text-anchor="middle" font-family="{FONT}" font-size="14.5" font-weight="600"
      fill="#3b5670">Drag SnowAir to your Applications folder</text>
<text x="320" y="369" text-anchor="middle" font-family="{FONT}" font-size="11.5"
      fill="#7189a0">Then open it, pick a network and click Join.</text>
</svg>'''.format(W=W, H=H, FONT=FONT, flakes='\n'.join(flakes), snow='\n'.join(snow),
                 ax=APP[0], bx=APPS[0], wy=APP[1] + 62, arrow=arrow, gy=y - 6)


if __name__ == '__main__':
    open(sys.argv[1] if len(sys.argv) > 1 else 'background.svg', 'w').write(svg())
