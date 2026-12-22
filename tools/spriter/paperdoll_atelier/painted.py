"""Painted sets: helmet, armour, legs and boots drawn together, as one figure, on a model.

A model is an official outfit in four pictures: standing and riding, seen from the front and from behind (models/). Who
paints over it keeps its pose, so the outfit's own animation fits the painting: a step of CipSoft's is the standing picture
cut into pieces that move by whole pixels (80 to 94 of 100 pixels of a step on foot are found unchanged in the standing
picture, 97 of 100 in the saddle). moves.npz says for every pixel of every pose from which pixel it comes.

painted/<set>.<model>.png is such a painting in the doll's own pixels, 256 x 128: above the four figures (standing south and
north, riding south and north), below the same four with their parts in flat colours. paperdoll_painted.py makes it from the
picture somebody drew; an item takes its part of it with one line in its text file: `painted: <set>`.
"""

import functools
import glob
import os
import re

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, label

import paperdoll_wardrobe_kit as kit
from paperdoll_atelier.mould import HERE, mould, shift, underwear
from paperdoll_wardrobe_kit import spread

FOLDER = HERE + "/painted"
PARTS = {"head": (90, 200, 255), "body": (255, 120, 60), "legs": (120, 255, 90), "feet": (255, 90, 255)}
CLOAK, CLOAK_COLOUR = 4, (
    255,
    220,
    90,
)  # what hangs from the shoulders beside an arm: the armour's, but the arm does not move it
NUMBER = {slot: i for i, slot in enumerate(PARTS)}
# the body itself (hair, skin): painted in flat magenta, it moves with what is round it and belongs to no item
BARE_HEAD, BARE, BARE_COLOURS = 5, 6, ((255, 0, 128), (128, 0, 255))
FRONT = ("legs", "feet", "body", "head")  # the later one lies before the others, and its black line with it
HOMES = [(2, False, 0, False), (0, False, 0, False), (2, False, 0, True), (0, False, 0, True)]
# what a sheet's armour has above the shoulders are the horns, wings and feathers of the helmet it was painted with:
# {home pose: ((up to this x, the last y that is above them), ...)}
SHOULDERS = {
    (2, False, 0, False): ((42, 34), (64, 32)),
    (0, False, 0, False): ((44, 35), (64, 33)),
    (2, False, 0, True): ((27, 18), (41, 20), (64, 17)),
    (0, False, 0, True): ((31, 29), (64, 23)),
}
BLACK = (9, 7, 7)
BARE_LEGS = ("x17",)  # sets whose legs are a loincloth
DARK = 30  # luma: below it a pixel is ink


def home(pose):
    """the painted picture a pose is made from"""
    return (pose[0], False, 0, pose[3])


@functools.lru_cache(None)
def moves(model):
    """{pose: (64 x 64 x 2 moves (x, y), the model's own silhouette)}, where the model stands on the doll"""
    data = np.load(FOLDER + "/moves.npz")
    ways = [tuple(map(int, pose)) for pose in data["poses"]]
    return {
        (way, bool(moving), phase, bool(mounted)): (move.astype(int), on)
        for (way, moving, phase, mounted), move, on in zip(ways, data[model + "_moves"], data[model + "_on"])
    }


@functools.lru_cache(None)
def sheet(name):
    """a painted set: (its model, {home pose: picture}, {home pose: the parts, -1 where there is nothing})"""
    path = glob.glob(f"{FOLDER}/{glob.escape(name)}.*.png")
    if len(path) != 1:
        raise ValueError(f"painted/{name}.<model>.png: {len(path)} files")
    data = np.asarray(Image.open(path[0]).convert("RGBA"))
    pictures, parts = {}, {}
    for i, pose in enumerate(HOMES):
        picture, flat = data[:64, 64 * i : 64 * i + 64].copy(), data[64:, 64 * i : 64 * i + 64]
        part = np.full((64, 64), -1)
        for number, colour in enumerate((*PARTS.values(), CLOAK_COLOUR, *BARE_COLOURS)):
            part[(flat[..., :3] == colour).all(-1) & (flat[..., 3] > 0)] = number
        if ((picture[..., 3] > 0) != (part >= 0)).any():
            raise ValueError(f"{path[0]}: figure {i + 1} and its parts are not the same pixels")
        if re.fullmatch(r"[sx]\d+", name):
            above, begin = np.zeros((64, 64), bool), 0
            for end, bottom in SHOULDERS[pose]:
                above[: bottom + 1, begin : end + 1] = True
                begin = end + 1
            armour = np.isin(part, (NUMBER["body"], CLOAK))
            gone = armour & above
            picture[gone], part[gone] = 0, -1
            picture[armour & ~gone & spread(gone)] = (*BLACK, 255)
            # and a little of the magenta that means bare skin, left on the edge of a hand
            r, g, b = (picture[..., i].astype(int) for i in range(3))
            low = np.minimum(r, b)
            pink = (part >= 0) & (part <= CLOAK) & (low - g > 24) & (g < 0.5 * low) & (abs(r - b) < 0.45 * np.maximum(r, b))
            m = mould(pose)
            if pink.sum() < 0.06 * (part >= 0).sum():
                pink &= spread(m["arm"] | m["hand"], 2)
                picture[pink], part[pink] = 0, -1
        pictures[pose], parts[pose] = picture, part
    return os.path.basename(path[0]).split(".")[1], pictures, parts


