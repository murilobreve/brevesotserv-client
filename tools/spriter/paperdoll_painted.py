"""Paper doll: a set somebody painted (by hand or with an image generator) becomes helmet, armour, legs and boots of the doll.

    python3 tools/spriter/paperdoll_painted.py [--pb2 <dir>] models <out dir>
        <out dir>/plate.png and robe.png, the pictures to paint over: an official outfit, standing and riding, front and back
    python3 tools/spriter/paperdoll_painted.py [--pb2 <dir>] read <picture> <set> [--model plate] [--mark "<mark>" ...]
                                                                     [--only S N RS RN]
        the painted picture -> paperdoll_atelier/painted/<set>.<model>.png, in the doll's own pixels, cut into its parts
    python3 tools/spriter/paperdoll_painted.py [--pb2 <dir>] parts <out.png> <set> ...
        the four figures of a set, large, with the borders of their parts and the numbers of the pixels
    python3 tools/spriter/paperdoll_painted.py [--pb2 <dir>] learn
        painted/moves.npz: how the models move, read from CipSoft's own animation. Only after PLACE or MODELS changed

A painted picture is as large as the model (1344 x 768) and drawn in blocks of 5 to 6 pixels, a little finer than the doll,
whose pixels are 8 of the picture's. (One that was not made over the model, in blocks as large as the doll's pixels, is laid
over the body as it is.) `read` brings it down: the outline and other thin lines stay one whole pixel wide or go, an eye, a
jewel, the tip of a horn and the slits of a visor stay whole pixels too, everything else is averaged and keeps its contrast.
Then it finds the parts by where the body is and by their colours. Where it is wrong, a mark says what is what:

    S head 27-31,28-35      the pixels x 27 to 31, y 28 to 35 of the figure S (standing south; N north, RS and RN riding)
    S cloak 56-63,48-49     what hangs from the shoulders beside an arm, or a bag at the belt of a robe: it moves with the
                            trunk, not with the arm or the leg beside it
    RS body from yalahari   where the picture shows another item than in its other figures: that part of another set, in the
                            colours of this one

The marks of a set stay in painted/marks.txt.
"""

import argparse
import multiprocessing
import os
import re

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import binary_erosion, distance_transform_edt, label, uniform_filter

import paperdoll_wardrobe_kit as kit
from paperdoll_atelier import painted
from paperdoll_atelier.mould import X, Y, mould, shift
from paperdoll_wardrobe_kit import spread

# model -> (its looktype, the addons it wears)
MODELS = {"plate": (268, (0, 1)), "robe": (968, (0,))}
# what they are coloured with: greys, so that no colour of theirs gets into a painting
GREYS = {
    "plate": ((150, 90, 50), (170, 170, 178), (140, 140, 150), (120, 120, 130)),
    "robe": ((170, 170, 178), (150, 150, 160), (130, 130, 140), (120, 120, 130)),
}
# where the model's figure lies on the doll, by way and mounted: seen from behind the Nightmare stands left of the Citizen
PLACE = {
    "plate": {(2, False): (0, 0), (0, False): (3, 1), (2, True): (2, 2), (0, True): (0, 0)},
    "robe": {(2, False): (0, 0), (0, False): (-1, 0), (2, True): (0, 1), (0, True): (0, 0)},
}
WIDTH, HEIGHT, STEP = 1344, 768, 8
GROUND = (128, 128, 128)
FIGURES = dict(zip(("S", "N", "RS", "RN"), painted.HOMES))
MARKS = painted.FOLDER + "/marks.txt"


# ------------------------------------------------------------------ the model
def official(model, pose):
    """the model's own picture and its colour mask"""
    look, addons = MODELS[model]
    picture, mask = np.zeros((64, 64, 4), int), np.zeros((64, 64, 4), int)
    for addon in addons:
        a, b = kit.official(look, pose, addon)
        on = a[..., 3] > 0
        picture[on], mask[on] = a[on], b[on] * (b[on][:, 3:] > 0)
    return picture, mask


def model_picture(model, pose):
    look, addons = MODELS[model]
    return np.asarray(kit.coloured(look, pose, [a for a in addons if a], GREYS[model]))


def corners(model):
    """{home pose: the point of the big picture on which the corner of its 64 x 64 frame falls}"""
    out = {}
    for i, pose in enumerate(painted.HOMES):
        on = np.argwhere(official(model, pose)[0][..., 3] > 0)
        (top, left), (bottom, right) = on.min(0), on.max(0) + 1
        x = i % 2 * WIDTH // 2 + (WIDTH // 2 - (right - left) * STEP) // 2
        y = i // 2 * HEIGHT // 2 + (HEIGHT // 2 - (bottom - top) * STEP) // 2 + 2 * STEP
        out[pose] = int(x - x % STEP - left * STEP), int(y - y % STEP - top * STEP)
    return out


