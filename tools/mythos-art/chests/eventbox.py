"""The chest of the server's events, football and the Bomb Arena (item 60242, the server's
scripts/lib/coin_chests.lua): a white lid over a body of mown grass, and on the shield a
football that is a bomb. Made out of the pictures of the gold and the silver one, as champion.py.

The better one, of a match with four players or more (item 60243), is the silver chest with
the same shield.

    python3 eventbox.py    source/{eventbox,eventsilver}-{shut,open,mini}.webp (then: sheets.py eventbox eventsilver)
"""
import cv2
import numpy as np
from PIL import Image, ImageDraw

import shape
from champion import CREAM, FIELD, HERE, NAVY, SHIELD, WINGS, blur, load, polygon, soft

GRASS, MOWN, WHITE = (58, 150, 44), (92, 190, 62), (236, 238, 240)
SPARK, FLAME = (255, 244, 170), (255, 128, 24)


def mark(size):
    """The ball with its fuse lit, flat, `size` pixels of a side: colour (premultiplied) and alpha."""
    k = size * 4 / 100
    layers = [Image.new('L', (size * 4, size * 4)) for _ in range(4)]
    ball, patch, fire, core = (ImageDraw.Draw(i) for i in layers)
    cx, cy, r = 43, 60, 33
    at = lambda a, d: ((cx + d * np.cos(a)) * k, (cy + d * np.sin(a)) * k)
    ball.ellipse([(cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k], 255)
    # the neck and the fuse, up to the right
    ball.polygon([at(-np.pi / 4 + t, d) for t, d in ((-.30, r - 3), (-.24, r + 9), (.24, r + 9), (.30, r - 3))], 255)
    fuse = [(cx + 29 + 22 * t, cy - 29 - 16 * np.sin(t * 2.0)) for t in np.linspace(0, 1, 30)]
    for x, y in fuse:
        ball.ellipse([(x - 2.6) * k, (y - 2.6) * k, (x + 2.6) * k, (y + 2.6) * k], 255)
    # a football's patches: one in the middle, five cut by the edge, the seams between
    turn = -np.pi / 2
    five = [turn + 2 * np.pi * n / 5 for n in range(5)]
    patch.polygon([at(a, 11.5) for a in five], 255)
    for a in five:
        patch.line([at(a, 11), at(a, 22)], 255, int(2.6 * k))
        patch.polygon([at(a - .34, r - 4.5), at(a, 20), at(a + .34, r - 4.5), at(a + .28, r - 2.4), at(a - .28, r - 2.4)], 255)
    sx, sy = fuse[-1]
    for draw, big, small in ((fire, 15, 6), (core, 8, 3.4)):
        draw.polygon([((sx + (big if n % 2 == 0 else small) * np.cos(np.pi * n / 8)) * k, (sy + (big if n % 2 == 0 else small) * np.sin(np.pi * n / 8)) * k) for n in range(16)], 255)
    b, p, f, c = (np.asarray(i.resize((size, size), Image.LANCZOS)).astype(np.float32)[..., None] / 255 for i in layers)
    y = np.linspace(0, 1, size)[:, None, None]
    rgb = (np.float32(CREAM) * (1 - y) + np.float32((255, 214, 120)) * y) / 255 * np.ones((size, size, 1), np.float32)
    rgb = rgb * (1 - p) + np.float32(NAVY) / 255 * p
    rgb = rgb * (1 - f) + np.float32(FLAME) / 255 * f
    rgb = rgb * (1 - c) + np.float32(SPARK) / 255 * c
    a = np.maximum(b, f)
    return np.concatenate([rgb * a, a], -1).astype(np.float32)


def stamp(a, centre, size, slope):
    big = 400
    m = np.float32([[size / big, 0, centre[0] - size / 2], [slope * size / big, size / big, centre[1] - size / 2 - slope * size / 2]])
    art = cv2.warpAffine(blur(mark(big), .3 * big / size), m, (a.shape[1], a.shape[0]), flags=cv2.INTER_LINEAR)
    a[..., :3] = a[..., :3] * (1 - art[..., 3:]) + art[..., :3]


def enamel(c, colour):
    """The yellow paint's light and shade, on another colour."""
    t = (c @ np.float32([.30, .59, .11]))[..., None] / .70
    k = np.clip(t, 0, 1) ** 1.15
    shine = np.clip((t - 1) / .40, 0, 1)
    return np.clip(colour * k * (1 - shine * .75) + shine * .75, 0, 1)


def events(kind, lid, shield, field, centre, size, slope, wings, stripes):
    gold = load('gold-' + kind)
    c = gold[..., :3]
    top, low = c.max(-1), c.min(-1)
    paint = soft(.35, .62, (top - low) / np.maximum(top, .02)) * (1 - polygon(shield, gold))
    if kind != 'open':
        # (the lid's bright edges are pale yellow: all of it is paint but the latches)
        paint = np.maximum(paint, soft(.10, .24, (top - low) / np.maximum(top, .02)) * soft(.55, .75, top) * lid * (1 - polygon(shield, gold)))
    else:
        paint = paint * (1 - polygon(shape.MOUTH, gold))  # (the light inside stays)
    if wings:
        silver = load('silver-' + kind)[..., :3]
        wing = blur(soft(.12, .30, silver[..., 2] - silver[..., 0]) * polygon(wings, gold), .5)
        hide = blur(wing, 2) > .04
        c = cv2.inpaint((np.clip(c, 0, 1) * 255).astype(np.uint8), hide.astype(np.uint8), 7, cv2.INPAINT_TELEA).astype(np.float32) / 255
        paint = np.maximum(paint, hide * (1 - polygon(shield, gold)))
    # the grass, mown in bands along the ribs
    corner, front, side = stripes
    x = np.arange(c.shape[1], dtype=np.float32)
    band = np.where(x < corner, (corner - x) / front, (x - corner) / side + 1)
    light = blur(np.tile((np.floor(band) % 2)[None], (c.shape[0], 1)).astype(np.float32), .8)[..., None]
    green = (np.float32(GRASS) * (1 - light) + np.float32(MOWN) * light) / 255
    cover = np.clip(lid, 0, 1)[..., None]
    out = c * (1 - paint[..., None]) + (enamel(c, green) * (1 - cover) + enamel(c, np.float32(WHITE) / 255) * cover) * paint[..., None]
    inside = polygon(field, gold)
    cream = blur((inside > .5) * soft(.28, .45, gold[..., 0]), 1.5)
    hole = (cream > .05).astype(np.uint8)
    night = cv2.inpaint((np.clip(out, 0, 1) * 255).astype(np.uint8), cv2.dilate(hole, np.ones((5, 5), np.uint8)), 5, cv2.INPAINT_TELEA).astype(np.float32) / 255
    w = np.clip(blur(hole.astype(np.float32), 1) * 1.6, 0, 1)[..., None] * inside[..., None]
    out = out * (1 - w) + (night * .4 + np.float32(NAVY) / 255 * .6) * w
    stamp(out, centre, size, slope)
    out = np.concatenate([np.clip(out, 0, 1), gold[..., 3:]], -1)
    Image.fromarray((out * 255 + .5).astype(np.uint8)).save(f'{HERE}/source/eventbox-{kind}.webp', quality=92, method=6)


def silver(kind):
    """The silver chest with that shield. Shut and open the two have one shape: the shield as it is. The small
    silver one is a drawing of its own: its sword goes and the ball comes in its place."""
    a = load('silver-' + kind)
    if kind == 'mini':
        inside = polygon([(187, 193), (107, 221), (107, 292), (131, 345), (187, 390), (243, 345), (268, 292), (268, 221)], a)
        cream = blur((inside > .5) * soft(.28, .45, a[..., 0]), 1.5)[..., None]
        out = a[..., :3] * (1 - np.clip(cream * 2, 0, 1)) + np.float32(NAVY) / 255 * .8 * np.clip(cream * 2, 0, 1)
        stamp(out, (185, 294), 138, .02)
    else:
        w = blur(polygon(SHIELD, a), 1)[..., None]
        out = a[..., :3] * (1 - w) + load('eventbox-' + kind)[..., :3] * w
    out = np.concatenate([np.clip(out, 0, 1), a[..., 3:]], -1)
    Image.fromarray((out * 255 + .5).astype(np.uint8)).save(f'{HERE}/source/eventsilver-{kind}.webp', quality=92, method=6)


if __name__ == '__main__':
    any_ = np.zeros((1400, 1024))
    bands = (745, 118, 80)
    shut = polygon([(-20, 400), (1044, 400), (1044, 690)] + shape.CUT[::-1] + [(-20, 752)], any_)
    events('shut', shut, SHIELD, FIELD, (379, 1024), 190, .066, WINGS, bands)
    events('open', polygon(shape.LID, any_), SHIELD, FIELD, (379, 1024), 190, .066, WINGS, bands)
    mini = np.zeros((492, 512))
    lid = polygon([(-5, -5), (517, -5), (517, 124), (366, 226), (340, 226), (-5, 168)], mini)
    events('mini', lid, [(188, 196), (80, 236), (80, 330), (120, 420), (188, 466), (250, 420), (290, 330), (290, 236)],
           [(188, 212), (97, 246), (97, 325), (128, 398), (188, 446), (246, 398), (276, 325), (276, 246)], (183, 318), 166, .02, None, (358, 58, 40))
    for kind in ('shut', 'open', 'mini'):
        silver(kind)
