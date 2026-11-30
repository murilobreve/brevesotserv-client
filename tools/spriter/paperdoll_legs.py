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
from outfit_parts import luma
from paperdoll_kit import Generic, IconTexture, clusters, ramp_of, shade_like, words

METAL_WORDS = ("gold", "brass", "bronze", "steel", "iron", "plate", "crown", "knight", "dwarven", "chain",
               "crystal", "guardian", "ocrea", "greave", "fauld", "zaoan", "alloy", "metal", "silver", "royal",
               "soulshank", "calcei", "spats", "treader", "falcon", "depth", "gnome", "ornate", "warrior",
               "draken", "magma", "yalahari", "soulstrider", "demon", "hellforged", "ferumbras")
# the items paperdoll.py draws by hand that this module draws itself, in their own sprite's pixels (one style for
# the slot): leather legs, leather boots, steel boots. The plate legs and the demon legs keep their drawing (brighter,
# with their knee spikes), raised to the waist as every other legs item is (RAISED)
RAISED = {3557, 3389}
TAKES_HAND_MADE = {3559, 3552, 3554} | RAISED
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

# trousers, greaves and skirts begin at the waist, where a belt sits: WAIST pixels above the pelvis joint, along the
# torso (where the official bare-chested outfits, the Monk 1824, 143 and 152, have their belt and trousers begin).
# The puppet's torso is drawn over the hips, so the legs' own shells start some 3 pixels lower, at the crotch: a band
# over the bottom of the torso (drawn after it) takes them up to the waist
WAIST = 1.5
BELT = 2.0  # pixels: the icon's waistband (the rows above its legs) is this tall on the body


def torso_axis(joints):
    """the pelvis joint, the unit vector down the torso and the torso's length"""
    neck, pelvis = joint(joints, "neck"), joint(joints, "pelvis")
    length = max(1e-6, float(np.linalg.norm(pelvis - neck)))
    return pelvis, (pelvis - neck) / length, length


class Waisted:
    """legs that begin at the waist: a band ("waist") over the bottom of the torso, from WAIST pixels above the pelvis
    to the hips, and the torso's skin below that line covered"""
    waist_band = True  # a kilt has its skirt there instead
    waist_thickness = 0.45

    def extras(self, joints, radii, way):
        out = list(super().extras(joints, radii, way))
        pelvis, down, length = torso_axis(joints)
        self._torso_length = length
        if self.waist_band:
            t = 1 - WAIST / length
            top_r = radii["chest"] + (radii["waist"] - radii["chest"]) * t
            out.append(("torso", ("waist", LEGS, "stroke", (pelvis - down * WAIST, pelvis, top_r + self.waist_thickness,
                                                            radii["waist"] + self.waist_thickness))))
        return out

    def keep(self, name, px):
        if name == "waist":
            return np.asarray(px["t"]) > 0.0  # a straight top: the round cap above the waist line goes
        return super().keep(name, px)

    def covers(self, name, t):
        out = super().covers(name, t)
        if name == "torso":
            out = out | (t >= 1 - WAIST / getattr(self, "_torso_length", 10.0))
        return out

    def waist_paint(self, px, trim=True, trim_name="trim"):
        """the waist band: a darker line at its top (the belt's edge), the trim colour if the item has one"""
        top = px["t"] * px["length"] < 0.9
        names = np.where(top & trim & (trim_name in self.ramps), trim_name, "main")
        return names, np.where(top, -0.6, 0.2)


def raised_hand_made(sprites, entry):
    """an item drawn by hand in paperdoll.py (the plate legs, the demon legs) as it is, with the waist band"""
    import paperdoll
    hand = paperdoll.HAND_MADE[entry["id"]]

    class Raised(Waisted, hand):
        archetype = "hand made, to the waist"

        def paint(self, name, px):
            if name == "waist":
                return self.waist_paint(px, trim_name="gold")
            return hand.paint(self, name, px)

    return Raised(sprites)


class PlateGreaves(Waisted, Generic, PlateLegs):
    """plate legs: faulds across the hips, plates down the thighs, knee cops, a ridge down the shins"""
    archetype = "plate legs"

    def colours(self, sprites):
        gold = is_gold(self.pal) or has(self.name, "gold", "brass", "bronze", "crown")
        main = bright_ramp(sprites, self.item_id, self.pal) if gold else self.pal["main"]
        return {"main": main, "trim": self.accent("main", 1.1)}

    def paint(self, name, px):
        trim = self.pal["accent"] is not None
        if name == "waist":
            return self.waist_paint(px, trim)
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
        if name.startswith("knee") or name == "waist":
            return names, shift
        a = np.floor(px["t"] * px["length"])
        b = np.floor((px["s"] + 1) * px["radius"])
        return names, shift - 1.1 * ((a + b) % 2 == 0)