def models(folder):
    os.makedirs(folder, exist_ok=True)
    for model in MODELS:
        out = Image.new("RGB", (WIDTH, HEIGHT), GROUND)
        for pose, at in corners(model).items():
            figure = Image.fromarray(model_picture(model, pose)).resize((64 * STEP, 64 * STEP), Image.NEAREST)
            out.paste(figure, at, figure)
        out.save(f"{folder}/{model}.png")
        print(f"{folder}/{model}.png")


# ------------------------------------------------------------------ how it moves
def features(model, pose):
    picture, mask = official(model, pose)
    on = picture[..., 3] > 0
    out = np.zeros((64, 64, 8))
    out[..., :3], out[..., 3] = picture[..., :3] * on[..., None], on * 160
    for i, key in enumerate(((255, 255, 0), (255, 0, 0), (0, 255, 0), (0, 0, 255))):
        out[..., 4 + i] = ((mask[..., :3] == key).all(-1) & (mask[..., 3] > 0)) * 70
    return out, on


def shifted(a, dy, dx, empty=0):
    """the last two axes of an array moved by whole pixels"""
    out = np.full_like(a, empty)
    h, w = a.shape[-2:]
    out[..., max(dy, 0) : h + min(dy, 0), max(dx, 0) : w + min(dx, 0)] = a[
        ..., max(-dy, 0) : h + min(-dy, 0), max(-dx, 0) : w + min(-dx, 0)
    ]
    return out


NEIGHBOURS = ((1, 0), (-1, 0), (0, 1), (0, -1))  # and the opposite of number k is OPPOSITE[k]
OPPOSITE = (1, 0, 3, 2)


def settled(cost, on, weight, rounds):
    """labels for the pixels of `on`: the cheapest ones that agree with their neighbours (belief propagation).
    cost: label x 64 x 64; weight: what it costs when two neighbours differ, a number or for each neighbour 64 x 64"""
    message = np.zeros((4, *cost.shape), cost.dtype)
    link = [on & shifted(on, dy, dx, False) for dy, dx in NEIGHBOURS]
    for _ in range(rounds):
        total, new = cost + message.sum(0), np.zeros_like(message)
        for k, (dy, dx) in enumerate(NEIGHBOURS):
            belief = total - message[OPPOSITE[k]]
            least = belief.min(0)
            price = weight if np.isscalar(weight) else weight[k]
            new[k] = shifted(np.minimum(belief, least + price) - least, dy, dx)
            new[k][:, ~link[k]] = 0
        message = 0.5 * message + 0.5 * new
    return (cost + message.sum(0)).argmin(0)


def learnt(args):
    """for every pixel of a pose how far it has moved from the pixel of the standing picture it is a copy of"""
    model, pose = args
    here, on = features(model, pose)
    still, still_on = features(model, painted.home(pose))
    (ax, ay), (bx, by) = shift(pose), shift(painted.home(pose))
    sx, sy, reach = ax - bx, ay - by, range(-9, 10)
    steps = [(sx + i, sy + j) for j in reach for i in reach]
    cost = np.zeros((len(steps), 64, 64), np.float32)
    for k, (dx, dy) in enumerate(steps):
        there = shifted(still.transpose(2, 0, 1), dy, dx).transpose(1, 2, 0)
        apart = np.minimum(np.abs(here - there).sum(-1), 220.0)
        cost[k] = 0.45 * apart + 0.55 * uniform_filter(apart, 3, mode="constant") + 0.6 * np.hypot(dx - sx, dy - sy)
        cost[k][~shifted(still_on, dy, dx, False)] += 260
    cost[:, ~on] = 0
    move = np.array(steps)[settled(cost / 10, on, 9.0, 40)]
    move[~on] = 0
    dx, dy = PLACE[model][pose[0], pose[3]]
    return shifted(move.transpose(2, 0, 1), dy, dx).transpose(1, 2, 0).astype(np.int8), shifted(on, dy, dx, False)


def learn(jobs):
    poses = [pose for pose in kit.POSES if pose[0] in (0, 2)]
    data = {"poses": np.array(poses, int)}
    with multiprocessing.Pool(jobs) as pool:
        for model in MODELS:
            found = pool.map(learnt, [(model, pose) for pose in poses])
            data[model + "_moves"], data[model + "_on"] = map(np.stack, zip(*found))
    os.makedirs(painted.FOLDER, exist_ok=True)
    np.savez_compressed(painted.FOLDER + "/moves.npz", **data)
    print(painted.FOLDER + "/moves.npz")


# ------------------------------------------------------------------ the painted picture in the doll's pixels
def grid(steps):
    """the picture's own pixels along one side: their size and where the first begins. steps: how much the picture changes
    from each row to the next"""
    place, sizes = np.arange(len(steps)) + 1, np.arange(4, 12, 0.002)
    comb = np.exp(-2j * np.pi * place[None] / sizes[:, None]) @ steps
    size = sizes[np.nonzero(np.abs(comb) > 0.8 * np.abs(comb).max())[0].max()]
    near = np.abs(sizes - size) < 0.1
    size, phase = sizes[near][np.abs(comb[near]).argmax()], np.angle(comb[near][np.abs(comb[near]).argmax()])
    if size > 1.1 * STEP:  # not made over the model: they begin anywhere
        return size, -phase / 2 / np.pi * size % size
    return (len(steps) + 1) / round((len(steps) + 1) / size), 0


