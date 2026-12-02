# Paper doll x5 "partmix": a body armour composed from parts of DIFFERENT official outfits.
#
# Every official outfit is drawn on the Citizen's skeleton (tibia-body.json: its joints in all 72 frames), so a
# donor's torso can be cut into sub-parts by the bones its pixels lie on, frame by frame:
#   chest     the torso and the arms (sleeves, bracers) of donor A
#   pauldrons a disc around each shoulder joint, from donor B (wide shoulders in the icon -> big pauldrons)
#   skirt     the tassets / skirt below the waist, from donor C (a skirt in the icon)
#   cape      a cape addon, from donor E (a cape in the icon): drawn behind the body going S and E, over it N and W
#   belt      a band at the waist, from donor D
# and the parts are composited in the order the way calls for (the far shoulder's pauldron under the chest, the
# near one over it), each painted as the client paints outfits (grey template x palette colour per mask channel,
# paperdoll_molds.paint) in colours read from the region of the icon the part sits in (the chest's colour from
# the icon's middle, the pauldrons' from its upper corners, the belt's from the waist row, the skirt's from the
# bottom, the cape's from what shows at the sides).
#
#   make_x5(sprites, entry) -> PartMix (.frame(f) -> 64x64x4, .on_top) or None (not a body item)
#   recipe(sprites, entry) -> the chosen donors and colours (dict)
import json
import os

import numpy as np
from scipy import ndimage

import paperdoll_molds as M
from outfit_parts import BODY, FEET, FRAMES, HEAD, LEGS, frame_of, grown, luma

HERE = os.path.dirname(os.path.abspath(__file__))
BODY_JSON = os.path.join(HERE, "tibia-body.json")
_cache = {}

# ------------------------------------------------------------------ the donors of each part
# chest donors: (look, addons, style, tags). style says which icons they suit; the base outfit only (addons are
# capes and helmets, taken by their own parts)
CHESTS = [
    (134, (), "plate"), (970, (), "plate"), (131, (), "plate"), (1713, (), "plate"), (633, (), "plate"),
    (268, (), "plate"), (1210, (), "golden"), (1288, (), "scale"), (1444, (), "scale"), (1618, (), "scale"),
    (129, (), "leather"), (972, (), "leather"), (1575, (), "leather"), (1809, (), "leather"),
    (974, (), "cloth"), (151, (), "cloth"), (132, (), "cloth"), (1449, (), "cloth"), (966, (), "cloth"),
    (1460, (), "coat"), (1612, (), "coat"), (1243, (), "coat"),
    (251, (), "fur"),
]
# pauldron donors: (look, addons, size 1 small .. 3 huge)
PAULDRONS = [
    (134, (), 2), (970, (), 2), (131, (), 1), (633, (), 3), (268, (), 3), (335, (), 3), (1210, (), 2),
    (1288, (), 2), (1713, (), 2), (1722, (), 2), (1444, (), 2),
]
# skirt donors: (look, addons, how far down the thigh the skirt reaches 0..1)
SKIRTS = [(134, (), 0.45), (251, (), 0.6), (146, (), 0.7), (1243, (), 0.8), (1210, (), 0.45), (633, (), 0.45),
          (131, (), 0.45), (1288, (), 0.5), (130, (), 0.9)]
# cape donors: an addon that is a cape (look, addon)
CAPES = [(1292, 1)]  # (289, 1) the Demon Hunter's cape brings its hood around the neck
# belt donors
BELTS = [(129, ()), (152, ()), (146, ()), (1575, ()), (134, ()), (151, ())]


# ------------------------------------------------------------------ the skeleton

def joints(frame):
    if "joints" not in _cache:
        data = json.load(open(BODY_JSON))
        _cache["joints"] = {tuple(f["frame"]): {k: np.array(v, float) for k, v in f["joints"].items()}
                            for f in data["frames"]}
    return _cache["joints"][tuple(frame)]


BONES = [("spine", "neck", "pelvis"), ("clav_l", "neck", "l_shoulder"), ("clav_r", "neck", "r_shoulder"),
         ("uarm_l", "l_shoulder", "l_elbow"), ("uarm_r", "r_shoulder", "r_elbow"),
         ("farm_l", "l_elbow", "l_wrist"), ("farm_r", "r_elbow", "r_wrist"),
         ("hip_l", "pelvis", "l_hip"), ("hip_r", "pelvis", "r_hip"),
         ("thigh_l", "l_hip", "l_knee"), ("thigh_r", "r_hip", "r_knee"),
         ("shin_l", "l_knee", "l_ankle"), ("shin_r", "r_knee", "r_ankle"), ("neckup", "neck", "head")]