class ScaleLegs(PlateGreaves):
    archetype = "scale legs"

    def paint(self, name, px):
        names, shift = PlateGreaves.paint(self, name, px)
        if name.startswith("knee") or name in ("hips", "waist"):
            return names, shift
        edge, top = DragonScaleMail.scales(px, 2.1, 2.4)
        return names, shift * 0.4 - 1.6 * edge + 0.6 * top


class Trousers(Waisted, Generic, LeatherLegs):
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
        if name == "waist":
            return self.waist_paint(px)
        t = px["t"]
        shift = np.zeros_like(t)
        names = np.full(t.shape, "main", dtype=object)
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
        if name == "waist":
            return names, shift
        return names, shift - 1.4 * ragged(px)


class Kilt(Waisted, Generic, LeatherLegs):
    """a kilt, a skirt, a loincloth: hangs from the waist to the knees (reach: how far toward them). Its outline is
    a skirt's, not a box's: close at the waist, out over the hips, then flaring a little to the hem (flare: pixels
    each side past the knees), as the official skirts are (the Shaman 154, the Norseman 251). Pleats run down it
    (a dark crease and a lit fold, the light from the upper left), fanning out toward the hem, and the hem is uneven
    (every other pleat a pixel longer; ragged for straw, bast, fur) and darker, in the accent colour. It follows
    the knees, so it swings as they do when walking"""
    archetype = "kilt"
    shells = {"hips": (0.6, 0, 1)}
    waist_band = False
    reach = 1.0
    flare = 1.5
    top_out = 0.3  # pixels past the waist at the top
    hips_out = 0.9  # how much of the flare is already there at the hips: a bell, not a cone
    pleats = True
    period = 3  # diagonal rows of pixels from one pleat to the next (2 would be a checkerboard)
    crease = 1.2  # how much darker a pleat's crease is (tones)

    def colours(self, sprites):
        return {"main": self.pal["main"], "trim": self.accent("main", 0.7)}

    def skirt(self, joints, radii):
        pelvis, down, length = torso_axis(joints)
        knees = (joint(joints, "l_knee") + joint(joints, "r_knee")) / 2
        apart = np.linalg.norm(joint(joints, "l_knee") - joint(joints, "r_knee"))
        top = pelvis - down * WAIST
        hem = pelvis + (knees - pelvis) * self.reach
        t = 1 - WAIST / length
        top_r = radii["chest"] + (radii["waist"] - radii["chest"]) * t + self.top_out
        hem_r = max(top_r + 0.9, apart / 2 + radii["thigh"] + self.flare)
        return top, hem, top_r, hem_r

    def profile(self, t):
        """the skirt's half width (pixels) at t (0 waist, 1 hem): out fast over the hips, then slowly to the hem"""
        top_r, hem_r = self._skirt_r
        t = np.clip(np.asarray(t, float), 0, 1)
        return top_r + (hem_r - top_r) * (self.hips_out * np.sqrt(t) + (1 - self.hips_out) * t)

    def extras(self, joints, radii, way):
        out = Waisted.extras(self, joints, radii, way)
        top, hem, top_r, hem_r = self.skirt(joints, radii)
        self._skirt_r = (top_r, hem_r)
        # a cylinder as wide as the hem: profile() cuts the skirt's outline out of it, its round normals shade it
        out.append(("torso", ("skirt", LEGS, "stroke", (top, hem, hem_r, hem_r))))
        return out

    def across(self, px):
        """-1 to 1 across the skirt's own width at each pixel's height, and which pleat each pixel is on: the pleats
        run along the figure, one every `period` diagonal rows of pixels (Tibia's figures lie along the diagonal,
        so a pleat is a clean diagonal line, as on the Shaman's skirt)"""
        top_r, hem_r = self._skirt_r
        t = np.asarray(px["t"], float)
        d = np.asarray(px["s"], float) * hem_r
        rel = d / np.maximum(self.profile(t), 0.5)
        rows = d * np.sqrt(2.0)  # pixel centres a diagonal apart are 1 apart here
        if rows.size:
            angle = 2 * np.pi * (rows % 1.0)
            offset = (np.arctan2(np.sin(angle).mean(), np.cos(angle).mean()) / (2 * np.pi)) % 1.0
        else:
            offset = 0.0
        return np.clip(rel, -1, 1), np.floor(rows - offset + 0.5).astype(int)

    def hem_jag(self, px):
        """pixels the hem is shorter at each pixel: every other pleat, or ragged"""
        _, row = self.across(px)
        pleat = np.floor_divide(row, self.period)
        if has(self.name, *RAGGED_WORDS) or self.archetype == "loincloth":
            noise = np.sin(pleat * 12.9898 + 4.1) * 43758.5453
            return 1.8 * (noise - np.floor(noise))
        return (pleat % 2) * 1.0

    def keep(self, name, px):
        if name == "skirt":
            t = np.asarray(px["t"], float)
            length, _ = px["size"]
            top_r, hem_r = self._skirt_r
            inside = np.abs(np.asarray(px["s"], float)) * hem_r <= self.profile(t) + 0.15
            return inside & (t > 0.0) & (t * length < length - self.hem_jag(px))
        return Waisted.keep(self, name, px)

    def folds(self, px):
        """the shift of the pleats and the hem: a dark crease, a lit fold beside it, the hem a tone darker"""
        t = np.asarray(px["t"], float)
        rel, row = self.across(px)
        along = t * px["length"]
        hem = along > px["length"] - 1.3 - self.hem_jag(px)
        shift = -0.7 * hem
        if self.pleats:
            phase = row % self.period
            fade = np.clip((along - 1.5) / 1.5, 0, 1)  # the pleats start below the waist
            shift = shift + fade * (np.where(phase == 0, -self.crease, 0.0) + np.where(phase == 1, 0.6, 0.0))
        # the side away from the light (lower left of the figure) a little darker
        return shift - 0.35 * (rel > 0.6), hem

    def paint(self, name, px):
        if name == "skirt":
            shift, hem = self.folds(px)
            if has(self.name, *RAGGED_WORDS):
                shift = shift - 1.0 * ragged(px)
            return np.where(hem, "trim", "main"), shift
        return "main", np.zeros_like(px["t"])

    def covers(self, name, t):
        # the base's short pants (the hips, the top of the thighs) are under the skirt; the legs below show
        if name == "hips":
            return np.ones_like(t, dtype=bool)
        if name in ("l_thigh", "r_thigh"):
            return t <= 0.42
        return Waisted.covers(self, name, t)


