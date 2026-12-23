#!/usr/bin/env python3
"""Draws data/images/ui/kit_buttons.png, the one sheet of every text button.

Rows of 43x20, all from Tibia's own button (data/images/ui/buttons.png):
  0 normal, 20 pressed or chosen, 40 hover, 60 primary, 80 primary hover,
  100 primary pressed.
Run it from the repository; never edit the PNG by hand.
"""
import os
from PIL import Image

UI = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'data', 'images', 'ui')
W, H = 43, 20


def lit(im, face, edge):
    """The stone `face` times as bright, its 1 px bevel `edge` times."""
    out = im.copy()
    px = out.load()
    for y in range(H):
        for x in range(W):
            r, g, b, a = px[x, y]
            k = edge if x in (0, W - 1) or y in (0, H - 1) else face
            px[x, y] = tuple(min(255, round(c * k)) for c in (r, g, b)) + (a,)
    return out


def even(im):
    """The stone without its light and dark ends: a wide button repeats the
    43 px, and they showed as waves along it."""
    out = im.copy()
    px, face = out.load(), range(1, W - 1)
    cols = {x: [sum(px[x, y][c] for y in range(1, H - 1)) / (H - 2) for c in range(3)] for x in face}
    rows = {y: [sum(px[x, y][c] for x in face) / (W - 2) for c in range(3)] for y in range(1, H - 1)}
    mean = [sum(v[c] for v in cols.values()) / (W - 2) for c in range(3)]
    for x in face:
        for y in range(1, H - 1):
            p = im.getpixel((x, y))
            px[x, y] = tuple(max(0, min(255, round(mean[c] + 0.75 * (p[c] - cols[x][c] - rows[y][c] + mean[c]))))
                             for c in range(3)) + (p[3],)
    return out


src = Image.open(os.path.join(UI, 'buttons.png')).convert('RGBA')
up, down = even(src.crop((0, 0, W, H))), even(src.crop((0, H, W, 2 * H)))
rows = [up, lit(down, 0.72, 0.85), lit(up, 1.22, 1.15),
        lit(up, 1.45, 1.3), lit(up, 1.68, 1.45), lit(down, 1.15, 1.0)]
sheet = Image.new('RGBA', (W, H * len(rows)))
for i, row in enumerate(rows):
    sheet.paste(row, (0, i * H))
sheet.save(os.path.join(UI, 'kit_buttons.png'), optimize=True)
