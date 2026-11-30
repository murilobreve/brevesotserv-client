# Equipment drawn on a character, as the client's paper dolls: a new outfit of
# a body with nothing on (the base) and, for each item, a layer the client
# draws over it in the same frame (the same way, the same walking phase,
# mounted or not). Everything stands on the body fit_body.py learnt from the
# official Citizen (tibia-body.json): its joints in all 72 frames.
#
#   - the base is the Citizen's own pictures with his shirt, trousers and shoes
#     turned to skin (his drawing, his shading), short pants left on; his hair
#     and the pants take the outfit's colours;
#   - an item is a shell over the parts of the puppet it covers (thicker than
#     the body, so the body does not show through), shapes of its own
#     (pauldrons, knee guards, fins) and patterns drawn along the parts (plate
#     bands, scales, lacing, a belt, a visor), in colours taken from the item's
#     own sprite, lit from where the official sprites are lit (learnt from the
#     Citizen's shirt), with Tibia's black outline;
#   - what is nearer the viewer than the item (a hand in front of the chest,
#     the head over the collar) is left out of the layer, and every pixel of
#     the base that the item covers is covered.
#
#   python paperdoll.py <things dir> <pb2 dir> <body json> <out dir> [<pack dir>]
# writes previews in <out dir> and, with a pack dir (a COPY of
# data/things/custom), the base outfit and every item's layer as outfits there.
import colorsys
import json
import math
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

from body_puppet import FEET, HANDS, HEAD, LEGS, NEAR, TORSO, rasterize, shapes as body_shapes
from fit_body import load as load_body, target as citizen_target
from outfit_parts import FRAMES, OnTheBack, colourize, frame_of, luma, mask_labels
from tibia_sprites import TibiaSprites

CITIZEN = 128
BASE_LOOK = 3200  # the body with nothing on
FIRST_LAYER = 3201  # the items' layers, in the order of ITEMS
DARK = 52  # luma under which a pixel of the Citizen is his outline or a drawn line: kept as it is
BARE_SKIN = 1824  # the Monk (male): an official figure with a bare chest and arms, whose skin the body takes


# ------------------------------------------------------------------ colours

def hsv(rgb):
    a = np.asarray(rgb, float) / 255.0
    mx, mn = a.max(-1), a.min(-1)
    v = mx
    s = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    d = np.maximum(mx - mn, 1e-6)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) / 6.0
    return h, s, v