def bone_map(frame):
    """per pixel: index of the nearest bone (BONES), the parameter t along it and the distance to it"""
    key = ("bones", frame)
    if key not in _cache:
        j = joints(frame)
        gx, gy = np.meshgrid(np.arange(64) + 0.5, np.arange(64) + 0.5)
        best = np.full((64, 64), 1e9)
        index = np.zeros((64, 64), int)
        tmap = np.zeros((64, 64))
        for i, (_, a, b) in enumerate(BONES):
            pa, pb = j[a], j[b]
            ab = pb - pa
            t = np.clip(((gx - pa[0]) * ab[0] + (gy - pa[1]) * ab[1]) / max(1e-6, ab @ ab), 0, 1)
            d = np.hypot(gx - pa[0] - t * ab[0], gy - pa[1] - t * ab[1])
            sel = d < best
            best[sel], index[sel], tmap[sel] = d[sel], i, t[sel]
        _cache[key] = index, tmap, best
    return _cache[key]


def citizen(frame):
    key = ("citizen", frame)
    if key not in _cache:
        _cache[key] = np.array(frame_of(_cache["sprites"], 128, frame).convert("RGBA"))[..., 3] > 0
    return _cache[key]


def segments(frame, skirt_reach=0.5):
    """the sub-part every pixel of the frame belongs to: dict name -> bool mask (64x64)"""
    key = ("seg", frame, skirt_reach)
    if key in _cache:
        return _cache[key]
    index, t, d = bone_map(frame)
    j = joints(frame)
    name = np.array([b[0] for b in BONES])[index]
    gx, gy = np.meshgrid(np.arange(64) + 0.5, np.arange(64) + 0.5)
    out = {}
    for side in "lr":
        sh = j[side + "_shoulder"]
        # the pauldron's centre is a little out along the upper arm: it caps the shoulder
        c = sh + 0.2 * (j[side + "_elbow"] - sh)
        disc = np.hypot(gx - c[0], gy - c[1]) <= 4.6
        near = np.isin(name, ["clav_" + side, "uarm_" + side]) | ((name == "spine") & (t < 0.25))
        out["pauld_" + side] = disc & near
    out["belt"] = (name == "spine") & (t >= 0.74) | np.isin(name, ["hip_l", "hip_r"]) & (t < 0.35)
    out["skirt"] = (np.isin(name, ["thigh_l", "thigh_r"]) & (t <= skirt_reach)) | np.isin(name, ["hip_l", "hip_r"])
    out["head"] = name == "neckup"
    _cache[key] = out
    return out


# ------------------------------------------------------------------ a donor's pixels

def donor(sprites, look, addons, frame, only_addon=None):
    """an official outfit (or one of its addons alone) without the skin and what it holds: picture, channel"""
    key = ("donor", look, addons, frame, only_addon)
    if key in _cache:
        return _cache[key]
    if only_addon:
        p = np.array(frame_of(sprites, look, frame, addon=only_addon).convert("RGBA"))
        from outfit_parts import mask_labels
        c = mask_labels(frame_of(sprites, look, frame, addon=only_addon, layer=1))
    else:
        p, c = M.compose(sprites, look, addons, frame)
    keep = (p[..., 3] > 0) & ~M.skin(sprites, p, c)
    near = grown(citizen(frame), 4)
    pieces, count = ndimage.label(keep, structure=np.ones((3, 3)))
    for k in range(1, count + 1):
        part = pieces == k
        if (part & near).sum() < 0.7 * part.sum() or part.sum() <= 2:
            keep &= ~part
    keep &= near
    p, c = p.copy(), c.copy()
    p[~keep] = 0
    c[~keep] = 0
    _cache[key] = (p, c)
    return p, c


def zones(sprites, frame):
    return M.zones(sprites, frame)


def chest_part(sprites, look, addons, frame):
    """donor A's torso and arms: the Citizen's shirt zone of its base outfit (paperdoll_molds 'body' mould)"""
    key = ("chest", look, addons, frame)
    if key not in _cache:
        p, c = M.piece(sprites, (look, tuple(addons), "body"), frame)
        _cache[key] = p, c
    return _cache[key]


