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
# the fur). skin_guard keeps a ramp apart from the bare skin under it only where
# it is as red-orange as the skin (Lab's a and b): a beige or ivory robe stays
# beige, a tan leather or hide (judged more strictly) is darkened. Capes hang
# in folds with a hem (cape_folds) toward a steadied point (hanging_end), and
# robes, astride a mount (riding), drape over the thighs. The late
# armours whose look is their motifs (glowing orbs, a collar ring, a cape, the
# heart family's lines of glow) are drawn by those motifs instead (Motif,
# MOTIFS and motif_spec), each in the ramp of its own pixels in the icon; the
# leather armour, the leopard and the native armour have classes of their own.
import re

import numpy as np

from body_puppet import LEGS, NEAR, TORSO
from outfit_parts import luma
from paperdoll import (DragonScaleMail, LeatherArmor, PlateArmor, across, ball, gold_ramp, joint, leather_ramp,
                       lengthwise, shifted, toward)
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


def group_ramp(pixels, tones=6, least=70.0, low=0.04, high=0.96):
    """a ramp, darkest first, of one colour group of the icon: its tones at the brightness quantiles of its
    pixels; a group flatter than `least` is spread around its middle by mixing toward white and black (which
    keeps its hue: multiplying a near black that is barely green made it a bright green)"""
    pixels = np.asarray(pixels, float)
    order = np.argsort(luma(pixels))
    pixels = pixels[order]
    n = len(pixels)
    out = []
    for i in range(tones):
        q = low + (high - low) * i / (tones - 1)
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


# armours whose icon is lit far more than its own ramp's middle (a pale gold, an ivory plate catching the light all
# over): the tones the body's light gives their pixels moved up by this many steps
LIFT = {}
# and those whose metal is paler than its shadows say (a pale gold): each ramp's tones mixed this far toward its
# lightest, its darkest left for the lines
PALE = {}

SKIN_HUE = 0.085  # the body's skin (paperdoll.Body.skin_ramp): hue 0.08-0.09, saturation 0.35-0.58, light
# the body's skin ramp (paperdoll.Body.skin_ramp), darkest first
SKIN = np.array([[147, 103, 61], [167, 120, 75], [186, 138, 89], [201, 156, 110], [221, 174, 123],
                 [238, 192, 140], [252, 210, 163]], float)
_XYZ = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
_WHITE = np.array([0.9505, 1.0, 1.089])


def to_lab(rgb):
    c = np.asarray(rgb, float) / 255
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    xyz = c @ _XYZ.T / _WHITE
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def from_lab(lab):
    lab = np.asarray(lab, float)
    fy = (lab[..., 0] + 16) / 116
    f = np.stack([fy + lab[..., 1] / 500, fy, fy - lab[..., 2] / 200], -1)
    xyz = np.where(f > 0.2069, f ** 3, (f - 16 / 116) / 7.787) * _WHITE
    c = xyz @ np.linalg.inv(_XYZ).T
    c = np.where(c > 0.0031308, 1.055 * np.clip(c, 0, None) ** (1 / 2.4) - 0.055, 12.92 * c)
    return np.clip(c * 255, 0, 255)


def skin_distance(ramp):
    """how far each colour is from the nearest tone of the bare skin: its redness and yellowness (Lab's a, b) and,
    less, its lightness (the body's light moves the lightness of both)"""
    d = to_lab(ramp)[..., None, :] - to_lab(SKIN)
    d[..., 0] *= 0.35
    return np.linalg.norm(d, axis=-1).min(-1)


def skin_guard(ramp, near=8.0):
    """a ramp kept apart from the bare skin it is worn over, only where it would read as the skin itself: most of
    its light tones as red-orange as the skin is (Lab's a and b within `near` of a skin tone; a beige, a khaki,
    an ivory or a cream is yellower and greyer than skin, and a robe of those stays what its icon is). A rich
    one (leather, bronze, a tan) is made darker and a little richer, so it reads as leather against the skin; a
    pale one (a peach, an ivory near pink) loses the red of the skin and keeps its yellow: a beige, still warm.
    How much grows as it gets nearer the skin"""
    ramp = np.asarray(ramp, float)
    lab = to_lab(ramp)
    d = skin_distance(ramp)
    light = lab[:, 0] > 38  # its middle and light tones (the skin is L 47 to 87)
    if light.sum() < 2:
        return ramp
    distance = float(np.median(d[light]))
    amount = float(np.clip((near + 2.0 - distance) / 4.0, 0, 1))
    if amount <= 0:
        return ramp
    chroma = float(np.median(np.hypot(lab[light, 1], lab[light, 2])))
    if chroma >= 32:
        v = ramp.max(1) / 255
        top = float(v.max())
        factor = 1 - (1 - min(1.0, 0.64 / max(top, 1e-6))) * amount
        scale = np.linspace(1 - (1 - factor) * 0.6, factor, len(ramp))
        out = ramp * scale[:, None]
        grey = luma(out)[:, None]
        return np.clip(grey + (out - grey) * (1 + 0.15 * amount), 0, 255)
    out = lab.copy()
    out[:, 1] = lab[:, 1] * (1 - 0.7 * amount)  # the skin's red out
    out[:, 2] = lab[:, 2] * (1 - 0.1 * amount)
    return from_lab(out)


def leather_guard(ramp):
    """skin_guard's first form, for the hand-made leather armour (its browns as light as the body's skin): its
    lights brought down and made a little richer"""
    ramp = np.asarray(ramp, float)
    v = ramp.max(1) / 255
    factor = min(1.0, 0.64 / max(float(v.max()), 1e-6))
    scale = np.linspace(1 - (1 - factor) * 0.6, factor, len(ramp))
    out = ramp * scale[:, None]
    grey = luma(out)[:, None]
    return np.clip(grey + (out - grey) * 1.15, 0, 255)


def nearest_group(colours, centres):
    """the colour group (of paperdoll_kit.clusters' centres) nearest each colour"""
    h, sat, v = hsv_of(colours)
    weight = np.clip(sat * 1.6, 0, 1)
    points = np.stack([np.cos(2 * np.pi * h) * weight, np.sin(2 * np.pi * h) * weight, v * 0.7], -1)
    return np.argmin(((points[..., None, :] - centres) ** 2).sum(-1), -1)


def materials(colours, flat, inside, count, apart=0.14, shades=True):
    """for each colour group, the material it belongs to: groups whose colours (hue and saturation, not
    brightness) are close are one material, and (`shades`: of a metal armour) a gold and its brown shade"""
    chroma, stats = [], []
    for g in range(count):
        members = colours[(flat == g) & inside]
        if len(members) == 0:
            members = colours[flat == g] if (flat == g).any() else colours
        h, sat, v = hsv_of(members)
        hue, sat_m = float(np.median(h)), float(np.median(sat))
        chroma.append(np.array([np.cos(2 * np.pi * hue), np.sin(2 * np.pi * hue)]) * min(sat_m, 0.6) * 1.2)
        stats.append((hue, sat_m, float(np.median(luma(members))), int(((flat == g) & inside).sum())))
    family = list(range(count))
    for a in range(count):
        for b in range(a + 1, count):
            if np.linalg.norm(chroma[a] - chroma[b]) < apart or (shades and gold_and_shade(stats[a], stats[b])):
                fa, fb = family[a], family[b]
                family = [fa if f == fb else f for f in family]
    return split_trims(colours, flat, inside, np.array(family))


def gold_and_shade(a, b):
    """two groups (hue, saturation, lightness, pixels) that are a gold or bronze and its own shade: both of gold's
    hues, the darker one richer (Tibia shades gold with brown) and fewer than the lighter (a gold plate's shadows,
    not a brown leather with a gold buckle, whose leather is the most)"""
    light, dark = (a, b) if a[2] >= b[2] else (b, a)
    golden = lambda g: 0.05 < g[0] < 0.17 and g[1] > 0.3
    return (golden(light) and golden(dark) and abs(light[0] - dark[0]) < 0.06 and dark[1] >= light[1]
            and dark[3] < light[3] and light[2] - dark[2] > 30)


def split_trims(colours, flat, inside, family, black=50.0, apart=80.0):
    """a black cloth with light trims of its own hue (a black cape with silver clasps, a black shirt with a white
    skull) is two materials, not one lit from black to white: a family whose groups are mostly (by their pixels)
    darker than `black` keeps those, and its groups lighter by `apart` and more become a material of their own. (A
    lit plate, whose dark groups are its shadows, is mostly of its middle tones and stays one)"""
    values = luma(colours)
    out = family.copy()
    for f in np.unique(family):
        members = np.nonzero(family == f)[0]
        if len(members) < 2:
            continue
        sizes = np.array([((flat == g) & inside).sum() for g in members])
        medians = np.array([np.median(values[(flat == g) & inside]) if s else 0.0 for g, s in zip(members, sizes)])
        dark = medians < black
        if sizes.sum() == 0 or np.median(hsv_of(colours[np.isin(flat, members) & inside])[1]) > 0.25:
            continue  # a coloured cloth's dark groups are its shadows
        if not dark.any() or dark.all() or sizes[dark].sum() < 0.55 * sizes.sum():
            continue
        dark_l = np.median(values[np.isin(flat, members[dark]) & inside])
        light = (~dark) & (medians > dark_l + apart)
        if light.any():
            out[members[light]] = out.max() + 1
    return out


def black_cloth(members, black=50.0, reach=75.0):
    """the pixels a black cloth's ramp is read from: of a material mostly black and grey (a dark lord's cape, a black
    shirt), its blacks and dark greys only: its few light greys (a fold's sheen in the icon, a hood) would stretch
    the ramp to a grey that the body's light then puts all over it. Others: all their pixels"""
    if len(members) < 12:
        return members
    values = luma(members)
    if np.median(values) >= black or np.median(hsv_of(members)[1]) > 0.25:
        return members
    dark = values < reach
    return members[dark] if dark.sum() >= 8 else members


def busy(group, alpha):
    """the share of an icon's pixels beside a pixel of another group (right or below)"""
    a = alpha[:, :-1] & alpha[:, 1:]
    b = alpha[:-1] & alpha[1:]
    changes = ((group[:, :-1] != group[:, 1:]) & a).sum() + ((group[:-1] != group[1:]) & b).sum()
    return changes / max(1, a.sum() + b.sum())


def clean_groups(group, alpha, count):
    """a group map with its lone pixels (fewer than three of their group around them, themselves included) given
    to the group most of their neighbours are: the icon's noise at the body's size, not its shapes"""
    from scipy import ndimage
    votes = np.stack([ndimage.uniform_filter(((group == g) & alpha).astype(float), 3, mode="constant") * 9
                      for g in range(count)])
    own = np.take_along_axis(votes, group[None], 0)[0]
    return np.where(alpha & (own < 2.5), votes.argmax(0), group)


