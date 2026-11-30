# Head items drawn by retrieval from ALL official headgear (paper doll v4, "retrieval_head").
#
# 1. The library (build_library, cached in tibia-headgear-v4.npz): every player outfit of the client
#    (pattern 4 ways x 3 addons, 2 layers) that is drawn on the Citizen's skeleton (male and female; a female
#    outfit's head is moved, frame by frame, from the female Citizen's head to the male's), and in each its
#    headgear in all 72 frames:
#      - an addon (1, 2): its pixels on the head (the Citizen's head zone grown, nothing below the neck);
#      - the outfit itself (addon 0): its pixels in the same region but its skin (the Citizen's skin colours) and
#        its hair (the head colour where the bare Citizen has hair, when that is all it has there);
#      - base + addon when both carry headgear (a helmet with the addon's plume).
#    Each frame keeps the official pixels (grey where the outfit's mask colours them) and, per pixel, its material
#    group: the mask colour it takes (head, body, legs, feet) or, for a baked pixel, one of its colour groups.
# 2. Matching (rank): an item's icon against each headgear's south view: silhouette, aspect, open or closed face,
#    what sticks out (horns, wings, crest, brim), its size, and the number of colour groups; the item's name
#    gates the family (helmet, hat, hood, crown, mask, skull/animal) when it is clear.
# 3. Painting (RetrievedHead.frame): every material group of the donor is mapped to a colour group of the icon
#    (largest to largest, matched by brightness and area); each pixel keeps its rank of brightness inside its
#    group over the donor's frames (the official volume, its plates, rivets and folds) and takes the icon group's
#    colour of that rank. The donor's dark lines and outline stay dark.
#
#   make_v4(sprites, entry) -> an object with .frame(f) -> 64x64x4 uint8 and .on_top, or None
import json
import math
import os
import re

import numpy as np
from PIL import Image
from scipy import ndimage

from outfit_parts import BODY as M_BODY, FEET as M_FEET, FRAMES, HEAD as M_HEAD, LEGS as M_LEGS, frame_of, luma, \
    mask_labels
from paperdoll_kit import clusters, hsv_of, icon, ramp_of

HERE = os.path.dirname(os.path.abspath(__file__))
LIBRARY_FILE = os.path.join(HERE, "tibia-headgear-v4.npz")
CITIZEN_M, CITIZEN_F = 128, 136
STAND_S = (2, False, 0, False)
ALL_WAYS = {0: True, 1: True, 2: True, 3: True}
GRID = 16

_cache = {}


# ------------------------------------------------------------------ the body and the head region

def _body(sprites):
    if "body" not in _cache:
        import paperdoll
        _cache["body"] = paperdoll.Body(sprites, os.path.join(HERE, "tibia-body.json"))
    return _cache["body"]


def head_region(sprites, frame, grow=7, above=-0.5):
    """where headgear may be in a frame: the body's head grown, nothing below the neck (along the body's axis);
    and the head itself, its face, its hair (the Citizen's head colour)"""
    key = ("region", frame, grow, above)
    if key in _cache:
        return _cache[key]
    from body_puppet import HEAD
    body = _body(sprites)
    base = body.base(frame)
    head = (base["zones"] == HEAD) & base["alpha"]
    grown = ndimage.binary_dilation(head, iterations=grow)
    j = body.joints[frame]
    neck, top = np.array(j["neck"], float), np.array(j["head"], float)
    up = (top - neck) / max(1e-6, np.linalg.norm(top - neck))
    gy, gx = np.mgrid[0:64, 0:64]
    along = (gx + 0.5 - neck[0]) * up[0] + (gy + 0.5 - neck[1]) * up[1]
    region = grown & (along > above)
    hair = mask_labels(frame_of(sprites, CITIZEN_M, frame, layer=1)) == M_HEAD
    _cache[key] = (region, head, base["face"], hair)
    return _cache[key]


def _skin_palette(sprites):
    """the official skin colours (the bare Citizen's face and hands, the Monk's chest): a set of rgb tuples"""
    if "skin" not in _cache:
        body = _body(sprites)
        _cache["skin"] = set(map(tuple, np.round(body.skin).astype(int)))
    return _cache["skin"]


def is_skin(sprites, rgb):
    """official skin pixels: a colour of the skin palette (within a step), or of its hue and saturation"""
    pal = _skin_palette(sprites)
    a = np.asarray(rgb, float)
    flat = a.reshape(-1, 3)
    exact = np.array([tuple(int(v) for v in p) in pal for p in flat]).reshape(a.shape[:-1])
    h, s, v = hsv_of(a)
    hue = (h > 0.035) & (h < 0.11) & (s > 0.2) & (s < 0.6) & (v > 0.45) & (a[..., 0] > a[..., 1] + 10) & (a[..., 1] > a[..., 2])
    return exact | hue


def female_offset(sprites, frame):
    """how far a female outfit's head is from the male's in a frame (dx, dy): the Citizens' head tops"""
    key = ("foff", frame)
    if key not in _cache:
        def top(look):
            lab = mask_labels(frame_of(sprites, look, frame, layer=1))
            ys, xs = np.nonzero(lab == M_HEAD)
            if len(xs) == 0:
                return np.array([0, 0])
            return np.array([xs.min(), ys.min()])
        d = top(CITIZEN_M) - top(CITIZEN_F)
        _cache[key] = (int(d[0]), int(d[1]))
    return _cache[key]


def shifted(picture, shift):
    dx, dy = shift
    if (dx, dy) == (0, 0):
        return picture
    moved = np.zeros_like(picture)
    moved[max(0, dy):64 + min(0, dy), max(0, dx):64 + min(0, dx)] = \
        picture[max(0, -dy):64 + min(0, -dy), max(0, -dx):64 + min(0, -dx)]
    return moved


# ------------------------------------------------------------------ the sources

# outfits drawn on the Citizen's skeleton that tibia-outfits.json does not list (their standing frames match the
# Citizen's silhouette with no shift, x_fit in the exploration notes)
EXTRA_SOURCES = {1688: "male", 1689: "male", 1906: "male", 1907: "female", 1948: "male", 1949: "female"}


def sources(sprites):
    """[(look, sex, name)] the player outfits on the Citizen's skeleton"""
    known = json.load(open(os.path.join(HERE, "tibia-outfits.json")))["outfits"]
    out = []
    for key, info in sorted(known.items(), key=lambda kv: int(kv[0])):
        look = int(key)
        if info.get("fits") and look in sprites.outfits and info.get("sex") in ("male", "female"):
            out.append((look, info["sex"], info["name"]))
    for look, sex in EXTRA_SOURCES.items():
        if look in sprites.outfits and str(look) not in known:
            out.append((look, sex, "outfit %d" % look))
    return out


def _raw(sprites, look, frame, addon, sex):
    """(rgba float, mask labels) of an outfit's picture, moved onto the male head for a female outfit"""
    pic = np.array(frame_of(sprites, look, frame, addon=addon)).astype(np.float32)
    lab = mask_labels(frame_of(sprites, look, frame, addon=addon, layer=1))
    if sex == "female":
        off = female_offset(sprites, frame)
        pic, lab = shifted(pic, off), shifted(lab, off)
    return pic, lab


