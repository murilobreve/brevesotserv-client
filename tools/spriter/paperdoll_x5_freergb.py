# x5 "freergb": the moulds of paperdoll_molds painted with full colour RAMPS taken from the item's icon instead of
# the client's outfit palette times the grey template. The layers are baked offline, so nothing ties us to the
# 133 colours or to a multiply: each mask channel of the mould gets a gradient map
#
#     template grey level  ->  the icon's own colour at the matching brightness
#
# The icon is split in colour groups as paperdoll_molds.icon_colours does (the same groups land on the same
# channels, so CURRENT and NEW differ only in how a channel is painted). A group's ramp is built from every icon
# pixel of the same MATERIAL (its hue and saturation, any brightness), so the dark end carries the icon's own
# hue-shifted shadows (gold -> warm brown, steel -> cool blue grey) and the light end its highlights.
#
# How the template's grey picks a brightness on the ramp (MODE):
#   "expo"  (default) the client's own brightness (template grey x the luma of the item's lit colour, i.e. the
#           multiply without the palette's rounding), exposed half-way (geometric mean) toward the icon group's
#           own median brightness, the gain clamped to EXPOSURE, the highlights eased under a knee at 200.
#           Black stays black (outlines and deep folds keep their weight) and the artist's value steps keep
#           their ratios, so it adds no noise the template does not have.
#   "mul"   the multiply's brightness exactly; only the colour comes from the ramp.
#   "luma"  an affine map of the channel's greys onto the icon group's median and spread (bleaches light
#           items, lifts outlines to colour: rejected).
#   "rank"  histogram matching to the icon's pixels (amplifies tiny grey steps into streaks: rejected).
#   SNAP rounds every pixel to the icon's own distinct colours of that material (more banding: rejected).
# A near-grey material (median saturation < GREY_SAT) keeps GREY_TINT of its icon's tint: steel boots whose
# icon shadows are green-grey must not read as green boots on the figure.
# KEEP_LIVE: ids that stay on the palette painting (the magic plate armor, which the owner likes as it is).
#
#   make_x5(sprites, entry) -> layer with .frame(f) 64x64x4 and .on_top, or None (no mould for the item)
import numpy as np

import paperdoll_molds as M
from outfit_parts import luma

MODE = "expo"
MUL_GAIN = 1.0
EXPOSURE = (0.85, 1.4)
GREY_SAT, GREY_TINT = 0.25, 0.6
SNAP = False
GAIN = (0.75, 1.5)   # the tone map's contrast, clamped: a flat template stays calm, a dull icon does not flatten
MATERIAL = 0.16      # how near in chroma an icon pixel must be to belong to a group's material
KEEP_LIVE = {3366}
STANDING = [(w, False, 0, False) for w in range(4)]


# ------------------------------------------------------------------ the icon's groups and their ramps

def _chroma(pixels):
    from paperdoll_kit import hsv_of
    h, s, v = hsv_of(pixels)
    w = np.clip(s * 1.6, 0, 1)
    return np.stack([np.cos(2 * np.pi * h) * w, np.sin(2 * np.pi * h) * w], 1)


def icon_groups(sprites, item_id, n=4):
    """the icon's colour groups as paperdoll_molds.icon_colours makes them (same order, same dedupe by palette
    index): [(group pixels, material pixels)], the largest first, at least 1"""
    from paperdoll_kit import clusters, icon
    picture = np.array(icon(sprites, item_id)).astype(np.float32)
    every = picture[picture[..., 3] > 0][:, :3]
    pixels = every[luma(every) > 38]
    if len(pixels) < 8:
        pixels = every
    labels, _ = clusters(pixels, min(n, 4))
    sizes = np.bincount(labels)
    out, seen = [], []
    chroma_all = _chroma(every)
    for group in np.argsort(-sizes):
        if sizes[group] < max(4, len(pixels) * 0.04):
            continue
        tone = pixels[labels == group]
        bright = tone[luma(tone) >= np.percentile(luma(tone), 60)]
        index = M.nearest_colour(bright.mean(0))
        if index in seen:
            continue
        seen.append(index)
        centre = np.median(_chroma(tone), 0)
        near = np.sqrt(((chroma_all - centre) ** 2).sum(1)) < MATERIAL
        material = every[near] if near.sum() >= len(tone) else tone
        out.append((tone, material))
    if not out:
        out.append((pixels, pixels))
    return out[:n]


