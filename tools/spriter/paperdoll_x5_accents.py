# Paper doll x5 "accents": the icon's accent colours on the right parts of the mould.
#
# paperdoll_molds paints a mould by rank: its largest mask channel takes the icon's largest colour group, the
# second the second, and so on. A gold trim, a belt, a gem or a cape then lands wherever the area ranking puts
# it. Here:
#   1. the icon's colours (exactly paperdoll_molds.icon_colours' groups and palette indices) are joined into
#      MATERIALS: the shades of one hue that touch each other (a red plate's lit and shadowed reds, a gold trim's
#      dark and bright golds). The shading of the icon is no part of the item: a dark shade sits on the icon's rim
#      because it is shadow, not because it is a trim, so only materials are placed by where they are.
#   2. each material and each mould channel is described by WHERE it is: its share (of the icon, of the piece),
#      how much of it lies on the rim (just inside the outline), how thin it is (lines, straps, trims, studs), how
#      high it sits (0 top .. 1 bottom; a plume on top, a hem at the bottom).
#   3. the main material keeps the mould's biggest channel (as now); the other materials (accents) are paired with
#      the other channels by a Hungarian assignment on those descriptions. Channels left over take the main
#      material's other shades by area, as paperdoll_molds does (so a one-material item is painted as now).
#   4. an accent that reads as a TRIM (on the icon's rim, in lines, of another hue than the main: the gold of crown
#      armor) and found no channel of its own is drawn by splitting the main channel: its pixels along the
#      piece's openings (neck, hem, sleeve ends, a helmet's face; one pixel inside the dark line) take the trim
#      colour, lifted so it reads as a lit line.
#   5. STEEL: an official outfit's baked grey metal (no mask channel: always grey) is a part too. When it is the
#      mould's main surface and the item has no grey (royal/crown helmet in gold, skull helmet in bone, wood cape
#      in green), it takes the main material (lifted to a template's lightness); when the item has no grey at all
#      it joins the pairing as one more part (the white chest plate of mould 268 on green demon armor).
#
#   mode "trim" (make_x5_trim): the live colours by area, untouched, plus only the trim split (step 4).
#
#   make_x5(sprites, entry) -> layer (.frame(f) 64x64x4, .on_top) or None (not a moulded slot: unchanged)
#   plan(sprites, entry)    -> (mould, colours by channel, trim colour or None, materials) for reports
import numpy as np
from scipy import ndimage
from scipy.optimize import linear_sum_assignment

import paperdoll_molds as M
from outfit_parts import luma
from paperdoll_molds import CHANNELS

TRIM = 5            # the virtual channel of the trim split off the main channel
STEEL = 6           # the virtual channel of the mould's baked grey metal (no mask colour: drawn grey always)
PARTS = (1, 2, 3, 4, STEEL)
STANDING = [(w, False, 0, False) for w in (2, 1, 0, 3)]
_cache = {}


# ------------------------------------------------------------------ the icon

def _lab(rgb):
    return M._lab(np.asarray(rgb, float))


def icon_groups(sprites, item_id, n=4):
    """the icon's colours exactly as paperdoll_molds.icon_colours takes them (same groups, same palette indices,
    the largest first), each with its pixels (mask) and mean colour; and the icon's inner pixels, its rim band
    (just inside the outline) and its top and bottom rows"""
    from paperdoll_kit import clusters, icon
    picture = np.array(icon(sprites, item_id)).astype(np.float32)
    alpha = picture[..., 3] > 0
    inner = alpha & (luma(picture[..., :3]) > 38)  # the outline is not a colour of the item
    if inner.sum() < 8:
        inner = alpha
    ys, xs = np.nonzero(inner)
    pixels = picture[inner][:, :3]
    labels, _ = clusters(pixels, min(n, 4))
    sizes = np.bincount(labels)
    depth = ndimage.distance_transform_cdt(np.pad(alpha, 1), metric="chessboard")[1:-1, 1:-1]
    rim = depth <= 3
    groups = {}
    for group in np.argsort(-sizes):
        if sizes[group] < max(4, len(pixels) * 0.04):
            continue
        tone = pixels[labels == group]
        bright = tone[luma(tone) >= np.percentile(luma(tone), 60)]  # its lit side
        index = M.nearest_colour(bright.mean(0))
        g = groups.setdefault(index, {"index": index, "mask": np.zeros(alpha.shape, bool), "sum": 0, "n": 0})
        g["mask"][ys[labels == group], xs[labels == group]] = True
        g["sum"] = g["sum"] + tone.sum(0)
        g["n"] += len(tone)
    out = list(groups.values())
    if not out:
        out = [{"index": 0, "mask": inner.copy(), "sum": pixels.sum(0), "n": len(pixels)}]
    for g in out:
        g["rgb"] = g["sum"] / g["n"]
    while len(out) < 2:  # as icon_colours: at least two colours
        out.append(dict(out[0]))
    return out[:n], inner, rim, (ys.min(), ys.max() + 1)


