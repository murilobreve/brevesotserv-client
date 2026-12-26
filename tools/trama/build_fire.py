"""What makes a big bonus of the Opus a prize (the owner, 2026-12-26: tell the
Algoz from the others so that turning it on feels good), in modules/game_trama/
images: white, coloured at run time (board.lua, FIRE):

    z<n>/fire.png, z<n>/fire_core.png   the fire round a big bonus that is on,
        twelve frames that loop, four to a row (board.lua, FLAME: a frame's size)
    burst.png, spark.png                the moment one turns on

Run from the repository root (needs Pillow and numpy):

    python3 tools/trama/build_fire.py
"""
import math
import os

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, '..', '..', 'modules', 'game_trama', 'images'))
FRAMES, ROW = 12, 4
# zoom step: a frame's width and height, how far down the hexagon's middle is,
# the hexagon (centre to vertex: build_faces.py, BIG), how tall the flames are,
# the size of a pixel
STEPS = {1: (72, 78, 48, 18, 17, 1), 2: (114, 124, 76, 29, 27, 1), 3: (166, 180, 110, 42, 40, 2)}


def field(rng, h, w, sy, sx):
    """a cloud that repeats at its edges, 0 to 1"""
    f = np.fft.fft2(rng.standard_normal((h, w)))
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.fftfreq(w)[None, :]
    f *= np.exp(-2 * math.pi ** 2 * ((fy * sy) ** 2 + (fx * sx) ** 2))
    a = np.real(np.fft.ifft2(f))
    a = a.argsort(axis=None).argsort().reshape(a.shape) / a.size
    return a


def fire(z):
    w, h, middle, r, tall, px = STEPS[z]
    gw, gh = w // px, h // px
    rng = np.random.default_rng(7 + z)
    unit = r / px / 21.0
    # the cloud goes up a whole number of its own heights in the loop
    period = max(FRAMES * 2, int(round(48 * unit / FRAMES)) * FRAMES)
    slow = field(rng, period, gw, 4.2 * unit, 2.3 * unit)
    fast = field(rng, period, gw, 2.6 * unit, 1.5 * unit)
    y, x = np.mgrid[0:gh, 0:gw].astype(float)
    x = (x + 0.5) * px - w / 2
    y = (y + 0.5) * px - middle
    # how far out of the hexagon (its flat sides are above and below)
    d = np.maximum.reduce([np.abs(y), np.abs(x) * math.sqrt(3) / 2 + np.abs(y) / 2]) - r * math.sqrt(3) / 2
    up = np.clip(0.5 - y / (2.2 * r), 0, 1)
    reach = tall * (0.26 + 0.74 * up ** 1.3)
    far = np.clip(d / reach, 0, 2)
    # (from the hexagon's own line outwards: the gold frame stays clean)
    inside = (d > -1.6 * r / 42).astype(float)
    line = np.clip(1.6 - np.abs(d - 0.8 * r / 42) / (1.9 * r / 42), 0, 1)
    outer = Image.new('RGBA', (w * ROW, h * (FRAMES // ROW)), (255, 255, 255, 0))
    core = outer.copy()
    iy = (np.arange(gh)[:, None] + np.zeros((1, gw), int))
    ix = np.arange(gw)[None, :] + np.zeros((gh, 1), int)
    for t in range(FRAMES):
        a = slow[(iy + t * period // FRAMES) % period, ix]
        b = fast[(iy + 2 * t * period // FRAMES) % period, ix]
        n = 0.6 * a + 0.4 * b
        body = np.maximum(np.clip((n - far * 0.86 + 0.1) * 2.8, 0, 1) * inside, line)
        hot = np.clip((n - far * 1.75 - 0.02) * 3.0, 0, 1) * inside
        # a soft light under the flames
        halo = np.clip(1 - np.clip(d, 0, None) / (tall * 0.95), 0, 1) ** 2 * inside * 0.34
        for sheet, alpha in ((outer, np.maximum(np.round(body * 4) / 4 * 0.9, halo)), (core, np.round(hot * 3) / 3)):
            img = Image.fromarray((alpha * 255).astype(np.uint8), 'L').resize((gw * px, gh * px), Image.NEAREST)
            tile = Image.new('RGBA', img.size, (255, 255, 255, 0))
            tile.putalpha(img)
            sheet.paste(tile, (t % ROW * w, t // ROW * h))
    outer.save(os.path.join(OUT, 'z%d' % z, 'fire.png'), optimize=True)
    core.save(os.path.join(OUT, 'z%d' % z, 'fire_core.png'), optimize=True)
    return outer, core


def burst():
    n = 256
    y, x = np.mgrid[0:n, 0:n].astype(float) - (n - 1) / 2
    r = np.hypot(x, y) / (n / 2)
    a = np.arctan2(y, x)
    rng = np.random.default_rng(3)
    ray = np.zeros_like(a)
    for i in range(18):
        at = -math.pi + (i + rng.uniform(-0.25, 0.25)) * 2 * math.pi / 18
        wide = rng.uniform(0.07, 0.15)
        reach = rng.uniform(0.62, 1.0)
        off = np.abs((a - at + math.pi) % (2 * math.pi) - math.pi)
        ray = np.maximum(ray, np.clip(1 - off / wide, 0, 1) * np.clip(1 - r / reach, 0, 1) ** 0.9)
    alpha = np.clip(ray * 1.15 + np.clip(1 - r / 0.6, 0, 1) ** 2 * 0.5, 0, 1)
    img = Image.new('RGBA', (n, n), (255, 255, 255, 0))
    img.putalpha(Image.fromarray((alpha * 255).astype(np.uint8), 'L'))
    img.save(os.path.join(OUT, 'burst.png'), optimize=True)
    # a spark: a hard dot of 4 px in its own light
    n = 16
    y, x = np.mgrid[0:n, 0:n].astype(float) - (n - 1) / 2
    r = np.hypot(x, y)
    alpha = np.clip(1 - r / 7.5, 0, 1) ** 2 * 0.55
    alpha[6:10, 6:10] = 1
    alpha[5:11, 7:9] = 1
    alpha[7:9, 5:11] = 1
    img = Image.new('RGBA', (n, n), (255, 255, 255, 0))
    img.putalpha(Image.fromarray((alpha * 255).astype(np.uint8), 'L'))
    img.save(os.path.join(OUT, 'spark.png'))


def main():
    for z in STEPS:
        fire(z)
    burst()


if __name__ == '__main__':
    main()
