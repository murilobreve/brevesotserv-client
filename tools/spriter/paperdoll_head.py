# Paper doll archetypes of the head slot: closed and open helmets, hoods,
# hats, crowns and bands, masks, glasses (see paperdoll_kit.py). choose()
# picks one by the item's name and its sprite.
#
# On top of the archetype, decorations read from the name (and coloured from
# the icon where it shows them): horns, wings, a plume or crest, a spike, a
# miner's lamp, ear muffs, a hood's drape over the neck. They are strokes
# built on the fitted joints of each frame, like the body, so they follow the
# walk. Tibia draws them big and thin at this size (the Knight's horned addon
# sticks 5 or 6 pixels out of the head with a stroke 1 or 2 pixels wide), so
# they are drawn so too.
import math

import numpy as np

from body_puppet import HEAD, TORSO
from paperdoll import LeatherHelmet, SteelHelmet, joint
from paperdoll_kit import Generic, icon, ramp_of, words
from outfit_parts import luma

SLIT = np.array([[14, 14, 16], [22, 22, 26], [30, 30, 34], [38, 38, 44], [46, 46, 52], [54, 54, 60]], float)
BONE = np.array([[92, 80, 60], [130, 116, 90], [168, 154, 124], [200, 188, 158], [226, 216, 190], [246, 240, 222]], float)
DARK_HORN = np.array([[28, 16, 14], [48, 26, 22], [72, 38, 30], [100, 54, 40], [130, 74, 54], [160, 98, 70]], float)
RED_PLUME = np.array([[70, 12, 12], [110, 20, 18], [150, 30, 26], [188, 46, 38], [216, 72, 58], [236, 110, 92]], float)
LAMP = np.array([[120, 60, 10], [170, 96, 16], [210, 140, 30], [240, 186, 60], [252, 222, 110], [255, 246, 180]], float)

HORN_WORDS = ("viking", "horn", "horned", "devil", "bull", "antler", "ram", "krimhorn", "ragnir", "minotaur",
              "dreadfire", "maliceforged", "hellstalker", "fiend", "satyr", "goat")
WING_WORDS = ("wing", "winged", "eagle", "gryphon", "griffin", "angel", "valkyrie", "batwing", "harpy")
PLUME_WORDS = ("plume", "feather", "crest", "crested", "warrior", "legion", "crusader", "soldier", "roman", "galea",
               "spangenhelm", "amazon", "royal", "zaoan", "ancients", "centurion", "gladiator", "headdress",
               "gamsbart", "lion")
SPIKE_WORDS = ("spike", "spiked", "iron helmet", "horseman", "dark helmet", "strange", "skullguard", "eldritch",
               "spiritthorn", "thorn", "alicorn")


def head_axes(joints):
    head, neck = joint(joints, "head"), joint(joints, "neck")
    up = (head - neck) / max(1e-6, np.linalg.norm(head - neck))
    return head, up, np.array([-up[1], up[0]])


def icon_side_ramp(sprites, item):
    """the colours of what sticks out at the icon's sides (horns, wings): a ramp, or None"""
    picture = np.array(icon(sprites, item)).astype(np.float32)
    alpha = picture[..., 3] > 0
    if alpha.sum() < 20:
        return None
    ys, xs = np.nonzero(alpha)
    cx, w = (xs.min() + xs.max()) / 2, xs.max() - xs.min() + 1
    y0, h = ys.min(), ys.max() - ys.min() + 1
    yy, xx = np.mgrid[0:alpha.shape[0], 0:alpha.shape[1]]
    side = alpha & (np.abs(xx - cx) > w * 0.36) & (yy < y0 + h * 0.75)
    pixels = picture[side][:, :3]
    pixels = pixels[luma(pixels) > 45]
    if len(pixels) < 8:
        return None
    return ramp_of(pixels)


