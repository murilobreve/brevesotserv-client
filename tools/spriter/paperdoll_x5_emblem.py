# Emblems grafted on moulds (paper doll v5, "emblem").
#
# A mould (paperdoll_molds) is a piece of an official outfit in the item's colours: it keeps the item's colours
# but loses what makes the item recognisable at a glance, the skull of the dark lord's cape, the cross of the
# crusader helmet, the T visor of the demon helmet, a gem, a dragon's head. This post-process finds that emblem
# on the item's icon (a compact region of another colour or brightness than the main material, near the middle
# of the item) and paints it on the layer: on the chest (body) or on the front of the helmet (head), in the
# figure's perspective, at the size the body has, with a dark Tibia outline, following the torso (the head) frame
# by frame so that it stays put while walking.
#
#   process(frames, entry, body) -> frames      the layer's frames with the emblem on (the same dict, copied)
#   detect(icon_rgba, slot) -> Emblem or None   the emblem of an icon (its pixels, its box, a score)
#   make_x5(sprites, entry)                     the live layer (paperdoll_kit.make) with the emblem on (engine)
#
# Where: ANCHORS, the chest (body) and the face (head) of the standing frames facing south and east, read off
# the Citizen (every official outfit and the body share his skeleton); every other frame follows the Citizen's
# head (an integer shift found by overlap: the walk's bob, the rider's place on a mount), so the emblem rides the
# torso without jitter. Rows of an upright emblem stay rows; each row lower goes SHEARS[way] pixels right (the
# figure leans). Facing east the chest is seen from the side: the emblem is narrower (FORESHORTEN, its least
# telling columns dropped). Facing north and west it is the back: nothing.
# How small: TARGET (the chest's or face's width in the figure) against the item's width on its icon, at most
# MAX_SIZE; made smaller as pixel art (shrink: edge-aware or mean, whichever is nearer the icon), a 1-px outline
# (the layer under it darkened; Tibia's black where it lies on a bare chest).
# Which: detect() (segments of like colour, grown, scored by contrast, centrality, symmetry and size), or HINTS
# (a box on the icon and a rule) for the icons the detector misses (the skulls, the crusader's cross).
import numpy as np
from scipy import ndimage

from outfit_parts import HEAD, frame_of, luma, mask_labels

CITIZEN = 128
SHEAR = 0.3  # pixels right per row down (the figure's slant), the default of graft; per way: SHEARS
FORESHORTEN = 0.6  # the width of an emblem seen from the side (east) against seen from the front
# the size of what the emblem lies on, in the figure's pixels (upright): torso width, a helmet's face width
TARGET = {"body": 13.0, "head": 10.0}
MAX_SIZE = {"body": (8, 8), "head": (7, 8)}  # (width, height) at most, upright, facing south
MIN_SIZE = 3
MIN_SCORE = 0.75
# headgear whose front is a face (a helmet): the others (hats, hoods, crowns, masks) take no emblem on it
HEAD_KINDS = ("closed", "open", "horned", "demon", "dragon", "golden", "winged", "skull")
DARK_DETAIL = 70  # under this brightness a pixel of an emblem is a dark detail (eyes, a slit)
EDGES_BIAS = 0.8  # the crisper way (_shrink_edges) is taken unless clearly further from the icon
PALETTE_SIZE = 4  # the colours an emblem keeps once small: few, for contrast
GROW_W = np.array([0.45, 1.0, 1.0])  # growing an emblem: its hue counts, its shading less
_cache = {}


# ------------------------------------------------------------------ colour helpers

def _lab(rgb):
    a = np.asarray(rgb, float) / 255.0
    a = np.where(a > 0.04045, ((a + 0.055) / 1.055) ** 2.4, a / 12.92)
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = a @ m.T / np.array([0.9505, 1.0, 1.089])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def _kmeans(points, k, rounds=15, seed=0):
    points = np.asarray(points, float)
    k = max(1, min(k, len(points)))
    centres = [points[np.argmax(np.linalg.norm(points - points.mean(0), axis=1))]]
    while len(centres) < k:
        d = np.min([((points - c) ** 2).sum(1) for c in centres], axis=0)
        centres.append(points[int(np.argmax(d))])
    centres = np.array(centres)
    for _ in range(rounds):
        labels = np.argmin(((points[:, None] - centres[None]) ** 2).sum(-1), 1)
        for j in range(k):
            if (labels == j).any():
                centres[j] = points[labels == j].mean(0)
    return labels, centres


