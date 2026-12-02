# Paper doll x5 "shieldmould": a shield drawn in an official outfit's own shield, frame by frame.
#
# The official outfits that hold a shield (the Royal Costume 1457 addon 1, the Champion 633 addon 2, the Dragon
# Knight 1444 addon 1, the Jouster 1331 addon 1, the Nightmare 268 addon 2) give, in all 72 frames, where the shield
# is (the arm's swing, the walk's bob, the mount), how it is seen (its face going one way, its back or rim going
# the other, foreshortened as the artist drew it) and what the body hides of it. A shield item is drawn in the donor
# of its icon's shape (shape_of: round and upright ovals -> the Dragon Knight's oval; heater -> the Royal Costume's;
# tower and narrow kite -> the Nightmare's kite; ragged outlines, masks, off-hand things -> None, the live engine),
# frame by frame (DONORS: which outfit gives which pose):
#   - where the donor shows the face: the item's own icon (its colours put in 7 groups, so that a small sample takes
#     areas, not dither) is laid on the donor's face by an affine map (the turn of the map between the two ellipses
#     of inertia with the best overlap, never mirrored, upright kept), each pixel the most common colour of the icon
#     under it, rare colours favoured (an emblem's thin lines); the donor's black outline kept, its rim (the ring
#     of pixels inside the outline) keeps the donor's light and shade in the icon's rim colour;
#   - where the donor shows the back or only the rim: its light pixels on the icon's rim ramp, the others dark wood
#     (as the official backs are) with a third of the item's colour.
# Walking frames reuse their standing pose's map moved by the donor's own shift, so the emblem does not crawl.
# The heater and the round shield are on the left forearm (beside the hip going south, low going west), the kite
# on the right; poses where a weapon on the back (paperdoll_carried.Slung, drawn after the shield) would cover
# them were given to another donor's same arm (overlap.py in the scratch folder) or hidden (the kite going west).
#
#   make_x5(sprites, entry) -> ShieldX5 (.frame(f) -> 64x64x4 uint8, .on_top) or None (not a shield this handles)
import math

import numpy as np
from scipy import ndimage

from outfit_parts import FRAMES, frame_of, luma

EIGHT = np.ones((3, 3), bool)
CROSS = ndimage.generate_binary_structure(2, 1)

# key -> the official outfit, the addon, the anchor of its shield in each standing pose (way, mounted) -> (x, y)
# (None: no shield seen there), and the poses where its face is seen (the others show its back or rim).
# Anchors read from the components of the standing frames (comps.py in the scratch folder), picked by eye.
DONORS = {
    # the Royal Costume's heater (face going south and west), the Champion's back going north and on a mount going
    # north, south and west (the Royal Costume's mounted shield is where a weapon on the back hangs). Going east the
    # shield is on the far arm: the official back peeking over the shoulder reads as a cap on the paper doll's bare
    # head, so it is hidden there, as the Royal Costume and the Jouster hide theirs
    "heater": dict(look=1457, addon=1,
                   anchor={(0, False): (633, 2, 32, 50), (1, False): None, (2, False): (56, 47),
                           (3, False): (44, 55), (0, True): (633, 2, 24, 45), (1, True): None,
                           (2, True): (633, 2, 46, 32), (3, True): (633, 2, 33, 48)},
                   face={(2, False), (3, False), (2, True), (3, True)}),
    # the Dragon Knight's oval (face going south and west, its rim peeking going north; going east hidden, as above),
    # the Jouster's on a mount going north, south and west
    "round": dict(look=1444, addon=1,
                  anchor={(0, False): (29, 43), (1, False): None, (2, False): (54, 40), (3, False): (36, 53),
                          (0, True): (1331, 1, 21, 35), (1, True): None, (2, True): (1331, 1, 48, 28),
                          (3, True): (1331, 1, 32, 44)},
                  face={(2, False), (3, False), (2, True), (3, True)}),
    # the Nightmare's kite, on the right arm: face going south and east, its back going north; going west its back
    # peeks out above the shoulder exactly where a weapon on the back is, so it is left hidden there
    "kite": dict(look=268, addon=2,
                 anchor={(0, False): (54, 42), (1, False): (49, 54), (2, False): (30, 52), (3, False): None,
                         (0, True): (51, 42), (1, True): (30, 48), (2, True): (25, 29), (3, True): None},
                 face={(2, False), (1, False), (2, True), (1, True)}),
}