class Decorated:
    """decorations of a headgear, chosen by its name: horns, wings, plume, spike, lamp, ear muffs, drape"""
    drape = False

    def features(self):
        name = self.name
        found = set()
        if words(name, *HORN_WORDS):
            found.add("horns_up" if words(name, "devil", "dreadfire", "maliceforged", "hellstalker", "fiend",
                                          "satyr", "goat") else "horns")
        if words(name, "alicorn", "unicorn"):
            found.discard("horns")
            found.add("unihorn")
        if words(name, *WING_WORDS):
            found.add("wings")
        if words(name, *PLUME_WORDS):
            found.add("plume")
        if words(name, *SPIKE_WORDS) and "unihorn" not in found:
            found.add("spike")
        if words(name, "mining", "miner"):
            found.add("lamp")
        if words(name, "earmuff", "earmuffs"):
            found.add("muffs")
        if words(name, "jester"):
            found.add("jester")
        return found

    def decor_colours(self, sprites):
        side = icon_side_ramp(sprites, self.item_id)
        if "horns_up" in self.feats:
            horn = side if side is not None and luma(side).mean() < 120 else DARK_HORN
        else:
            horn = side if side is not None else BONE
        wing = side if side is not None else np.clip(self.pal["main"] * 1.15, 0, 255)
        plume = self.pal["accent"] if self.pal["accent"] is not None else RED_PLUME
        return {"horn": horn, "wing": wing, "plume": plume, "lamp": LAMP, "jest": self.accent("main", 1.0)}

    def decor(self, joints, radii, way):
        head, up, side = head_axes(joints)
        a, b = radii["head_a"], radii["head_b"]
        out = []

        def place(sign):
            """after which body shape a decoration on this side goes: the side away from the viewer behind the
            head (profile), the other over it"""
            toward = side * sign
            if way in (1, 3) and toward @ np.array([1.0, 1.0]) < 0:
                return "torso"
            return "head"

        for k, sign in enumerate((1.0, -1.0)):
            s = side * sign
            if "horns" in self.feats:
                root = head + s * (b * 0.85) + up * (a * 0.15)
                mid = root + s * 3.2 + up * 0.9
                tip = mid + up * 3.4 + s * 0.4
                out.append((place(sign), ("horn%da" % k, HEAD, "stroke", (root, mid, 1.45, 1.05))))
                out.append((place(sign), ("horn%db" % k, HEAD, "stroke", (mid, tip, 1.05, 0.35))))
            if "horns_up" in self.feats:
                root = head + s * (b * 0.6) + up * (a * 0.5)
                mid = root + s * 2.4 + up * 2.6
                tip = mid + up * 2.8 - s * 0.9
                out.append((place(sign), ("horn%da" % k, HEAD, "stroke", (root, mid, 1.35, 0.95))))
                out.append((place(sign), ("horn%db" % k, HEAD, "stroke", (mid, tip, 0.95, 0.3))))
            if "jester" in self.feats:
                root = head + s * (b * 0.35) + up * (a * 0.7)
                mid = root + s * 3.2 + up * 2.0
                tip = mid + s * 1.6 - up * 1.8
                out.append((place(sign), ("jest%da" % k, HEAD, "stroke", (root, mid, 2.0, 1.2))))
                out.append((place(sign), ("jest%da" % (k + 2), HEAD, "stroke", (mid, tip, 1.2, 0.8))))
                out.append((place(sign), ("jest%db" % k, HEAD, "stroke", (tip, tip, 1.1, 1.1))))
            if "wings" in self.feats:
                root = head + s * (b * 0.75) + up * (a * 0.15)
                for j, (out_k, up_k, length) in enumerate(((1.0, 0.35, 5.2), (0.7, 0.75, 6.0), (0.3, 1.0, 5.0))):
                    direction = s * out_k + up * up_k
                    direction = direction / np.linalg.norm(direction)
                    out.append((place(sign), ("wing%d%d" % (k, j), HEAD, "stroke",
                                              (root, root + direction * length, 1.5, 0.5))))
            if "muffs" in self.feats:
                centre = head + s * (b + 0.2) - up * (a * 0.1)
                out.append((place(sign), ("muff%d" % k, HEAD, "stroke", (centre, centre, 1.9, 1.9))))
        if "plume" in self.feats:
            root = head + up * (a * 0.7)
            tip = root + up * 2.9 - side * 0.8
            out.append(("head", ("plume0", HEAD, "stroke", (root, tip, 1.5, 0.7))))
        if "spike" in self.feats:
            root = head + up * (a * 0.75)
            out.append(("head", ("spike0", HEAD, "stroke", (root, root + up * 3.0, 1.0, 0.3))))
        if "unihorn" in self.feats:
            root = head + up * (a * 0.55) + side * 0.6
            out.append(("head", ("horn9b", HEAD, "stroke", (root, root + up * 3.6 + side * 1.4, 1.1, 0.3))))
        if "lamp" in self.feats:
            centre = head + up * (a + 0.6)
            out.append(("head", ("lamp0", HEAD, "stroke", (centre, centre, 1.6, 1.6))))
        if self.drape:
            neck = joint(joints, "neck")
            out.append(("torso", ("drape", TORSO, "stroke", (head - up * (a * 0.2), neck, b * 0.85, b * 0.7))))
        return out

    def decor_paint(self, name, px):
        """the paint of a decoration, or None if `name` is none"""
        t = px["t"]
        if name.startswith("horn"):
            ring = (np.floor(t * px["length"] * 1.2) % 2 == 0) if name.endswith("a") else np.zeros_like(t, bool)
            return "horn", 0.6 - 0.8 * ring + 0.6 * (name.endswith("b") * (t > 0.6))
        if name.startswith("wing"):
            return "wing", 0.8 - 0.9 * t
        if name.startswith("plume"):
            return "plume", 0.5 - 0.6 * (np.floor(t * px["length"]) % 2 == 1)
        if name.startswith("spike"):
            return "main", 1.0 - 0.8 * t
        if name.startswith("lamp"):
            return "lamp", 1.0 * (px["edge"] < 0.5)
        if name.startswith("muff"):
            return "main", 0.5 * (px["edge"] < 0.5)
        if name.startswith("jest"):
            tip = name.endswith("b")
            return ("jest" if tip else "main"), (0.8 if tip else 0.0) + np.zeros_like(t)
        if name == "drape":
            return "main", -0.6 + np.zeros_like(t)
        return None


