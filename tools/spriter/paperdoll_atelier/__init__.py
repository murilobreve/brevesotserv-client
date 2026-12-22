"""The worn things of the paper doll: helmets, armours, legs, boots. One text file per item (items/, HOW_TO_DRAW.md) -> its
picture in all 72 poses.

Drawn by hand: the standing south and north grids. From the moulds (mould.py), what is under them: arms, legs, feet and
holes, in the item's own tones. East is south and west is north, seen in the diagonal mirror (MEASURES.md, section 1).
The front door is the same as that of the classes of paperdoll_forge: LOOKS, frames(look), faults(look).
"""

import copy
import functools
import glob

import numpy as np

import paperdoll_wardrobe_kit as kit
from paperdoll_atelier import painted, skirts
from paperdoll_atelier.bodies import body, mended
from paperdoll_atelier.boots import boots
from paperdoll_atelier.heads import head
from paperdoll_atelier.item import Item, coloured, darker
from paperdoll_atelier.legs import legs
from paperdoll_atelier.mould import HERE, STANDING, X, Y, beside, crumbs, mould, shift, slid
from paperdoll_wardrobe_kit import spread

DRAW = {"head": head, "body": body, "legs": legs, "feet": boots}
UNKNOWN = (255, 0, 255)  # a character without a colour


@functools.lru_cache(None)
def paths():
    """{look: its file}"""
    out = {}
    for path in sorted(glob.glob(HERE + "/items/*.txt")):
        look = Item(path).look
        if look not in kit.ITEMS or look in out:
            raise ValueError(f"{path}: its name is no item's (or give look:), or another file has that look")
        out[look] = path
    return out


LOOKS = sorted(paths())


def frames(look):
    item = Item(paths()[look])
    return {pose: picture(item, pose) for pose in kit.POSES}


def faults(look):
    """what breaks a rule of HOW_TO_DRAW.md, as sentences"""
    from paperdoll_atelier import rules

    return rules.faults(Item(paths()[look]))


def picture(item, pose):
    """one pose; east and west are the mirror of south and north unless the file draws them itself (one-sided pieces). An
    item with `painted:` is a part of a set that was painted as one picture (painted.py)"""
    if "painted" in item.opt:
        return painted.picture(item, pose)
    way, *step = pose
    drawn = {1: "east", 3: "west"}.get(way)
    if not drawn:
        return finished(item, pose)
    if drawn in item.grid:
        item = copy.copy(item)
        item.grid = {**item.grid, "south" if way == 1 else "north": item.grid[drawn].T}
    return finished(item, (3 - way, *step)).transpose(1, 0, 2).copy()


def finished(item, pose):
    if item.slot == "head" and pose[0] == 0 and pose != STANDING[0]:
        return head_from_behind(item, pose)
    out = inked(item, DRAW[item.slot](item, pose), pose)
    return mended(out, pose) if item.slot == "body" else out


def inked(item, g, pose):
    """characters -> colours, and the closed black outline; it never falls on a face or on a hand"""
    m, (way, moving, _, mounted) = mould(pose), pose
    slot, hair, closed = item.slot, item.opt.get("hair", "hide"), item.opt.get("face", "closed") == "closed"
    if slot == "feet":
        g = rimmed(g)
    drawn, free = g != ".", ~(m["on"] & ~m["ink"])
    if slot == "head":
        ok = ~m["hand"] if closed else free | m["shirt"] | m["hair"]
        if hair != "hide" and (way == 0 or (not closed and hair == "show")):
            ok = ok & ~m["hair"]  # no black bar beside a strap that lies on the hair
    elif slot == "body":
        ok = free | (m["leg"] & (not moving)) | m["foot"]
        if moving and not mounted and item.skirt(way) == "long":
            ok = ok & ~skirts.bell(pose)[2]  # the boot stands clear
    else:
        ok = free | m["foot" if slot == "legs" else "leg"]
    line = spread(drawn) & ~drawn & ok
    if slot == "body":  # no ground through a pinhole
        line |= ~drawn & (beside(drawn) >= 3) & ~m["on"]
    if slot == "feet":  # drawn ink of a boot has no rim of its own
        line &= spread(coloured(g)) | (m["ink"] & ~m["leg"])
    out = np.zeros((64, 64, 4), np.uint8)
    for ch in np.unique(g[drawn]).tolist():
        out[g == ch] = (*item.pal.get(ch, UNKNOWN), 255)
    out[line] = (0, 0, 0, 255)
    if slot == "head" and hair == "hide" and drawn.any():
        # no hair below the nape, no neck or cheek beyond the cheek plate
        dx, dy = shift(pose)
        x, y = X - dx, Y - dy
        if way == 0:
            bare = m["hair"] | (m["face"] & (x < 45) & (y < 44))
        else:
            beyond = (x > 41) | ((x > 39) & (y > 42)) if closed else x > 42
            bare = m["face"] & (y > 38) & (y < 45) & beyond
        out[bare & (out[..., 3] == 0)] = (0, 0, 0, 255)
    if slot == "feet":
        clear_shins(out, coloured(g), pose)
    return out


def rimmed(g):
    """a boot at the edge of the picture: the last column belongs to the black rim, the one before it is in the shade"""
    out = g.copy()
    for y in np.nonzero(coloured(g[:, 63]))[0]:
        out[y, 63] = "#"
        out[y, 62] = darker(g[y, 62], 1) or g[y, 62]
    return out


def clear_shins(picture, leather, pose):
    """the boot's ink never lies on a lit trouser leg: above and left of the cuff leather touches cloth, as CipSoft has it.
    The mould says where the leg is, so it holds for every pair of legs"""
    leg = mould(pose)["leg"]
    inner = np.maximum.accumulate(leather, 0) & np.maximum.accumulate(leather, 1)
    ink = (picture[..., 3] > 0) & ~leather & leg & ~inner
    if pose[1] and not pose[3]:
        ink &= ~skirts.bell(pose)[2]  # but not where a long robe opens: no shin under a hem
    picture[ink] = 0
    picture[crumbs(leg & (picture[..., 3] == 0), 3)] = (0, 0, 0, 255)  # a pixel or two of leg between the boots


def head_from_behind(item, pose):
    """it is the standing picture moved, so that its rim never blinks"""
    home, m, (dx, dy) = STANDING[0], mould(pose), shift(pose)
    standing = inked(item, head(item, home), home)
    out = np.zeros_like(standing)
    ys, xs = np.nonzero(standing[..., 3])
    inside = (ys + dy >= 0) & (xs + dx >= 0) & (ys + dy < 64) & (xs + dx < 64)
    out[ys[inside] + dy, xs[inside] + dx] = standing[ys[inside], xs[inside]]
    # the rim closes where the standing hand was
    hand = slid(slid(mould(home)["hand"], dy), dx, 1)
    out[hand & spread(out[..., :3].any(-1)) & (out[..., 3] == 0)] = (0, 0, 0, 255)
    out[m["hand"]] = 0
    if item.opt.get("hair", "hide") == "hide":
        out[m["hair"] & (out[..., 3] == 0)] = (0, 0, 0, 255)
    return out
