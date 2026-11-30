# Paper doll v4 (exploration): weapons and shields by RETRIEVAL from the official outfits.
#
# The official outfits already carry weapons and shields, drawn by Tibia's artists in all 72 frames (4 ways,
# standing and 8 walking phases, on foot and mounted) on the Citizen's skeleton: the Warrior's sword on the back,
# the Barbarian's axe, the Knight's sword in the hand, the Mage's wand, the Arbalester's crossbow, the Demon
# Hunter's round shield... An addon sprite holds only what the addon adds, and only its visible pixels (it is
# drawn over the outfit, so the artist left out what the body hides): where the thing is, how it turns, how it
# bobs in the walk and what the body hides come for free.
#
# The library (DONORS) is every such addon, found by diffing (an addon frame IS the diff against the base
# outfit) and classified by shape and position (detect.py in the exploration folder; picked by eye on the
# contact sheets), its weapon or shield pixels picked out frame by frame (Donor.frame). An item takes the donor of
# its family (FAMILY_OF: sword, dagger, sabre, axe, club, hammer, staff, wand, spear, scythe, bow, crossbow,
# shield round / kite) and is drawn in it in one of two ways, frame by frame:
#   - "recolour": the donor's own pixels, its colour groups (clusters over all its frames, so a group is the same
#     part in every frame: blade, hilt, gem) given the item's groups (largest to largest), each pixel's tone its
#     rank in the donor's shading of its group on the item group's ramp; the black outline kept;
#   - "shape": the item's own icon laid in the donor's pose: the donor's weapon gives the axis (its long axis,
#     which end is the grip, which side the blade), length and place in that frame; the icon, turned so that its
#     grip and head match, gives the shape and colours; the donor's occlusion is kept (only what the donor shows
#     over the body, plus what lies off the body). A shield's face is the icon put by an affine map on the donor
#     shield's own ellipse (upright kept), so its emblem reads.
# "shape" is used in a way (and its walk and mount) when the donor's weapon is shown nearly whole there (not hidden
# behind the body); otherwise the donor's visible pixels are recoloured (only a hilt peeking over the shoulder).
#
#   make_v4(sprites, entry) -> RetrievedCarried (.frame(f) -> 64x64x4 uint8, .on_top) or None
import math
import os

import numpy as np
from PIL import Image
from scipy import ndimage

from outfit_parts import FRAMES, frame_of, luma

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT2 = math.sqrt(2)
EIGHT = np.ones((3, 3), bool)

# ------------------------------------------------------------------ the library of official carried things
# key: look, addon, family, how its pixels are picked from the addon (pick), its grip end (grip: which end of
# its long axis is held, "auto" = the thinner end), and the ways it is carried in
DONORS = {
    "warrior_sword": dict(look=134, addon=2, family="sword", pick="long", grip="up"),
    "pirate_sabre": dict(look=151, addon=1, family="sabre", pick="long"),
    "assassin_dagger": dict(look=152, addon=2, family="dagger", pick="all"),
    "barbarian_axe": dict(look=143, addon=1, family="axe", pick="all", grip="down"),
    "doom_hammer": dict(look=1713, addon=1, family="hammer", pick="long"),
    "beggar_club": dict(look=153, addon=2, family="club", pick="largest"),
    "draccoon_mace": dict(look=1722, addon=2, family="club", pick="long"),
    "winter_staff": dict(look=853, addon=2, family="staff", pick="long"),
    "mage_wand": dict(look=130, addon=1, family="wand", pick="all"),
    "brotherhood_scythe": dict(look=278, addon=1, family="scythe", pick="largest"),
    "nightmare_lance": dict(look=268, addon=2, family="spear", pick="line", grip="shape", anchor="head"),
    "archer_bow": dict(look=1618, addon=2, family="bow", pick="largest"),
    "arbalester_crossbow": dict(look=1449, addon=1, family="crossbow", pick="largest"),
    "demonhunter_shield": dict(look=289, addon=2, family="shield_round", pick="largest"),
    "nightmare_shield": dict(look=268, addon=2, family="shield_kite", pick="notline"),
    "dragonknight_shield": dict(look=1444, addon=1, family="shield_round", pick="blob"),
}

_cache = {}


