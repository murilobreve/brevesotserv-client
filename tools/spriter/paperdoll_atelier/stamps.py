"""boots.txt, read: every foot of the 26 poses as a stamp, a boot in the characters of three materials (foot 1..6, shaft
a..f, cuff g..l), and where the knee caps lie. The drawn boots are carried by the same stamps: MOVES says how."""

import functools

import numpy as np

from paperdoll_atelier.item import empty, moved
from paperdoll_atelier.mould import HERE, X, Y, pose_name
from paperdoll_wardrobe_kit import spread

# stamp -> which boot of the standing drawing it is (left, right), and how far its toe has moved
MOVES = {
    # going south
    **{"L": ("L", 0, 0), "P": ("L", 0, 0), "L3": ("L", 1, -3), "L4": ("L", 1, -3), "L5": ("L", 0, -3)},
    **{"L6": ("L", -2, -2), "L7": ("L", -2, -1)},
    **{"R": ("R", 0, 0), "R1": ("R", -1, -6), "R2": ("R", -2, -5), "R3": ("R", -1, -1), "M": ("R", -7, -20)},
    # going north
    **{"A": ("L", 0, 0), "B": ("L", 0, 0), "B1": ("L", 0, 0), "B2": ("L", 0, -2), "B3": ("L", -1, -4)},
    **{"B4": ("L", 0, -5), "B5": ("L", -1, -4), "B6": ("L", -2, -3)},
    **{"C": ("R", 0, 0), "C5": ("R", -2, -2), "C6": ("R", -2, -4), "C7": ("R", -1, -9)},
    **{"W": ("R", -8, -15), "W2": ("R", -8, -13)},
}
# the stamps of the standing boots
STANDING_BOOTS = {(2, "L"): "L", (2, "R"): "R", (0, "L"): "A", (0, "R"): "C"}
# the foot that is kicked back: right edge, first row and width of the upright strip the boot becomes; the shin lies
# towards it (the official outfits 128 and 134)
KICKED = {"N0": (62, 51, 4), "N1": (62, 52, 4), "N7": (61, 47, 4)}
# the same for the boot seen from behind on a mount
RIDERS = {"W": (55, 41, 5), "W2": (55, 43, 5)}


@functools.lru_cache(None)
def book():
    """({stamp: its grid}, {pose: [(stamp, dx, dy)], the later ones in front}, {pose: [corner (x, y) of a knee cap]})"""
    stamps, poses, knees, now = {}, {}, {}, None
    for line in open(HERE + "/boots.txt", encoding="utf-8"):
        line = line.rstrip()
        if not line or line[0] == ";":
            continue
        if line.startswith("stamp"):
            name, left = line[6:].split(":")
            now = stamps[name] = empty()
        elif line.startswith("knees"):
            pose, places = line[6:].split("=")
            knees[pose.strip()] = [tuple(map(int, place.split(","))) for place in places.split()]
        elif "=" in line:
            pose, places = line.split("=")
            places = [(place + ",0,0").split(",")[:3] for place in places.split()]
            poses[pose.strip()] = [(name, int(dx), int(dy)) for name, dx, dy in places]
        else:
            for x, ch in enumerate(line[3:], int(left)):
                now[int(line[:2]), x] = ch
    return stamps, poses, knees


def standing_boot(way, side):
    return book()[0][STANDING_BOOTS[way, side]]


@functools.lru_cache(None)
def mould_boots(pose):
    """both boots of a pose as one grid of stamps, black where the front one covers the other"""
    stamps, poses, _ = book()
    out = empty()
    for name, dx, dy in poses[pose_name(pose)]:
        boot = moved(stamps[name], dx, dy)
        on = boot != "."
        out[spread(on) & ~on & (out != ".")] = "#"
        out[on] = boot[on]
    return out


def boots_of(pose):
    """the pixels where the drawn boots lie in a step, without their shafts"""
    out, way, name = np.zeros((64, 64), bool), pose[0], pose_name(pose)
    for stamp, dx, dy in book()[1][name]:
        side, x, y = MOVES[stamp]
        if side == "R" and name in KICKED:
            right, top, width = KICKED[name]
            out |= (X <= right) & (X > right - width) & (Y >= top) & (Y < top + 7)
        else:
            out |= moved(np.where(Y > 56, standing_boot(way, side), "."), x + dx, y + dy) != "."
    return out
