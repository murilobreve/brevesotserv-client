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

from outfit_parts import OnTheBack, frame_of, luma, shrunk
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


_silhouette = {}


def silhouette(sprites, frame):
    """the pixels of the body in a frame (the Citizen's, whose drawing the paper doll body keeps)"""
    key = (frame[0], frame[1], frame[2], frame[3])
    if key not in _silhouette:
        _silhouette[key] = np.array(frame_of(sprites, 128, frame))[..., 3] > 0
    return _silhouette[key]


class Carried:
    """a layer that is the item's sprite on the back: frame(frame) -> 64 x 64 RGBA"""
    archetype = "carried"
    PEEK = 0  # facing east and south the body hides what is on the back: at least this many pixels should show

    def __init__(self, sprites, entry, pal=None):
        self.sprites, self.entry = sprites, entry
        self.key = "item_%d" % entry["id"]
        self.item_id, self.name, self.slot = entry["id"], entry["name"], entry["slot"]
        self._peek = {}

    def frame(self, frame):
        raise NotImplementedError

    def peek(self, frame, draw):
        """the shift (up and to the left, toward where the back is) that lets at least PEEK pixels of a thing on
        the back show beside the body going east and south, the least that does; worked out once a way (on foot
        and mounted, from the standing frame) and kept for the walk, so the thing still takes its 24 places.
        draw(dx, dy, frame) -> the layer's pixels moved by (dx, dy)"""
        if not self.PEEK or frame[0] not in (1, 2):
            return 0, 0
        key = (frame[0], frame[3])
        if key not in self._peek:
            standing = (frame[0], False, 0, frame[3])
            body = silhouette(self.sprites, standing)
            best, best_seen = (0, 0), -1
            for k in range(0, 7):
                layer = draw(-k, -k, standing)
                seen = int(((layer[..., 3] > 0) & ~body).sum())
                if seen >= self.PEEK:
                    best = (-k, -k)
                    break
                if seen > best_seen + 2:
                    best, best_seen = (-k, -k), seen
            self._peek[key] = best
        return self._peek[key]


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


def tilted(square, degrees):
    """a sprite lying on the diagonal turned so that its upper end leans `degrees` toward the up and right side
    (slung from one shoulder toward the other hip): turned at four times its size, nearest neighbour, to be shrunk
    afterwards"""
    if not degrees:
        return square
    big = square.resize((square.width * 4, square.height * 4), Image.NEAREST)
    big = big.rotate(-degrees, resample=Image.NEAREST, expand=True)
    return big.crop(big.getbbox())


# the ways in which a thing on the back is drawn mirrored across the spine's diagonal (Tibia draws the figure going
# east as the mirror of the one going south, and west as the mirror of north): drawn as it is facing south and
# west, upper end beside the head up and to the right, mirrored facing east and north, upper end down and left
MIRRORED = {0: True, 1: True, 2: False, 3: False}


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


class OnBack(Carried):
    """a weapon on the back, along the spine (the diagonal down and to the right), as the Warrior carries his
    sword (outfit 134, addon 2): its upper end (a sword's grip; an axe's, a club's, a halberd's head; a crossbow's
    prod) over the shoulder, beside the head and a little above it, never on it; drawn behind the body going east
    and south (only what sticks out shows), over it going north and west.

    One object in the four ways: the picture is placed facing south (upper end up and to the right of the head,
    its inner edge `CLEAR` pixels across the spine from the head's middle, its top `RISE` pixels above the head),
    drawn the same going west and mirrored across the diagonal going east and north, as Tibia mirrors the figure
    itself (its place beside the head mirrored too). The walk's bob is the Warrior's hilt's (24 places)."""
    archetype = "weapon on the back"

    def __init__(self, sprites, entry, pal=None, head_up=False, kind=None):
        Carried.__init__(self, sprites, entry, pal)
        self.kind = kind or kind_of(entry)
        self.head_up = head_up
        lengths, widest = SIZES[self.kind]
        along = lengths[1] if entry.get("two_handed") else lengths[0]
        square = canonical(sprites, entry)
        if head_up:
            square = blade_outward(heavier_end_up(square.transpose(Image.ROTATE_180)))
        self.RISE, self.CLEAR, self.TILT = PLACE[self.kind]
        square = tilted(square, self.TILT)
        self.picture = fitted(square, along, widest, 0.25 if self.kind == "crossbow" else 0.3)
        self.mirror = self.picture.transpose(Image.TRANSPOSE)
        self.anchor = hilt_anchor(sprites)
        self._places = {}

    def place(self, way, mounted):
        """the picture's top left in the standing frame of a way, and that frame's hilt"""
        key = (way, mounted)
        if key not in self._places:
            _, joints = body()
            standing = (2, False, 0, mounted)
            hx, hy = joints[standing]["head"]
            uh, vh = (hx + hy) / ROOT2, (hx - hy) / ROOT2
            alpha = np.array(self.picture)[..., 3] > 0
            ys, xs = np.nonzero(alpha)
            # the top `RISE` above the head's top (the head reaches HEAD_U above its middle)
            total = int(round(ROOT2 * (uh - HEAD_U - self.RISE) - (xs + ys + 1).min()))
            # the part of it beside the head (above the head's middle and a little below) clear of it
            top = (xs + ys + 1) < ROOT2 * (uh + BESIDE.get(self.kind, 0.0)) - total
            inner = (xs - ys)[top].min() if top.any() else (xs - ys).min()
            diff = int(math.ceil(ROOT2 * (vh + self.CLEAR) - inner))
            if (diff - total) % 2:
                diff += 1
            x, y = (total + diff) // 2, (total - diff) // 2
            rel = (x - hx, y - hy)  # from the head's middle, facing south
            frame = (way, False, 0, mounted)
            wx, wy = joints[frame]["head"]
            if MIRRORED[way]:
                rel = (rel[1], rel[0])
            self._places[key] = ((int(round(wx + rel[0])), int(round(wy + rel[1]))), self.anchor.hilt(frame))
        return self._places[key]

    def frame(self, frame):
        out = np.zeros((64, 64, 4), np.uint8)
        (x, y), hilt = self.place(frame[0], frame[3])
        at = self.anchor.hilt(frame)
        if hilt is not None and at is not None:
            x, y = x + at[0] - hilt[0], y + at[1] - hilt[1]
        return paste(out, self.mirror if MIRRORED[frame[0]] else self.picture, x, y)


