#!/usr/bin/env python3
"""Make an animated cel-fire title as one self-contained inline SVG.

Hard-edged flame tongues (no blur, no particles) flip between hand-like
frames at 12 fps, like 2D anime fire. The text itself is converted to SVG
paths, so the page needs no web font.

Usage: python3 mk_fire_title.py FONT.otf "KUNIGAMI" out.svg [--seed 7]
"""
import argparse
import math
import random

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

# Kunigami's hair: bright orange. Cel palette, darkest outside to hottest core.
OUTLINE = "#2a0a03"
OUTER = "#c8320c"
MID = "#ff7417"
CORE = "#ffc93a"
HOT = "#fff1b0"


def text_paths(font_path, text, cap_px, x0, baseline, spacing):
    font = TTFont(font_path)
    gs = font.getGlyphSet()
    cmap = font.getBestCmap()
    upm = font["head"].unitsPerEm
    cap = getattr(font["OS/2"], "sCapHeight", 0) or 0.73 * upm
    scale = cap_px / cap
    pen = SVGPathPen(gs)
    x = x0
    boxes = []
    for ch in text:
        name = cmap[ord(ch)]
        tp = TransformPen(pen, (scale, 0, 0, -scale, x, baseline))
        gs[name].draw(tp)
        adv = gs[name].width * scale
        boxes.append((x, adv))
        x += adv + spacing
    return pen.getCommands(), x - spacing, scale


def top_profile(font_path, text, cap_px, x0, baseline, spacing, width, height, scale):
    """Top edge of the text per x column (y of first inked pixel), via PIL."""
    img = Image.new("L", (width, height), 0)
    d = ImageDraw.Draw(img)
    size = int(round(scale * TTFont(font_path)["head"].unitsPerEm))
    f = ImageFont.truetype(font_path, size)
    x = x0
    for ch in text:
        d.text((x, baseline), ch, font=f, fill=255, anchor="ls")
        x += f.getlength(ch) + spacing
    px = img.load()
    prof = []
    for cx in range(width):
        top = None
        for cy in range(height):
            if px[cx, cy] > 128:
                top = cy
                break
        prof.append(top)
    return prof


def tongue(x, y, w, h, lean):
    """One hard-edged flame tongue: S-curved sides meeting in a sharp tip."""
    tx, ty = x + lean, y - h
    return (f"M{x - w:.1f},{y:.1f} "
            f"C{x - w * 0.9:.1f},{y - h * 0.45:.1f} {tx - w * 0.55 - lean * 0.3:.1f},{y - h * 0.55:.1f} {tx:.1f},{ty:.1f} "
            f"C{tx + w * 0.2:.1f},{y - h * 0.6:.1f} {x + w * 1.05:.1f},{y - h * 0.35:.1f} {x + w:.1f},{y:.1f}Z")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("font")
    ap.add_argument("text")
    ap.add_argument("out")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--frames", type=int, default=6)
    ap.add_argument("--fps", type=float, default=12)
    a = ap.parse_args()
    rnd = random.Random(a.seed)

    W, H = 1000, 300
    cap_px, baseline, spacing = 104, 262, 12
    # measure first to centre
    _, end, scale = text_paths(a.font, a.text, cap_px, 0, baseline, spacing)
    x0 = (W - end) / 2
    d_text, end, scale = text_paths(a.font, a.text, cap_px, x0, baseline, spacing)
    prof = top_profile(a.font, a.text, cap_px, int(x0), baseline, spacing, W, H, scale)

    # flame bases along the text's top edge, every ~16 px, skipping gaps
    cap_top = min(p for p in prof if p is not None)
    bases = []
    for cx in range(int(x0) + 8, int(end) - 8, 21):
        col = [p for p in prof[cx - 5:cx + 6] if p is not None]
        # only the letters' upper edge: no flames rising out of U, G or A bowls
        if col and min(col) <= cap_top + 26:
            bases.append((cx + rnd.uniform(-3, 3), min(col) + 16, rnd.random() * math.tau, rnd.uniform(0.75, 1.3)))

    n, period = a.frames, a.frames / a.fps
    frames = []
    for i in range(n):
        t = i / n * math.tau
        layers = {OUTER: [], MID: [], CORE: [], HOT: []}
        for bx, by, ph, k in bases:
            # each tongue breathes on its own phase; big ones in the middle of words
            h = k * (46 + 30 * math.sin(t + ph) + 18 * math.sin(2 * t + ph * 1.7) + rnd.uniform(-8, 8))
            h = max(h, 18)
            lean = 10 * math.sin(t * 1 + ph * 2) + rnd.uniform(-4, 4)
            layers[OUTER].append(tongue(bx, by, 19, h + 24, lean * 1.3))
            layers[MID].append(tongue(bx, by, 14, h * 0.78 + 10, lean))
            layers[CORE].append(tongue(bx, by, 9, h * 0.5, lean * 0.7))
            if h > 55:
                layers[HOT].append(tongue(bx, by, 5, h * 0.25, lean * 0.5))
        # a few detached cel flame licks above the tips
        licks = []
        for bx, by, ph, k in bases:
            if rnd.random() < 0.08:
                h = k * 60 + 30
                ly = by - h - rnd.uniform(22, 40)
                licks.append(tongue(bx + rnd.uniform(-6, 6), ly, 8, rnd.uniform(22, 34), rnd.uniform(-6, 6)))
        g = [f'<g class="ft ft{i}" style="animation-delay:{-(n - i) * period / n:.4f}s">']
        g.append(f'<path fill="{OUTLINE}" d="{" ".join(layers[OUTER])} {" ".join(licks)}" '
                 f'stroke="{OUTLINE}" stroke-width="7" stroke-linejoin="round"/>')
        g.append(f'<path fill="{OUTER}" d="{" ".join(layers[OUTER])} {" ".join(licks)}"/>')
        g.append(f'<path fill="{MID}" d="{" ".join(layers[MID])}"/>')
        g.append(f'<path fill="{CORE}" d="{" ".join(layers[CORE])}"/>')
        g.append(f'<path fill="{HOT}" d="{" ".join(layers[HOT])}"/>')
        g.append("</g>")
        frames.append("".join(g))

    vis = 100 / n
    svg = f'''<svg class="fire-title" viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{a.text}">
<style>
.fire-title .ft{{visibility:hidden;animation:ftflip {period:.3f}s steps(1,end) infinite}}
@keyframes ftflip{{0%{{visibility:visible}}{vis:.3f}%{{visibility:hidden}}100%{{visibility:hidden}}}}
@media (prefers-reduced-motion: reduce){{.fire-title .ft{{animation:none}}.fire-title .ft0{{visibility:visible}}}}
</style>
<defs>
<linearGradient id="ftbody" x1="0" y1="0" x2="0" y2="1">
<stop offset="0" stop-color="{HOT}"/><stop offset=".22" stop-color="{HOT}"/>
<stop offset=".22" stop-color="{CORE}"/><stop offset=".5" stop-color="{CORE}"/>
<stop offset=".5" stop-color="{MID}"/><stop offset=".8" stop-color="{MID}"/>
<stop offset=".8" stop-color="{OUTER}"/><stop offset="1" stop-color="{OUTER}"/>
</linearGradient>
</defs>
{"".join(frames)}
<path d="{d_text}" fill="url(#ftbody)" stroke="{OUTLINE}" stroke-width="9" stroke-linejoin="round" paint-order="stroke"/>
</svg>
'''
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"{a.out}: {len(svg)} bytes, {len(bases)} tongues, {n} frames @ {a.fps} fps")


if __name__ == "__main__":
    main()
