# Paper doll archetypes of the body slot (see paperdoll_kit.py): plate, leather
# and fur, scale and chain armours, robes, coats, shirts, capes and cloaks,
# harnesses and bracers. choose() picks one by the item's name and its
# colours; the features (spiked or round pauldrons, an emblem or a glowing
# seam from the accent colour, fur collars, lapels and buttons, a cape on the
# back) come from the name and the icon too. Every shape hangs on the fitted
# joints, so it follows the 72 frames.
#
# The colours are read again here (body_palette): ramps taken at the
# brightness quantiles of the icon's own pixels, so that a golden or silver
# armour stays as bright as its sprite, and the accent is the most saturated
# other group of the icon (gold trims, gems, glowing seams).
import re

import numpy as np

from body_puppet import LEGS, NEAR, TORSO
from outfit_parts import luma
from paperdoll import (DragonScaleMail, LeatherArmor, PlateArmor, across, ball, joint, leather_ramp, lengthwise,
                       shifted, toward)
from paperdoll_kit import Generic, clusters, hsv_of, icon, ramp_of, words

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


# ------------------------------------------------------------------ armours

class Plate(BodyItem, PlateArmor):
    """a breastplate with pauldrons (spiked for dark ones, large and rimmed for royal ones), bands across the
    belly and a belt; an emblem, a collar and rims in the accent colour, a glowing seam down the chest when the
    icon glows"""
    archetype = "plate"

    def __init__(self, sprites, entry, pal):
        name = entry["name"]
        self.spiked = words(name, *DARK_NAMES)
        self.royal = words(name, *ROYAL_NAMES)
        BodyItem.__init__(self, sprites, entry, pal)

    def colours(self, sprites):
        accent = self.pal.get("accent")
        belt = accent if accent is not None and self.pal.get("accent_kind") != "glow" else leather_ramp(sprites, 3361, 0.75)
        return {"main": self.pal["main"], "belt": belt, "trim": self.trim_ramp(1.05),
                "spike": shifted(self.pal["main"], 0.6)}

    def extras(self, joints, radii, way):
        out = []
        radius = 3.3 if self.royal else 3.0
        for side in "lr":
            centre = toward(joint(joints, side + "_shoulder"), joint(joints, side + "_elbow"), 0.15)
            out.append((side + "_upper_arm", ball("pauldron_" + side, centre, radius)))
            if self.spiked:
                out += spikes(joints, side, centre)
        return out

    def paint(self, name, px):
        if name.startswith("spike"):
            return "spike", 1.6 - 1.6 * px["t"]
        names, shift = PlateArmor.paint(self, name, px)
        accent = self.has_accent()
        if name.startswith("pauldron"):
            rim = px["edge"] > (0.72 if self.royal else 0.8)
            ramp = "trim" if (accent or self.royal) else "main"
            return np.where(rim, ramp, "main"), np.where(rim, 0.1, 0.5 * (px["edge"] < 0.4))
        if name == "torso":
            names = np.broadcast_to(np.asarray(names), px["t"].shape).astype(object)
            shift = np.broadcast_to(np.asarray(shift, float), px["t"].shape).copy()
            if accent:
                collar = (px["t"] * px["length"] < 1.2) & px["front"]
                names = np.where(collar, "trim", names)
                shift = np.where(collar, 0.3, shift)
                if self.pal.get("accent_kind") == "glow":
                    seam = lengthwise(px, 0.0, 0.6) & (px["t"] > 0.12) & (px["t"] < 0.8) & px["front"]
                    names = np.where(seam, "trim", names)
                    shift = np.where(seam, 1.0, shift)
                else:
                    gem = emblem(px)
                    names = np.where(gem, "trim", names)
                    shift = np.where(gem, 0.9, shift)
            return names.astype(str), shift
        return names, shift


class Leather(BodyItem, LeatherArmor):
    """a jerkin of leather or hide: laced in front, a belt with a buckle"""
    archetype = "leather"

    def colours(self, sprites):
        main = self.pal["main"]
        return {"main": main, "dark": shifted(main, 0.55), "buckle": self.trim_ramp(1.2)}


class Fur(Leather):
    """leather or hide with a thick fur collar over the shoulders"""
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
        # a ragged edge: tufts
        tuft = (np.floor(px["t"] * px["size"][0] * 1.2) % 2 == 0)
        return (px["edge"] < 0.8) | tuft

    def paint(self, name, px):
        if name == "fur_collar":
            tuft = (np.floor(px["t"] * px["length"] * 1.2) + np.floor((px["s"] + 1) * 1.5)) % 2 == 0
            return "fur", 0.8 * tuft - 0.6 * (px["edge"] > 0.75)
        return Leather.paint(self, name, px)


class Scale(BodyItem, DragonScaleMail):
    """scales from the collar to the belt, an emblem on the chest"""
    archetype = "scale"

    def colours(self, sprites):
        return {"main": self.pal["main"], "gold": self.trim_ramp(1.15)}


