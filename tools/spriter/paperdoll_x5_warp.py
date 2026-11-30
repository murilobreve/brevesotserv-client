# Paper doll x5 "warp": a mould (paperdoll_molds) whose SILHOUETTE is brought closer to the item's icon, its official
# shading kept. The mould's grey template and mask channels are warped (then painted as the client paints outfits), by
# skeleton-aware EXTRUSIONS: a cut across a body axis (from the joints of tibia-body.json), the part beyond it moved
# by a whole number of pixel steps and the gap filled by repeating the slab just under the cut. Nothing is resampled:
# every pixel is a copy of an official pixel, outlines keep their 1-pixel width, a texture (mail, scales) keeps its
# period. The same physical length is added in all 72 frames (counted in whole steps along that frame's axis), so the
# walk does not shimmer.
#
#   feet  the boot shaft climbs the shin to the icon's boot height (each leg along its own ankle -> knee)
#   legs  a skirt / kilt is lengthened to the icon's length and flared to the icon's flare (only skirt moulds)
#   robe  a robe's hem is brought to the icon's length
#   body  pauldrons widened to the icon's shoulder / waist ratio (a bulge tapering along the arm)
#   head  a helmet's crest raised to the icon's height / width ratio
#
#   make_x5(sprites, entry) -> layer with .frame(f) (64x64x4) and .on_top, or None (no warp needed / no mould)
#   plan(sprites, entry) -> (mould, colours, ops) the measurements and the warps chosen (for debugging)
import numpy as np
from scipy import ndimage

import paperdoll_molds as M
from outfit_parts import FRAMES, luma

UP = np.array([-1.0, -1.0])      # feet -> head in Tibia's projection (fit_body.AXIS), one diagonal pixel step
ACROSS = np.array([1.0, -1.0])   # across the figure (fit_body.PERP)
REF = (2, False, 0, False)
PAULDRONS = False  # tried: the puppet's shoulders sit on the collar, the bulge smears trims over the chest; off       # the frame measurements are made on: standing, facing south
_cache = {}


def joints():
    if "joints" not in _cache:
        import paperdoll_v4_retrieval_legs as L
        _cache["joints"] = L.joints()
    return _cache["joints"]


def step_of(u):
    """the integer pixel step (one of the 8 neighbours) closest in direction to u"""
    best, out = -2.0, None
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            if dx == 0 and dy == 0:
                continue
            v = np.array([dx, dy], float)
            c = v @ u / (np.linalg.norm(v) * max(1e-9, np.linalg.norm(u)))
            if c > best:
                best, out = c, v
    return out


_grid = np.mgrid[0:64, 0:64].astype(float) + 0.5  # (y, x) pixel centres


def extrude(picture, channel, origin, step, count, region=None, offset=0.0):
    """insert `count` copies (an int or a per-pixel int array) of the slab one `step` thick just under the cut through
    `origin` perpendicular to `step`; the part beyond moves by count*step. A negative count removes slabs. Applies
    only where `region` (output pixels) is True. Returns picture, channel, and the source map (sy, sx)."""
    gy, gx = _grid
    step = np.asarray(step, float)
    length = np.linalg.norm(step)
    u = step / length
    s = (gx - origin[0]) * u[0] + (gy - origin[1]) * u[1] - offset
    count = np.broadcast_to(np.asarray(count, int), s.shape)
    k = np.where(count > 0, np.minimum(np.floor(s / length).astype(int) + 1, count), count)
    k = np.where(s < 0, 0, k)
    if region is not None:
        k = np.where(region, k, 0)
    sx = (gx - 0.5 - k * step[0]).astype(int)
    sy = (gy - 0.5 - k * step[1]).astype(int)
    inside = (sx >= 0) & (sx < 64) & (sy >= 0) & (sy < 64)
    sxc, syc = np.clip(sx, 0, 63), np.clip(sy, 0, 63)
    pic = picture[syc, sxc].copy()
    ch = channel[syc, sxc].copy()
    pic[~inside] = 0
    ch[~inside] = 0
    return pic, ch, (syc, sxc, inside, k != 0)


