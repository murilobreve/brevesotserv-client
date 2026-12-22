"""The laws of HOW_TO_DRAW.md that can be measured, on the standing pictures of a worn item. A remark is a reason to look
again, not always a fault: horns, white furs and scale mail break some of them on purpose."""

import numpy as np

import paperdoll_atelier as atelier
import paperdoll_wardrobe_kit as kit
from paperdoll_atelier.item import LETTERS, coloured
from paperdoll_atelier.mould import STANDING, X, Y, mould
from paperdoll_wardrobe_kit import spread

SOUTH, NORTH = STANDING[2], STANDING[0]
EYES = ((41, 36), (41, 40))  # (y, x) in an open helmet
# the outlines of the official helmets (268, 145, 1210), first and last x of every row (HELMETS.md)
BALL = {
    "south": {31: (34, 40), 32: (33, 41), 33: (32, 42), 34: (32, 43), 45: (37, 41)},
    "north": {31: (35, 41), 32: (33, 43), 33: (32, 43), 34: (32, 44), 43: (36, 39)},
}
MOST_LONE = {"head": 26, "body": 34, "legs": 45, "feet": 60}  # percent of pixels without a neighbour of their colour
MOST_ISOLATED = {"head": 4, "body": 5, "legs": 4, "feet": 3}
SINGLE = 900  # a single colour: it may stand alone


def faults(item):
    out = [*item.warn, *materials(item)]
    pictures = {pose: atelier.picture(item, pose) for pose in kit.POSES}
    if "painted" in item.opt:  # the other laws are for grids of signs; the parts of a set share their lines
        return [*out, *outline(pictures, 24)]
    out += outline(pictures)
    out += {"head": helmet, "body": armour}.get(item.slot, lambda *_: [])(item, pictures)
    out += light(pictures[SOUTH])
    out += icon_likeness(item, pictures)
    for name, pose in (("south", SOUTH), ("north", NORTH)):
        out += [f"{name}: {remark}" for remark in clusters(item, pose, pictures[pose])]
    return out


def materials(item):
    for letter, tones in item.ramps.items():
        light_ = [float(kit.lab(colour)[0]) for colour in tones]
        steps = np.diff(light_)
        if not 4 <= len(tones) <= 6:
            yield f"material {letter}: {len(tones)} tones, use 5 or 6"
        if (steps < 0).any():
            yield f"material {letter}: tones must go from dark to light"
        elif (steps < 3).any() or (steps[:-1] > 19).any():
            yield f"material {letter}: steps of light {', '.join(str(round(s)) for s in steps)} (good: 5 to 16)"
        if light_[0] > 16:
            yield f"material {letter}: tone 1 is the crease line, make it darker (L {light_[0]:.0f}, good 3 to 12)"


def outline(pictures, most=1):
    """most: so many pixels of the edge may be light"""
    for pose, picture in pictures.items():
        on = picture[..., 3] > 0
        around = np.pad(on | (kit.body(pose)[..., 3] > 0), 1, constant_values=True)
        inside = around[:-2, 1:-1] & around[2:, 1:-1] & around[1:-1, :-2] & around[1:-1, 2:]
        open_ = on & ~inside & (picture[..., :3] @ kit.LUMA > 26)
        if open_.sum() > most:
            y, x = np.argwhere(open_)[0]
            yield f"the outline is open in pose {pose} at ({x}, {y})"
            return


def helmet(item, pictures):
    m, drawn = mould(SOUTH), atelier.head(item, SOUTH) != "."
    seen = (m["face"] & (Y >= 39) & ~drawn).sum()
    if item.opt.get("face", "closed") == "open":
        if seen < 9 or any(drawn[eye] for eye in EYES):
            yield f"an open helmet: the face must show, eyes at (36, 41) and (40, 41); {seen} skin pixels are seen"
    elif seen > 2 and item.opt.get("hair", "hide") == "hide":
        yield f"a closed helmet: {seen} pixels of the face show (face: open?)"
    if (m["hand"] & drawn).sum() > 2:
        yield "covers a hand"
    if item.opt.get("hair", "hide") != "hide":
        return
    for name, pose in (("south", SOUTH), ("north", NORTH)):
        on, ball = pictures[pose][..., 3] > 0, BALL[name]
        thin = sum(max(0, ball[y][1] - ball[y][0] + 1 - int(on[y].sum())) for y in range(31, 35))
        low = int(on[max(ball) + 1 :].sum())
        if thin > 3:
            yield f"{name}: the crown is too thin by {thin} pixels: a bullet, not a ball"
        if low > 6:
            yield f"{name}: {low} pixels hang below the ball"


