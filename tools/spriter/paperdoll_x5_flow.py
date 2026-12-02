# Paper doll x5 "flow": ART decoupled from ANIMATION. Given only the 4 STANDING frames of a worn piece (drawn on
# the Citizen's skeleton like every official outfit), produce all 72 frames (4 ways x standing + 8 walking phases,
# on foot and mounted) by MOTION TRANSFER learnt from official art.
#
#   animate(standing, slot, sprites=None) -> {frame: 64x64x4 uint8} for all 72 outfit_parts.FRAMES
#       standing: {way: 64x64x4}, way 0 N 1 E 2 S 3 W (or "N", "E", "S", "W"); slot: head | body | legs | feet
#
# How: every target pixel of frame f copies ONE whole pixel of the standing frame of the same way (a backward map,
# no resampling, no new colours, so the 1px outline and the shading move with the pixels and every disoccluded pixel
# is filled from a neighbour). The map is
#   1. a skeleton prior: the pixel belongs to the puppet shape (tibia-body.json joints, body_puppet shapes, only the
#      shapes of the slot) on top of it, or the nearest one; it is carried back along that bone to the standing
#      frame (same distance along and across the bone) - this gives the occlusion order of the shapes (near arm over
#      torso, near leg over far leg) and the gross motion (the swing of a shin, the sitting pose when mounted);
#   2. refined by correspondences learnt from the official outfits (paperdoll_x5_flow_data.py: every piece as
#      paperdoll_molds.piece cuts it): for every slot, frame and target pixel, the correction (dy, dx) within
#      +-R of the prior under which the standing pixel equals the true pixel in the most official pieces (exact
#      colour and mask channel), minus pixels it would make opaque where the official art is empty; scores smoothed
#      over 3x3 neighbours so neighbouring pixels move together.
#   Pieces are aligned before learning (each official outfit places its part a pixel or two differently, mounted
#   most of all; the map is gauged on the median piece, which sits within ~1px of the Citizen = our base body).
#   Afterwards specks of <= 2 pixels torn off the piece are dropped (despeck).
# Tables: paperdoll_x5_flow.npz (<slot>_map: (72, 64, 64, 2) int8 source offsets dy, dx; <slot>_part: the same with
# the mounted frames by rigid whole shapes, animate(..., mounted="rigid"); <slot>_rigid: frames where cross-validation
# preferred rigid shapes to the per-pixel map, already folded into _map).
#
# VALIDATION (2-fold by look, pieces of 124 heads / 197 torsos / 302 legs / 203 feet of male official outfits, exact
# colour+mask agreement over the union of both silhouettes; "tolerant" = after each piece's own best +-2px shift):
#                 walking exact / IoU (tolerant)   mounted exact / IoU (tolerant)    copy-standing walking exact
#   head          0.645 / 0.904 (0.884)            0.144 / 0.699 (0.453)             0.416
#   body (torso)  0.443 / 0.830 (0.552)            0.081 / 0.611 (0.146)             0.286
#   legs          0.272 / 0.681 (0.334)            0.039 / 0.409 (0.061)             0.196
#   feet          0.205 / 0.491 (0.248)            0.080 / 0.344 (0.145)             0.106
# Walking is usable (heads near the ceiling, torsos plausible); feet and legs are redrawn per phase by Tibia's
# artists and cannot be reached by moving pixels; MOUNTED torso/legs/feet are a different drawing (sitting rider,
# arms forward) and come out torn: they need a hand touch. Tried and dropped: turning pixels with their bone (worse),
# gauging on the Citizen's own alignment (noisier), exemplar (kNN) motion (no gain), redrawing the outline (worse),
# filling pinholes (neutral; the official art has as many).
#
#   python paperdoll_x5_flow.py learn <data.npz> [slots] [report.json]   tables from all pieces (paperdoll_x5_flow.npz)
#   python paperdoll_x5_flow.py validate <data.npz> <out dir>    2-fold cross-validation (split by look), numbers + sheets
#   python paperdoll_x5_flow.py art <art dir> <out dir>          animate every hand-drawn <id>.npz (S, E, N, W)
import json
import math
import os
import sys

import numpy as np
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
TABLES = os.path.join(HERE, "paperdoll_x5_flow.npz")
BODY_JSON = os.path.join(HERE, "tibia-body.json")
SLOTS = ("head", "body", "legs", "feet")
WAY_NAMES = {"N": 0, "E": 1, "S": 2, "W": 3}
# the puppet shapes a slot's pixels may ride on (body_puppet.shapes names; l_/r_ both)
SLOT_SHAPES = {
    "head": ("head",),
    "body": ("torso", "upper_arm", "forearm", "hand", "hips"),
    "legs": ("hips", "thigh", "shin", "foot", "torso"),
    "feet": ("shin", "foot"),
}
PRIOR_MODE = os.environ.get("FLOW_PRIOR", "shear")  # shear: pixels ride their bone without turning; rigid: turned
KNN = os.environ.get("FLOW_KNN", "0") == "1"   # exemplar motion (tried: no gain, see validate)
METHOD_SHOWN = "knn" if KNN else "learnt 0"
GAUGE = os.environ.get("FLOW_GAUGE", "median")  # citizen: tried, the Citizen's own alignment is too noisy
CITIZEN = "/tmp/claude-0/-home-user/982a56b6-c70a-5d10-ad60-91d56c2c99f2/scratchpad/pd/x5/flow/citizen.npz"
R = 3            # the learnt correction's reach around the prior, in pixels
FP_COST = 0.6    # a pixel made opaque where the official art is empty costs this much of an exact match
NEAR_CREDIT = 0.15  # an opaque pixel of another colour where the art is opaque is worth this much
_cache = {}


