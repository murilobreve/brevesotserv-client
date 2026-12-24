#!/usr/bin/env python3
"""Draw the black hole that opened in the middle of Thais, for the hub of the hunts (the server's tools/mapper/blackhole.py).

    python3 draw_blackhole.py <work dir of blackhole.py city>

One picture of 128 x 128 tiles over the whole city: the void round it, the thickness of the ground at its edge, the few
cubes that come loose, and in the middle the paving that stretches into the hole. Where it is transparent the map shows. It
goes on the map as one item per 32 x 32 tiles whose pattern shows each tile its own piece
(art/props/blackhole/veil-<column><row>.png, build_props.py). The light round the hole, 8 x 8 tiles in 16 frames, is
hole.png (the temple deep in it, where it leads, is modules/game_shaders/images/temple.png, bent as rift.frag bends it), and
portal-<colour>.png the small ones, the portals. All of it clean: a circle, a thin ring, nothing else (the owner,
2026-12-24: "mais sutil, mais elegante, mais limpo"). tube.png is the inside of the wormhole of the Linked Tasks, 16 x 16
tiles that repeat along it, tube-west.png and tube-east.png its two ends. What moves in the city and in the wormhole beside
these is the client's shader (game_shaders, rift.frag).
"""
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'art', 'props', 'blackhole')
N, HALF, T = 4096, 64, 32  # the picture's side in pixels, the hole's middle in tile (64, 64)
CORE, DISC, HOLE, PULL, CITY = 1.3, 2.3, 2.6, 5.6, 46.5
TUBE, MOUTH = 4.6, 12  # the wormhole: its radius, and how long its ends are, in tiles
FRAMES, PIECE = 16, 8
VOID, LINE = np.array([7, 5, 12], np.float32), np.array([112, 84, 232], np.float32)
# the ground inside, from the edge down: grass roots, earth, rock
ROCK = np.array([(0, 0, 0), (18, 14, 16), (104, 82, 62), (92, 70, 52), (82, 61, 46), (74, 54, 42), (66, 47, 39), (58, 41, 37), (50, 36, 35),
                 (43, 31, 33), (36, 26, 31), (30, 22, 29), (25, 18, 27), (20, 15, 24), (16, 12, 21), (12, 9, 18)], np.float32)
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16 - .47

yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
X, Y = (xx + .5) / T - HALF - .5, (yy + .5) / T - HALF - .5
R, A = np.hypot(X, Y), np.arctan2(Y, X)


def wave(waves, seed, scale):
    """a closed curve round the middle, -scale..scale"""
    g = np.random.default_rng(seed)
    a = np.linspace(-np.pi, np.pi, 8192, endpoint=False)
    v = np.zeros_like(a)
    for f in waves:
        v += g.normal() / f ** .5 * np.cos(f * a + g.uniform(0, 6.28))
    v *= scale / np.abs(v).max()
    return v[((A + np.pi) / (2 * np.pi) * 8192).astype(int) % 8192].astype(np.float32)


