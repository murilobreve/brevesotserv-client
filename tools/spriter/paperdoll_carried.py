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

from outfit_parts import OnTheBack, frame_of, shrunk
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
        square = canonical(sprites, entry)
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


def canonical(sprites, entry):
    """the item's sprite turned grip up and left, head down and right, on a square"""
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
    return square


def fitted(square, along, across):
    """a turned sprite made the size an outfit carries it: `along` pixels on the screen's diagonal, at most
    `across` wide"""
    length, width = spine_extent(np.array(square)[..., 3] > 0)
    scale = min(along * math.sqrt(2) / length, across / width)
    small = shrunk(square, scale) if scale < 0.98 else square
    return small.crop(small.getbbox())


_barbarian = {}


def axe_anchor(sprites, frame):
    """the top left of the Barbarian's axe (outfit 143, addon 1) in a frame: an axe or a club is carried head up
    over the shoulder, handle down the back (24 places over the 72 frames, as the Warrior's hilt)"""
    key = (frame[0], frame[1], frame[2], frame[3])
    if key not in _barbarian:
        a = np.array(frame_of(sprites, 143, frame, addon=1))[..., 3] > 0
        if a.any():
            ys, xs = np.nonzero(a)
            _barbarian[key] = (int(xs.min()), int(ys.min()))
        else:
            _barbarian[key] = None
    return _barbarian[key]


class HeavyWeapon(Carried):
    """an axe, a club, a hammer: head up over the shoulder and handle down the back, as the Barbarian carries his
    axe (outfit 143, addon 1); hidden by the body going east and south but for the head"""
    archetype = "weapon on the back, head up"

    def __init__(self, sprites, entry, pal=None):
        Carried.__init__(self, sprites, entry, pal)
        self.kind = "heavy"
        square = canonical(sprites, entry).transpose(Image.ROTATE_180)  # head up and left
        along = 22 if entry.get("two_handed") else 19
        self.picture = fitted(square, along, 16)

    def frame(self, frame):
        out = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        at = axe_anchor(self.sprites, frame)
        if at is None:
            at = hilt_anchor(self.sprites).hilt(frame)
        if at is not None:
            out.alpha_composite(self.picture, (max(0, at[0] - 1), max(0, at[1] - 1)))
        return np.array(out)


class SlungBow(Carried):
    """a bow or a crossbow slung across the back, from the shoulder to the other hip (across the spine, where a
    sword lies along it), its middle on the upper back"""
    archetype = "bow across the back"

    def __init__(self, sprites, entry, pal=None):
        Carried.__init__(self, sprites, entry, pal)
        self.kind = kind_of(entry)
        square = canonical(sprites, entry)
        if self.kind == "crossbow":
            self.picture = fitted(square, 20, 17)  # a crossbow: its stock down the spine, its bow across it
        else:
            self.picture = fitted(square, 24, 12).transpose(Image.ROTATE_90)  # a bow along the other diagonal
        self.anchor = hilt_anchor(sprites)
        self.offsets = back_offsets(sprites)

    def frame(self, frame):
        out = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        at = self.anchor.hilt(frame)
        if at is not None:
            dx, dy = self.offsets[(frame[0], frame[3])]
            x = int(round(at[0] + dx - self.picture.width / 2))
            y = int(round(at[1] + dy - self.picture.height / 2 - 1))
            out.alpha_composite(self.picture, (max(0, x), max(0, y)))
        return np.array(out)


_back = {}


def back_offsets(sprites):
    """from the Warrior's hilt to the middle of the upper back, for each way, on foot and mounted (from the
    fitted body's standing frames: a third of the way from the neck to the pelvis)"""
    if "offsets" not in _back:
        _, joints = body()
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


_body = {}


def body():
    """the fitted body: (radii, {frame: joints})"""
    if "body" not in _body:
        from fit_body import load
        _body["body"] = load(os.path.join(HERE, "tibia-body.json"))
    return _body["body"]


_front = {}


def in_front_of(side, frame, after):
    """the pixels of the body drawn in front of something held on one arm: every shape of the puppet after that
    arm's `after` shape (its forearm or its hand) in the puppet's order, back to front"""
    key = (side, after, frame)
    if key not in _front:
        from body_puppet import rasterize, shapes
        radii, joints = body()
        items = shapes(joints[frame], radii, frame[0])
        names = [item[0] for item in items]
        cut = names.index("%s_%s" % (side, after))
        _front[key] = rasterize(items[cut + 1:]) > 0 if cut + 1 < len(items) else np.zeros((64, 64), bool)
    return _front[key]


def pointing(square, angle):
    """a sprite turned grip up and left / head down and right (head at 45 degrees on the screen, y down) turned
    again so that its head points at `angle` (snapped to 45 degrees)"""
    turn = (round((angle - 45) / 45.0) * 45) % 360
    if turn == 0:
        return square
    if turn % 90 == 0:
        return square.rotate(-turn, expand=True)  # right angles keep every pixel
    big = square.resize((square.width * 4, square.height * 4), Image.NEAREST)
    return big.rotate(-turn, resample=Image.NEAREST, expand=True)