def _components(alpha):
    lab, n = ndimage.label(alpha, EIGHT)
    out = []
    for k in range(1, n + 1):
        m = lab == k
        ys, xs = np.nonzero(m)
        if len(xs) < 4:
            continue
        p = np.stack([xs, ys], 1).astype(float)
        p -= p.mean(0)
        ev, evec = np.linalg.eigh(p.T @ p / len(p) + np.eye(2) * 1e-6)
        pr, pw = p @ evec[:, 1], p @ evec[:, 0]
        out.append(dict(mask=m, n=len(xs), L=pr.max() - pr.min() + 1, W=pw.max() - pw.min() + 1))
    return out


def _pick(alpha, how):
    comps = _components(alpha)
    if not comps:
        return np.zeros_like(alpha)
    if how == "all":
        out = np.zeros_like(alpha)
        for c in comps:
            out |= c["mask"]
        return out
    if how == "largest":
        return max(comps, key=lambda c: c["n"])["mask"]
    if how == "long":
        return max(comps, key=lambda c: c["L"] * min(3.0, c["L"] / c["W"]))["mask"]
    if how in ("line", "notline"):
        line = _line_part(alpha)
        if how == "line":
            return _pick(line, "largest")
        return _pick(alpha & ~ndimage.binary_dilation(line, EIGHT), "blob")
    if how == "blob":
        good = [c for c in comps if c["n"] >= 20]
        good = good or comps
        return max(good, key=lambda c: c["n"] / (c["L"] / c["W"]) ** 2)["mask"]
    raise ValueError(how)


def _line_part(alpha, reach=1.6):
    """the pixels of a mask near its longest straight line (a lance's shaft across a shield), with what sticks out
    of the line's ends within 2.5 pixels (the head)"""
    ys, xs = np.nonzero(alpha)
    if len(xs) < 6:
        return alpha.copy()
    p = np.stack([xs + 0.5, ys + 0.5], 1)
    best = None
    for deg in range(0, 180, 3):
        t = math.radians(deg)
        n = np.array([-math.sin(t), math.cos(t)])
        off = p @ n
        hist = np.bincount(np.round(off * 2).astype(int) - int(np.round(off.min() * 2)))
        k = np.convolve(hist, np.ones(6), "same")
        j = int(k.argmax())
        if best is None or k[j] > best[0]:
            best = (k[j], n, (j + int(np.round(off.min() * 2))) / 2.0)
    _, n, c = best
    near = np.abs(p @ n - c) <= reach
    out = np.zeros_like(alpha)
    out[ys[near], xs[near]] = True
    return out


class Donor:
    """an official outfit's carried thing, frame by frame: picture (64x64 RGBA, only its pixels) and the donor's
    body (its base outfit's alpha)"""

    def __init__(self, sprites, key):
        spec = DONORS[key]
        self.key, self.spec = key, spec
        self.family = spec["family"]
        self.pictures, self.bodies = {}, {}
        for f in FRAMES:
            add = np.array(frame_of(sprites, spec["look"], f, addon=spec["addon"]))
            keep = _pick(add[..., 3] > 0, spec["pick"])
            pic = np.zeros_like(add)
            pic[keep] = add[keep]
            self.pictures[f] = pic
            self.bodies[f] = np.array(frame_of(sprites, spec["look"], f))[..., 3] > 0

    @classmethod
    def get(cls, sprites, key):
        k = ("donor", key)
        if k not in _cache:
            _cache[k] = cls(sprites, key)
        return _cache[k]


# ------------------------------------------------------------------ geometry of a donor's thing in one frame

def outline_of(rgba):
    """the outline pixels (near black) of a picture"""
    return (rgba[..., 3] > 0) & (luma(rgba[..., :3].astype(np.float32)) < 26)


def axis_of(alpha):
    """(centre, unit long axis, length along it, width across it) of a mask's pixels"""
    ys, xs = np.nonzero(alpha)
    p = np.stack([xs + 0.5, ys + 0.5], 1)
    c = p.mean(0)
    q = p - c
    ev, evec = np.linalg.eigh(q.T @ q / len(q) + np.eye(2) * 1e-6)
    d = evec[:, 1]
    u, v = q @ d, q @ evec[:, 0]
    return c, d, float(u.max() - u.min() + 1), float(v.max() - v.min() + 1), u, v


# the end of the long axis that is the head (away from the grip): the heavier end for axes, clubs, staffs, spears;
# a sword's heavier end is its hilt (the crossguard), its blade tapers to the point
HEAD_HEAVY = {"axe", "club", "hammer", "staff", "wand", "scythe", "spear", "pole", "crossbow"}


