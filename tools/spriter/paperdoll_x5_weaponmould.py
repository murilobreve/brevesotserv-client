# Paper doll x5 "weaponmould": weapons as MOULDS of the official addon weapons.
#
# Every weapon family takes ONE official addon weapon (its donor), chosen because its pose reads in all four ways
# (a weapon in the hand shows whole facing south and east, where one slung on the back only peeks over the shoulder,
# which is where paperdoll_v4_retrieval_carried lost with the Warrior's sword and the Barbarian's axe):
#   sword, sabre      Champion 633/2: down at the side going south, along the hip going east, raised going north;
#                     going west it is raised behind the head (hilt over the shoulder, point at the top left: the
#                     pose is given by hand there, the rest of the sword is hidden by the body as the donor hides it)
#   axe, hammer,      Doom Knight 1713/1: held out to the side going south, across the chest going east, raised
#   scythe            going north and over the head going west
#   club, mace        Beggar 153/2 (as v4, which won there)
#   staff             Flamefury Mage 1680/2 (the sceptre in the hand)
#   wand, rod         Mage 130/1
#   dagger, sickle    Assassin 152/2
#   spear, halberd    Jouster 1331/1 (the Nightmare's lance crosses the face going south)
#   bow               Armoured Archer 1618/2 (the bow's two limbs, the quiver left out: v4 kept one limb)
#   crossbow          Arbalester 1449/1 (the crossbow only, not the quiver nor the bolts)
# The donor's weapon pixels are picked out frame by frame (all 72: 4 ways, standing, 8 walking phases, on foot and
# mounted) by its colours (the artist's own colour set, seeded in its standing frames) and its mask channels, and
# the item is drawn in one of two ways:
#   - "paint" (bows, crossbows: the family's shape is the item's): the donor's own pixels painted as the client
#     paints outfits (paperdoll_molds.paint): a pixel's grey (its luma over its part's lit grey) times the item's
#     colour for that part (the donor's colour groups, largest first, take the icon's colour groups, largest first);
#   - "shape" (the rest: RESHAPED, the blade or head is the icon's own): the icon laid in the donor's pose. In each
#     frame the donor weapon's axis, which end is its head (per way), its length give where the icon goes; the icon,
#     turned grip to grip and head to head, is resampled on that axis, its head where the donor's head is (its grip
#     in the hand for swords and daggers). A weapon shorter than its true length in a frame is drawn whole when its
#     grip end is at the donor's body (hidden, the body hides it again) and foreshortened otherwise (pointed at the
#     viewer). What the body hides of the donor's weapon it hides of the item. A walking frame keeps its own pose
#     (the swing) when it is close to the standing one, else the standing pose moved with the arm.
# Weapons are kept off the face: going south, east and west a weapon pixel on the face (the head's skin and the
# pixel around it) is dropped (it passes behind the head); over the hair it may pass.
#
#   make_x5(sprites, entry) -> WeaponMould (.frame(f) -> 64x64x4 uint8, .on_top {way: bool}) or None
#   environment WM_<FAMILY>=<donor key> picks another donor for a family (to compare), e.g. WM_SWORD=arena_sword
import math
import os

import numpy as np
from scipy import ndimage

from outfit_parts import FRAMES, HEAD, frame_of, luma, mask_labels

HERE = os.path.dirname(os.path.abspath(__file__))
EIGHT = np.ones((3, 3), bool)
ROOT2 = math.sqrt(2)
_cache = {}