def cells(picture):
    """the picture in its own big pixels, each the median of its middle, and their (height, width)"""
    sides = [grid(np.abs(np.diff(picture, axis=axis)).sum(2).sum(1 - axis)) for axis in (0, 1)]
    edges = [np.arange(int((length - a) / one + 1e-6) + 1) * one + a for length, (one, a) in zip(picture.shape, sides)]
    rows, columns = ([slice(int(np.ceil(a + 0.8)), int(b - 0.8)) for a, b in zip(e, e[1:])] for e in edges)
    cell = np.array([[np.median(picture[y, x].reshape(-1, 3), 0) for x in columns] for y in rows])
    return cell, [one for one, _ in sides]


def figure_mask(cell):
    """what the grey ground does not reach from the edge, and the ground seen through a hole in it: that is as flat as the
    ground, which the grey in the middle of a shining helmet is not"""
    ground = np.median(cell[:20].reshape(-1, 3), 0)
    like = np.abs(cell - ground).max(-1) < 18
    pieces, count = label(like)
    rim = set(np.concatenate([pieces[0], pieces[-1], pieces[:, 0], pieces[:, -1]]))
    on = ~np.isin(pieces, [i for i in rim if i])
    pieces, count = label(on, np.ones((3, 3)))
    size = np.bincount(pieces.ravel())
    size[0] = 0
    on &= size[pieces] > 60
    apart, hole = np.abs(cell - ground).max(-1), np.zeros(on.shape, bool)
    pieces, count = label(on & like)
    for i in range(1, count + 1):
        piece = pieces == i
        if piece.sum() > 2 and np.percentile(apart[piece], 80) < 6:
            hole |= piece
    return on, hole


def thin(light, on, sign, step, reach=2):
    """the cells of thin lines: on two opposite sides, within `reach` cells, it is much lighter (sign 1) or darker (-1)"""
    value, out = light * sign, np.zeros(light.shape, bool)
    for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
        sides = []
        for s in (1, -1):
            steps = [(s * dy * k, s * dx * k) for k in range(1, reach + 1)]
            sides.append(np.max([np.where(shifted(on, j, i, False), shifted(value, j, i), -1e9) for j, i in steps], 0))
        out |= np.minimum(*sides) - value > step
    out &= on
    # a thread has one to three neighbours; chain mail and chequers are no lines
    ring = [(j, i) for j in range(-2, 3) for i in range(-2, 3) if j or i]
    near = sum(shifted(out, j, i, False).astype(int) for j, i in ring if max(abs(j), abs(i)) == 1)
    around = near + sum(shifted(out, j, i, False).astype(int) for j, i in ring if max(abs(j), abs(i)) == 2)
    return out & (near >= 1) & (near <= 3) & (around <= 8)


def weave(light, on):
    """chain mail: where light and dark cells alternate like a chessboard. The mask, and how far each cell is from the
    mean of its four neighbours"""
    mean = lambda places: sum(np.where(shifted(on, j, i, False), shifted(light, j, i), light) for j, i in places) / 4
    apart = light - mean(((1, 0), (-1, 0), (0, 1), (0, -1)))
    like = np.abs(light - mean(((1, 1), (-1, -1), (1, -1), (-1, 1))))
    chess = on & (np.abs(apart) > 7) & (like < 0.6 * np.abs(apart))
    return on & (uniform_filter(chess.astype(float), 5, mode="constant") > 0.34), apart


def grille(light, on):
    """the slits of a visor: dark upright lines, a cell wide and a cell apart, three or more side by side. The mask of the
    slits, and of them with the bars between them"""
    at = lambda mask, j, i: shifted(mask, j, i, False)
    left, right = (np.where(at(on, 0, i), shifted(light, 0, i), light) for i in (1, -1))
    slit = on & (np.minimum(left, right) - light > 34) & (light < 90)
    slit &= at(slit, 1, 0) | at(slit, -1, 0)
    beside = lambda mask, i: at(mask, -1, i) | at(mask, 0, i) | at(mask, 1, i)
    middle = slit & beside(slit, 2) & beside(slit, -2)
    slit &= middle | beside(middle, 2) | beside(middle, -2)
    pieces, count = label(slit | at(slit, 0, 1) | at(slit, 0, -1), np.ones((3, 3)))
    large = np.bincount(pieces.ravel(), weights=slit.ravel()) >= 8
    return slit & large[pieces], (pieces > 0) & large[pieces]