def frames():
    from outfit_parts import FRAMES
    return FRAMES


def standing_of(frame):
    return (frame[0], False, 0, False)


# ------------------------------------------------------------------ 1. the skeleton prior

def _skeleton():
    if "skeleton" not in _cache:
        from fit_body import load
        _cache["skeleton"] = load(BODY_JSON)
    return _cache["skeleton"]


def _shapes(frame, slot):
    from body_puppet import shapes
    radii, joints = _skeleton()
    keep = SLOT_SHAPES[slot]
    return [s for s in shapes(joints[frame], radii, frame[0]) if s[0] in keep or s[0].split("_", 1)[-1] in keep]


def _bone_map(src_shape, dst_shape, py, px):
    """points (px, py) of the target frame on dst_shape carried to the same place on src_shape (standing)"""
    kind = dst_shape[2]
    if kind == "ellipse":
        c0, c1 = np.array(src_shape[3][0], float), np.array(dst_shape[3][0], float)
        a = src_shape[3][3] - dst_shape[3][3] if PRIOR_MODE == "rigid" else 0.0
        dx, dy = px - c1[0], py - c1[1]
        ca, sa = math.cos(a), math.sin(a)
        return c0[1] + dx * sa + dy * ca, c0[0] + dx * ca - dy * sa
    a1, b1 = np.array(dst_shape[3][0], float), np.array(dst_shape[3][1], float)
    a0, b0 = np.array(src_shape[3][0], float), np.array(src_shape[3][1], float)
    v1, v0 = b1 - a1, b0 - a0
    l1, l0 = np.linalg.norm(v1), np.linalg.norm(v0)
    if l1 < 1e-6 or l0 < 1e-6:  # a hand: moved, not turned
        return py - a1[1] + a0[1], px - a1[0] + a0[0]
    u1, u0 = v1 / l1, v0 / l0
    n1, n0 = np.array([-u1[1], u1[0]]), np.array([-u0[1], u0[0]])
    rx, ry = px - a1[0], py - a1[1]
    along = rx * u1[0] + ry * u1[1]
    across = rx * n1[0] + ry * n1[1]
    t = np.clip(along / l1, 0, 1)
    extra = along - t * l1
    if PRIOR_MODE == "shear":  # each pixel moves with the bone's point at its height; nothing is turned
        q0 = a0[None, None, :] + t[..., None] * v0
        q1 = a1[None, None, :] + t[..., None] * v1
        return py - q1[..., 1] + q0[..., 1], px - q1[..., 0] + q0[..., 0]
    q = a0[None, None, :] + (t * l0 + extra)[..., None] * u0 + across[..., None] * n0
    return q[..., 1], q[..., 0]


def prior(frame, slot):
    """(64, 64, 2) int: for each pixel of `frame`, the offset (dy, dx) to the pixel of the standing frame it shows"""
    key = ("prior", frame, slot)
    if key in _cache:
        return _cache[key]
    from body_puppet import rasterize
    st = standing_of(frame)
    dst, src = _shapes(frame, slot), _shapes(st, slot)
    det = rasterize(dst, detail=True)
    index = det["index"]
    if (index < 0).all():
        own = np.zeros((64, 64), int)
    else:
        _, (jy, jx) = ndimage.distance_transform_edt(index < 0, return_indices=True)
        own = index[jy, jx]
    gy, gx = np.mgrid[0:64, 0:64].astype(float) + 0.5
    sy, sx = gy.copy(), gx.copy()
    for i, shape in enumerate(dst):
        sel = own == i
        if not sel.any():
            continue
        qy, qx = _bone_map(src[i], shape, gy, gx)
        sy[sel], sx[sel] = qy[sel], qx[sel]
    off = np.stack([np.floor(sy) - (gy - 0.5), np.floor(sx) - (gx - 0.5)], -1).astype(np.int16)
    if frame == st:
        off[:] = 0
    _cache[key] = off
    _cache[("owner", frame, slot)] = own
    return off


def owner(frame, slot):
    """which shape of the slot (index into _shapes) every pixel of `frame` rides on"""
    prior(frame, slot)
    return _cache[("owner", frame, slot)]


# ------------------------------------------------------------------ applying a map

