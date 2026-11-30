# An automatic CRITIC of paper doll layers (exploration x5, "critic"): how much a layer (72 frames, worn over the
# naked body) looks like OFFICIAL Tibia outfit art, how well it matches its item's icon, and what is BROKEN in it.
#
#   score(frames, entry, body)  -> dict: "score" 0..100 (higher is better), "official" 0..1, "icon" 0..1 (None
#                                  without an icon), "broken" [problems], "features" {...}, "notes" [...]
#   broken(frames, entry, body) -> [problem, ...]   (empty list: nothing broken)
#       frames: dict frame -> 64x64x4 uint8 (outfit_parts.FRAMES keys; all 72, or at least FEATURE_FRAMES)
#       entry:  a paperdoll_kit.catalog entry (id, name, slot; "behind": the ways the layer is drawn behind the
#               body, as paperdoll_all.render sets it; if absent the slot's default is used), or None
#       body:   paperdoll.Body (paperdoll_all._state["body"])
#
# What "official" means here was LEARNT (learn(), paperdoll_x5_critic.json) from every male outfit drawn on the
# Citizen's skeleton (tibia-outfits.json "fits"): the curated headgear of their addons (tibia-headgear-v4.npz), their
# torso / robe / trousers / boots cut as paperdoll_molds cuts them, and their addon objects lying off the body (the
# carried group: swords, staffs, shields, wings), each painted as the client paints outfits (palette colours, half
# of them the colours of a random catalog icon). Against them: what our older engines draw (paperdoll_head/body/
# legs/carried .choose), the live carried layers, and official pieces DEGRADED in one known way (noise, blur,
# outline lost, frame jitter, flat tones, per-frame recolouring).
#   Per layer ~30 numbers (frame_features / temporal_features): outline darkness where the layer meets the
#   background, colours per pixel, luma gap between tones, single-pixel specks, mean size of same-colour clusters,
#   neighbour colour changes, high-frequency luma, light from the top left, saturation, silhouette compactness,
#   spurs, pinholes, components, and over the walk: pixel count and centre jumps beyond the body's own, palette
#   stability from phase to phase and from way to way.
#   official = 0.85 P(official) of a small logistic model (numpy, on the features standardised by the official
#   pieces of the layer's group, with |z| terms) + 0.15 typicality exp(-mean clipped z^2 / 4).
#   icon = colour likeness to the item's icon: the icon's and the layer's colours as weighted k-means centres in
#   Lab (L weighted 0.6), a symmetric weighted chamfer distance, exp(-d / ICON_SIGMA).
#   score = 100 * (0.6 official + 0.4 icon) minus 12 per broken problem (worn layers); official only w/o an icon.
# BROKEN checks (calibrated so that the official pieces fire < 3%): empty (whole, or facing a way), vanishing
# while walking, a held object inside a worn layer (a long thin piece or one in the hand, out of the figure),
# a detached / floating piece, covering the face (any non-head layer; a head layer hiding the whole face when its
# name is not a closed helmet / mask / visor), spilling into the wrong body zone, reading as a flat black blob.
#
#   python paperdoll_x5_critic.py learn                 builds the dataset + model (paperdoll_x5_critic.json/.npz)
#   python paperdoll_x5_critic.py validate              held-out ranking + obvious cases (prints, writes json)
#   python paperdoll_x5_critic.py catalog [OUT_DIR]     scores every live layer, writes scores.json/csv + sheets
import json
import os
import sys

import numpy as np
from scipy import ndimage

from outfit_parts import FRAMES, luma

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.join(HERE, "paperdoll_x5_critic.json")
DATASET = os.path.join(HERE, "paperdoll_x5_critic.npz")
GROUP = {"head": "head", "body": "body", "legs": "legs", "feet": "feet", "weapon": "carried", "shield": "carried"}
GROUPS = ["head", "body", "legs", "feet", "carried"]
STANDING = [(w, False, 0, False) for w in range(4)]
WALK_S = [(2, True, p, False) for p in range(8)]
WALK_E = [(1, True, p, False) for p in range(8)]
MOUNTED = [(1, False, 0, True), (2, False, 0, True)]
FEATURE_FRAMES = STANDING + WALK_S + WALK_E + MOUNTED
DARK = 64
EIGHT = np.ones((3, 3), bool)
WAYS = "NESW"
ICON_SIGMA = 18.0  # replaced by the learnt value in the model

_cache = {}
CACHE_DIR = "/tmp/claude-0/-home-user/982a56b6-c70a-5d10-ad60-91d56c2c99f2/scratchpad/pd/x5/critic/cache"


# ------------------------------------------------------------------ the body around a layer

def ctx(body, f):
    """the body in one frame: figure, zones spread to every pixel, distance to the figure / hands, face"""
    key = ("ctx", id(body), f)
    if key not in _cache:
        b = body.base(f)
        fig = b["alpha"]
        zones = b["zones"].astype(np.int32)
        if (zones > 0).any():
            _, (iy, ix) = ndimage.distance_transform_edt(zones == 0, return_indices=True)
            zfull = zones[iy, ix]
        else:
            zfull = zones
        hands = zones == 5
        face = b["face"]
        core = face.copy()
        if face.any():  # the eyes' part of the face: its upper rows (a collar may cover the chin, the neck)
            ys = np.nonzero(face)[0]
            core &= np.arange(64)[:, None] <= ys.min() + 0.55 * (ys.max() - ys.min())
        _cache[key] = {
            "fig": fig, "zones": zfull, "face": face, "face_core": core, "picture": b["picture"],
            "dist": ndimage.distance_transform_edt(~fig) if fig.any() else np.full((64, 64), 99.0),
            "hand_d": ndimage.distance_transform_edt(~hands) if hands.any() else np.full((64, 64), 99.0),
            "n": int(fig.sum()), "centre": np.array(np.nonzero(fig)).mean(1) if fig.any() else np.zeros(2),
        }
    return _cache[key]


def default_behind(slot):
    return [1, 2] if slot in ("weapon", "shield") else []


# ------------------------------------------------------------------ per frame numbers

def _sh(a, dy, dx, fill=False):
    out = np.full_like(a, fill)
    h, w = a.shape[:2]
    ys, yd = (slice(0, h - dy), slice(dy, h)) if dy >= 0 else (slice(-dy, h), slice(0, h + dy))
    xs, xd = (slice(0, w - dx), slice(dx, w)) if dx >= 0 else (slice(-dx, w), slice(0, w + dx))
    out[yd, xd] = a[ys, xs]
    return out


N4 = ((0, 1), (1, 0), (0, -1), (-1, 0))
N8 = N4 + ((1, 1), (1, -1), (-1, 1), (-1, -1))


def keys_of(layer):
    p = layer.astype(np.int64)
    return (p[..., 0] << 16) | (p[..., 1] << 8) | p[..., 2]


def _hsv(rgb):
    a = np.asarray(rgb, float) / 255.0
    mx, mn = a.max(-1), a.min(-1)
    s = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    d = np.maximum(mx - mn, 1e-6)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) / 6.0
    return h, s, mx


FRAME_FEATS = ["outline_dark", "bodyline_dark", "colours", "colours_rel", "tone_gap", "speck", "cluster",
               "noise", "hf", "mean_luma", "std_luma", "dark_share", "light", "sat", "hue_spread",
               "compact", "spurs", "pinholes", "comps", "tiny_comps", "off_body"]
TEMP_FEATS = ["count_jump", "count_jump_max", "centre_jump", "palette_walk", "palette_ways", "visible_ways"]
FEATS = FRAME_FEATS + TEMP_FEATS