def spikes(cell, on, outline):
    """lines one cell wide that stand out alone, black on both sides: the horn of a helmet"""
    at = lambda j, i: shifted(outline, j, i, False)
    paint = on & ~outline & (np.abs(cell - GROUND).max(-1) > 30)  # and no edge half ground
    return paint & ((at(0, 1) & at(0, -1)) | (at(1, 0) & at(-1, 0)))


def gems(cell, on, area):
    """the numbers of the small spots of a colour of their own (eyes, jewels), 0 elsewhere. area: of a cell, in pixels"""
    lab = kit.lab(cell)[..., 1:]
    hue, out = np.arctan2(lab[..., 1], lab[..., 0]), np.zeros(on.shape, int)
    strong = on & (np.hypot(*lab.transpose(2, 0, 1)) > 38)
    for middle in np.arange(-np.pi, np.pi, np.pi / 6):
        apart = np.abs((hue - middle + np.pi) % (2 * np.pi) - np.pi)
        pieces, count = label(strong & (apart < np.pi / 7), np.ones((3, 3)))
        for i in np.nonzero(np.bincount(pieces.ravel()) * area <= 3.2)[0]:
            piece = pieces == i
            if i and piece.sum() * area >= 0.5 and not (out[piece] > 0).any():
                ring = spread(spread(piece), 1) & ~piece & on
                if (np.hypot(*(lab[ring] - lab[piece].mean(0)).T) > 34).mean() >= 0.85:
                    out[piece] = out.max() + 1
    return out


def cover(count, corner, length, size):
    """count x length: how much of each doll pixel every cell of the picture covers"""
    out = np.zeros((count, length))
    for i in range(count):
        a, b = (corner + i * STEP) / size, (corner + (i + 1) * STEP) / size
        for k in range(max(int(np.floor(a)), 0), min(int(np.ceil(b - 1e-9)), length)):
            out[i, k] = (min(k + 1, b) - max(k, a)) * size / STEP
    return out


def small(cell, size, corner, area):
    """one figure in 64 x 64 pixels. size: of a cell; corner: where the figure's frame begins in the picture; area: the
    cells it may lie in"""
    on, hole = figure_mask(cell)
    mine = np.zeros_like(on)
    mine[area] = True
    on &= mine
    rows, columns = (cover(64, corner[1 - axis], on.shape[axis], size[axis]) for axis in (0, 1))
    down = lambda q: rows @ q @ columns.T
    colour = np.where(hole[..., None], 10, cell)
    light = colour @ kit.LUMA
    woven, apart = weave(light, on)
    # the chessboard of the picture is finer than the doll's pixels: it goes, and comes back in their size at the end
    colour = np.where(
        woven[..., None], np.clip(colour * ((light - 0.5 * apart) / np.maximum(light, 1))[..., None], 0, 255), colour
    )
    light = colour @ kit.LUMA
    # so do the slits of a visor
    (slit, visor), slits = grille(light, on), colour
    colour = np.where(slit[..., None], (np.roll(colour, 1, 1) + np.roll(colour, -1, 1)) / 2, colour)
    light = colour @ kit.LUMA
    beside = np.zeros_like(on)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            beside |= shifted(~on, dy, dx, True)
    # an edge half black, half ground is a dull grey: it is outline too
    dull = (light < 112) & (colour.max(-1) - colour.min(-1) < 24)
    outline = on & beside & ((light < 70) | dull)
    ink = thin(light, on, 1, 34) & ~outline & (light < 54) & ~woven
    trim = thin(light, on, -1, 38) & ~outline & ~ink & ~woven
    field = on & ~outline & ~ink & ~trim

    def mean(mask, tones=colour):
        weight = np.maximum(down(mask.astype(float)), 1e-6)
        return np.stack([down(tones[..., c] * mask) for c in range(3)], -1) / weight[..., None], weight

    plain, weight = mean(field)
    known = weight > 0.12
    plain = np.clip(plain * contrast(light, field, weight, known, down)[..., None], 0, 255)
    part = lambda mask: down(mask.astype(float))
    out = np.where(known[..., None], plain, mean(on & ~outline)[0])
    rings = np.clip(down(np.abs(apart) * woven) / np.maximum(part(woven), 1e-6) * 0.45, 4, 11)
    rings = np.where(part(woven) > 0.6, np.where((X + Y) % 2 == 0, rings, -rings), 0)
    out = np.clip(out * np.clip(1 + rings / np.maximum(out @ kit.LUMA, 24), 0.5, 1.5)[..., None], 0, 255)
    out = np.where((part(ink) >= 0.36)[..., None], mean(ink)[0] * 0.85, out)
    out = np.where(((part(trim) >= 0.40) & (part(trim) > part(ink)))[..., None], mean(trim)[0], out)
    every_second = max((X % 2 == k for k in (0, 1)), key=lambda columns: (part(slit) * columns).sum())
    out = np.where((every_second & (part(visor) >= 0.5))[..., None], mean(slit, slits)[0] * 0.85, out)
    # an eye or a jewel is as many whole pixels as it is large, one at least; a spike is a line between two black ones
    spots, keep = gems(cell, on & ~outline, size[0] * size[1] / STEP**2), np.zeros((64, 64), bool)
    for i in range(1, spots.max() + 1):
        tone, share = mean(spots == i)
        count = max(round(part(spots == i).sum()), 1)
        mine = np.unravel_index(np.argsort(-share.round(3), axis=None, kind="stable")[:count], share.shape)
        out[mine], keep[mine] = tone[mine], True
    tone, share = mean(spikes(cell, on, outline))
    mine = (share >= 0.3) & (share >= shifted(share, 0, 1)) & (share > shifted(share, 0, -1))
    out[mine], keep[mine] = tone[mine], True
    line, line_colour = (part(outline) >= 0.33) & ~keep, mean(outline)[0]
    blacker = lambda c, to=18: c * np.minimum(1, to / np.maximum(c @ kit.LUMA, 1))[..., None]
    out = np.where(line[..., None], blacker(line_colour), out)
    whole = (part(on) >= 0.5) | line
    picture = np.zeros((64, 64, 4))
    picture[whole, :3], picture[whole, 3] = out[whole], 255
    open_ = whole & (spread(~whole) | painted.edge()) & ~line
    dark = open_ & (out @ kit.LUMA < 58)
    picture[dark, :3] = blacker(out[dark])
    picture[~whole & spread(open_ & ~dark)] = (8, 6, 6, 255)
    return picture.clip(0, 255).round().astype(np.uint8)