def pose_of(alpha, family, grip_rule="hand", frame=None):
    """the pose of an elongated thing: grip point, unit vector grip -> head, unit across toward its blade side
    (where the head reaches out further from the axis), length. Which end is the grip: the one nearer a hand of
    the fitted body in that frame ("hand"), the upper one ("up": the Warrior's hilt over the shoulder), the lower
    one ("down": the Barbarian's axe, head up), or the thinner one ("shape")"""
    c, d, length, width, u, v = axis_of(alpha)
    lo, hi = u.min(), u.max()
    a_end, b_end = c + d * lo, c + d * hi
    if grip_rule == "up":
        head_at_b = b_end[1] > a_end[1]
    elif grip_rule == "down":
        head_at_b = b_end[1] < a_end[1]
    elif grip_rule == "hand" and frame is not None:
        from paperdoll_carried import body
        j = body()[1][frame]
        wrists = [np.array(j["l_wrist"]), np.array(j["r_wrist"])]
        da = min(np.hypot(*(a_end - w)) for w in wrists)
        db = min(np.hypot(*(b_end - w)) for w in wrists)
        head_at_b = da <= db
    else:
        third = (hi - lo) / 3.0
        end_a, end_b = u < lo + third, u > hi - third
        wa = (v[end_a].max() - v[end_a].min()) if end_a.any() else 0
        wb = (v[end_b].max() - v[end_b].min()) if end_b.any() else 0
        na, nb = end_a.sum(), end_b.sum()
        heavy_b = (nb + wb * 2) > (na + wa * 2)
        head_at_b = heavy_b if family in HEAD_HEAVY else not heavy_b
    if not head_at_b:
        d, u, lo, hi = -d, -u, -hi, -lo
    grip = c + d * lo
    across = np.array([-d[1], d[0]])
    v = (np.stack(np.nonzero(alpha)[::-1], 1) + 0.5 - c) @ across
    head = u > hi - (hi - lo) * 0.4
    shaft = u < lo + (hi - lo) * 0.55
    if head.any() and shaft.any() and v[head].mean() < np.median(v[shaft]):
        across = -across
    return grip, d, across, length


# ------------------------------------------------------------------ the item's icon, canonical

def canonical_item(sprites, entry, family):
    """the item's icon turned grip up and left, head down and right, its blade (an axe's, a scythe's) at +v
    (up and right): a square RGBA picture"""
    from paperdoll_carried import canonical, along_across
    square = canonical(sprites, entry)
    a = np.array(square)[..., 3] > 0
    u, v = along_across(a)
    lo, hi = u.min(), u.max()
    third = (hi - lo) / 3.0
    top, bottom = (u < lo + third), (u > hi - third)
    wt = (v[top].max() - v[top].min()) if top.any() else 0
    wb = (v[bottom].max() - v[bottom].min()) if bottom.any() else 0
    heavy_bottom = (bottom.sum() + wb * 2) > (top.sum() + wt * 2)
    if family in HEAD_HEAVY and not heavy_bottom and entry["id"] not in KEEP_TURN:
        square = square.transpose(Image.ROTATE_180)
    a = np.array(square)[..., 3] > 0
    u, v = along_across(a)
    lo, hi = u.min(), u.max()
    head = u > lo + (hi - lo) * 0.6
    shaft = u < lo + (hi - lo) * 0.45
    if head.any() and shaft.any() and v[head].mean() < np.median(v[shaft]) - 0.5:
        square = square.transpose(Image.TRANSPOSE)
    return square


KEEP_TURN = set()
MAX_SCALE = 0.85
BORROW = {2: 0, 0: 2, 1: 3, 3: 1}  # the opposite way: the same line on the screen for what is on the back
BORROWS = {"sword", "axe"}  # carried on the back: hidden going south and east, whole going north and west
THIN = {"spear", "staff", "wand"}  # donors thinner than any item's head: their length alone sets the size


# ------------------------------------------------------------------ colours: the donor's groups -> the item's

def _groups(pixels, k):
    from paperdoll_kit import clusters
    labels, centres = clusters(pixels, k)
    sizes = np.bincount(labels, minlength=len(centres))
    order = np.argsort(-sizes)
    return labels, centres, order


def _features(pixels):
    from paperdoll_kit import hsv_of
    h, s, v = hsv_of(pixels)
    w = np.clip(s * 1.6, 0, 1)
    return np.stack([np.cos(2 * np.pi * h) * w, np.sin(2 * np.pi * h) * w, v * 0.7], -1)


