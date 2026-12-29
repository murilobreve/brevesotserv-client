"""Draws the two shops of Ventera's square (Gersao's and Archery's) in the game's projection, in the stone and slate of the temple.

Every pixel is a small block (x east, y south, z up) and the camera sees the top, the south and the east of it: what is z high shows
z to the left and z up. The shop faces south, the side the camera sees. Five tiles by five: the house (rows 0 to 2), the merchant's
row (3) and the counter (4). The house has its ground floor: from outside its walls and roof (a piece on the storey above, which the
client takes away over who walks in), inside its walls cut low, the furniture and the floor (the owner, 2026-12-29). Usage: draw_shops.py <official things> <pb2 dir> <props art dir>; build_props.py then packs the pictures"""
import os
import sys

import numpy as np
from PIL import Image

W, D, H, LEFT = 256, 192, 128, 32   # the space drawn, and where its first tile starts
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

    def render(self, cut=None):
        """the picture, and the tile and the height of what each pixel shows; the picture's corner is (-LEFT - H, -H)"""
        wide, high = W + H, D + H
        picture, hit = np.zeros((high, wide, 4)), np.zeros((high, wide), bool)
        if cut is not None:   # what is left standing with the roof off: a height for each spot of the ground
            whole = self.solid
            self.solid = whole & (np.arange(H + 2)[:, None, None] < np.pad(cut, ((0, 2), (LEFT, W + 2 - LEFT - cut.shape[1])), constant_values=H + 2)[None])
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
        if cut is not None:
            self.solid = whole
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
        letter = (np.abs(x - cx) <= 1) & (np.abs(z - cz) <= 3)
        return np.where(letter[..., None], GOLD * .45, color)
    s.fill(cx - r - 2, cx + r + 3, y, y + 1, cz - r - 2, cz + r + 3, DARK * .45, lambda x, _, z: np.hypot(x - cx, z - cz) <= r + 1.6, flat=True)
    s.fill(cx - r, cx + r + 1, y + 1, y + 2, cz - r, cz + r + 1, paint, lambda x, _, z: np.hypot(x - cx, z - cz) <= r + .3, flat=True)


def target(s, cx, y, cz, r):
    def paint(x, _, z):
        ring = np.clip((np.hypot(x - cx, z - cz) / r * 4).astype(int), 0, 3)
        return np.stack([np.choose(ring, c) for c in ((236, 186, 236, 176), (184, 44, 228, 40), (60, 36, 206, 34))], -1).astype(float) * (1 + .02 * ((z - cz) - (x - cx)))[..., None]
    s.fill(cx - r - 2, cx + r + 3, y, y + 1, cz - r - 2, cz + r + 3, DARK * .45, lambda x, _, z: np.hypot(x - cx, z - cz) <= r + 1.6, flat=True)
    s.fill(cx - r, cx + r + 1, y + 1, y + 2, cz - r, cz + r + 1, paint, lambda x, _, z: np.hypot(x - cx, z - cz) <= r + .3, flat=True)


# the house: its walls, and the middle of the way in at its east end
WEST, EAST, NORTH, SOUTH, WALL, ENTRY = 5, 157, 4, 88, 41, 48
LOW = 11   # how high the south and the east wall stay with the roof off
WALKED = {(1, 1), (2, 1), (3, 1), (4, 1), (1, 2), (2, 2), (3, 2)}   # the tiles of the floor (column, row) where one walks
MERCHANT = (2, 3)


def standing():
    """how high the house stands over each spot of the ground with its roof off: the walls the camera looks over stay low"""
    y, x = np.mgrid[0:D, 0:W - LEFT]
    cut = np.full(y.shape, H + 2)
    house = y < SOUTH + 12
    cut[house] = 32
    cut[house & ((x >= EAST - 6) | (y >= SOUTH - 6))] = LOW
    return cut


