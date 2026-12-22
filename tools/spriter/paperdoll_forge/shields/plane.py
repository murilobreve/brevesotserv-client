"""The plane a shield lies on. Height goes to the upper left, as everywhere in this projection; the plate hangs on the left
arm and is turned 26.6 degrees from "facing outwards" towards the front, so its width rises to the right by the clean stair
of 1 to 2. In numbers, for one pixel of a flat face:
    to the right (0.5, -1) * 0.96      down (1, 1) * 0.72
Going south one sees the outside of that plate, going north its inside on the same plane; west and east are these two
transposed.
"""

import numpy as np
from scipy import ndimage

from paperdoll_wardrobe_kit import lab

RIGHT = np.array([0.48, -0.95])
DOWN = np.array([0.718, 0.718])
INVERSE = np.linalg.inv(np.array([RIGHT, DOWN]).T)


def flat(x, y):
    """the place on the flat face (to the right, down) of a point of the screen, from the middle"""
    return np.tensordot(INVERSE, np.stack([x, y]), 1)


def silhouette(mask, size=48, fine=6):
    """the outline of a flat plate on the plane, smooth: a pixel belongs to it when at least half of it is
    covered; lone teeth go"""
    H, W = mask.shape
    c = size // 2
    s = (np.arange(size * fine) + 0.5) / fine - c - 0.5
    u, q = flat(*np.meshgrid(s, s))
    i, j = np.floor(q + H / 2).astype(int), np.floor(u + W / 2).astype(int)
    ok = (i >= 0) & (i < H) & (j >= 0) & (j < W)
    full = np.zeros(ok.shape)
    full[ok] = mask[i[ok], j[ok]]
    m = full.reshape(size, fine, size, fine).mean((1, 3)) >= 0.5
    cross = np.array([[0, 1, 0], [1, 0, 1], [0, 1, 0]])
    return m & (ndimage.convolve(m.astype(int), cross) > 1) if H * W > 120 else m


def rim(mask):
    """its outermost pixels"""
    return mask & ~ndimage.binary_erosion(mask)


def light(mask):
    """for every pixel how much its edge looks to the light: 1 upper left, -1 lower right"""
    g = np.stack([ndimage.gaussian_filter(np.pad(mask, 4).astype(float), 1.6, order=o) for o in ((0, 1), (1, 0))])[
        :, 4:-4, 4:-4
    ]
    return g.sum(0) / (np.hypot(*g) + 1e-9) / 2**0.5


def tones(letters, palette):
    """the letters of one material from light to dark, or nothing if they are of several colours"""
    ls = [l for l in letters if l in palette]
    q = {l: lab(palette[l]) for l in ls}
    if len(ls) < 2:
        return None
    hue = [np.degrees(np.arctan2(q[l][2], q[l][1])) for l in ls if np.hypot(q[l][1], q[l][2]) > 9]
    if hue and max(abs((h - hue[0] + 180) % 360 - 180) for h in hue) > 40:
        return None
    return sorted(ls, key=lambda l: -q[l][0])


def doubled(a):
    """the drawing twice as large, slanted lines kept smooth (Scale2x)"""
    p = np.pad(a, 1, mode="edge")
    n, e, w, s = p[:-2, 1:-1], p[1:-1, 2:], p[1:-1, :-2], p[2:, 1:-1]
    o = np.repeat(np.repeat(a, 2, 0), 2, 1)
    o[::2, ::2] = np.where((w == n) & (w != s) & (n != e), n, a)
    o[::2, 1::2] = np.where((n == e) & (n != w) & (e != s), e, a)
    o[1::2, ::2] = np.where((s == w) & (s != e) & (w != n), w, a)
    o[1::2, 1::2] = np.where((e == s) & (e != n) & (s != w), s, a)
    return o