_cache = {}
LANCES = {268}  # outfits whose shield a lance crosses: the lance is taken out first
RARE = 0.6  # how much a sample favours the icon's rare colours (0: the plain most common colour)


# ------------------------------------------------------------------ small tools

def best_shift(a, b, reach=4):
    """the whole-pixel shift (dx, dy) that lays mask a best on mask b"""
    best, at = -1, (0, 0)
    for dy in range(-reach, reach + 1):
        for dx in range(-reach, reach + 1):
            n = int((np.roll(np.roll(a, dy, 0), dx, 1) & b).sum())
            if n > best:
                best, at = n, (dx, dy)
    return at


def roll(a, dx, dy):
    out = np.zeros_like(a)
    h, w = a.shape[:2]
    sx0, sx1, sy0, sy1 = max(0, -dx), min(w, w - dx), max(0, -dy), min(h, h - dy)
    if sx1 > sx0 and sy1 > sy0:
        out[sy0 + dy:sy1 + dy, sx0 + dx:sx1 + dx] = a[sy0:sy1, sx0:sx1]
    return out


def line_part(alpha, reach=1.6, least=14):
    """the pixels of a mask near its longest straight line (a lance's shaft), or nothing if no line is `least` long"""
    ys, xs = np.nonzero(alpha)
    out = np.zeros_like(alpha)
    if len(xs) < 6:
        return out
    p = np.stack([xs + 0.5, ys + 0.5], 1)
    best = None
    for deg in range(0, 180, 3):
        t = math.radians(deg)
        n = np.array([-math.sin(t), math.cos(t)])
        off = p @ n
        lo = int(np.round(off.min() * 2))
        hist = np.bincount(np.round(off * 2).astype(int) - lo)
        k = np.convolve(hist, np.ones(6), "same")
        j = int(k.argmax())
        if best is None or k[j] > best[0]:
            best = (k[j], n, (j + lo) / 2.0)
    count, n, c = best
    if count < least * 2:
        return out
    near = np.abs(p @ n - c) <= reach
    out[ys[near], xs[near]] = True
    return out


def moments(mask):
    ys, xs = np.nonzero(mask)
    p = np.stack([xs + 0.5, ys + 0.5], 1)
    c = p.mean(0)
    q = p - c
    return c, q.T @ q / len(q) + np.eye(2) * 1e-3


def sqrtm(c):
    ev, evec = np.linalg.eigh(c)
    return evec @ np.diag(np.sqrt(np.maximum(ev, 1e-6))) @ evec.T


def dark(rgba):
    return (rgba[..., 3] > 0) & (luma(rgba[..., :3].astype(np.float32)) < 30)


# ------------------------------------------------------------------ the donor's shield, frame by frame

