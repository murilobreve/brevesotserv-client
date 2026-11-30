# Plate armour learnt from the official outfits, not drawn by rule.
#
# Every official outfit is drawn on the Citizen's skeleton, frame by frame (fit_body.py,
# learn_outfits.py), so the armour of an official outfit fits the paper doll body in all 72
# frames as it is. Three donors give the plate (build_library), each a style:
#   - plain: the Warrior (134), a plate cuirass with round pauldrons and arm plates;
#   - heavy: the Warmaster (335), a heavy plate with big rounded pauldrons (a magic plate
#     armour's shape);
#   - ornate: the Golden outfit (1210), a gilded plate with ornate pauldrons, baked in its
#     picture: its armour is the gold of its torso and arms.
# The Warrior's and the Warmaster's masks cut their armour out exactly: the cuirass is the red
# ("body") colour, the pauldrons and arm plates the green one, and under the mask the picture
# is grey, the official shading. What the Citizen's anatomy puts in the head or the legs is left
# out; a donor's weapon drawn over its chest leaves a hole that the armour around it fills.
# For each frame the library keeps the armour's brightness (the official light, folds, plate
# lines and rivets) and a map of its parts: plate, line (the dark lines between plates and the
# outline), pauldron, rim (the edge of a pauldron), collar and belt (from the fitted body's
# joints). tibia-plate.npz holds it; build_library rebuilds it.
#
# An item is drawn by matching that brightness to its own sprite's (LearnedPlate): the donor's
# darkest pixels take the colours of the item's darkest, its lightest the item's lightest, each
# tone the mean colour of the item's pixels of that brightness, so a magic plate armour is navy
# in its shadows, steel blue and cyan in its light and white on its gloss, as its sprite is.
# The rims, collar and belt take the item's accent where it has one (a golden trim). Lines stay
# dark in the item's hue, the outline black.
#
#   choose_plate(sprites, entry, pal) -> a LearnedPlate for a plate-like armour, else None
#   python paperdoll_learned.py <things> <pb2> <body json> [out npz]   rebuilds the library
import os
import sys

import numpy as np
from scipy import ndimage

from outfit_parts import BODY, FRAMES, LEGS, frame_of, luma, mask_labels

HERE = os.path.dirname(os.path.abspath(__file__))
LIBRARY = os.path.join(HERE, "tibia-plate.npz")
DONORS = {"plain": (134, "mask"), "heavy": (335, "mask"), "ornate": (1210, "gold")}
# the parts of the library's map
NONE, PLATE, LINE, PAULDRON, RIM, COLLAR, BELT = 0, 1, 2, 3, 4, 5, 6
CITIZEN = 128


def _armour_of(sprites, donor, kind, frame, zone):
    """the donor's armour in one frame: (brightness, armour mask, its pauldrons and arm plates as the donor marks
    them, the dark pixels around and inside it)"""
    picture = np.array(frame_of(sprites, donor, frame)).astype(np.float32)
    rgb, alpha = picture[..., :3], picture[..., 3] > 0
    light = luma(rgb)
    # the Citizen's shirt (his torso and sleeves) in this frame; the armour stays within 3 pixels of it, so a
    # donor's weapon or cape is left out
    citizen = np.array(frame_of(sprites, CITIZEN, frame)).astype(np.float32)
    shirt = (mask_labels(frame_of(sprites, CITIZEN, frame, layer=1)) == BODY) & (citizen[..., 3] > 0)
    torso = (zone == BODY) & ndimage.binary_dilation(shirt, structure=np.ones((3, 3)), iterations=3)
    if kind == "mask":
        labels = mask_labels(frame_of(sprites, donor, frame, layer=1))
        cuirass = (labels == BODY) & torso
        plates = (labels == LEGS) & torso  # the donor's second colour on the torso: pauldrons, arm plates
        armour = cuirass | plates
    else:
        mx, mn = rgb.max(-1), rgb.min(-1)
        sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1), 0)
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        d = np.maximum(mx - mn, 1)
        hue = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) / 6.0
        gold = alpha & (hue > 0.085) & (hue < 0.19) & (sat > 0.35) & (light > 28)
        armour = gold & torso
        plates = np.zeros_like(armour)
    # the dark pixels touching the armour (its outline, the lines between its plates)
    near = ndimage.binary_dilation(armour, structure=np.ones((3, 3)))
    dark = alpha & (light < 62) & near & ~armour & torso
    # holes: what the armour and its lines enclose (a weapon over the chest) is armour too, its brightness the
    # nearest armour's
    whole = ndimage.binary_fill_holes(armour | dark) & torso
    # and the shirt the donor leaves bare (a strap, a sash, a bare chest) is covered too
    holes = (whole | shirt) & ~(armour | dark)
    if holes.any() and armour.any():
        _, (iy, ix) = ndimage.distance_transform_edt(~armour, return_indices=True)
        light = np.where(holes, light[iy, ix], light)
        armour = armour | holes
    return light, armour, plates, dark