def ramp_from(sprites, item, select, tones=6):
    """a ramp of `tones` colours, darkest first, from the item sprite's pixels that `select(h, s, v)` keeps:
    evenly spaced in brightness from its dark to its light end, each the hue of the sprite's pixels of about
    that brightness (an icon mostly light still gives its darks: the light spreads the tones evenly over it)"""
    thing = sprites.objects[item]
    picture = np.array(sprites.sprite(thing.frame_group[0].sprite_info.sprite_id[0]).convert("RGBA")).astype(np.float32)
    pixels = picture[picture[..., 3] > 0][:, :3]
    pixels = pixels[luma(pixels) > 30]
    h, s, v = hsv(pixels)
    chosen = pixels[select(h, s, v)]
    if len(chosen) < 6:
        chosen = pixels
    values = luma(chosen)
    low, high = np.percentile(values, 3), np.percentile(values, 97)
    out = []
    for i in range(tones):
        wanted = low + (high - low) * i / (tones - 1)
        nearest = np.argsort(np.abs(values - wanted))[:max(3, len(chosen) // 8)]
        colour = chosen[nearest].mean(axis=0)
        out.append(np.clip(colour * wanted / max(1.0, luma(colour[None])[0]), 0, 255))
    return np.array(out)


def shifted(ramp, factor):
    return np.clip(np.asarray(ramp) * factor, 0, 255)


# ------------------------------------------------------------------ the body

def ranked(values):
    """each value's rank among them, 0 to 1"""
    order = np.asarray(values).argsort().argsort()
    return (order + 0.5) / max(1, len(order))


class Body:
    """the fitted puppet, the light it is lit by and the base (the body with nothing on) in every frame"""

    def __init__(self, sprites, body_json):
        self.sprites = sprites
        self.radii, self.joints = load_body(body_json)
        self.skin = self._skin()
        self.light = self._light()
        # items are lit from the same side, tilted further toward the upper left: Tibia's metal and leather
        # are light on the upper left of every round part and dark on the lower right
        tilted = self.light + np.array([-0.35, -0.35, 0.0])
        self.item_light = tilted / np.linalg.norm(tilted)
        self.cache = {}

    def _skin(self):
        """skin as Tibia shades it: the bare chest and arms of the Monk and the Citizen's face and hands, the pixels
        of a skin's hue only (no lips, no blush), sorted by brightness; skin_ramp: 7 tones evenly spaced from them"""
        pixels = []
        for look in (BARE_SKIN, CITIZEN):
            for frame in FRAMES:
                p = np.array(frame_of(self.sprites, look, frame)).astype(np.float32)
                if p[..., 3].max() == 0:
                    continue
                lab = mask_labels(frame_of(self.sprites, look, frame, layer=1))
                h, s, v = hsv(p[..., :3])
                sel = ((p[..., 3] > 0) & (lab == 0) & (p[..., 0] > p[..., 1] + 8) & (p[..., 1] >= p[..., 2])
                       & (h > 0.035) & (h < 0.115) & (s > 0.14) & (s < 0.62) & (luma(p[..., :3]) > 64))
                pixels.append(p[sel][:, :3])
        pixels = np.concatenate(pixels)
        pixels = pixels[np.argsort(luma(pixels))]
        values = luma(pixels)
        low, high = np.percentile(values, 2), np.percentile(values, 99)
        ramp = []
        for i in range(7):
            wanted = low + (high - low) * i / 6
            near = np.argsort(np.abs(values - wanted))[:max(5, len(pixels) // 10)]
            c = np.median(pixels[near], axis=0)
            ramp.append(np.clip(c * wanted / max(1.0, luma(c[None])[0]), 0, 255))
        self.skin_ramp = np.array(ramp)
        return pixels

    def _light(self):
        """how the official sprites are lit: the Citizen's shirt's brightness against the puppet's normals
        (a straight fit, luma = a + n . c); its 5th and 95th percentiles are the darkest and lightest tones"""
        rows, values = [], []
        for frame in FRAMES:
            if frame[3]:
                continue
            p = np.array(frame_of(self.sprites, CITIZEN, frame)).astype(np.float32)
            want = citizen_target(self.sprites, CITIZEN, frame)
            inner = ndimage.binary_erosion(want == 2)
            det = rasterize(body_shapes(self.joints[frame], self.radii, frame[0]), detail=True)
            sel = inner & (det["part"] == TORSO)
            n = det["normal"][sel]
            rows.append(np.concatenate([np.ones((len(n), 1)), n], axis=1))
            values.append(luma(p[sel][:, :3]))
        a, b = np.concatenate(rows), np.concatenate(values)
        coef, *_ = np.linalg.lstsq(a, b, rcond=None)
        self.shading = (float(coef[0]), coef[1:], float(np.percentile(b, 5)), float(np.percentile(b, 95)))
        predicted = a @ coef
        self.shading_fit = float(np.corrcoef(predicted, b)[0, 1])
        return coef[1:] / np.linalg.norm(coef[1:])

    def shade(self, normal):
        """0 (darkest) to 1 (lightest), as the Citizen's shirt is shaded"""
        intercept, coef, low, high = self.shading
        return np.clip((intercept + normal @ coef - low) / max(1.0, high - low), 0, 1)

    def skin_at(self, q):
        i = np.clip((np.asarray(q) * (len(self.skin) - 1)).astype(int), 0, len(self.skin) - 1)
        return self.skin[i]

    def puppet(self, frame, extra=()):
        return body_shapes(self.joints[frame], self.radii, frame[0])

    def base(self, frame):
        """the body with nothing on, in one frame: the Citizen's figure (his outline, face, hands, hair) with his
        shirt, trousers and shoes turned to skin shaded as an official bare figure is, the lines of his clothes gone
        and the lines where his limbs cross kept in a dark skin tone, and short pants in the legs' colour"""
        if frame in self.cache:
            return self.cache[frame]
        ramp = self.skin_ramp
        picture = np.array(frame_of(self.sprites, CITIZEN, frame)).astype(np.float32)
        mask = np.array(frame_of(self.sprites, CITIZEN, frame, layer=1))
        labels = mask_labels(frame_of(self.sprites, CITIZEN, frame, layer=1))
        zones = citizen_target(self.sprites, CITIZEN, frame)
        alpha = picture[..., 3] > 0
        lum = luma(picture[..., :3])
        dark = lum < DARK
        edge = alpha & ~ndimage.binary_erosion(alpha)  # the silhouette's ring: its outline stays black
        zone_full = zones.copy()
        if (zones > 0).any():
            _, (iy, ix) = ndimage.distance_transform_edt(zones == 0, return_indices=True)
            zone_full = np.where(alpha, zones[iy, ix], 0)
        det = rasterize(self.puppet(frame), detail=True)
        index, names = det["index"], det["names"]
        _, (jy, jx) = ndimage.distance_transform_edt(index < 0, return_indices=True)
        nearest = index[jy, jx]
        out, out_mask = picture.copy(), np.zeros_like(mask)
        out_mask[labels == 1] = mask[labels == 1]  # the hair keeps its colour

        # where two shapes of the puppet meet (an arm over the chest, one leg over the other)
        head_shape = np.array([n == "head" for n in names] + [False])
        seam = np.zeros((64, 64), bool)
        for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            other = np.roll(np.roll(nearest, dy, 0), dx, 1)
            seam |= (other != nearest) & ~head_shape[other] & ~head_shape[nearest]
        seam &= alpha

        clothes = alpha & ((labels >= 2) | ((zone_full >= 2) & (zone_full <= 4) & (labels == 0) & dark))
        clothes &= ~((labels == 0) & ~dark)  # the hands and the face are skin already
        # the shade of each pixel: the Citizen's own (his folds) blended with the puppet's light (round limbs)
        light = det["normal"] @ self.item_light
        lit = clothes & ~dark
        value = np.zeros((64, 64))
        if lit.any():
            value[lit] = 0.35 * ranked(lum[lit]) + 0.65 * ranked(light[lit])
            smooth = ndimage.median_filter(np.where(lit, value, np.nan), size=3, mode="nearest")
            value[lit] = ranked(np.where(np.isnan(smooth[lit]), value[lit], smooth[lit]))
        # mostly middle tones as on the Monk's chest, the lightest only where the light is strongest
        level = np.clip(np.floor(1.1 + value * 4.7 + (value > 0.9)), 0, 6).astype(int)
        out[lit, :3] = ramp[level[lit]]
        # the lines of his clothes: the ones between limbs stay as dark skin, the others become skin
        lines = clothes & dark & ~edge
        limb = lines & seam
        out[limb, :3] = ramp[0] * 0.78
        flat = lines & ~seam
        if flat.any() and lit.any():
            _, (ky, kx) = ndimage.distance_transform_edt(~lit, return_indices=True)
            near_level = np.clip(level[ky, kx] - 1, 0, 6)
            out[flat, :3] = ramp[near_level[flat]]

        # short pants: the hips and the top of the thighs, in the legs' colour (a grey the mask tints)
        pants = np.zeros((64, 64), bool)
        for i, name in enumerate(names):
            if name == "hips":
                pants |= nearest == i
            elif name.endswith("_thigh"):
                pants |= (nearest == i) & (det["t"][jy, jx] < 0.40)
        pants &= alpha & ~edge & (zone_full >= 2) & (zone_full <= 3) & ((labels >= 2) | dark)
        if pants.any():
            grey = np.array([[96, 96, 96], [128, 128, 128], [160, 160, 160], [192, 192, 192], [222, 222, 222]], float)
            pv = ranked(light[pants])
            g = np.clip(np.round(0.5 + pv * 3.6), 0, 4).astype(int)
            ys, xs = np.nonzero(pants)
            # a darker band at its top and its hems, where it meets skin
            skin_near = np.zeros((64, 64), bool)
            for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
                skin_near |= np.roll(np.roll(alpha & ~pants & ~edge, dy, 0), dx, 1)
            rim = skin_near[ys, xs]
            g = np.where(rim, np.maximum(g - 2, 0), g)
            out[ys, xs, :3] = grey[g]
            out_mask[pants] = (0, 255, 0, 255)
            border = pants & seam & dark
            out[border, :3] = (60, 60, 60)
            out_mask[border] = 0

        out_dark = luma(out[..., :3]) < DARK
        result = {
            "picture": np.clip(out, 0, 255).astype(np.uint8), "mask": out_mask, "alpha": alpha, "dark": out_dark & alpha,
            "zones": zone_full, "face": (zones == 1) & (labels == 0) & alpha,
            "nearest": nearest, "nearest_t": det["t"][jy, jx], "names": names,
        }
        self.cache[frame] = result
        return result


# ------------------------------------------------------------------ items

class Item:
    """a piece of equipment: shells over parts of the body, shapes of its own, patterns, colours.
    paint() gets, for the pixels of one of its shapes: t (along, 0..1), s (across, -1..1), edge (0 middle,
    1 edge), shade (0..1, as the official sprites are lit), length and radius (pixels), front (the chest
    shows: facing south or east) and far (the side away from the viewer); it answers the ramp of each pixel
    and how many tones above or below its shade it is"""
    key = ""
    item_id = 0
    name = ""
    slot = ""  # head, body, legs, feet
    shells = {}  # body shape: (thickness, from t, to t)
    open_face = False
    contrast = 0.85  # how much of the ramp the light spreads over: leather is matte, metal uses all of it
    shine = 0.0

    def __init__(self, sprites):
        self.sprites = sprites
        self.ramps = self.colours(sprites)

    def colours(self, sprites):
        return {}

    def extras(self, joints, radii, way):
        """[(after which body shape, (name, part, kind, data))]"""
        return []

    def paint(self, name, px):
        return "main", np.zeros_like(px["t"])

    def keep(self, name, px):
        """which pixels of one of its shapes the item keeps (None: all): a crown keeps a band of the head's
        shell, a mask the face. px: t, s, edge, way, front, face (the face's pixels), size (length, radius)"""
        return None

    def covers(self, name, t):
        spec = self.shells.get(name)
        if not spec:
            return np.zeros_like(t, dtype=bool)
        return (t >= spec[1] - 0.02) & (t <= spec[2] + 0.02)


def shell(data, kind, thickness, t0=0.0, t1=1.0):
    """a body shape made thicker, between t0 and t1 of its length"""
    if kind == "ellipse":
        c, ra, rb, angle = data
        return (c, ra + thickness, rb + thickness, angle)
    a, b, ra, rb = np.array(data[0], float), np.array(data[1], float), data[2], data[3]
    a2, b2 = a + (b - a) * t0, a + (b - a) * t1
    return (a2, b2, ra + (rb - ra) * t0 + thickness, ra + (rb - ra) * t1 + thickness)


def across(px, at, bulge=0.9, width=0.55):
    """lines across a shape, `at` pixels from its first joint, curved as rings around a round body are"""
    along = px["t"] * px["length"] + bulge * (1 - px["s"] ** 2)
    out = np.zeros_like(along, dtype=bool)
    for value in at:
        out |= np.abs(along - value) < width
    return out


def lengthwise(px, s_value, width=0.5):
    """a line along a shape, at s_value across it"""
    return np.abs((px["s"] - s_value) * px["radius"]) < width


def joint(joints, name):
    return np.array(joints[name], float)


def toward(a, b, amount):
    return a + (b - a) * amount


def ball(name, centre, radius, part=TORSO):
    return (name, part, "stroke", (centre, centre, radius, radius))


def leather_ramp(sprites, item, factor=1.0):
    return shifted(ramp_from(sprites, item, lambda h, s, v: (s > 0.2) & (h < 0.14)), factor)


def red_ramp(sprites, item):
    return ramp_from(sprites, item, lambda h, s, v: ((h < 0.04) | (h > 0.94)) & (s > 0.45))


def gold_ramp(sprites, item):
    return ramp_from(sprites, item, lambda h, s, v: (h > 0.07) & (h < 0.18) & (s > 0.4))


def metal_ramp(sprites, item):
    return ramp_from(sprites, item, lambda h, s, v: s < 0.32)


class LeatherHelmet(Item):
    key, item_id, name, slot = "leather_helmet", 3355, "leather helmet", "head"
    shells = {"head": (0.45, 0, 1)}
    open_face = True

    def colours(self, sprites):
        return {"main": leather_ramp(sprites, self.item_id)}

    def paint(self, name, px):
        shift = -1.4 * (px["t"] < 0.14) + 0.8 * (np.abs(px["s"]) < 0.12) * (px["t"] > 0.5)
        return "main", shift


class LeatherArmor(Item):
    key, item_id, name, slot = "leather_armor", 3361, "leather armor", "body"
    shells = {"torso": (0.6, 0, 1), "l_upper_arm": (0.55, 0, 0.7), "r_upper_arm": (0.55, 0, 0.7)}

    def colours(self, sprites):
        main = leather_ramp(sprites, self.item_id, 1.08)
        return {"main": main, "dark": shifted(main, 0.55), "buckle": gold_ramp(sprites, 3364)}

    def paint(self, name, px):
        t, s = px["t"], px["s"]
        if name == "torso":
            down = t * px["length"]
            lace = (np.abs(s * px["radius"]) < 0.9) & (down > 1.0) & (down < px["length"] * 0.6) & px["front"]
            zig = lace & ((np.floor(down) + (s > 0)) % 2 == 0)
            shift = -2.0 * zig - 1.4 * (lengthwise(px, 0.66) | lengthwise(px, -0.66))
            belt = across(px, (px["length"] * 0.86,), bulge=0.9, width=0.9)
            buckle = belt & (np.abs(s * px["radius"]) < 0.8) & px["front"]
            names = np.where(buckle, "buckle", np.where(belt, "dark", "main"))
            return names, np.where(belt, 0.6, shift)
        return "main", -1.6 * across(px, (px["length"] * 0.62,), bulge=0.4, width=0.6)


class LeatherLegs(Item):
    key, item_id, name, slot = "leather_legs", 3559, "leather legs", "legs"
    shells = {"hips": (0.55, 0, 1), "l_thigh": (0.5, 0, 1), "r_thigh": (0.5, 0, 1), "l_shin": (0.45, 0, 0.95), "r_shin": (0.45, 0, 0.95)}

    def colours(self, sprites):
        return {"main": leather_ramp(sprites, self.item_id, 0.82)}

    def paint(self, name, px):
        shift = np.zeros_like(px["t"])
        if "thigh" in name or "shin" in name:
            shift -= 1.3 * lengthwise(px, 0.55, 0.45)
        if "shin" in name:
            shift -= 1.3 * (px["t"] > 0.86)
        return "main", shift


class LeatherBoots(Item):
    key, item_id, name, slot = "leather_boots", 3552, "leather boots", "feet"
    shells = {"l_foot": (0.5, 0, 1), "r_foot": (0.5, 0, 1), "l_shin": (0.55, 0.5, 1), "r_shin": (0.55, 0.5, 1)}

    def colours(self, sprites):
        return {"main": leather_ramp(sprites, self.item_id, 0.85)}

    def paint(self, name, px):
        shift = np.zeros_like(px["t"])
        if "shin" in name:
            shift += 1.2 * (px["t"] < 0.62) - 1.6 * (np.abs(px["t"] - 0.64) < 0.07)
        return "main", shift


class SteelHelmet(Item):
    key, item_id, name, slot = "steel_helmet", 3351, "steel helmet", "head"
    shells = {"head": (0.45, 0, 1)}
    contrast, shine = 0.9, 1.0

    def colours(self, sprites):
        main = metal_ramp(sprites, self.item_id)
        return {"main": main, "slit": np.array([[14, 14, 16], [22, 22, 26], [30, 30, 34], [38, 38, 44], [46, 46, 52], [54, 54, 60]], float)}

    def paint(self, name, px):
        shift = 1.0 * (np.abs(px["s"] * px["radius"]) < 0.6) * (px["t"] > 0.5) - 1.6 * (px["t"] < 0.1)
        return "main", shift

    def face(self, px):
        """the visor: a dark T, the rest of the face covered by the cheeks, in their shade"""
        hole = px["hole"]
        return np.where(hole, "slit", "main"), np.where(hole, 0.0, -1.0)


class PlateArmor(Item):
    key, item_id, name, slot = "plate_armor", 3357, "plate armor", "body"
    shells = {"torso": (0.8, 0, 1), "l_upper_arm": (0.7, 0, 1), "r_upper_arm": (0.7, 0, 1), "l_forearm": (0.6, 0, 1), "r_forearm": (0.6, 0, 1)}
    contrast, shine = 0.9, 1.0

    def colours(self, sprites):
        return {"main": metal_ramp(sprites, self.item_id), "belt": leather_ramp(sprites, 3361, 0.75)}

    def extras(self, joints, radii, way):
        out = []
        for side in "lr":
            centre = toward(joint(joints, side + "_shoulder"), joint(joints, side + "_elbow"), 0.15)
            out.append((side + "_upper_arm", ball("pauldron_" + side, centre, 3.0)))
        return out

    def paint(self, name, px):
        t, s = px["t"], px["s"]
        if name == "torso":
            shift = -2.0 * across(px, (px["length"] * 0.5, px["length"] * 0.68))
            shift += 1.2 * lengthwise(px, 0.0, 0.6) * (t < 0.45) * px["front"]
            belt = across(px, (px["length"] * 0.86,), width=0.8)
            return np.where(belt, "belt", "main"), np.where(belt, 0.5, shift)
        if name.startswith("pauldron"):
            return "main", -2.0 * (px["edge"] > 0.8) + 0.4 * (px["edge"] < 0.4)
        if "forearm" in name:
            return "main", -1.8 * across(px, (0.8,), bulge=0.3)
        return "main", -1.6 * across(px, (px["length"] * 0.55,), bulge=0.3)


class PlateLegs(Item):
    key, item_id, name, slot = "plate_legs", 3557, "plate legs", "legs"
    shells = {"hips": (0.65, 0, 1), "l_thigh": (0.6, 0, 1), "r_thigh": (0.6, 0, 1), "l_shin": (0.5, 0, 0.95), "r_shin": (0.5, 0, 0.95)}
    contrast, shine = 0.9, 1.0

    def colours(self, sprites):
        return {"main": metal_ramp(sprites, self.item_id)}

    def extras(self, joints, radii, way):
        return [(side + "_shin", ball("knee_" + side, joint(joints, side + "_knee"), 1.9, LEGS)) for side in "lr"]

    def paint(self, name, px):
        if name.startswith("knee"):
            return "main", 0.6 * (px["edge"] < 0.5) - 1.8 * (px["edge"] > 0.82)
        shift = np.zeros_like(px["t"])
        if "thigh" in name:
            shift -= 1.8 * across(px, (px["length"] * 0.4,), bulge=0.5)
        if "shin" in name:
            shift += 0.8 * lengthwise(px, 0.0, 0.5)
        if name == "hips":
            shift -= 1.0 * (px["t"] > 0.4) * (px["t"] < 0.6)
        return "main", shift


class SteelBoots(Item):
    key, item_id, name, slot = "steel_boots", 3554, "steel boots", "feet"
    shells = {"l_foot": (0.55, 0, 1), "r_foot": (0.55, 0, 1), "l_shin": (0.6, 0.45, 1), "r_shin": (0.6, 0.45, 1)}
    contrast, shine = 0.9, 0.8

    def colours(self, sprites):
        return {"main": ramp_from(sprites, self.item_id, lambda h, s, v: s < 0.4)}

    def paint(self, name, px):
        shift = np.zeros_like(px["t"])
        if "shin" in name:
            shift += 0.8 * lengthwise(px, 0.0, 0.5) - 1.8 * (np.abs(px["t"] - 0.48) < 0.07)
        return "main", shift


class DemonHelmet(Item):
    key, item_id, name, slot = "demon_helmet", 3387, "demon helmet", "head"
    shells = {"head": (0.75, 0, 1)}
    contrast, shine = 0.95, 0.5

    def colours(self, sprites):
        return {"main": red_ramp(sprites, self.item_id), "gold": gold_ramp(sprites, self.item_id),
                "hole": np.array([[16, 4, 4], [26, 6, 6], [36, 8, 8], [46, 10, 10], [56, 12, 12], [66, 14, 14]], float)}

    def extras(self, joints, radii, way):
        """two red fins on top, swept back"""
        head, neck = joint(joints, "head"), joint(joints, "neck")
        up = (head - neck) / max(1e-6, np.linalg.norm(head - neck))
        side_dir = np.array([-up[1], up[0]])
        out = []
        for side in (-1, 1):
            root = head + up * (radii["head_a"] * 0.5) + side_dir * side * radii["head_b"] * 0.7
            tip = root + up * 3.0 + side_dir * side * 2.4
            out.append(("head", ("fin_%d" % side, HEAD, "stroke", (root, tip, 1.5, 0.55))))
        return out

    def paint(self, name, px):
        if name.startswith("fin"):
            return "main", 1.0 - 1.4 * px["t"]
        return "main", -1.6 * (px["t"] < 0.1) - 1.2 * lengthwise(px, 0.0, 0.5) * (px["t"] > 0.5) * (not px["front"])

    def face(self, px):
        """the T of the visor: dark, in a golden rim"""
        hole, rim = px["hole"], px["rim"] & ~px["hole"]
        return np.where(hole, "hole", np.where(rim, "gold", "main")), np.where(hole, 0.0, np.where(rim, 0.8, -0.8))


class DemonArmor(Item):
    key, item_id, name, slot = "demon_armor", 3388, "demon armor", "body"
    shells = {"torso": (0.8, 0, 1), "l_upper_arm": (0.7, 0, 1), "r_upper_arm": (0.7, 0, 1), "l_forearm": (0.6, 0, 1), "r_forearm": (0.6, 0, 1)}
    contrast, shine = 0.95, 0.5

    def colours(self, sprites):
        red = red_ramp(sprites, self.item_id)
        return {"main": red, "gold": gold_ramp(sprites, self.item_id), "spike": shifted(red, 0.45)}

    def extras(self, joints, radii, way):
        out = []
        neck = joint(joints, "neck")
        up = np.array([-0.7071, -0.7071])
        for side in "lr":
            shoulder = joint(joints, side + "_shoulder")
            centre = toward(shoulder, joint(joints, side + "_elbow"), 0.15)
            out.append((side + "_upper_arm", ball("pauldron_" + side, centre, 2.8)))
            outward = (shoulder - neck) / max(1e-6, np.linalg.norm(shoulder - neck))
            for k, lean in enumerate((0.2, 0.75)):
                root = centre + outward * 1.3 + up * (0.4 + k * 1.3)
                tip = root + (outward * lean + up * (1 - lean)) * 3.2
                out.append((side + "_upper_arm", ("spike_%s%d" % (side, k), TORSO, "stroke", (root, tip, 0.95, 0.35))))
        return out

    def paint(self, name, px):
        t, s = px["t"], px["s"]
        if name.startswith("spike"):
            return "spike", 1.6 - 1.6 * t
        if name == "torso":
            down = t * px["length"]
            vee = (np.abs(down - (0.8 + 3.2 * np.abs(s))) < 0.6) & px["front"]
            middle = lengthwise(px, 0.0, 0.55) & (t > 0.42) & (t < 0.82) & px["front"]
            shift = -1.8 * across(px, (px["length"] * 0.62, px["length"] * 0.75))
            gold = vee | middle | across(px, (px["length"] * 0.88,), width=0.7)
            return np.where(gold, "gold", "main"), np.where(gold, 0.3, shift)
        if name.startswith("pauldron"):
            rim = px["edge"] > 0.74
            return np.where(rim, "gold", "main"), np.where(rim, 0.0, 0.5 * (px["edge"] < 0.4))
        return "main", -1.6 * (t < 0.12) * ("forearm" in name)


class DemonLegs(Item):
    key, item_id, name, slot = "demon_legs", 3389, "demon legs", "legs"
    shells = {"hips": (0.65, 0, 1), "l_thigh": (0.6, 0, 1), "r_thigh": (0.6, 0, 1), "l_shin": (0.5, 0, 0.95), "r_shin": (0.5, 0, 0.95)}
    contrast, shine = 0.95, 0.5

    def colours(self, sprites):
        red = red_ramp(sprites, self.item_id)
        return {"main": red, "spike": shifted(red, 0.45), "gold": gold_ramp(sprites, 3388)}

    def extras(self, joints, radii, way):
        out = []
        ahead = np.array([0.7071, 0.7071]) if way in (1, 2) else np.array([-0.7071, -0.7071])
        for side in "lr":
            knee, hip = joint(joints, side + "_knee"), joint(joints, side + "_hip")
            out.append((side + "_shin", ball("knee_" + side, knee, 1.8, LEGS)))
            out.append((side + "_shin", ("kspike_" + side, LEGS, "stroke", (knee, knee + (knee - hip) * 0.1 + ahead * 2.4, 0.95, 0.35))))
        return out

    def paint(self, name, px):
        if name.startswith("kspike"):
            return "spike", 1.5 - 1.5 * px["t"]
        if name.startswith("knee"):
            rim = px["edge"] > 0.75
            return np.where(rim, "gold", "main"), np.where(rim, 0.0, 0.7 * (px["edge"] < 0.45))
        shift = np.zeros_like(px["t"])
        if "thigh" in name:
            shift -= 1.8 * across(px, (px["length"] * 0.42,), bulge=0.5)
        return "main", shift


class DragonScaleMail(Item):
    key, item_id, name, slot = "dragon_scale_mail", 3386, "dragon scale mail", "body"
    shells = {"torso": (0.8, 0, 1), "l_upper_arm": (0.7, 0, 1), "r_upper_arm": (0.7, 0, 1)}
    contrast, shine = 0.95, 0.4
    crumbs = 6  # a sliver of the far sleeve or a pauldron between the swinging arm and the body, a few frames

    def colours(self, sprites):
        green = ramp_from(sprites, self.item_id, lambda h, s, v: (h > 0.2) & (h < 0.45) & (s > 0.3))
        gold = ramp_from(sprites, self.item_id, lambda h, s, v: (h > 0.05) & (h < 0.17) & (s > 0.45))
        return {"main": green, "gold": gold}

    def extras(self, joints, radii, way):
        out = []
        for side in "lr":
            centre = toward(joint(joints, side + "_shoulder"), joint(joints, side + "_elbow"), 0.15)
            out.append((side + "_upper_arm", ball("pauldron_" + side, centre, 2.9)))
        return out

    @staticmethod
    def scales(px, row_px=2.3, column_px=2.6):
        """overlapping scales, a few pixels each: the lower edge of each is dark, its top catches the light"""
        row = (px["t"] * px["length"] + 0.8 * (1 - px["s"] ** 2)) / row_px
        offset = (np.floor(row) % 2) * 0.5
        col = (px["s"] * px["radius"]) / column_px + offset
        fx, fy = col - np.floor(col), row - np.floor(row)
        edge = fy > 0.58 + 0.35 * np.abs(fx - 0.5)
        return edge, fy < 0.3

    def paint(self, name, px):
        t, s = px["t"], px["s"]
        edge, top = self.scales(px)
        shift = -1.8 * edge + 0.7 * top
        if name == "torso":
            emblem = (np.abs(s * px["radius"]) < 1.2) & (t > 0.2) & (t < 0.45) & px["front"]
            belt = across(px, (px["length"] * 0.88,), width=0.7)
            gold = emblem | belt
            return np.where(gold, "gold", "main"), np.where(gold, 0.5, shift)
        if name.startswith("pauldron"):
            rim = px["edge"] > 0.78
            return np.where(rim, "gold", "main"), np.where(rim, 0.0, shift + 0.6 * (px["edge"] < 0.35))
        return "main", shift


ITEM_CLASSES = [LeatherHelmet, LeatherArmor, LeatherLegs, LeatherBoots,
                SteelHelmet, PlateArmor, PlateLegs, SteelBoots,
                DemonHelmet, DemonArmor, DemonLegs, DragonScaleMail]
WEAPONS = [("giant_sword", 3281, "giant sword", 24)]
# the items drawn by hand above, by item id: paperdoll_kit uses them in place of an archetype
HAND_MADE = {cls.item_id: cls for cls in ITEM_CLASSES}
SETS = [("couro", ["leather_helmet", "leather_armor", "leather_legs", "leather_boots"]),
        ("placas", ["steel_helmet", "plate_armor", "plate_legs", "steel_boots", "giant_sword"]),
        ("demonio", ["demon_helmet", "demon_armor", "demon_legs", "steel_boots", "giant_sword"]),
        ("dragao", ["steel_helmet", "dragon_scale_mail", "plate_legs", "leather_boots", "giant_sword"])]


# ------------------------------------------------------------------ drawing

def face_coordinates(body, frame, face):
    """the face's frame in pixels: u up from the chin, v across from the face's middle (toward the
    figure's right on the screen), the face's height and width"""
    joints = body.joints[frame]
    head, neck = joint(joints, "head"), joint(joints, "neck")
    up = (head - neck) / max(1e-6, np.linalg.norm(head - neck))
    side = np.array([-up[1], up[0]])
    ys, xs = np.nonzero(face)
    if len(xs) == 0:
        return None
    pts = np.stack([xs + 0.5, ys + 0.5], 1)
    a, c = pts @ up, pts @ side
    gy, gx = np.mgrid[0:64, 0:64]
    grid = np.stack([gx + 0.5, gy + 0.5], -1)
    u = grid @ up - a.min()
    v = grid @ side - (c.min() + c.max()) / 2
    return u, v, float(a.max() - a.min() + 1), float(c.max() - c.min() + 1)


def visor_pixels(face, way):
    """a T opening drawn on the face's pixels as Tibia draws faces, along the screen's rows: the eyes' slit
    one row under the brow, the gap below it down to the chin (in the middle of the face facing south, along
    its front edge in profile)"""
    hole = np.zeros_like(face)
    ys, xs = np.nonzero(face)
    if way == 0 or len(xs) == 0:
        return hole
    top, bottom = ys.min(), ys.max()
    eye = top + 1 if bottom - top >= 3 else top
    row = np.sort(xs[ys == eye])
    if len(row) == 0:
        return hole
    if way == 2:
        a, b = (row[0] + 1, row[-1] - 1) if len(row) >= 5 else (row[0], row[-1])
        hole[eye, a:b + 1] = True
        for y in range(eye + 1, bottom + 1):
            r = xs[ys == y]
            if len(r):
                middle = (r.min() + r.max()) / 2
                hole[y, int(math.floor(middle)):int(math.ceil(middle)) + 1] = True
    else:
        ahead = 1 if way == 1 else -1
        front = row[-1] if ahead > 0 else row[0]
        for x in range(front, front - 4 * ahead, -ahead):
            hole[eye, x] = True
        for y in range(eye + 1, bottom):
            r = xs[ys == y]
            if len(r):
                hole[y, r.max() if ahead > 0 else r.min()] = True
    return hole & face


def tone(ramp, value):
    ramp = np.asarray(ramp)
    i = np.clip(np.round(value), 0, len(ramp) - 1).astype(int)
    return ramp[i]


def shape_size(kind, data):
    """(length along, radius) of a shape, in pixels"""
    if kind == "ellipse":
        return 2.0 * data[1], data[2]
    a, b = np.array(data[0], float), np.array(data[1], float)
    return max(1.0, float(np.linalg.norm(b - a))), (data[2] + data[3]) / 2.0


def is_far(name, far_side):
    """a shape on the side of the body away from the viewer: the far arm or leg, the far pauldron or spike"""
    return (name.startswith(far_side + "_") or name.endswith("_" + far_side)
            or (len(name) > 2 and name[-2] == far_side and name[-1].isdigit()))


def item_tone(item, ramp, shade, shift):
    """the colour of item pixels from their rank in light (0 darkest to 1 lightest) and their pattern's shift;
    metal gets a glint lighter than its lightest tone where the light is strongest"""
    ramp = np.asarray(ramp, float)
    top = len(ramp) - 1
    level = top / 2 + (shade * (top + 1) - 0.5 - top / 2) * item.contrast + shift
    out = tone(ramp, level)
    if item.shine > 0:
        glint = (shade > 1 - 0.015 * item.shine) & (shift >= 0)
        out[glint] = ramp[-1] + (255 - ramp[-1]) * 0.4
    return out


def draw_item(body, item, frame):
    """one item's layer in one frame (64 x 64 RGBA)"""
    way = frame[0]
    joints = body.joints[frame]
    base = body.base(frame)
    scene, owner = [], []
    extras = item.extras(joints, body.radii, way)
    for name, part, kind, data in body.puppet(frame):
        scene.append((name, part, kind, data)); owner.append(None)
        spec = item.shells.get(name)
        if spec:
            scene.append((name, part, kind, shell(data, kind, spec[0], spec[1], spec[2]))); owner.append(name)
        for after, element in extras:
            if after == name:
                scene.append(element); owner.append(element[0])
    det = rasterize(scene, detail=True)
    index = det["index"]
    mine = np.array([o is not None for o in owner] + [False])
    item_px = mine[index]
    if item.slot != "head":
        item_px &= base["zones"] != HEAD  # nothing but a helmet goes over the head
    face = base["face"] if item.slot == "head" else np.zeros((64, 64), bool)
    if item.open_face:
        item_px &= ~face

    near = NEAR[way]
    far_side = "l" if near == "r" else "r"
    front = way in (1, 2)
    # 1. how lit each pixel is, ranked: the item's tones are spread over it as evenly as over its own sprite
    raw = np.full((64, 64), np.nan)
    painted = []
    for i, name in enumerate(owner):
        if name is None:
            continue
        sel = item_px & (index == i)
        if not sel.any():
            continue
        kept = item.keep(name, {"t": det["t"][sel], "s": det["s"][sel], "edge": det["edge"][sel], "way": way,
                                "front": front, "face": face[sel], "size": shape_size(scene[i][2], scene[i][3])})
        if kept is not None:
            ys, xs = np.nonzero(sel)
            dropped = np.zeros((64, 64), bool)
            dropped[ys[~kept], xs[~kept]] = True
            item_px &= ~dropped
            sel &= ~dropped
            if not sel.any():
                continue
        far = is_far(name, far_side)
        raw[sel] = det["normal"][sel] @ body.item_light - 0.35 * far
        painted.append((i, name, sel, far))
    lit = ~np.isnan(raw)
    rank = np.zeros((64, 64))
    if lit.any():
        order = raw[lit].argsort().argsort()
        rank[lit] = (order + 0.5) / lit.sum()
    # 2. each shape painted: its ramp, its tone from the rank, its patterns
    colour = np.zeros((64, 64, 3))
    for i, name, sel, far in painted:
        kind, data = scene[i][2], scene[i][3]
        length, radius = shape_size(kind, data)
        shade = rank[sel]
        px = {"t": det["t"][sel], "s": det["s"][sel], "edge": det["edge"][sel], "normal": det["normal"][sel], "way": way,
              "front": front, "far": far, "length": length, "radius": radius, "shade": shade}
        ramp_names, shift = item.paint(name, px)
        shift = np.broadcast_to(np.asarray(shift, float), px["t"].shape)
        ramp_names = np.broadcast_to(np.asarray(ramp_names), px["t"].shape)
        ys, xs = np.nonzero(sel)
        for ramp_name in np.unique(ramp_names):
            pick = ramp_names == ramp_name
            ramp = item.ramps[str(ramp_name)]
            colour[ys[pick], xs[pick]] = item_tone(item, ramp, shade[pick], shift[pick] - 0.6 * (px["edge"][pick] > 0.9))
    # 3. the visor of a closed helmet, over the face
    if item.slot == "head" and not item.open_face and face.any() and hasattr(item, "face"):
        sel = face & item_px
        if sel.any():
            hole = visor_pixels(face, way)
            rim = ndimage.binary_dilation(hole, structure=np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]])) & face
            names, shift = item.face({"hole": hole[sel], "rim": rim[sel], "way": way})
            shift = np.broadcast_to(np.asarray(shift, float), names.shape)
            ys, xs = np.nonzero(sel)
            for ramp_name in np.unique(names):
                pick = names == ramp_name
                ramp = item.ramps[str(ramp_name)]
                colour[ys[pick], xs[pick]] = item_tone(item, ramp, rank[sel][pick], shift[pick])

    # every pixel of the base the item covers is covered: the nearest colour of the item spreads there
    covered = np.zeros((64, 64), bool)
    for i, name in enumerate(base["names"]):
        covered |= (base["nearest"] == i) & item.covers(name, base["nearest_t"])
    must = covered & base["alpha"] & ~base["dark"] & ~item_px
    if item.slot != "head":
        must &= base["zones"] != HEAD
    if item.open_face:
        must &= ~face
    if must.any() and item_px.any():
        _, (iy, ix) = ndimage.distance_transform_edt(~item_px, return_indices=True)
        colour[must] = colour[iy[must], ix[must]]
        index = np.where(must, index[iy, ix], index)
        item_px = item_px | must

    # crumbs: pieces of 1 or 2 pixels cut off from the rest (a shell's sliver between a hand and the body) are
    # dropped, they show as specks that come and go along the walk; an item that is only crumbs keeps them
    pieces, count = ndimage.label(item_px, structure=np.ones((3, 3)))
    if count > 1:
        sizes = ndimage.sum(item_px, pieces, range(1, count + 1))
        crumbs = np.isin(pieces, 1 + np.nonzero(sizes <= getattr(item, "crumbs", 2))[0])
        if crumbs.sum() < item_px.sum():
            item_px = item_px & ~crumbs
    out = np.zeros((64, 64, 4), np.uint8)
    out[item_px, :3] = np.clip(colour[item_px], 0, 255)
    out[item_px, 3] = 255
    # lines: where one shape of the item lies over another (the one behind darkens), where the item meets bare skin
    ids = np.where(item_px, index, -1)
    dark_line = np.zeros((64, 64), bool)
    for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
        other = np.roll(np.roll(ids, dy, 0), dx, 1)
        other_item = np.roll(np.roll(item_px, dy, 0), dx, 1)
        dark_line |= item_px & other_item & (other > ids) & (other >= 0)
        dark_line |= item_px & ~other_item & np.roll(np.roll(base["alpha"] & ~base["dark"], dy, 0), dx, 1)
    out[dark_line, :3] = (out[dark_line, :3].astype(np.float32) * 0.42).astype(np.uint8)
    # the black outline, where the figure ends
    ring = ndimage.binary_dilation(item_px, structure=np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]])) & ~item_px
    outline = ring & ~(base["alpha"] & ~base["dark"])
    out[outline] = (0, 0, 0, 255)
    return out


