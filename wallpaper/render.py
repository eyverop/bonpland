#!/usr/bin/env python3
"""Draws the two wallpapers of bonpland: folds of silk with edges of glass that leave the lower left corner together and
open towards the upper right, in the colours of the strait: the red of the bridge, the fog and the sea. Our own drawing.
python3 render.py [WIDTH] writes bonpland-{light,dark}.jpg next to this file."""
import pathlib, sys
import numpy as np
from PIL import Image

W = int(sys.argv[1]) if len(sys.argv) > 1 else 3840
H = W * 9 // 16
x = ((np.arange(W) + .5) / H).astype(np.float32)            # in heights: 0..16/9
y = ((np.arange(H) + .5) / H).astype(np.float32)[:, None]
px = 1 / 2160                                               # one pixel of a 4K screen, in heights

def rgb(code): return np.array([int(code[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)
def smooth(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)
def ramp(stops, t):
    at = [p for p, _ in stops]
    return np.stack([np.interp(t, at, [rgb(c)[i] for _, c in stops]).astype(np.float32) for i in range(3)], -1)

# The edges, from the top one to the bottom one: height at the left, rise, swing, waves and phase of an S. Sines, so that the
# curvature never jumps; each with its own swing and phase, so that they open like a fan instead of running side by side.
EDGES = [(.99, 1.04, .120, 1.02, .00),
         (1.04, .84, .112, .96, .62),
         (1.11, .66, .086, 1.10, 1.22),
         (1.17, .46, .060, 1.00, 1.95)]

def edge(values):
    start, rise, swing, waves, phase = values
    u = x * (9 / 16)
    return (start - rise * u + swing * np.sin(2 * np.pi * waves * u + phase)).astype(np.float32)

def paint(sky, folds, rim, spark, shade):
    lines = [edge(v) for v in EDGES]
    # the sky above the first edge, calm, so that the bar reads well
    img = ramp(sky, np.clip(.50 * x + .35 * y, 0, 1))
    for n, (line, stops) in enumerate(zip(lines, folds)):
        slope = np.gradient(line, x).astype(np.float32)
        norm = np.sqrt(1 + slope ** 2)
        s = (y - line) / norm                                 # distance to this edge, positive under it
        below = lines[n + 1] if n + 1 < len(lines) else line + .34
        v = np.clip((y - line) / np.maximum(below - line, .04), 0, 1)  # 0 at this edge, 1 at the next
        # the satin of the fold: colour along it, and the light of a rounded surface across it
        body = ramp(stops, np.clip(x / 1.78 + .16 * (v - .5), 0, 1))
        turn = .5 + .5 * np.sin(2.6 * x + 1.7 * n + 2.2 * v)
        wide = .26 + .16 * np.sin(1.9 * x + 2.9 * n + 1)
        fold = .84 + .30 * np.exp(-((v - .22 - .34 * turn) / wide) ** 2) - .24 * smooth(.3, 1, v) - .10 * np.exp(-((v - .62 + .25 * turn) / .12) ** 2)
        body = body * fold[..., None]
        body += (1 - body) * (np.exp(-((v - .16 - .34 * turn) / .11) ** 2) * .14 * turn)[..., None]
        inside = smooth(-px, px, s)
        # the wide soft shadow that this fold drops behind itself
        img *= (1 - shade * np.exp(-np.clip(-s, 0, None) / .075) * (1 - inside))[..., None]
        img += (body - img) * inside[..., None]
        # the sheet of glass along the edge: 18 px thick, thinner where it turns away
        thick = (18 + 6 * np.sin(3.1 * x + 2.3 * n)).astype(np.float32) * px
        glass = inside * (1 - smooth(thick - 1.5 * px, thick + 1.5 * px, s))
        depth = np.clip(s / thick, 0, 1)
        lit = (.20 + .80 * np.exp(-((x - (.38 + .29 * n)) / .36) ** 2) + .55 * np.exp(-((x - (1.62 - .2 * n)) / .2) ** 2)).astype(np.float32)
        lit = np.clip(lit, 0, 1)
        tone = ramp(rim, x / 1.78)
        img += (tone - img) * (glass * (.16 + .34 * (1 - depth) ** 2 + .22 * depth ** 6) * (.55 + .45 * lit))[..., None]
        # specular edge, inner reflection and the dim far side of the glass
        core = np.exp(-((s - 1.4 * px) / (1.5 * px)) ** 2) * lit
        inner = np.exp(-((s - thick + 3 * px) / (1.3 * px)) ** 2) * np.clip(1.1 - lit, 0, 1) * .55 * (s > 0)
        inner += np.exp(-((s - .45 * thick) / (2.2 * px)) ** 2) * lit * .28
        halo = np.exp(-np.abs(s) / (12 * px)) * .30 * lit
        light = np.clip(core + inner + halo, 0, 1)[..., None]
        img += (rgb(spark) - img) * light
        img *= (1 - .16 * np.exp(-((s - thick - 5 * px) / (6 * px)) ** 2) * inside)[..., None]
    img *= (1 - .09 * smooth(.55, 1.25, np.sqrt((x - .89) ** 2 * .7 + (y - .48) ** 2)))[..., None]
    rng = np.random.default_rng(7)                            # grain before going down to 8 bits: no bands
    noise = rng.random((H, W), np.float32) - rng.random((H, W), np.float32)
    img += (noise * (1.6 / 255))[..., None]
    return Image.fromarray((np.clip(img, 0, 1) * 255 + .5).astype(np.uint8))

LIGHT = dict(
    sky=[(0, '8a8079'), (.45, 'ada198'), (1, 'c9bbad')],
    folds=[[(0, '6e3f2e'), (.35, 'a8674a'), (.7, 'd29a78'), (1, '9a6450')],     # weathered copper, the one accent
           [(0, 'e9e1d3'), (.45, 'faf6ec'), (.75, 'd9cfbf'), (1, 'a2968a')],    # fog
           [(0, '34423a'), (.4, '5d6e60'), (.7, '9aa793'), (1, 'd3d8c6')],      # sage on the water
           [(0, '241a26'), (.45, '453347'), (.75, '6d5568'), (1, 'ab97a0')]],   # plum dusk
    rim=[(0, 'f4dcc8'), (.5, 'fff7ea'), (1, 'eee6d2')], spark='fffdf6', shade=.26)
DARK = dict(
    sky=[(0, '0b0908'), (.5, '15110f'), (1, '221a16')],
    folds=[[(0, '190c08'), (.35, '4a2618'), (.7, '7c4730'), (1, '2a160f')],
           [(0, '141110'), (.45, '2b2520'), (.75, '4c433a'), (1, '1a1614')],
           [(0, '0a0e0b'), (.4, '1b251e'), (.7, '35423a'), (1, '151c17')],
           [(0, '0b070c'), (.45, '1b121d'), (.75, '30222f'), (1, '120c13')]],
    rim=[(0, 'e0a25e'), (.5, 'ffd590'), (1, 'd8b070')], spark='ffe2ae', shade=.50)

if __name__ == '__main__':
    here = pathlib.Path(__file__).parent
    for name, look in ('light', LIGHT), ('dark', DARK):
        out = here / f'bonpland-{name}.jpg'
        paint(**look).save(out, quality=88, subsampling=0, optimize=True, progressive=True)
        print(out.name, out.stat().st_size // 1024, 'KB')