class Donor:
    """an official shield in the 72 frames: picture (64x64 RGBA, its pixels only), whether its face is seen, and
    its standing pose's frame"""

    def __init__(self, sprites, key):
        spec = DONORS[key]
        self.key, self.spec = key, spec
        self.pictures, self.face, self.stand = {}, {}, {}
        masks = {}
        for f in sorted(FRAMES, key=lambda f: f[1]):  # standing frames first
            pose = (f[0], f[3])
            stand = (f[0], False, 0, f[3])
            at = spec["anchor"].get(pose)
            look, addon = (at[0], at[1]) if at is not None and len(at) == 4 else (spec["look"], spec["addon"])
            at = at[2:] if at is not None and len(at) == 4 else at
            lance = look in LANCES
            add = np.array(frame_of(sprites, look, f, addon=addon))
            alpha = whole = add[..., 3] > 0
            if lance:
                line = line_part(alpha)
                alpha = alpha & ~ndimage.binary_dilation(line, EIGHT) if line.any() else alpha
            lab, n = ndimage.label(alpha, EIGHT)
            keep = np.zeros_like(alpha)
            if f == stand:
                if at is not None and n:
                    ys, xs = np.nonzero(lab)
                    d = (xs - at[0]) ** 2 + (ys - at[1]) ** 2
                    j = int(d.argmin())
                    if d[j] <= 25:
                        keep = lab == lab[ys[j], xs[j]]
                        if lance:  # what the lance's removal cut out of the shield, back
                            keep = ndimage.binary_closing(keep, EIGHT, iterations=3) & whole
                        keep = self.trim(keep)
            else:
                ref = masks.get(stand)
                if ref is not None and ref.any() and n:
                    dx, dy = best_shift(ref, alpha, 3)
                    near = ndimage.binary_dilation(roll(ref, dx, dy), EIGHT, iterations=1)
                    for k in range(1, n + 1):
                        comp = lab == k
                        share = (comp & near).sum() / float(comp.sum())
                        if share >= 0.5 or (comp & near).sum() >= 0.5 * ref.sum():
                            keep |= comp & near if share < 0.5 else comp
                    if lance:
                        keep = ndimage.binary_closing(keep, EIGHT, iterations=3) & whole
                    keep = self.trim(keep)
            masks[f] = keep
            pic = np.zeros_like(add)
            pic[keep] = add[keep]
            self.pictures[f] = pic
            self.face[f] = pose in spec["face"]
            self.stand[f] = stand

    @staticmethod
    def trim(mask):
        """the shield without thin things stuck to it (a mace's handle, a hand): the mask opened by a cross, its
        largest piece, grown back by a pixel within the mask"""
        if mask.sum() < 12:
            return mask
        core = ndimage.binary_opening(mask, CROSS)
        lab, n = ndimage.label(core, EIGHT)
        if n == 0:
            return mask
        sizes = ndimage.sum(core, lab, range(1, n + 1))
        core = lab == (int(np.argmax(sizes)) + 1)
        return mask & ndimage.binary_dilation(core, EIGHT, iterations=2)

    @classmethod
    def get(cls, sprites, key):
        k = ("donor", key)
        if k not in _cache:
            _cache[k] = cls(sprites, key)
        return _cache[k]


# ------------------------------------------------------------------ the item's face

class Face:
    """the item's icon without its black outline: colours, silhouette, its moments"""

    def __init__(self, picture):
        a = np.array(picture.convert("RGBA"))
        solid = a[..., 3] > 0
        edge = solid & ~ndimage.binary_erosion(solid)
        inside = solid & ~(edge & dark(a))
        ys, xs = np.nonzero(inside)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        self.rgb = a[y0:y1, x0:x1, :3].astype(np.int64)
        self.inside = ndimage.binary_fill_holes(inside[y0:y1, x0:x1])
        self.rgb = quantized(self.rgb, self.inside)
        self.code = (self.rgb[..., 0] << 16) | (self.rgb[..., 1] << 8) | self.rgb[..., 2]
        self.c, self.cov = moments(self.inside)
        self.h, self.w = self.inside.shape
        # how rare each colour is on the face: a sample favours the rare ones (an emblem's thin lines, the gems)
        v, n = np.unique(self.code[self.inside], return_counts=True)
        self.weight = dict(zip(v.tolist(), (1.0 / np.sqrt(n / float(n.sum()))).tolist()))


def quantized(rgb, inside, k=7):
    """the icon's colours in k groups (each pixel its group's middle colour): the small sample then takes whole
    areas of colour (a field, an emblem, the rim) instead of the speckles of the icon's dithering"""
    from paperdoll_kit import clusters
    px = rgb[inside].astype(np.float32)
    if len(px) < k * 3:
        return rgb
    labels, _ = clusters(px, k)
    out = rgb.copy()
    cols = np.zeros((k, 3))
    for j in range(k):
        if (labels == j).any():
            cols[j] = np.median(px[labels == j], axis=0)
    out[inside] = cols[labels].astype(np.int64)
    return out


