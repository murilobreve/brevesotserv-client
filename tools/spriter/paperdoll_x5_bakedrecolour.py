# x5 "bakedrecolour": moulds with their BAKED colours brought to the item.
#
# A mould (paperdoll_molds) paints only the donor's mask channels in the item's colours; the donor's baked
# pixels (channel 0: the Golden outfit's gold, the Nightmare's white chest, the Dragon Slayer's greens, a
# crown's gems) stay as the donor has them, whatever the item. Here those baked pixels are recoloured too
# when they clash with the item:
#   - the baked pixels of the mould (over a few frames, so every frame agrees) are grouped into MATERIALS by
#     hue and saturation (and lightness for the greys: white cloth is not black iron); the outline and the
#     dark lines (very dark pixels) are left as they are, and so are skin pixels;
#   - the item's icon is grouped the same way: its colour groups, each with its own ramp (its pixels sorted
#     by brightness: a gold group runs brown -> yellow -> cream);
#   - a material that matches a group of the icon (a golden donor on a golden item) is kept as the donor
#     drew it; one that clashes takes a group of the icon: the group the layer lacks most (the icon's share
#     of it minus the layer's), near in colour, metal to metal (gold or silver donors to the icon's metal);
#     a small saturated material (gems, a jewel, an eye) is an accent: it takes the icon's accent, if the
#     icon has one, else keeps its own colour;
#   - each recoloured pixel keeps the official shading by RANK (as paperdoll_learned for the magic plate):
#     its brightness rank within its material (over the frames) picks the colour of that rank in the icon
#     group's ramp, with the ramp stretched so a metal keeps at least most of the donor's contrast.
#
#   make_x5(sprites, entry) -> a layer (.frame(f) -> 64x64x4, .on_top) for an item drawn by a mould, else None
#   recoloured(sprites, entry) -> (layer, report) where report says, per material, what was done
import numpy as np
from scipy import ndimage

import paperdoll_molds as M
from outfit_parts import luma

LINE = 46          # baked pixels darker than this are the outline and the lines between parts: kept
KEEP = 0.30        # a material this near an icon group (chroma + lightness distance) is kept as it is
ACCENT = 0.06      # a material under this share of the layer, and saturated, is an accent
FRAMES_SEEN = ((2, False, 0, False), (1, False, 0, False), (0, False, 0, False), (3, False, 0, False),
               (2, True, 2, False), (1, True, 5, False), (0, True, 2, False), (3, True, 5, False))
_cache = {}


def hsv(rgb):
    a = np.asarray(rgb, float) / 255.0
    mx, mn = a.max(-1), a.min(-1)
    s = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    d = np.maximum(mx - mn, 1e-6)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) / 6.0
    return h, s, mx


def features(rgb):
    """a colour as a point: its chroma (hue as an angle, saturation as the radius) and, weaker, its lightness"""
    h, s, v = hsv(rgb)
    w = np.clip(s * 1.5, 0, 1) * np.clip(v * 2.2, 0, 1)  # a near black pixel has no hue to speak of
    # a hue is one material from its shadow to its light (a grey too: the light of a steel plate is its white);
    # lightness only weakly, the decision (distance) weighs it apart
    return np.stack([np.cos(2 * np.pi * h) * w, np.sin(2 * np.pi * h) * w, 0.12 * v], -1)


def distance(material, group):
    """how far a material is from an icon group: their chroma, and how far the material's lightness lies outside
    the group's (white cloth is not a black iron group, a grey of the group's range is)"""
    chroma = np.hypot(*(material["point"][:2] - group["point"][:2]))
    # medians of the lit halves: a dark iron skull is not a bone-white one, though both run from black to grey
    light = np.percentile(material["ranks"], 70)
    other = np.percentile(group["light"], 70)
    out = max(0.0, abs(light - other) - 45) / 255.0
    return float(np.hypot(chroma, 1.6 * out))