def build_library(sprites, body_json, out=LIBRARY):
    from fit_body import load
    from outfit_parts import Anatomy
    radii, joints = load(body_json)
    anatomy = Anatomy(sprites, CITIZEN)
    data = {}
    gy, gx = np.mgrid[0:64, 0:64]
    for style, (donor, kind) in DONORS.items():
        lights, parts = [], []
        found = {frame: _armour_of(sprites, donor, kind, frame, anatomy.zones(frame)) for frame in FRAMES}
        # a line between plates is what is dark for this donor: its darkest pixels, not a fixed brightness
        every = np.concatenate([light[armour] for light, armour, _, _ in found.values()])
        line_below = min(66.0, float(np.percentile(every, 7)))
        for frame in FRAMES:
            light, armour, plates, dark = found[frame]
            j = joints[frame]
            part = np.zeros((64, 64), np.uint8)
            part[armour] = PLATE
            # pauldrons: the donor's own (its second colour) near a shoulder, or for a donor without them a disc
            # around each shoulder
            for side in "lr":
                shoulder, elbow = np.array(j[side + "_shoulder"]), np.array(j[side + "_elbow"])
                centre = shoulder + (elbow - shoulder) * 0.2
                dist2 = (gx + 0.5 - centre[0]) ** 2 + (gy + 0.5 - centre[1]) ** 2
                if plates.any():
                    pauldron = plates & (dist2 < 5.5 ** 2)
                else:
                    pauldron = armour & (dist2 < 4.0 ** 2)
                part[pauldron] = PAULDRON
            inner = armour & (light < line_below)
            part[inner] = LINE
            part[dark] = LINE
            # rims: pauldron pixels on a line or on the edge
            pauldron = part == PAULDRON
            edge = pauldron & ndimage.binary_dilation((part == LINE) | (part == NONE), structure=np.ones((3, 3)))
            part[edge] = RIM
            neck, pelvis = np.array(j["neck"]), np.array(j["pelvis"])
            collar = (part == PLATE) & ((gx + 0.5 - neck[0]) ** 2 + (gy + 0.5 - neck[1]) ** 2 < 2.6 ** 2)
            part[collar] = COLLAR
            axis = (pelvis - neck) / max(1e-6, np.linalg.norm(pelvis - neck))
            along = (gx + 0.5 - neck[0]) * axis[0] + (gy + 0.5 - neck[1]) * axis[1]
            length = np.linalg.norm(pelvis - neck)
            belt = (part == PLATE) & (np.abs(along - length * 0.92) < 0.9)
            part[belt] = BELT
            lights.append(np.clip(np.where(part > 0, light, 0), 0, 255).astype(np.uint8))
            parts.append(part)
        data[style + "_light"] = np.stack(lights)
        data[style + "_part"] = np.stack(parts)
    np.savez_compressed(out, **data)
    return out


_library = {}


def library():
    if not _library:
        if not os.path.exists(LIBRARY):
            raise FileNotFoundError("tibia-plate.npz: run python paperdoll_learned.py first")
        with np.load(LIBRARY) as f:
            _library.update({k: f[k] for k in f.files})
    return _library