# ------------------------------------------------------------------ the emblem of an icon

class Emblem:
    def __init__(self, rgb, mask, box, score, centre):
        self.rgb, self.mask, self.box, self.score, self.centre = rgb, mask, box, score, centre

    def __repr__(self):
        return "Emblem(box=%s, score=%.2f, px=%d)" % (self.box, self.score, int(self.mask.sum()))


def _segments(lab, inner, t):
    """connected regions of like colour: neighbours (8-way) whose colours differ by less than t join"""
    h, w = inner.shape
    parent = np.arange(h * w)

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for y in range(h):
        for x in range(w):
            if not inner[y, x]:
                continue
            for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
                yy, xx = y + dy, x + dx
                if 0 <= yy < h and 0 <= xx < w and inner[yy, xx]:
                    if np.linalg.norm(lab[y, x] - lab[yy, xx]) < t:
                        a, b = find(y * w + x), find(yy * w + xx)
                        if a != b:
                            parent[a] = b
    roots = np.array([find(i) for i in range(h * w)]).reshape(h, w)
    roots[~inner] = -1
    return roots


def detect(picture, slot="body", debug=False):
    """the emblem of an item's icon, or None. picture: 32x32 RGBA (PIL or array)"""
    a = np.array(picture.convert("RGBA") if hasattr(picture, "convert") else picture).astype(np.float32)
    alpha = a[..., 3] > 0
    if alpha.sum() < 40:
        return None
    rgb = a[..., :3]
    L = luma(rgb)
    lab = _lab(rgb)
    labw = lab * np.array([0.8, 1.0, 1.0])
    outside = ndimage.binary_dilation(~alpha, np.ones((3, 3)))
    inner = alpha & (L > 28)  # the black lines are no region; they part them
    if inner.sum() < 30:
        return None
    ys, xs = np.nonzero(alpha)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    W, H = x1 - x0, y1 - y0
    cx, cy = (x0 + x1 - 1) / 2.0, (y0 + y1 - 1) / 2.0
    if slot == "head":
        cy = y0 + 0.55 * H  # a helmet's front: the face, a little below the middle
    total = float(alpha.sum())
    limit_w, limit_h = 0.72 * W, (0.95 if slot == "head" else 0.8) * H
    candidates, seen = [], set()
    region = alpha & ~(alpha & outside & (L < 70))  # the item without its outline
    for t in (14, 22):
        roots = _segments(labw, region, t)
        segs = []
        for r in np.unique(roots[roots >= 0]):
            m = roots == r
            n = int(m.sum())
            col = labw[m].mean(0)
            segs.append((m, n, col, float(L[m].mean())))
        for i, (seed, n, col, lum) in enumerate(segs):
            if n < 3 or n > 0.3 * total or lum < 35:
                continue
            # the seed and the regions of its colour close to it (a skull parted by its dark lines, a cross)
            core = seed.copy()
            grew = True
            while grew:
                grew = False
                near = ndimage.binary_dilation(core, np.ones((3, 3)), iterations=2)
                for j, (m, nj, cj, lj) in enumerate(segs):
                    if j == i or (m & core).any() or nj > 0.3 * total or lj < 35:
                        continue
                    if (m & near).any() and np.linalg.norm((cj - col) * GROW_W) < 20:
                        both = core | m
                        qy, qx = np.nonzero(both)
                        if np.ptp(qx) + 1 <= limit_w and np.ptp(qy) + 1 <= limit_h:
                            core = both
                            grew = True
            part = ndimage.binary_fill_holes(ndimage.binary_closing(core, np.ones((3, 3))) | core) & alpha
            key = part.tobytes()
            if key in seen:
                continue
            seen.add(key)
            npx = int(part.sum())
            n_core = int(core.sum())
            py, px = np.nonzero(part)
            bw, bh = px.max() - px.min() + 1, py.max() - py.min() + 1
            if bw > limit_w or bh > limit_h or max(bw, bh) < 3 or npx > 0.35 * total or bw * bh > 0.3 * W * H:
                continue
            ex, ey = (px.max() + px.min()) / 2.0, (py.max() + py.min()) / 2.0
            off = np.hypot((ex - cx) / W, (ey - cy) / H)
            if off > 0.3:
                continue
            border = (core & outside).sum() / float(n_core)
            if border > 0.25:
                continue
            ring = ndimage.binary_dilation(part, np.ones((3, 3)), iterations=2) & ~part & alpha & (L > 28)
            if ring.sum() < 4:
                continue
            contrast = float(np.linalg.norm(labw[core].mean(0) - labw[ring].mean(0)))
            sub = part[py.min():py.max() + 1, px.min():px.max() + 1]
            sym = (sub & sub[:, ::-1]).sum() / max(1.0, sub.sum())
            size = npx / total
            fill = npx / float(bw * bh)
            score = (contrast / 35.0) * (1.0 - off / 0.32) * (0.4 + 0.6 * sym) * min(1.0, size / 0.03) \
                * (0.7 + 0.3 * fill) * (1.0 - border)
            candidates.append((score, t, part, (int(px.min()), int(py.min()), int(bw), int(bh)), (ex, ey),
                               dict(contrast=contrast, off=off, sym=sym, size=size, border=border, fill=fill)))
    if debug:
        return candidates, None
    if not candidates:
        return None
    score, t, part, box, centre, info = max(candidates, key=lambda c: c[0])
    if score < MIN_SCORE:
        return None
    x, y, w, h = box
    rel = ((centre[0] - cx) / W, (centre[1] - cy) / H)
    e = Emblem(rgb[y:y + h, x:x + w].copy(), part[y:y + h, x:x + w].copy(), box, score, rel)
    e.item_size, e.info = (W, H), info
    return e


