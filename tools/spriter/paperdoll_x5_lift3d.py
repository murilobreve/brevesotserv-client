# Paper doll v5, "lift3d": official outfit pieces LIFTED into 3D, then re-rendered modified for an item.
#
# Interface: engine.  make_x5(sprites, entry) -> Lifted (.frame(f) -> 64x64x4 uint8, .on_top) or None (no change:
# the item keeps its live mould). Head and body slots. A Lifted is the live mould (paperdoll_molds: an official
# piece, the client's palette x grey template, colours from the icon) plus 3D modifications, in all 72 frames.
#
# 1. The camera.  One orthographic camera draws every outfit: fitted on the shared skeleton (tibia-body.json, the
#    Citizen's 2D joints in the 4 standing ways) by alternating least squares (fit_camera): screen = C + M . world,
#    M = [[.987 -.273 -1.015] [-.273 .995 -.985]], rms 2.1 px (the arms are where the artists cheat; per-way
#    cameras reach 1.2 px but bend the skeleton into nonsense, so one camera it is). The fit cannot tell how the
#    body is turned about the vertical (a gauge); the body frame here is turned so that facing south looks at the
#    camera (S front, E right profile, N back, W left profile), which is how the heads are drawn.
# 2. The lift.  The donor's 4 standing silhouettes (+ the Citizen's) carve a voxel hull (0.5 px). It re-projects
#    onto each way at IoU 0.97 .. 1.00 (Citizen, Warrior, Golden, Mage): the 4 ways ARE views of one object.
#    But 4 views 90 degrees apart carve diamond slices whose faces each camera sees alone, so every slice is
#    replaced by its inscribed ellipse (the body proxy: same moments, Mahalanobis radius 1.8; keeps the
#    silhouettes). Z-buffering it per way gives every pixel a 3D point, a depth and a normal.
#    What the lift can NOT do (cross_view_check): carry texture from one way to another. Warrior / Knight /
#    Golden / Mage, adjacent ways: mean luma error of the re-projected template 44 .. 75 vs 50 .. 70 for the same
#    pixels shuffled, i.e. barely better than chance (each way is painted on its own, lit from the screen's
#    top-left). Shading-from-light: corr(n . LIGHT, template luma) is 0.0 .. 0.3 (0.59 on the Golden's back):
#    the hand shading is too detailed to recover shape from. So the 3D is used for geometry (depth, occlusion,
#    normals, deformations), never to re-texture: every way keeps its own official pixels.
# 3. The modifications (2.5D: anatomy from the shared skeleton of each frame, depth/normals from the lift):
#      pauldrons  the shoulder caps (around the skeleton's shoulders, not down the arm or over the neck) scaled
#                 x1.35 about a point inside the shoulder (uniform 3D scaling commutes with the orthographic
#                 camera: the official pixels are enlarged, not re-invented), z-tested against the lifted figure
#                 (the far cap stays behind the chest), re-outlined
#      skirt      the piece below the hem band (forearms excluded) stretched x2.4 along the image of the vertical
#                 with a flare along the lifted normals: faulds / a coat skirt from a torso-only mould; inverse
#                 mapped per frame from that frame's own pixels (damped fixed point), so it keeps its swing
#      horns      new geometry: two tapered curved tubes on the skeleton's head, colour and material from the icon
#                 (a gold group if it has one), splatted at 4x, z-tested against the lifted head, turned into
#                 Tibia pixels (ramp, outline, light top-left) by paperdoll_x5_renderstyle.to_tibia
# 4. All 72 frames.  Pauldrons and horns are drawn on the standing frame of the way and moved with their body
#    part: the shift is the skeleton's joint delta (head / neck+pelvis) refined to whole pixels by matching the
#    Citizen's own zone pixels (part_shift; mounted included). Skirts are re-stretched in each frame; mounted
#    frames keep the official skirt.
#
#   python paperdoll_x5_lift3d.py      camera fit + shading / cross-view checks on 4 donors
import json
import os

import numpy as np
from scipy import ndimage

from outfit_parts import BODY, FRAMES, HEAD, frame_of, luma

HERE = os.path.dirname(os.path.abspath(__file__))
# the camera (see fit_camera): screen = C + M . world, world = (Rot_way(forward, left), height)
M = np.array([[0.987, -0.273, -1.015], [-0.273, 0.995, -0.985]])
C = np.array([60.16, 59.84])
_R45 = np.array([[1, -1], [1, 1]]) / np.sqrt(2)  # the body frame turned so that facing south looks at the camera
ROT = {w: r @ _R45 for w, r in {2: np.array([[0, 1], [1, 0]]), 0: np.array([[0, -1], [-1, 0]]),
                                1: np.array([[1, 0], [0, -1]]), 3: np.array([[-1, 0], [0, 1]])}.items()}
