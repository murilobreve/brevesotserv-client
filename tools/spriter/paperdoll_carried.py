# What is carried in the paper doll: weapons and shields, drawn from the item's own sprite (see paperdoll_kit.py).
#
# One object in the four ways. Tibia draws a figure going east as the mirror (across the screen's diagonal) of the
# one going south, and west of north; what is carried follows that rule: drawn facing south and west, mirrored
# (transposed) facing east and north, its place beside the head mirrored too.
#
# On the back (OnBack), along the spine as the Warrior carries his sword (outfit 134, addon 2): a sword's or a
# dagger's grip up, an axe's, a club's, a pole's head and a crossbow's prod up (the heavier end of the sprite), its
# upper end over the shoulder BESIDE the head (its inner edge a few pixels across the spine from the head's middle),
# never on it, an axe's blade turned outward; drawn behind the body going east and south (only what sticks out
# shows), over it going north and west. The walk's bob is the Warrior's hilt's (24 places over the 72 frames).
# Bows lie across the back (SlungBow), below the head going north and west.
# In the hands (Held, 72 places, the body in front cut away): a shield on the near forearm (the left facing south
# and west, the right facing east and north), its top leaning as the figure does, about half its sprite's size; a
# wand or a rod in the other hand, held out beside the body (raised facing east, as the Mage holds his, outfit 130);
# a book, a jar, a stein (OffHand) hanging from the shield's hand.
import math
import os

import numpy as np
from PIL import Image

from outfit_parts import OnTheBack, frame_of, luma
from paperdoll_kit import icon, words

HERE = os.path.dirname(os.path.abspath(__file__))


def shrink_item(picture, scale, keep=0.3):
    """an item's sprite made smaller, as outfit_parts.shrunk (each new pixel the most common colour of the item's
    inside under it, then Tibia's black edge around it again), but a pixel is kept where the inside covers `keep`
    of it, not half: the one pixel wide limbs of a bow, a wand's shaft or a chain survive the shrinking instead
    of leaving their outline alone"""
    if scale >= 0.98:
        return picture
    a = np.array(picture.convert("RGBA"))
    inside = (a[..., 3] > 0) & (luma(a[..., :3].astype(np.float32)) > 14)
    h, w = inside.shape
    size_y, size_x = int(math.ceil(h * scale)), int(math.ceil(w * scale))
    out = np.zeros((size_y + 2, size_x + 2, 4), dtype=np.uint8)
    for ty in range(size_y):
        y0, y1 = ty / scale, (ty + 1) / scale
        for tx in range(size_x):
            x0, x1 = tx / scale, (tx + 1) / scale
            votes, covered, area = {}, 0.0, 0.0
            for sy in range(int(y0), min(h, int(math.ceil(y1)))):
                wy = min(y1, sy + 1) - max(y0, sy)
                for sx in range(int(x0), min(w, int(math.ceil(x1)))):
                    wgt = wy * (min(x1, sx + 1) - max(x0, sx))
                    area += wgt
                    if inside[sy, sx]:
                        covered += wgt
                        key = (int(a[sy, sx, 0]), int(a[sy, sx, 1]), int(a[sy, sx, 2]))
                        votes[key] = votes.get(key, 0.0) + wgt
            if area > 0 and covered / area >= keep:
                out[ty + 1, tx + 1, :3] = max(votes.items(), key=lambda kv: kv[1])[0]
                out[ty + 1, tx + 1, 3] = 255
    solid = out[..., 3] > 0
    edge = np.zeros_like(solid)
    edge[1:, :] |= solid[:-1, :]
    edge[:-1, :] |= solid[1:, :]
    edge[:, 1:] |= solid[:, :-1]
    edge[:, :-1] |= solid[:, 1:]
    edge &= ~solid
    out[edge] = (0, 0, 0, 255)
    result = Image.fromarray(out, "RGBA")
    return result.crop(result.getbbox()) if result.getbbox() else result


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


# distance weapons that shoot arrows though their name says no bow (items.xml's ammotype "arrow")
BOWS_BY_NAME = {"soulbleeder"}