def compose(first, second):
    """the source map of two warps one after the other (each (sy, sx, inside, changed))"""
    sy1, sx1, in1, ch1 = first
    sy2, sx2, in2, ch2 = second
    return sy1[sy2, sx2], sx1[sy2, sx2], in1[sy2, sx2] & in2, ch1[sy2, sx2] | ch2


def identity():
    gy, gx = np.mgrid[0:64, 0:64]
    return gy, gx, np.ones((64, 64), bool), np.zeros((64, 64), bool)


def project(mask, origin, axis):
    """the coordinates of a mask's pixels along a unit axis from origin"""
    ys, xs = np.nonzero(mask)
    a = np.asarray(axis, float) / np.linalg.norm(axis)
    return (xs + 0.5 - origin[0]) * a[0] + (ys + 0.5 - origin[1]) * a[1]


def segment_distance(p0, p1):
    gy, gx = _grid
    v = p1 - p0
    t = np.clip(((gx - p0[0]) * v[0] + (gy - p0[1]) * v[1]) / max(1e-9, v @ v), 0, 1)
    return np.hypot(gx - p0[0] - t * v[0], gy - p0[1] - t * v[1])


def cleanup(before, after, moved):
    """pixel-art cleanup where the warp changed things: fill pinholes, drop orphans, outline new edges"""
    alpha = after[..., 3] > 0
    near = ndimage.binary_dilation(moved, np.ones((3, 3)), 2)
    # pinholes: a transparent pixel with 3 or 4 opaque 4-neighbours -> the colour of one of them
    pad = np.pad(alpha, 1)
    n4 = pad[:-2, 1:-1].astype(int) + pad[2:, 1:-1] + pad[1:-1, :-2] + pad[1:-1, 2:]
    holes = near & ~alpha & (n4 >= 3)
    for y, x in zip(*np.nonzero(holes)):
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            yy, xx = y + dy, x + dx
            if 0 <= yy < 64 and 0 <= xx < 64 and alpha[yy, xx]:
                after[y, x] = after[yy, xx]
                break
    alpha = after[..., 3] > 0
    # orphans: an opaque pixel with at most one opaque 8-neighbour
    n8 = ndimage.convolve(alpha.astype(int), np.ones((3, 3), int), mode="constant") - alpha
    after[near & alpha & (n8 <= 1)] = 0
    alpha = after[..., 3] > 0
    # outline: a pixel that is now on the edge (a transparent 4-neighbour) where its source was not -> outline colour
    edge_now = alpha & ~ndimage.binary_erosion(alpha)
    b_alpha = before[..., 3] > 0
    b_edge = b_alpha & ~ndimage.binary_erosion(b_alpha)
    dark = b_edge & (luma(before[..., :3].astype(float)) < 70)
    ink = np.median(before[dark][:, :3], 0).astype(np.uint8) if dark.sum() >= 3 else np.array([0, 0, 0], np.uint8)
    return after, edge_now & near, ink, b_edge


class Warped:
    """a mould layer, warped: .frame(f) -> 64x64x4"""
    on_top = {0: True, 1: True, 2: True, 3: True}

    def __init__(self, sprites, moulded, ops, why=""):
        self.sprites, self.moulded, self.ops = sprites, moulded, ops
        self.archetype = moulded.archetype + " warp " + why
        self._frames = {}

    def warp(self, f):
        picture, channel = M.piece(self.sprites, self.moulded.mould, f)
        before = (picture.copy(), channel.copy())
        total = identity()
        for op in self.ops:
            picture, channel, m = op(picture, channel, f)
            total = compose(total, m)
        return before, picture, channel, total

    def frame(self, f):
        if f not in self._frames:
            (b_pic, b_ch), picture, channel, (sy, sx, inside, moved) = self.warp(f)
            before = M.paint(b_pic, b_ch, self.moulded.colours)
            out = M.paint(picture, channel, self.moulded.colours)
            out, edge_now, ink, b_edge = cleanup(before, out, moved)
            alpha = out[..., 3] > 0
            edge = alpha & ~ndimage.binary_erosion(alpha)
            newly = edge & moved & ~(b_edge[sy, sx] & inside)
            fix = newly & (luma(out[..., :3].astype(float)) > 70)
            out[fix, :3] = ink
            self._frames[f] = out
        return self._frames[f]