def fit(face, target):
    """the affine map (2x2 m, and the target's centre) taking the icon's silhouette onto the target mask: the maps
    from the icon's ellipse of inertia to the target's, the turn between them chosen for the best overlap, an icon
    upright staying upright (its up kept within 70 degrees of the screen's up)"""
    ct, cov_t = moments(target)
    st, si_inv = sqrtm(cov_t), np.linalg.inv(sqrtm(face.cov))
    ys, xs = np.nonzero(ndimage.binary_dilation(target, EIGHT, iterations=3))
    p = np.stack([xs + 0.5, ys + 0.5], 1)
    tin = target[ys, xs]
    best = None
    for deg in range(-90, 91, 4):
        t = math.radians(deg)
        r = np.array([[math.cos(t), -math.sin(t)], [math.sin(t), math.cos(t)]])
        m = st @ r @ si_inv
        up = m @ np.array([0.0, -1.0])
        if up[1] > -math.cos(math.radians(70)) * np.hypot(*up):
            continue
        q = (p - ct) @ np.linalg.inv(m).T + face.c
        qx, qy = np.floor(q[:, 0]).astype(int), np.floor(q[:, 1]).astype(int)
        ok = (qx >= 0) & (qy >= 0) & (qx < face.w) & (qy < face.h)
        hit = np.zeros(len(p), bool)
        hit[ok] = face.inside[qy[ok], qx[ok]]
        iou = (hit & tin).sum() / float((hit | tin).sum())
        score = iou - 0.0008 * abs(deg)
        if best is None or score > best[0]:
            best = (score, m, ct)
    return best[1], best[2]


def sample(face, m, at, pixels, samples=4, rare=0.0):
    """for pixels (N x 2 ints, x y) the icon's most common colour under each and how much of it the icon covers"""
    inv = np.linalg.inv(m)
    steps = (np.arange(samples) + 0.5) / samples
    sx, sy = np.meshgrid(steps, steps)
    sub = np.stack([sx.ravel(), sy.ravel()], 1)
    q = (pixels[:, None, :] + sub[None] - at) @ inv.T + face.c
    qx, qy = np.floor(q[..., 0]).astype(int), np.floor(q[..., 1]).astype(int)
    ok = (qx >= 0) & (qy >= 0) & (qx < face.w) & (qy < face.h)
    qx, qy = np.where(ok, qx, 0), np.where(ok, qy, 0)
    ok &= face.inside[qy, qx]
    codes = face.code[qy, qx]
    colours = np.zeros((len(pixels), 3), np.float32)
    cover = ok.mean(1)
    for i in range(len(pixels)):
        if ok[i].any():
            v, c = np.unique(codes[i][ok[i]], return_counts=True)
            if rare:
                c = c * np.array([face.weight.get(int(x), 1.0) for x in v]) ** rare
            k = int(v[c.argmax()])
            colours[i] = ((k >> 16) & 255, (k >> 8) & 255, k & 255)
    return colours, cover


def ramp_tone(ramp, rank):
    ramp = np.asarray(ramp, np.float32)
    idx = np.clip(np.floor(rank * len(ramp)), 0, len(ramp) - 1).astype(int)
    return ramp[idx]


# ------------------------------------------------------------------ the item drawn in its donor