def lay(rows, palette):
    """a flat grid of letters laid on the plane, as a grid of final pixels: the inside enlarged eight times with smooth
    slants and then sampled (RotSprite's way; lone pixels such as eyes and gems are put back), the outline smooth, the rim
    one pixel all round with its tones set by the light, the field 'a b c' banded from the upper left to the lower right
    """
    width, height = max(map(len, rows)), len(rows)
    face = np.array([list(row.ljust(width, ".")) for row in rows])
    drawn = face != "."
    out = np.full((48, 48), ".")
    plate = silhouette(drawn)
    edge = rim(plate)
    flat_rim = rim(np.pad(drawn, 1))[1:-1, 1:-1]
    outer = np.argwhere(drawn & flat_rim)
    inner = np.argwhere(drawn & ~flat_rim)
    inner = inner if len(inner) else outer
    nearest = lambda pool, here: face[tuple(pool[((pool - here) ** 2).sum(1).argmin()])]
    big = face.copy()
    for y, x in np.argwhere(~drawn | flat_rim):
        big[y, x] = nearest(inner, (y, x))
    big = doubled(doubled(doubled(np.pad(big, 2, mode="edge"))))
    spots = (np.arange(5) + 0.5) / 5 - 0.5
    dx, dy = np.meshgrid(spots, spots)
    for y, x in np.argwhere(plate):
        if edge[y, x]:
            u, q = flat(np.float64(x - 24), np.float64(y - 24))
            out[y, x] = nearest(outer, np.array([q + height / 2 - 0.5, u + width / 2 - 0.5]))
            continue
        u, q = flat(x - 24 + dx, y - 24 + dy)
        i = np.clip(((q + height / 2 + 2) * 8).astype(int), 0, big.shape[0] - 1)
        j = np.clip(((u + width / 2 + 2) * 8).astype(int), 0, big.shape[1] - 1)
        signs, votes = np.unique(big[i, j], return_counts=True)
        out[y, x] = signs[votes.argmax()]
    for i, j in inner:  # what stands alone or in pairs and is rare: an eye, a gem, a rivet
        near = face[max(i - 1, 0) : i + 2, max(j - 1, 0) : j + 2] == face[i, j]
        if (face == face[i, j]).sum() < 7 and near.sum() < 3:
            x, y = np.array([RIGHT, DOWN]).T @ (j + 0.5 - width / 2, i + 0.5 - height / 2) + 24
            y, x = int(round(y)), int(round(x))
            if plate[y, x] and not edge[y, x] and not (out[y - 1 : y + 2, x - 1 : x + 2] == face[i, j]).any():
                out[y, x] = face[i, j]
    light_rim(out, edge, light(plate), face[flat_rim], palette)
    band_field(out, plate & ~edge, plate.sum(), palette)
    ys, xs = np.nonzero(plate)
    return ["".join(row) for row in out[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]]


def light_rim(out, edge, lit, signs, palette):
    """the tones of the rim's own material, light at the upper left and dark at the lower right"""
    common = [sign for sign in dict.fromkeys(signs) if (signs == sign).sum() > 2]
    ramp = tones(common, palette)
    if not ramp:
        return
    ramp = [ramp[0], ramp[len(ramp) // 2], ramp[-1]] if len(ramp) > 2 else [ramp[0], ramp[0], ramp[1]]
    for y, x in np.argwhere(edge):
        if out[y, x] in common:
            out[y, x] = ramp[0 if lit[y, x] > 0.4 else 1 if lit[y, x] > -0.4 else 2]


def band_field(out, inside, area, palette):
    """the field's tones a, b and c in bands across the plate, light at the upper left"""
    field = [sign for sign in "abc" if sign in palette]
    if "a" not in field or "b" not in field or tones(field, palette) != field:
        return
    if np.isin(out, field).sum() <= 0.25 * area:
        return
    ys, xs = np.nonzero(inside)
    first, last = (ys + xs).min(), (ys + xs).max()
    for y, x in zip(ys, xs):
        if out[y, x] in field:
            place = (y + x - first) / (last - first)
            out[y, x] = field[min(len(field) - 1, 0 if place < 0.42 else 1 if place < 0.8 else 2)]