def warp(picture, off):
    """picture (..., 64, 64, C) -> each pixel (y, x) takes picture[y + dy, x + dx] (empty outside the frame)"""
    gy, gx = np.mgrid[0:64, 0:64]
    yy, xx = gy + off[..., 0], gx + off[..., 1]
    inside = (yy >= 0) & (yy < 64) & (xx >= 0) & (xx < 64)
    out = picture[..., np.clip(yy, 0, 63), np.clip(xx, 0, 63), :]
    out[..., ~inside, :] = 0
    return out


def _ring(alpha):
    """opaque pixels with an empty 4-neighbour (or the frame's edge)"""
    pad = np.pad(alpha, 1)
    inner = pad[:-2, 1:-1] & pad[2:, 1:-1] & pad[1:-1, :-2] & pad[1:-1, 2:]
    return alpha & ~inner


def outline(picture, standing):
    """Tibia's 1px outline kept: when the standing frame's silhouette is drawn in dark pixels (most pieces), every
    pixel of the moved picture's silhouette that came from inside the piece takes the outline's colour (the most
    common dark colour of the standing ring); channels beyond RGBA (a mask) are cleared there"""
    a = standing[..., 3] > 0
    ring = _ring(a)
    if ring.sum() < 4:
        return picture
    lum = standing[..., :3].astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)
    dark = ring & (lum < 60)
    if dark.sum() < 0.6 * ring.sum():
        return picture
    colours, counts = np.unique(standing[dark].reshape(dark.sum(), -1), axis=0, return_counts=True)
    ink = colours[np.argmax(counts)]
    out = picture.copy()
    plum = out[..., :3].astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)
    fix = _ring(out[..., 3] > 0) & (plum >= 60)
    out[fix] = ink
    return out


def tidy(picture):
    """pinholes and specks left by moving pixels: an empty pixel with 3 or 4 opaque 4-neighbours takes the colour of
    the one among them most like the others (fills a disocclusion from its own part), an opaque pixel with no
    opaque 8-neighbour is dropped"""
    out = picture.copy()
    a = out[..., 3] > 0
    pad = np.pad(a, 1)
    n4 = pad[:-2, 1:-1].astype(int) + pad[2:, 1:-1] + pad[1:-1, :-2] + pad[1:-1, 2:]
    n8 = n4 + pad[:-2, :-2] + pad[:-2, 2:] + pad[2:, :-2] + pad[2:, 2:]
    out[a & (n8 == 0)] = 0
    ys, xs = np.nonzero(~a & (n4 >= 3))
    for y, x in zip(ys, xs):
        nb = [out[yy, xx] for yy, xx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1))
              if 0 <= yy < 64 and 0 <= xx < 64 and out[yy, xx, 3] > 0]
        cols = np.array(nb, np.float32)
        k = int(np.argmin(np.abs(cols[:, None, :3] - cols[None, :, :3]).sum((1, 2))))
        out[y, x] = nb[k]
    return out


def despeck(picture, standing, size=2):
    """drop the specks moving pixels tears off (8-connected bits of at most `size` pixels), unless the standing
    frame itself has such bits"""
    lab, n = ndimage.label(standing[..., 3] > 0, structure=np.ones((3, 3)))
    if n and (np.bincount(lab.ravel())[1:] <= size).any():
        return picture
    lab, n = ndimage.label(picture[..., 3] > 0, structure=np.ones((3, 3)))
    if n < 2:
        return picture
    counts = np.bincount(lab.ravel())
    out = picture.copy()
    out[(counts[lab] <= size) & (lab > 0)] = 0
    return out


def tables():
    if "tables" not in _cache:
        with np.load(TABLES) as f:
            _cache["tables"] = {k: f[k].astype(np.int16) for k in f.files}
    return _cache["tables"]


def animate(standing, slot, sprites=None, maps=None, clean=True, mounted="flow"):
    """all 72 frames of a worn piece from its 4 standing frames ({way: 64x64x4}); sprites is not needed (kept for the
    shared interface). maps: (72, 64, 64, 2) offsets to use instead of the learnt table (validation)"""
    ways = {WAY_NAMES.get(k, k): np.asarray(v, np.uint8)[..., :4] for k, v in standing.items()}
    if maps is None:
        maps = tables()[slot + "_map"]
        if mounted == "rigid" and slot + "_part" in tables():
            maps = tables()[slot + "_part"]  # the same as _map on foot
    out = {}
    for i, f in enumerate(frames()):
        src = ways.get(f[0])
        if src is None:
            out[f] = np.zeros((64, 64, 4), np.uint8)
            continue
        if f == standing_of(f):
            out[f] = src.copy()
            continue
        pic = warp(src, maps[i])
        pic[pic[..., 3] == 0] = 0
        out[f] = despeck(pic, src) if clean else pic
    return out


# ------------------------------------------------------------------ 2. learning the corrections

