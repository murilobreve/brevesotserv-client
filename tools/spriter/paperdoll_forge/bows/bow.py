"""Bows drawn by hand as one limb, laid out straight. A drawing (bow_art.py) has 17 columns, column 0 the grip and
16 the nock: a path (how far the limb stands off the string) and rows of colours along it, row 0 on the path, rows
below it toward the back. The other limb is its mirror. Every pixel of a picture is looked up in the drawing, so no limb
can break. In all four ways the string's side lies up or left, the light side, so one drawing serves them all. A bow is
held as CipSoft's Elf Scout (64) holds his: in the stretched out hand, before the man going south and north, behind him
going east and west.
"""

import numpy as np
from scipy import ndimage

import paperdoll_wardrobe_kit as kit
from paperdoll_forge import hands

SIZE, MIDDLE = 80, 40  # the canvas of a picture; its middle is the middle of the fist
# (way, mounted): the grip off the hand (x, y), the upper and lower half of the string in pixels, its slant in degrees (the
# upper end points right and up), how deep the bow bends. On foot after CipSoft's Elf Scout (64): short, well bent, the grip
# in the fist; on a mount after the Armoured Archer (1618), as large as his
LAY = {
    (2, 0): ((0, 1), 11, 15, 48, 6.0),
    (1, 0): ((2, 0), 15, 11, 42, 5.5),
    (0, 0): ((0, 1), 13, 14, 68, 5.0),
    (3, 0): ((-2, -9), 11, 15, 22, 5.5),
    (2, 1): ((2, -8), 20, 20, 61, 6.0),
    (1, 1): ((0, 2), 18, 20, 28, 6.0),
    (0, 1): ((10, 10), 20, 19, 62, 6.0),
    (3, 1): ((-9, -5), 20, 20, 26, 6.0),
}
FRONT = {(2, 0), (0, 0), (1, 1), (0, 1)}  # here the bow lies over the man and the fist over the bow; else he hides it


def hand(pose):
    """the middle of the fist that holds the bow: on foot the left one going south and east, where it is
    stretched out"""
    way, moving, phase, mounted = pose
    if mounted or way in (0, 3):
        return hands.right_hand(pose)
    at = np.array(hands.LEFT[way])
    return at + (hands.LEFT_STEPS[way][phase] if moving else (0, 0))


class Bow:
    """path: 'column:depth ...', rounded off by `soft`; string: its colour or None; rows: the first is `top` off the
    path; stamps: (column, row off the path, picture, 'both' or 'gem': only on the limb that is best seen); bar:
    (colour, off the string, length) a rod beside the string; nock: the column where the string is tied"""

    def __init__(
        self,
        path,
        string,
        colours,
        rows,
        top=0,
        stamps=(),
        soft=1.2,
        bar=None,
        nock=15,
    ):
        points = np.array([[float(v) for v in q.split(":")] for q in path.split()])
        depth = np.interp(np.abs(np.arange(-160, 161) / 10), points[:, 0], points[:, 1])
        depth = ndimage.gaussian_filter1d(depth, soft * 10, mode="nearest") if soft else depth
        self.path = depth[160:]
        self.rows, self.top = [r.ljust(17, ".") for r in rows], top
        self.stamps, self.nock = stamps, nock
        self.bar = bar and (kit.rgb(bar[0]), bar[1], bar[2])
        self.colours = {p[0]: kit.rgb(p[2:]) for p in colours.split()}
        self.string = kit.rgb(string) if string else None

    def lay(self, key, short=0):
        """the bow in one way: a picture, its middle on the hand; short: so many pixels are left out at the upper end"""
        (ox, oy), upper, lower, slant, bend = LAY[key]
        upper -= short
        turn = np.radians(slant)
        y, x = np.mgrid[:SIZE, :SIZE]
        x, y = x - MIDDLE - ox, y - MIDDLE - oy
        along, off = x * np.cos(turn) - y * np.sin(turn), x * np.sin(turn) + y * np.cos(turn)
        half = np.where(along >= 0, upper, lower)
        column = np.abs(along) * 16 / half
        path = np.interp(column, np.arange(len(self.path)) / 10, self.path)
        deep = bend / max(self.path[0] - self.path[160], 1)
        row = np.floor(off - (path - self.path[0]) * deep - self.top + 0.5).astype(int)
        at = np.round(column).astype(int)
        out = np.zeros((SIZE, SIZE, 4), np.uint8)
        on = (at <= 16) & (row >= 0) & (row < len(self.rows))
        for q in np.argwhere(on):
            letter = self.rows[row[tuple(q)]][at[tuple(q)]]
            if letter not in ". ":
                out[tuple(q)] = (*self.colours[letter], 255)
        for col, first, picture, where in self.stamps:
            wide = max(len(r) for r in picture)
            i = np.round((column - col) * half / 16).astype(int) + wide // 2
            j = row + self.top - first
            on = (i >= 0) & (i < wide) & (j >= 0) & (j < len(picture))
            if where == "gem":
                on &= along >= 0
            for q in np.argwhere(on):
                letter = picture[j[tuple(q)]].ljust(wide, ".")[i[tuple(q)]]
                if letter not in ". ":
                    out[tuple(q)] = (*self.colours[letter], 255)
        if self.bar:
            rod = (np.abs(off + bend * (1 - self.bar[1] / max(self.path[0], 1))) < 0.6) & (np.abs(along) <= self.bar[2])
            out[rod] = (*self.bar[0], 255)
        out = kit.outlined(out)
        if self.string:
            tied = self.nock / 16
            depth = (self.path[int(self.nock * 10)] - self.path[0]) * deep
            ends = [
                np.array((u * np.cos(turn) + depth * np.sin(turn), -u * np.sin(turn) + depth * np.cos(turn)))
                for u in (upper * tied, -lower * tied)
            ]
            steps = int(np.abs(ends[0] - ends[1]).max()) + 1
            for t in np.linspace(0, 1, steps + 1):
                px, py = np.round(ends[0] * (1 - t) + ends[1] * t).astype(int)
                q = MIDDLE + oy + py, MIDDLE + ox + px
                if not out[q][3]:
                    out[q] = (*self.string, 255)
        return out

    def picture(self, way, mounted):
        """one of its eight pictures; the upper limb is as long as the frame lets it be in every step"""
        key = way, int(mounted)
        steps = [hand((way, m, ph, mounted)) for m, ph in kit.STANDING + kit.WALKING]
        high = np.max(steps, 0) - MIDDLE
        for short in range(7):
            out = self.lay(key, short)
            ys, xs = np.nonzero(out[..., 3])
            if (np.array([xs.max(), ys.max()]) + high).max() <= 63:
                break
        return out


def frames(bow):
    """the bow in the fist; going east and west the body lies over it"""
    out, pictures = {}, {(w, m): bow.picture(w, m) for w in range(4) for m in (False, True)}
    for pose in kit.POSES:
        way, _, _, mounted = pose
        at = hand(pose)
        out[pose] = hands.paste(pictures[way, mounted], at)
        on = kit.body(pose)[..., 3] > 0
        if (way, int(mounted)) in FRONT:
            fist = at + LAY[way, 1][0] if mounted else at
            out[pose] = hands.closed(hands.fist(out[pose], fist, pose, on))
    return out