# ------------------------------------------------------------------ the emblem at the figure's size

def _palette_of(rgb, k=5):
    pts = rgb.reshape(-1, 3)
    labels, centres = _kmeans(_lab(pts), min(k, len(pts)))
    return np.array([pts[labels == j].mean(0) if (labels == j).any() else pts[0] for j in range(len(centres))])


def _shrink_once(rgb, mask, L, pal, width, height, px, py, dark_share):
    h0, w0 = mask.shape
    out = np.zeros((height, width, 3))
    on = np.zeros((height, width), bool)
    sx_, sy_ = w0 / float(width), h0 / float(height)
    for ty in range(height):
        for tx in range(width):
            ya, yb = ty * sy_, (ty + 1) * sy_
            xa, xb = tx * sx_, (tx + 1) * sx_
            # the footprint, and its point at the phase (px, py): the pixel art's own pixel there
            cy, cx = min(h0 - 1, int(ya + py * sy_)), min(w0 - 1, int(xa + px * sx_))
            ws, cols, lums = [], [], []
            area = 0.0
            for sy in range(int(ya), min(h0, int(np.ceil(yb)))):
                for sx in range(int(xa), min(w0, int(np.ceil(xb)))):
                    w = (min(yb, sy + 1) - max(ya, sy)) * (min(xb, sx + 1) - max(xa, sx))
                    area += w
                    if mask[sy, sx]:
                        ws.append(w), cols.append(rgb[sy, sx]), lums.append(L[sy, sx])
            if not ws or sum(ws) < 0.45 * area:
                continue
            ws, cols, lums = np.array(ws), np.array(cols), np.array(lums)
            dark = lums < 70
            if dark.any() and ws[dark].sum() >= dark_share * ws.sum():
                colour = cols[dark][np.argmin(lums[dark])]
            elif mask[cy, cx] and L[cy, cx] >= 70:
                colour = rgb[cy, cx]
            else:
                light = ~dark if (~dark).any() else np.ones(len(ws), bool)
                colour = (cols[light] * ws[light, None]).sum(0) / ws[light].sum()
            colour = pal[np.argmin(np.linalg.norm(_lab(pal) - _lab(colour[None])[0], axis=1))]
            out[ty, tx], on[ty, tx] = colour, True
    return out, on


def _error(rgb, mask, out, on):
    h0, w0 = mask.shape
    h, w = on.shape
    iy = np.minimum((np.arange(h0) + 0.5) * h / h0, h - 1).astype(int)
    ix = np.minimum((np.arange(w0) + 0.5) * w / w0, w - 1).astype(int)
    up, upon = out[iy][:, ix], on[iy][:, ix]
    both = mask & upon
    err = np.abs(luma(up[both]) - luma(rgb[both])).sum() if both.any() else 0.0
    err += 60.0 * (mask ^ upon).sum()
    return err / max(1, mask.sum())