def kind_of(entry):
    """the kind of weapon, for its size on the back"""
    name, kind = entry["name"], entry.get("weapon", "")
    if words(name, "crossbow", "arbalest", "ballista", "bolter"):
        return "crossbow"
    if words(name, "bow", "sling", "longbow", "hornbow") or name in BOWS_BY_NAME:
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
SIZES = {"blade": ((19, 24), 11), "heavy": ((18, 20), 14), "pole": ((23, 24), 9), "dagger": ((14, 15), 8),
         "wand": ((15, 15), 8), "rod": ((17, 18), 9), "bow": ((21, 22), 10), "crossbow": ((18, 19), 14)}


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


def fitted(square, along, across, keep=0.3):
    """a turned sprite made the size an outfit carries it: `along` pixels on the screen's diagonal, at most
    `across` wide"""
    length, width = spine_extent(np.array(square)[..., 3] > 0)
    scale = min(along * math.sqrt(2) / length, across / width)
    small = shrink_item(square, scale, keep)
    return small.crop(small.getbbox())


ROOT2 = math.sqrt(2)


def along_across(alpha):
    """a picture's pixels (their middles) along the spine's diagonal (u, down and right) and across it (v, up and
    right): (u, v) arrays"""
    ys, xs = np.nonzero(alpha)
    return (xs + ys + 1) / ROOT2, (xs - ys) / ROOT2


def heavier_end_up(square):
    """a sprite lying on the diagonal, turned half round if its lower end is the heavier one: an axe, a club, a
    halberd or a crossbow is carried head (prod) up, and the head is where the pixels are"""
    u, _ = along_across(np.array(square)[..., 3] > 0)
    low, high = u.min(), u.max()
    third = (high - low) / 3.0
    top, bottom = int((u < low + third).sum()), int((u > high - third).sum())
    return square.transpose(Image.ROTATE_180) if bottom > top * 1.4 else square


def blade_outward(picture):
    """an axe's blade, a hammer's beak, on the side away from the head (+v, up and right, as the picture is drawn
    facing south): mirrored across the diagonal (which keeps its ends) when its head leans the other way"""
    u, v = along_across(np.array(picture)[..., 3] > 0)
    low, high = u.min(), u.max()
    head = u < low + (high - low) * 0.4
    shaft = u > low + (high - low) * 0.55
    if head.sum() and shaft.sum() and v[head].mean() < np.median(v[shaft]) - 0.5:
        return picture.transpose(Image.TRANSPOSE)
    return picture


# Tibia's oblique projection: the world's east is drawn to the right, its south down, and height up and to the left
# (a figure's height runs along the screen's diagonal, its width across the screen). A thing on the back is placed in
# the body's own space, (left, back, up) in pixels from the middle of the head, and projected in each way: facing
# south the body's left is east (screen right) and its back north (up); facing east its left is north and its back
# west; facing north, west and south; facing west, south and east. So the same 3D sling is seen from the front
# (south: behind the body, only what sticks out above the shoulder shows), from the back (north: lying on the back),
# and in profile (east and west: along the back side of the body, its upper end above the shoulder behind the head).
LEFT = {0: (-1.0, 0.0), 1: (0.0, -1.0), 2: (1.0, 0.0), 3: (0.0, 1.0)}
BACK = {0: (0.0, 1.0), 1: (-1.0, 0.0), 2: (0.0, -1.0), 3: (1.0, 0.0)}
UP = (-1.0 / ROOT2, -1.0 / ROOT2)


def on_screen(way, left, back, up):
    """a vector of the body's space (left, back, up) on the screen, in one way"""
    return np.array(LEFT[way]) * left + np.array(BACK[way]) * back + np.array(UP) * up


def inside_of(a):
    """the item's own pixels in an RGBA array: not its black outline (the near black pixels at its edge, that the
    shrinking draws again), but the dark lines inside it (an emblem, a cross) kept"""
    solid = a[..., 3] > 0
    dark = solid & (luma(a[..., :3].astype(np.float32)) <= 14)
    out = np.zeros_like(solid)
    padded = np.pad(solid, 1)
    for dy, dx in ((0, 1), (2, 1), (1, 0), (1, 2)):
        out |= ~padded[dy:dy + solid.shape[0], dx:dx + solid.shape[1]]
    inside = solid & ~(dark & out)
    return inside if inside.any() else solid


