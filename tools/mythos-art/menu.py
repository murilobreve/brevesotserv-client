#!/usr/bin/env python3
"""The small pieces of the Menu Mythos's tiles (modules/game_brevespanel):
the point that says whether the bot is on, the number on the three dots and the
light on the block.

    python3 tools/mythos-art/menu.py        # writes data/images/mythos/*.png
"""
import math
import os
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', '..', 'data', 'images', 'mythos')


def ball(size, dark, mid, light, rim=(12, 10, 8), up=8):
    """A small lit ball with a dark rim, like the red one (dot.png)."""
    n = size * up
    im = Image.new('RGBA', (n, n))
    px, c, r = im.load(), (n - 1) / 2, n / 2 - up * .35
    for y in range(n):
        for x in range(n):
            d = math.hypot(x - c, y - c) / r
            if d > 1:
                continue
            if d > .74:
                px[x, y] = rim + (235,)
                continue
            # (the light comes from above, on the left)
            h = max(0, 1 - math.hypot(x - c * .72, y - c * .62) / (r * 1.15))
            a, b = (dark, mid) if h < .5 else (mid, light)
            t = h * 2 if h < .5 else h * 2 - 1
            px[x, y] = tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3)) + (255,)
    return im.resize((size, size), Image.LANCZOS)


def ring(size, color, width=1.5, up=8):
    """The point that is off: the same place, a dim ring, dark inside."""
    n = size * up
    im = Image.new('RGBA', (n, n))
    px, c, r = im.load(), (n - 1) / 2, n / 2 - up * .35
    for y in range(n):
        for x in range(n):
            d = math.hypot(x - c, y - c)
            if d > r:
                continue
            if d > r - up * .8:
                px[x, y] = (12, 10, 8, 235)
            elif d > r - up * (.8 + width):
                px[x, y] = color + (255,)
            else:
                px[x, y] = (22, 20, 20, 255)
    return im.resize((size, size), Image.LANCZOS)


def light(size=48, line=3, gold=(255, 205, 110)):
    """The light inside the block's gold line: strongest at the line, almost
    nothing in the middle (nine-slice, border 20)."""
    im = Image.new('RGBA', (size, size))
    px = im.load()
    for y in range(size):
        for x in range(size):
            d = min(x, y, size - 1 - x, size - 1 - y) - line
            if d < -1:
                continue
            a = .46 * math.exp(-(max(d, 0) / 2.4) ** 2) + .44 * math.exp(-max(d, 0) / 7.5) + .05
            px[x, y] = gold + (round(255 * min(1, a) * (.5 if d < 0 else 1)),)
    return im


if __name__ == '__main__':
    ball(10, (30, 110, 34), (74, 205, 78), (206, 255, 190)).save(os.path.join(OUT, 'dot_on.png'))
    ring(10, (150, 141, 124)).save(os.path.join(OUT, 'dot_off.png'))
    ball(16, (150, 34, 24), (214, 62, 44), (240, 112, 92)).save(os.path.join(OUT, 'dot_count.png'))
    light().save(os.path.join(OUT, 'menu_light.png'))