def frame_features(layer, c):
    a = layer[..., 3] > 0
    n = int(a.sum())
    if n < 4:
        return None
    rgb = layer[..., :3].astype(float)
    lum = luma(rgb)
    dark = lum < DARK
    inner = a & ~dark
    ni = int(inner.sum())
    fig = c["fig"]
    bg = ~a & ~fig
    any_bg = np.zeros_like(a)
    any_body = np.zeros_like(a)
    for dy, dx in N4:
        any_bg |= _sh(bg, dy, dx, True)
        any_body |= _sh(~a & fig, dy, dx, False)
    edge_bg = a & any_bg
    edge_body = a & any_body & ~edge_bg
    out = {}
    out["outline_dark"] = float(dark[edge_bg].mean()) if edge_bg.any() else 1.0
    out["bodyline_dark"] = float(dark[edge_body].mean()) if edge_body.any() else 0.5
    k = keys_of(layer)
    if ni >= 3:
        ik = k[inner]
        uk, inv, cnt = np.unique(ik, return_inverse=True, return_counts=True)
        out["colours"] = float(len(uk))
        out["colours_rel"] = float(len(uk) / np.sqrt(ni))
        ul = np.unique(np.round(lum[inner]))
        out["tone_gap"] = float(np.median(np.diff(ul))) if len(ul) > 1 else 40.0
        same8 = np.zeros_like(a)
        for dy, dx in N8:
            same8 |= (_sh(k, dy, dx, -1) == k) & _sh(a, dy, dx, False)
        out["speck"] = float((inner & ~same8).sum() / ni)
        # same-colour clusters (4-connected): mean size
        regions = 0
        for key in uk:
            _, nr = ndimage.label(inner & (k == key))
            regions += nr
        out["cluster"] = float(ni / max(1, regions))
        diff, pairs = 0, 0
        for dy, dx in ((0, 1), (1, 0)):
            both = inner & _sh(inner, dy, dx, False)
            pairs += int(both.sum())
            diff += int((both & (_sh(k, dy, dx, -1) != k)).sum())
        out["noise"] = diff / max(1, pairs)
        w = ndimage.uniform_filter(inner.astype(float), 3)
        m = ndimage.uniform_filter(np.where(inner, lum, 0.0), 3) / np.maximum(w, 1e-6)
        out["hf"] = float(np.abs(lum - m)[inner].mean())
        out["mean_luma"] = float(lum[inner].mean())
        out["std_luma"] = float(lum[inner].std())
        ys, xs = np.nonzero(inner)
        proj = -(xs - xs.mean()) - (ys - ys.mean())  # toward the top left
        if proj.std() > 0.5 and lum[inner].std() > 1:
            out["light"] = float(np.corrcoef(proj, lum[inner])[0, 1])
        else:
            out["light"] = 0.0
        h, s, v = _hsv(rgb[inner])
        out["sat"] = float(s.mean())
        wgt = s + 1e-6
        z = (wgt * np.exp(2j * np.pi * h)).sum() / wgt.sum()
        out["hue_spread"] = float(1 - abs(z))
    else:
        for name in ("colours", "colours_rel", "tone_gap", "speck", "cluster", "noise", "hf", "mean_luma",
                     "std_luma", "light", "sat", "hue_spread"):
            out[name] = np.nan
    out["dark_share"] = float((a & dark).sum() / n)
    perim = 0
    for dy, dx in N4:
        perim += int((a & ~_sh(a, dy, dx, False)).sum())
    out["compact"] = float(perim / (2 * np.sqrt(np.pi * n)))
    nb = sum(_sh(a, dy, dx, False).astype(int) for dy, dx in N8)
    out["spurs"] = float((a & (nb <= 1)).sum() / np.sqrt(n))
    holes = ndimage.binary_fill_holes(a) & ~a
    hl, nh = ndimage.label(holes)
    small = 0
    if nh:
        sizes = ndimage.sum(holes, hl, range(1, nh + 1))
        small = int((sizes <= 2).sum())
    out["pinholes"] = float(small)
    lab, nc = ndimage.label(a, structure=EIGHT)
    sizes = ndimage.sum(a, lab, range(1, nc + 1)) if nc else np.zeros(0)
    out["comps"] = float((sizes >= 3).sum())
    out["tiny_comps"] = float((sizes <= 2).sum())
    out["off_body"] = float((c["dist"][a] > 2.5).mean())
    return out


def temporal_features(frames, body, behind):
    out = {}
    jumps, cjumps = [], []
    for seq in (WALK_S, WALK_E):
        if not all(f in frames for f in seq):
            continue
        ns = [int((frames[f][..., 3] > 0).sum()) for f in seq]
        bs = [ctx(body, f)["n"] for f in seq]
        mean = max(1.0, float(np.mean(ns)))
        for i in range(len(seq)):
            j = (i + 1) % len(seq)
            jb = abs(bs[i] - bs[j]) / max(1.0, float(np.mean(bs)))
            jumps.append(max(0.0, abs(ns[i] - ns[j]) / mean - jb))
            a0, a1 = frames[seq[i]][..., 3] > 0, frames[seq[j]][..., 3] > 0
            if a0.sum() >= 3 and a1.sum() >= 3:
                c0, c1 = np.array(np.nonzero(a0)).mean(1), np.array(np.nonzero(a1)).mean(1)
                b0, b1 = ctx(body, seq[i])["centre"], ctx(body, seq[j])["centre"]
                cjumps.append(max(0.0, float(np.linalg.norm((c1 - c0) - (b1 - b0)))))
    out["count_jump"] = float(np.mean(jumps)) if jumps else 0.0
    out["count_jump_max"] = float(np.max(jumps)) if jumps else 0.0
    out["centre_jump"] = float(np.mean(cjumps)) if cjumps else 0.0

    def palette(f):
        layer = frames[f]
        a = (layer[..., 3] > 0) & (luma(layer[..., :3].astype(float)) >= DARK)
        if a.sum() < 3:
            return set()
        uk, cnt = np.unique(keys_of(layer)[a], return_counts=True)
        return set(uk[cnt >= 2].tolist())

    def jacc(p, q):
        return len(p & q) / max(1, len(p | q)) if (p or q) else 1.0

    walk = []
    for seq in (WALK_S, WALK_E):
        if all(f in frames for f in seq):
            ps = [palette(f) for f in seq]
            walk += [jacc(ps[i], ps[(i + 1) % len(ps)]) for i in range(len(ps))]
    out["palette_walk"] = float(np.mean(walk)) if walk else 1.0
    ways = [palette(f) for f in STANDING if f in frames]
    pw = [jacc(ways[i], ways[j]) for i in range(len(ways)) for j in range(i + 1, len(ways))]
    out["palette_ways"] = float(np.mean(pw)) if pw else 1.0
    vis = 0
    for f in STANDING:
        if f in frames:
            a = frames[f][..., 3] > 0
            if f[0] in behind:
                a = a & ~ctx(body, f)["fig"]
            vis += int(a.sum() >= 6)
    out["visible_ways"] = float(vis)
    return out


def features(frames, body, behind=()):
    rows = []
    for f in FEATURE_FRAMES:
        if f in frames:
            r = frame_features(np.asarray(frames[f]), ctx(body, f))
            if r is not None:
                rows.append(r)
    out = {}
    for name in FRAME_FEATS:
        vals = [r[name] for r in rows if not np.isnan(r[name])]
        out[name] = float(np.median(vals)) if vals else np.nan
    out.update(temporal_features(frames, body, behind))
    return out


# ------------------------------------------------------------------ the model

def load_model(path=MODEL):
    if "model" not in _cache:
        _cache["model"] = json.load(open(path)) if os.path.exists(path) else None
    return _cache["model"]


