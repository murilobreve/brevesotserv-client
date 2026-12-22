"""Shields in their 72 poses. A text per look (drawings/<look>_<name>.txt, HOW_TO_DRAW.md tells its format) holds one small
picture, the face as it is seen going south. West is that picture transposed; north and east show the inside of the same
plate, made from its outline, with the strap in the man's hand. The steps only move the pictures by whole pixels;
going south and west a dark line on the body holds them to the arm.
"""

import glob
import os

import numpy as np

import paperdoll_wardrobe_kit as kit
from paperdoll_forge import hands
from paperdoll_forge.shields import plane

HERE = os.path.dirname(os.path.abspath(__file__))
# The middle of the face by way (0 N, 1 E, 2 S, 3 W), on the left forearm, on foot and mounted. West is the south picture
# transposed, so its place is the transposed place too. Measured on the official shields of 464, 1331, 1444, 1223, 1597, 633
MIDDLE = {2: (55, 42), 3: (44, 53), 1: (50, 38), 0: (35, 50)}
MIDDLE_RIDING = {2: (45, 34), 3: (34, 45), 1: (38, 31), 0: (26, 42)}
# the left fist, on the handle inside; going north the body hides it
HAND = {0: (37, 47), 1: (47, 37)}
HAND_RIDING = {0: (32, 38), 1: (36, 34)}
WAYS = {"n": 0, "e": 1, "s": 2, "w": 3}
GRIDS = ("face", "face_w", "back", "back_e", "outline")
LOOKS = sorted(int(os.path.basename(path).split("_")[0]) for path in glob.glob(HERE + "/drawings/[0-9]*_*.txt"))


# ------------------------------------------------------------------ the text file
def path_of(look):
    found = glob.glob(f"{HERE}/drawings/{look}_*.txt")
    if len(found) != 1:
        raise ValueError(f"{look}: {len(found)} files of that number in shields/drawings")
    return found[0]


def read(look):
    """the text as a dictionary; raises ValueError with the line that is wrong"""
    path = path_of(look)
    out = {"look": look, "palette": {}, "draft": False, "shape": "free", "turned": "drawn", "move": {}}
    grid = None
    for n, raw in enumerate(open(path, encoding="utf-8"), 1):
        wrong = lambda why: ValueError(f"{os.path.basename(path)} line {n}: {why}")
        line = raw.strip()
        if grid is not None and line and ":" not in line:
            if " " in line:
                raise wrong("a space inside the grid, use a dot for nothing")
            out[grid].append(line)
            continue
        line = line.split(" #")[0].strip() if not line.startswith("#") else ""
        if not line:
            grid = None if grid and out[grid] else grid
        elif ":" in line:
            word, value = (s.strip() for s in line.split(":", 1))
            grid = None
            if word in GRIDS and not value:
                grid = word
                out[word] = []
            elif word == "draft":
                out[word] = value == "yes"
            elif word in ("edge", "inside", "rim", "strap"):
                out[word] = [kit.rgb(c) for c in value.split()] if value != "none" else None
            elif word.startswith("move_"):
                out["move"][WAYS[word[5]], word.endswith("m")] = tuple(int(c) for c in value.split())
            elif word in ("name", "shape", "turned"):
                out[word] = value
            elif word not in ("look", "palette"):
                raise wrong(f'unknown word "{word}"')
        else:
            try:
                sign, colour = line.split()[:2]
                out["palette"][sign] = kit.rgb(colour)
            except ValueError:
                raise wrong('not a palette line "<sign> <rrggbb>"')
    if not out.get("face"):
        raise ValueError(f"{os.path.basename(path)}: no face")
    return out


# ------------------------------------------------------------------ from the grid to the four pictures
def pixels(grid, pal):
    """a grid as height x width x 4; a dot is nothing"""
    w = max(map(len, grid))
    a = np.zeros((len(grid), w, 4), np.uint8)
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch == ".":
                continue
            if ch not in pal:
                raise ValueError(f'sign "{ch}" of row {y + 1} is not in the palette')
            a[y, x] = (*pal[ch], 255)
    return a


def shifted(mask, dy, dx):
    """the mask moved down and to the right"""
    return np.pad(mask, ((dy, 0), (dx, 0)))[: mask.shape[0], : mask.shape[1]]


PAD = 3  # so much room round a grid for the thickness and the outline


def finish(a, edge, pointed=False):
    """the thickness of the plate at the lower right, then the black line all round; pointed: a heater's point
    has none, so that it stays sharp"""
    a = np.pad(a, ((PAD, PAD), (PAD, PAD), (0, 0)))
    m = a[..., 3] > 0
    if edge:
        e = (shifted(m, 1, 0) | shifted(m, 0, 1) | shifted(m, 1, 1)) & ~m
        e &= shifted(m, 1, 1)
        y, x = np.indices(m.shape)
        if pointed:
            e &= y + x < (y + x)[m].max()
        a[e] = (*edge, 255)
    return kit.outlined(a)


def blend(a, b, t):
    return tuple(int(round(x + (y - x) * t)) for x, y in zip(a, b))


WOOD = ((34, 23, 16), (56, 39, 27), (78, 57, 39))  # dark, middle, light
LEATHER = ((62, 36, 18), (150, 98, 54))
RIVET = (232, 200, 146)
FOREARM = 9  # from the handle to the strap of the forearm: 2 for one pixel sideways


def handles(core, hand):
    """the masks of the two straps from side to side, light and dark half: one through the hand, one for the forearm on
    the side where there is more of the plate. They rise as the plate does, two pixels up for one to the right"""
    y, x = np.indices(core.shape)
    off = 2 * x + y - (2 * hand[0] + hand[1])
    room = lambda place: (core & (off >= place - 2) & (off < place + 2)).sum()
    for place in (0, max((-FOREARM, FOREARM), key=room)):
        yield core & (off >= place - 2) & (off < place), core & (off >= place) & (off < place + 2)