class Held(Carried):
    """a thing held in a hand or worn on a forearm, at that arm's fitted joints in every frame (72 places: the arm
    swings), the body that is in front of it cut away, so the client draws it on top in every way (on_top)"""
    side, after = "r", "hand"

    def place(self, frame):
        """(picture, its top left) in one frame"""
        raise NotImplementedError

    def frame(self, frame):
        out = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        placed = self.place(frame)
        if placed is not None:
            picture, (x, y) = placed
            out.alpha_composite(picture, (max(0, x), max(0, y)))
        a = np.array(out)
        a[in_front_of(self.side, frame, self.after)] = 0
        return a


class InHand(Held):
    """a wand or a rod in the hand (as the Mage holds his, outfit 130, addon 1): it swings with the arm"""
    archetype = "in the hand"
    side, after = "r", "hand"
    HOLD = {0: 225, 1: 315, 2: 135, 3: 45}  # the way its head points, by way (screen degrees, y down)

    def __init__(self, sprites, entry, pal=None):
        Carried.__init__(self, sprites, entry, pal)
        self.kind = kind_of(entry)
        self.square = fitted(canonical(sprites, entry), 13 if self.kind == "wand" else 15, 7)
        self.turns = {}

    def place(self, frame):
        _, joints = body()
        j = joints[frame]
        wrist, elbow = np.array(j[self.side + "_wrist"]), np.array(j[self.side + "_elbow"])
        # held as the Mage holds his (outfit 130, addon 1): out and down facing south and west, raised facing east
        # and north; on a mount along the raised forearm
        if frame[3]:
            d = wrist - elbow
            angle = math.degrees(math.atan2(d[1], d[0]))
        else:
            angle = self.HOLD[frame[0]]
            d = np.array([math.cos(math.radians(angle)), math.sin(math.radians(angle))])
        # the nearest diagonal: a small sprite turned by right angles keeps every pixel (a turn by 45 degrees would
        # lose a thin wand when it is shrunk again)
        snapped = (round((angle - 45) / 90.0) * 90 + 45) % 360
        if snapped not in self.turns:
            picture = self.square.rotate(-((snapped - 45) % 360), expand=True)
            picture = picture.crop(picture.getbbox())
            a = np.array(picture)[..., 3] > 0
            ys, xs = np.nonzero(a)
            u = np.array([math.cos(math.radians(snapped)), math.sin(math.radians(snapped))])
            k = int(np.argmin(xs * u[0] + ys * u[1]))  # the grip: the end opposite the head
            self.turns[snapped] = (picture, (int(xs[k]), int(ys[k])))
        picture, grip = self.turns[snapped]
        # the grip a pixel inside the fist, so the hand drawn over it holds it
        x = int(round(wrist[0] - grip[0] - 0.5 - d[0] / max(1e-6, np.linalg.norm(d)) * 0.5))
        y = int(round(wrist[1] - grip[1] - 0.5 - d[1] / max(1e-6, np.linalg.norm(d)) * 0.5))
        return picture, (x, y)


def shrunk_to(picture, size):
    """a sprite turned at four times its size brought back to about `size` pixels"""
    box = picture.getbbox()
    picture = picture.crop(box) if box else picture
    scale = size / float(max(picture.size))
    return shrunk(picture, scale) if scale < 0.98 else picture


class OnTheArm(Held):
    """a shield on the forearm, the way the official outfits hold theirs (outfit 268, addon 2): in front of the
    body where that arm is the near one, behind it where it is the far one"""
    archetype = "shield on the arm"
    side, after = "l", "hand"
    SIZE = 12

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

    def place(self, frame):
        _, joints = body()
        j = joints[frame]
        wrist, elbow = np.array(j[self.side + "_wrist"]), np.array(j[self.side + "_elbow"])
        centre = elbow + (wrist - elbow) * 0.6
        return self.picture, (int(round(centre[0] - self.picture.width / 2)), int(round(centre[1] - self.picture.height / 2)))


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


BEHIND = {0: True, 1: False, 2: False, 3: True}  # on the back: drawn over the body facing north and west only
EVERYWHERE = {0: True, 1: True, 2: True, 3: True}  # held: the body in front of it is cut away in the layer


def choose(sprites, entry, pal):
    if entry["slot"] == "shield":
        item = OnTheArm(sprites, entry, pal)
    else:
        kind = kind_of(entry)
        if kind == "heavy":
            item = HeavyWeapon(sprites, entry, pal)
        elif kind in ("bow", "crossbow"):
            item = SlungBow(sprites, entry, pal)
        elif kind in ("wand", "rod"):
            item = InHand(sprites, entry, pal)
        else:
            item = Weapon(sprites, entry, pal)
    # how the client draws the layer, by way: True over the body, False behind it
    item.on_top = EVERYWHERE if isinstance(item, Held) else BEHIND
    return item