class Chain(BodyItem, PlateArmor):
    """a mail of rings: rows of rings offset from each other, pauldrons, a belt"""
    archetype = "chain"

    def colours(self, sprites):
        accent = self.pal.get("accent")
        belt = accent if accent is not None else leather_ramp(sprites, 3361, 0.75)
        return {"main": self.pal["main"], "belt": belt}

    def paint(self, name, px):
        names, shift = PlateArmor.paint(self, name, px)
        if name.startswith("pauldron"):
            return names, shift
        row = np.floor(px["t"] * px["length"])
        col = np.floor((px["s"] + 1) * px["radius"] + 0.5 * (row % 2))
        ring = (col % 2 == 0)
        shift = np.where(np.asarray(names) == "belt", shift, -2.2 * ring + 0.8 * (~ring))
        return names, shift


# ------------------------------------------------------------------ clothes

class Robe(BodyItem, PlateArmor):
    """a robe, a dress, a mantle: the torso and the sleeves covered and a skirt down to the shins; a collar, a
    hem, cuffs and a sash in the accent colour (a coat: the skirt to the middle of the thighs)"""
    archetype = "robe"
    long = 0.82
    shells = {"torso": (0.6, 0, 1), "l_upper_arm": (0.55, 0, 1), "r_upper_arm": (0.55, 0, 1),
              "l_forearm": (0.6, 0, 1), "r_forearm": (0.6, 0, 1)}

    def colours(self, sprites):
        return {"main": self.pal["main"], "trim": self.trim_ramp(1.0)}

    def extras(self, joints, radii, way):
        pelvis = joint(joints, "pelvis")
        ankles = (joint(joints, "l_ankle") + joint(joints, "r_ankle")) / 2
        apart = np.linalg.norm(joint(joints, "l_ankle") - joint(joints, "r_ankle"))
        end = pelvis + (ankles - pelvis) * self.long
        start_r = radii["hip"] * 1.35
        end_r = start_r + 0.6 + apart * 0.42 * self.long
        return [(NEAR[way] + "_foot", ("skirt", LEGS, "stroke", (pelvis, end, start_r, end_r)))]

    def paint(self, name, px):
        t = px["t"]
        if name == "skirt":
            hem_ = hem(px)
            fold = lengthwise(px, 0.35, 0.45) | lengthwise(px, -0.35, 0.45)
            return np.where(hem_, "trim", "main"), np.where(hem_, 0.2, -0.9 * fold)
        if name == "torso":
            collar = (t * px["length"] < 1.1)
            sash = across(px, (px["length"] * 0.86,), width=0.7)
            middle = lengthwise(px, 0.0, 0.5) & px["front"] & (t > 0.1)
            trim = collar | sash | middle
            return np.where(trim, "trim", "main"), np.where(trim, 0.3, 0.0)
        if "forearm" in name:
            cuff = t > 0.75
            return np.where(cuff, "trim", "main"), np.where(cuff, 0.2, 0.0)
        return "main", np.zeros_like(t)

    def covers(self, name, t):
        # what the skirt hides of the legs: the thighs (to the middle for a coat); the shins show below it
        if name in ("l_thigh", "r_thigh"):
            return t < 0.85 if self.long > 0.6 else t < 0.4
        if name == "hips":
            return np.ones_like(t, dtype=bool)
        return PlateArmor.covers(self, name, t)


class Coat(Robe):
    """a coat or a tunic to the middle of the thighs: lapels down the front, buttons, a belt"""
    archetype = "coat"
    long = 0.42

    def paint(self, name, px):
        if name == "torso":
            t, s = px["t"], px["s"]
            down = t * px["length"]
            lapel = (np.abs(np.abs(s * px["radius"]) - (0.5 + 0.35 * down)) < 0.55) & (down < 3.5) & px["front"]
            middle = lengthwise(px, 0.0, 0.45) & px["front"] & (down >= 3.0)
            buttons = middle & (np.floor(down) % 2 == 0)
            belt = across(px, (px["length"] * 0.86,), width=0.6)
            names = np.where(lapel | buttons | belt, "trim", "main")
            shift = np.where(lapel, 0.2, np.where(buttons, 0.8, np.where(belt, -0.2, -1.0 * middle)))
            return names, shift
        return Robe.paint(self, name, px)


class Shirt(Robe):
    """a shirt, a vest: the torso and the upper arms, no skirt"""
    archetype = "shirt"
    shells = {"torso": (0.6, 0, 1), "l_upper_arm": (0.5, 0, 0.85), "r_upper_arm": (0.5, 0, 0.85)}

    def extras(self, joints, radii, way):
        return []

    def paint(self, name, px):
        if name == "torso":
            collar = px["t"] * px["length"] < 1.0
            hem = px["t"] * px["length"] > px["length"] - 1.0
            return "main", np.where(collar | hem, -0.8, 0.0)
        if "upper_arm" in name:
            return "main", np.where(px["t"] > 0.75, -0.7, 0.0)
        return "main", np.zeros_like(px["t"])

    def covers(self, name, t):
        return PlateArmor.covers(self, name, t)