# ------------------------------------------------------------------ the mould

def mould_of(entry):
    row = M.load_table().get(str(entry["id"])) if "table" not in _cache else _cache["table"].get(str(entry["id"]))
    if row:
        return (int(row["look"]), tuple(row.get("addons", ())), row["region"]), row
    return M.auto_mould(entry), {}


def outline_rim(sprites, mould, frame, picture):
    """the piece's pixels one step inside the outfit's outline (the full outfit, so a zone cut is no rim)"""
    look, addons, region = mould
    if region == "head":
        full = picture[..., 3] > 0
    else:
        full = M.compose(sprites, look, addons, frame)[0][..., 3] > 0
        full |= picture[..., 3] > 0
    dark = luma(picture[..., :3].astype(np.float32)) < 45
    shell = ~full | (dark & (picture[..., 3] > 0))       # outside, or the dark outline itself
    near = ndimage.binary_dilation(shell, structure=np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]]))
    return near & ~shell


CROSS = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]])


def openings(sprites, mould, frame, picture):
    """the piece's pixels along its openings: where the body shows through (the neck, the hem, a sleeve's end,
    a helmet's face), one step inside the dark line that borders them"""
    from outfit_parts import frame_of
    alpha = picture[..., 3] > 0
    key = ("citizen", frame)
    if key not in _cache:
        _cache[key] = np.array(frame_of(sprites, 128, frame).convert("RGBA"))[..., 3] > 0
    hole = _cache[key] & ~alpha
    dark = alpha & (luma(picture[..., :3].astype(np.float32)) < 45)
    shell = hole | (dark & ndimage.binary_dilation(hole, structure=CROSS))
    return ndimage.binary_dilation(shell, structure=CROSS) & alpha & ~dark & ~shell


def piece(sprites, mould, frame):
    """M.piece, with the baked grey metal (unmasked, unsaturated, lit above the outline) as channel STEEL"""
    picture, channel = M.piece(sprites, mould, frame)
    rgb = picture[..., :3].astype(np.int32)
    steel = (picture[..., 3] > 0) & (channel == 0) & (rgb.max(-1) - rgb.min(-1) < 28) & (luma(rgb) >= 40)
    channel = channel.copy()
    channel[steel] = STEEL
    return picture, channel


def channel_stats(sprites, mould):
    key = ("stats", mould)
    if key in _cache:
        return _cache[key]
    n = {c: 0 for c in PARTS}
    rim = dict(n)
    thin = dict(n)
    total = rim_total = 0
    cy = {}
    for frame in STANDING:
        picture, channel = piece(sprites, mould, frame)
        alpha = picture[..., 3] > 0
        if not alpha.any():
            continue
        r = outline_rim(sprites, mould, frame, picture) & alpha
        total += alpha.sum()
        rim_total += r.sum()
        for c in PARTS:
            s = channel == c
            if not s.any():
                continue
            same = sum(np.roll(s, k, a) for k, a in ((1, 0), (-1, 0), (1, 1), (-1, 1)))[s]
            n[c] += s.sum()
            rim[c] += (s & r).sum()
            thin[c] += (same <= 2).sum()
            if frame[0] == 2:
                ys = np.nonzero(alpha)[0]
                cy[c] = (np.nonzero(s)[0].mean() - ys.min()) / max(1, ys.max() + 1 - ys.min())
    rim_all = max(rim_total / max(total, 1), 1e-3)
    out = []
    for c in PARTS:
        if n[c] < 1:
            continue
        out.append({"channel": c, "n": n[c], "share": n[c] / total, "rim": rim[c] / n[c] / rim_all,
                    "thin": thin[c] / n[c], "cy": cy.get(c, 0.5)})
    out.sort(key=lambda s: -s["n"])
    _cache[key] = out
    return out