def inside(s, cloth, emblem):
    """the ground floor: planks, a carpet in the cloth of the house, and shelves along the north wall"""
    s.fill(WEST + 5, EAST + 2, NORTH + 5, SOUTH + 2, 0, 1, lambda x, y, z: timber('y', np.array((150, 100, 58.)), 8)(x, y, z), lambda x, y, z: (x < EAST - 5) & (y < SOUTH - 5) | (np.abs(y - ENTRY) <= 11) & (x >= EAST - 5) | (np.abs(x - 80) <= 12) & (y >= SOUTH - 5), flat=True)
    def carpet(x, y, z):
        edge = np.minimum(np.minimum(x - 42, 117 - x), np.minimum(y - 42, 77 - y))
        d = np.abs(x - 80) * .62 + np.abs(y - 59.5)
        color = np.where(((d > 8) & (d < 10) | (d < 3))[..., None], GOLD * .92, np.asarray(cloth) * 1.05)
        color = np.where(((edge == 2) | (edge == 3))[..., None], GOLD * .85, color)
        return color * grain(x, y, .05)[..., None] * np.where(edge == 0, .7, 1.)[..., None]
    s.fill(42, 118, 42, 78, 0, 1, carpet, flat=True)
    s.fill(WEST + 5, EAST - 5, NORTH + 15, NORTH + 20, 0, 1, DEEP * .9, flat=True)
    for x0, x1 in ((WEST + 8, 72), (88, EAST - 8)):
        s.fill(x0, x1, NORTH + 5, NORTH + 7, 1, 31, DEEP * 1.1)
        for x in (x0, x1 - 2):
            s.fill(x, x + 2, NORTH + 5, NORTH + 16, 1, 31, WOOD * .95)
        for z in (1, 11, 21, 30):
            s.fill(x0, x1, NORTH + 5, NORTH + 16, z, z + 2, timber('y', WOOD * 1.2, 5))
        for z in (3, 13, 23):
            x = x0 + 4
            k = z * 7 + x0
            while x < x1 - 7:
                kind, k = int(abs(NOISE[k % 512, 77]) * 97), k + 5
                if emblem is coin:   # flasks and jars
                    wide, tall = 4, 3 + kind % 3
                    hue = ((196, 52, 60), (62, 110, 214), (166, 74, 190), (72, 168, 92), (224, 178, 70))[kind % 5]
                    s.fill(x, x + wide, NORTH + 10, NORTH + 14, z, z + tall, lambda a, b, c, hue=hue, x=x: np.array(hue, float) * np.where(a == x, 1.35, np.where(a == x + 3, .7, 1.))[..., None], flat=True)
                    s.fill(x + 1, x + 3, NORTH + 11, NORTH + 13, z + tall, z + tall + 1, CREAM * .9, flat=True)
                    x += 8 + kind % 3
                else:   # bundles of arrows, their fletching to the front, and boxes
                    wide = 6 + kind % 3
                    hue = ((210, 206, 196), (196, 58, 50), (86, 160, 90), (226, 184, 84))[kind % 4]
                    s.fill(x, x + wide, NORTH + 9, NORTH + 14, z, z + 5, lambda a, b, c, hue=hue: np.where(((a + c) % 2 == 0)[..., None], np.array(hue, float), np.array(hue, float) * .55), flat=True)
                    s.fill(x, x + wide, NORTH + 13, NORTH + 15, z + 2, z + 3, DEEP * 1.6, flat=True)
                    x += wide + 2
    # between the shelves the sign of the house
    s.fill(72, 88, NORTH + 5, NORTH + 15, 1, 32, timber('z', WOOD * .9, 4))
    emblem(s, 80, NORTH + 15, 20, 7)
    # the top of the walls where the roof sat
    s.fill(WEST, EAST, NORTH, SOUTH, 31, 32, STONE * 1.02, lambda x, y, z: (x < WEST + 5) | (y < NORTH + 5) & (x < EAST - 5))


