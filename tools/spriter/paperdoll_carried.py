# What is carried in the paper doll: weapons and shields, drawn from the item's own sprite (see paperdoll_kit.py).
#
# One object in the four ways, seen in Tibia's oblique projection: the world's east is drawn to the right, its south
# down and height up and to the left, so a figure's height runs along the screen's diagonal and its width across the
# screen. What is carried is placed in the body's own space and projected in each way:
# - on the back (Slung), as the Warrior carries his sword (outfit 134, addon 2) and the Barbarian his axe (143,
#   addon 1): a sling from above the left shoulder toward the right hip gives where its ends are and what the body
#   hides; the item itself is drawn as Tibia draws its addons, facing the viewer in every way (billboarded: the
#   sprite keeps its shape and is only turned, by eighths of a turn, to follow the line), its head (an axe's blade,
#   a hammer's beak) turned away from the head. Facing south it is behind the body and its upper end peeks over the
#   left shoulder beside the head; facing north it lies on the back; facing east its upper end sticks out behind
#   the head; facing west it runs down the back beside the head, never over it. The walk's bob is the Warrior's
#   sword's (24 places over the 72 frames);
# - a shield on the near forearm (OnTheArm), its face a plane of the body: horizontal edges horizontal, vertical
#   edges leaning down the height axis, its emblem kept;
# - a wand or a rod in the left hand as the Mage holds his (outfit 130, addon 1; InHand), what else is held in the
#   other hand (a book, a jar, a stein, the musician's lyre: OffHand, Instrument) hanging from the near hand.
import math
import os

import numpy as np
from PIL import Image

from outfit_parts import OnTheBack, luma
from paperdoll_kit import icon, words

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT2 = math.sqrt(2)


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
    "blade": dict(up=7.0, left=3.0, back=6.0, tilt=10, length=(26, 31), width=11),
    "dagger": dict(up=3.0, left=3.0, back=6.0, tilt=10, length=(19, 21), width=8),
    "heavy": dict(up=1.0, left=4.0, back=9.0, tilt=10, length=(25, 28), width=14),
    "pole": dict(up=9.0, left=3.0, back=6.0, tilt=10, length=(32, 34), width=10),
    "crossbow": dict(up=1.0, left=4.0, back=9.0, tilt=10, length=(23, 24), width=16),
    "bow": dict(up=6.0, left=5.0, back=8.0, tilt=10, length=(27, 28), width=11),
}


# what of the item lies on the sling: a bow's middle; a sword's blade, an axe's or a pole's shaft, so that an axe's
# head reaches out over the shoulder
AXIS = {"bow": "middle"}
MARGIN = 2.5  # pixels kept between a thing on the back and the frame's top and left edges


