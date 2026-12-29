"""What stands in the Bomb Arena: the pillar, the crates, the stone the lava
leaves, the bomb (lit, and red hot before it goes off), the braziers and the
eight powers. See draw_arena.py."""
import numpy as np
from PIL import Image, ImageDraw

from solid import K, ball, box, both, drum, image, minus, noise, paint, render, rgb, rod, sprite

F = 32


def lines(p, axis, step, width, at=0.):
    """0 to 1: how much a point is in a groove across `axis`, one each `step`"""
    d = np.abs((p[..., axis] - at + step / 2) % step - step / 2)
    return np.clip(1 - d / width, 0, 1)


# ------------------------------------------------------------------ pillar
def pillar():
    cx = cy = 17.6
    stone = paint('78818f', .10, .16, 6., 3)
    pale = paint('949cab', .14, .12, 5., 5)
    steel = paint('4c5565', .40, .10, 4., 8, hard=14)
    gold = paint('8a7038', .30, .08, 3., 9, hard=16)
    body = box(cx, cy, 0, 12.5, 25, 25, 1.6)
    body = minus(body, both(box(cx, cy + 14, 3.2, 8.6, 17, 6, .6), box(cx + 14, cy, 3.2, 8.6, 6, 17, .6)))
    return sprite(render([
        (box(cx, cy, 0, 2.2, 27.5, 27.5, .8), steel),
        (body, stone),
        (box(cx, cy, 10.6, 13.4, 26.6, 26.6, 1.), pale),
        (box(cx, cy, 13, 14.4, 17.5, 17.5, .8), steel),
        (drum(cx, cy, 14, 15.6, 5.4, 4.6), gold),
        (both(*[ball(cx + a * 10.6, cy + b * 10.6, 13.2, 1.35) for a in (-1, 1) for b in (-1, 1)]), gold),
    ], F, F, 20))


# ------------------------------------------------------------------ crates
def crate(kind):
    cx = cy = 17.4
    dark, wood, light = rgb('8a5526'), rgb('b8783a'), rgb('dca05a')

    def planks(axis, seed):
        def f(p, n):
            up = np.abs(n[..., 2]) > .6
            along = np.where(up, axis, 2 if False else axis)
            a = p[..., 1 - axis] if True else along
            side = p[..., 2]
            across = np.where(up, a, side)
            plank = np.floor(across / 5.2)
            tone = noise(np.stack([plank * 7.3 + seed, plank * 0 + seed, plank * 0], -1), 1., seed, 1)
            grain = noise(np.stack([p[..., 0] * (.25 if axis == 0 else 1.6), p[..., 1] * (1.6 if axis == 0 else .25), p[..., 2] * 1.6], -1), 1.6, seed)
            c = dark + (wood - dark) * np.clip(.25 + tone * .55 + grain * .6, 0, 1.2)[..., None]
            gap = np.clip(1 - np.abs(across / 5.2 - np.round(across / 5.2)) * 5.2 / .62, 0, 1)
            return c * (1 - .62 * gap[..., None]), np.full(len(p), .06, np.float32), 12
        return f

    frame = paint(light, .10, .22, 4., 11 + kind)
    iron = paint('4a5160', .55, .10, 3., 4, hard=12)
    top, w = 11.5, 24.6
    beams = []
    for a in (-1, 1):
        beams += [box(cx + a * (w / 2 - 1.6), cy, top - 1, top + 1.1, 4., w + 1, .5), box(cx, cy + a * (w / 2 - 1.6), top - 1, top + 1.1, w + 1, 4., .5)]
    beams += [box(cx + w / 2, cy + a * (w / 2 - 1.6), 0, top, 1.8, 4., .4) for a in (-1, 1)]
    beams += [box(cx + a * (w / 2 - 1.6), cy + w / 2, 0, top, 4., 1.8, .4) for a in (-1, 1)]
    scene = [(box(cx, cy, 0, top, w, w, .6), planks(kind % 2, 20 + kind)), (both(*beams), frame)]
    if kind == 0:
        # a brace from corner to corner
        s = w / 2 - 3
        scene.append((lambda p: np.maximum(np.abs((p[..., 0] - cx) - (p[..., 1] - cy)) / 1.414 - 1.9, np.maximum(np.maximum(np.abs(p[..., 0] - cx) - s, np.abs(p[..., 1] - cy) - s), np.abs(p[..., 2] - top) - .9)), frame))
    elif kind == 1:
        scene.append((both(box(cx, cy, top - .5, top + .9, 4, w - 5, .4), box(cx, cy, top - .5, top + .7, w - 5, 4, .4)), frame))
    else:
        s = w / 2 - 3
        scene.append((lambda p: np.maximum(np.abs((p[..., 0] - cx) + (p[..., 1] - cy)) / 1.414 - 1.9, np.maximum(np.maximum(np.abs(p[..., 0] - cx) - s, np.abs(p[..., 1] - cy) - s), np.abs(p[..., 2] - top) - .9)), frame))
    corners = [box(cx + a * (w / 2 - 1.4), cy + b * (w / 2 - 1.4), top - 2.2, top + 1.7, 5., 5., .6) for a in (-1, 1) for b in (-1, 1)]
    scene.append((both(*corners), iron))
    return sprite(render(scene, F, F, 16))


