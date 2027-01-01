"""Draws the two capybaras a player rides, the brown one (look 2903) and the golden one (2939), into art/capivara_viva and
art/capivara_fundador_viva: <direction>.png standing, <direction>_0..7.png walking, <direction>_parado_0..15.png looking around.

The body, the legs, the walk and the seat are those of Tibia's own War Bear (look 370), read from data/things, so the
capybara walks, and carries its rider, exactly as an official mount does. On top of that: its own colours and fur, a lower
belly, a round rump without the tail, the cloth with its girth, and its head (art/capivara/cabeca_<direction>.png, painted;
the one seen from behind is NORTH below). The golden one is the brown one in gold, with a crown.

As in every official mount, north is west mirrored over the diagonal and south is east, so the body is worked on in the side
views only. In the code X counts from the haunches to the snout in both, and y goes along with the saddle's own bob.

    python3 draw_capybaras.py <the folder of tibia's sprite tables (pb2)>

and then build_mounts.py <custom things> <appearances.dat> --late-mounts 2903 (and 2939).
"""
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'spriter'))
BEAR = 370
R, C = np.mgrid[:64, :64]
DIRS = ('norte', 'leste', 'sul', 'oeste')
FOLDER = {'capivara': 'capivara_viva', 'capivara_fundador': 'capivara_fundador_viva'}
# how far the standing head goes (right, down) in each of the 16 pictures: two breaths, a look to one side, one to the other
IDLE = [(0, 0), (0, 0), (0, 1), (0, 0), (0, 0), (-1, 0), (-1, 1), (-1, 0), (0, 0), (0, 0), (0, 1), (0, 0), (0, 0), (1, 0), (1, 1), (1, 0)]


def rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], float)


def ramp(*stops):
    """the colour for a light of 0 to 1"""
    at, colours = [a for a, _ in stops], np.array([rgb(h) for _, h in stops])
    return lambda v: np.stack([np.interp(v, at, colours[:, k]) for k in range(3)], -1)


FUR = {'capivara': ramp((0, '1a0d09'), (.12, '341a12'), (.24, '562c1e'), (.36, '7c4129'), (.48, 'a3592f'), (.6, 'c4733a'), (.72, 'd98a4a')),
       'capivara_fundador': ramp((0, '1d0f04'), (.12, '452108'), (.24, '7a420f'), (.36, 'a96a10'), (.48, 'd59317'), (.6, 'f1b72b'), (.72, 'ffdd66'))}
PAW = {'capivara': ramp((0, '140e10'), (.2, '2a2023'), (.45, '4d3d3f'), (.75, '7b6462')),
       'capivara_fundador': ramp((0, '120a06'), (.2, '28180e'), (.45, '432b19'), (.75, '6e4d30'))}
SEAT = {'capivara': ramp((0, '0f0a0a'), (.15, '261815'), (.3, '48291f'), (.5, '7c4f3b')),
        'capivara_fundador': ramp((0, '150b22'), (.15, '2c1a4a'), (.3, '452d73'), (.5, '6a4ca6'))}
TRIM = {'capivara': ramp((0, '6b3f0e'), (.45, 'c27f20'), (.85, 'fbbb4c')),
        'capivara_fundador': ramp((0, '5f4310'), (.45, 'b98a2c'), (.85, 'f2d27a'))}
CLOTH = {'capivara': ('15301d', '23492b', '336238', '447a46'), 'capivara_fundador': ('3a0f2c', '641a44', '8d2458', 'b53a70')}

# the head from behind, short and with the ears out as in the official ones: its corner is at (37, 14)
NORTH = ("....kkkkkkkk......", "...kmmmmnnnjk.....", "...kmkmmnnkjk.....", "..k1122222334k....", "..k1112222334k....",
         ".k211122222334k...", ".k211122222334wk..", ".k221122222334kk..", "kkk2211222233kkkk.", "kppk221222233kppkk",
         "kpqpk22222233kpqpk", "kkqqk22222334kqqkk", ".kkk222222334kkkk.", "..k2222223334455k.", "..k222223333444555")
HEAD_INK = {'w': 'ffecc8', '1': 'd98a4a', '2': 'c4733a', '3': 'a3592f', '4': '7c4129', '5': '562c1e', 'k': '000000',
            'm': '7b6462', 'n': '5d4a4c', 'j': '3c2d30', 'p': 'b5604e', 'q': '7c4129'}