class Skinned:
    """a mixin: the item's layer drawn after its own sprite (paperdoll_kit.IconTexture). Every shape of the layer
    reads the icon where that part of the item is drawn (chest_uv, arm_uv... give u, v for a shape).

    The icon, brought to the body's size, is posterized into a few colour groups of its own (its metal, its trim,
    its gems, a skull's bone), its lone pixels given to their neighbours' group; each group a ramp of TONES
    colours at the brightness quantiles of its pixels. A pixel of the icon keeps, of its own brightness, only
    whole steps (lighter or darker than its group by a tone, smoothed over its neighbours) and its dark lines
    (a seam, a groove: much darker than around it). On the body a pixel takes its group's ramp at the tone the
    body's light gives it, moved by those steps: the item's colours and shapes in large clean areas, lit as the
    body is, its seams kept as lines.

    The engine paints from ramps: one ramp, "skin", holds every group's tones, each twice: index
    2 (g TONES + tone) + 1 the tone, the one before it the tone darkened (a line, and what the engine falls on at
    a shape's rim, its 0.6 step down)."""
    TONES = 5
    RIM = 0.68
    GROUPS = 4
    RAMP = (0.16, 0.985)  # the brightness quantiles of a material's pixels its ramp spans (its darkest pixels are
    # the icon's shadows and lines: the body's light and the outline draw those)
    STEPS = 0.5  # how much of the icon's own light and shade (over five of its pixels) the layer keeps
    PASSES = 2  # times the lone pixels of the icon's groups are given to their neighbours
    SKIN_NEAR = 8.0  # how near the skin a ramp may come before skin_guard moves it (hide and fur: farther)
    shine = 0.0
    cloth = False  # robes, capes: only their gold shines

    def skin_ramp(self, sprites):
        from scipy import ndimage
        self.full = IconTexture.of(sprites, self.item_id)
        self.tex = body_scale(self.full)
        self.shape = Outline(self.tex)
        hgt, wid = self.tex.filled.shape[:2]
        colours = self.tex.filled.reshape(-1, 3)
        inside = self.tex.alpha.reshape(-1)
        pixels = colours[inside] if inside.sum() >= 8 else colours
        # as many groups as the icon carries at the body's size: a busy icon (a mosaic of three colours a pixel
        # apart) gets fewer, so the layer shows areas, not a scatter
        for count in range(self.GROUPS, 1, -1):
            labels, centres = clusters(pixels, count)
            group = nearest_group(colours, centres).reshape(hgt, wid)
            for _ in range(self.PASSES):
                group = clean_groups(group, self.tex.alpha, len(centres))
            if busy(group, self.tex.alpha) < 0.42:
                break
        self.centres = centres
        flat = group.reshape(-1)
        values = luma(colours)
        # groups of one material (the same hue, lighter or darker: a plate's shadows, its highlights) share one ramp
        # over all their pixels, so the body's light, not the icon's, says how light the plate is; groups of
        # another colour (a gold trim, a gem, a red soul) keep theirs
        family = materials(colours, flat, inside, len(centres), shades=not self.cloth)
        ramps, offsets = [], np.zeros(len(colours))
        self.metal = np.zeros(len(centres), bool)
        for g in range(len(centres)):
            kin = family == family[g]
            members = colours[np.isin(flat, np.nonzero(kin)[0]) & inside]
            if len(members) < 2:
                members = colours[flat == g] if (flat == g).sum() >= 2 else pixels
            members = black_cloth(members)
            ramp = skin_guard(group_ramp(members, self.TONES, low=self.RAMP[0], high=self.RAMP[1]), self.SKIN_NEAR)
            ramps.append(ramp)
            lv = luma(members)
            mid, step = np.median(lv), max(14.0, (luma(ramp)[-1] - luma(ramp)[0]) / (self.TONES - 1))
            sel = flat == g
            offsets[sel] = (values[sel] - mid) / step
            hh, ss, vv = hsv_of(members)
            gold = 0.07 < float(np.median(hh)) < 0.18 and float(np.median(ss)) > 0.35
            # what shines: grey and gold metal (not a black, cloth or leather), and on clothes their gold only
            self.metal[g] = gold or (float(np.median(ss)) < 0.22 and float(np.median(lv)) >= 50 and not self.cloth)
        off = offsets.reshape(hgt, wid)
        smooth = ndimage.uniform_filter(off, 3)
        self.skin_line = (off - smooth < -0.9) & (off < -0.4) & self.tex.alpha
        wide = ndimage.uniform_filter(off, 5)
        self.skin_offset = np.clip(np.round(wide * self.STEPS), -1, 1)
        # a gold and its brown shade made one material (gold_and_shade): the icon's shading is its light, not a
        # pattern; at the body's size it is specks of brown in the gold, so the body's light alone lights it
        apart = materials(colours, flat, inside, len(centres), shades=False)
        shaded = [g for g in range(len(centres)) if (family == family[g]).sum() > (apart == apart[g]).sum()]
        if shaded:
            mask = np.isin(group, shaded)
            self.skin_line = self.skin_line & ~mask
            self.skin_offset = np.where(mask, 0, self.skin_offset)
        self.skin_group = group
        self.skin_family = family
        ramps = np.array(ramps)  # (groups, tones, 3)
        pale = PALE.get(self.item_id, 0.0)
        if pale:
            mix = np.r_[0.0, np.full(self.TONES - 1, pale)][None, :, None]
            ramps = ramps + (ramps[:, -1:] - ramps) * mix
        self.skin_ramps = ramps
        self.skin_groups = len(ramps)
        self.stamp = find_emblem(self)
        if not self.cloth and (self.stamp is None or self.stamp.get("shade")):
            gem = find_gem(self)
            if gem is not None:  # a gem of its own colour: one more ramp, after the groups'
                ramps = np.concatenate([ramps, gem[0][None]])
                self.skin_ramps, self.skin_groups, self.stamp = ramps, len(ramps), gem[1]
        pairs = np.stack([ramps * self.RIM, ramps], 2)  # (groups, tones, 2, 3)
        glints = ramps[:, -1] + (255 - ramps[:, -1]) * 0.45  # one for each group, after all the pairs
        return np.concatenate([pairs.reshape(-1, 3), glints])

    def skin_index(self, px, target):
        """the shift that makes the engine take index `target` of the skin ramp"""
        top = self.skin_groups * self.TONES * 2 + self.skin_groups - 1
        base = top / 2 + (px["shade"] * (top + 1) - 0.5 - top / 2) * self.contrast
        return "skin", target - base

    def plain_back(self):
        """the icon as the back of a cape shows it: its ornaments (a clasp, a chain, a skull, a belt's buckle: groups
        of another material than its cloth, inside the icon away from its rim and below its collar) are on its
        front, so they are its cloth there, with no light of their own"""
        if not hasattr(self, "_plain_back"):
            from scipy import ndimage
            alpha, group = self.tex.alpha, self.skin_group
            main = int(np.bincount(group[alpha], minlength=self.skin_groups).argmax())
            family = np.asarray(self.skin_family)
            rows = np.arange(alpha.shape[0])[:, None]
            collar = self.shape.top + 0.22 * (self.shape.bottom - self.shape.top)
            inner = ndimage.binary_erosion(alpha, iterations=2)
            ornament = inner & (family[group] != family[main]) & (rows > collar)
            self._plain_back = (np.where(ornament, main, group), np.where(ornament, 0, self.skin_offset),
                                self.skin_line & ~ornament)
        return self._plain_back

    def skin(self, px, u, v, light=0, extra=0, line=None, back=False):
        """the "skin" ramp and the shift that makes the engine take, for each pixel, the tone of the icon's group at
        (u, v) that the body's light, the icon's own steps and `extra` give (darkened where `line` or the icon has
        a line)"""
        x = np.clip((np.asarray(u, float) * self.tex.w).astype(int), 0, self.tex.w - 1)
        y = np.clip((np.asarray(v, float) * self.tex.h).astype(int), 0, self.tex.h - 1)
        groups, offsets, lines = self.plain_back() if back else (self.skin_group, self.skin_offset, self.skin_line)
        g = groups[y, x]
        offset = offsets[y, x].astype(float)
        dark = lines[y, x]
        g, offset, dark = settle(px, g, offset, dark, len(self.centres))
        T = self.TONES
        lit = px["shade"] * (T - 1) - 0.6 * bool(px["far"]) + (light + LIFT.get(self.item_id, 0.0)) * 0.8
        tone = np.clip(np.round(lit + offset + extra), 0, T - 1).astype(int)
        if line is not None:
            dark = dark | line
        target = 2 * (g * T + tone) + 1 - dark
        # metal shines where the light is strongest: the glint, past the ramp's lightest tone (the last entries)
        glint = self.metal[g] & (px["shade"] > 0.975) & (tone == T - 1) & ~dark & (np.asarray(extra) >= 0)
        target = np.where(glint, self.skin_groups * T * 2 + g, target)
        return self.skin_index(px, target)


def settle(px, group, offset, line, count, reach=1.6):
    """the icon read on one shape, made calm in the shape's own pixels: a pixel whose group has fewer than three of
    the pixels around it (within `reach`, itself included) takes the group most of them have, the icon's steps of
    light are averaged over them, and a line pixel with no other line pixel beside it is dropped. (Sampling the
    icon pixel by pixel jumps between its colours where the shape's pixels map to points of it far apart.)"""
    n = len(group)
    if n < 4:
        return group, offset, line
    along = px["t"] * px["length"]
    across_ = px["s"] * px["radius"]
    d2 = (along[:, None] - along[None]) ** 2 + (across_[:, None] - across_[None]) ** 2
    near = d2 <= reach * reach
    votes = np.stack([(near & (group[None] == k)).sum(1) for k in range(count)], 1)
    own = votes[np.arange(n), group]
    best = votes.argmax(1)
    group = np.where((own < 3) & (votes[np.arange(n), best] >= 3), best, group)
    same = near & (group[None] == group[:, None])
    offset = np.round((same * offset[None]).sum(1) / np.maximum(1, same.sum(1)))
    line = line & ((near & line[None]).sum(1) >= 2)
    return group, offset, line