def paste(out, picture, x, y):
    """a picture onto a 64 x 64 RGBA array at (x, y), clipped at the edges (not moved back inside)"""
    p = np.array(picture)
    h, w = p.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(64, x + w), min(64, y + h)
    if x1 <= x0 or y1 <= y0:
        return out
    part = p[y0 - y:y1 - y, x0 - x:x1 - x]
    solid = part[..., 3] > 0
    out[y0:y1, x0:x1][solid] = part[solid]
    return out


def shifted(picture, dx, dy):
    """a 64 x 64 RGBA array moved by whole pixels, what leaves the frame dropped"""
    out = np.zeros_like(picture)
    h, w = picture.shape[:2]
    sx0, sx1 = max(0, -dx), min(w, w - dx)
    sy0, sy1 = max(0, -dy), min(h, h - dy)
    if sx1 > sx0 and sy1 > sy0:
        out[sy0 + dy:sy1 + dy, sx0 + dx:sx1 + dx] = picture[sy0:sy1, sx0:sx1]
    return out


def outlined(out):
    """Tibia's black edge around the solid pixels of a 64 x 64 RGBA array"""
    solid = out[..., 3] > 0
    edge = np.zeros_like(solid)
    edge[1:, :] |= solid[:-1, :]
    edge[:-1, :] |= solid[1:, :]
    edge[:, 1:] |= solid[:, :-1]
    edge[:, :-1] |= solid[:, 1:]
    edge &= ~solid
    out[edge] = (0, 0, 0, 255)
    return out


class Laid:
    """a sprite whose long axis runs along the diagonal (canonical: upper end up and to the left, as `canonical`
    turns it), measured along that axis (u, from the upper end) and across it (v, + up and to the right), so that it
    can be laid on any plane of the body: `draw(origin, along, across, scale)` resamples it (each new pixel the most
    common colour of the samples that fall inside the item, kept where they cover `keep` of it, then the black edge)
    with the item's point (u, v) going to origin + along * u * scale + across * (v - axis) * scale"""

    def __init__(self, square, axis="shaft", keep=0.3):
        a = np.array(square)
        self.inside = inside_of(a)
        self.code = (a[..., 0].astype(np.int64) << 16) | (a[..., 1].astype(np.int64) << 8) | a[..., 2]
        ys, xs = np.nonzero(self.inside)
        u, v = (xs + ys + 1) / ROOT2, (xs - ys) / ROOT2
        self.top = float(u.min()) - 0.5
        self.length = float(u.max() - u.min()) + 1.0
        if axis == "shaft":  # the handle, the blade, the stock: the middle of the lower part
            low = u > u.min() + (u.max() - u.min()) * 0.6
            self.axis = float(np.median(v[low])) if low.any() else float(np.median(v))
        else:
            self.axis = float(v.min() + v.max()) / 2.0
        self.v_low, self.v_high = float(v.min()) - 0.5, float(v.max()) + 0.5
        self.width = self.v_high - self.v_low
        self.keep = keep

    def draw(self, origin, along, across, scale, samples=4):
        along, across, origin = np.asarray(along, float), np.asarray(across, float), np.asarray(origin, float)
        corners = [origin + along * a * scale + across * b * scale
                   for a in (0.0, self.length) for b in (self.v_low - self.axis, self.v_high - self.axis)]
        corners = np.array(corners)
        x0, y0 = np.floor(corners.min(0)).astype(int) - 1
        x1, y1 = np.ceil(corners.max(0)).astype(int) + 2
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(64, x1), min(64, y1)
        out = np.zeros((64, 64, 4), np.uint8)
        if x1 <= x0 or y1 <= y0:
            return out
        inverse = np.linalg.inv(np.array([[along[0], across[0]], [along[1], across[1]]]) * scale)
        steps = (np.arange(samples) + 0.5) / samples
        gy, gx = np.mgrid[y0:y1, x0:x1]
        qx = gx[..., None, None] + steps[None, None, None, :] - origin[0]
        qy = gy[..., None, None] + steps[None, None, :, None] - origin[1]
        qx, qy = np.broadcast_arrays(qx, qy)
        u = inverse[0, 0] * qx + inverse[0, 1] * qy + self.top
        v = inverse[1, 0] * qx + inverse[1, 1] * qy + self.axis
        sx, sy = np.floor((u + v) / ROOT2).astype(int), np.floor((u - v) / ROOT2).astype(int)
        h, w = self.inside.shape
        valid = (sx >= 0) & (sy >= 0) & (sx < w) & (sy < h)
        sx, sy = np.where(valid, sx, 0), np.where(valid, sy, 0)
        valid &= self.inside[sy, sx]
        codes = self.code[sy, sx]
        n = samples * samples
        flat_valid, flat_codes = valid.reshape(y1 - y0, x1 - x0, n), codes.reshape(y1 - y0, x1 - x0, n)
        cover = flat_valid.mean(-1)
        for ty, tx in zip(*np.nonzero(cover >= self.keep)):
            values, counts = np.unique(flat_codes[ty, tx][flat_valid[ty, tx]], return_counts=True)
            c = int(values[counts.argmax()])
            out[y0 + ty, x0 + tx] = ((c >> 16) & 255, (c >> 8) & 255, c & 255, 255)
        return outlined(out)