RES = 0.5  # voxel size (screen pixels)
GRID = (np.arange(-14, 14, RES), np.arange(-14, 14, RES), np.arange(-3, 36, RES))
_cache = {}


def _null_dir():
    """the world direction toward the viewer (points along it fall on one pixel)"""
    _, _, vt = np.linalg.svd(M)
    d = vt[-1]
    return d if d[0] + d[1] + d[2] > 0 else -d


VIEW = _null_dir()
PINV = np.linalg.pinv(M)  # 3x2: screen (u, v) -> world, orthogonal to VIEW
EU, EV = PINV[:, 0] / np.linalg.norm(PINV[:, 0]), PINV[:, 1] / np.linalg.norm(PINV[:, 1])


def to_world(P, way):
    P = np.asarray(P, float)
    return np.concatenate([P[..., :2] @ ROT[way].T, P[..., 2:]], -1)


def project(P, way):
    """body coords (forward, left, height) -> screen (u, v) and depth (larger = nearer)"""
    W = to_world(P, way)
    return W @ M.T + C, W @ VIEW


def screen_normal(N, way):
    """body-frame normals -> screen space (x right, y down, z toward the viewer), as renderstyle wants"""
    W = to_world(N, way)
    out = np.stack([W @ EU, W @ EV, W @ VIEW], -1)
    return out / np.maximum(np.linalg.norm(out, axis=-1, keepdims=True), 1e-6)


def fit_camera(joints_path=os.path.join(HERE, "tibia-body.json"), iterations=200):
    """the camera M, C and the 3D skeleton from the 2D joints of the 4 standing ways (alternating least squares)"""
    d = json.load(open(joints_path))
    J = {tuple(x["frame"]): x["joints"] for x in d["frames"]}
    names = list(J[(2, False, 0, False)])
    obs = {w: np.array([J[(w, False, 0, False)][n] for n in names]) for w in range(4)}
    m, c, P = np.array([[1.0, 0, -1], [0, 1, -1]]), np.array([60.0, 60.0]), np.zeros((len(names), 3))
    for _ in range(iterations):
        for j in range(len(names)):
            A = np.concatenate([np.concatenate([m[:, :2] @ ROT[w], m[:, 2:]], 1) for w in range(4)])
            b = np.concatenate([obs[w][j] - c for w in range(4)])
            P[j] = np.linalg.lstsq(A, b, rcond=None)[0]
        P -= P.mean(0) * np.array([1, 1, 0])
        X = np.concatenate([np.concatenate([to_world(P, w), np.ones((len(P), 1))], 1) for w in range(4)])
        sol = np.linalg.lstsq(X, np.concatenate([obs[w] for w in range(4)]), rcond=None)[0]
        m, c = sol[:3].T, sol[3]
    res = np.concatenate([to_world(P, w) @ m.T + c - obs[w] for w in range(4)])
    return m, c, dict(zip(names, P)), float(np.sqrt((res ** 2).mean()))


# ------------------------------------------------------------------ the lift of one donor

def _alpha(sprites, look, frame, addons=()):
    a = np.zeros((64, 64), bool)
    for addon in (0,) + tuple(addons):
        a |= np.array(frame_of(sprites, look, frame, addon=addon).convert("RGBA"))[..., 3] > 0
    return a


def _rounded(occ, radius=1.8):
    """the 4-view hull's slices are diamonds (each face is seen by one camera only, edge-on by the others): every
    horizontal slice's pieces become their inscribed ellipse (same moments, Mahalanobis radius ~sqrt 3), which
    keeps the silhouettes and gives the adjacent ways a shared, rounded surface (the body proxy)"""
    out = np.zeros_like(occ)
    F, Lg = np.meshgrid(np.arange(occ.shape[0]), np.arange(occ.shape[1]), indexing="ij")
    for k in range(occ.shape[2]):
        sl = occ[..., k]
        if not sl.any():
            continue
        lab, n = ndimage.label(sl)
        for i in range(1, n + 1):
            part = lab == i
            if part.sum() < 4:
                out[..., k] |= part
                continue
            x = np.stack([F[part], Lg[part]], 1).astype(float)
            mu = x.mean(0)
            cov = np.cov(x.T) + np.eye(2) * 0.05
            d = np.stack([F - mu[0], Lg - mu[1]], -1)
            m = np.einsum("...i,ij,...j->...", d, np.linalg.inv(cov), d)
            out[..., k] |= (m <= radius ** 2) & ndimage.binary_dilation(part)
    return out