class Recolour:
    """the donor's colour groups (two, over all its frames, so a group is the same part in every frame) given the
    item's ramps (paperdoll_kit.palette: the largest group its main ramp, the second its accent): a pixel's tone
    is its rank in the donor group's shading, on the item's ramp"""

    def __init__(self, donor, pal, k=2):
        pix = []
        for f, pic in donor.pictures.items():
            inner = (pic[..., 3] > 0) & ~outline_of(pic)
            pix.append(pic[inner][:, :3])
        dpix = np.concatenate(pix).astype(np.float32)
        dl, dc, dorder = _groups(dpix, k)
        self.dcentres = dc
        ramps = [np.asarray(pal["main"], float)]
        ramps.append(np.asarray(pal["accent"], float) if pal["accent"] is not None else np.asarray(pal["main"]) * 0.8)
        self.tables = {}
        for rank, j in enumerate(dorder):
            mine = dpix[dl == j]
            if len(mine):
                self.tables[j] = (np.sort(luma(mine)), ramps[min(rank, len(ramps) - 1)])

    def apply(self, pic):
        out = pic.copy()
        inner = (pic[..., 3] > 0) & ~outline_of(pic)
        if not inner.any():
            return out
        px = pic[inner][:, :3].astype(np.float32)
        f = _features(px)
        lab = np.argmin(((f[:, None, :] - self.dcentres[None]) ** 2).sum(-1), 1)
        l = luma(px)
        res = px.copy()
        for j, (sorted_l, ramp) in self.tables.items():
            m = lab == j
            if not m.any():
                continue
            rank = (np.searchsorted(sorted_l, l[m]) + 0.5) / max(1, len(sorted_l))
            idx = np.clip(np.floor(rank * len(ramp)), 0, len(ramp) - 1).astype(int)
            res[m] = ramp[idx]
        out[inner, :3] = np.clip(res, 0, 255).astype(np.uint8)
        return out


# ------------------------------------------------------------------ the item drawn in a donor

# a way is drawn in "shape" when its standing donor is this long (a share of its longest way): a thing in the hand
# shows nearly whole in every way, one on the back only peeks out over the shoulder going south and east
SHAPE_SHARE = {"sword": 0.6, "axe": 0.6, "club": 0.3, "staff": 0.3, "hammer": 0.3, "wand": 0.3, "spear": 0.3,
               "bow": 0.4, "crossbow": 2.0, "dagger": 0.3, "sabre": 0.3, "scythe": 2.0, "shield_kite": 0.5,
               "shield_round": 0.5}
SHIELD_FLAT = 0.0  # the shield's ellipse, its short axis over its long: thinner is seen edge on


def best_shift(a, b, reach=5):
    """the whole-pixel shift (dx, dy) that lays mask a best on mask b"""
    best, at = -1, (0, 0)
    for dy in range(-reach, reach + 1):
        for dx in range(-reach, reach + 1):
            s = np.roll(np.roll(a, dy, 0), dx, 1)
            n = int((s & b).sum())
            if n > best:
                best, at = n, (dx, dy)
    return at


def clip_to_donor(picture, donor_pic, donor_body, body=None):
    """what of a new picture the body hides, as the donor's artist hid it: on the donor's body only where the donor's
    own thing is drawn over the body (grown 2 pixels); where the donor's bulk (a helmet, pauldrons) hid it but the
    paper doll's body (`body`, the Citizen's) is not there, it shows"""
    dal = donor_pic[..., 3] > 0
    front = ndimage.binary_dilation(dal & donor_body, EIGHT, iterations=2)
    hiding = donor_body if body is None else donor_body & ndimage.binary_dilation(body, EIGHT)
    keep = ~hiding | front | dal
    out = picture.copy()
    out[~keep] = 0
    return out


def citizen(sprites, frame):
    """the paper doll's body in a frame: the Citizen's alpha (the body 3200 is the Citizen undressed)"""
    k = ("citizen", frame)
    if k not in _cache:
        _cache[k] = np.array(frame_of(sprites, 128, frame))[..., 3] > 0
    return _cache[k]


