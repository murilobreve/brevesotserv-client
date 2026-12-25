#!/usr/bin/env python3
"""Draw the black hole that opened in the middle of Thais, for the hub of the hunts (the server's tools/mapper/blackhole.py).

    python3 draw_blackhole.py <work dir of blackhole.py city>

One picture of 128 x 128 tiles over the whole city: the void round it, the thickness of the ground at its edge, the few
cubes that come loose, and in the middle the paving that stretches into the hole. Where it is transparent the map shows. It
goes on the map as one item per 32 x 32 tiles whose pattern shows each tile its own piece
(art/props/blackhole/veil-<column><row>.png, build_props.py). The light round the hole, 8 x 8 tiles in 16 frames, is
hole.png (the temple deep in it, where it leads, is modules/game_shaders/images/temple.png, bent as rift.frag bends it).
All of it clean: a circle, a thin ring, nothing else (the owner, 2026-12-24: "mais sutil, mais elegante, mais limpo").
The portals, 24 frames each, are told apart by their shape alone (the owner, 2026-12-25): portal-<colour>.png a hunt's, a
small hole with a thin ring; portal-gate-<colour>.png the one that leads to more portals, 2 x 2 tiles with eight small holes
in orbit; portal-gold.png a quest's and portal-boss.png a boss's, an eclipse with its corona (gate and eclipse after
src/gate.png and src/eclipse.png, generated); portal-small.png the great hole made small, to the temple, and
portal-horizon.png a golden one, with its disc of light, to the events' room. What is seen in them, a monster or a prize, the
client draws (modules/game_tplabels). tube.png is the inside of the wormhole of the Linked Tasks, 16 x 16 tiles that repeat
along it, tube-west.png and tube-east.png its two ends. What moves in the city and in the wormhole beside these is the
client's shader (game_shaders, rift.frag); glow.png and wave.png there are the light one comes out of a wormhole with.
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


# --- the portals (the owner, 2026-12-25: "mais clean", "diferenciar um que e quest, um que e um TP que leva para outros TPs"):
# each kind has a shape of its own, and all are a perfect black disc with a hairline of light, as the great hole. What each
# leads to is seen inside (game_tplabels). The gate and the eclipse are pictures of an image model (src/), the rest is formula.
SS = 16  # drawn so many times larger, then brought down: soft edges, partly transparent (build_props.py keeps that)
TURNS = 24  # frames of a loop
HUNT, GATE = ('green', 'violet', 'red'), ('green', 'violet', 'red', 'blue')
LIGHT = {'green': (150, 236, 150), 'violet': (192, 150, 255), 'red': (255, 122, 112), 'blue': (128, 200, 255), 'gold': (255, 206, 96), 'white': (246, 232, 255)}


def disc(size):
    """x, y, r in the picture's own pixels from its middle, and the angle, SS times finer"""
    j, i = np.mgrid[0:size * SS, 0:size * SS].astype(np.float32)
    x, y = (i + .5) / SS - size / 2, (j + .5) / SS - size / 2
    return x, y, np.hypot(x, y), np.arctan2(y, x)


def small(colour, alpha):
    """to the picture's own pixels; the colour weighs by how solid it is, or the edge would go dark"""
    size = alpha.shape[0] // SS
    a = alpha.reshape(size, SS, size, SS).mean((1, 3))
    c = (colour * alpha[..., None]).reshape(size, SS, size, SS, 3).mean((1, 3)) / np.maximum(a, 1e-3)[..., None]
    out = np.zeros((size, size, 4), np.uint8)
    out[..., :3], out[..., 3] = np.clip(c, 0, 255), np.clip(a * 255 + .5, 0, 255)
    out[out[..., 3] < 6] = 0
    return out