class Lift:
    """the donor outfit (look + addons) as a voxel hull: per standing way, each pixel's 3D point, depth, normal"""

    def __init__(self, sprites, look, addons=()):
        g = np.meshgrid(*GRID, indexing="ij")
        P = np.stack([a.ravel() for a in g], 1)
        sil = [_alpha(sprites, look, (w, False, 0, False), addons) | _alpha(sprites, 128, (w, False, 0, False))
               for w in range(4)]
        keep = np.ones(len(P), bool)
        for w in range(4):
            uv, _ = project(P, w)
            ui, vi = np.round(uv[:, 0]).astype(int), np.round(uv[:, 1]).astype(int)
            ok = (ui >= 0) & (ui < 64) & (vi >= 0) & (vi < 64)
            inside = np.zeros(len(P), bool)
            inside[ok] = sil[w][vi[ok], ui[ok]]
            keep &= inside
        occ = _rounded(keep.reshape(g[0].shape))
        smooth = ndimage.gaussian_filter(occ.astype(np.float32), 1.6)
        grad = np.stack(np.gradient(smooth), -1)
        surface = occ & ~ndimage.binary_erosion(occ)
        idx = np.argwhere(surface)
        pts = np.stack([GRID[k][idx[:, k]] for k in range(3)], 1)
        nrm = -grad[surface]
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-6)
        self.occ, self.sil = occ, sil
        self.pos, self.depth, self.normal, self.valid = {}, {}, {}, {}
        for w in range(4):
            uv, dep = project(pts, w)
            ui, vi = np.round(uv[:, 0]).astype(int), np.round(uv[:, 1]).astype(int)
            ok = (ui >= 0) & (ui < 64) & (vi >= 0) & (vi < 64)
            flat = vi[ok] * 64 + ui[ok]
            order = np.lexsort((dep[ok], flat))  # last of each pixel = nearest
            flat_o = flat[order]
            last = np.r_[flat_o[1:] != flat_o[:-1], True]
            src = np.nonzero(ok)[0][order][last]
            pix = flat_o[last]
            depth = np.full(64 * 64, -np.inf)
            depth[pix] = dep[src]
            pos = np.zeros((64 * 64, 3))
            pos[pix] = pts[src]
            nr = np.zeros((64 * 64, 3))
            nr[pix] = nrm[src]
            valid = np.zeros(64 * 64, bool)
            valid[pix] = True
            valid = valid.reshape(64, 64)
            # fill the figure's pixels no voxel landed on (rounding) and extrapolate everywhere (inverse maps)
            _, (iy, ix) = ndimage.distance_transform_edt(~valid, return_indices=True)
            near = (iy * 64 + ix).ravel()
            self.pos[w] = pos[near].reshape(64, 64, 3)
            self.depth[w] = depth[near].reshape(64, 64)
            self.normal[w] = nr[near].reshape(64, 64, 3)
            self.valid[w] = sil[w]


def lift_of(sprites, look, addons=()):
    key = ("lift", look, tuple(addons))
    if key not in _cache:
        _cache[key] = Lift(sprites, look, addons)
    return _cache[key]


# ------------------------------------------------------------------ the shared walk: where a part is per frame

def part_shift(sprites, frame, zone):
    """(dx, dy) moving the Citizen's `zone` (HEAD / BODY) from its standing frame (same way, on foot) to `frame`"""
    key = ("shift", frame, zone)
    if key in _cache:
        return _cache[key]
    import paperdoll_molds
    way = frame[0]
    stand = (way, False, 0, False)
    a = np.array(frame_of(sprites, 128, stand).convert("RGBA")).astype(float)
    b = np.array(frame_of(sprites, 128, frame).convert("RGBA")).astype(float)
    za = paperdoll_molds.zones(sprites, stand) == zone
    sel = (a[..., 3] > 0) & za
    ys, xs = np.nonzero(sel)
    la, lb = luma(a[..., :3]), luma(b[..., :3])
    # the skeleton's joints give the guess, the Citizen's own pixels the whole-pixel answer near it
    J, J0 = joints2d(frame), joints2d(stand)
    guess = J["head"] - J0["head"] if zone == HEAD else ((J["neck"] + J["pelvis"]) - (J0["neck"] + J0["pelvis"])) / 2
    gx0, gy0 = int(round(guess[0])), int(round(guess[1]))
    best, arg = None, (gx0, gy0)
    for dy in range(gy0 - 3, gy0 + 4):
        for dx in range(gx0 - 3, gx0 + 4):
            y2, x2 = ys + dy, xs + dx
            ok = (y2 >= 0) & (y2 < 64) & (x2 >= 0) & (x2 < 64)
            if ok.sum() < 0.8 * len(ys):
                continue
            on = b[y2[ok], x2[ok], 3] > 0
            cost = np.where(on, np.abs(la[ys[ok], xs[ok]] - lb[y2[ok], x2[ok]]), 120.0).mean()
            cost += 0.05 * ((dx - guess[0]) ** 2 + (dy - guess[1]) ** 2)
            if best is None or cost < best:
                best, arg = cost, (dx, dy)
    _cache[key] = arg
    return arg


