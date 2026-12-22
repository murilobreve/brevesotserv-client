"""Bows drawn by hand as one limb, laid out straight. A drawing (bow_art.py) has 17 columns, column 0 the grip and
16 the nock: a path (how far the limb stands off the string) and rows of colours along it, row 0 on the path, rows
below it toward the back. The other limb is its mirror. Laying a bow down only shifts whole columns (path and lean are
rounded together), so nothing is resampled and no limb can break. In all four ways the string's side lies up or left,
the light side, so one drawing serves them all. Going south and west the bow passes behind the body, as in CipSoft's
Armoured Archer (1618). Going south it leans to the upper left, beside the head: both limbs and the whole string are seen.
"""

import numpy as np
from scipy import ndimage

import paperdoll_wardrobe_kit as kit
from paperdoll_forge import hands

SIZE, MIDDLE = 80, 40  # the canvas of a picture; its middle is the middle of the fist
# (way, mounted): the grip off the hand (x, y), the longest upper and lower limb, pixels along the bow for one
# sideways
LAY = {
    (2, 0): ((0, 0), 20, 13, -1.7),
    (1, 0): ((0, -1), 15, 20, 2.5),
    (0, 0): ((-1, 0), 20, 15, 2.5),
    (3, 0): ((-16, -14), 18, 18, 2.4),
    (2, 1): ((0, 0), 20, 16, -1.7),
    (1, 1): ((0, -1), 17, 18, 2.5),
    (0, 1): ((7, 8), 18, 16, 2.5),
    (3, 1): ((-16, -14), 18, 18, 2.4),
}
FIST_BESIDE = (8, 8)  # riding north a bow is held beside the reins: there the fist is drawn, so far off the hand
# columns left out of a short limb, columns doubled in a long one, in this order
DROP, TWICE = (8, 4, 12, 6, 10, 2), (5, 10, 7, 12, 3)


