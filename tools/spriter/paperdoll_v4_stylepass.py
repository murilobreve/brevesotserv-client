# A "Tibia-ize" post-process for paper doll layers (exploration v4, "stylepass"): whatever engine drew a layer,
# its 72 frames go through rules learnt from the official outfit art (the 252 player outfits of
# tibia-outfits.json, base + both addons, every frame; learn() below measures them again).
#
# What the official outfits are like (measured, LEARNT below), and what that means for a post-process:
#   - the silhouette's outline is black: 100% of the figure's edge pixels are dark, median luma 2 (0,0,0 and
#     1,1,1 are 80% of them). No "selective outline" toward the background in Tibia's outfits.
#   - inner contour lines (a pixel much darker than its brightest neighbour) are deep: their luma is a median 0.15
#     of the neighbour's (half are near black); the live engine's are 0.26 (they are drawn at 0.42 x the colour).
#   - a material has many tones, close together (median 7 distinct colours per hue family per frame, luma gap
#     between neighbouring tones median 8, quarter under 3): Tibia is not a 3-tone palette art, so re-quantising
#     to a short ramp makes things LESS like the official art (tried: flat, poster-like). Only colours too close to
#     be seen apart (resampling blends) are merged.
#   - shadows keep their hue (shift < 0.015 turn in every hue bin) and get more saturated (+0.12..0.16 for
#     warm colours): the live ramps already do the same, so the ramps are left alone.
#   - single pixels of their own colour are common (26-31% of the inner pixels, 39% of them a local extreme:
#     a highlight or a dark dot): specks are part of the style; what is NOT is a speck of an in-between tone
#     inside one material (resampling noise). Live worn layers 0.20-0.38, carried 0.61 (weapons), 0.97 (shields).
#   - the light: inner pixels touching the outline on the upper/left side are lighter than those on the
#     lower/right (luma 122 vs 106 on the artists' colours).
#   - value key: a material's pixels per fifth of its range, dark to light, .28 .17 .16 .17 .23 (live: the same).
#   - walking: only 21% of an official figure's pixels keep their colour from one phase to the next (live 24%),
#     so the pass must just not add flicker: every colour decision is made once for the whole 72 frames.
#   - pillow shading: luma fitted per material region against distance-to-edge and the top-left direction
#     (standardised): official 0.14 / 0.14, live 0.25 / 0.13. Live IS twice as pillowy, but re-toning a region
#     along its own ramp (depillow(), off by default) moves it only to 0.22-0.23 and is invisible: the pillow is
#     in the shapes (round shells), not in the tones; a post-process cannot fix it.
# What the pass does (SLOT_RULES): merge colours of one material < 3 luma apart (6 for carried sprites), an
# edge-respecting mode filter on in-between specks (nearest-luma neighbour within 14-18 for legs, feet and the
# resampled carried sprites), the item's inner-line colours x0.78 (to the official depth), and a black pixel
# outside any coloured layer pixel that touches the background. Rim light: written, off (live already lights
# the top-left more than official: edge light +16 vs +11).
#
#   stylise(frames, slot, body_frames=None) -> dict frame -> 64x64x4 uint8
#   make_v4(sprites, entry) -> the live engine's drawing with the pass applied (.frame(f), .on_top)
#   metrics(picture, region) -> the numbers above for one frame
import numpy as np
from scipy import ndimage

from outfit_parts import FRAMES, luma

# ------------------------------------------------------------------ what was learnt (learn() prints them again)
LEARNT = {
    "outline_luma": 2.2,           # median luma of the silhouette's edge
    "line_depth": 0.15,            # inner line luma / brightest neighbour's, median (live 0.26)
    "speck": 0.31,                 # share of inner pixels with no 8-neighbour of their colour (artists' colours)
    "speck_extreme": 0.39,         # of those, the share that are a local extreme
    "tone_gap": 8.1,               # median luma gap between neighbouring tones of a material
    "edge_ul": 121.7, "edge_dr": 106.1,
}
# per slot: how near (luma) two colours of one material must be to be merged, whether in-between specks are
# smoothed, inner lines deepened, the light rim drawn. Carried items are resampled sprites: more noise.
SLOT_RULES = {
    "head":   dict(merge=3.0, despeckle=0.0, deepen=0.78, rim=False, depillow=0),
    "body":   dict(merge=3.0, despeckle=0.0, deepen=0.78, rim=False, depillow=0),
    "legs":   dict(merge=3.0, despeckle=14.0, deepen=0.78, rim=False, depillow=0),
    "feet":   dict(merge=3.0, despeckle=14.0, deepen=0.78, rim=False, depillow=0),
    "weapon": dict(merge=6.0, despeckle=14.0, deepen=0, rim=False),
    "shield": dict(merge=6.0, despeckle=18.0, deepen=0, rim=False),
}
BLACK = 35  # luma under which a pixel is outline / line