class ShieldX5:
    archetype = "shield in an official shield"

    def __init__(self, sprites, entry, key):
        from paperdoll_kit import icon, palette
        self.sprites, self.entry = sprites, entry
        self.key = "item_%d" % entry["id"]
        self.item_id, self.name, self.slot = entry["id"], entry["name"], entry["slot"]
        self.donor = Donor.get(sprites, key)
        self.archetype = "shield in the %s shield (%d/%d)" % (key, self.donor.spec["look"], self.donor.spec["addon"])
        self.face = Face(icon(sprites, entry["id"]))
        self.pal = palette(sprites, entry["id"])
        self.on_top = {0: True, 1: True, 2: True, 3: True}
        self._maps, self._cache = {}, {}

    def regions(self, pic):
        """the donor's shield in a frame: its outline (the dark pixels at its edge), inside it the rim (a ring a
        pixel wide) and the face"""
        solid = pic[..., 3] > 0
        filled = ndimage.binary_fill_holes(solid)
        edge = filled & ~ndimage.binary_erosion(filled, CROSS)
        outline = edge & dark(pic)
        inner = filled & ~outline
        rim = inner & ~ndimage.binary_erosion(inner, CROSS)
        return filled, outline, inner, rim

    def mapping(self, f):
        stand = self.donor.stand[f]
        pic = self.donor.pictures[f]
        inner = self.regions(pic)[2]
        if stand not in self._maps:
            sinner = self.regions(self.donor.pictures[stand])[2]
            self._maps[stand] = (fit(self.face, sinner), sinner) if sinner.sum() >= 8 else (None, sinner)
        (m_at, sinner) = self._maps[stand]
        if f == stand or m_at is None:
            return m_at
        dx, dy = best_shift(sinner, inner, 3)
        moved = roll(sinner, dx, dy)
        iou = (moved & inner).sum() / float(max(1, (moved | inner).sum()))
        if iou >= 0.75:
            return m_at[0], m_at[1] + np.array([dx, dy])
        return fit(self.face, inner) if inner.sum() >= 8 else None

    def back(self, pic):
        """the donor's back or rim in the item's colours, the outline kept: its lighter pixels (the rim seen edge
        on, the highlights) on the ramp of the icon's own rim, the others on the item's main ramp, darker (the
        back of a shield); each pixel's rank in the donor's shading gives its tone"""
        out = pic.copy()
        inner = (pic[..., 3] > 0) & ~dark(pic)
        if not inner.any():
            return out
        l = luma(pic[inner][:, :3].astype(np.float32))
        order = np.argsort(np.argsort(l))
        rank = (order + 0.5) / len(l)
        light = rank >= 0.6
        res = np.zeros((len(l), 3), np.float32)
        res[light] = ramp_tone(self.rim_ramp(), (rank[light] - 0.6) / 0.4 * 0.7 + 0.3)
        res[~light] = ramp_tone(self.back_ramp(), rank[~light] / 0.6)
        out[inner, :3] = np.clip(res, 0, 255).astype(np.uint8)
        return out

    def back_ramp(self):
        """the back of the shield: the official artists draw it as dark wood (the Royal Costume's) or dark plate (the
        Champion's); a dark wood brown with a third of the item's own main colour, so it reads as a shield's back and
        not as a cap of the item's colours"""
        wood = np.array([[34, 22, 16], [52, 34, 24], [70, 47, 32], [88, 60, 40], [104, 72, 48], [120, 84, 56]],
                        np.float32)
        main = np.asarray(self.pal["main"], np.float32) * 0.6
        return wood * 0.65 + main * 0.35

    def rim_ramp(self):
        if not hasattr(self, "_rim_ramp"):
            from paperdoll_kit import ramp_of
            ring = self.face.inside & ~ndimage.binary_erosion(self.face.inside, CROSS, iterations=2)
            self._rim_ramp = ramp_of(self.face.rgb[ring].astype(np.float32))
        return self._rim_ramp

    def front(self, f, pic):
        m_at = self.mapping(f)
        if m_at is None:
            return self.back(pic)
        m, at = m_at
        filled, outline, inner, rim = self.regions(pic)
        out = np.zeros_like(pic)
        out[outline] = pic[outline]
        ys, xs = np.nonzero(inner)
        colours, cover = sample(self.face, m, at, np.stack([xs, ys], 1), rare=RARE)
        dl = luma(pic[ys, xs, :3].astype(np.float32))
        dl = np.where(pic[ys, xs, 3] > 0, dl, np.nan)
        on_rim = rim[ys, xs]
        rim_mean = np.nanmean(dl[on_rim]) if np.isfinite(dl[on_rim]).any() else 128.0
        face_mean = np.nanmean(dl[~on_rim]) if np.isfinite(dl[~on_rim]).any() else 128.0
        rimcol = self.rim_colour()
        res = colours.copy()
        for i in range(len(xs)):
            d = dl[i] if np.isfinite(dl[i]) else (rim_mean if on_rim[i] else face_mean)
            if on_rim[i]:
                base = colours[i] if cover[i] >= 0.25 else rimcol
                # the official rim: its light and shade over the item's rim colour
                k = np.clip(d / max(1.0, rim_mean), 0.55, 1.6)
                res[i] = shade(base, k)
            elif cover[i] >= 0.25:
                k = np.clip(1.0 + 0.2 * (d / max(1.0, face_mean) - 1.0), 0.8, 1.2)
                res[i] = shade(colours[i], k)
            else:
                res[i] = shade(rimcol, np.clip(d / max(1.0, rim_mean), 0.55, 1.6))
        out[ys, xs, :3] = np.clip(res, 0, 255).astype(np.uint8)
        out[ys, xs, 3] = 255
        return out

    def rim_colour(self):
        """the colour of the icon's own rim: the median of the ring of pixels just inside its outline"""
        if not hasattr(self, "_rim"):
            ring = self.face.inside & ~ndimage.binary_erosion(self.face.inside, CROSS)
            self._rim = np.median(self.face.rgb[ring], axis=0).astype(np.float32)
        return self._rim

    def frame(self, f):
        if f not in self._cache:
            pic = self.donor.pictures[f]
            if not (pic[..., 3] > 0).any():
                out = pic.copy()
            elif self.donor.face[f]:
                out = self.front(f, pic)
            else:
                out = self.back(pic)
            self._cache[f] = out
        return self._cache[f]


