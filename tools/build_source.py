#!/usr/bin/env python3
"""Build MetorS's static DMM mod source (dmm-source v1.0) plus a friend page.

Usage:
  python3 build_source.py --site-url https://NAME.github.io/REPO \
      --release-root /mnt/project-files/blackflash/v20/release --out /tmp/site [--draft]

--release-root holds the variant zips named in mods_config.json.
A mod is only built when its config has "cleared": true (shareable, permissions
sorted). --draft builds every mod anyway, for local checks only, never upload it.
"""
import argparse
import base64
import hashlib
import html
import json
import os
import shutil
import sys
import zipfile
from datetime import datetime, timezone
from urllib.parse import quote, urlsplit

HERE = os.path.dirname(os.path.abspath(__file__))
GENERATED = ["dmm-source.json", "catalog.json", "links.json", "index.html", ".nojekyll", "mods", "files", "media"]


def sha256_size(path):
    h = hashlib.sha256()
    n = 0
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
            n += len(chunk)
    return h.hexdigest(), n


def enc(value):
    # encodeURIComponent equivalent (DMM expects percent-encoding, not "+")
    return quote(value, safe="-_.!~*'()")


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")



SPECIAL_CSS = """
.card.special { border: 2px solid #ff7417; box-shadow: 0 0 0 4px #2a0a03, 0 0 28px rgba(255, 116, 23, .35); }
.card.special .btn.primary { background: #ff7417; border-color: #ffc93a; color: #2a0a03; }
.card.special-rin { border: 2px solid transparent;
  background: linear-gradient(#161214, #161214) padding-box, linear-gradient(90deg, #3aa0ff, #1d6bff 46%, #0e3b47 54%, #4ff5e6) border-box;
  box-shadow: -14px 0 30px -10px rgba(58, 160, 255, .5), 14px 0 30px -10px rgba(79, 245, 230, .45); }
.card.special-rin .btn.primary { background: linear-gradient(90deg, #1d6bff, #0e3b47); border-color: #4ff5e6; color: #fff; }
.card.special-blackflash { border: 2px solid #b3122a; box-shadow: 0 0 0 4px #050505, 0 0 26px rgba(200, 20, 45, .35); }
.card.special-blackflash .btn.primary { background: #0a0a0a; border-color: #e0303f; color: #fff; box-shadow: 0 0 10px rgba(224, 48, 63, .4); }
.card h2.st { margin: 10px 0 0; text-align: center; font: 400 clamp(48px, 11vw, 92px)/1.05 "StTitle", Impact, sans-serif; letter-spacing: .06em; }
.st-word { position: relative; display: inline-block; }
.st-ver { margin: 0 0 6px; text-align: center; }
/* Kunigami: orange name, slow glow pulse */
.ember { color: #ffb066; animation: kpulse 3.2s ease-in-out infinite; }
@keyframes kpulse {
  0%, 100% { text-shadow: 0 0 4px rgba(255, 140, 40, .55), 0 0 14px rgba(255, 110, 20, .30); }
  50% { text-shadow: 0 0 8px rgba(255, 160, 60, .95), 0 0 26px rgba(255, 116, 23, .75), 0 0 52px rgba(255, 90, 10, .45); }
}
/* Kunigami: Wild Card "cyborg" (cold steel) -> the hero comes back (orange heat), 8 s loop */
@property --ka { syntax: "<angle>"; inherits: false; initial-value: 0deg; }
.card.special-kunigami { border: 2px solid transparent;
  background: linear-gradient(#161214, #161214) padding-box,
    conic-gradient(from var(--ka), #ff7417, #ffd27a 8%, #ff7417 16%, #3a1405 40%, #ff7417 60%, #ffd27a 68%, #ff7417 76%, #3a1405 92%, #ff7417) border-box;
  box-shadow: 0 0 0 4px #2a0a03, 0 0 30px rgba(255, 116, 23, .35); animation: kuborder 8s linear infinite; }
@keyframes kuborder { to { --ka: 360deg; } }
.card.special-kunigami .btn.primary { background: #ff7417; border-color: #ffc93a; color: #2a0a03; }
.st-kunigami { margin-top: 30px !important; }
.st-kunigami .st-word { padding: 0 .06em; isolation: isolate; }
.ku-cold { position: relative; display: block; color: #6f7780; -webkit-text-stroke: .01em #c6d0da;
  text-shadow: 0 0 6px rgba(160, 190, 210, .25); }
.ku-scan { position: absolute; inset: 0; padding: 0 .06em; color: transparent;
  background: linear-gradient(180deg, transparent 0 46%, rgba(220, 240, 255, .9) 49% 51%, transparent 54% 100%) 0 0 / 100% 300% no-repeat;
  -webkit-background-clip: text; background-clip: text; animation: kuscan 8s linear infinite; }
@keyframes kuscan { 0% { background-position: 0 100%; opacity: 1; } 12% { background-position: 0 0; opacity: 1; } 13%, 80% { opacity: 0; }
  81% { background-position: 0 100%; opacity: 1; } 99% { background-position: 0 0; opacity: 1; } 100% { background-position: 0 100%; opacity: 1; } }
.ku-hot { position: absolute; inset: -.4em; padding: .4em .46em; color: #ffb066;
  -webkit-mask-image: linear-gradient(90deg, #000 0 42%, transparent 58% 100%); mask-image: linear-gradient(90deg, #000 0 42%, transparent 58% 100%);
  -webkit-mask-size: 300% 100%; mask-size: 300% 100%; -webkit-mask-repeat: no-repeat; mask-repeat: no-repeat;
  animation: kuheat 8s ease-in-out infinite, kpulse 2.6s ease-in-out infinite; }
@keyframes kuheat { 0%, 12% { -webkit-mask-position: 100% 0; mask-position: 100% 0; }
  32%, 74% { -webkit-mask-position: 0 0; mask-position: 0 0; } 94%, 100% { -webkit-mask-position: 100% 0; mask-position: 100% 0; } }
/* Wild Card: the four aces fan open behind the name while the hero burns */
.ku-fan { position: absolute; left: 50%; top: -.5em; width: 0; height: 0; z-index: -1; }
.ku-c { position: absolute; left: -.25em; top: 0; width: .5em; height: .72em; transform-origin: 50% 130%;
  filter: drop-shadow(0 0 .08em rgba(255, 140, 40, .7)); animation: kufan 8s ease-in-out infinite; }
.ku-c svg { display: block; width: 100%; height: 100%; }
.ku-c.c1 { --r: -39deg; } .ku-c.c2 { --r: -13deg; } .ku-c.c3 { --r: 13deg; } .ku-c.c4 { --r: 39deg; }
@keyframes kufan { 0%, 14% { transform: translateY(.3em) rotate(0deg) scale(.85); opacity: 0; }
  34%, 72% { transform: translateY(0) rotate(var(--r)) scale(1); opacity: .95; }
  92%, 100% { transform: translateY(.3em) rotate(0deg) scale(.85); opacity: 0; } }
/* faint story words: WILD CARD while cold, HERO while burning */
.ku-ws { position: absolute; white-space: nowrap; font-size: .15em; letter-spacing: .12em; opacity: 0; pointer-events: none; }
.ku-ws.cold { color: #c6d0da; text-shadow: 0 0 6px rgba(160, 190, 210, .5); animation: kuwcold 8s ease-in-out infinite; }
.ku-ws.hot { color: #ffb066; text-shadow: 0 0 6px rgba(255, 140, 40, .6); animation: kuwhot 8s ease-in-out infinite; }
@keyframes kuwcold { 0%, 100% { opacity: .22; } 16%, 88% { opacity: 0; } }
@keyframes kuwhot { 0%, 26% { opacity: 0; } 40%, 66% { opacity: .22; } 80%, 100% { opacity: 0; } }
@media (prefers-reduced-motion: reduce) {
  .card.special-kunigami, .ku-scan, .ku-hot, .ku-c, .ku-ws { animation: none; }
  .ku-hot { -webkit-mask: none; mask: none; } .ku-scan, .ku-ws { display: none; }
  .ku-c { opacity: .95; transform: rotate(var(--r)); }
}
/* Black Flash: black name, red rim, black lightning strikes */
.bf-text { color: #070707; -webkit-text-stroke: .018em #d4102a; animation: bfglow 3.6s infinite; }
@keyframes bfglow {
  0%, 15%, 32%, 65%, 82%, 100% { text-shadow: 0 0 6px rgba(212, 16, 42, .45), 0 0 18px rgba(212, 16, 42, .2); }
  17%, 67% { text-shadow: 0 0 10px rgba(255, 40, 60, 1), 0 0 34px rgba(212, 16, 42, .8), 0 0 48px rgba(150, 0, 20, .5); }
}
.bf-bolts { position: absolute; left: -6%; top: -12%; width: 112%; height: 124%; overflow: visible; pointer-events: none;
  opacity: 0; animation: bflash 3.6s infinite; }
.bf-bolts.b { animation-delay: 1.8s; }
.bf-bolts path { fill: none; vector-effect: non-scaling-stroke; stroke-linejoin: miter; stroke-linecap: round; }
.bf-bolts .h { stroke: #ff2140; stroke-width: 14; opacity: .2; }
.bf-bolts .g { stroke: #ff3a52; stroke-width: 7.5; opacity: .6; }
.bf-bolts .k { stroke: #000; stroke-width: 4; }
.bf-bolts .h.br { stroke-width: 9; }
.bf-bolts .g.br { stroke-width: 4.5; }
.bf-bolts .k.br { stroke-width: 2.2; }
@keyframes bflash { 0%, 15% { opacity: 0; } 16% { opacity: 1; } 19% { opacity: .25; } 21% { opacity: 1; } 30%, 100% { opacity: 0; } }
@media (prefers-reduced-motion: reduce) {
  .ember, .rin-glow, .rin-water, .rin-foam, .rin-dglow, .rin-destroyer, .rin-ws, .bf-text, .bf-bolts { animation: none; }
  .rin-glow, .rin-water { clip-path: polygon(-40% -50%, 52% -50%, 46% 150%, -40% 150%); }
  .rin-dglow, .rin-destroyer { clip-path: polygon(52% -50%, 140% -50%, 140% 150%, 46% 150%); }
  .rin-foam, .rin-spikes { display: none; }
  .rin-alt { animation: none; }
  .bf-bolts.a { opacity: 1; }
}
"""



