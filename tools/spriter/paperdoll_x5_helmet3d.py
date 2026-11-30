# Paper doll x5 "helmet3d": headgear modelled in 3D from its icon and rendered into Tibia pixel art.
#
# One rigid model per item, built in the head's own frame (u right, f forward, z up; unit = the head's radius):
#   - the SHELL is a lathe of the icon's silhouette: every row of the icon's core (what sticks out removed) gives
#     the shell's radius at that height and the axis's sideways offset (a wizard hat's bent tip), so a round dome,
#     a pointed spangenhelm, a tall legion helmet, a cone hat, a crown band all come from the same rule; the
#     shell never cuts into the head (its radius is at least the head's plus a shell's thickness);
#   - the shell's front is PAINTED with the icon's own material map (the icon's pixels grouped into 2-4 colour
#     materials + a dark one, each with its own 5-tone ramp), laid on the lathe so a visor slit, a T, a nasal, a
#     trim, a gem stay where the icon has them; the back gets the main material and the icon's full-width trims;
#     a big dark opening reaching the helmet's lower edge is a FACE HOLE (cut away: the body's face shows);
#   - what sticks out of the icon's core becomes TUBES: each protrusion skeletonised (geodesic distance from the
#     core, binned) into a tapered polyline (horns, wings, spikes, dangling bits), flattened for wings; a narrow
#     top protrusion on a helmet becomes a CREST swept front to back over the dome (plumes, legion crests);
#   - kinds by name and icon: closed / open helmet, cap, hood (to the shoulders, face cut), brim hat (crown lathe
#     + a flat brim disc), pointed hat (bent cone + brim), cone hat, crown (band + points), circlet / wreath /
#     tiara / headband (a thin band, front jewel; leaves for wreaths).
# Camera: a parallel view from the south east, 35 degrees up (so faces are seen, not just crowns), its picture
# turned 45 degrees and stretched 1.13 along the up-left diagonal so a round head lands on the fitted head's ellipse
# (head_a / head_b): world up goes up-left, east right, south down, as in Tibia's oblique view; heights above the
# head are drawn a little taller (hats, crests). The face's azimuth per way is fitted so the front of the head lands
# on the Citizen's face (south, east; north and west their opposites). Each way is ray-marched once (2x supersampled, a
# signed-distance model), turned into pixels (majority material, averaged normal, 5 light bands from the top
# left, a glint on metal, tone specks cleaned, darker seams between parts, Tibia's black outline), and every
# frame of that way is the same picture moved to the frame's head joint (pixel-consistent walk/ride, as Tibia's
# own head moves). The near hand stays in front of the head.
#
#   make_x5(sprites, entry) -> Helmet3D (.frame(f) -> 64x64x4 uint8, .on_top) or None (items it does not model:
#       masks, glasses, monocles, earmuffs, animal heads, fruit/pumpkins/cakes)
#   spec_of(sprites, entry) -> the model's parameters (kind, profile, materials, tubes), for inspection
#   python paperdoll_x5_helmet3d.py <out.png> [ids]   (a head-zoomed showcase: icon, then S E N W, walk, ride)
import math
import os
import sys

import numpy as np
from scipy import ndimage

from outfit_parts import luma
from paperdoll_kit import icon, ramp_of, words

HERE = os.path.dirname(os.path.abspath(__file__))
# the camera: a parallel view from the south east and above (VIEW), its picture turned 45 degrees and stretched
# along the up-left diagonal so that a round head lands on the fitted head's ellipse (head_a / head_b): world up
# goes up-left, east right, south down, as in Tibia's own oblique view
CAM_S, STRETCH = 0.95, 1.13
VIEW = np.array([CAM_S, CAM_S, 1.0]) / np.linalg.norm([CAM_S, CAM_S, 1.0])
_EA = np.array([1.0, -1.0, 0.0]) / math.sqrt(2)          # the picture's right (north east)
_EB = np.cross(VIEW, _EA)                                # the picture's up
_EB = _EB / np.linalg.norm(_EB) * (1 if _EB[2] > 0 else -1)
_ROT = np.array([[1, -1], [-1, -1]]) / math.sqrt(2)      # picture (right, up) -> screen (x, y): 45 degrees
A_CAM = _ROT @ np.diag([1.0, STRETCH]) @ np.stack([_EA, _EB])   # world -> screen (2 x 3)
A_INV = np.linalg.pinv(A_CAM)                            # screen -> the world point on the plane through 0
# light from the upper left of the screen, a little toward the viewer
_ER = A_INV @ np.array([1.0, 0.0])
_ED = A_INV @ np.array([0.0, 1.0])
_ER, _ED = _ER / np.linalg.norm(_ER), _ED / np.linalg.norm(_ED)
LIGHT = VIEW * 0.55 - _ER * 0.75 - _ED * 0.5
LIGHT = LIGHT / np.linalg.norm(LIGHT)
HALF = (LIGHT + VIEW) / np.linalg.norm(LIGHT + VIEW)
SS = 2  # supersampling
BANDS = (-0.3, 0.22, 0.64, 0.93)
QUANT = (0.1, 0.3, 0.7, 0.92)
OUTLINE = np.array([0, 0, 0])
DARK_RAMP = np.array([[14, 12, 14], [24, 22, 26], [36, 34, 38], [52, 50, 54], [70, 68, 72]], float)

_cache = {}
WARP0, WARPK = 1.0, 1.25


def unwarp(z):
    z = np.asarray(z, float)
    return np.where(z > WARP0, WARP0 + (z - WARP0) / WARPK, z)


def warp(z):
    z = np.asarray(z, float)
    return np.where(z > WARP0, WARP0 + (z - WARP0) * WARPK, z)


_turns = {}


def _body(sprites):
    import paperdoll_head_3d as h3
    body = h3.body_of(sprites)
    key = id(sprites)
    if key not in _turns:
        _turns[key] = face_turns(body)
    return body, _turns[key]


def face_turns(body):
    """the face's azimuth per way (0 = east, pi/2 = south): the front of the head, seen by this camera, lands where
    the Citizen's face is (south and east); north and west are their opposites"""
    R = float(body.radii["head_b"])
    turns = {}
    for way, guess in ((2, 90.0), (1, 0.0)):
        f = (way, False, 0, False)
        ys, xs = np.nonzero(body.base(f)["face"])
        if len(xs) < 3:
            turns[way] = math.radians(guess)
            continue
        target = np.array([xs.mean() + 0.5, ys.mean() + 0.5]) - np.array(body.joints[f]["head"], float)
        best, bd = guess, 1e9
        for a in np.arange(guess - 80, guess + 80, 1.0):
            p = np.array([math.cos(math.radians(a)), math.sin(math.radians(a)), -0.1]) * R
            d = np.linalg.norm(A_CAM @ p * 0.75 - target)
            if d < bd:
                best, bd = a, d
        turns[way] = math.radians(best)
    turns[0] = turns[2] + math.pi
    turns[3] = turns[1] + math.pi
    return turns


# ------------------------------------------------------------------ kinds

UNSUPPORTED = ("mask", "visage", "spectacles", "monocle", "earmuffs", "werewolf", "pumpkin", "terror", "nature",
               "odd hat", "mengu", "headpiece", "regalia", "dark whispers", "glacier", "gryphon")