def shade(rgb, k):
    rgb = np.asarray(rgb, np.float32)
    if k >= 1:
        return rgb + (255 - rgb) * min(1.0, (k - 1) * 0.6)
    return rgb * k


# ------------------------------------------------------------------ the donor an item takes: its icon's shape

def shape_of(picture):
    """round, heater, kite (tall: kite and tower) or None (not a shield's shape: a bone, a mask, a wristguard),
    from the icon's silhouette: how tall, how flat its top, how pointed its bottom, how much of its box it fills"""
    a = np.array(picture.convert("RGBA"))[..., 3] > 0
    a = ndimage.binary_fill_holes(a)
    ys, xs = np.nonzero(a)
    if len(xs) < 40:
        return None, {}
    box = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = box.shape
    widths = box.sum(1).astype(float)
    wmax = widths.max()
    top = widths[:max(1, h // 6)].mean() / wmax
    bottom = widths[-max(1, h // 6):].mean() / wmax
    fill = box.sum() / float(h * w)
    # how near an ellipse in its box
    yy, xx = np.mgrid[0:h, 0:w]
    ell = ((xx + 0.5 - w / 2.0) / (w / 2.0)) ** 2 + ((yy + 0.5 - h / 2.0) / (h / 2.0)) ** 2 <= 1.0
    iou_ell = (ell & box).sum() / float((ell | box).sum())
    feats = dict(h=h, w=w, top=round(top, 2), bottom=round(bottom, 2), fill=round(fill, 2), ell=round(iou_ell, 2))
    tall = h / float(w)
    if fill < 0.66:  # ragged (bones, tusks, spikes, a rainbow's V): its outline is the item, a donor's would hide it
        return None, feats
    if iou_ell >= 0.88 and bottom >= 0.4:  # round, or an upright oval (the dragon shield, the demon shield)
        return "round", feats
    if (top >= 0.6 and bottom >= 0.6) or tall >= 1.55:  # a tower, a narrow kite
        return "kite", feats
    if top >= 0.55 and bottom < 0.6:  # a flat top, a pointed bottom
        return "heater", feats
    if iou_ell >= 0.82:
        return "round", feats
    return "heater", feats


NOT_SHIELDS = ("mask", "wristguard", "shoulder plate", "meat", "of care")


def make_x5(sprites, entry):
    if entry["slot"] != "shield":
        return None
    from paperdoll_carried import off_hand
    from paperdoll_kit import icon
    if off_hand(entry["name"]) or any(w in entry["name"] for w in NOT_SHIELDS):
        return None
    key, _ = shape_of(icon(sprites, entry["id"]))
    if key is None:
        return None
    return ShieldX5(sprites, entry, key)