def _rin_front(u, y):
    """Water/Destroyer boundary x (% of word width) at loop time u (0..1) and height y (%).
    Water floods in, Destroyer pushes it back in three shoves until little is left, then the water
    swells back to the start: all terms are periodic in u, so the loop is seamless."""
    import math
    if u < 0.8:
        k = u / 0.8
        base = 74 - 52 * (k * k * (3 - 2 * k)) + 5 * math.sin(math.pi * 6 * k) * math.sin(math.pi * k)
    else:
        k = (u - 0.8) / 0.2
        base = 22 + 52 * (k * k * (3 - 2 * k))
    wave = 3.2 * math.sin(2 * math.pi * (y / 70 + 3 * u)) + 1.6 * math.sin(2 * math.pi * (y / 26 - 5 * u))
    return base + wave


def rin_css(steps=60, dur=6.0):
    ys = [-50, -10] + list(range(0, 101, 8)) + [110, 150]
    kf = {"rin-w": [], "rin-d": [], "rin-f": []}
    for i in range(steps + 1):
        u = (i % steps) / steps
        pct = f"{100 * i / steps:.3f}%"
        xs = [_rin_front(u, y) for y in ys]
        edge = [f"{x:.2f}% {y}%" for x, y in zip(xs, ys)]
        kf["rin-w"].append(f"{pct} {{ clip-path: polygon(-40% -50%, {', '.join(edge)}, -40% 150%); }}")
        kf["rin-d"].append(f"{pct} {{ clip-path: polygon(140% -50%, {', '.join(edge)}, 140% 150%); }}")
        foam = [f"{x - 1.6:.2f}% {y}%" for x, y in zip(xs, ys)] + [f"{x + 0.5:.2f}% {y}%" for x, y in reversed(list(zip(xs, ys)))]
        kf["rin-f"].append(f"{pct} {{ clip-path: polygon({', '.join(foam)}); }}")
    alt = []
    for i in range(steps + 1):
        g = min(1.0, max(0.0, (_rin_win((i % steps) / steps) - 0.45) / 0.35))
        alt.append(f"{100 * i / steps:.3f}% {{ opacity: {g * g * (3 - 2 * g):.3f}; }}")
    kf["rin-alt"] = alt
    out = []
    for name, frames in kf.items():
        out.append(f"@keyframes {name} {{\n  " + "\n  ".join(frames) + "\n}")
    return "\n".join(out).replace("6.0s", f"{dur}s") + "\n"