def kind_of(name, alpha_core_tall=1.0):
    n = name
    if any(words(n, w) for w in UNSUPPORTED) and not words(n, "helmet", "helm"):
        return None
    if words(n, "werewolf", "ultimate terror", "nature", "odd hat"):
        return None
    if words(n, "wreath"):
        return "wreath"
    if words(n, "tiara", "circlet", "diadem"):
        return "circlet"
    if words(n, "headband", "bandana"):
        return "headband"
    if words(n, "crown") and not words(n, "helmet", "helm"):
        return "crown"
    if words(n, "hood", "cowl", "gugel", "shroud", "cape", "coif", "bonehood"):
        return "hood"
    if words(n, "witch", "magician", "wizard", "ferumbras", "batwing", "jester", "party", "candy", "mage hat",
             "hat of the mad"):
        return "pointed"
    if words(n, "conical", "coned", "sedge", "jade hat", "brass helmet"):
        return "cone"
    if words(n, "hat"):
        return "brim"
    if words(n, "cap", "turban", "fur cap", "leather helmet", "chain helmet"):
        return "cap"
    return "helmet"


# ------------------------------------------------------------------ reading the icon

def _core(alpha, size, opening=True):
    if not opening:
        return ndimage.binary_fill_holes(alpha)
    r = max(2, int(round(size * 0.15)))
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
    disc = (xx * xx + yy * yy) <= r * r
    core = ndimage.binary_opening(alpha, structure=disc)
    if core.sum() < alpha.sum() * 0.4:
        core = ndimage.binary_opening(alpha, structure=np.ones((3, 3)))
    if core.sum() < alpha.sum() * 0.3:
        core = alpha.copy()
    lab, n = ndimage.label(core)
    if n > 1:
        sizes = ndimage.sum(core, lab, range(1, n + 1))
        core = lab == (1 + int(np.argmax(sizes)))
    return ndimage.binary_fill_holes(core)


def _chroma_clusters(px, kmax=4):
    """colour groups of the pixels by hue and saturation (brightness weighs little: the 3D light makes the
    shades); groups of nearly the same colour merged"""
    a = px / 255.0
    mx, mn = a.max(1), a.min(1)
    s = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    d = np.maximum(mx - mn, 1e-6)
    r, g, b = a[:, 0], a[:, 1], a[:, 2]
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) / 6.0
    w = np.clip(s * 1.5, 0, 1)
    pts = np.stack([np.cos(2 * np.pi * h) * w, np.sin(2 * np.pi * h) * w, mx * 0.25], 1)
    k = min(kmax, len(pts))
    cent = [pts[np.argmax(w)]] if w.max() > 0.25 else [pts[np.argmin(np.abs(mx - np.median(mx)))]]
    while len(cent) < k:
        dd = np.min([((pts - c) ** 2).sum(1) for c in cent], axis=0)
        if dd.max() < 0.02:
            break
        cent.append(pts[int(np.argmax(dd))])
    cent = np.array(cent)
    for _ in range(12):
        lab = np.argmin(((pts[:, None] - cent[None]) ** 2).sum(-1), 1)
        for j in range(len(cent)):
            if (lab == j).any():
                cent[j] = pts[lab == j].mean(0)
    # merge close groups and drop tiny ones into their nearest
    changed = True
    while changed and len(cent) > 1:
        changed = False
        sizes = np.bincount(lab, minlength=len(cent))
        best = None
        for i in range(len(cent)):
            for j in range(i + 1, len(cent)):
                dist = np.linalg.norm(cent[i] - cent[j])
                if dist < 0.16 or min(sizes[i], sizes[j]) < max(3, 0.04 * len(px)):
                    if best is None or dist < best[0]:
                        best = (dist, i, j)
        if best is not None:
            _, i, j = best
            keep, gone = (i, j) if sizes[i] >= sizes[j] else (j, i)
            lab[lab == gone] = keep
            cent[keep] = pts[lab == keep].mean(0)
            cent = np.delete(cent, gone, 0)
            lab[lab > gone] -= 1
            changed = True
    return lab


