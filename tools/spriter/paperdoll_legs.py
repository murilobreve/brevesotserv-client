# Paper doll archetypes of the legs and feet slots (see paperdoll_kit.py):
#   legs: plate greaves (faulds over the hips, knee cops, a ridge down the
#         shins), chain legs (a dotted weave), scale legs, trousers (a waist
#         band, a seam, cuffs), breeches and shorts (to the knee), fur and
#         leaf shorts (a ragged texture), kilts and loincloths (pleats);
#   feet: metal boots (a cuff, a ridge, a dark sole), boots of leather or
#         cloth (a turned-down cuff, a sole), winged boots, shoes, sandals
#         (straps), slippers (thick and soft; bunny slippers get ears).
# choose() picks one by the item's name and its icon's colours.
import numpy as np

from body_puppet import FEET, LEGS, NEAR
from paperdoll import (DragonScaleMail, LeatherBoots, LeatherLegs, PlateLegs, SteelBoots, across, ball, joint,
                       lengthwise)
from paperdoll_kit import Generic, words

METAL_WORDS = ("gold", "brass", "bronze", "steel", "iron", "plate", "crown", "knight", "dwarven", "chain",
               "crystal", "guardian", "ocrea", "greave", "fauld", "zaoan", "alloy", "metal", "silver", "royal",
               "soulshank", "calcei", "spats", "treader", "falcon", "depth", "gnome", "ornate", "warrior",
               "draken", "magma", "yalahari", "soulstrider")
SHORT_WORDS = ("breeches", "shorts", "culottes", "lederhosen", "knee", "pantaloon")
RAGGED_WORDS = ("fur", "mammoth", "hide", "bast", "leaf", "straw", "grass", "wereboar", "tatty", "makeshift")


def has(name, *parts):
    """a part of a word too: "bunnyslippers" has "slipper\""""
    return any(part in name for part in parts)


def lifted(ramp, low=0.3):
    """the ramp's upper part spread over all its tones: a gold that is all gold, no brown"""
    ramp = np.asarray(ramp, float)
    n = len(ramp)
    positions = low * (n - 1) + (1 - low) * np.arange(n)
    return np.array([ramp[int(np.floor(p))] + (ramp[min(n - 1, int(np.floor(p)) + 1)] - ramp[int(np.floor(p))]) * (p - np.floor(p))
                     for p in positions])


def bright_ramp(sprites, item, pal):
    """for a gold or brass item: a ramp from the icon's bright, saturated yellows only (its largest group of
    colours is often the dark brown of the shading)"""
    from paperdoll_kit import hsv_of, icon, ramp_of
    from outfit_parts import luma
    picture = np.array(icon(sprites, item)).astype(np.float32)
    pixels = picture[picture[..., 3] > 0][:, :3]
    h, s, v = hsv_of(pixels)
    chosen = pixels[(h > 0.07) & (h < 0.18) & (s > 0.35) & (v > 0.45)]
    if len(chosen) < 10:
        return lifted(pal["main"], 0.25)
    return ramp_of(chosen)


def is_gold(pal):
    return 0.08 < pal["hue"] < 0.17 and pal["saturation"] > 0.45 and pal["value"] > 0.55


def metallic(name, pal):
    return pal["material"] == "metal" or is_gold(pal) or has(name, *METAL_WORDS)


def sole(px):
    """the underside of a foot: the pixels whose round surface faces down the screen"""
    return px["normal"][:, 1] > 0.55


def light_ramp():
    return np.array([[150, 150, 158], [178, 178, 186], [204, 204, 210], [224, 224, 230], [240, 240, 244], [252, 252, 255]], float)


def ragged(px, density=0.42):
    """a ragged texture: dark flecks on fur, straw, leaves, fixed to the shape so they move with it"""
    a = np.floor(px["t"] * px["length"] * 1.3)
    b = np.floor((px["s"] + 1) * px["radius"] * 1.3)
    noise = np.sin(a * 12.9898 + b * 78.233) * 43758.5453
    return (noise - np.floor(noise)) < density