class RetrievedCarried:
    archetype = "retrieved"

    def __init__(self, sprites, entry, donor_key, mode="auto"):
        from paperdoll_kit import icon
        self.sprites, self.entry = sprites, entry
        self.key = "item_%d" % entry["id"]
        self.item_id, self.name, self.slot = entry["id"], entry["name"], entry["slot"]
        self.donor = Donor.get(sprites, donor_key)
        self.family = self.donor.family
        self.archetype = "retrieved: %s (%s)" % (donor_key, mode)
        from paperdoll_kit import palette
        self.icon = np.array(icon(sprites, entry["id"]))
        self.recolour = Recolour(self.donor, palette(sprites, entry["id"]))
        self.mode = mode
        self.on_top = {0: True, 1: True, 2: True, 3: True}
        self._shape_ways = None
        self._laid = None
        self._cache = {}

    # which (way, mounted) are drawn in shape
    def shape_ways(self):
        if self._shape_ways is None:
            lengths = {}
            for way in range(4):
                for mounted in (False, True):
                    pic = self.donor.pictures[(way, False, 0, mounted)]
                    al = (pic[..., 3] > 0)
                    lengths[(way, mounted)] = axis_of(al)[2] if al.sum() >= 6 else 0.0
            top = max(lengths.values()) or 1.0
            share = SHAPE_SHARE.get(self.family, 0.6)
            if self.mode == "recolour":
                self._shape_ways = set()
            elif self.mode == "shape":
                self._shape_ways = {k for k, l in lengths.items() if l > 0}
            else:
                self._shape_ways = {k for k, l in lengths.items() if l >= share * top}
                if self.family.startswith("shield"):  # a shield seen edge on keeps the donor's own drawing
                    self._shape_ways = {k for k in self._shape_ways if self.flatness(k) >= SHIELD_FLAT}
            self.lengths = lengths
        return self._shape_ways

    def flatness(self, key):
        al = self.donor.pictures[(key[0], False, 0, key[1])][..., 3] > 0
        if al.sum() < 6:
            return 0.0
        ev = np.linalg.eigvalsh(_moments(al)[1])
        return float(math.sqrt(max(ev[0], 1e-6) / max(ev[1], 1e-6)))

    def laid(self):
        if self._laid is None:
            from paperdoll_carried import Laid
            square = canonical_item(self.sprites, self.entry, self.family)
            self._laid = Laid(square, "middle" if self.family in ("bow", "crossbow") else "shaft",
                              0.22 if self.family in ("bow", "crossbow", "wand") else 0.3)
        return self._laid

    def shaped(self, frame):
        """the item's icon in the donor's pose in one frame"""
        pic = self.donor.pictures[frame]
        al = pic[..., 3] > 0
        stand = (frame[0], False, 0, frame[3])
        sal = self.donor.pictures[stand][..., 3] > 0
        if al.sum() >= 6 and axis_of(al)[2] >= 0.85 * axis_of(sal)[2]:
            grip, along, across, length = pose_of(al, self.family, self.donor.spec.get("grip", "hand"), frame)
        else:
            grip, along, across, length = pose_of(sal, self.family, self.donor.spec.get("grip", "hand"), stand)
            dx, dy = best_shift(sal, al) if al.any() else (0, 0)
            grip = grip + np.array([dx, dy])
        laid = self.laid()
        # as long as the donor's, but never drawn bigger than the icon nor much wider than the donor's thing
        width = axis_of(sal if sal.sum() >= al.sum() else al)[3]
        biggest = 1.15 if self.family == "spear" else MAX_SCALE  # a lance spans the donor's whole lance
        cap = (width + 4.0) / laid.width if self.family not in THIN else biggest
        scale = max(0.2, min((length - 1.0) / laid.length, biggest, cap))
        start = grip + along * 0.5
        if self.donor.spec.get("anchor") == "head":  # a lance held low: its head where the donor's is
            start = grip + along * (length - 0.5 - laid.length * scale)
        out = laid.draw(start, along, across, scale)
        return clip_to_donor(out, pic, self.donor.bodies[frame], citizen(self.sprites, frame))

    def borrowed(self, frame):
        """a way where the donor's thing is mostly hidden (the Warrior's sword going south: only its hilt peeks
        over the shoulder): the item laid as in the opposite way, where it shows whole (Tibia draws what is on the
        back facing the viewer both ways, so the line on the screen is the same), moved so that its end that
        peeks out is where the donor's visible pixels are, and hidden by the body as the donor is"""
        src = (BORROW[frame[0]], frame[3])
        stand = (frame[0], False, 0, frame[3])
        key = ("borrow", stand)
        if key not in self._cache:
            sal = self.donor.pictures[stand][..., 3] > 0
            ssal = self.donor.pictures[(src[0], False, 0, src[1])][..., 3] > 0
            grip, along, across, length = pose_of(ssal, self.family, self.donor.spec.get("grip", "hand"),
                                                  (src[0], False, 0, src[1]))
            laid = self.laid()
            width = axis_of(ssal)[3]
            scale = max(0.2, min((length - 1.0) / laid.length, MAX_SCALE, (width + 4.0) / laid.width))
            ys, xs = np.nonzero(sal)
            pts = np.stack([xs + 0.5, ys + 0.5], 1)
            t = pts @ along
            perp = np.array([-along[1], along[0]])
            c = float(np.median(pts @ perp))
            span = laid.length * scale
            if along[1] < 0:  # head up: the head peeks, its end where the donor's upper end is
                start_t = t.max() - span
            else:  # grip up: the grip peeks
                start_t = t.min()
            start = along * start_t + perp * c
            self._cache[key] = (laid.draw(start, along, across, scale), sal)
        picture, sal = self._cache[key]
        al = self.donor.pictures[frame][..., 3] > 0
        if frame != stand:
            dx, dy = best_shift(sal, al) if al.any() else (0, 0)
            from paperdoll_carried import shifted
            picture = shifted(picture, dx, dy)
        # behind the body: only off the paper doll's body, or where the donor itself shows its thing
        out = picture.copy()
        out[citizen(self.sprites, frame) & ~al] = 0
        return out

    def frame(self, frame):
        if frame not in self._cache:
            ways = self.shape_ways()
            if (frame[0], frame[3]) in ways:
                out = self.shield_shaped(frame) if self.family.startswith("shield") else self.shaped(frame)
            elif (self.family in BORROWS and self.mode == "auto" and (BORROW[frame[0]], frame[3]) in ways
                  and (self.donor.pictures[(frame[0], False, 0, frame[3])][..., 3] > 0).sum() >= 4):
                out = self.borrowed(frame)
            else:
                out = self.recolour.apply(self.donor.pictures[frame])
            self._cache[frame] = out
        return self._cache[frame]