def of(part, slot):
    """the pixels of a part"""
    return (part == NUMBER[slot]) | ((part == CLOAK) & (slot == "body"))


# ------------------------------------------------------------------ a figure in a pose
def sources(pose, model, part):
    """for every pixel of the pose the pixel (y, x) of the painting it shows, -1 for none. part: the painting's parts.
    Head and trunk, with all that stands out or hangs from them, are moved whole; arms, legs and boots go with the model
    """
    move, on = moves(model)[pose]
    still, drawn, arm = moves(model)[home(pose)][1], part >= 0, forearms(home(pose))
    whole = of(part, "head") | (part == BARE_HEAD) | (of(part, "body") & (~arm | (part == CLOAK)))
    if model == "robe":  # it sways as one with its model, but not the bag at its belt
        whole = of(part, "head") | (part == BARE_HEAD) | (part == CLOAK)
    yy, xx = np.mgrid[:64, :64]
    y, x = yy - move[..., 1], xx - move[..., 0]
    known = on & (y >= 0) & (y < 64) & (x >= 0) & (x < 64)
    known[known] = drawn[y[known], x[known]]
    armed = known.copy()
    armed[known] = (arm & ~whole & of(part, "body"))[y[known], x[known]]
    known &= ~armed | spread(forearms(pose), 2)  # a piece of sleeve among the legs is no sleeve
    out = np.full((64, 64, 2), -1)
    out[known] = np.stack([y, x], -1)[known]
    # what stands out from the model on a limb (spikes) goes with the point of the silhouette it is nearest to
    moved = {}
    for at in zip(*np.nonzero(on)):
        moved.setdefault((y[at], x[at]), []).append(tuple(move[at]))
    near = distance_transform_edt(~still, return_distances=False, return_indices=True)
    for at in zip(*np.nonzero(drawn & ~still & ~whole)):
        by, bx = near[0][at], near[1][at]
        votes = []
        for reach in range(3):
            ring = range(-reach, reach + 1)
            votes += [
                m_ for j in ring for i in ring if max(abs(i), abs(j)) == reach for m_ in moved.get((by + j, bx + i), [])
            ]
            if len(votes) >= 3:
                break
        if votes:
            dx, dy = max(sorted(set(votes)), key=votes.count)
            put(out, at, dx, dy, lambda old: old[0] < 0)
    # the whole parts lie over the rest, but an arm before the trunk stays there
    dx, dy = np.subtract(shift(pose), shift(home(pose)))
    limb = lambda old: old[0] >= 0 and not whole[tuple(old)] and arm[tuple(old)] and part[tuple(old)] == NUMBER["body"]
    strays = (out[..., 0] >= 0) & whole[out[..., 0], out[..., 1]]
    if model == "robe":  # and what the bag hides is robe
        cloth = (out[..., 0] >= 0) & (part[out[..., 0], out[..., 1]] == NUMBER["body"])
        near = distance_transform_edt(~cloth, return_distances=False, return_indices=True)
        bag = strays & (part[out[..., 0], out[..., 1]] == CLOAK)
        out[bag], strays = out[near[0], near[1]][bag], strays & ~bag
    out[strays] = -1
    for at in zip(*np.nonzero(whole)):
        put(out, at, dx, dy, lambda old: part[at] == NUMBER["head"] or not limb(old))
    behind(out, strays & (out[..., 0] < 0), pose, part)
    return out


@functools.lru_cache(None)
def forearms(pose):
    """what goes with an arm: the pixels nearer to it than to the trunk"""
    m = mould(pose)
    arm = m["arm"] | m["hand"]
    trunk = (m["shirt"] | m["hair"] | m["face"] | m["leg"]) & ~arm
    near = distance_transform_edt(~arm)
    return (near <= 5) & (near <= distance_transform_edt(~trunk))


