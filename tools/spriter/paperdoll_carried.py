# What is carried on the back in the paper doll: weapons and shields, drawn
# from the item's own sprite (see paperdoll_kit.py).
#
# A weapon is carried as the official outfits carry theirs (the Warrior's
# sword, outfit 134 addon 2; the Barbarian's axe, 143 addon 1): along the
# spine, the grip over the shoulder and the blade or the head down the back,
# the body hiding it going east and south (the client draws it behind then).
# Item sprites do not all point the same way (most blades lie from the bottom
# right to the top left, the giant sword from the bottom left to the top
# right, maces and rods stand upright), so each is first turned so that its
# grip (the lower end of its long axis) is up and to the left and its head down
# and to the right, then made the size an outfit carries a thing of its kind
# (long along the spine, not wider than the back), and its grip put where the
# Warrior's hilt is in that frame. The hilt takes 24 places over the 72 frames
# (the bob of the walk, on foot and mounted), so a weapon costs some 24 sprites.
#
# A shield hangs in the middle of the upper back, its place kept from the
# hilt's in each frame (24 sprites too); a weapon goes over it.
import math
import os

import numpy as np
from PIL import Image

from outfit_parts import OnTheBack, shrunk
from paperdoll_kit import icon, words

HERE = os.path.dirname(os.path.abspath(__file__))


class Carried:
    """a layer that is the item's sprite on the back: frame(frame) -> 64 x 64 RGBA"""
    archetype = "carried"

    def __init__(self, sprites, entry, pal=None):
        self.sprites, self.entry = sprites, entry
        self.key = "item_%d" % entry["id"]
        self.item_id, self.name, self.slot = entry["id"], entry["name"], entry["slot"]

    def frame(self, frame):
        raise NotImplementedError


_anchor = {}


def hilt_anchor(sprites):
    """the Warrior's sword (outfit 134, addon 2): where its hilt is in each frame"""
    if "hilt" not in _anchor:
        _anchor["hilt"] = OnTheBack(sprites, 3281, 24)
    return _anchor["hilt"]


def long_axis(alpha):
    """the long axis of a sprite's pixels: (centre, unit vector toward its lower end, length, width)"""
    ys, xs = np.nonzero(alpha)
    points = np.stack([xs + 0.5, ys + 0.5], 1).astype(float)
    centre = points.mean(0)
    values, vectors = np.linalg.eigh((points - centre).T @ (points - centre))
    axis = vectors[:, 1]
    if axis[1] < 0 or (abs(axis[1]) < 1e-6 and axis[0] < 0):
        axis = -axis  # toward the lower end: Tibia draws the grip of a weapon at the bottom of its sprite
    along = (points - centre) @ axis
    across = (points - centre) @ np.array([-axis[1], axis[0]])
    return centre, axis, float(along.max() - along.min() + 1), float(across.max() - across.min() + 1)


# sprites whose grip is at the top (most have it at the bottom): turned half round first
GRIP_AT_TOP = {3264, 10390, 39155}


def handle_angle(alpha):
    """the way a weapon's sprite lies, as the screen angle of its grip end (90 down, 135 down and left, 45 down and
    right, 180 left): the direction of the longest straight run of its pixels (a handle, a blade, a shaft; the long
    axis of all its pixels is fooled by a big head), the grip being the run's lower end"""
    h, w = alpha.shape
    best, best_angle = -1.0, 135
    for (dx, dy), angle, unit in (((1, -1), 135, math.sqrt(2)), ((1, 1), 45, math.sqrt(2)), ((0, 1), 90, 1.0), ((1, 0), 180, 1.0)):
        if dx == 0:
            starts = [(x, 0) for x in range(w)]
        elif dy == 0:
            starts = [(0, y) for y in range(h)]
        elif dy < 0:  # up and right: from the left column and the bottom row
            starts = [(0, y) for y in range(h)] + [(x, h - 1) for x in range(1, w)]
        else:
            starts = [(0, y) for y in range(h)] + [(x, 0) for x in range(1, w)]
        longest = 0
        for x, y in starts:
            run = 0
            while 0 <= x < w and 0 <= y < h:
                run = run + 1 if alpha[y, x] else 0
                longest = max(longest, run)
                x, y = x + dx, y + dy
        if longest * unit > best + 0.5:
            best, best_angle = longest * unit, angle
    return best_angle