def as_it_is(cell, area, pose):
    """a figure whose cells are as large as the doll's pixels, drawn anywhere: laid where it covers the body best"""
    on, hole = figure_mask(cell)
    mine = np.zeros_like(on)
    mine[area] = on[area]
    rows, columns = np.nonzero(mine.any(1))[0], np.nonzero(mine.any(0))[0]
    crop = np.s_[rows[0] : rows[-1] + 1, columns[0] : columns[-1] + 1]
    figure, colour = np.zeros((64, 64), bool), np.zeros((64, 64, 3))
    h, w = mine[crop].shape
    figure[:h, :w], colour[:h, :w] = mine[crop], np.where(hole[..., None], 10, cell)[crop]
    body, best = kit.body(pose)[..., 3] > 0, (0, 0, 0)
    for y in range(65 - h):
        for x in range(65 - w):
            there = shifted(figure, y, x, False)
            best = max(best, ((there & body).sum() / (there | body).sum(), y, x))
    figure, colour = shifted(figure, *best[1:], False), shifted(colour.transpose(2, 0, 1), *best[1:]).transpose(1, 2, 0)
    picture = np.zeros((64, 64, 4))
    picture[figure, :3], picture[figure, 3] = colour[figure], 255
    picture[~figure & spread(figure & (colour @ kit.LUMA >= 58))] = (8, 6, 6, 255)
    return picture.clip(0, 255).round().astype(np.uint8)


def contrast(light, field, weight, known, down, strength=0.8):
    """how much lighter or darker a pixel must be than the mean of its cells, so that a corner of 2 x 2 pixels differs in
    itself as much as the picture does there (Oeztireli and Gross 2015)"""
    low, square, on = down(light * field) / weight, down(light**2 * field) / weight, known.astype(float)
    out = np.zeros((64, 64))
    for oy, ox in ((0, 0), (0, 1), (1, 0), (1, 1)):
        window = lambda q: sum(np.roll(q, (oy - dy, ox - dx), (0, 1)) for dy in (0, 1) for dx in (0, 1))
        count = np.maximum(window(on), 1)
        mean = window(low * on) / count
        small_ = window(low * low * on) / count - mean**2
        large = window(square * on) / count - mean**2
        ratio = np.where(small_ < 4, 1, np.sqrt(np.maximum(large, 0) / np.maximum(small_, 1e-6)))
        out += mean + (1 + (np.clip(ratio, 1, 2.2) - 1) * strength) * (low - mean)
    return np.clip(np.clip(out / 4, 0, 255) / np.maximum(low, 1), 0.4, 1.8)


# ------------------------------------------------------------------ its parts
# the helmet, the shoulder plates and the boots of the model, where it stands on the doll: (x, y, half width, half height)
HELMET = {
    (2, False): ((37.8, 36.5, 4.6, 6),),
    (0, False): ((39.2, 36, 5.3, 6.3),),
    (2, True): ((32.5, 22, 4.4, 5.8),),
    (0, True): ((30.2, 30, 5, 6),),
}
SHOULDERS = {
    (2, False): ((48.5, 38, 3.6, 3.6), (29.3, 38.5, 1.9, 3.6)),
    (0, False): ((50.5, 39.5, 3.4, 3.4), (31.3, 40, 1.9, 3.2)),
    (2, True): ((44.6, 22.5, 3.6, 3.6), (25.2, 23.5, 1.9, 3.6)),
    (0, True): ((41.5, 33.5, 3.4, 3.4), (22.3, 34.5, 1.9, 3.2)),
}
BOOTS = {
    (2, False): ((60.3, 59.5, 1.8, 2.2), (50.3, 60, 1.6, 1.8)),
    (0, False): ((61, 57.5, 2, 3), (50.5, 59.5, 2.2, 2.2)),
    (2, True): ((52, 44, 1.6, 3), (34, 45, 1.6, 1.2)),
    (0, True): ((51.8, 44, 1.8, 3),),
}