# ------------------------------------------------------------------ measuring the icon

def icon_alpha(sprites, item):
    from paperdoll_kit import icon
    return np.array(icon(sprites, item))[..., 3] > 0


def row_widths(alpha):
    ys = np.nonzero(alpha.any(1))[0]
    out = []
    for y in range(ys.min(), ys.max() + 1):
        xs = np.nonzero(alpha[y])[0]
        out.append(xs.max() - xs.min() + 1 if len(xs) else 0)
    return np.array(out, float)


def icon_boot_height(alpha):
    """how high the icon's boot climbs, in the units of boot_top (pixels up the shin over the ankle, mean of the 4
    standing ways): official shoes 2, ankle boots 3.5, tall boots 4.7-5.3. From the height of the icon's boots"""
    lab, n = ndimage.label(alpha, np.ones((3, 3)))
    sizes = ndimage.sum(alpha, lab, range(1, n + 1))
    heights = []
    for k in np.argsort(-sizes)[:2]:
        if sizes[k] < 0.25 * sizes.max():
            continue
        ys = np.nonzero(lab == k + 1)[0]
        heights.append(ys.max() - ys.min() + 1)
    h = max(heights)
    return float(np.clip(1.5 + (h - 12) / 18.0 * 4.0, 1.5, 5.6)), h


def icon_profile(alpha):
    """(height / width, flare = bottom width / top width, shoulders = top width / middle width)"""
    w = row_widths(alpha)
    h = len(w)
    top = w[: max(1, int(h * 0.4))].max()
    middle = np.median(w[int(h * 0.5): max(int(h * 0.5) + 1, int(h * 0.75))])
    upper = np.median(w[int(h * 0.1): max(int(h * 0.1) + 1, int(h * 0.3))])
    bottom = np.median(w[int(h * 0.8):]) if h >= 5 else w[-1]
    return h / max(1.0, w.max()), bottom / max(1.0, upper), top / max(1.0, middle)


def icon_waist_flare(alpha):
    """a robe's hem width over its waist width (the narrowest row between 30% and 65% of its height)"""
    w = row_widths(alpha)
    h = len(w)
    waist = w[int(h * 0.3): max(int(h * 0.3) + 1, int(h * 0.65))].min()
    return float(np.median(w[int(h * 0.85):]) / max(1.0, waist))


