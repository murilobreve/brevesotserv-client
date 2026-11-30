# Paper doll v5 "matchlegs": every legs and feet item's MOULD picked by look from the legs library.
#
# The live moulds of legs and feet (paperdoll_molds.auto_mould) take a donor out of a small pool by the item's name
# and its id. Here every one of the 302 donor variants of the legs library (tibia-legs-library.npz: every male
# outfit and addon of the game, its lower body on the Citizen's skeleton) is a candidate, and the one chosen is the
# one that, PAINTED as the client paints it (paperdoll_molds: grey template x palette colour per mask channel, the
# colours from the item's icon), looks most like the icon:
#   shape   trousers / skirt / shorts / baggy, from the icon's silhouette (a gap between the legs, how long, how
#           wide at the hem) and the name (a prior: "kilt" is a skirt, "shorts" end at the knee); the donor's from its
#           legs piece over 4 ways and walking: shin and thigh cover, the gap between the legs filled, cloth spilling
#           past the figure, how much of the shin a tall boot takes from the trousers
#   boots   the boot's height: one boot of the icon's pair (paperdoll_legs.one_boot) against how far up the shin the
#           donor's boot climbs; sandals (bare toes) and slippers by name
#   look    the icon's surface (lines, dither, shine: plate or cloth) against the donor's (library features)
#   colour  the painted candidate (facing south, the way an icon is drawn) and the icon on one grid (6x8 cells for
#           legs, 5 bands for a boot): coverage and colour per cell, and the share of each of the item's colours;
#           every assignment of the item's colours to the donor's mask channels is tried and the best kept, so a
#           belt, knee cops or a cuff of a second colour land where the icon has them
#
#   make_x5(sprites, entry) -> paperdoll_molds.Moulded from paperdoll_x5_matchlegs.json, or None
#   build(sprites, entries) -> table rows   (python paperdoll_x5_matchlegs.py build [ids])   writes the json
#   ranked(sprites, entry) -> [(score, variant, colours, channels, parts)]   the candidates, best first
import itertools
import json
import os
import sys

import numpy as np
from scipy import ndimage

import paperdoll_molds as M
import paperdoll_v4_retrieval_legs as L
from outfit_parts import FRAMES, luma

HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = os.path.join(HERE, "paperdoll_x5_matchlegs.json")
SOUTH = (2, False, 0, False)
STANDING = [(w, False, 0, False) for w in range(4)]
WALKING = [(w, True, p, False) for w in (1, 2, 3) for p in (2, 6)]
LEG_BANDS = 6  # bands along a leg of trousers (waist to hem)
BANDS = 4  # bands along a boot (its top to its toe)
GRID_FRAMES = STANDING + [(1, True, 2, False), (2, True, 6, False)]
_cache = {}


def variants():
    return L.library()["variants"]


def mould_of(v, region):
    look, _, add = variants()[v]
    return (int(look), tuple(int(a) for a in add.split("+")) if add != "0" else (), region)


# ------------------------------------------------------------------ the donors