N4 = ((0, 1), (1, 0), (0, -1), (-1, 0))
N8 = N4 + ((1, 1), (1, -1), (-1, 1), (-1, -1))


def shifted(a, dy, dx, fill):
    """a[y - dy, x - dx] at (y, x): the neighbour at (-dy, -dx), `fill` outside"""
    out = np.full_like(a, fill)
    h, w = a.shape[:2]
    out[max(dy, 0):h + min(dy, 0), max(dx, 0):w + min(dx, 0)] = a[max(-dy, 0):h + min(-dy, 0), max(-dx, 0):w + min(-dx, 0)]
    return out


def colour_keys(rgba):
    a = rgba.astype(np.int64)
    k = (a[..., 0] << 16) | (a[..., 1] << 8) | a[..., 2]
    return np.where(rgba[..., 3] > 0, k, -1)


def chroma(rgb):
    """a 2-d chroma (hue as an angle, saturation as the length, faded out in the darks where hue is noise)"""
    a = np.asarray(rgb, float) / 255.0
    mx, mn = a.max(-1), a.min(-1)
    d = np.maximum(mx - mn, 1e-6)
    s = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) / 6.0
    weight = s * np.clip(mx * 2.5, 0, 1)
    return np.stack([np.cos(2 * np.pi * h) * weight, np.sin(2 * np.pi * h) * weight], -1)


# ------------------------------------------------------------------ 1. colours too close to be told apart

def merge_map(stack, alpha, gap):
    """colour key -> colour key over all 72 frames at once (so no frame flickers): within one material (chroma
    within 0.07) colours less than `gap` luma apart become the most used of them. Black and lines are kept."""
    keys = colour_keys(stack)[alpha]
    u, counts = np.unique(keys, return_counts=True)
    rgb = np.stack([(u >> 16) & 255, (u >> 8) & 255, u & 255], -1).astype(float)
    lum = luma(rgb)
    ch = chroma(rgb)
    order = np.argsort(lum)
    mapping = {}
    used = np.zeros(len(u), bool)
    for i in order:
        if used[i] or lum[i] < BLACK:
            continue
        # the colours of this material from here up to `gap` brighter
        near = (~used) & (lum >= lum[i]) & (lum < lum[i] + gap) & (np.linalg.norm(ch - ch[i], axis=1) < 0.07)
        near &= lum >= BLACK
        group = np.nonzero(near)[0]
        best = group[np.argmax(counts[group])]
        for j in group:
            mapping[int(u[j])] = int(u[best])
        used[group] = True
    return mapping


def apply_map(frame, mapping):
    k = colour_keys(frame)
    out = frame.copy()
    if not mapping:
        return out
    src = np.array(list(mapping.keys()), np.int64)
    dst = np.array(list(mapping.values()), np.int64)
    sel = np.isin(k, src)
    if sel.any():
        idx = np.searchsorted(np.sort(src), k[sel])
        srt = np.argsort(src)
        new = dst[srt][idx]
        out[sel, 0], out[sel, 1], out[sel, 2] = (new >> 16) & 255, (new >> 8) & 255, new & 255
    return out


# ------------------------------------------------------------------ 2. in-between specks