# ------------------------------------------------------------------ the donors
# look, addon; channels: the mask channels its weapon may use (0 = baked colour); seed: how its weapon is found in
# the standing frames to learn its colours ("long": the most elongated piece, "largest", "lowest", "pieces": every
# piece of the weapon colours); parts: colour groups of the weapon (blade, grip...); mode: paint or shape;
# head: per way, the end of the axis that is the weapon's head ("up", "down", "left", "right" on the screen, or
# "far": the end away from the hand)
DONORS = {
    "arena_sword": dict(look=884, addon=1, channels=(0, 4), seed="long", seed_ways=(2, 1), filter="single", parts=2, mode="shape",
                        head={2: "left", 1: "left", 0: "up", 3: "up"}),
    "champion_sword": dict(look=633, addon=2, channels=(0,), seed="long", seed_ways=(2, 1, 0), filter="line",
                           parts=2, mode="shape", head={2: "down", 1: "right", 0: "up", 3: "left"},
                           # facing west the sword is raised behind the head: its hilt over the right shoulder (a
                           # piece of another colour), its point peeking out at the top left
                           pose={3: ((49.0, 32.0), (27.5, 29.0))}),
    "norseman_trident": dict(anchor="head", look=251, addon=1, channels=(0, 2), seed="long", filter="line", parts=2,
                             mode="shape", head={2: "up", 1: "up", 0: "up", 3: "up"}),
    "warrior_sword": dict(look=134, addon=2, channels=(0,), seed="long", parts=2, mode="shape",
                          head={2: "down", 1: "down", 0: "down", 3: "down"}),
    "beggar_club": dict(anchor="head", look=153, addon=2, channels=(0,), seed="long", parts=1, mode="shape",
                        head={2: "up", 1: "up", 0: "up", 3: "up"}),
    "doom_hammer": dict(anchor="head", look=1713, addon=1, channels=(0, 2), seed="long", parts=2, mode="shape",
                        head={2: "left", 1: "up", 0: "up", 3: "up"}),
    "flamefury_sceptre": dict(anchor="head", look=1680, addon=2, channels=(0, 2), seed="long", parts=3, mode="shape",
                              head={2: "up", 1: "up", 0: "up", 3: "up"}),
    "runemaster_staff": dict(anchor="head", look=1384, addon=1, channels=(0,), seed="long", parts=2, mode="shape",
                             head={2: "left", 1: "up", 0: "up", 3: "left"}),
    "winged_staff": dict(anchor="head", look=1831, addon=1, channels=(0,), seed="long", parts=2, mode="shape",
                         head={2: "left", 1: "up", 0: "up", 3: "left"}),
    "mage_wand": dict(look=130, addon=1, channels=(0,), seed="largest", parts=2, mode="shape",
                      head={2: "left", 1: "up", 0: "up", 3: "left"}),
    "assassin_dagger": dict(look=152, addon=2, channels=(0,), seed="pieces", parts=2, mode="shape",
                            head={2: "down", 1: "left", 0: "down", 3: "right"}),
    "brotherhood_scythe": dict(anchor="head", look=278, addon=1, channels=(0,), seed="largest", parts=2, mode="shape",
                               head={2: "up", 1: "up", 0: "up", 3: "up"}),
    "jouster_lance": dict(anchor="head", look=1331, addon=1, channels=(0, 1), seed="long", filter="line", parts=2, mode="shape",
                          head={2: "down", 1: "up", 0: "up", 3: "left"}),
    "nightmare_lance": dict(anchor="head", look=268, addon=2, channels=(0, 2), seed="long", filter="line", parts=2, mode="shape",
                            head={2: "up", 1: "up", 0: "up", 3: "up"}),
    "archer_bow": dict(look=1618, addon=2, channels=(0,), seed="thin", seed_ways=(2, 1), filter="thin", parts=2, mode="paint", head=None),
    "arbalester_crossbow": dict(look=1449, addon=1, channels=(0,), seed="largest", seed_ways=(2, 1), filter="purest", parts=2, mode="paint",
                                head=None),
    "barbarian_axe": dict(anchor="head", look=143, addon=1, channels=(0,), seed="pieces", parts=2, mode="shape",
                          head={2: "up", 1: "up", 0: "up", 3: "up"}),
}
STAND = [(w, False, 0, False) for w in range(4)]


def _components(alpha):
    lab, n = ndimage.label(alpha, EIGHT)
    out = []
    for k in range(1, n + 1):
        m = lab == k
        ys, xs = np.nonzero(m)
        p = np.stack([xs, ys], 1).astype(float)
        p -= p.mean(0)
        ev = np.linalg.eigvalsh(p.T @ p / max(1, len(p)) + np.eye(2) * 1e-6)
        out.append(dict(mask=m, n=len(xs), L=4 * math.sqrt(ev[1]) + 1, W=4 * math.sqrt(ev[0]) + 1,
                        y=float(ys.mean())))
    return out