def donor(sprites, v):
    """a variant's legs and feet pieces (as paperdoll_molds.piece cuts them) and their shape"""
    key = ("donor", v)
    if key in _cache:
        return _cache[key]
    out = {"legs": {}, "feet": {}}
    shin, thigh, gap, spill, boot_top, bare, fcover, lcount, fcount, boot_px = [], [], [], [], [], [], [], [], [], []
    stray = []
    chans = {"legs": {}, "feet": {}}
    lib_labs = L.library()["labs"]
    for frame in STANDING + WALKING:
        for region in ("legs", "feet"):
            pic, ch = M.piece(sprites, mould_of(v, region), frame)
            out[region][frame] = (pic, ch)
            for c in (1, 2, 3, 4):
                chans[region][c] = chans[region].get(c, 0) + int(((ch == c) & (pic[..., 3] > 0)).sum())
        lp = out["legs"][frame][0][..., 3] > 0
        fp = out["feet"][frame][0][..., 3] > 0
        cit = L.citizen_alpha(sprites, frame)
        low = L.lower_body(sprites, frame) & cit
        t = L.shin_t(frame)
        shin_px = low & (t > 0.25) & (t < 0.8)
        thigh_px = low & (t < -0.2)
        shin.append((lp & shin_px).sum() / max(1, shin_px.sum()))
        thigh.append((lp & thigh_px).sum() / max(1, thigh_px.sum()))
        spill.append((lp & ~ndimage.binary_dilation(cit)).sum() / max(1, low.sum()))
        hull = ndimage.binary_closing(cit | ~ndimage.binary_dilation(low, iterations=3), iterations=3)
        hole = ~cit & ndimage.binary_dilation(low, iterations=2) & hull
        if hole.sum() >= 3:
            gap.append((lp & hole).sum() / max(1, hole.sum()))
        near = ndimage.binary_dilation(cit, iterations=2)
        loose = 0
        for m in (lp, fp):  # pieces lying mostly off the figure (a sword's tip, a staff, a tail)
            lab_, n = ndimage.label(m, structure=np.ones((3, 3)))
            for k in range(1, n + 1):
                comp = lab_ == k
                if (comp & near).sum() < 0.5 * comp.sum():
                    loose += int(comp.sum())
        stray.append(loose)
        lcount.append(lp.sum())
        fcount.append(fp.sum())
        if frame in STANDING:
            fz = L.citizen_zones(sprites, frame) == 4
            fcover.append((fp & fz & cit).sum() / max(1, (fz & cit).sum()))
            lab = L.full(lib_labs[v, FRAMES.index(frame)])
            bare.append(((lab == L.SKIN) & fz).sum() / max(1, (fz & cit).sum()))
            if fp.any():
                boot_top.append(float(np.percentile(t[fp], 4)))
                boot_px.append(fp.sum())
    shape = {"shin": float(np.mean(shin)), "thigh": float(np.mean(thigh)), "gap": float(np.mean(gap)) if gap else 0.0,
             "spill": float(np.mean(spill)), "bare": float(np.mean(bare)), "fcover": float(np.mean(fcover)),
             "boot_h": float(np.clip(1 - np.mean(boot_top), 0, 1.2)) if boot_top else 0.0,
             "legs_px": float(np.mean(lcount)), "feet_px": float(np.mean(fcount)),
             "legs_min": float(np.min(lcount)), "stray": float(np.max(stray)), "feet_min": float(np.min(fcount))}
    for region in ("legs", "feet"):
        order = sorted(((n, c) for c, n in chans[region].items() if n >= 6), reverse=True)
        shape[region + "_channels"] = [c for _, c in order]
    _cache[key] = (out, shape)
    return _cache[key]


def legcoord(frame):
    """per pixel: the nearer leg (0 the wearer's right, 1 his left) and t along it (0 the hip, 1 the knee,
    2 the ankle, past 2 the foot; negative above the hip)"""
    key = ("legcoord", frame)
    if key in _cache:
        return _cache[key]
    j = L.joints()[frame]
    gy, gx = np.mgrid[0:64, 0:64] + 0.5
    best_d, best_t, side = np.full((64, 64), 1e9), np.zeros((64, 64)), np.zeros((64, 64), int)
    for k, s in enumerate("rl"):
        pts = [np.array(j[s + n], float) for n in ("_hip", "_knee", "_ankle", "_toe")]
        for seg in range(3):
            a, b = pts[seg], pts[seg + 1]
            v = b - a
            t = ((gx - a[0]) * v[0] + (gy - a[1]) * v[1]) / max(1e-6, v @ v)
            lo = -1.5 if seg == 0 else 0.0
            hi = 1.5 if seg == 2 else 1.0
            tc = np.clip(t, lo, hi)
            d = (gx - a[0] - tc * v[0]) ** 2 + (gy - a[1] - tc * v[1]) ** 2
            closer = d < best_d
            best_d = np.where(closer, d, best_d)
            best_t = np.where(closer, seg + tc, best_t)
            side = np.where(closer, k, side)
    _cache[key] = (side, best_t)
    return _cache[key]