# ------------------------------------------------------------------ materials

def _hue_gap(a, b):
    return abs((np.degrees(np.arctan2(a[2], a[1])) - np.degrees(np.arctan2(b[2], b[1])) + 180) % 360 - 180)


def _shades(a, b):
    """can two colours (Lab) be shades of one material? (ok, distance)"""
    ca, cb = np.hypot(a[1], a[2]), np.hypot(b[1], b[2])
    dl = abs(a[0] - b[0])
    if max(a[0], b[0]) > 85 and min(ca, cb) < 30:
        return True, 20 + 0.3 * dl  # a near-white highlight goes with the shade it lights
    if ca > 14 and cb > 14:
        dh = _hue_gap(a, b)
        return dh < 28 and dl < 45, dh + 0.3 * dl
    if ca < 14 and cb < 14:
        return dl < 40, 0.6 * dl  # greys: a steel's lit and shadowed sides
    return False, 0


def materials(groups, inner):
    """the icon's colour groups joined into materials (lists of groups, the largest material first): shades that
    pass _shades and touch; the pair that touches most decides, every pair must be shades (complete link)"""
    n = len(groups)
    labs = [_lab(g["rgb"]) for g in groups]
    grown = [ndimage.binary_dilation(g["mask"], structure=CROSS) for g in groups]
    border = [max(1, (grown[k] & ~g["mask"] & inner).sum()) for k, g in enumerate(groups)]
    touch = np.array([[(grown[a] & groups[b]["mask"]).sum() if a != b else 0 for b in range(n)] for a in range(n)])
    members = [[k] for k in range(n)]
    while len(members) > 1:
        best = None
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                if not all(_shades(labs[x], labs[y])[0] for x in members[i] for y in members[j]):
                    continue
                contact, x, y = max((touch[x, y] / min(border[x], border[y]), x, y)
                                    for x in members[i] for y in members[j])
                if contact < 0.05:
                    continue  # apart on the icon: two parts of one colour family (a red cape, a red gem)
                score = _shades(labs[x], labs[y])[1] - 40 * contact
                if best is None or score < best[0]:
                    best = (score, i, j)
        if best is None:
            break
        _, i, j = best
        members[i] += members.pop(j)
    return [sorted(m) for m in sorted(members, key=lambda m: -sum(groups[k]["n"] for k in m))]


def describe(mask, inner, rim, y0, y1):
    """where a set of icon pixels is: share, rim (1 = as much as the icon), thin, cy"""
    same = sum(np.roll(mask, k, a) for k, a in ((1, 0), (-1, 0), (1, 1), (-1, 1)))[mask]
    ys = np.nonzero(mask)[0]
    return {"n": int(mask.sum()), "share": mask.sum() / inner.sum(),
            "rim": float((mask & rim).sum() / mask.sum() / max((inner & rim).sum() / inner.sum(), 1e-3)),
            "thin": float((same <= 2).mean()), "cy": float((ys.mean() - y0) / max(1, y1 - y0))}


# ------------------------------------------------------------------ pairing

def cost(g, c, share=True):
    """how badly an icon material fits a mould channel (0: alike in share, rim, thinness and height)"""
    share = abs(np.log((g["share"] + 0.03) / (c["share"] + 0.03))) if share else 0.0
    return (share + 1.0 * abs(g["thin"] - c["thin"]) + 0.6 * abs(min(g["rim"], 2.5) - min(c["rim"], 2.5))
            + 1.0 * abs(g["cy"] - c["cy"]))


LIMIT = 2.0    # an accent this unlike every channel is not forced onto one (a gem is no sleeve)
BIG = 0.15     # ... unless it is a good part of the item