def _dark(rgb):
    return luma(rgb.astype(np.float32)) < 30


def _codes(rgb):
    rgb = rgb.astype(np.int64)
    return (rgb[..., 0] << 16) | (rgb[..., 1] << 8) | rgb[..., 2]


def _line_of(mask):
    ys, xs = np.nonzero(mask)
    p = np.stack([xs + 0.5, ys + 0.5], 1)
    c = p.mean(0)
    q = p - c
    ev, evec = np.linalg.eigh(q.T @ q / len(q) + np.eye(2) * 1e-6)
    return c, evec[:, 1]


def _filtered(keep, how):
    """the weapon's pieces in a frame: "near" all of them; "line" the longest piece and those on its line (a shaft
    cut in two by the hand); "single" the largest; "thin" all but the round blobs (a quiver beside a bow)"""
    comps = [c for c in _components(keep) if c["n"] >= 2]
    if not comps or how == "near":
        return keep
    out = np.zeros_like(keep)
    if how == "single":
        return max(comps, key=lambda c: c["n"])["mask"]
    if how == "line":
        big = max(comps, key=lambda c: c["L"] * min(3.0, c["L"] / c["W"]))
        c0, d = _line_of(big["mask"])
        n = np.array([-d[1], d[0]])
        for c in comps:
            ys, xs = np.nonzero(c["mask"])
            off = np.abs((np.stack([xs + 0.5, ys + 0.5], 1) - c0) @ n)
            if c is big or (off <= 2.0).mean() >= 0.7:
                out |= c["mask"]
        return out
    if how == "thin":
        for c in comps:
            if c["L"] / c["W"] >= 2.2 or c["n"] <= 10:
                out |= c["mask"]
        return out if out.any() else keep
    raise ValueError(how)


class Donor:
    """an official addon weapon, frame by frame: its pixels (64x64x4, only the weapon), its mask channel, and the
    donor outfit's body alpha (to know what the body hides)"""

    def __init__(self, sprites, key):
        spec = DONORS[key]
        self.key, self.spec = key, spec
        raw = {}
        for f in FRAMES:
            p = np.array(frame_of(sprites, spec["look"], f, addon=spec["addon"]).convert("RGBA"))
            m = mask_labels(frame_of(sprites, spec["look"], f, addon=spec["addon"], layer=1))
            ok = (p[..., 3] > 0) & np.isin(m, spec["channels"])
            p = p.copy()
            p[~ok] = 0
            raw[f] = (p, m)
        # the weapon's colours, from its piece in the standing frames
        colours = set()
        seed_ways = spec.get("seed_ways", (0, 1, 2, 3))
        for f in [(w, False, 0, m) for m in (False, True) for w in seed_ways]:
            p, _ = raw[f]
            al = p[..., 3] > 0
            comps = [c for c in _components(al) if c["n"] >= 4]
            if not comps:
                continue
            how = spec.get("seed_by_way", {}).get(f[0], spec["seed"])
            if how == "long":
                chosen = [max(comps, key=lambda c: c["L"] * min(3.0, c["L"] / c["W"]))]
            elif how == "thin":
                chosen = [c for c in comps if c["L"] / c["W"] >= 2.2] or comps
            elif how == "largest":
                chosen = [max(comps, key=lambda c: c["n"])]
            else:
                chosen = comps
            for c in chosen:
                px = p[c["mask"]][:, :3]
                colours |= set(_codes(px[~_dark(px)]).tolist())
        self.colours = colours
        self.pictures, self.channels, self.bodies, self.raw = {}, {}, {}, {}
        for f in FRAMES:
            p, m = raw[f]
            al = p[..., 3] > 0
            self.raw[f] = np.array(frame_of(sprites, spec["look"], f, addon=spec["addon"]).convert("RGBA"))[..., 3] > 0
            inset = al & np.isin(_codes(p[..., :3]), list(colours))
            dark = al & _dark(p[..., :3])
            keep = inset | (dark & ndimage.binary_dilation(inset, EIGHT))
            if spec.get("filter") == "purest":  # the piece most of whose pixels are the weapon's colours
                comps = [c for c in _components(keep) if c["n"] >= 3]
                if comps:
                    lab, _ = ndimage.label(al, EIGHT)

                    def purity(c):
                        whole = np.isin(lab, np.unique(lab[c["mask"]]))
                        return c["n"] * (c["n"] / float(whole.sum())) ** 3
                    keep = max(comps, key=purity)["mask"]
            else:
                keep = _filtered(keep, spec.get("filter", "near"))
            # pieces far from the weapon's bulk (a stray pixel of the same colour on a belt) are not the weapon
            comps = _components(keep)
            if comps:
                big = max(comps, key=lambda c: c["n"])
                near = ndimage.binary_dilation(big["mask"], EIGHT, iterations=4)
                for c in comps:
                    if c["n"] < 3 or (c["n"] < 0.25 * big["n"] and not (c["mask"] & near).any()):
                        keep &= ~c["mask"]
            pic = np.zeros_like(p)
            pic[keep] = p[keep]
            self.pictures[f] = pic
            self.channels[f] = np.where(keep, m, 0)
            self.bodies[f] = np.array(frame_of(sprites, spec["look"], f).convert("RGBA"))[..., 3] > 0

    @classmethod
    def get(cls, sprites, key):
        k = ("donor", key)
        if k not in _cache:
            _cache[k] = cls(sprites, key)
        return _cache[k]


