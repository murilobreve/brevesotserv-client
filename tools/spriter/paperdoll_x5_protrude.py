# Paper doll x5 "protrude": what sticks out of an item's icon (horns, wings, a crest, a plume, eyestalks, a spike,
# a lamp) laid on its MOULD when the mould has none there.
#
# A head mould (paperdoll_molds: a headgear of an official outfit painted in the item's colours) gives the dome
# Tibia's own look, but its silhouette is the donor's: a mining helmet loses its lamp, a bonelord helmet its
# eyestalks, a golden horned helmet its horns. The 'parts' of paperdoll_head (IconParts, lay_parts) find what
# sticks out of the icon's dome and lay it on a helmet in 2.5D in every way (as in the icon facing south, mirrored
# facing north, the near one foreshortened facing east and west, each root on the helmet's outline). Here they
# are laid on the mould, frame by frame (walking and mounted follow the fitted head), only where the mould does
# not stick out already (the donor's own horns stay; the icon's horns are not drawn over them).
#
#   make_x5(sprites, entry) -> a layer (.frame(f) -> 64x64x4, .on_top) or None (the item stays as it is)
import math

import numpy as np
from scipy import ndimage

import paperdoll_head as PH
import paperdoll_molds as M
from paperdoll_kit import icon, words

STAND = (2, False, 0, False)
PROFILE = (1, False, 0, False)
SKIP_KINDS = ("hat", "brim", "cap", "turban", "hood", "crown")
ALWAYS_SKIP = ("animal", "jester", "santa", "pumpkin", "pirate")  # a beast's head, a fool's cap: ears are the mould's
# a mould already sticking out on a side (or on top) by this share of what the icon's part would add keeps its own
HAVE_SHARE = 0.35
MIN_ICON_PIXELS = 16  # a part of the icon smaller than this is no part
WIDE = (12.0, 15.0)  # the width of a helmet's dome on the screen facing south, at least and at most


def _sticking(layer, frame, near=1.5, far=3.0):
    """the pixels of a drawn layer that stick out of the head: thin parts (gone in an opening by a disk of radius
    3) outside the fitted head's ellipse grown by `near`, and anything outside it grown by `far` (a plain helmet's
    dome lies within it; horns, wings and crests reach farther). Also the head's axes: along (up) and across"""
    from paperdoll_head_hybrid import head_frame
    head, _, up, side, a, b = head_frame(frame)
    gy, gx = np.mgrid[0:64, 0:64]
    rel = np.stack([gx + 0.5 - head[0], gy + 0.5 - head[1]], -1)
    u, v = rel @ up, rel @ side
    alpha = layer[..., 3] > 0

    def outside(pad):
        return (u / (a + pad)) ** 2 + (v / (b + pad)) ** 2 > 1.0

    yy, xx = np.mgrid[-3:4, -3:4]
    thick = ndimage.binary_dilation(ndimage.binary_opening(alpha, structure=xx * xx + yy * yy <= 10))
    out = alpha & ((~thick & outside(near)) | outside(far))
    lab, n = ndimage.label(out, structure=np.ones((3, 3)))
    for k in range(1, n + 1):
        if (lab == k).sum() < 3:
            out[lab == k] = False
    return out, u, v, a, b


def _pieces(layer, frame):
    """the pieces of the layer sticking out of the head, each (mask, where) with where its root's place (the pixel
    of it nearest the head) in the head's own axes (facing south, Tibia's height runs up and a little left on the
    screen): a crest that flows down the back is the top's, a horn the side's. What hangs below is left out"""
    out, u, v, a, b = _sticking(layer, frame)
    lab, n = ndimage.label(out, structure=np.ones((3, 3)))
    r = np.hypot(u / a, v / b)
    pieces = []
    for k in range(1, n + 1):
        m = lab == k
        i = np.argmin(np.where(m, r, np.inf))
        ru, rv = u.flat[i], v.flat[i]
        if ru < -0.3 * a:
            continue  # a neck guard, a beard, a hood's drape
        angle = math.degrees(math.atan2(abs(rv) / b, ru / a))
        pieces.append((m, "top" if angle < 35 else ("left" if rv < 0 else "right")))
    return pieces


def _protrusion(layer, frame):
    """how many pixels of the layer stick out on top, left and right of the head"""
    have = {"top": 0, "left": 0, "right": 0}
    for m, where in _pieces(layer, frame):
        have[where] += int(m.sum())
    return have