def turned(picture):
    """the sprite turned so that its grip is up and to the left and its head down and to the right (the spine of
    a figure seen from the south east). Sprites lying on a diagonal are flipped or turned by right angles, which
    keeps their pixels; the others (upright maces and rods) are turned at four times their size, nearest
    neighbour, and shrunk afterwards"""
    a = np.array(picture)
    alpha = a[..., 3] > 0
    if alpha.sum() < 3:
        return picture, False
    snapped = handle_angle(alpha)
    if snapped in (45, 135, 225, 315):
        # the grip should point up and left (-135 = 225 on the screen)
        if snapped == 135:  # grip down left: flip upside down
            return picture.transpose(Image.FLIP_TOP_BOTTOM), False
        if snapped == 45:  # grip down right: half a turn
            return picture.transpose(Image.ROTATE_180), False
        if snapped == 225:
            return picture, False
        if snapped == 315:  # grip up right: mirror
            return picture.transpose(Image.FLIP_LEFT_RIGHT), False
    # upright or lying sprites (maces, rods, axes standing on their handle): turned by the right multiple of 45
    # degrees, at four times their size, nearest neighbour, and shrunk afterwards (a head off the handle's line
    # tilts the long axis: the handle's own angle is the nearest multiple of 45)
    big = picture.resize((picture.width * 4, picture.height * 4), Image.NEAREST)
    turn = 225 - snapped  # screen degrees, clockwise (y down)
    rotated = big.rotate(-turn, resample=Image.NEAREST, expand=True)
    return rotated, True


def spine_extent(alpha):
    """length along the spine (the diagonal down and right) and width across it of a turned sprite"""
    ys, xs = np.nonzero(alpha)
    along = (xs + ys) / math.sqrt(2)
    across = (xs - ys) / math.sqrt(2)
    return float(along.max() - along.min() + 1), float(across.max() - across.min() + 1)


def kind_of(entry):
    """the kind of weapon, for its size on the back"""
    name, kind = entry["name"], entry.get("weapon", "")
    if words(name, "crossbow", "arbalest", "ballista", "bolter"):
        return "crossbow"
    if words(name, "bow", "sling"):
        return "bow"
    if words(name, "wand"):
        return "wand"
    if words(name, "rod") or kind == "wand":
        return "rod"
    if words(name, "spear", "lance", "halberd", "glaive", "pike", "scythe", "trident", "staff", "javelin", "naginata"):
        return "pole"
    if kind == "distance":  # thrown weapons are out of the catalog: the rest shoot
        return "crossbow"
    if words(name, "dagger", "knife", "dirk", "stiletto", "kris", "sickle", "machete"):
        return "dagger"
    if kind in ("axe", "club") or words(name, "axe", "hatchet", "mace", "hammer", "maul", "club", "flail",
                                        "morning star", "basher", "chopper", "cleaver", "sceptre", "scepter"):
        return "heavy"
    return "blade"


# (length on the screen's diagonal, one-handed / two-handed; widest across the back)
SIZES = {"blade": ((19, 24), 11), "heavy": ((19, 22), 14), "pole": ((23, 24), 9), "dagger": ((14, 15), 8),
         "wand": ((15, 15), 8), "rod": ((17, 18), 9), "bow": ((21, 22), 10), "crossbow": ((18, 19), 13)}