# by kind, how it is slung, in the body's space (pixels; the head's middle is 0, its top 7.5 up, the shoulders some
# 6 below, the hips some 15): the upper end's height and how far to the left (over the left shoulder) it is, how far
# behind the head's middle it lies (on the back), how many degrees it leans from the spine (from the left shoulder
# toward the right hip), its length (one-handed, two-handed) and its widest
SLING = {
    "blade": dict(up=3.0, left=6.0, back=8.0, tilt=20, length=(26, 31), width=11),
    "dagger": dict(up=1.0, left=6.0, back=8.0, tilt=20, length=(19, 21), width=8),
    "heavy": dict(up=0.0, left=5.0, back=8.0, tilt=20, length=(25, 28), width=14),
    "pole": dict(up=7.0, left=5.0, back=8.0, tilt=15, length=(32, 34), width=10),
    "crossbow": dict(up=0.0, left=4.0, back=8.0, tilt=15, length=(23, 24), width=16),
    "bow": dict(up=3.0, left=8.0, back=8.0, tilt=35, length=(27, 28), width=11),
}


MARGIN = 2.5  # pixels kept between a thing on the back and the frame's top and left edges


class Slung(Carried):
    """a weapon slung on the back, as the Warrior carries his sword (outfit 134, addon 2) and the Barbarian his axe
    (outfit 143, addon 1): a straight sling in the body's space from above the left shoulder toward the right hip
    (SLING), the item's picture laid flat on the back along it (an axe's blade, a crossbow's prod, a sword's grip at
    the upper end, the blade outward), projected in each way (see LEFT, BACK, UP). Drawn behind the body going south
    and east (only what sticks out shows), over it going north and west (the back is seen). Placed on the standing
    frame of each way from the fitted head, it moves in the walk as the Warrior's sword does (24 places)."""
    archetype = "weapon on the back"

    def __init__(self, sprites, entry, pal=None, kind=None):
        Carried.__init__(self, sprites, entry, pal)
        self.kind = kind or kind_of(entry)
        self.head_up = self.kind in ("heavy", "pole", "crossbow")
        square = canonical(sprites, entry)
        if self.head_up:
            square = blade_outward(heavier_end_up(square.transpose(Image.ROTATE_180)))
        keep = {"crossbow": 0.25, "bow": 0.22}.get(self.kind, 0.3)
        self.laid = Laid(square, "middle" if self.kind == "bow" else "shaft", keep)
        sling = SLING[self.kind]
        self.sling = sling
        length = sling["length"][1 if entry.get("two_handed") else 0]
        self.scale = min(length / self.laid.length, sling["width"] / self.laid.width)
        self.anchor = hilt_anchor(sprites)
        self._standing = {}

    def line(self, way, mounted):
        """the upper end on the screen, and the screen vectors of the item's axis (down it) and of its width (toward
        the body's left), in the standing frame of a way"""
        s = self.sling
        head = np.array(body()[1][(way, False, 0, mounted)]["head"])
        t = math.radians(s["tilt"])
        top = head + on_screen(way, s["left"], s["back"], s["up"])
        along = on_screen(way, -math.sin(t), 0.0, -math.cos(t))
        across = on_screen(way, math.cos(t), 0.0, -math.sin(t))
        # inside the frame with pixels to spare for the walk (on a mount the figure sits high and far to the left):
        # moved down the back, along the spine, as little as that takes
        laid, k = self.laid, self.scale
        corners = np.array([top + along * a * k + across * b * k for a in (0.0, laid.length)
                            for b in (laid.v_low - laid.axis, laid.v_high - laid.axis)])
        low = corners.min(0)
        shift = max(0.0, MARGIN - low[0], MARGIN - low[1])
        return top + shift, along, across

    def standing(self, way, mounted):
        key = (way, mounted)
        if key not in self._standing:
            top, along, across = self.line(way, mounted)
            self._standing[key] = self.laid.draw(top, along, across, self.scale)
        return self._standing[key]

    def frame(self, frame):
        picture = self.standing(frame[0], frame[3])
        at, rest = self.anchor.hilt(frame), self.anchor.hilt((frame[0], False, 0, frame[3]))
        if at is None or rest is None:
            return picture.copy()
        return shifted(picture, at[0] - rest[0], at[1] - rest[1])


