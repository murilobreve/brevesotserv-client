# Head items drawn from examples (helmet engine 5): the official outfits'
# addons carry real headgear (the Knight's horned helmet, the Golden's closed
# helmet, the Norseman's horns, hats, hoods, masks), drawn by the artists in
# all 72 frames on the Citizen's skeleton (the paper doll's body). An addon's
# pictures hold only the addon, so its headgear is cut out clean: the pixels
# of the addon that sit on the head (the Citizen's head zone, grown) and do
# not go below the neck.
#
# A new helmet is matched to the nearest example (its sprite's silhouette
# against the example's worn front view, whether it covers the face), and its
# worn frames are the example's, repainted with the new item's colours:
#   - facing south and east, each pixel takes the colour of the item's sprite
#     at the same place of the headgear's box (the sprite is a front view), its
#     brightness moved by the example's own shading (the form stays the
#     artist's);
#   - facing north and west (the back), the example's brightness ranked onto
#     the sprite's main colour (no front ornaments on the back);
#   - the example's dark lines and outline stay dark.
#
#   choose_helmet(sprites, entry, pal) -> an item (.frame(f) -> 64x64 RGBA,
#       .archetype, .on_top) or None when no example is near enough
#   library(sprites) -> the examples found (look, addon, name, descriptors)
import json
import math
import os

import numpy as np
from PIL import Image
from scipy import ndimage

from outfit_parts import FRAMES, frame_of, luma
from paperdoll_kit import IconTexture, icon

HERE = os.path.dirname(os.path.abspath(__file__))
ALL_WAYS = {0: True, 1: True, 2: True, 3: True}
STAND_S = (2, False, 0, False)
GRID = 12  # silhouettes compared at this size

# addons on the head that are a weapon, loose feathers or broken pieces rather than headgear: (look, addon)
NOT_HEADGEAR = {(1042, 2), (908, 2), (1725, 2), (1568, 2), (1500, 2), (1202, 1)}

# what each example is (looked at one by one): closed, open, horned, hat, hood, mask, skull, animal, dragon,
# pumpkin, crown, odd. An item is matched among the examples of its own kind first.
KIND = {
    (128, 2): "hat", (131, 2): "horned", (132, 2): "hat", (144, 2): "animal", (145, 2): "skull", (146, 2): "hood",
    (151, 2): "hat", (154, 1): "mask", (268, 1): "closed", (273, 2): "hat", (289, 2): "hat", (335, 2): "closed",
    (367, 2): "hat", (472, 2): "hat", (541, 2): "horned", (577, 1): "closed", (633, 1): "open", (884, 2): "closed",
    (899, 1): "animal", (931, 2): "odd", (955, 2): "odd", (957, 1): "open", (1023, 2): "crown", (1051, 2): "closed",
    (1127, 2): "pumpkin", (1210, 2): "closed", (1245, 1): "hat", (1251, 2): "hat", (1279, 2): "animal",
    (1282, 1): "animal", (1288, 2): "dragon", (1322, 2): "skull", (1371, 2): "animal", (1415, 2): "odd",
    (1460, 2): "hat", (1489, 1): "closed", (1575, 2): "hat", (1618, 1): "hood", (1662, 2): "open",
    (1713, 2): "horned", (1722, 2): "mask", (1776, 2): "hat", (1809, 2): "horned",
}

# a word of the item's name that names the example to draw it like (look, addon)
HINT = [("viking", (131, 2)), ("golden", (1210, 2)), ("dragon", (1288, 2)), ("skull", (145, 2)), ("pumpkin", (1127, 2)),
        ("raccoon", (1371, 2)), ("wolf", (899, 1)), ("jester", (273, 2)), ("pirate", (151, 2)), ("bandana", (151, 2)),
        ("turban", (146, 2))]
# the kinds this engine draws better than paperdoll_head (side by side, 2026-11-30): an official example with the same
# shape exists for them; helmets, hats, hoods and crowns stay with paperdoll_head unless a hint names an example
WIN_KINDS = {"dragon", "skull", "pumpkin", "horned", "animal"}
# items that keep their own drawing (the demon helmet's fins and gold T read better hand-made)
KEEP = {3387}

_cache = {}


def _body(sprites):
    if "body" not in _cache:
        import paperdoll
        _cache["body"] = paperdoll.Body(sprites, os.path.join(HERE, "tibia-body.json"))
    return _cache["body"]