def _ramp(px, tones=5):
    """5 tones of one material, darkest first: the middle one the material's median colour in the icon, the
    others its shades from the icon's own darker and lighter pixels of that hue (as Tibia's ramps: shadow, dark,
    body, light, highlight), never flatter than a usable ramp"""
    px = np.asarray(px, float)
    if len(px) < 3:
        px = np.concatenate([px, px * 0.8, px * 1.1])
    lum = luma(px)
    order = np.argsort(lum)
    n = len(px)

    def at(q):
        k = order[int(np.clip(q * (n - 1), 0, n - 1))]
        lo, hi = max(0, int(q * n) - max(1, n // 10)), min(n, int(q * n) + max(1, n // 10) + 1)
        return px[order[lo:hi]].mean(0) if hi > lo else px[k]
    mid = at(0.6)
    ml = max(1.0, luma(mid[None])[0])
    out = []
    for f, q in ((0.52, 0.04), (0.74, 0.22), (1.0, 0.5), (1.22, 0.8), (1.45, 0.97)):
        want = np.clip(ml * f, 18, 250)
        c = at(q)
        c = c * want / max(1.0, luma(c[None])[0])
        # keep the hue of the middle tone mostly (icons' shades drift to grey)
        base = mid * want / ml
        c = 0.4 * c + 0.6 * base
        if f > 1:  # lighter tones lift toward white rather than overflowing a channel
            over = max(0.0, c.max() - 255)
            c = c + over * 0.0
        out.append(np.clip(c, 0, 255))
    return np.array(out)


class Spec:
    def row_z(self, y):
        return np.interp(y, self._ys, self._zs)

    def z_row(self, z):
        return np.interp(z, self._zs[::-1], self._ys[::-1])


def spec_of(sprites, entry):
    name = entry["name"]
    kind = kind_of(name)
    if kind is None:
        return None
    a = np.array(icon(sprites, entry["id"])).astype(np.float32)
    alpha = a[..., 3] > 0
    if alpha.sum() < 12:
        return None
    ys, xs = np.nonzero(alpha)
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    alpha = a[..., 3] > 0
    rgb = a[..., :3]
    lum = luma(rgb)
    H, W = alpha.shape
    # the black outline peeled (the model gets its own)
    edge = alpha & ~ndimage.binary_erosion(alpha)
    outline = edge & (lum < 50)
    body = alpha & ~outline
    opening = kind in ("helmet", "cap", "hood")
    core = _core(alpha, max(H, W), opening=opening)
    sp = Spec()
    sp.kind, sp.name, sp.id = kind, name, entry["id"]
    cy, cx = np.nonzero(core)
    top, bottom = cy.min(), cy.max()
    # ---- materials: the icon's colours in groups (+ dark)
    val = rgb.max(-1)
    dark = body & (val < min(62.0, 0.5 * float(np.median(val[body])) if body.any() else 62.0))
    lit = body & ~dark
    px = rgb[lit]
    if len(px) < 6:
        px = rgb[body]
        lit = body
    lab = _chroma_clusters(px)
    sizes = np.bincount(lab)
    order = np.argsort(-sizes)
    remap = np.zeros(len(sizes), int)
    remap[order] = np.arange(len(sizes))
    lab = remap[lab]
    nmat = len(sizes)
    mat = np.full((H, W), -1, int)
    mat[lit] = lab
    sp.ramps = [_ramp(px[lab == j]) for j in range(nmat)]
    sp.metal = []
    for j in range(nmat):
        p = px[lab == j] / 255.0
        sat = (p.max(1) - p.min(1)) / np.maximum(p.max(1), 1e-3)
        hue_gold = (p[:, 0] > p[:, 2] + 0.15) & (p[:, 1] > p[:, 2])
        sp.metal.append(bool(np.median(sat) < 0.22 or (hue_gold.mean() > 0.6 and np.median(p.max(1)) > 0.6)))
    sp.counts = [int((lab == j).sum()) for j in range(nmat)]
    sats = []
    for j in range(nmat):
        mid = sp.ramps[j][2] / 255.0
        sats.append(float((mid.max() - mid.min()) / max(mid.max(), 1e-3)))
    sp.sats = sats
    others = [j for j in range(1, nmat) if sats[j] > 0.3 and abs(sats[j] - sats[0]) + np.abs(sp.ramps[j][2] - sp.ramps[0][2]).sum() / 255 > 0.5]
    sp.gem = max(others, key=lambda j: sats[j]) if others else None
    sp.ramps.append(DARK_RAMP.copy())
    DARK = nmat
    sp.dark_id = DARK
    mat[dark] = DARK
    # fill outline pixels inside the core from their neighbours (a line between parts in the icon is a seam)
    fill = core & (mat < 0)
    if (~fill & (mat >= 0)).any():
        _, (iy, ix) = ndimage.distance_transform_edt(mat < 0, return_indices=True)
        mat = np.where(fill, mat[iy, ix], mat)
    mat = _mode_filter(mat, core, DARK)
    # ---- the face hole: a dark region inside the core reaching its lower part
    sp.hole = np.zeros((H, W), bool)
    dk = core & (mat == DARK)
    labs, n = ndimage.label(dk)
    core_area = core.sum()
    for i in range(1, n + 1):
        reg = labs == i
        ry, rx = np.nonzero(reg)
        widths = [np.sum(reg[y]) for y in np.unique(ry)]
        if kind in ("helmet", "cap", "hood") and reg.sum() > 0.1 * core_area and ry.max() >= bottom - 2 \
                and np.median(widths) > 0.36 * (cx.max() - cx.min() + 1):
            sp.hole |= reg
    if kind == "helmet":
        sp.closed = not sp.hole.any()
    else:
        sp.closed = False
    # ---- the profile: per core row, half width and centre
    rows = []
    for y in range(top, bottom + 1):
        xx = np.nonzero(core[y])[0]
        if len(xx) == 0:
            continue
        rows.append((y, (xx.max() - xx.min() + 1) / 2.0, (xx.max() + xx.min() + 1) / 2.0))
    rows = np.array(rows, float)
    sp.rows = rows
    width = rows[:, 1] * 2
    base_cx = np.median(rows[-max(2, len(rows) // 3):, 2])
    R_ = 1.0
    # brim (hats): the lowest rows much wider than the crown above
    sp.brim = None
    rb = len(rows)
    if kind in ("brim", "pointed"):
        n_ = len(rows)
        upper = np.median(width[int(n_ * 0.25):max(int(n_ * 0.25) + 1, int(n_ * 0.6))])
        wide = width > max(upper * 1.2, width.max() * 0.75)
        lowpart = np.arange(len(rows)) > len(rows) * 0.5
        idx = np.nonzero(wide & lowpart)[0]
        if len(idx):
            rb = int(idx.min())
            sp.brim = {"half": float(width[idx].max() / 2), "rows": len(rows) - rb}
    crown_rows = rows[:rb]
    if kind in ("helmet", "cap", "hood"):
        ref = np.max(crown_rows[:, 1] * 2)
        sc = 2.28 * R_ / ref if kind != "hood" else 2.5 * R_ / ref
        zbot = {"helmet": -0.92 if sp.closed else -0.62, "cap": -0.45, "hood": -1.45}[kind]
    elif kind in ("brim", "pointed"):
        lower = crown_rows[-max(2, len(crown_rows) // 4):, 1] * 2
        ref = np.median(lower) if len(lower) else width.max()
        sc = 2.12 * R_ / ref
        if sp.brim is not None:  # a narrow crown on a wide brim (a mage's hat): the brim sets the size
            sc = min(sc, 2 * 1.55 * R_ / (2 * sp.brim["half"]))
        zbot = 0.22
    elif kind == "cone":
        ref = width.max()
        sc = 3.3 * R_ / ref
        zbot = 0.12
    elif kind == "crown":
        ref = np.median(width)
        sc = 2.18 * R_ / ref
        zbot = 0.12
    else:  # bands
        ref = width.max()
        sc = 2.2 * R_ / ref
        zbot = 0.05
    sp.sc, sp.zbot = sc, zbot
    # rows -> z (bottom of the crown part at zbot)
    ylow = crown_rows[-1, 0] + 1
    # rows -> z: helmets stretch the icon's core between the jaw (or brow) and just over the head's top (the
    # icon's dome is drawn seen a little from above: taller than the helmet is); hats keep the icon's
    # proportions, taller above the head (Tibia draws hats tall)
    ytop = crown_rows[0, 0]
    core_h = ylow - ytop
    tall = core_h / max(1.0, 2 * crown_rows[:, 1].max())
    ys_ = np.arange(-64.0, 96.0, 0.25)
    if kind in ("helmet", "cap", "hood"):
        zt = {"helmet": 1.2, "cap": 1.16, "hood": 1.32}[kind] + 0.6 * max(0.0, tall - 1.15)
        scz = (zt - zbot) / core_h
        zs_ = np.where(ys_ < ytop, zt + (ytop - ys_) * sc * 1.25,
                       np.where(ys_ > ylow, zbot - (ys_ - ylow) * sc, zbot + (ylow - ys_) * scz))
    else:
        zs_ = warp(zbot + (ylow - ys_) * sc)
    sp._ys, sp._zs = ys_, zs_
    z = sp.row_z(crown_rows[:, 0] + 0.5)
    r = crown_rows[:, 1] * sc
    off = (crown_rows[:, 2] - base_cx) * sc
    if kind == "pointed":
        # the tip falls back as well as to the side: the icon's sideways bend shared between both
        pass
    sp.icon_rows = crown_rows
    sp.icon_box = (top, ylow, base_cx)
    sp.prof_z = z[::-1].copy()   # increasing z
    sp.prof_r = r[::-1].copy()
    sp.prof_off = off[::-1].copy()
    sp.ztop = float(sp.row_z(ytop))
    sp.thick = 0.16
    sp.mat = mat
    sp.core = core
    sp.icon_rgb = rgb
    # material of the back: the main one, with full-width trims kept
    sp.back_rows = {}
    for y, hw, c in crown_rows:
        y = int(y)
        m = mat[y][core[y]]
        m = m[m >= 0]
        if len(m) == 0:
            continue
        vals, cnt = np.unique(m, return_counts=True)
        top_m = vals[np.argmax(cnt)]
        sp.back_rows[y] = int(top_m) if (top_m != DARK and cnt.max() > 0.6 * len(m)) else 0
    if sp.brim is not None:
        by = rows[rb:, 0].astype(int)
        m = mat[by][core[by]]
        m = m[(m >= 0) & (m != DARK)]
        sp.brim["mat"] = int(np.bincount(m).argmax()) if len(m) else 0
    # ---- protrusions -> tubes
    sp.tubes = []
    sp.crest = None
    if kind in ("helmet", "cap", "hood"):
        out = alpha & ~ndimage.binary_dilation(core, iterations=1)
        labs, n = ndimage.label(out, structure=np.ones((3, 3)))
        dist_core = ndimage.distance_transform_edt(~core)
        for i in range(1, n + 1):
            reg = labs == i
            if reg.sum() < 5:
                continue
            ry, rx = np.nonzero(reg)
            regpx = rgb[reg & body]
            if len(regpx) < 3:
                regpx = rgb[reg]
            rm = mat[reg & body]
            rm = rm[rm >= 0]
            # colour: the region's own ramp unless it is mostly one of the helmet's materials
            ramp = _ramp(regpx[luma(regpx) > 40] if (luma(regpx) > 40).sum() >= 3 else regpx)
            midx = (cx.min() + cx.max()) / 2
            core_w = cx.max() - cx.min() + 1
            is_top = ry.mean() < top + (bottom - top) * 0.25 and abs(rx.mean() - midx) < core_w * 0.28
            wide_x = rx.max() - rx.min() + 1
            plumed = words(name, "plume", "royal", "legion", "crest", "warrior", "crusader", "spartan", "centurion",
                           "demon")
            if is_top and sp.crest is None and (plumed or wide_x > core_w * 0.5):
                hgt = (top - ry.min() + 1)
                sp.crest = {"h": max(1.5, hgt) * sc, "w": max(1.0, wide_x) * sc, "ramp": ramp,
                            "plume": True, "across": wide_x > core_w * 0.5}
                continue
            # skeleton: geodesic distance from the core within the region, binned
            seed = reg & ndimage.binary_dilation(core, iterations=2)
            if not seed.any():
                d0 = np.where(reg, dist_core, np.inf)
                seed = reg & (d0 <= d0[reg].min() + 0.5)
            geo = _geodesic(reg, seed)
            gmax = geo[reg].max()
            nb = int(np.clip(round(gmax / 2.0), 2, 7))
            pts = []
            inside = ndimage.distance_transform_edt(np.pad(reg, 1))[1:-1, 1:-1]
            for b in range(nb):
                selb = reg & (geo >= gmax * b / nb) & (geo <= gmax * (b + 1) / nb + 0.01)
                if not selb.any():
                    continue
                by_, bx_ = np.nonzero(selb)
                pts.append((bx_.mean() + 0.5, by_.mean() + 0.5, max(0.55, float(inside[selb].max()) - 0.3)))
            if len(pts) < 2:
                continue
            # the root: on the core's edge nearest the first point
            p0 = pts[0]
            _, (iy, ix) = ndimage.distance_transform_edt(~core, return_indices=True)
            ry0, rx0 = int(min(H - 1, max(0, p0[1]))), int(min(W - 1, max(0, p0[0])))
            root = (ix[ry0, rx0] + 0.5, iy[ry0, rx0] + 0.5, pts[0][2])
            pts = [root] + pts
            flat = words(name, "wing", "feather", "falcon", "eagle") or (reg.sum() > 0.35 * core_area)
            sp.tubes.append({"pts": pts, "ramp": ramp, "flat": flat, "size": int(reg.sum())})
    # name-driven horns when the icon shows none
    if kind == "helmet" and not sp.tubes and words(name, "horned", "viking", "devil"):
        hp = [(base_cx - 0.9 * ref / 2, top + (bottom - top) * 0.35, 1.6), (base_cx - 1.4 * ref / 2, top + (bottom - top) * 0.25, 1.3),
              (base_cx - 1.6 * ref / 2, top - (bottom - top) * 0.1, 0.6)]
        sp.tubes.append({"pts": hp, "ramp": _ramp(np.array([[230, 220, 190], [180, 170, 140], [120, 110, 90.]])), "flat": False,
                         "size": 10})
    # mirror pairs: a tube on one side without a twin on the other gets one (icons often show one side bigger)
    sides = [t for t in sp.tubes if abs(t["pts"][-1][0] - base_cx) > 0.3 * (ref / 2)]
    lefts = [t for t in sides if t["pts"][-1][0] < base_cx]
    rights = [t for t in sides if t["pts"][-1][0] >= base_cx]
    if lefts and not rights or rights and not lefts:
        src = max(lefts or rights, key=lambda t: t["size"])
        sp.tubes.append(dict(src, pts=[(2 * base_cx - x, y, rr) for x, y, rr in src["pts"]]))
    # keep the biggest few
    sp.tubes = sorted(sp.tubes, key=lambda t: -t["size"])[:6]
    for t in sp.tubes:
        t["local"] = [((x - base_cx) * sc, float(sp.row_z(y)), rr * sc) for x, y, rr in t["pts"]]
    if sp.crest is not None:
        sp.crest["h"] *= 1.25
    return sp


def _mode_filter(mat, core, dark):
    """the material map smoothed for a model a third of the icon's size: each texel the most common material of
    its 3x3 (dark wins with 3 of 9, so slits stay)"""
    H, W = mat.shape
    out = mat.copy()
    pad = np.pad(mat, 1, constant_values=-1)
    stack = np.stack([pad[dy:dy + H, dx:dx + W] for dy in range(3) for dx in range(3)], -1)
    for y in range(H):
        for x in range(W):
            if mat[y, x] < 0 or not core[y, x]:
                continue
            v = stack[y, x]
            v = v[v >= 0]
            if (v == dark).sum() >= 3:
                out[y, x] = dark
                continue
            v = v[v != dark]
            if len(v):
                vals, cnt = np.unique(v, return_counts=True)
                out[y, x] = vals[np.argmax(cnt)]
    return out


def _geodesic(region, seed):
    dist = np.full(region.shape, np.inf)
    dist[seed] = 0
    frontier = seed.copy()
    d = 0
    st = np.ones((3, 3), bool)
    seen = seed.copy()
    while frontier.any() and d < 64:
        d += 1
        nxt = ndimage.binary_dilation(frontier, structure=st) & region & ~seen
        dist[nxt] = d
        seen |= nxt
        frontier = nxt
    return np.where(region, np.where(np.isinf(dist), d, dist), 0)


# ------------------------------------------------------------------ the 3D model (signed distances in head units)

def _capsule(q, a, b, ra, rb, flat=None):
    ab = b - a
    t = np.clip(np.sum((q - a) * ab, -1) / np.maximum(np.sum(ab * ab, -1), 1e-9), 0, 1)
    c = a + t[..., None] * ab
    d = q - c
    if flat is not None:  # squash across the plane of the part (a wing): distances along `flat` count double
        d = d + (d @ flat)[..., None] * flat * 1.6
    return np.linalg.norm(d, axis=-1) - (ra + (rb - ra) * t)


class Model:
    """the headgear in the head's frame; parts: (name, sdf(q) -> d, material function or index, kind)"""

    def __init__(self, sp):
        self.sp = sp
        self.parts = []
        k = sp.kind
        z, r, off = sp.prof_z, sp.prof_r, sp.prof_off
        t = sp.thick
        # never cut into the head: radius >= the head's at that height + the shell
        head_r = np.sqrt(np.clip(1.0 - z ** 2, 0, None))
        if k in ("helmet", "cap", "hood"):
            r = np.maximum(r, head_r * 1.0 + t + 0.04)
            ztop = max(sp.ztop, 1.0 + t + 0.06)
            if ztop > z.max():
                z = np.append(z, ztop)
                r = np.append(r, r[-1] * 0.35)
                off = np.append(off, off[-1])
        elif k in ("brim", "pointed", "cone"):
            r = np.maximum(r, head_r * 1.0 + t)
            ztop = sp.ztop
            want = {"brim": 1.6, "pointed": 3.3, "cone": 1.3}[k]
            if ztop < want or ztop > want * 1.35:  # hats a little taller than the icon's squat view, not giants
                goal = want if ztop < want else want * 1.35
                z = z[0] + (z - z[0]) * (goal - z[0]) / max(0.1, ztop - z[0])
                ztop = goal
            if k == "pointed":  # a pointed tip
                r = np.where(z > z[0] + (ztop - z[0]) * 0.75, np.minimum(r, np.maximum(0.06, (ztop - z) * 0.9)), r)
        else:
            # bands: a ring round the head at the brow, following the head's curve
            zb, h, t = {"crown": (0.32, 0.5, 0.16), "circlet": (0.36, 0.3, 0.18), "headband": (0.28, 0.36, 0.16),
                        "wreath": (0.34, 0.34, 0.26)}[k]
            z = np.linspace(zb, zb + h, 6)
            r = np.sqrt(np.clip(1.0 - z ** 2, 0, None)) + t * 0.5 + 0.03
            off = np.zeros_like(z)
            ztop = zb + h
            self.band_t = t
        # pointed tips: the icon's sideways bend shared between going back and going sideways
        self.off_u = off * (0.6 if k == "pointed" else 1.0)
        self.off_f = -np.abs(off) * (0.8 if k == "pointed" else 0.0)
        self.z, self.r, self.ztop = z, r, ztop
        self.thick = getattr(self, "band_t", sp.thick)
        self.open_top = k in ("crown", "circlet", "headband", "wreath")
        self.kf = 1.0 / 1.06 if k in ("helmet", "cap", "hood") else 1.0
        self.parts.append(("shell", self.sd_shell))
        if sp.brim is not None:
            self.brim_r = float(np.clip(sp.brim["half"] * sp.sc, 1.45, 1.8 if k == "pointed" else 1.55))
            self.parts.append(("brim", self.sd_brim))
        if k == "crown":
            self.points = 7
            self.parts.append(("points", self.sd_points))
        if k in ("crown", "circlet", "headband") and sp.gem is not None:
            zg = (self.z[0] + self.ztop) / 2
            self.gem_c = np.array([0.0, float(np.interp(zg, self.z, self.r)) + 0.02, zg])
            self.parts.append(("gem", lambda q: np.linalg.norm(q - self.gem_c, axis=-1) - 0.17))
        self.tubes = []
        for i, tb in enumerate(sp.tubes):
            pts = tb["local"]
            segs = []
            for j in range(len(pts) - 1):
                (u0, z0, r0), (u1, z1, r1) = pts[j], pts[j + 1]
                f0 = 0.15 if j == 0 else 0.1
                last = j == len(pts) - 2
                # thinner than the icon's pixels (the outline adds a pixel on each side), tapering to the tip
                segs.append((np.array([u0, 0.0, z0]), np.array([u1, 0.0, z1]), max(0.09, min(r0 * 0.72, 0.45)),
                             0.05 if last and not tb["flat"] else max(0.06, min(r1 * 0.72, 0.4))))
            # the root sits inside the shell
            a0 = segs[0][0]
            ur = np.interp(a0[2], self.z, self.r)
            if abs(a0[0]) > 1e-3:
                a0 = np.array([np.sign(a0[0]) * min(abs(a0[0]), ur * 0.85), 0.0, a0[2]])
            segs[0] = (a0,) + segs[0][1:]
            self.tubes.append((segs, tb["flat"]))
            self.parts.append(("tube%d" % i, lambda q, s=segs, fl=tb["flat"]: self.sd_tube(q, s, fl)))
        if sp.crest is not None:
            self.parts.append(("crest", self.sd_crest))
        self.parts.append(("head", self.sd_head))

    def radius_at(self, zq):
        return np.interp(zq, self.z, self.r, left=self.r[0], right=0.0)

    def sd_head(self, q):
        return np.linalg.norm(q * np.array([1.0, 0.95, 1.0]), axis=-1) - 0.97

    def sd_shell(self, q):
        u, f, z = q[..., 0], q[..., 1], q[..., 2]
        r = np.interp(z, self.z, self.r)
        ou = np.interp(z, self.z, self.off_u)
        of = np.interp(z, self.z, self.off_f)
        rad = np.sqrt((u - ou) ** 2 + ((f - of) * self.kf) ** 2)
        side = (rad - r) * 0.75
        zb = self.z[0]
        if self.open_top:
            outer = np.maximum(side, np.maximum(zb - z, z - self.ztop))
        else:
            outer = np.maximum(side, np.maximum(zb - z, z - self.ztop))
        inner = side + self.thick
        return np.maximum(outer, -inner)

    def sd_brim(self, q):
        u, f, z = q[..., 0], q[..., 1], q[..., 2]
        zb = self.z[0] + 0.02
        rad = np.sqrt(u ** 2 + f ** 2)
        # a brim drooping a little at its edge
        droop = 0.12 * np.clip(rad - 1.0, 0, None) ** 2
        d = np.maximum(rad - self.brim_r, np.abs(z - zb + droop) - 0.07)
        return d

    def sd_points(self, q):
        u, f, z = q[..., 0], q[..., 1], q[..., 2]
        ang = np.arctan2(f, u)
        step = 2 * np.pi / self.points
        a = (np.round(ang / step)) * step
        rc = float(np.interp(self.ztop - 0.05, self.z, self.r))
        c = np.stack([np.cos(a) * rc, np.sin(a) * rc, np.full(a.shape, self.ztop - 0.05)], -1)
        tip = c * 1.08 + np.array([0, 0, 0.7])
        tip[..., 2] = self.ztop + 0.62
        return _capsule(q, c, tip, 0.24, 0.05)

    def sd_tube(self, q, segs, flat):
        d = None
        for a, b, ra, rb in segs:
            for s in (1.0,):
                e = _capsule(q, a, b, ra, rb, np.array([0.0, 1.0, 0.0]) if flat else None)
                d = e if d is None else np.minimum(d, e)
        return d

    def sd_crest(self, q):
        c = self.sp.crest
        u, f, z = q[..., 0], q[..., 1], q[..., 2]
        # an arc over the top from the brow (front) to the nape, at the shell's top + half the crest's height
        h = min(c["h"], 0.9)
        w = max(0.12, min(c["w"] / 2, 0.35))
        rr = self.ztop + h * 0.5 - 0.1
        if c.get("across"):  # a crest from ear to ear (a fan of feathers across the top)
            u, f = f, u
            w = max(0.12, min(c["w"] / 2, 0.3)) * 0 + 0.22
        ang = np.arctan2(z, f)  # 90 deg = straight up
        ang_c = np.clip(ang, math.radians(30 if c["plume"] else 60), math.radians(175 if c["plume"] else 120))
        cf, cz = np.cos(ang_c) * rr, np.sin(ang_c) * rr
        dr = np.sqrt((f - cf) ** 2 + (z - cz) ** 2)
        # a fin: as tall as the icon's crest, as wide (rounded at its edge)
        return np.maximum(dr - h * 0.5, np.abs(u) - w) * 0.9


# ------------------------------------------------------------------ rendering one way

class Helmet3D:
    slot = "head"

    def __init__(self, sprites, entry, sp):
        self.sprites, self.entry, self.sp = sprites, entry, sp
        self.key = "item_%d" % entry["id"]
        self.item_id, self.name = entry["id"], entry["name"]
        self.archetype = "helmet3d " + sp.kind
        self.body, self.turns = _body(sprites)
        self.R = float(self.body.radii["head_b"]) * 0.87
        self.model = Model(sp)
        self.on_top = {0: True, 1: True, 2: True, 3: True}
        self._ways = {}
        self._frames = {}

    # the picture of one way, in a window around the head (head centre at (cx, cy) of the window)
    def way_picture(self, way, frac):
        key = (way, frac)
        if key in self._ways:
            return self._ways[key]
        R = self.R
        az = self.turns[way]
        fwd = np.array([math.cos(az), math.sin(az), 0.0])
        right = np.array([-fwd[1], fwd[0], 0.0])
        up = np.array([0.0, 0.0, 1.0])
        M = np.stack([right, fwd, up], 0)  # world -> local rows
        half = 22
        n = 2 * half * SS
        coords = (np.arange(n) + 0.5) / SS - half
        gx, gy = np.meshgrid(coords - frac[0], coords - frac[1])
        P0 = np.stack([gx / R, gy / R], -1) @ A_INV.T       # on the plane through the head's centre
        # sphere tracing toward the scene along -VIEW
        T0 = 6.0
        t = np.full(gx.shape, T0)
        hit = np.zeros(gx.shape, bool)
        alive = np.ones(gx.shape, bool)
        parts = self.model.parts
        for _ in range(160):
            idx = np.nonzero(alive)
            if len(idx[0]) == 0:
                break
            tt = t[idx]
            P = P0[idx] + tt[:, None] * VIEW
            q = P @ M.T
            d = np.min([fn(q) for _, fn in parts], axis=0)
            done = d < 0.01
            hit[idx[0][done], idx[1][done]] = True
            alive[idx[0][done], idx[1][done]] = False
            tn = tt - np.maximum(d, 0.004) * 0.7
            t[idx] = np.where(done, tt, tn)
            gone = tn < -5.0
            alive[idx[0][gone & ~done], idx[1][gone & ~done]] = False
        P = P0 + t[..., None] * VIEW
        q = P @ M.T
        ds = np.stack([fn(q) for _, fn in parts], 0)
        part = np.argmin(ds, 0)
        names = [nm for nm, _ in parts]
        # normals (world) of the part hit
        eps = 0.02
        normal = np.zeros(P.shape)
        for k, (_, fn) in enumerate(parts):
            sel = hit & (part == k)
            if not sel.any():
                continue
            pp = P[sel]
            g = np.stack([fn((pp + np.eye(3)[i] * eps) @ M.T) - fn((pp - np.eye(3)[i] * eps) @ M.T) for i in range(3)], -1)
            normal[sel] = g / np.maximum(np.linalg.norm(g, axis=-1, keepdims=True), 1e-9)
        # materials and transparency
        sp = self.sp
        mat = np.full(gx.shape, -1, int)     # material index into sp.ramps; -1 none
        detail = np.zeros(gx.shape)
        pid = np.full(gx.shape, -1, int)     # part id (for seams)
        head_i = names.index("head")
        show = hit & (part != head_i)
        # the shell: painted with the icon's material map
        shell = show & (part == names.index("shell"))
        if shell.any():
            self._detail = None
            m, cut = self.paint_shell(q[shell], normal[shell])
            mat[shell] = m
            if self._detail is not None:
                detail[shell] = self._detail
            show[np.nonzero(shell)[0][cut], np.nonzero(shell)[1][cut]] = False
        for k, nm in enumerate(names):
            sel = show & (part == k)
            if nm == "brim":
                mat[sel] = sp.brim["mat"]
            elif nm == "points":
                mat[sel] = 0 if sp.kind == "crown" else self.top_material()
            elif nm == "gem":
                mat[sel] = sp.gem
            elif nm.startswith("tube"):
                mat[sel] = 100 + int(nm[4:])
            elif nm == "crest":
                mat[sel] = 200
            pid[sel] = k
        # the inside of a shell seen through its opening: shadow
        inner = shell & show & ((normal @ VIEW) < -0.05)
        # nothing far below the jaw (hoods excepted)
        zl = q[..., 2]
        if sp.kind != "hood":
            show &= zl > -1.25
        lit = normal @ LIGHT
        if "brim" in names:  # the brim a step darker than the crown it carries (reads as its own part)
            lit = np.where(part == names.index("brim"), lit - 0.35, lit)
        spec = normal @ HALF
        res = {"show": show, "mat": mat, "pid": pid, "lit": lit, "spec": spec, "inner": inner, "detail": detail}
        out = self.pixelise(res)
        self._ways[key] = out
        return out

    def top_material(self):
        sp = self.sp
        y = int(sp.icon_rows[0][0])
        return sp.back_rows.get(y, 0)

    def paint_shell(self, q, n):
        sp, mdl = self.sp, self.model
        u, f, z = q[:, 0], q[:, 1], q[:, 2]
        if sp.kind in ("crown", "circlet", "headband", "wreath"):
            return self.paint_band(u, f, z), np.zeros(len(u), bool)
        top, ylow, base_cx = sp.icon_box
        y = sp.z_row(z)
        yi = np.clip(np.floor(y).astype(int), int(sp.icon_rows[0][0]), int(sp.icon_rows[-1][0]))
        row_of = {int(rw[0]): i for i, rw in enumerate(sp.icon_rows)}
        ri = np.array([row_of.get(v, 0) for v in yi])
        hw = sp.icon_rows[ri, 1]
        cxr = sp.icon_rows[ri, 2]
        ou = np.interp(z, mdl.z, mdl.off_u)
        r = np.interp(z, mdl.z, mdl.r)
        # front: the icon spread over the front half, a little round the sides
        un = np.clip((u - ou) / np.maximum(r, 1e-3), -1, 1)
        x = cxr + un * hw * 1.0 - 0.5
        xi = np.clip(np.round(x).astype(int), 0, sp.mat.shape[1] - 1)
        m = sp.mat[yi, xi]
        cut = sp.hole[yi, xi] & (f > 0)
        back = f < -0.15 * r
        if sp.kind in ("crown", "circlet", "headband", "wreath", "brim", "pointed", "cone"):
            back = f < -0.55 * r  # bands and hats: the icon's pattern goes round
        bm = np.array([sp.back_rows.get(int(v), 0) for v in yi])
        m = np.where(back, bm, m)
        m = np.where(m < 0, bm, m)
        cut &= ~back
        # open helmets, caps and hoods: the face is always open (brow to chin, cheek to cheek)
        if sp.kind in ("cap", "hood") or (sp.kind == "helmet" and not sp.closed):
            brow = {"cap": 0.18, "hood": 0.42, "helmet": 0.12}[sp.kind]
            face = (f > 0.35) & (z < brow) & (np.abs(u) < (0.72 if sp.kind != "hood" else 0.62))
            cut |= face
        # a closed helmet whose icon has no dark slit gets one at the eyes
        if sp.kind == "helmet" and sp.closed and not (sp.mat == sp.dark_id).any():
            slit = (f > 0.4) & (np.abs(z - 0.02) < 0.09) & (np.abs(u) < 0.6)
            m = np.where(slit, sp.dark_id, m)
        # the icon's own lines and glints: a texel much darker / lighter than its material's middle shifts a band
        lum = luma(sp.icon_rgb[yi, xi])
        mids = np.array([luma(sp.ramps[k][2][None])[0] for k in range(len(sp.ramps))])
        dev = lum - mids[np.clip(m, 0, len(mids) - 1)]
        detail = np.where(dev < -38, -1, np.where(dev > 45, 1, 0))
        detail = np.where(back | (m == sp.dark_id) | ~sp.core[yi, xi], 0, detail)
        self._detail = detail
        return m, cut

    def paint_band(self, u, f, z):
        """a band's colours: its main material; a wreath is leaves and flowers, the icon's materials scattered in
        cells of about a pixel and a half (as many of each as the icon has); a crown a darker rim at its base"""
        sp, mdl = self.sp, self.model
        m = np.zeros(len(u), int)
        if sp.kind == "wreath":
            ang = np.arctan2(f, u)
            cell = (np.floor((ang + np.pi) / (2 * np.pi) * 26).astype(int) * 7 +
                    np.floor((z - mdl.z[0]) / max(1e-3, mdl.ztop - mdl.z[0]) * 2.0).astype(int) * 3)
            w = np.array(sp.counts, float)
            w = w / w.sum()
            cum = np.cumsum(w)
            hsh = ((cell * 2654435761) % 1000) / 1000.0
            m = np.searchsorted(cum, hsh).clip(0, len(w) - 1)
        elif sp.kind == "crown":
            m = np.where(z < mdl.z[0] + 0.09, 0, 0)
        return m

    def ramp_of(self, m):
        sp = self.sp
        if m >= 200:
            return sp.crest["ramp"], False
        if m >= 100:
            return sp.tubes[m - 100]["ramp"], False
        return sp.ramps[m], (m < len(sp.metal) and sp.metal[m])

    def pixelise(self, res):
        """2x supersampled hits -> pixels: coverage, majority material, mean light, 5 bands, specks cleaned"""
        n = res["show"].shape[0] // SS
        show = res["show"].reshape(n, SS, n, SS)
        cover = show.mean((1, 3))
        mat = res["mat"].reshape(n, SS, n, SS).transpose(0, 2, 1, 3).reshape(n, n, SS * SS)
        shw = show.transpose(0, 2, 1, 3).reshape(n, n, SS * SS)
        pid = res["pid"].reshape(n, SS, n, SS).transpose(0, 2, 1, 3).reshape(n, n, SS * SS)
        thin_names = ("tube", "crest", "points", "gem") + (("shell",) if self.sp.kind in ("circlet", "headband", "wreath") else ())
        thin = (pid >= 0) & np.isin(pid, [i for i, (nm, _) in enumerate(self.model.parts) if nm.startswith(thin_names)])
        thin_any = (thin & shw).any(-1)
        on = (cover >= 0.5) | (thin_any & (cover >= 0.25))
        lit = np.where(res["show"], res["lit"], np.nan).reshape(n, SS, n, SS)
        spec = np.where(res["show"], res["spec"], np.nan).reshape(n, SS, n, SS)
        with np.errstate(all="ignore"):
            litm = np.nanmean(lit, (1, 3))
            specm = np.nanmax(spec, (1, 3))
        inner = res["inner"].reshape(n, SS, n, SS).mean((1, 3)) >= 0.5
        # majority material among the shown subpixels (dark wins ties: visors)
        M = np.full((n, n), -1, int)
        P = np.full((n, n), -1, int)
        for i in range(n):
            for j in range(n):
                if not on[i, j]:
                    continue
                ms = mat[i, j][shw[i, j]]
                ps = pid[i, j][shw[i, j]]
                if len(ms) == 0:
                    continue
                vals, cnt = np.unique(ms, return_counts=True)
                w = cnt + (vals == self.sp.dark_id) * 0.6
                M[i, j] = vals[np.argmax(w)]
                pv, pc = np.unique(ps, return_counts=True)
                P[i, j] = pv[np.argmax(pc)]
        on &= M >= 0
        # light bands: shadow, dark, body, light, highlight
        # the bands by rank among the item's own pixels (every item gets Tibia's spread: a little highlight, light,
        # body, dark, a rim of shadow), blended with the absolute light so a face turned away stays dark
        val = np.where(on, litm, np.nan)
        if np.isfinite(val).sum() > 8:
            qs = np.nanquantile(val, QUANT)
            thr = [0.5 * qs[i] + 0.5 * BANDS[i] for i in range(4)]
        else:
            thr = BANDS
        lv = np.where(litm > thr[3], 4, np.where(litm > thr[2], 3, np.where(litm > thr[1], 2, np.where(litm > thr[0], 1, 0))))
        det = np.where(res["show"], res["detail"], 0).reshape(n, SS, n, SS).mean((1, 3))
        lv = np.clip(lv + np.where(det <= -0.5, -1, np.where(det >= 0.5, 1, 0)), 0, 4)
        lv = np.where(inner, 0, lv)
        # specks: a band level alone among its material's neighbours takes their most common level
        for _ in range(2):
            new = lv.copy()
            for i in range(1, n - 1):
                for j in range(1, n - 1):
                    if not on[i, j]:
                        continue
                    nb = [(i + di, j + dj) for di, dj in ((0, 1), (1, 0), (0, -1), (-1, 0))]
                    same = [lv[a, b] for a, b in nb if on[a, b] and M[a, b] == M[i, j]]
                    if len(same) >= 3 and lv[i, j] not in same:
                        vals, cnt = np.unique(same, return_counts=True)
                        new[i, j] = vals[np.argmax(cnt)]
            lv = new
        rgb = np.zeros((n, n, 3))
        for m in np.unique(M[on]):
            ramp, metal = self.ramp_of(int(m))
            sel = on & (M == m)
            rgb[sel] = ramp[lv[sel]]
            if metal:
                g = sel & (specm > 0.985) & (lv >= 3)
                rgb[g] = ramp[4] + (255 - ramp[4]) * 0.45
        # seams: where two parts meet, the one behind gets its darkest-but-one tone; where two materials meet on
        # the shell the lower/right pixel darkens a step (Tibia's engraved lines)
        seam = np.zeros((n, n), bool)
        for di, dj in ((1, 0), (0, 1), (-1, 0), (0, -1)):
            Pn = np.roll(np.roll(P, di, 0), dj, 1)
            on_n = np.roll(np.roll(on, di, 0), dj, 1)
            seam |= on & on_n & (Pn != P) & (P > Pn)
        for i, j in zip(*np.nonzero(seam)):
            ramp, _ = self.ramp_of(int(M[i, j]))
            rgb[i, j] = ramp[max(0, min(lv[i, j], 1))]
        mseam = np.zeros((n, n), bool)
        for di, dj in ((-1, 0), (0, -1)):
            Mn = np.roll(np.roll(M, -di, 0), -dj, 1)
            on_n = np.roll(np.roll(on, -di, 0), -dj, 1)
            mseam |= on & on_n & (Mn != M) & (P == np.roll(np.roll(P, -di, 0), -dj, 1)) & (M != self.sp.dark_id) & \
                (Mn != self.sp.dark_id)
        for i, j in zip(*np.nonzero(mseam)):
            ramp, _ = self.ramp_of(int(M[i, j]))
            rgb[i, j] = ramp[max(0, lv[i, j] - 1)]
        out = np.zeros((n, n, 4), np.uint8)
        out[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
        out[..., 3] = on * 255
        # crumbs out
        lab, k = ndimage.label(on, structure=np.ones((3, 3)))
        if k > 1:
            sizes = ndimage.sum(on, lab, range(1, k + 1))
            crumbs = np.isin(lab, 1 + np.nonzero(sizes <= 2)[0])
            out[crumbs] = 0
        return out

    # -------------------------------------------------------------- frames

    def frame(self, f):
        f = tuple(f)
        if f in self._frames:
            return self._frames[f]
        way = f[0]
        body = self.body
        ref = (way, False, 0, f[3])
        hx, hy = body.joints[ref]["head"]
        frac = (round((hx % 1) * 2) / 2, round((hy % 1) * 2) / 2)
        pic = self.way_picture(way, (0.0, 0.0))
        jx, jy = body.joints[f]["head"]
        ox, oy = int(round(jx)), int(round(jy))
        half = pic.shape[0] // 2
        layer = np.zeros((64, 64, 4), np.uint8)
        x0, y0 = ox - half, oy - half
        sx0, sy0 = max(0, -x0), max(0, -y0)
        dx0, dy0 = max(0, x0), max(0, y0)
        w = min(64 - dx0, pic.shape[1] - sx0)
        h = min(64 - dy0, pic.shape[0] - sy0)
        layer[dy0:dy0 + h, dx0:dx0 + w] = pic[sy0:sy0 + h, sx0:sx0 + w]
        base = body.base(f)
        mask = layer[..., 3] > 0
        # the near hand in front of the head stays in front
        mask &= ~(base["zones"] == 5)
        # nothing below the neck line (hoods may fall onto the shoulders)
        neck = np.array(body.joints[f]["neck"], float)
        head = np.array([jx, jy], float)
        axis = (head - neck) / max(1e-6, np.linalg.norm(head - neck))
        yy, xx = np.mgrid[0:64, 0:64]
        below = ((np.stack([xx + 0.5, yy + 0.5], -1) - neck) @ axis) < (-0.5 if self.sp.kind != "hood" else -4.0)
        mask &= ~below
        layer[~mask] = 0
        # edges: Tibia's black outline against the background; against the body, the edge pixel darkens
        skin = base["alpha"] & ~base["dark"]
        ring = ndimage.binary_dilation(mask, structure=np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]])) & ~mask
        edge_on_skin = mask & ndimage.binary_dilation(skin & ~mask, structure=np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]]))
        layer[edge_on_skin, :3] = (layer[edge_on_skin, :3].astype(float) * 0.55).astype(np.uint8)
        outline = ring & ~skin
        layer[outline] = (0, 0, 0, 255)
        self._frames[f] = layer
        return layer


def make_x5(sprites, entry):
    if entry.get("slot") != "head":
        return None
    key = (id(sprites), entry["id"])
    if key in _cache:
        return _cache[key]
    try:
        sp = spec_of(sprites, entry)
        out = Helmet3D(sprites, entry, sp) if sp is not None else None
    except Exception:
        import traceback
        traceback.print_exc()
        out = None
    _cache[key] = out
    return out


# ------------------------------------------------------------------ showcase

def showcase(out_path, ids):
    from PIL import Image, ImageDraw, ImageFont
    import paperdoll_all as A
    from paperdoll_kit import catalog, make
    S = os.environ.get("S", "/tmp/claude-0/-home-user/982a56b6-c70a-5d10-ad60-91d56c2c99f2/scratchpad")
    A._init(os.path.join(HERE, "../../data/things/1525"), S + "/mapper", os.path.join(HERE, "tibia-body.json"))
    sp, body = A._state["sprites"], A._state["body"]
    cat = {e["id"]: e for e in catalog(sp, "/home/user/brevesotserv/data/items/items.xml")}
    FR = [(2, False, 0, False), (1, False, 0, False), (0, False, 0, False), (3, False, 0, False),
          (2, True, 2, False), (1, True, 5, False), (1, False, 0, True)]
    crop, z = 28, 5
    cw = crop * z
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 13)
    sheet = Image.new("RGB", (cw * (len(FR) + 1), len(ids) * (2 * cw + 18)), (88, 120, 60))
    d = ImageDraw.Draw(sheet)
    for r, iid in enumerate(ids):
        e = cat.get(iid)
        y = r * (2 * cw + 18)
        if e is None:
            continue
        new = make_x5(sp, e)
        cur = make(sp, e)
        d.text((4, y + 2), "%d %s  [%s]" % (iid, e["name"], getattr(new, "archetype", "none")), fill=(255, 255, 255), font=font)
        ic = icon(sp, iid).resize((32 * 4, 32 * 4), Image.NEAREST)
        sheet.paste(ic, (4, y + 20), ic)
        for k, item in enumerate((cur, new)):
            if item is None:
                continue
            for c, f in enumerate(FR):
                import paperdoll
                lay = item.frame(f) if hasattr(item, "frame") else paperdoll.draw_item(body, item, f)
                beh = A.behind_ways(item, "") if hasattr(item, "frame") else []
                pic = Image.fromarray(A.wearing(body, lay, f, beh))
                hx, hy = body.joints[f]["head"]
                cx, cy = int(hx), int(hy) + 2
                p = pic.crop((cx - crop // 2, cy - crop // 2 - 2, cx + crop // 2, cy + crop // 2 - 2)).resize((cw, cw), Image.NEAREST)
                sheet.paste(p, (cw * (c + 1), y + 18 + k * cw), p)
    sheet.save(out_path)
    return out_path


if __name__ == "__main__":
    ids = [int(x) for x in sys.argv[2].split(",")] if len(sys.argv) > 2 else [3351, 3387, 3367, 3365, 3400, 3408, 3354,
                                                                              3573, 5741, 9221, 3391, 3229, 10385, 22062]
    print(showcase(sys.argv[1], ids))