def apart(i, j):
    """two palette colours that read as two materials: far apart, of another hue (or a colour against grey)"""
    a, b = _lab(M.palette_rgb()[i]), _lab(M.palette_rgb()[j])
    ca, cb = np.hypot(a[1], a[2]), np.hypot(b[1], b[2])
    de = np.sqrt(((a - b) ** 2).sum())
    if min(ca, cb) < 15:
        return de >= 55 and max(ca, cb) >= 30
    return de >= 55 and _hue_gap(a, b) >= 35


def is_trim(m, main):
    """a material that reads as a trim: on the icon's rim, in lines, a fair share, a colour apart from the main"""
    chroma = np.hypot(*_lab(M.palette_rgb()[m["index"]])[1:])
    return (m["share"] >= 0.1 and chroma >= 30 and m["rim"] >= 1.05 and m["thin"] >= 0.5
            and apart(m["index"], main["index"]))


def icon_materials(sprites, item_id):
    groups, inner, rim, (y0, y1) = icon_groups(sprites, item_id)
    out = []
    for m in materials(groups, inner):
        mask = np.zeros(inner.shape, bool)
        for k in m:
            mask |= groups[k]["mask"]
        d = describe(mask, inner, rim, y0, y1)
        d["shades"] = [groups[k]["index"] for k in m]   # in icon_colours order: the largest first
        d["index"] = d["shades"][0]
        d["first"] = m[0]                               # its rank in icon_colours
        out.append(d)
    return sorted(out, key=lambda d: d["first"]), [g["index"] for g in groups]


def plan(sprites, entry, mode="full"):
    """mode "full": materials placed by where they are, and the trim split; "trim": the colours by area exactly
    as paperdoll_molds paints them, only the trim split added"""
    mould, row = mould_of(entry)
    if mould is None:
        return None
    mats, flat = icon_materials(sprites, entry["id"])
    if row.get("colours"):  # colours set by hand: unchanged
        return mould, None, None, mats
    order = M.channel_order(sprites, mould)
    stats = {c["channel"]: c for c in channel_stats(sprites, mould)}
    steel = stats.pop(STEEL, None)
    chans = order + [c for c in sorted(stats, key=lambda c: -stats[c]["n"]) if c not in order]
    if not chans and (steel is None or mode != "full"):
        return mould, {}, None, mats
    main, accents = mats[0], mats[1:]
    if mode == "trim":
        colours = {c: flat[min(i, len(flat) - 1)] for i, c in enumerate(order)}
        return mould, colours, find_trim(main, accents, colours, stats), mats
    # a mould whose main surface is baked grey steel (a helmet drawn in iron) for an item that is no steel (a
    # golden helmet): the steel is the main surface, the masked channels all take part in the pairing
    main_chroma = np.hypot(*_lab(M.palette_rgb()[main["index"]])[1:])
    greys = sum(m["share"] for m in mats if np.hypot(*_lab(M.palette_rgb()[m["index"]])[1:]) < 15)
    if (mode == "full" and steel is not None and main_chroma >= 25 and greys < 0.2
            and steel["share"] >= max(0.2, max([stats[c]["share"] for c in chans] + [0]))):
        stats[STEEL] = steel
        chans = [STEEL] + chans
    elif (mode == "full" and steel is not None and chans and main_chroma >= 25 and greys < 0.05
          and steel["share"] >= 0.08):
        # an item with no grey at all: the mould's steel parts are a part like the others
        stats[STEEL] = steel
        chans = chans + [STEEL]
    if not chans:
        return mould, {}, None, mats
    colours = {chans[0]: main["index"]}
    rest = [stats[c] for c in chans[1:]]
    placed = set()
    if accents and rest:
        m = np.array([[cost(a, c) for c in rest] for a in accents])
        for i, j in zip(*linear_sum_assignment(m)):
            if m[i, j] < LIMIT or accents[i]["share"] >= BIG:
                colours[rest[j]["channel"]] = accents[i]["index"]
                placed.add(i)
    # the channels left (more channels than materials): each takes the material it is most like (the main one
    # for a second plate, an accent for a strap or a stud), in that material's next shade (as paperdoll_molds
    # gives a second shade to a second channel), else its own colour
    spare = {k: list(m["shades"][1:]) for k, m in enumerate(mats)}
    for c in chans[1:]:
        if c not in colours:
            # (the share does not count here: the main material has its channel already; it is the default)
            k = int(np.argmin([cost(m, stats[c], share=False) - (0.3 if k == 0 else 0) for k, m in enumerate(mats)]))
            colours[c] = spare[k].pop(0) if spare[k] else mats[k]["index"]
    return mould, colours, find_trim(main, accents, colours, stats), mats