def head_region(body, frame):
    """where headgear may be in a frame: the Citizen's head grown by 7 pixels, nothing below the neck (along the
    body's axis)"""
    key = ("region", frame)
    if key in _cache:
        return _cache[key]
    from body_puppet import HEAD
    base = body.base(frame)
    head = (base["zones"] == HEAD) & base["alpha"]
    grown = ndimage.binary_dilation(head, iterations=7)
    j = body.joints[frame]
    neck, top = np.array(j["neck"], float), np.array(j["head"], float)
    up = (top - neck) / max(1e-6, np.linalg.norm(top - neck))
    gy, gx = np.mgrid[0:64, 0:64]
    along = (gx + 0.5 - neck[0]) * up[0] + (gy + 0.5 - neck[1]) * up[1]
    region = grown & (along > -0.5)
    _cache[key] = (region, head, base["face"])
    return _cache[key]


def headgear(sprites, body, look, addon, frame):
    """the addon's pixels on the head in one frame (64x64 RGBA, raw: masked parts are grey, shaded)"""
    picture = np.array(frame_of(sprites, look, frame, addon=addon)).copy()
    alpha = picture[..., 3] > 0
    if not alpha.any():
        return picture * 0
    region, head, _ = head_region(body, frame)
    parts, count = ndimage.label(alpha, structure=np.ones((3, 3)))
    keep = np.zeros_like(alpha)
    near = ndimage.binary_dilation(head, iterations=2)
    for i in range(1, count + 1):
        piece = parts == i
        inside = (piece & region).sum()
        if (piece & near).any() and inside >= 0.6 * piece.sum():
            keep |= piece & region
    out = np.zeros_like(picture)
    out[keep] = picture[keep]
    return out


