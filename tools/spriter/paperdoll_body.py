# Paper doll archetypes of the body slot (see paperdoll_kit.py): plate, scale,
# chain, leather and fur armours, robes, dresses, coats, shirts, capes and
# cloaks, harnesses and bracers, drawn with the item's OWN pixels (Skinned):
# its icon, brought to the body's size (body_scale) and posterized into its own
# colour groups, is laid over the shapes where that part of the item is drawn
# (the chest the core of the icon, the pauldrons its top corners, the arms its
# sides, a skirt its lower half, a cape all of it; from behind, the chest's
# flanks without the emblem), row by row along the item's outline in the icon
# (Outline: a hanger or a hook above it is left out). Each pixel takes its
# group's ramp at the tone the body's light gives it, moved by how light it is
# in the icon: the item's pattern (a skull, souls, scales, trims, flowers) in
# clean ramps of a few tones, lit as the body is. choose() picks the silhouette
# by the item's name; spikes on dark pauldrons and fur collars stay shapes of
# their own. Every shape hangs on the fitted joints, so it follows the 72 frames.
#
# body_palette still reads the icon's main and accent ramps (for the spikes and
# the fur).
import re

import numpy as np

from body_puppet import LEGS, NEAR, TORSO
from outfit_parts import luma
from paperdoll import (DragonScaleMail, LeatherArmor, PlateArmor, across, ball, joint, leather_ramp, lengthwise,
                       shifted, toward)
from paperdoll_kit import Generic, IconTexture, clusters, hsv_of, icon, ramp_of, shade_like, words

DARK_NAMES = ("dark", "demon", "devil", "skull", "bone", "death", "soul", "norcferatu", "ghazbaran", "dread",
              "underworld", "nightmare", "doom", "hell", "tusk", "lord", "infernal", "vampire", "zaoan")
ROYAL_NAMES = ("royal", "crown", "golden", "gold", "noble", "paladin", "knight", "dwarven", "gnome", "gnomish",
               "divine", "master", "falcon", "lion", "ornate", "albino", "prismatic", "magic", "brass")
ARMOUR_WORDS = ("armor", "armour", "plate", "cuirass", "chestplate", "hauberk", "platemail", "lorica", "oyoroi",
                "tanko", "nanbando", "shell", "breastplate", "carapace", "mail")


# ------------------------------------------------------------------ colours

def quantile_ramp(pixels, tones=6, spread=0.9):
    """a ramp darkest first, its tones at the brightness quantiles of the pixels (the icon's light stays its
    light), stretched a little where the icon is flat"""
    pixels = np.asarray(pixels, float)
    if len(pixels) < 6:
        return ramp_of(pixels if len(pixels) else np.array([[128, 128, 128]]), tones)
    order = np.argsort(luma(pixels))
    pixels = pixels[order]
    n = len(pixels)
    out = []
    for i in range(tones):
        q = (1 - spread) / 2 + spread * i / (tones - 1)
        lo, hi = int(max(0, (q - 0.09) * n)), int(min(n, (q + 0.09) * n + 1))
        out.append(pixels[lo:max(hi, lo + 1)].mean(axis=0))
    out = np.array(out)
    values = luma(out)
    if values[-1] - values[0] < 100:  # flat: spread the tones around their middle (Tibia's are far apart)
        middle = float(np.clip(values.mean(), 60, 195))
        wanted = middle + (np.arange(tones) - (tones - 1) / 2) * (100 / (tones - 1))
        out = np.clip(out * (wanted / np.maximum(values, 1))[:, None], 0, 255)
    return out