class Base(Decorated, Generic):
    def __init__(self, sprites, entry, pal):
        self.name = entry["name"]
        self.item_id = entry["id"]
        self.feats = self.features()
        Generic.__init__(self, sprites, entry, pal)

    def colours(self, sprites):
        out = self.decor_colours(sprites)
        out.update(self.own_colours(sprites))
        return out

    def extras(self, joints, radii, way):
        return self.own_extras(joints, radii, way) + self.decor(joints, radii, way)

    def own_extras(self, joints, radii, way):
        return []

    def paint(self, name, px):
        decor = self.decor_paint(name, px)
        if decor is not None:
            return decor
        return self.own_paint(name, px)


class ClosedHelmet(Base, SteelHelmet):
    """a helmet over the whole head, a T visor in front (its rim in the accent colour when the icon has one)"""
    archetype = "closed helmet"

    def own_colours(self, sprites):
        return {"main": self.pal["main"], "slit": SLIT, "trim": self.accent("main", 1.0)}

    def own_paint(self, name, px):
        names, shift = SteelHelmet.paint(self, name, px)
        if self.pal["accent"] is not None:
            rim = px["t"] < 0.13
            return np.where(rim, "trim", "main"), np.where(rim, 0.3, shift)
        return names, shift

    def face(self, px):
        hole = px["hole"]
        if self.pal["accent"] is not None:
            rim = px["rim"] & ~hole
            return np.where(hole, "slit", np.where(rim, "trim", "main")), np.where(hole, 0.0, np.where(rim, 0.6, -1.0))
        return np.where(hole, "slit", "main"), np.where(hole, 0.0, -1.0)


