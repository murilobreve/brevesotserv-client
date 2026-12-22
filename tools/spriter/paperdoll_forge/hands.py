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

# Holding a thing the right hand leaves its place on the bare body: going south on foot it stands lower and more to the
# left, so that the fist does not sit under the chin; riding north it is beside the man at his right, as the officials 335,
# 633 and 846 hold theirs, and not over his head at the reins. By (way, mounted), in whole pixels
GRIP = {(2, False): (-1, 2), (0, True): (10, 9)}

# The skin, tone for tone the bare body's own, light to dark
SKIN = {
    "a": (234, 188, 137),
    "b": (212, 164, 114),
    "c": (170, 120, 76),
    "d": (124, 84, 45),
    "e": (86, 55, 27),
}
SHADOW = (20, 10, 8)
UNDER_FINGERS = (0.5, 0.4, 0.32)  # what the grip keeps of its colour beside the fingers: a dark brown

# The right fist by (way, mounted): rows of SKIN, a dot leaves what is there, so no line parts the fist from the arm.
# Going west it is behind the man.
FIST = {
    (2, False): (".cd.", "bbd.", "bcd.", "cde."),
    (1, False): ("....", ".cb.", "caab", ".bcd"),
    (0, False): ("....", ".bab", "cabc", ".cde"),
    (2, True): ("....", ".cb.", ".bac", ".bcd"),
    (1, True): ("....", ".cb.", ".bab", ".bcd"),
    (0, True): ("....", ".bab", "cabc", ".cde"),
}
FIST_MIDDLE = {(2, False): (1, 2)}  # its middle: column and row; (2, 2) where nothing is said
# the arm comes from the upper left; for these from the lower right
ARM_BELOW = set()
# up to so many steps from the fist a held thing throws a shadow on the body
SHADOW_REACH = {(2, False): 9, (1, False): 40, (0, False): 9}


def right_hand(pose):
    """the middle of the bare body's right fist, in whole pixels"""
    way, moving, phase, mounted = pose
    at = np.array((RIGHT_RIDING if mounted else RIGHT)[way])
    return at + ((SWAY if mounted else RIGHT_STEPS)[way][phase] if moving else (0, 0))


def right_grip(pose):
    """the middle of the right fist when it holds something"""
    way, _, _, mounted = pose
    return right_hand(pose) + GRIP.get((way, mounted), (0, 0))


def paste(canvas, at):
    """a frame of 64 x 64 with the canvas's middle at this place"""
    out = np.zeros((64, 64, 4), np.uint8)
    middle = canvas.shape[0] // 2
    ys, xs = np.nonzero(canvas[..., 3])
    x, y = xs - middle + at[0], ys - middle + at[1]
    inside = (x >= 0) & (x < 64) & (y >= 0) & (y < 64)
    out[y[inside], x[inside]] = canvas[ys[inside], xs[inside]]
    return out


def inside(y, x):
    return 0 <= y < 64 and 0 <= x < 64


def fingers(at, key, bare_rows=0):
    """{(y, x): colour} of the fist at this place; bare_rows: so many rows of the wrist are left away"""
    column, row = FIST_MIDDLE.get(key, (2, 2))
    return {
        (at[1] + j - row, at[0] + i - column): SKIN[tone]
        for j, tones in enumerate(FIST[key])
        for i, tone in enumerate(tones)
        if tone != "." and j >= bare_rows
    }


def fist(picture, at, pose, body, bare_rows=0):
    """the picture of a held thing with the fingers over its grip. The skin runs on into the arm; beside the fingers the
    grip darkens, and black is only where the hand ends in the air. body: the mask of the body"""
    out, key = picture.copy(), (pose[0], pose[3])
    skin = fingers(at, key, bare_rows)
    towards_arm = 1 if key in ARM_BELOW else -1
    gone = []
    for y, x in skin:
        for q in ((y + 1, x), (y, x + 1), (y - 1, x), (y, x - 1)):
            if q in skin or not inside(*q):
                continue
            drawn, coloured = out[q][3] > 0, out[q][:3].any()
            if drawn and coloured:
                out[q] = (*(out[q][:3] * UNDER_FINGERS).astype(np.uint8), 255)
            elif drawn and body[q] and (q[0] - at[1] + q[1] - at[0]) * towards_arm > 0:
                gone.append(q)  # the grip's outline between wrist and fingers
            elif not body[q]:
                out[q] = (0, 0, 0, 255)
    for q in gone:
        out[q] = 0
    for q, colour in skin.items():
        if inside(*q):
            out[q] = (*colour, 255)
    return shaded(out, body, at, SHADOW_REACH.get(key, 0))


def trunk(pose):
    """how far the trunk, and what is strapped to it, has moved in this pose"""
    way, moving, phase, mounted = pose
    return np.array((SWAY if mounted else TRUNK_STEPS)[way][phase] if moving else (0, 0))


def contact(picture, body):
    """the picture with a dark line all round it on the body, two pixels wide at the lower right: what is strapped to the
    arm lies on the man, as the shields of the officials 1331 and 1444"""
    drawn = picture[..., 3] > 0
    shadow = spread(drawn)
    shadow[1:, 1:] |= drawn[:-1, :-1]
    shadow[[0, 63]] = shadow[:, [0, 63]] = False
    out = picture.copy()
    out[shadow & body & ~drawn] = (*SHADOW, 255)
    return out


def shaded(picture, body, at, reach):
    """the picture with its shadow on the body: one pixel at its lower right, no farther from `at` than reach"""
    y, x = np.mgrid[0:64, 0:64]
    drawn = picture[..., 3] > 0
    near = drawn & (np.abs(x - at[0]) + np.abs(y - at[1]) <= reach)
    shadow = np.zeros_like(drawn)
    shadow[1:63, 1:63] = near[:62, :62]
    out = picture.copy()
    if reach:
        out[shadow & body & ~drawn] = (*SHADOW, 255)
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
