"""Shields in their 72 poses. A text per look (drawings/<look>_<name>.txt, HOW_TO_DRAW.md tells its format) holds one small
picture, the face as it is seen going south. West is that picture transposed; north and east show the inside of the same
plate, made from its outline. The steps only move the four pictures by whole pixels.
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
MIDDLE = {2: (53, 44), 3: (44, 53), 1: (50, 38), 0: (35, 50)}
MIDDLE_RIDING = {2: (45, 34), 3: (34, 45), 1: (38, 31), 0: (26, 42)}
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


def finish(a, edge, pointed=False):
    """the thickness of the plate at the lower right, then the black line all round; pointed: a heater's point
    has none, so that it stays sharp"""
    a = np.pad(a, ((3, 3), (3, 3), (0, 0)))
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


WOOD = ((44, 30, 20), (68, 48, 32), (94, 68, 46))  # L 14, 22, 32


def hollow(mask, rim, inside, strap):
    """the inside of a plate of this outline: a rim of one pixel, light at the upper left and dark at the lower right;
    three planks from top to bottom with a dark seam between them, in the rim's shadow at the top; two straps of two
    pixels across them, one with a light rivet, for the forearm and for the hand. A thing without a strap (slime,
    crystal) is hollow in its own colour. The arm and the fist are the body's own: going north and east the body is drawn
    over the shield."""
    a = np.zeros((*mask.shape, 4), np.uint8)
    edge = plane.rim(np.pad(mask, 1))[1:-1, 1:-1]
    core = mask & ~edge
    l = plane.light(mask)
    dark, mid, light = (
        [blend(w, i, 0.3) for w, i in zip(WOOD, (inside[0], inside[1], inside[1]))]
        if strap
        else (inside[0], blend(*inside, 0.75), blend(*inside, 1.5))
    )
    a[edge] = (*blend(rim[0], rim[1], 0.4), 255)
    a[edge & (l > 0.35)] = (*rim[1], 255)
    a[edge & (l < -0.4)] = (*rim[0], 255)
    y, x = np.nonzero(core)
    my, mx = np.argwhere(mask).mean(0)
    u, q = plane.flat(x - mx, y - my)
    wide = np.ptp(u) + 0.8
    at = (u - u.min() + 0.4) / wide * 3
    near = np.abs(at - np.round(at)) * wide / 3 < 0.55
    a[y, x] = np.where(
        (near & (at > 0.6) & (at < 2.4))[:, None],
        (*dark, 255),
        np.where((np.floor(at) == 1)[:, None], (*light, 255), (*mid, 255)),
    )
    a[core & (shifted(~mask | edge, 1, 0) & shifted(~mask | edge, 0, 1) | shifted(edge & (l > 0.35), 1, 1))] = (
        *dark,
        255,
    )
    if strap:
        high = np.ptp(q)
        for place, short in ((0.42, 0), (0.74, 1)):
            d = q - q.min() - high * place
            on = (at > 0.25 + short * 0.3) & (at < 2.75 - short * 0.3)
            a[y[on & (d >= 0) & (d < 1.1)], x[on & (d >= 0) & (d < 1.1)]] = (
                *blend(strap[1], (255, 214, 150), 0.3),
                255,
            )
            k = on & (d >= 1.1) & (d < 2.1)
            a[y[k], x[k]] = (*strap[0], 255)
            if not short:
                k = np.nonzero(on & (d >= 0) & (d < 1.1))[0]
                k = k[np.argsort(np.abs(at[k] - 0.7))][:1]
                a[y[k], x[k]] = (232, 200, 146, 255)
    return a


def pictures(d):
    """way -> the finished picture"""
    palette = d["palette"]
    draw = lambda grid: pixels(plane.lay(grid, palette) if d["turned"] == "flat" else grid, palette)
    edge = (d.get("edge") or [None])[0]
    pointed = d["shape"].startswith("heater")
    face = draw(d["face"])
    front = finish(face, edge, pointed)
    if "back" in d:
        back = draw(d["back"])
    else:  # the plate lies on the same plane whether he goes south or north: the same outline, seen from inside
        tones = sorted(palette.values(), key=lambda c: np.dot(c, kit.LUMA))
        rim = d.get("rim") or [tones[len(tones) // 4], tones[len(tones) // 2]]
        inside = d.get("inside") or [kit.rgb("181210"), kit.rgb("342822")]
        strap = d.get("strap", [kit.rgb("3a2414"), kit.rgb("6a4626")])
        outline = d.get("outline")
        signs = dict.fromkeys("".join(outline or ()), (0, 0, 0))
        plate = pixels(outline, signs) if outline else face
        back = hollow(plate[..., 3] > 0, rim, inside, strap)
    back = finish(back, None)
    return {
        2: front,
        3: finish(pixels(d["face_w"], palette), edge, pointed) if "face_w" in d else front.transpose(1, 0, 2),
        0: back,
        1: finish(pixels(d["back_e"], palette), None) if "back_e" in d else back.transpose(1, 0, 2),
    }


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
    out, seen = {}, pictures(d)
    for pose in kit.POSES:
        way, moving, phase, mounted = pose
        steps = (hands.SWAY if mounted else hands.TRUNK_STEPS)[way][phase]
        x, y = corner(d, seen[way], way, mounted) + (steps if moving else (0, 0))
        ys, xs = np.nonzero(seen[way][..., 3])
        out[pose] = np.zeros((64, 64, 4), np.uint8)
        out[pose][ys + y, xs + x] = seen[way][ys, xs]
    return out


def frames(look):
    return drawn(read(look))


def laid(look):
    """the face of a text drawn upright (turned: flat), as the leaning grid it becomes"""
    d = read(look)
    if d["turned"] != "flat":
        raise ValueError(f"{look} is not drawn upright (turned: flat)")
    return plane.lay(d["face"], d["palette"])