def _shrink_edges(emblem, width, height):
    """the emblem at width x height pixels (upright): rgb (h, w, 3), mask (h, w). Pixel art made smaller as an
    artist would: its silhouette from what covers each pixel; a pixel on the small silhouette's edge takes the
    colours of the emblem's own edge (a visor's gold rim, a gem's dark facet, a cross's bar), one inside the
    colours of its inside, its dark details (a skull's eyes) kept where they are a good part of it; brightness
    stretched back to the emblem's range, snapped to its few colours, mirrored when the emblem is symmetric"""
    rgb, mask = emblem.rgb.astype(float), emblem.mask
    h0, w0 = mask.shape
    L = luma(rgb)
    pal = _palette_of(rgb[mask], PALETTE_SIZE)
    symmetric = (mask & mask[:, ::-1]).sum() / max(1.0, mask.sum()) > 0.8
    depth = ndimage.distance_transform_cdt(np.pad(mask, 1), metric="chessboard")[1:-1, 1:-1]
    sx_, sy_ = w0 / float(width), h0 / float(height)
    band = max(1.0, 0.5 * (sx_ + sy_))  # the source's edge band one small pixel thick
    cover = np.zeros((height, width))
    for ty in range(height):
        for tx in range(width):
            ya, yb, xa, xb = ty * sy_, (ty + 1) * sy_, tx * sx_, (tx + 1) * sx_
            area = got = 0.0
            for sy in range(int(ya), min(h0, int(np.ceil(yb)))):
                for sx in range(int(xa), min(w0, int(np.ceil(xb)))):
                    w = (min(yb, sy + 1) - max(ya, sy)) * (min(xb, sx + 1) - max(xa, sx))
                    area += w
                    got += w * mask[sy, sx]
            cover[ty, tx] = got / max(area, 1e-6)
    on = cover >= 0.4
    if symmetric:
        on = on | on[:, ::-1]
    out = np.zeros((height, width, 3))
    if not on.any():
        _cache[key] = out, on
        return out, on
    padded = np.pad(on, 1)
    small_edge = on & ~(padded[:-2, 1:-1] & padded[2:, 1:-1] & padded[1:-1, :-2] & padded[1:-1, 2:])
    target = np.zeros((height, width, 3))
    for ty, tx in zip(*np.nonzero(on)):
        # the footprint, a little wider: thin bars and rims are found
        ya, yb = max(0, int(ty * sy_ - 0.5)), min(h0, int(np.ceil((ty + 1) * sy_ + 0.5)))
        xa, xb = max(0, int(tx * sx_ - 0.5)), min(w0, int(np.ceil((tx + 1) * sx_ + 0.5)))
        m = mask[ya:yb, xa:xb]
        dpt = depth[ya:yb, xa:xb]
        want = m & ((dpt <= band) if small_edge[ty, tx] else (dpt > band * 0.5))
        if not want.any():
            want = m
        if not want.any():  # a pixel the silhouette gained (mirrored): the nearest of the emblem
            iy, ix = np.nonzero(mask)
            k = np.argmin((iy - (ty + 0.5) * sy_) ** 2 + (ix - (tx + 0.5) * sx_) ** 2)
            target[ty, tx] = rgb[iy[k], ix[k]]
            continue
        cols, lums = rgb[ya:yb, xa:xb][want], L[ya:yb, xa:xb][want]
        dark = lums < DARK_DETAIL
        if dark.any() and dark.mean() >= 0.5:
            target[ty, tx] = cols[dark].mean(0)
        else:
            target[ty, tx] = cols[~dark].mean(0) if (~dark).any() else cols.mean(0)
    lum = luma(target)
    lo, hi = luma(pal).min(), luma(pal).max()
    a_, b_ = lum[on].min(), lum[on].max()
    stretched = lo + (lum - a_) / (b_ - a_) * (hi - lo) if b_ - a_ > 8 else lum
    target = np.clip(target * (stretched / np.maximum(lum, 1.0))[..., None], 0, 255)
    plab = _lab(pal)
    for ty, tx in zip(*np.nonzero(on)):
        out[ty, tx] = pal[np.argmin(np.linalg.norm(plab - _lab(target[ty, tx][None])[0], axis=1))]
    if symmetric:
        half = width // 2
        out[:, width - half:] = out[:, :half][:, ::-1]
    return out, on