class Slung(Carried):
    """a weapon slung on the back, as the Warrior carries his sword (outfit 134, addon 2) and the Barbarian his axe
    (outfit 143, addon 1). Where it is comes from a straight sling in the body's space (SLING: its upper end above
    the left shoulder, behind the head; the line toward the right hip), projected in each way (see LEFT, BACK, UP).
    How it is drawn is Tibia's: the sprite keeps its shape and faces the viewer in every way (billboarded, as the
    official addons show their weapon's face going east and west too), only turned, by eighths of a turn (which
    keeps the sprite's pixels), so that its long axis follows the line, an axe's blade, a hammer's beak turned away
    from the head (BLADE). Then, in each way, the upper end is moved (PUSH) until the item is clear of the head:
    going south beside the head over the left shoulder, the line running down and to the left behind the head and
    the body (RUN; only its upper part is drawn, the rest is behind the body), never on top of the head; going east
    out behind the back of the head; going west to the back, beside the head and as high, the line straight down
    the back (over the body there, it never lies over the back of the head); going north it lies on the back as
    the sling puts it. Drawn behind the body going south and east (only what sticks out shows), over it going
    north and west. Placed on the standing frame of each way, it moves in the walk as the Warrior's sword does
    (24 places)."""
    archetype = "weapon on the back"

    def __init__(self, sprites, entry, pal=None, kind=None):
        Carried.__init__(self, sprites, entry, pal)
        self.kind = kind or kind_of(entry)
        self.head_up = self.kind in ("heavy", "pole", "crossbow")
        square = canonical(sprites, entry)
        if self.head_up:
            square = blade_outward(heavier_end_up(square.transpose(Image.ROTATE_180)))
        keep = {"crossbow": 0.25, "bow": 0.22}.get(self.kind, 0.3)
        self.laid = Laid(square, AXIS.get(self.kind, "shaft"), keep)
        sling = SLING[self.kind]
        self.sling = sling
        length = sling["length"][1 if entry.get("two_handed") else 0]
        self.scale = min(length / self.laid.length, sling["width"] / self.laid.width)
        self.anchor = hilt_anchor(sprites)
        self._standing = {}

    def axes(self, way, top, bottom, head):
        """the screen vectors of the item's axis (down it, from the upper end toward the lower) and of its width
        (toward its blade: away from the head, or as BLADE sets it), unit long: the sprite is not squashed"""
        d = bottom - top
        angle = math.atan2(d[1], d[0])
        if SNAP:
            angle = round(angle / (math.pi / 4)) * (math.pi / 4)
        along = np.array([math.cos(angle), math.sin(angle)])
        across = np.array([-along[1], along[0]])
        if way in BLADE:
            side = np.asarray(BLADE[way], float)
        else:
            side = top - head
        if np.dot(across, side) < 0:
            across = -across
        return along, across

    def along_item(self, picture, top, along):
        """(rows, columns, u) of a drawn item's pixels, u how far down the item each is (in the sprite's pixels)"""
        ys, xs = np.nonzero(picture[..., 3] > 0)
        u = ((xs + 0.5 - top[0]) * along[0] + (ys + 0.5 - top[1]) * along[1]) / self.scale
        return ys, xs, u

    def clear(self, way, picture, top, along, frame):
        """how clear of the head the upper end is in a way (see PUSH): (clear enough, a score to keep the best)"""
        whole, head, cap = puppet_masks(frame)
        if way == 3:  # over the body: nothing on the back of the head, a pixel of the background left between
            over = int(((picture[..., 3] > 0) & grown(head)).sum())
            return over == 0, -over
        ys, xs, u = self.along_item(picture, top, along)
        upper = u < self.laid.length * UPPER
        total = int(upper.sum())
        if total == 0:
            return True, 1.0
        shown = float((~whole[ys[upper], xs[upper]]).sum()) / total
        capped = float(cap[ys[upper], xs[upper]].sum()) / total if way == 2 else 0.0  # south: not on the head
        return shown >= SHOWN and capped <= CAPPED, shown - capped

    def standing(self, way, mounted):
        key = (way, mounted)
        if key not in self._standing:
            frame = (way, False, 0, mounted)
            joints = body()[1][frame]
            s = self.sling
            head = np.array(joints["head"])
            # the sling's line: its upper end, and the way it runs (set going south and west, see RUN)
            t = math.radians(s["tilt"])
            start = head + on_screen(way, s["left"], s["back"], s["up"])
            if way == 3:  # going west as high above the head's middle as going south (beside the head, not at the waist)
                start[1] = head[1] + on_screen(2, s["left"], s["back"], s["up"])[1]
            run = on_screen(way, -math.sin(t), 0.0, -math.cos(t))
            push = PUSH[way]
            push = np.zeros(2) if push is None else push(joints)
            best = None
            for k in range(0, 20):
                top = start + push * k
                aim = top + RUN.get(way, run)
                along, across = self.axes(way, top, aim, head)
                top = top + self.inside(top, along, across)
                drawn = self.laid.draw(top, along, across, self.scale)
                done, score = self.clear(way, drawn, top, along, frame)
                if best is None or score > best[0]:
                    best = (score, drawn, top, along)
                if done or not push.any():
                    best = (score, drawn, top, along)
                    break
            _, picture, top, along = best
            if way == 2:
                # going south only the upper end shows over the shoulder: the rest, behind the body, would only
                # peek out between the legs and the arms as stray pixels
                ys, xs, u = self.along_item(picture, top, along)
                low = u > self.laid.length * HIDDEN
                picture = picture.copy()
                picture[ys[low], xs[low]] = 0
            self._standing[key] = picture
        return self._standing[key]

    def inside(self, top, along, across):
        """the least move that keeps the item inside the frame with pixels to spare for the walk"""
        laid, k = self.laid, self.scale
        corners = np.array([top + along * a * k + across * b * k for a in (0.0, laid.length)
                            for b in (laid.v_low - laid.axis, laid.v_high - laid.axis)])
        low, high = corners.min(0), corners.max(0)
        dx = max(0.0, MARGIN - low[0]) or -max(0.0, high[0] - (64 - MARGIN))
        dy = max(0.0, MARGIN - low[1])
        return np.array([dx, dy])

    def frame(self, frame):
        picture = self.standing(frame[0], frame[3])
        at, rest = self.anchor.hilt(frame), self.anchor.hilt((frame[0], False, 0, frame[3]))
        out = picture.copy() if at is None or rest is None else shifted(picture, at[0] - rest[0], at[1] - rest[1])
        if frame[0] == 3:  # going west the walk's bob may still bring it to the head's edge: the head is in front
            out[puppet_masks(frame)[1]] = 0
        return out