def put(out, at, dx, dy, free):
    y, x = at[0] + dy, at[1] + dx
    if 0 <= y < 64 and 0 <= x < 64 and free(out[y, x]):
        out[y, x] = at


def behind(out, hole, pose, part):
    """a leg that a cloak hides in the painting comes out behind it in a step: it takes the pixels beside it"""
    m = mould(pose)
    for slot, mask in (("feet", m["foot"]), ("legs", m["leg"])):
        shown = (out[..., 0] >= 0) & of(part[out[..., 0], out[..., 1]], slot)
        mine = hole & spread(mask, 2)
        if mine.any() and shown.any():
            near = distance_transform_edt(~shown, return_distances=False, return_indices=True)
            out[mine] = out[near[0], near[1]][mine]
            hole = hole & ~mine


@functools.lru_cache(400)
def figure(name, pose):
    """the whole set in a pose, over the doll's body: its picture and its parts"""
    model, pictures, parts = sheet(name)
    still, flat = pictures[home(pose)], parts[home(pose)]
    source = sources(pose, model, flat)
    known = source[..., 0] >= 0
    picture, part = np.zeros((64, 64, 4), np.uint8), np.full((64, 64), -1)
    y, x = source[known].T
    picture[known], part[known] = still[y, x], flat[y, x]
    return finished(picture, part, pose, sleeve(name, home(pose)))


@functools.lru_cache(None)
def sleeve(name, pose):
    """how far down the arm the sleeves go, when the painting shows no hands: from there on the arm stays the body's own"""
    bare = {}
    for each, picture in sheet(name)[1].items():
        m, on = mould(each), picture[..., 3] > 0
        bare[each] = (m["arm"] | m["hand"]) & (kit.body(each)[..., 3] > 0) & ~on & on.any()
    most = max(np.bincount(label(mask)[0].ravel())[1:].max(initial=0) for mask in bare.values())
    return np.percentile(mould(pose)["arm_u"][bare[pose]], 15) if most >= 12 and bare[pose].sum() > 5 else np.inf


def finished(picture, part, pose, end=np.inf):
    """the figure grown over what still shows of the bare body, without crumbs, closed by a black line. end: how far down
    the arms it goes"""
    crumbs(picture)
    part[picture[..., 3] == 0] = -1
    m, body = mould(pose), kit.body(pose)[..., 3] > 0
    on = picture[..., 3] > 0
    light = picture[..., :3] @ kit.LUMA
    new = body & ~on & ~((m["arm"] | m["hand"]) & (m["arm_u"] >= end))
    holes, count = label(~(on | body))
    for i in range(1, count + 1):
        if (holes == i).sum() < 4:
            new |= holes == i
    # whose the new pixels are says the body itself, or else the pixel beside them
    near = distance_transform_edt(part < 0, return_distances=False, return_indices=True)
    part = part[near[0], near[1]]
    new &= part < BARE_HEAD  # beside bare skin it is skin too
    whole = on | new
    for mask, slot in ((m["foot"], "feet"), (m["hair"], "head"), (m["arm"] | m["hand"], "body")):
        part[new & mask] = NUMBER[slot]
    rim = whole & (spread(~whole) | edge())
    filled = on & (light >= DARK)
    # ink that is not at the rim any more, and what is new inside, take the colour of their part beside them
    inside = (new | (on & ~filled & spread(new))) & ~rim
    picture[inside | (new & rim), :3] = BLACK
    for number in np.unique(part[inside]):
        if number >= BARE_HEAD:
            continue
        paint = filled & (part == number)
        far, near = distance_transform_edt(~(paint if paint.any() else filled), return_indices=True)
        soft = inside & (part == number) & (far <= 3.2)
        picture[soft, :3] = (picture[near[0], near[1], :3] * 0.72).round()[soft]
    picture[whole, 3] = 255
    light = picture[..., :3] @ kit.LUMA
    line = ~whole & spread(whole & (light > 66))
    picture[line] = (*BLACK, 255)
    return picture, np.where(picture[..., 3] > 0, part, -1)


def edge():
    out = np.zeros((64, 64), bool)
    out[[0, -1]] = out[:, [0, -1]] = True
    return out


def crumbs(picture):
    """loose pieces and single pixels that hang on nothing go"""
    pieces, count = label(picture[..., 3] > 0, np.ones((3, 3)))
    if count > 1:
        size = np.bincount(pieces.ravel())
        size[0] = 0
        picture[(size[pieces] < 14) & (pieces != size.argmax())] = 0
    for _ in range(2):
        on = np.pad(picture[..., 3] > 0, 1).astype(int)
        around = sum(on[1 + j : 65 + j, 1 + i : 65 + i] for j in (-1, 0, 1) for i in (-1, 0, 1)) - 1
        picture[(on[1:-1, 1:-1] > 0) & (around <= 1)] = 0