# ------------------------------------------------------------------ legs

class PlateGreaves(Generic, PlateLegs):
    """plate legs: faulds across the hips, plates down the thighs, knee cops, a ridge down the shins"""
    archetype = "plate legs"

    def colours(self, sprites):
        gold = is_gold(self.pal) or has(self.name, "gold", "brass", "bronze", "crown")
        main = bright_ramp(sprites, self.item_id, self.pal) if gold else self.pal["main"]
        return {"main": main, "trim": self.accent("main", 1.1)}

    def paint(self, name, px):
        trim = self.pal["accent"] is not None
        if name.startswith("knee"):
            rim = px["edge"] > 0.72
            return np.where(rim & trim, "trim", "main"), 0.7 * (px["edge"] < 0.45) - np.where(rim & ~np.bool_(trim), 1.6, 0.0)
        shift = np.zeros_like(px["t"])
        names = np.full(px["t"].shape, "main", dtype=object)
        if name == "hips":
            band = np.abs(px["t"] - 0.5) < 0.12
            shift -= 1.2 * band
        if "thigh" in name:
            shift -= 1.8 * across(px, (px["length"] * 0.35, px["length"] * 0.68), bulge=0.5)
            if trim:
                names[across(px, (1.0,), bulge=0.5, width=0.7)] = "trim"
        if "shin" in name:
            shift += 0.9 * lengthwise(px, 0.0, 0.5)
            low = px["t"] > 0.86
            shift -= 1.0 * low
            if trim:
                names[low] = "trim"
        return names.astype(str), shift


class ChainLegs(PlateGreaves):
    archetype = "chain legs"

    def paint(self, name, px):
        names, shift = PlateGreaves.paint(self, name, px)
        if name.startswith("knee"):
            return names, shift
        a = np.floor(px["t"] * px["length"])
        b = np.floor((px["s"] + 1) * px["radius"])
        return names, shift - 1.1 * ((a + b) % 2 == 0)


class ScaleLegs(PlateGreaves):
    archetype = "scale legs"

    def paint(self, name, px):
        names, shift = PlateGreaves.paint(self, name, px)
        if name.startswith("knee") or name == "hips":
            return names, shift
        edge, top = DragonScaleMail.scales(px, 2.1, 2.4)
        return names, shift * 0.4 - 1.6 * edge + 0.6 * top


class Trousers(Generic, LeatherLegs):
    """trousers of cloth or leather: a waist band, a seam down the side, cuffs in the accent colour"""
    archetype = "trousers"
    short = False

    def __init__(self, sprites, entry, pal):
        if self.short:
            self.shells = {"hips": (0.55, 0, 1), "l_thigh": (0.5, 0, 1), "r_thigh": (0.5, 0, 1),
                           "l_shin": (0.45, 0, 0.42), "r_shin": (0.45, 0, 0.42)}
        Generic.__init__(self, sprites, entry, pal)

    def colours(self, sprites):
        return {"main": self.pal["main"], "trim": self.accent("main", 0.72)}

    def paint(self, name, px):
        t = px["t"]
        shift = np.zeros_like(t)
        names = np.full(t.shape, "main", dtype=object)
        if name == "hips":
            band = across(px, (0.6,), bulge=0.0, width=0.8) | (px["edge"] > 0.85) & (t < 0.5)
            names[band] = "trim"
        if "thigh" in name or "shin" in name:
            shift -= 1.3 * lengthwise(px, 0.55, 0.45)
        if "thigh" in name:
            shift -= 0.9 * across(px, (px["length"] * 0.92,), bulge=0.5, width=0.5)
        if "shin" in name:
            end = 0.42 if self.short else 0.95
            cuff = t > end - 0.14
            names[cuff] = "trim"
            shift += 0.3 * cuff
        return names.astype(str), shift


class Shorts(Trousers):
    archetype = "shorts"
    short = True


class FurShorts(Shorts):
    """fur, hide, straw or leaves: shorts with a ragged texture"""
    archetype = "fur shorts"

    def paint(self, name, px):
        names, shift = Trousers.paint(self, name, px)
        return names, shift - 1.4 * ragged(px)