class Loincloth(Kilt):
    """a loincloth: a short flap, to the middle of the thighs"""
    archetype = "loincloth"
    reach = 0.75
    flare = 0.6


class Tabard(Kilt):
    """a long cloth that hangs in front and behind from the waist to below the knees (the yalahari leg piece): as
    wide as the hips, no flare"""
    archetype = "tabard"
    reach = 1.4
    top_out = 0.2
    hips_out = 0.5
    pleats = False

    def hem_jag(self, px):
        return np.zeros_like(np.asarray(px["t"], float))

    def skirt(self, joints, radii):
        top, hem, top_r, hem_r = Kilt.skirt(self, joints, radii)
        return top, hem, top_r, top_r + 0.7


# ------------------------------------------------------------------ feet

class MetalBoots(Generic, SteelBoots):
    """boots of metal: the shin to the middle covered, a cuff at the top, a ridge in front, a dark sole"""
    archetype = "metal boots"
    shells = {"l_foot": (0.75, 0, 1), "r_foot": (0.75, 0, 1), "l_shin": (0.78, 0.4, 1), "r_shin": (0.78, 0.4, 1)}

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
    shells = {"l_foot": (0.7, 0, 1), "r_foot": (0.7, 0, 1), "l_shin": (0.72, 0.48, 1), "r_shin": (0.72, 0.48, 1)}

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
    """boots with a wing at each ankle (boots of haste, winged boots): two white feathers swept back"""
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
            root = ankle + up * 1.8
            out.append((side + "_foot", ("wing_%s0" % side, FEET, "stroke", (root, root + up * 2.6 + back * 3.6, 1.7, 0.6))))
            out.append((side + "_foot", ("wing_%s1" % side, FEET, "stroke", (root - up * 0.8, root + up * 0.8 + back * 3.4, 1.2, 0.5))))
        return out

    def paint(self, name, px):
        if name.startswith("wing"):
            vane = across(px, (1.6, 3.0), bulge=0.2, width=0.45)
            return "wing", 0.9 - 1.8 * (px["edge"] > 0.8) - 1.0 * vane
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
    """a fish tail: one tail of scales over both legs from the knees down, a forked fin at the feet"""
    archetype = "fish tail"
    shells = {"l_foot": (0.7, 0, 1), "r_foot": (0.7, 0, 1), "l_shin": (0.75, 0, 1), "r_shin": (0.75, 0, 1)}

    def colours(self, sprites):
        return {"main": self.pal["main"], "fin": np.clip(np.asarray(self.pal["main"]) * 1.12, 0, 255)}

    def extras(self, joints, radii, way):
        knees = (joint(joints, "l_knee") + joint(joints, "r_knee")) / 2
        ankles = (joint(joints, "l_ankle") + joint(joints, "r_ankle")) / 2
        toes = (joint(joints, "l_toe") + joint(joints, "r_toe")) / 2
        apart = np.linalg.norm(joint(joints, "l_ankle") - joint(joints, "r_ankle"))
        down = (ankles - knees) / max(1e-6, np.linalg.norm(ankles - knees))
        side = np.array([-down[1], down[0]])
        tail = ("tail", LEGS, "stroke", (knees - down * 1.0, ankles + down * 0.6, radii["shin"] * 1.6 + apart * 0.35,
                                         radii["shin"] * 1.0 + apart * 0.25))
        tip = ankles + down * 1.6 + (toes - ankles) * 0.3
        return [(NEAR[way] + "_foot", tail),
                (NEAR[way] + "_foot", ("fin_a", FEET, "stroke", (tip, tip + side * 3.4 + down * 2.0, 1.5, 0.6))),
                (NEAR[way] + "_foot", ("fin_b", FEET, "stroke", (tip, tip - side * 3.4 + down * 2.0, 1.5, 0.6)))]

    def paint(self, name, px):
        if name.startswith("fin"):
            ribs = lengthwise(px, 0.0, 0.4)
            return "fin", 0.6 - 1.6 * (px["edge"] > 0.78) - 0.9 * ribs
        edge, top = DragonScaleMail.scales(px, 2.0, 2.2)
        return "main", -1.4 * edge + 0.6 * top

    def covers(self, name, t):
        if name in ("l_shin", "r_shin", "l_foot", "r_foot"):
            return np.ones_like(t, dtype=bool)
        return np.zeros_like(t, dtype=bool)