def hollow(mask, rim, inside, strap, hand):
    """the inside of a plate of this outline: a rim of one pixel, light at the upper left and dark at the lower right;
    wood, dark in the rim's shadow at the upper left and light at the lower right; the handle through the hand (x, y) and
    a strap for the forearm. A thing without a strap (slime, crystal) is hollow in its own colour"""
    a = np.zeros((*mask.shape, 4), np.uint8)
    edge = plane.rim(np.pad(mask, 1))[1:-1, 1:-1]
    core = mask & ~edge
    light = plane.light(mask)
    tones = (
        [blend(w, i, 0.3) for w, i in zip(WOOD, (inside[0], inside[1], inside[1]))]
        if strap
        else (inside[0], blend(*inside, 0.75), blend(*inside, 1.5))
    )
    a[edge] = (*blend(rim[0], rim[1], 0.4), 255)
    a[edge & (light > 0.35)] = (*rim[1], 255)
    a[edge & (light < -0.4)] = (*rim[0], 255)
    upper, lower, out = edge & (light > 0.35), edge & (light < -0.2), ~mask | edge
    shade = shifted(upper, 1, 1) | shifted(upper, 2, 2) | shifted(out, 1, 0) & shifted(out, 0, 1)
    glow = np.pad(lower, ((0, 2), (0, 2)))
    a[core] = (*tones[1], 255)
    a[core & shade] = (*tones[0], 255)
    a[core & (glow[1:-1, 1:-1] | glow[2:, 2:])] = (*tones[2], 255)
    if strap:
        for (lit, dim), bright, dark in zip(handles(core, hand), (1, 0.55), (0.25, 0)):
            a[lit] = (*blend(*LEATHER, bright), 255)
            a[dim] = (*blend(*LEATHER, dark), 255)
            if bright == 1 and lit.any():
                a[tuple(np.argwhere(lit)[0])] = (*RIVET, 255)
    return a


def drawing(d, grid):
    return pixels(plane.lay(grid, d["palette"]) if d["turned"] == "flat" else grid, d["palette"])


def front(d):
    """the finished pictures of the face, going south and west"""
    edge = (d.get("edge") or [None])[0]
    pointed = d["shape"].startswith("heater")
    south = finish(drawing(d, d["face"]), edge, pointed)
    west = finish(pixels(d["face_w"], d["palette"]), edge, pointed) if "face_w" in d else south.transpose(1, 0, 2)
    return {2: south, 3: west}


def back(d, way, mounted):
    """the finished picture of the inside going north or east. The plate lies on the same plane whether he goes south or
    north: the same outline, seen from inside; east is north transposed"""
    if way == 1 and "back_e" in d:
        return finish(pixels(d["back_e"], d["palette"]), None)
    turned = lambda a: a.transpose(1, 0, 2) if way == 1 else a
    if "back" in d:
        return turned(finish(drawing(d, d["back"]), None))
    tones = sorted(d["palette"].values(), key=lambda c: np.dot(c, kit.LUMA))
    rim = d.get("rim") or [tones[len(tones) // 4], tones[len(tones) // 2]]
    inside = d.get("inside") or [kit.rgb("181210"), kit.rgb("342822")]
    if "outline" in d:
        plate = pixels(d["outline"], dict.fromkeys("".join(d["outline"]), (0, 0, 0)))
    else:
        plate = drawing(d, d["face"])
    place = corner(d, turned(finish(plate, None)), way, mounted) + PAD
    hand = np.subtract((HAND_RIDING if mounted else HAND)[way], place)
    hand = hand[::-1] if way == 1 else hand
    return turned(finish(hollow(plate[..., 3] > 0, rim, inside, d.get("strap", True), hand), None))


def corner(d, picture, way, mounted):
    """where the picture's upper left corner stands; a large plate goes nearer to the body until all eight steps stay
    clear of the border, so it never slides during a walk"""
    at = np.array((MIDDLE_RIDING if mounted else MIDDLE)[way]) + d["move"].get((way, mounted), (0, 0))
    at -= (picture.shape[1] // 2, picture.shape[0] // 2)
    ys, xs = np.nonzero(picture[..., 3])
    steps = np.array((hands.SWAY if mounted else hands.TRUNK_STEPS)[way] + [(0, 0)])
    for k, v in enumerate((xs, ys)):
        first, last = at[k] + v.min() + steps[:, k].min(), at[k] + v.max() + steps[:, k].max()
        at[k] += max(0, 1 - first) - max(0, last - 62)
    return at


def drawn(d):
    """the frames of a text that has been read"""
    out, faces = {}, front(d)
    seen = {(way, m): back(d, way, m) if way < 2 else faces[way] for way in range(4) for m in (False, True)}
    for pose in kit.POSES:
        way, _, _, mounted = pose
        picture = seen[way, mounted]
        x, y = corner(d, picture, way, mounted) + hands.trunk(pose)
        ys, xs = np.nonzero(picture[..., 3])
        out[pose] = np.zeros((64, 64, 4), np.uint8)
        out[pose][ys + y, xs + x] = picture[ys, xs]
        if way in (2, 3):
            out[pose] = hands.contact(out[pose], kit.body(pose)[..., 3] > 0)
    return out


def frames(look):
    return drawn(read(look))


def laid(look):
    """the face of a text drawn upright (turned: flat), as the leaning grid it becomes"""
    d = read(look)
    if d["turned"] != "flat":
        raise ValueError(f"{look} is not drawn upright (turned: flat)")
    return plane.lay(d["face"], d["palette"])