def is_skirt_icon(alpha):
    """a skirt: no gap between the legs in the lower half of the icon"""
    ys, xs = np.nonzero(alpha)
    y0, y1 = ys.min(), ys.max()
    gaps = 0
    rows = range(y0 + (y1 - y0) * 55 // 100, y1 - 1)
    for y in rows:
        xr = np.nonzero(alpha[y])[0]
        if len(xr) and (xr.max() - xr.min() + 1) > len(xr) + 1:
            gaps += 1
    return gaps < 0.35 * max(1, len(rows))


# ------------------------------------------------------------------ measuring the mould (on the reference frame)

def mould_alpha(sprites, mould, f=REF):
    picture, channel = M.piece(sprites, mould, f)
    return picture[..., 3] > 0


def is_skirt_mould(sprites, mould):
    """the mould's lower part is one blob across both legs at knee level (standing, facing south)"""
    alpha = mould_alpha(sprites, mould)
    j = joints()[REF]
    knees = (np.array(j["l_knee"]) + np.array(j["r_knee"])) / 2
    lk, rk = np.array(j["l_knee"]), np.array(j["r_knee"])
    # the line between the knees: covered all along?
    pts = [lk + (rk - lk) * t for t in np.linspace(0, 1, 9)]
    covered = [alpha[int(p[1]), int(p[0])] for p in pts]
    del knees
    return sum(covered) >= 8


# ------------------------------------------------------------------ the warps

STANDING = [(w, False, 0, False) for w in range(4)]


def boot_legs(alpha, j):
    """{side: (boot pixels of that leg, ankle, step up its shin)}: each pixel to the nearer foot (ankle -> toe);
    up the shin along knee - ankle when the puppet's shin is long enough in this frame, else straight up"""
    near = {s: np.minimum(segment_distance(np.array(j[s + "_ankle"]), np.array(j[s + "_toe"])),
                          segment_distance(np.array(j[s + "_ankle"]), np.array(j[s + "_knee"])) + 1.0) for s in "lr"}
    out = {}
    for side, other in (("l", "r"), ("r", "l")):
        k, a = np.array(j[side + "_knee"]), np.array(j[side + "_ankle"])
        step = step_of(k - a) if np.linalg.norm(k - a) >= 3.5 else UP.copy()
        out[side] = (alpha & (near[side] <= near[other]) & (near[side] < 6), a, step)
    return out

def op_boots(delta):
    """each boot's shaft lengthened by `delta` pixels up its own shin"""
    def op(picture, channel, f):
        j = joints()[f]
        alpha = picture[..., 3] > 0
        out_p, out_c = picture.copy(), channel.copy()
        sy_all, sx_all, inside_all, changed_all = identity()
        gy, gx = _grid
        for side, (boot, a, step) in boot_legs(alpha, j).items():
            if boot.sum() < 4:
                continue
            length = np.linalg.norm(step)
            u = step / length
            top = project(boot, a, u).max()
            count = int(round(delta / length))
            count = max(count, -int(max(0.0, top - 2.0) // length))  # never under the ankle
            if count == 0:
                continue
            cut = a + u * (top - 1.5 + min(0, count) * length)
            # only the shaft's width moves (not the toe of a side view)
            lateral = np.abs((gx - a[0]) * -u[1] + (gy - a[1]) * u[0])
            mine = ndimage.binary_dilation(boot, np.ones((3, 3)), iterations=int(abs(count) * length) + 2)
            region = mine & (lateral < 2.8)
            p, c, (sy, sx, inside, changed) = extrude(picture, channel, cut, step, count, region)
            out_p[region], out_c[region] = p[region], c[region]
            sy_all[region], sx_all[region] = sy[region], sx[region]
            inside_all[region], changed_all[region] = inside[region], changed[region]
        return out_p, out_c, (sy_all, sx_all, inside_all, changed_all)
    return op


def boot_top(alpha, j):
    """the mean height of the boots' tops over their ankles (pixels, up the shin)"""
    tops = []
    for side, (boot, a, step) in boot_legs(alpha, j).items():
        if boot.sum() >= 4:
            tops.append(project(boot, a, step).max())
    return float(np.mean(tops)) if tops else None


def op_length(delta, centre="pelvis"):
    """the hem of a skirt / robe moved down by `delta` pixels (along the body's down axis)"""
    def op(picture, channel, f):
        j = joints()[f]
        alpha = picture[..., 3] > 0
        step = -UP
        u = step / np.linalg.norm(step)
        pelvis = np.array(j["pelvis"])
        s = project(alpha, pelvis, u)
        hem = s.max()
        count = int(round(delta / np.linalg.norm(step)))
        # the hem (2 pixels) moves: down over repeated slabs, or up over the slabs removed above it
        cut = pelvis + u * (hem - 2.0 + min(0, count) * np.linalg.norm(step))
        return extrude(picture, channel, cut, step, count)
    return op


def op_flare(extra):
    """the skirt widened toward its hem by up to `extra` pixels on each side (0 at the hips, a staircase)"""
    def op(picture, channel, f):
        j = joints()[f]
        alpha = picture[..., 3] > 0
        pelvis = np.array(j["pelvis"])
        down = -UP / np.linalg.norm(UP)
        s = project(alpha, pelvis, down)
        hem = s.max()
        gy, gx = _grid
        sd = (gx - pelvis[0]) * down[0] + (gy - pelvis[1]) * down[1]
        t = np.clip(sd / max(1.0, hem), 0, 1)
        count = np.round(extra / np.sqrt(2) * t).astype(int)
        out_p, out_c, total = picture, channel, identity()
        for sign in (1, -1):
            step = ACROSS * sign
            u = step / np.linalg.norm(step)
            lat = project(alpha, pelvis, u)
            cut = pelvis + u * (lat.max() - 2.0)
            gside = ((gx - pelvis[0]) * u[0] + (gy - pelvis[1]) * u[1]) > 0
            region = gside & (sd > 0)
            out_p, out_c, m = extrude(out_p, out_c, cut, step, count, region)
            total = compose(total, m)
        return out_p, out_c, total
    return op


def op_pauldrons(extra):
    """each shoulder pushed outward by `extra` pixels, tapering to nothing a few pixels along the body axis"""
    def op(picture, channel, f):
        j = joints()[f]
        ls, rs = np.array(j["l_shoulder"]), np.array(j["r_shoulder"])
        mid = (ls + rs) / 2
        gy, gx = _grid
        upu = UP / np.linalg.norm(UP)
        out_p, out_c, total = picture, channel, identity()
        for sh in (ls, rs):
            step = step_of(sh - mid)
            u = step / np.linalg.norm(step)
            along = np.abs((gx - sh[0]) * upu[0] + (gy - sh[1]) * upu[1] - 0.5)
            taper = np.clip(1.0 - (along - 1.0) / 2.5, 0, 1)
            count = np.round(extra / np.linalg.norm(step) * taper).astype(int)
            # only the shoulder cap: near the joint, outward of it, not the collar nor the head
            side = (((gx - sh[0]) * u[0] + (gy - sh[1]) * u[1]) > -1.0) & (np.hypot(gx - sh[0], gy - sh[1]) < 6.0)
            out_p, out_c, m = extrude(out_p, out_c, sh - u * 0.5, step, count, side)
            total = compose(total, m)
        return out_p, out_c, total
    return op


def columns(alpha, head):
    """the headgear's columns (the diagonals x - y, relative to the head joint's) -> the height of their top (along UP)"""
    ys, xs = np.nonzero(alpha)
    c = (xs - ys) - int(round(head[0] - head[1]))
    h = ((xs + 0.5 - head[0]) * UP[0] + (ys + 0.5 - head[1]) * UP[1]) / np.linalg.norm(UP)
    tops = {}
    for ci, hi in zip(c, h):
        tops[ci] = max(tops.get(ci, -99.0), hi)
    return tops


def slab_depth(column, h, picture, channel):
    """how much deeper than under the rim to cut a column so the repeated pixel is its plain material, not a jewel
    or a band: of the next pixels down, the one most like its neighbours along the column and the column's median"""
    ys, xs = np.nonzero(column)
    if len(ys) < 5:
        return 0.0
    order = np.argsort(-h[ys, xs])
    ys, xs = ys[order], xs[order]
    rgb = picture[ys, xs, :3].astype(float)
    med = np.median(rgb, 0)
    chan = np.bincount(channel[ys, xs]).argmax()
    best, depth = 1e9, 0.0
    for i in range(2, min(7, len(ys) - 1)):  # the 2 rim pixels move up; candidates below them
        score = (np.abs(rgb[i] - med).sum() + 0.7 * np.abs(rgb[i] - rgb[i - 1]).sum()
                 + 0.7 * np.abs(rgb[i] - rgb[i + 1]).sum() + (0 if channel[ys[i], xs[i]] == chan else 200)
                 + 6 * (i - 2))
        if score < best:
            best, depth = score, (i - 2) * np.sqrt(2)
    return depth


def op_crest(counts):
    """the headgear raised column by column (counts: column -> diagonal steps): the icon's peak or crest, the slab
    under each column's rim repeated, so a cone or a fin grows from the official dome"""
    def op(picture, channel, f):
        head = np.array(joints()[f]["head"])
        alpha = picture[..., 3] > 0
        tops = columns(alpha, head)
        gy, gx = np.mgrid[0:64, 0:64]
        c = (gx - gy) - int(round(head[0] - head[1]))
        count = np.zeros((64, 64), int)
        offset = np.zeros((64, 64))
        h = ((gx + 0.5 - head[0]) * UP[0] + (gy + 0.5 - head[1]) * UP[1]) / np.linalg.norm(UP)
        for ci, n in counts.items():
            if ci in tops and n:
                sel = c == ci
                count[sel] = n
                offset[sel] = tops[ci] - 1.5 - slab_depth(sel & alpha, h, picture, channel)
        u = UP / np.linalg.norm(UP)
        # one cut per column: shift the origin along UP by the column's own rim height
        return extrude(picture, channel, head, UP, count, count != 0, offset=offset)
    return op


# ------------------------------------------------------------------ the plan for an item

def extent(alpha, origin, axis):
    s = project(alpha, origin, axis)
    return (s.min(), s.max()) if len(s) else (0.0, 0.0)


def plan(sprites, entry):
    moulded = M.make_mould(sprites, entry)
    if moulded is None:
        return None, [], "no mould"
    mould = moulded.mould
    region = mould[2]
    ia = icon_alpha(sprites, entry["id"])
    j = joints()[REF]
    alpha = mould_alpha(sprites, mould)
    ops, why = [], []
    if region == "feet" and M.kind_of(entry) not in ("shoes", None):
        target, h = icon_boot_height(ia)
        tops = [boot_top(mould_alpha(sprites, mould, f), joints()[f]) for f in STANDING]
        tops = [v for v in tops if v is not None]
        # only solid boots: a strappy mould (sandal-like pieces) repeats into loose bars
        lab, n = ndimage.label(alpha, np.ones((3, 3)))
        solid = n <= 2 and min(ndimage.sum(alpha, lab, range(1, n + 1))) >= 8 if n else False
        solid = solid and alpha.sum() >= 0.9 * ndimage.binary_fill_holes(alpha).sum()
        for f in STANDING[1:]:  # and in every way
            a = mould_alpha(sprites, mould, f)
            solid = solid and ndimage.label(a, np.ones((3, 3)))[1] <= 2
        if tops and solid:
            delta = target - float(np.mean(tops))
            if delta >= 1.2 or delta <= -2.5:
                delta = float(np.clip(delta, -3, 6))
                ops.append(op_boots(delta))
                why.append("shaft %+.1f (icon h%d)" % (delta, h))
    elif region in ("legs", "robe"):
        hw, flare, _ = icon_profile(ia)
        if region == "robe":
            flare = icon_waist_flare(ia)
        pelvis = np.array(j["pelvis"])
        ankles = (np.array(j["l_ankle"]) + np.array(j["r_ankle"])) / 2
        down = -UP / np.linalg.norm(UP)
        leg = float((ankles - pelvis) @ down)
        hem = extent(alpha, pelvis, down)[1]
        skirt = is_skirt_mould(sprites, mould) and is_skirt_icon(ia)
        if skirt or region == "robe":
            if region == "robe":
                frac = float(np.clip(0.55 + (hw - 0.9) * 1.5, 0.55, 1.05))
            else:
                frac = float(np.clip(hw / 1.45, 0.35, 1.05))
            delta = frac * leg - hem
            # a robe's icon always shows a long garment and the robe moulds reach the feet: robes are only lengthened
            # robes and skirts are only lengthened: shortening a two-legged lower body chops it (tried; it mangles)
            if delta >= 1.4:
                delta = float(np.clip(delta, -4, 7))
                ops.append(op_length(delta))
                why.append("hem %+.1f" % delta)
            # the flare of the hem
            across = ACROSS / np.linalg.norm(ACROSS)
            gy, gx = _grid
            sd = (gx - pelvis[0]) * down[0] + (gy - pelvis[1]) * down[1]
            at = 0.2 * leg if region == "legs" else 0.0  # a robe's icon is compared at its waist
            top_w = np.ptp(project(alpha & (np.abs(sd - at) < 1.2), pelvis, across)) if (alpha & (np.abs(sd - at) < 1.2)).any() else 0
            bot_w = np.ptp(project(alpha & (np.abs(sd - (hem - 1.5)) < 1.2), pelvis, across)) if (alpha & (np.abs(sd - (hem - 1.5)) < 1.2)).any() else 0
            if False and top_w > 0 and bot_w > 0 and region == "legs":  # flare: tried, barely visible, off
                extra = (flare * top_w - bot_w) / 2
                if extra >= 1.2:
                    extra = float(np.clip(extra, 0, 3))
                    ops.append(op_flare(extra))
                    why.append("flare +%.1f" % extra)
    if PAULDRONS and region in ("body",) and M.kind_of(entry) in ("plate", "golden", "scale"):
        _, _, shoulders = icon_profile(ia)
        ls, rs = np.array(j["l_shoulder"]), np.array(j["r_shoulder"])
        pelvis = np.array(j["pelvis"])
        across = ACROSS / np.linalg.norm(ACROSS)
        upu = UP / np.linalg.norm(UP)
        gy, gx = _grid
        su = (gx - pelvis[0]) * upu[0] + (gy - pelvis[1]) * upu[1]
        s_sh = float((ls + rs) / 2 @ upu - pelvis @ upu)
        band_sh = alpha & (np.abs(su - s_sh) < 1.5)
        band_mid = alpha & (np.abs(su - 0.45 * s_sh) < 1.5)
        if band_sh.any() and band_mid.any():
            w_sh, w_mid = np.ptp(project(band_sh, pelvis, across)), np.ptp(project(band_mid, pelvis, across))
            extra = (shoulders * w_mid - w_sh) / 2
            if extra >= 1.0:
                extra = float(np.clip(extra, 0, 2.0))
                ops.append(op_pauldrons(extra))
                why.append("pauldrons +%.1f" % extra)
    if region == "head" and M.kind_of(entry) not in ("hood", "mask", "cap", "turban", "skull", "animal", "pumpkin",
                                                      "santa", "jester", "crown", "brim"):
        counts = crest_counts(ia, alpha, np.array(j["head"]))
        if counts:
            ops.append(op_crest(counts))
            why.append("crest %d" % max(counts.values()))
    return moulded, ops, " ".join(why)


def crest_counts(icon, alpha, head, most=4):
    """column -> steps to raise the mould so that over its dome it has the icon's peak or crest: none when the icon
    has no tall narrow part over its dome (a point, a crest, a plume)"""
    ys, xs = np.nonzero(icon)
    widths = row_widths(icon)
    W = widths.max()
    rows = np.nonzero(widths >= 0.6 * W)[0]
    peak = rows[0]  # the rows over the dome's shoulder
    if peak < 5 or widths[:peak].mean() > 0.5 * W:
        return {}
    shoulder_row = ys.min() + peak
    xr = np.nonzero(icon[shoulder_row])[0]
    tops = columns(alpha, head)
    cs = np.array(sorted(tops))
    hs = np.array([tops[c] for c in cs])
    level = None
    for hgt in np.arange(hs.max(), hs.min() - 0.1, -0.35):
        if (hs >= hgt).sum() >= 0.6 * len(cs):
            level = hgt
            break
    if level is None:
        return {}
    dome = cs[hs >= level]
    scale = (len(dome) / np.sqrt(2)) / max(1, xr.max() - xr.min() + 1)
    mid = (dome.min() + dome.max()) / 2.0
    cx = (xr.min() + xr.max() + 1) / 2.0
    counts = {}
    for c, top in zip(cs, hs):
        x = int(np.floor(cx + (c - mid) / np.sqrt(2) / scale))
        col = np.nonzero(icon[:shoulder_row, x])[0] if 0 <= x < icon.shape[1] else []
        if not len(col):
            continue
        rise = (shoulder_row - col.min()) * scale  # the icon's height over its shoulder, in mould pixels
        n = int(np.clip(np.floor((rise - max(0.0, top - level)) / np.sqrt(2) + 0.25), 0, most))
        if n:
            counts[int(c)] = n
    return counts if len(counts) >= 2 else {}


def make_x5(sprites, entry):
    moulded, ops, why = plan(sprites, entry)
    if moulded is None or not ops:
        return None
    return Warped(sprites, moulded, ops, why)