class Kilt(Generic, LeatherLegs):
    """a kilt, a skirt, a loincloth: pleats from the hips to the knees, a hem in the accent colour"""
    archetype = "kilt"
    shells = {"hips": (0.6, 0, 1), "l_thigh": (0.45, 0, 0.5), "r_thigh": (0.45, 0, 0.5)}
    reach = 0.85

    def colours(self, sprites):
        return {"main": self.pal["main"], "trim": self.accent("main", 0.7)}

    def extras(self, joints, radii, way):
        pelvis = joint(joints, "pelvis")
        knees = (joint(joints, "l_knee") + joint(joints, "r_knee")) / 2
        apart = np.linalg.norm(joint(joints, "l_knee") - joint(joints, "r_knee"))
        end = pelvis + (knees - pelvis) * self.reach
        return [(NEAR[way] + "_foot", ("skirt", LEGS, "stroke",
                                       (pelvis, end, radii["hip"] * 1.2, radii["hip"] * 1.15 + apart * 0.25)))]

    def paint(self, name, px):
        if name == "skirt":
            hem = px["t"] * px["length"] > px["length"] - 1.2
            pleat = (np.floor((px["s"] + 1) * px["radius"] / 1.5) % 2 == 0)
            shift = np.where(hem, 0.0, -0.9 * pleat)
            if has(self.name, *RAGGED_WORDS):
                shift = shift - 1.2 * ragged(px)
            return np.where(hem, "trim", "main"), shift
        if name == "hips":
            band = px["t"] < 0.5
            return np.where(band & (px["edge"] > 0.8), "trim", "main"), np.zeros_like(px["t"])
        return "main", np.zeros_like(px["t"])

    def covers(self, name, t):
        if name in ("l_thigh", "r_thigh", "hips"):
            return np.ones_like(t, dtype=bool)
        return np.zeros_like(t, dtype=bool)


class Loincloth(Kilt):
    archetype = "loincloth"
    reach = 0.6


# ------------------------------------------------------------------ feet

class MetalBoots(Generic, SteelBoots):
    """boots of metal: the shin to the middle covered, a cuff at the top, a ridge in front, a dark sole"""
    archetype = "metal boots"
    shells = {"l_foot": (0.6, 0, 1), "r_foot": (0.6, 0, 1), "l_shin": (0.65, 0.4, 1), "r_shin": (0.65, 0.4, 1)}

    def colours(self, sprites):
        gold = is_gold(self.pal) or has(self.name, "gold", "brass", "bronze")
        main = bright_ramp(sprites, self.item_id, self.pal) if gold else self.pal["main"]
        return {"main": main, "trim": self.accent("main", 1.1)}

    def paint(self, name, px):
        t = px["t"]
        names = np.full(t.shape, "main", dtype=object)
        shift = np.zeros_like(t)
        if "shin" in name:
            cuff = t < 0.5
            shift += 0.8 * lengthwise(px, 0.0, 0.5) - 1.6 * (np.abs(t - 0.52) < 0.06)
            if self.pal["accent"] is not None:
                names[cuff] = "trim"
            else:
                shift += 0.5 * cuff
        if "foot" in name:
            shift -= 1.4 * sole(px)
        return names.astype(str), shift


class Boots(Generic, LeatherBoots):
    """boots of leather or cloth: a turned-down cuff, a sole"""
    archetype = "boots"
    shells = {"l_foot": (0.55, 0, 1), "r_foot": (0.55, 0, 1), "l_shin": (0.6, 0.48, 1), "r_shin": (0.6, 0.48, 1)}

    def colours(self, sprites):
        return {"main": self.pal["main"], "trim": self.accent("main", 1.15)}

    def paint(self, name, px):
        t = px["t"]
        names = np.full(t.shape, "main", dtype=object)
        shift = np.zeros_like(t)
        if "shin" in name:
            cuff = t < 0.6
            if self.pal["accent"] is not None:
                names[cuff] = "trim"
            else:
                shift += 1.0 * cuff
            shift -= 1.6 * (np.abs(t - 0.62) < 0.06)
        if "foot" in name:
            shift -= 1.4 * sole(px)
        return names.astype(str), shift