class OpenHelmet(Base, SteelHelmet):
    """a helmet that leaves the face open: a dome with a ridge and a dark rim over the brow"""
    archetype = "open helmet"
    open_face = True
    shells = {"head": (0.5, 0, 1)}

    def own_colours(self, sprites):
        return {"main": self.pal["main"], "trim": self.accent("main", 0.75)}

    def own_paint(self, name, px):
        rim = px["t"] < 0.18
        ridge = (np.abs(px["s"] * px["radius"]) < 0.6) & (px["t"] > 0.5)
        return np.where(rim, "trim", "main"), np.where(rim, -0.2, 1.0 * ridge)


class Hood(Base, LeatherHelmet):
    """a hood, a cowl, a coif: the head covered but the face, the cloth falling over the neck"""
    archetype = "hood"
    drape = True
    shells = {"head": (0.6, 0, 1)}

    def own_colours(self, sprites):
        return {"main": self.pal["main"], "trim": self.accent("main", 0.7)}

    def own_paint(self, name, px):
        rim = px["t"] < 0.2
        return np.where(rim, "trim", "main"), np.where(rim, -0.5, 0.5 * (np.abs(px["s"]) < 0.12) * (px["t"] > 0.55))


class Cap(Hood):
    """a cap, a bandana worn as a cap: the top of the head only"""
    archetype = "cap"
    drape = False
    shells = {"head": (0.4, 0, 1)}

    def keep(self, name, px):
        if name != "head":
            return None
        return px["t"] > 0.42


class Turban(Hood):
    """a turban: a wrap of cloth bigger than the head, in bands"""
    archetype = "turban"
    drape = False
    shells = {"head": (1.1, 0, 1)}

    def keep(self, name, px):
        if name != "head":
            return None
        return px["t"] > 0.35

    def own_paint(self, name, px):
        wrap = np.floor(px["t"] * px["length"] * 0.6 + px["s"] * 1.5) % 2 == 0
        return "main", -0.9 * wrap


class Hat(Base, LeatherHelmet):
    """a hat: a brim around the head (round: the ground is seen from above) and a crown on top. The kind by the
    name: pointed (witch, wizard, party), wide and low (sedge, coned, conical), a tricorn, a top hat"""
    archetype = "hat"
    shells = {"head": (0.3, 0, 1)}

    def kind(self):
        name = self.name
        if words(name, "sedge", "coned", "conical", "jade hat", "straw", "rice"):
            return "cone"
        if words(name, "witch", "wizard", "pointed", "mage", "magician", "party", "santa", "candy", "ferumbras",
                 "odd", "batwing"):
            return "pointed"
        if words(name, "pirate", "tricorn", "admiral", "captain"):
            return "tricorn"
        if words(name, "top hat", "officer", "gamsbart", "mad", "traditional"):
            return "tall"
        return "round"

    def own_colours(self, sprites):
        return {"main": self.pal["main"], "band": self.accent("main", 0.6)}

    def own_extras(self, joints, radii, way):
        head, up, side = head_axes(joints)
        a, b = radii["head_a"], radii["head_b"]
        kind = self.kind()
        brim_r = {"cone": b + 3.2, "pointed": b + 1.3, "tricorn": b + 2.4, "tall": b + 1.3, "round": b + 1.8}[kind]
        brim_at = head + up * (a * (0.45 if kind != "cone" else 0.6))
        angle = math.atan2(up[1], up[0])
        out = [("head", ("brim", HEAD, "ellipse", (brim_at, brim_r * (0.8 if kind == "tricorn" else 1.0), brim_r, angle)))]
        root = head + up * (a * 0.55)
        if kind == "pointed":
            mid = root + up * 6.0
            tip = mid + up * 3.0 - side * 2.0
            out.append(("head", ("crown", HEAD, "stroke", (root, mid, b * 0.85, 1.7))))
            out.append(("head", ("crowntip", HEAD, "stroke", (mid, tip, 1.7, 0.5))))
        elif kind == "cone":
            out.append(("head", ("crown", HEAD, "stroke", (root, root + up * 4.2, b * 0.9, 0.6))))
        elif kind == "tall":
            out.append(("head", ("crown", HEAD, "stroke", (root, root + up * 6.5, b * 0.72, b * 0.7))))
        else:
            out.append(("head", ("crown", HEAD, "stroke", (root, root + up * 4.5, b * 0.82, b * 0.6))))
        return out

    def own_paint(self, name, px):
        if name == "brim":
            return "main", -0.5 * (px["edge"] > 0.75) - 0.4
        if name in ("crown", "crowntip"):
            band = (px["t"] < 0.2) & (name == "crown")
            return np.where(band, "band", "main"), np.where(band, 0.4, 0.2)
        return "main", np.zeros_like(px["t"])

    def covers(self, name, t):
        return np.zeros_like(t, dtype=bool) if name != "head" else (t > 0.45)


