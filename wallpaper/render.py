#!/usr/bin/env python3
"""Draws the two wallpapers of bonpland: sheets of glass that hang like the cables of a suspension bridge, at dusk.
Our own drawing. python3 render.py [WIDTH] writes bonpland-{light,dark}.jpg next to this file."""
import pathlib, sys
import numpy as np
from PIL import Image

W = int(sys.argv[1]) if len(sys.argv) > 1 else 3840
H = W * 9 // 16
x = ((np.arange(W) + .5) / W).astype(np.float32)            # 0..1
y = ((np.arange(H) + .5) / H).astype(np.float32)[:, None]
px = 1 / H                                                  # one pixel, in heights

def rgb(code): return np.array([int(code[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)
def smooth(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)
def ramp(stops, t):
    at = [p for p, _ in stops]
    return np.stack([np.interp(t, at, [rgb(c)[i] for _, c in stops]).astype(np.float32) for i in range(3)], -1)

# Each cable: two towers (x0, height0, x1, height1) and how far it sags between them; y grows downwards.
CABLES = [(-.55, .02, .62, -.10, .46), (-.30, .08, .93, -.02, .66), (-.05, -.30, 1.38, .06, .90),
          (.10, .42, 1.30, .02, .68), (.30, .78, 1.55, -.05, .50), (-.45, .50, .75, .86, .30)]

def curve(x0, y0, x1, y1, sag):
    t = (x - x0) / (x1 - x0)
    k = 2.2  # a true catenary, not a parabola
    hang = (np.cosh(k / 2) - np.cosh(k * (t - .5))) / (np.cosh(k / 2) - 1)
    return (y0 + (y1 - y0) * t + sag * hang).astype(np.float32)

def paint(sky, sheets, glow, edge, shade):
    # sky: a diagonal of colour with two soft lights
    d = np.clip(.62 * x + .55 * y - .08, 0, 1)
    img = ramp(sky, d)
    for cx, cy, r, colour, a in glow:
        g = np.exp(-(((x - cx) * 16 / 9) ** 2 + (y - cy) ** 2) / r ** 2)[..., None]
        img += (rgb(colour) - img) * g * a
    for n, (cable, (near, far, alpha, lit)) in enumerate(zip(CABLES, sheets)):
        line = curve(*cable)
        slope = np.gradient(line, x * 16 / 9).astype(np.float32)
        s = (y - line) / np.sqrt(1 + slope ** 2)            # distance to the cable, positive under it
        inside = smooth(-px, px, s)
        # the body of the pane: dense by its edge, melting away below it
        depth = np.clip(s / .42, 0, 1)
        along = smooth(.0, 1.0, x + .12 * np.sin(n * 2.1))
        body = ramp([(0, near), (1, far)], along)
        a = inside * (alpha * (1 - .86 * smooth(0, 1, depth)))
        # the shadow the pane drops above itself, on the one behind
        img *= (1 - shade * np.exp(-np.clip(-s, 0, None) / .045) * (1 - inside))[..., None]
        img += (body - img) * a[..., None]
        # light inside the glass, just under the edge
        rim = inside * np.exp(-np.clip(s, 0, None) / .022) * .30 * lit
        # the sharp edge, brighter where the light falls on it, and its halo
        fall = (.30 + .70 * np.exp(-((x - (.28 + .11 * n)) / .34) ** 2)) * lit
        core = np.exp(-((s - 1.6 * px) / (1.25 * px)) ** 2) * fall
        halo = np.exp(-np.abs(s) / .0085) * .22 * fall
        light = np.clip(rim * fall + halo + core * .92, 0, 1)[..., None]
        img += (rgb(edge) - img) * light
        # a second, thinner reflection, the thickness of the pane
        thick = np.exp(-((s - .016 - .004 * np.sin(5 * x + n))  / (1.1 * px)) ** 2) * fall * .34
        img += (rgb(edge) - img) * thick[..., None]
    # corners a little darker, then fine grain that also hides the steps of the gradients
    img *= (1 - .10 * smooth(.45, 1.15, np.sqrt(((x - .5) * 1.25) ** 2 + (y - .46) ** 2)))[..., None]
    noise = np.random.default_rng(7).standard_normal((H, W), np.float32)
    img += (noise * (1.25 / 255))[..., None]
    return Image.fromarray((np.clip(img, 0, 1) * 255 + .5).astype(np.uint8))

LIGHT = dict(
    sky=[(0, '5b6f93'), (.34, 'b9a9b4'), (.62, 'f2cdb0'), (1, 'f6e3cd')],
    glow=[(.80, .16, .55, 'fff2dc', .85), (.05, .95, .60, '3f6f86', .70), (.62, 1.05, .50, 'd9794f', .45)],
    sheets=[('6d7fa6', 'e8c3b4', .55, .80), ('a65a4a', 'f0b27a', .62, .95), ('3d5a80', 'd99a86', .50, .85),
            ('e39a63', 'fbdcae', .60, 1.00), ('2f6074', 'c96f55', .66, .95), ('27415f', '8d6f8c', .60, .75)],
    edge='fffaf2', shade=.10)
DARK = dict(
    sky=[(0, '070b1a'), (.36, '14183a'), (.66, '3a2142'), (1, '1a1024')],
    glow=[(.78, .20, .52, 'a8552f', .60), (.06, .92, .62, '0f4a5c', .75), (.60, 1.08, .48, '7a2f2a', .55)],
    sheets=[('1d2750', '6d3b52', .62, .55), ('5a2430', 'b8673a', .66, .80), ('101c3c', '5b2f4e', .58, .60),
            ('8c4526', 'd8934e', .60, .85), ('0d3644', '6a2a2c', .72, .75), ('081426', '2b1d3d', .72, .50)],
    edge='ffe3c4', shade=.22)

if __name__ == '__main__':
    here = pathlib.Path(__file__).parent
    for name, look in ('light', LIGHT), ('dark', DARK):
        out = here / f'bonpland-{name}.jpg'
        paint(**look).save(out, quality=88, subsampling=0, optimize=True, progressive=True)
        print(out.name, out.stat().st_size // 1024, 'KB')