def body_palette(sprites, entry, pal):
    """the palette of paperdoll_kit with the main and accent ramps read again: main from its brightness
    quantiles, accent the most saturated other group (and what kind it is: gold, glow, colour)"""
    picture = np.array(icon(sprites, entry["id"])).astype(np.float32)
    pixels = picture[picture[..., 3] > 0][:, :3]
    pixels = pixels[luma(pixels) > 38]
    if len(pixels) < 12:
        return pal
    labels, centres = clusters(pixels, 4)
    sizes = np.bincount(labels, minlength=len(centres))
    order = list(np.argsort(-sizes))
    main = pixels[labels == order[0]]
    h, s, v = hsv_of(main)
    main_chroma = np.array([np.cos(2 * np.pi * np.median(h)), np.sin(2 * np.pi * np.median(h))]) * np.median(s)
    best, best_score = None, 0.0
    for j in order[1:]:
        group = pixels[labels == j]
        if len(group) < max(5, 0.05 * len(pixels)):
            continue
        gh, gs, gv = hsv_of(group)
        if np.median(gs) < 0.28 and np.median(gv) < 0.85:
            continue  # a dull group (a shade, a lining) is no accent
        chroma = np.array([np.cos(2 * np.pi * np.median(gh)), np.sin(2 * np.pi * np.median(gh))]) * np.median(gs)
        distance = np.linalg.norm(chroma - main_chroma)
        if distance < 0.1 and abs(float(np.median(gs)) - float(np.median(s))) < 0.15:
            # the same colour, lighter or darker: part of the main ramp
            main = np.concatenate([main, group])
            continue
        score = float(np.median(gs)) * np.sqrt(len(group)) * (0.5 + distance)
        if score > best_score:
            best, best_score = group, score
    out = dict(pal)
    out["main"] = quantile_ramp(main)
    out["dark"] = np.clip(out["main"] * 0.55, 0, 255)
    out["accent"] = None
    out["accent_kind"] = None
    if best is not None:
        out["accent"] = quantile_ramp(best)
        bh, bs, bv = hsv_of(best)
        hue, sat, val = float(np.median(bh)), float(np.median(bs)), float(np.median(bv))
        if 0.07 < hue < 0.18 and sat > 0.35:
            out["accent_kind"] = "gold"
        elif sat > 0.45 and val > 0.75:
            out["accent_kind"] = "glow"
        else:
            out["accent_kind"] = "colour"
    h, s, v = hsv_of(main)
    out["saturation"], out["hue"], out["value"] = float(np.median(s)), float(np.median(h)), float(np.median(v))
    gold_main = 0.07 < out["hue"] < 0.18 and out["saturation"] > 0.35 and out["value"] > 0.55
    if out["saturation"] < 0.2 or gold_main:
        out["material"] = "metal"
    return out


class BodyItem(Generic):
    """the archetypes of this module: Generic with the palette read again (body_palette)"""

    def __init__(self, sprites, entry, pal):
        Generic.__init__(self, sprites, entry, body_palette(sprites, entry, pal))

    def has_accent(self):
        return self.pal.get("accent") is not None

    def trim_ramp(self, factor=1.0):
        if self.has_accent():
            return np.clip(np.asarray(self.pal["accent"]) * factor, 0, 255)
        return np.clip(np.asarray(self.pal["main"]) * (0.7 if self.pal["material"] != "metal" else 1.15), 0, 255)


def hem(px, width=1.3):
    """the last `width` pixels of a stroke: along its end, and in the round cap past its end (where t is 1) the
    rim of the cap only"""
    t = px["t"]
    cap = t >= 0.999
    return np.where(cap, px["edge"] > 1 - width / max(1.0, px["radius"]), t * px["length"] > px["length"] - width)


def emblem(px, at=0.36, size=1.4):
    """a small diamond on the chest, facing the viewer"""
    u = px["t"] * px["length"] - at * px["length"]
    v = px["s"] * px["radius"]
    return (np.abs(u) + np.abs(v) < size) & px["front"]


def spikes(joints, side, centre, count=2, length=3.0):
    neck = joint(joints, "neck")
    up = np.array([-0.7071, -0.7071])
    shoulder = joint(joints, side + "_shoulder")
    outward = (shoulder - neck) / max(1e-6, np.linalg.norm(shoulder - neck))
    out = []
    for k, lean in enumerate((0.2, 0.75)[:count]):
        root = centre + outward * 1.3 + up * (0.4 + k * 1.3)
        tip = root + (outward * lean + up * (1 - lean)) * length
        out.append((side + "_upper_arm", ("spike_%s%d" % (side, k), TORSO, "stroke", (root, tip, 0.95, 0.35))))
    return out


# ------------------------------------------------------------------ the icon's own pixels