def step(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def ringed(light, halo, wide=.62, inside=None):
    """a hunt's: black, a hairline of light, and the ground a little darker round it"""
    x, y, r, a = disc(T)
    light, out = np.array(light, np.float32), []
    for f in range(TURNS):
        turn = 2 * np.pi * f / TURNS
        lean = .5 + .5 * np.cos(a - turn)
        line = np.exp(-((r - 13.2) / wide) ** 2) * (.70 + .30 * lean)
        glow = np.exp(-np.abs(r - 13.2) / 1.3) * (.20 + .16 * lean) * halo
        col = np.zeros(r.shape + (3,), np.float32) + np.array([3, 2, 6], np.float32)
        if inside is not None:
            col += inside
        col += light * np.clip(line + glow, 0, 1)[..., None]
        alpha = np.where(r < 13.4, 1, np.maximum(np.clip(line + glow * .8, 0, 1), .62 * (1 - step(13.4, 15.9, r))))
        out.append(small(np.clip(col, 0, 255), alpha))
    return np.vstack(out)


def tinted(name, light):
    """an image model's picture in one light: how bright each of its pixels is, and how solid"""
    im = np.asarray(Image.open(os.path.join(OUT, 'src', name + '.png')).convert('RGBA')).astype(np.float32)
    bright = np.clip(im[..., :3].max(2) / 255, 0, 1)
    light = np.array(light, np.float32)
    col = light * np.clip(bright * 1.25, 0, 1)[..., None] + (255 - light) * (np.clip(bright - .72, 0, 1) / .28)[..., None] * .55
    return col, im[..., 3] / 255


def look_at(picture, u, v):
    """a picture at u, v from -1 to 1"""
    n = picture.shape[0]
    i, j = np.clip((u * .5 + .5) * n - .5, 0, n - 1.01), np.clip((v * .5 + .5) * n - .5, 0, n - 1.01)
    p, q = i.astype(int), j.astype(int)
    a, b = i - p, j - q
    if picture.ndim == 3:
        a, b = a[..., None], b[..., None]
    return (picture[q, p] * (1 - a) + picture[q, p + 1] * a) * (1 - b) + (picture[q + 1, p] * (1 - a) + picture[q + 1, p + 1] * a) * b


def gate(light):
    """2 x 2 tiles: a large hole, and eight small ones that go slowly round it. It leads to more of them"""
    x, y, r, a = disc(2 * T)
    col, alpha = tinted('gate', light)
    out, half = [], T * 1.135  # the orbit reaches the picture's edge: the black is 22.8 pixels wide from the middle
    for f in range(TURNS):
        turn = np.pi / 4 * f / TURNS  # to the next one's place: the loop has no seam
        c, s = np.cos(turn), np.sin(turn)
        orbit = step(24.8, 25.4, r)  # only what is on the orbit turns
        u, v = np.where(orbit > .5, x * c + y * s, x) / half, np.where(orbit > .5, y * c - x * s, y) / half
        a_ = look_at(alpha, u, v)
        out.append(small(look_at(col, u, v), np.where(r < 23, 1, np.maximum(a_, .45)) * (1 - step(30.6, 32, r))))
    return np.vstack(out)


def door(light):
    """2 x 2 tiles: a hunt's hole made large, with a second line round it, thin: to the other rooms"""
    x, y, r, a = disc(2 * T)
    light, out = np.array(light, np.float32), []
    for f in range(TURNS):
        lean = .5 + .5 * np.cos(a - 2 * np.pi * f / TURNS)
        line = np.exp(-((r - 23.6) / .85) ** 2) * (.76 + .24 * lean) + np.exp(-((r - 27.2) / .5) ** 2) * (.30 + .16 * lean)
        glow = np.exp(-np.abs(r - 23.6) / 1.8) * (.22 + .16 * lean)
        col = np.array([3, 2, 6], np.float32) + light * np.clip(line + glow, 0, 1)[..., None]
        alpha = np.where(r < 23.8, 1, np.maximum(np.clip(line + glow * .8, 0, 1), .62 * (1 - step(24, 30.5, r))))
        out.append(small(np.clip(col, 0, 255), alpha))
    return np.vstack(out)


def eclipse(light, deep):
    """a great quest's (gold) and a boss's (red): the corona of an eclipse; `deep`, the rim that keeps it seen on pale ground"""
    x, y, r, a = disc(T)
    col, alpha = tinted('eclipse', light)
    out = []
    # the picture's corona, .80 to .95 of its half, over 11.6 to 16 of ours
    far = np.where(r < 11.6, r / 11.6 * .80, .80 + (r - 11.6) / 4.4 * .15)
    u, v = far * np.cos(a), far * np.sin(a)
    c0, a0 = look_at(col, u, v), look_at(alpha, u, v)
    for f in range(TURNS):
        turn = 2 * np.pi * f / TURNS
        lean = .5 + .5 * np.cos(a - turn)
        much = np.where(r > 11.8, .74 + .26 * lean, 1)
        line = np.exp(-((r - 12.1) / .55) ** 2) * (.75 + .25 * lean)
        c = np.clip(c0 * much[..., None] + np.array(light, np.float32) * line[..., None] * .9, 0, 255)
        solid = np.where(r < 12.2, 1, np.maximum(a0 * much, .45 * (1 - step(12.4, 15.9, r)))) * (1 - step(15.2, 16, r))
        rim = np.where(r < 12.3, 0, 1 - step(13.1, 14.1, r))
        c, solid = c * (1 - rim[..., None]) + np.array(deep, np.float32) * rim[..., None], np.maximum(solid, rim * (.85 + .15 * lean))
        out.append(small(c, solid))
    return np.vstack(out)


def horizon():
    """The way to the events' room (the server's tools/mapper/horizon.py): the golden hole of that room made small. Its disc of light is
    seen nearly from its edge: the far side of it stands bent over the black, a thin line of it under it, and the near side
    passes in front. The disc turns."""
    x, y, r, a = disc(T)
    y = y + .4
    r, a = np.hypot(x, y), np.arctan2(y, x)
    inner, out = 8.9, []
    top = step(-.55, .75, -y / np.maximum(r, 1e-3))  # 1 over it, 0 under it
    wide = 1.25 + 3.1 * top
    # the near side: half an oval, thin, that ends in points left and right
    reach = 15.6
    along = np.clip(1 - (x / reach) ** 2, 0, 1)
    band = (y - 1.2 - 2.5 * np.sqrt(along)) / (.35 + 1.05 * along)
    lean = 1 - .16 * x / 16  # brighter where it comes to us
    for f in range(TURNS):
        turn = 2 * np.pi * f / TURNS / 4  # (four times the same round it: a quarter of a turn is a whole loop)
        grain = .88 + .12 * np.cos(4 * (a - turn) + .5 * r)
        away = (r - inner) / wide
        ring = step(-.10, .10, away) * np.exp(-np.maximum(away, 0) ** 1.5 * 1.5) * (.62 + .38 * top)
        front = np.exp(-band ** 2) * step(0, .30, along) * (.90 + .10 * np.cos(4 * (np.arcsin(np.clip(x / reach, -1, 1)) - turn)))
        light = np.maximum(ring * grain, front) * lean
        hot = np.clip(light, 0, 1)[..., None]
        col = np.array((214, 112, 30), np.float32) * (1 - hot) + np.array((255, 214, 138), np.float32) * hot + np.array((0, 24, 70), np.float32) * hot ** 4
        black = np.where(r < inner, 1, .50 * (1 - step(inner, inner + 5, r)))
        alpha = np.maximum(np.clip(light * 1.35, 0, 1), black)
        shown = np.where(light[..., None] > .02, col * np.clip(light * 1.5, 0, 1)[..., None], 0) + np.array((4, 3, 5), np.float32)
        out.append(small(np.clip(shown, 0, 255), alpha))
    return np.vstack(out)


def lights():
    """The light that comes out of a wormhole with who comes out of it (modules/game_shaders/rift.lua, which gives it the wormhole's
    colour): how it shines in the mouth, and the ring of it that goes out over the ground."""
    j, i = np.mgrid[0:256, 0:256]
    r = np.hypot(i - 127.5, j - 127.5) / 127.5
    glow = np.clip(1 - r, 0, 1) ** 1.7
    wave = np.exp(-((r - .88) / .035) ** 2) + .30 * np.clip(r / .88, 0, 1) ** 5 * (r < .88)
    for name, light in (('glow', glow), ('wave', wave * (1 - step(.95, 1, r)))):
        picture = np.full((256, 256, 4), 255, np.uint8)
        picture[..., 3] = np.clip(light * 255 + .5, 0, 255)
        Image.fromarray(picture).save(os.path.join(HERE, '..', '..', 'modules', 'game_shaders', 'images', name + '.png'), optimize=True)


def portals():
    """hunts, from weak to strong green, violet, red; gates to more portals, in the same three and blue; gold the great
    quests, red with a corona the bosses; and the great hole itself made small, with the temple deep in it, where it leads"""
    def save(name, picture):
        Image.fromarray(picture).save(os.path.join(OUT, 'portal-%s.png' % name), optimize=True)
    for name in HUNT:
        save(name, ringed(LIGHT[name], 1))
    for name in GATE:
        save('gate-' + name, door(LIGHT[name]) if name == 'blue' else gate(LIGHT[name]))
    save('gold', eclipse(LIGHT['gold'], (214, 146, 38)))
    save('boss', eclipse((255, 92, 78), (178, 34, 30)))
    x, y, r, a = disc(T)
    temple, much = beyond(x / 9.4, y / 9.4)  # with some black before the ring, as in the great one
    save('small', ringed(LIGHT['white'], 1.5, .7, temple * much * .85))
    save('horizon', horizon())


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
    lights()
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