def despeckle(frame, rounds=2, reach=0.0):
    """a pixel with no 8-neighbour of its colour, whose luma is between its 4-neighbours' (not a highlight, not a
    dark dot: those are Tibia's), takes a colour of its neighbours of the same material (an edge-respecting mode
    filter: the outline and other materials never vote, so emblems of another hue are never touched):
    the most common one if 3 or more neighbours share it, else (reach > 0, noisy resampled sprites) the
    neighbour colour nearest in luma if it is within `reach`. No new colour is ever made."""
    out = frame.copy()
    for _ in range(rounds):
        alpha = out[..., 3] > 0
        rgb = out[..., :3].astype(float)
        L = luma(rgb)
        k = colour_keys(out)
        ch = chroma(rgb)
        solid = alpha & (L >= BLACK)
        same = np.zeros_like(alpha)
        nmax = np.full(L.shape, -1.0)
        nmin = np.full(L.shape, 999.0)
        for dy, dx in N8:
            same |= shifted(k, dy, dx, -2) == k
        for dy, dx in N4:
            nl = shifted(np.where(solid, L, np.nan), dy, dx, np.nan)
            nmax, nmin = np.fmax(nmax, nl), np.fmin(nmin, nl)
        cand = solid & ~same & (L <= nmax + 3) & (L >= nmin - 3)
        ys, xs = np.nonzero(cand)
        new = out.copy()
        changed = 0
        for y, x in zip(ys, xs):
            votes, closest = {}, None
            for dy, dx in N8:
                yy, xx = y + dy, x + dx
                if 0 <= yy < 64 and 0 <= xx < 64 and solid[yy, xx] and np.linalg.norm(ch[yy, xx] - ch[y, x]) < 0.12 \
                        and abs(L[yy, xx] - L[y, x]) < 40:
                    votes[k[yy, xx]] = votes.get(k[yy, xx], 0) + 1
                    d = abs(L[yy, xx] - L[y, x])
                    if closest is None or d < closest[0]:
                        closest = (d, k[yy, xx])
            if not votes:
                continue
            best, n = max(votes.items(), key=lambda kv: kv[1])
            if not (n >= 3 and sum(votes.values()) >= 5):
                if reach and closest[0] <= reach and sum(votes.values()) >= 4:
                    best = closest[1]
                else:
                    continue
            new[y, x, :3] = ((best >> 16) & 255, (best >> 8) & 255, best & 255)
            changed += 1
        out = new
        if not changed:
            break
    return out


# ------------------------------------------------------------------ 3. inner lines as deep as Tibia's

def line_pixels(frame, body):
    """inner contour pixels of the layer: much darker than their brightest neighbour on the worn figure, not on
    the silhouette's edge"""
    alpha = frame[..., 3] > 0
    worn = composite(body, frame)
    walpha = worn[..., 3] > 0
    L = luma(worn[..., :3].astype(float))
    nmax = np.full(L.shape, -1.0)
    edge = np.zeros_like(alpha)
    for dy, dx in N8:
        nmax = np.fmax(nmax, shifted(np.where(walpha, L, np.nan), dy, dx, np.nan))
    for dy, dx in N4:
        edge |= ~shifted(walpha, dy, dx, False)
    return alpha & ~edge & (L >= 8) & (L < 0.55 * nmax) & (nmax > 60)


def deepen_map(layers, bodies, depth):
    """the colours the layer draws its inner lines with (over half of their pixels, over all frames, are lines)
    made `depth` times as dark, hue kept: one decision per colour for the 72 frames, so a line stays one colour
    along its length and from frame to frame (official lines are 0.21 of their neighbour, live's 0.27)"""
    line_n, all_n = {}, {}
    for layer, body in zip(layers, bodies):
        k = colour_keys(layer)
        line = line_pixels(layer, body)
        for key, n in zip(*np.unique(k[line], return_counts=True)):
            line_n[int(key)] = line_n.get(int(key), 0) + int(n)
        for key, n in zip(*np.unique(k[layer[..., 3] > 0], return_counts=True)):
            all_n[int(key)] = all_n.get(int(key), 0) + int(n)
    mapping = {}
    for key, n in line_n.items():
        if n > 0.5 * all_n[key] and n >= 4:
            rgb = np.array([(key >> 16) & 255, (key >> 8) & 255, key & 255], float) * depth
            r, g, b = (int(v) for v in np.clip(np.round(rgb), 0, 255))
            mapping[key] = (r << 16) | (g << 8) | b
    return mapping


# ------------------------------------------------------------------ 4. light rim (top-left lighter)