_body = {}


# the arm a shield or what else is held in the other hand is on: the near one, the left facing south and west, the
# right facing east and north (Tibia draws a figure going east as the mirror of one going south, and north of west)
RIGHT_ARM = {0: True, 1: True, 2: False, 3: False}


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


class Held(Carried):
    """a thing held in a hand or worn on a forearm, at that arm's fitted joints in every frame (72 places: the arm
    swings), the body that is in front of it cut away, so the client draws it on top in every way (on_top)"""
    side, after = "r", "hand"

    def hand(self, frame):
        """the arm that holds it in a frame"""
        return self.side

    def place(self, frame):
        """(picture, its top left) in one frame"""
        raise NotImplementedError

    def frame(self, frame):
        out = np.zeros((64, 64, 4), np.uint8)
        placed = self.place(frame)
        if placed is not None:
            picture, (x, y) = placed
            paste(out, picture, x, y)
        out[in_front_of(self.hand(frame), frame, self.after)] = 0
        return out


def turned_to(square, angle, length, width, keep=0.22):
    """a sprite turned grip up and left / head down and right, turned again so that its head points at `angle`
    (screen degrees, y down, a multiple of 45) and made `length` pixels long, at most `width` wide: a turn by right
    angles of the fitted sprite keeps every pixel, a turn by 45 degrees is done at four times its size and shrunk
    afterwards"""
    turn = (angle - 45) % 360
    if turn % 90 == 0:
        small = fitted(square, length / ROOT2, width, keep)
        return small.rotate(-turn, expand=True) if turn else small
    big = square.resize((square.width * 4, square.height * 4), Image.NEAREST)
    big = big.rotate(-turn, resample=Image.NEAREST, expand=True)
    big = big.crop(big.getbbox())
    ys, xs = np.nonzero(np.array(big)[..., 3] > 0)
    d = np.array([math.cos(math.radians(angle)), math.sin(math.radians(angle))])
    along = (xs * d[0] + ys * d[1])
    across = (-xs * d[1] + ys * d[0])
    scale = min(length / (along.max() - along.min() + 1), width / (across.max() - across.min() + 1))
    small = shrink_item(big, scale, keep)
    return small.crop(small.getbbox())


class InHand(Held):
    """a wand or a rod in the hand that holds no shield (the far one: a shield is on the near arm), held out so that
    it shows beside the body: out to the side facing south and north, raised facing east (as the Mage holds his,
    outfit 130, addon 1) and west; it swings with the arm"""
    archetype = "in the hand"
    side, after = "r", "hand"
    # by way: the hand that holds it and where its head points (screen degrees, y down)
    HOLD = {2: ("r", 180), 1: ("l", 270), 0: ("l", 180), 3: ("r", 270)}
    LENGTH = {"wand": 15, "rod": 17}  # pixels: the Mage's wand is 14

    def __init__(self, sprites, entry, pal=None):
        Carried.__init__(self, sprites, entry, pal)
        self.kind = kind_of(entry)
        self.square = canonical(sprites, entry)
        self.turns = {}

    def hand(self, frame):
        return self.HOLD[frame[0]][0]

    def place(self, frame):
        _, joints = body()
        j = joints[frame]
        side = self.hand(frame)
        wrist, elbow = np.array(j[side + "_wrist"]), np.array(j[side + "_elbow"])
        if frame[3]:  # on a mount: along the raised forearm
            d = wrist - elbow
            angle = math.degrees(math.atan2(d[1], d[0]))
        else:
            angle = self.HOLD[frame[0]][1]
            d = np.array([math.cos(math.radians(angle)), math.sin(math.radians(angle))])
        snapped = int(round(angle / 45.0) * 45) % 360
        if snapped not in self.turns:
            picture = turned_to(self.square, snapped, self.LENGTH[self.kind], 7)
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