class Shoes(Generic, LeatherBoots):
    """shoes and sandals: the feet only (sandals with straps)"""
    archetype = "shoes"
    shells = {"l_foot": (0.62, 0, 1), "r_foot": (0.62, 0, 1), "l_shin": (0.55, 0.84, 1), "r_shin": (0.55, 0.84, 1)}

    def colours(self, sprites):
        return {"main": self.pal["main"], "trim": self.accent("main", 1.1)}

    def paint(self, name, px):
        if has(self.name, "sandal"):
            strap = across(px, (px["length"] * 0.3, px["length"] * 0.72), bulge=0.3, width=0.55)
            return "main", np.where(strap, 0.6, -1.6)
        return "main", -1.3 * sole(px) if "foot" in name else np.zeros_like(px["t"])


def hue_ramp(sprites, item, select, fallback, share=0.2):
    """a ramp from the icon's pixels that select(h, s, v) keeps, when they are at least `share` of the icon"""
    from paperdoll_kit import hsv_of, icon
    picture = np.array(icon(sprites, item)).astype(np.float32)
    pixels = picture[picture[..., 3] > 0][:, :3]
    pixels = pixels[luma(pixels) > 40]
    h, s_, v = hsv_of(pixels)
    chosen = pixels[select(h, s_, v)]
    return ramp_of(chosen) if len(chosen) >= max(8, share * len(pixels)) else fallback