def rim_light(frame, tones):
    """inner pixels touching the outline only on their upper/left side one tone lighter, only on the lower/right
    side one tone darker (tones: sorted luma list per material key)"""
    alpha = frame[..., 3] > 0
    L = luma(frame[..., :3].astype(float))
    black = ~alpha | (L < BLACK)
    up_left = shifted(black, 1, 0, True) | shifted(black, 0, 1, True)
    down_right = shifted(black, -1, 0, True) | shifted(black, 0, -1, True)
    out = frame.copy()
    k = colour_keys(frame)
    for sel, step in ((alpha & ~black & up_left & ~down_right, 1), (alpha & ~black & down_right & ~up_left, -1)):
        for y, x in zip(*np.nonzero(sel)):
            ramp = tones.get(int(k[y, x]))
            if ramp is None:
                continue
            keys_, i = ramp
            j = i + step
            if 0 <= j < len(keys_):
                c = keys_[j]
                out[y, x, :3] = ((c >> 16) & 255, (c >> 8) & 255, c & 255)
    return out


def material_tones(stack, alpha, min_pixels=60, spread=0.15):
    """the item's materials over all its frames: colours grouped by chroma around the most used ones (a colour
    joins the nearest group within `spread`, else starts its own); for each colour of a big material (its
    material's colours used 3+ times, sorted by luma; its index there)"""
    keys = colour_keys(stack)[alpha]
    u, counts = np.unique(keys, return_counts=True)
    rgb = np.stack([(u >> 16) & 255, (u >> 8) & 255, u & 255], -1).astype(float)
    lum, ch = luma(rgb), chroma(rgb)
    ok = lum >= BLACK
    seeds, group = [], np.full(len(u), -1)
    for i in np.argsort(-counts):
        if not ok[i]:
            continue
        if seeds:
            d = np.linalg.norm(ch[seeds] - ch[i], axis=1)
            j = int(np.argmin(d))
            if d[j] < spread:
                group[i] = j
                continue
        seeds.append(i)
        group[i] = len(seeds) - 1
    out = {}
    for g in range(len(seeds)):
        members = np.nonzero((group == g) & (counts >= 3))[0]
        if counts[group == g].sum() < min_pixels or len(members) < 3:
            continue
        members = members[np.argsort(lum[members])]
        ramp = [int(u[j]) for j in members]
        for i, c in enumerate(ramp):
            out[c] = (ramp, i)
    return out


# ------------------------------------------------------------------ 4b. less pillow shading

def depillow(frame, tones, keep, amount, snap=True):
    """official materials get darker toward their edges much less than the live layers do (fit of luma against
    the distance to the part's edge and against the top-left direction, per region of one material: pillow
    0.14 official, 0.25 live; the top-left light is the same, 0.13). Each region of a material (>= 30 px) loses
    `amount` of its distance-to-edge term, the light term kept, and every pixel takes the tone of its own
    material nearest to that (tones: material_tones; no new colour is made). keep: pixels not to touch (lines)."""
    alpha = frame[..., 3] > 0
    L = luma(frame[..., :3].astype(float))
    k = colour_keys(frame)
    in_ramp = np.zeros(alpha.shape, bool)
    ramp_id = np.full(alpha.shape, -1)
    ramps = {}
    for key, (ramp, _) in tones.items():
        rid = ramps.setdefault(id(ramp), (len(ramps), ramp))[0]
        sel = k == key
        in_ramp |= sel
        ramp_id[sel] = rid
    solid = alpha & (L >= BLACK) & ~keep
    dist = ndimage.distance_transform_cdt(solid, metric="taxicab").astype(float)
    out = frame.copy()
    by_id = {rid: ramp for rid, ramp in ramps.values()}
    for rid, ramp in by_id.items():
        lab, n = ndimage.label(solid & in_ramp & (ramp_id == rid))
        rl = np.array([luma(np.array([(c >> 16) & 255, (c >> 8) & 255, c & 255], float)) for c in ramp])
        for r in range(1, n + 1):
            sel = lab == r
            if sel.sum() < 30:
                continue
            ys, xs = np.nonzero(sel)
            d, t, l = dist[sel], -(xs + ys).astype(float), L[sel]
            if d.std() < 0.3:
                continue
            X = np.stack([np.ones_like(d), d - d.mean(), t - t.mean()], 1)
            coef = np.linalg.lstsq(X, l, rcond=None)[0]
            if coef[1] <= 0:
                continue
            target = l - amount * coef[1] * (d - d.mean())
            if snap:
                pick = np.argmin(np.abs(rl[None, :] - target[:, None]), 1)
                new = np.array(ramp)[pick]
                out[ys, xs, 0], out[ys, xs, 1], out[ys, xs, 2] = (new >> 16) & 255, (new >> 8) & 255, new & 255
            else:  # along the material's ramp, between its tones
                rr = np.array([[(c >> 16) & 255, (c >> 8) & 255, c & 255] for c in ramp], float)
                order = np.argsort(rl)
                for ch_ in range(3):
                    out[ys, xs, ch_] = np.clip(np.round(np.interp(target, rl[order], rr[order, ch_])), 0, 255).astype(np.uint8)
    return out