HEAD_U = 7.5  # the head's top, along the spine above its middle (the outline included)
# by kind: (how far above the head's top the upper end reaches, how far across the spine from the head's middle
# the upper part's inner edge is)
# by kind: how far above the head's top its upper end reaches (below it when negative: an axe's head on the
# shoulder blade, only its top peeking over the shoulder facing south), how far across the spine from the head's
# middle the inner edge of its part beside the head is (the part above the head's middle and `BESIDE` pixels
# below it), how many degrees its upper end leans out (slung from one shoulder toward the other hip)
PLACE = {"blade": (2.0, 3.0, 0), "dagger": (0.0, 3.0, 0), "heavy": (-4.0, 4.5, 8), "pole": (4.0, 3.5, 5),
         "crossbow": (-4.0, 4.5, 8)}
BESIDE = {"heavy": 4.0, "crossbow": 4.0, "blade": -3.0, "dagger": -3.0}  # a sword's grip is beside it, not its guard


class SlungBow(Carried):
    """a bow or a crossbow slung across the back, from the shoulder to the other hip (across the spine, where a
    sword lies along it), its middle on the upper back"""
    archetype = "bow across the back"

    def __init__(self, sprites, entry, pal=None):
        Carried.__init__(self, sprites, entry, pal)
        self.kind = kind_of(entry)
        square = canonical(sprites, entry)
        if self.kind == "crossbow":
            self.picture = fitted(square, 20, 17, 0.25)  # a crossbow: its stock down the spine, its bow across it
            self.PEEK = 16
        else:
            self.picture = fitted(square, 24, 12, 0.22).transpose(Image.ROTATE_90)  # a bow along the other diagonal
            self.PEEK = 12
        self.anchor = hilt_anchor(sprites)
        self.offsets = back_offsets(sprites)

    def draw(self, dx, dy, frame):
        out = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        at = self.anchor.hilt(frame)
        if at is not None:
            ox, oy = self.offsets[(frame[0], frame[3])]
            x = int(round(at[0] + ox - self.picture.width / 2)) + dx
            y = int(round(at[1] + oy - self.picture.height / 2 - 1)) + dy
            out.alpha_composite(self.picture, (max(0, x), max(0, y)))
        return np.array(out)

    def clear_of_head(self, frame):
        """going north and west it is drawn over the body: moved down the back (down and right) until it no longer
        lies over the back of the head, the least that does (worked out on the standing frame, kept for the walk)"""
        key = ("head", frame[0], frame[3])
        if key not in self._peek:
            standing = (frame[0], False, 0, frame[3])
            hx, hy = body()[1][standing]["head"]
            gy, gx = np.mgrid[0:64, 0:64]
            head = (gx + 0.5 - hx) ** 2 + (gy + 0.5 - hy) ** 2 < HEAD_RADIUS ** 2
            self._peek[key] = (0, 0)
            for k in range(0, 7):
                if int(((self.draw(k, k, standing)[..., 3] > 0) & head).sum()) <= 2:
                    self._peek[key] = (k, k)
                    break
        return self._peek[key]

    def frame(self, frame):
        dx, dy = self.clear_of_head(frame) if frame[0] in (0, 3) else self.peek(frame, self.draw)
        return self.draw(dx, dy, frame)