def design(feats, group, model):
    """the classifier's inputs: z by the group's official pieces, clipped, and |z|"""
    st = model["stats"][group]
    z = []
    for name in FEATS:
        v = feats.get(name, np.nan)
        med, iqr = st[name]
        zz = 0.0 if v is None or np.isnan(v) else (v - med) / iqr
        z.append(float(np.clip(zz, -6, 6)))
    z = np.array(z)
    onehot = np.array([1.0 if g == group else 0.0 for g in GROUPS])
    return np.concatenate([z, np.abs(z), onehot])


def typicality(x):
    z = x[:len(FEATS)]
    return float(np.exp(-np.mean(np.minimum(z ** 2, 16.0)) / 4.0))


def _sigmoid(t):
    return 1.0 / (1.0 + np.exp(-np.clip(t, -30, 30)))


def fit_logistic(X, y, w=None, l2=1.0, rounds=30):
    """L2 logistic regression by Newton's method: weights (last = bias)"""
    X1 = np.hstack([X, np.ones((len(X), 1))])
    w = np.ones(len(y)) if w is None else w
    beta = np.zeros(X1.shape[1])
    reg = l2 * np.eye(X1.shape[1])
    reg[-1, -1] = 1e-6
    for _ in range(rounds):
        p = _sigmoid(X1 @ beta)
        g = X1.T @ (w * (p - y)) + reg @ beta
        H = (X1 * (w * p * (1 - p))[:, None]).T @ X1 + reg
        step = np.linalg.solve(H, g)
        beta -= step
        if np.abs(step).max() < 1e-6:
            break
    return beta


def predict(beta, x):
    return float(_sigmoid(np.append(x, 1.0) @ np.asarray(beta)))


W_P = 0.85  # held out: P alone separates generated best, typicality adds a little on degraded art


def official_of(feats, group, model, fold=None):
    x = design(feats, group, model)
    beta = model["beta"] if fold is None else model["folds"][fold]
    p = predict(beta, x)
    t = typicality(x)
    return W_P * p + (1 - W_P) * t, p, t


# ------------------------------------------------------------------ the icon

def _lab(rgb):
    from paperdoll_molds import _lab as lab
    return lab(rgb)


def colour_centres(pixels, k=4, rounds=10):
    """weighted k-means of the pixels in Lab (L x 0.6): centres, weights (sum 1)"""
    pixels = np.asarray(pixels, float)
    if len(pixels) == 0:
        return np.zeros((0, 3)), np.zeros(0)
    keys = (pixels[:, 0].astype(int) << 16) | (pixels[:, 1].astype(int) << 8) | pixels[:, 2].astype(int)
    uk, idx, cnt = np.unique(keys, return_index=True, return_counts=True)
    pts = _lab(pixels[idx]) * np.array([0.6, 1, 1])
    wts = cnt.astype(float)
    k = min(k, len(pts))
    cen = [pts[np.argmax(wts)]]
    while len(cen) < k:
        d = np.min([((pts - c) ** 2).sum(1) for c in cen], 0) * wts
        cen.append(pts[int(np.argmax(d))])
    cen = np.array(cen)
    for _ in range(rounds):
        lab = np.argmin(((pts[:, None] - cen[None]) ** 2).sum(-1), 1)
        for j in range(k):
            if (lab == j).any():
                cen[j] = np.average(pts[lab == j], axis=0, weights=wts[lab == j])
    lab = np.argmin(((pts[:, None] - cen[None]) ** 2).sum(-1), 1)
    ww = np.bincount(lab, weights=wts, minlength=k)
    return cen, ww / ww.sum()


def icon_centres(sprites, item_id):
    key = ("icon", item_id)
    if key not in _cache:
        from paperdoll_kit import icon
        p = np.array(icon(sprites, item_id)).astype(float)
        px = p[p[..., 3] > 0][:, :3]
        keep = px[luma(px) > 38]
        if len(keep) >= 8:
            px = keep
        _cache[key] = colour_centres(px, 4)
    return _cache[key]


def layer_centres(frames):
    px = []
    for f in STANDING:
        if f in frames:
            layer = np.asarray(frames[f])
            a = layer[..., 3] > 0
            p = layer[a][:, :3].astype(float)
            px.append(p[luma(p) > 38])
    px = np.concatenate(px) if px else np.zeros((0, 3))
    return colour_centres(px, 4)


def chamfer(ca, wa, cb, wb):
    if len(ca) == 0 or len(cb) == 0:
        return 99.0
    d = np.sqrt(((ca[:, None] - cb[None]) ** 2).sum(-1))
    return float(0.5 * (wa @ d.min(1)) + 0.5 * (wb @ d.min(0)))


def icon_match(frames, sprites, item_id, centres=None):
    ci, wi = icon_centres(sprites, item_id)
    cl, wl = centres if centres is not None else layer_centres(frames)
    d = chamfer(ci, wi, cl, wl)
    model = load_model()
    sigma = model["icon_sigma"] if model else ICON_SIGMA
    missing = []
    if len(cl):
        dist = np.sqrt(((ci[:, None] - cl[None]) ** 2).sum(-1)).min(1)
        for c, w, dd in zip(ci, wi, dist):
            chroma = float(np.hypot(c[1], c[2]))
            if w >= 0.15 and chroma >= 20 and dd >= 28:
                missing.append(c)
    return float(np.exp(-d / sigma)), d, len(missing)


# ------------------------------------------------------------------ broken

# a head layer hiding the whole face is broken only for headgear that leaves the face free: a quarter of the
# official headgear (closed helms, masks, animal heads) hides it, so a closed helmet may
OPEN_KINDS = {"open", "crown", "hat", "cap", "brim", "turban", "pirate", "santa", "jester", "hood"}
OPEN_WORDS = ("mining", "leather", "chain", "brass", "viking", "soldier", "studded", "legion", "dwarven", "damaged",
              "broken", "glasses", "spectacles", "monocle", "earmuff", "bandana", "headband", "tiara", "circlet")


def open_faced(entry):
    if not entry or entry.get("slot") != "head":
        return False
    import re
    from paperdoll_molds import kind_of
    name = entry.get("name", "")
    return kind_of(entry) in OPEN_KINDS or any(re.search(r"\b" + w, name) for w in OPEN_WORDS)


# a non-head layer over this share of the face's upper part, by way: the official torsos (cut as paperdoll_molds
# cuts them) cover at most 0.15 of it facing south and 0.55 facing east / west (collars, the shoulder in profile)
FACE_SHARE = {0: 1.0, 1: 0.7, 2: 0.3, 3: 0.7}


def _shape(comp):
    ys, xs = np.nonzero(comp)
    if len(xs) < 2:
        return float(len(xs)), 1.0
    pts = np.stack([xs, ys], 1).astype(float)
    pts -= pts.mean(0)
    ev, vec = np.linalg.eigh(np.cov(pts.T) + 1e-6 * np.eye(2))
    along, across = pts @ vec[:, 1], pts @ vec[:, 0]
    return float(along.max() - along.min() + 1), float(across.max() - across.min() + 1)


def held_object(layer, c):
    """components of a worn layer that are something held: out of the figure and long and thin, or in the hand"""
    a = layer[..., 3] > 0
    lum = luma(layer[..., :3].astype(float))
    solid = a & (lum >= DARK)
    parts, n = ndimage.label(solid, structure=EIGHT)
    found = np.zeros_like(a)
    for i in range(1, n + 1):
        comp = parts == i
        size = int(comp.sum())
        if size < 4:
            continue
        d = c["dist"][comp]
        out_frac, dmax = float((d > 1.5).mean()), float(d.max())
        hand = float(c["hand_d"][comp].min())
        length, width = _shape(comp)
        stick = length >= 9 and width <= 3.5
        bad = stick and out_frac >= 0.5 and dmax >= 4
        bad |= out_frac >= 0.7 and dmax >= 4 and hand <= 2 and size <= 60
        if bad:
            found |= comp
    return found