CROWN = (".k..k..k.", "kYkkYkkYk", "kOkrOrkOk", "kOrrOrrOk", "koOOROOok", ".kbobobk.", "..kkkkk..")
CROWN_INK = {'k': '1a0c02', 'b': '9a5f12', 'o': 'dba236', 'O': 'ffe583', 'Y': 'fff6cf', 'R': 'ff6f86', 'r': 'b3122f'}
CROWN_AT = {'leste': (47, 33), 'oeste': (16, 33), 'sul': (36, 40), 'norte': (40, 11)}


def stamp(o, rows, ink, x0, y0):
    for y, row in enumerate(rows, y0):
        for x, q in enumerate(row, x0):
            if q != '.' and 0 <= x < 64 and 0 <= y < 64:
                o[y, x] = (*rgb(ink[q]), 255)


def put(o, a, dx, dy):
    for y, x in np.argwhere(a[..., 3] > 0):
        if 0 <= y + dy < 64 and 0 <= x + dx < 64:
            o[y + dy, x + dx] = a[y, x]


def golden(a):
    """the brown head in gold: each colour goes to the same light of the other fur"""
    a, light = a.copy(), np.linspace(0, .72, 73)
    brown = FUR['capivara'](light)
    for y, x in np.argwhere(a[..., 3] > 0):
        c = a[y, x, :3].astype(float)
        if c.max() < 30 or c[2] > 190:      # the outline, the glint in the eye
            continue
        if c[2] > .55 * c[0] and c[0] < 150:  # the nose
            a[y, x, :3] = PAW['capivara_fundador'](np.array(c.max() / 255 * 1.1))
        elif c[2] > .42 * c[0] and c[0] > 150:  # inside the ear
            a[y, x, :3] = rgb('b5683c')
        else:
            a[y, x, :3] = FUR['capivara_fundador'](light[np.abs(brown - c).sum(1).argmin()])
    return a


def head(kind, d):
    if d == 'norte':
        a = np.zeros((64, 64, 4), np.uint8)
        stamp(a, NORTH, HEAD_INK, 37, 14)
    else:
        a = np.array(Image.open(os.path.join(HERE, 'art', 'capivara', f'cabeca_{d}.png')).convert('RGBA'))
    return a if kind == 'capivara' else golden(a)


def near(m):
    """how many of the four pixels beside each one are in m"""
    p = np.pad(m.astype(int), 1)
    return p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]


def median(v, m):
    """of the fur around, so that the bear's blotches become planes of light"""
    p = np.pad(np.where(m, v, np.nan), 1, constant_values=np.nan)
    around = np.stack([p[1 + i:65 + i, 1 + j:65 + j] for i in (-1, 0, 1) for j in (-1, 0, 1)])
    return np.where(m, np.nanmedian(np.where(m, around, 0), 0), v)