# ------------------------------------------------------------------ painting: the donor's pixels, the item's colours

def item_groups(sprites, item_id, k=3):
    """the icon's colour groups, largest first: (rgb of its lit side, share)"""
    from paperdoll_kit import clusters, icon
    picture = np.array(icon(sprites, item_id)).astype(np.float32)
    pixels = picture[picture[..., 3] > 0][:, :3]
    pixels = pixels[luma(pixels) > 38]
    if len(pixels) < 8:
        pixels = picture[picture[..., 3] > 0][:, :3]
    labels, _ = clusters(pixels, min(k, len(pixels)))
    sizes = np.bincount(labels)
    out = []
    for g in np.argsort(-sizes):
        if sizes[g] < max(3, 0.05 * len(pixels)):
            continue
        tone = pixels[labels == g]
        lit = tone[luma(tone) >= np.percentile(luma(tone), 55)]
        out.append((lit.mean(0), sizes[g] / float(len(pixels))))
    return out or [(pixels.mean(0), 1.0)]


class Parts:
    """the donor weapon's colour groups over all its frames (a group is the same part in every frame: blade, grip,
    gem), largest first, and each group's lit grey (the template's white point)"""

    def __init__(self, donor):
        from paperdoll_kit import clusters
        pix = []
        for pic in donor.pictures.values():
            inner = (pic[..., 3] > 0) & ~_dark(pic[..., :3])
            pix.append(pic[inner][:, :3])
        pix = np.concatenate(pix).astype(np.float32)
        codes = _codes(pix.astype(np.int64))
        uniq, first, counts = np.unique(codes, return_index=True, return_counts=True)
        colours = pix[first]
        k = min(donor.spec.get("parts", 2), len(colours))
        # cluster the colours weighted by their use (repeat by count, capped)
        rep = np.repeat(colours, np.minimum(counts, 50), 0)
        labels, centres = clusters(rep, k)
        sizes = np.bincount(labels, minlength=k)
        order = list(np.argsort(-sizes))
        lab_of = np.argmin(((self._feat(colours)[:, None, :] - centres[None]) ** 2).sum(-1), 1)
        self.part_of = {int(c): order.index(int(l)) for c, l in zip(uniq, lab_of)}
        self.white = {}
        for rank in range(k):
            sel = np.array([self.part_of[int(c)] == rank for c in uniq])
            if sel.any():
                lum = np.repeat(luma(colours[sel]), counts[sel])
                self.white[rank] = max(40.0, float(np.percentile(lum, 80)))

    @staticmethod
    def _feat(px):
        from paperdoll_kit import hsv_of
        h, s, v = hsv_of(px)
        w = np.clip(s * 1.6, 0, 1)
        return np.stack([np.cos(2 * np.pi * h) * w, np.sin(2 * np.pi * h) * w, v * 0.7], -1)

    def paint(self, pic, groups):
        """the donor's pixels painted: grey (luma over the part's white) times the item's colour of that part"""
        out = pic.copy()
        inner = (pic[..., 3] > 0) & ~_dark(pic[..., :3])
        if not inner.any():
            return out
        ys, xs = np.nonzero(inner)
        px = pic[ys, xs, :3].astype(np.float32)
        codes = _codes(px.astype(np.int64))
        lum = luma(px)
        res = np.empty_like(px)
        for i, c in enumerate(codes):
            rank = self.part_of.get(int(c), 0)
            colour = groups[min(rank, len(groups) - 1)][0]
            grey = lum[i] / self.white.get(rank, 200.0)
            res[i] = colour * grey
        out[ys, xs, :3] = np.clip(res, 0, 255).astype(np.uint8)
        return out