class Weapon(Carried):
    """a weapon on the back, grip over the shoulder, hidden by the body going east and south (the client draws it
    behind)"""
    archetype = "weapon on the back"

    def __init__(self, sprites, entry, pal=None):
        Carried.__init__(self, sprites, entry, pal)
        self.kind = kind_of(entry)
        self.anchor = hilt_anchor(sprites)
        picture = icon(sprites, entry["id"])
        box = picture.getbbox() or (0, 0, picture.width, picture.height)
        picture = picture.crop(box)
        if entry["id"] in GRIP_AT_TOP:
            picture = picture.transpose(Image.ROTATE_180)
        picture, big = turned(picture)
        picture = picture.crop(picture.getbbox())
        side = max(picture.size)
        square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        square.alpha_composite(picture, ((side - picture.width) // 2, (side - picture.height) // 2))
        length, width = spine_extent(np.array(square)[..., 3] > 0)
        lengths, widest = SIZES[self.kind]
        wanted = lengths[1] if entry.get("two_handed") else lengths[0]
        # the length is the side of a diagonal sprite's box: along its axis, that times the square root of two
        scale = min(wanted * math.sqrt(2) / length, widest / width)
        small = shrunk(square, scale) if scale < 0.98 else square
        self.picture = small.crop(small.getbbox())
        a = np.array(self.picture)[..., 3] > 0
        ys, xs = np.nonzero(a)
        k = int(np.argmin(xs + ys))  # the grip's end: the pixel farthest up and left
        self.grip = (int(xs[k]), int(ys[k]))

    def frame(self, frame):
        out = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        at = self.anchor.hilt(frame)
        if at is not None:
            x, y = at[0] - self.grip[0] + 1, at[1] - self.grip[1] + 1
            out.alpha_composite(self.picture, (max(0, x), max(0, y)))
        return np.array(out)


_back = {}


def back_offsets(sprites):
    """from the Warrior's hilt to the middle of the upper back, for each way, on foot and mounted (from the
    fitted body's standing frames: a third of the way from the neck to the pelvis)"""
    if "offsets" not in _back:
        from fit_body import load
        _, joints = load(os.path.join(HERE, "tibia-body.json"))
        anchor = hilt_anchor(sprites)
        offsets = {}
        for way in range(4):
            for mounted in (False, True):
                frame = (way, False, 0, mounted)
                j = joints[frame]
                centre = np.array(j["neck"]) + (np.array(j["pelvis"]) - np.array(j["neck"])) * 0.4
                at = anchor.hilt(frame) or (32, 32)
                offsets[(way, mounted)] = (centre[0] - at[0], centre[1] - at[1])
        _back["offsets"] = offsets
    return _back["offsets"]


class Shield(Carried):
    """a shield on the back: its sprite, smaller, hanging in the middle of the upper back; the body hides most of
    it going east and south"""
    archetype = "shield on the back"
    SIZE = 13

    def __init__(self, sprites, entry, pal=None):
        Carried.__init__(self, sprites, entry, pal)
        picture = icon(sprites, entry["id"])
        box = picture.getbbox() or (0, 0, 32, 32)
        picture = picture.crop(box)
        side = max(picture.size)
        square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        square.alpha_composite(picture, ((side - picture.width) // 2, (side - picture.height) // 2))
        scale = self.SIZE / float(side)
        small = shrunk(square, scale) if scale < 0.98 else square
        self.picture = small.crop(small.getbbox())
        self.anchor = hilt_anchor(sprites)
        self.offsets = back_offsets(sprites)

    def frame(self, frame):
        out = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        at = self.anchor.hilt(frame)
        if at is not None:
            dx, dy = self.offsets[(frame[0], frame[3])]
            x = int(round(at[0] + dx - self.picture.width / 2))
            y = int(round(at[1] + dy - self.picture.height / 2))
            out.alpha_composite(self.picture, (max(0, x), max(0, y)))
        return np.array(out)


def choose(sprites, entry, pal):
    if entry["slot"] == "shield":
        return Shield(sprites, entry, pal)
    return Weapon(sprites, entry, pal)
