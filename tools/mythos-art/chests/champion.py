"""The chest of the week's ranking (item 60241, the server's
scripts/lib/week_chest.lua): the gold case with a black body, its wings in gold on
the side and a trophy on the shield, made out of the pictures of the gold and
the silver one. No other case has two colours.

    python3 champion.py      source/champion-{shut,open,mini}.webp (then: sheets.py champion)
"""
import os

import cv2
import numpy as np
from PIL import Image, ImageDraw

import shape

HERE = os.path.dirname(os.path.abspath(__file__))
CREAM, GOLD, NAVY = (255, 240, 205), (255, 190, 40), (18, 12, 34)


def load(name):
    return np.asarray(Image.open(f'{HERE}/source/{name}.webp').convert('RGBA')).astype(np.float32) / 255


def soft(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def blur(a, r):
    return cv2.GaussianBlur(a, (0, 0), r)


def polygon(points, like, r=.8):
    m = np.zeros(like.shape[:2], np.uint8)
    cv2.fillPoly(m, [np.round(np.float32(points) * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
    return blur(m.astype(np.float32) / 255, r)


def trophy(size):
    """The cup, flat, `size` pixels of a side: colour and alpha."""
    k = size * 4 / 100
    im = Image.new('L', (size * 4, size * 4))
    star = Image.new('L', im.size)
    d, s = ImageDraw.Draw(im), ImageDraw.Draw(star)
    box = lambda x0, y0, x1, y1: [x0 * k, y0 * k, x1 * k, y1 * k]
    # the handles, then the bowl over them
    for x in (31, 69):
        d.ellipse(box(x - 16, 10, x + 16, 46), 255)
        d.ellipse(box(x - 9, 17, x + 9, 39), 0)
    d.rounded_rectangle(box(25, 4, 75, 13), 3 * k, 255)
    curve = [(28, 11), (72, 11)] + [(50 + 22 * np.cos(a) ** .8, 11 + 49 * np.sin(a)) for a in np.linspace(.05, np.pi / 2 - .12, 24)]
    curve += [(100 - x, y) for x, y in curve[:1:-1]]
    d.polygon([(x * k, y * k) for x, y in curve], 255)
    d.polygon([(x * k, y * k) for x, y in ((45, 56), (55, 56), (54, 70), (62, 78), (38, 78), (46, 70))], 255)
    d.rounded_rectangle(box(30, 80, 70, 94), 2.5 * k, 255)
    points = []
    for n in range(10):
        a, r = np.pi * n / 5 - np.pi / 2, 12 if n % 2 == 0 else 5
        points.append(((50 + r * np.cos(a)) * k, (30 + r * np.sin(a)) * k))
    s.polygon(points, 255)
    small = lambda i: np.asarray(i.resize((size, size), Image.LANCZOS)).astype(np.float32) / 255
    a, cut = small(im), small(star)
    y = np.linspace(0, 1, size)[:, None, None]
    rgb = (np.float32(CREAM) * (1 - y) + np.float32(GOLD) * y) / 255 * np.ones((size, size, 1), np.float32)
    rgb = rgb * (1 - cut[..., None]) + np.float32(NAVY) / 255 * cut[..., None]
    return np.concatenate([rgb, a[..., None]], -1).astype(np.float32)


def stamp(a, centre, size, slope):
    big = 400
    m = np.float32([[size / big, 0, centre[0] - size / 2], [slope * size / big, size / big, centre[1] - size / 2 - slope * size / 2]])
    art = trophy(big)
    art[..., :3] *= art[..., 3:]
    art = cv2.warpAffine(blur(art, .35 * big / size), m, (a.shape[1], a.shape[0]), flags=cv2.INTER_LINEAR)
    a[..., :3] = a[..., :3] * (1 - art[..., 3:]) + art[..., :3]


def champion(kind, lid, shield, field, centre, size, slope, wings):
    """lid: what stays gold; shield: its outline; field: inside its border."""
    gold = load('gold-' + kind)
    c = gold[..., :3]
    top, low = c.max(-1), c.min(-1)
    # the yellow enamel, against the bare metal, the black foam and the light inside
    paint = soft(.35, .62, (top - low) / np.maximum(top, .02))
    keep = np.maximum(lid, polygon(shield, gold))
    paint = paint * (1 - keep)
    mark = np.zeros_like(paint)
    if wings:
        silver = load('silver-' + kind)[..., :3]
        mark = blur(soft(.12, .30, silver[..., 2] - silver[..., 0]) * polygon(wings, gold), .5)
        clean = (np.clip(c, 0, 1) * 255).astype(np.uint8)
        c = cv2.inpaint(clean, (blur(mark, 2) > .04).astype(np.uint8), 7, cv2.INPAINT_TELEA).astype(np.float32) / 255
        paint = np.maximum(paint, (blur(mark, 2) > .04) * (1 - keep))
    v = c.max(-1, keepdims=True)
    # black enamel: dark, a little blue, and it still catches the light on the edges
    edge = np.clip((v - blur(v[..., 0], 7)[..., None]) * 3, 0, 1)
    dark = .035 + .105 * v ** 1.4 + .30 * edge * v
    black = np.clip(dark * np.float32([.94, .97, 1.12]), 0, 1)
    out = c * (1 - paint[..., None]) + black * paint[..., None]
    leaf = np.clip(v * 1.02, 0, 1) * np.float32([.92, .66, .18])
    out = out * (1 - mark[..., None]) + leaf * mark[..., None]
    # the shield: its field without the winged sword, and the trophy
    inside = polygon(field, gold)
    cream = blur((inside > .5) * soft(.28, .45, gold[..., 0]), 1.5)
    hole = (cream > .05).astype(np.uint8)
    night = cv2.inpaint((np.clip(out, 0, 1) * 255).astype(np.uint8), cv2.dilate(hole, np.ones((5, 5), np.uint8)), 5, cv2.INPAINT_TELEA).astype(np.float32) / 255
    w = np.clip(blur(hole.astype(np.float32), 1) * 1.6, 0, 1)[..., None] * inside[..., None]
    out = out * (1 - w) + (night * .4 + np.float32(NAVY) / 255 * .6) * w
    stamp(out, centre, size, slope)
    out = np.concatenate([np.clip(out, 0, 1), gold[..., 3:]], -1)
    Image.fromarray((out * 255 + .5).astype(np.uint8)).save(f'{HERE}/source/champion-{kind}.webp', quality=92, method=6)


SHIELD = [(379, 872), (258, 908), (258, 1010), (290, 1120), (380, 1214), (470, 1130), (502, 1020), (502, 922)]
FIELD = [(379, 896), (281, 926), (281, 1030), (308, 1110), (380, 1184), (452, 1116), (480, 1030), (480, 938)]
WINGS = [(745, 1240), (745, 880), (985, 800), (985, 1220), (870, 1300)]

if __name__ == '__main__':
    any_ = np.zeros((1400, 1024))
    shut = polygon([(-20, 400), (1044, 400), (1044, 690)] + shape.CUT[::-1] + [(-20, 752)], any_)
    champion('shut', shut, SHIELD, FIELD, (380, 1024), 186, .066, WINGS)
    # (the light inside stays the gold case's)
    champion('open', np.maximum(polygon(shape.LID, any_), polygon(shape.MOUTH, any_)), SHIELD, FIELD, (380, 1024), 186, .066, WINGS)
    mini = np.zeros((492, 512))
    lid = polygon([(-5, -5), (517, -5), (517, 124), (366, 226), (340, 226), (-5, 168)], mini)
    champion('mini', lid, [(188, 196), (80, 236), (80, 330), (120, 420), (188, 466), (250, 420), (290, 330), (290, 236)],
             [(188, 212), (97, 246), (97, 325), (128, 398), (188, 446), (246, 398), (276, 325), (276, 246)], (187, 314), 166, .02, None)