class WingedBoots(Boots):
    """boots with a small wing at each ankle (boots of haste, winged boots)"""
    archetype = "winged boots"

    def colours(self, sprites):
        out = Boots.colours(self, sprites)
        out["wing"] = light_ramp()
        return out

    def extras(self, joints, radii, way):
        out = []
        for side in "lr":
            ankle, knee, toe = joint(joints, side + "_ankle"), joint(joints, side + "_knee"), joint(joints, side + "_toe")
            up = (knee - ankle) / max(1e-6, np.linalg.norm(knee - ankle))
            back = (ankle - toe) / max(1e-6, np.linalg.norm(ankle - toe))
            root = ankle + up * 1.6
            tip = root + up * 2.0 + back * 2.6
            out.append((side + "_foot", ("wing_" + side, FEET, "stroke", (root, tip, 1.3, 0.5))))
        return out

    def paint(self, name, px):
        if name.startswith("wing"):
            return "wing", 0.8 - 1.6 * (px["edge"] > 0.75) - 0.8 * across(px, (1.2,), bulge=0.2, width=0.45)
        return Boots.paint(self, name, px)


class FlameBoots(Boots):
    """boots with flames licking up from the cuff (firewalker, magma)"""
    archetype = "flame boots"

    def colours(self, sprites):
        out = Boots.colours(self, sprites)
        out["flame"] = np.array([[150, 30, 0], [200, 60, 0], [235, 110, 10], [250, 160, 30], [255, 205, 70], [255, 240, 150]], float)
        return out

    def extras(self, joints, radii, way):
        out = []
        for side in "lr":
            ankle, knee = joint(joints, side + "_ankle"), joint(joints, side + "_knee")
            up = (knee - ankle) / max(1e-6, np.linalg.norm(knee - ankle))
            across_ = np.array([-up[1], up[0]])
            root = ankle + up * 2.2
            for k, lean in enumerate((-1.0, 1.0)):
                base = root + across_ * lean * 1.0
                out.append((side + "_foot", ("flame_%s%d" % (side, k), FEET, "stroke", (base, base + up * 2.4 + across_ * lean * 0.6, 0.9, 0.3))))
        return out

    def paint(self, name, px):
        if name.startswith("flame"):
            return "flame", 1.5 - 2.0 * px["t"]
        return Boots.paint(self, name, px)


class FishTail(Generic, SteelBoots):
    """a fish tail over both legs: scales from the knees down and a fin at the feet"""
    archetype = "fish tail"
    shells = {"l_foot": (0.7, 0, 1), "r_foot": (0.7, 0, 1), "l_shin": (0.75, 0, 1), "r_shin": (0.75, 0, 1)}

    def colours(self, sprites):
        return {"main": self.pal["main"]}

    def extras(self, joints, radii, way):
        toes = (joint(joints, "l_toe") + joint(joints, "r_toe")) / 2
        ankles = (joint(joints, "l_ankle") + joint(joints, "r_ankle")) / 2
        out = (toes - ankles) / max(1e-6, np.linalg.norm(toes - ankles))
        side = np.array([-out[1], out[0]])
        tip = toes + out * 1.5
        return [(NEAR[way] + "_foot", ("fin_a", FEET, "stroke", (tip, tip + side * 3.0 + out * 1.5, 1.4, 0.6))),
                (NEAR[way] + "_foot", ("fin_b", FEET, "stroke", (tip, tip - side * 3.0 + out * 1.5, 1.4, 0.6)))]

    def paint(self, name, px):
        if name.startswith("fin"):
            return "main", 0.6 - 1.4 * (px["edge"] > 0.75)
        edge, top = DragonScaleMail.scales(px, 2.0, 2.2)
        return "main", -1.4 * edge + 0.6 * top


