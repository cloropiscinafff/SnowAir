"""SnowAir icon: a white disc with soft interior shading and a blue snowflake.

svg(True) is the detailed drawing (48 px and up); svg(False) is bolder for 16/32 px.
"""
import math


def flake(cx, cy, r, detail):
    d = []
    for k in range(6):
        a = math.radians(-90 + 60 * k)
        ux, uy = math.cos(a), math.sin(a)
        d.append('M%.1f %.1f L%.1f %.1f' % (cx, cy, cx + r * ux, cy + r * uy))
        for t, L in ((0.46, 0.28), (0.72, 0.2)) if detail else ((0.55, 0.3),):
            bx, by = cx + r * t * ux, cy + r * t * uy
            for s in (-1, 1):
                b = a + s * math.radians(58)
                d.append('M%.1f %.1f L%.1f %.1f' % (bx, by, bx + r * L * math.cos(b),
                                                    by + r * L * math.sin(b)))
    return ' '.join(d)


def svg(detail=True):
    return '''<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512">
<defs>
  <radialGradient id="disc" cx="50%%" cy="45%%" r="55%%">
    <stop offset="0" stop-color="#ffffff"/>
    <stop offset="0.7" stop-color="#f6f7f9"/>
    <stop offset="1" stop-color="#dfe3e8"/>
  </radialGradient>
  <linearGradient id="blue" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#6cc4fb"/>
    <stop offset="1" stop-color="#1b7ee0"/>
  </linearGradient>
</defs>
<circle cx="256" cy="256" r="240" fill="url(#disc)" stroke="#c9ced5" stroke-width="%s"/>
<path d="%s" stroke="url(#blue)" stroke-width="%s" stroke-linecap="round" fill="none"/>
</svg>''' % ('4' if detail else '10', flake(256, 256, 150 if detail else 165, detail),
             '22' if detail else '40')