def draw_weapon(sprites, frame, item_id, length):
    weapon = OnTheBack(sprites, item_id, length)
    at = weapon.hilt(frame)
    out = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    if at is not None:
        out.alpha_composite(weapon.picture, at)
    return np.array(out)


# ------------------------------------------------------------------ building

def build(sprites, body_json):
    body = Body(sprites, body_json)
    items = [cls(sprites) for cls in ITEM_CLASSES]
    layers = {}
    for item in items:
        layers[item.key] = {frame: draw_item(body, item, frame) for frame in FRAMES}
    for key, item_id, name, length in WEAPONS:
        layers[key] = {frame: draw_weapon(sprites, frame, item_id, length) for frame in FRAMES}
    base = {frame: (body.base(frame)["picture"], body.base(frame)["mask"]) for frame in FRAMES}
    return body, items, layers, base


ORDER = {"feet": 2, "legs": 1, "body": 3, "head": 4, "back": 5}


def worn(base_picture, base_mask, layers, keys, frame, colours=(78, 69, 58, 76)):
    """the base with these items on, as the client draws it: what goes behind first, then the body, then the rest"""
    body = colourize(Image.fromarray(base_picture), Image.fromarray(base_mask), colours)
    out = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    behind = [k for k in keys if k in dict((w[0], 1) for w in WEAPONS) and frame[0] in (1, 2)]
    for key in behind:
        out.alpha_composite(Image.fromarray(layers[key][frame]))
    out.alpha_composite(body)
    slots = {cls.key: cls.slot for cls in ITEM_CLASSES}
    slots.update({w[0]: "back" for w in WEAPONS})
    for key in sorted([k for k in keys if k not in behind], key=lambda k: ORDER[slots[k]]):
        out.alpha_composite(Image.fromarray(layers[key][frame]))
    return out