def _shrink_mean(emblem, width, height):
    """the emblem made smaller by the mean of each footprint (mirrored when symmetric), its brightness stretched
    back to the emblem's range, snapped to its colours: best for small round things (a gem)"""
    rgb, mask = emblem.rgb.astype(float), emblem.mask
    h0, w0 = mask.shape
    pal = _palette_of(rgb[mask], PALETTE_SIZE)
    symmetric = (mask & mask[:, ::-1]).sum() / max(1.0, mask.sum()) > 0.8
    acc = np.zeros((height, width, 3))
    cover = np.zeros((height, width))
    area = np.zeros((height, width))
    sx_, sy_ = w0 / float(width), h0 / float(height)
    for ty in range(height):
        for tx in range(width):
            ya, yb, xa, xb = ty * sy_, (ty + 1) * sy_, tx * sx_, (tx + 1) * sx_
            for sy in range(int(ya), min(h0, int(np.ceil(yb)))):
                for sx in range(int(xa), min(w0, int(np.ceil(xb)))):
                    w = (min(yb, sy + 1) - max(ya, sy)) * (min(xb, sx + 1) - max(xa, sx))
                    for flip in ((False, True) if symmetric else (False,)):
                        xx = w0 - 1 - sx if flip else sx
                        area[ty, tx] += w
                        if mask[sy, xx]:
                            acc[ty, tx] += w * rgb[sy, xx]
                            cover[ty, tx] += w
    on = cover >= 0.4 * np.maximum(area, 1e-6)
    out = np.zeros((height, width, 3))
    if not on.any():
        return out, on
    mean = acc / np.maximum(cover, 1e-6)[..., None]
    lum = luma(mean)
    lo, hi = luma(pal).min(), luma(pal).max()
    a_, b_ = lum[on].min(), lum[on].max()
    stretched = lo + (lum - a_) / (b_ - a_) * (hi - lo) if b_ - a_ > 8 else lum
    target = np.clip(mean * (stretched / np.maximum(lum, 1.0))[..., None], 0, 255)
    plab = _lab(pal)
    for ty, tx in zip(*np.nonzero(on)):
        out[ty, tx] = pal[np.argmin(np.linalg.norm(plab - _lab(target[ty, tx][None])[0], axis=1))]
    return out, on


def shrink(emblem, width, height):
    """the emblem at width x height pixels (upright): rgb (h, w, 3), mask (h, w); of two ways to make pixel art
    smaller (_shrink_edges, _shrink_mean) the one whose picture, made big again, is nearer the icon's emblem"""
    key = ("shrink", id(emblem), width, height)
    if key not in _cache:
        rgb = emblem.rgb.astype(float)
        best = None
        ways = ((_shrink_edges, EDGES_BIAS), (_shrink_mean, 1.0)) if min(width, height) >= 5 else ((_shrink_mean, 1.0),)
        for way, bias in ways:
            out, on = way(emblem, width, height)
            err = _error(rgb, emblem.mask, out, on) * bias
            if best is None or err < best[0]:
                best = (err, out, on)
        _cache[key] = best[1], best[2]
    return _cache[key]


def emblem_size(emblem, slot, way):
    W, H = emblem.item_size
    s = TARGET[slot] / float(W)
    h0, w0 = emblem.mask.shape
    w, h = w0 * s, h0 * s
    mw, mh = MAX_SIZE[slot]
    k = min(1.0, mw / w, mh / h)
    w, h = w * k, h * k
    grow = max(1.0, MIN_SIZE / min(w, h))
    w, h = w * grow, h * grow
    w, h = min(w, mw + 0.49), min(h, mh + 0.49)
    if way == 1:
        w = max(2.0, w * FORESHORTEN)
    return max(2, int(round(w))), max(2, int(round(h)))