def codes(stack):
    """(..., 64, 64, 5) -> int64 code of the colour and mask channel, 0 where empty"""
    s = stack.astype(np.int64)
    c = (s[..., 0] << 24) | (s[..., 1] << 16) | (s[..., 2] << 8) | s[..., 4]
    return np.where(s[..., 3] > 0, c + 1, 0)


DELTAS = np.array([(dy, dx) for dy in range(-R, R + 1) for dx in range(-R, R + 1)])
LAMBDA = 0.0     # how much a pixel prefers its shape's common correction (keeps a part in one piece)


def shift(a, dy, dx):
    """content of a (..., 64, 64) moved by (dy, dx)"""
    spatial = a.ndim - 2
    out = np.zeros_like(a)
    sl_o = [slice(None)] * a.ndim
    sl_i = [slice(None)] * a.ndim
    sl_o[spatial], sl_i[spatial] = slice(max(0, dy), 64 + min(0, dy)), slice(max(0, -dy), 64 - max(0, dy))
    sl_o[spatial + 1], sl_i[spatial + 1] = slice(max(0, dx), 64 + min(0, dx)), slice(max(0, -dx), 64 - max(0, dx))
    out[tuple(sl_o)] = a[tuple(sl_i)]
    return out


def gather(source, off):
    """source codes (n, 64, 64): pixel (y, x) takes source[y + dy, x + dx]"""
    gy, gx = np.mgrid[0:64, 0:64]
    yy, xx = gy + off[..., 0], gx + off[..., 1]
    inside = (yy >= 0) & (yy < 64) & (xx >= 0) & (xx < 64)
    return source[:, np.clip(yy, 0, 63), np.clip(xx, 0, 63)] * inside


def evidence(source, target, base, groups, n_groups):
    """per group of pieces: (n groups, 3, n deltas, 64, 64) counts of exact matches, opaque on opaque, opaque on
    empty, for every correction of the prior `base` at every pixel"""
    out = np.zeros((n_groups, 3, len(DELTAS), 64, 64), np.float32)
    t_op = target > 0
    masks = [groups == g for g in range(n_groups)]
    for k, d in enumerate(DELTAS):
        s = gather(source, base + d)
        s_op = s > 0
        for j, a in enumerate(((s == target) & t_op, s_op & t_op, s_op & ~t_op)):
            for g in range(n_groups):
                out[g, j, k] = a[masks[g]].sum(0)
    return out


def scores(ev, n):
    return (ev[0] + NEAR_CREDIT * (ev[1] - ev[0]) - FP_COST * ev[2]) / max(1, n)


def part_choice(score, frame, slot):
    """the best common correction of every shape: (64, 64) index into DELTAS"""
    own = owner(frame, slot)
    out = np.zeros((64, 64), int)
    for i in np.unique(own):
        sel = own == i
        tot = score[:, sel].sum(1) - 1e-4 * np.abs(DELTAS).sum(1)
        out[sel] = int(np.argmax(tot))
    return out


def choose(score, frame, slot, lam=None, smooth=1):
    """(n deltas, 64, 64) score -> (64, 64, 2) source offsets"""
    lam = LAMBDA if lam is None else lam
    if frame == standing_of(frame):
        return np.zeros((64, 64, 2), np.int16)
    base = prior(frame, slot)
    part = part_choice(score, frame, slot)
    if lam is None or lam >= 1:
        return (base + DELTAS[part]).astype(np.int16)
    sc = score
    if smooth:
        sc = 0.5 * sc + 0.5 * ndimage.uniform_filter(sc, size=(1, 1 + 2 * smooth, 1 + 2 * smooth), mode="constant")
    sc = sc - 1e-4 * np.abs(DELTAS).sum(1)[:, None, None]
    sc = sc + lam * (np.arange(len(DELTAS))[:, None, None] == part[None])
    return (base + DELTAS[np.argmax(sc, 0)]).astype(np.int16)


def align(pred, target, reach=2):
    """per piece the shift (dy, dx) of pred that agrees best with target (exact over union)"""
    best = np.full(len(pred), -1.0)
    arg = np.zeros((len(pred), 2), int)
    for dy in range(-reach, reach + 1):
        for dx in range(-reach, reach + 1):
            s = shift(pred, dy, dx)
            sc = ((s == target) & (target > 0)).sum((1, 2)) / np.maximum(1, ((s > 0) | (target > 0)).sum((1, 2)))
            sc = sc - 1e-3 * (abs(dy) + abs(dx))
            b = sc > best
            best[b], arg[b] = sc[b], (dy, dx)
    return arg


def citizen_anchor(frame, slot, path=None):
    """the Citizen's own region of the slot (our base body is his figure) in the standing frame and in `frame`, as
    codes (1, 64, 64), or None (paperdoll_x5_flow_data.py citizen writes the file)"""
    path = path or CITIZEN
    if not os.path.exists(path):
        return None
    if "citizen" not in _cache:
        with np.load(path) as f:
            _cache["citizen"] = codes(f["picture"]), f["zones"]
    pic, zones = _cache["citizen"]
    zone = {"head": 1, "body": 2, "legs": 3, "feet": 4}[slot]
    i, st = frames().index(frame), frames().index(standing_of(frame))
    return np.where(zones[st] == zone, pic[st], 0)[None], np.where(zones[i] == zone, pic[i], 0)[None]