def round_(places):
    out = np.zeros((64, 64), bool)
    for x, y, wide, high in places:
        out |= ((X - x) / wide) ** 2 + ((Y - y) / high) ** 2 <= 1
    return out


def hearts(pose, model):
    """{part: pixels that are surely its own}, from the body under the figure"""
    m, key = mould(pose), (pose[0], pose[3])
    head, trunk = m["hair"] | m["face"], m["shirt"] | m["arm"] | m["hand"]
    plates, helmet = (
        round_(place[key]) if model == "plate" else np.zeros((64, 64), bool) for place in (SHOULDERS, HELMET)
    )
    away = lambda mask: distance_transform_edt(~mask)
    hands = binary_erosion(m["hand"] | spread(m["hand"]))
    body = (
        (binary_erosion(trunk | head) & trunk & (away(head | helmet) > 2.2) & (Y <= np.nonzero(m["leg"])[0].min()))
        | plates
        | hands
    )
    feet = binary_erosion(m["foot"] | spread(m["foot"])) | (round_(BOOTS[key]) if model == "plate" else False)
    legs = m["leg"] & (m["u"] > 0.25) & (m["u"] < 0.95) & (away(feet) > 3) & (away(body) > 2.5)
    if model == "robe":  # the robe is all one: it hides the legs, and of the boots only the last rows look out
        ground = np.array([max(np.nonzero(column)[0], default=99) for column in m["foot"].T])
        body, legs = body | legs, np.zeros((64, 64), bool)
        feet = m["foot"] & (Y > ground - 2)
    return {"head": (binary_erosion(head) | helmet) & ~spread(plates), "body": body & ~legs, "legs": legs, "feet": feet}


def palette(colours, count=5):
    """the colours of a part, a few means"""
    pick = np.random.RandomState(0).choice(len(colours), min(count, len(colours)), replace=False)
    middles = colours[pick]
    for _ in range(12):
        nearest = ((colours[:, None] - middles[None]) ** 2).sum(-1).argmin(1)
        middles = np.stack(
            [colours[nearest == j].mean(0) if (nearest == j).any() else middles[j] for j in range(len(middles))]
        )
    return middles


def cut(picture, pose, model, marks=()):
    """the number of its part for every pixel of a figure. marks: ((part, x from, x to, y from, y to), ...)"""
    m, slots = mould(pose), tuple(painted.PARTS)
    on, light = picture[..., 3] > 0, picture[..., :3] @ kit.LUMA
    lab = kit.lab(picture[..., :3].astype(float))
    ink, surely, flat = light < 34, hearts(pose, model), lab * (0.55, 1, 1)
    head = np.argwhere(m["hair"] | m["face"])
    may = {
        "head": (abs(X - head[:, 1].mean()) <= 11) & (Y <= head[:, 0].max() + 3),
        "body": np.ones((64, 64), bool),
        "legs": (Y >= np.nonzero(m["leg"])[0].min() - 3) if model == "plate" else np.zeros((64, 64), bool),
        "feet": distance_transform_edt(~surely["feet"]) <= (6 if model == "plate" else 2.3),
    }
    cost, marked = np.zeros((4, 64, 64)), np.zeros((64, 64), bool)
    for i, slot in enumerate(slots):
        heart = surely[slot]
        cost[i] = 0.5 * np.minimum(distance_transform_edt(~heart) if heart.any() else 12, 12)
        if (heart & on & ~ink).sum() > 3:
            tones = palette(flat[heart & on & ~ink])
            far = np.sqrt(((flat[:, :, None] - tones[None, None]) ** 2).sum(-1)).min(-1)
            cost[i] += np.where(ink, 0, 0.12 * np.minimum(far, 45))
        cost[i][~may[slot]] += 60
        cost[i][heart & ~ink] -= 3.5
    cloak = marked.copy()
    for slot, left, right, top, bottom in marks:
        place = np.s_[top : bottom + 1, left : right + 1]
        cost[slots.index("body" if slot == "cloak" else slot)][place] -= 200
        marked[place], cloak[place] = True, slot == "cloak"
    weight = []
    for dy, dx in NEIGHBOURS:
        apart = np.sqrt(((lab - shifted(lab.transpose(2, 0, 1), -dy, -dx).transpose(1, 2, 0)) ** 2).sum(-1))
        weight.append(np.where(ink | shifted(ink, -dy, -dx, False), 0.5, 3.4 * np.exp(-((apart / 20) ** 2)) + 0.35))
    part = np.where(on, settled(cost, on, weight, 60), -1)
    out, order = part.copy(), [painted.FRONT.index(slot) for slot in slots]
    for y, x in np.argwhere(on & ink & ~marked):  # the black between two parts belongs to the one before the other
        near = [(y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)]
        near = [part[q] for q in near if 0 <= q[0] < 64 and 0 <= q[1] < 64 and on[q] and not ink[q]]
        if near:
            out[y, x] = max(near, key=lambda i: order[i])
    for i in range(4):
        pieces, count = label(out == i, np.ones((3, 3)))
        for j in range(1, count + 1):
            piece = pieces == j
            near = out[spread(piece) & ~piece & on]
            if piece.sum() < 5 and not (piece & marked).any() and len(near):
                out[piece] = np.bincount(near).argmax()
    out[cloak & (out == slots.index("body"))] = painted.CLOAK
    return out