def _keep_head_pieces(alpha, region, head, need=0.6):
    """the pieces of a picture that sit on the head: those touching the head with most of them in the region,
    cut to the region"""
    parts, count = ndimage.label(alpha, structure=np.ones((3, 3)))
    keep = np.zeros_like(alpha)
    near = ndimage.binary_dilation(head, iterations=2)
    for i in range(1, count + 1):
        piece = parts == i
        inside = (piece & region).sum()
        if (piece & near).any() and inside >= need * piece.sum():
            keep |= piece & region
    return keep


def extract(sprites, look, addon, sex, frame, drop_hair=True):
    """one source's headgear in one frame: rgba (uint8, official pixels) and mask labels. drop_hair: the
    outfit's head colour where the bare Citizen has hair is its hair, not headgear"""
    region, head, face, hair = head_region(sprites, frame) if addon else head_region(sprites, frame, 5, 1.5)
    pic, lab = _raw(sprites, look, frame, addon, sex)
    alpha = pic[..., 3] > 0
    if addon:
        keep = _keep_head_pieces(alpha, region, head, need=0.0)
        if keep.any():
            # what was cut off a bigger piece (a cape, a weapon, a collar) at the region's edge: only what is well
            # above the neck or close to the head stays
            body = _body(sprites)
            j = body.joints[frame]
            neck, top = np.array(j["neck"], float), np.array(j["head"], float)
            up = (top - neck) / max(1e-6, np.linalg.norm(top - neck))
            gy, gx = np.mgrid[0:64, 0:64]
            along = (gx + 0.5 - neck[0]) * up[0] + (gy + 0.5 - neck[1]) * up[1]
            dist = ndimage.distance_transform_edt(~head)
            keep &= (along > 2.5) | (dist <= 2.5)
            keep = _keep_head_pieces(keep, region, head, need=0.0)
    else:
        keep = alpha & region
        skin = is_skin(sprites, pic[..., :3]) & (lab == 0)
        keep &= ~skin
        # the outfit's hair: its head colour inside the bare Citizen's hair (grown by one)
        if drop_hair:
            keep &= ~((lab == M_HEAD) & ndimage.binary_dilation(hair, iterations=1))
        # the outline around what was taken away (the face's, the hair's) goes with it
        dark = luma(pic[..., :3]) < 60
        solid = keep & ~dark
        keep &= ~dark | ndimage.binary_dilation(solid, structure=np.ones((3, 3)))
        # and nothing that only touches the region from the body (a collar, a pauldron, a weapon)
        keep = _keep_head_pieces(keep, region, head, need=0.0)
    out = np.zeros((64, 64, 4), np.uint8)
    out[keep] = np.clip(pic[keep], 0, 255).astype(np.uint8)
    labels = np.where(keep, lab, 0).astype(np.uint8)
    return out, labels


def hair_only(sprites, look, sex):
    """whether an outfit's head colour is only hair: within the bare Citizen's hair (grown by one) in the standing
    frames, not a helmet or hood of the head colour that covers more"""
    out_px, all_px = 0, 0
    for way in range(4):
        f = (way, False, 0, False)
        region, head, face, hair = head_region(sprites, f)
        pic, lab = _raw(sprites, look, f, 0, sex)
        h = (lab == M_HEAD) & region
        all_px += h.sum()
        out_px += (h & ~ndimage.binary_dilation(hair, iterations=1)).sum()
    return all_px == 0 or out_px < 0.12 * all_px


# the outfits whose own picture (addon 0) wears headgear, looked at one by one (an automatic test confused collars,
# pauldrons and hair styles with it): look -> whether its head colour there is hair (dropped) or the headgear itself
BASE_HEADGEAR = {153: True, 157: True, 666: True, 667: True, 1270: True, 1271: True,
                 430: False, 431: False, 664: False, 665: False, 963: False, 967: False, 970: False, 971: False}


def base_headgear(sprites, look, sex):
    """whether the outfit itself (addon 0) wears headgear: (wears, drop_hair)"""
    if look in BASE_HEADGEAR:
        return True, BASE_HEADGEAR[look]
    return False, True


def headgear_pixels(sprites, look, sex, parts, frame, drop_hair=True):
    """the headgear of an outfit's parts (0 the outfit, 1 and 2 its addons) in a frame, one over the other"""
    out = np.zeros((64, 64, 4), np.uint8)
    labels = np.zeros((64, 64), np.uint8)
    for addon in parts:
        rgba, lab = extract(sprites, look, addon, sex, frame, drop_hair=drop_hair)
        sel = rgba[..., 3] > 0
        out[sel], labels[sel] = rgba[sel], lab[sel]
    return out, labels


def library_sources(sprites):
    """[(look, sex, name, parts, drop_hair)] every headgear of the library: the outfit's own, each addon's on the
    head, and the outfit's with an addon's over it"""
    found = []
    for look, sex, name in sources(sprites):
        wears, drop = base_headgear(sprites, look, sex)
        heads = []
        for addon in (1, 2):
            rgba, _ = extract(sprites, look, addon, sex, STAND_S)
            region, head, face, hair = head_region(sprites, STAND_S)
            m = rgba[..., 3] > 0
            if m.sum() >= 20 and (m & head).sum() >= 0.2 * head.sum():
                heads.append(addon)
        if wears:
            found.append((look, sex, name, (0,), drop))
            for a in heads:
                found.append((look, sex, name, (0, a), drop))
        for a in heads:
            found.append((look, sex, name, (a,), True))
        if len(heads) == 2:
            found.append((look, sex, name, (1, 2), True))
    return found


# ------------------------------------------------------------------ the curated library