RIN_CSS = """/* Rin: water floods the name, the black + green Destroyer side pushes it back, loop */
.st-rin .st-word { padding: 0 .1em; }
.rin-glow, .rin-water, .rin-foam, .rin-dglow, .rin-destroyer { animation-duration: 6s; animation-timing-function: linear; animation-iteration-count: infinite; }
.rin-glow { display: block; color: #2f8cff; animation-name: rin-w, wpulse; }
.rin-water { position: absolute; inset: 0; padding: 0 .1em; color: transparent;
  background:
    url("WAVE_A") 0 0 / 0.9em 0.42em repeat,
    url("WAVE_B") 0 0 / 1.7em 0.8em repeat,
    linear-gradient(180deg, #9fe0ff 0%, #3aa0ff 30%, #1667d8 62%, #08357f 100%);
  -webkit-background-clip: text; background-clip: text;
  filter: url(#st-ripple);
  animation-name: rin-w, rinflow; }
.rin-foam { position: absolute; inset: 0; padding: 0 .1em; color: #e9f9ff; opacity: .85; animation-name: rin-f; }
.rin-dglow { position: absolute; inset: 0; padding: 0 .1em; color: #04101d; animation-name: rin-d, dpulse; }
.rin-destroyer { position: absolute; inset: 0; padding: 0 .1em; color: transparent; -webkit-text-stroke: .018em #4ff5e6;
  background: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='80' height='80'><circle cx='49.8' cy='59.3' r='1.8' fill='%2370b5bb' opacity='0.61'/><circle cx='75.5' cy='51.9' r='0.8' fill='%2370b5bb' opacity='0.61'/><circle cx='19.7' cy='43.5' r='1.8' fill='%2370b5bb' opacity='0.75'/><circle cx='32.7' cy='14.6' r='1.3' fill='%2370b5bb' opacity='0.79'/><circle cx='11.1' cy='49.4' r='0.8' fill='%2370b5bb' opacity='0.88'/><circle cx='0.4' cy='61.9' r='0.8' fill='%234ff5e6' opacity='0.51'/><circle cx='76.9' cy='43.1' r='0.8' fill='%2370b5bb' opacity='0.88'/><circle cx='15.8' cy='77.2' r='1.3' fill='%2370b5bb' opacity='0.55'/><circle cx='13.3' cy='11.7' r='0.6' fill='%2370b5bb' opacity='0.80'/><circle cx='46.9' cy='47.7' r='1' fill='%2370b5bb' opacity='0.55'/><circle cx='24.5' cy='55.7' r='0.8' fill='%230e3b47' opacity='0.74'/><circle cx='4.6' cy='78.0' r='0.6' fill='%23a8302a' opacity='0.55'/><circle cx='32.3' cy='43.9' r='1.3' fill='%230e3b47' opacity='0.67'/><circle cx='0.7' cy='3.7' r='0.8' fill='%230e3b47' opacity='0.87'/><circle cx='9.5' cy='19.7' r='1.3' fill='%2370b5bb' opacity='0.55'/><circle cx='42.0' cy='62.0' r='0.6' fill='%230e3b47' opacity='0.78'/><circle cx='29.4' cy='23.7' r='1.3' fill='%23a8302a' opacity='0.40'/><circle cx='27.3' cy='48.9' r='0.8' fill='%2370b5bb' opacity='0.86'/><circle cx='43.6' cy='25.0' r='1' fill='%2370b5bb' opacity='0.79'/><circle cx='50.1' cy='57.7' r='1' fill='%23a8302a' opacity='0.44'/><circle cx='3.9' cy='78.9' r='1.8' fill='%23a8302a' opacity='0.37'/><circle cx='59.2' cy='27.5' r='1' fill='%230e3b47' opacity='0.58'/><circle cx='4.5' cy='73.3' r='0.6' fill='%234ff5e6' opacity='0.53'/><circle cx='16.6' cy='78.5' r='1.8' fill='%23a8302a' opacity='0.70'/><circle cx='63.0' cy='8.5' r='1.3' fill='%230e3b47' opacity='0.38'/><circle cx='33.7' cy='11.3' r='1.8' fill='%234ff5e6' opacity='0.89'/><circle cx='36.3' cy='39.1' r='1' fill='%230e3b47' opacity='0.51'/><circle cx='32.3' cy='11.7' r='1.3' fill='%234ff5e6' opacity='0.64'/><circle cx='14.4' cy='75.0' r='1' fill='%2370b5bb' opacity='0.62'/><circle cx='41.2' cy='43.8' r='1.8' fill='%230e3b47' opacity='0.78'/><circle cx='62.0' cy='55.6' r='0.6' fill='%230e3b47' opacity='0.55'/><circle cx='56.4' cy='22.5' r='1.3' fill='%2370b5bb' opacity='0.89'/><circle cx='57.3' cy='76.6' r='1' fill='%230e3b47' opacity='0.67'/><circle cx='0.9' cy='43.8' r='1' fill='%2370b5bb' opacity='0.50'/><circle cx='23.1' cy='40.0' r='1' fill='%2370b5bb' opacity='0.70'/><circle cx='59.0' cy='66.3' r='1' fill='%23a8302a' opacity='0.44'/><circle cx='69.4' cy='36.0' r='1' fill='%23a8302a' opacity='0.63'/><circle cx='42.3' cy='13.3' r='1' fill='%23a8302a' opacity='0.61'/><circle cx='55.3' cy='57.6' r='1.3' fill='%2370b5bb' opacity='0.78'/><circle cx='46.5' cy='53.2' r='1.3' fill='%2370b5bb' opacity='0.65'/><circle cx='69.4' cy='21.7' r='0.6' fill='%2370b5bb' opacity='0.67'/><circle cx='49.9' cy='14.5' r='0.8' fill='%230e3b47' opacity='0.37'/><circle cx='37.7' cy='18.1' r='0.6' fill='%234ff5e6' opacity='0.41'/><circle cx='77.4' cy='38.6' r='1.8' fill='%2370b5bb' opacity='0.61'/><circle cx='30.4' cy='48.9' r='1.8' fill='%2370b5bb' opacity='0.74'/><circle cx='29.9' cy='28.0' r='1' fill='%234ff5e6' opacity='0.83'/><circle cx='55.1' cy='43.8' r='0.6' fill='%230e3b47' opacity='0.52'/><circle cx='23.6' cy='41.0' r='1.8' fill='%2370b5bb' opacity='0.54'/><circle cx='10.3' cy='32.7' r='1.8' fill='%230e3b47' opacity='0.55'/><circle cx='11.4' cy='47.7' r='1.8' fill='%230e3b47' opacity='0.46'/><circle cx='10.6' cy='7.3' r='0.6' fill='%230e3b47' opacity='0.53'/><circle cx='73.3' cy='43.2' r='1' fill='%230e3b47' opacity='0.84'/><circle cx='30.1' cy='34.5' r='0.8' fill='%230e3b47' opacity='0.61'/><circle cx='56.7' cy='30.7' r='0.8' fill='%230e3b47' opacity='0.49'/><circle cx='78.5' cy='39.7' r='1.3' fill='%2370b5bb' opacity='0.87'/><circle cx='24.6' cy='74.4' r='0.8' fill='%230e3b47' opacity='0.42'/><circle cx='49.7' cy='35.5' r='1' fill='%2370b5bb' opacity='0.43'/><circle cx='31.4' cy='38.4' r='1.8' fill='%2370b5bb' opacity='0.86'/><circle cx='62.6' cy='19.7' r='1' fill='%234ff5e6' opacity='0.75'/><circle cx='22.9' cy='39.4' r='1.3' fill='%230e3b47' opacity='0.82'/><circle cx='70.5' cy='71.6' r='0.6' fill='%230e3b47' opacity='0.52'/><circle cx='42.7' cy='26.9' r='1' fill='%230e3b47' opacity='0.36'/><circle cx='28.0' cy='54.5' r='1.8' fill='%2370b5bb' opacity='0.35'/><circle cx='44.3' cy='54.9' r='0.6' fill='%234ff5e6' opacity='0.65'/><circle cx='1.2' cy='62.3' r='1.3' fill='%230e3b47' opacity='0.73'/><circle cx='76.3' cy='51.9' r='1.3' fill='%230e3b47' opacity='0.73'/><circle cx='57.6' cy='71.9' r='1.3' fill='%234ff5e6' opacity='0.39'/><circle cx='66.9' cy='55.6' r='1.3' fill='%230e3b47' opacity='0.71'/><circle cx='37.8' cy='24.9' r='0.8' fill='%230e3b47' opacity='0.65'/><circle cx='39.8' cy='26.5' r='0.8' fill='%230e3b47' opacity='0.65'/></svg>") 0 0 / 0.7em 0.7em repeat, radial-gradient(ellipse at 60% 40%, #0e3b47 0%, #04101d 55%, #010b1d 100%);
  -webkit-background-clip: text; background-clip: text; animation-name: rin-d, rinspeck; }
@keyframes rinspeck { from { background-position: 0 0, 0 0; } to { background-position: 0 -1.4em, 0 0; } }
.card .hero-alt { position: absolute; inset: 0; width: 100%; height: 100%; max-height: none; opacity: 0; }
.rin-alt { animation: rin-alt 6s linear infinite; }
.rin-spikes { position: absolute; left: 0; top: 0; width: 100%; height: 100%; overflow: visible; pointer-events: none;
  filter: drop-shadow(0 0 3px rgba(79, 245, 230, .55)); }
.rin-spikes polygon { fill: #03140f; stroke: #4ff5e6; stroke-width: .5; vector-effect: non-scaling-stroke; stroke-linejoin: miter; }
.rin-glow { position: relative; }
/* faint Destroyer whispers around the name */
.rin-ws { position: absolute; white-space: nowrap; font-size: .16em; letter-spacing: .08em; color: #4ff5e6; opacity: 0;
  text-shadow: 0 0 6px rgba(79, 245, 230, .6); animation: rinws 6s ease-in-out infinite; pointer-events: none; }
@keyframes rinws { 0%, 100% { opacity: 0; } 35%, 55% { opacity: .22; } }

@keyframes rinflow { from { background-position: 0 0, 0 0, 0 0; } to { background-position: 1.8em 0, -1.7em 0, 0 0; } }
@keyframes wpulse {
  0%, 50%, 100% { text-shadow: 0 0 4px rgba(58, 160, 255, .5), 0 0 14px rgba(30, 120, 255, .3); }
  25%, 75% { text-shadow: 0 0 8px rgba(120, 200, 255, .95), 0 0 24px rgba(58, 160, 255, .7), 0 0 36px rgba(20, 90, 220, .4); }
}
@keyframes dpulse {
  0%, 50%, 100% { text-shadow: 0 0 4px rgba(79, 245, 230, .45), 0 0 14px rgba(20, 180, 170, .25); }
  25%, 75% { text-shadow: 0 0 8px rgba(120, 255, 240, .9), 0 0 24px rgba(79, 245, 230, .6), 0 0 36px rgba(14, 90, 110, .5); }
}
"""

WAVE_A = ("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='160' height='40'>"
          "<path d='M0 9 Q20 3 40 9 T80 9 T120 9 T160 9' stroke='%23e4f7ff' stroke-width='2.2' fill='none' opacity='.85'/>"
          "<path d='M0 27 Q20 22 40 27 T80 27 T120 27 T160 27' stroke='%2399d8ff' stroke-width='1.4' fill='none' opacity='.55'/></svg>")
WAVE_B = ("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='160' height='80'>"
          "<path d='M0 30 Q40 16 80 30 T160 30 V58 Q120 70 80 58 T0 58Z' fill='%23083a8f' opacity='.45'/>"
          "<circle cx='30' cy='14' r='3' fill='%23dff6ff' opacity='.6'/><circle cx='118' cy='66' r='2' fill='%23dff6ff' opacity='.5'/></svg>")
RIN_CSS = RIN_CSS.replace("WAVE_A", WAVE_A).replace("WAVE_B", WAVE_B)

RIPPLE_SVG = ('<svg width="0" height="0" style="position:absolute" aria-hidden="true"><filter id="st-ripple" x="-5%" y="-10%" width="110%" height="120%">'
              '<feTurbulence type="fractalNoise" baseFrequency="0.02 0.07" numOctaves="2" seed="3">'
              '<animate attributeName="baseFrequency" dur="6s" values="0.02 0.07;0.024 0.085;0.02 0.07" repeatCount="indefinite"/></feTurbulence>'
              '<feDisplacementMap in="SourceGraphic" scale="4"/></filter></svg>')


def _rin_win(u):
    """How far the Destroyer side is winning (0..1) at loop time u; same curve as the boundary."""
    import math
    if u < 0.8:
        k = u / 0.8
        base = 74 - 52 * (k * k * (3 - 2 * k)) + 5 * math.sin(math.pi * 6 * k) * math.sin(math.pi * k)
    else:
        k = (u - 0.8) / 0.2
        base = 22 + 52 * (k * k * (3 - 2 * k))
    return min(1.0, max(0.0, (74 - base) / 52))


