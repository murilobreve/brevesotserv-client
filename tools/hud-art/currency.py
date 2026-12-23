#!/usr/bin/env python3
"""Rarity XP's gem and the Hunt Points' star at 32 and 64 px, the shapes and
colours of the bar's 16 px icons (game_brevespanel/images/rarity.png, tasks.png):
one picture each at every size. Writes data/images/mythos/currency/.
"""
import os
from PIL import Image, ImageDraw, ImageFilter

OUT = os.path.join(os.path.dirname(__file__), '../../data/images/mythos/currency')
S = 16  # drawn at this times the size, then brought down
INK = (9, 10, 16, 255)


def hexa(c):
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) + (255,)


def draw(name, size, faces, lines):
    k = size * S / 32
    big = Image.new('RGBA', (size * S, size * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    for colour, points in faces:
        d.polygon([(x * k, y * k) for x, y in points], fill=hexa(colour))
    for colour, width, points in lines:
        d.line([(x * k, y * k) for x, y in points], fill=hexa(colour), width=max(1, round(width * k)), joint='curve')
    art = big.resize((size, size), Image.LANCZOS)
    # the dark edge every icon of the game has
    edge = big.getchannel('A').filter(ImageFilter.MaxFilter(2 * round(1.15 * S) + 1)).resize((size, size), Image.LANCZOS)
    out = Image.new('RGBA', (size, size), INK[:3] + (0,))
    out.putalpha(edge)
    out.alpha_composite(art)
    os.makedirs(OUT, exist_ok=True)
    out.save(os.path.join(OUT, '%s%d.png' % (name, size)))


# a cut stone, lit from the left
T, G, B = 5.5, 12.5, 28.5  # table, girdle, tip
GEM = [
    ('dcc0ff', [(9, T), (3, G), (10, G)]),
    ('f1e3ff', [(9, T), (16, T), (10, G)]),
    ('c7a8f5', [(16, T), (10, G), (22, G)]),
    ('b592ec', [(16, T), (23, T), (22, G)]),
    ('a181dc', [(23, T), (29, G), (22, G)]),
    ('a98ae6', [(3, G), (10, G), (16, B)]),
    ('8a66cf', [(10, G), (22, G), (16, B)]),
    ('53386e', [(22, G), (29, G), (16, B)]),
]
GEM_LINES = [
    ('f4eaff', 0.9, [(3.4, G), (28.6, G)]),
    ('c9adf7', 0.7, [(10, G), (16, B - 0.6)]),
    ('ffffff', 0.7, [(9.3, T + 0.3), (16, T + 0.3)]),
]

# a compass: four long points, a gold diamond and its dark face with the needle
C = 16
LIGHT, SHADE, DEEP, DARK, RIM = 'ffe0a0', 'c99c53', '9a6f38', '5d3734', 'f4deae'
A, W, D, F = 14.6, 2.5, 9.8, 6.4  # reach of a point, half its foot, the diamond, its face


def ring(r):
    return [(C, C - r), (C - r, C), (C, C + r), (C + r, C)]


STAR = [
    (LIGHT, [(C, C - A), (C - W, C - D + W), (C, C)]), (SHADE, [(C, C - A), (C + W, C - D + W), (C, C)]),
    (LIGHT, [(C - A, C), (C - D + W, C - W), (C, C)]), (SHADE, [(C - A, C), (C - D + W, C + W), (C, C)]),
    (LIGHT, [(C + A, C), (C + D - W, C - W), (C, C)]), (DEEP, [(C + A, C), (C + D - W, C + W), (C, C)]),
    (SHADE, [(C, C + A), (C - W, C + D - W), (C, C)]), (DEEP, [(C, C + A), (C + W, C + D - W), (C, C)]),
    (RIM, [(C, C - D), (C - D, C), (C, C)]), ('dfb468', [(C, C - D), (C + D, C), (C, C)]),
    (SHADE, [(C, C + D), (C - D, C), (C, C)]), (DEEP, [(C, C + D), (C + D, C), (C, C)]),
    (DARK, ring(F)),
    (RIM, [(C + 3.6, C - 3.6), (C - 1.5, C - 1.5), (C + 1.5, C + 1.5)]),
    (SHADE, [(C - 3.6, C + 3.6), (C - 1.5, C - 1.5), (C + 1.5, C + 1.5)]),
]

for size in (32, 64):
    draw('rarity_xp', size, GEM, GEM_LINES)
    draw('hunt_points', size, STAR, [])