def picture_for(e, slot, way):
    """the emblem as seen facing a way: south its front, east the same narrower (its columns, the middle kept)"""
    w, h = emblem_size(e, slot, 2)
    picture, on = shrink(e, w, h)
    if way == 1:
        h, w = on.shape
        n = max(2, int(round(w * FORESHORTEN)))
        cols = list(range(w))
        while len(cols) > n:
            # drop the column most like its neighbour: the emblem's details (eyes, a bar) stay
            def loss(k):
                c = cols[k]
                others = [cols[j] for j in (k - 1, k + 1) if 0 <= j < len(cols)]
                return min(np.abs(picture[:, c] - picture[:, o]).sum() + 300 * (on[:, c] != on[:, o]).sum()
                           for o in others) + (0.5 if c == w // 2 else 0)
            cols.pop(min(range(len(cols)), key=loss))
        picture, on = picture[:, cols], on[:, cols]
    return picture, on


# ------------------------------------------------------------------ where it goes, frame by frame

def _head_mask(sprites, frame):
    key = ("headmask", frame)
    if key not in _cache:
        _cache[key] = mask_labels(frame_of(sprites, CITIZEN, frame, layer=1)) == HEAD
    return _cache[key]


def _shift(sprites, a, b, reach=22):
    """how far (dx, dy) the Citizen's head moved from frame a to frame b (the torso goes with it)"""
    key = ("shift", a, b)
    if key not in _cache:
        ma, mb = _head_mask(sprites, a), _head_mask(sprites, b)
        best, at = -1, (0, 0)
        if ma.any() and mb.any():
            for dy in range(-reach, reach + 1):  # noqa
                for dx in range(-reach, reach + 1):
                    moved = np.roll(np.roll(ma, dy, 0), dx, 1)
                    score = (moved & mb).sum() - 0.01 * (abs(dx) + abs(dy))
                    if score > best:
                        best, at = score, (dx, dy)
        _cache[key] = at
    return _cache[key]


# where an emblem's middle goes in the standing frame of a way, read off the Citizen (all official outfits, and the
# body, share his skeleton), and the size of what it lies on (width, height): the chest, a helmet's face
ANCHORS = {
    ("body", 2): ((46.5, 42.5), (9, 13)),   # south: the chest, under the shoulders' line, right of the chin
    ("body", 1): ((46.5, 46.0), (8, 10)),   # east: the front of the chest, under the face
    ("head", 2): ((38.5, 40.0), (8, 8)),    # south: the face
    ("head", 1): ((41.5, 38.5), (6, 8)),    # east: the face, turned to the right
}
# how the figure leans, per way: how many pixels further right a row one lower of an upright emblem goes
SHEARS = {2: 0.3, 1: 0.15}


def _standing_anchor(body, way, slot):
    return ANCHORS[(slot, way)]


FRONT_WAYS = (1, 2)


# ------------------------------------------------------------------ the graft

def graft(layer, picture, on, at, outline=True, shear=SHEAR):
    """the emblem picture (h, w, 3) / on (h, w), upright, painted on a layer frame at `at` (its middle),
    sheared as the figure is, with a dark outline where it meets the layer. Where the layer leaves the chest
    bare (an open robe) the emblem is worn there anyway, as a plate on the chest with Tibia's black outline"""
    out = layer.copy()
    h, w = on.shape
    ax, ay = at
    alpha = layer[..., 3] > 0
    lum = luma(layer[..., :3].astype(np.float32))
    edge = alpha & ~ndimage.binary_erosion(alpha)
    paintable = alpha & ~(edge & (lum < 70))
    placed = np.zeros((64, 64), bool)
    colours = np.zeros((64, 64, 3))
    for v in range(h):
        for u in range(w):
            if not on[v, u]:
                continue
            dv = v - (h - 1) / 2.0
            x = int(np.floor(ax + (u - (w - 1) / 2.0) + dv * shear + 0.5))
            y = int(np.floor(ay + dv + 0.5))
            if 0 <= x < 64 and 0 <= y < 64:
                placed[y, x] = True
                colours[y, x] = picture[v, u]
    if not placed.any():
        return out
    covered = (placed & paintable).sum() / float(placed.sum())
    if covered < 0.25:  # the layer is not there (a frame where the mould leaves the torso): no emblem on skin
        return out
    if covered < 0.6:
        free = True  # on the bare chest
    else:
        free = False
        placed &= paintable
    if outline:
        cross = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]])
        ring = ndimage.binary_dilation(placed, cross) & ~placed
        on_layer = ring & paintable
        dark = out[on_layer, :3].astype(np.float32) * OUTLINE_KEEP + OUTLINE_TINT
        out[on_layer, :3] = np.clip(dark, 0, 255).astype(np.uint8)
        if free:
            bare = ring & ~paintable
            out[bare, :3] = OUTLINE_BLACK
            out[bare, 3] = 255
    out[placed, :3] = np.clip(colours[placed], 0, 255).astype(np.uint8)
    out[placed, 3] = 255
    return out