# ------------------------------------------------------------------ pixel-art helpers

def _is_line(pic):
    """the dark outline pixels of a picture (luma < 50 and touching the transparent outside)"""
    a = pic[..., 3] > 0
    dark = a & (luma(pic[..., :3].astype(float)) < 50)
    out = ndimage.binary_dilation(~a, structure=np.ones((3, 3), bool))
    return dark & out


def _outline(pic, keep_under=None):
    """a fresh 1 px black outline around the coloured pixels (4-neighbours, as the official art)"""
    a = pic[..., 3] > 0
    ring = ndimage.binary_dilation(a, structure=np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], bool)) & ~a
    if keep_under is not None:
        ring &= ~keep_under
    out = pic.copy()
    out[ring] = (12, 10, 10, 255)
    return out


def _over(base, top):
    out = base.copy()
    sel = top[..., 3] > 0
    out[sel] = top[sel]
    return out


# ------------------------------------------------------------------ the shared skeleton, per frame (2D)

def joints2d(frame):
    """the Citizen's 2D joints in a frame (tibia-body.json, all 72 frames): name -> np.array((x, y))"""
    if "joints" not in _cache:
        d = json.load(open(os.path.join(HERE, "tibia-body.json")))
        _cache["joints"] = {tuple(x["frame"]): {k: np.array(v, float) for k, v in x["joints"].items()}
                            for x in d["frames"]}
    return _cache["joints"][tuple(frame)]


DOWN = -M[:, 2] / np.abs(M[:, 2]).sum() * 2  # screen image of one unit of height downwards (~(1, 1))


# ------------------------------------------------------------------ the modifications

def pauldrons(lift, piece, way, scale=1.3):
    """the shoulder caps of the piece (around the skeleton's shoulders of the standing frame, not down the arm,
    not over the neck), enlarged about a point inside each shoulder; drawn where the lifted figure does not hide
    them (the far cap stays behind the chest): a 64x64x4 layer"""
    J = joints2d((way, False, 0, False))
    dep = lift.depth[way]
    interior = (piece[..., 3] > 0) & ~_is_line(piece)
    layer = np.zeros_like(piece)
    zbuf = np.full((64, 64), -np.inf)
    gy, gx = np.mgrid[0:64, 0:64].astype(float)
    for side in ("l", "r"):
        sh, el, neck = J[side + "_shoulder"], J[side + "_elbow"], J["neck"]
        arm = (el - sh) / max(np.linalg.norm(el - sh), 1e-3)
        out = (sh - neck) / max(np.linalg.norm(sh - neck), 1e-3)
        rel = np.stack([gx - sh[0], gy - sh[1]], -1)
        cap = interior & (np.linalg.norm(rel, axis=-1) < 4.6) & (rel @ arm < 2.0) & (rel @ out > -1.5)
        cap &= (rel @ (-DOWN / np.linalg.norm(DOWN))) < 3.5  # not the helmet / neck above it
        if cap.sum() < 4:
            continue
        c2 = sh - 1.2 * out + 1.0 * arm  # inside the shoulder: the cap grows outwards and up
        ci = np.round(sh).astype(int).clip(0, 63)
        dc = dep[ci[1], ci[0]] - 2.0
        su = np.round(c2[0] + (gx - c2[0]) / scale).astype(int).clip(0, 63)
        sv = np.round(c2[1] + (gy - c2[1]) / scale).astype(int).clip(0, 63)
        hit = cap[sv, su]
        dnew = dc + scale * (dep[sv, su] - dc)
        front = lift.valid[way] & (dep > dnew + 1.5) & ~cap
        hit &= ~front & (dnew > zbuf)
        layer[hit] = piece[sv[hit], su[hit]]
        zbuf[hit] = dnew[hit]
    return layer