# ------------------------------------------------------------------ the pose of the donor's weapon in a frame

def axis_of(alpha):
    ys, xs = np.nonzero(alpha)
    p = np.stack([xs + 0.5, ys + 0.5], 1)
    c = p.mean(0)
    q = p - c
    ev, evec = np.linalg.eigh(q.T @ q / len(q) + np.eye(2) * 1e-6)
    d = evec[:, 1]
    u, v = q @ d, q @ evec[:, 0]
    return c, d, float(u.max() - u.min() + 1), float(v.max() - v.min() + 1)


SCREEN = {"up": np.array([0.0, -1.0]), "down": np.array([0.0, 1.0]), "left": np.array([-1.0, 0.0]),
          "right": np.array([1.0, 0.0])}


def pose_of(alpha, head):
    """grip point, unit vector grip -> head, unit across toward the head's wider side, length"""
    c, d, length, width = axis_of(alpha)
    if d @ SCREEN[head] < 0:
        d = -d
    ys, xs = np.nonzero(alpha)
    p = np.stack([xs + 0.5, ys + 0.5], 1) - c
    u = p @ d
    lo, hi = u.min(), u.max()
    grip = c + d * lo
    across = np.array([-d[1], d[0]])
    v = p @ across
    top = u > hi - (hi - lo) * 0.35
    shaft = u < lo + (hi - lo) * 0.55
    side = (v[top].mean() - np.median(v[shaft])) if top.any() and shaft.any() else 0.0
    return grip, d, across, length, width, side


def best_shift(a, b, reach=5):
    best, at = -1, (0, 0)
    for dy in range(-reach, reach + 1):
        for dx in range(-reach, reach + 1):
            n = int((np.roll(np.roll(a, dy, 0), dx, 1) & b).sum())
            if n > best:
                best, at = n, (dx, dy)
    return at


def citizen(sprites, frame):
    """the Citizen in a frame (the paper doll's body is the Citizen undressed): alpha and head mask"""
    k = ("citizen", frame)
    if k not in _cache:
        a = np.array(frame_of(sprites, 128, frame).convert("RGBA"))[..., 3] > 0
        if "anatomy" not in _cache:
            from outfit_parts import Anatomy
            _cache["anatomy"] = Anatomy(sprites, 128)
        z = _cache["anatomy"].zones(frame)
        hair = mask_labels(frame_of(sprites, 128, frame, layer=1)) == HEAD
        # the face: the head's skin (the hair is the head's mask colour; a weapon may pass over the hair)
        face = a & (z == HEAD) & ~hair
        _cache[k] = (a, ndimage.binary_dilation(face, EIGHT) & a & (z == HEAD))
    return _cache[k]


def off_face(sprites, picture, frame):
    """a weapon kept off the face: going south, east and west (where the face shows) its pixels over the head are
    dropped (it passes behind the head)"""
    if frame[0] == 0:
        return picture
    _, head = citizen(sprites, frame)
    out = picture.copy()
    out[head] = 0
    return out


def clip_to_donor(picture, donor_pic, donor_body, body):
    """what of a new picture the body hides, as the donor's artist hid it: on the body only where the donor's own
    weapon is drawn over the body (grown 2 pixels); where only the donor's bulk hid it, it shows"""
    dal = donor_pic[..., 3] > 0
    front = ndimage.binary_dilation(dal & donor_body, EIGHT, iterations=2)
    hiding = donor_body & ndimage.binary_dilation(body, EIGHT)
    keep = ~hiding | front | dal
    out = picture.copy()
    out[~keep] = 0
    return out