class Shoes(Generic, LeatherBoots):
    """shoes and sandals: the feet only (sandals with straps)"""
    archetype = "shoes"
    shells = {"l_foot": (0.5, 0, 1), "r_foot": (0.5, 0, 1), "l_shin": (0.45, 0.86, 1), "r_shin": (0.45, 0.86, 1)}

    def colours(self, sprites):
        return {"main": self.pal["main"], "trim": self.accent("main", 1.1)}

    def paint(self, name, px):
        if has(self.name, "sandal"):
            strap = across(px, (px["length"] * 0.3, px["length"] * 0.72), bulge=0.3, width=0.55)
            return "main", np.where(strap, 0.6, -1.6)
        return "main", -1.3 * sole(px) if "foot" in name else np.zeros_like(px["t"])


class Slippers(Shoes):
    """soft slippers: thick round feet; bunny and yeti slippers get ears"""
    archetype = "slippers"
    shells = {"l_foot": (0.85, 0, 1), "r_foot": (0.85, 0, 1), "l_shin": (0.55, 0.85, 1), "r_shin": (0.55, 0.85, 1)}

    def colours(self, sprites):
        main = self.pal["main"]
        if has(self.name, "bunny", "yeti"):
            # the slipper is the icon's white or grey: the light group of its colours
            main = self.pal["all"] if self.pal["value"] < 0.5 else main
        return {"main": main, "ear": np.array([[150, 110, 120], [190, 140, 155], [222, 170, 185], [240, 196, 208], [250, 216, 226], [255, 232, 240]], float)}

    def extras(self, joints, radii, way):
        if not has(self.name, "bunny", "yeti", "rabbit"):
            return []
        out = []
        for side in "lr":
            ankle, knee, toe = joint(joints, side + "_ankle"), joint(joints, side + "_knee"), joint(joints, side + "_toe")
            up = (knee - ankle) / max(1e-6, np.linalg.norm(knee - ankle))
            root = toe + (ankle - toe) * 0.35
            out.append((side + "_foot", ("ear_" + side, FEET, "stroke", (root, root + up * 2.8, 0.9, 0.6))))
        return out

    def paint(self, name, px):
        if name.startswith("ear"):
            inner = np.abs(px["s"]) < 0.35
            return np.where(inner, "ear", "main"), np.where(inner, 0.0, 0.6)
        return "main", 0.3 - 1.0 * (px["edge"] > 0.85)


def choose(sprites, entry, pal):
    name = entry["name"]
    if entry["slot"] == "legs":
        if has(name, "loincloth", "sarong") or words(name, "fauld"):
            return Loincloth(sprites, entry, pal) if has(name, "loincloth") else Kilt(sprites, entry, pal)
        if has(name, "kilt", "skirt"):
            return Kilt(sprites, entry, pal)
        if has(name, "chain"):
            return ChainLegs(sprites, entry, pal)
        if has(name, "scale", "dragon"):
            return ScaleLegs(sprites, entry, pal)
        if has(name, *RAGGED_WORDS):
            return FurShorts(sprites, entry, pal)
        if has(name, *SHORT_WORDS):
            return Shorts(sprites, entry, pal)
        if has(name, "leather", "studded", "trousers", "pants", "cloth", "blue legs", "silk", "fabulous", "leg piece") \
                or not metallic(name, pal):
            return Trousers(sprites, entry, pal)
        return PlateGreaves(sprites, entry, pal)
    if has(name, "slipper"):
        return Slippers(sprites, entry, pal)
    if has(name, "sandal", "shoe", "clog", "moccasin"):
        return Shoes(sprites, entry, pal)
    if has(name, "haste", "wing", "falcon"):
        return WingedBoots(sprites, entry, pal)
    if has(name, "fish tail", "mermaid"):
        return FishTail(sprites, entry, pal)
    if has(name, "firewalker", "flame", "fire"):
        return FlameBoots(sprites, entry, pal)
    if metallic(name, pal) and not has(name, "leather", "fur", "soft", "patched", "pirate", "crocodile", "cobra",
                                       "coconut", "badger", "silk", "homecoming"):
        return MetalBoots(sprites, entry, pal)
    return Boots(sprites, entry, pal)
