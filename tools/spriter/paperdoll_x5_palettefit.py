# Paper doll x5 "palettefit": the moulds' colours fitted to the icon by TONE RAMPS, not by one lifted mean.
#
# paperdoll_molds.icon_colours takes each k-means group of the icon, the mean of its lit side times 1.25, and the
# nearest palette colour in CIELab. That ignores what the client really draws: the mould's grey template TIMES the
# palette colour. A template's greys run from ~20 to ~240 with a median far below white, so the painted channel is
# much darker than the palette colour, and the 1.25 lift is a guess at that. The k-means also splits one material
# into its dark and lit sides (the shadow of a steel plate became a dark grey channel, a gold trim took 3 groups).
#
# Here:
# 1. the icon's colour GROUPS are materials (outline and a few black lines left out): k-means on chroma (OKLab a, b), groups of the same hue merged (shadow
#    and highlight of one material are one ramp), and a group split in two by lightness only when it is clearly
#    two tones (Otsu, well separated: black cloth with a white trim);
# 2. groups map to the mould's channels by size: the largest channel takes the largest group, each next channel
#    the group with the most area still owed to it (its share of the icon minus what it already covers, a group
#    not yet shown counting 1.5x), so a 5% gold trim gets a small channel, not the second largest;
# 3. for each group, the palette colour is the one whose PAINTED tone distribution (the channels' template greys x
#    the colour, exactly as the client draws) best matches the group's ramp: both sorted dark to light and compared
#    at the same quantiles in OKLCh (lightness, chroma, and hue weighted up where the icon is saturated); a group spread
#    on several channels is fitted on their pooled greys (one colour, the mould's own contrast kept).
#
#   make_x5(sprites, entry)  -> paperdoll_molds.Moulded (engine interface: .frame(f), .on_top), or None
#   fit_colours(sprites, entry, mould) -> {channel: palette index}
#   icon_colours(sprites, item_id, mould) -> palette indices in the mould's channel order (drop-in for molds')
#   icon_groups(sprites, item_id) -> [pixels (N x 3 rgb)], largest first
import numpy as np

import paperdoll_molds as M
from outfit_parts import FRAMES, luma

FIT_FRAMES = FRAMES  # every frame: a channel seen only when walking (a boot's sole, a skirt's back) is painted too
Q = np.linspace(0.08, 0.92, 11)  # the quantiles the two ramps are compared at
W_L = 0.7  # lightness weight
W_C = 2.0  # chroma (saturation) weight (OKLab chroma is ~3x smaller than its lightness range)
W_C_UNDER = 6.0  # chroma weight when the painted colour is duller than the icon
W_HUE = 6.0  # hue weight (the a/b difference across the chroma direction)
W_SAT = 1.5  # extra hue weight where the icon is saturated (a red must stay that red, not turn orange or pink)
BLACK = 26  # pixels (icon or template) darker than this are line work: black whatever the colour, not compared
NEUTRAL = 0.07  # an icon group of OKLab chroma/lightness under this is fitted as a pure grey (fading in to +0.04)
_cache = {}


def oklab(rgb):
    """OKLab x 100 (L 0..100, a/b about -30..30)"""
    a = np.asarray(rgb, float) / 255.0
    a = np.where(a > 0.04045, ((a + 0.055) / 1.055) ** 2.4, a / 12.92)
    m1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566],
                   [0.0883024619, 0.2817188376, 0.6299787005]])
    m2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099],
                   [0.0259040371, 0.7827717662, -0.8086757660]])
    return np.cbrt(a @ m1.T) @ m2.T * 100


# ------------------------------------------------------------------ the icon's colour groups (materials)

def _kmeans(points, k, rounds=15):
    k = min(k, len(points))
    centres = [points[np.argmax(np.hypot(points[:, 0], points[:, 1]))]]
    while len(centres) < k:
        d = np.min([((points - c) ** 2).sum(1) for c in centres], axis=0)
        centres.append(points[int(np.argmax(d))])
    centres = np.array(centres)
    for _ in range(rounds):
        labels = np.argmin(((points[:, None, :] - centres[None]) ** 2).sum(-1), 1)
        for j in range(k):
            if (labels == j).any():
                centres[j] = points[labels == j].mean(0)
    return labels


def _icon_pixels(sprites, item_id):
    """the icon's pixels without its outline (dark pixels on the silhouette's edge) and black line work"""
    from paperdoll_kit import icon
    from scipy import ndimage
    picture = np.array(icon(sprites, item_id)).astype(np.float32)
    solid = picture[..., 3] > 0
    edge = solid & ~ndimage.binary_erosion(solid, structure=np.ones((3, 3)))
    y = luma(picture[..., :3])
    keep = solid & ~(edge & (y < 64))
    if (keep & (y <= BLACK)).sum() < 0.15 * keep.sum():  # a few black lines; a black cloth stays
        keep &= y > BLACK
    if keep.sum() < 8:
        keep = solid
    return picture[keep][:, :3]


