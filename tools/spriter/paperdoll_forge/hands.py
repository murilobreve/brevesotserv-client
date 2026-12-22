"""Where the body's hands are in every pose, and how a picture gets into one: what every held thing shares.

A held thing is one picture for each way, made once on a square canvas whose middle is the middle of the fist.
The steps only paste it somewhere else, by whole pixels, so nothing is resampled and nothing flickers.
"""

import numpy as np

from paperdoll_wardrobe_kit import spread

# the middle of the right and of the left fist by way (0 N, 1 E, 2 S, 3 W), read off the bare body pixel by
# pixel: on foot, and in the saddle
RIGHT = {0: (57, 46), 1: (47, 57), 2: (37, 47), 3: (55, 49)}
LEFT = {2: (57, 47), 3: (47, 57), 1: (47, 37)}
RIGHT_RIDING = {0: (36, 26), 1: (35, 41), 2: (34, 36), 3: (47, 38)}
LEFT_RIDING = {2: (41, 35), 3: (26, 36), 1: (36, 34)}

# how far they are moved in each of the eight steps
RIGHT_STEPS = {
    1: [(0, 0), (-2, -1), (-2, 0), (0, 1), (-2, 1), (-1, 0), (0, 0), (1, 0)],
    2: [(0, -2), (0, -1), (1, 0), (1, 1), (1, 2), (0, -1), (2, 0), (2, -1)],
    0: [(0, 3), (-1, 1), (-2, -2), (-1, -1), (1, 0), (-1, 0), (-2, 0), (-1, 2)],
}
RIGHT_STEPS[3] = [(y, x) for x, y in RIGHT_STEPS[0]]
LEFT_STEPS = {2: [(y, x) for x, y in RIGHT_STEPS[1]], 3: RIGHT_STEPS[3], 1: [(y, x) for x, y in RIGHT_STEPS[2]]}
# the trunk's own moves (MEASURES.md, section 1): walking, and swaying with the mount, which moves the hands too
TRUNK_STEPS = {2: [(0, 0), (-1, -1), (0, 0), (1, 1)] * 2, 0: [(1, 1), (0, 0), (-1, -1), (0, 0)] * 2}
TRUNK_STEPS[1], TRUNK_STEPS[3] = TRUNK_STEPS[2], TRUNK_STEPS[0]
SWAY = {
    2: [(-1, 0), (0, 0), (1, 0), (0, 0)] * 2,
    1: [(0, -1), (0, 0), (0, 1), (0, 0)] * 2,
    0: [(1, 0), (2, 0), (1, 0), (0, 0)] * 2,
    3: [(0, 1), (0, 2), (0, 1), (0, 0)] * 2,
}

# three by three pixels of skin, light at the upper left: open light, and with one light pixel only, for a fist
# under the chin
SKIN = {"a": (240, 196, 148), "b": (212, 160, 110), "c": (160, 106, 64), "k": (104, 62, 36)}
LIT_FIST = {1: ("aab", "abb", "bcc"), 2: ("aab", "abc", "bbc"), 0: ("aab", "abb", "bcc")}
CALM_FIST = {way: ("abb", "bkc", "bcc") for way in range(3)}


def right_hand(pose):
    """the middle of the right fist, in whole pixels"""
    way, moving, phase, mounted = pose
    at = np.array((RIGHT_RIDING if mounted else RIGHT)[way])
    return at + ((SWAY if mounted else RIGHT_STEPS)[way][phase] if moving else (0, 0))


def paste(canvas, at):
    """a frame of 64 x 64 with the canvas's middle at this place"""
    out = np.zeros((64, 64, 4), np.uint8)
    middle = canvas.shape[0] // 2
    ys, xs = np.nonzero(canvas[..., 3])
    x, y = xs - middle + at[0], ys - middle + at[1]
    inside = (x >= 0) & (x < 64) & (y >= 0) & (y < 64)
    out[y[inside], x[inside]] = canvas[ys[inside], xs[inside]]
    return out


def fist(picture, at, way, body, tones=CALM_FIST, foot=False):
    """the fingers over the grip, a dark pixel on each side of them where they close on it. body: the mask of
    the body; foot: what comes out below the fist stays joined to it"""
    out = picture.copy()
    left, top = at[0] - 1, at[1] - 1
    skin = {(top + j, left + i): SKIN[tones[way][j][i]] for j in range(3) for i in range(3)}
    inside = lambda y, x: 0 <= y < 64 and 0 <= x < 64
    for y, x in skin:
        for q in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
            if q in skin or not inside(*q) or not (out[q][3] or not body[q]):
                continue
            if not (foot and q[0] == top + 3 and out[q][:3].any()):
                out[q] = (0, 0, 0, 255)
    for (y, x), colour in skin.items():
        if inside(y, x):
            out[y, x] = (*colour, 255)
    return out


def closed(picture):
    """nothing on the border of the frame: a tip that would pass it ends one pixel earlier, with its outline"""
    border = np.zeros((64, 64), bool)
    border[[0, 63]] = border[:, [0, 63]] = True
    lost = (picture[..., 3] > 0) & border
    if not lost.any():
        return picture
    out = picture.copy()
    out[border] = 0
    out[spread(lost) & ~border & (out[..., 3] > 0)] = (0, 0, 0, 255)
    return out