# ------------------------------------------------------------------ 5. the outline

def composite(body, layer):
    if body is None:
        return layer
    out = body.copy()
    sel = layer[..., 3] > 0
    out[sel] = layer[sel]
    return out


def outline_repair(frame, body):
    """a layer pixel of colour that touches the background (neither layer nor body) gets a black pixel there:
    Tibia's figures are closed by a 1-px black line outside the colour"""
    alpha = frame[..., 3] > 0
    walpha = alpha | ((body[..., 3] > 0) if body is not None else False)
    L = luma(frame[..., :3].astype(float))
    colour = alpha & (L >= BLACK)
    ring = np.zeros_like(alpha)
    for dy, dx in N4:
        ring |= shifted(colour, dy, dx, False)
    ring &= ~walpha
    out = frame.copy()
    out[ring] = (0, 0, 0, 255)
    return out


# ------------------------------------------------------------------ the pass

def body_picture(body_frames, f):
    if body_frames is None:
        return None
    b = body_frames.get(f) if hasattr(body_frames, "get") else body_frames(f)
    if isinstance(b, dict):
        b = b["picture"]
    return None if b is None else np.asarray(b, np.uint8)


def stylise(frames, slot, body_frames=None, rules=None):
    """the 72 frames of a layer (frame -> 64x64x4) made more like Tibia's own art. body_frames: frame -> the body's
    picture (64x64x4; or the dict of paperdoll.Body.base) the layer is worn over, for lines and the outline"""
    rules = dict(SLOT_RULES.get(slot, SLOT_RULES["body"]), **(rules or {}))
    order = [f for f in FRAMES if f in frames]
    stack = np.stack([np.asarray(frames[f], np.uint8) for f in order])
    alpha = stack[..., 3] > 0
    if not alpha.any():
        return {f: np.asarray(frames[f], np.uint8).copy() for f in order}
    mapping = merge_map(stack, alpha, rules["merge"]) if rules["merge"] else {}
    bodies = [body_picture(body_frames, f) for f in order]
    layers = []
    for i, f in enumerate(order):
        layer = apply_map(stack[i], mapping)
        if alpha[i].any() and rules["despeckle"] is not None and rules["despeckle"] is not False:
            layer = despeckle(layer, reach=float(rules["despeckle"]))
        layers.append(layer)
    lines = deepen_map(layers, bodies, float(rules["deepen"])) if rules["deepen"] else {}
    if rules["rim"] or rules.get("depillow"):
        tones = material_tones(np.stack(layers), alpha)
        for key in lines:  # the line colours are not tones of a material
            tones.pop(key, None)
        if rules["rim"]:
            layers = [rim_light(layer, tones) for layer in layers]
        if rules.get("depillow"):
            line_keys = np.array(list(lines.keys()) or [-5], np.int64)
            layers = [depillow(layer, tones, np.isin(colour_keys(layer), line_keys) | line_pixels(layer, body),
                               float(rules["depillow"]), rules.get("snap", True)) for layer, body in zip(layers, bodies)]
    if lines:
        layers = [apply_map(layer, lines) for layer in layers]
    out = {}
    for f, layer, body in zip(order, layers, bodies):
        out[f] = outline_repair(layer, body) if layer[..., 3].any() else layer
    return out


class Stylised:
    """an engine's drawing with the pass on it: .frame(f), .on_top as the engine's"""

    def __init__(self, frames, on_top, archetype):
        self.frames, self.on_top, self.archetype = frames, on_top, archetype

    def frame(self, f):
        return self.frames[f]


