"""Turning a weapon drawn upright on squares into the few ways a hand holds it, without blurring a line.

The trick: no free angle. In every hold the two axes of the drawing fall on whole pixel steps (one across for two
along, one for four, one for one), so a stripe that runs along the blade keeps the same width in every row of the
screen and a guard the same thickness in every column. Only slanting contours need judgement: the drawing is
smoothed (Scale2x three times) and each screen pixel takes the colour that fills most of it, thin things counting
more.
"""

import functools

import numpy as np

FINE, SAMPLES = 8, 6  # how many times larger the smoothed drawing is; points looked at along each side of a pixel
CANVAS = 96
MIDDLE = CANVAS // 2  # the fist's pixel is (MIDDLE, MIDDLE)
# hold -> (along, across) as rows (x, y): how far one pixel to the right / down moves through the drawing, in
# squares. along grows toward the tip, across toward the side that leads. A square is .89 px in 'lean', .97 in
# 'north', .94 on a pole
HOLDS = {
    # going east: one across, two up. South is the same picture with x and y swapped
    "lean": ((0.5, -1), (1, 0.5)),
    # going north: four up, one to the left, beside the shoulder; then the same for a head too broad for the frame
    "north": ((-0.25, -1), (1, -0.25)),
    "north3": ((-1 / 3, -1), (1, -1 / 3)),
    "north2": ((-0.5, -1), (1, -0.5)),
    # a two-handed axe or club going east: four up, one across, clear of the thighs; south with x and y swapped
    "steep": ((0.25, -1), (1, 0.25)),
    # riding north: the raised hand, the weapon leaning away from the head
    "saddle": ((0.25, -1), (1, 0.25)),
    # along the body: a pole going east and north, then south and west, where the other side leads
    "pole": ((-0.75, -0.75), (0.75, -0.75)),
    "pole_s": ((-0.75, -0.75), (-0.75, 0.75)),
}


def scale2x(ids):
    """a picture of numbers twice as large, its slanted edges kept smooth"""
    p = np.pad(ids, 1, mode="edge")
    up, left, right, down = p[:-2, 1:-1], p[1:-1, :-2], p[1:-1, 2:], p[2:, 1:-1]
    edge = (up != down) & (left != right)
    out = np.repeat(np.repeat(ids, 2, 0), 2, 1)
    out[::2, ::2] = np.where(edge & (left == up), left, ids)
    out[::2, 1::2] = np.where(edge & (up == right), right, ids)
    out[1::2, ::2] = np.where(edge & (left == down), left, ids)
    out[1::2, 1::2] = np.where(edge & (down == right), right, ids)
    return out


def thin(squares):
    """squares of lines and dots: no 2 x 2 block of their own colour holds them"""
    p = np.pad(squares, 1, constant_values=-9)
    corner = p[:-1, :-1]
    block = (corner == p[1:, :-1]) & (corner == p[:-1, 1:]) & (corner == p[1:, 1:]) & (corner >= 0)
    thick = block[:-1, :-1] | block[1:, :-1] | block[:-1, 1:] | block[1:, 1:]
    return (squares >= 0) & ~thick


def raggedness(ids):
    """how uneven a picture's outline and tones are: its corners plus its lone pixels"""
    s = np.pad(ids >= 0, 1).astype(int)
    corners = (s[:-1, :-1] ^ s[1:, :-1] ^ s[:-1, 1:] ^ s[1:, 1:]).sum()
    p = np.pad(ids, 1, constant_values=-9)
    same = sum((p[1:-1, 1:-1] == q).astype(int) for q in (p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]))
    return corners + 1.5 * ((same == 0) & (ids >= 0)).sum()


@functools.lru_cache(None)
def screen():
    """the points that are looked at: x, y from the fist's middle, and the number of the pixel each one lies in"""
    v = np.arange(CANVAS * SAMPLES) / SAMPLES + 0.5 / SAMPLES - MIDDLE - 0.5
    row, column = np.mgrid[0 : CANVAS * SAMPLES, 0 : CANVAS * SAMPLES] // SAMPLES
    return *np.meshgrid(v, v), (row * CANVAS + column).ravel()


def turn(squares, fist, axis, hold, heavy=()):
    """squares: rows (tip first) x columns (back to edge) of colour numbers, -1 where empty; fist: the row in the
    middle of the hand; axis: the middle of the haft as a column (half numbers allowed); heavy: colours that never
    lose a pixel. -> the screen's colour numbers, CANVAS x CANVAS"""
    big = np.pad(squares, 2, constant_values=-1)
    weight = np.where(np.isin(big, list(heavy)), 2.5, np.where(thin(big), 1.5, 1.0))
    for _ in range(3):
        big = scale2x(big)
    weight = np.kron(weight, np.ones((FINE, FINE)))
    count = int(squares.max()) + 2
    (ax, ay), (cx, cy) = HOLDS[hold]
    X, Y, pixel = screen()
    # moved by parts of a square: the evenest picture is taken
    if hold.startswith("pole"):
        moves = [(p, q) for p in (0, 0.25, -0.25) for q in (0, 0.19, -0.19, 0.38, -0.38)]
    else:
        moves = [(p, q) for p in (0.25, -0.25) for q in (0.25, -0.25)]
    best = None
    for da, dc in moves:
        along, across = X * ax + Y * ay + da, X * cx + Y * cy + dc
        r = np.floor((fist + 0.5 - along + 2) * FINE).astype(int)
        k = np.floor((axis + 0.5 + across + 2) * FINE).astype(int)
        ok = (r >= 0) & (r < big.shape[0]) & (k >= 0) & (k < big.shape[1])
        seen, w = np.full(X.shape, -1), np.ones(X.shape)
        seen[ok], w[ok] = big[r[ok], k[ok]], weight[r[ok], k[ok]]
        votes = np.bincount(pixel * count + seen.ravel() + 1, w.ravel(), CANVAS * CANVAS * count)
        votes = votes.reshape(CANVAS, CANVAS, count)
        full = votes[..., 1:].sum(-1)
        ids = np.where(full >= 0.5 * (full + votes[..., 0]), votes[..., 1:].argmax(-1), -1)
        score = raggedness(ids) + 0.1 * (abs(da) + abs(dc))
        if best is None or score < best[0]:
            best = (score, ids)
    return best[1]
