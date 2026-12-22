"""Wands, rods and staves: one door to the two books of drawings, rods_art.py (read by rods.py) and wands.txt (read by
families.py).

A picture stands on an 80 x 80 canvas whose middle is the middle of the fist; the shaft's light pixel lies one left of it
in both books.
"""

import numpy as np

import paperdoll_wardrobe_kit as kit
from paperdoll_forge import hands, loose
from paperdoll_forge.wands import families, rods
from paperdoll_forge.wands.rods_art import ART

MIDDLE = 40
LOOKS = sorted({*ART, *families.OF})
SADDLE = (2, 1)  # going north on a mount the grip lies this far from the fist: beside the crown, not out of it
# going west the grip is behind the helmet, on foot and mounted: only what stands beyond the helmet is seen
WEST = {False: (38, 35), True: (30, 26)}
REACH = 22  # there every head stands at least this far from the grip, if four pixels are enough for it


def west(north):
    """x and y swapped, as in CipSoft's own outfits; the end behind the fist would come out at the neck and is left out.
    A short one is held up to four pixels further out, along its own slope: its head has to show beside a pointed hat
    too"""
    a = north.transpose(1, 0, 2).copy()
    a[:, MIDDLE + 2 :] = 0
    return held_out(a)


def held_out(west):
    out = min(4, max(0, REACH - (MIDDLE - int(np.nonzero(west[..., 3])[1].min()))))
    return np.roll(west, (-(out // 4), -out), (0, 1))


def hand(pose):
    """the middle of the fist that holds it"""
    way, moving, phase, mounted = pose
    if way == 3:  # the far arm swings against the near one, as in the official outfits 335 and 1331
        steps = hands.SWAY[3][phase] if mounted else hands.RIGHT_STEPS[3][(phase + 4) % 8]
        return np.array(WEST[mounted]) + (steps if moving else (0, 0))
    return hands.right_hand(pose) + (SADDLE if way == 0 and mounted else (0, 0))


def frames(look):
    pictures = {w: rods.picture(ART[look], w) if look in ART else families.drawn(look, w) for w in range(3)}
    pictures[3] = west(pictures[0])
    out = {}
    for pose in kit.POSES:
        way, at = pose[0], hand(pose)
        picture = hands.paste(pictures[way], at)
        if way in (1, 2):  # going north and west the body lies over it
            picture = hands.fist(picture, at, way, kit.body(pose)[..., 3] > 0, foot=way == 1)
        out[pose] = hands.closed(picture)
    uncut = held_out(pictures[0].transpose(1, 0, 2))
    for mounted in (False, True):  # going west without the crumbs that the man would leave of it
        out |= loose.whole_walk(out.get, hand, hands.paste(uncut, hand((3, False, 0, mounted))), mounted)
    return out
