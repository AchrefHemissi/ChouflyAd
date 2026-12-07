"""Draws the README banner (dark and light) with Readex Pro turned into shapes, so GitHub shows the real font
(an SVG shown as an image can't load a web font).

    pip install fonttools
    # Readex Pro (SIL Open Font License): https://fonts.google.com/specimen/Readex+Pro
    python docs/assets/make_banner.py ReadexPro.ttf docs/assets

The texts and colors are in banner() below; see docs/assets/README.md for the brand colors."""
import math
import sys
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

FONT, OUT = Path(sys.argv[1]), Path(sys.argv[2])
_cache = {}


def font(weight):
    if weight not in _cache:
        _cache[weight] = instantiateVariableFont(TTFont(FONT), {"wght": weight, "HEXP": 0})
    return _cache[weight]


def text(s, weight, size, x, y, fill, tracking=0.0):
    """(svg <path>, width) for `s` with its baseline at y, starting at x. tracking in em."""
    f = font(weight)
    upm = f["head"].unitsPerEm
    scale = size / upm
    cmap, gs, hmtx = f.getBestCmap(), f.getGlyphSet(), f["hmtx"]
    pen = SVGPathPen(gs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
    cx = 0.0
    for ch in s:
        g = cmap.get(ord(ch))
        if g is None:
            continue
        tp = TransformPen(pen, (scale, 0, 0, -scale, x + cx, y))
        gs[g].draw(tp)
        cx += hmtx[g][0] * scale + tracking * size
    cx -= tracking * size
    return f'<path fill="{fill}" d="{pen.getCommands()}"/>', cx


def width(s, weight, size, tracking=0.0):
    return text(s, weight, size, 0, 0, "#000", tracking)[1]


def star(cx, cy, r):
    """The 8-pointed star of Tunisian zellige tiles."""
    pts = []
    for k in range(16):
        a = math.pi / 8 * k - math.pi / 2
        rr = r if k % 2 == 0 else r * 0.62
        pts.append(f"{cx + rr * math.cos(a):.1f},{cy + rr * math.sin(a):.1f}")
    return f'<polygon points="{" ".join(pts)}"/>'


def banner(theme):
    W, H = 1280, 380
    if theme == "dark":
        bg, ink, muted, eye1, pupil = "#0F1011", "#F6F7F2", "#A9ADB0", "#F6F7F2", "#0F1011"
        pill_bg, pill_ink, tiles = "#14302C", "#1FC7B0", "#1FC7B0"
    else:
        bg, ink, muted, eye1, pupil = "#F6F7F2", "#0F1011", "#5C6157", "#0F1011", "#F6F7F2"
        pill_bg, pill_ink, tiles = "#E2F5F1", "#12917F", "#12917F"
    zellige = "#1FC7B0"

    # the wordmark row: logo + "choufly" + "Ad"
    size = 88
    w1, w2 = width("choufly", 400, size, -0.02), width("Ad", 600, size, -0.02)
    logo_h = 92
    logo_w = logo_h * 108 / 60
    gap = 26
    row_w = logo_w + gap + w1 + w2
    x0 = (W - row_w) / 2
    base = 168
    s = logo_h / 60                                  # the logo's viewBox is "6 30 108 60"
    lx, ly = x0, base - 30 - logo_h / 2              # eyes centred on the letters' middle
    logo = (f'<g transform="translate({lx:.1f} {ly:.1f}) scale({s:.4f}) translate(-6 -30)">'
            f'<circle cx="33" cy="60" r="23" fill="{eye1}"/><circle cx="87" cy="60" r="23" fill="{zellige}"/>'
            f'<circle cx="40" cy="55" r="10" fill="{pupil}"/>'
            f'<path d="M89 47v18l13-9z" fill="#0F1011" stroke="#0F1011" stroke-width="2" stroke-linejoin="round"/></g>')
    tx = x0 + logo_w + gap
    p1, _ = text("choufly", 400, size, tx, base, ink, -0.02)
    p2, _ = text("Ad", 600, size, tx + w1, base, ink, -0.02)

    # tagline
    tag = "Video ads that talk like your customers"
    ts = 36
    tw = width(tag, 300, ts)
    pt, _ = text(tag, 300, ts, (W - tw) / 2, 240, muted)

    # the pill
    pill = "Tunisian Derja  ·  TikTok  ·  Instagram  ·  Facebook"
    ps = 19
    pw = width(pill, 500, ps, 0.02)
    padx = 22
    bw, bh = pw + 2 * padx, 42
    bx, by = (W - bw) / 2, 284
    pp, _ = text(pill, 500, ps, bx + padx, by + 28, pill_ink, 0.02)

    # zellige stars, fading in from the sides: one tile, repeated (offset every other row)
    step = 56
    tile = (star(0, 0, 17) + star(step, 0, 17) + star(step / 2, step, 17)
            + star(0, 2 * step, 17) + star(step, 2 * step, 17))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="chouflyAd: Video ads that talk like your customers">
  <defs>
    <linearGradient id="fade" x1="0" x2="1" y1="0" y2="0">
      <stop offset="0" stop-color="#fff" stop-opacity="1"/>
      <stop offset="0.28" stop-color="#fff" stop-opacity="0"/>
      <stop offset="0.72" stop-color="#fff" stop-opacity="0"/>
      <stop offset="1" stop-color="#fff" stop-opacity="1"/>
    </linearGradient>
    <mask id="sides"><rect width="{W}" height="{H}" fill="url(#fade)"/></mask>
    <clipPath id="card"><rect width="{W}" height="{H}" rx="28"/></clipPath>
    <pattern id="zellige" width="{step}" height="{2 * step}" patternUnits="userSpaceOnUse">
      <g fill="none" stroke="{tiles}" stroke-opacity="0.22" stroke-width="1.4">{tile}</g>
    </pattern>
  </defs>
  <g clip-path="url(#card)">
    <rect width="{W}" height="{H}" fill="{bg}"/>
    <rect width="{W}" height="{H}" fill="url(#zellige)" mask="url(#sides)"/>
    <rect x="0" y="{H - 6}" width="{W}" height="6" fill="{zellige}"/>
  </g>
  {logo}
  {p1}
  {p2}
  {pt}
  <rect x="{bx:.1f}" y="{by}" width="{bw:.1f}" height="{bh}" rx="21" fill="{pill_bg}"/>
  {pp}
</svg>
'''


OUT.mkdir(parents=True, exist_ok=True)
for theme in ("dark", "light"):
    (OUT / f"banner-{theme}.svg").write_text(banner(theme))
    print(theme, (OUT / f"banner-{theme}.svg").stat().st_size, "bytes")