def rin_spikes_svg(steps=60, dur=6):
    """Dark shards that burst out of the Destroyer side; longer the more it wins, sinking back on reset."""
    import math, random
    rng = random.Random(11)
    keyt = ";".join(f"{i / steps:.4f}" for i in range(steps + 1))
    shards = []
    for i in range(26):
        ang = rng.choice([rng.uniform(-150, -40), rng.uniform(35, 150), rng.uniform(-35, 35), rng.uniform(150, 215)])
        ox, oy = rng.uniform(100, 140), rng.uniform(20, 80)
        lmax = rng.uniform(45, 115) * (0.6 if 150 <= ang <= 215 else 1)
        th = rng.uniform(0, 0.55)
        w = rng.uniform(3.5, 7.5)
        vals = []
        for j in range(steps + 1):
            win = _rin_win((j % steps) / steps)
            g = max(0.0, (win - th) / (1 - th))
            vals.append(f"{max(0.001, g ** 0.8 * lmax):.2f} 1")
        pts = f"0,{-w:.2f} 0.45,{-w * 0.35:.2f} 1,0 0.55,{w * 0.45:.2f} 0,{w:.2f}"
        shards.append(f'<g transform="translate({ox:.1f} {oy:.1f}) rotate({ang:.1f})"><polygon points="{pts}">'
                      f'<animateTransform attributeName="transform" type="scale" dur="{dur}s" repeatCount="indefinite" '
                      f'keyTimes="{keyt}" values="{";".join(vals)}"/></polygon></g>')
    return ('<svg class="rin-spikes" viewBox="0 0 155 100" aria-hidden="true">' + "".join(shards) + '</svg>')


SUITS = {
    "h": ("#d0161e", "M0 .42C-.62 -.02 -.56 -.56 -.27 -.56C-.12 -.56 0 -.45 0 -.3C0 -.45 .12 -.56 .27 -.56C.56 -.56 .62 -.02 0 .42Z"),
    "d": ("#d0161e", "M0 -.56L.38 0L0 .56L-.38 0Z"),
    "c": ("#111", "M0 -.56A.2 .2 0 1 1 0 -.16A.2 .2 0 1 1 0 -.16ZM-.24 -.12A.2 .2 0 1 1 -.24 .28A.2 .2 0 1 1 -.24 -.12ZM.24 -.12A.2 .2 0 1 1 .24 .28A.2 .2 0 1 1 .24 -.12ZM-.06 0H.06L.14 .52H-.14Z"),
    "s": ("#111", "M0 -.56C.62 -.06 .56 .34 .27 .34C.14 .34 .05 .27 .02 .18L.14 .52H-.14L-.02 .18C-.05 .27 -.14 .34 -.27 .34C-.56 .34 -.62 -.06 0 -.56Z"),
}


def _ace_svg(suit):
    """A manga-style ace: white card, black ink outline, corner indices and a big centre pip."""
    col, d = SUITS[suit]
    pip = lambda x, y, k, rot=0: f'<path d="{d}" fill="{col}" transform="translate({x} {y}) rotate({rot}) scale({k})"/>'
    idx = (f'<text x="7" y="15" font-family="StTitle, Impact, sans-serif" font-size="12" fill="{col}" text-anchor="middle">A</text>'
           + pip(7, 21, 6))
    return ('<svg viewBox="0 0 50 72" aria-hidden="true">'
            '<rect x="1.5" y="1.5" width="47" height="69" rx="4" fill="#f6f3ee" stroke="#ff7417" stroke-width="3"/>'
            f'<g>{idx}</g><g transform="rotate(180 25 36)">{idx}</g>' + pip(25, 36, 20) + '</svg>')


JOKER_CSS = """
/* Joker (Persona 5 Royal): red / black / white, cut-out letters, jagged shapes, halftone, snappy stepped motion */
.card.special-joker { background: #0b0b0b; border: 3px solid #fff; border-radius: 4px; box-shadow: 9px 9px 0 #e60012; }
.card.special-joker .hero-media::before, .card.special-joker .hero-media::after { content: ""; position: absolute; left: 0; right: 0; pointer-events: none;
  clip-path: polygon(0 100%, 0 62%, 5% 18%, 10% 70%, 18% 8%, 26% 66%, 33% 28%, 41% 82%, 50% 12%, 58% 60%, 66% 22%, 73% 76%, 81% 4%, 88% 56%, 94% 18%, 100% 70%, 100% 100%); }
.card.special-joker .hero-media::before { bottom: 5px; height: 34px; background: #e60012; transform: translateX(-9px) scaleX(1.03); }
.card.special-joker .hero-media::after { bottom: -1px; height: 30px; background: #0b0b0b; }
.card.special-joker .body { position: relative; isolation: isolate; }
.card.special-joker .body::before { content: ""; position: absolute; z-index: -1; right: -70px; top: -50px; width: 420px; height: 420px; pointer-events: none;
  background: radial-gradient(#e60012 32%, transparent 34%) 0 0 / 11px 11px; opacity: .5;
  -webkit-mask-image: radial-gradient(circle at 68% 32%, #000 0, transparent 68%); mask-image: radial-gradient(circle at 68% 32%, #000 0, transparent 68%);
  animation: jkdots 2.4s steps(6) infinite; }
.card.special-joker .body::after { content: ""; position: absolute; z-index: -1; left: -80px; bottom: -90px; width: 360px; height: 360px; pointer-events: none;
  background: radial-gradient(#fff 26%, transparent 28%) 0 0 / 13px 13px; opacity: .12;
  -webkit-mask-image: radial-gradient(circle at 35% 65%, #000 0, transparent 66%); mask-image: radial-gradient(circle at 35% 65%, #000 0, transparent 66%); }
@keyframes jkdots { to { background-position: 22px 11px; } }
.card.special-joker h3 { display: inline-block; background: #fff; color: #0b0b0b; padding: 2px 12px; margin: 18px 0 6px; transform: skewX(-9deg) rotate(-1deg); }
.card.special-joker .btns { display: block; }
.card.special-joker .btn { background: #0b0b0b; border: 2px solid #fff; border-radius: 0; transform: skewX(-9deg); margin-right: 12px; }
.card.special-joker .btn:hover { background: #e60012; }
.card.special-joker .btn.primary { background: #e60012; border-color: #fff; color: #fff; box-shadow: 5px 5px 0 #fff; }
.card.special-joker .btn.primary:hover { background: #fff; color: #e60012; box-shadow: 5px 5px 0 #e60012; }
.card.special-joker .st-ver { display: table; margin: 6px auto 8px; background: #fff; color: #0b0b0b; padding: 0 10px; transform: skewX(-9deg) rotate(2deg); font-weight: 700; }
.st-joker { margin: 30px 0 14px !important; letter-spacing: 0 !important; }
.st-joker .st-word { isolation: isolate; padding: .1em .3em; }
.jk-burst { position: absolute; z-index: -1; left: 50%; top: 50%; width: 4.3em; height: 2.2em; margin: -1.1em 0 0 -2.15em; background: #e60012;
  clip-path: polygon(99.6% 50.0%, 87.6% 59.3%, 93.8% 73.0%, 75.1% 72.2%, 77.2% 89.5%, 62.6% 83.2%, 55.7% 97.3%, 45.9% 83.5%, 33.7% 93.0%, 29.7% 79.4%, 15.5% 80.6%, 18.4% 66.6%, 6.2% 60.8%, 16.5% 50.0%, 2.9% 38.4%, 18.5% 33.5%, 14.4% 18.5%, 28.8% 19.2%, 33.4% 6.2%, 46.0% 16.9%, 55.9% 1.4%, 63.0% 15.8%, 77.4% 10.3%, 77.5% 25.6%, 94.1% 26.8%, 84.2% 41.6%); animation: jkburst .9s steps(1) infinite; }
.jk-burst.w { z-index: -2; background: #fff; animation-name: jkburstw; }
@keyframes jkburst { 0%, 100% { transform: rotate(-2deg) scale(1); } 33% { transform: rotate(1.5deg) scale(1.04); } 66% { transform: rotate(-.5deg) scale(.97); } }
@keyframes jkburstw { 0%, 100% { transform: rotate(2deg) scale(1.08); } 33% { transform: rotate(-1deg) scale(1.11); } 66% { transform: rotate(3deg) scale(1.06); } }
.jk-l { display: inline-block; line-height: 1; padding: .03em .11em .05em; margin: 0 .02em; box-shadow: .05em .05em 0 #000; animation: jkjit .6s steps(1) infinite; }
.jk-l.a { background: #fff; color: #0b0b0b; --r: -7deg; }
.jk-l.b { background: #0b0b0b; color: #fff; --r: 5deg; font-family: Georgia, "Times New Roman", serif; font-weight: 900; font-style: italic; outline: .035em solid #fff; }
.jk-l.c { background: #0b0b0b; color: #e60012; --r: -3deg; font-size: 1.2em; outline: .035em solid #fff; }
.jk-l.d { background: #fff; color: #e60012; --r: 6deg; font-family: "Arial Black", Impact, sans-serif; font-weight: 900; font-size: .86em; }
.jk-l.e { background: #0b0b0b; color: #fff; --r: -5deg; font-size: 1.08em; outline: .035em solid #fff; }
@keyframes jkjit { 0%, 100% { transform: rotate(var(--r)); } 50% { transform: rotate(calc(var(--r) + 2.5deg)) translateY(-.025em); } }
.jk-star { position: absolute; z-index: -1; width: .34em; height: .34em; background: #fff;
  clip-path: polygon(50% 0, 61% 35%, 98% 35%, 68% 57%, 79% 91%, 50% 70%, 21% 91%, 32% 57%, 2% 35%, 39% 35%); animation: jkspin 1.6s steps(8) infinite; }
.jk-star.k { background: #0b0b0b; }
@keyframes jkspin { to { transform: rotate(360deg); } }
@media (prefers-reduced-motion: reduce) {
  .card.special-joker .body::before, .jk-burst, .jk-l, .jk-star { animation: none; }
  .jk-l { transform: rotate(var(--r)); }
}
"""