def previews(body, items, layers, base, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    zoom, crop = 5, 46
    ways = (2, 1, 0, 3)
    # every set, the four ways, standing
    rows = [("nada", [])] + SETS
    sheet = Image.new("RGBA", (4 * crop * zoom, len(rows) * crop * zoom), (88, 120, 60, 255))
    for r, (label, keys) in enumerate(rows):
        for c, way in enumerate(ways):
            frame = (way, False, 0, False)
            picture = worn(*base[frame], layers, keys, frame).crop((64 - crop, 64 - crop, 64, 64))
            sheet.alpha_composite(picture.resize((crop * zoom, crop * zoom), Image.NEAREST), (c * crop * zoom, r * crop * zoom))
    sheet.convert("RGB").save(os.path.join(out_dir, "sets.png"))
    # every item alone, facing south and east
    keys = [item.key for item in items] + [w[0] for w in WEAPONS]
    sheet = Image.new("RGBA", (len(keys) * crop * zoom // 2, 2 * crop * zoom // 2), (88, 120, 60, 255))
    for c, key in enumerate(keys):
        for r, way in enumerate((2, 1)):
            frame = (way, False, 0, False)
            picture = worn(*base[frame], layers, [key], frame).crop((64 - crop, 64 - crop, 64, 64))
            sheet.alpha_composite(picture.resize((crop * zoom // 2, crop * zoom // 2), Image.NEAREST), (c * crop * zoom // 2, r * crop * zoom // 2))
    sheet.convert("RGB").save(os.path.join(out_dir, "itens.png"))
    # walking, each set
    shots = []
    for phase in range(8):
        shot = Image.new("RGBA", (4 * 64, len(SETS) * 64), (88, 120, 60, 255))
        for r, (label, keys) in enumerate(SETS):
            for c, way in enumerate(ways):
                frame = (way, True, phase, False)
                shot.alpha_composite(worn(*base[frame], layers, keys, frame), (c * 64, r * 64))
        shots.append(shot.resize((shot.width * 4, shot.height * 4), Image.NEAREST).convert("RGB"))
    shots[0].save(os.path.join(out_dir, "andando.gif"), save_all=True, append_images=shots[1:], duration=200, loop=0)


def layer_table(items):
    """every layer: its key, outfit, the item that shows it, the slot and the order the client draws it in"""
    table = []
    for i, item in enumerate(items):
        table.append({"key": item.key, "look": FIRST_LAYER + i, "item": item.item_id, "name": item.name,
                      "slot": item.slot, "priority": ORDER[item.slot]})
    for j, (key, item_id, name, length) in enumerate(WEAPONS):
        table.append({"key": key, "look": FIRST_LAYER + len(items) + j, "item": item_id, "name": name,
                      "slot": "back", "priority": ORDER["back"]})
    return table


def main():
    sprites = TibiaSprites(sys.argv[1], sys.argv[2])
    body, items, layers, base = build(sprites, sys.argv[3])
    print("light from", np.round(body.light, 2))
    previews(body, items, layers, base, sys.argv[4])
    table = layer_table(items)
    json.dump({"base": BASE_LOOK, "layers": table}, open(os.path.join(sys.argv[4], "layers.json"), "w"), indent=1)
    if len(sys.argv) > 5:
        from pack_outfits import add_outfits
        outfits = [{"id": BASE_LOOK, "name": "Body (paper doll base)",
                    "frames": {f: (Image.fromarray(base[f][0]), Image.fromarray(base[f][1])) for f in FRAMES}}]
        for entry in table:
            outfits.append({"id": entry["look"], "name": entry["name"] + " (paper doll)", "layers": 1, "addon": True,
                            "frames": {f: (Image.fromarray(layers[entry["key"]][f]),) for f in FRAMES}})
        print(add_outfits(sys.argv[5], sys.argv[2], outfits), "sprites in", sys.argv[5])
    print("ok:", sys.argv[4])


if __name__ == "__main__":
    main()