def encode(rgb):
    rgb = np.clip(np.round(np.asarray(rgb, float)), 0, 255).astype(np.int64)
    return (rgb[..., 0] << 16) | (rgb[..., 1] << 8) | rgb[..., 2]


def group_ramp(pixels, tones=6, least=70.0):
    """a ramp, darkest first, of one colour group of the icon: its tones at the brightness quantiles of its
    pixels; a group flatter than `least` is spread around its middle by mixing toward white and black (which
    keeps its hue: multiplying a near black that is barely green made it a bright green)"""
    pixels = np.asarray(pixels, float)
    order = np.argsort(luma(pixels))
    pixels = pixels[order]
    n = len(pixels)
    out = []
    for i in range(tones):
        q = 0.04 + 0.92 * i / (tones - 1)
        lo, hi = int(max(0, (q - 0.1) * n)), int(min(n, (q + 0.1) * n + 1))
        out.append(pixels[lo:max(hi, lo + 1)].mean(axis=0))
    out = np.array(out)
    values = luma(out)
    if values[-1] - values[0] < least:
        middle = out[tones // 2]
        m = max(1.0, float(luma(middle[None])[0]))
        steps = (np.arange(tones) - (tones - 1) / 2) * (least / (tones - 1))
        wanted = np.clip(m + steps, 8, 250)
        factor = np.where(wanted >= m, 1 + (wanted - m) / max(1.0, 255 - m), wanted / m)
        out = shade_like(np.repeat(middle[None], tones, 0), factor)
    return out


class Skinned:
    """a mixin: the item's layer drawn after its own sprite (paperdoll_kit.IconTexture). Every shape of the layer
    reads the icon where that part of the item is drawn (chest_uv, arm_uv... give u, v for a shape).

    The icon is posterized into its own colour groups (its metal, its trim, its gems, a skull's bone): each group
    a ramp of TONES colours taken at the brightness quantiles of its pixels, each pixel of the icon its group and
    how much lighter or darker than its group's middle it is. On the body a pixel takes its group's ramp at the
    tone the body's light gives it (the rank of the light, as every layer), moved by that offset (DETAIL): the
    pattern of the icon in clean ramps of a few tones, lit as the body is.

    The engine paints from ramps: one ramp, "skin", holds every group's tones, each twice (darkened, as drawn):
    index 2 (g TONES + tone) + 1, the one before it darker, which is the tone the engine falls on at the shape's
    rim (its 0.6 step down)."""
    TONES = 6
    RIM = 0.7
    DETAIL = 1.1
    GROUPS = 5
    shine = 0.0

    def skin_ramp(self, sprites):
        self.tex = body_scale(IconTexture.of(sprites, self.item_id))
        self.shape = Outline(self.tex)
        colours = self.tex.filled.reshape(-1, 3)
        inside = self.tex.alpha.reshape(-1)
        pixels = colours[inside] if inside.sum() >= 8 else colours
        labels, centres = clusters(pixels, self.GROUPS)
        # every colour of the texture (inside or not) to its nearest group
        h, sat, v = hsv_of(colours)
        weight = np.clip(sat * 1.6, 0, 1)
        points = np.stack([np.cos(2 * np.pi * h) * weight, np.sin(2 * np.pi * h) * weight, v * 0.7], 1)
        group = np.argmin(((points[:, None, :] - centres[None]) ** 2).sum(-1), 1)
        ramps, offsets = [], np.zeros(len(colours))
        values = luma(colours)
        for g in range(len(centres)):
            members = pixels[labels == g]
            if len(members) < 2:
                members = colours[group == g] if (group == g).sum() >= 2 else pixels
            ramps.append(group_ramp(members, self.TONES))
            lv = luma(members)
            mid, spread = np.median(lv), max(12.0, np.std(lv))
            sel = group == g
            offsets[sel] = np.clip((values[sel] - mid) / spread, -1.6, 1.6)
        self.skin_group = group.reshape(self.tex.filled.shape[:2])
        self.skin_offset = offsets.reshape(self.tex.filled.shape[:2])
        ramps = np.array(ramps)  # (groups, tones, 3)
        pairs = np.stack([ramps * self.RIM, ramps], 2)  # (groups, tones, 2, 3)
        self.skin_groups = len(ramps)
        return pairs.reshape(-1, 3)

    def skin(self, px, u, v, light=0):
        """the "skin" ramp and the shift that makes the engine take, for each pixel, the tone of the icon's group at
        (u, v) that the body's light and the icon's own offset give"""
        x = np.clip((np.asarray(u, float) * self.tex.w).astype(int), 0, self.tex.w - 1)
        y = np.clip((np.asarray(v, float) * self.tex.h).astype(int), 0, self.tex.h - 1)
        g = self.skin_group[y, x]
        T = self.TONES
        lit = px["shade"] * (T - 1) - 0.5 * bool(px["far"]) + light * 0.8
        tone = np.clip(np.round(lit + self.skin_offset[y, x] * self.DETAIL), 0, T - 1).astype(int)
        target = 2 * (g * T + tone) + 1
        top = self.skin_groups * T * 2 - 1
        base = top / 2 + (px["shade"] * (top + 1) - 0.5 - top / 2) * self.contrast
        return "skin", target - base


def body_scale(tex, chest_px=10.0, chest_share=0.56):
    """the icon brought to the body's size before it is laid on it (an armour's chest, half of its icon's width,
    is some 10 pixels wide on the body): each new pixel is the colour of the old ones under it nearest to their
    mean, so the icon's own colours are kept and a skull or an emblem stays a shape instead of scattered dots"""
    from PIL import Image
    f = float(np.clip(chest_px / max(1.0, chest_share * tex.w), 0.35, 1.0))
    if f > 0.95:
        return tex
    w, h = max(2, int(round(tex.w * f))), max(2, int(round(tex.h * f)))
    out = np.zeros((h, w, 4), np.uint8)
    for y in range(h):
        y0, y1 = int(y / f), max(int(y / f) + 1, int(np.ceil((y + 1) / f)))
        for x in range(w):
            x0, x1 = int(x / f), max(int(x / f) + 1, int(np.ceil((x + 1) / f)))
            block = tex.rgb[y0:y1, x0:x1].reshape(-1, 3)
            inside = tex.alpha[y0:y1, x0:x1].reshape(-1)
            if inside.mean() < 0.5:
                continue
            pixels = block[inside]
            mean = pixels.mean(0)
            out[y, x, :3] = pixels[np.argmin(((pixels - mean) ** 2).sum(1))]
            out[y, x, 3] = 255
    if (out[..., 3] > 0).sum() < 4:
        return tex
    return IconTexture(Image.fromarray(out), peel=False)


class Outline:
    """where the item is in its (scaled) icon, row by row: its middle and half width at each row, the first row
    wide enough to be the item and not a hanger or a hook above it, its last row"""

    def __init__(self, tex):
        alpha = tex.alpha
        h, w = alpha.shape
        rows = np.arange(h)
        left = np.where(alpha.any(1), alpha.argmax(1), 0).astype(float)
        right = np.where(alpha.any(1), w - 1 - alpha[:, ::-1].argmax(1), 0).astype(float)
        width = np.where(alpha.any(1), right - left + 1, 0)
        wide = width >= 0.4 * width.max()
        self.top = int(rows[wide].min()) if wide.any() else 0
        self.bottom = int(rows[alpha.any(1)].max()) if alpha.any() else h - 1
        self.centre = (left + right + 1) / 2 / w
        self.half = width / 2 / w
        self.h, self.w = h, w

    def v(self, f):
        """f from 0 (the item's first row) to 1 (its last) as v of the icon"""
        return (self.top + np.clip(f, 0, 1) * (self.bottom - self.top) + 0.5) / self.h

    def row(self, v):
        return np.clip((np.asarray(v) * self.h).astype(int), 0, self.h - 1)

    def across(self, v, s, cap=0.3):
        """u at v for s from -1 to 1 across the item's core (its middle, at most `cap` of the icon each side)"""
        r = self.row(v)
        return self.centre[r] + s * np.minimum(self.half[r], cap)

    def side(self, v, left, inset=0.06):
        """u of the item's left or right edge at v, a little inside"""
        r = self.row(v)
        return np.where(left, self.centre[r] - self.half[r] + inset, self.centre[r] + self.half[r] - inset)


def mirror(px, way):
    """across a shape from the viewer's left to right: s, turned so that the icon is not seen mirrored"""
    return px["s"] if way in (1, 2) else -px["s"]


class SkinnedArmour(Skinned, BodyItem, PlateArmor):
    """an armour: the chest is the middle of its icon (the emblem, the skull, the scales), the pauldrons its top
    corners, the arms its sides; from behind, the chest's flanks (the same material, no emblem). Dark and demonic
    names get spikes on the pauldrons, royal ones larger pauldrons; leather and robes none"""
    archetype = "plate"
    pauldrons = True
    chest = (None, 0.24, 0.15, 0.95)  # the icon on the chest: -, its core's half width, from and to of its height

    def __init__(self, sprites, entry, pal):
        name = entry["name"]
        self.spiked = self.pauldrons and words(name, *DARK_NAMES)
        self.royal = words(name, *ROYAL_NAMES)
        BodyItem.__init__(self, sprites, entry, pal)
        self.shine = 0.0

    def colours(self, sprites):
        return {"skin": self.skin_ramp(sprites), "main": self.pal["main"], "spike": shifted(self.pal["main"], 0.6)}

    def extras(self, joints, radii, way):
        out = []
        if not self.pauldrons:
            return out
        radius = 3.3 if self.royal else 3.0
        for side in "lr":
            centre = toward(joint(joints, side + "_shoulder"), joint(joints, side + "_elbow"), 0.15)
            out.append((side + "_upper_arm", ball("pauldron_" + side, centre, radius)))
            if self.spiked:
                out += spikes(joints, side, centre)
        return out

    def chest_uv(self, px):
        """the chest: the item's core from its top row (chest[2]) to chest[3] of its height; from behind, the
        core's flanks, mirrored about the spine (the same material, no emblem)"""
        _, cap, f0, f1 = self.chest
        v = self.shape.v(f0 + px["t"] * (f1 - f0))
        s = mirror(px, px["way"])
        if not px["front"]:
            s = np.sign(s + 1e-6) * (0.55 + 0.45 * np.abs(s))
        return self.shape.across(v, s, cap), v

    def arm_uv(self, name, px):
        left = name.startswith("l")
        f = (0.45 + px["t"] * 0.4) if "forearm" in name else (0.12 + px["t"] * 0.35)
        v = self.shape.v(f)
        return self.shape.side(v, left, 0.05 + 0.04 * (px["s"] + 1)), v

    def paint(self, name, px):
        if name.startswith("spike"):
            return "spike", 1.6 - 1.6 * px["t"]
        if name.startswith("pauldron"):
            left = name.endswith("l")
            n = px["normal"]
            v = self.shape.v(0.12 + n[:, 1] * 0.1)
            u = self.shape.side(v, left, 0.12) + n[:, 0] * 0.1
            return self.skin(px, u, v, light=1 if self.royal else 0)
        if name == "torso":
            return self.skin(px, *self.chest_uv(px))
        if "arm" in name:
            return self.skin(px, *self.arm_uv(name, px))
        return self.skin(px, 0.5 + px["s"] * 0.2, 0.5 + px["t"] * 0.2)


class Plate(SkinnedArmour):
    archetype = "plate"


class Scale(SkinnedArmour):
    archetype = "scale"


class Chain(SkinnedArmour):
    archetype = "chain"


class Leather(SkinnedArmour):
    """a jerkin: no pauldrons, the sleeves to the elbows"""
    archetype = "leather"
    pauldrons = False
    shells = {"torso": (0.6, 0, 1), "l_upper_arm": (0.55, 0, 0.7), "r_upper_arm": (0.55, 0, 0.7)}
    chest = (None, 0.3, 0.05, 0.95)


class Fur(Leather):
    """leather or hide with a thick fur collar over the shoulders (its colour the icon's lightest)"""
    archetype = "fur"

    def colours(self, sprites):
        out = Leather.colours(self, sprites)
        out["fur"] = np.clip(np.asarray(self.pal["main"]) * 1.25 + 10, 0, 255)
        return out

    def extras(self, joints, radii, way):
        l, r = joint(joints, "l_shoulder"), joint(joints, "r_shoulder")
        neck = joint(joints, "neck")
        a, b = toward(neck, l, 1.05), toward(neck, r, 1.05)
        return [("torso", ("fur_collar", TORSO, "stroke", (a, b, 2.1, 2.1)))]

    def keep(self, name, px):
        if name != "fur_collar":
            return None
        tuft = (np.floor(px["t"] * px["size"][0] * 1.2) % 2 == 0)
        return (px["edge"] < 0.8) | tuft

    def paint(self, name, px):
        if name == "fur_collar":
            return self.skin(px, 0.5 + px["s"] * 0.4, 0.04 + px["edge"] * 0.1, light=1)
        return Leather.paint(self, name, px)


# ------------------------------------------------------------------ clothes

class Robe(SkinnedArmour):
    """a robe, a dress, a mantle: the torso, long sleeves and a skirt to the shins, all of the icon (the upper half
    on the chest, the lower half on the skirt, its sides on the sleeves)"""
    archetype = "robe"
    pauldrons = False
    long = 0.82
    shells = {"torso": (0.6, 0, 1), "l_upper_arm": (0.55, 0, 1), "r_upper_arm": (0.55, 0, 1),
              "l_forearm": (0.6, 0, 1), "r_forearm": (0.6, 0, 1)}
    chest = (None, 0.3, 0.0, 0.48)
    skirt = (None, 0.42, 0.48, 1.0)

    def extras(self, joints, radii, way):
        pelvis = joint(joints, "pelvis")
        ankles = (joint(joints, "l_ankle") + joint(joints, "r_ankle")) / 2
        apart = np.linalg.norm(joint(joints, "l_ankle") - joint(joints, "r_ankle"))
        end = pelvis + (ankles - pelvis) * self.long
        start_r = radii["hip"] * 1.35
        end_r = start_r + 0.6 + apart * 0.42 * self.long
        return [(NEAR[way] + "_foot", ("skirt", LEGS, "stroke", (pelvis, end, start_r, end_r)))]

    def arm_uv(self, name, px):
        left = name.startswith("l")
        f = (0.3 + px["t"] * 0.3) if "forearm" in name else (0.05 + px["t"] * 0.25)
        v = self.shape.v(f)
        return self.shape.side(v, left, 0.04 + 0.03 * (px["s"] + 1)), v

    def paint(self, name, px):
        if name == "skirt":
            _, cap, f0, f1 = self.skirt
            v = self.shape.v(f0 + np.clip(px["t"], 0, 1) * (f1 - f0))
            return self.skin(px, self.shape.across(v, mirror(px, px["way"]), cap), v)
        return SkinnedArmour.paint(self, name, px)

    def covers(self, name, t):
        # what the skirt hides of the legs: the thighs (to the middle for a coat); the shins show below it
        if name in ("l_thigh", "r_thigh"):
            return t < 0.85 if self.long > 0.6 else t < 0.4
        if name == "hips":
            return np.ones_like(t, dtype=bool)
        return PlateArmor.covers(self, name, t)


class Dress(Robe):
    """a dress, a gown: a robe with short puffed sleeves, the arms bare below them"""
    archetype = "dress"
    shells = {"torso": (0.6, 0, 1), "l_upper_arm": (0.6, 0, 0.5), "r_upper_arm": (0.6, 0, 0.5)}

    def covers(self, name, t):
        if "forearm" in name:
            return np.zeros_like(t, dtype=bool)
        if "upper_arm" in name:
            return t < 0.45
        return Robe.covers(self, name, t)


class Coat(Robe):
    """a coat or a tunic to the middle of the thighs"""
    archetype = "coat"
    long = 0.42
    chest = (None, 0.3, 0.0, 0.6)
    skirt = (None, 0.42, 0.6, 1.0)


class Shirt(Robe):
    """a shirt, a vest: the torso and the upper arms, no skirt"""
    archetype = "shirt"
    shells = {"torso": (0.6, 0, 1), "l_upper_arm": (0.5, 0, 0.85), "r_upper_arm": (0.5, 0, 0.85)}
    chest = (None, 0.3, 0.05, 0.95)

    def extras(self, joints, radii, way):
        return []

    def covers(self, name, t):
        return PlateArmor.covers(self, name, t)


class Cape(SkinnedArmour):
    """a cape or a cloak hanging from the shoulders down the back: the whole icon on it, over the body when its back
    is to the viewer (facing north or west), behind it otherwise, only its sides showing; a collar over the
    shoulders"""
    archetype = "cape"
    pauldrons = False
    shells = {"torso": (0.55, 0, 0.3), "l_upper_arm": (0.6, 0, 0.5), "r_upper_arm": (0.6, 0, 0.5)}
    long = 0.7

    def __init__(self, sprites, entry, pal):
        self.fur = words(entry["name"], "fur", "mammoth", "bear", "swan", "feather")
        SkinnedArmour.__init__(self, sprites, entry, pal)

    def extras(self, joints, radii, way):
        neck = joint(joints, "neck")
        ankles = (joint(joints, "l_ankle") + joint(joints, "r_ankle")) / 2
        back = {2: np.array([-0.6, -0.6]), 1: np.array([-1.0, 0.0]), 0: np.array([0.5, 0.5]), 3: np.array([0.9, 0.0])}[way]
        top = neck + (ankles - neck) * 0.08 + back * 0.6
        bottom = neck + (ankles - neck) * self.long + back * 1.2
        cape = ("cape", TORSO, "stroke", (top, bottom, radii["chest"] * 1.2, radii["chest"] * 1.45))
        far = "l" if NEAR[way] == "r" else "r"
        out = [((far + "_hand") if way in (1, 2) else "torso", cape)]
        if self.fur:
            l, r = joint(joints, "l_shoulder"), joint(joints, "r_shoulder")
            out.append(("torso", ("fur_collar", TORSO, "stroke", (toward(neck, l, 0.95), toward(neck, r, 0.95), 1.9, 1.9))))
        return out

    def keep(self, name, px):
        if name != "fur_collar":
            return None
        tuft = (np.floor(px["t"] * px["size"][0] * 1.2) % 2 == 0)
        return (px["edge"] < 0.8) | tuft

    def paint(self, name, px):
        if name == "cape":
            s = mirror(px, px["way"])
            behind = 0 if px["way"] in (0, 3) else -1
            v = self.shape.v(0.04 + np.clip(px["t"], 0, 1) * 0.94)
            return self.skin(px, self.shape.across(v, s, 0.5), v, light=behind)
        if name == "fur_collar":
            return self.skin(px, 0.5 + px["s"] * 0.4, 0.05 + px["edge"] * 0.08, light=1)
        if name == "torso":  # the cape's top over the shoulders
            return self.skin(px, 0.5 + mirror(px, px["way"]) * 0.4, 0.04 + px["t"] * 0.2)
        if "upper_arm" in name:
            return self.skin(px, (0.06 if name.startswith("l") else 0.94) + px["s"] * 0.05, 0.1 + px["t"] * 0.3)
        return self.skin(px, 0.5 + px["s"] * 0.3, 0.3 + px["t"] * 0.3)

    def covers(self, name, t):
        return PlateArmor.covers(self, name, t)


class ArmouredCape(Plate):
    """a plate armour with a cape behind it (a paladin's armour): both of the icon, the cape from its sides"""
    archetype = "plate with a cape"

    def extras(self, joints, radii, way):
        out = Plate.extras(self, joints, radii, way)
        neck = joint(joints, "neck")
        ankles = (joint(joints, "l_ankle") + joint(joints, "r_ankle")) / 2
        back = {2: np.array([-0.6, -0.6]), 1: np.array([-1.0, 0.0]), 0: np.array([0.5, 0.5]), 3: np.array([0.9, 0.0])}[way]
        cape = ("cape", TORSO, "stroke", (neck + back * 0.6, neck + (ankles - neck) * 0.68 + back * 1.2,
                                          radii["chest"] * 0.95, radii["chest"] * 1.2))
        far = "l" if NEAR[way] == "r" else "r"
        out.append(((far + "_hand") if way in (1, 2) else "torso", cape))
        return out

    def paint(self, name, px):
        if name == "cape":
            s = mirror(px, px["way"])
            u = np.where(s < 0, 0.04 + (s + 1) * 0.08, 0.96 - (1 - s) * 0.08)
            return self.skin(px, u, 0.3 + np.clip(px["t"], 0, 1) * 0.65)
        return Plate.paint(self, name, px)


class Harness(SkinnedArmour):
    """straps of leather crossing the chest and a belt, the body seen between them"""
    archetype = "harness"
    pauldrons = False
    shells = {"torso": (0.5, 0, 1)}

    def keep(self, name, px):
        if name != "torso":
            return None
        down = px["t"] * px["size"][0]
        across_ = px["s"] * px["size"][1]
        strap = (np.abs(across_ - (down - px["size"][0] * 0.4) * 0.9) < 0.9) | (np.abs(across_ + (down - px["size"][0] * 0.4) * 0.9) < 0.9)
        belt = np.abs(px["t"] - 0.86) * px["size"][0] < 0.9
        collar = down < 1.0
        return strap | belt | collar

    def covers(self, name, t):
        return np.zeros_like(t, dtype=bool)


class Bracers(SkinnedArmour):
    """bracers: the forearms only, each half of the icon on one"""
    archetype = "bracers"
    pauldrons = False
    shells = {"l_forearm": (0.6, 0.1, 1), "r_forearm": (0.6, 0.1, 1)}

    def arm_uv(self, name, px):
        left = name.startswith("l")
        return (0.25 if left else 0.75) + px["s"] * 0.2, 0.1 + px["t"] * 0.8


# ------------------------------------------------------------------ choosing

def plate_and_cape(sprites, entry, pal):
    """for an armour whose icon is a dark plate in front of a large coloured cape (a paladin's): the cape's
    colour and the plate's dark ramp, or None"""
    picture = np.array(icon(sprites, entry["id"])).astype(np.float32)
    pixels = picture[picture[..., 3] > 0][:, :3]
    pixels = pixels[luma(pixels) > 20]
    if len(pixels) < 30:
        return None
    h, s, v = hsv_of(pixels)
    dark = pixels[(v < 0.35) & (s < 0.45)]
    vivid = pixels[(s > 0.55) & (v > 0.35)]
    if len(dark) > 0.25 * len(pixels) and len(vivid) > 0.25 * len(pixels):
        return quantile_ramp(dark * 1.6), quantile_ramp(vivid)
    return None


def choose(sprites, entry, pal):
    name = entry["name"]
    if words(name, "bracer", "bracers", "gauntlet", "vambrace"):
        return Bracers(sprites, entry, pal)
    if words(name, "harness", "buckle", "strap", "bandolier"):
        return Harness(sprites, entry, pal)
    if words(name, "cape", "cloak") and not words(name, "robe"):
        return Cape(sprites, entry, pal)
    if words(name, "paladin"):
        return ArmouredCape(sprites, entry, pal)
    if words(name, "shirt", "t-shirt", "vest", "blouse"):
        return Shirt(sprites, entry, pal)
    if words(name, "dress", "gown") and not words(name, "robe"):
        return Dress(sprites, entry, pal)
    if words(name, "robe", "dress", "gown", "mantle", "toga", "kimono", "habit", "vestment", "raiment", "shroud",
             "sherwani", "frock", "garb", "bloodhide"):
        return Robe(sprites, entry, pal)
    if words(name, "coat", "jacket", "tunic", "doublet", "jerkin", "apron", "tabard", "suit"):
        return Coat(sprites, entry, pal)
    if words(name, "scale", "lizard", "draken", "snake"):
        return Scale(sprites, entry, pal)
    if words(name, "chain", "hauberk", "ring mail", "battle mail", "elven mail"):
        return Chain(sprites, entry, pal)
    if words(name, "fur", "pelt", "bear", "mammoth", "skin"):
        return Fur(sprites, entry, pal)
    if words(name, "leather", "studded", "hide", "hunter", "ranger", "harness", "native", "leopard"):
        return Leather(sprites, entry, pal)
    if words(name, *ARMOUR_WORDS):
        return Plate(sprites, entry, pal)
    if pal["material"] == "cloth" and pal["saturation"] > 0.45:
        return Robe(sprites, entry, pal)
    if pal["material"] == "leather":
        return Leather(sprites, entry, pal)
    return Plate(sprites, entry, pal)