def fit_frame(source, target, frame, slot, groups, n_groups, lams=(LAMBDA,)):
    """learn one frame's map. Pieces are first aligned (each official outfit places its rider a pixel or two
    differently, mounted most of all): a map of whole shapes is learnt, every piece's own shift against it found
    and taken out (relative to the median piece), then the per-pixel map is learnt on the aligned pieces.
    -> {"part": [map per fold], lam: [map per fold], ..., "full": map learnt from all pieces (with lams[0])}"""
    base = prior(frame, slot)
    ev0 = evidence(source, target, base, groups, n_groups)
    n_of = np.bincount(groups, minlength=n_groups)
    out = {"part": [choose(scores(ev0.sum(0) - ev0[g], len(source) - n_of[g]), frame, slot, lam=1)
                    for g in range(n_groups)]}
    whole = choose(scores(ev0.sum(0), len(source)), frame, slot, lam=1)
    g = align(gather(source, whole), target)
    anchor = citizen_anchor(frame, slot) if GAUGE == "citizen" else None
    if anchor is not None:  # placed where the Citizen's own part is: the layer stays on our body
        g -= align(gather(anchor[0], whole), anchor[1], 3)[0]
    else:  # where most official outfits place it
        g -= np.round(np.median(g, 0)).astype(int)
    aligned = target.copy()
    for v in {tuple(x) for x in g}:
        sel = (g == v).all(1)
        aligned[sel] = shift(target[sel], -v[0], -v[1])
    ev = evidence(source, aligned, base, groups, n_groups)
    out["aligned"] = aligned
    out["fold scores"] = [scores(ev.sum(0) - ev[k], len(source) - n_of[k]) for k in range(n_groups)]
    for lam in lams:
        out[lam] = [choose(scores(ev.sum(0) - ev[k], len(source) - n_of[k]), frame, slot, lam=lam)
                    for k in range(n_groups)]
    out["full"] = choose(scores(ev.sum(0), len(source)), frame, slot, lam=lams[0])
    out["shifts"] = g
    return out


def learn_rigid(data_path, slots=SLOTS, log=print):
    """<slot>_part: the mounted frames by whole shapes moved rigidly (each shape of the slot copied in one piece by
    its best common correction): fewer torn pixels than the per-pixel map, less agreement (see validate)"""
    d = np.load(data_path)
    out = dict(np.load(TABLES))
    for slot in slots:
        data = d[slot + "_frames"]
        maps = out[slot + "_map"].copy()
        for i, f in enumerate(frames()):
            if not f[3] or f == standing_of(f):
                continue
            st = frames().index(standing_of(f))
            ev = evidence(codes(data[:, st]), codes(data[:, i]), prior(f, slot), np.zeros(len(data), int), 1)[0]
            maps[i] = choose(scores(ev, len(data)), f, slot, lam=1)
        out[slot + "_part"] = maps
        log("rigid", slot)
    np.savez_compressed(TABLES, **out)
    _cache.pop("tables", None)


K_NEAR = 10      # exemplars a piece borrows its motion from
BETA = 0.5       # weight of the motion of all official pieces against the exemplars'


def similarity(a, b):
    """standing silhouettes a (n, 64, 64) bool against b (m, 64, 64) bool: IoU (n, m)"""
    fa, fb = a.reshape(len(a), -1).astype(np.float32), b.reshape(len(b), -1).astype(np.float32)
    inter = fa @ fb.T
    return inter / np.maximum(1, fa.sum(1)[:, None] + fb.sum(1)[None] - inter)


def knn_scores(sim_row, source, aligned, base, k=K_NEAR):
    """the score of every correction from the k official pieces whose standing silhouette is nearest"""
    near = np.argsort(-sim_row)[:k]
    w = sim_row[near] ** 2 + 1e-6
    ev = np.zeros((3, len(DELTAS), 64, 64), np.float32)
    src, tgt = source[near], aligned[near]
    t_op = tgt > 0
    for j, d in enumerate(DELTAS):
        s = gather(src, base + d)
        s_op = s > 0
        ev[0, j] = np.tensordot(w, (s == tgt) & t_op, 1)
        ev[1, j] = np.tensordot(w, s_op & t_op, 1)
        ev[2, j] = np.tensordot(w, s_op & ~t_op, 1)
    return scores(ev, 1) / w.sum()