def find_trim(main, accents, colours, stats):
    """an accent that is a trim and has no part of its own (or only a sliver of the piece): it goes on the main
    channel's openings"""
    for a in accents:
        own = sum(stats[c]["share"] for c, i in colours.items() if c in stats and i in a["shades"]
                  and i != main["index"])
        if (own < 0.06 or own < a["share"] / 4) and is_trim(a, main):
            return a["index"]
    return None


class Accented(M.Moulded):
    def __init__(self, sprites, mould, colours, trim):
        self.sprites, self.mould = sprites, mould
        self.colours = dict(colours)
        self.trim = trim
        chans = M.channel_order(sprites, mould) or [c["channel"] for c in channel_stats(sprites, mould)]
        self.main = STEEL if STEEL in self.colours else (chans[0] if chans else None)
        if trim is not None:
            self.colours[TRIM] = trim
        self.archetype = "accents %d%s %s" % (mould[0], "+" + "".join(map(str, mould[1])) if mould[1] else "",
                                              mould[2])
        self._frames = {}

    def frame(self, f):
        if f not in self._frames:
            picture, channel = piece(self.sprites, self.mould, f)
            if STEEL not in self.colours:
                channel[channel == STEEL] = 0
            elif (channel == STEEL).any():
                # baked steel is darker than a template's grey: lifted to a template's lightness (its shading
                # kept) so the colour it takes reads as that colour, not as its shadow
                st = channel == STEEL
                picture = picture.copy()
                grey = picture[st, :3].astype(np.float32)
                picture[st, :3] = np.clip(grey * (175.0 / max(luma(grey).mean(), 1.0)), 0, 255).astype(np.uint8)
            if self.trim is not None and self.main is not None:
                rim = openings(self.sprites, self.mould, f, picture)
                main = channel == self.main
                # keep the main surface: only the rim of a body at least 3 px thick is trim
                thick = ndimage.binary_dilation(ndimage.binary_erosion(main), iterations=1)
                channel = channel.copy()
                channel[main & rim & thick] = TRIM
                # a trim is a lit line: its grey lifted so the colour reads (as gold edging is drawn)
                t = channel == TRIM
                picture = picture.copy()
                picture[t, :3] = (picture[t, :3] * 0.45 + 255 * 0.55).astype(np.uint8)
            self._frames[f] = M.paint(picture, channel, self.colours)
        return self._frames[f]


def make_x5_trim(sprites, entry):
    """the live colours (by area) plus the trim split: the safe half of this engine"""
    return make_x5(sprites, entry, "trim")


def make_x5(sprites, entry, mode="full"):
    """the accented mould layer of a worn item, or None (no mould: the live engines draw it)"""
    if entry.get("slot") not in ("head", "body", "legs", "feet"):
        return None
    p = plan(sprites, entry, mode)
    if p is None:
        return None
    mould, colours, trim, _ = p
    if colours is None:
        return None  # hand-set colours: unchanged
    return Accented(sprites, mould, colours, trim)


# the items judged better than live on the review sheets (cur | full | trim-only, $S/pd/x5/accents/*.png)
ADOPT = {3381, 3387, 3388, 3392, 3385, 5741, 3575, 8059, 8052, 37608, 29418, 14087, 820, 9018, 9019, 9221}


def make_x5_adopt(sprites, entry):
    """make_x5 for the ADOPT ids only, None (unchanged) for the rest"""
    return make_x5(sprites, entry) if entry.get("id") in ADOPT else None