class Circlet(Base, SteelHelmet):
    """a crown, a tiara, a circlet, a wreath or a headband: a band around the top of the head (a crown's points
    stand above it, gems at their tips)"""
    archetype = "circlet"
    open_face = True
    shells = {"head": (0.4, 0, 1)}

    def kind(self):
        if words(self.name, "headband", "bandana", "band"):
            return "band"
        if words(self.name, "wreath", "laurel", "leaf", "flower", "arboreal", "bridal"):
            return "wreath"
        if words(self.name, "tiara", "diadem", "circlet", "regalia", "cobra"):
            return "tiara"
        return "crown"

    def own_colours(self, sprites):
        return {"main": self.pal["main"], "gem": self.accent("main", 1.1)}

    def own_extras(self, joints, radii, way):
        kind = self.kind()
        if kind in ("band", "wreath"):
            return []
        head, up, side = head_axes(joints)
        a, b = radii["head_a"], radii["head_b"]
        offsets = (-0.65, -0.22, 0.22, 0.65) if kind == "crown" else (0.0,)
        tall = 3.2 if kind == "crown" else 2.6
        out = []
        for k, offset in enumerate(offsets):
            root = head + up * (a * 0.62) + side * (b * offset)
            out.append(("head", ("point%d" % k, HEAD, "stroke", (root, root + up * tall, 0.95, 0.45))))
        return out

    def keep(self, name, px):
        if name != "head":
            return None
        a = px["size"][0] / 2
        kind = self.kind()
        at, width = {"band": (0.6, 1.3), "wreath": (0.7, 1.2), "tiara": (0.72, 0.9), "crown": (0.72, 1.3)}[kind]
        return np.abs((px["t"] - at) * 2 * a) < width

    def own_paint(self, name, px):
        if name.startswith("point"):
            tip = px["t"] > 0.65
            return np.where(tip, "gem", "main"), np.where(tip, 0.6, 0.5)
        if self.kind() == "wreath":
            leaf = (np.floor((px["s"] + 1) * 3) % 2 == 0)
            return np.where(leaf, "main", "gem"), np.where(leaf, 0.3, 0.0)
        gems = (np.abs(px["s"]) < 0.15) & px["front"]
        return np.where(gems, "gem", "main"), np.where(gems, 0.6, 0.2)

    def covers(self, name, t):
        return np.zeros_like(t, dtype=bool)


class Mask(Base, SteelHelmet):
    """a mask over the face and the front of the head, eyes and mouth cut out"""
    archetype = "mask"
    shells = {"head": (0.4, 0, 1)}

    def own_colours(self, sprites):
        return {"main": self.pal["main"], "slit": SLIT, "trim": self.accent("main", 0.8)}

    def keep(self, name, px):
        if name != "head":
            return None
        return px["face"] | ((px["t"] < 0.72) & px["front"] & (np.abs(px["s"]) < 0.9))

    def own_paint(self, name, px):
        edge = px["edge"] > 0.85
        return np.where(edge, "trim", "main"), 0.4 * (np.abs(px["s"]) < 0.15)

    def face(self, px):
        hole = px["hole"]
        return np.where(hole, "slit", "main"), np.zeros(hole.shape)

    def covers(self, name, t):
        return np.zeros_like(t, dtype=bool)