HEAD_RADIUS = 6.0  # the head's, about its middle (the fitted ellipse is 5.9 by 5.2)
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


def shrunk_to(picture, size, keep=0.3):
    """a sprite turned at four times its size brought back to about `size` pixels"""
    box = picture.getbbox()
    picture = picture.crop(box) if box else picture
    scale = size / float(max(picture.size))
    return shrink_item(picture, scale, keep)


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


class OnTheArm(Held):
    """a shield on the forearm that is the near one (the left facing south and west, the right facing east and
    north), as the official outfits hold theirs (outfit 268, addon 2) and as Tibia draws a figure going east as the
    mirror of one going south (and north of west): its face out, over the body, the picture mirrored across the
    diagonal going east and north. It leans as the figure does (its top up and to the left) and is the sprite's
    size at about half (an outfit's shield is some 16 pixels: a tower shield stays big, a buckler small)"""
    archetype = "shield on the arm"
    side, after = "l", "hand"
    SCALE, LARGEST, TILT = 0.55, 17, 45

    def __init__(self, sprites, entry, pal=None):
        Carried.__init__(self, sprites, entry, pal)
        picture = icon(sprites, entry["id"])
        box = picture.getbbox() or (0, 0, 32, 32)
        extent = max(box[2] - box[0], box[3] - box[1])
        size = max(8, min(self.LARGEST, int(round(extent * self.SCALE))))
        picture = picture.crop(box)
        big = picture.resize((picture.width * 4, picture.height * 4), Image.NEAREST)
        big = big.rotate(self.TILT, resample=Image.NEAREST, expand=True)
        big = big.crop(big.getbbox())
        side = max(big.size)
        square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        square.alpha_composite(big, ((side - big.width) // 2, (side - big.height) // 2))
        # its largest side, not its turned box's, is `size`
        small = shrink_item(square, size / (4.0 * extent), 0.3)
        self.picture = small.crop(small.getbbox())
        self.mirror = self.picture.transpose(Image.TRANSPOSE)

    def hand(self, frame):
        return "r" if MIRRORED[frame[0]] else "l"

    def place(self, frame):
        _, joints = body()
        j = joints[frame]
        side = self.hand(frame)
        wrist, elbow = np.array(j[side + "_wrist"]), np.array(j[side + "_elbow"])
        centre = elbow + (wrist - elbow) * 0.6
        # a third of the way in toward the middle of the chest (held before the body), and inside the frame
        centre = centre + ((np.array(j["neck"]) + np.array(j["pelvis"])) / 2 - centre) * 0.3
        picture = self.mirror if MIRRORED[frame[0]] else self.picture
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
        return "r" if MIRRORED[frame[0]] else "l"

    def place(self, frame):
        _, joints = body()
        j = joints[frame]
        side = self.hand(frame)
        wrist, elbow = np.array(j[side + "_wrist"]), np.array(j[side + "_elbow"])
        centre = wrist + (wrist - elbow) * 0.35 + np.array([0.0, 1.5])
        picture = self.mirror if MIRRORED[frame[0]] else self.picture
        x = int(round(centre[0] - picture.width / 2))
        y = int(round(centre[1] - picture.height / 2))
        return picture, (max(0, min(64 - picture.width, x)), max(0, min(64 - picture.height, y)))


OFF_HAND = ("mirror", "song", "gourd", "rattle", "chime", "brain", "jar", "spirit guide", "stein", "notepad",
            "note", "tome", "grimoire", "codex", "orb", "lantern", "lamp", "idol", "totem", "scroll", "quill",
            "death gaze", "skull", "bell", "flask", "potion", "censer", "music")


def off_hand(name):
    return any(word in name for word in OFF_HAND)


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
        small = shrink_item(square, scale)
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
        item = OffHand(sprites, entry, pal) if off_hand(entry["name"]) else OnTheArm(sprites, entry, pal)
    else:
        kind = kind_of(entry)
        if kind == "bow":
            item = SlungBow(sprites, entry, pal)
        elif kind in ("wand", "rod"):
            item = InHand(sprites, entry, pal)
        else:
            # swords and daggers grip up; axes, clubs, poles and crossbows head (prod) up
            item = OnBack(sprites, entry, pal, head_up=kind in ("heavy", "pole", "crossbow"), kind=kind)
            if kind == "crossbow":
                item.archetype = "crossbow on the back"
            elif item.head_up:
                item.archetype = "weapon on the back, head up"
    # how the client draws the layer, by way: True over the body, False behind it
    item.on_top = EVERYWHERE if isinstance(item, Held) else BEHIND
    return item