def armour(item, pictures):
    for name, pose in (("south", SOUTH), ("north", NORTH)):
        m, g = mould(pose), item.grid.get(name)
        if g is None:
            yield f"no {name} grid"
            continue
        drawn = g != "."
        if (drawn & m["hand"]).sum() > 1 and "gloves" not in item.opt:
            yield f"{name}: covers the hand"
        if name == "south" and (drawn & m["face"] & (Y < 43)).sum() > 1:
            yield "south: covers the face"
        if name == "south" and (drawn & (Y < 38) & (X < 43) & (X > 33)).any():
            yield "south: goes over the hair"


def light(picture):
    colours = picture[picture[..., 3] > 0][:, :3].astype(float)
    mean = (colours @ kit.LUMA).mean()
    if not 40 <= mean <= 105:
        yield f"mean light {mean:.0f} (officials 45 to 90; white things to 105)"
    lit = colours[colours @ kit.LUMA > 26]
    saturation = ((lit.max(1) - lit.min(1)) / np.maximum(lit.max(1), 1)).mean()
    if saturation > 0.72:
        yield f"saturation {saturation:.2f} (officials .24 to .56, vivid icons to .7)"


def icon_likeness(item, pictures):
    """lone pixels, and how far the colours are from the icon's, by quantiles in CIELAB"""
    lit = lambda a: (a[..., 3] > 0) & (a[..., :3] @ kit.LUMA > 26)
    icon, places = kit.icon(item.look), np.linspace(0.1, 0.9, 9)
    icon = np.quantile(kit.lab(icon[lit(icon)][:, :3]), places, 0)
    lone, far = [], []
    for pose in (SOUTH, NORTH):
        picture = pictures[pose]
        on, colours, near = lit(picture), kit.lab(picture[..., :3]), np.zeros((64, 64), int)
        for axis in (0, 1):
            for k in (1, -1):
                same = np.linalg.norm(colours - np.roll(colours, k, axis), axis=-1) < 9
                near += on & np.roll(on, k, axis) & same
        lone.append((near[on] == 0).mean() * 100)
        far.append(np.abs(np.quantile(colours[on], places, 0) - icon).mean())
    if np.median(lone) > MOST_LONE[item.slot] and not {"scales", "weave"} & set(item.opt):
        yield f"{np.median(lone):.0f}% lone pixels: join them into patches"
    if np.median(far) > 14:
        yield f"colours far from the icon's ({np.median(far):.0f}, good under 10)"


def clusters(item, pose, picture):
    """the three signs of a fake: too much black inside, a round spot of the lightest tone, dust"""
    on = picture[..., 3] > 0
    inner = on & ~spread(~np.pad(on, 1))[1:-1, 1:-1]
    black = (picture[..., :3].max(-1) < 14) & inner
    if inner.any() and black.sum() > 0.22 * inner.sum():
        yield "over 22% of the inside is black (good under 18): seams in tone 1 of their own colour"
    g = atelier.DRAW[item.slot](item, pose)
    lightest = np.isin(g, [LETTERS[letter][len(tones) - 1] for letter, tones in item.ramps.items()])
    egg = [(x, y) for y in range(61) for x in range(61) if lightest[y : y + 3, x : x + 3].all()]
    if egg:
        yield f"an egg: 3 x 3 of the lightest tone at {egg[0]}; use hard planes, 3 to 5 pixels of it"
    if {"scales", "weave"} & set(item.opt):
        return
    # numbers that are one apart for neighbouring tones of one material
    number = {ch: 20 * k + t for k, tones in enumerate(LETTERS.values(), 1) for t, ch in enumerate(tones)}
    code = np.zeros((64, 64))
    for y, x in np.argwhere(coloured(g)):
        code[y, x] = number.get(g[y, x], SINGLE)
    alone = (code > 0) & (code < SINGLE) & inner
    for move in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1)):  # a line that follows the lean is no dust
        alone &= abs(code - np.roll(code, move, (0, 1))) > 1
    if alone.sum() > MOST_ISOLATED[item.slot]:
        places = " ".join(f"({x}, {y})" for y, x in np.argwhere(alone)[:6])
        yield f"{alone.sum()} isolated pixels, join or drop them: {places}"