FLOWERY_CSS = """
/* Flowery: gold name with drifting petals -> Omega (white, rainbow, afterimages, menacing letters), 8 s loop like the video */
.card.special-flowery { border: 2px solid transparent;
  background: linear-gradient(#161214, #161214) padding-box,
    conic-gradient(from var(--ka), #ff3b5c, #ffb020, #f4ff3a, #35e06a, #28c8ff, #7a5cff, #ff4fd8, #ff3b5c) border-box;
  box-shadow: 0 0 0 4px #0b0610; animation: kuborder 6s linear infinite; }
.card.special-flowery::before { content: ""; position: absolute; inset: -6px; z-index: -1; border-radius: 20px; pointer-events: none;
  background: conic-gradient(from var(--ka), #ff3b5c, #ffb020, #f4ff3a, #35e06a, #28c8ff, #7a5cff, #ff4fd8, #ff3b5c);
  filter: blur(22px); opacity: .55; animation: kuborder 6s linear infinite; }
.card.special-flowery { position: relative; overflow: visible; }
.card.special-flowery .hero-media { overflow: hidden; border-radius: 12px 12px 0 0; }
.card.special-flowery .body { overflow: hidden; }
.card.special-flowery .btn.primary { background: linear-gradient(90deg, #ffd42a, #ff8a3c); border-color: #fff1a8; color: #2a1500; }
.card.special-flowery .btn.primary:hover { background: linear-gradient(90deg, #ffe26a, #ffa262); }
.st-flowery { margin-top: 26px !important; }
.st-flowery .st-word { padding: 0 .12em; isolation: isolate; }
.fw-gold { display: block; color: #ffd42a; -webkit-text-stroke: .014em #7a4a00; animation: fwgold 8s linear infinite; }
@keyframes fwgold { 0%, 30% { opacity: 1; text-shadow: 0 0 8px rgba(255, 212, 42, .55), 0 0 26px rgba(255, 170, 30, .35); }
  33%, 98% { opacity: 0; } 100% { opacity: 1; text-shadow: 0 0 8px rgba(255, 212, 42, .55), 0 0 26px rgba(255, 170, 30, .35); } }
.fw-omega, .fw-g { position: absolute; inset: 0; padding: 0 .12em; }
.fw-omega { color: #fff; -webkit-text-stroke: .022em #ff2f55; text-shadow: 0 0 8px #ff4d6d, 0 0 26px #ff2f55, 0 0 60px #ff2f55; animation: fwomega 8s linear infinite, fwhue 2.6s linear infinite; }
@keyframes fwomega { 0%, 32% { opacity: 0; transform: none; } 33.5% { opacity: 1; transform: scale(1.12); } 36%, 97% { opacity: 1; transform: none; } 100% { opacity: 0; transform: none; } }
@keyframes fwhue { to { filter: hue-rotate(360deg); } }
.fw-g { z-index: -1; opacity: 0; color: transparent; -webkit-text-stroke: .022em var(--c); animation: fwtrail 8s linear infinite; }
.fw-g.g1 { --x: -.13em; --o: .95; --c: #ff4fd8; } .fw-g.g2 { --x: -.26em; --o: .75; --c: #7a5cff; }
.fw-g.g3 { --x: -.39em; --o: .55; --c: #28c8ff; } .fw-g.g4 { --x: -.52em; --o: .35; --c: #35e06a; }
@keyframes fwtrail { 0%, 33% { opacity: 0; transform: none; } 40%, 56% { opacity: var(--o); transform: translateX(var(--x)); }
  60%, 78% { opacity: var(--o); transform: translateX(calc(var(--x) * -1)); } 84%, 95% { opacity: var(--o); transform: translateX(var(--x)); } 100% { opacity: 0; transform: none; } }
.fw-go { position: absolute; width: .6em; height: .6em; opacity: 0; animation: fwgo 8s linear infinite, fwshake .22s steps(2) infinite, fwhue 2.6s linear infinite; }
.fw-go svg { display: block; width: 100%; height: 100%; overflow: visible; }
@keyframes fwgo { 0%, 58% { opacity: 0; scale: 1.7; } 62%, 95% { opacity: 1; scale: 1; } 99%, 100% { opacity: 0; scale: 1; } }
@keyframes fwshake { 0% { translate: .012em -.01em; } 50% { translate: -.012em .014em; } }
.fw-p { position: absolute; width: .15em; height: .08em; border-radius: 100% 0; background: #ffd42a; opacity: 0; pointer-events: none; animation: fwpetal 4s linear infinite; }
@keyframes fwpetal { 0% { opacity: 0; transform: translate(.9em, -.35em) rotate(0); } 12%, 80% { opacity: .95; } 100% { opacity: 0; transform: translate(-1.5em, .75em) rotate(560deg); } }
@media (max-width: 560px) { .st-flowery .fw-go.far { display: none; } }
@media (prefers-reduced-motion: reduce) {
  .card.special-flowery, .card.special-flowery::before, .fw-gold, .fw-omega, .fw-g, .fw-go, .fw-p { animation: none; }
  .fw-gold { opacity: 0; } .fw-g { opacity: var(--o); transform: translateX(var(--x)); } .fw-go { opacity: 1; }
}
"""


def _go_svg():
    """Brush-style katakana GO, the "menacing" letter."""
    shapes = ["M-46 -40L34 -46L42 -36L30 44L14 42L20 -28L-42 -22Z", "M-52 30L30 24L32 42L-46 50Z",
              "M44 -66L56 -70L64 -50L54 -46Z", "M64 -74L76 -78L84 -58L74 -54Z"]
    return ('<svg viewBox="-62 -86 156 146"><path d="' + "".join(shapes)
            + '" fill="#ffd0f4" stroke="#4a0a3c" stroke-width="13" stroke-linejoin="round" paint-order="stroke"/></svg>')


def _bolt(rng, x0, y0, x1, y1, rough, depth=6):
    """Jagged lightning path from (x0,y0) to (x1,y1) by midpoint displacement."""
    pts = [(x0, y0), (x1, y1)]
    for d in range(depth):
        out = [pts[0]]
        amp = rough / (1.7 ** d)
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            dx, dy = bx - ax, by - ay
            ln = max((dx * dx + dy * dy) ** 0.5, 1e-6)
            off = rng.uniform(-amp, amp)
            out += [((ax + bx) / 2 - dy / ln * off, (ay + by) / 2 + dx / ln * off), (bx, by)]
        pts = out
    return pts


def _path(pts):
    return "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts)