def grid_parts(frames, bands):
    """pieces of several frames on one grid (2 legs x bands along the leg, the bands spread over the piece's own
    reach along the leg): per cell the pixel count, per channel the summed grey template (0..1) and its count, the
    summed baked colour. A painted cell's colour is linear in the palette colours."""
    n = 2 * bands
    count, baked, grey, chn = np.zeros(n), np.zeros((n, 3)), {}, {}
    ts = []
    for frame, (pic, ch) in frames.items():
        alpha = pic[..., 3] > 0
        if alpha.any():
            ts.append(legcoord(frame)[1][alpha])
    if not ts:
        return None
    ts = np.concatenate(ts)
    t0, t1 = np.percentile(ts, 2), np.percentile(ts, 98) + 1e-3
    for frame, (pic, ch) in frames.items():
        alpha = pic[..., 3] > 0
        if not alpha.any():
            continue
        side, t = legcoord(frame)
        # the drawn lines (outline, seams: dark unmasked pixels) are not the piece's colour
        lines = (ch == 0) & (luma(pic[..., :3].astype(float)) < L.LINE)
        ys, xs = np.nonzero(alpha & ~lines)
        band = np.clip(((t[ys, xs] - t0) / (t1 - t0) * bands).astype(int), 0, bands - 1)
        cell = side[ys, xs] * bands + band
        rgb = pic[ys, xs, :3].astype(float) / 255.0
        c = ch[ys, xs]
        count += np.bincount(cell, minlength=n)
        for k in (1, 2, 3, 4):
            sel = c == k
            if sel.any():
                chn[k] = chn.get(k, 0) + int(sel.sum())
                g = np.stack([np.bincount(cell[sel], weights=rgb[sel, j], minlength=n) for j in range(3)], 1)
                grey[k] = grey.get(k, 0) + g
        sel = c == 0
        baked += np.stack([np.bincount(cell[sel], weights=rgb[sel, j], minlength=n) for j in range(3)], 1) * 255.0
    total = count.sum()
    return {"count": count, "cover": count / max(1.0, count.max()), "grey": grey, "baked": baked, "chn": chn,
            "baked_share": float(1 - sum(chn.values()) / max(1.0, total))}


def parts(sprites, v, region):
    key = ("parts", v, region)
    if key not in _cache:
        pieces, _ = donor(sprites, v)
        _cache[key] = grid_parts({f: pieces[region][f] for f in GRID_FRAMES}, BANDS if region == "feet" else LEG_BANDS)
    return _cache[key]


def relief(sprites, v, region):
    """how much the donor's piece is drawn in relief: plates, rims and highlights (metal) against smooth cloth.
    (lines inside the piece, the spread of its template's brightness, its highlights)"""
    key = ("relief", v, region)
    if key in _cache:
        return _cache[key]
    pieces, _ = donor(sprites, v)
    lines, spread, high = [], [], []
    for f in GRID_FRAMES:
        pic, ch = pieces[region][f]
        alpha = pic[..., 3] > 0
        if alpha.sum() < 6:
            continue
        inner = alpha & ndimage.binary_erosion(alpha)
        lum = luma(pic[..., :3].astype(float))
        if inner.sum() < 4:
            continue
        lines.append(float((lum[inner] < 60).mean()))
        body = inner & (lum >= 60)
        if body.sum() >= 4:
            l = lum[body]
            spread.append(float(np.std(l) / max(1.0, np.mean(l))))
            high.append(float((l > 0.92 * l.max()).mean()) if l.max() > 200 else 0.0)
    _cache[key] = {"lines": float(np.mean(lines)) if lines else 0.0, "spread": float(np.mean(spread)) if spread else 0.0,
                   "high": float(np.mean(high)) if high else 0.0}
    return _cache[key]


def boot_one(pic, ch):
    """the front boot of a pair facing south: the larger of the two feet pieces (the right half when they touch)"""
    alpha = pic[..., 3] > 0
    lab, n = ndimage.label(alpha, structure=np.ones((3, 3)))
    if n >= 2:
        sizes = ndimage.sum(alpha, lab, range(1, n + 1))
        keep = lab == (np.argmax(sizes) + 1)
    else:
        ys, xs = np.nonzero(alpha)
        if not len(xs):
            return pic, ch
        mid = (xs.min() + xs.max() + 1) // 2
        keep = alpha.copy()
        keep[:, :mid] = False
    p, c = pic.copy(), ch.copy()
    p[~keep] = 0
    c[~keep] = 0
    return p, c


# ------------------------------------------------------------------ the icon