# going south and west the line runs a set way from the upper end, the same for every item and on the mount too
# (see Slung.standing): going south down and to the left, behind the head and the body toward the right hip (the
# body's right is the screen's left), so that the upper end peeks over the shoulder beside the head with a little of
# its handle; going west straight down the back
RUN = {2: np.array([-1.0, 1.0]), 3: np.array([0.0, 1.0])}
# going south and east the line points at the head, so that away from the head is no side of it: the blade is
# turned toward the shoulder going south (down and to the right), toward the back going east (down and to the left)
BLADE = {2: (1.0, 1.0), 1: (-1.0, 1.0)}
SNAP = True  # the item's axis turned by eighths of a turn only (its pixels kept)
UPPER = 0.4  # the upper part of an item, a share of its length: what has to show
SHOWN = 0.7  # going south and east, the share of the upper part that the body may not hide
HIDDEN = 0.55  # going south, what is further down the item than this share of its length is not drawn
CAPPED = 0.15  # going south, the share of it that may stand on the head (in its cap)


def _toward(a, b):
    def push(joints):
        d = np.array(joints[b]) - np.array(joints[a])
        n = float(np.hypot(*d))
        return d / n if n > 1e-6 else np.zeros(2)
    return push


# where the upper end is moved, a pixel at a time, until it is clear of the head (Slung.clear), by way: going south
# toward the left shoulder (beside the head), going east and west toward the back (screen left, screen right)
PUSH = {0: None, 1: lambda joints: np.array([-1.0, 0.0]), 2: _toward("head", "l_shoulder"),
        3: lambda joints: np.array([1.0, 0.0])}

_masks = {}


def grown(mask):
    """a mask grown by a pixel (up, down, left and right)"""
    out = mask.copy()
    out[1:, :] |= mask[:-1, :]
    out[:-1, :] |= mask[1:, :]
    out[:, 1:] |= mask[:, :-1]
    out[:, :-1] |= mask[:, 1:]
    return out