# ------------------------------------------------------------------ the lava's stone
def stone():
    cx = cy = 17.4

    def coat(p, n):
        # cold black glass with the fire still in its cracks
        q = p / 5.
        a = noise(q * 5, 7., 31, 2)
        b = noise(q * 5 + 40, 7., 77, 2)
        crack = np.clip(1.25 - np.minimum(np.abs(a - .5), np.abs(b - .5) + .01) / .03, 0, 1)
        base = rgb('453d4c') * (.8 + .7 * noise(p, 4., 12))[..., None]
        hot = rgb('f0480c') * (1 - crack[..., None]) + rgb('ffb23c') * crack[..., None]
        return base * (1 - crack[..., None]) + hot * crack[..., None], .35 * (1 - crack), 18, crack * 1.1
    lump = lambda p: box(cx, cy, 0, 13, 27, 27, 5.)(p) + (noise(p, 6., 9, 2) - .5) * 3.4
    return sprite(render([(lump, coat)], F, F, 20, steps=120), sharp=.4)


# ------------------------------------------------------------------ the bomb
def bomb(t, hot=False):
    """t: 0 to 1 of its loop. Drawn as a ball seen straight on: from the game's angle a ball is an egg"""
    over = 6
    wave = np.sin(t * 2 * np.pi)
    r = 11.2 * (1 + (.09 if hot else .03) * wave)
    cx, cy = 16., 30.4 - r
    flash = .5 + .5 * wave  # hot: from red to nearly white, never back to iron
    yy, xx = (np.mgrid[0:F * over, 0:F * over] + .5) / over
    x, y = (xx - cx) / r, (yy - cy) / r
    d = x * x + y * y
    z = np.sqrt(np.clip(1 - d, 0, 1))
    n = np.stack([x, y, z], -1)
    sun = np.float32([-.48, -.58, .66])
    light = np.clip(n @ sun, 0, 1)
    half = (sun + np.float32([0, 0, 1])) / np.linalg.norm(sun + np.float32([0, 0, 1]))
    c = rgb('e8371a') * (1 - flash) + rgb('ffd98a') * flash if hot else rgb('333a4e')
    a = np.zeros((F * over, F * over, 4), np.float32)
    a[..., :3] = c * ((.62 + .50 * light) if hot else (.30 + .85 * light))[..., None]
    # the floor's light from below, then the lamp's on the iron
    a[..., :3] += rgb('7f92c8' if not hot else 'ffb060') * (np.clip(n @ np.float32([.45, .72, -.1]), 0, 1) ** 3 * .42)[..., None]
    a[..., :3] += np.clip(n @ half, 0, 1)[..., None] ** 46 * .95
    a[..., 3] = d <= 1
    im = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8), 'RGBA')
    pen = ImageDraw.Draw(im)
    o = lambda *q: [(u * over, v * over) for u, v in q]
    # the neck, tilted, and the fuse
    nx, ny = cx + r * .56, cy - r * .74
    pen.polygon(o((nx - 3.6, ny - .2), (nx + .6, ny - 3.4), (nx + 3.4, ny + .4), (nx - .6, ny + 3.6)), fill=(150, 160, 182, 255))
    pen.polygon(o((nx - 3.6, ny - .2), (nx + .6, ny - 3.4), (nx + 1.4, ny - 2.3), (nx - 2.8, ny + .9)), fill=(214, 222, 238, 255))
    tip = (nx + 3.4, max(3.2, ny - 6.2))
    pen.line(o((nx - .3, ny - 1.2), (nx + .7, ny - 4.0), (nx + 2.2, ny - 5.6), tip), fill=(236, 214, 160, 255), width=round(1.9 * over))
    a = np.asarray(im).astype(np.float32) / 255
    a = a.copy()
    a[..., :3] *= a[..., 3:]
    a = a.reshape(F, over, F, over, 4).mean((1, 3))
    a[..., :3] /= np.maximum(a[..., 3:], 1e-6)
    out = sprite(a, sharp=.25)
    im = image(out)
    x, y = round(tip[0]), round(tip[1])
    turn = int(t * 8) % 4
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)) if turn in (0, 2) else ((1, 1), (-1, -1), (1, -1), (-1, 1)):
        for i in range(1, (4 if turn == 0 else 3) + (1 if hot else 0)):
            q = (x + dx * i, y + dy * i)
            if 0 <= q[0] < F and 0 <= q[1] < F:
                im.putpixel(q, [(255, 246, 170, 255), (255, 186, 48, 255), (240, 96, 16, 255), (190, 40, 14, 255)][i - 1])
    for q in ((x, y), (x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
        if 0 <= q[0] < F and 0 <= q[1] < F:
            im.putpixel(q, (255, 255, 238, 255))
    return im


# ------------------------------------------------------------------ powers
def glyph(kind, size):
    """the power's sign, white on nothing, `size` pixels of a side"""
    n = 8
    im = Image.new('L', (size * n, size * n))
    d = ImageDraw.Draw(im)
    s = size * n / 100
    P = lambda *pts: [(x * s, y * s) for x, y in pts]
    E = lambda x, y, r, fill=255: d.ellipse([(x - r) * s, (y - r) * s, (x + r) * s, (y + r) * s], fill=fill)

    def flame(cx, cy, k, fill=255):
        pts = []
        for x, y in ((0, -50), (10, -30), (24, -14), (33, 6), (30, 28), (16, 44), (0, 48), (-16, 44), (-30, 28), (-33, 8), (-25, -8), (-18, 2), (-12, -12), (-8, -34)):
            pts.append((cx + x * k, cy + y * k))
        d.polygon(P(*pts), fill=fill)
    if kind == 'bomb':
        E(44, 60, 34)
        d.line(P((64, 34), (74, 20), (88, 24)), fill=255, width=round(8 * s))
        d.rectangle([56 * s, 26 * s, 74 * s, 42 * s], fill=255)
        E(32, 48, 8, 0)
    elif kind == 'range':
        flame(50, 50, 1.)
        flame(50, 70, .48, 0)
    elif kind == 'fullfire':
        flame(50, 50, .92)
        flame(50, 66, .42, 0)
        for x in (12, 88):
            flame(x, 64, .42)
    elif kind == 'speed':
        for x in (6, 34, 62):
            d.polygon(P((x, 12), (x + 16, 12), (x + 38, 50), (x + 16, 88), (x, 88), (x + 20, 50)), fill=255)
    elif kind == 'kick':
        d.polygon(P((30, 4), (62, 4), (60, 44), (92, 62), (94, 82), (24, 82), (22, 60)), fill=255)
        d.rectangle([22 * s, 88 * s, 94 * s, 98 * s], fill=255)
        for y in (18, 34, 50):
            d.rectangle([2 * s, y * s, 16 * s, (y + 7) * s], fill=255)
    elif kind == 'pierce':
        d.polygon(P((2, 38), (56, 38), (56, 14), (98, 50), (56, 86), (56, 62), (2, 62)), fill=255)
        d.rectangle([20 * s, 6 * s, 32 * s, 94 * s], fill=0)
        d.rectangle([23 * s, 4 * s, 29 * s, 96 * s], fill=255)
    elif kind == 'heart':
        E(29, 34, 25)
        E(71, 34, 25)
        d.polygon(P((6, 44), (94, 44), (50, 96)), fill=255)
        d.rectangle([25 * s, 30 * s, 75 * s, 52 * s], fill=255)
    elif kind == 'skull':
        E(50, 40, 38)
        d.rectangle([28 * s, 60 * s, 72 * s, 94 * s], fill=255)
        E(34, 44, 11, 0)
        E(66, 44, 11, 0)
        d.polygon(P((50, 54), (56, 66), (44, 66)), fill=0)
        for x in (38, 50, 62):
            d.rectangle([(x - 2) * s, 78 * s, (x + 2) * s, 96 * s], fill=0)
    return np.asarray(im.resize((size, size), Image.LANCZOS)).astype(np.float32) / 255


POWERS = {'bomb': '3d7be0', 'range': 'e8661e', 'speed': '22a86a', 'kick': '17a5b8', 'pierce': 'c9308f', 'fullfire': 'e6ae1c', 'heart': 'd92b3c', 'skull': '5b3a8c'}


def power(kind, t):
    """a thick tile of its own colour with its sign, and a glint that crosses it"""
    cx = cy = 18.2
    c = rgb(POWERS[kind])
    rim = paint(np.minimum(c * 1.25 + .18, 1), .5, .04, 4., 2, hard=14)
    face = paint(c * .80, .15, .06, 5., 3)
    a = sprite(render([
        (minus(box(cx, cy, 0, 6.2, 24, 24, 2.4), box(cx, cy, 4.6, 9, 18.6, 18.6, 1.4)), rim),
        (box(cx, cy, 0, 4.8, 20, 20, .5), face),
    ], F, F, 12), sharp=.3)
    size = 16
    g = glyph(kind, size)
    x0 = y0 = round(cx - K * 4.8 - size / 2)
    part = a[y0:y0 + size, x0:x0 + size, :3]
    low = np.roll(g, (1, 1), (0, 1))[..., None] * .75
    part[:] = part * (1 - low) + c * .18 * low
    part[:] = part * (1 - g[..., None]) + np.float32([1, .985, .93]) * g[..., None]
    # the glint
    yy, xx = np.mgrid[0:F, 0:F]
    at = -16 + t * 84
    band = np.clip(1 - np.abs(xx + yy - at) / 3.2, 0, 1)[..., None] * .55 * a[..., 3:]
    a[..., :3] = a[..., :3] * (1 - band) + band
    return image(a)


# ------------------------------------------------------------------ the brazier (64 x 64)
def fire(w, h, t, seed, wide=.8):
    """tongues of fire in a box of w x h pixels, its foot at the bottom; loops as t goes 0 to 1"""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    up = 1 - (yy + .5) / h
    x = (xx + .5) / w * 2 - 1
    a = 2 * np.pi * t
    p = np.stack([xx * .9 + 9 * np.cos(a) * .35, yy * .8 + 9 * np.sin(a) * .35, np.full_like(xx, seed * 11.) + 3 * np.sin(a)], -1)
    n = noise(p, 4.2, seed, 2) - .5
    sway = .22 * np.sin(a + up * 4 + seed) * up
    body = wide * (1 - up ** 1.3) * (.65 + .5 * np.sin(np.clip(up * 3.6, 0, np.pi)))
    v = body - np.abs(x - sway) + n * (.55 + up * .9)
    return v


HEAT = [(.00, (110, 20, 16)), (.10, (196, 48, 14)), (.24, (244, 116, 22)), (.42, (255, 184, 48)), (.62, (255, 238, 140)), (.80, (255, 255, 236))]


def heat(v):
    out = np.zeros((*v.shape, 4), np.float32)
    for level, colour in HEAT:
        out[v > level] = [*(q / 255 for q in colour), 1]
    return out


def brazier(t):
    cx = cy = 47.5
    stone = paint('8b94a5', .1, .16, 5., 3)
    iron = paint('454c5b', .6, .1, 3., 4, hard=12)
    gold = paint('d79a35', .6, .08, 3., 9, hard=14)
    coal = paint('ff9a30', 0, .5, 2.2, 5)
    glowing = lambda p, n: (coal(p, n)[0], np.zeros(len(p), np.float32), 10, np.full(len(p), 1., np.float32))
    a = sprite(render([
        (box(cx, cy, 0, 4, 24, 24, 1.), stone),
        (box(cx, cy, 4, 16, 17, 17, 1.2), stone),
        (box(cx, cy, 15, 18, 21, 21, 1.), stone),
        (minus(drum(cx, cy, 18, 26, 6.5, 12.5), drum(cx, cy, 21, 30, 5, 11)), iron),
        (minus(drum(cx, cy, 24.6, 27, 13, 13.2), drum(cx, cy, 23, 30, 10.8, 10.8)), gold),
        (drum(cx, cy, 20, 24.6, 9, 10.6), glowing),
    ], 64, 64, 34, over=3), sharp=.4)
    v = fire(20, 26, t, 4, .92)
    f = heat(v)
    x0, y0 = round(cx - K * 25 - 10), round(cy - K * 25 - 22)
    part = a[y0:y0 + 26, x0:x0 + 20]
    part[f[..., 3] > 0] = f[f[..., 3] > 0]
    return image(a)