def upright(sprites, entry, size, keep=0.3):
    """the item's sprite as it is drawn (not turned), made `size` pixels at its largest"""
    picture = icon(sprites, entry["id"])
    box = picture.getbbox() or (0, 0, 32, 32)
    picture = picture.crop(box)
    side = max(picture.size)
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.alpha_composite(picture, ((side - picture.width) // 2, (side - picture.height) // 2))
    small = shrink_item(square, size / float(side), keep)
    return small.crop(small.getbbox())


def warped(picture, ex, ey, keep=0.3, samples=4):
    """a picture drawn with its x axis along the screen vector `ex` and its y axis along `ey` (per pixel of the
    picture): each new pixel the most common colour of the samples that fall inside the item, kept where they cover
    `keep` of it, then Tibia's black edge; cropped"""
    a = np.array(picture.convert("RGBA"))
    inside = inside_of(a)
    code = (a[..., 0].astype(np.int64) << 16) | (a[..., 1].astype(np.int64) << 8) | a[..., 2]
    h, w = inside.shape
    m = np.array([[ex[0], ey[0]], [ex[1], ey[1]]], float)
    corners = np.array([m @ np.array([x, y]) for x in (0, w) for y in (0, h)])
    x0, y0 = np.floor(corners.min(0)).astype(int) - 1
    x1, y1 = np.ceil(corners.max(0)).astype(int) + 2
    inverse = np.linalg.inv(m)
    steps = (np.arange(samples) + 0.5) / samples
    gy, gx = np.mgrid[y0:y1, x0:x1]
    qx, qy = np.broadcast_arrays(gx[..., None, None] + steps[None, None, None, :],
                                 gy[..., None, None] + steps[None, None, :, None])
    sx = np.floor(inverse[0, 0] * qx + inverse[0, 1] * qy).astype(int)
    sy = np.floor(inverse[1, 0] * qx + inverse[1, 1] * qy).astype(int)
    valid = (sx >= 0) & (sy >= 0) & (sx < w) & (sy < h)
    sx, sy = np.where(valid, sx, 0), np.where(valid, sy, 0)
    valid &= inside[sy, sx]
    n = samples * samples
    valid, codes = valid.reshape(y1 - y0, x1 - x0, n), code[sy, sx].reshape(y1 - y0, x1 - x0, n)
    out = np.zeros((y1 - y0 + 2, x1 - x0 + 2, 4), np.uint8)
    for ty, tx in zip(*np.nonzero(valid.mean(-1) >= keep)):
        values, counts = np.unique(codes[ty, tx][valid[ty, tx]], return_counts=True)
        c = int(values[counts.argmax()])
        out[ty + 1, tx + 1] = ((c >> 16) & 255, (c >> 8) & 255, c & 255, 255)
    solid = out[..., 3] > 0
    edge = np.zeros_like(solid)
    edge[1:, :] |= solid[:-1, :]
    edge[:-1, :] |= solid[1:, :]
    edge[:, 1:] |= solid[:, :-1]
    edge[:, :-1] |= solid[:, 1:]
    out[edge & ~solid] = (0, 0, 0, 255)
    result = Image.fromarray(out, "RGBA")
    return result.crop(result.getbbox()) if result.getbbox() else result


class OnTheArm(Held):
    """a shield on the forearm that is the near one (the left facing south and west, the right facing east and
    north), its face out, over the body, as the official outfits hold theirs (outfit 268, addon 2; 1206, 1331).
    Its face is a plane of the body's space seen in Tibia's oblique projection, as theirs are: its horizontal
    edges stay horizontal and its vertical edges follow the height axis (down and to the right), so the sprite is
    sheared, not turned, and its emblem reads in every way. About half the sprite's size (an outfit's shield is
    some 16 pixels tall: a tower shield stays big, a buckler small)"""
    archetype = "shield on the arm"
    side, after = "l", "hand"
    SCALE, LARGEST = 0.55, 17
    # each row of the face goes this many pixels right and down: the height axis leans the face as the figure
    # leans (more and the face turns to a sliver lying on the diagonal, its emblem lost; none and it stands flat)
    SLANT = (0.4, 1.0)

    def __init__(self, sprites, entry, pal=None):
        Carried.__init__(self, sprites, entry, pal)
        picture = icon(sprites, entry["id"])
        box = picture.getbbox() or (0, 0, 32, 32)
        extent = max(box[2] - box[0], box[3] - box[1])
        size = max(8, min(self.LARGEST, int(round(extent * self.SCALE))))
        k = size / float(extent)
        self.picture = warped(picture.crop(box), (k, 0.0), (k * self.SLANT[0], k * self.SLANT[1]), 0.3)
        self.mirror = self.picture

    def hand(self, frame):
        return "r" if RIGHT_ARM[frame[0]] else "l"

    def place(self, frame):
        _, joints = body()
        j = joints[frame]
        side = self.hand(frame)
        wrist, elbow = np.array(j[side + "_wrist"]), np.array(j[side + "_elbow"])
        centre = elbow + (wrist - elbow) * 0.6
        # a third of the way in toward the middle of the chest (held before the body), and inside the frame
        centre = centre + ((np.array(j["neck"]) + np.array(j["pelvis"])) / 2 - centre) * 0.3
        picture = self.mirror if RIGHT_ARM[frame[0]] else self.picture
        x = int(round(centre[0] - picture.width / 2))
        y = int(round(centre[1] - picture.height / 2))
        return picture, (max(0, min(64 - picture.width, x)), max(0, min(64 - picture.height, y)))


class OffHand(Held):
    """what is held in the other hand and is no shield (a book of songs, a gourd rattle, chimes, a mirror, a jar,
    a stein, a notepad): the item as it is drawn, small, hanging from the hand a shield would be on (the near one),
    mirrored left to right facing east and north as the figure is"""
    archetype = "in the other hand"
    side, after = "l", "hand"
    SIZE = 11

    def __init__(self, sprites, entry, pal=None):
        Carried.__init__(self, sprites, entry, pal)
        self.picture = upright(sprites, entry, self.SIZE, 0.25)
        self.mirror = self.picture.transpose(Image.FLIP_LEFT_RIGHT)

    def hand(self, frame):
        return "r" if RIGHT_ARM[frame[0]] else "l"

    def place(self, frame):
        _, joints = body()
        j = joints[frame]
        side = self.hand(frame)
        wrist, elbow = np.array(j[side + "_wrist"]), np.array(j[side + "_elbow"])
        centre = wrist + (wrist - elbow) * 0.35 + np.array([0.0, 1.5])
        picture = self.mirror if RIGHT_ARM[frame[0]] else self.picture
        x = int(round(centre[0] - picture.width / 2))
        y = int(round(centre[1] - picture.height / 2))
        return picture, (max(0, min(64 - picture.width, x)), max(0, min(64 - picture.height, y)))


OFF_HAND = ("mirror", "song", "gourd", "rattle", "chime", "brain", "jar", "spirit guide", "stein", "notepad",
            "note", "tome", "grimoire", "codex", "orb", "lantern", "lamp", "idol", "totem", "scroll", "quill",
            "death gaze", "skull", "bell", "flask", "potion", "censer", "music")


def off_hand(name):
    return any(word in name for word in OFF_HAND)


BEHIND = {0: True, 1: False, 2: False, 3: True}  # on the back: drawn over the body facing north and west only
EVERYWHERE = {0: True, 1: True, 2: True, 3: True}  # held: the body in front of it is cut away in the layer


def choose(sprites, entry, pal):
    if entry["slot"] == "shield":
        item = OffHand(sprites, entry, pal) if off_hand(entry["name"]) else OnTheArm(sprites, entry, pal)
    else:
        kind = kind_of(entry)
        if kind in ("wand", "rod"):
            item = InHand(sprites, entry, pal)
        else:
            item = Slung(sprites, entry, pal, kind=kind)
            item.archetype = {"bow": "bow on the back", "crossbow": "crossbow on the back",
                              "heavy": "weapon on the back, head up", "pole": "pole on the back"}.get(kind, item.archetype)
    # how the client draws the layer, by way: True over the body, False behind it
    item.on_top = EVERYWHERE if isinstance(item, Held) else BEHIND
    return item