def learn(data_path, slots=SLOTS, report=None, log=print):
    """the tables from all official pieces; with a validation report, a frame whose per-pixel map did worse in
    cross-validation than whole shapes moved rigidly ("part") takes the rigid one"""
    d = np.load(data_path)
    out = dict(np.load(TABLES)) if os.path.exists(TABLES) else {}
    rep = json.load(open(report)) if report else {}
    for slot in slots:
        data = d[slot + "_frames"]
        maps = np.zeros((72, 64, 64, 2), np.int8)
        rigid = []
        for i, f in enumerate(frames()):
            if f == standing_of(f):
                continue
            st = frames().index(standing_of(f))
            fit = fit_frame(codes(data[:, st]), codes(data[:, i]), f, slot, np.zeros(len(data), int), 1)
            maps[i] = fit["full"]
            pf = rep.get(slot, {}).get("per frame", {})
            if pf and pf["part"][str(f)] > pf["learnt 0"][str(f)]:
                ev = evidence(codes(data[:, st]), codes(data[:, i]), prior(f, slot), np.zeros(len(data), int), 1)[0]
                maps[i] = choose(scores(ev, len(data)), f, slot, lam=1)
                rigid.append(f)
        out[slot + "_rigid"] = np.array([frames().index(f) for f in rigid], np.int16)
        log(slot, "rigid frames", len(rigid))
        out[slot + "_map"] = maps
        log("learnt", slot, len(data))
    np.savez_compressed(TABLES, **out)
    _cache.pop("tables", None)


# ------------------------------------------------------------------ validation

def kind_of(f):
    if f[3]:
        return "mounted standing" if not f[1] else "mounted walking"
    return "walking"


def agreement(pred, truth):
    """pred, truth codes (n, 64, 64): per piece exact matches, opaque on both, union"""
    po, to = pred > 0, truth > 0
    return ((pred == truth) & to).sum((1, 2)), (po & to).sum((1, 2)), (po | to).sum((1, 2))


def tolerant(pred, truth, reach=2):
    """agreement after each piece's own best shift (within reach): the shape transferred, its placement aside"""
    g = align(pred, truth, reach)
    moved = pred.copy()
    for v in {tuple(x) for x in g}:
        sel = (g == v).all(1)
        moved[sel] = shift(pred[sel], v[0], v[1])
    return agreement(moved, truth)