def tone_map(sprites, item_id, tones=10):
    """the item's colour at each brightness: `tones` colours, darkest first, each the mean colour of the item's
    pixels (its outline left out) at that rank of brightness"""
    from paperdoll_kit import icon
    a = np.array(icon(sprites, item_id)).astype(np.float32)
    alpha = a[..., 3] > 0
    edge = alpha & ~ndimage.binary_erosion(alpha)
    light = luma(a[..., :3])
    keep = alpha & ~(edge & (light < 45))
    pixels = a[keep][:, :3]
    pixels = pixels[np.argsort(luma(pixels))]
    out = []
    for i in range(tones):
        lo, hi = int(len(pixels) * (0.03 + 0.95 * i / tones)), int(len(pixels) * (0.03 + 0.95 * (i + 1) / tones))
        out.append(pixels[lo:max(hi, lo + 1)].mean(0))
    return np.array(out)


def gloss_of(sprites, item_id):
    from paperdoll_kit import icon
    a = np.array(icon(sprites, item_id)).astype(np.float32)
    pixels = a[a[..., 3] > 0][:, :3]
    light = luma(pixels)
    top = pixels[light >= np.percentile(light, 96)]
    return top.mean(0) if len(top) else None


def accent_ramp(pal, tones=6):
    acc = pal.get("accent")
    if acc is None:
        return None
    from paperdoll_kit import hsv_of
    h, s, v = hsv_of(acc)
    mh, ms, mv = hsv_of(pal["main"])
    # an accent counts as a trim when it stands apart from the main colour: much more saturated, or another hue
    if np.median(s) < 0.35 or (abs(float(np.median(h) - np.median(mh))) < 0.08 and np.median(s) < np.median(ms) + 0.2):
        return None
    return np.asarray(acc, float)


class LearnedPlate:
    """a plate armour drawn from the official donor's armour, in the item's own colours (see the top)"""
    archetype = "learned plate"

    def __init__(self, sprites, entry, pal, style="plain"):
        self.sprites, self.entry, self.pal, self.style = sprites, entry, pal, style
        self.key = "item_%d" % entry["id"]
        self.item_id, self.name, self.slot = entry["id"], entry["name"], entry["slot"]
        self.archetype = "learned plate (%s)" % style
        self.on_top = {0: True, 1: True, 2: True, 3: True}
        self.tones = tone_map(sprites, entry["id"])
        metal = pal.get("material") == "metal" or float(pal.get("saturation", 1)) < 0.35
        self.contrast = 1.2 if metal else 1.1
        # the item's gloss: the mean of its brightest pixels (a magic plate armour's white-cyan), for metal only
        self.gloss = gloss_of(sprites, entry["id"]) if metal else None
        self.trim = accent_ramp(pal)
        lib = library()
        self.light = lib[style + "_light"]
        self.part = lib[style + "_part"]
        armour = self.part > 0
        # the donor's brightness over all 72 frames, sorted: a pixel's rank in it picks the item's tone of that rank
        self.ranks = np.sort(self.light[armour & (self.part != LINE)].astype(float))

    def frame(self, frame):
        i = FRAMES.index(frame)
        light, part = self.light[i].astype(float), self.part[i].copy()
        out = np.zeros((64, 64, 4), np.uint8)
        # what of the donor is not armour on our body: anything over the head, anything more than 2 pixels outside
        # the figure, thin strips outside it (the donor's weapon, a strap)
        fig = self.figure(frame)
        head = self.head(frame)
        armour = (part > 0) & ndimage.binary_dilation(fig, iterations=2) & ~head
        outside = armour & ~fig
        armour &= fig | ndimage.binary_opening(outside, structure=np.ones((2, 2)))
        part[~armour] = NONE
        if not armour.any():
            return out
        t = np.searchsorted(self.ranks, light, side="right") / max(1, len(self.ranks))
        # the donor's dither (a checker of two tones, old sprites) smoothed: the median of each pixel's plate
        # neighbours, the lines between plates kept
        plate = armour & (part != LINE)
        if plate.any():
            _, (iy, ix) = ndimage.distance_transform_edt(~plate, return_indices=True)
            spread = t[iy, ix]
            t = np.where(plate, 0.45 * t + 0.55 * ndimage.median_filter(spread, size=3), t)
        # metal shines: the middle tones spread toward the ends (an S curve), the top few take the item's gloss
        t = np.clip(0.5 + (t - 0.5) * self.contrast, 0, 1)
        n = len(self.tones)
        index = np.clip(np.round(t * (n - 1)), 0, n - 1).astype(int)
        colour = self.tones[index]
        if self.gloss is not None:
            shine = armour & (part != LINE) & (t > 0.975)
            colour[shine] = self.gloss
        if self.trim is not None:
            m = len(self.trim)
            trim_index = np.clip(np.round(t * (m - 1) + 0.6), 0, m - 1).astype(int)
            trims = np.isin(part, (RIM, COLLAR, BELT))
            colour[trims] = self.trim[trim_index[trims]]
        # lines: between plates the plate's darkest tone, darker; where the armour ends, black
        lines = part == LINE
        outer = lines & ndimage.binary_dilation(~armour, structure=np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]]))
        colour[lines] = np.clip(self.tones[0] * 0.8, 0, 255)
        colour[outer] = 0
        # where the armour ends: a dark line against the skin under it, black outside the figure
        cross = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]])
        border = armour & ndimage.binary_dilation(~armour, structure=cross) & ~lines
        figure = self.figure(frame)
        against_skin = border & ndimage.binary_erosion(figure | armour, structure=cross)
        colour[border & ~against_skin] = 0
        colour[against_skin] = np.clip(colour[against_skin] * 0.5, 0, 255)
        out[armour, :3] = np.clip(colour[armour], 0, 255).astype(np.uint8)
        out[armour, 3] = 255
        return out

    def head(self, frame):
        """the Citizen's head (hair and face) in this frame, a pixel wider"""
        cache = self.__dict__.setdefault("_heads", {})
        if frame not in cache:
            from fit_body import target
            cache[frame] = ndimage.binary_dilation(target(self.sprites, CITIZEN, frame) == 1)
        return cache[frame]

    def figure(self, frame):
        """the Citizen's (the body's) pixels in this frame"""
        cache = self.__dict__.setdefault("_figures", {})
        if frame not in cache:
            cache[frame] = np.array(frame_of(self.sprites, CITIZEN, frame))[..., 3] > 0
        return cache[frame]