def part(sprites, look, addons, frame, name, skirt_reach=0.5):
    """one sub-part of a donor in a frame: picture, channel, and where the donor had pixels around it (to tell
    a cut edge from the donor's own outline)"""
    key = ("part", look, addons, frame, name, skirt_reach)
    if key in _cache:
        return _cache[key]
    p, c = donor(sprites, look, addons, frame)
    z = zones(sprites, frame)
    seg = segments(frame, skirt_reach)
    figure = citizen(frame)
    index, t, _ = bone_map(frame)
    names = np.array([b[0] for b in BONES])[index]
    if name.startswith("pauld"):
        side = name[-1]
        sel = seg[name].copy()
        # what overhangs the Citizen's figure around that shoulder (big pauldrons reach far out)
        overhang = ~figure & np.isin(names, ["clav_" + side, "uarm_" + side]) & (t < 0.55)
        sel |= overhang & grown(seg[name], 3)
        sel &= z != HEAD
    elif name == "belt":
        sel = seg["belt"] & (z == BODY)
    elif name == "skirt":
        sel = seg["skirt"] & ((z == LEGS) | (z == BODY)) & ~seg["belt"]
    else:
        raise ValueError(name)
    sel &= p[..., 3] > 0
    # drop crumbs: only pieces of 3 pixels or more
    pieces, count = ndimage.label(sel, structure=np.ones((3, 3)))
    for k in range(1, count + 1):
        if (pieces == k).sum() < 3:
            sel &= pieces != k
    pp, cc = p.copy(), c.copy()
    pp[~sel] = 0
    cc[~sel] = 0
    _cache[key] = (pp, cc, p[..., 3] > 0)
    return _cache[key]


def cape_part(sprites, look, addon, frame):
    key = ("cape", look, addon, frame)
    if key not in _cache:
        p, c = donor(sprites, look, (), frame, only_addon=addon) if addon else donor(sprites, look, (), frame)
        z = zones(sprites, frame)
        sel = (p[..., 3] > 0) & (z != HEAD) & (z != FEET)
        p, c = p.copy(), c.copy()
        p[~sel] = 0
        c[~sel] = 0
        _cache[key] = p, c
    return _cache[key]


DARK = np.array([24, 20, 18], np.uint8)


def cut_outline(picture, had):
    """the pixels just outside a part where its donor went on (a cut, not the donor's own outline)"""
    solid = picture[..., 3] > 0
    ring = grown(solid, 1) & ~solid
    # 4-neighbours only, so the line is one pixel and not a blob
    four = np.zeros_like(solid)
    four[1:, :] |= solid[:-1, :]
    four[:-1, :] |= solid[1:, :]
    four[:, 1:] |= solid[:, :-1]
    four[:, :-1] |= solid[:, 1:]
    return ring & four & had


def paste(out, picture, under=False, outline=None):
    """a painted part over (or under) what is drawn; outline: pixels to draw dark (a cut edge)"""
    solid = picture[..., 3] > 0
    if under:
        solid &= out[..., 3] == 0
    out[solid] = picture[solid]
    if outline is not None:
        o = outline & ~solid
        if under:
            o &= out[..., 3] == 0
        out[o, :3] = DARK
        out[o, 3] = 255
    return out


# ------------------------------------------------------------------ the icon: shape and colours by region