def groups(rgb, k=4, merge=0.22, rounds=12):
    """colour groups of pixels: labels and centres (k-means from far apart seeds, near centres merged)"""
    points = features(rgb)
    k = min(k, len(points))
    if k == 0:
        return np.zeros(0, int), np.zeros((0, 3))
    w = np.hypot(points[:, 0], points[:, 1])
    centres = [points[int(np.argmax(w))]]
    while len(centres) < k:
        d = np.min([((points - c) ** 2).sum(1) for c in centres], axis=0)
        if d.max() < merge ** 2:
            break
        centres.append(points[int(np.argmax(d))])
    centres = np.array(centres)
    for _ in range(rounds):
        labels = np.argmin(((points[:, None] - centres[None]) ** 2).sum(-1), 1)
        centres = np.array([points[labels == j].mean(0) if (labels == j).any() else centres[j]
                            for j in range(len(centres))])
        # merge centres closer than `merge`
        keep = []
        for j in range(len(centres)):
            if (labels == j).any() and all(np.linalg.norm(centres[j] - centres[i]) >= merge for i in keep):
                keep.append(j)
        centres = centres[keep]
    labels = np.argmin(((points[:, None] - centres[None]) ** 2).sum(-1), 1)
    return labels, centres


def families(centres):
    """the material of each colour group: gold shades from brown-orange shadow to yellow light (its hue turns
    with its light) are one material, every other group its own"""
    angle = (np.arctan2(centres[:, 1], centres[:, 0]) / (2 * np.pi)) % 1.0
    radius = np.hypot(centres[:, 0], centres[:, 1])
    gold = (angle > 0.07) & (angle < 0.19) & (radius > 0.3)
    out = np.arange(len(centres))
    if gold.sum() > 1:
        out[gold] = np.flatnonzero(gold)[0]
    return out


def nearest(rgb, centres, family):
    return family[np.argmin(((features(rgb)[:, None] - centres[None]) ** 2).sum(-1), 1)]


def metallic(rgb):
    """a material is metal when it is gold (yellow-orange, saturated) or silver (grey) with a wide light range"""
    h, s, v = hsv(rgb)
    light = luma(np.asarray(rgb, float))
    spread = np.percentile(light, 90) - np.percentile(light, 10) if len(light) > 3 else 0
    gold = 0.07 < np.median(h) < 0.19 and np.median(s) > 0.35
    silver = np.median(s) < 0.22
    return (gold or silver) and spread > 45, "gold" if gold else "silver" if silver else None