def detached(layer, c):
    """components (>= 3 px) floating off the figure, not touching the layer's main piece"""
    a = layer[..., 3] > 0
    parts, n = ndimage.label(a, structure=EIGHT)
    if n == 0:
        return np.zeros_like(a)
    sizes = ndimage.sum(a, parts, range(1, n + 1))
    near = ndimage.binary_dilation(c["fig"], structure=EIGHT)
    found = np.zeros_like(a)
    for i in range(1, n + 1):
        comp = parts == i
        if sizes[i - 1] < 3:
            continue
        on = float((comp & near).sum() / sizes[i - 1])
        if on < 0.2 and c["dist"][comp].min() >= 2:
            found |= comp
    return found


def icon_light(body, entry):
    """the 90th percentile HSV value of the item's icon (its outline left out); 255 without an icon"""
    sprites = getattr(body, "sprites", None)
    if entry is None or sprites is None or entry.get("id") not in getattr(sprites, "objects", {}):
        return 255.0
    key = ("icon_light", entry["id"])
    if key not in _cache:
        from paperdoll_kit import icon
        p = np.array(icon(sprites, entry["id"])).astype(float)
        px = p[p[..., 3] > 0][:, :3]
        lum, value = luma(px), px.max(1)
        _cache[key] = float(np.percentile(value[lum > 38], 90)) if (lum > 38).sum() >= 4 else 0.0
    return _cache[key]


def broken(frames, entry, body, detail=False):
    """what is broken in a layer: a list of short problems (empty when none). detail=True also returns
    {problem: (frame, mask)} where it was found, for marking on a sheet"""
    slot = (entry or {}).get("slot", "body")
    name = (entry or {}).get("name", "")
    behind = (entry or {}).get("behind", default_behind(slot))
    worn = slot in ("head", "body", "legs", "feet")
    problems, where = [], {}

    def add(text, f=None, mask=None):
        if text not in problems:
            problems.append(text)
            if f is not None:
                where[text] = (f, mask)

    counts = {f: int((np.asarray(frames[f])[..., 3] > 0).sum()) for f in frames}
    total = sum(counts.get(f, 0) for f in FEATURE_FRAMES)
    if total < 12:
        add("empty layer")
        return (problems, where) if detail else problems
    # empty facing a way (seen as drawn: behind the body where the client draws it so)
    vis = {}
    for f in STANDING:
        if f in frames:
            a = np.asarray(frames[f])[..., 3] > 0
            if f[0] in behind:
                a = a & ~ctx(body, f)["fig"]
            vis[f] = int(a.sum())
    if vis:
        top = max(vis.values())
        for f, v in vis.items():
            limit = max(5, 0.08 * top) if worn else 3
            if v < limit and not (not worn and f[0] in behind):
                add("empty facing %s" % WAYS[f[0]], f)
    # vanishing while walking
    for seq in (WALK_S, WALK_E):
        ns = [counts.get(f, 0) for f in seq]
        if len(ns) == 8 and np.median(ns) >= 15:
            low = int(np.argmin(ns))
            if ns[low] < 0.35 * np.median(ns):
                add("vanishes while walking %s" % WAYS[seq[0][0]], seq[low])
    # per frame checks
    face_cov = []
    for f in FEATURE_FRAMES:
        if f not in frames:
            continue
        layer = np.asarray(frames[f])
        c = ctx(body, f)
        a = layer[..., 3] > 0
        if a.sum() < 3:
            continue
        if worn:
            h = held_object(layer, c)
            if h.sum() >= 6:
                add("holds an object (weapon/staff) inside a worn layer", f, h)
        det = detached(layer, c)
        if det.sum() >= 3:
            add("detached piece floating off the body", f, det)
        on_top = f[0] not in behind
        if on_top and f in STANDING and c["face"].sum() >= 15:  # the face seen from the front or the side
            cov = a & c["face"]
            share = float(cov.sum() / c["face"].sum())
            face_cov.append((share, f, cov))
            core = a & c["face_core"]
            if slot != "head" and core.sum() > FACE_SHARE[f[0]] * c["face_core"].sum():
                add("covers the face", f, cov)
        if worn and f in STANDING:
            z = c["zones"]
            share = lambda zs: float(np.isin(z[a], zs).mean())  # noqa: E731
            if slot == "head" and share((3, 4)) > 0.08:
                add("head layer spills onto the legs", f, a & np.isin(z, (3, 4)))
            if slot == "legs" and share((1,)) > 0.05:
                add("legs layer spills onto the head", f, a & (z == 1))
            if slot == "feet" and share((1, 2)) > 0.15:
                add("feet layer spills onto the torso/head", f, a & np.isin(z, (1, 2)))
            if slot == "body" and share((1,)) > 0.30:
                add("body layer covers the head", f, a & (z == 1))
            if worn and float((c["dist"][a] > 4.5).mean()) > 0.30:
                add("sticks far out of the body", f, a & (c["dist"] > 4.5))
    if slot == "head" and face_cov:
        cov = max(face_cov, key=lambda t: t[0])
        if cov[0] >= 0.9 and open_faced(entry):
            add("hides the whole face", cov[1], cov[2])
    # a flat black blob
    px = []
    for f in STANDING:
        if f in frames:
            layer = np.asarray(frames[f])
            px.append(layer[layer[..., 3] > 0][:, :3].astype(float))
    px = np.concatenate(px)
    if len(px) >= 40:
        lum = luma(px)
        value = px.max(1)  # HSV value, not luma: a saturated red or purple is not dark
        if np.percentile(value, 90) < 75 and icon_light(body, entry) >= 120:
            add("reads as a black blob (the icon's light tones lost)")
        elif len(np.unique(np.round(lum))) <= 3:
            add("flat: 3 tones or fewer")
    return (problems, where) if detail else problems


# ------------------------------------------------------------------ the score

def score(frames, entry, body, fold=None):
    """the critic's verdict on one layer (see the header): a dict"""
    model = load_model()
    slot = (entry or {}).get("slot", "body")
    behind = (entry or {}).get("behind", default_behind(slot))
    group = GROUP.get(slot, "body")
    feats = features(frames, body, behind)
    out = {"features": feats, "group": group}
    if model is not None:
        if fold is None and entry is not None and str(entry.get("id")) in model.get("fold_of", {}):
            fold = model["fold_of"][str(entry["id"])]
        off, p, t = official_of(feats, group, model, fold)
    else:
        off, p, t = np.nan, np.nan, np.nan
    out.update(official=off, p_official=p, typical=t)
    sprites = getattr(body, "sprites", None)
    if entry is not None and sprites is not None and entry.get("id") in getattr(sprites, "objects", {}):
        ic, dist, missing = icon_match(frames, sprites, entry["id"])
        out.update(icon=ic, icon_dist=dist, icon_missing=missing)
    else:
        out.update(icon=None, icon_dist=None, icon_missing=0)
    probs = broken(frames, entry, body)
    out["broken"] = probs
    base = off if out["icon"] is None else 0.6 * off + 0.4 * out["icon"]
    notes = []
    z = dict(zip(FEATS, design(feats, group, model)[:len(FEATS)])) if model else {}
    for name, val in sorted(z.items(), key=lambda kv: -abs(kv[1]))[:3]:
        if abs(val) >= 2:
            notes.append("%s %s (z %+.1f)" % (name, "high" if val > 0 else "low", val))
    if out["icon_missing"]:
        notes.append("%d icon colour(s) missing" % out["icon_missing"])
    out["notes"] = notes
    out["score"] = float(100 * base - 12 * len(probs))
    if "empty layer" in probs:  # nothing to look at: no art, no likeness
        out.update(official=0.0, score=0.0)
    return out


# ------------------------------------------------------------------ learning: the dataset

