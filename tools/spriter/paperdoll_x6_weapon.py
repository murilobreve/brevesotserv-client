# Paper doll x6 "inhand": what ONE HAND holds (swords, sabres, daggers, axes, hammers, clubs, staves, spears,
# scythes, wands and rods), on paperdoll_x6_card.
#
# The weapon is held in the right hand, forward and raised (WEAPON_POSE: its axis from the grip to the head in the
# body's space). Tibia's view then draws it, as the official outfits that hold one do (the Champion 633, the Royal
# Costume 1457, the Dragon Knight 1444): going south it points down and left, in front of the body; going east it
# lies along the hip, pointing ahead; going north it stands up at the right of the body; going west the body is in
# front of it and only its point shows past the head. Along its axis the view shortens it; across, it keeps its
# width (the flat of a blade is turned to the viewer).
#
#   make_weapon(sprites, entry, family) -> Weapon (.frame(f), .on_top, .archetype)
import math

import numpy as np

from paperdoll_x6_card import Held, draw_card, fitted, outlined, project

# ------------------------------------------------------------------ the poses (the body's space)
# axis: grip -> head (right, forward, up); scale: icon pixels -> screen pixels across the weapon;
# hand: whose wrist holds it. (0.6, 1.0, 0.6): forward, out to the right and raised; going south it points
# left and down at a third of a turn (the owner's references), going east it stays above the frame's foot
WEAPON_POSE = {
    "sword": dict(axis=(0.6, 1.0, 0.6), scale=0.60, hand="r"),
    "sabre": dict(axis=(0.6, 1.0, 0.6), scale=0.60, hand="r"),
    "dagger": dict(axis=(0.6, 1.0, 0.6), scale=0.55, hand="r"),
    "axe": dict(axis=(0.6, 1.0, 0.6), scale=0.60, hand="r"),
    "hammer": dict(axis=(0.6, 1.0, 0.6), scale=0.60, hand="r"),
    "club": dict(axis=(0.6, 1.0, 0.6), scale=0.60, hand="r"),
    "scythe": dict(axis=(0.6, 1.0, 0.6), scale=0.62, hand="r"),
    "staff": dict(axis=(0.6, 1.0, 0.6), scale=0.62, hand="r"),
    "spear": dict(axis=(0.6, 1.0, 0.6), scale=0.62, hand="r"),
    "wand": dict(axis=(0.6, 1.0, 0.6), scale=0.58, hand="r"),
}
REACH = 2.0  # pixels from the wrist to the middle of the fist
# the arm that holds is bent, not hanging as the bare body's: the fist's place from there, on the screen, each way
# (going south off the chin, going east up from the knee to the hip)
NUDGE = {0: (0.0, 0.0), 1: (-1.0, -6.0), 2: (-1.0, 2.0), 3: (0.0, 0.0)}
# which ways a thing in each hand is drawn over the body: the right hand is the near one going south and east,
# the left going south and west; the other ways the body is in front of it
ON_TOP = {"r": {0: False, 1: True, 2: True, 3: False}, "l": {0: False, 1: False, 2: True, 3: True}}


# ------------------------------------------------------------------ a weapon's icon, grip and head
def weapon_icon(sprites, entry):
    """the item's own icon (untouched), its grip point and the unit vector from the grip to the head, in icon
    pixels. The grip's end is where paperdoll_carried.handle_angle finds it: the lower end of the longest straight
    run of pixels (a handle, a blade, a shaft), which a big head does not fool as the long axis of all pixels does"""
    from paperdoll_carried import GRIP_AT_TOP, handle_angle
    from paperdoll_kit import icon
    rgba = np.array(icon(sprites, entry["id"]).convert("RGBA"))
    alpha = rgba[..., 3] > 0
    angle = math.radians(handle_angle(alpha))  # the screen angle of the grip's end (90: down)
    axis = -np.array([math.cos(angle), math.sin(angle)])
    if entry["id"] in GRIP_AT_TOP:
        axis = -axis
    ys, xs = np.nonzero(alpha)
    points = np.stack([xs + 0.5, ys + 0.5], 1)
    along = points @ axis
    low, high = along.min(), along.max()
    # the handle's own line: the middle of the pixels of the weapon's lower third
    handle = points[along <= low + (high - low) * 0.3]
    across = np.array([-axis[1], axis[0]])
    line = float(np.median(handle @ across))
    grip = axis * (low + (high - low) * 0.12) + across * line  # a hand's width from the pommel
    return rgba, grip, axis, float(high - low + 1)


class Weapon(Held):
    def __init__(self, sprites, entry, family, body_json=None):
        super().__init__(sprites, entry, body_json)
        self.family = family
        self.pose = WEAPON_POSE[family]
        self.archetype = "inhand " + family
        self.icon, self.grip, self.axis, self.length = weapon_icon(sprites, entry)
        self.on_top = dict(ON_TOP[self.pose["hand"]])

    def draw(self, frame):
        way = frame[0]
        pose = self.pose
        axis3 = np.array(pose["axis"], float)
        axis3 = axis3 / np.linalg.norm(axis3)
        on_screen = project(axis3, way)  # a unit of the weapon's length on the screen
        length = float(np.linalg.norm(on_screen))
        direction = on_screen / max(length, 1e-6)
        scale = pose["scale"]
        # along the weapon the view shortens it; across it (its flat) it keeps its width
        u = direction * scale * length
        v = np.array([-direction[1], direction[0]]) * scale
        # the icon's own frame: its axis (grip -> head) and its normal; icon x and icon y on the screen
        a = self.axis
        n = np.array([-a[1], a[0]])
        across = u * a[0] + v * n[0]
        along = u * a[1] + v * n[1]
        # the fist is past the wrist, along the forearm
        wrist, elbow = self.joint(frame, pose["hand"] + "_wrist"), self.joint(frame, pose["hand"] + "_elbow")
        arm = wrist - elbow
        fist = wrist + arm / max(float(np.linalg.norm(arm)), 1e-6) * REACH
        anchor = np.round(fist + np.array(NUDGE[way])) + 0.5
        anchor = fitted(anchor, self.icon, self.grip, across, along)
        return outlined(draw_card(self.icon, self.grip, across, along, anchor))


def make_weapon(sprites, entry, family, body_json=None):
    if family not in WEAPON_POSE:
        return None
    return Weapon(sprites, entry, family, body_json)