OUTLINE_KEEP = 0.18  # the outline: the layer under it this dark
OUTLINE_TINT = 0.0
OUTLINE_BLACK = (24, 16, 16)


# ------------------------------------------------------------------ the interfaces

# icons whose emblem the detector misses or takes too much of: its box on the icon (x, y, w, h); the emblem is what
# lies inside the box and does not run on out of it (the material does)
# and how to tell it from what is around it: "light" the light pixels (a skull, its dark details within kept),
# "chroma" the pixels of another hue than the material (a gold cross on steel), "rim" those and what they hold
# row by row (a visor's gold rim and its slit), "segments" the regions that do not leave the box
HINTS = {
    8037: ((12, 17, 9, 7), "segments"),    # dark lord's cape: the skull
    8062: ((8, 12, 18, 16), "light"),      # robe of the underworld: the skull
    8061: ((7, 12, 19, 15), "light"),      # skullcracker armor: the skull (not the clasp above it)
    3391: ((8, 2, 16, 26), "chroma"),      # crusader helmet: the cross
}


def boxed(picture, box, slot="body", mode="segments", inside=0.75):
    """the emblem inside a box of the icon: the regions of like colour lying (mostly) in it, their holes filled"""
    a = np.array(picture.convert("RGBA") if hasattr(picture, "convert") else picture).astype(np.float32)
    alpha = a[..., 3] > 0
    rgb = a[..., :3]
    L = luma(rgb)
    labw = _lab(rgb) * np.array([0.8, 1.0, 1.0])
    x, y, w, h = box
    inbox = np.zeros(alpha.shape, bool)
    inbox[y:y + h, x:x + w] = True
    keep = np.zeros(alpha.shape, bool)
    if mode == "light":
        bright = inbox & alpha & (L > max(100.0, np.percentile(L[inbox & alpha], 55)))
        cc, n = ndimage.label(bright, structure=np.ones((3, 3)))
        sizes = ndimage.sum(bright, cc, range(1, n + 1))
        for k, size in enumerate(sizes, 1):
            if size >= 0.25 * sizes.max():
                keep |= cc == k
        # its dark details: what lies between its light pixels, row by row
        for row in range(keep.shape[0]):
            xs = np.nonzero(keep[row])[0]
            if len(xs) >= 2:
                keep[row, xs.min():xs.max() + 1] = True
    elif mode == "other":
        # what is not the item's material (its colours outside the box): a visor's gold rim and its dark slit
        outside_box = alpha & ~inbox & (L > 28)
        _, centres = _kmeans(labw[outside_box], 3)
        d = np.min([np.linalg.norm(labw - c, axis=-1) for c in centres], axis=0)
        keep = inbox & alpha & (d > 24)
        cc, n = ndimage.label(keep, structure=np.ones((3, 3)))
        if n:
            sizes = ndimage.sum(keep, cc, range(1, n + 1))
            keep = np.isin(cc, 1 + np.nonzero(sizes >= 0.2 * sizes.max())[0])
    elif mode in ("chroma", "rim"):
        lab = _lab(rgb)
        chroma = np.hypot(lab[..., 1], lab[..., 2])
        hue = np.arctan2(lab[..., 2], lab[..., 1])
        keep = inbox & alpha & (chroma > 18) & (L > 40)
        # of another hue than the item's material (gold on a red helmet, not the red)
        outside_box = alpha & ~inbox & (L > 40) & (chroma > 18)
        if outside_box.sum() > 10:
            ref = np.median(hue[outside_box])
            keep &= np.abs(np.angle(np.exp(1j * (hue - ref)))) > 0.35
        if mode == "rim":  # a rim and what it holds, row by row (a visor's gold rim and its dark slit)
            for row in range(keep.shape[0]):
                xs = np.nonzero(keep[row])[0]
                if len(xs) >= 2:
                    keep[row, xs.min():xs.max() + 1] = True
    else:
        roots = _segments(labw, alpha & (L > 28), 22)
        for r in np.unique(roots[roots >= 0]):
            m = roots == r
            if (m & inbox).sum() >= inside * m.sum():
                keep |= m
    part = ndimage.binary_fill_holes(ndimage.binary_closing(keep, np.ones((2, 2))) | keep) & alpha & inbox
    if part.sum() < 4:
        return None
    ys, xs = np.nonzero(alpha)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    W, H = x1 - x0, y1 - y0
    cx, cy = (x0 + x1 - 1) / 2.0, (y0 + y1 - 1) / 2.0
    if slot == "head":
        cy = y0 + 0.55 * H
    py, px = np.nonzero(part)
    bx, by, bw, bh = px.min(), py.min(), np.ptp(px) + 1, np.ptp(py) + 1
    centre = ((px.max() + px.min()) / 2.0, (py.max() + py.min()) / 2.0)
    e = Emblem(rgb[by:by + bh, bx:bx + bw].copy(), part[by:by + bh, bx:bx + bw].copy(), (int(bx), int(by), int(bw), int(bh)),
               1.0, ((centre[0] - cx) / W, (centre[1] - cy) / H))
    e.item_size, e.info = (W, H), {"hint": box}
    return e