def find_emblem(item, most=7):
    """the motif in the middle of an armour's sprite (a skull, a soul, a gem, a crest) as a small picture of its
    own, at most `most` pixels a side: each pixel (group, tone) of the skin ramp; None when the middle is plain.
    The motif is what of the icon's middle is of another group than the armour around it and stands out from it,
    its holes (a skull's eyes) filled in"""
    from scipy import ndimage
    tex = item.full
    alpha = tex.alpha
    hgt, wid = alpha.shape
    if alpha.sum() < 60:
        return None
    group = nearest_group(tex.filled, item.centres)
    group = clean_groups(group, alpha, len(item.centres))
    counts = np.bincount(group[alpha], minlength=len(item.centres))
    main = int(counts.argmax())
    yy, xx = np.mgrid[0:hgt, 0:wid]
    ys, xs = np.nonzero(alpha)
    cx = (xs.min() + xs.max()) / 2
    window = alpha & (np.abs(xx - cx) < wid * 0.24) & (yy > hgt * 0.12) & (yy < hgt * 0.68)
    values = luma(tex.filled)
    main_luma = float(np.median(values[alpha & (group == main)]))
    other = window & (group != main) & (np.abs(values - main_luma) > 30)
    if other.sum() < 8:
        return None
    parts, n = ndimage.label(other, structure=np.ones((3, 3)))
    best, best_score = None, 0.0
    for k in range(1, n + 1):
        comp = parts == k
        size = comp.sum()
        if size < 6:
            continue
        cy_, cx_ = np.argwhere(comp).mean(0)
        score = size / (1 + abs(cx_ - cx) / wid * 4 + abs(cy_ - hgt * 0.38) / hgt * 3)
        if score > best_score:
            best, best_score = comp, score
    if best is None or best.sum() > 0.55 * window.sum():
        return None
    ys, xs = np.nonzero(best)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    bh, bw = y1 - y0, x1 - x0
    if best.sum() < 0.3 * bh * bw or min(bh, bw) < 4:
        return None  # a scatter of specks, a thin line: no motif to draw
    # the motif's own group (most of its pixels) and the armour's darkest, for a motif of two colours: drawn
    # small, a picture of the icon's own pixels is a blur; a shape in one colour on a dark ground reads
    motif = int(np.bincount(group[best]).argmax())
    T = item.TONES
    if words(item.name, "skull", "skeleton", "underworld", "lich", "death", "bone"):
        mids = luma(item.skin_ramps[:, T // 2])
        motif, main = int(np.argmax(mids)), int(np.argmin(mids))  # bone white, the dark of the eyes
        mask = np.array([[0, 1, 1, 1, 1, 1, 0],
                         [1, 1, 1, 1, 1, 1, 1],
                         [1, 2, 2, 1, 2, 2, 1],
                         [1, 2, 2, 1, 2, 2, 1],
                         [1, 1, 1, 2, 1, 1, 1],
                         [0, 1, 2, 1, 2, 1, 0]])
        bright = np.array([[0, 3, 4, 4, 4, 3, 0],
                           [3, 4, 4, 4, 4, 3, 2],
                           [3, 0, 0, 4, 0, 0, 2],
                           [3, 0, 0, 3, 0, 0, 2],
                           [2, 3, 3, 0, 3, 2, 2],
                           [0, 2, 0, 2, 0, 2, 0]])
        grp = np.where(mask == 1, motif, np.where(mask == 2, main, -1))
        tone = np.where(mask == 1, np.where(bright >= 3, T - 1, T - 2), 0)
        return {"group": grp, "tone": tone, "dark": mask == 2, "fixed": True, "white": (mask == 1) & (bright >= 4)}
    most = 5
    f = min(1.0, most / float(max(bh, bw)))
    th, tw = max(3, int(round(bh * f))), max(3, int(round(bw * f)))
    share = np.zeros((th, tw))
    light = np.zeros((th, tw))
    for i in range(th):
        a0, a1 = y0 + int(i * bh / th), y0 + max(int(i * bh / th) + 1, int(round((i + 1) * bh / th)))
        for j in range(tw):
            b0, b1 = x0 + int(j * bw / tw), x0 + max(int(j * bw / tw) + 1, int(round((j + 1) * bw / tw)))
            cell = best[a0:a1, b0:b1]
            share[i, j] = cell.mean()
            light[i, j] = luma(tex.filled[a0:a1, b0:b1][cell]).mean() if cell.any() else 0
    on = share >= 0.4
    if on.sum() < 4 or ndimage.label(on)[1] > 2:
        return None  # nothing, or a scatter (lava, a mosaic): the armour's own pixels show it better
    motif_l = float(np.median(luma(tex.filled[best])))
    hm, sm, _ = hsv_of(tex.filled[best])
    hb, sb, _ = hsv_of(tex.filled[alpha & (group == main)])
    if abs(motif_l - main_luma) < 45 and abs(float(np.median(sm)) - float(np.median(sb))) < 0.25:
        return None  # a motif barely apart from the armour
    ramp_l = luma(item.skin_ramps[motif])
    tone = np.zeros((th, tw), int)
    tone[on] = [int(np.argmin(np.abs(ramp_l - l))) for l in light[on]]
    tone[on] = np.clip(tone[on], 1, T - 1)
    grp = np.where(on, motif, -1)
    # a dark ring around the motif, inside its box: it stands out of the armour as the icon's does
    from scipy import ndimage as _nd
    ring = _nd.binary_dilation(on) & ~on
    grp = np.where(ring, main, grp)
    # a motif of the armour's own material (a gold plate's brown shade around its gem) is no motif of its own
    shade = item.skin_family[motif] == item.skin_family[main]
    return {"group": grp, "tone": tone, "shade": bool(shade)}


GEM = np.array([[4, 3],
                [3, 2]])  # a gem's facets as Tibia lights them (the upper left lit), its tone in each cell


def find_gem(item):
    """a gem set in the middle of an armour's sprite (a red stone on a gold plate), which at the body's size falls
    into the plate's colour groups: a blob of vivid pixels of a hue far from the armour's, near the middle of its
    upper half. Returns its ramp and its stamp (a cut stone of two by two, its shadow below it) or None"""
    from scipy import ndimage
    tex = item.full
    alpha = tex.alpha
    hgt, wid = alpha.shape
    if alpha.sum() < 60:
        return None
    h, sat, val = hsv_of(tex.filled)
    hue = float(np.median(h[alpha]))
    away = np.abs(((h - hue) + 0.5) % 1.0 - 0.5)
    yy, xx = np.mgrid[0:hgt, 0:wid]
    ys, xs = np.nonzero(alpha)
    cx = (xs.min() + xs.max()) / 2
    window = alpha & (np.abs(xx - cx) < wid * 0.2) & (yy > ys.min() + 0.15 * (ys.max() - ys.min())) & \
        (yy < ys.min() + 0.7 * (ys.max() - ys.min()))
    vivid = window & (sat > 0.5) & (val > 0.35) & (away > 0.055)
    parts, n = ndimage.label(vivid, structure=np.ones((3, 3)))
    best, best_score = None, 0.0
    for k in range(1, n + 1):
        comp = parts == k
        size = int(comp.sum())
        if size < 5 or size > 0.15 * window.sum():
            continue
        cys, cxs = np.nonzero(comp)
        bh, bw = np.ptp(cys) + 1, np.ptp(cxs) + 1
        if size < 0.35 * bh * bw or max(bh, bw) > 2.2 * min(bh, bw):
            continue  # a streak of lava, a line of glow: no stone
        cy_, cx_ = np.argwhere(comp).mean(0)
        score = size / (1 + abs(cx_ - cx) / wid * 6)
        if score > best_score:
            best, best_score = comp, score
    if best is None:
        return None
    stone = tex.filled[best].astype(float)
    hs, ss, vs = hsv_of(stone)
    vivid = ss * vs
    rich = vivid >= np.quantile(vivid, 0.7)
    core = np.median(stone[rich], 0)  # its most vivid pixels: the stone's own colour, the others its facets
    ramp = np.array([core * 0.4, core * 0.7, core * 0.85, core, core + (255 - core) * 0.35])
    g = item.skin_groups  # the gem's ramp comes after the groups'
    main = int(np.bincount(item.skin_group[item.tex.alpha], minlength=item.skin_groups).argmax())
    on = GEM >= 0
    grp = np.where(on, g, -1)
    # the setting: the plate's darkest along the stone's lower right, where it casts its shadow
    shadow = np.array([[0, 0, 1], [0, 0, 1], [1, 1, 0]], bool)
    grp = np.pad(grp, ((0, 1), (0, 1)), constant_values=-1)
    tone = np.pad(np.where(on, GEM, 0), ((0, 1), (0, 1)))
    grp = np.where(shadow & (grp < 0), main, grp)
    return ramp, {"group": grp, "tone": tone, "dark": shadow & (tone == 0), "fixed": True}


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

    structure = True  # plate lines over the icon's pixels: bands across the belly, a ridge, pauldron rims

    def extras(self, joints, radii, way):
        self.frame_joints, self.frame_radii = joints, radii  # for the emblem's place (paint follows, same frame)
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

    def torso_xy(self, px):
        """the screen pixel of each torso pixel (the torso's shell from the neck to the pelvis)"""
        j, r = self.frame_joints, self.frame_radii
        neck, pelvis = joint(j, "neck"), joint(j, "pelvis")
        thick, t0, t1 = self.shells.get("torso", (0.6, 0, 1))
        a, b = neck + (pelvis - neck) * t0, neck + (pelvis - neck) * t1
        ab = b - a
        unit = ab / max(1e-6, np.linalg.norm(ab))
        perp = np.array([-unit[1], unit[0]])
        ra = r["chest"] + (r["waist"] - r["chest"]) * t0 + thick
        rb = r["chest"] + (r["waist"] - r["chest"]) * t1 + thick
        t = px["t"]
        radius = ra + (rb - ra) * t
        p = a[None] + t[:, None] * ab[None] + (px["s"] * radius)[:, None] * perp[None]
        return np.round(p[:, 0] - 0.5).astype(int), np.round(p[:, 1] - 0.5).astype(int)

    def emblem_at(self, px):
        """the emblem on the chest facing the viewer (south, east): for each torso pixel, (group, tone) or -1"""
        stamp = self.stamp
        n = len(px["t"])
        if stamp is None or px["way"] not in (1, 2) or not hasattr(self, "frame_joints"):
            return np.full(n, -1), np.zeros(n, int)
        j = self.frame_joints
        neck, pelvis = joint(j, "neck"), joint(j, "pelvis")
        centre = neck + (pelvis - neck) * self.emblem_height
        # facing east the chest's front is to the right of the spine on the screen
        centre = centre + (np.array([1.0, 0.0]) if px["way"] == 1 else np.array([0.5, 0.5]))
        h, w = stamp["group"].shape
        x0, y0 = int(round(centre[0] - w / 2)), int(round(centre[1] - h / 2))
        x, y = self.torso_xy(px)
        i, k = y - y0, x - x0
        ok = (i >= 0) & (i < h) & (k >= 0) & (k < w)
        g = np.full(n, -1)
        tone = np.zeros(n, int)
        g[ok] = stamp["group"][i[ok], k[ok]]
        tone[ok] = stamp["tone"][i[ok], k[ok]]
        return g, tone

    emblem_height = 0.36

    def stamp_mask(self, px, key):
        """which torso pixels fall on the emblem's cells marked `key` (the same placement as emblem_at)"""
        stamp = self.stamp
        if stamp is None or key not in stamp:
            return np.zeros(len(px["t"]), bool)
        saved = stamp["group"]
        stamp["group"] = np.where(stamp[key], 1, -1)
        g, _ = self.emblem_at(px)
        stamp["group"] = saved
        return g == 1

    def stamp_dark(self, px):
        """which torso pixels the emblem draws darkened (a skull's eyes)"""
        return self.stamp_mask(px, "dark").astype(int)

    def paint(self, name, px):
        if name.startswith("spike"):
            return "spike", 1.6 - 1.6 * px["t"]
        t = px["t"]
        if name.startswith("pauldron"):
            left = name.endswith("l")
            n = px["normal"]
            v = self.shape.v(0.12 + n[:, 1] * 0.1)
            u = self.shape.side(v, left, 0.12) + n[:, 0] * 0.1
            rim = px["edge"] > 0.8
            return self.skin(px, u, v, light=1 if self.royal else 0,
                             extra=np.where(rim, -1, np.where(px["edge"] < 0.4, 1, 0)) if self.structure else 0,
                             line=rim if self.structure else None)
        if name == "torso":
            u, v = self.chest_uv(px)
            extra, line = 0, None
            if self.structure:
                band = across(px, (px["length"] * 0.55, px["length"] * 0.72), bulge=0.9, width=0.8)
                ridge = lengthwise(px, 0.0, 0.5) & (t < 0.45) & px["front"]
                extra = np.where(band, -1, np.where(ridge, 1, 0))
                line = band
            # a robe's back is its cloth and the trims along its edges; what is in the middle of its icon is its front
            ramp, shift = self.skin(px, u, v, extra=extra, line=line, back=self.cloth and not px["front"])
            g, tone = self.emblem_at(px)
            if (g >= 0).any():
                T = self.TONES
                lit = 0 if self.stamp.get("fixed") else np.clip(np.round((px["shade"] - 0.5) * 1.2), -1, 1)
                target = 2 * (g * T + np.clip(tone + lit, 0, T - 1).astype(int)) + 1 - self.stamp_dark(px)
                if "white" in self.stamp:  # the bone's lightest, past the ramp (the glint's entry)
                    target = np.where(self.stamp_mask(px, "white"), self.skin_groups * T * 2 + g, target)
                _, emb = self.skin_index(px, target)
                shift = np.where(g >= 0, emb, shift)
            return ramp, shift
        if "arm" in name:
            u, v = self.arm_uv(name, px)
            if self.structure:
                ring = across(px, ((0.8,) if "forearm" in name else (px["length"] * 0.6,)), bulge=0.3, width=0.8)
                return self.skin(px, u, v, extra=np.where(ring, -1, 0), line=ring)
            return self.skin(px, u, v)
        return self.skin(px, 0.5 + px["s"] * 0.2, 0.5 + px["t"] * 0.2)


class Plate(SkinnedArmour):
    archetype = "plate"


class Scale(SkinnedArmour):
    archetype = "scale"


class Chain(SkinnedArmour):
    archetype = "chain"


class Leather(SkinnedArmour):
    """a jerkin: no pauldrons, the sleeves to the elbows. Leather, hide and fur are tan and brown as skin is, smooth
    and without the folds or the plate lines that tell cloth and metal from it: kept farther from the skin"""
    archetype = "leather"
    SKIN_NEAR = 14.0
    structure = False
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
        self.frame_joints, self.frame_radii = joints, radii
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
    cloth = True
    pauldrons = False
    structure = False
    long = 0.82
    shells = {"torso": (0.6, 0, 1), "l_upper_arm": (0.55, 0, 1), "r_upper_arm": (0.55, 0, 1),
              "l_forearm": (0.6, 0, 1), "r_forearm": (0.6, 0, 1)}
    chest = (None, 0.3, 0.0, 0.48)
    skirt = (None, 0.42, 0.48, 1.0)
    anchored = True  # the skirt's pattern printed on the body (skirt_place), not stretched over the moving skirt

    def skirt_stroke(self, joints, radii, way):
        """the skirt: from the pelvis toward the ankles (over the knees astride a mount), its radius at both ends"""
        pelvis = joint(joints, "pelvis")
        ankles = (joint(joints, "l_ankle") + joint(joints, "r_ankle")) / 2
        apart = np.linalg.norm(joint(joints, "l_ankle") - joint(joints, "r_ankle"))
        start_r = radii["hip"] * 1.35
        if riding(joints, way):
            # astride a mount the skirt lies over the thighs and falls over the knees down the mount's flanks, no
            # further: toward the ankles it would hang between the legs, through the mount
            knees = (joint(joints, "l_knee") + joint(joints, "r_knee")) / 2
            end = pelvis + (knees - pelvis) * (0.9 + 0.5 * self.long)
            end_r = start_r + 0.8 + np.linalg.norm(joint(joints, "l_knee") - joint(joints, "r_knee")) * 0.3
        else:
            end = pelvis + (ankles - pelvis) * self.long
            end_r = start_r + 0.6 + apart * 0.42 * self.long
        return pelvis, end, start_r, end_r

    def extras(self, joints, radii, way):
        self.frame_joints, self.frame_radii = joints, radii
        stroke = self.skirt_stroke(joints, radii, way)
        # the cloth's pattern is printed on the body, not on the moving skirt: its place is read in the standing
        # frame's skirt hung from this frame's pelvis (on foot or mounted, as this frame is)
        standing = standing_frames().get((way, riding(joints, way)), joints)
        self.skirt_now, self.skirt_rest = stroke, self.skirt_stroke(standing, radii, way)
        return [(NEAR[way] + "_foot", ("skirt", LEGS, "stroke", stroke))]

    def skirt_place(self, px):
        """for each skirt pixel, how far down the standing skirt it is (0 the waist, 1 the hem, its round end
        included) and where across it (-1 to 1), from its place on the screen: the same cloth stays at the same
        place on the body however the legs swing the hem"""
        a, b, ra, rb = self.skirt_now
        t = np.clip(px["t"], 0, 1)
        point = a[None] + t[:, None] * (b - a)[None] + px["normal"][:, :2] * (ra + (rb - ra) * t)[:, None]
        a0, b0, ra0, rb0 = self.skirt_rest
        length = max(1e-6, float(np.linalg.norm(b0 - a0)))
        unit = (b0 - a0) / length
        perp = np.array([-unit[1], unit[0]])
        d = point - a[None]
        along, side = d @ unit, d @ perp
        # past the hem's line, in the skirt's round end, as skirt_progress measures it: the distance from the end
        cap = (ra0 + rb0) / 2 * 1.15
        rim = np.linalg.norm(d - unit[None] * length, axis=1) / max(rb0, 1e-6)
        reach = np.where(along > length, length + rim * cap, along)
        down = np.clip(reach / (length + cap), 0, 1)
        radius = ra0 + (rb0 - ra0) * np.clip(along / length, 0, 1)
        return down, np.clip(side / np.maximum(radius, 1e-6), -1, 1)

    def arm_uv(self, name, px):
        left = name.startswith("l")
        f = (0.3 + px["t"] * 0.3) if "forearm" in name else (0.05 + px["t"] * 0.25)
        v = self.shape.v(f)
        return self.shape.side(v, left, 0.04 + 0.03 * (px["s"] + 1)), v

    def paint(self, name, px):
        if name == "skirt":
            _, cap, f0, f1 = self.skirt
            down, side = self.skirt_place(px) if self.anchored else (skirt_progress(px), px["s"])
            v = self.shape.v(f0 + down * (f1 - f0))
            return self.skin(px, self.shape.across(v, side if px["way"] in (1, 2) else -side, cap), v,
                             back=not px["front"])
        return SkinnedArmour.paint(self, name, px)

    def covers(self, name, t):
        # what the skirt hides of the legs: the thighs (to the middle for a coat); the shins show below it
        if name in ("l_thigh", "r_thigh"):
            return t < 0.85 if self.long > 0.6 else t < 0.4
        if name == "hips":
            return np.ones_like(t, dtype=bool)
        return PlateArmor.covers(self, name, t)


def skirt_progress(px):
    """how far down a skirt each pixel is, 0 at the waist to 1 at the hem, its round end included: in the end's
    cap t is 1 everywhere, which gave the whole cap the icon's last row (a girl's dress's blue hem, a blob)"""
    length, radius = px["length"], px["radius"] * 1.15
    cap = px["t"] >= 0.999
    return np.where(cap, (length + px["edge"] * radius) / (length + radius), px["t"] * length / (length + radius))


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
        self.frame_joints, self.frame_radii = joints, radii
        return []

    def covers(self, name, t):
        return PlateArmor.covers(self, name, t)


_STANDING = {}
LEG_JOINTS = ("l_knee", "r_knee", "l_ankle", "r_ankle", "pelvis")


def legs_shape(joints):
    """where the legs' joints are from the neck: what tells a rider's frame from a walker's"""
    neck = joint(joints, "neck")
    return np.concatenate([joint(joints, n) - neck for n in LEG_JOINTS])


def standing_frames():
    """each way's standing frames, on foot and mounted, of the fitted body (tibia-body.json beside this module):
    {(way, mounted): joints}"""
    if not _STANDING:
        import os
        from fit_body import load
        try:
            _, frames = load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tibia-body.json"))
        except (OSError, ValueError, KeyError):
            return _STANDING
        for way in range(4):
            for mounted in (False, True):
                if (way, False, 0, mounted) in frames:
                    _STANDING[(way, mounted)] = frames[(way, False, 0, mounted)]
    return _STANDING


def riding(joints, way):
    """is this frame a mounted one: its legs nearer the way's mounted standing frame than its standing one (all 72
    frames of the fitted body are told apart so, by 2.7 pixels at least)"""
    frames = standing_frames()
    if (way, True) not in frames or (way, False) not in frames:
        return False
    legs = legs_shape(joints)
    return bool(np.linalg.norm(legs - legs_shape(frames[(way, True)])) <
                np.linalg.norm(legs - legs_shape(frames[(way, False)])))


def hanging_end(joints, way, sway=0.3):
    """the point a cape hangs toward (its wearer's ankles), steadied: the standing frame's drop below the neck (on
    foot or mounted, whichever this frame's legs are nearer) and only `sway` of the walk's own swing, so that a
    cape does not swing with every step, as the official capes do not"""
    neck = joint(joints, "neck")
    ankles = lambda j: (joint(j, "l_ankle") + joint(j, "r_ankle")) / 2 - joint(j, "neck")
    actual = ankles(joints)
    standing = standing_frames().get((way, riding(joints, way)))
    if standing is None:
        return neck + actual
    drop = ankles(standing)
    return neck + drop + sway * (actual - drop)


def cape_beyond(px):
    """how far past the cape's lower end each pixel is, in pixels (0 above it): the stroke's round end, cut into a
    hem"""
    radius = px["size"][1] * 1.15 if "size" in px else px["radius"] * 1.15
    end = px["t"] >= 0.999
    return np.where(end, np.sqrt(np.clip(px["edge"] ** 2 - px["s"] ** 2, 0, None)) * radius, 0.0)


def cape_folds(px, folds_from=0.18):
    """a cape's cloth as the official capes draw it: folds hanging down it (each lit on its left, in shadow on its
    right, wider and deeper toward the hem, none over the shoulders), its left edge lit and its right in shade,
    and a dark hem whose line rises and falls with the folds. Returns the tone to add and the hem's line"""
    t = np.clip(px["t"], 0, 1)
    width = 2 * px["radius"]
    count = max(2, int(round(width / 3.2)))
    f = (px["s"] + 1) / 2 * count
    phase = f % 1.0
    depth = np.clip((t - folds_from) / 0.35, 0, 1)
    fold = np.where(phase < 0.3, 1.0, np.where(phase < 0.62, 0.0, -1.0)) * depth
    side = np.where(px["s"] < -0.78, 0.6, np.where(px["s"] > 0.8, -0.8, 0.0))
    beyond = cape_beyond(px)
    tip = phase < 0.62  # a fold's ridge hangs a pixel lower than the hollow beside it
    hem = (beyond > 0.2) | ((px["t"] * px["length"] > px["length"] - 0.8) & ~tip)
    return fold + side, hem


def cape_keep(px):
    """the cape's round lower end cut into a hem: a pixel past the end only under a fold's ridge"""
    width = 2 * px["size"][1]
    count = max(2, int(round(width / 3.2)))
    phase = ((px["s"] + 1) / 2 * count) % 1.0
    beyond = cape_beyond(px)
    return beyond < np.where(phase < 0.62, 1.4, 0.5)


class Cape(SkinnedArmour):
    """a cape or a cloak hanging from the shoulders down the back: the whole icon on it, over the body when its back
    is to the viewer (facing north or west), behind it otherwise, only its sides showing; a collar over the
    shoulders"""
    archetype = "cape"
    cloth = True
    pauldrons = False
    structure = False
    shells = {"torso": (0.55, 0, 0.3), "l_upper_arm": (0.6, 0, 0.5), "r_upper_arm": (0.6, 0, 0.5)}
    long = 0.8

    def __init__(self, sprites, entry, pal):
        self.fur = words(entry["name"], "fur", "mammoth", "bear", "swan", "feather")
        SkinnedArmour.__init__(self, sprites, entry, pal)

    def extras(self, joints, radii, way):
        self.frame_joints, self.frame_radii = joints, radii
        neck = joint(joints, "neck")
        ankles = hanging_end(joints, way)
        back = {2: np.array([-0.6, -0.6]), 1: np.array([-1.0, 0.0]), 0: np.array([0.5, 0.5]), 3: np.array([0.9, 0.0])}[way]
        top = neck + (ankles - neck) * 0.08 + back * 0.6
        bottom = neck + (ankles - neck) * self.long + back * 1.2
        # wider than the body below the shoulders, so that facing south or east its sides show past the figure
        cape = ("cape", TORSO, "stroke", (top, bottom, radii["chest"] * 1.25, radii["chest"] * 1.75))
        far = "l" if NEAR[way] == "r" else "r"
        out = [((far + "_hand") if way in (1, 2) else "torso", cape)]
        if self.fur:
            l, r = joint(joints, "l_shoulder"), joint(joints, "r_shoulder")
            out.append(("torso", ("fur_collar", TORSO, "stroke", (toward(neck, l, 0.95), toward(neck, r, 0.95), 1.9, 1.9))))
        return out

    def keep(self, name, px):
        if name == "cape":
            keep = cape_keep(px)
            if self.fur:  # a ragged hem
                keep &= tufts(px, 1.2) | (px["t"] < 0.999)
            return keep
        if name != "fur_collar":
            return None
        tuft = (np.floor(px["t"] * px["size"][0] * 1.2) % 2 == 0)
        return (px["edge"] < 0.8) | tuft

    def paint(self, name, px):
        if name == "cape":
            s = mirror(px, px["way"])
            behind = 0 if px["way"] in (0, 3) else -1
            v = self.shape.v(0.04 + np.clip(px["t"], 0, 1) * 0.94)
            extra, hem = cape_folds(px)
            if self.fur:  # fur, feathers: rows of tufts, each lit at its root and dark at its tip, not folds
                rows = px["t"] * px["length"] / 1.7
                column = np.floor((px["s"] + 1) * px["radius"] / 1.5)
                rows = rows + 0.5 * (column % 2)
                tip = (rows % 1.0) > 0.62
                extra = np.where(tip, -1.0, np.where((rows % 1.0) < 0.3, 1.0, 0.0)) + np.clip(extra, -1, 0) * 0.5
            return self.skin(px, self.shape.across(v, s, 0.5), v, light=behind, extra=np.round(extra), line=hem,
                             back=True)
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
        self.frame_joints, self.frame_radii = joints, radii
        out = Plate.extras(self, joints, radii, way)
        neck = joint(joints, "neck")
        ankles = hanging_end(joints, way)
        back = {2: np.array([-0.6, -0.6]), 1: np.array([-1.0, 0.0]), 0: np.array([0.5, 0.5]), 3: np.array([0.9, 0.0])}[way]
        cape = ("cape", TORSO, "stroke", (neck + back * 0.6, neck + (ankles - neck) * 0.68 + back * 1.2,
                                          radii["chest"] * 0.95, radii["chest"] * 1.2))
        far = "l" if NEAR[way] == "r" else "r"
        out.append(((far + "_hand") if way in (1, 2) else "torso", cape))
        return out

    def keep(self, name, px):
        return cape_keep(px) if name == "cape" else None

    def paint(self, name, px):
        if name == "cape":
            s = mirror(px, px["way"])
            u = np.where(s < 0, 0.04 + (s + 1) * 0.08, 0.96 - (1 - s) * 0.08)
            extra, hem = cape_folds(px)
            return self.skin(px, u, 0.3 + np.clip(px["t"], 0, 1) * 0.65, extra=np.round(extra), line=hem)
        return Plate.paint(self, name, px)


class Harness(SkinnedArmour):
    """straps of leather crossing the chest and a belt, the body seen between them"""
    archetype = "harness"
    crumbs = 6  # a strap's bit between a swinging hand and the chest (paperdoll.draw_item drops such pieces)
    SKIN_NEAR = 14.0
    pauldrons = False
    structure = False
    shells = {"torso": (0.5, 0, 1)}

    def keep(self, name, px):
        if name != "torso":
            return None
        # two to three pixels wide: draw_item darkens a strap's pixels along the skin, and a narrower one was only that
        # dark line; no collar (around the neck it was a dark lump under the chin and on the nape)
        down = px["t"] * px["size"][0]
        across_ = px["s"] * px["size"][1]
        cross = down - px["size"][0] * 0.34  # the straps cross on the breastbone
        strap = (np.abs(across_ - cross * 1.1) < 1.0) | (np.abs(across_ + cross * 1.1) < 1.0)
        belt = np.abs(px["t"] - 0.86) * px["size"][0] < 1.3
        # (not in the torso's round ends, whose pixels all have |s| 1: they filled the belly with strap)
        return ((strap & (down > 0.6)) | belt) & (px["t"] > 0.001) & (px["t"] < 0.999)

    def covers(self, name, t):
        return np.zeros_like(t, dtype=bool)


class Bracers(SkinnedArmour):
    """bracers: the forearms only, each half of the icon on one"""
    archetype = "bracers"
    SKIN_NEAR = 14.0
    pauldrons = False
    structure = False
    shells = {"l_forearm": (0.95, 0.05, 1), "r_forearm": (0.95, 0.05, 1)}

    def arm_uv(self, name, px):
        left = name.startswith("l")
        return (0.25 if left else 0.75) + px["s"] * 0.2, 0.1 + px["t"] * 0.8

    def paint(self, name, px):
        if "forearm" in name:
            u, v = self.arm_uv(name, px)
            cuff = (px["t"] < 0.18) | (px["t"] > 0.88)  # a rim at both ends: a bracer, not a sleeve
            return self.skin(px, u, v, extra=np.where(cuff, 1, 0), line=None)
        return SkinnedArmour.paint(self, name, px)


class LeatherJerkin(LeatherArmor):
    """the leather armour (3361), drawn by hand in paperdoll.py, in a leather kept apart from the skin
    (skin_guard: its icon's browns are as light as the body's), with its V neck, the laces down its front, its
    side seams and its belt"""
    archetype = "leather (hand made)"

    def colours(self, sprites):
        main = leather_guard(leather_ramp(sprites, self.item_id, 1.0))
        return {"main": main, "dark": shifted(main, 0.6), "buckle": gold_ramp(sprites, 3364)}

    def paint(self, name, px):
        names, shift = LeatherArmor.paint(self, name, px)
        if name == "torso":
            down = px["t"] * px["length"]
            neck = px["front"] & (down < 2.2) & (np.abs(px["s"] * px["radius"]) < 1.6 - down * 0.5)
            names = np.where(neck, "dark", names)
            shift = np.where(neck, -2.0, shift)
        else:  # the sleeves' hem
            names = np.where(px["t"] > 0.82, "dark", names)
        return names, shift


TAKES_HAND_MADE = {3361}


def hue_ramp(sprites, item, lo, hi, least_sat=0.35, guard=True):
    """a ramp of the item sprite's pixels of hue lo..hi (wrapping past 1) and some saturation"""
    from paperdoll import ramp_from
    if lo <= hi:
        pick = lambda h, s, v: (h >= lo) & (h <= hi) & (s >= least_sat)
    else:
        pick = lambda h, s, v: ((h >= lo) | (h <= hi)) & (s >= least_sat)
    ramp = ramp_from(sprites, item, pick)
    return skin_guard(ramp) if guard else ramp


def tufts(px, teeth=1.3):
    """a ragged edge for fur and feathers: the rim of a shape kept every other step along it (around it, for a
    ball, whose t and s say nothing)"""
    if px["size"][0] <= 1.01 and "normal" in px:
        angle = np.arctan2(px["normal"][:, 1], px["normal"][:, 0])
        along = np.floor((angle + np.pi) / (2 * np.pi) * px["size"][1] * 2.2 * teeth)
    else:
        along = np.floor(px["t"] * px["size"][0] * teeth + px["s"] * 1.7)
    return (px["edge"] < 0.78) | (along % 2 == 0)


def spots(px, every=4):
    """a scatter of spots over a shape (a leopard's fur): on the shape's own grid, or on its face for a ball"""
    if px["size"][0] <= 1.01:
        a = np.floor(px["normal"][:, 0] * px["size"][1] + 0.5)
        b = np.floor(px["normal"][:, 1] * px["size"][1] + 0.5)
    else:
        a = np.floor(px["t"] * px["size"][0])
        b = np.floor((px["s"] + 1) * px["size"][1] * 0.9)
    return ((a + 2 * b) % every == 0) & (px["edge"] < 0.85)


class LeopardArmour(Plate):
    """a steel breastplate worn with a leopard's fur: fur pauldrons and a fringe of fur below the belt, brown with
    dark spots (the leopard armour, 3404)"""
    archetype = "plate with fur"
    chest = (None, 0.24, 0.12, 0.72)  # the breastplate, above the icon's fringe of fur

    def colours(self, sprites):
        out = Plate.colours(self, sprites)
        fur = hue_ramp(sprites, self.item_id, 0.04, 0.14, 0.3, guard=False)
        out["fur"] = fur
        out["spot"] = shifted(fur, 0.45)
        return out

    def extras(self, joints, radii, way):
        self.frame_joints, self.frame_radii = joints, radii
        out = []
        for side in "lr":
            centre = toward(joint(joints, side + "_shoulder"), joint(joints, side + "_elbow"), 0.22)
            out.append((side + "_upper_arm", ball("pauldron_" + side, centre, 2.7)))
        neck, pelvis = joint(joints, "neck"), joint(joints, "pelvis")
        down = (pelvis - neck) / max(1e-6, np.linalg.norm(pelvis - neck))
        a, b = joint(joints, "l_hip") + down * 0.6, joint(joints, "r_hip") + down * 0.6
        out.append((NEAR[way] + "_foot", ("fringe", LEGS, "stroke", (a, b, radii["hip"] * 0.95, radii["hip"] * 0.95))))
        return out

    def keep(self, name, px):
        if name == "fringe":  # its lower half cut in points
            tooth = np.floor(px["t"] * px["size"][0] * 0.9) % 2 == 0
            return (px["edge"] < 0.55) | ((px["edge"] < 0.95) & tooth)
        return None

    def fur(self, px, light=0.0):
        spot = spots(px, 3)
        ragged = ~tufts(px, 1.0)  # (a ball's rim, every other step around it, darker: tufts of fur)
        return "fur", light + 0.6 - 2.2 * spot - 0.8 * (px["edge"] > 0.88) - 1.0 * ragged

    def paint(self, name, px):
        px = dict(px, size=(px["length"], px["radius"]))
        if name.startswith("pauldron"):
            return self.fur(px, 0.4)
        if name == "fringe":
            return self.fur(px, -0.3)
        return Plate.paint(self, name, px)

    def covers(self, name, t):
        if name == "hips":
            return np.ones_like(t, dtype=bool)
        return Plate.covers(self, name, t)


class FeatherMantle(Leather):
    """a tunic under a mantle of golden feathers over the shoulders and the chest, a golden hem (the native
    armour, 3402): the mantle all around the neck, so it shows from the back too"""
    archetype = "tunic with a feather mantle"
    shells = {"torso": (0.6, 0, 1), "l_upper_arm": (0.6, 0, 0.75), "r_upper_arm": (0.6, 0, 0.75)}

    def colours(self, sprites):
        out = Leather.colours(self, sprites)
        out["gold"] = hue_ramp(sprites, self.item_id, 0.09, 0.19, 0.45, guard=False)
        out["cloth"] = hue_ramp(sprites, self.item_id, 0.5, 0.75, 0.15, guard=False)
        return out

    def extras(self, joints, radii, way):
        self.frame_joints, self.frame_radii = joints, radii
        l, r = joint(joints, "l_shoulder"), joint(joints, "r_shoulder")
        neck = joint(joints, "neck")
        return [("torso", ("mantle", TORSO, "stroke", (toward(neck, l, 1.1), toward(neck, r, 1.1), 2.2, 2.2)))]

    def keep(self, name, px):
        if name == "mantle":
            return tufts(px, 1.0)
        return None

    def feathers(self, rows, along):
        """rows of feathers: each row lighter at its top, its tips dark"""
        tip = (rows % 1.0 > 0.62) & (np.floor(along) % 2 == 0)
        return "gold", 0.7 - 0.9 * (rows % 1.0) - 0.9 * tip

    def paint(self, name, px):
        if name == "mantle":
            return self.feathers(px["edge"] * 2.2, px["t"] * px["length"])
        down = px["t"] * px["length"]
        if name == "torso":
            across_ = (px["s"] + 1) * px["radius"]
            edge = px["length"] * 0.36 + 0.9 * (np.floor(across_) % 2)  # the mantle's lower edge, in points
            mantle = down < edge
            rim = hem(px, 1.0)
            scale = (np.floor(down) + np.floor(across_)) % 2 == 0
            names, shift = self.feathers(down / 1.6, across_)
            return (np.where(mantle | rim, "gold", "cloth"),
                    np.where(mantle, shift, np.where(rim, 0.3, np.where(scale, 0.5, -0.4))))
        if "upper_arm" in name:
            mantle = px["t"] < 0.42
            rim = down > px["length"] * 0.75 - 1.0
            return np.where(mantle | rim, "gold", "cloth"), np.where(mantle, 0.4 - 1.2 * (px["t"] > 0.3), 0.0)
        return "cloth", 0.0


# ------------------------------------------------------------------ choosing

# ------------------------------------------------------------------ armours with motifs of their own

def pick_ramp(sprites, item, hue=None, sat=(0.0, 1.0), val=(0.0, 1.0), quantiles=False):
    """a ramp of the item sprite's pixels of a hue range (lo > hi wraps past red), saturation and value ranges;
    None where the icon has too few of them. With `quantiles` its tones are at the pixels' brightness quantiles
    (quantile_ramp: the body's middle tone is the icon's middle, not the middle of its darkest and lightest)"""
    picture = np.array(icon(sprites, item)).astype(np.float32)
    pixels = picture[picture[..., 3] > 0][:, :3]
    pixels = pixels[luma(pixels) > 24]
    h, sv, v = hsv_of(pixels)
    keep = (sv >= sat[0]) & (sv <= sat[1]) & (v >= val[0]) & (v <= val[1])
    if hue is not None:
        lo, hi = hue
        keep &= ((h >= lo) & (h <= hi)) if lo <= hi else ((h >= lo) | (h <= hi))
    if keep.sum() < 6:
        return None
    return quantile_ramp(pixels[keep]) if quantiles else ramp_of(pixels[keep])


# what the late armours carry that their icon at the body's size loses: glowing orbs on the chest and the
# shoulders, a ring at the collar, a frame of trims, a segmented belly, a skirt of flames, a cape. Each a ramp of
# the icon's own pixels (hue, saturation, value ranges) and the features drawn with it, the same object facing
# every way: what is on the shoulders, the collar, the belt and the skirt shows from behind too, the chest's
# orbs only in front, a line of trim down the spine behind
MOTIFS = {
    8049: {"ramps": {"plate": ((0.94, 0.07), (0.45, 1), (0.2, 0.6)), "trim": ((0.1, 0.18), (0.5, 1), (0.6, 1)),
                     "glow": ((0.0, 0.11), (0.55, 1), (0.62, 1))},
           "pecs": "glow", "pauldron": ("trim", 3.0, "ribs"), "collar": "trim", "spine": "trim", "belt": "trim",
           "skirt": "glow"},  # lavos: gold frame, red-hot chest, a skirt of flames
    8050: {"ramps": {"plate": ((0.5, 0.6), (0.3, 1), (0.2, 0.62)), "trim": ((0.48, 0.62), (0.0, 0.3), (0.85, 1)),
                     "glow": ((0.5, 0.6), (0.25, 0.6), (0.62, 1))},
           "pecs": "glow", "pauldron": ("glow", 3.0, "plate"), "collar": "trim", "spine": "trim", "frame": "trim",
           "belt": "trim"},  # crystalline: ice, two bright crystals on the chest
    8051: {"ramps": {"plate": ((0.6, 0.97), (0.2, 1), (0.25, 0.55)), "trim": ((0.85, 0.98), (0.15, 0.5), (0.6, 1)),
                     "glow": ((0.44, 0.56), (0.35, 1), (0.4, 1))},
           "pecs": "glow", "pauldron": ("trim", 3.2, "plate"), "collar": "trim", "spine": "glow", "belt": "trim",
           "frame": "trim"},  # voltage: a pink flared collar, two cyan sparks on a violet chest
    8052: {"ramps": {"plate": ((0.25, 0.4), (0.3, 1), (0.12, 0.5)), "trim": ((0.17, 0.27), (0.5, 1), (0.6, 1)),
                     "belly": ((0.02, 0.11), (0.6, 1), (0.25, 0.8))},
           "belly": "belly", "pauldron": ("plate", 2.8, "leaf"), "collar": "trim", "spine": "trim",
           "belt": "trim"},  # swamplair: leaves on the shoulders, a brown segmented belly
    8056: {"ramps": {"plate": ((0.42, 0.62), (0.15, 1), (0.1, 0.4)), "trim": (None, (0.0, 0.12), (0.62, 1)),
                     "glow": ((0.5, 0.57), (0.75, 1), (0.35, 1))},
           "pecs": "glow", "pauldron": ("glow", 3.3, "orb"), "collar": "trim", "spine": "trim", "frame": "trim",
           "belt": "trim"},  # oceanborn leviathan: glowing blue orbs on the shoulders and the chest, a silver frame
    8060: {"ramps": {"plate": (None, (0.0, 0.3), (0.1, 0.45)), "mask": ((0.96, 0.04), (0.6, 1), (0.3, 0.9)),
                     "trim": ((0.18, 0.24), (0.5, 1), (0.5, 1)), "glow": ((0.38, 0.5), (0.2, 0.6), (0.3, 0.9)),
                     "cape": ((0.28, 0.38), (0.4, 1), (0.15, 0.7))},
           "pauldron": ("glow", 3.0, "orb"), "collar": "trim", "belt": "trim", "cape": "cape",
           "mask": "mask"},  # master archer's: a green cape, a dark plate with a red mask, grey-green orbs
    8862: {"ramps": {"plate": (None, (0.0, 0.2), (0.5, 1)), "trim": ((0.05, 0.16), (0.45, 1), (0.55, 1))},
           "pauldron": ("plate", 2.8, "leaf"), "collar": "trim", "spine": "trim", "plaque": "trim",
           "belt": "trim"},  # yalahari: silver, wings of gold and white on the shoulders, a golden plaque
    16105: {"ramps": {"plate": ((0.45, 0.6), (0.2, 1), (0.1, 0.5)), "trim": (None, (0.0, 0.2), (0.6, 1)),
                      "belt": ((0.95, 0.04), (0.6, 1), (0.3, 1)), "glow": ((0.1, 0.2), (0.5, 1), (0.5, 1))},
            "pauldron": None, "mantle": "trim", "belt": "belt", "skirt": ("plate", "trim"), "spine": "glow",
            "arms": "plate"},  # gill coat: dark teal, a collar of white fins, a red sash, fins at the hem
}
HEARTS = {"fire": (0.97, 0.11), "earth": (0.18, 0.42), "thunder": (0.76, 0.96), "frost": (0.5, 0.66)}


def motif_spec(entry):
    """the motifs of an armour: MOTIFS by id, or the families drawn alike by name (the fire, earth, thunder and
    frost heart cuirasses and platemails: dark steel with lines of their element's glow); None for the others"""
    if entry["id"] in MOTIFS:
        return MOTIFS[entry["id"]]
    name = entry["name"]
    for element, hue in HEARTS.items():
        if not name.startswith(element + "heart"):
            continue
        ramps = {"plate": (None, (0.0, 0.36), (0.12, 1.0), True), "glow": (hue, (0.45, 1), (0.45, 1))}
        if words(name, "cuirass"):
            return {"ramps": ramps, "pauldron": ("plate", 2.3, "plate"), "stripes": "glow", "spine": "glow"}
        if words(name, "platemail"):
            return {"ramps": ramps, "pauldron": ("plate", 3.4, "rim"), "vee": "glow", "spine": "glow"}
        if words(name, "hauberk"):  # dark mail, its glow a V at the collar
            return {"ramps": ramps, "pauldron": ("plate", 2.4, "plate"), "vee": "glow", "vee_at": 0.2,
                    "mail": True, "spine": "glow"}
    return None


class Motif(Plate):
    """a late armour drawn by its motifs (MOTIFS): its plate in the icon's own ramp with Tibia's plate lines, and
    the features that make it that armour, each in the ramp of its own pixels in the icon"""
    archetype = "plate with motifs"
    TOP = 5  # the ramps' last tone

    def __init__(self, sprites, entry, pal):
        self.spec = motif_spec(entry)
        Plate.__init__(self, sprites, entry, pal)
        self.spiked = False

    def colours(self, sprites):
        out = Plate.colours(self, sprites)
        for key, how in self.spec["ramps"].items():
            ramp = pick_ramp(sprites, self.item_id, *how)
            out[key] = ramp if ramp is not None else np.asarray(self.pal["main"], float)
        return out

    def level(self, px):
        top = self.TOP
        return top / 2 + (px["shade"] * (top + 1) - 0.5 - top / 2) * self.contrast

    def at(self, px, tone):
        """the shift that gives each pixel the absolute tone `tone` of its ramp, whatever its light"""
        return np.asarray(tone, float) - self.level(px)

    def extras(self, joints, radii, way):
        self.frame_joints, self.frame_radii = joints, radii
        out = []
        for side in "lr" if self.spec.get("pauldron") else "":
            ramp, radius, kind = self.spec["pauldron"]
            centre = toward(joint(joints, side + "_shoulder"), joint(joints, side + "_elbow"), 0.15)
            out.append((side + "_upper_arm", ball("pauldron_" + side, centre, radius)))
            if kind == "leaf":
                out += spikes(joints, side, centre, count=2, length=3.4)
        neck, pelvis = joint(joints, "neck"), joint(joints, "pelvis")
        if self.spec.get("mantle"):
            l, r = joint(joints, "l_shoulder"), joint(joints, "r_shoulder")
            out.append(("torso", ("mantle", TORSO, "stroke", (toward(neck, l, 1.15), toward(neck, r, 1.15), 2.3, 2.3))))
        if self.spec.get("skirt"):
            down = (pelvis - neck) / max(1e-6, np.linalg.norm(pelvis - neck))
            a, b = joint(joints, "l_hip") + down * 1.0, joint(joints, "r_hip") + down * 1.0
            out.append((NEAR[way] + "_foot", ("skirt", LEGS, "stroke", (a, b, radii["hip"] + 0.9, radii["hip"] + 0.9))))
        if self.spec.get("cape"):
            ankles = hanging_end(joints, way)
            back = {2: np.array([-0.6, -0.6]), 1: np.array([-1.0, 0.0]), 0: np.array([0.5, 0.5]),
                    3: np.array([0.9, 0.0])}[way]
            cape = ("cape", TORSO, "stroke", (neck + back * 0.6, neck + (ankles - neck) * 0.66 + back * 1.2,
                                              radii["chest"] * 1.0, radii["chest"] * 1.3))
            far = "l" if NEAR[way] == "r" else "r"
            out.insert(0, ((far + "_hand") if way in (1, 2) else "torso", cape))
        return out

    def keep(self, name, px):
        if name == "cape":
            return cape_keep(px)
        if name == "mantle":
            return tufts(px, 1.2)
        if name == "skirt":  # tongues of flame: its lower half cut in points
            tooth = np.floor(px["t"] * px["size"][0] * 0.8) % 2 == 0
            return (px["edge"] < 0.45) | ((px["edge"] < 0.98) & tooth)
        return None

    def chest_point(self, px, along, across_):
        """the screen point `along` (0 neck, 1 pelvis) the chest and `across_` pixels across it, facing the
        viewer: facing east the chest is seen from its side, its front to the right of the spine"""
        j = self.frame_joints
        neck, pelvis = joint(j, "neck"), joint(j, "pelvis")
        axis = (pelvis - neck) / max(1e-6, np.linalg.norm(pelvis - neck))
        perp = np.array([-axis[1], axis[0]])
        centre = neck + (pelvis - neck) * along
        if px["way"] == 1:
            return centre + np.array([1.4, 0.0]) + perp * across_ * 0.45
        return centre + np.array([0.4, 0.4]) + perp * across_

    def orbs(self, px, places, radius):
        """which torso pixels fall in round orbs at `places` ((along, across) each), and their light: 2 on the
        upper left of each, 1 its middle, 0 its lower right, -1 its rim"""
        x, y = self.torso_xy(px)
        inside = np.zeros(len(x), bool)
        light = np.zeros(len(x))
        for along, across_ in places:
            c = self.chest_point(px, along, across_)
            dx, dy = x + 0.5 - c[0], y + 0.5 - c[1]
            d = np.hypot(dx, dy)
            mine = d <= radius
            towards = -(dx + dy) / np.sqrt(2) / max(radius, 1e-6)  # +1 at the upper left
            value = np.where(d > radius - 0.75, -1, np.where(towards > 0.35, 2, np.where(towards < -0.3, 0, 1)))
            light = np.where(mine & ~inside, value, light)
            inside |= mine
        return inside, light

    def paint(self, name, px):
        spec = self.spec
        t = px["t"]
        down = t * px["length"]
        front = px["front"]
        if name.startswith("spike"):  # leaves on the shoulders
            return "trim", 1.2 - 1.8 * t
        if name == "mantle":  # fins, rows of them, light on dark
            fin = np.floor(t * px["length"] * 1.2) % 2 == 0
            return np.where(fin, spec["mantle"], "plate"), np.where(fin, 0.8 - 0.8 * px["edge"], -0.6)
        if name.startswith("pauldron"):
            ramp, _, kind = spec["pauldron"]
            n = px["normal"]
            towards = -(n[:, 0] + n[:, 1]) / np.sqrt(2)
            if kind == "rim":  # a plate with its element's glow along its rim
                rim = (px["edge"] > 0.5) & (px["edge"] <= 0.84) & (towards < 0.25)  # its lower, outer arc
                return np.where(rim, "glow", ramp), np.where(rim, self.at(px, 4), np.where(px["edge"] > 0.82, -1.2, 0.4))
            if kind == "orb":
                tone = np.where(px["edge"] > 0.86, 1, np.where(towards > 0.45, 5, np.where(towards > 0.0, 4, 3)))
                return ramp, self.at(px, tone)
            if kind == "ribs":
                rib = np.floor((n[:, 0] - n[:, 1]) * 2.2) % 2 == 0
                return ramp, np.where(rib, 0.3, -1.0) - 1.2 * (px["edge"] > 0.88)
            return ramp, 0.4 - 1.4 * (px["edge"] > 0.85) + 0.8 * (px["edge"] < 0.35)
        if name == "skirt":  # flames, fins: tongues of the tip's ramp licking down from the skirt's
            ramp, tip = spec["skirt"] if isinstance(spec["skirt"], tuple) else (spec["skirt"], "trim")
            tongue = np.floor(t * px["length"] * 0.8) % 2 == 0
            return np.where(tongue & (px["edge"] > 0.5), tip, ramp), np.where(px["edge"] < 0.5, 0.6, -0.2)
        if name == "cape":
            extra, hem = cape_folds(px)
            return "cape", extra - 1.4 * hem
        if name == "torso":
            names = np.full(len(t), "plate", dtype=object)
            shift = np.zeros(len(t))
            trims = np.zeros(len(t), bool)  # raised trims, embossed after (lit on their upper left)
            glows = np.zeros(len(t), bool)  # lines of glow, set in the plate after
            hot = np.zeros(len(t), bool)
            # the plate's lines: a band across the belly, a ridge down the chest
            band = across(px, (px["length"] * 0.62,), bulge=0.9, width=0.7)
            shift = np.where(band, -1.6, shift)
            ridge = lengthwise(px, 0.0, 0.5) & (t < 0.5) & front
            shift = np.where(ridge, 0.8, shift)
            if spec.get("belly") and front:  # a segmented belly down the middle, narrowing to the belt
                mid = (np.abs(px["s"] * px["radius"]) < 2.8 - 1.4 * t) & (t > 0.2)
                seg = np.floor(down / 1.3) % 2 == 0
                names = np.where(mid, spec["belly"], names)
                shift = np.where(mid, np.where(seg, 0.6, -1.2), shift)
            if spec.get("frame") and front:  # trims down the chest's sides
                side = (np.abs(np.abs(px["s"]) - 0.72) < 0.14) & (t > 0.15) & (t < 0.85)
                names = np.where(side, spec["frame"], names)
                shift = np.where(side, 0.0, shift)
                trims |= side
            if spec.get("mail"):  # rings of mail, rows of them as Tibia draws mail: lit links over a dark row
                shift = shift + self.mail(px, "torso")
            if spec.get("stripes") and front:  # two slits of glow down the chest, beside its ridge
                lines = (np.abs(np.abs(px["s"] * px["radius"]) - 1.7) < 0.5) & (t > 0.14) & (t < 0.78)
                names = np.where(lines, spec["stripes"], names)
                glows |= lines
                hot |= lines & (t > 0.25) & (t < 0.55)
                ridge = lengthwise(px, 0.0, 0.6) & (t < 0.85) & front
                shift = np.where(ridge & ~lines, 1.0, shift)
            if spec.get("vee") and front:  # a V of glow across the chest
                at = spec.get("vee_at", 0.5)
                vee = np.abs(down - (px["length"] * at + np.abs(px["s"]) * px["radius"] * 0.45)) < 0.6
                if spec.get("vee_at", 0.5) < 0.3:  # under the collar: two slits, not a line across
                    vee &= (np.abs(px["s"] * px["radius"]) > 0.9) & (np.abs(px["s"] * px["radius"]) < 3.2)
                names = np.where(vee, spec["vee"], names)
                glows |= vee
                hot |= vee & (np.abs(px["s"] * px["radius"]) < 1.6)
            if spec.get("plaque") and front:  # a plaque down the middle of the chest
                plaque = (np.abs(px["s"] * px["radius"]) < 1.3) & (t > 0.3) & (t < 0.8)
                names = np.where(plaque, spec["plaque"], names)
                shift = np.where(plaque, 0.4, shift)
                trims |= plaque
            if spec.get("spine") and not front:  # a seam down the back, glowing in its upper half or a trim
                spine = lengthwise(px, 0.0, 0.5) & (t > 0.12) & (t < 0.8)
                names = np.where(spine, spec["spine"], names)
                if spec["spine"] == "glow":
                    spine &= t < 0.55
                    names = np.where(spine, "glow", np.where(names == "glow", "plate", names))
                    glows |= spine
                else:  # a seam between the back's plates: a groove, lit along its lower right
                    names = np.where(spine, "plate", names)
                    groove = lengthwise(px, -0.25, 0.3) & spine
                    shift = np.where(groove, shift - 1.3, np.where(spine & (px["s"] > 0), shift + 0.8, shift))
            if spec.get("mask") and front:  # the master archer's: a red mask on the chest, two eyes lit in it
                mask, light = self.orbs(px, ((0.44, 0.0),), 3.4)
                eyes, glint = self.orbs(px, ((0.36, -1.4), (0.36, 1.4)), 1.0)
                names = np.where(mask, spec["mask"], names)
                shift = np.where(mask, self.at(px, np.where(light == -1, 1, np.where(light == 2, 3, 2))), shift)
                shift = np.where(eyes, self.at(px, 5), shift)
            if spec.get("belt"):
                belt = across(px, (px["length"] * 0.88,), bulge=0.9, width=0.75)
                names = np.where(belt, spec["belt"], names)
                shift = np.where(belt, 0.0, shift)
                trims |= belt
            if spec.get("collar"):  # a ring around the neck, seen from every side
                x, y = self.torso_xy(px)
                neck = joint(self.frame_joints, "neck")
                d = np.hypot(x + 0.5 - neck[0], y + 0.5 - neck[1])
                ring = (d >= 1.5) & (d < 2.5)
                names = np.where(ring, spec["collar"], names)
                shift = np.where(ring, 0.3, shift)
                trims |= ring
            names, shift = self.glow_lines(px, "torso", names, shift, glows, hot)
            shift = self.emboss(px, "torso", names, shift, trims)
            if spec.get("pecs") and front:
                pecs, light = self.orbs(px, ((0.36, -2.0), (0.36, 2.0)), 1.75)
                tone = np.where(light == 2, 5, np.where(light == 1, 4, np.where(light == 0, 3, 1)))
                names = np.where(pecs, spec["pecs"], names)
                shift = np.where(pecs, self.at(px, tone), shift)
            return names, shift
        if "arm" in name:
            ring = across(px, ((0.8,) if "forearm" in name else (px["length"] * 0.6,)), bulge=0.3, width=0.8)
            arms = spec.get("arms", "plate")
            cuff = ("forearm" in name) & (t > 0.7) & bool(spec.get("belt"))
            names = np.where(cuff, spec.get("belt", arms), arms)
            if spec.get("mail"):
                return names, self.mail(px, name) - 0.3
            shift = np.where(ring, -1.4, 0.2)
            return names, self.emboss(px, name, names, shift, cuff)
        return "plate", 0.0

    # -- the screen: where a shape's pixels are, to draw lines lit as Tibia's are (from the upper left)

    def shape_xy(self, name, px):
        """the screen pixel of each pixel of the torso or an arm (its shell as draw_item makes it)"""
        if name == "torso":
            return self.torso_xy(px)
        j, r = self.frame_joints, self.frame_radii
        side = name[0]
        if "upper_arm" in name:
            a, b, ra, rb = joint(j, side + "_shoulder"), joint(j, side + "_elbow"), r["upper_arm"], r["upper_arm"] * 0.92
        else:
            a, b, ra, rb = joint(j, side + "_elbow"), joint(j, side + "_wrist"), r["forearm"], r["forearm"] * 0.9
        thick, t0, t1 = self.shells.get(name, (0.6, 0, 1))
        a, b = a + (b - a) * t0, a + (b - a) * t1
        ra, rb = ra + thick, rb + thick
        ab = b - a
        unit = ab / max(1e-6, np.linalg.norm(ab))
        perp = np.array([-unit[1], unit[0]])
        t = np.clip(px["t"], 0, 1)
        p = a[None] + t[:, None] * ab[None] + (px["s"] * (ra + (rb - ra) * t))[:, None] * perp[None]
        return np.round(p[:, 0] - 0.5).astype(int), np.round(p[:, 1] - 0.5).astype(int)

    def neighbours(self, px, name, mask):
        """for each pixel: is the pixel above or left of it in `mask`, and the one below or right"""
        x, y = self.shape_xy(name, px)
        grid = np.zeros((68, 68), bool)
        x, y = np.clip(x + 2, 1, 66), np.clip(y + 2, 1, 66)
        grid[y[mask], x[mask]] = True
        upleft = grid[y - 1, x] | grid[y, x - 1]
        downright = grid[y + 1, x] | grid[y, x + 1]
        return upleft, downright

    def emboss(self, px, name, names, shift, trims):
        """raised trims: lit a tone on their upper left edge, a tone darker on their lower right, and the plate just
        past their lower right in their shadow"""
        if not trims.any():
            return shift
        upleft, downright = self.neighbours(px, name, trims)
        lit = trims & ~upleft
        dark = trims & ~downright & ~lit
        cast = ~trims & upleft & (names == "plate")
        return shift - 0.5 * trims + 1.0 * lit - 0.6 * dark - 1.0 * cast

    def glow_lines(self, px, name, names, shift, glows, hot):
        """lines of glow set in the plate: a channel whose core glows (its hottest tone where `hot`, a tone less
        elsewhere), the plate along its upper left a tone darker (the channel's wall in its shadow)"""
        if not glows.any():
            return names, shift
        upleft, downright = self.neighbours(px, name, glows)
        shift = np.where(glows, self.at(px, np.where(hot, 5, 4)), shift)
        wall = ~glows & downright & (names == "plate")
        return names, np.where(wall, shift - 1.2, shift)

    def mail(self, px, name):
        """rings of mail on the screen: rows of links lit on a dark row, each row's links between the last's"""
        x, y = self.shape_xy(name, px)
        row = y % 2 == 0
        link = (x + y // 2) % 2 == 0
        return np.where(row, np.where(link, 1.0, 0.0), -1.0)


class Glowing:
    """a mixin for the soul tabards and the mind raiments: chevrons of their element's glow down the front (a V
    under the collar, a second one on a raiment's skirt), each a core of the glow's hottest tones over a line of
    its deep tone, as the icon draws them"""
    chevrons = {"torso": (0.36,), "skirt": ()}
    TOP = 5

    def element(self):
        for element, hue in HEARTS.items():
            if self.name.startswith(element):
                return hue
        return None

    def colours(self, sprites):
        out = super().colours(sprites)
        # its brightest pixels of the element's hue (a raiment's cape is of that hue too, darker)
        ramp = pick_ramp(sprites, self.item_id, self.element(), (0.3, 1), (0.8, 1))
        if ramp is None:
            ramp = pick_ramp(sprites, self.item_id, self.element(), (0.45, 1), (0.45, 1))
        out["glow"] = ramp if ramp is not None else np.asarray(self.pal["main"], float)
        return out

    def at(self, px, tone):
        top = self.TOP
        return np.asarray(tone, float) - (top / 2 + (px["shade"] * (top + 1) - 0.5 - top / 2) * self.contrast)

    def paint(self, name, px):
        ramp, shift = super().paint(name, px)
        places = self.chevrons.get(name, ())
        if not places or not px["front"]:
            return ramp, shift
        n = len(px["t"])
        names = np.full(n, ramp, dtype=object) if isinstance(ramp, str) else np.asarray(ramp, dtype=object).copy()
        shift = np.broadcast_to(np.asarray(shift, float), (n,)).copy()
        if name == "skirt":
            length = px["length"] + px["radius"] * 1.15
            down = (self.skirt_place(px)[0] if self.anchored else skirt_progress(px)) * length
        else:
            length = px["length"]
            down = px["t"] * length
        side = np.abs(px["s"] * px["radius"])
        for at in places:
            apex = at * length + 1.2  # a V: its point at `at` of the shape, its arms rising to the sides
            line = apex - side * 0.6
            near = side < 3.4
            core = near & (np.abs(down - line) < 0.55)
            under = near & ~core & (down - line >= 0.55) & (down - line < 1.45)
            names = np.where(core | under, "glow", names)
            shift = np.where(core, self.at(px, np.where(side < 1.2, 5, 4)), np.where(under, self.at(px, 1), shift))
        return names, shift


class GlowCoat(Glowing, Coat):
    """a soul tabard: a coat with a V of its element's glow under the collar"""
    archetype = "coat with a glowing V"


class GlowRobe(Glowing, Robe):
    """a mind raiment: a robe with chevrons of its element's glow down its front"""
    archetype = "robe with glowing chevrons"
    chevrons = {"torso": (0.62,), "skirt": (0.42,)}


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


# plate armours drawn by the plate engines, item by item where a side by side showed them better than the
# archetypes below: the plate learnt from the official Warrior's armour (paperdoll_learned.py), which the owner
# liked on the magic plate armor, and the modelled plate (paperdoll_plate3d.py)
LEARNED_WARRIOR_IDS = {3366, 3370, 3381, 3380, 3383}  # magic plate, knight, crown, noble, dark armor
PLATE3D_IDS = {3360}  # golden armor


def choose(sprites, entry, pal):
    name = entry["name"]
    if entry["id"] == LeatherJerkin.item_id:
        return LeatherJerkin(sprites)
    if entry["id"] in LEARNED_WARRIOR_IDS:
        from paperdoll_learned import LearnedPlate
        return LearnedPlate(sprites, entry, pal, "plain")
    if entry["id"] in PLATE3D_IDS:
        from paperdoll_plate3d import Plate3D
        return Plate3D(sprites, entry, pal)
    if motif_spec(entry) is not None:
        return Motif(sprites, entry, pal)
    if words(name, "leopard"):
        return LeopardArmour(sprites, entry, pal)
    if re.match(r"(fire|earth|thunder|frost)soul tabard", name):
        return GlowCoat(sprites, entry, pal)
    if re.match(r"(fire|earth|thunder|frost)mind raiment", name):
        return GlowRobe(sprites, entry, pal)
    if words(name, "native"):
        return FeatherMantle(sprites, entry, pal)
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