def skirt_map(lift, frame, s_top, k, flare, shift):
    """inverse map of the skirt stretch in one frame: target pixel -> source pixel. Below the diagonal level s_top
    (s = (x + y) / 2, the screen image of the height), the drop is stretched by k along the image of the
    vertical, and pushed out by `flare` x drop along the lifted surface normal's horizontal part"""
    way = frame[0]
    nrm = lift.normal[way]
    gy, gx = np.mgrid[0:64, 0:64].astype(float)
    su, sv = gx.copy(), gy.copy()

    def disp(u, v):
        ui = np.round(u - shift[0]).astype(int).clip(0, 63)
        vi = np.round(v - shift[1]).astype(int).clip(0, 63)
        drop = np.clip((u + v) / 2 - s_top, 0, None)
        n = nrm[vi, ui].copy()
        n[..., 2] = 0
        n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-3)
        side = to_world(n, way) @ M.T
        return (k - 1) * drop[..., None] * DOWN + flare * drop[..., None] * side

    step = 1.0 / (k + 2 * flare)  # damped fixed point (the stretch's slope is k > 2: plain iteration diverges)
    for _ in range(24):
        d = disp(su, sv)
        su, sv = su + step * (gx - su - d[..., 0]), sv + step * (gy - sv - d[..., 1])
    return su, sv


def _near_segments(frame, names, reach):
    """the pixels within `reach` of the skeleton's segments (pairs of joint names) in a frame"""
    J = joints2d(frame)
    gy, gx = np.mgrid[0:64, 0:64].astype(float)
    p = np.stack([gx, gy], -1)
    out = np.zeros((64, 64), bool)
    for a, b in names:
        A, B = J[a], J[b]
        t = np.clip(((p - A) @ (B - A)) / max((B - A) @ (B - A), 1e-6), 0, 1)
        out |= np.linalg.norm(p - (A + t[..., None] * (B - A)), axis=-1) < reach
    return out


ARMS = (("l_elbow", "l_wrist"), ("r_elbow", "r_wrist"))


def stretched(lift, pic, frame, s_top, k, flare, shift):
    """the picture with its part below s_top (not the forearms) stretched (skirt_map): (the rest, the layer)"""
    a = pic[..., 3] > 0
    gy, gx = np.mgrid[0:64, 0:64]
    part = a & ((gx + gy) / 2 > s_top - 0.5) & ~_near_segments(frame, ARMS, 2.6)
    su, sv = skirt_map(lift, frame, s_top, k, flare, shift)
    ui, vi = np.round(su).astype(int), np.round(sv).astype(int)
    ok = (ui >= 0) & (ui < 64) & (vi >= 0) & (vi < 64)
    ui, vi = ui.clip(0, 63), vi.clip(0, 63)
    interior = part & ~_is_line(pic)
    take = ok & interior[vi, ui] & ((gx + gy) / 2 > s_top - 0.5)
    layer = np.zeros_like(pic)
    layer[take] = pic[vi[take], ui[take]]
    rest = pic.copy()
    rest[part] = 0
    return rest, layer


def _tube_points(path, r0, r1, n=60, m=24):
    """points, normals of a tapered tube along a polyline (body coords)"""
    path = np.asarray(path, float)
    t = np.linspace(0, 1, n)
    seg = np.cumsum(np.r_[0, np.linalg.norm(np.diff(path, axis=0), axis=1)])
    seg /= seg[-1]
    c = np.stack([np.interp(t, seg, path[:, k]) for k in range(3)], 1)
    tan = np.gradient(c, axis=0)
    tan /= np.linalg.norm(tan, axis=1, keepdims=True)
    ref = np.where(np.abs(tan[:, 2:3]) < 0.9, np.array([[0, 0, 1.0]]), np.array([[1.0, 0, 0]]))
    a = np.cross(tan, ref)
    a /= np.linalg.norm(a, axis=1, keepdims=True)
    b = np.cross(tan, a)
    ang = np.linspace(0, 2 * np.pi, m, endpoint=False)
    rad = r0 + (r1 - r0) * t ** 1.2
    nr = np.cos(ang)[None, :, None] * a[:, None] + np.sin(ang)[None, :, None] * b[:, None]
    pts = c[:, None] + rad[:, None, None] * nr
    return pts.reshape(-1, 3), nr.reshape(-1, 3)


def horn_paths(style="curved", size=1.0):
    """two horns on the helmet's sides, head-local body coords (forward, left, up from the head's centre)"""
    out = []
    for sign in (1, -1):
        if style == "up":  # a crest of two short upright horns (zaoan, ancients)
            path = [(0.3, sign * 3.8, 2.0), (0.5, sign * 5.8, 3.6), (0.9, sign * 7.0, 6.0), (1.4, sign * 6.8, 8.8)]
            r0 = 1.25
        else:  # viking: out, then up and forward
            path = [(0.0, sign * 3.6, 0.8), (0.2, sign * 6.0, 1.8), (0.8, sign * 7.6, 4.0), (1.6, sign * 7.4, 6.6),
                    (2.4, sign * 6.2, 8.0)]
            r0 = 1.5
        out.append(([tuple(np.array(p) * size) for p in path], r0 * size, 0.25))
    return out