def icon_regions(sprites, item_id):
    """the icon's shape (shoulders, waist, hem widths) and its colour in each region a part sits in"""
    from paperdoll_kit import clusters, icon
    a = np.array(icon(sprites, item_id)).astype(np.float32)
    alpha = a[..., 3] > 0
    ys, xs = np.nonzero(alpha)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    h, w = y1 - y0, x1 - x0
    widths = alpha[y0:y1, x0:x1].sum(1).astype(float)
    rows = lambda v0, v1: widths[int(v0 * h):max(int(v0 * h) + 1, int(v1 * h))]  # noqa: E731
    shape = {"top": float(rows(0.08, 0.4).max()), "mid": float(np.median(rows(0.4, 0.6))),
             "waist": float(np.median(rows(0.6, 0.72))), "hem": float(rows(0.78, 0.97).max()),
             "height": float(h), "width": float(w)}
    gy, gx = np.mgrid[0:32, 0:32]
    u, v = (gx + 0.5 - x0) / w, (gy + 0.5 - y0) / h
    lit = alpha & (luma(a[..., :3]) > 38)
    boxes = {"chest": (u > 0.3) & (u < 0.7) & (v > 0.22) & (v < 0.58),
             "pauld": ((u < 0.3) | (u > 0.7)) & (v < 0.38),
             "belt": (u > 0.28) & (u < 0.72) & (v > 0.58) & (v < 0.74),
             "skirt": (u > 0.2) & (u < 0.8) & (v > 0.76),
             "cape": ((u < 0.2) | (u > 0.8)) & (v > 0.5)}
    pixels = a[lit][:, :3]
    labels, _ = clusters(pixels, min(4, max(1, len(pixels) // 8)))
    lab = np.full((32, 32), -1)
    lab[lit] = labels
    groups, tones = {}, {}
    for g in range(labels.max() + 1):
        tone = pixels[labels == g]
        lo, hi = np.percentile(luma(tone), 35), np.percentile(luma(tone), 85)
        body_tone = tone[(luma(tone) >= lo) & (luma(tone) <= hi)]  # its body colour, not the gloss
        groups[g] = M.nearest_colour((body_tone if len(body_tone) else tone).mean(0))
        tones[groups[g]] = (body_tone if len(body_tone) else tone).mean(0).tolist()
    colour = {}
    share = {}
    for name, box in boxes.items():
        inside = lab[box & lit]
        if len(inside) < 3:
            continue
        counts = np.bincount(inside, minlength=labels.max() + 1)
        colour[name] = groups[int(np.argmax(counts))]
        share[name] = float(counts.max() / max(1, len(inside)))
    sizes = np.bincount(labels)
    order = [groups[g] for g in np.argsort(-sizes)]
    # a cape: both sides of the icon, from the chest's height down to the hem, of one colour that is neither the
    # chest's nor the shoulders' (the paladin armour's red cape behind its plate)
    inside = boxes["chest"] & lit
    shape["chest_luma"] = float(luma(a[inside][:, :3]).mean()) if inside.any() else 128.0
    shape["cape_sides"] = 0.0
    if "cape" in colour and colour["cape"] not in (colour.get("chest"), colour.get("pauld")):
        g = [k for k, v in groups.items() if v == colour["cape"]]
        rows = (v > 0.4) & (v < 0.95)
        cover = []
        for side in ((u < 0.22), (u > 0.78)):
            hit = (np.isin(lab, g) & side & rows).any(1)
            span = (rows & side).any(1)
            cover.append(hit[span].mean() if span.any() else 0.0)
        shape["cape_sides"] = float(min(cover))
    shape["tones"] = tones
    return shape, colour, order


def template_luma(sprites, look, addons):
    """how light a donor's coloured template is (mean grey of its masked torso pixels, standing south)"""
    key = ("tl", look, addons)
    if key not in _cache:
        _cache["sprites"] = sprites
        p, c = chest_part(sprites, look, addons, (2, False, 0, False))
        sel = (p[..., 3] > 0) & (luma(p[..., :3].astype(np.float32)) >= 45)
        _cache[key] = float(luma(p[sel][:, :3].astype(np.float32)).mean()) if sel.any() else 128.0
    return _cache[key]


def _pick(pool, item_id, avoid, key=lambda r: r[0]):
    pool = [r for r in pool if key(r) not in avoid] or pool
    return pool[item_id % len(pool)]


def recipe(sprites, entry):
    """the donors of each part and their colours, from the icon's shape and colours and the item's kind"""
    iid = entry["id"]
    shape, colour, order = icon_regions(sprites, iid)
    kind = M.kind_of(entry)
    name = entry["name"].lower()
    style = {"plate": "plate", "golden": "golden", "scale": "scale", "leather": "leather", "cloth": "cloth",
             "coat": "coat", "fur": "fur", "cape": "plate"}.get(kind, "plate")
    chests = [r for r in CHESTS if r[2] == style] or [r for r in CHESTS if r[2] == "plate"]
    # the two whose template is as light as the icon's chest (a light steel on a light grey, a dark one on dark)
    want = float(luma(np.array(M.palette_rgb()[colour.get("chest", order[0])])))
    chests = sorted(chests, key=lambda r: abs(template_luma(sprites, r[0], r[1]) * want / 255.0
                                              - shape["chest_luma"]))[:2]
    chest = _pick(chests, iid, ())
    used = {chest[0]}
    shoulders = shape["top"] / max(1.0, shape["mid"])
    out = {"chest": chest[:2], "shape": shape, "icon_colours": colour, "order": order}
    if shoulders >= 1.12 and style in ("plate", "scale", "golden"):
        size = 3 if shoulders >= 1.35 else 2
        pool = [r for r in PAULDRONS if r[2] == size]
        out["pauld"] = _pick(pool, iid // 3, used)[:2]
        used.add(out["pauld"][0])
    cape = M._has(name, "cape", "cloak", "mantle") or shape["cape_sides"] >= 0.6
    if cape:
        out["cape"] = _pick(CAPES, iid, used)
        used.add(out["cape"][0])
    flare = shape["hem"] / max(1.0, shape["waist"])
    if flare >= 1.08 or M._has(name, "kilt", "skirt", "tasset"):
        reach = 0.45 if flare < 1.3 else 0.7
        pool = sorted(SKIRTS, key=lambda r: abs(r[2] - reach))[:4]
        out["skirt"] = _pick(pool, iid, used)
        used.add(out["skirt"][0])
    if "belt" in colour and colour["belt"] != colour.get("chest"):
        out["belt"] = _pick(BELTS, iid, used)
        used.add(out["belt"][0])
    return out


def _channel_colours(channels, first, order):
    """a part's channels (largest first) -> palette indices: its region's colour first, then the icon's others"""
    rest = [c for c in order if c != first] or [first]
    out = {}
    for i, ch in enumerate(channels):
        out[ch] = first if i == 0 else rest[min(i - 1, len(rest) - 1)]
    return out


def _channels_of(channel_frames):
    counts = {c: 0 for c in (HEAD, BODY, LEGS, FEET)}
    for c in channel_frames:
        for k in counts:
            counts[k] += int((c == k).sum())
    return [k for n, k in sorted(((n, k) for k, n in counts.items()), reverse=True) if n >= 3] or [BODY]


def fit_colour(grey, target):
    """the palette index that, on a template of mean brightness `grey`, comes out nearest the icon's tone"""
    painted = M.palette_rgb() * (grey / 255.0)
    d = ((M._lab(painted) - M._lab(np.asarray(target, float))) ** 2).sum(-1)
    return int(np.argmin(d))


def _greys(pictures, channels):
    """the mean grey of each channel of a part's template (its baked tones counted in its main channel)"""
    out = {}
    for ch in channels:
        values = []
        for p, c in pictures:
            rgb = p[..., :3].astype(np.float32)
            sel = (p[..., 3] > 0) & (c == ch)
            if ch == channels[0]:
                baked = (p[..., 3] > 0) & (c == 0) & (luma(rgb) >= 45)
                values.extend(np.clip(luma(rgb[baked]) * 1.15, 0, 255).tolist())
            values.extend(luma(rgb[sel]).tolist())
        out[ch] = float(np.mean(values)) if values else 180.0
    return out


def paint_part(picture, channel, colours):
    """the client's colouring, and the donor's baked colours (its gold, its leather) made a grey of the same
    brightness in the part's main channel: every part in the item's colours, only the outline and the darkest
    shading kept as drawn"""
    picture, channel = picture.copy(), channel.copy()
    if colours:
        main = next(iter(colours))
        rgb = picture[..., :3].astype(np.float32)
        baked = (picture[..., 3] > 0) & (channel == 0) & (luma(rgb) >= 45)
        grey = np.clip(luma(rgb) * 1.15, 0, 255)
        picture[baked, :3] = grey[baked, None].astype(np.uint8)
        channel[baked] = main
    return M.paint(picture, channel, colours)


class PartMix:
    """a body armour composed of parts of several official outfits (.frame(f) -> 64x64x4)"""
    on_top = {0: True, 1: True, 2: True, 3: True}

    def __init__(self, sprites, entry, rec=None):
        _cache["sprites"] = sprites
        self.sprites, self.entry = sprites, entry
        self.rec = rec or recipe(sprites, entry)
        r, col, order = self.rec, self.rec["icon_colours"], self.rec["order"]
        main = col.get("chest", order[0])
        probe = [(2, False, 0, False), (1, False, 0, False), (0, False, 0, False)]
        self.paint = {}
        look, ad = r["chest"]
        self.paint["chest"] = _channel_colours(_channels_of([chest_part(sprites, look, ad, f)[1] for f in probe]),
                                               main, order)
        if "pauld" in r:
            look, ad = r["pauld"]
            ch = _channels_of([part(sprites, look, ad, f, "pauld_" + s)[1] for f in probe for s in "lr"])
            self.paint["pauld"] = _channel_colours(ch, col.get("pauld", main), order)
        if "skirt" in r:
            look, ad, reach = r["skirt"]
            ch = _channels_of([part(sprites, look, ad, f, "skirt", reach)[1] for f in probe])
            self.paint["skirt"] = _channel_colours(ch, col.get("skirt", main), order)
        if "belt" in r:
            look, ad = r["belt"]
            ch = _channels_of([part(sprites, look, ad, f, "belt")[1] for f in probe])
            self.paint["belt"] = _channel_colours(ch, col.get("belt", main), order)
        if "cape" in r:
            look, addon = r["cape"]
            ch = _channels_of([cape_part(sprites, look, addon, f)[1] for f in probe])
            first = col.get("cape") if col.get("cape") not in (None, main) else ([c for c in order if c != main]
                                                                                    or [main])[0]
            self.paint["cape"] = _channel_colours(ch, first, order)
        # each channel's colour made to come out as the icon's tone on that part's own template
        tones = {int(k): v for k, v in r["shape"]["tones"].items()}
        for what, pics in self._probes(probe).items():
            chans = list(self.paint[what])
            greys = _greys(pics, chans)
            self.paint[what] = {ch: fit_colour(greys[ch], tones[i]) if i in tones else i
                                for ch, i in self.paint[what].items()}
        parts = [k for k in ("chest", "pauld", "skirt", "belt", "cape") if k in r]
        self.archetype = "partmix " + " ".join("%s:%s" % (k, r[k][0]) for k in parts)
        self._frames = {}

    def _probes(self, probe):
        sp, r, out = self.sprites, self.rec, {}
        out["chest"] = [chest_part(sp, r["chest"][0], r["chest"][1], f) for f in probe]
        if "pauld" in r:
            out["pauld"] = [part(sp, r["pauld"][0], r["pauld"][1], f, "pauld_" + s)[:2] for f in probe for s in "lr"]
        if "skirt" in r:
            out["skirt"] = [part(sp, r["skirt"][0], r["skirt"][1], f, "skirt", r["skirt"][2])[:2] for f in probe]
        if "belt" in r:
            out["belt"] = [part(sp, r["belt"][0], r["belt"][1], f, "belt")[:2] for f in probe]
        if "cape" in r:
            out["cape"] = [cape_part(sp, r["cape"][0], r["cape"][1], f) for f in probe]
        return out

    def _painted(self, what, picture, channel):
        return paint_part(picture, channel, self.paint[what])

    def frame(self, f):
        if f in self._frames:
            return self._frames[f]
        sp, r = self.sprites, self.rec
        way = f[0]
        out = np.zeros((64, 64, 4), np.uint8)
        cape = None
        if "cape" in r:
            p, c = cape_part(sp, r["cape"][0], r["cape"][1], f)
            cape = self._painted("cape", p, c)
        back = way in (0, 3)  # the back shows: the cape over the body
        if cape is not None and not back:
            paste(out, cape)
        if "skirt" in r:
            look, ad, reach = r["skirt"]
            p, c, had = part(sp, look, ad, f, "skirt", reach)
            paste(out, self._painted("skirt", p, c), outline=cut_outline(p, had) & grown(citizen(f), 1))
        p, c = chest_part(sp, r["chest"][0], r["chest"][1], f)
        paste(out, self._painted("chest", p, c))
        if "belt" in r:
            look, ad = r["belt"]
            p, c, had = part(sp, look, ad, f, "belt")
            paste(out, self._painted("belt", p, c), outline=cut_outline(p, had) & (out[..., 3] > 0))
        if cape is not None and back:
            paste(out, cape)
        if "pauld" in r:
            look, ad = r["pauld"]
            # the far shoulder's pauldron under the chest, the near one over it (east: the right side is near)
            far = {1: "l", 3: "r"}.get(way)
            for side in "lr":
                p, c, had = part(sp, look, ad, f, "pauld_" + side)
                painted = self._painted("pauld", p, c)
                edge = cut_outline(p, had) & (out[..., 3] > 0)
                paste(out, painted, under=(side == far), outline=edge)
        self._frames[f] = out
        return out


def make_x5(sprites, entry):
    """the item composed of parts, or None: not a body item, or a robe or dress (one piece of cloth to the
    feet, which the robe donors draw whole)"""
    if entry.get("slot") != "body" or M.kind_of(entry) in ("robe", "dress"):
        return None
    return PartMix(sprites, entry)