def _hue_gap(a, b):
    return abs((np.degrees(np.arctan2(a[1], a[0]) - np.arctan2(b[1], b[0])) + 180) % 360 - 180)


def _same_material(la, lb):
    ca, cb = np.median(la[:, 1:], 0), np.median(lb[:, 1:], 0)
    sa, sb = np.hypot(*ca), np.hypot(*cb)
    if max(sa, sb) < 4.0:  # both near grey
        return True
    if min(sa, sb) < 1.8:  # a grey and a colour
        return False
    return _hue_gap(ca, cb) < 22 and max(sa, sb) < 2.6 * min(sa, sb)


def _otsu_split(L):
    """a split of lightness values into two tones when they clearly are two (threshold) or None"""
    if len(L) < 24:
        return None
    v = np.sort(L)
    total = v.var() * len(v)
    if total <= 0:
        return None
    best = None
    for i in range(max(4, len(v) // 7), len(v) - max(4, len(v) // 7)):
        lo, hi = v[:i], v[i:]
        between = len(lo) * len(hi) / len(v) * (hi.mean() - lo.mean()) ** 2
        if best is None or between > best[0]:
            best = (between, (v[i - 1] + v[i]) / 2, hi.mean() - lo.mean())
    between, threshold, gap = best
    return threshold if between / total > 0.86 and gap > 28 else None


def icon_groups(sprites, item_id, n=4):
    """the icon's colour groups (pixels, rgb), the largest first; each group is one material's whole ramp"""
    key = ("groups", item_id, n)
    if key in _cache:
        return _cache[key]
    pixels = _icon_pixels(sprites, item_id)
    lab = oklab(pixels)
    points = np.stack([lab[:, 1], lab[:, 2], lab[:, 0] * 0.08], 1)
    labels = _kmeans(points, n + 1)
    groups = [np.flatnonzero(labels == j) for j in range(labels.max() + 1)]
    groups = [g for g in groups if len(g)]
    merged = True
    while merged and len(groups) > 1:
        merged = False
        best = None
        for a in range(len(groups)):
            for b in range(a + 1, len(groups)):
                if _same_material(lab[groups[a]], lab[groups[b]]):
                    d = np.hypot(*(np.median(lab[groups[a]][:, 1:], 0) - np.median(lab[groups[b]][:, 1:], 0)))
                    if best is None or d < best[0]:
                        best = (d, a, b)
        if best is not None:
            _, a, b = best
            groups[a] = np.concatenate([groups[a], groups[b]])
            del groups[b]
            merged = True
    split = []
    for g in groups:
        t = _otsu_split(lab[g, 0])
        split += [g] if t is None else [g[lab[g, 0] <= t], g[lab[g, 0] > t]]
    split.sort(key=len, reverse=True)
    floor = max(4, len(pixels) * 0.04)
    out = [pixels[g] for g in split if len(g) >= floor][:n] or [pixels]
    _cache[key] = out
    return out


def ramp(pixels, q=Q):
    """OKLab of the pixels at quantiles q of their lightness (dark to light)"""
    lab = oklab(pixels)
    lab = lab[np.argsort(lab[:, 0], kind="stable")]
    pos = q * (len(lab) - 1)
    lo, hi = np.floor(pos).astype(int), np.ceil(pos).astype(int)
    t = (pos - lo)[:, None]
    return lab[lo] * (1 - t) + lab[hi] * t


# ------------------------------------------------------------------ the mould's channels

def channel_greys(sprites, mould):
    """{channel: template greys (the fit frames pooled)} and the channels, largest first"""
    key = ("greys", mould)
    if key in _cache:
        return _cache[key]
    greys = {c: [] for c in M.CHANNELS}
    for f in FIT_FRAMES:
        picture, channel = M.piece(sprites, mould, f)
        for c in M.CHANNELS:
            sel = channel == c
            if sel.any():
                greys[c].append(luma(picture[sel][:, :3].astype(float)))
    greys = {c: np.concatenate(v) for c, v in greys.items() if v}
    order = sorted(greys, key=lambda c: -len(greys[c]))
    _cache[key] = (greys, order)
    return greys, order


def ramp_costs(greys, group):
    """the distance of every palette colour, painted on these greys, to the group's ramp: array 133"""
    g = np.asarray(greys, float)
    if (g >= BLACK).sum() >= 6:
        g = g[g >= BLACK]
    levels = np.quantile(g, Q)
    painted = oklab(levels[None, :, None] * M.palette_rgb()[:, None, :] / 255.0)  # 133 x Q x 3
    target = ramp(group)  # Q x 3
    chroma = np.hypot(target[:, 1], target[:, 2])
    # one hue for the whole ramp: an icon's lights drift to yellow and its shades to red, a painted channel has one
    # hue; the body colour is the chroma-weighted median hue of the group's darker three quarters (not its highlights)
    lab = oklab(group)
    body = lab[lab[:, 0] <= np.quantile(lab[:, 0], 0.75)]
    w = np.hypot(body[:, 1], body[:, 2]) ** 2
    if w.sum() > 0:
        mean = np.arctan2((w * body[:, 2]).sum(), (w * body[:, 1]).sum())
        off = (np.arctan2(body[:, 2], body[:, 1]) - mean + np.pi) % (2 * np.pi) - np.pi
        order = np.argsort(off)
        k = np.searchsorted(np.cumsum(w[order]), w.sum() / 2)
        hue = mean + off[order][min(k, len(order) - 1)]  # the chroma-weighted MEDIAN hue (a red with an orange
        target[:, 1], target[:, 2] = chroma * np.cos(hue), chroma * np.sin(hue)  # glow stays red)
    # an icon's steel is a grey with a faint tint; painted, a tint reads as a colour (khaki, olive): greys stay grey
    saturation = np.median(chroma) / max(np.median(target[:, 0]), 1.0)  # chroma for its lightness (dark brown is
    target[:, 1:] *= np.clip((saturation - NEUTRAL) / 0.04, 0, 1)          # low chroma but no grey)
    chroma = np.hypot(target[:, 1], target[:, 2])
    wh = W_HUE * (1.0 + W_SAT * np.clip(chroma / 12.0, 0, 1))
    d = painted - target[None]
    dc = np.hypot(painted[..., 1], painted[..., 2]) - chroma[None]
    dh = np.maximum(d[..., 1] ** 2 + d[..., 2] ** 2 - dc ** 2, 0)  # the hue part of the a/b difference
    wc = np.where(dc < 0, W_C_UNDER, W_C)  # a washed-out colour loses the item's identity sooner than a vivid one
    return (W_L * d[..., 0] ** 2 + wc * dc ** 2 + wh[None] * dh).mean(1)


def assign(greys, order, groups):
    """{channel: group index}: largest channel to largest group, then by the area still owed to each group"""
    sizes = np.array([len(g) for g in groups], float)
    share = sizes / sizes.sum()
    total = sum(len(greys[c]) for c in order)
    covered = np.zeros(len(groups))
    out = {}
    for c in order:
        n = len(greys[c])
        if n < 8 and out:  # a speck of a channel: the group that suits its tones
            out[c] = int(np.argmin([ramp_costs(greys[c], g).min() for g in groups]))
            continue
        owed = share * total - covered
        owed = np.where(covered == 0, owed * 1.5, owed)
        k = int(np.argmax(owed)) if out else 0
        out[c] = k
        covered[k] += n
    return out


def fit_colours(sprites, entry, mould, n=4):
    """{channel: palette index}: each channel painted to match its icon group's ramp"""
    greys, order = channel_greys(sprites, mould)
    if not order:
        return {}
    groups = icon_groups(sprites, entry["id"], n)
    which = assign(greys, order, groups)
    colours = {}
    for k, group in enumerate(groups):
        chans = [c for c in order if which[c] == k]
        if chans:
            index = int(np.argmin(ramp_costs(np.concatenate([greys[c] for c in chans]), group)))
            colours.update({c: index for c in chans})
    return colours


def mould_of(entry, table=None):
    table = M.load_table() if table is None else table
    row = table.get(str(entry["id"]))
    if row:
        return (int(row["look"]), tuple(row.get("addons", ())), row["region"]), row
    return M.auto_mould(entry), {}


def make_x5(sprites, entry):
    """engine: the item's mould (as paperdoll_molds.make_mould) painted in ramp-fitted colours, or None"""
    if entry.get("slot") not in ("head", "body", "legs", "feet"):
        return None
    mould, row = mould_of(entry)
    if mould is None:
        return None
    if row.get("colours"):  # colours set by hand stay
        return M.Moulded(sprites, mould, row["colours"], row.get("channels"))
    colours = fit_colours(sprites, entry, mould)
    if not colours:  # a mould with no colourable channel (its colours are baked): as it is
        return M.make_mould(sprites, entry)
    _, order = channel_greys(sprites, mould)
    layer = M.Moulded(sprites, mould, [colours[c] for c in order], order)
    layer.archetype += " palettefit"
    return layer


def icon_colours(sprites, item_id, mould=None, n=4):
    """a drop-in for paperdoll_molds.icon_colours: palette indices in the mould's channel order (largest first)"""
    if mould is None:
        return M.icon_colours(sprites, item_id, n)
    colours = fit_colours(sprites, {"id": item_id}, mould, n)
    _, order = channel_greys(sprites, mould)
    return [colours[c] for c in order] or M.icon_colours(sprites, item_id, n)