def horns(lift, way, colour, kind="template", style="curved", S=4, size=0.75):
    """the horns: a 3D tube per side, placed on the skeleton's head of the standing frame, rendered at S x by
    splatting, z-tested against the lifted head, turned into Tibia pixels by renderstyle.to_tibia: 64x64x4"""
    from paperdoll_x5_renderstyle import Material, to_tibia
    head = joints2d((way, False, 0, False))["head"]
    hi = np.round(head).astype(int).clip(0, 63)
    d_head = lift.depth[way][hi[1], hi[0]] - 4.0  # the head's centre lies ~ a head radius behind its surface
    H = 64 * S
    zb = np.full((H, H), -np.inf)
    nrm = np.zeros((H, H, 3))
    part = np.zeros((H, H), int)
    for i, (path, r0, r1) in enumerate(horn_paths(style, size)):
        pts, nr = _tube_points(path, r0, r1, n=90, m=40)
        W = to_world(pts, way)
        uv = head + W @ M.T
        dep = d_head + W @ VIEW
        ui, vi = np.floor(uv[:, 0] * S).astype(int), np.floor(uv[:, 1] * S).astype(int)
        ok = (ui >= 0) & (ui < H) & (vi >= 0) & (vi < H)
        sn = screen_normal(nr, way)
        order = np.argsort(dep[ok])
        for du in range(-1, 2):  # splat 3x3 hi-res pixels per point
            for dv in range(-1, 2):
                uu, vv = (ui[ok] + du).clip(0, H - 1)[order], (vi[ok] + dv).clip(0, H - 1)[order]
                dd, nn = dep[ok][order], sn[ok][order]
                better = dd > zb[vv, uu]
                zb[vv[better], uu[better]] = dd[better]
                nrm[vv[better], uu[better]] = nn[better]
                part[vv[better], uu[better]] = i + 1
    fig = np.repeat(np.repeat(lift.depth[way], S, 0), S, 1)
    inside = np.repeat(np.repeat(lift.valid[way], S, 0), S, 1)
    cover = np.isfinite(zb) & ~(inside & (fig > zb + 0.8))
    mats = np.where(cover, 1, 0)
    depth = np.where(cover, -zb * S, np.inf)
    out = to_tibia(None, depth, nrm, mats, {1: Material(kind, colour)}, parts=np.where(cover, part, 0),
                   out_size=64, outline="outside")
    lab, n = ndimage.label(out[..., 3] > 0, structure=np.ones((3, 3)))
    for i in range(1, n + 1):  # a horn tip peeking past the head alone is a speck, not a horn
        if (lab == i).sum() < 7:
            out[lab == i] = 0
    return out


# ------------------------------------------------------------------ the engine