def _sqrtm(c):
    ev, evec = np.linalg.eigh(c)
    return evec @ np.diag(np.sqrt(np.maximum(ev, 1e-6))) @ evec.T


def _moments(alpha):
    ys, xs = np.nonzero(alpha)
    p = np.stack([xs + 0.5, ys + 0.5], 1)
    c = p.mean(0)
    q = p - c
    return c, q.T @ q / len(q)


def affine_draw(rgba, inside, m, at, keep=0.3, samples=4):
    """a picture drawn by the 2x2 map m (screen = m @ (picture - its centre) + at): each new pixel the most
    common colour of the samples inside the item, kept where they cover `keep` of it, then Tibia's black edge"""
    h, w = inside.shape
    centre = np.array(_moments(inside)[0])
    corners = np.array([m @ (np.array([x, y]) - centre) + at for x in (0, w) for y in (0, h)])
    x0, y0 = np.maximum(np.floor(corners.min(0)).astype(int) - 1, 0)
    x1, y1 = np.minimum(np.ceil(corners.max(0)).astype(int) + 2, 64)
    out = np.zeros((64, 64, 4), np.uint8)
    if x1 <= x0 or y1 <= y0:
        return out
    inv = np.linalg.inv(m)
    code = (rgba[..., 0].astype(np.int64) << 16) | (rgba[..., 1].astype(np.int64) << 8) | rgba[..., 2]
    steps = (np.arange(samples) + 0.5) / samples
    gy, gx = np.mgrid[y0:y1, x0:x1]
    qx, qy = np.broadcast_arrays(gx[..., None, None] + steps[None, None, None, :] - at[0],
                                 gy[..., None, None] + steps[None, None, :, None] - at[1])
    sx = np.floor(inv[0, 0] * qx + inv[0, 1] * qy + centre[0]).astype(int)
    sy = np.floor(inv[1, 0] * qx + inv[1, 1] * qy + centre[1]).astype(int)
    valid = (sx >= 0) & (sy >= 0) & (sx < w) & (sy < h)
    sx, sy = np.where(valid, sx, 0), np.where(valid, sy, 0)
    valid &= inside[sy, sx]
    n = samples * samples
    valid, codes = valid.reshape(y1 - y0, x1 - x0, n), code[sy, sx].reshape(y1 - y0, x1 - x0, n)
    for ty, tx in zip(*np.nonzero(valid.mean(-1) >= keep)):
        values, counts = np.unique(codes[ty, tx][valid[ty, tx]], return_counts=True)
        c = int(values[counts.argmax()])
        out[y0 + ty, x0 + tx] = ((c >> 16) & 255, (c >> 8) & 255, c & 255, 255)
    from paperdoll_carried import outlined
    return outlined(out)