def icon_desc(sprites, entry):
    from paperdoll_kit import IconTexture, icon
    from paperdoll_legs import one_boot
    iid = entry["id"]
    a = np.array(icon(sprites, iid)).astype(np.float32)
    alpha = a[..., 3] > 0
    lum = luma(a[..., :3])
    edge = alpha & ~ndimage.binary_erosion(alpha)
    body = alpha & ~(edge & (lum < 50))
    d = {"feat": L.icon_features(sprites, iid), "colours": M.icon_colours(sprites, iid, 4)}
    ys, xs = np.nonzero(alpha)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    d["aspect"] = (y1 - y0) / max(1, x1 - x0)
    # the gap between the legs: rows of the lower half where the figure is two runs apart
    lower = alpha[y0 + (y1 - y0) // 2:y1, x0:x1]
    two = 0
    for row in lower:
        runs = np.diff(np.concatenate([[0], row.astype(int), [0]]))
        starts = np.nonzero(runs == 1)[0]
        ends = np.nonzero(runs == -1)[0]
        if len(starts) >= 2 and (starts[1:] - ends[:-1]).max() >= 2:
            two += 1
    d["split"] = two / max(1, len(lower))
    # the hem: width of the last quarter against the top quarter (a skirt flares, trousers keep two legs)
    if entry["slot"] == "feet":
        tex = IconTexture.of(sprites, iid)
        b = one_boot(tex) if tex.w >= 6 else None
        if b is None:
            b = tex
        rgb = np.concatenate([b.rgb, b.alpha[..., None] * 255.0], -1).astype(np.uint8)
        d["boot_rgba"] = rgb
        d["grid"] = icon_grid(rgb, BANDS, 1)
    else:
        rgba = a.copy()
        rgba[~body] = 0
        d["grid"] = icon_grid(rgba.astype(np.uint8), LEG_BANDS)
    pix = a[body][:, :3]
    d["pixels"] = pix[luma(pix) > 30] if (luma(pix) > 30).sum() > 8 else pix
    return d


def icon_grid(rgba, bands, halves=2):
    """the icon on the grid of grid_parts: its left half is the wearer's right leg (a boot: one column)"""
    alpha = rgba[..., 3] > 0
    ys, xs = np.nonzero(alpha)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    colour = alpha & (luma(rgba[..., :3].astype(float)) >= 40)  # its drawn lines are not its colour
    if colour.sum() >= 8:
        ys, xs = np.nonzero(colour)
    band = np.clip(((ys - y0) * bands) // max(1, y1 - y0), 0, bands - 1)
    side = np.clip(((xs - x0) * halves) // max(1, x1 - x0), 0, halves - 1) if halves == 2 else np.zeros_like(xs)
    cell = side * bands + band
    n = 2 * bands
    count = np.bincount(cell, minlength=n).astype(float)
    rgb = rgba[ys, xs, :3].astype(float)
    mean = np.stack([np.bincount(cell, weights=rgb[:, j], minlength=n) for j in range(3)], 1) / np.maximum(count, 1)[:, None]
    if halves == 1:  # one boot for both feet
        count[bands:], mean[bands:] = count[:bands], mean[:bands]
    return {"cover": count / max(1.0, count.max()), "mean": mean, "count": count}


# ------------------------------------------------------------------ the name as a prior

def words(name, *ws):
    import re
    return any(re.search(r"\b" + w, name) for w in ws)


def legs_kind(entry, d):
    name = entry["name"].lower()
    if words(name, "kilt", "skirt", "sarong", "loincloth", "faulds", "culet", "leg piece", "soulstrider"):
        return "skirt"
    if words(name, "pantaloon", "culottes"):
        return "baggy"
    if words(name, "shorts", "breeches", "lederhosen"):
        # breeches can be to the ankle (the icon says)
        return "shorts" if d["aspect"] < 1.15 else "trousers"
    if d["split"] < 0.25 and d["aspect"] < 1.2:
        return "skirt"
    return "trousers"


TARGETS = {
    # shin cover, thigh cover, gap filled, spill
    "trousers": (0.95, 0.95, 0.0, 0.0),
    "skirt": (None, 0.9, 0.6, 0.25),
    "shorts": (0.1, 0.9, 0.05, 0.03),
    "baggy": (0.55, 0.95, 0.25, 0.08),
}


def feet_kind(entry):
    name = entry["name"].lower()
    if words(name, "sandal", "footwrap"):
        return "sandals"
    if words(name, "slipper", "shoe", "calcei", "galoshes", "soles", "dreamwalker"):
        return "shoes"
    return "boots"


# ------------------------------------------------------------------ scoring

# the donors as earlier agents and the owner sorted them by eye (paperdoll_v4_retrieval_legs.POOLS,
# paperdoll_molds.LEGS_POOLS / FEET_POOLS and its hand-set table), and the long trousers measured here: a prior,
# every variant still competes
def _pool(*names):
    out = set()
    for n in names:
        for look, add in L.POOLS.get(n, ()):
            out.add((int(look), add))
    return out


def _molds(pools, *names):
    out = set()
    for n in names:
        for look, addons, _ in pools.get(n, ()):
            out.add((look, "+".join(map(str, addons)) or "0"))
    return out


CLASS = {
    "cloth": _pool("cloth") | _molds(M.LEGS_POOLS, "cloth", "leather") | {(931, "0"), (931, "1"), (1251, "0"),
                                                                           (1251, "1"), (619, "0"), (1386, "0")},
    "plate": _pool("plate") | _molds(M.LEGS_POOLS, "plate", "golden", "scale") | {(268, "0"), (1581, "0")},
    "skirt": _pool("skirt", "ragged skirt") | _molds(M.LEGS_POOLS, "skirt", "fur"),
    "shorts": _pool("shorts"),
    "baggy": _pool("baggy") | {(146, "1")},
    "boots": _pool("boots") | _molds(M.FEET_POOLS, "boots", "fur"),
    "metal boots": _pool("metal boots") | _molds(M.FEET_POOLS, "metal", "golden", "scale"),
    "shoes": _molds(M.FEET_POOLS, "shoes") | {(128, "0"), (1251, "0"), (931, "0")},
    "sandals": _pool("sandals"),
    "fur": _molds(M.LEGS_POOLS, "fur") | _molds(M.FEET_POOLS, "fur") | {(143, "0"), (143, "1")},
}
SHARE = 0.3  # the weight of the colours' shares (icon against the donor's channels)
PRIOR = 0.35  # what being in the item's class is worth
PRIOR_METAL = 0.6  # metal: plain cloth matches a one-colour icon best, but loses the plates
LIGHT = 1.0  # the weight of lightness against hue and chroma in the colour distance (a light boot vanishes on skin)


def item_class(sprites, entry, d):
    from paperdoll_kit import palette
    from paperdoll_legs import metallic
    if M.kind_of(entry) == "fur":
        d["metal"] = False
        return "fur"
    metal = metallic(entry["name"], palette(sprites, entry["id"])) or M.kind_of(entry) in ("plate", "golden", "scale",
                                                                                          "metal")
    d["metal"] = metal
    if entry["slot"] == "legs":
        kind = legs_kind(entry, d)
        if kind == "trousers":
            return "plate" if metal else "cloth"
        return kind
    kind = feet_kind(entry)
    if kind == "boots":
        return "metal boots" if metal else "boots"
    return kind


def lab(rgb):
    return M._lab(np.clip(rgb, 0, 255))


def shape_score(entry, d, shape, feats):
    """how unlike the item the donor's shape is (0 alike), the reasons"""
    s, why = 0.0, {}
    if entry["slot"] == "legs":
        kind = legs_kind(entry, d)
        sh, th, gp, sp = TARGETS[kind]
        if shape["legs_min"] < 25 or shape["legs_px"] < 60:
            return 99.0, {"empty": 1}
        if kind == "trousers":  # to the ankle: shins covered, legs apart, nothing hanging past the figure
            # (greaves may stop at a tall boot: the item's boots cover the shin)
            why["shin"] = (0.8 if d.get("metal") else 2.0) * max(0.0, 0.8 - shape["shin"])
            why["gap"] = 1.0 * max(0.0, shape["gap"] - 0.4)
            why["spill"] = 3.0 * max(0.0, shape["spill"] - 0.06)
        elif kind == "baggy":  # wide, to the calf
            why["shin"] = 1.2 * max(0.0, 0.5 - shape["shin"])
            why["gap"] = 0.8 * max(0.0, 0.35 - shape["gap"])
            why["spill"] = 2.0 * max(0.0, shape["spill"] - 0.15)
        elif kind == "shorts":  # to the knee or above, bare shins (a tall boot is the feet item's)
            why["shin"] = 2.0 * max(0.0, shape["shin"] - 0.3)
            why["gap"] = 1.0 * max(0.0, shape["gap"] - 0.45)
            why["spill"] = 3.0 * max(0.0, shape["spill"] - 0.08)
        else:  # a skirt: the gap between the legs filled, a hem past the figure
            why["gap"] = 2.0 * max(0.0, 0.55 - shape["gap"])
            why["spill"] = 2.0 * max(0.0, 0.12 - shape["spill"]) + 1.5 * max(0.0, shape["spill"] - 0.45)
        why["thigh"] = 1.5 * max(0.0, 0.88 - shape["thigh"])
        why["kind"] = 0.0
        d["kind"] = kind
    else:
        kind = feet_kind(entry)
        d["kind"] = kind
        if shape["feet_min"] < 6 or shape["feet_px"] < 16:
            return 99.0, {"empty": 1}
        # the icon's boot: shoes 17-20 px high, to the middle of the shin 23-25, to the knee 27 (0..1 from 17 to 27);
        # the donor's: where its boot begins on the shin (the Citizen's shoe 0.45, the Hunter's boots 0.96)
        # (and how tall one boot of the icon is for its width: a shaft drawn in perspective is short and wide)
        height = 0.5 * float(np.clip(d["feat"]["height"] * 1.25, 0, 1)) + \
            0.5 * float(np.clip((d["feat"]["ratio"] - 1.2) / 0.8, 0, 1))
        name = entry["name"].lower()
        if words(name, "haste", "wing", "firewalker", "flame", "magma"):
            height = min(height, 0.5)
        if kind != "boots":
            height = min(height, 0.25)
        donor_h = float(np.clip((shape["boot_h"] - 0.45) / 0.5, 0, 1))
        why["height"] = 2.0 * abs(donor_h - height)
        why["cover"] = 1.2 * max(0.0, 0.85 - shape["fcover"])
        why["small"] = 0.6 * max(0.0, 60 - shape["feet_px"]) / 60  # a boot of a few pixels does not read
        why["bare"] = (1.0 * max(0.0, 0.15 - shape["bare"]) + 0.5 * max(0.0, shape["bare"] - 0.5)) if kind == "sandals" \
            else 2.0 * shape["bare"]
    # what the donor holds or wears hanging off him (a sword's tip, a tail, a cape) in some frame: not a garment
    why["stray"] = 0.1 * max(0.0, shape["stray"] - 1)
    f, i = feats, d["feat"]
    why["surface"] = 1.2 * abs(f["lines"] - i["lines"]) + 0.6 * abs(f["busy"] - i["busy"]) + 0.5 * abs(f["shine"] - i["shine"])
    return float(sum(why.values())), why


def colour_score(entry, d, parts_s, chans):
    """the best assignment of the item's colours to the donor's channels and its score (0 alike)"""
    pal = M.palette_rgb()
    cols = list(dict.fromkeys(d["colours"]))[:4]
    g = d["grid"]
    icol = lab(g["mean"])
    icov = g["cover"]
    ipix = lab(d["pixels"])
    ilab = lab(pal[cols])
    # the icon's share of each item colour (its pixels to the nearest of them, lifted as icon_colours does)
    lifted = lab(np.clip(d["pixels"] * 1.25, 0, 255))
    ishare = np.bincount(np.argmin(((lifted[:, None] - ilab[None]) ** 2).sum(-1), 1), minlength=len(cols)) / len(lifted)
    p = parts_s
    count = np.maximum(p["count"], 1)
    chans = [c for c in chans if c in p["grey"]] or list(p["grey"])
    best = None
    for assign in itertools.product(range(len(cols)), repeat=len(chans)):
        if len(chans) and 0 not in assign:
            continue  # the item's main colour is somewhere
        tot = p["baked"].copy()
        share = np.zeros(len(cols))
        for c, a in zip(chans, assign):
            tot += p["grey"][c] * pal[cols[a]]
            share[a] += p["chn"][c]
        mean = tot / count[:, None]
        both = (icov > 0.25) & (p["cover"] > 0.25)
        dl = lab(mean) - icol
        dist = np.sqrt((dl[:, 0] * LIGHT) ** 2 + dl[:, 1] ** 2 + dl[:, 2] ** 2)
        cdist = float((dist * both).sum() / max(1, both.sum())) / 40.0
        # the masked share of colours against the icon's (by cells)
        ms = share / max(1e-6, share.sum())
        sdist = float(np.abs(ms - ishare).sum()) * 0.5 * (1 - p["baked_share"])
        cdist += SKIN_WEIGHT * float(on_skin(p, mean))
        score = cdist + SHARE * sdist
        if best is None or score < best[0]:
            best = (score, [cols[a] for a in assign], {"colour": cdist, "share": sdist})
    if best is None:  # all baked
        mean = p["baked"] / count[:, None]
        both = (icov > 0.25) & (p["cover"] > 0.25)
        dl = lab(mean) - icol
        dist = np.sqrt((dl[:, 0] * LIGHT) ** 2 + dl[:, 1] ** 2 + dl[:, 2] ** 2)
        cdist = float((dist * both).sum() / max(1, both.sum())) / 40.0
        best = (cdist + 0.3, [], {"colour": cdist, "share": 0.5})
    return best


SKIN_TONES = np.array([[221, 173, 122], [184, 138, 93], [166, 120, 74]], float)  # the paper doll body's legs
SKIN_NEAR = 45.0  # Lab distance under which a piece starts to vanish on the bare skin around it


def on_skin(p, mean):
    """a piece that would vanish on the body's skin: 0 (apart) to 1 (the skin's colour); mean (..., cells, 3)"""
    w = p["count"] / max(1.0, p["count"].sum())
    whole = (mean * w[:, None]).sum(-2)
    d = np.sqrt(((lab(whole)[..., None, :] - lab(SKIN_TONES)) ** 2).sum(-1)).min(-1)
    return np.clip(1 - d / SKIN_NEAR, 0, 1)


SKIN_WEIGHT = 1.0


def cell_dist(d, p, mean):
    """the mean colour distance (Lab, /40) over the cells both the icon and the piece cover; mean may be (..., cells, 3)"""
    g = d["grid"]
    both = (g["cover"] > 0.25) & (p["cover"] > 0.25)
    dl = lab(mean) - lab(g["mean"])
    dist = np.sqrt((dl[..., 0] * LIGHT) ** 2 + dl[..., 1] ** 2 + dl[..., 2] ** 2)
    return (dist * both).sum(-1) / max(1, both.sum()) / 40.0


def refined(d, p, chans, colours, rounds=2):
    """the colours of the donor's channels moved, one channel at a time, to the palette colour that brings the
    painted piece nearest the icon cell by cell (the item's colours from the icon are only where it starts: a
    template darker or lighter than the icon's shading takes a lighter or darker colour of the same hue)"""
    pal = M.palette_rgb()
    chans = [c for c in chans if c in p["grey"]]
    if not chans:
        return colours, None
    cur = dict(zip(chans, colours))
    count = np.maximum(p["count"], 1)[:, None]
    score = None
    for _ in range(rounds):
        for c in chans:
            base = p["baked"].copy()
            for o in chans:
                if o != c:
                    base = base + p["grey"][o] * pal[cur[o]]
            means = (base[None] + p["grey"][c][None] * pal[:, None, :]) / count[None]
            scores = cell_dist(d, p, means) + SKIN_WEIGHT * on_skin(p, means)
            # small channels (a few pixels) keep a colour of the item: no colour for them alone
            if p["chn"].get(c, 0) < 0.08 * sum(p["chn"].values()):
                continue
            same = np.arange(len(pal)) % 19 == cur[c] % 19  # the palette's columns are hues, its rows lightness
            scores = np.where(same, scores, np.inf)
            k = int(np.argmin(scores))
            cur[c], score = k, float(scores[k])
    return [cur[c] for c in chans], score


def silhouette_score(d, p):
    a, b = d["grid"]["cover"], p["cover"]
    return float(np.abs(a - b).mean()) * 1.5


REFINE_TOP = 0  # candidates whose colours are refined (refined(); evaluated: the colour nearest the icon's mean
# is often a brown or grey that vanishes on the skin, worse than the icon's own lit colour: off)
MARGIN = 0.08  # how much nearer the icon an assignment of colours must be to replace the default painting


def ranked(sprites, entry, top=None):
    region = entry["slot"]
    d = icon_desc(sprites, entry)
    feats = L.all_features(sprites)
    klass = item_class(sprites, entry, d)
    members = CLASS.get(klass, set())
    out = []
    for v in range(len(variants())):
        pieces, shape = donor(sprites, v)
        s_shape, why = shape_score(entry, d, shape, feats[v])
        if s_shape >= 99:
            continue
        p = parts(sprites, v, region)
        if p is None:
            continue
        # painted as paperdoll_molds paints it by default (the icon's colours, the largest to the largest channel
        # facing south; the channels it leaves out stay grey); for legs, every assignment of the item's colours to
        # all the donor's channels too, kept when clearly nearer the icon (boots: a few pixels, the default reads)
        order = default_order(sprites, v, region)
        s_col, cwhy = paint_score(d, p, order, [d["colours"][min(i, len(d["colours"]) - 1)] for i in range(len(order))])
        colours, chans = None, None
        if region == "legs":
            s_alt, alt, awhy = colour_score(entry, d, p, shape[region + "_channels"])
            if s_alt < s_col - MARGIN:
                s_col, colours, chans, cwhy = s_alt, alt, shape[region + "_channels"], dict(awhy, assigned=1.0)
        s_sil = 0.0
        look, _, add = variants()[v]
        prior = 0.0 if (int(look), add) in members else (PRIOR_METAL if d.get("metal") else PRIOR)
        total = s_shape + s_col + s_sil + prior
        why = dict(why, **cwhy, prior=prior)
        out.append((total, v, colours, chans, why))
    out.sort(key=lambda r: r[0])
    if REFINE_TOP:  # the best candidates with their colours refined, ranked again (off: see refined())
        out = _refine_all(sprites, entry, d, out[:REFINE_TOP]) + out[REFINE_TOP:]
    return out[:top] if top else out


def default_order(sprites, v, region):
    key = ("order", v, region)
    if key not in _cache:
        _cache[key] = M.channel_order(sprites, mould_of(v, region))
    return _cache[key]


def paint_score(d, p, chans, colours):
    """a painting's score: cell colours against the icon's, vanishing on skin, the shares of the colours"""
    pal = M.palette_rgb()
    count = np.maximum(p["count"], 1)[:, None]
    tot = p["baked"].copy()
    painted = dict(zip(chans, colours))
    for c, g in p["grey"].items():
        tot = tot + g * pal[painted.get(c, 0)]  # a channel left out keeps its grey (palette 0 is white)
    mean = tot / count
    cd = float(cell_dist(d, p, mean)) + SKIN_WEIGHT * float(on_skin(p, mean))
    return cd, {"colour": cd}


def _refine_all(sprites, entry, d, rows):
    region = entry["slot"]
    out = []
    for total, v, colours, chans, why in rows:
        p = parts(sprites, v, region)
        new, cd = refined(d, p, chans, colours)
        if cd is not None and cd < why["colour"]:
            total += cd - why["colour"]
            why = dict(why, colour=cd, refined=1.0)
            colours = new
        out.append((total, v, colours, chans, why))
    out.sort(key=lambda r: r[0])
    return out


def row_of(sprites, entry, pick=None):
    r = pick or ranked(sprites, entry, 1)[0]
    total, v, colours, chans, why = r
    look, addons, region = mould_of(v, entry["slot"])
    row = {"look": look, "addons": list(addons), "region": region, "name": entry["name"],
           "donor": variants()[v][1], "score": round(total, 3)}
    if chans and colours:
        row["colours"] = [int(c) for c in colours]
        row["channels"] = [int(c) for c in chans]
    return row


def build(sprites, entries, path=TABLE):
    table = load_table(path)
    for e in entries:
        if e["slot"] not in ("legs", "feet"):
            continue
        if e["slot"] == "feet" and words(e["name"].lower(), "fish tail"):
            continue  # not a boot: the live engine draws the tail
        table[str(e["id"])] = row_of(sprites, e)
        print(e["id"], e["name"], table[str(e["id"])]["donor"], table[str(e["id"])]["score"], flush=True)
    json.dump(table, open(path, "w"), indent=1)
    return table


def load_table(path=TABLE):
    return json.load(open(path)) if os.path.exists(path) else {}


def make_x5(sprites, entry):
    """the item's layer from the table (a paperdoll_molds.Moulded), or None (not legs/feet or not in the table)"""
    if entry["slot"] not in ("legs", "feet"):
        return None
    table = _cache.get("table")
    if table is None:
        table = _cache["table"] = load_table()
    if str(entry["id"]) not in table:
        return None
    return M.make_mould(sprites, entry, table)


if __name__ == "__main__":
    S = "/tmp/claude-0/-home-user/982a56b6-c70a-5d10-ad60-91d56c2c99f2/scratchpad"
    import paperdoll_all as A
    A._init("/home/user/brevesotserv-client/data/things/1525", S + "/mapper", os.path.join(HERE, "tibia-body.json"))
    from paperdoll_kit import catalog
    sp = A._state["sprites"]
    cat = [e for e in catalog(sp, "/home/user/brevesotserv/data/items/items.xml") if e["slot"] in ("legs", "feet")]
    if len(sys.argv) > 2:
        ids = {int(x) for x in sys.argv[2].split(",")}
        cat = [e for e in cat if e["id"] in ids]
    build(sp, cat)