class Glasses(Base, SteelHelmet):
    """spectacles, a monocle, goggles: a rim over the eyes' row of the face"""
    archetype = "glasses"
    shells = {"head": (0.2, 0, 1)}

    def own_colours(self, sprites):
        lens = self.pal["accent"] if self.pal["accent"] is not None else np.clip(self.pal["main"] * 1.3, 0, 255)
        return {"main": self.pal["main"], "slit": lens, "trim": self.pal["main"]}

    def keep(self, name, px):
        if name != "head" or not px["face"].any():
            return np.zeros_like(px["t"], dtype=bool) if name == "head" else None
        t = px["t"]
        face_t = t[px["face"]]
        eye = face_t.min() + (face_t.max() - face_t.min()) * 0.62
        return px["face"] & (np.abs(t - eye) * px["size"][0] < 1.5)

    def own_paint(self, name, px):
        return "main", np.zeros_like(px["t"])

    def face(self, px):
        return np.where(px["hole"], "slit", "main"), np.where(px["hole"], 0.6, 0.0)

    def covers(self, name, t):
        return np.zeros_like(t, dtype=bool)


def dark_middle(sprites, item):
    """whether the icon has a dark opening in its middle (a visor): a closed helmet"""
    picture = np.array(icon(sprites, item)).astype(np.float32)
    alpha = picture[..., 3] > 0
    if alpha.sum() < 20:
        return False
    ys, xs = np.nonzero(alpha)
    cy, cx = (ys.min() + ys.max()) / 2, (xs.min() + xs.max()) / 2
    h, w = ys.max() - ys.min() + 1, xs.max() - xs.min() + 1
    yy, xx = np.mgrid[0:picture.shape[0], 0:picture.shape[1]]
    middle = alpha & (np.abs(yy - cy - h * 0.08) < h * 0.22) & (np.abs(xx - cx) < w * 0.2)
    if middle.sum() < 6:
        return False
    return float((luma(picture[middle][:, :3]) < 55).mean()) > 0.25


def choose(sprites, entry, pal):
    name = entry["name"]
    if words(name, "monocle", "goggles", "spectacles", "glasses"):
        return Glasses(sprites, entry, pal)
    if words(name, "crown", "tiara", "circlet", "diadem", "headband", "wreath", "halo", "laurel", "regalia") \
            and not words(name, "helmet", "helm"):
        return Circlet(sprites, entry, pal)
    if words(name, "bandana"):
        return Cap(sprites, entry, pal)
    if words(name, "mask", "veil", "visage", "mengu"):
        return Mask(sprites, entry, pal)
    if words(name, "turban"):
        return Turban(sprites, entry, pal)
    if words(name, "jester"):
        return Cap(sprites, entry, pal)
    if words(name, "hat", "tricorn", "fedora", "sombrero", "beret"):
        return Hat(sprites, entry, pal)
    if words(name, "cap", "earmuff", "earmuffs", "wig", "hair"):
        return Cap(sprites, entry, pal) if not words(name, "mage's") else Hood(sprites, entry, pal)
    if words(name, "hood", "cowl", "coif", "gugel", "scarf", "shroud", "whispers", "bonehood", "cape"):
        return Hood(sprites, entry, pal)
    if words(name, "helmet", "helm", "casque", "visor", "head", "headguard", "headpiece", "galea", "skullguard",
             "crest", "spangenhelm"):
        if dark_middle(sprites, entry["id"]):
            return ClosedHelmet(sprites, entry, pal)
        return OpenHelmet(sprites, entry, pal)
    if pal["material"] == "metal":
        return OpenHelmet(sprites, entry, pal)
    return Hood(sprites, entry, pal)