def make_v4(sprites, entry, body=None, rules=None):
    """the live engine's layer for an entry, Tibia-ized. body: a paperdoll.Body (made from tibia-body.json if None)"""
    import os
    import paperdoll
    import paperdoll_all
    from paperdoll_kit import make
    if body is None:
        body = paperdoll.Body(sprites, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tibia-body.json"))
    item = make(sprites, entry)
    if paperdoll_all.is_carried(item):
        frames = {f: item.frame(f) for f in FRAMES}
    else:
        frames = {f: paperdoll.draw_item(body, item, f) for f in FRAMES}
    on_top = getattr(item, "on_top", None)
    if on_top is None:
        behind = paperdoll_all.behind_ways(item, entry["slot"])
        on_top = {w: w not in behind for w in range(4)}
    bodies = {f: body.base(f)["picture"] for f in FRAMES}
    return Stylised(stylise(frames, entry["slot"], bodies, rules), on_top,
                    getattr(item, "archetype", "hand made") + " + stylepass")


# ------------------------------------------------------------------ measuring

def metrics(picture, region=None):
    """one frame (a worn figure) measured as the official outfits were: colours, specks (and how many are
    in-between tones), inner-line depth, edge light up-left vs down-right, black outline share"""
    alpha = picture[..., 3] > 0
    region = alpha if region is None else (region & alpha)
    L = luma(picture[..., :3].astype(float))
    k = colour_keys(picture)
    edge = np.zeros_like(alpha)
    for dy, dx in N4:
        edge |= ~shifted(alpha, dy, dx, False)
    black = alpha & (L < BLACK)
    inner = region & ~edge & ~black
    same = np.zeros_like(alpha)
    nmax = np.full(L.shape, -1.0)
    nmin = np.full(L.shape, 999.0)
    for dy, dx in N8:
        same |= shifted(k, dy, dx, -2) == k
    for dy, dx in N4:
        nl = shifted(np.where(alpha, L, np.nan), dy, dx, np.nan)
        nmax, nmin = np.fmax(nmax, nl), np.fmin(nmin, nl)
    speck = inner & ~same
    between = speck & (L <= nmax + 2) & (L >= nmin - 2)
    n8 = np.full(L.shape, -1.0)
    for dy, dx in N8:
        n8 = np.fmax(n8, shifted(np.where(alpha, L, np.nan), dy, dx, np.nan))
    lines = region & ~edge & (L < 0.55 * n8) & (n8 > 60)
    ul = inner & (shifted(black | ~alpha, 1, 0, True) | shifted(black | ~alpha, 0, 1, True))
    dr = inner & (shifted(black | ~alpha, -1, 0, True) | shifted(black | ~alpha, 0, -1, True))
    a, b = ul & ~dr, dr & ~ul
    redge = region & edge
    n = max(1, inner.sum())
    return {"pixels": int(region.sum()), "colours": int(len(np.unique(k[region]))) if region.any() else 0,
            "speck": float(speck.sum() / n), "speck_between": float(between.sum() / n),
            "line_depth": float(np.median(L[lines] / n8[lines])) if lines.any() else np.nan,
            "edge_light": float(L[a].mean() - L[b].mean()) if a.any() and b.any() else np.nan,
            "outline_black": float((L[redge] < 64).mean()) if redge.any() else np.nan}


def learn(sprites, looks=None, colours=(78, 69, 58, 76)):
    """the official outfits measured with metrics(): medians over every frame (base + both addons)"""
    import json
    import os
    from PIL import Image
    from outfit_parts import colourize, frame_of
    if looks is None:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tibia-outfits.json")
        looks = [int(k) for k in json.load(open(path))["outfits"]]
    rows = []
    for look in looks:
        for f in FRAMES:
            img = np.zeros((64, 64, 4), np.uint8)
            for addon in (0, 1, 2):
                c = np.array(colourize(frame_of(sprites, look, f, addon=addon), frame_of(sprites, look, f, addon=addon, layer=1), colours))
                img[c[..., 3] > 0] = c[c[..., 3] > 0]
            if img[..., 3].any():
                rows.append(metrics(img))
    return {key: float(np.nanmedian([r[key] for r in rows])) for key in rows[0]}


if __name__ == "__main__":
    import sys
    sys.path.insert(0, sys.argv[2])
    from tibia_sprites import TibiaSprites
    print(learn(TibiaSprites(sys.argv[1], sys.argv[2])))