class Lifted:
    """a mould re-rendered with 3D modifications in all 72 frames"""
    on_top = {0: True, 1: True, 2: True, 3: True}

    def __init__(self, sprites, moulded, mods, horn_colour=None, horn_kind="template"):
        self.sprites, self.base, self.mods = sprites, moulded, mods
        look, addons, region = moulded.mould
        self.region = region
        self.lift = lift_of(sprites, look, addons)
        self.horn_colour, self.horn_kind = horn_colour, horn_kind
        self.archetype = moulded.archetype + " lift3d " + ",".join(sorted(mods))
        self._stand, self._frames = {}, {}

    def _standing_layers(self, way):
        """the rigid modifications drawn in the standing frame of `way`: {name: layer}"""
        if way not in self._stand:
            piece = self.base.frame((way, False, 0, False))
            layers = {}
            if "pauldrons" in self.mods:
                layers["pauldrons"] = pauldrons(self.lift, piece, way, self.mods["pauldrons"])
            if "horns" in self.mods:
                layers["horns"] = horns(self.lift, way, self.horn_colour, self.horn_kind, self.mods["horns"])
            self._stand[way] = layers
        return self._stand[way]

    def _s_top(self, f, pic):
        """where the stretch starts in frame f: a robe at the hips; a torso grows faulds from its hem band"""
        J = joints2d(f)
        hips = float(((J["l_hip"] + J["r_hip"]) / 2).sum() / 2)
        if self.region == "robe":
            return hips + 1.0
        gy, gx = np.mgrid[0:64, 0:64]
        a = (pic[..., 3] > 0) & ~_is_line(pic) & ~_near_segments(f, ARMS, 2.6)
        s = ((gx + gy) / 2)[a]
        hem = float(np.percentile(s, 95)) if len(s) else hips
        return min(hem, hips + 1.0) - 2.0

    def frame(self, f):
        if f in self._frames:
            return self._frames[f]
        way, moving, phase, mounted = f
        pic = self.base.frame(f).copy()
        if "skirt" in self.mods and not mounted:
            k, flare = self.mods["skirt"]
            rest, layer = stretched(self.lift, pic, f, self._s_top(f, pic), k, flare, part_shift(self.sprites, f, BODY))
            pic = _over(rest, _outline(layer, keep_under=rest[..., 3] > 0))
        layers = self._standing_layers(way)
        for name in ("pauldrons", "horns"):
            if name not in layers:
                continue
            layer = layers[name]
            dx, dy = part_shift(self.sprites, f, HEAD if name == "horns" else BODY)
            moved = np.zeros_like(layer)
            ys, xs = np.nonzero(layer[..., 3] > 0)
            y2, x2 = ys + dy, xs + dx
            ok = (y2 >= 0) & (y2 < 64) & (x2 >= 0) & (x2 < 64)
            moved[y2[ok], x2[ok]] = layer[ys[ok], xs[ok]]
            if name == "pauldrons":
                moved = _outline(moved, keep_under=(pic[..., 3] > 0) & ~_is_line(pic))
            pic = _over(pic, moved)
        self._frames[f] = pic
        return pic


# ------------------------------------------------------------------ which item gets what

PAULDRONS = ("plate", "golden", "scale")
HORN_WORDS = ("horn", "ancients", "zaoan", "demon", "viking", "minotaur", "ram", "skull", "devil", "fiend")
SKIRT_WORDS = ("robe", "zaoan", "native", "tabard", "coat", "paladin", "lorica", "faulds")


def _icon_aspect(sprites, item_id):
    from paperdoll_kit import icon
    a = np.array(icon(sprites, item_id))[..., 3] > 0
    ys, xs = np.nonzero(a)
    return (ys.max() - ys.min() + 1) / max(1, xs.max() - xs.min() + 1) if len(xs) else 1.0


def _horn_colour(sprites, item_id):
    """the icon's horn colour (an RGB) and renderstyle material: a gold group of the icon if it has one (crests and
    horns are gold on most icons), else its brightest group that is not its main one"""
    import paperdoll_molds
    from paperdoll_kit import clusters, icon
    pic = np.array(icon(sprites, item_id)).astype(np.float32)
    px = pic[pic[..., 3] > 0][:, :3]
    px = px[luma(px) > 45]
    if len(px) < 8:
        cols = paperdoll_molds.icon_colours(sprites, item_id)
        return tuple(int(v) for v in paperdoll_molds.palette_rgb()[cols[-1]]), "template"
    labels, _ = clusters(px, 4)
    groups = [px[labels == g] for g in range(labels.max() + 1) if (labels == g).sum() >= max(4, 0.04 * len(px))]
    means = [g[luma(g) >= np.percentile(luma(g), 50)].mean(0) for g in groups]
    gold = [m for m in means if m[0] > 140 and m[1] > 100 and m[2] < 0.6 * m[0] and m[0] - m[2] > 70]
    if gold:
        return tuple(int(v) for v in max(gold, key=lambda m: m[0] - m[2])), "gold"
    main = int(np.argmax([len(g) for g in groups]))
    rest = [m for i, m in enumerate(means) if i != main] or means
    pick = max(rest, key=lambda m: luma(m))
    kind = "steel" if pick.max() - pick.min() < 30 and luma(pick) < 200 else "template"  # bone: no glint
    return tuple(int(v) for v in pick), kind


def plan(sprites, entry, moulded):
    """the modifications an item gets (name -> parameters), {} when none"""
    import paperdoll_molds
    name, slot = entry["name"].lower(), entry["slot"]
    kind = paperdoll_molds.kind_of(entry)
    region = moulded.mould[2]
    mods = {}
    if slot == "head" and region == "head":
        if any(w in name for w in HORN_WORDS) and kind not in ("horned", "demon"):
            mods["horns"] = "up" if any(w in name for w in ("zaoan", "ancients")) else "curved"
    if slot == "body":
        if kind in PAULDRONS and region == "body":
            mods["pauldrons"] = 1.35
        long_icon = _icon_aspect(sprites, entry["id"]) > 1.15
        if any(w in name for w in SKIRT_WORDS) or (long_icon and kind in ("leather", "coat", "scale", "plate")):
            if region != "robe":  # a robe already reaches the feet (and the 64 px frame's edge)
                mods["skirt"] = (2.4, 0.30)
    return mods