class Slippers(Shoes):
    """soft slippers: thick round feet; bunny slippers pink with long ears, yeti slippers white and furry"""
    archetype = "slippers"
    shells = {"l_foot": (1.0, 0, 1), "r_foot": (1.0, 0, 1), "l_shin": (0.7, 0.82, 1), "r_shin": (0.7, 0.82, 1)}
    EAR = np.array([[150, 70, 100], [196, 104, 140], [228, 140, 172], [244, 170, 198], [252, 196, 216], [255, 222, 234]], float)

    def colours(self, sprites):
        main = self.pal["main"]
        if has(self.name, "bunny", "rabbit"):
            main = hue_ramp(sprites, self.item_id, lambda h, s, v: (s > 0.12) & ((h > 0.8) | (h < 0.03)) & (v > 0.55), main)
        elif has(self.name, "yeti"):
            main = hue_ramp(sprites, self.item_id, lambda h, s, v: (s < 0.2) & (v > 0.7), light_ramp())
        elif has(self.name, "demon"):
            main = hue_ramp(sprites, self.item_id, lambda h, s, v: (s > 0.35) & (h > 0.2) & (h < 0.45), main)
        return {"main": main, "ear": self.EAR, "dark": np.clip(np.asarray(main) * 0.5, 0, 255)}

    def extras(self, joints, radii, way):
        bunny = has(self.name, "bunny", "rabbit")
        if not (bunny or has(self.name, "yeti", "demon")):
            return []
        out = []
        for side in "lr":
            ankle, knee, toe = joint(joints, side + "_ankle"), joint(joints, side + "_knee"), joint(joints, side + "_toe")
            up = (knee - ankle) / max(1e-6, np.linalg.norm(knee - ankle))
            fwd = (toe - ankle) / max(1e-6, np.linalg.norm(toe - ankle))
            root = toe + (ankle - toe) * 0.3
            if bunny:
                out.append((side + "_foot", ("ear_%s0" % side, FEET, "stroke", (root, root + up * 3.8 - fwd * 0.8, 1.1, 0.7))))
            else:  # horns or tufts: short
                out.append((side + "_foot", ("ear_%s0" % side, FEET, "stroke", (root, root + up * 2.0 + fwd * 0.6, 0.9, 0.4))))
        return out

    def paint(self, name, px):
        if name.startswith("ear"):
            if has(self.name, "bunny", "rabbit"):
                inner = np.abs(px["s"]) < 0.4
                return np.where(inner, "ear", "main"), np.where(inner, 0.2, 0.6)
            return "main", 0.6 - 1.0 * px["t"]
        names = np.full(px["t"].shape, "main", dtype=object)
        shift = 0.3 - 1.0 * (px["edge"] > 0.85)
        if "foot" in name and px["front"]:
            # a face on the toe: two dark eyes
            eyes = (np.abs(px["t"] - 0.72) < 0.1) & (np.abs(np.abs(px["s"]) - 0.4) < 0.18)
            names[eyes] = "dark"
            shift = np.where(eyes, 0.0, shift)
        if has(self.name, "yeti"):
            shift = shift - 0.9 * ragged(px, 0.3)
        return names.astype(str), shift


# ------------------------------------------------------------------ the item's own pixels

# every colour of the icon becomes a ramp of its own: the light of the body picks how light or dark a pixel is,
# the icon picks its colour, so the layer shows the item's own details (its plates, studs, gems, stitches)
FACTORS = np.array([0.66, 0.8, 0.92, 1.04, 1.14, 1.26])
SKIN_CONTRAST = 0.55


def _code(rgb):
    rgb = np.clip(np.round(np.asarray(rgb, float)), 0, 255).astype(np.int64)
    return rgb[..., 0] * 65536 + rgb[..., 1] * 256 + rgb[..., 2]


def reduced(tex, fx, fy, palette):
    """the texture at the size it is drawn on the body: each pixel the average of the icon's pixels it stands
    for, put back to the nearest colour of the icon (a thin dark line of the icon does not darken the whole
    layer, and no colour the icon does not have comes in)"""
    from PIL import Image
    w, h = max(2, int(round(tex.w * fx))), max(2, int(round(tex.h * fy)))
    rgba = np.zeros((tex.h, tex.w, 4), np.uint8)
    rgba[..., :3] = np.clip(tex.filled, 0, 255)
    rgba[..., 3] = 255
    small = np.array(Image.fromarray(rgba).resize((w, h), Image.BOX)).astype(np.float32)[..., :3]
    mask = np.array(Image.fromarray((tex.alpha * 255).astype(np.uint8)).resize((w, h), Image.BOX)) > 100
    flat = small.reshape(-1, 3)
    d = ((flat[:, None, :] - palette[None, :, :]) ** 2).sum(-1)
    snapped = palette[np.argmin(d, 1)].reshape(h, w, 3)
    snapped = despeckled(snapped)
    out = np.zeros((h, w, 4), np.uint8)
    out[..., :3] = np.clip(snapped, 0, 255)
    out[..., 3] = np.where(mask | ~mask.any(), 255, 0)
    return IconTexture(Image.fromarray(out), peel=False)