def _bolt_set(seed, spans):
    """A few bolts across the title box (viewBox 0 0 100 40) with side branches."""
    import random
    rng = random.Random(seed)
    paths = []
    for x0, y0, x1, y1 in spans:
        main = _bolt(rng, x0, y0, x1, y1, 10)
        paths.append((_path(main), ""))
        for _ in range(2):
            i = rng.randrange(len(main) // 4, 3 * len(main) // 4)
            bx, by = main[i]
            ex, ey = bx + rng.uniform(6, 14) * (1 if x1 > x0 else -1), by + rng.uniform(-12, 12)
            paths.append((_path(_bolt(rng, bx, by, ex, ey, 4, 4)), " br"))
    return "".join(f'<path class="h{c}" d="{d}"/><path class="g{c}" d="{d}"/><path class="k{c}" d="{d}"/>' for d, c in paths)


def special_title(t, fallback, version):
    """Big animated name for a special card. Styles: ember, kunigami, rin, blackflash, joker, flowery."""
    e = html.escape
    text = e(t.get("text", fallback).upper())
    style = t["style"]
    ver = f'<div class="ver st-ver">{e(version)}</div>'
    if style == "joker":
        cls = "abcde"
        letters = "".join(f'<span class="jk-l {cls[i % 5]}" style="animation-delay:-{0.13 * i:.2f}s">{e(ch)}</span>' for i, ch in enumerate(t.get("text", fallback).upper()))
        stars = "".join(f'<span class="jk-star {c}" aria-hidden="true" style="{st}"></span>' for c, st in [
            ("", "left:-8%;top:-22%"), ("k", "left:16%;top:86%;width:.26em;height:.26em;animation-delay:-.5s"),
            ("", "left:101%;top:62%;width:.44em;height:.44em;animation-delay:-.9s"), ("k", "left:84%;top:-14%;animation-delay:-.3s")])
        inner = (f'<span class="st-word"><span class="jk-burst w" aria-hidden="true"></span><span class="jk-burst" aria-hidden="true"></span>'
                 f'{stars}{letters}</span>')
        return f'<h2 class="st st-{style}" aria-label="{text}">{inner}</h2>{ver}'
    if style == "flowery":
        ghosts = "".join(f'<span class="fw-g g{i}" aria-hidden="true">{text}</span>' for i in range(1, 5))
        gos = "".join(f'<span class="fw-go{c}" aria-hidden="true" style="{st}">{_go_svg()}</span>' for c, st in [
            ("", "right:108%;top:38%;rotate:-10deg"), ("", "left:110%;top:-14%;rotate:9deg"),
            (" far", "right:130%;top:-10%;rotate:7deg;width:.44em;height:.44em"), (" far", "left:131%;top:46%;rotate:-7deg;width:.46em;height:.46em")])
        petals = "".join(f'<span class="fw-p" aria-hidden="true" style="left:{x}%;top:{y}%;animation-delay:-{d}s;animation-duration:{t}s"></span>'
                         for x, y, d, t in [(18, 5, 0.4, 4.2), (42, 50, 1.9, 3.6), (66, -8, 3.1, 4.8), (88, 30, 0.9, 3.9), (104, 8, 2.6, 4.4), (55, 82, 1.2, 5.1)])
        inner = (f'<span class="st-word">{ghosts}<span class="fw-gold">{text}</span>'
                 f'<span class="fw-omega" aria-hidden="true">{text}</span>{gos}{petals}</span>')
        return f'<h2 class="st st-{style}">{inner}</h2>{ver}'
    if style == "kunigami":
        ws = [("WILD CARD", "cold", "top:10%;left:103%"), ("WILD CARD", "cold", "top:78%;right:102%"),
              ("HERO", "hot", "top:-6%;right:104%"), ("HERO", "hot", "top:84%;left:100%")]
        words = "".join(f'<span class="ku-ws {c}" aria-hidden="true" style="{st}">{w}</span>' for w, c, st in ws)
        inner = (f'<span class="st-word"><span class="ku-fan" aria-hidden="true">'
                 + "".join(f'<span class="ku-c c{i}">{_ace_svg(su)}</span>' for i, su in enumerate("hcds", 1))
                 + f'</span><span class="ku-cold">{text}</span>'
                 f'<span class="ku-scan" aria-hidden="true">{text}</span><span class="ku-hot" aria-hidden="true">{text}</span>{words}</span>')
        return f'<h2 class="st st-{style}">{inner}</h2>{ver}'
    if style == "rin":
        inner = (f'<span class="st-word">{rin_spikes_svg()}<span class="rin-glow">{text}</span><span class="rin-water" aria-hidden="true">{text}</span><span class="rin-foam" aria-hidden="true">{text}</span>'
                 f'<span class="rin-dglow" aria-hidden="true">{text}</span><span class="rin-destroyer" aria-hidden="true">{text}</span>'
                 f'<span class="rin-ws" aria-hidden="true" style="top:4%;left:108%;transform:rotate(-6deg);animation-delay:-0.0s">KILL...</span><span class="rin-ws" aria-hidden="true" style="top:58%;left:112%;transform:rotate(4deg);animation-delay:-1.5s">DESTROY...</span><span class="rin-ws" aria-hidden="true" style="top:96%;left:78%;transform:rotate(-3deg);animation-delay:-3.0s">ONE MORE...</span><span class="rin-ws" aria-hidden="true" style="top:-14%;left:66%;transform:rotate(5deg);animation-delay:-4.5s">KILL!</span><span class="rin-ws" aria-hidden="true" style="top:40%;right:112%;transform:rotate(-4deg);animation-delay:-2.2s">DESTROY...</span><span class="rin-ws" aria-hidden="true" style="top:92%;right:98%;transform:rotate(3deg);animation-delay:-5.2s">KILL...</span></span>')
    elif style == "blackflash":
        bolts_a = _bolt_set(7, [(2, 12, 98, 27), (30, -4, 56, 44)])
        bolts_b = _bolt_set(19, [(98, 9, 2, 31), (74, -4, 84, 44)])
        inner = (f'<span class="st-word"><span class="bf-text">{text}</span>'
                 f'<svg class="bf-bolts a" viewBox="0 0 100 40" preserveAspectRatio="none" aria-hidden="true">{bolts_a}</svg>'
                 f'<svg class="bf-bolts b" viewBox="0 0 100 40" preserveAspectRatio="none" aria-hidden="true">{bolts_b}</svg></span>')
    else:
        inner = f'<span class="st-word ember">{text}</span>'
    return f'<h2 class="st st-{style}">{inner}</h2>{ver}'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site-url", required=True, help="public HTTPS base URL of the site, no trailing slash")
    ap.add_argument("--release-root", default=[], action="append",
                    help="mod_id=folder holding that mod's variant zips (repeatable)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--config", default=os.path.join(HERE, "mods_config.json"))
    ap.add_argument("--draft", action="store_true")
    ap.add_argument("--updated-at", default=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    a = ap.parse_args()

    site = a.site_url.rstrip("/")
    parts = urlsplit(site)
    if parts.scheme != "https" or not parts.hostname:
        sys.exit("site URL must be public https")
    origin = f"https://{parts.hostname.lower()}" + (f":{parts.port}" if parts.port else "")
    roots = dict(r.split("=", 1) for r in a.release_root)

    cfg = json.load(open(a.config, encoding="utf-8"))
    # Only clear what this script generates; other folders under --out (browser tools) stay.
    os.makedirs(a.out, exist_ok=True)
    for name in GENERATED:
        target = os.path.join(a.out, name)
        if os.path.isdir(target):
            shutil.rmtree(target)
        elif os.path.exists(target):
            os.remove(target)
    for mod in cfg["mods"]:  # share pages (docs/<mod id>/), also of mods that were taken down
        shutil.rmtree(os.path.join(a.out, mod["id"]), ignore_errors=True)

    descriptor_url = f"{site}/dmm-source.json"
    source_id = cfg["sourceId"]
    write_json(os.path.join(a.out, "dmm-source.json"), {
        "format": "dmm-source",
        "protocolVersion": "1.0",
        "sourceId": source_id,
        "name": cfg["name"],
        "gameId": "deadlock",
        "description": cfg["description"],
        "iconUrl": "./media/icon.png",
        "homepageUrl": f"{site}/",
        "catalog": {"kind": "static", "indexUrl": "./catalog.json"},
        "networkOrigins": {"api": [origin], "downloads": [origin], "media": [origin]},
    })
    os.makedirs(os.path.join(a.out, "media"), exist_ok=True)
    shutil.copy(os.path.join(HERE, "media", "icon.png"), os.path.join(a.out, "media", "icon.png"))

    items, page_mods = [], []
    for mod in cfg["mods"]:
        if not mod.get("cleared") and not a.draft:
            print(f"SKIP {mod['id']}: not cleared for sharing")
            continue
        rel = mod["release"]
        src_dir = roots.get(mod["id"]) or sys.exit(f"--release-root {mod['id']}=FOLDER missing")
        files_rel = f"files/{rel['filesDir']}"
        os.makedirs(os.path.join(a.out, files_rel))
        artifacts, components, links = [], [], []
        for v in rel["variants"]:
            src = os.path.join(src_dir, v["filename"])
            with zipfile.ZipFile(src) as z:
                names = [i.filename for i in z.infolist() if not i.is_dir()]
                bad = z.testzip()
            if bad or names != [v["vpkPath"]]:
                sys.exit(f"{src}: zip must hold exactly {v['vpkPath']} (has {names}, bad={bad})")
            dst = os.path.join(a.out, files_rel, v["filename"])
            shutil.copyfile(src, dst)
            digest, size = sha256_size(dst)
            artifacts.append({
                "id": v["artifactId"], "filename": v["filename"], "format": "zip",
                "download": {"url": f"../{files_rel}/{v['filename']}"},
                "size": size, "hashes": {"sha256": digest},
            })
            components.append({"id": v["id"], "label": v["label"],
                               "files": [{"artifactId": v["artifactId"], "path": v["vpkPath"]}]})
            install = ("deadlock-mod-manager://sources/install?url=" + enc(descriptor_url)
                       + "&source=" + enc(source_id) + "&listing=" + enc(mod["id"])
                       + "&artifact=" + enc(v["artifactId"]))
            links.append({"label": v["label"], "install": install, "default": v.get("default", False),
                          "zip": f"./{files_rel}/{v['filename']}", "size": size, "sha256": digest})
        if len(rel["variants"]) == 1:
            installation = {"mode": "manual"}
        else:
            defaults = [v["id"] for v in rel["variants"] if v.get("default")]
            installation = {
                "mode": "components",
                "components": components,
                "requiredComponents": [],
                "choiceGroups": [{
                    "id": "variant", "label": rel["choiceLabel"], "minSelections": 1, "maxSelections": 1,
                    "componentIds": [v["id"] for v in rel["variants"]], "defaultComponentIds": defaults,
                }],
            }
        img_rel = f"media/{mod['image']}"
        shutil.copy(os.path.join(HERE, "media", mod["image"]), os.path.join(a.out, img_rel))
        for key in ("headerVideo", "headerPoster", "headerAlt"):
            if (mod.get("special") or {}).get(key):
                shutil.copy(os.path.join(HERE, "media", mod["special"][key]), os.path.join(a.out, "media", mod["special"][key]))
        description = open(os.path.join(HERE, "descriptions", mod["descriptionFile"]), encoding="utf-8").read().strip()
        for v, l in zip(rel["variants"], links):
            # Plain VPK for drag-and-drop onto stable DMM.
            vname = v["vpkPath"].rsplit("/", 1)[-1]
            with zipfile.ZipFile(os.path.join(src_dir, v["filename"])) as z:
                data = z.read(v["vpkPath"])
            with open(os.path.join(a.out, files_rel, vname), "wb") as f:
                f.write(data)
            l["vpk"] = f"./{files_rel}/{vname}"
            l["vpkSize"] = len(data)
            l["vpkSha256"] = hashlib.sha256(data).hexdigest()
        detail = {
            "id": mod["id"], "title": mod["title"], "availability": "available", "isNsfw": mod["isNsfw"],
            "description": description, "descriptionFormat": "markdown", "author": mod.get("author", cfg["author"]),
            "contentType": mod["contentType"], "tags": mod["tags"], "images": [f"../{img_rel}"],
            "homepageUrl": f"{site}/#{mod['id']}", "updatedAt": a.updated_at,
            "release": {
                "id": rel["id"], "contentRevision": rel["contentRevision"], "version": rel["version"],
                "publishedAt": a.updated_at, "changelog": rel["changelog"],
                "artifacts": artifacts, "installation": installation,
            },
        }
        if mod.get("hero"):
            detail["hero"] = mod["hero"]
        write_json(os.path.join(a.out, "mods", f"{mod['id']}.json"), detail)
        items.append({"id": mod["id"], "title": mod["title"], "availability": "available",
                      "isNsfw": mod["isNsfw"], "author": mod.get("author", cfg["author"]), "contentType": mod["contentType"],
                      "tags": mod["tags"], "detailUrl": f"./mods/{mod['id']}.json"})
        page_mods.append({"mod": mod, "img": img_rel, "links": links, "version": rel["version"]})

    snapshot = "snap-" + hashlib.sha256(json.dumps(items, sort_keys=True).encode()
                                        + json.dumps([m["links"] for m in page_mods], sort_keys=True).encode()).hexdigest()[:16]
    write_json(os.path.join(a.out, "catalog.json"), {"snapshotId": snapshot, "items": items})
    open(os.path.join(a.out, ".nojekyll"), "w").close()

    add_link = "deadlock-mod-manager://sources/add?url=" + enc(descriptor_url)
    site_head = write_share_pages(a.out, site, cfg, page_mods)
    write_page(os.path.join(a.out, "index.html"), cfg, descriptor_url, add_link, page_mods, site_head)
    write_json(os.path.join(a.out, "links.json"), {
        "descriptor": descriptor_url, "addSource": add_link,
        "mods": {m["mod"]["id"]: m["links"] for m in page_mods},
    })
    print(json.dumps({"descriptor": descriptor_url, "origin": origin, "snapshot": snapshot,
                      "mods": [m["mod"]["id"] for m in page_mods]}, indent=2))


def embed_head(site_name, title, text, url, image, size, color, blocks):
    """Head tags for link previews: Open Graph for every chat app, plus Discord's component embed
    (docs.discord.com/developers/link-previews/component-embeds), which can hold buttons."""
    e = html.escape
    payload = json.dumps({"component": {"type": 17, "accent_color": int(color[1:], 16), "components": blocks}},
                         ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    if len(payload.encode()) > 3000:
        sys.exit(f"Discord embed for {url} is over 3000 bytes")
    dims = (f'<meta property="og:image:width" content="{size[0]}">\n'
            f'<meta property="og:image:height" content="{size[1]}">\n') if size else ""
    return f"""<meta property="og:site_name" content="{e(site_name)}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(text)}">
<meta property="og:url" content="{e(url)}">
<meta property="og:image" content="{e(image)}">
{dims}<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="{e(color)}">
<script id="discord:component-embed" type="application/json">{payload}</script>"""


def jpeg_size(path):
    data, i = open(path, "rb").read(), 2
    while data[:2] == b"\xff\xd8" and i < len(data) - 9:
        marker, length = data[i + 1], int.from_bytes(data[i + 2:i + 4], "big")
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            return int.from_bytes(data[i + 7:i + 9], "big"), int.from_bytes(data[i + 5:i + 7], "big")
        i += 2 + length
    return None


def write_share_pages(out, site, cfg, page_mods):
    """docs/<mod id>/index.html: a link that previews as that mod, then opens its card.
    (Everything after # never reaches the server, so /#joker can only show the site's own preview.)
    Returns the head tags for the main page."""
    e = html.escape
    gallery, buttons = [], []
    for m in page_mods:
        mod, mid = m["mod"], m["mod"]["id"]
        picture = os.path.join(HERE, "media", "embed", f"{mid}.jpg")  # tools/make_embeds.js
        if not os.path.exists(picture):
            picture = os.path.join(HERE, "media", mod["image"])
        name = f"embed_{mid}{os.path.splitext(picture)[1]}"
        shutil.copy(picture, os.path.join(out, "media", name))
        # ?v= changes with the picture, so chat apps don't keep showing an old one.
        image = f"{site}/media/{name}?v={sha256_size(picture)[0][:8]}"
        url, card = f"{site}/{mid}/", f"{site}/#{mid}"
        text = open(os.path.join(HERE, "descriptions", mod["descriptionFile"]), encoding="utf-8").read().strip()
        text = text.split("\n\n")[0].replace("**", "")
        title = mod["title"]
        rows = [{"type": 2, "style": 5, "label": "Download" if len(m["links"]) == 1 else l["label"].split(":")[0],
                 "url": f"{site}/{l['vpk'][2:]}"} for l in m["links"]]
        rows.append({"type": 2, "style": 5, "label": "Open mod page", "url": card})
        blocks = [
            {"type": 12, "items": [{"media": {"url": image}, "description": title}]},
            {"type": 10, "content": f"## [{title}]({card})\n{text}\n-# {m['version']} · {cfg['name']} · Deadlock mod"},
        ] + [{"type": 1, "components": rows[i:i + 5]} for i in range(0, len(rows), 5)]
        head = embed_head(cfg["name"], title, text, url, image, jpeg_size(picture), mod.get("embedColor", "#e8543a"), blocks)
        os.makedirs(os.path.join(out, mid))
        with open(os.path.join(out, mid, "index.html"), "w", encoding="utf-8") as f:
            f.write(f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{e(title)} - {e(cfg['name'])}</title>
{head}
<style>body {{ background: #0f0d0e; color: #eee; font: 16px system-ui, sans-serif; padding: 24px; }} a {{ color: inherit; }}</style>
<script>location.replace("../#{mid}");</script>
</head>
<body><a href="../#{e(mid)}">Open {e(title)}</a></body>
</html>
""")
        gallery.append({"media": {"url": image}, "description": title})
        buttons.append({"type": 2, "style": 5, "label": title, "url": card})
    if not page_mods:
        return ""
    names = ", ".join(m["mod"]["title"] for m in page_mods)
    text = f"Deadlock mods for friends: {names}."
    blocks = ([{"type": 10, "content": f"## [{cfg['name']}]({site}/)\n{text}"},
               {"type": 12, "items": gallery[:10]}]
              + [{"type": 1, "components": buttons[i:i + 5]} for i in range(0, len(buttons), 5)])
    return embed_head("Deadlock mods", cfg["name"], text, f"{site}/", gallery[-1]["media"]["url"], None, "#e8543a", blocks)


def write_page(path, cfg, descriptor_url, add_link, page_mods, site_head=""):
    e = html.escape
    cards = []
    for m in page_mods:
        mod = m["mod"]
        btns = "\n".join(
            f'<a class="btn" href="{e(l["install"])}">Install {e(l["label"])}</a>'
            for l in m["links"])
        zips = "\n".join(
            f'<a class="btn{" primary" if l["default"] or len(m["links"]) == 1 else ""}" href="{e(l["vpk"])}" download>Download {e(l["label"].split(":")[0])} .vpk ({l["vpkSize"] / 1e6:.1f} MB)</a>'
            for l in m["links"])
        desc = open(os.path.join(HERE, "descriptions", mod["descriptionFile"]), encoding="utf-8").read()
        intro = "</p><p>".join(e(x) for x in desc.strip().split("\n\n")[:2]).replace("**", "")
        sp = mod.get("special") or {}
        if sp.get("headerVideo"):
            header = (f'<div class="hero-media"><video src="./media/{e(sp["headerVideo"])}" poster="./media/{e(sp.get("headerPoster", mod["image"]))}" '
                      f'autoplay loop muted playsinline></video>'
                      + (f'<span class="credit">{e(sp["credit"])}</span>' if sp.get("credit") else "") + '</div>')
        else:
            header = f'<img src="./{e(m["img"])}" alt="{e(mod["title"])}" style="object-position: {e(mod.get("imageFocus", "center"))}">'
            if sp.get("headerAlt"):
                # Second picture that fades in over the first (Rin: shown while the Destroyer side is winning).
                header = (f'<div class="hero-media">{header}<img class="hero-alt {e(sp.get("headerAltAnim", ""))}" src="./media/{e(sp["headerAlt"])}" '
                          f'alt="" aria-hidden="true" style="object-position: {e(sp.get("headerAltFocus", "center"))}"></div>')
        if sp.get("title"):
            title_html = special_title(sp["title"], mod["title"], m["version"])
        else:
            title_html = f'<h2>{e(mod["title"])} <span class="ver">{e(m["version"])}</span></h2>'
        cards.append(f"""
<section class="card{(' special special-' + sp['title']['style']) if sp.get('title') else (' special' if sp else '')}" id="{e(mod['id'])}">
  {header}
  <div class="body">
    {title_html}
    <p>{intro}</p>
    {'<p class="hint">Pick one version. Only enable one at a time.</p>' if len(m["links"]) > 1 else ''}
    <h3>Install (normal DMM)</h3>
    <div class="btns">{zips}</div>
    <p class="small">Drag the .vpk onto the DMM window, type a name and press <b>Add</b>.</p>
    <h3>One click (DMM Nightly, or 2.4 and newer)</h3>
    <div class="btns">{btns}</div>
  </div>
</section>""")
    # Browser tools hosted next to the source (folders under docs/ that this script never rewrites).
    tools_html = "".join(f"""
<section class="card" id="tool-{e(tl['id'])}">
  <div class="body">
    <h2>{e(tl['title'])} <span class="ver">tool</span></h2>
    <p>{e(tl['text'])}</p>
    <div class="btns"><a class="btn primary" href="./{e(tl['path'])}">Open {e(tl['title'])}</a></div>
  </div>
</section>""" for tl in cfg.get("tools", []))
    special_css = ""
    special_svg = ""
    if any((x["mod"].get("special") or {}).get("title") for x in page_mods):
        font_b64 = base64.b64encode(open(os.path.join(HERE, "media", "fonts", "anton_title.woff2"), "rb").read()).decode()
        special_css = ('@font-face { font-family: "StTitle"; src: url(data:font/woff2;base64,' + font_b64
                       + ') format("woff2"); font-display: block; }' + SPECIAL_CSS + RIN_CSS + rin_css() + JOKER_CSS + FLOWERY_CSS)
        special_svg = RIPPLE_SVG
    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{e(cfg['name'])}</title>
{site_head}
<link rel="icon" href="./media/icon.png">
<style>
:root {{ color-scheme: dark; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; font: 16px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif; background: #0d0b0d; color: #eee; }}
main {{ max-width: 860px; margin: 0 auto; padding: 32px 20px 60px; }}
header {{ display: flex; gap: 16px; align-items: center; }}
header img {{ width: 64px; height: 64px; border-radius: 12px; }}
h1 {{ margin: 0; font-size: 28px; }}
.steps {{ background: #1a1517; border: 1px solid #3a2226; border-radius: 12px; padding: 16px 20px; margin: 24px 0; }}
.steps ol {{ margin: 8px 0 0; padding-left: 20px; }}
.btn {{ display: inline-block; padding: 10px 16px; margin: 4px 6px 4px 0; border-radius: 8px; background: #2a2226;
  color: #fff; text-decoration: none; border: 1px solid #55333a; font-weight: 600; }}
.btn:hover {{ background: #3a2a30; }}
.btn.primary {{ background: #c8182a; border-color: #e0303f; }}
.btn.primary:hover {{ background: #e0303f; }}
.card {{ background: #161214; border: 1px solid #2e2427; border-radius: 14px; overflow: hidden; margin-top: 24px; }}
.card img {{ display: block; width: 100%; max-height: 360px; object-fit: cover; }}
.card .body {{ padding: 18px 20px; }}
.card h2 {{ margin: 0 0 6px; }}
.ver {{ font-size: 14px; color: #c99; font-weight: 500; }}
.hint {{ color: #ccc; margin: 8px 0 4px; }}
h3 {{ font-size: 15px; margin: 16px 0 4px; color: #f2c4c8; }}
.card.special {{ border: 2px solid #ff7417; box-shadow: 0 0 0 4px #2a0a03, 0 0 28px rgba(255, 116, 23, .35); }}
.hero-media {{ position: relative; }}
.hero-media video {{ display: block; width: 100%; aspect-ratio: 16 / 9; object-fit: cover; background: #000; }}
.hero-media .credit {{ position: absolute; right: 10px; top: 8px; font-size: 12px; color: #effff1; background: rgba(18, 60, 26, .55); padding: 2px 8px; border-radius: 6px;
  border: 1px solid #5dff7a; box-shadow: 0 0 8px rgba(93, 255, 122, .6), inset 0 0 6px rgba(93, 255, 122, .35); text-shadow: 0 0 4px rgba(93, 255, 122, .6); }}
{special_css}
.sr {{ position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }}
.small {{ font-size: 13px; color: #aaa; }}
.small a, .steps a:not(.btn) {{ color: #ff8a95; }}
code {{ background: #241c1f; padding: 2px 6px; border-radius: 6px; word-break: break-all; }}
</style>
</head>
<body>
{special_svg}
<main>
<header><img src="./media/icon.png" alt=""><div><h1>{e(cfg['name'])}</h1><div class="small">{e(cfg['description'])}</div></div></header>
<div class="steps">
  <strong>How to install</strong>
  <ol>
    <li>Get <a href="https://deadlockmods.app/">Deadlock Mod Manager</a> (DMM).</li>
    <li>Under the mod you want, press <b>Download</b> and drag the .vpk onto the DMM window. Type a name and press <b>Add</b>.</li>
    <li>Only enable one version of a mod at a time.</li>
  </ol>
  <p class="small">On DMM Nightly (or 2.4 and newer once it is out) you can instead <a href="{e(add_link)}">add For friends as a mod source</a> once and use the one-click buttons, and updates arrive automatically. If DMM asks, press <b>Add</b>. Manual: <b>Settings &gt; Mods &gt; Mod sources &gt; Add source</b>, paste <code>{e(descriptor_url)}</code>.</p>
</div>
{''.join(cards) if cards else '<section class="card"><div class="body"><h2>Mods coming soon</h2><p>Nothing here yet. Check back later.</p></div></section>'}
{tools_html}
</main>
</body>
</html>
"""
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(page)


if __name__ == "__main__":
    main()