def validate(data_path, out_dir, slots=SLOTS, folds=2, lams=(LAMBDA,), log=print):
    os.makedirs(out_dir, exist_ok=True)
    d = np.load(data_path)
    path = os.path.join(out_dir, "report.json")
    report = json.load(open(path)) if os.path.exists(path) else {}
    for slot in slots:
        data = d[slot + "_frames"]
        keys = d[slot + "_keys"]
        looks = np.unique(keys[:, 0])
        rng = np.random.RandomState(5)
        fold_of_look = dict(zip(looks, rng.permutation(len(looks)) % folds))
        groups = np.array([fold_of_look[k] for k in keys[:, 0]])
        methods = ["copy", "prior", "part"] + ["learnt %g" % lam for lam in lams] + ["learnt %g +outline" % lams[0]] + (["knn"] if KNN else [])
        stats = {}
        per_frame = {}
        per_piece = np.zeros((len(data), 72))
        preds = {}
        for i, f in enumerate(frames()):
            if f == standing_of(f):
                continue
            st = frames().index(standing_of(f))
            source, truth = codes(data[:, st]), codes(data[:, i])
            fit = fit_frame(source, truth, f, slot, groups, folds, lams)
            line = []
            if KNN:
                sil = data[:, st, ..., 3] > 0
                sim = similarity(sil, sil)
                knn_pred = np.zeros_like(source)
                knn_pic = np.zeros(data[:, st].shape, np.uint8)
                for j in range(len(data)):
                    train = groups != groups[j]
                    row = np.where(train, sim[j], -1.0)
                    sc = knn_scores(row, source, fit["aligned"], prior(f, slot)) + BETA * fit["fold scores"][groups[j]]
                    m = choose(sc, f, slot, lam=0)
                    knn_pred[j] = gather(source[j:j + 1], m)[0]
                    knn_pic[j] = warp(data[j, st], m)
            # the ceiling of moving whole pixels: true pixels some standing pixel within reach of the prior equals
            hit = np.zeros(truth.shape, bool)
            for dlt in DELTAS:
                hit |= gather(source, prior(f, slot) + dlt) == fit["aligned"]
            hit &= fit["aligned"] > 0
            acc = stats.setdefault(("ceiling", "raw", kind_of(f)), np.zeros(3))
            acc += (hit.sum(), hit.sum(), (fit["aligned"] > 0).sum())
            for name in methods:
                if name.endswith("+outline"):
                    pic = preds["learnt %g" % lams[0], i]
                    pic = np.stack([outline(pic[j], data[j, st]) for j in range(len(pic))])
                    preds[name, i] = pic
                    pred = codes(pic)
                elif name == "knn":
                    pred = knn_pred
                    preds["knn", i] = knn_pic
                elif name == "copy":
                    pred = source
                elif name == "prior":
                    pred = gather(source, prior(f, slot))
                else:
                    maps = fit["part"] if name == "part" else fit[float(name.split()[1])]
                    pred = np.zeros_like(source)
                    for g in range(folds):
                        sel = groups == g
                        pred[sel] = gather(source[sel], maps[g])
                    if name.startswith("learnt"):
                        pic = np.zeros(data[:, st].shape, np.uint8)
                        for g in range(folds):
                            sel = groups == g
                            pic[sel] = warp(data[sel, st], maps[g])
                        preds[name, i] = pic
                for tag, (ex, bo, un) in (("raw", agreement(pred, truth)), ("tolerant", tolerant(pred, truth))):
                    acc = stats.setdefault((name, tag, kind_of(f)), np.zeros(3))
                    acc += (ex.sum(), bo.sum(), un.sum())
                    if tag == "raw":
                        per_frame.setdefault(name, {})[str(f)] = round(float(ex.sum() / max(1, un.sum())), 4)
                        line.append("%s %.3f" % (name, ex.sum() / max(1, un.sum())))
                    if name == METHOD_SHOWN and tag == "raw":
                        per_piece[:, i] = ex / np.maximum(un, 1)
            log(slot, f, " ".join(line))
        rep = {}
        for (name, tag, kind), v in stats.items():
            rep.setdefault(name, {}).setdefault(tag, {})[kind] = {"exact": round(v[0] / v[2], 4), "iou": round(v[1] / v[2], 4)}
        moving = [i for i, f in enumerate(frames()) if f != standing_of(f) and not f[3]]
        score = per_piece[:, moving].mean(1)
        order = np.argsort(score)
        rep["worst walking"] = [(int(keys[j, 0]), int(keys[j, 1]), round(float(score[j]), 3)) for j in order[:8]]
        rep["best walking"] = [(int(keys[j, 0]), int(keys[j, 1]), round(float(score[j]), 3)) for j in order[-4:]]
        rep["per frame"] = per_frame
        report[slot] = rep
        pick = list(order[:3]) + list(order[len(order) // 2 - 1:len(order) // 2 + 2]) + list(order[-2:])
        sheet(data, keys, {i: v for (n, i), v in preds.items() if n == METHOD_SHOWN}, pick, os.path.join(out_dir, "truth_vs_flow_%s.png" % slot), score)
        np.save(os.path.join(out_dir, "per_piece_%s.npy" % slot), per_piece)
        json.dump(report, open(path, "w"), indent=1)
        log(slot, json.dumps({k: v for k, v in rep.items() if k != "per frame"}))
    return report


SHEET_FRAMES = [(2, True, 1, False), (2, True, 5, False), (1, True, 1, False), (1, True, 5, False),
                (0, True, 3, False), (3, True, 7, False), (2, False, 0, True), (1, False, 0, True), (1, True, 3, True)]


def sheet(data, keys, preds, rows, path, score, z=3, crop=48):
    """rows of pieces: their standing frames, then truth over flow for SHEET_FRAMES (mounted: the whole frame)"""
    from PIL import Image, ImageDraw
    W = 4 + len(SHEET_FRAMES)
    cell = crop * z
    img = Image.new("RGB", (W * cell, len(rows) * (2 * cell + 14)), (88, 120, 60))
    dr = ImageDraw.Draw(img)

    def put(a, x, y, whole=False):
        p = Image.fromarray(np.ascontiguousarray(a[..., :4]))
        p = p.resize((cell, cell), Image.NEAREST) if whole else p.crop((64 - crop, 64 - crop, 64, 64)).resize((cell, cell), Image.NEAREST)
        img.paste(p, (x, y), p)
    for r, j in enumerate(rows):
        y0 = r * (2 * cell + 14)
        dr.text((2, y0), "look %d addons %d  walking exact %.2f | standing S E N W | then top: truth, bottom: flow:  walkS1 "
                "walkS5 walkE1 walkE5 walkN3 walkW7 | mounted S, E, E-walk3 (whole 64x64 frame)" % (keys[j, 0], keys[j, 1], score[j]),
                fill=(255, 255, 255))
        for c, way in enumerate((2, 1, 0, 3)):
            put(data[j, frames().index((way, False, 0, False))], c * cell, y0 + 14)
        for c, f in enumerate(SHEET_FRAMES):
            i = frames().index(f)
            put(data[j, i], (4 + c) * cell, y0 + 14, f[3])
            put(preds[i][j], (4 + c) * cell, y0 + 14 + cell, f[3])
    img.save(path)


# ------------------------------------------------------------------ the hand-drawn art

def run_art(art_dir, out_dir, log=print):
    """animate every <id>.npz of art_dir; writes <out_dir>/<id>.npz (72 frames, in FRAMES order)"""
    os.makedirs(out_dir, exist_ok=True)
    done = []
    for name in sorted(os.listdir(art_dir)):
        if not name.endswith(".npz"):
            continue
        iid = int(name.split(".")[0])
        with np.load(os.path.join(art_dir, name)) as f:
            standing = {k: f[k] for k in ("S", "E", "N", "W") if k in f.files}
        slot = slot_of(iid)
        out = animate(standing, slot)
        np.save(os.path.join(out_dir, "%d.npy" % iid), np.stack([out[f] for f in frames()]))
        done.append((iid, slot))
        log("animated", iid, slot)
    return done


def slot_of(item_id):
    """the worn slot of an item, from items.xml (slotType)"""
    if "slots" not in _cache:
        import xml.etree.ElementTree as ET
        slots = {}
        root = ET.parse("/home/user/brevesotserv/data/items/items.xml").getroot()
        for it in root.iter("item"):
            for a in it.iter("attribute"):
                if a.get("key") in ("slotType", "slot") and a.get("value") in ("head", "body", "armor", "legs", "feet"):
                    ids = [int(it.get("id"))] if it.get("id") else list(range(int(it.get("fromid")), int(it.get("toid")) + 1))
                    for i in ids:
                        slots[i] = a.get("value")
        _cache["slots"] = slots
    return {"head": "head", "armor": "body", "body": "body", "legs": "legs", "feet": "feet"}.get(_cache["slots"].get(item_id), "body")


class Animated:
    """an engine-style layer (.frame(f), .on_top) of an item's hand-drawn standing frames"""
    on_top = {0: True, 1: True, 2: True, 3: True}

    def __init__(self, standing, slot):
        self.frames = animate(standing, slot)
        self.archetype = "flow " + slot

    def frame(self, f):
        return self.frames[f]


ART_DIR = "/tmp/claude-0/-home-user/982a56b6-c70a-5d10-ad60-91d56c2c99f2/scratchpad/pd/x5/art"


def make_x5(sprites, entry):
    """compare.py engine: the item's hand-drawn standing frames ($S/pd/x5/art/<id>.npz) animated, or None"""
    path = os.path.join(ART_DIR, "%d.npz" % entry["id"])
    if not os.path.exists(path):
        return None
    with np.load(path) as f:
        standing = {k: f[k] for k in ("S", "E", "N", "W") if k in f.files}
    slot = entry.get("slot") if entry.get("slot") in SLOTS else slot_of(entry["id"])
    return Animated(standing, slot)


def strips(out_path, ids, art_dir=ART_DIR, z=2, crop=48):
    """for every hand-drawn item: the body wearing it, standing S E N W, the 8 walking phases facing S and E, and
    mounted standing S E N W (each mounted cell the whole 64x64 frame)"""
    from PIL import Image, ImageDraw
    import paperdoll_all as A
    if "body" not in A._state:
        A._init(os.path.join(HERE, "..", "..", "data", "things", "1525"),
                "/tmp/claude-0/-home-user/982a56b6-c70a-5d10-ad60-91d56c2c99f2/scratchpad/mapper", BODY_JSON)
    body = A._state["body"]
    cols = [(w, False, 0, False) for w in (2, 1, 0, 3)] + [(2, True, p, False) for p in range(8)] + \
           [(1, True, p, False) for p in range(8)] + [(w, False, 0, True) for w in (2, 1, 0, 3)]
    cell = crop * z
    img = Image.new("RGB", (len(cols) * cell, len(ids) * (cell + 14) + 14), (88, 120, 60))
    dr = ImageDraw.Draw(img)
    dr.text((2, 1), "standing S E N W | walking S phases 0-7 | walking E phases 0-7 | mounted S E N W (whole frame)",
            fill=(255, 255, 255))
    for r, iid in enumerate(ids):
        with np.load(os.path.join(art_dir, "%d.npz" % iid)) as f:
            standing = {k: f[k] for k in ("S", "E", "N", "W") if k in f.files}
        slot = slot_of(iid)
        out = animate(standing, slot)
        y0 = 14 + r * (cell + 14)
        dr.text((2, y0), "%d (%s)" % (iid, slot), fill=(255, 255, 255))
        for c, fr in enumerate(cols):
            p = Image.fromarray(A.wearing(body, out[fr], fr, []))
            p = p.resize((cell, cell), Image.NEAREST) if fr[3] else p.crop((64 - crop, 64 - crop, 64, 64)).resize((cell, cell), Image.NEAREST)
            img.paste(p, (c * cell, y0 + 14), p)
    img.save(out_path)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "learn":
        learn(sys.argv[2], sys.argv[3].split(",") if len(sys.argv) > 3 else SLOTS, sys.argv[4] if len(sys.argv) > 4 else None)
    elif cmd == "validate":
        validate(sys.argv[2], sys.argv[3], sys.argv[4].split(",") if len(sys.argv) > 4 else SLOTS,
                 lams=tuple(float(x) for x in sys.argv[5].split(",")) if len(sys.argv) > 5 else (LAMBDA,))
    elif cmd == "rigid":
        learn_rigid(sys.argv[2], sys.argv[3].split(","))
    elif cmd == "art":
        run_art(sys.argv[2], sys.argv[3])
    elif cmd == "strips":
        strips(sys.argv[2], [int(x) for x in sys.argv[3].split(",")])