def make_x5(sprites, entry):
    import paperdoll_molds
    if entry["slot"] not in ("head", "body"):
        return None
    moulded = paperdoll_molds.make_mould(sprites, entry)
    if moulded is None:
        return None
    mods = plan(sprites, entry, moulded)
    if not mods:
        return None
    colour, kind = _horn_colour(sprites, entry["id"]) if "horns" in mods else (None, "template")
    return Lifted(sprites, moulded, mods, colour, kind)


# ------------------------------------------------------------------ checks

def shading_check(sprites, look, addons=()):
    """how well n . LIGHT explains the official template's luma on the lifted piece, per way (correlation)"""
    from paperdoll_x5_renderstyle import LIGHT
    import paperdoll_molds
    lift = lift_of(sprites, look, addons)
    out = {}
    for w in range(4):
        pic, ch = paperdoll_molds.compose(sprites, look, addons, (w, False, 0, False))
        sel = (pic[..., 3] > 0) & ~_is_line(pic) & (ch > 0)
        n = screen_normal(lift.normal[w][sel], w)
        out[w] = float(np.corrcoef(n @ LIGHT, luma(pic[sel][:, :3].astype(float)))[0, 1]) if sel.sum() > 10 else None
    return out


def cross_view_check(sprites, look, addons=()):
    """re-project each way's texture onto the hull and render it into the other ways: mean luma error and coverage
    of the official pixels (how far one 3D texture is from the 4 hand-drawn ways)"""
    import paperdoll_molds
    lift = lift_of(sprites, look, addons)
    g = np.meshgrid(*GRID, indexing="ij")
    occ = lift.occ
    surface = occ & ~ndimage.binary_erosion(occ)
    idx = np.argwhere(surface)
    pts = np.stack([GRID[k][idx[:, k]] for k in range(3)], 1)
    pics = {w: paperdoll_molds.compose(sprites, look, addons, (w, False, 0, False))[0] for w in range(4)}
    res = {}
    for src in range(4):
        uv, dep = project(pts, src)
        ui, vi = np.round(uv[:, 0]).astype(int).clip(0, 63), np.round(uv[:, 1]).astype(int).clip(0, 63)
        seen = dep > lift.depth[src][vi, ui] - 1.0
        col = luma(pics[src][vi, ui, :3].astype(float))
        have = seen & (pics[src][vi, ui, 3] > 0)
        for dst in range(4):
            if dst == src:
                continue
            uv2, dep2 = project(pts[have], dst)
            u2, v2 = np.round(uv2[:, 0]).astype(int).clip(0, 63), np.round(uv2[:, 1]).astype(int).clip(0, 63)
            vis = dep2 > lift.depth[dst][v2, u2] - 1.0
            img = np.full((64, 64), np.nan)
            img[v2[vis], u2[vis]] = col[have][vis]
            target = pics[dst][..., 3] > 0
            target &= ~_is_line(pics[dst]) & (luma(pics[dst][..., :3].astype(float)) > 50)
            both = target & ~np.isnan(img) & (img > 50)
            if both.sum() < 10:
                res[(src, dst)] = (None, None, 0.0)
                continue
            ref = luma(pics[dst][both][:, :3].astype(float))
            err = np.abs(img[both] - ref).mean()
            rnd = np.abs(np.random.default_rng(0).permutation(img[both]) - ref).mean()  # same pixels, shuffled
            res[(src, dst)] = (round(float(err), 1), round(float(rnd), 1), round(both.sum() / target.sum(), 2))
    return res


if __name__ == "__main__":
    import sys
    sys.path.insert(0, HERE)
    import paperdoll_all as A
    S = "/tmp/claude-0/-home-user/982a56b6-c70a-5d10-ad60-91d56c2c99f2/scratchpad"
    A._init("/home/user/brevesotserv-client/data/things/1525", S + "/mapper", os.path.join(HERE, "tibia-body.json"))
    sp = A._state["sprites"]
    m, c, joints, rms = fit_camera()
    print("camera", np.round(m, 3).tolist(), np.round(c, 2).tolist(), "rms %.2f" % rms)
    for look, addons in ((134, ()), (131, ()), (1210, ()), (964, ())):
        print(look, "shading corr", shading_check(sp, look, addons))
        print(look, "cross-view (luma err, coverage)", cross_view_check(sp, look, addons))