# ------------------------------------------------------------------ an item's part of it
def layer(name, slot, pose):
    """one part of the set as a layer of its own, with what the parts before it hide of it"""
    picture, part = figure(name, pose)
    mine = of(part, slot)
    out = np.where(mine[..., None], picture, 0).astype(np.uint8)
    m, body = mould(pose), kit.body(pose)[..., 3] > 0
    face = m["hair"] | m["face"]
    under = np.zeros((64, 64), bool)
    if slot == "body":  # the shoulders beside another head
        under = of(part, "head") & body & ~face
    elif slot == "legs":  # hips under another armour, shins behind other boots
        under = (m["leg"] | underwear(pose)) & ~mine & ~of(part, "head")
        if name in BARE_LEGS:
            under &= underwear(pose)
    cloth = mine & (picture[..., :3] @ kit.LUMA >= DARK)
    if under.any() and cloth.any():
        # in the colour of the cloth, not of the trim or the knee plate that happens to lie beside it
        tone = kit.lab(picture[cloth][:, :3].astype(float)) * (0.35, 1, 1)
        kin = (np.sqrt(((tone[:, None] - tone[None]) ** 2).sum(-1)) < 16).mean(1)
        cloth[cloth] = kin >= 0.6 * kin.max()
        near = distance_transform_edt(~cloth, return_distances=False, return_indices=True)
        out[under, :3] = (picture[near[0], near[1], :3][under] * 0.75).round()
        out[under, 3] = 255
    # where a part before it hides its edge, it has a black line there
    before = FRONT[FRONT.index(slot) + 1 :]
    hidden = sum((of(part, other) for other in before), np.zeros((64, 64), bool)) & ~face
    line = hidden & spread(mine | under) & (out[..., 3] == 0)
    out[line] = (*BLACK, 255)
    if slot == "head":  # the outline of hair that it does not cover
        ink = (out[..., 3] > 0) & (out[..., :3] @ kit.LUMA < DARK)
        pieces, _ = label(ink & ~spread((out[..., 3] > 0) & ~ink), np.ones((3, 3)))
        open_ = np.isin(pieces, np.unique(pieces[spread(out[..., 3] == 0)])) & (pieces > 0)
        out[open_] = 0
    if slot != "head":  # what the parts before it leave of a corner, alone in the air
        pieces, _ = label(out[..., 3] > 0, np.ones((3, 3)))
        beside = np.bincount(pieces.ravel()) < 4
        beside[np.unique(pieces[body])] = False
        out[beside[pieces]] = 0
    return out


def picture(item, pose):
    """an item's layer in one of the 72 poses; east is south and west is north, seen in the diagonal mirror.
    `painted: a/b` takes the south from set a and the north from set b, `dyed: item` changes its colours as the item's own
    icon differs from the icon of that other item"""
    way, *step = pose
    front, _, back = item.opt["painted"].partition("/")
    name = back or front if way in (0, 3) else front
    out = layer(name, item.slot, (3 - way, *step)).transpose(1, 0, 2).copy() if way in (1, 3) else layer(name, item.slot, pose)
    return dyed(out, item.look, kit.NAMES[item.opt["dyed"]]) if "dyed" in item.opt else out


def dyed(picture, look, other):
    """a picture of the item `other` in the colours of the item `look`, whose icon is the same drawing in other colours: every
    colour becomes what lies in the one icon where the other has its like, and stays as much lighter or darker as it was"""
    own, its = kit.icon(look).astype(float), kit.icon(other).astype(float)
    both = (own[..., 3] > 0) & (its[..., 3] > 0) & (np.minimum(own[..., :3] @ kit.LUMA, its[..., :3] @ kit.LUMA) > DARK)
    own, its = own[both][:, :3], its[both][:, :3]
    paint = picture[..., 3] > 0
    colours, number = np.unique(picture[paint][:, :3], axis=0, return_inverse=True)
    apart = (((kit.lab(colours)[:, None] - kit.lab(its)[None]) * (0.35, 1, 1)) ** 2).sum(-1)
    near = np.exp(-(apart - apart.min(1, keepdims=True)) / 60)
    near /= near.sum(1, keepdims=True)
    lighter = np.minimum((colours @ kit.LUMA) / (near @ its @ kit.LUMA), 2.2)
    out = picture.copy()
    out[paint, :3] = (near @ own * lighter[:, None]).clip(0, 255).round()[number.ravel()]
    return out