# what the detector finds on these is no emblem worth grafting (a fruit bowl on a hood, a band of clutter)
NO_EMBLEM = {9382, 11686}


def _kind(entry):
    try:
        import paperdoll_molds
        return paperdoll_molds.kind_of(entry)
    except Exception:
        return None


def emblem_of(sprites, entry):
    key = ("emblem", entry["id"])
    if key not in _cache:
        from paperdoll_kit import icon
        e = None
        if entry["id"] in NO_EMBLEM:
            pass
        elif entry["id"] in HINTS:
            box, mode = HINTS[entry["id"]]
            e = boxed(icon(sprites, entry["id"]), box, entry["slot"], mode)
        elif entry["slot"] == "body" or (entry["slot"] == "head" and _kind(entry) in HEAD_KINDS):
            e = detect(icon(sprites, entry["id"]), entry["slot"])
        _cache[key] = e
    return _cache[key]


def process(frames, entry, body):
    """the layer's frames with the item's emblem on its chest (body) or on its helmet's front (head)"""
    slot = entry["slot"]
    if slot not in ("head", "body"):
        return frames
    sprites = body.sprites
    e = emblem_of(sprites, entry)
    if e is None:
        return frames
    pictures = {}
    out = dict(frames)
    for f, layer in frames.items():
        way = f[0]
        if way not in FRONT_WAYS:
            continue
        (ax, ay), (tw, th) = _standing_anchor(body, way, slot)
        dx, dy = _shift(sprites, (way, False, 0, False), f)
        # the emblem's own place on the item (a skull low on a cape, a cross a little up)
        rx, ry = e.centre
        ax += rx * tw * (FORESHORTEN if way == 1 else 1.0)
        ay += ry * th
        if way not in pictures:
            pictures[way] = picture_for(e, slot, way)
        picture, on = pictures[way]
        out[f] = graft(np.asarray(layer), picture, on, (ax + dx, ay + dy), shear=SHEARS[way])
    return out


def make_x5(sprites, entry):
    """engine: the live layer (paperdoll_kit.make) with the emblem on, or None where there is no emblem"""
    import paperdoll
    import paperdoll_all as A
    from paperdoll_kit import make
    if entry["slot"] not in ("head", "body") or emblem_of(sprites, entry) is None:
        return None
    body = A._state.get("body")
    item = make(sprites, entry)
    if body is None or item is None:
        return None
    return _Grafted(item, entry, body)


class _Grafted:
    def __init__(self, item, entry, body):
        import paperdoll
        self.item, self.entry, self.body = item, entry, body
        self.on_top = getattr(item, "on_top", None) or {0: True, 1: True, 2: True, 3: True}
        self.archetype = getattr(item, "archetype", "?") + " + emblem"
        self._draw = (item.frame if hasattr(item, "frame") else (lambda f: paperdoll.draw_item(body, item, f)))

    def frame(self, f):
        return process({f: self._draw(f)}, self.entry, self.body)[f]