def shop(cloth, emblem):
    s = Scene()
    west, east, north, south, wall = WEST, EAST, NORTH, SOUTH, WALL
    middle, ridge, crown = 80, 46, 62
    # the walls, their foot, their corners
    s.fill(west, east, north, south, 0, wall, lambda x, y, z: np.where(((y >= south - 1) | (y < north + 5) & (x < east - 5))[..., None], masonry('x', STONE * 1.12)(x, y, z), masonry('y', STONE * 1.42)(x, y, z)))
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
    s.fill(east + 2, east + 4, north - 2, south + 5, wall - 3, crown + 1, GOLD * .86, lambda x, y, z: (z <= height(y) + 1) & (z > height(y) - 2.5), flat=True)
    s.fill(west - 3, east + 3, south + 4, south + 6, wall - 3, wall - 1, GOLD * .86)
    # the way in, at the east end: an arch with its step and its lamp
    entry = lambda x, y, z: (np.abs(y - ENTRY) <= 11) & ((z <= 17) | (np.hypot(y - ENTRY, z - 17) <= 11.3))
    s.fill(east - 1, east + 2, ENTRY - 14, ENTRY + 15, 0, 34, lambda x, y, z: np.where((np.where(z <= 17, np.abs(y - ENTRY), np.hypot(y - ENTRY, z - 17)) <= 12.3)[..., None], GOLD * 1.1, STONE * 1.7), lambda x, y, z: (np.abs(y - ENTRY) <= 14) & ((z <= 17) | (np.hypot(y - ENTRY, z - 17) <= 14.5)))
    s.fill(east, east + 2, 40, 53, 38, 51, lambda x, y, z: glow(y, z, ENTRY - 2, 44, 7), lambda x, y, z: np.hypot(y - ENTRY + 2, z - 44) <= 5.3, flat=True)
    s.fill(east, east + 3, 40, 53, 38, 51, lambda x, y, z: np.where((np.hypot(y - ENTRY + 2, z - 44) > 5.3)[..., None], STONE * 1.5, DEEP), lambda x, y, z: (np.hypot(y - ENTRY + 2, z - 44) <= 6.6) & ((np.hypot(y - ENTRY + 2, z - 44) > 5.3) | (y == ENTRY - 2) | (z == 44)))
    # the gable over the door, with the shop's sign on it
    half, peak, face = 30, 63, south + 7
    front = lambda x, y, z: z <= peak - np.abs(x - middle) * (peak - wall) / half
    s.fill(middle - half, middle + half - 2, ridge + 2, face, wall - 4, peak, masonry('x'), lambda x, y, z: front(x, y, z + 1))
    s.fill(middle - half - 2, middle + half + 3, ridge, face + 2, wall, peak + 3, lambda x, y, z: slates(y, (np.abs(x - middle) * 1.7).astype(int) + 60, np.where(x < middle, 1.24, 1.02)), lambda x, y, z: front(x, y, z - 2) & ~front(x, y, z + 1.5), flat=True)
    s.fill(middle - half - 2, middle + half + 3, face + 1, face + 3, wall - 3, peak + 4, lambda x, y, z: lighten(GOLD, np.where(x < middle, .98, .86)), lambda x, y, z: front(x, y, z - 3) & ~front(x, y, z - np.where(x < middle, 1, -.8)), flat=True)
    s.fill(middle - 1, middle + 2, face, face + 4, peak + 1, peak + 9, GOLD * 1.1, lambda x, y, z: (np.abs(x - middle) + np.abs(z - peak - 5) * .5 <= 2.2))
    emblem(s, middle, face, wall + 7, 7)
    for x in (middle - 26, middle + 22):   # what the gable stands on
        s.fill(x, x + 4, south, face, 0, wall - 3, lambda x, y, z: lighten(STONE, np.where(z % 8 == 0, .62, 1.)))
        s.fill(x - 1, x + 5, south, face + 1, wall - 7, wall - 3, STONE * 1.15)
        s.fill(x - 1, x + 5, south, face + 1, 0, 4, DARK * 1.2)
    # the door behind the merchant
    door = lambda x, y, z: (np.abs(x - middle) <= 12) & ((z <= 18) | (np.hypot(x - middle, z - 18) <= 12.3))
    s.fill(middle - 15, middle + 16, south - 1, south + 2, 0, 35, lambda x, y, z: np.where((np.maximum(np.where(z <= 18, np.abs(x - middle), np.hypot(x - middle, z - 18)), 0) <= 13.3)[..., None], GOLD, STONE * 1.4), lambda x, y, z: (np.abs(x - middle) <= 15) & ((z <= 18) | (np.hypot(x - middle, z - 18) <= 15.5)))
    # the ground floor
    s.carve(west + 5, east - 5, north + 5, south - 5, 1, wall, lambda x, y, z: z > 0)
    s.carve(middle - 12, middle + 13, south - 5, south + 2, 1, 31, door)
    s.carve(east - 5, east + 2, ENTRY - 11, ENTRY + 12, 1, 29, entry)
    inside(s, cloth, emblem)
    # its two windows under their awnings
    for cx in (27, 133):
        window(s, cx, south, 9, 26, 19)
        awning(s, cx - 20, cx + 21, south + 1, south + 9, 35, 41, cloth)
    # Gersao's chimney, Archery's pennant: each shop its own outline from afar
    if emblem is coin:
        s.fill(128, 139, 20, 30, 44, 66, lambda x, y, z: masonry('x', STONE * 1.05, 6, 8)(x + y, y, z))
        s.fill(126, 141, 18, 32, 66, 69, STONE * 1.3)
        s.fill(130, 137, 22, 28, 69, 70, DARK * .3)
    else:
        s.fill(137, 139, ridge, ridge + 2, crown - 4, crown + 22, DEEP * 1.5)
        s.fill(139, 157, ridge, ridge + 1, crown + 8, crown + 21, lambda x, y, z: lighten(cloth * 1.25, 1 + .16 * np.sin((x - 139) * .9)), lambda x, y, z: (z - crown - 8 >= (x - 139) * .32) & (crown + 20 - z >= (x - 139) * .32), flat=True)
    # the counter: planks on top, the cloth of the house in front
    s.fill(2, 156, 129, 153, 0, 15, timber('z', WOOD * .85, 8))
    s.fill(0, 158, 127, 156, 15, 18, lambda x, y, z: np.where((z == 17)[..., None], timber('y', WOOD * 1.18, 9)(x, y, z), DEEP * 1.1))
    s.fill(5, 155, 153, 155, 4, 15, lambda x, y, z: stripes(x - 5, cloth, 10) * (1 + .10 * np.cos((x - 5) / 10 * np.pi * 2))[..., None], lambda x, y, z: z >= 6 - 2.4 * np.sin(((x - 5) % 10) / 10 * np.pi), flat=True)
    s.fill(5, 155, 154, 156, 13, 15, GOLD * .95)
    for x in (0, 152):
        s.fill(x, x + 6, 127, 133, 0, 26, timber('z', DEEP * 1.5, 6))
        lantern(s, x + 3, 130, 26)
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
            high = owner[top + r, left + c, 2]   # and the low walls what stands on the floor behind them
            if z == 1 and high > 2 and (top + r - H + high > y + 2 or left + c - LEFT - H + high > x + 14):
                continue
            picture[top + r, left + c] = np.asarray(sprite)[r, c]
            owner[top + r, left + c] = (min(max(x // TILE, 0), 4), y // TILE, z)


def split(ground, owner, picture, above):
    """the sheets of 64 x 64 a tile. On the ground: `floor` under who walks in, `low` what is up to 32 high, `high` what is over it (drawn 32
    up and left, `shift`). `roof`: what `above` marks, on the storey above, whose tile (c, r) is drawn over the ground's (c - 1, r - 1)"""
    sheets = {name: np.zeros((rows * 64, columns * 64, 4), 'uint8') for name, columns, rows in (('floor', 5, 5), ('low', 5, 5), ('high', 5, 5), ('roof', 6, 4))}

    def put(name, c, r, x, y, color):
        lift = {'high': 64, 'roof': 64}.get(name, 32)
        rows, columns = sheets[name].shape[0] // 64, sheets[name].shape[1] // 64
        u, v = x - (c * 32 - lift), y - (r * 32 - lift)
        if not (0 <= c < columns and 0 <= r < rows and 0 <= u < 64 and 0 <= v < 64):
            return False
        sheets[name][r * 64 + v, c * 64 + u] = np.clip(color, 0, 255)
        return True
    lost = []
    for sy, sx in zip(*np.where((ground[..., 3] > 0) | above)):
        x, y = sx - LEFT - H, sy - H
        if above[sy, sx]:
            c, r = x // 32 + 1, y // 32 + 1
            # (over the house itself if it reaches: only there it is a roof)
            tries = sorted(((c + i, r + j) for i in (0, 1) for j in (0, 1)), key=lambda t: not (0 <= t[0] < 5 and 0 <= t[1] < 3))
            if not any(put('roof', *t, x, y, picture[sy, sx]) for t in tries):
                lost.append(('roof', x, y))
        if ground[sy, sx, 3] == 0:
            continue
        column, row, z = owner[sy, sx]
        column, row = min(max(column, 0), 4), min(max(row, 0), 4)
        tries = [(column, row), (column, row + 1), (column + 1, row + 1), (column - 1, row), (column, row - 1), (column - 1, row - 1), (column + 1, row)]
        if (column, row) in WALKED:   # the low wall in front of who walks there goes to the row before it
            tries = [t for t in tries[1:3] if t != MERCHANT and row == 2 and column != 2 and z > 0] + [(column, row)] + tries[1:]
        for c, r in tries:
            if (c, r) in WALKED or (c, r) == (2, 2):
                done = put('floor', c, r, x, y, ground[sy, sx])
            else:
                done = (c, r) != MERCHANT and put('low', c, r, x, y, ground[sy, sx]) or put('high', c, r, x, y, ground[sy, sx])
            if done:
                break
        else:
            lost.append((x, y, column, row, z))
    if lost:
        print('pixels out of their tiles:', len(lost), lost[-1])
    return {name: Image.fromarray(d) for name, d in sheets.items()}


# what each one has for sale on the counter: official item, x and y of its foot, height of what it stands on
TOP = 18
WARES = {
    'gersao': [(3377, 22, 146, TOP), (268, 45, 138, TOP), (266, 54, 143, TOP), (268, 63, 138, TOP), (2853, 92, 141, TOP), (9058, 110, 147, TOP), (2869, 130, 147, TOP)],
    'archery': [(35562, 20, 147, TOP), (3447, 37, 146, TOP), (763, 45, 146, TOP), (774, 53, 146, TOP), (3350, 98, 148, TOP), (3349, 128, 147, TOP)],
}
# and what stands on the floor inside: its foot is on z 1
STOCK = {
    'gersao': [(2472, 25, 54, 1), (2523, 25, 77, 1), (2471, 137, 78, 1)],
    'archery': [(5777, 25, 53, 1), (2523, 25, 77, 1), (405, 137, 78, 1)],
}


def main():
    things, pb2, mapper, out = sys.argv[1:5]   # mapper: the server's tools/mapper, which reads the official sprites
    sys.path.insert(0, mapper)
    from things import Things
    official = Things(things, pb2)
    parapet(things, pb2, mapper, os.path.join(os.path.dirname(out), 'temple'))
    for name, cloth, emblem in (('gersao', (44, 78, 156.), coin), ('archery', (40, 104, 74.), target)):
        house = shop(np.array(cloth), emblem)
        picture, owner = house.render()
        ground, below = house.render(standing())
        sprites = lambda item: official.sprite_by_id(official.info(item).sprites[0])
        # what the roof and the upper half of the walls show: every spot where the whole house shows something else
        same = (owner == below).all(-1) & (ground[..., 3] > 0)
        outdoors = same & ((owner[..., 1] >= 3) | (owner[..., 2] >= 0) & (picture[..., 3] > 0) & (np.abs(picture - ground).sum(-1) > 0))
        ground[outdoors] = picture[outdoors]
        # with the roof on the rooms are dark behind their doors: lit they looked like a blue door and a plank
        sy, sx = np.mgrid[0:picture.shape[0], 0:picture.shape[1]]
        x, y = sx - LEFT - H, sy - H
        indoors = (owner[..., 2] == 0) & (owner[..., 1] <= 2) & (y >= NORTH + 5) & (y < SOUTH - 2) & (x < EAST - 2) & (picture[..., 3] > 0)
        picture[indoors, :3] *= (.50, .46, .50)
        goods(ground, below, sprites, STOCK[name])
        goods(picture, owner, sprites, WARES[name])
        goods(ground, below, sprites, WARES[name])
        for drawn, tiles in ((picture, owner), (ground, below)):
            outline(drawn, tiles)
        shadow(ground, below)
        above = (picture[..., 3] == 255) & (owner[..., 1] < 4) & ~((ground == picture).all(-1))
        for part, sheet in split(ground, below, picture, above).items():
            sheet.save(os.path.join(out, '%s-%s.png' % (name, part)))
        if len(sys.argv) > 5:
            Image.fromarray(np.clip(picture, 0, 255).astype('uint8')).save(os.path.join(sys.argv[5], name + '.png'))
            Image.fromarray(np.clip(ground, 0, 255).astype('uint8')).save(os.path.join(sys.argv[5], name + '-dentro.png'))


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