def _frames_from(item, body):
    import paperdoll
    if hasattr(item, "frame"):
        return {f: np.asarray(item.frame(f)) for f in FEATURE_FRAMES}
    return {f: np.asarray(paperdoll.draw_item(body, item, f)) for f in FEATURE_FRAMES}


def _painted(picture, channel, colours):
    from paperdoll_molds import paint
    return paint(picture, channel, colours)


def official_pieces(sprites, rng, icon_sets):
    """(group, unit, frames) of the official pieces: headgear, torso, robe, trousers, boots, carried addon objects"""
    import paperdoll_molds as M
    from outfit_parts import frame_of, mask_labels
    looks = [int(k) for k, v in json.load(open(os.path.join(HERE, "tibia-outfits.json")))["outfits"].items()
             if v["sex"] == "male" and v.get("fits")]

    def colours_for(i):
        if i % 2 == 0:
            cs = icon_sets[rng.integers(len(icon_sets))]
        else:
            cs = list(rng.integers(0, 133, 4))
        return {ch: int(cs[j % len(cs)]) for j, ch in enumerate((1, 2, 3, 4))}

    count = 0
    # headgear (the curated library)
    index, frames, names = M.head_library()
    for key, i in index.items():
        cols = colours_for(count); count += 1
        fr = {}
        for f in FEATURE_FRAMES:
            a = frames[i, FRAMES.index(f)]
            fr[f] = _painted(a[..., :4], a[..., 4], cols)
        yield "head", "look%d" % key[0], fr, "head %d+%d" % key
    for look in looks:
        for region, group in (("body", "body"), ("robe", "body"), ("legs", "legs"), ("feet", "feet")):
            if region == "robe" and rng.random() > 0.35:
                continue
            mould = (look, (), region)
            try:
                fr = {}
                cols = colours_for(count); count += 1
                for f in FEATURE_FRAMES:
                    pic, ch = M.piece(sprites, mould, f)
                    fr[f] = _painted(pic, ch, cols)
            except Exception:
                continue
            if sum(int((fr[f][..., 3] > 0).sum()) for f in STANDING) < 40:
                continue
            yield group, "look%d" % look, fr, "%s %d" % (region, look)
        # the addons' objects off the body: the carried group
        for addon in (1, 2):
            fr, off = {}, []
            cols = colours_for(count); count += 1
            for f in FEATURE_FRAMES:
                p = np.array(frame_of(sprites, look, f, addon=addon).convert("RGBA"))
                m = mask_labels(frame_of(sprites, look, f, addon=addon, layer=1))
                pic = _painted(p, m, cols)
                fig = np.array(frame_of(sprites, 128, f).convert("RGBA"))[..., 3] > 0
                a = pic[..., 3] > 0
                # its components that mostly lie off the Citizen's figure
                parts, n = ndimage.label(a, structure=EIGHT)
                keep = np.zeros_like(a)
                for k in range(1, n + 1):
                    comp = parts == k
                    if comp.sum() >= 8 and (comp & ~ndimage.binary_dilation(fig, iterations=1)).sum() >= 0.4 * comp.sum():
                        keep |= comp
                pic[~keep] = 0
                fr[f] = pic
                off.append(int(keep.sum()))
            if np.median(off) >= 25:
                yield "carried", "look%d" % look, fr, "addon %d+%d" % (look, addon)


DEGRADE = ["noise", "blur", "nooutline", "jitter", "flat", "recolour"]


def degraded(frames, how, rng):
    out = {}
    for f, layer in frames.items():
        p = layer.astype(float).copy()
        a = p[..., 3] > 0
        lum = luma(p[..., :3])
        inner = a & (lum >= DARK)
        if how == "noise":
            p[inner, :3] += rng.normal(0, 16, (inner.sum(), 1))
        elif how == "blur":
            w = ndimage.uniform_filter(a.astype(float), 3)
            for ch in range(3):
                p[..., ch] = np.where(a, ndimage.uniform_filter(p[..., ch] * a, 3) / np.maximum(w, 1e-6), 0)
        elif how == "nooutline":
            if inner.any():
                _, (iy, ix) = ndimage.distance_transform_edt(~inner, return_indices=True)
                edge = a & ~inner
                p[edge, :3] = p[iy, ix][edge, :3] * 0.85
        elif how == "jitter":
            dy, dx = rng.integers(-2, 3, 2)
            p = np.roll(np.roll(p, dy, 0), dx, 1)
        elif how == "flat":
            if inner.any():
                q = np.clip(np.round((lum - 60) / 65), 0, 2)
                scale = (70 + q * 70) / np.maximum(lum, 1)
                p[inner, :3] = p[inner, :3] * scale[inner, None]
        elif how == "recolour":
            p[inner, :3] = p[inner, :3] * rng.uniform(0.6, 1.4, 3)
        out[f] = np.clip(p, 0, 255).astype(np.uint8)
    return out


def generated_layers(sprites, body, cat, rng, per_slot=45):
    """(group, unit, frames, label) of what our engines draw: the older engines' archetypes (worn slots), the live
    carried layers"""
    import importlib
    import paperdoll_all as A
    from paperdoll_kit import palette
    mods = {"head": "paperdoll_head", "body": "paperdoll_body", "legs": "paperdoll_legs", "feet": "paperdoll_legs",
            "weapon": "paperdoll_carried", "shield": "paperdoll_carried"}
    for slot, modname in mods.items():
        entries = [e for e in cat if e["slot"] == slot]
        pick = rng.choice(len(entries), min(per_slot if slot not in ("weapon",) else 2 * per_slot, len(entries)),
                          replace=False)
        module = importlib.import_module(modname)
        for i in pick:
            e = entries[int(i)]
            try:
                if slot in ("weapon", "shield"):
                    entry, stack, arch, _ = A.render(e)
                    if stack is None:
                        continue
                    fr = {f: stack[FRAMES.index(f)] for f in FEATURE_FRAMES}
                else:
                    item = module.choose(sprites, e, palette(sprites, e["id"]))
                    fr = _frames_from(item, body)
                    arch = getattr(item, "archetype", "?")
            except Exception as ex:  # noqa: F841
                continue
            yield GROUP[slot], "item%d" % e["id"], fr, "%s %d %s" % (slot, e["id"], str(arch)[:30])


def learn(sprites, body, out=MODEL, dataset=DATASET, log=sys.stderr):
    from paperdoll_kit import catalog
    from paperdoll_molds import icon_colours
    rng = np.random.default_rng(5)
    cat = catalog(sprites, "/home/user/brevesotserv/data/items/items.xml")
    worn = [e for e in cat if e["slot"] in ("head", "body", "legs", "feet")]
    icon_sets = [icon_colours(sprites, worn[int(i)]["id"]) for i in rng.choice(len(worn), 120, replace=False)]
    rows = []  # group, unit, label, kind, name, feats

    def add(group, unit, frames, label, kind, name):
        f = features(frames, body, default_behind("weapon") if group == "carried" else [])
        rows.append((group, unit, label, kind, name, [f[k] for k in FEATS]))

    n = 0
    for group, unit, fr, name in official_pieces(sprites, rng, icon_sets):
        add(group, unit, fr, 1, "official", name)
        if rng.random() < 0.45:
            how = DEGRADE[int(rng.integers(len(DEGRADE)))]
            add(group, unit, degraded(fr, how, rng), 0, "degraded:" + how, name)
        n += 1
        if n % 50 == 0:
            print("official", n, file=log, flush=True)
    for group, unit, fr, name in generated_layers(sprites, body, cat, rng):
        add(group, unit, fr, 0, "generated", name)
        n += 1
        if n % 50 == 0:
            print("generated", n, file=log, flush=True)
    np.savez_compressed(dataset, group=np.array([r[0] for r in rows]), unit=np.array([r[1] for r in rows]),
                        label=np.array([r[2] for r in rows]), kind=np.array([r[3] for r in rows]),
                        name=np.array([r[4] for r in rows]), feats=np.array([r[5] for r in rows], float))
    return fit(dataset, out, sprites, cat, log)


