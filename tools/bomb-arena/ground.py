"""The Bomb Arena's ground, one picture: the slabs, the eight places the players start from, the border and the rock the
arena stands on; and the magma round it. See draw_arena.py."""
import numpy as np

from solid import noise, rgb

T = 32
W, H = 15, 11
LEFT, TOP, RIGHT, BOTTOM = 2, 4, 3, 3  # tiles of the picture round the arena
SPAWNS = [(0, 0), (14, 10), (14, 0), (0, 10), (7, 0), (7, 10), (0, 5), (14, 5)]
TEAMS = ['4f8df5', 'ef4b3f', '44c46a', 'f2b32c', 'b45cf0', '2fc4d6', 'f07ab8', 'e8edf5']


def points(w, h, z=0.):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) + .5
    return np.stack([xx, yy, np.full_like(xx, z)], -1)


def slabs(w, h, x0, y0):
    """slate, light and dark in turn; the light comes from the upper left"""
    p = points(w, h) + np.float32([x0 * 32, y0 * 32, 0])
    cx, cy = np.floor(p[..., 0] / 32), np.floor(p[..., 1] / 32)
    fx, fy = p[..., 0] % 32, p[..., 1] % 32
    odd = ((cx + cy) % 2)[..., None]
    base = rgb('66728a') * (1 - odd) + rgb('59647b') * odd
    tone = noise(np.stack([cx * 3.7, cy * 5.1, cx * 0], -1), 1., 5, 1) - .5
    grain = noise(p, 7., 3) - .5
    fine = noise(p, 1.6, 8, 1) - .5
    c = base * (1 + .08 * tone + .13 * grain + .07 * fine)[..., None]
    # the joint, and the slab's edge in the light and in the shade
    joint = np.minimum(np.minimum(fx, 32 - fx), np.minimum(fy, 32 - fy))
    c = np.where((joint < 1)[..., None], c * .66, c)
    c = np.where((((fx >= 1) & (fx < 2)) | ((fy >= 1) & (fy < 2)))[..., None] & (joint >= 1)[..., None], c * 1.17, c)
    c = np.where((((fx >= 30) & (fx < 31)) | ((fy >= 30) & (fy < 31)))[..., None] & (joint >= 1)[..., None], c * .86, c)
    # a few cracks
    k = np.abs(noise(p, 19., 41, 2) - .5)
    k2 = noise(p, 60., 47, 2)
    crack = (k < .006) & (k2 > .60) & (joint >= 1)
    return np.where(crack[..., None], c * .68, c)


def floor(tiles=8):
    """the slabs alone, tiles x tiles, without a seam (their grain is cut at a joint)"""
    out = np.ones((tiles * 32, tiles * 32, 4), np.float32)
    out[..., :3] = np.clip(slabs(tiles * 32, tiles * 32, 0, 0), 0, 1)
    return out


def _over(out, mask, colour, alpha):
    """lays a colour on a picture that may be clear there"""
    a = np.where(mask, alpha, 0.)[..., None]
    c = np.float32(colour) if not isinstance(colour, str) else rgb(colour)
    under = out[..., 3:] * (1 - a)
    total = a + under
    out[..., :3] = np.where(total > 0, (c * a + out[..., :3] * under) / np.maximum(total, 1e-6), 0)
    out[..., 3:] = total


def marks():
    """what lies on the slabs, 15 x 11 tiles, clear elsewhere: where each starts, and the shadows"""
    h, w = H * 32, W * 32
    out = np.zeros((h, w, 4), np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) + .5
    dark = (.03, .04, .09)
    # the shadow of the border (it stands to the north and the west) and of each pillar (to its south and its east)
    _over(out, np.ones((h, w), bool), dark, np.clip(1 - np.minimum(xx, yy) / 7, 0, 1) * .42)
    for py in range(1, H, 2):
        for px in range(1, W, 2):
            x, y = xx - px * 32, yy - py * 32
            along_s, along_e = (x > 3) & (x < 37), (y > 3) & (y < 37)
            _over(out, (y >= 32) & (y < 39) & along_s, dark, np.clip((39 - y) / 7, 0, 1) * .46)
            _over(out, (x >= 32) & (x < 39) & along_e & ~((y >= 32) & along_s), dark, np.clip((39 - x) / 7, 0, 1) * .46)

    def inlay(mask, colour, alpha):
        up = (np.roll(mask, 1, 0) | np.roll(mask, 1, 1)) & ~mask
        down = (np.roll(mask, -1, 0) | np.roll(mask, -1, 1)) & ~mask
        _over(out, down, dark, .38)
        _over(out, up, (1, 1, 1), .13)
        _over(out, mask, colour, alpha)
    for (sx, sy), colour in zip(SPAWNS, TEAMS):
        r = np.hypot(xx - sx * 32 - 16, yy - sy * 32 - 16)
        inlay((r > 9.2) & (r < 12.2), colour, .86)
        inlay(r < 2.8, colour, .86)
    return out