class IconGroups:
    """the item's icon in colour groups, each with its ramp (its pixels sorted by brightness)"""

    def __init__(self, sprites, item_id):
        from paperdoll_kit import icon
        a = np.array(icon(sprites, item_id)).astype(np.float32)
        alpha = a[..., 3] > 0
        edge = alpha & ~ndimage.binary_erosion(alpha)
        light = luma(a[..., :3])
        keep = alpha & ~(edge & (light < 60)) & (light > 30)
        pixels = a[keep][:, :3]
        if len(pixels) < 8:
            pixels = a[alpha][:, :3]
        labels, centres = groups(pixels, k=5, merge=0.22)
        labels = families(centres)[labels]
        self.groups = []
        for j in range(len(centres)):
            px = pixels[labels == j]
            if len(px) < 2:
                continue
            px = px[np.argsort(luma(px))]
            h, s, v = hsv(px)
            metal, kind = metallic(px)
            self.groups.append({"pixels": px, "share": len(px) / len(pixels), "point": features(px).mean(0),
                                "light": luma(px),
                                "sat": float(np.median(s)), "metal": metal, "kind": kind,
                                "lit": px[len(px) // 2:].mean(0)})
        self.groups.sort(key=lambda g: -g["share"])

    def ramp(self, g, tones=8):
        px = g["pixels"]
        out = []
        for i in range(tones):
            lo, hi = int(len(px) * i / tones), int(len(px) * (i + 1) / tones)
            out.append(px[lo:max(hi, lo + 1)].mean(0))
        return np.array(out)


def baked_of(picture, channel):
    """the baked pixels that are a material's: not transparent, not masked, not outline or line"""
    alpha = picture[..., 3] > 0
    light = luma(picture[..., :3].astype(float))
    return alpha & (channel == 0) & (light >= LINE)


def analyse(sprites, moulded, item_id):
    """the plan: the mould's baked materials and what each becomes for this item"""
    pics = [M.piece(sprites, moulded.mould, f) for f in FRAMES_SEEN]
    pixels, layer_total, masked = [], 0, []
    for picture, channel in pics:
        baked = baked_of(picture, channel)
        pixels.append(picture[baked][:, :3].astype(float))
        alpha = picture[..., 3] > 0
        layer_total += int(alpha.sum())
        for c, index in moulded.colours.items():
            n = int(((channel == c) & alpha).sum())
            if n:
                masked.append((M.palette_rgb()[index], n))
    pixels = np.concatenate(pixels) if pixels else np.zeros((0, 3))
    plan = {"materials": [], "centres": np.zeros((0, 3))}
    if len(pixels) < 12 or layer_total == 0:
        return plan
    from paperdoll_v4_retrieval_head import is_skin
    # the head library keeps a face's skin in some headgear (a mask's chin): not a material
    skin = is_skin(sprites, pixels) if moulded.mould[2] == "head" else np.zeros(len(pixels), bool)
    labels, centres = groups(pixels, k=5, merge=0.22)
    family = families(centres)
    labels = family[labels]
    icon = IconGroups(sprites, item_id)
    if not icon.groups:
        return plan
    # what of each icon group the layer already shows: the masked channels (their palette colour), by nearest
    have = np.zeros(len(icon.groups))
    for rgb, n in masked:
        c = np.asarray(rgb, float)[None] * 0.8  # the palette colour on a light grey template
        pseudo = {"point": features(c)[0], "ranks": luma(c)}
        have[int(np.argmin([distance(pseudo, g) for g in icon.groups]))] += n
    materials = []
    for j in range(len(centres)):
        sel = (labels == j) & ~skin
        if sel.sum() < 3:
            continue
        px = pixels[sel]
        h, s, v = hsv(px)
        metal, kind = metallic(px)
        materials.append({"label": j, "pixels": px, "share": sel.sum() / layer_total, "point": centres[j],
                          "sat": float(np.median(s)), "metal": metal, "kind": kind,
                          "ranks": np.sort(luma(px))})
    materials.sort(key=lambda m: -m["share"])
    for m in materials:
        d = np.array([distance(m, g) for g in icon.groups])
        m["near"] = float(d.min())
        # kept when an icon group matches it and is big enough to carry it: a demon armour's thin gold trim
        # does not make a whole golden cuirass right
        big = np.array([g["share"] >= min(0.6 * m["share"], 0.45) for g in icon.groups])
        if (d < KEEP)[big].any():
            m["do"], m["target"] = "keep", int(np.argmin(np.where(big, d, 9)))
            have[m["target"]] += m["share"] * layer_total
            continue
        h, s, v = hsv(m["pixels"])
        if m["share"] < 0.08 and 0.02 < np.median(h) < 0.13 and np.median(v) < 0.5:
            # dark brown leather (straps, belts, a scabbard) goes with any item: the official look kept
            m["do"], m["target"] = "keep leather", None
            continue
        if m["share"] < ACCENT and m["sat"] > 0.4 and np.median(v) > 0.5:
            # an accent (gems): the icon's own accent, a small saturated group apart from the main one
            main = icon.groups[0]
            accents = [i for i, g in enumerate(icon.groups)
                       if i > 0 and g["sat"] > 0.4 and g["share"] < 0.3 and np.median(hsv(g["pixels"])[2]) > 0.45
                       and np.hypot(*(g["point"][:2] - main["point"][:2])) > 0.3]
            if not accents:
                m["do"], m["target"] = "keep accent", None
                continue
            # the most saturated of them (a gem), unless one is the material's own colour
            m["do"], m["target"] = "accent", max(accents, key=lambda i: icon.groups[i]["sat"] - d[i])
            continue
        need = np.array([g["share"] for g in icon.groups]) - have / max(1, layer_total)
        score = need - 0.35 * d
        # a group of the icon much smaller than the material does not take it (a 5% trim colour is not a chest)
        score -= np.array([1.0 if g["share"] < 0.6 * m["share"] else 0 for g in icon.groups])
        if m["metal"]:
            score += np.array([0.25 if g["metal"] else 0 for g in icon.groups])
        t = int(np.argmax(score))
        # the group it would take is the one it already matches: the donor's own shading beats the icon's ramp
        m["do"], m["target"] = ("keep" if d[t] < KEEP else "recolour"), t
        have[t] += m["share"] * layer_total
    plan["materials"] = materials
    plan["centres"] = centres
    plan["family"] = family
    plan["icon"] = icon
    plan["skin_head"] = moulded.mould[2] == "head"
    return plan


class Recoloured:
    """a mould layer with its clashing baked materials in the item's colours"""

    def __init__(self, sprites, entry, moulded):
        self.sprites, self.entry, self.moulded = sprites, entry, moulded
        self.archetype = moulded.archetype + " baked-recoloured"
        self.on_top = moulded.on_top
        self.plan = analyse(sprites, moulded, entry["id"])
        self.maps = {}
        icon = self.plan.get("icon")
        moved = [m for m in self.plan["materials"] if m["do"] in ("recolour", "accent")]
        for m in moved:
            g = icon.groups[m["target"]]
            ramp = icon.ramp(g)
            # materials going to the same icon group share one rank table, so a white chest and its grey
            # shadows stay light and dark relative to each other
            same = [o for o in moved if o["target"] == m["target"] and o["do"] == m["do"]]
            src = np.sort(np.concatenate([o["ranks"] for o in same]))
            metal = any(o["metal"] for o in same)
            # keep the donor's contrast: the ramp's light range at least 75% of the material's (90% for metal)
            s_lo, s_hi = np.percentile(src, 5), np.percentile(src, 95)
            r_l = luma(ramp)
            r_lo, r_hi = r_l[0], r_l[-1]
            want = (s_hi - s_lo) * (0.9 if metal else 0.75)
            if r_hi - r_lo < want:
                # stretched about its middle, by at most 45 levels each way, each tone scaled in brightness
                # without leaving its hue (no channel clipped: a red does not go pink, a green does not go white)
                mid = (r_lo + r_hi) / 2
                lo = max(18.0, r_lo - 45, mid - want / 2)
                hi = min(235.0, r_hi + 45, mid + want / 2)
                goal = np.where(np.linspace(0, 1, len(ramp)) < 0.5,
                                np.minimum(r_l, lo + (hi - lo) * np.linspace(0, 1, len(ramp))),
                                np.maximum(r_l, lo + (hi - lo) * np.linspace(0, 1, len(ramp))))
                k = np.minimum(goal / np.maximum(r_l, 1), 255.0 / np.maximum(ramp.max(1), 1))
                ramp = np.clip(ramp * k[:, None], 0, 255)
            self.maps[m["label"]] = (src, ramp)
        self._frames = {}

    def frame(self, f):
        if f in self._frames:
            return self._frames[f]
        picture, channel = M.piece(self.sprites, self.moulded.mould, f)
        out = M.paint(picture, channel, self.moulded.colours)
        if self.maps:
            baked = baked_of(picture, channel)
            if baked.any():
                px = picture[baked][:, :3].astype(float)
                labels = nearest(px, self.plan["centres"], self.plan["family"])
                if self.plan["skin_head"]:
                    from paperdoll_v4_retrieval_head import is_skin
                    labels[is_skin(self.sprites, px)] = -1
                new = px.copy()
                for label, (src, ramp) in self.maps.items():
                    sel = labels == label
                    if not sel.any():
                        continue
                    t = np.searchsorted(src, luma(px[sel]), side="right") / len(src)
                    x = np.clip(t * (len(ramp) - 1), 0, len(ramp) - 1)
                    i0 = np.floor(x).astype(int)
                    i1 = np.minimum(i0 + 1, len(ramp) - 1)
                    w = (x - i0)[:, None]
                    new[sel] = ramp[i0] * (1 - w) + ramp[i1] * w
                rgb = out[..., :3].astype(float)
                rgb[baked] = new
                out[..., :3] = np.clip(np.round(rgb), 0, 255).astype(np.uint8)
        self._frames[f] = out
        return out


def recoloured(sprites, entry):
    moulded = M.make_mould(sprites, entry)
    if moulded is None:
        return None, None
    layer = Recoloured(sprites, entry, moulded)
    report = [(m["do"], m["target"], round(float(m["share"]), 3), round(m["near"], 2), m["kind"],
               tuple(int(v) for v in m["pixels"].mean(0)))
              for m in layer.plan["materials"]]
    return layer, report


def make_x5(sprites, entry):
    if entry["slot"] not in ("head", "body", "legs", "feet"):
        return None
    layer, report = recoloured(sprites, entry)
    if layer is None or not layer.maps:
        return None
    return layer


def recolour_mould(sprites, entry, mould, colours=None):
    """any mould (look, addons, region) for any item, its mask in the item's colours and its clashing baked
    materials too: for tables that put a baked donor (the Golden outfit, the Dragon Slayer) on other items"""
    moulded = M.Moulded(sprites, tuple(mould), colours or M.icon_colours(sprites, entry["id"]))
    return Recoloured(sprites, entry, moulded)
