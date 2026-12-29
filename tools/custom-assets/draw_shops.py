"""Draws the two shops of Ventera's square (Gersao's and Archery's) in the game's projection, in the stone and slate of the temple.

Every pixel is a small block (x east, y south, z up) and the camera sees the top, the south and the east of it: what is z high shows
z to the left and z up. The shop faces south, the side the camera sees. Five tiles by four: the house (rows 0 and 1), the merchant's
row (2) and the counter (3). Usage: draw_shops.py <official things> <pb2 dir> <props art dir>; build_props.py then packs the pictures"""
import os
import sys

import numpy as np
from PIL import Image

W, D, H, LEFT = 256, 160, 128, 32   # the space drawn, and where its first tile starts
TILE = 32
RNG = np.random.RandomState(11)
NOISE = RNG.uniform(-1, 1, (512, 512))
STONE, DARK = np.array((122, 124, 134.)), np.array((74, 76, 88.))
SLATE, GOLD = np.array((60, 73, 103.)), np.array((226, 172, 70.))
WOOD, DEEP = np.array((120, 78, 44.)), np.array((74, 46, 28.))
CREAM = np.array((232, 222, 198.))


class Scene:
    def __init__(self):
        self.solid = np.zeros((H + 2, D + 2, W + 2), bool)
        self.color = np.zeros((H + 2, D + 2, W + 2, 3), 'float32')
        self.flat = np.zeros((H + 2, D + 2, W + 2), bool)   # its colour already has its light: a slope, a glass, a flame

    def fill(self, x0, x1, y0, y1, z0, z1, paint, where=None, flat=False):
        """the blocks of a box that `where(x, y, z)` keeps, painted by `paint` (a colour, or a function of x, y, z)"""
        z, y, x = np.mgrid[z0:z1, y0:y1, x0:x1]
        keep = np.ones(z.shape, bool) if where is None else where(x, y, z)
        z, y, x = z[keep], y[keep], x[keep]
        self.solid[z, y, x + LEFT] = True
        self.color[z, y, x + LEFT] = paint(x, y, z) if callable(paint) else paint
        self.flat[z, y, x + LEFT] = flat

    def carve(self, x0, x1, y0, y1, z0, z1, where):
        z, y, x = np.mgrid[z0:z1, y0:y1, x0:x1]
        keep = where(x, y, z)
        self.solid[z[keep], y[keep], x[keep] + LEFT] = False

    def render(self):
        """the picture, and the tile and the height of what each pixel shows; the picture's corner is (-LEFT - H, -H)"""
        wide, high = W + H, D + H
        picture, hit = np.zeros((high, wide, 4)), np.zeros((high, wide), bool)
        owner = np.full((high, wide, 3), -99)
        sy, sx = np.mgrid[0:high, 0:wide]
        for z in range(H - 1, -1, -1):
            x, y = sx - H + z, sy - H + z
            seen = (x >= 0) & (x < W) & (y >= 0) & (y < D) & ~hit
            seen[seen] = self.solid[z, y[seen], x[seen]]
            if not seen.any():
                continue
            px, py = x[seen], y[seen]
            top, south = ~self.solid[z + 1, py, px], ~self.solid[z, py + 1, px]
            light = np.where(top, 1.10, np.where(south, .95, .66))
            shade = np.zeros(len(px), bool)
            for k in range(1, 26):
                if z + k >= H:
                    break
                shade |= self.solid[z + k, np.clip(py + int(round(k * .55)), 0, D - 1), np.clip(px - int(round(k * .6)), 0, W - 1)]
            flat = self.flat[z, py, px]
            light = np.where(shade, light * .70, light)
            # a dark corner where something stands against it
            light = light * np.where(south & ~top & self.solid[max(z - 1, 0), np.minimum(py + 1, D), px], .84, 1)
            light = np.where(flat, np.where(shade, .80, 1), light)
            tone = self.color[z, py, px] * light[:, None]
            tone = np.where((light < .8)[:, None], tone * (.96, .98, 1.10), tone)   # a cool shade
            picture[seen] = np.concatenate([np.clip(tone, 0, 255), np.full((len(px), 1), 255.)], 1)
            owner[seen] = np.stack([(px - LEFT) // TILE, py // TILE, np.full(len(px), z)], 1)
            hit |= seen
        return picture, owner


def grain(x, y, amount):
    return 1 + amount * NOISE[np.asarray(y) % 512, np.asarray(x) % 512]


def lighten(color, factor):
    return np.asarray(color) * np.asarray(factor)[..., None]


def masonry(along, base=STONE, course=8, block=17):
    """blocks of stone in courses; `along`: 'x' (a wall to the south) or 'y' (one to the east)"""
    def paint(x, y, z):
        u = x if along == 'x' else y
        row = z // course
        shifted = u + (row % 2) * (block // 2)
        tone = .80 + .34 * ((np.abs(NOISE[(row * 37 + 5) % 512, (shifted // block * 19 + 3) % 512])))
        color = lighten(base, tone * grain(u + 7 * row, z, .05))
        joint = (z % course == 0) | (shifted % block == 0)
        edge = (z % course == course - 1) & ~joint
        color = np.where(joint[..., None], np.asarray(base) * .52, color)
        return np.where(edge[..., None], color * 1.26, color)
    return paint


def timber(along, base=WOOD, plank=6):
    def paint(x, y, z):
        u, v = {'x': (z, x), 'y': (y, x), 'z': (x, z)}[along]
        tone = .88 + .2 * np.abs(NOISE[(u // plank * 31) % 512, 9]) + .07 * NOISE[(u * 5) % 512, (v // 5) % 512]
        color = lighten(base, tone)
        return np.where((u % plank == 0)[..., None], np.asarray(base) * .55, color)
    return paint


def slates(u, v, light, base=SLATE):
    """a slope's slates: `u` along the ridge, `v` down the slope"""
    row = v // 6
    s = u + (row % 2) * 4
    tone = .88 + .20 * np.abs(NOISE[(row * 29 + 11) % 512, (s // 8 * 13 + 1) % 512])
    color = lighten(base, tone * light * grain(u, v, .05))
    lip, gap = v % 6 == 5, (v % 6 == 0) | (s % 8 == 0)
    color = np.where(lip[..., None], color * 1.28 + 5, color)
    return np.where(gap[..., None], color * .58, color)


def stripes(u, cloth, wide=7):
    return np.where(((u // wide) % 2 == 0)[..., None], cloth, CREAM)


def glow(x, z, cx, cz, reach):
    """a window lit from inside: gold in the middle, amber at the edges"""
    d = np.clip(np.hypot(x - cx, z - cz) / reach, 0, 1)[..., None]
    return np.array((255, 226, 138.)) * (1 - d) + np.array((206, 112, 40.)) * d


def window(s, cx, y, z0, wide, tall):
    """an arched window of two lights in the wall that ends at `y`"""
    half = wide // 2

    def arch(grow):
        def inside(x, _, z):
            r = half + grow
            spring = z0 + tall - half
            return (np.abs(x - cx) <= r) & ((z <= spring) | (np.hypot(x - cx, (z - spring) * .85) <= r + .3))
        return inside
    s.fill(cx - half - 3, cx + half + 4, y, y + 2, z0 - 3, z0 + tall + 6, STONE * 1.18, arch(2))
    s.fill(cx - half - 3, cx + half + 4, y - 1, y + 2, z0, z0 + tall + 4, lambda x, _, z: glow(x, z, cx, z0 + tall * .35, tall * .8), arch(0), flat=True)
    s.fill(cx - half, cx + half + 1, y + 1, y + 2, z0, z0 + tall + 3, DEEP * .8, lambda x, yy, z: arch(0)(x, yy, z) & ((x == cx) | ((z - z0) % 7 == 5)), flat=True)
    s.fill(cx - half - 4, cx + half + 5, y, y + 4, z0 - 4, z0 - 1, STONE * 1.25)


def awning(s, x0, x1, y0, y1, z0, z1, cloth):
    """a striped cloth from the wall (y0, z1) down to its bar (y1, z0), its edge in scallops"""
    slope = (z1 - z0) / (y1 - y0)

    def on(x, y, z):
        h = z1 - (y - y0) * slope
        return (z <= h) & (z > h - 2 - slope)
    s.fill(x0, x1, y0, y1, z0 - 2, z1 + 1, lambda x, y, z: stripes(x - x0, cloth) * (1.10 - .16 * (y - y0) / (y1 - y0))[..., None] * grain(x, y, .03)[..., None], on, flat=True)
    s.fill(x0, x1, y1, y1 + 1, z0 - 6, z0 + 1, lambda x, y, z: stripes(x - x0, cloth) * .84, lambda x, y, z: z0 - z <= 2 + 3.2 * np.sqrt(np.clip(1 - (((x - x0) % 7 - 3) / 3.6) ** 2, 0, 1)), flat=True)
    s.fill(x0, x1, y1, y1 + 1, z0, z0 + 1, GOLD * .95, flat=True)


def lantern(s, x, y, z):
    s.fill(x - 4, x + 5, y - 4, y + 5, z, z + 2, DARK * .5)
    s.fill(x - 3, x + 4, y - 3, y + 4, z + 2, z + 11, lambda a, b, c: np.array((255, 240, 170.)) * (1.04 - .035 * np.abs(c - z - 6))[..., None], flat=True)
    s.fill(x - 3, x + 4, y - 3, y + 4, z + 2, z + 11, DEEP * .8, lambda a, b, c: (np.abs(a - x) == 3) & (np.abs(b - y) == 3), flat=True)
    for step in range(3):
        s.fill(x - 3 + step, x + 4 - step, y - 3 + step, y + 4 - step, z + 11 + step, z + 12 + step, np.array((66, 62, 74.)) * (.8 + .35 * step))


def coin(s, cx, y, cz, r):
    def paint(x, _, z):
        d = np.hypot(x - cx, z - cz)
        up = (z - cz) - (x - cx)
        color = lighten(GOLD, 1 + .016 * up * 2)
        color = np.where((np.abs(d - r + 2.5) < .8)[..., None], GOLD * .62, color)
        letter = (d < r - 3) & (((np.abs(x - cx) <= 2.6) & ((z == cz + 3) | (z == cz - 3))) | ((x == cx - 3) & (np.abs(z - cz) <= 2)) | ((x >= cx + 1) & (x <= cx + 3) & (z == cz - 1)) | ((x == cx + 3) & (z <= cz - 1) & (z >= cz - 2)))
        return np.where(letter[..., None], GOLD * .45, color)
    s.fill(cx - r - 2, cx + r + 3, y, y + 1, cz - r - 2, cz + r + 3, DARK * .45, lambda x, _, z: np.hypot(x - cx, z - cz) <= r + 1.6, flat=True)
    s.fill(cx - r, cx + r + 1, y + 1, y + 2, cz - r, cz + r + 1, paint, lambda x, _, z: np.hypot(x - cx, z - cz) <= r + .3, flat=True)


def target(s, cx, y, cz, r):
    def paint(x, _, z):
        ring = np.clip((np.hypot(x - cx, z - cz) / r * 4).astype(int), 0, 3)
        return np.stack([np.choose(ring, c) for c in ((236, 186, 236, 176), (184, 44, 228, 40), (60, 36, 206, 34))], -1).astype(float) * (1 + .02 * ((z - cz) - (x - cx)))[..., None]
    s.fill(cx - r - 2, cx + r + 3, y, y + 1, cz - r - 2, cz + r + 3, DARK * .45, lambda x, _, z: np.hypot(x - cx, z - cz) <= r + 1.6, flat=True)
    s.fill(cx - r, cx + r + 1, y + 1, y + 2, cz - r, cz + r + 1, paint, lambda x, _, z: np.hypot(x - cx, z - cz) <= r + .3, flat=True)


def shop(cloth, emblem):
    s = Scene()
    west, east, north, south, wall = 3, 157, 4, 56, 41
    middle, ridge, crown = 80, 30, 66
    # the walls, their foot, their corners
    s.fill(west, east, north, south, 0, wall, lambda x, y, z: np.where((y >= south - 1)[..., None], masonry('x', STONE * 1.12)(x, y, z), masonry('y', STONE * 1.42)(x, y, z)))
    s.fill(west - 1, east + 1, north, south + 2, 0, 5, lambda x, y, z: masonry('x', DARK * 1.15, 5, 16)(x, y, z))
    for x in (west - 1, east - 7):
        s.fill(x, x + 8, south - 7, south + 2, 0, wall, lambda x, y, z: lighten(STONE * 1.16, np.where(z % 7 == 0, .6, 1.)))
    s.fill(east - 6, east + 1, north, north + 8, 0, wall, lambda x, y, z: lighten(STONE * 1.16, np.where(z % 7 == 0, .6, 1.)))
    s.fill(west - 1, east + 2, north, south + 3, wall - 3, wall, lambda x, y, z: lighten(STONE * 1.3, np.where(z == wall - 3, .5, 1.)))
    # the roof: two slopes with the ridge from west to east, their ends the walls' own stone
    pitch = (crown - wall) / (south + 5 - ridge)

    def height(y):
        return np.where(y >= ridge, crown - (y - ridge) * pitch, crown - (ridge - y) * (crown - wall) / (ridge - north + 2))

    def roof(x, y, z):
        return slates(x - west, ((y - ridge) * 1.9).astype(int) + 200, 1.12 - .010 * (y - ridge))
    s.fill(west + 1, east - 1, north, south, wall, crown, masonry('y', STONE * 1.42), lambda x, y, z: z < height(y) - 1)
    s.fill(west - 3, east + 3, north - 2, south + 5, wall - 2, crown + 1, roof, lambda x, y, z: (z <= height(y)) & (z > height(y) - 3.2), flat=True)
    s.fill(west - 3, east + 3, ridge - 1, ridge + 2, crown, crown + 2, lambda x, y, z: lighten(GOLD, np.where(x % 9 == 0, .7, 1.)))
    s.fill(east + 2, east + 4, north - 2, south + 5, wall - 3, crown + 1, GOLD * .9, lambda x, y, z: (z <= height(y) + 1) & (z > height(y) - 2.5))
    s.fill(west - 3, east + 3, south + 4, south + 6, wall - 3, wall - 1, GOLD * .86)
    # a little window in the east end
    s.fill(east, east + 1, 24, 35, 12, 28, lambda x, y, z: glow(y, z, 29, 18, 11), lambda x, y, z: (np.abs(y - 29) <= 5) & ((z < 22) | (np.hypot(y - 29, z - 22) <= 5.3)), flat=True)
    s.fill(east, east + 2, 23, 36, 10, 12, STONE * 1.2)
    s.fill(east, east + 2, 28, 30, 12, 27, DEEP)
    # the gable over the door, with the shop's sign on it
    half, peak, face = 30, 67, south + 7
    front = lambda x, y, z: z <= peak - np.abs(x - middle) * (peak - wall) / half
    s.fill(middle - half + 3, middle + half - 2, ridge + 2, face, wall - 4, peak, masonry('x'), lambda x, y, z: front(x, y, z + 3))
    s.fill(middle - half - 2, middle + half + 3, ridge, face + 2, wall - 3, peak + 3, lambda x, y, z: slates(y, (np.abs(x - middle) * 1.7).astype(int) + 60, np.where(x < middle, 1.24, 1.02)), lambda x, y, z: front(x, y, z - 2) & ~front(x, y, z + 1.5), flat=True)
    s.fill(middle - half - 2, middle + half + 3, face + 1, face + 4, wall - 3, peak + 4, lambda x, y, z: lighten(GOLD, np.where(x < middle, 1.12, .86)), lambda x, y, z: front(x, y, z - 3) & ~front(x, y, z + .8), flat=True)
    s.fill(middle - 1, middle + 2, face, face + 4, peak + 1, peak + 9, GOLD * 1.1, lambda x, y, z: (np.abs(x - middle) + np.abs(z - peak - 5) * .5 <= 2.2))
    emblem(s, middle, face, wall + 8, 9)
    for x in (middle - 21, middle + 18):   # what the gable stands on
        s.fill(x, x + 4, south, face, 0, wall - 3, lambda x, y, z: lighten(STONE, np.where(z % 8 == 0, .62, 1.)))
        s.fill(x - 1, x + 5, south, face + 1, wall - 7, wall - 3, STONE * 1.15)
        s.fill(x - 1, x + 5, south, face + 1, 0, 4, DARK * 1.2)
    # the door, open on a lit room with its shelves
    def room(x, y, z):
        jar = (((z > 11) & (z < 17)) | ((z > 20) & (z < 25))) & ((x + z // 10 * 2) % 5 < 3)
        tint = np.stack([np.choose((x // 5 + z // 10) % 4, c) for c in ((70, 170, 60, 150), (110, 52, 128, 120), (170, 48, 84, 60))], -1).astype(float)
        return np.where(jar[..., None], tint, glow(x, z, middle, 12, 24) * .86)
    door = lambda x, y, z: (np.abs(x - middle) <= 12) & ((z <= 18) | (np.hypot(x - middle, z - 18) <= 12.3))
    s.fill(middle - 15, middle + 16, south - 1, south + 2, 0, 35, lambda x, y, z: np.where((np.maximum(np.where(z <= 18, np.abs(x - middle), np.hypot(x - middle, z - 18)), 0) <= 13.3)[..., None], GOLD, STONE * 1.4), lambda x, y, z: (np.abs(x - middle) <= 15) & ((z <= 18) | (np.hypot(x - middle, z - 18) <= 15.5)))
    deep = 11
    s.carve(middle - 12, middle + 13, south - deep, south + 2, 1, 31, door)
    s.fill(middle - 12, middle + 13, south - deep - 1, south - deep, 0, 31, room, door, flat=True)
    s.fill(middle - 12, middle + 13, south - deep, south - deep + 2, 0, 31, WOOD * .7, lambda x, y, z: door(x, y, z) & ((z == 11) | (z == 20)), flat=True)
    s.fill(middle - 12, middle + 13, south - deep, south + 2, 0, 1, lambda x, y, z: timber('y', np.array((168, 112, 62.)), 5)(x, y, z), flat=True)
    # its two windows under their awnings
    for cx in (27, 133):
        window(s, cx, south, 9, 26, 19)
        awning(s, cx - 20, cx + 21, south + 1, south + 9, 35, 41, cloth)
    # Gersao's chimney, Archery's pennant: each shop its own outline from afar
    if emblem is coin:
        s.fill(134, 145, 12, 22, 44, 69, lambda x, y, z: masonry('x', STONE * 1.05, 6, 8)(x + y, y, z))
        s.fill(132, 147, 10, 24, 69, 72, STONE * 1.3)
        s.fill(136, 143, 14, 20, 72, 73, DARK * .3)
    else:
        s.fill(137, 139, ridge, ridge + 2, crown - 4, crown + 22, DEEP * 1.5)
        s.fill(139, 157, ridge, ridge + 1, crown + 8, crown + 21, lambda x, y, z: lighten(cloth * 1.25, 1 + .16 * np.sin((x - 139) * .9)), lambda x, y, z: (z - crown - 8 >= (x - 139) * .32) & (crown + 20 - z >= (x - 139) * .32), flat=True)
    # the counter: planks on top, the cloth of the house in front
    s.fill(2, 156, 97, 121, 0, 15, timber('z', WOOD * .85, 8))
    s.fill(0, 158, 95, 124, 15, 18, lambda x, y, z: np.where((z == 17)[..., None], timber('y', WOOD * 1.18, 9)(x, y, z), DEEP * 1.1))
    s.fill(5, 155, 121, 123, 4, 15, lambda x, y, z: stripes(x - 5, cloth, 10) * (1 + .10 * np.cos((x - 5) / 10 * np.pi * 2))[..., None], lambda x, y, z: z >= 6 - 2.4 * np.sin(((x - 5) % 10) / 10 * np.pi), flat=True)
    s.fill(5, 155, 122, 124, 13, 15, GOLD * .95)
    for x in (0, 152):
        s.fill(x, x + 6, 95, 101, 0, 26, timber('z', DEEP * 1.5, 6))
        lantern(s, x + 3, 98, 26)
    return s


def outline(picture, owner):
    """the dark line round the drawing that every sprite of the game has"""
    solid = picture[..., 3] > 0
    grown = np.zeros_like(solid)
    for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
        moved = np.roll(solid, (dy, dx), (0, 1)) & ~solid & ~grown
        picture[moved] = (22, 20, 30, 255)
        owner[moved] = np.roll(owner, (dy, dx), (0, 1))[moved]
        grown |= moved


def shadow(picture, owner):
    """the ground darkens a little to the south and to the east of what stands on it"""
    stands = (picture[..., 3] > 0) & (owner[..., 2] <= 2) & (owner[..., 2] >= 0)
    for reach, dark in ((1, 105), (2, 80), (3, 50)):
        for dy, dx in ((reach, reach), (reach, 0), (0, reach)):
            cast = np.roll(stands, (dy, dx), (0, 1)) & (picture[..., 3] == 0)
            picture[cast] = (10, 8, 14, dark)
            owner[cast] = np.roll(owner, (dy, dx), (0, 1))[cast]


def goods(picture, owner, sprites, wares):
    """official pictures laid on the counter: (item, x, y, z of the foot of its middle)"""
    for item, x, y, z in wares:
        sprite = sprites(item)
        alpha = np.asarray(sprite)[..., 3] > 0
        rows, columns = np.where(alpha)
        foot, centre = rows.max(), int(round((columns.min() + columns.max()) / 2))
        left, top = x - z - centre + LEFT + H, y - z - foot + H
        for r, c in zip(rows, columns):   # a small shadow first
            if r >= foot - 3 and picture[top + r + 1, left + c + 1, 3] and owner[top + r + 1, left + c + 1, 1] == y // TILE:
                picture[top + r + 1, left + c + 1, :3] *= .62
        for r, c in zip(rows, columns):
            if owner[top + r, left + c, 1] > y // TILE:   # the counter hides what stands behind it
                continue
            picture[top + r, left + c] = np.asarray(sprite)[r, c]
            owner[top + r, left + c] = (min(max(x // TILE, 0), 4), y // TILE, z)


def split(picture, owner, columns=5, rows=4):
    """two sheets of 64 x 64 a tile: what is under 32 high, and what is over it (drawn 32 up and left, `shift`). The merchant's own tile takes nothing low: it is not laid there"""
    sheets = [Image.new('RGBA', (columns * 64, rows * 64)) for _ in range(2)]
    data, lost = [np.zeros((rows * 64, columns * 64, 4), 'uint8') for _ in range(2)], 0
    for sy, sx in zip(*np.where(picture[..., 3] > 0)):
        x, y = sx - LEFT - H, sy - H
        column, row, z = owner[sy, sx]
        column, row = min(max(column, 0), columns - 1), min(max(row, 0), rows - 1)
        # (what its own tile does not reach goes to the one before it, drawn a little earlier: nobody walks between them)
        for c, r, high in ((c, r, high) for c, r in ((column, row), (column, row + 1), (column - 1, row), (column, row - 1), (column - 1, row - 1), (column + 1, row)) for high in (0, 1)):
            u, v = x - (c * 32 - 32) + 32 * high, y - (r * 32 - 32) + 32 * high
            if (c, r, high) != (2, 2, 0) and 0 <= c < columns and 0 <= r < rows and 0 <= u < 64 and 0 <= v < 64:
                data[high][r * 64 + v, c * 64 + u] = np.clip(picture[sy, sx], 0, 255)
                break
        else:
            lost += 1; where = (x, y, column, row, z)
    if lost:
        print('pixels out of their tiles:', lost, where)
    return [Image.fromarray(d) for d in data]


# what each one has for sale on the counter: official item, x and y of its foot, height of what it stands on
TOP = 18
WARES = {
    'gersao': [(2472, 30, 82, 0), (2523, 130, 82, 0), (3377, 22, 114, TOP), (268, 41, 106, TOP), (266, 50, 111, TOP), (268, 59, 106, TOP), (2853, 100, 109, TOP), (9058, 112, 115, TOP), (3041, 121, 110, TOP), (2869, 137, 115, TOP)],
    'archery': [(2472, 30, 82, 0), (11089, 118, 82, 0), (35562, 20, 115, TOP), (3447, 37, 114, TOP), (763, 45, 114, TOP), (774, 53, 114, TOP), (3350, 106, 116, TOP), (3349, 136, 115, TOP)],
}


def main():
    things, pb2, mapper, out = sys.argv[1:5]   # mapper: the server's tools/mapper, which reads the official sprites
    sys.path.insert(0, mapper)
    from things import Things
    official = Things(things, pb2)
    parapet(things, pb2, mapper, os.path.join(os.path.dirname(out), 'temple'))
    for name, cloth, emblem in (('gersao', (44, 78, 156.), coin), ('archery', (40, 104, 74.), target)):
        picture, owner = shop(np.array(cloth), emblem).render()
        goods(picture, owner, lambda item: official.sprite_by_id(official.info(item).sprites[0]), WARES[name])
        outline(picture, owner)
        shadow(picture, owner)
        for part, sheet in zip(('low', 'high'), split(picture, owner)):
            sheet.save(os.path.join(out, '%s-%s.png' % (name, part)))
        if len(sys.argv) > 5:
            Image.fromarray(np.clip(picture, 0, 255).astype('uint8')).save(os.path.join(sys.argv[5], name + '.png'))


def parapet(things, pb2, mapper, out):
    """the official parapet of light stone (17469-17478) in the grey of the temple, for its upper floor"""
    sys.path.insert(0, mapper)
    from things import Things
    official = Things(things, pb2)
    for item in range(17469, 17479):
        picture = np.asarray(official.sprite_by_id(official.info(item).sprites[0])).copy()
        light = picture[..., :3] @ np.array((.3, .55, .15))
        picture[..., :3] = np.clip(light[..., None] * np.array((.74, .76, .82)), 0, 255)
        Image.fromarray(picture).save(os.path.join(out, 'parapet-%d.png' % (item - 17468)))


if __name__ == '__main__':
    main()