# ------------------------------------------------------------------ the item drawn in its donor

MAX_SCALE = 0.85
THIN = {"spear", "staff", "wand"}  # donors thinner than any item's head: their length alone sets the size


class WeaponMould:
    def __init__(self, sprites, entry, donor_key, family, mode=None):
        from paperdoll_kit import icon
        self.sprites, self.entry = sprites, entry
        self.key = "item_%d" % entry["id"]
        self.item_id, self.name, self.slot = entry["id"], entry["name"], entry["slot"]
        self.donor = Donor.get(sprites, donor_key)
        self.family = family
        self.mode = mode or self.donor.spec["mode"]
        self.archetype = "weapon mould: %s (%s)" % (donor_key, self.mode)
        self.icon = np.array(icon(sprites, entry["id"]))
        self.on_top = {0: True, 1: True, 2: True, 3: True}
        self._frames = {}
        self._laid = None
        k = ("parts", donor_key)
        if k not in _cache:
            _cache[k] = Parts(self.donor)
        self.parts = _cache[k]
        self.groups = item_groups(sprites, entry["id"])

    # ---- shape
    def laid(self):
        if self._laid is None:
            from paperdoll_carried import Laid
            from paperdoll_v4_retrieval_carried import canonical_item
            fam = {"hammer": "hammer", "axe": "axe", "club": "club", "staff": "staff", "wand": "wand",
                   "spear": "spear", "scythe": "scythe"}.get(self.family, "sword")
            square = canonical_item(self.sprites, self.entry, fam)
            self._laid = Laid(square, "shaft", 0.22 if self.family in ("wand", "dagger") else 0.3)
        return self._laid

    def true_length(self):
        """the donor weapon's length (its longest standing way) and width"""
        k = ("len", self.donor.key)
        if k not in _cache:
            best = (0.0, 0.0)
            for f in STAND:
                al = self.donor.pictures[f][..., 3] > 0
                if al.sum() >= 6:
                    _, _, L, W = axis_of(al)
                    if L > best[0]:
                        best = (L, W)
            _cache[k] = best
        return _cache[k]

    @staticmethod
    def _own_pose(al, sal):
        """a walking frame keeps its own pose (the weapon swings with the arm) when it shows about as much of the
        weapon at about the same angle as the standing frame; otherwise the standing pose, moved"""
        if al.sum() < 6:
            return False
        if sal.sum() < 6:
            return True
        _, d0, l0, _ = axis_of(sal)
        _, d1, l1, _ = axis_of(al)
        return 0.85 * l0 <= l1 <= 1.2 * l0 and abs(float(d0 @ d1)) >= math.cos(math.radians(25))

    def shaped(self, frame):
        pic = self.donor.pictures[frame]
        al = pic[..., 3] > 0
        stand = (frame[0], False, 0, frame[3])
        sal = self.donor.pictures[stand][..., 3] > 0
        if sal.sum() < 6 and al.sum() < 6:
            if frame[3]:  # on a mount the donor hides it in this way: as on foot, lifted onto the mount
                foot = (frame[0], frame[1], frame[2], False)
                on_foot, _ = citizen(self.sprites, foot)
                mounted, _ = citizen(self.sprites, frame)
                dx, dy = best_shift(on_foot, mounted, reach=12)
                from paperdoll_carried import shifted
                return shifted(self.shaped(foot), dx, dy)
            return np.zeros((64, 64, 4), np.uint8)
        head = self.donor.spec["head"][frame[0]]
        override = self.donor.spec.get("pose", {}).get(frame[0])
        if override is not None:
            return self.posed(frame, override)
        if self._own_pose(al, sal):
            grip, along, across, length, width, side = pose_of(al, head)
        else:
            grip, along, across, length, width, side = pose_of(sal, head)
            dx, dy = best_shift(sal, al) if al.any() else (0, 0)
            grip = grip + np.array([dx, dy])
        laid = self.laid()
        L, Wd = self.true_length()
        scale = min((L - 1.0) / laid.length, MAX_SCALE)
        if self.family not in THIN:
            scale = min(scale, (Wd + 4.0) / laid.width)
        scale = max(scale, 0.2)
        # shorter than its true length in this frame: hidden by the body (its grip end at the donor's body: drawn
        # whole, the body hides it again) or foreshortened (pointed at the viewer: drawn shorter)
        fore = min(1.0, max(0.35, (length + 1.0) / max(L, 1.0)))
        gx, gy = int(round(grip[0] - 0.5)), int(round(grip[1] - 0.5))
        near = self.donor.bodies[frame][max(0, gy - 2):gy + 3, max(0, gx - 2):gx + 3]
        mine = al[max(0, gy - 2):gy + 3, max(0, gx - 2):gx + 3]
        if (near & ~mine).sum() >= 3 and self.donor.spec.get("anchor") == "head":
            fore = 1.0
        if abs(side) < 0.4:  # a symmetric head: the blade away from the body
            body, _ = citizen(self.sprites, frame)
            ys, xs = np.nonzero(body)
            mid = np.array([xs.mean(), ys.mean()])
            if (grip + along * length * 0.7 - mid) @ across < 0:
                across = -across
        elif side < 0:
            across = -across
        start = grip + along * 0.5
        if self.donor.spec.get("anchor") == "head":
            start = grip + along * (length - 0.5 - laid.length * scale * fore)
        out = laid.draw(start, along * fore, across, scale)
        body, _ = citizen(self.sprites, frame)
        return clip_to_donor(out, pic, self.donor.bodies[frame], body)

    def scale(self):
        laid = self.laid()
        L, Wd = self.true_length()
        scale = min((L - 1.0) / laid.length, MAX_SCALE)
        if self.family not in THIN:
            scale = min(scale, (Wd + 4.0) / laid.width)
        return max(scale, 0.2)

    def posed(self, frame, override):
        """a way whose pose is given by hand (where the donor's weapon is mostly hidden): grip and head points in the
        standing frame, moved in a walking frame as the donor's addon moves; hidden by the body but where the addon
        shows"""
        stand = (frame[0], False, 0, frame[3])
        (gx, gy), (hx, hy) = override
        dx, dy = best_shift(self.donor.raw[stand], self.donor.raw[frame]) if frame != stand else (0, 0)
        grip, head = np.array([gx + dx, gy + dy]), np.array([hx + dx, hy + dy])
        along = (head - grip) / np.linalg.norm(head - grip)
        across = np.array([along[1], -along[0]])  # the blade's edge up
        laid = self.laid()
        sc = self.scale()
        fore = min(1.0, (np.linalg.norm(head - grip) + 1.0) / (laid.length * sc))
        out = laid.draw(grip, along * fore, across, sc)
        body, _ = citizen(self.sprites, frame)
        shown = self.donor.raw[frame]
        hide = self.donor.bodies[frame] & ~ndimage.binary_dilation(shown, EIGHT)
        out[hide & ndimage.binary_dilation(body, EIGHT)] = 0
        return out

    def frame(self, frame):
        if frame not in self._frames:
            if self.mode == "shape":
                out = self.shaped(frame)
            else:
                out = self.parts.paint(self.donor.pictures[frame], self.groups)
            self._frames[frame] = off_face(self.sprites, out, frame)
        return self._frames[frame]


# ------------------------------------------------------------------ which donor an item takes

FAMILY_DONOR = {"sword": "champion_sword", "sabre": "champion_sword", "dagger": "assassin_dagger",
                "axe": "doom_hammer", "hammer": "doom_hammer", "club": "beggar_club", "staff": "flamefury_sceptre",
                "wand": "mage_wand", "scythe": "doom_hammer", "spear": "jouster_lance",
                "bow": "archer_bow", "crossbow": "arbalester_crossbow"}


def family_of(entry):
    from paperdoll_v4_retrieval_carried import family_of as v4_family
    return v4_family(entry)


def make_x5(sprites, entry):
    if entry["slot"] != "weapon":
        return None
    fam = family_of(entry)
    if fam is None or fam not in FAMILY_DONOR:
        return None
    key = os.environ.get("WM_" + fam.upper(), FAMILY_DONOR[fam])
    return WeaponMould(sprites, entry, key, fam)