def noise(size, seed):
    """smooth, 0..1, `size` pixels a cell"""
    g = np.random.default_rng(seed).random((N // size + 3, N // size + 3), dtype=np.float32)
    u, v = xx / size, yy / size
    i, j = u.astype(int), v.astype(int)
    a, b = u - i, v - j
    a, b = a * a * (3 - 2 * a), b * b * (3 - 2 * b)
    return (g[j, i] * (1 - a) + g[j, i + 1] * a) * (1 - b) + (g[j + 1, i] * (1 - a) + g[j + 1, i + 1] * a) * b


def beyond(x, y):
    """what is seen deep in the hole, as in rift.frag: its colour, and how much of it, at x, y tiles from the middle"""
    temple = np.asarray(Image.open(os.path.join(HERE, '..', '..', 'modules', 'game_shaders', 'images', 'temple.png')).convert('RGB')).astype(np.float32)
    r = np.hypot(x, y)
    u, v = [np.clip((c * (2.75 + .95 * r * r) / 8 + .5) * len(temple) - .5, 0, len(temple) - 1.01) for c in (x, y)]
    i, j = u.astype(int), v.astype(int)
    a, b = (u - i)[..., None], (v - j)[..., None]
    seen = (temple[j, i] * (1 - a) + temple[j, i + 1] * a) * (1 - b) + (temple[j + 1, i] * (1 - a) + temple[j + 1, i + 1] * a) * b
    t = np.clip((r - .52) / (1 - .52), 0, 1)
    return seen * .94, (1 - t * t * (3 - 2 * t))[..., None]


def nothing():
    """The void far from everything, 8 x 8 tiles that repeat: the grid, and a star here and there."""
    side, g = 8 * T, np.random.default_rng(3)
    j, i = np.mgrid[0:side, 0:side]
    col = np.zeros((side, side, 3), np.float32) + VOID
    col[(i % T == 0) | (j % T == 0)] += (LINE - VOID) * .08
    for _ in range(26):
        u, v, bright = g.integers(2, side - 2), g.integers(2, side - 2), g.choice([.22, .35, .6, 1], p=[.4, .3, .2, .1])
        col[v, u] = np.array([190, 170, 255]) * bright
        if bright == 1:
            for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                col[v + b, u + a] = np.array([92, 78, 150])
    return col


def portal(light, glow, frames=24):
    """The hole itself in one tile, alive: the black circle, the thin ring with a light that runs round it, two arms of light
    that turn into it, and crumbs that fall in."""
    j, i = np.mgrid[0:T, 0:T]
    x, y = i - 15.5, j - 15.5
    r, a, out = np.hypot(x, y), np.arctan2(y, x), []
    light, glow = np.array(light, np.float32), np.array(glow, np.float32)
    for f in range(frames):
        turn = 2 * np.pi * f / frames
        behind = ((turn - a) % (2 * np.pi)) / (2 * np.pi)  # 0 at the light that runs, 1 all the way round behind it
        comet = np.exp(-behind * 5)
        arm = np.clip(np.cos(2 * (a + 2.3 * np.log(np.maximum(r, 3) / 8.6)) - 2 * turn) * .5 + .5, 0, 1) ** 1.6
        halo = np.clip((15.2 - r) / 6.4, 0, 1) ** 1.2 * (.34 + .78 * arm) * (.92 + .16 * np.sin(turn))
        col = np.array([6, 4, 11], np.float32) + halo[..., None] * glow
        line = np.clip(1.35 - np.abs(r - 8.6), 0, 1) * (.62 + .38 * comet)
        col = col * (1 - line[..., None]) + (light + (255 - light) * comet[..., None] * .7) * line[..., None]
        for n in range(3):  # each falls in once a loop, a third of a turn round
            way = (f / frames + n / 3) % 1
            q, b = 14 - 5.6 * way ** 1.4, 2.1 * n + 2.6 * way
            u, v = int(round(15.5 + q * np.cos(b))), int(round(15.5 + q * np.sin(b)))
            col[v, u] = light * (.95 - .35 * way)
        col[r < 7.6] = (2, 1, 4)
        frame = np.zeros((T, T, 4), np.uint8)
        frame[..., :3] = np.clip(col, 0, 255)
        frame[..., 3] = np.where(r < 14.6, 255, 0)
        out.append(frame)
    return np.vstack(out)


def portals():
    """its own violet for the temple; green, violet and red the hunts, from weak to strong; blue the other places; gold the great
    quests and the bosses"""
    for name, light, glow in (('small', (246, 232, 255), (134, 74, 224)), ('green', (150, 255, 122), (44, 156, 40)), ('violet', (206, 140, 255), (128, 40, 214)),
                              ('red', (255, 122, 106), (196, 34, 36)), ('blue', (140, 208, 255), (34, 98, 206)), ('gold', (255, 222, 122), (188, 122, 18))):
        Image.fromarray(portal(light, glow)).save(os.path.join(OUT, 'portal-%s.png' % name), optimize=True)


# the wormhole's drawing: its glass, a line on it, its rim, a plate of the way, the seam of the plates, the rail. The client's
# shader (rift.frag, key) knows it by these six and draws the tunnel there in the screen's own pixels: nothing else in it
TUBE_COLOURS = np.array([(12, 8, 26), (58, 44, 124), (170, 148, 250), (32, 27, 54), (22, 18, 38), (128, 106, 232)], np.uint8)


def tube(part):
    """The wormhole from above: a tube of light lines with a way of glass plates through it. part: '' the 16 tiles that repeat,
    'west' or 'east' the ends, where it opens like a trumpet."""
    size = 16 * T
    j, i = np.mgrid[0:size, 0:size].astype(np.float32)
    col = np.tile(np.roll(nothing(), (-4 * T, -4 * T), (0, 1)), (2, 2, 1))  # in line with the void round it
    x, y = i + .5, j + .5 - 8.5 * T
    out = {'': np.zeros_like(x), 'west': size - x, 'east': x}[part] / T  # tiles beyond the tube's end
    radius = (TUBE + 2.7 * (out / MOUTH) ** 2.6) * T
    s = np.clip(np.abs(y) / radius, 0, 1)
    round_ = np.sqrt(1 - s * s)
    bulge, lip = .30 * radius * round_, MOUTH * T
    inside = np.abs(y) < radius
    if part == 'west':
        inside &= x - bulge > size - lip
    elif part == 'east':
        inside &= x - bulge < lip
    turn = np.degrees(np.arcsin(np.clip(y / radius, -1, 1)))
    along = np.abs((turn + 7.5) % 15 - 7.5) * np.pi / 180 * radius * np.maximum(round_, .08) < .8
    ring = np.abs((x - bulge + 32) % 64 - 32) < .8
    col = np.where(inside[..., None], TUBE_COLOURS[(along | ring).astype(int)], col)
    beyond = {'': np.zeros_like(inside), 'west': x < size - lip, 'east': x > lip}[part]
    rim = (np.abs(np.abs(y) - radius) < 1.3) & ~beyond
    if part:
        rim |= (np.abs(y) < radius) & (np.abs(x - bulge - (size - lip if part == 'west' else lip)) < 1.3)
    col = np.where(rim[..., None], TUBE_COLOURS[2], col)
    way = (np.abs(y) < 2.5 * T) & (out < 3)
    seam = (i % T == 0) | ((j - 8 * T) % T == 0)
    col = np.where(way[..., None], TUBE_COLOURS[3 + seam.astype(int)], col)
    rail = (np.abs(np.abs(y) - 2.5 * T) < 1.1) & (out < 3)
    if part:
        rail |= (np.abs(out * T - 3 * T) < 1.1) & (np.abs(y) < 2.5 * T + 1)
    col = np.where(rail[..., None], TUBE_COLOURS[5], col)
    return np.clip(col, 0, 255).astype(np.uint8)


def worm(frames=16):
    """The wormhole's small portal: the rings of the tube seen from its mouth, going in."""
    j, i = np.mgrid[0:T, 0:T]
    x, y, out = i - 15.5, j - 15.5, []
    r = np.hypot(x, y)
    for f in range(frames):
        col = np.zeros((T, T, 3), np.float32) + np.array([5, 6, 16])
        for k in range(6):
            q = (k + f / frames) / 6  # 0 at the mouth, 1 far inside
            radius = 12.6 * .60 ** (q * 4.6)
            light = (1 - q) ** 1.1 * min(1, q * 9 + .25)
            a = np.clip(1.15 - np.abs(np.hypot(x + 2.6 * q, y - 1.6 * q) - radius) / max(.55, 1.05 - q * .6), 0, 1) * light
            col += a[..., None] * np.array([92, 206, 255], np.float32)
        edge = np.clip(1.4 - np.abs(r - 13.1), 0, 1)
        col = col * (1 - edge[..., None]) + np.array([196, 240, 255], np.float32) * edge[..., None]
        frame = np.zeros((T, T, 4), np.uint8)
        frame[..., :3] = np.clip(col, 0, 255)
        frame[..., 3] = np.where(r < 15.2, 255, 0)
        frame[(r >= 14.3) & (r < 15.2), :3] = (12, 34, 58)
        out.append(frame)
    return np.vstack(out)


def wormhole():
    for part in ('', 'west', 'east'):
        Image.fromarray(tube(part)).save(os.path.join(OUT, 'tube%s.png' % ('-' + part if part else '')), optimize=True)
    Image.fromarray(worm()).save(os.path.join(OUT, 'portal-worm.png'), optimize=True)


def main():
    work = sys.argv[1]
    flat = np.asarray(Image.open(os.path.join(work, 'city.png')).convert('RGB'))
    solid = np.load(os.path.join(work, 'solid.npy'))
    rough = noise(9, 1) * .6 + noise(4, 2) * .4

    # --- what is ground, and what is void
    edge = CITY + wave(range(5, 60), 6, .4)
    for y, x in np.argwhere(solid):  # a house at the edge keeps its corner: the ground goes round it
        d = np.hypot(x - HALF, y - HALF)
        if CITY - 1.6 < d < CITY + 1:
            turn = np.abs((A - np.arctan2(y - HALF, x - HALF) + np.pi) % (2 * np.pi) - np.pi) * CITY
            edge = np.maximum(edge, d + 1.0 - np.clip(turn - .9, 0, None) ** 2 * .22)
    city = (R < edge) & (R > HOLE)
    ground, void = city, ~city

    # --- the void: black with the grid of the thing it runs on, brighter near what floats
    away = np.abs(R - edge)
    glow = np.where(R > CITY - 3, np.exp(-np.clip(away, 0, None) / 1.5), 0)
    grid = (xx.astype(int) % T == 0) | (yy.astype(int) % T == 0)
    plain = nothing()
    col = np.tile(plain, (N // len(plain), N // len(plain), 1))
    col += glow[..., None] * np.array([13, 8, 30], np.float32)
    col += (grid * .42 * glow)[..., None] * (LINE - VOID) * .8
    # --- the thickness of the ground: seen under an edge, down and right of it
    reach = np.where(R > 40, 15, 0).astype(np.int16)
    depth = np.zeros((N, N), np.int8)
    for k in range(15, 0, -1):
        m = np.zeros_like(ground)
        m[k:, k:] = ground[:-k, :-k]
        depth = np.where(m & void & (k <= reach), k, depth)
    body = ROCK[depth] * (.80 + .42 * rough)[..., None]
    col = np.where((depth > 0)[..., None], body, col)

    # --- cubes that come loose from the edges
    g = np.random.default_rng(21)

    def cube(cx, cy, s):
        u, v = int((cx + HALF + .5) * T), int((cy + HALF + .5) * T)
        if not (8 < u < N - 20 and 8 < v < N - 20) or ground[v - 3:v + s + 4, u - 3:u + s + 4].any():
            return
        top = flat[v - s // 2:v + s - s // 2, u - s // 2:u + s - s // 2].astype(np.float32)
        if top.sum() < 20 * s:
            top = np.zeros((s, s, 3), np.float32) + np.array([46, 40, 62], np.float32) + g.uniform(-8, 10)
        for k in range(max(2, s // 2), 0, -1):
            col[v + k:v + k + s, u + k:u + k + s] = top.mean((0, 1)) * .34
        col[v:v + s, u:u + s] = top * .92
        col[v, u:u + s] = np.minimum(255, top[0] * 1.25 + 14)
        col[v:v + s, u] = np.minimum(255, top[:, 0] * 1.25 + 14)
    for _ in range(620):
        a, q = g.uniform(0, 6.283), CITY + .25 + g.exponential(.75)
        cube(q * np.cos(a), q * np.sin(a), int(g.choice([3, 4, 5, 7, 9], p=[.3, .28, .2, .14, .08])))

    out = np.zeros((N, N, 4), np.uint8)
    out[..., :3] = np.clip(col, 0, 255)
    out[..., 3] = np.where(void, 255, 0)

    line = (R > 20) & ground & (~np.roll(ground, 1, 0) | ~np.roll(ground, -1, 0) | ~np.roll(ground, 1, 1) | ~np.roll(ground, -1, 1))
    out[line] = (14, 10, 18, 255)
    lit = ground & ~line & (np.roll(line, 1, 0) | np.roll(line, 1, 1))
    out[lit] = np.concatenate([flat[lit] * .80 + np.array([255, 244, 220]) * .20, np.full((int(lit.sum()), 1), 255)], 1).astype(np.uint8)

    # --- the paving stretches into the hole, further round the nearer, and its light goes out
    t = np.clip((PULL - R) / (PULL - CORE), 0, 1)
    rs, ts = R + 1.9 * t ** 2.2, A + .55 * t ** 2.4
    u, v = [np.clip(((c + HALF + .5) * T).astype(int), 0, N - 1) for c in (rs * np.cos(ts), rs * np.sin(ts))]
    near = R < PULL
    fall = np.clip((R - DISC * .86) / (PULL - .4 - DISC * .86), 0, 1)
    fall = (fall * fall * (3 - 2 * fall))[..., None]
    ground_ = flat[v, u] * fall + np.array([6, 4, 11], np.float32) * (1 - fall)
    ground_ = ground_ * (1 - .16 * (1 - fall) * fall * 4) + np.array([20, 8, 44], np.float32) * (1 - fall) * fall * 2.2
    out[near] = np.concatenate([np.clip(ground_[near], 0, 255), np.full((int(near.sum()), 1), 255)], 1).astype(np.uint8)

    # --- the hole's frames: a black circle, a thin ring of light, a breath of violet that turns round it
    first = HALF - PIECE // 2
    cut = slice(first * T, (first + PIECE) * T)
    still = out[cut, cut].copy()
    hx, hy = X[cut, cut], Y[cut, cut]
    hr, ha = np.hypot(hx, hy), np.arctan2(hy, hx)
    px, py = np.meshgrid(np.arange(PIECE * T), np.arange(PIECE * T))
    dither = BAYER[py % 4, px % 4]
    frames = []
    temple, much = beyond(hx, hy)
    for f in range(FRAMES):
        turn = 2 * np.pi * f / FRAMES
        side = np.cos(ha - turn) * .5 + .5  # brighter on the side that comes towards one
        arm = np.cos(2 * (ha + 1.7 * np.log(np.maximum(hr, .5))) - 2 * turn) * .5 + .5
        halo = np.clip((DISC + .35 - hr) / (DISC + .35 - CORE), 0, 1) ** 2.1 * (.55 + .45 * arm) * (.7 + .3 * side)
        im = still[..., :3].astype(np.float32) + halo[..., None] * np.array([120, 62, 205], np.float32) * (1 + dither * .22)[..., None]
        for middle, wide, bright in ((CORE + .055, .052, 1.0), (CORE + .19, .03, .42)):
            ring_ = np.clip(1 - np.abs(hr - middle) / wide, 0, 1) ** .6 * bright * (.72 + .28 * side)
            im = im * (1 - ring_[..., None]) + np.array([246, 232, 255], np.float32) * ring_[..., None]
        im[hr < CORE] = (2, 1, 4)
        im = im * (1 - much) + temple * much
        frame = still.copy()
        change = hr < DISC + .4
        frame[change, :3] = np.clip(im, 0, 255)[change].astype(np.uint8)
        frames.append(frame)
    hole_tiles = np.zeros((2 * HALF, 2 * HALF), bool)
    os.makedirs(OUT, exist_ok=True)
    # the tiles the frames change are the hole's; the veil leaves them alone
    moving = np.any([np.any(frames[0] != other, axis=2) for other in frames[1:]], axis=0).reshape(PIECE, T, PIECE, T).any((1, 3))
    moving |= (hr < CORE).reshape(PIECE, T, PIECE, T).any((1, 3))
    hole_tiles[first:first + PIECE, first:first + PIECE] = moving
    sheet = np.vstack(frames)
    sheet[np.tile(np.kron(~moving, np.ones((T, T), bool)), (FRAMES, 1))] = 0
    Image.fromarray(sheet).save(os.path.join(OUT, 'hole.png'), optimize=True)
    veil = out.copy()
    veil[np.kron(hole_tiles, np.ones((T, T), bool))] = 0
    for name in os.listdir(OUT):
        if name.startswith('veil-'):
            os.remove(os.path.join(OUT, name))
    Image.fromarray(np.clip(plain, 0, 255).astype(np.uint8)).save(os.path.join(OUT, 'void.png'), optimize=True)
    portals()
    wormhole()
    Image.new('RGBA', (T, T)).save(os.path.join(OUT, 'nothing.png'))
    size = 32 * T
    for c in range(N // size):
        for r in range(N // size):
            piece = veil[r * size:(r + 1) * size, c * size:(c + 1) * size]
            if (piece[..., 3] > 0).any():
                Image.fromarray(piece).save(os.path.join(OUT, 'veil-%d%d.png' % (c, r)), optimize=True)
    # for the map: how much of each tile is still ground
    left = ground.reshape(2 * HALF, T, 2 * HALF, T).mean((1, 3))
    np.savez(os.path.join(work, 'veil.npz'), left=left, hole=hole_tiles)
    show = np.where(out[..., 3:] == 255, out[..., :3], flat)
    show[cut, cut] = np.where(frames[0][..., 3:] == 255, frames[0][..., :3], show[cut, cut])
    Image.fromarray(show).save(os.path.join(work, 'show.png'))


if __name__ == '__main__':
    main()