def silhouette(mask):
    """a mask's silhouette in its own box, GRID x GRID, and its aspect (width / height)"""
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return np.zeros((GRID, GRID)), 1.0
    crop = mask[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    small = np.array(Image.fromarray((crop * 255).astype(np.uint8)).resize((GRID, GRID), Image.BILINEAR)) / 255.0
    return small, crop.shape[1] / float(crop.shape[0])


def library(sprites):
    """the headgear of every male outfit's addons that fits the Citizen: [{look, addon, name, frames, sil, aspect,
    face, size}]"""
    if "library" in _cache:
        return _cache["library"]
    body = _body(sprites)
    outfits = json.load(open(os.path.join(HERE, "tibia-outfits.json")))["outfits"]
    found = []
    for key, info in sorted(outfits.items(), key=lambda kv: int(kv[0])):
        if info.get("sex") != "male" or not info.get("fits"):
            continue
        look = int(key)
        for addon in (1, 2):
            if (look, addon) in NOT_HEADGEAR:
                continue
            front = headgear(sprites, body, look, addon, STAND_S)
            mask = front[..., 3] > 0
            region, head, face = head_region(body, STAND_S)
            if mask.sum() < 28 or (mask & head).sum() < 0.3 * head.sum():
                continue  # not headgear: too small or not on the head
            frames = {f: headgear(sprites, body, look, addon, f) for f in FRAMES}
            if min((v[..., 3] > 0).sum() for v in frames.values()) < 10:
                continue  # missing in some frame
            sil, aspect = silhouette(mask)
            px = front[mask][:, :3].astype(np.float32)
            from paperdoll_kit import hsv_of
            h, sat, val = hsv_of(px)
            coloured = sat > 0.3
            hue = float(np.angle(np.mean(np.exp(2j * np.pi * h[coloured]))) / (2 * np.pi) % 1) if coloured.mean() > 0.4 else None
            found.append({"hue": hue, "look": look, "addon": addon, "name": info["name"], "kind": KIND.get((look, addon), "odd"),
                          "frames": frames, "sil": sil,
                          "aspect": aspect, "face": float((mask & face).sum()) / max(1, face.sum()),
                          "size": int(mask.sum())})
    _cache["library"] = found
    return found


def icon_hue(tex):
    from paperdoll_kit import hsv_of
    px = tex.rgb[tex.alpha]
    h, sat, val = hsv_of(px)
    coloured = sat > 0.3
    if coloured.mean() < 0.4:
        return None
    return float(np.angle(np.mean(np.exp(2j * np.pi * h[coloured]))) / (2 * np.pi) % 1)


def icon_descriptor(sprites, item):
    tex = IconTexture.of(sprites, item)
    sil, aspect = silhouette(tex.alpha)
    # a closed helmet: dark pixels in the middle of the sprite (a visor), as paperdoll_head judges it
    a = np.array(icon(sprites, item)).astype(np.float32)
    alpha = a[..., 3] > 0
    ys, xs = np.nonzero(alpha)
    cy, cx = (ys.min() + ys.max()) / 2, (xs.min() + xs.max()) / 2
    h, w = ys.max() - ys.min() + 1, xs.max() - xs.min() + 1
    yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
    middle = alpha & (np.abs(yy - cy - h * 0.08) < h * 0.22) & (np.abs(xx - cx) < w * 0.2)
    closed = float((luma(a[middle][:, :3]) < 60).mean()) if middle.sum() > 4 else 0.0
    return tex, sil, aspect, closed


def kind_of(sprites, entry):
    """the kind of example an item should be drawn like, from its name and its sprite"""
    import re
    name = entry["name"]

    def has(*keys):
        return any(re.search(r"\b" + k, name) for k in keys)

    if has("pumpkin"):
        return "pumpkin"
    if has("skull", "bone", "death", "lich") and not has("bonelord"):
        return "skull"
    if has("dragon", "draken", "drake"):
        return "dragon"
    if has("horn", "viking", "devil", "demon", "bull", "ram", "antler", "krimhorn", "ragnir", "maliceforged"):
        return "horned"
    if has("wolf", "werewolf", "bear", "boar", "fox", "gryphon", "rabbit", "bunny", "beast"):
        return "animal"
    if has("crown", "tiara", "circlet", "diadem", "headdress"):
        return "crown"
    if has("mask", "visage", "face"):
        return "mask"
    if has("hat", "tricorn", "fedora", "sombrero", "beret", "cap", "bonnet"):
        return "hat"
    if has("hood", "cowl", "coif", "turban", "bandana", "scarf", "cape"):
        return "hood"
    return None  # a helmet: closed or open by the sprite


def distance(desc, example):
    _, sil, aspect, closed = desc
    a, b = sil > 0.5, example["sil"] > 0.5
    iou = (a & b).sum() / max(1, (a | b).sum())
    shape = 1.0 - iou
    ratio = abs(math.log(max(0.2, aspect) / max(0.2, example["aspect"])))
    covers = example["face"] > 0.35  # the example covers the face: a closed helm
    face = abs(float(closed > 0.25) - float(covers))
    colour = 0.0
    hue = icon_hue(desc[0])
    if example.get("hue") is not None:
        if hue is None:
            colour = 0.25  # a coloured example for a grey item: its colours fight the item's
        else:
            d = abs(hue - example["hue"]) % 1
            colour = 0.3 * min(d, 1 - d) / 0.5 - 0.1
    return shape + 0.6 * ratio + 0.5 * face + colour


def nearest(sprites, item, k=3, entry=None):
    """the k nearest examples: of the item's own kind first (a helmet: closed or open by its visor), by shape"""
    desc = icon_descriptor(sprites, item)
    lib = library(sprites)
    kind = kind_of(sprites, entry) if entry else None
    if kind is None:
        kind = "closed" if desc[3] > 0.25 else "open"
        kinds = {kind, "closed" if kind == "open" else "open"}
    else:
        kinds = {kind}
    hinted = None
    if entry:
        for word, key in HINT:
            if word in entry["name"]:
                hinted = key
                break
    penalty = lambda ex: (-1.0 if (ex["look"], ex["addon"]) == hinted else 0.0) + \
        (0.0 if ex["kind"] == kind else (0.4 if ex["kind"] in kinds else 2.0))
    scored = sorted(((distance(desc, ex) + penalty(ex), i) for i, ex in enumerate(lib)))
    return desc, [(d, lib[i]) for d, i in scored[:k]]


class PairedHelmet:
    """a head item worn as an example's headgear, in the item's colours"""
    slot = "head"
    on_top = ALL_WAYS

    def __init__(self, sprites, entry, example, desc):
        self.sprites, self.entry, self.example = sprites, entry, example
        self.key = "item_%d" % entry["id"]
        self.item_id, self.name = entry["id"], entry["name"]
        self.archetype = "helmet like %s (addon %d)" % (example["name"].lower(), example["addon"])
        self.tex = desc[0]
        rgb = self.tex.rgb[self.tex.alpha]
        values = luma(rgb)
        bright = rgb[values > 45] if (values > 45).sum() > 6 else rgb
        # the main colour for the back: the largest group of the sprite's colours (by hue and brightness)
        from paperdoll_kit import clusters
        labels, _ = clusters(bright, 3)
        # the back: every colour of the sprite but its darkest tenth and its glints, darkest first, so the back keeps
        # the sprite's range of light (one group alone came out flat)
        ordered = bright[np.argsort(luma(bright))]
        n = len(ordered)
        self.back_ramp = ordered[int(n * 0.1):max(int(n * 0.1) + 1, int(n * 0.95))]
        # every colour of its large groups, darkest first (a few red eyes or gems do not go on the back)
        sizes = np.bincount(labels, minlength=3)
        common = bright[sizes[labels] >= 0.15 * len(bright)]
        common = common if len(common) >= 6 else bright
        self.all_sorted = common[np.argsort(luma(common))]
        # the example's brightness over all its frames: what is mid-tone for it
        lumas = np.concatenate([luma(v[v[..., 3] > 0][:, :3].astype(np.float32)) for v in example["frames"].values()])
        self.ex_mid = float(np.median(lumas[lumas > 45])) if (lumas > 45).any() else 128.0
        self.ex_low, self.ex_high = float(np.percentile(lumas, 5)), float(np.percentile(lumas, 97))
        self.icon_mid = float(np.median(luma(bright)))

    def frame(self, frame):
        src = self.example["frames"][frame]
        mask = src[..., 3] > 0
        out = np.zeros((64, 64, 4), np.uint8)
        if not mask.any():
            return out
        L = luma(src[..., :3].astype(np.float32))
        dark = mask & (L < 40)
        edge = mask & ~ndimage.binary_erosion(mask)
        ys, xs = np.nonzero(mask)
        colour = np.zeros((64, 64, 3))
        if frame[0] in (1, 2):
            # the sprite laid on the headgear's box (a front view); facing east the visible side is the sprite's
            # right part (the face side), so its box is mapped onto the left 60% to 100% of the sprite
            y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
            u = (xs + 0.5 - x0) / max(1, x1 - x0)
            v = (ys + 0.5 - y0) / max(1, y1 - y0)
            if frame[0] == 1:
                u = 0.25 + 0.75 * u
            base, inside = self.tex.sample(u, v)
            base = base.astype(float)
            # the example's shading moves the sprite's colour: brightness ratio around the example's mid tone
            ratio = np.clip((L[ys, xs] + 8) / (self.ex_mid + 8), 0.45, 1.6)
            lit = np.where(ratio[:, None] > 1, base + (255 - base) * (ratio[:, None] - 1) * 0.55, base * (0.35 + 0.65 * ratio[:, None]))
            colour[ys, xs] = lit
        else:
            # the back: the example's brightness ranked onto the sprite's colours, darks included, so the back keeps
            # the example's plates and shading (a linear map onto the light colours alone came out one flat blob)
            inner = mask & ~dark
            iy, ix = np.nonzero(inner)
            if len(ix):
                order = np.argsort(np.argsort(L[iy, ix] + 0.01 * (ix - iy)))
                rank = (order + 0.5) / len(order)
                ramp = self.all_sorted
                t = 0.04 + 0.93 * rank
                colour[iy, ix] = ramp[np.clip((t * (len(ramp) - 1)).astype(int), 0, len(ramp) - 1)]
            colour[mask & dark] = self.back_ramp[0]
        colour[dark] = np.clip(colour[dark] * 0.3, 0, 60)
        outline = edge & (L < 70)
        colour[outline] = (0, 0, 0)
        out[mask, :3] = np.clip(colour[mask], 0, 255).astype(np.uint8)
        out[mask, 3] = 255
        return out


THRESHOLD = 0.75


def hinted(entry):
    """a hint names an example, unless the item is a crown (the golden crown is not the Golden's helmet)"""
    import re
    if re.search(r"\b(crown|tiara|circlet|diadem)", entry["name"]):
        return False
    return any(word in entry["name"] for word, _ in HINT)


def choose_helmet(sprites, entry, pal=None):
    """the paired helmet for a head item where this engine wins (a kind in WIN_KINDS, or a name that hints an
    example), or None (paperdoll_head draws it)"""
    if entry.get("slot") != "head" or entry["id"] in KEEP:
        return None
    if kind_of(sprites, entry) not in WIN_KINDS and not hinted(entry):
        return None
    desc, best = nearest(sprites, entry["id"], 1, entry)
    if not best or best[0][0] > THRESHOLD:
        return None
    return PairedHelmet(sprites, entry, best[0][1], desc)