def fit(dataset=DATASET, out=MODEL, sprites=None, cat=None, log=sys.stderr, folds=5):
    d = np.load(dataset)
    group, unit, label, kind, F = d["group"], d["unit"], d["label"], d["kind"], d["feats"]
    stats = {}
    for g in GROUPS:
        sel = (group == g) & (label == 1)
        st = {}
        for j, name in enumerate(FEATS):
            v = F[sel, j]
            v = v[~np.isnan(v)]
            if len(v) < 5:
                v = F[label == 1, j]
                v = v[~np.isnan(v)]
            med = float(np.median(v))
            iqr = float(np.percentile(v, 75) - np.percentile(v, 25))
            every = F[label == 1, j]
            every = every[~np.isnan(every)]
            # a floor: a feature nearly constant in one group (a hat does not change while walking) must not
            # turn a small difference into a huge z
            spread = max(iqr / 1.35, 0.3 * float(np.std(every)), 0.05 * abs(med), 1e-3)
            st[name] = (med, spread)
        stats[g] = st
    model = {"stats": stats, "feats": FEATS, "groups": GROUPS, "icon_sigma": ICON_SIGMA}
    X = np.array([design(dict(zip(FEATS, F[i])), group[i], model) for i in range(len(F))])
    y = label.astype(float)
    # balance: each group's officials and non-officials weigh the same; degraded half as much as generated
    w = np.ones(len(y))
    for g in GROUPS:
        for lab in (0, 1):
            sel = (group == g) & (label == lab)
            if sel.any():
                w[sel] = 1.0 / sel.sum()
    w[np.char.startswith(kind.astype(str), "degraded")] *= 0.5
    w *= len(y) / w.sum()
    units = sorted(set(unit.tolist()))
    rng = np.random.default_rng(1)
    fold_unit = {u: int(rng.integers(folds)) for u in units}
    fold = np.array([fold_unit[u] for u in unit])
    model["folds"] = [fit_logistic(X[fold != k], y[fold != k], w[fold != k]).tolist() for k in range(folds)]
    model["beta"] = fit_logistic(X, y, w).tolist()
    # the catalog items that were training examples are scored by the fold that left them out
    model["fold_of"] = {u[4:]: fold_unit[u] for u in units if u.startswith("item")}
    model["unit_fold"] = fold_unit
    if sprites is not None and cat is not None:
        model["icon_sigma"] = calibrate_icon(sprites, cat, log)
    json.dump(model, open(out, "w"))
    _cache["model"] = model
    return model


def calibrate_icon(sprites, cat, log=sys.stderr, n=0):
    """sigma: the median colour distance of a live layer to its own icon (so a typical own match scores ~0.5)"""
    path = os.path.join(HERE, "paperdoll_x5_critic_icon.json")
    if os.path.exists(path):
        return float(json.load(open(path))["sigma"])
    return ICON_SIGMA


# ------------------------------------------------------------------ runner helpers

def setup():
    sys.path.insert(0, HERE)
    import paperdoll_all as A
    S = "/tmp/claude-0/-home-user/982a56b6-c70a-5d10-ad60-91d56c2c99f2/scratchpad"
    A._init("/home/user/brevesotserv-client/data/things/1525", S + "/mapper", os.path.join(HERE, "tibia-body.json"))
    return A._state["sprites"], A._state["body"]


def live_frames(entry):
    """the live layer of an entry exactly as paperdoll_all.render draws it: (frames dict, entry with behind)"""
    import paperdoll_all as A
    entry2, stack, arch, _ = A.render(entry)
    if stack is None:
        return None, entry2, arch
    return {f: stack[i] for i, f in enumerate(FRAMES)}, entry2, arch


# ------------------------------------------------------------------ the whole catalog, the sheets

SHEET_FRAMES = [(2, False, 0, False), (1, False, 0, False), (0, False, 0, False), (3, False, 0, False),
                (2, True, 2, False), (1, True, 5, False), (1, False, 0, True)]


def score_catalog(sprites, body, out_dir, log=sys.stderr):
    """every live layer of the catalog scored: out_dir/scores.json (resumable)"""
    from paperdoll_kit import catalog
    path = os.path.join(out_dir, "scores.json")
    done = json.load(open(path)) if os.path.exists(path) else {}
    cat = catalog(sprites, "/home/user/brevesotserv/data/items/items.xml")
    for k, e in enumerate(cat):
        if str(e["id"]) in done:
            continue
        try:
            fr, e2, arch = live_frames(e)
            if fr is None:
                done[str(e["id"])] = {"id": e["id"], "name": e["name"], "slot": e["slot"], "arch": arch,
                                      "error": True}
                continue
            s = score(fr, e2, body)
            cl, wl = layer_centres(fr)
        except Exception as ex:
            done[str(e["id"])] = {"id": e["id"], "name": e["name"], "slot": e["slot"], "arch": "error: %s" % ex,
                                  "error": True}
            continue
        done[str(e["id"])] = {"id": e["id"], "name": e["name"], "slot": e["slot"], "arch": arch,
                              "behind": e2.get("behind", []), "official": s["official"],
                              "p_official": s["p_official"], "typical": s["typical"], "icon_dist": s["icon_dist"],
                              "icon_missing": s["icon_missing"], "broken": s["broken"], "notes": s["notes"],
                              "features": s["features"], "centres": cl.tolist(), "weights": wl.tolist()}
        if k % 25 == 0:
            json.dump(done, open(path, "w"))
            print("scored", k, len(cat), file=log, flush=True)
    json.dump(done, open(path, "w"))
    return done


def rebroken(body, done, out_dir):
    """broken() again on the items flagged before (after the checks were made stricter)"""
    from paperdoll_kit import catalog
    cat = {e["id"]: e for e in catalog(body.sprites, "/home/user/brevesotserv/data/items/items.xml")}
    for r in done.values():
        if r.get("error") or not r["broken"]:
            continue
        fr, e2, _ = live_frames(cat[r["id"]])
        r["broken"] = broken(fr, e2, body)
    json.dump(done, open(os.path.join(out_dir, "scores.json"), "w"))
    return done


def finish(sprites, done, out_dir):
    """the icon sigma from the worn live layers' own distances (typical own match = 0.5), the final scores, the icon
    retrieval check, scores.csv"""
    rows = [r for r in done.values() if not r.get("error")]
    # worn layers only: a carried layer IS its icon resampled (distance ~0), it would make sigma meaningless
    d = np.array([r["icon_dist"] for r in rows if r["slot"] in ("head", "body", "legs", "feet")])
    sigma = float(np.median(d) / np.log(2))
    json.dump({"sigma": sigma}, open(os.path.join(HERE, "paperdoll_x5_critic_icon.json"), "w"))
    model = load_model()
    if model is not None:
        model["icon_sigma"] = sigma
        json.dump(model, open(MODEL, "w"))
    for r in rows:
        r["icon"] = float(np.exp(-r["icon_dist"] / sigma))
        r["score"] = float(100 * (0.6 * r["official"] + 0.4 * r["icon"]) - 12 * len(r["broken"]))
        if "empty layer" in r["broken"]:
            r["official"], r["score"] = 0.0, 0.0
    # retrieval: is the layer's own icon nearer than the other icons of its slot?
    ranks = {}
    for slot in sorted(set(r["slot"] for r in rows)):
        sr = [r for r in rows if r["slot"] == slot]
        ics = [icon_centres(sprites, r["id"]) for r in sr]
        pct = []
        for r in sr:
            cl, wl = np.array(r["centres"]), np.array(r["weights"])
            ds = np.array([chamfer(ci, wi, cl, wl) for ci, wi in ics])
            own = r["icon_dist"]
            pct.append(float((ds < own - 1e-9).mean()))
            r["icon_rank"] = pct[-1]
        ranks[slot] = {"median_rank_pct": float(np.median(pct)), "top5pct": float(np.mean(np.array(pct) <= 0.05)),
                       "n": len(sr)}
    json.dump(done, open(os.path.join(out_dir, "scores.json"), "w"))
    with open(os.path.join(out_dir, "scores.csv"), "w") as fh:
        fh.write("id,name,slot,score,official,p_official,typical,icon,icon_rank,broken,notes,archetype\n")
        for r in sorted(rows, key=lambda r: r["score"]):
            fh.write('%d,"%s",%s,%.1f,%.3f,%.3f,%.3f,%.3f,%.3f,"%s","%s","%s"\n' % (
                r["id"], r["name"], r["slot"], r["score"], r["official"], r["p_official"], r["typical"], r["icon"],
                r["icon_rank"], "; ".join(r["broken"]), "; ".join(r["notes"]), r["arch"]))
    return rows, sigma, ranks