PLAIN_NAMES = ("plate", "knight", "magic plate", "steel", "dark", "dwarven", "yalahari", "zaoan", "dragon",
               "demon", "frozen", "lavos", "crystalline", "voltage", "swamplair", "fireborn", "earthborn",
               "windborn", "oceanborn", "paladin", "falcon", "gnome", "soulshell", "heart")
HEAVY_NAMES = ("magic plate", "dragon scale", "demon", "lavos", "fireborn", "earthborn", "windborn", "oceanborn",
               "soulshell", "master", "giant", "heavy")
ORNATE_NAMES = ("golden", "brass", "ceremonial")


def choose_plate(sprites, entry, pal):
    """a LearnedPlate for a plate-like armour (by name), the ornate donor for gilded ones; None otherwise"""
    from paperdoll_kit import words
    name = entry["name"]
    if entry["slot"] != "body":
        return None
    if words(name, "robe", "dress", "gown", "mantle", "cloak", "cape", "coat", "tunic", "shirt", "leather", "studded",
             "fur", "hide", "chain", "mail", "scale"):
        return None
    if any(word in name for word in ORNATE_NAMES):
        return LearnedPlate(sprites, entry, pal, "ornate")
    if any(word in name for word in HEAVY_NAMES):
        return LearnedPlate(sprites, entry, pal, "heavy")
    if any(word in name for word in PLAIN_NAMES) or words(name, "armor", "armour", "cuirass", "breastplate"):
        return LearnedPlate(sprites, entry, pal, "plain")
    return None


if __name__ == "__main__":
    sys.path.insert(0, sys.argv[2])
    from tibia_sprites import TibiaSprites
    sp = TibiaSprites(sys.argv[1], sys.argv[2])
    print(build_library(sp, sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else LIBRARY))
