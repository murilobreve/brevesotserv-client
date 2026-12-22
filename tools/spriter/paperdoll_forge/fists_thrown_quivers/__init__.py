"""Fist weapons, thrown things and quivers: the frames of what drawn.py reads from fists.py, thrown.py, quivers.py."""

import numpy as np

import paperdoll_wardrobe_kit as kit
from paperdoll_forge import hands
from paperdoll_forge.fists_thrown_quivers.drawn import Grid, stamp, swapped, turned
from paperdoll_forge.fists_thrown_quivers.fists import FIST
from paperdoll_forge.fists_thrown_quivers.quivers import QUIVERS
from paperdoll_forge.fists_thrown_quivers.thrown import FINGERS, THROWN

LOOKS = sorted({**FIST, **THROWN, **QUIVERS})
# the rim of a quiver, seen from behind and from the front, on foot and mounted. From the front it is behind the left
# shoulder, so that the arrows look over it beside the head and not out of the head
RIM = {0: (41, 47), 2: (50, 37)}
RIM_RIDING = {0: (33, 38), 2: (45, 21)}
# seen from behind, its strap runs over the right shoulder: where it leaves the quiver, and how many steps it climbs
STRAP, STRAP_RIDING, STRAP_LONG = (42, 46), (33, 36), 8
STRAP_TONES = ((112, 74, 44), (52, 30, 16))
# going west the right hand is behind the helmet, on foot and mounted
WEST = {False: (38, 35), True: (30, 26)}
REACH = 20  # there a weapon of one hand ends at least this far from the grip, if four pixels are enough for it


def hand(pose, left):
    """the middle of a fist in this pose; going west the right one is behind the helmet and swings against the left
    one, going north only the right one is seen"""
    way, moving, phase, mounted = pose
    far = left and way in (1, 2)
    if way == 3 and not left:
        at, phase = WEST[mounted], phase if mounted else (phase + 4) % 8
    elif way == 3 and not mounted:
        at = (46, 57)
    elif left:
        at = (hands.LEFT_RIDING if mounted else hands.LEFT)[way]
    else:
        at = (hands.RIGHT_RIDING if mounted else hands.RIGHT)[way]
    steps = hands.SWAY if mounted else hands.LEFT_STEPS if far else hands.RIGHT_STEPS
    return np.array(at) + (steps[way][phase] if moving else (0, 0))


def held_out(north):
    """the north drawing with x and y swapped, without the hand and the end behind it, a short one held up to four
    pixels further out"""
    cells = {p: ch for p, ch in swapped(north).cells.items() if p[0] < -1}
    out = min(4, max(0, REACH + min(x for x, _ in cells)))
    return Grid({(x - out, y - out // 4): ch for (x, y), ch in cells.items()})


def quiver(d, pose, on):
    way, _, _, mounted = pose
    seen, east_west = 0 if way in (0, 3) else 2, way in (1, 3)
    trunk = hands.trunk(pose)
    x, y = (RIM_RIDING if mounted else RIM)[seen]
    g = d["back" if seen == 0 else "front"]
    at = np.array((y, x) if east_west else (x, y)) + trunk
    out = np.zeros((64, 64, 4), np.uint8)
    if seen == 0:
        x, y = STRAP_RIDING if mounted else STRAP
        for i in range(STRAP_LONG):
            for side, tone in enumerate(STRAP_TONES):
                q = np.array((y - i, x + i + side) if east_west else (x + i + side, y - i)) + trunk
                if on[q[1], q[0]]:
                    out[q[1], q[0]] = (*tone, 255)
    return stamp(out, swapped(g) if east_west else g, at, d["pal"], on)


def thrown(d, pose, on):
    out, way = np.zeros((64, 64, 4), np.uint8), pose[0]
    if way == 3:  # the right hand is behind the body
        return out
    at = hand(pose, False)
    return stamp(stamp(out, d["at"], at + d["place"][way], d["pal"], on), FINGERS[way], at, {}, on)


def fist(d, pose, on):
    out, way, pal = np.zeros((64, 64, 4), np.uint8), pose[0], d["pal"]
    if way == 0:  # the left hand is behind the body
        return stamp(out, d["N"], hand(pose, False), pal, on)
    if d["E"]:  # a weapon of one hand. Going west it lies behind the body: only what stands beyond the helmet is seen
        if way == 3:
            return stamp(out, held_out(d["N"]), hand(pose, False), pal, np.zeros_like(on))
        return stamp(out, d["E" if way == 1 else "R"], hand(pose, False), pal, on)
    if way == 3:  # and here the right hand is behind it
        return stamp(out, swapped(d["N"]), hand(pose, True), pal, on)
    right = d["R"]
    left = right if d["L"] == "R" else d["L"] or turned(right, d["swap"])
    if d["FOOT"] and not pose[3]:
        left = d["FOOT"]
    if way == 1:
        left, right = swapped(right), swapped(left)
    return stamp(stamp(out, left, hand(pose, True), pal, on), right, hand(pose, False), pal, on)


def frames(look):
    for book, draw in ((FIST, fist), (THROWN, thrown), (QUIVERS, quiver)):
        if look in book:
            return {p: hands.closed(draw(book[look], p, kit.body(p)[..., 3] > 0)) for p in kit.POSES}