def shield_shaped(self, frame):
    """the item's face put on the donor shield's ellipse (the map from the icon's second moments to the donor's
    with no turn: upright stays upright), at the donor shield's middle, clipped as the donor is"""
    from paperdoll_carried import inside_of
    pic = self.donor.pictures[frame]
    al = pic[..., 3] > 0
    stand = (frame[0], False, 0, frame[3])
    sal = self.donor.pictures[stand][..., 3] > 0
    if al.sum() >= 0.85 * sal.sum():
        c, cov = _moments(al)
    else:
        c, cov = _moments(sal)
        dx, dy = best_shift(sal, al) if al.any() else (0, 0)
        c = c + np.array([dx, dy])
    inside = inside_of(self.icon)
    ic, icov = _moments(self.icon[..., 3] > 0)
    # the donor's ellipse is the shield's plane seen in this frame (a round face seen at a slant); the icon goes
    # on that plane keeping its own proportions (a tower shield stays tall), as big as the donor's by area
    m = _sqrtm(cov) / max(1e-6, np.linalg.det(icov)) ** 0.25
    out = affine_draw(self.icon, inside, m, c)
    return clip_to_donor(out, pic, self.donor.bodies[frame], citizen(self.sprites, frame))


RetrievedCarried.shield_shaped = shield_shaped


# ------------------------------------------------------------------ which donor an item takes

def family_of(entry):
    from paperdoll_carried import kind_of, off_hand, INSTRUMENTS
    from paperdoll_kit import words
    name = entry["name"]
    if entry["slot"] == "shield":
        if off_hand(name):
            return None
        return "shield"
    if any(w in name for w in INSTRUMENTS):
        return None
    kind = kind_of(entry)
    if kind == "bow":
        return "bow"
    if kind == "crossbow":
        return "crossbow"
    if kind == "wand":
        return "wand"
    if kind == "rod":
        return "wand"
    if kind == "dagger":
        return "dagger"
    if kind == "pole":
        if words(name, "scythe", "sickle"):
            return "scythe"
        if words(name, "staff"):
            return "staff"
        return "spear"
    if kind == "heavy":
        if words(name, "hammer", "maul", "pick"):
            return "hammer"
        if entry.get("weapon") == "axe" or words(name, "axe", "hatchet", "chopper", "cleaver"):
            return "axe"
        return "club"
    if words(name, "sabre", "saber", "scimitar", "cutlass", "katana", "falchion"):
        return "sabre"
    return "sword"


FAMILY_DONOR = {"sword": "warrior_sword", "sabre": "pirate_sabre", "dagger": "assassin_dagger",
                "axe": "barbarian_axe", "hammer": "doom_hammer", "club": "beggar_club", "staff": "winter_staff",
                "wand": "mage_wand", "scythe": "brotherhood_scythe", "spear": "nightmare_lance",
                "bow": "archer_bow", "crossbow": "arbalester_crossbow"}


SHIELD_DONOR = os.environ.get("V4_SHIELD_DONOR", "")


def donor_for(sprites, entry):
    fam = family_of(entry)
    if fam is None:
        return None
    if fam == "shield":
        from paperdoll_kit import icon
        a = np.array(icon(sprites, entry["id"]))[..., 3] > 0
        ys, xs = np.nonzero(a)
        tall = (ys.max() - ys.min() + 1) / float(xs.max() - xs.min() + 1)
        if SHIELD_DONOR:
            return SHIELD_DONOR
        # the Demon Hunter's round shield on the back shows the face in all four ways (the Nightmare's kite on the
        # arm is hidden by the body going north and west, and seen edge on going south): every shield takes it
        return "demonhunter_shield"
    return FAMILY_DONOR[fam]


def make_v4(sprites, entry, mode="auto"):
    if entry["slot"] not in ("weapon", "shield"):
        return None
    key = donor_for(sprites, entry)
    if key is None:
        return None
    return RetrievedCarried(sprites, entry, key, mode)