def despeckled(rgb, rounds=2):
    """a colour that stands alone (none of its four neighbours has it, three of them share another) takes its
    neighbours' colour: the icon's single-pixel glints and specks are noise at this size"""
    rgb = np.asarray(rgb, float).copy()
    h, w = rgb.shape[:2]
    if h < 3 or w < 3:
        return rgb
    for _ in range(rounds):
        code = _code(rgb)
        pad = np.pad(code, 1, mode="edge")
        padc = np.pad(rgb, ((1, 1), (1, 1), (0, 0)), mode="edge")
        nb = [pad[:-2, 1:-1], pad[2:, 1:-1], pad[1:-1, :-2], pad[1:-1, 2:]]
        nbc = [padc[:-2, 1:-1], padc[2:, 1:-1], padc[1:-1, :-2], padc[1:-1, 2:]]
        alone = np.ones((h, w), bool)
        for n in nb:
            alone &= n != code
        changed = False
        for k in range(4):
            same = sum((nb[j] == nb[k]).astype(int) for j in range(4))
            pick = alone & (same >= 3)
            if pick.any():
                rgb[pick] = nbc[k][pick]
                alone &= ~pick
                changed = True
        if not changed:
            break
    return rgb


class Skin:
    """the item's icon laid on its layer's shapes. mappers: {shape name: f(px) -> (texture, u, v)}"""
    SCALE = (0.42, 0.5)  # the icon's size on the body: a leg of trousers is some 5 pixels wide and 14 long

    def __init__(self, sprites, item):
        full = IconTexture.of(sprites, item.item_id)
        palette = np.unique(np.round(full.rgb[full.alpha]).reshape(-1, 3), axis=0).astype(np.float32)
        self.raw = full
        fx, fy = self.SCALE
        self.tex = reduced(full, fx, fy, palette)
        if full.w >= 6:
            # the icon shows the pair (two legs, two boots) as worn by a figure facing the viewer: its left half is
            # the wearer's right
            self.side = {"r": reduced(full.half("left"), fx * 1.6, fy, palette),
                         "l": reduced(full.half("right"), fx * 1.6, fy, palette)}
        else:
            self.side = {"r": self.tex, "l": self.tex}
        # the icon's colours in families (its metal, its leather, its gems...): a family is a ramp, the body's
        # light picks the tone in it, and each pixel of the icon keeps how much lighter or darker it is than its
        # family's middle (a stud, a seam, a plate's edge stay where the icon has them)
        pixels = full.rgb[full.alpha]
        k = 4 if len(pixels) > 120 else 3
        labels, _ = clusters(pixels, k)
        sizes = np.bincount(labels, minlength=k)
        codes = _code(pixels)
        self.codes, first = np.unique(codes, return_index=True)
        family = labels[first]
        # tiny families join the nearest big one by brightness
        big = [j for j in range(k) if sizes[j] >= max(6, 0.06 * len(pixels))] or [int(np.argmax(sizes))]
        middle = {j: float(np.median(luma(pixels[labels == j]))) for j in range(k) if sizes[j]}
        for j in range(k):
            if j not in big and sizes[j]:
                family[family == j] = min(big, key=lambda b: abs(middle[b] - middle[j]))
        self.family = family
        self.ramps, self.rel = {}, np.zeros(len(self.codes))
        lum = luma(np.stack([self.codes // 65536, (self.codes // 256) % 256, self.codes % 256], 1).astype(float))
        pixel_family = family[np.searchsorted(self.codes, codes)]
        for j in big:
            group = pixels[pixel_family == j]
            if len(group) == 0:
                continue
            ramp = ramp_of(group)
            if is_bright_family(group):
                ramp = lifted(ramp, 0.25)
            elif skin_like(group):
                ramp = np.clip(ramp * 0.78, 0, 255)  # straw, bast, pale hide: kept off the colour of the skin
            elif metal_family(group):
                ramp = lifted(ramp, 0.3)  # steel shows its light: the icon's darks are its shading
            self.ramps["fam%d" % j] = ramp
            values = luma(group)
            lo, mid, hi = np.percentile(values, 15), np.median(values), np.percentile(values, 85)
            sel = family == j
            self.rel[sel] = (lum[sel] - mid) / max(12.0, hi - lo)
            if is_bright_family(group):
                self.rel[sel] += 0.25  # gold shows its light: the icon's browns are its shadows

    def names(self, tex, u, v):
        rgb, _ = tex.sample(np.clip(u, 0, 0.999), np.clip(v, 0, 0.999))
        idx = np.clip(np.searchsorted(self.codes, _code(rgb)), 0, len(self.codes) - 1)
        rel = np.clip(self.rel[idx] * 1.7, -1.5, 1.2)
        return np.array(["fam%d" % j for j in self.family[idx]]), np.round(rel * 2) / 2

    def crotch(self, default=0.14):
        """where the legs begin, from the icon's top (0 to 1): below its waistband (the top rows whose colour is
        not the legs' own: a belt, a sash), or where its two legs part; above it the waist goes on the hips"""
        a = self.raw.alpha
        h, w = a.shape
        idx = np.clip(np.searchsorted(self.codes, _code(self.raw.filled)), 0, len(self.codes) - 1)
        fam = self.family[idx]
        rows = []
        for y in range(h):
            values = fam[y][a[y]]
            rows.append(np.bincount(values).argmax() if len(values) else -1)
        legs = np.array([r for r in rows[int(h * 0.35):int(h * 0.9)] if r >= 0])
        if len(legs):
            main = np.bincount(legs).argmax()
            for y in range(0, int(h * 0.45)):
                if rows[y] == main:
                    if y / h > 0.06:
                        return max(default, y / h)
                    break
        middle = a[:, max(0, int(w * 0.46)):max(1, int(np.ceil(w * 0.54)))]
        for y in range(1, h):
            if not middle[y].any():
                top = y / h
                return top if 0.08 < top < 0.5 else default
        return default

    def aspect(self):
        """height over width of one boot (or leg) of the icon"""
        t = self.raw.half("left") if self.raw.w >= 6 else self.raw
        return t.h / max(1.0, t.w)


def metal_family(group):
    """grey steel or silver: little colour, a wide range of light"""
    from paperdoll_kit import hsv_of
    h, sat, v = hsv_of(group)
    return np.median(sat) < 0.22 and np.median(v) > 0.35


def skin_like(group):
    """a pale warm family (straw, bast, light hide) that would vanish on the bare skin"""
    from paperdoll_kit import hsv_of
    h, sat, v = hsv_of(group)
    return 0.03 < np.median(h) < 0.15 and 0.12 < np.median(sat) < 0.6 and np.median(v) > 0.55


def is_bright_family(group):
    """gold, brass, a light metal: the family's light end is what the icon shows most"""
    from paperdoll_kit import hsv_of
    h, sat, v = hsv_of(group)
    return (np.median(v) > 0.6 and 0.07 < np.median(h) < 0.18 and np.median(sat) > 0.4)


def across01(px):
    return (np.asarray(px["s"]) + 1) / 2


def leg_mapper(skin, top, bottom, t_end):
    """thigh and shin of a leg along the icon's half from v=top (the hips) to v=bottom; the shin's shell ends at
    t_end"""
    knee = top + (bottom - top) * 0.5

    def thigh(name, px):
        return skin.side[name[0]], across01(px), top + px["t"] * (knee - top)

    def shin(name, px):
        return skin.side[name[0]], across01(px), knee + np.clip(px["t"] / max(0.05, t_end), 0, 1) * (bottom - knee)

    # the icon's top rows (its waistband, a belt) on the band above the pelvis; the waist's round end below it and
    # the hips, which it mostly hides, show the top of the legs (the cloth the waistband holds)
    def hips(name, px):
        return skin.tex, 1 - px["t"], np.clip(top + across01(px) * (knee - top) * 0.3, 0, 0.999)

    def waist(name, px):
        # pixels down from the waist line: along the band, then out from the pelvis on its round end
        t = np.asarray(px["t"])
        down = t * px["length"] + (t >= 1) * np.asarray(px["edge"]) * px["radius"]
        v = top * np.clip(down / BELT, 0, 1) + np.clip(down - BELT, 0, None) / 12.0 * (knee - top)
        return skin.tex, across01(px), np.clip(v, 0, 0.999)

    return {"hips": hips, "waist": waist, "l_thigh": thigh, "r_thigh": thigh, "l_shin": shin, "r_shin": shin}


def boot_mapper(skin, t0, shaft=0.62):
    """a boot of the icon's pair on each foot: its shaft up the shin from t0, its foot on the foot"""

    def shin(name, px):
        return skin.side[name[0]], across01(px), np.clip((px["t"] - t0) / max(0.05, 1 - t0), 0, 1) * shaft

    def foot(name, px):
        return skin.side[name[0]], 0.12 + px["t"] * 0.8, shaft + across01(px) * (1 - shaft)

    return {"l_shin": shin, "r_shin": shin, "l_foot": foot, "r_foot": foot}


def skin_mappers(item, skin):
    kind = item.archetype
    if kind in ("plate legs", "chain legs", "scale legs", "trousers"):
        return leg_mapper(skin, skin.crotch(), 1.0, 0.95)
    if kind in ("shorts", "fur shorts"):
        return leg_mapper(skin, skin.crotch(), 1.0, 0.42)
    if kind in ("kilt", "loincloth", "tabard"):
        def skirt(name, px):  # the whole icon, from its waistband to its hem
            return skin.tex, across01(px), px["t"]

        def hips(name, px):
            return skin.tex, 1 - px["t"], np.clip(across01(px) * 0.2, 0, 0.999)
        return {"skirt": skirt, "hips": hips}
    if kind in ("metal boots", "boots", "winged boots", "flame boots"):
        t0 = item.shells["l_shin"][1]
        # the icon's share that is shaft: more of it for a tall boot
        return boot_mapper(skin, t0, shaft=0.4 + 0.3 * getattr(item, "shaft", 0.6))
    if kind == "shoes":
        return boot_mapper(skin, item.shells["l_shin"][1], shaft=0.3)
    if kind == "slippers" and not has(item.name, "bunny", "rabbit", "yeti", "demon"):
        return boot_mapper(skin, item.shells["l_shin"][1], shaft=0.3)
    return {}


def shaft_height(item, skin):
    """how tall the boot's shaft is, 0 (a shoe: the ankle) to 1 (to the knee), from the icon's height: Tibia draws
    every pair of boots at one scale, low boots and shoes some 17 to 20 pixels high (leather boots 20, crocodile
    boots 18), boots to the middle of the shin 23 to 25 (golden, steel, terra boots), boots to the knee 27 and more
    (crystal, guardian, dragon scale boots, metal spats). Flames and wings make an icon taller than its boot"""
    height = skin.raw.h
    frac = float(np.clip((height - 17) / 10.0, 0, 1))
    if item.archetype in ("flame boots", "winged boots"):
        frac = min(frac, 0.45)
    return frac


def tall_boots(item, skin):
    """a boot as tall as the icon's: the shaft goes up the shin as far as the icon's boot is tall (to the knee: the
    shell starts at the knee joint, its round top over the knee)"""
    item.shaft = shaft_height(item, skin)
    t0 = float(np.clip(0.8 - 0.8 * item.shaft, 0.0, 0.8))
    for side in "lr":
        thick, _, t1 = item.shells[side + "_shin"]
        item.shells = dict(item.shells)
        item.shells[side + "_shin"] = (thick, t0, t1)


def skinned(item, sprites):
    """the item drawn in its icon's own pixels where a mapper says how; its patterns (knee cops, wings, flames,
    ears, fins) as they were"""
    try:
        skin = Skin(sprites, item)
    except Exception:
        return item
    if item.archetype in ("metal boots", "boots", "winged boots", "flame boots"):
        tall_boots(item, skin)
    mappers = skin_mappers(item, skin)
    if not mappers:
        return item
    item.ramps.update(skin.ramps)
    plain = item.paint

    def paint(name, px):
        mapper = mappers.get(name)
        if mapper is None:
            return plain(name, px)
        tex, u, v = mapper(name, px)
        names, shift = skin.names(tex, u, v)
        if "foot" in name:
            shift = shift - 0.8 * sole(px)
        if name == "skirt":
            # the icon's colours, its own shading softened: the pleats read first
            folds, hem = item.folds(px)
            shift = np.round(shift * 0.5 * 2) / 2 + folds
        return names, shift

    item.paint = paint
    item.skin = skin
    return item


def choose(sprites, entry, pal):
    if entry["id"] in RAISED:
        return raised_hand_made(sprites, entry)
    return skinned(choose_archetype(sprites, entry, pal), sprites)


def choose_archetype(sprites, entry, pal):
    name = entry["name"]
    if entry["slot"] == "legs":
        if has(name, "leg piece", "tabard"):
            return Tabard(sprites, entry, pal)
        if has(name, "loincloth"):
            return Loincloth(sprites, entry, pal)
        if has(name, "kilt", "skirt", "sarong", "culet") or words(name, "fauld"):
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