def _platform(out, x, y, w, h, border, depth, studs=True):
    """a block of masonry w x h px at (x, y) whose top is left clear, with a border of pale stone; `depth` px of rock under it"""
    k = .5
    height, width = out.shape[:2]
    gy, gx = np.mgrid[0:height, 0:width].astype(np.float32) + .5
    x0, y0, x1, y1 = x - border, y - border, x + w + border, y + h + border
    south, east = (gy - y1) / k, (gx - x1) / k
    on_south = (south >= 0) & (south < depth) & (gx - k * south >= x0) & (gx - k * south < x1)
    on_east = (east >= 0) & (east < depth) & (gy - k * east >= y0) & (gy - k * east < y1) & ~on_south
    for mask, z, along, base in ((on_south, south, gx - k * south, .62), (on_east, east, gy - k * east, .40)):
        course = np.floor(z / 13)
        brick = (along + (course % 2) * 17) % 34
        rough = noise(np.stack([along, z, z * 0], -1), 6., 21)
        tone = noise(np.stack([np.floor((along + (course % 2) * 17) / 34) * 5.3, course * 3.1, course * 0], -1), 1., 4, 1)
        v = base * (.78 + .30 * rough + .22 * tone)
        v = np.where((z % 13 < 1.6) | (brick < 1), v * .6, v)
        c = rgb('77839c') * v[..., None]
        glow = np.clip((z - depth * .30) / (depth * .70), 0, 1)[..., None] ** 1.6  # the magma lights its foot
        c = c * (1 - glow * .45) + rgb('f0601a') * glow * .70
        out[mask, :3], out[mask, 3] = c[mask], 1
    ring = (gx >= x0) & (gx < x1) & (gy >= y0) & (gy < y1)
    inside = (gx >= x) & (gx < x + w) & (gy >= y) & (gy < y + h)
    rail = ring & ~inside
    c = rgb('97a2b8') * (.88 + .24 * noise(points(width, height), 6., 33))[..., None]
    flat = np.minimum(np.minimum(gx - x0, x1 - gx), np.minimum(gy - y0, y1 - gy))
    inner = np.maximum(np.maximum(x - gx, gx - x - w), np.maximum(y - gy, gy - y - h))
    along_x = (gy < y) | (gy > y + h)
    block = np.where(along_x, (gx - x) % 64, (gy - y) % 64)
    c = np.where((np.minimum(block, 64 - block) < 1)[..., None], c * .6, c)
    if border > 9:
        c = np.where((((flat >= 3.5) & (flat < 4.5)) | ((inner >= 3) & (inner < 4)))[..., None], c * .72, c)
        c = np.where(((flat >= 4.5) & (flat < 5.5))[..., None], c * 1.14, c)
    lit = (gx - x0 < 1.5) | (gy - y0 < 1.5) | ((gx > x + w) & (inner < 1.2)) | ((gy > y + h) & (inner < 1.2))
    dark = (x1 - gx < 1.5) | (y1 - gy < 1.5) | ((gx < x) & (inner < 1.6)) | ((gy < y) & (inner < 1.6))
    c = np.where(lit[..., None], c * 1.25, c)
    c = np.where(dark[..., None], c * .52, c)
    out[rail, :3], out[rail, 3] = c[rail], 1
    out[inside] = 0
    if studs:
        m = border / 2
        places = [(x - m, y + 32 * i) for i in range(2, h // 32, 2)] + [(x + w + m, y + 32 * i) for i in range(2, h // 32, 2)]
        places += [(x + 32 * i, y - m) for i in range(2, w // 32, 2)] + [(x + 32 * i, y + h + m) for i in range(2, w // 32, 2)]
        for sx, sy in places:
            r = np.hypot(gx - sx, gy - sy)
            tint = np.clip(1.15 - ((gx - sx) + (gy - sy)) * .16, .5, 1.6)[..., None]
            out[r < 3.4, :3] = rgb('30343f')
            out[r < 2.5, :3] = np.clip(rgb('d8a23c') * tint, 0, 1)[r < 2.5]
    return inside


def arena(balcony=False):
    """what stands round the slabs, clear where the floor or the magma shows: the border, the rock; with the
    `balcony` north of it (a room's, where who is out waits)"""
    w, h = (W + LEFT + RIGHT) * 32, (H + TOP + BOTTOM) * 32
    out = np.zeros((h, w, 4), np.float32)
    clear = np.zeros((h, w), bool)
    if balcony:
        clear |= _platform(out, LEFT * 32, (TOP - 2) * 32, W * 32, 32, 7, 22, False)
    clear |= _platform(out, LEFT * 32, TOP * 32, W * 32, H * 32, 13, 40)
    solid = (out[..., 3] > 0) | clear
    near = np.zeros_like(solid)
    near[1:] |= solid[:-1]
    near[:-1] |= solid[1:]
    near[:, 1:] |= solid[:, :-1]
    near[:, :-1] |= solid[:, 1:]
    out[near & ~solid] = (*rgb('2a0f0c'), 1)
    return np.clip(out, 0, 1)


def magma(frame, frames, tiles=7):
    """tiles x tiles tiles of cooling rock on fire, without a seam; loops"""
    n = tiles * 32
    rng = np.random.RandomState(7)
    count = 24
    seeds = rng.rand(count, 2) * n
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) + .5
    a = 2 * np.pi * frame / frames
    # the plates' edges are not straight
    wob = lambda s: (np.sin(xx * 2 * np.pi / n * 5 + s) + np.sin(yy * 2 * np.pi / n * 6 + s * 2) + np.sin((xx + yy) * 2 * np.pi / n * 9 + s * 3)) * 2.1
    px, py = xx + wob(1.), yy + wob(4.)
    d = []
    for sx, sy in seeds:
        dx, dy = np.abs(px - sx) % n, np.abs(py - sy) % n
        d.append(np.hypot(np.minimum(dx, n - dx), np.minimum(dy, n - dy) * 1.12))
    d = np.stack(d)
    order = np.argsort(d, 0)
    first, second = np.take_along_axis(d, order[:1], 0)[0], np.take_along_axis(d, order[1:2], 0)[0]
    edge = second - first
    which = order[0]
    phase = rng.rand(count) * 2 * np.pi
    tone = rng.rand(count)
    pulse = .5 + .5 * np.sin(a + phase[which] + (xx + yy) * 2 * np.pi / n * 2)
    width = 2.6 + 1.8 * pulse
    c = np.zeros((n, n, 3), np.float32)
    grain = np.random.RandomState(3).rand(n, n)
    grain = (grain + np.roll(grain, 1, 0) + np.roll(grain, 1, 1) + np.roll(grain, (1, 1), (0, 1))) / 4
    rock = rgb('2a1b22') * (.80 + .45 * tone[which] + .55 * (grain - .5))[..., None]
    # each plate's upper left edge catches the light; its foot glows
    lift = np.clip((edge - width) / 5, 0, 1)
    c = rock * (.72 + .42 * lift)[..., None]
    c += rgb('b8300c') * (np.clip(1 - (edge - width) / 9, 0, 1) ** 2 * (.30 + .25 * pulse))[..., None]
    v = np.clip(1 - edge / width, 0, 1)
    for level, colour in ((.0, '5e160e'), (.20, '86240c'), (.45, 'b4400e'), (.72, 'd86a18'), (.92, 'f0983a')):
        c[(v > level) & (edge < width)] = rgb(colour)
    return np.clip(c, 0, 1)