def sheet(sprites, body, rows, path, title, per_col=2):
    """icon, S E N W standing, walking S, walking E, mounted E on the body, then the frame of the first problem
    with its pixels in magenta; under it the score, the parts, the problems"""
    from PIL import Image, ImageDraw, ImageFont
    import paperdoll_all as A
    from paperdoll_kit import catalog, icon
    cat = {e["id"]: e for e in catalog(sprites, "/home/user/brevesotserv/data/items/items.xml")}
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 11)
    z, crop = 2, 46
    cw = 32 * z + (len(SHEET_FRAMES) + 1) * crop * z + 12
    rh = crop * z + 30
    nrow = (len(rows) + per_col - 1) // per_col
    sh = Image.new("RGB", (per_col * cw, nrow * rh + 20), (88, 120, 60))
    d = ImageDraw.Draw(sh)
    d.text((4, 3), title, fill=(255, 255, 255), font=font)
    for k, r in enumerate(rows):
        x0, y0 = (k % per_col) * cw, 20 + (k // per_col) * rh
        e = cat[r["id"]]
        fr, e2, _ = live_frames(e)
        if fr is None:
            continue
        probs, where = broken(fr, e2, body, detail=True)
        ic = icon(sprites, r["id"]).resize((32 * z, 32 * z), Image.NEAREST)
        sh.paste(ic, (x0, y0), ic)
        pics = []
        for f in SHEET_FRAMES:
            pics.append(A.wearing(body, fr[f], f, e2.get("behind", [])))
        if where:
            f, mask = next(iter(where.values()))
            pic = A.wearing(body, fr[f], f, e2.get("behind", [])).copy()
            if mask is not None:
                pic[mask] = (255, 0, 255, 255)
            pics.append(pic)
        for j, p in enumerate(pics):
            im = Image.fromarray(p).crop((64 - crop, 64 - crop, 64, 64)).resize((crop * z, crop * z), Image.NEAREST)
            if j == len(SHEET_FRAMES):
                ImageDraw.Draw(sh).rectangle([x0 + 32 * z + j * crop * z, y0, x0 + 32 * z + (j + 1) * crop * z - 1,
                                              y0 + crop * z - 1], fill=(70, 60, 70))
            sh.paste(im, (x0 + 32 * z + j * crop * z, y0), im)
        d.text((x0 + 2, y0 + crop * z + 1), "#%d %d %s [%s] score %.0f  official %.2f  icon %.2f" % (
            r.get("rank", k + 1), r["id"], r["name"][:24], r["slot"], r["score"], r["official"], r["icon"]),
            fill=(255, 255, 255), font=font)
        txt = "; ".join(probs) if probs else "; ".join(r["notes"][:2])
        d.text((x0 + 2, y0 + crop * z + 14), txt[:110], fill=(255, 120, 120) if probs else (255, 230, 140),
               font=font)
    sh.save(path)
    return path


# ------------------------------------------------------------------ validation

def auc(pos, neg):
    pos, neg = np.asarray(pos, float), np.asarray(neg, float)
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    allv = np.concatenate([pos, neg])
    ranks = np.argsort(np.argsort(allv)) + 1.0
    return float((ranks[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def oof_dataset(model, dataset=DATASET):
    """every dataset row scored by the fold model that did not see its unit: official, p, typicality"""
    d = np.load(dataset)
    out = []
    for i in range(len(d["label"])):
        feats = dict(zip(FEATS, d["feats"][i]))
        fold = model["unit_fold"][str(d["unit"][i])]
        out.append(official_of(feats, str(d["group"][i]), model, fold))
    return d, np.array(out)


def obvious_cases(sprites, body, cat):
    """layers made obviously worse in one way: does the critic notice?"""
    rng = np.random.default_rng(3)
    results = []
    ids = [3357, 3351, 3557, 3554, 3264, 3409, 3366, 3386]
    for iid in ids:
        e = cat[iid]
        fr, e2, _ = live_frames(e)
        base = score(fr, e2, body)
        cases = {}
        cases["empty"] = {f: np.zeros_like(v) for f, v in fr.items()}
        cases["noise"] = degraded(fr, "noise", rng)
        cases["jitter"] = {f: np.roll(np.roll(v, int(rng.integers(-2, 3)), 0), int(rng.integers(-2, 3)), 1)
                           for f, v in fr.items()}
        # a staff in the hand: a 2-px grey shaft with its dark outline from the hand outward, 13 px long
        held = {}
        for f, v in fr.items():
            c = ctx(body, f)
            v2 = v.copy()
            hand = np.argwhere(c["hand_d"] == 0)
            if len(hand):
                y0, x0 = hand.mean(0)
                dy, dx = np.array([y0, x0]) - c["centre"]
                dy, dx = (dy, dx) / max(1e-6, np.hypot(dy, dx))
                shaft = np.zeros((64, 64), bool)
                for t in np.linspace(0, 13, 40):
                    y, x = int(round(y0 + dy * t)), int(round(x0 + dx * t))
                    shaft[max(0, y):y + 2, max(0, x):x + 2] = True
                rim = ndimage.binary_dilation(shaft, structure=EIGHT) & ~shaft
                v2[rim] = (20, 20, 20, 255)
                v2[shaft] = (175, 170, 160, 255)
            held[f] = v2
        cases["held_object"] = held
        face = {}
        for f, v in fr.items():
            v2 = v.copy()
            m = ndimage.binary_dilation(ctx(body, f)["face"], iterations=1)
            v2[m] = (90, 60, 40, 255)
            face[f] = v2
        cases["face_blob"] = face
        flo = {}
        for f, v in fr.items():
            v2 = v.copy()
            c = ctx(body, f)
            ys, xs = np.nonzero(c["dist"] >= 5)
            if len(ys):
                y, x = ys[len(ys) // 3], xs[len(xs) // 3]
                v2[max(0, y - 2):y + 2, max(0, x - 2):x + 2] = (150, 150, 150, 255)
            flo[f] = v2
        cases["floating"] = flo
        hue = {}
        for f, v in fr.items():
            v2 = v.copy()
            v2[..., :3] = v[..., [2, 0, 1]]
            hue[f] = v2
        cases["wrong_colours"] = hue
        row = {"id": iid, "name": e["name"], "base": {"score": base["score"], "official": base["official"],
                                                      "icon": base["icon"], "broken": base["broken"]}}
        for name, cf in cases.items():
            sc = score(cf, e2, body)
            row[name] = {"score": sc["score"], "official": sc["official"], "icon": sc["icon"],
                         "broken": sc["broken"]}
        results.append(row)
    return results


def official_false_alarms(sprites, body):
    """broken() on official pieces (they should be fine): share flagged per problem"""
    rng = np.random.default_rng(5)
    from paperdoll_molds import icon_colours
    from paperdoll_kit import catalog
    cat = catalog(sprites, "/home/user/brevesotserv/data/items/items.xml")
    worn = [e for e in cat if e["slot"] in ("head", "body", "legs", "feet")]
    icon_sets = [icon_colours(sprites, worn[int(i)]["id"]) for i in rng.choice(len(worn), 120, replace=False)]
    counts, total, flagged = {}, {}, []
    cache = os.path.join(CACHE_DIR, "official_worn.npz")
    if os.path.exists(cache):
        with np.load(cache) as z:
            arr = z["frames"]  # once: every access to an npz entry decompresses it again
            items = [(str(g), "", {f: arr[i, j] for j, f in enumerate(FEATURE_FRAMES)}, str(nm))
                     for i, (g, nm) in enumerate(zip(z["group"], z["name"]))]
    else:
        items = [it for it in official_pieces(sprites, rng, icon_sets) if it[0] != "carried"]
        os.makedirs(CACHE_DIR, exist_ok=True)
        np.savez_compressed(cache, group=np.array([it[0] for it in items]), name=np.array([it[3] for it in items]),
                            frames=np.array([[it[2][f] for f in FEATURE_FRAMES] for it in items]))
    for group, unit, fr, name in items:
        e = {"slot": group, "name": name, "behind": []}
        probs = broken(fr, e, body)
        total[group] = total.get(group, 0) + 1
        for p in probs:
            counts.setdefault(group, {}).setdefault(p, 0)
            counts[group][p] += 1
        if probs:
            flagged.append((name, probs))
    return {"total": total, "counts": counts, "flagged": flagged}


def validate(sprites, body, out_dir):
    from paperdoll_kit import catalog
    model = load_model()
    cat = {e["id"]: e for e in catalog(sprites, "/home/user/brevesotserv/data/items/items.xml")}
    report = {}
    d, oof = oof_dataset(model)
    group, label, kind = d["group"].astype(str), d["label"], d["kind"].astype(str)
    gen = kind == "generated"
    deg = np.char.startswith(kind, "degraded")
    a = {}
    for g in GROUPS + ["all"]:
        sel = np.ones(len(group), bool) if g == "all" else group == g
        row = {}
        for j, nm in enumerate(("official", "p", "typical")):
            row[nm + "_vs_generated"] = auc(oof[sel & (label == 1), j], oof[sel & gen, j])
            row[nm + "_vs_degraded"] = auc(oof[sel & (label == 1), j], oof[sel & deg, j])
        row["n"] = [int((sel & (label == 1)).sum()), int((sel & gen).sum()), int((sel & deg).sum())]
        a[g] = row
    for how in DEGRADE:
        a["degraded:" + how] = auc(oof[label == 1, 0], oof[kind == "degraded:" + how, 0])
    report["held_out_auc"] = a
    path = os.path.join(out_dir, "scores.json")
    if os.path.exists(path):
        live = [r for r in json.load(open(path)).values() if not r.get("error")]
        rank = {}
        for g in GROUPS:
            off = oof[(group == g) & (label == 1), 0]
            lv = np.array([r["official"] for r in live if GROUP[r["slot"]] == g])
            rank[g] = {"auc_official_above_live": auc(off, lv),
                       "official_median": float(np.median(off)), "live_median": float(np.median(lv)),
                       "share_official_above_live_median": float((off > np.median(lv)).mean()), "n_live": len(lv)}
        report["official_vs_live"] = rank
        # the older engines' drawing of an item against its live layer (a mould, mostly)
        live_by = {r["id"]: r for r in live}
        pairs = []
        for i in np.nonzero(gen)[0]:
            iid = int(str(d["unit"][i])[4:])
            if iid in live_by and live_by[iid]["slot"] in ("head", "body", "legs", "feet"):
                pairs.append((live_by[iid]["official"], oof[i, 0]))
        pairs = np.array(pairs)
        report["live_vs_old_engine"] = {"n": len(pairs), "live_better": float((pairs[:, 0] > pairs[:, 1]).mean()),
                                        "live_median": float(np.median(pairs[:, 0])),
                                        "old_median": float(np.median(pairs[:, 1]))}
    report["obvious"] = obvious_cases(sprites, body, cat)
    report["official_false_alarms"] = official_false_alarms(sprites, body)
    json.dump(report, open(os.path.join(out_dir, "validation.json"), "w"), indent=1, default=float)
    return report


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "demo"
    sprites, body = setup()
    if cmd == "learn":
        learn(sprites, body)
        print("model written", MODEL)
    elif cmd == "fit":
        from paperdoll_kit import catalog
        fit(DATASET, MODEL, sprites, catalog(sprites, "/home/user/brevesotserv/data/items/items.xml"))
        print("model written", MODEL)
    elif cmd == "catalog":
        out = sys.argv[2] if len(sys.argv) > 2 else "/tmp/claude-0/-home-user/982a56b6-c70a-5d10-ad60-91d56c2c99f2/scratchpad/pd/x5/critic"
        os.makedirs(out, exist_ok=True)
        done = score_catalog(sprites, body, out)
        if "--rebroken" in sys.argv:
            done = rebroken(body, done, out)
        rows, sigma, ranks = finish(sprites, done, out)
        print("icon sigma %.2f" % sigma, json.dumps(ranks))
        worst = sorted(rows, key=lambda r: r["score"])
        for i, r in enumerate(worst):
            r["rank"] = i + 1
        top = worst[:60]
        for part in range(0, 60, 30):
            print(sheet(sprites, body, top[part:part + 30], os.path.join(out, "worst_%02d.png" % (part // 30 + 1)),
                        "the 60 worst live layers (%d-%d), score = 100 (0.6 official + 0.4 icon) - 12 per problem"
                        % (part + 1, part + 30)))
        worn = [r for r in worst if r["slot"] in ("head", "body", "legs", "feet")][:30]
        print(sheet(sprites, body, worn, os.path.join(out, "worst_worn.png"),
                    "the 30 worst WORN layers (head, body, legs, feet), rank among all in #"))
        bad = [r for r in worst if r["broken"]]
        for part in range(0, len(bad), 40):
            print(sheet(sprites, body, bad[part:part + 40], os.path.join(out, "broken_%02d.png" % (part // 40 + 1)),
                        "every broken live layer (%d of %d)" % (part + 1, len(bad))))
    elif cmd == "validate":
        out = sys.argv[2] if len(sys.argv) > 2 else "/tmp/claude-0/-home-user/982a56b6-c70a-5d10-ad60-91d56c2c99f2/scratchpad/pd/x5/critic"
        rep = validate(sprites, body, out)
        print(json.dumps({k: v for k, v in rep.items() if k != "obvious"}, indent=1, default=float)[:6000])
        for row in rep["obvious"]:
            print(row["id"], row["name"], " | ".join("%s %.0f/%.2f/%s %s" % (k, v["score"], v["official"],
                  "-" if v["icon"] is None else "%.2f" % v["icon"], ",".join(v["broken"])[:60])
                  for k, v in row.items() if isinstance(v, dict)))
    elif cmd == "demo":
        from paperdoll_kit import catalog
        cat = {e["id"]: e for e in catalog(sprites, "/home/user/brevesotserv/data/items/items.xml")}
        for iid in [int(x) for x in (sys.argv[2] if len(sys.argv) > 2 else "3357,3351,3264").split(",")]:
            fr, e, arch = live_frames(cat[iid])
            s = score(fr, e, body)
            print(iid, e["name"], arch, "score %.1f official %.2f icon %s" % (
                s["score"], s["official"], "%.2f" % s["icon"] if s["icon"] is not None else "-"), s["broken"],
                s["notes"])
