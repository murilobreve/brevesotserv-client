"""Books and other things held in the left hand, drawn for the doll instead of reduced from the icon.

One picture is drawn by hand for each side of a thing, always as it lies going west (the near hand is the left one
there). Mirrored about the body's diagonal the front serves the south and the back the north. book_art.py holds the
drawings, covers.py the planes and brushes they are made with; here are the hand and the frames.
"""

import numpy as np
from scipy import ndimage

import paperdoll_wardrobe_kit as kit
from paperdoll_forge import hands
from paperdoll_forge.books.book_art import ART
from paperdoll_forge.books.covers import swap

LOOKS = sorted(ART)
SHADE = 0.93  # icons are lit brighter than what outfits wear
SKIN = {"a": (240, 196, 148), "b": (212, 160, 110), "c": (160, 106, 64)}  # the hand on a book, light to dark
# the middle of the picture by way, on foot and mounted
CENTRE = {2: (53, 45), 3: (45, 53), 1: (50, 34), 0: (35, 51)}
CENTRE_RIDING = {2: (46, 38), 3: (32, 43), 1: (41, 29), 0: (27, 42)}
# the left fist as it holds a book; going north it is hidden
FIST = {**hands.LEFT, 0: (37, 47)}
FIST_RIDING = {**hands.LEFT_RIDING, 3: (27, 37), 0: (32, 38)}
FINGERS = {2: ("ab.", "abb", "bcc"), 3: ("aab", "bbc", ".bc"), 1: (".ab", "abb", "bcc")}
# whole-pixel moves of the eight steps: the hand's where it is seen, the trunk's going north
STEPS = {
    2: [(0, 0), (-1, -2), (0, -2), (1, 0), (1, -2), (0, -1), (0, 0), (0, 1)],
    1: [(-2, 0), (-1, 0), (0, 1), (1, 1), (2, 1), (-1, 0), (0, 2), (-1, 2)],
    3: [(3, 0), (1, -1), (-2, -2), (-1, -1), (0, 1), (0, -1), (0, -2), (2, -1)],
    0: hands.TRUNK_STEPS[0],
}


def canvas(drawing):
    """the picture on 80 x 80 pixels with its middle at (40, 40)"""
    a = np.zeros((80, 80, 4), np.uint8)
    for (x, y), colour in drawing.items():
        a[40 + y, 40 + x] = (*(int(v * SHADE) for v in kit.rgb(colour)), 255)
    return kit.outlined(a)


def cut(picture, hole):
    """leaves the hole free for what lies under this layer, with a black line where it meets the picture; crumbs go"""
    out = picture.copy()
    out[hole] = 0
    out[kit.spread(hole) & (out[..., 3] > 0)] = (0, 0, 0, 255)
    pieces, n = ndimage.label(out[..., 3] > 0, np.ones((3, 3)))
    for piece in range(1, n + 1):
        if ((pieces == piece) & (out[..., :3].max(-1) > 24)).sum() < 6:
            out[pieces == piece] = 0
    return out


def gripped(picture, at, way, on):
    """the fingers over the edge, with a dark line where they lie on the thing"""
    out = picture.copy()
    skin = {
        (at[1] - 1 + j, at[0] - 1 + i): SKIN[c]
        for j, row in enumerate(FINGERS[way])
        for i, c in enumerate(row)
        if c != "."
    }
    for y, x in skin:
        for q in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
            if q not in skin and (out[q][3] or not on[q]):
                out[q] = (0, 0, 0, 255)
    for q, colour in skin.items():
        out[q] = (*colour, 255)
    return out


def frames(look):
    art, out = ART[look](), {}
    pictures = {0: swap(art["back"]), 1: art["back"], 2: swap(art["front"]), 3: art["front"]}
    pictures = {(way, mounted): p for way, p in pictures.items() for mounted in (False, True)}
    pictures[2, True] = art.get("saddle", pictures[2, True])
    pictures = {k: canvas(p) for k, p in pictures.items()}
    for pose in kit.POSES:
        way, moving, phase, mounted = pose
        fist = (FIST_RIDING if mounted else FIST)[way]
        middle = fist if art.get("fist") else (CENTRE_RIDING if mounted else CENTRE)[way]
        move = np.array((hands.SWAY if mounted else STEPS)[way][phase] if moving else (0, 0))
        on = kit.body(pose)[..., 3] > 0
        at = np.array(middle) + move + art.get("move", {}).get((way, mounted), (0, 0))
        picture = hands.paste(pictures[way, mounted], at)
        picture[[0, 63]] = picture[:, [0, 63]] = 0
        if way in (0, 1):
            picture = cut(picture, on)
        out[pose] = gripped(picture, np.array(fist) + move, way, on) if way else picture
    return out