def lent(name, loans, kinds=4):
    """parts the picture does not show, or shows wrongly: another set's, in the own colours. loans: ((figure, part, other
    set), ...). Both were painted over one model, so in the figures where both are right a colour of the one lies on a colour
    of the other. Every kind of colour of the other (its plates, its trim, its cloth) gets the own colours that lie there,
    the dark for the dark and the light for the light"""
    _, pictures, parts = painted.sheet(name)
    out = {}
    for key, slot, other in loans:
        _, its_pictures, its_parts = painted.sheet(other)
        pairs = []
        for figure in set(FIGURES) - {loan[0] for loan in loans if loan[1] == slot}:
            pose = FIGURES[figure]
            both = painted.of(parts[pose], slot) & painted.of(its_parts[pose], slot)
            pair = np.concatenate([pictures[pose][both][:, :3], its_pictures[pose][both][:, :3]], 1).astype(float)
            pairs.append(pair[np.minimum(pair[:, :3] @ kit.LUMA, pair[:, 3:] @ kit.LUMA) > painted.DARK])
        own, its = np.hsplit(np.concatenate(pairs), 2)
        space = lambda colour: kit.lab(colour) * (0.35, 1.3, 1.3)
        middles = palette(space(its), kinds)
        kind = lambda colour: ((space(colour)[:, None] - middles[None]) ** 2).sum(-1).argmin(1)
        pose, new = FIGURES[key], its_pictures[FIGURES[key]].astype(float)
        place = painted.of(its_parts[pose], slot) & (new[..., :3] @ kit.LUMA > painted.DARK)
        colour, kind_, learnt = new[place][:, :3], kind(new[place][:, :3]), kind(its)
        for i in range(len(middles)):
            from_ = learnt == i if (learnt == i).sum() > 8 else learnt >= 0
            tones = own[from_][np.argsort(own[from_] @ kit.LUMA)]
            tones = uniform_filter(tones, (max(len(tones) // 12, 3), 0), mode="nearest")
            rank = np.searchsorted(np.sort(its[from_] @ kit.LUMA), colour @ kit.LUMA) / len(tones)
            colour = np.where((kind_ == i)[:, None], tones[(rank * (len(tones) - 1)).round().astype(int)], colour)
        new[place, :3] = colour
        picture, part = out.get(key, (pictures[pose], parts[pose]))
        whole, flat = np.zeros_like(picture), np.full((64, 64), -1)
        for each in painted.FRONT:
            taken, colours = (its_parts[pose], new) if each == slot else (part, picture)
            mine = painted.of(taken, each)
            whole[mine], flat[mine] = colours[mine].clip(0, 255).round(), taken[mine]
        out[key] = whole, flat
    return out


# ------------------------------------------------------------------ the commands
def marks_of(name):
    """{figure: marks} of a set, and what it takes from others, from marks.txt"""
    marks, loans = {}, []
    for line in open(MARKS, encoding="utf-8") if os.path.exists(MARKS) else ():
        words = line.split(";")[0].split()
        if words and words[0] == name:
            figure, *what = mark(" ".join(words[1:]))
            if len(what) == 2:
                loans.append((figure, *what))
            else:
                marks.setdefault(figure, []).append(what)
    return marks, loans


def mark(text):
    """(figure, part, x from, x to, y from, y to), or (figure, part, the other set)"""
    found = re.fullmatch(r"(S|N|RS|RN) (head|body|legs|feet|cloak) (?:(\d+)-(\d+),(\d+)-(\d+)|from (\w+))", text)
    if not found:
        raise SystemExit(f'not a mark: "{text}" (as "S head 27-31,28-35" or "RS body from yalahari")')
    figure, slot, *numbers, other = found.groups()
    return (figure, slot, other) if other else (figure, slot, *map(int, numbers))


def read(path, name, model, new_marks=(), only=tuple(FIGURES)):
    """only: the figures to take from the picture; the others stay as they are in the sheet"""
    for text in new_marks:
        mark(text)
    if new_marks:
        with open(MARKS, "a", encoding="utf-8") as file:
            file.writelines(f"{name} {text}\n" for text in new_marks)
    picture = Image.open(path).convert("RGB")
    (cell, size), (marks, loans) = cells(np.asarray(picture).astype(float)), marks_of(name)
    loose = min(size) > 1.1 * STEP
    if not loose and max(abs(picture.size[0] - WIDTH), abs(picture.size[1] - HEIGHT)) > 4:
        raise SystemExit(f"{path}: {picture.size[0]} x {picture.size[1]}, the model is {WIDTH} x {HEIGHT}")
    target = f"{painted.FOLDER}/{name}.{model}.png"
    out = np.array(Image.open(target)) if os.path.exists(target) else np.zeros((128, 256, 4), np.uint8)
    h, w = cell.shape[0] // 2, cell.shape[1] // 2
    for i, (key, pose) in enumerate(FIGURES.items()):
        if key not in only:
            continue
        area = np.s_[i // 2 * h : (i // 2 + 1) * h, i % 2 * w : (i % 2 + 1) * w]
        if loose:
            figure = as_it_is(cell, area, pose)
        else:
            figure = small(cell, size, corners(model)[pose], area)
            dx, dy = PLACE[model][pose[0], pose[3]]
            figure = shifted(figure.transpose(2, 0, 1), dy, dx).transpose(1, 2, 0)
        place(out, i, figure, cut(figure, pose, model, marks.get(key, ())))
    save(out, target)
    if loans:
        for key, figure in lent(name, loans).items():
            place(out, list(FIGURES).index(key), *figure)
        save(out, target)
    print(target)


def place(sheet, i, picture, part):
    """a figure and its parts into the sheet of a set"""
    sheet[:64, 64 * i : 64 * i + 64] = picture
    for j, colour in enumerate((*painted.PARTS.values(), painted.CLOAK_COLOUR)):
        sheet[64:, 64 * i : 64 * i + 64][part == j] = (*colour, 255)
    sheet[64:, 64 * i : 64 * i + 64][part < 0] = 0


def save(sheet, path):
    Image.fromarray(sheet).save(path, optimize=True)
    painted.sheet.cache_clear()
    painted.figure.cache_clear()


def parts(path, names, zoom=10):
    """a picture to check the parts of sets by"""
    size = 46 * zoom + 14
    out = Image.new("RGB", (4 * size, len(names) * size), (92, 102, 80))
    draw = ImageDraw.Draw(out)
    for row, name in enumerate(names):
        _, pictures, flat = painted.sheet(name)
        for i, pose in enumerate(painted.HOMES):
            left, top = ((18, 18), (18, 18), (12, 2), (12, 8))[i]
            x0, y0, part = i * size + 13, row * size + 12, flat[pose]
            figure = Image.fromarray(pictures[pose]).crop((left, top, left + 46, top + 46)).resize((46 * zoom,) * 2, 0)
            out.paste(figure, (x0, y0), figure)
            for k in range(0, 46, 4):
                draw.text((x0 + k * zoom, y0 - 12), str(left + k), fill="white")
                draw.text((x0 - 13, y0 + k * zoom), str(top + k), fill="white")
            for y, x in np.argwhere(part[top : top + 46, left : left + 46] >= 0):
                mine, (px, py) = part[top + y, left + x], (x0 + x * zoom, y0 + y * zoom)
                a, b = zoom - 2, zoom - 1
                for (dy, dx), line in zip(
                    ((0, 1), (1, 0), (0, -1), (-1, 0)), ((a, 0, a, b), (0, a, b, a), (0, 0, 0, b), (0, 0, b, 0))
                ):
                    q = top + y + dy, left + x + dx
                    if not (0 <= q[0] < 64 and 0 <= q[1] < 64) or part[q] != mine:
                        place = [p + o for p, o in zip((px, py, px, py), line)]
                        draw.line(place, fill=(*painted.PARTS.values(), painted.CLOAK_COLOUR)[mine], width=2)
    out.save(path)
    print(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pb2", help="the folder of appearances_pb2.py")
    parser.add_argument("--jobs", type=int, default=3)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("models").add_argument("folder")
    commands.add_parser("learn")
    command = commands.add_parser("read")
    command.add_argument("picture")
    command.add_argument("set")
    command.add_argument("--model", choices=MODELS, default="plate")
    command.add_argument("--mark", action="append", default=[])
    command.add_argument(
        "--only", nargs="+", choices=FIGURES, default=list(FIGURES), help="these figures of the picture"
    )
    command = commands.add_parser("parts")
    command.add_argument("picture")
    command.add_argument("sets", nargs="+")
    args = parser.parse_args()
    if args.pb2:
        os.environ["PAPERDOLL_PB2"] = os.path.abspath(args.pb2)
    if args.command == "models":
        models(args.folder)
    elif args.command == "learn":
        learn(args.jobs)
    elif args.command == "read":
        read(args.picture, args.set, args.model, args.mark, args.only)
    elif args.command == "parts":
        parts(args.picture, args.sets)


if __name__ == "__main__":
    main()