class Bow:
    """path: 'column:depth ...', rounded off by `soft`; string: its colour or None; rows: the first is `top` off the
    path; stamps: (column, row off the path, picture, 'both' or 'gem': only on the limb that is best seen); bar:
    (colour, off the string, length) a rod beside the string; nock: the column where the string is tied; lean: pixels
    along the bow for one sideways going north and east: more than LAY's lays the bow flatter, so that both limbs are
    seen to bend"""

    def __init__(
        self,
        path,
        string,
        colours,
        rows,
        top=0,
        stamps=(),
        drop=DROP,
        twice=TWICE,
        soft=1.2,
        bar=None,
        nock=15,
        lean=None,
    ):
        points = np.array([[float(v) for v in q.split(":")] for q in path.split()])
        depth = np.interp(np.abs(np.arange(-160, 161) / 10), points[:, 0], points[:, 1])
        depth = ndimage.gaussian_filter1d(depth, soft * 10, mode="nearest") if soft else depth
        self.path = depth[160:]
        self.rows, self.top = [r.ljust(17, ".") for r in rows], top
        self.stamps, self.drop, self.twice, self.nock, self.lean = stamps, drop, twice, nock, lean
        self.bar = bar and (kit.rgb(bar[0]), bar[1], bar[2])
        self.colours = {p[0]: kit.rgb(p[2:]) for p in colours.split()}
        self.string = kit.rgb(string) if string else None

    def columns(self, n):
        """the columns of a limb of n pixels past the grip"""
        c = list(range(17))
        if n < 16:
            gone = set(self.drop[: 16 - n])
            c = [i for i in c if i not in gone][: n + 1]
        for t in self.twice[: max(0, n - 16)]:
            c.insert(c.index(t), t)
        return c

    def lay(self, key, upper, lower, back=0):
        """the bow in one way with limbs of so many pixels: a picture, its middle on the hand; back: moved so far
        off the frame's edge"""
        way = key[0]
        upright = way in (0, 2)  # or lying along x
        (ox, oy), _, _, run = LAY[key]
        if self.lean and way in (0, 1):
            run = self.lean
        ox, oy = (ox - back, oy) if upright else (ox, oy - back)
        best = -1 if way == 2 else 1
        limb, gems, tied = {}, {}, {}

        def put(where, along, off, colour):
            y, x = (oy - along, ox + off) if upright else (oy + off, ox + along)
            where[MIDDLE + y, MIDDLE + x] = colour

        def across(depth, along):
            lean = along / run if upright else -along / run
            return int(np.floor(depth - self.path[0] + lean + 0.5))

        for side, n in ((1, upper), (-1, lower)):
            cols = self.columns(n)
            tied[side] = max(i for i, c in enumerate(cols) if c <= self.nock)
            smooth = ndimage.gaussian_filter1d(np.array(cols, float), 0.8)
            smooth[0], smooth[-1] = 0, 16
            at = [across(self.path[int(round(c * 10))], side * i) for i, c in enumerate(smooth)]
            for i, c in enumerate(cols):
                for j, r in enumerate(self.rows):
                    if r[c] not in ". ":
                        put(limb, side * i, at[i] + self.top + j, self.colours[r[c]])
            for col, row, picture, where in self.stamps:
                if where == "gem" and side != best:
                    continue
                col += 3 * (where == "gem" and way == 2)
                i0 = next((i for i, c in enumerate(cols) if c >= col), len(cols) - 1)
                for j, r in enumerate(picture):
                    for i, ch in enumerate(r):
                        if ch not in ". ":
                            put(gems, side * (i0 + i - len(r) // 2), at[i0] + row + j, self.colours[ch])
        if self.bar:
            for s in range(-self.bar[2], self.bar[2] + 1):
                put(gems, s, across(self.bar[1], s), self.bar[0])
        out = np.zeros((SIZE, SIZE, 4), np.uint8)
        for at, colour in {**limb, **gems}.items():
            out[at] = (*colour, 255)
        out = kit.outlined(out)
        if self.string:
            line = {}
            for s in range(-tied[-1], tied[1] + 1):
                put(line, s, across(0, s), self.string)
            for at, colour in line.items():
                if not out[at][3]:
                    out[at] = (*colour, 255)
        return out

    def picture(self, way, mounted):
        """one of its eight pictures, as long as the frame lets it be in every step"""
        key = way, int(mounted)
        steps = [hands.right_hand((way, m, ph, mounted)) for m, ph in kit.STANDING + kit.WALKING]
        low, high = np.min(steps, 0) - MIDDLE, np.max(steps, 0) - MIDDLE

        def over(a):
            ys, xs = np.nonzero(a[..., 3])
            first, last = np.array([xs.min(), ys.min()]) + low, np.array([xs.max(), ys.max()]) + high
            return first.min() < 1 or last.max() > 62

        fits = []  # a broad back near the grip: the fist holds it nearer the string
        for back in range(4):
            _, upper, lower, _ = LAY[key]
            while upper > 8 and over(self.lay(key, upper, 8, back)):
                upper -= 1
            while lower > 8 and over(self.lay(key, 8, lower, back)):
                lower -= 1
            if not over(self.lay(key, upper, lower, back)):
                fits.append((upper + lower - 1.5 * back, upper, lower, back))
        return self.lay(key, *max(fits)[1:])


def frames(bow):
    """the bow in the fist; going south and west the body lies over it"""
    out, pictures = {}, {(w, m): bow.picture(w, m) for w in range(4) for m in (False, True)}
    for pose in kit.POSES:
        way, _, _, mounted = pose
        at = hands.right_hand(pose)
        out[pose] = hands.paste(pictures[way, mounted], at)
        if way in (0, 1):
            fist_at = at + (FIST_BESIDE if way == 0 and mounted else (0, 0))
            on = kit.body(pose)[..., 3] > 0
            out[pose] = hands.closed(hands.fist(out[pose], fist_at, pose, on))
    return out