def strokes(X, y):
    """short hairs along the body, always the same ones, scattered so that they never make a line"""
    o, rng = np.zeros((64, 64)), np.random.default_rng(11)
    for _ in range(150):
        x0, y0, n = rng.integers(6, 64), rng.integers(32, 62), rng.integers(2, 4)
        light = .06 if rng.random() < .55 else -.05
        for i in range(n):
            o[(X == x0 - (i + 1) // 2) & (y == y0 + i)] = light
    return o


def pieces(m):
    """the separate pieces of a mask"""
    todo = m.copy()
    while todo.any():
        q = np.zeros((66, 66), bool)
        q[tuple(np.argwhere(todo)[0] + 1)] = True
        while True:
            g = q.copy()
            g[1:] |= q[:-1]
            g[:-1] |= q[1:]
            g[:, 1:] |= q[:, :-1]
            g[:, :-1] |= q[:, 1:]
            g[1:-1, 1:-1] &= m
            g[[0, -1]] = False
            g[:, [0, -1]] = False
            if (g == q).all():
                break
            q = g
        todo &= ~q[1:-1, 1:-1]
        yield q[1:-1, 1:-1]


def bear():
    """{(direction, phase or None): picture} of the two side views"""
    from tibia_sprites import TibiaSprites
    sprites = TibiaSprites(os.path.join(HERE, '..', '..', 'data', 'things', '1525'), sys.argv[1])
    frames = {}
    for moving in (False, True):
        directions = sprites.outfit_frames(BEAR, moving)['directions']
        for d, w in (('leste', 1), ('oeste', 3)):
            for phase, a in enumerate(directions[w]):
                a = a[0] if isinstance(a, (list, tuple)) else a
                frames[d, phase if moving else None] = np.array(a.convert('RGBA'))
    return frames


def bob(frames, d, phase):
    """how far down the saddle is in this phase, against the standing picture"""
    x = slice(24, 36) if d == 'leste' else slice(34, 46)
    still, a = frames[d, None][..., :3].astype(int), frames[d, phase][..., :3].astype(int)
    return min(range(-3, 4), key=lambda k: np.abs(a[36 + k:46 + k, x] - still[36:46, x]).sum())


def body(frames, kind, d, phase):
    a, k, east = frames[d, phase].copy(), bob(frames, d, phase), d == 'leste'
    y, X = R - k, C if east else 70 - C
    front = np.select([y <= 42, y == 43, y <= 45, y == 46, y == 47], [43, 42, 41, 40, 39], 38)  # the saddle's two edges
    back = np.select([y < 41, y < 46], [20, 21], 22)
    a[(X >= front) & (y <= 49) | (X >= 49) & (y <= 52)] = 0  # the bear's head

    # a round rump, and a belly that comes down between the legs
    cx, rx = (26, 12.6) if east else (25, 14.2)
    oval = ((X - cx) / rx) ** 2 + ((y - 45) / 11.5) ** 2 <= 1
    a[(X < 22) & (y < 51) & ~oval] = 0
    rump = (not east) & (X < 22) & (y < 53) & oval & (a[..., 3] == 0)
    solid, low = a[..., 3] > 0, rump.copy()
    for row in range(54 + k, min(60 + k, 64)):
        xs = np.flatnonzero(solid[row] & (X[row] >= 20) & (X[row] <= 50))
        if len(xs) > 1:
            part = slice(xs[0], xs[-1] + 1)
            low[row, part] |= ~solid[row, part] & (row - k <= 54.4 + 3 * (1 - ((X[row, part] - 35) / 11.) ** 2))
    low |= (y >= 51) & (y < 58) & (X >= 25) & (X <= 45) & solid & (near(solid | low) == 4) & (a[..., :3].max(2) < 20)
    shade = np.clip(106 - 11 * (y - 51) + 14 * ((X + y) % 7 == 0), 42, 110).astype(np.uint8)
    a[low] = np.stack([shade] * 3 + [np.full((64, 64), 255, np.uint8)], -1)[low]
    a[rump] = (110, 110, 110, 255)

    # what each pixel of the bear is
    al, v, c = a[..., 3] > 0, a[..., :3].max(2) / 255., a[..., :3].astype(int)
    black = al & (v < .06)
    saddle = ~low & al & (X >= back) & (X < front) & (y <= 47)
    trim = saddle & ((c[..., 0] > 150) & (c[..., 1] > 110) & (c[..., 2] < 100)
                     | (c[..., 0] > 95) & (c[..., 2] < 36) & (y >= 45) & (c[..., 1] > 58))
    metal = ~low & al & (c.max(2) - c.min(2) < 14) & (v > .2)
    fur = al & ~black & ~saddle & ~metal

    light = median(median(v, fur), fur) * .72 + v * .28 + .05 * ((y < 44) & fur)
    light = np.minimum(light, .58) + strokes(X, y) * (light > .3)
    o = np.zeros((64, 64, 4))
    o[..., 3], o[..., :3] = a[..., 3], FUR[kind](np.round(light * 22) / 22)
    o[metal, :3] = FUR[kind](np.full(metal.sum(), .26))
    seat = saddle & ~black & ~trim
    gloss = .13 * np.exp(-((X - 28) / 4.5) ** 2 - ((y - 38) / 2.2) ** 2)
    o[seat, :3] = SEAT[kind]((v + gloss)[seat])
    o[trim, :3] = TRIM[kind](np.maximum(v[trim] * 1.1, .42))
    o[black, :3] = 0

    # the end of each leg, and wherever the bear shows its claws
    paw = np.zeros((64, 64), bool)
    for leg in pieces(al & (y >= 58) & ~low):
        if leg.sum() >= 8:
            cy, cx = np.unravel_index(np.where(leg, R + .35 * X, -99).argmax(), (64, 64))
            paw |= al & ~low & (y >= 56) & ((R - cy) ** 2 + (C - cx) ** 2 <= 17)
    for cy, cx in np.argwhere(al & (c[..., 0] > 150) & (c[..., 2] > 75) & (y >= 54) & ~metal):
        paw |= ((R - cy) ** 2 + (C - cx) ** 2 <= 8) & al & (y >= 55)
    paw &= ~black
    o[paw, :3] = PAW[kind](v[paw] * .9 + .02)

    # the cloth under the saddle: a bowed hem and the girth in the middle
    u = X - 29
    hem = 51 - np.floor((u / 5.2) ** 2).astype(int)
    for at in map(tuple, np.argwhere((np.abs(u) <= 8) & (y >= 47) & (y <= hem + 1) & al & ~saddle)):
        side, row, last = u[at], y[at], hem[at]
        if row == last + 1 or abs(side) == 8:
            o[at] = (0, 0, 0, 255)
        elif side == 0:
            o[at][:3] = SEAT[kind](np.array(.34)) if row < last else TRIM[kind](np.array(.8))
        elif abs(side) == 1:
            o[at][:3] = rgb(CLOTH[kind][0])
        elif row == last:
            o[at][:3] = TRIM[kind](np.array(.35 if side > 2 else .6))
        else:
            tone = 2 + (side < 0) - (abs(side) >= 6) - (row == 47) - ((side - row) % 6 == 0)
            o[at][:3] = rgb(CLOTH[kind][int(np.clip(tone, 0, 3))])
    return o, k, front, X, y


def neck(o, kind, front, X, y, top, end):
    light = np.select([X == front, y < 38, y < 43, y < 47], [.14, .62, .52, .42], .33)
    m = (X >= front) & (X < end) & (y >= top) & (y <= 50) & (o[..., 3] == 0)
    o[m, :3], o[m, 3] = FUR[kind](light[m]), 255


def outline(o):
    o[near(o[..., 3] > 0) < 2] = 0
    solid = o[..., 3] > 0
    for y, x in np.argwhere(solid & (near(solid) < 4) & (o[..., :3].max(2) > 40)):
        for i, j in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            if 0 <= y + i < 64 and 0 <= x + j < 64 and o[y + i, x + j, 3] == 0:
                o[y + i, x + j] = (0, 0, 0, 255)


def frame(frames, kind, d, phase=None, look=(0, 0)):
    side = {'norte': 'oeste', 'sul': 'leste'}.get(d, d)
    turned = side != d
    o, k, front, X, y = body(frames, kind, side, phase)
    neck(o, kind, front, X, y, {'norte': 41, 'sul': 35}.get(d, 38), 49 if turned else 52)
    if turned:
        o = o.transpose(1, 0, 2).copy()
    outline(o)
    dx, dy = look[0] + (k if turned else 0), look[1] + (0 if turned else k)
    put(o, head(kind, d), dx, dy)
    if kind != 'capivara':
        rows = [row.replace('R', 'O') for row in CROWN] if d == 'norte' else CROWN  # the ruby is in front
        stamp(o, rows, CROWN_INK, CROWN_AT[d][0] + dx, CROWN_AT[d][1] + dy)
    if d == 'sul':  # the saddle's shadow beside the neck, down to an outline
        for _ in range(3):
            empty = np.pad(o[..., 3] == 0, 1, constant_values=True)
            dark = (o[..., 3] > 0) & (o[..., :3].max(2) < 20)
            behind = np.pad(dark, 1)[1:-1, 2:]
            o[dark & behind & empty[1:-1, :-2] & (C < 40) & (R > 35) & (R < 52)] = 0
    # black inside the body is fur in the shade
    solid = o[..., 3] > 0
    black = solid & (o[..., :3].max(2) < 20)
    inner = near(black) >= 3
    if d == 'sul':
        inner |= (C < 40) & (R > 33) & (R < 50)
    o[black & (near(solid) == 4) & inner] = (*FUR[kind](np.array(.17)), 255)
    for _ in range(2):  # no holes of one pixel in the outline
        o[(o[..., 3] == 0) & (near(o[..., 3] > 0) >= 3)] = (0, 0, 0, 255)
    if d == 'sul':
        outline(o)
    return Image.fromarray(np.clip(np.round(o), 0, 255).astype(np.uint8))


def main():
    frames = bear()
    for kind, folder in FOLDER.items():
        folder = os.path.join(HERE, 'art', folder)
        for d in DIRS:
            frame(frames, kind, d).save(os.path.join(folder, d + '.png'))
            for phase in range(8):
                frame(frames, kind, d, phase).save(os.path.join(folder, f'{d}_{phase}.png'))
            for i, look in enumerate(IDLE):
                frame(frames, kind, d, None, look).save(os.path.join(folder, f'{d}_parado_{i}.png'))


if __name__ == '__main__':
    main()