def _cut(layer, frame, places):
    """the layer without its pieces sticking out at these places, Tibia's outline drawn again where they left"""
    out = layer.copy()
    gone = np.zeros(layer.shape[:2], bool)
    for m, where in _pieces(layer, frame):
        if where in places:
            gone |= m
    if len(places) == 3:
        # everything off the head goes (a walking frame's wing may lie thick on the dome's edge)
        _, u, v, a, b = _sticking(layer, frame)
        gone |= (layer[..., 3] > 0) & ((u / (a + 2.0)) ** 2 + (v / (b + 2.0)) ** 2 > 1.0) & (u > -0.3 * a)
    if not gone.any():
        return out
    alpha = layer[..., 3] > 0
    gone = ndimage.binary_dilation(gone) & alpha & ~ndimage.binary_erosion(alpha | gone, iterations=3) | gone
    out[gone] = 0
    left = out[..., 3] > 0
    rim = left & ndimage.binary_dilation(gone, structure=np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]]))
    out[rim, :3] = (out[rim, :3].astype(float) * 0.3).astype(np.uint8)
    return out


def icon_parts(sprites, entry):
    """what sticks out of the icon (paperdoll_head.IconParts, set as paperdoll_head.with_parts sets it)"""
    name = entry["name"]
    half = PH.CORE_HALF.get(name, (None, 1.0))[0]
    winged = words(name, "wing", "winged")
    if half is None and winged:
        half = 0.3
    parts = PH.IconParts(icon(sprites, entry["id"]), core_half=half, sides=True, top=True, narrow_top=True,
                         accent_horns=words(name, *PH.HORN_WORDS, "demon", "fang"),
                         symmetric=not words(name, "broken"))
    if winged:
        ys, xs = np.nonzero(np.array(icon(sprites, entry["id"]).convert("RGBA"))[..., 3] > 0)
        parts.even_sides((xs.min() + xs.max() + 1) / 2.0)
    return parts


class Protrude:
    """a moulded helmet with the icon's parts the mould lacks laid on it in every frame"""

    def __init__(self, sprites, entry, moulded, parts, baked, replace=()):
        self.sprites, self.entry, self.inner = sprites, entry, moulded
        self.key, self.item_id, self.name, self.slot = "item_%d" % entry["id"], entry["id"], entry["name"], "head"
        self.on_top = dict(moulded.on_top)
        self.icon_parts, self.parts = parts, baked
        self.wings = words(entry["name"], *PH.WING_WORDS)
        self.archetype = moulded.archetype + " + parts " + ",".join(p.where for p in baked)
        self.replace = replace
        self._frames = {}

    def frame(self, f):
        if f not in self._frames:
            layer = self.inner.frame(f)
            if self.replace:
                layer = _cut(layer, f, self.replace)
            self._frames[f] = PH.lay_parts(layer, f, self.parts, box=PH.layer_box(layer, f), wings=self.wings)
        return self._frames[f]


# items whose icon's parts take the place of the mould's own (the mould's wings cut away, the icon's ram horns
# laid instead): the places replaced
REPLACE = {"arcanomancer regalia": ("left", "right", "top")}


def make_x5(sprites, entry, keep_all=False):
    if entry.get("slot") != "head":
        return None
    moulded = M.make_mould(sprites, entry)
    if moulded is None:
        return None
    kind = M.kind_of(entry)
    if kind in ALWAYS_SKIP or kind in SKIP_KINDS and not words(entry["name"], "helmet", "helm") \
            and entry["name"] not in PH.CORE_HALF:  # a band between big wings or horns (a tiara, a regalia)
        return None  # a hat's brim, a crown's points, a hood's drape: the mould's kind draws its shape already
    parts = icon_parts(sprites, entry)
    # a knob of a few icon pixels (a cheek's point, a rivet) blown up to the least part's size reads as an ear
    parts.parts = [p for p in parts.parts if p["count"] >= MIN_ICON_PIXELS]
    if not parts:
        return None
    stand = moulded.frame(STAND)
    x0, y0, x1, y1 = PH.layer_box(stand, STAND)
    # the icon's dome to the mould's (its box is the head's at least; a mould with wide horns is no wider a dome)
    scale = float(np.clip(x1 - x0, WIDE[0], WIDE[1])) / max(4.0, parts.core_width)
    baked = parts.baked(scale, head=(min(x1 - x0, WIDE[1]), y1 - y0))
    if not baked:
        return None
    replace = REPLACE.get(entry["name"], ())
    if not keep_all and not replace:
        have = _protrusion(stand, STAND)
        side = _protrusion(moulded.frame(PROFILE), PROFILE)
        keep = []
        for p in baked:
            n = len(p.offsets)
            if p.where == "top":
                there = max(have["top"], side["top"])
                wide = np.ptp(p.offsets[:, 0]) + 1 >= 0.7 * min(x1 - x0, WIDE[1])
                if wide and have["left"] + have["right"] >= 12:
                    continue  # horns or wings that rise from the sides as one piece: the mould's own stand for them
            else:
                there = max(have["left"], have["right"])  # the donor's horns stand for both sides
            if there < max(6, HAVE_SHARE * n):
                keep.append(p)
        baked = keep
    if not baked:
        return None
    return Protrude(sprites, entry, moulded, parts, baked, replace)