class Ramp:
    """a colour for every brightness 0..255: the material's icon colour around that brightness, set to it exactly"""

    def __init__(self, tone, material):
        self.tone = tone
        lumas = luma(material)
        self.lo, self.hi = float(lumas.min()), float(lumas.max())
        table = np.zeros((256, 3))
        for L in range(256):
            target = min(max(L, self.lo), self.hi)
            w = np.exp(-((lumas - target) / 14.0) ** 2) + 1e-9
            colour = (material * w[:, None]).sum(0) / w.sum()
            table[L] = colour * L / max(1.0, luma(colour[None])[0])
            if L > self.hi:  # above the icon's highlight: toward white, keeping a little of its hue
                t = (L - self.hi) / max(1.0, 255 - self.hi)
                top = colour * self.hi / max(1.0, luma(colour[None])[0])
                table[L] = top + (np.full(3, 255.0) - top) * t * 0.85
        # a near-grey material (steel, iron) keeps only part of its icon's tint: on the whole figure a faint
        # green or blue cast of the icon's shadows reads as a coloured metal
        from paperdoll_kit import hsv_of
        sat = float(np.median(hsv_of(material)[1]))
        if sat < GREY_SAT:
            grey = np.arange(256, dtype=float)[:, None]
            table = grey + (table - grey) * GREY_TINT
        self.table = np.clip(table, 0, 255)
        # the icon's own distinct colours of this material, for snapping
        self.swatches = np.unique(material.astype(np.uint8), axis=0).astype(float)
        tl = luma(tone)
        self.median, self.spread = float(np.median(tl)), float(np.std(tl)) + 1e-6
        self.sorted = np.sort(tl)
        # the brightness the client's painting gives a white template: the lit side, lifted as nearest_colour does
        lit = np.clip(tone[tl >= np.percentile(tl, 60)].mean(0) * 1.25, 0, 255)
        self.lit = float(luma(lit[None])[0])

    def __call__(self, L, snap=False):
        L = np.clip(np.round(L), 0, 255).astype(int)
        out = self.table[L]
        if snap:
            d = ((out[:, None, :] - self.swatches[None]) ** 2).sum(-1)
            out = self.swatches[np.argmin(d, 1)]
        return out


# ------------------------------------------------------------------ the tone map: template grey -> brightness

class ToneMap:
    def __init__(self, greys, ramp):
        greys = np.asarray(greys, float)
        self.ramp, self.mode, self.snap = ramp, MODE, SNAP
        self.t_sorted = np.sort(greys)
        self.t_median, self.t_spread = float(np.median(greys)), float(np.std(greys)) + 1e-6
        self.gain = float(np.clip(ramp.spread / self.t_spread, *GAIN))

    def __call__(self, t):
        t = np.asarray(t, float)
        if self.mode == "expo":
            # the multiply's brightness, exposed half-way (geometrically) toward the icon group's own brightness,
            # the gain clamped and the highlights eased under 255 (no blown-out blob)
            base = t * self.ramp.lit / 255.0
            gain = float(np.clip(np.sqrt(self.ramp.median / max(1.0, np.median(self.t_sorted) * self.ramp.lit / 255.0)),
                                 *EXPOSURE))
            L = base * gain
            knee = 200.0
            return np.clip(np.where(L > knee, knee + 55 * (1 - np.exp(-(L - knee) / 55)), L), 0, 255)
        if self.mode == "mul":
            # the multiply's brightness (template grey x the item's lit colour), its colour from the icon's ramp
            return np.clip(t * self.ramp.lit / 255.0 * MUL_GAIN, 0, 255)
        if self.mode == "rank":
            q = np.searchsorted(self.t_sorted, t, side="right") / len(self.t_sorted)
            L = np.quantile(self.ramp.sorted, np.clip(q, 0, 1))
            # keep the template's near-black (outline, deepest folds) dark
            L = np.where(t < 30, np.minimum(L, t * 1.5), L)
        else:
            L = self.ramp.median + self.gain * (t - self.t_median)
            # the deep end eases toward black instead of clipping flat
            floor = t * 0.6
            L = np.maximum(L, floor)
        return np.clip(L, 0, 255)


# ------------------------------------------------------------------ the layer

class RampMoulded:
    on_top = {0: True, 1: True, 2: True, 3: True}

    def __init__(self, sprites, mould, groups, channels=None):
        self.sprites, self.mould = sprites, mould
        order = channels or M.channel_order(sprites, mould)
        self.archetype = "ramp mould %d %s" % (mould[0], mould[2])
        pieces = [M.piece(sprites, mould, f) for f in STANDING]
        self.maps = {}
        for i, c in enumerate(order):
            tone, material = groups[min(i, len(groups) - 1)]
            greys = np.concatenate([luma(p[ch == c][:, :3].astype(float)) for p, ch in pieces])
            if len(greys) == 0:
                continue
            self.maps[c] = ToneMap(greys, Ramp(tone, material))
        self._frames = {}

    def frame(self, f):
        if f not in self._frames:
            picture, channel = M.piece(self.sprites, self.mould, f)
            out = picture.copy()
            for c, tone_map in self.maps.items():
                sel = channel == c
                if sel.any():
                    t = luma(picture[sel][:, :3].astype(float))
                    out[sel, :3] = np.clip(np.round(tone_map.ramp(tone_map(t), tone_map.snap)), 0, 255).astype(np.uint8)
            self._frames[f] = out
        return self._frames[f]


def make_x5(sprites, entry):
    if entry["id"] in KEEP_LIVE:
        return None
    base = M.make_mould(sprites, entry)
    if base is None:
        return None
    row = M.load_table().get(str(entry["id"])) or {}
    if row.get("colours"):
        return None  # hand-picked palette colours: keep the live painting
    groups = icon_groups(sprites, entry["id"])
    return RampMoulded(sprites, base.mould, groups, row.get("channels"))