class Cape(BodyItem, PlateArmor):
    """a cape or a cloak hanging from the shoulders down the back: over the body when its back is to the viewer
    (facing north or west), behind it otherwise, only its sides showing; a collar over the shoulders"""
    archetype = "cape"
    shells = {"torso": (0.55, 0, 0.3), "l_upper_arm": (0.6, 0, 0.5), "r_upper_arm": (0.6, 0, 0.5)}
    long = 0.7

    def __init__(self, sprites, entry, pal):
        self.fur = words(entry["name"], "fur", "mammoth", "bear", "swan", "feather")
        BodyItem.__init__(self, sprites, entry, pal)

    def colours(self, sprites):
        out = {"main": self.pal["main"], "trim": self.trim_ramp(0.95)}
        out["fur"] = np.clip(np.asarray(self.pal["main"]) * 1.25 + 10, 0, 255)
        return out

    def extras(self, joints, radii, way):
        neck = joint(joints, "neck")
        ankles = (joint(joints, "l_ankle") + joint(joints, "r_ankle")) / 2
        back = {2: np.array([-0.6, -0.6]), 1: np.array([-1.0, 0.0]), 0: np.array([0.5, 0.5]), 3: np.array([0.9, 0.0])}[way]
        top = neck + (ankles - neck) * 0.08 + back * 0.6
        bottom = neck + (ankles - neck) * self.long + back * 1.2
        # wider than the back, so that facing south or east its sides show beside the shoulders and the legs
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
        t = px["t"]
        if name == "cape":
            fold = lengthwise(px, 0.4, 0.45) | lengthwise(px, -0.15, 0.45) | lengthwise(px, -0.65, 0.4)
            return "main", np.where(hem(px, 1.2), -1.3, -1.0 * fold)
        if name == "fur_collar":
            tuft = (np.floor(t * px["length"] * 1.2) + np.floor((px["s"] + 1) * 1.5)) % 2 == 0
            return "fur", 0.8 * tuft - 0.6 * (px["edge"] > 0.75)
        if name == "torso":
            clasp = emblem(px, at=0.12, size=1.0)
            return np.where(clasp, "trim", "main"), np.where(clasp, 0.8, 0.2)
        if "upper_arm" in name:
            return "main", np.where(px["t"] > 0.4, -0.8, 0.2)
        return "main", np.zeros_like(t)

    def covers(self, name, t):
        return PlateArmor.covers(self, name, t)


class ArmouredCape(Plate):
    """a plate armour with a cape behind it (a paladin's armour): the plate in the dark of the icon, the cape in
    its colour"""
    archetype = "plate with a cape"

    def colours(self, sprites):
        out = Plate.colours(self, sprites)
        out["cape"] = self.pal["main"]
        dark = self.pal.get("plate")
        if dark is not None:
            out["main"] = dark
        return out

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
            fold = lengthwise(px, 0.4, 0.45) | lengthwise(px, -0.3, 0.45)
            return "cape", -1.0 * fold
        return Plate.paint(self, name, px)


class Harness(BodyItem, LeatherArmor):
    """straps of leather crossing the chest and a belt, the body seen between them"""
    archetype = "harness"
    shells = {"torso": (0.5, 0, 1)}

    def colours(self, sprites):
        main = self.pal["main"]
        return {"main": main, "dark": shifted(main, 0.6), "buckle": self.trim_ramp(1.2)}

    def keep(self, name, px):
        if name != "torso":
            return None
        down = px["t"] * px["size"][0]
        across_ = px["s"] * px["size"][1]
        strap = (np.abs(across_ - (down - px["size"][0] * 0.4) * 0.9) < 0.9) | (np.abs(across_ + (down - px["size"][0] * 0.4) * 0.9) < 0.9)
        belt = np.abs(px["t"] - 0.86) * px["size"][0] < 0.9
        collar = down < 1.0
        return strap | belt | collar

    def paint(self, name, px):
        return "main", -0.6 * (px["edge"] > 0.8)

    def covers(self, name, t):
        return np.zeros_like(t, dtype=bool)


class Bracers(BodyItem, PlateArmor):
    """bracers: the forearms only"""
    archetype = "bracers"
    shells = {"l_forearm": (0.6, 0.1, 1), "r_forearm": (0.6, 0.1, 1)}

    def colours(self, sprites):
        return {"main": self.pal["main"], "belt": self.pal["main"]}

    def extras(self, joints, radii, way):
        return []

    def paint(self, name, px):
        return "main", -1.4 * across(px, (px["length"] * 0.5,), bulge=0.3)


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
        both = plate_and_cape(sprites, entry, pal)
        item = ArmouredCape(sprites, entry, pal)
        if both is not None:
            item.pal["plate"], item.pal["main"] = both
            item.ramps = item.colours(sprites)
        return item
    if words(name, "shirt", "t-shirt", "vest", "blouse"):
        return Shirt(sprites, entry, pal)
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