def puppet_masks(frame):
    """the fitted puppet in a frame, 64 x 64 masks: the whole body, its head grown by a pixel for the hair, and the
    head with what is above it on the screen (a cap: the place where something sticking up behind the head is read
    as worn on it)"""
    if frame not in _masks:
        from body_puppet import rasterize, shapes
        radii, joints = body()
        items = shapes(joints[frame], radii, frame[0])
        whole = rasterize(items) > 0
        head = rasterize([item for item in items if item[0] == "head"]) > 0
        head = grown(head)
        cap = head.copy()
        for k in range(1, 12):
            cap[:-k, :] |= head[k:, :]
        _masks[frame] = (whole | head, head, cap)
    return _masks[frame]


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


class InHand(Held):
    """a wand or a rod in the left hand, as the Mage holds his (outfit 130, addon 1): across the front of the body
    facing south (its head to the left, a little down), raised facing east, out to the left and a little up facing
    west and north; raised up and to the left on a mount. It swings with the arm (72 places); the body in front of
    the hand is cut away"""
    archetype = "in the hand"
    side, after = "l", "hand"
    ANGLE = {2: 171, 1: 262, 0: 200, 3: 206}  # by way, where its head points (screen degrees, y down): the Mage's
    MOUNTED = {2: 200, 1: 230, 0: 205, 3: 180}  # on a mount he raises it, up and to the left (beside the head:
    # held out further than his, whose orb is over the face going south and west)
    LENGTH = {"wand": 15, "rod": 17}  # pixels: the Mage's wand is 14

    def __init__(self, sprites, entry, pal=None):
        Carried.__init__(self, sprites, entry, pal)
        self.kind = kind_of(entry)
        self.laid = Laid(canonical(sprites, entry), "shaft", 0.22)
        self.scale = min(self.LENGTH[self.kind] / self.laid.length, 7.0 / self.laid.width)
        self.turns = {}

    def angle(self, frame):
        return (self.MOUNTED if frame[3] else self.ANGLE)[frame[0]]

    def frame(self, frame):
        angle = self.angle(frame)
        if angle not in self.turns:
            t = math.radians(angle)
            along, across = np.array([math.cos(t), math.sin(t)]), np.array([math.sin(t), -math.cos(t)])
            # the grip a pixel inside the fist (the hand is drawn over it), drawn at a whole pixel and moved
            self.turns[angle] = self.laid.draw(np.array([32.0, 32.0]) - along * 1.5, along, across, self.scale)
        wrist = np.array(body()[1][frame]["l_wrist"])
        out = shifted(self.turns[angle], int(math.floor(wrist[0])) - 32, int(math.floor(wrist[1])) - 32)
        out[in_front_of("l", frame, self.after)] = 0
        return out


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


class Instrument(OffHand):
    """an instrument carried as a weapon (the musician's bow is a lyre, not a bow to sling): held as the off-hand
    things are, hanging from the near hand, where it shows in every way"""
    archetype = "instrument in the hand"
    SIZE = 13


INSTRUMENTS = ("musician", "lyre", "lute", "harp", "flute", "drum", "horn of")


def off_hand(name):
    return any(word in name for word in OFF_HAND)


BEHIND = {0: True, 1: False, 2: False, 3: True}  # on the back: drawn over the body facing north and west only
EVERYWHERE = {0: True, 1: True, 2: True, 3: True}  # held: the body in front of it is cut away in the layer


def choose(sprites, entry, pal):
    if entry["slot"] == "shield":
        item = OffHand(sprites, entry, pal) if off_hand(entry["name"]) else OnTheArm(sprites, entry, pal)
    else:
        kind = kind_of(entry)
        if any(word in entry["name"] for word in INSTRUMENTS):
            item = Instrument(sprites, entry, pal)
        elif kind in ("wand", "rod"):
            item = InHand(sprites, entry, pal)
        else:
            item = Slung(sprites, entry, pal, kind=kind)
            item.archetype = {"bow": "bow on the back", "crossbow": "crossbow on the back",
                              "heavy": "weapon on the back, head up", "pole": "pole on the back"}.get(kind, item.archetype)
    # how the client draws the layer, by way: True over the body, False behind it
    item.on_top = EVERYWHERE if isinstance(item, Held) else BEHIND
    return item