# every headgear kept, looked at in all four ways (the extraction is automatic; what it caught that is not headgear,
# a weapon, loose feathers, a collar, or a headgear cut in some way, is not listed): (look, parts) -> kind
#   closed, open, horned, crest, winged (helmets); hat, brim, tophat, pointed, cap, turban, hood, crown, mask,
#   skull, animal, dragon, pumpkin, jester
CURATED = {
    (128, (2,)): "hat", (129, (1,)): "hood", (130, (2,)): "hat", (131, (2,)): "horned", (132, (2,)): "hat",
    (133, (2,)): "crown", (136, (2,)): "hat", (138, (2,)): "crown", (139, (2,)): "crest", (140, (2,)): "hat",
    (141, (2,)): "hat", (144, (2,)): "animal", (145, (2,)): "skull", (146, (2,)): "turban", (148, (2,)): "animal",
    (151, (2,)): "cap", (152, (1,)): "cap", (153, (0,)): "hood", (154, (1,)): "mask", (155, (2,)): "hat",
    (156, (1,)): "cap", (157, (0,)): "hood", (158, (1,)): "mask", (251, (2,)): "hood", (268, (1,)): "closed",
    (269, (1,)): "closed", (270, (2,)): "jester", (273, (2,)): "jester", (278, (2,)): "hood", (279, (2,)): "hood",
    (288, (2,)): "turban", (289, (2,)): "turban", (335, (2,)): "closed", (336, (2,)): "closed", (366, (2,)): "brim",
    (367, (2,)): "brim", (430, (0,)): "pointed", (431, (0,)): "pointed", (432, (1,)): "hood", (433, (1,)): "hood",
    (471, (2,)): "tophat", (472, (2,)): "tophat", (512, (1,)): "closed", (513, (1,)): "closed",
    (541, (2,)): "horned", (542, (2,)): "horned", (577, (1,)): "hood", (578, (1,)): "hood", (664, (0,)): "pointed",
    (665, (0,)): "pointed", (683, (2,)): "hood", (698, (2,)): "mask", (699, (2,)): "mask", (759, (2,)): "hat",
    (760, (2,)): "hat", (884, (2,)): "closed", (885, (2,)): "closed", (899, (2,)): "animal", (900, (2,)): "animal",
    (955, (2,)): "hood", (957, (1,)): "hood", (963, (0,)): "open", (967, (0,)): "hat", (970, (0,)): "closed",
    (971, (0,)): "closed", (1050, (2,)): "closed", (1051, (2,)): "closed", (1069, (2,)): "pointed",
    (1127, (2,)): "pumpkin", (1128, (2,)): "pumpkin", (1205, (2,)): "hood", (1206, (2,)): "animal",
    (1207, (2,)): "animal", (1210, (2,)): "closed", (1211, (2,)): "closed", (1243, (2,)): "hat", (1244, (2,)): "hat",
    (1245, (1,)): "brim", (1251, (2,)): "hat", (1270, (0,)): "hood", (1271, (0,)): "hood", (1279, (2,)): "animal",
    (1280, (2,)): "animal", (1282, (1,)): "animal", (1283, (1,)): "animal", (1288, (2,)): "dragon",
    (1289, (2,)): "dragon", (1322, (2,)): "skull", (1323, (2,)): "skull", (1331, (2,)): "closed",
    (1332, (2,)): "closed", (1371, (2,)): "animal", (1372, (2,)): "animal", (1382, (1,)): "hat", (1384, (1,)): "hat",
    (1385, (1,)): "hat", (1415, (2,)): "pointed", (1449, (2,)): "hat", (1450, (2,)): "hat", (1460, (2,)): "hat",
    (1461, (2,)): "hat", (1489, (1,)): "closed", (1575, (2,)): "brim", (1576, (2,)): "brim", (1618, (1,)): "hood",
    (1619, (1,)): "hood", (1662, (2,)): "open", (1663, (2,)): "open", (1680, (2,)): "hood", (1713, (2,)): "horned",
    (1714, (2,)): "horned", (1722, (2,)): "mask", (1723, (2,)): "mask", (1774, (2,)): "hood",
    (1775, (2,)): "hood", (1776, (2,)): "brim", (1777, (2,)): "brim", (1808, (2,)): "horned", (1809, (2,)): "horned",
    (1831, (2,)): "winged", (1832, (2,)): "winged", (1860, (2,)): "pointed", (1906, (2,)): "animal",
    (1907, (2,)): "animal",
}


def build_library(sprites, out=LIBRARY_FILE):
    """every curated headgear in all 72 frames, saved: frames (N, 72, 64, 64, 5: rgba and mask label)"""
    by_key = {}
    for look, sex, name in sources(sprites):
        by_key[look] = (sex, name)
    keys, names, kinds, stacks = [], [], [], []
    for (look, parts), kind in sorted(CURATED.items()):
        if look not in by_key:
            continue
        sex, name = by_key[look]
        drop = base_headgear(sprites, look, sex)[1] if 0 in parts else True
        frames = np.zeros((len(FRAMES), 64, 64, 5), np.uint8)
        for i, f in enumerate(FRAMES):
            rgba, lab = headgear_pixels(sprites, look, sex, parts, f, drop)
            frames[i, ..., :4], frames[i, ..., 4] = rgba, lab
        keys.append((look, sum(1 << p for p in parts)))
        names.append("%s %s" % (name, "+".join(map(str, parts))))
        kinds.append(kind)
        stacks.append(frames)
    np.savez_compressed(out, keys=np.array(keys), names=np.array(names), kinds=np.array(kinds),
                        frames=np.stack(stacks))
    return out


class Donor:
    """one headgear of the library: its 72 frames and what it is made of"""

    def __init__(self, key, name, kind, frames):
        self.key, self.name, self.kind = tuple(int(v) for v in key), str(name), str(kind)
        self.frames = frames  # (72, 64, 64, 5)
        self.index = {f: i for i, f in enumerate(FRAMES)}
        self._groups = None
        self._desc = None

    def rgba(self, frame):
        return self.frames[self.index[frame], ..., :4]

    def labels(self, frame):
        return self.frames[self.index[frame], ..., 4]


def library(sprites):
    if "library" not in _cache:
        if not os.path.exists(LIBRARY_FILE):
            build_library(sprites)
        data = np.load(LIBRARY_FILE)
        _cache["library"] = [Donor(k, n, kd, fr) for k, n, kd, fr in
                             zip(data["keys"], data["names"], data["kinds"], data["frames"])]
    return _cache["library"]


# ------------------------------------------------------------------ shapes: the icon and the donors described alike

def _sil(mask):
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return np.zeros((GRID, GRID)), 1.0
    crop = mask[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    small = np.array(Image.fromarray((crop * 255).astype(np.uint8)).resize((GRID, GRID), Image.BILINEAR)) / 255.0
    return small, crop.shape[1] / float(crop.shape[0])


def _shape_feats(mask, scale):
    """what sticks out of a silhouette (horns, wings, a crest, a plume: what an opening of its size takes away),
    where (top, sides), and how wide its widest low row is against its top (a brim)"""
    core = ndimage.binary_opening(mask, structure=np.ones((3, 3)), iterations=scale)
    lab, n = ndimage.label(core)
    if n > 1:
        sizes = ndimage.sum(core, lab, range(1, n + 1))
        core = lab == (1 + int(np.argmax(sizes)))
    if core.sum() < 0.3 * mask.sum():
        core = mask
    stick = mask & ~ndimage.binary_dilation(core, iterations=1)
    ys, xs = np.nonzero(mask)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    h, w = y1 - y0, x1 - x0
    cys, cxs = np.nonzero(core)
    sy, sx = np.nonzero(stick)
    top = float(((sy < cys.min() + 0.2 * h)).sum()) / max(1, mask.sum()) if len(sy) else 0.0
    side = float(((sx < cxs.min()) | (sx > cxs.max())).sum()) / max(1, mask.sum()) if len(sx) else 0.0
    widths = mask[y0:y1, x0:x1].sum(1).astype(float)
    upper = widths[:max(1, int(h * 0.45))]
    lower = widths[int(h * 0.45):]
    brim = float(lower.max() / max(1.0, np.median(upper))) if len(lower) else 1.0
    return {"stick": float(stick.sum()) / max(1, mask.sum()), "top": top, "side": side, "brim": brim}


def _brim(mask):
    """how wide a silhouette's widest low row is against the middle of its top rows (a brim: 2 and more)"""
    ys, xs = np.nonzero(mask)
    y0, y1 = ys.min(), ys.max() + 1
    h = y1 - y0
    widths = mask[y0:y1].sum(1).astype(float)
    upper, lower = widths[:max(1, int(h * 0.45))], widths[int(h * 0.45):]
    return float(lower.max() / max(1.0, np.median(upper))) if len(lower) else 1.0


def _colour_groups(pixels, k=3, merge=0.22):
    """colour groups of pixels: labels, the groups kept (merged when their centres are close)"""
    if len(pixels) < 6:
        return np.zeros(len(pixels), int), 1
    labels, centres = clusters(pixels, min(k, len(pixels)))
    # merge groups closer than `merge` (hue weighted by saturation, and brightness)
    k = len(centres)
    parent = list(range(k))
    for a in range(k):
        for b in range(a + 1, k):
            if np.linalg.norm(centres[a] - centres[b]) < merge and (labels == a).any() and (labels == b).any():
                parent[b] = parent[a]
    mapping = {}
    for i in range(k):
        root = parent[i]
        while parent[root] != root:
            root = parent[root]
        mapping.setdefault(root, len(mapping))
        parent[i] = root
    out = np.array([mapping[parent[l]] for l in labels])
    return out, len(mapping)


class IconInfo:
    """an item's icon: silhouette, shape features, whether its face is closed, its colour groups (ramps)"""

    def __init__(self, sprites, item):
        a = np.array(icon(sprites, item)).astype(np.float32)
        alpha = a[..., 3] > 0
        rgb = a[..., :3]
        l = luma(rgb)
        edge = alpha & ~ndimage.binary_erosion(alpha)
        self.alpha = alpha
        self.sil, self.aspect = _sil(alpha)
        self.feats = _shape_feats(alpha, 2)
        ys, xs = np.nonzero(alpha)
        cy, cx = (ys.min() + ys.max()) / 2, (xs.min() + xs.max()) / 2
        h, w = ys.max() - ys.min() + 1, xs.max() - xs.min() + 1
        yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
        middle = alpha & (np.abs(yy - cy - h * 0.08) < h * 0.22) & (np.abs(xx - cx) < w * 0.2)
        v = rgb.max(-1)
        self.dark_mid = float((l[middle] < 55).mean()) if middle.sum() > 5 else 0.0
        whole = float((v[alpha] < 72).mean())
        mid = float((v[middle] < 72).mean()) if middle.sum() > 5 else 0.0
        self.opening = mid >= 0.78 and mid - whole >= 0.18  # a hood's or coif's opening for the face
        # a narrow visor (a T, a slit): dark pixels inside the dome, around its middle rows, not all over it
        inner = ndimage.binary_erosion(alpha, iterations=2)
        darkin = inner & (v < 72)
        self.dark_core = float(darkin.sum()) / max(1, inner.sum())
        if darkin.any():
            dy = (np.nonzero(darkin)[0].mean() - ys.min()) / float(h)
        else:
            dy = 0.0
        self.slit = 0.05 <= self.dark_core <= 0.45 and 0.25 <= dy <= 0.75
        self.side_share, self.top_share, self.top_narrow, core = _protrusions(alpha)
        self.core, self.rgb = core, rgb
        self.brim = _brim(core) if core.sum() > 10 else 1.0
        body = alpha & ~(edge & (l < 45)) & (l >= 30)
        if body.sum() < 10:
            body = alpha
        px = rgb[body]
        labels, n = _colour_groups(px, 4)
        # the greys of one icon are one material (a steel's lights and shadows, a fur's white and grey), and so are
        # two groups of one hue that differ only in brightness (a gold's shadows and lights)
        sat = hsv_of(px)[1]
        neutral = [g for g in range(n) if (labels == g).any() and np.median(sat[labels == g]) < 0.16]
        lum = luma(px)
        for g in neutral[1:]:
            if abs(lum[labels == g].mean() - lum[labels == neutral[0]].mean()) < 80:
                labels[labels == g] = neutral[0]
        for a in range(n):
            for b in range(a + 1, n):
                if not (labels == a).any() or not (labels == b).any() or a in neutral or b in neutral:
                    continue
                ca, cb = _chroma(px[labels == a]), _chroma(px[labels == b])
                na, nb = np.linalg.norm(ca), np.linalg.norm(cb)
                cos = float(ca @ cb / max(1e-6, na * nb))
                if cos > 0.97 and min(na, nb) > 0.3:
                    labels[labels == b] = a
        self.groups = []
        total = float(len(px))
        for g in range(n):
            grp = px[labels == g]
            if len(grp) < 3:
                continue
            where = np.zeros(alpha.shape, bool)
            where[body] = labels == g
            self.groups.append({"pixels": grp, "share": len(grp) / total, "luma": float(luma(grp).mean()),
                                "chroma": _chroma(grp), "where": where,
                                "detail": _detail_std(l, where & (l >= 60) & ~edge, 2.0)})
        order = sorted(range(len(self.groups)), key=lambda k: -self.groups[k]["share"])
        self.groups = [self.groups[k] for k in order]
        # the colour of what sticks out of the icon's dome (horns, a plume): the group most of those pixels are in
        self.stick_group = None
        stick = body & ~ndimage.binary_dilation(core, iterations=1)
        if stick.sum() >= 6 and self.groups:
            sp = rgb[stick]
            d = [((sp[:, None, :] - np.median(g["pixels"], 0)[None, None, :]) ** 2).sum(-1)[:, 0] for g in self.groups]
            near = np.argmin(np.stack(d, 1), 1)
            self.stick_group = int(np.bincount(near, minlength=len(self.groups)).argmax())
        self.n_groups = sum(1 for g in self.groups if g["share"] >= 0.08)
        hsv = hsv_of(px)
        self.saturation = float(np.median(hsv[1]))
        self.value = float(np.median(hsv[2]))
        self.flags = icon_flags(self)
        # its accents: a small group of another colour inside its dome (a gold cross or T, a band, gems)
        self.accent = np.zeros(alpha.shape, bool)
        if len(self.groups) >= 2:
            main = self.groups[0]
            for g in self.groups[1:]:
                apart = np.linalg.norm(g["chroma"] - main["chroma"]) > 0.22 or abs(g["luma"] - main["luma"]) > 80
                if 0.015 <= g["share"] <= 0.3 and apart:
                    self.accent |= g["where"] & ndimage.binary_erosion(core, iterations=1)


def _protrusions(alpha):
    """how much of an icon sticks out of its dome to the sides (horns, wings) and on top in the middle (a crest, a
    plume, a spike), as shares of its pixels; and how narrow its top is (the width of its top fifth against its
    widest row)"""
    core = ndimage.binary_opening(alpha, structure=np.ones((3, 3)), iterations=2)
    lab, n = ndimage.label(core)
    if n > 1:
        sizes = ndimage.sum(core, lab, range(1, n + 1))
        core = lab == (1 + int(np.argmax(sizes)))
    if core.sum() < 0.3 * alpha.sum():
        core = alpha
    stick = alpha & ~ndimage.binary_dilation(core, iterations=1)
    cys, cxs = np.nonzero(core)
    cx, cw, ctop, ch = (cxs.min() + cxs.max()) / 2.0, cxs.max() - cxs.min() + 1, cys.min(), cys.max() - cys.min() + 1
    side = top = 0
    lab, n = ndimage.label(stick, structure=np.ones((3, 3)))
    for i in range(1, n + 1):
        ys, xs = np.nonzero(lab == i)
        if len(xs) < 4:
            continue
        if abs(xs.mean() - cx) > 0.3 * cw:
            side += len(xs)
        elif ys.mean() < ctop + 0.3 * ch:
            top += len(xs)
    total = float(alpha.sum())
    # the dome's own shape (horns and plumes left out): how narrow its top is
    ys, xs = np.nonzero(core)
    h = ys.max() - ys.min() + 1
    widths = core[ys.min():ys.max() + 1].sum(1)
    narrow = float(widths[:max(1, h // 5)].mean()) / max(1.0, float(widths.max()))
    return side / total, top / total, narrow, core


def _smooth_in(values, region, sigma):
    """values blurred inside a region only (a normalised convolution): the region's own light, its fine detail
    left out"""
    w = ndimage.gaussian_filter(region.astype(float), sigma)
    v = ndimage.gaussian_filter(np.where(region, values, 0.0), sigma)
    return np.where(region, v / np.maximum(w, 1e-6), values)


def _detail_std(values, region, sigma):
    """how much fine detail a region has: the spread of its brightness around its own blurred light"""
    if region.sum() < 4:
        return 0.0
    return float(np.std((values - _smooth_in(values, region, sigma))[region]))


def _chroma(px):
    h, s, v = hsv_of(px)
    return np.array([np.mean(np.cos(2 * np.pi * h) * s), np.mean(np.sin(2 * np.pi * h) * s)])


def donor_desc(sprites, donor):
    """a donor's south view described as an icon is: silhouette, aspect, shape features, how much of the face it
    covers, its material groups"""
    if donor._desc is not None:
        return donor._desc
    rgba = donor.rgba(STAND_S)
    mask = rgba[..., 3] > 0
    region, head, face, hair = head_region(sprites, STAND_S)
    rgb = rgba[..., :3].astype(np.float32)
    skin = is_skin(sprites, rgb) & (donor.labels(STAND_S) == 0)
    cover = mask & ~skin
    sil, aspect = _sil(mask)
    feats = _shape_feats(mask, 1) if mask.sum() > 10 else {"stick": 0, "top": 0, "side": 0, "brim": 1}
    face_cover = float((cover & face).sum()) / max(1, face.sum())
    groups = donor_groups(sprites, donor)
    donor._desc = {"sil": sil, "aspect": aspect, "feats": feats, "face": face_cover, "size": int(mask.sum()),
                   "n_groups": sum(1 for g in groups["list"] if g["share"] >= 0.08)}
    return donor._desc


# ------------------------------------------------------------------ the donor's materials

INK = 38  # a donor pixel darker than this is a line or the outline: it stays dark


def ink_level(sprites, donor):
    """below which brightness a donor pixel is a line or the outline: 38, or less for a dark donor (a black hat's
    own dark tones are its material, not its lines)"""
    if getattr(donor, "_ink", None) is None:
        rgba = donor.rgba(STAND_S)
        m = rgba[..., 3] > 0
        l = luma(rgba[m][:, :3].astype(np.float32))
        donor._ink = float(min(INK, 0.5 * np.median(l))) if len(l) else float(INK)
    return donor._ink


def donor_groups(sprites, donor):
    """the donor's material groups over all its frames: each masked colour (head, body, legs, feet) is one, the
    baked pixels are split by colour. For each: its share of the south view, its pixels' brightness over all frames
    (sorted: a pixel's rank in it is its tone), its mean brightness"""
    if donor._groups is not None:
        return donor._groups
    rgb_all, lab_all, where = [], [], []
    for i in range(len(FRAMES)):
        rgba = donor.frames[i, ..., :4]
        m = rgba[..., 3] > 0
        rgb_all.append(rgba[m][:, :3].astype(np.float32))
        lab_all.append(donor.frames[i, ..., 4][m])
    rgb = np.concatenate(rgb_all)
    lab = np.concatenate(lab_all)
    l = luma(rgb)
    skin = is_skin(sprites, rgb) & (lab == 0)
    ink = l < ink_level(sprites, donor)
    baked = (lab == 0) & ~skin & ~ink
    centres = None
    nb = 0
    if baked.sum() >= 6:
        bl, nb = _colour_groups(rgb[baked], 3, merge=0.2)
        centres = np.array([np.median(rgb[baked][bl == g], 0) for g in range(nb)])
    elif baked.any():
        centres = rgb[baked].mean(0)[None]
    donor._baked_centres = centres
    out = {}
    stats = {}
    s_count = {}
    for f in FRAMES:
        m, gid, frgb, fl = frame_gid(sprites, donor, f)
        for g in np.unique(gid):
            if g < 0:
                continue
            sel = gid == g
            st = stats.setdefault(int(g), {"l": [], "rgb": []})
            st["l"].append(fl[sel])
            st["rgb"].append(frgb[sel])
            if f == STAND_S:
                s_count[int(g)] = int(sel.sum())
    total = max(1, sum(s_count.values()))
    for g, st in stats.items():
        lv, rv = np.concatenate(st["l"]), np.concatenate(st["rgb"])
        out[g] = {"id": g, "lumas": np.sort(lv), "luma": float(lv.mean()),
                  "share": s_count.get(g, 0) / total, "stick": g >= 100,
                  "chroma": _chroma(rv) if g % 100 >= 10 else np.zeros(2), "baked": g % 100 >= 10,
                  "levels": len(np.unique(np.round(lv)))}
    donor._groups = {"by_id": out, "list": sorted(out.values(), key=lambda g: -g["share"])}
    return donor._groups


def donor_detail(sprites, donor, g):
    """the fine detail of a donor group in its south view"""
    key = ("detail", donor.key, g)
    if key not in _cache:
        mask, gid, rgb, l = frame_gid(sprites, donor, STAND_S)
        region = np.zeros((64, 64), bool)
        region[mask] = gid == g
        limg = np.zeros((64, 64))
        limg[mask] = l
        _cache[key] = _detail_std(limg, region, 1.0)
    return _cache[key]


def donor_stick(donor, frame):
    """what sticks out of a donor's dome in a frame (horns, a crest), for a donor that has some: an opening of its
    silhouette takes them away"""
    attrs = DONOR_ATTRS.get(donor.key[0], set())
    mask = donor.rgba(frame)[..., 3] > 0
    if not attrs & {"horns", "bighorns", "crest", "spikes", "wings"} or mask.sum() < 12:
        return np.zeros((64, 64), bool)
    core = ndimage.binary_opening(mask, structure=np.ones((3, 3)), iterations=2)
    lab, n = ndimage.label(core)
    if n > 1:
        sizes = ndimage.sum(core, lab, range(1, n + 1))
        core = lab == (1 + int(np.argmax(sizes)))
    if core.sum() < 0.25 * mask.sum():
        return np.zeros((64, 64), bool)
    stick = mask & ~ndimage.binary_dilation(core, iterations=1)
    # only pieces of a few pixels (not a stray rim pixel)
    lab, n = ndimage.label(stick, structure=np.ones((3, 3)))
    for k in range(1, n + 1):
        if (lab == k).sum() < 3:
            stick[lab == k] = False
    return stick


def frame_gid(sprites, donor, frame):
    """one frame of a donor: its mask, and for its pixels (in mask order) the group id, rgb and brightness. Group
    ids: 1..4 a mask colour, 10+ a baked colour group, +100 the part of a group that sticks out of the dome; -1 skin,
    -2 a line"""
    rgba = donor.rgba(frame)
    m = rgba[..., 3] > 0
    rgb = rgba[m][:, :3].astype(np.float32)
    lab = donor.labels(frame)[m]
    l = luma(rgb)
    skin = is_skin(sprites, rgb) & (lab == 0)
    gid = _group_ids(donor, rgb, lab, skin, l < ink_level(sprites, donor))
    stick = donor_stick(donor, frame)[m]
    gid = np.where(stick & (gid >= 0), gid + 100, gid)
    return m, gid, rgb, l


def _group_ids(donor, rgb, lab, skin, ink):
    """group id per pixel: 1..4 a mask colour, 10+ a baked colour group, -1 skin, -2 ink"""
    gid = np.where(lab > 0, lab.astype(int), -3)
    baked = (lab == 0) & ~skin & ~ink
    if donor._baked_centres is not None and baked.any():
        d = ((rgb[baked][:, None, :] - donor._baked_centres[None]) ** 2).sum(-1)
        gid[baked] = 10 + np.argmin(d, 1)
    gid[(lab == 0) & skin] = -1
    gid[(lab == 0) & ink & ~skin] = -2
    gid[(lab > 0) & (luma(rgb) < 12)] = -2  # pure black under a mask: an outline
    return gid


# ------------------------------------------------------------------ which donor

def words(name, *keys):
    return any(re.search(r"\b" + k, name) for k in keys)


HELMETS = {"closed", "open", "horned", "crest", "winged"}
# a word of the item's name that names the donor to draw it like: (word, look)
HINTS = [("santa", 1382), ("golden helmet", 1210), ("viking", 131), ("dragon", 1288), ("draken", 1288), ("pumpkin", 1127),
         ("raccoon", 1371), ("wolf", 899), ("jester", 273), ("pirate", 151), ("bandana", 151), ("turban", 146),
         ("nightmare", 268), ("skull", 145), ("bear", 144), ("falcon", 1282), ("eagle", 1282),
         ("bee", 1776), ("straw", 1245), ("top hat", 471), ("tricorn", 1460), ("beret", 1243)]


# a male outfit's female twin (the same headgear drawn for her)
FEMALE_OF = {1210: 1211, 131: None, 1288: 1289, 1127: 1128, 1371: 1372, 899: 900, 273: 270, 151: 155, 146: None,
             268: 269, 145: None, 1206: 1207, 144: 148, 1282: 1283, 1776: 1777, 1245: None, 471: 472, 1460: 1461,
             1243: 1244, 1382: None}


def item_kinds(entry, info):
    """the kinds of donor an item may take, from its name (and its icon where the name says only 'helmet'),
    or None: an item this engine leaves to the live one (crowns and bands, glasses, earmuffs)"""
    name = entry["name"]
    if words(name, "monocle", "goggles", "spectacles", "glasses", "earmuff", "earmuffs", "wig", "hair", "halo"):
        return None
    if words(name, "crown", "tiara", "circlet", "diadem", "headband", "wreath", "laurel", "regalia", "headdress",
             "band") and not words(name, "helmet", "helm"):
        return None
    if words(name, "pumpkin"):
        return {"pumpkin"}
    if words(name, "jester"):
        return {"jester"}
    if words(name, "skull", "bone", "lich", "death") and not words(name, "bonelord"):
        return {"skull"}
    if words(name, "dragon", "draken", "drake", "wyrm"):
        return {"dragon", "horned", "closed"}
    if words(name, "coif", "cowl", "gugel") and not words(name, "helmet"):
        return {"hood", "pointed"}
    if words(name, "wolf", "werewolf", "bear", "boar", "fox", "gryphon", "griffin", "rabbit", "bunny", "beast",
             "raccoon", "lion", "falcon", "eagle", "owl", "sheep", "ram's", "goat"):
        return {"animal", "mask"}
    if words(name, "viking", "horn", "horned", "devil", "bull", "antler", "krimhorn", "ragnir", "minotaur",
              "maliceforged", "hellstalker", "fiend", "satyr"):
        return {"horned"}
    if words(name, "wing", "winged", "valkyrie", "angel", "harpy"):
        return {"winged", "horned", "crest"}
    if words(name, "mask", "visage", "veil", "mengu"):
        return {"mask", "skull"}
    if words(name, "turban"):
        return {"turban", "cap"}
    if words(name, "bandana"):
        return {"cap"}
    if words(name, "hat", "tricorn", "fedora", "sombrero", "beret", "bonnet"):
        return {"hat", "brim", "tophat", "pointed", "cap"}
    if words(name, "cap") and not words(name, "cape"):
        return {"cap", "hat", "open"}
    if words(name, "hood", "cowl", "coif", "cape", "gugel", "scarf", "shroud", "whispers", "bonehood"):
        return {"hood", "pointed"}
    if words(name, "helmet", "helm", "casque", "visor", "headguard", "headpiece", "galea", "skullguard", "crest",
             "spangenhelm", "head"):
        if info.opening and info.saturation >= 0.2:
            return {"hood", "open"}
        return set(HELMETS)
    return set(HELMETS) if info.saturation < 0.2 else {"hood", "hat", "cap"}


# what each donor has, looked at (by look; a female outfit shares its male's): horns (out to the sides, up),
# bighorns (big curled horns), crest (a plume, a comb, fins on top), visor (the face closed), spikes, wings, brim,
# pointed (a tall pointed top), mantle (cloth down the back)
DONOR_ATTRS = {
    131: {"horns"}, 541: {"bighorns"}, 542: {"bighorns"}, 1713: {"bighorns", "visor"}, 1714: {"bighorns", "visor"},
    1808: {"horns", "spikes", "visor", "ornate"}, 1809: {"horns", "spikes", "visor", "ornate"}, 268: {"visor"}, 269: {"visor"},
    335: {"visor"}, 336: {"visor"}, 512: {"visor", "spikes"}, 513: {"visor", "spikes"}, 884: {"visor", "crest"},
    885: {"visor", "crest"}, 970: {"visor"}, 971: {"visor"}, 1050: {"visor", "bulky"}, 1051: {"visor", "bulky"},
    1210: {"visor", "ornate"}, 1211: {"visor", "ornate"}, 1331: {"visor", "mantle"}, 1332: {"visor", "mantle"}, 1489: {"visor"},
    963: set(), 1662: {"pattern"}, 1663: {"pattern"}, 1745: set(), 139: {"crest"}, 1831: {"wings", "visor", "ornate"},
    1832: {"wings", "visor", "ornate"}, 1288: {"crest"}, 1289: {"crest"}, 145: {"visor"}, 1322: {"horns", "visor", "ornate"},
    1323: {"horns", "visor", "ornate"}, 366: {"brim"}, 367: {"brim"}, 1245: {"brim"}, 1575: {"brim"}, 1576: {"brim"},
    1776: {"brim"}, 1777: {"brim"}, 128: {"brim", "crest"}, 132: {"brim"}, 140: {"brim"}, 136: {"brim"},
    471: {"brim"}, 472: {"brim"}, 1243: {"brim"}, 1244: {"brim"}, 430: {"pointed"}, 431: {"pointed"},
    664: {"pointed"}, 665: {"pointed"}, 432: {"face"}, 433: {"face"}, 1069: {"pointed"}, 1415: {"pointed"}, 1860: {"pointed"}, 130: {"pointed"},
    141: {"pointed"}, 1251: set(), 1460: set(), 1461: set(), 1449: {"crest"}, 1450: {"crest"},
}
ICON_FLAGS = ("horns", "crest", "visor", "brim", "pointed")


def icon_flags(info):
    """what the icon shows: horns or wings out to the sides, a crest or plume on top, a closed face, a brim, a
    pointed top"""
    flags = set()
    if info.side_share >= 0.06:
        flags.add("horns")
    if info.top_share >= 0.035:
        flags.add("crest")
    if (info.dark_mid > 0.25 or info.slit) and not info.opening:
        flags.add("visor")
    if info.brim >= 1.9 and info.aspect >= 0.9:
        flags.add("brim")
    if info.top_narrow < 0.4 and info.aspect < 1.25 and "brim" not in flags or info.top_narrow < 0.3:
        flags.add("pointed")
    return flags


def donor_flags(donor):
    attrs = DONOR_ATTRS.get(donor.key[0], set())
    out = set()
    if attrs & {"horns", "bighorns", "wings"}:
        out.add("horns")
    if attrs & {"crest", "spikes"}:
        out.add("crest")
    for a in ("visor", "brim", "pointed"):
        if a in attrs:
            out.add(a)
    return out


# what a mismatch costs: an item's horns on a donor without (or a donor's on an item without) cost most
FLAG_COST = {"horns": 1.2, "crest": 0.35, "visor": 0.6, "brim": 0.8, "pointed": 0.7}


def distance(info, desc, donor):
    a, b = info.sil > 0.5, desc["sil"] > 0.5
    iou = (a & b).sum() / max(1, (a | b).sum())
    d = 0.8 * (1.0 - iou)
    d += 0.35 * abs(math.log(max(0.2, info.aspect) / max(0.2, desc["aspect"])))
    fi, fd = info.flags, donor_flags(donor)
    for flag, cost in FLAG_COST.items():
        if flag == "visor" and donor.kind not in HELMETS:
            continue
        if (flag in fi) != (flag in fd):
            d += cost
    if donor.kind in HELMETS and "visor" not in fd and desc["face"] > 0.5:
        d += 0.2
    attrs = DONOR_ATTRS.get(donor.key[0], set())
    if "pattern" in attrs:
        d += 0.5  # a camouflage or a texture of its own: it fights the item's colours
    if "face" in attrs:
        d += 0.3  # its own face and aura drawn inside the hood
    if "bulky" in attrs:
        d += 0.35  # a big angular helm with a hook at its side
    if "ornate" in attrs:
        d += 0.45  # engraved all over: on a plain item the engraving reads as noise
    if "mantle" in attrs:
        d += 0.4  # a cloth down the back that the item does not have
    d += 0.1 * min(3, abs(info.n_groups - desc["n_groups"]))
    return d


def rank(sprites, entry, info=None, k=5):
    """the donors for an item, nearest first: [(distance, donor)], or None (not an item this engine draws)"""
    info = info or IconInfo(sprites, entry["id"])
    kinds = item_kinds(entry, info)
    if kinds is None:
        return None
    if kinds & HELMETS and "brim" in info.flags:
        kinds = kinds | {"brim", "hat"}  # a helmet with a brim (a kettle hat): drawn like a brimmed hat
    hinted = [look for word, look in HINTS if word in entry["name"]]
    scored = []
    for donor in library(sprites):
        if donor.kind not in kinds:
            continue
        desc = donor_desc(sprites, donor)
        d = distance(info, desc, donor)
        if donor.key[0] in hinted or donor.key[0] in [FEMALE_OF.get(h) for h in hinted]:
            d -= 1.0
        scored.append((d, donor))
    scored.sort(key=lambda t: t[0])
    return scored[:k]


# ------------------------------------------------------------------ painting

def luma_ramp(pixels):
    """the colour an icon's pixels have at every brightness 0..255: the mean of its pixels near it; outside their
    range the nearest end's colour made darker or lighter"""
    pixels = np.asarray(pixels, float)
    lumas = luma(pixels)
    levels = np.arange(256, dtype=float)
    weight = np.exp(-((lumas[None, :] - levels[:, None]) / 12.0) ** 2)
    total = weight.sum(1)
    ramp = (weight @ pixels) / np.maximum(total, 1e-6)[:, None]
    lo, hi = np.argmin(lumas), np.argmax(lumas)
    for level in range(256):
        if total[level] < 0.05:
            end = pixels[lo] if level < lumas[lo] else pixels[hi]
            ramp[level] = np.clip(end * level / max(1.0, luma(end[None])[0]), 0, 255) if level < lumas[lo] else \
                np.clip(end + (255 - end) * (level - lumas[hi]) / max(1.0, 255 - lumas[hi]), 0, 255)
    # every level at its own brightness (a mean of several colours can be off by a little)
    got = luma(ramp)
    ramp = np.clip(ramp * (levels / np.maximum(got, 1.0))[:, None], 0, 255)
    return ramp


class RetrievedHead:
    """a head item worn as an official headgear, repainted with the item's colours: every material group of the
    donor takes a colour group of the icon, each pixel its tone by its rank of brightness in its group"""
    slot = "head"
    on_top = ALL_WAYS

    def __init__(self, sprites, entry, donor, info, score=0.0):
        self.sprites, self.entry, self.donor, self.info = sprites, entry, donor, info
        self.key = "item_%d" % entry["id"]
        self.item_id, self.name = entry["id"], entry["name"]
        self.archetype = "official %s: %s" % (donor.kind, donor.name.lower())
        self.score = score
        groups = donor_groups(sprites, donor)
        self.assign = assign_groups(groups["list"], info.groups, info.stick_group)
        # each donor group's brightness mapped onto its icon group's: the donor's contrast (its volume) kept within
        # a fifth, centred on the icon's tones; the colour at each brightness is the icon's
        self.tone = {}
        darkest = None
        for g in groups["list"]:
            ig = info.groups[self.assign[g["id"]]]
            ramp = luma_ramp(ig["pixels"])
            il = luma(ig["pixels"])
            lo_i, hi_i = np.percentile(il, 5), np.percentile(il, 95)
            lo_d, hi_d = np.percentile(g["lumas"], 5), np.percentile(g["lumas"], 95)
            wd = max(20.0, hi_d - lo_d)
            wt = float(np.clip(hi_i - lo_i, 0.8 * wd, 1.2 * wd))
            centre = float(np.clip((lo_i + hi_i) / 2.0, wt / 2 + 12, 250 - wt / 2))
            self.tone[g["id"]] = (ramp, lo_d, wd, centre - wt / 2, wt)
            if darkest is None or luma(ramp[int(centre - wt / 2)][None])[0] < luma(darkest[None])[0]:
                darkest = ramp[int(max(0, centre - wt / 2))]
        self.dark = np.clip(np.asarray(darkest if darkest is not None else np.zeros(3)) * 0.45, 0, 40)
        # how much of each group's fine detail to keep: as much as the icon's group has, relative to the donor's
        self.detail_k = {}
        for g in groups["list"]:
            ig = info.groups[self.assign[g["id"]]]
            dd = donor_detail(sprites, donor, g["id"])
            self.detail_k[g["id"]] = float(np.clip(ig["detail"] / max(1.0, dd), 0.3, 1.0)) if dd > 0 else 1.0
        self._cache = {}
        self.graft = bool(info.accent.sum() >= 3)

    def _graft(self, out, gmap, frame):
        """the icon's accents (a cross, a T, a band, gems) laid on the donor's dome facing south and east: the icon's
        dome box on the donor's (facing east its front is the box's right part), each donor pixel taking an accent
        colour where most of the icon pixels it covers are accent"""
        info = self.info
        core = (gmap >= 0) & (gmap < 100)
        if core.sum() < 10:
            return
        ys, xs = np.nonzero(core)
        x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
        iy, ix = np.nonzero(info.core)
        ix0, ix1, iy0, iy1 = ix.min(), ix.max() + 1, iy.min(), iy.max() + 1
        inner = core & ndimage.binary_erosion(out[..., 3] > 0, iterations=1)
        painted = 0
        for y, x in zip(*np.nonzero(inner)):
            u0, u1 = (x - x0) / float(x1 - x0), (x + 1 - x0) / float(x1 - x0)
            v0, v1 = (y - y0) / float(y1 - y0), (y + 1 - y0) / float(y1 - y0)
            if frame[0] == 1:
                u0, u1 = -0.15 + 0.95 * u0, -0.15 + 0.95 * u1
            a0, a1 = int(np.floor(ix0 + u0 * (ix1 - ix0))), int(np.ceil(ix0 + u1 * (ix1 - ix0)))
            b0, b1 = int(np.floor(iy0 + v0 * (iy1 - iy0))), int(np.ceil(iy0 + v1 * (iy1 - iy0)))
            a0, b0 = max(a0, 0), max(b0, 0)
            if a1 <= a0 or b1 <= b0:
                continue
            acc = info.accent[b0:b1, a0:a1]
            if acc.size and acc.mean() >= 0.5:
                c = info.rgb[b0:b1, a0:a1][acc].mean(0)
                # lit as the donor is there: its light against its mean
                out[y, x, :3] = np.clip(c, 0, 255).astype(np.uint8)
                painted += 1
        return painted

    def frame(self, frame):
        if frame in self._cache:
            return self._cache[frame]
        donor = self.donor
        rgba = donor.rgba(frame)
        mask = rgba[..., 3] > 0
        out = np.zeros((64, 64, 4), np.uint8)
        if not mask.any():
            return out
        mask, gid, rgb, l = frame_gid(self.sprites, donor, frame)
        colour = rgb.copy()
        # the donor's light split in its volume (blurred inside each group) and its fine detail (engraving, scales,
        # rivets), the detail kept as strong as the item's own sprite has it
        gmap = np.full((64, 64), -9)
        gmap[mask] = gid
        limg = np.zeros((64, 64))
        limg[mask] = l
        l = l.copy()
        for g, k in self.detail_k.items():
            region = gmap == g
            if k >= 0.99 or region.sum() < 4:
                continue
            smooth = _smooth_in(limg, region, 1.0)
            sel = gid == g
            l[sel] = (smooth + k * (limg - smooth))[region]
        groups = donor_groups(self.sprites, donor)["by_id"]
        for g, info in groups.items():
            sel = gid == g
            if not sel.any() or g not in self.tone:
                continue
            ramp, lo_d, wd, lo_t, wt = self.tone[g]
            target = lo_t + (l[sel] - lo_d) / wd * wt
            colour[sel] = ramp[np.clip(np.round(target), 8, 252).astype(int)]
        ink = gid == -2
        # lines: dark in the item's darkest hue, as dark as the donor's
        lv = ink_level(self.sprites, donor)
        colour[ink] = np.clip(self.dark[None] * (l[ink] / lv)[:, None] + l[ink][:, None] * 0.25, 0, 255)
        out[mask, :3] = np.clip(colour, 0, 255).astype(np.uint8)
        out[mask, 3] = 255
        if frame[0] in (1, 2) and self.graft:
            self._graft(out, gmap, frame)
        self._cache[frame] = out
        return out


def assign_groups(donor_groups_list, icon_groups, stick_group=None):
    """donor group id -> icon group index: the largest to the largest (and by brightness), one to one as far as
    they go; a donor's extra groups take the icon group nearest them. What sticks out of the donor's dome takes the
    colour of what sticks out of the icon's (its horns, its plume), or its own group's. An icon's small groups (a
    gem, a few glints) go only to a donor's small groups"""
    ni = len(icon_groups)
    if ni == 0:
        return {}
    main = [g for g in donor_groups_list if not g["stick"]]
    # largest donor group first, each to the icon group that still has room for it (an icon group's share is its
    # room: two donor parts may share the icon's main colour), near it in brightness and colour
    room = [ig["share"] for ig in icon_groups]
    out = {}
    for g in sorted(main, key=lambda g: -g["share"]):
        best, best_cost = 0, None
        for b, ig in enumerate(icon_groups):
            c = 2.0 * max(0.0, g["share"] - room[b]) + 0.6 * abs(g["luma"] - ig["luma"]) / 255.0
            c += 0.5 * abs(room[b] - g["share"])
            if b > 0:
                c += 0.25  # the icon's main colour first: an accent is for what is left
            if g["baked"]:
                c += 0.5 * np.linalg.norm(g["chroma"] - ig["chroma"])
            if ig["share"] < 0.07 and g["share"] >= 0.04:
                c += 5.0
            if best_cost is None or c < best_cost:
                best, best_cost = b, c
        out[g["id"]] = best
        room[best] -= g["share"]
    for g in donor_groups_list:
        if g["stick"]:
            base = out.get(g["id"] - 100, 0)
            out[g["id"]] = stick_group if stick_group is not None else base
    return out


# ------------------------------------------------------------------ the engine

THRESHOLD = 1.6


# where the retrieved headgear was judged as good as or better than the live engine (side by side on all 136 head
# items, 2026-11-30): a donor the item's name names (the golden helmet, the pirate's and santa's hats, the dragon
# slayer's helm, the wolf's head), a hood near enough to an official hood, and a plain closed helmet near enough to the
# Nightmare's or the Retro Knight's (the cleanest official closed helms). Masks, crowns, hats and horned or winged
# helmets without a named donor read worse than the live drawings: the library has nothing close to them.
GATE_PLAIN = {268, 269, 970, 971}


def accepted(entry, donor, score, hinted, info):
    if hinted and score < 0.4:
        return True
    if donor.kind == "hood" and score < 0.3:
        return True
    if donor.kind == "closed" and donor.key[0] in GATE_PLAIN and score < 0.28 and "crest" not in info.flags:
        return True
    return False


def make_v4(sprites, entry, gate=True):
    """the item worn as the nearest official headgear, or None (not a head item this engine draws, or one the live
    engine draws better: gate=False gives the nearest headgear whatever its distance)"""
    if entry.get("slot") != "head" or entry["id"] in KEEP_LIVE:
        return None
    try:
        info = IconInfo(sprites, entry["id"])
    except Exception:
        return None
    best = rank(sprites, entry, info, 1)
    if not best:
        return None
    score, donor = best[0]
    hinted = any(word in entry["name"] for word, _ in HINTS)
    if gate and not accepted(entry, donor, score, hinted, info):
        return None
    if not gate and score > THRESHOLD:
        return None
    return RetrievedHead(sprites, entry, donor, info, score)


# items that still read better live (looked at): the falcon coif is a coif, not the falconer's bird head; the warrior
# helmet's red plume is lost on the Nightmare's helm
KEEP_LIVE = {28715, 3369}
