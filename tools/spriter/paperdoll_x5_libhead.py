# The headgear library, grown (paper doll x5, "libhead"): more official headgear than the 124 of
# tibia-headgear-v4.npz, in all 72 frames, as head MOULDS for paperdoll_molds.
#
# Where the new headgear comes from:
#   - player outfits' BASE look (addon 0) when the outfit itself wears a helmet, hood or hat (not only addons),
#     and the combinations base + addon and addon 1 + addon 2 that were not curated yet;
#   - female outfits, moved onto the male head frame by frame (paperdoll_v4_retrieval_head.female_offset);
#   - monster and NPC looktypes with a human head on the Citizen's skeleton (checked: a registration of the
#     figure below the neck against the Citizen, and the head looked at in four ways). Their pictures have no
#     colour mask, so their baked colours are turned into grey templates with mask channels (one per colour
#     group, as the client's outfits are made) so that they take an item's colours like any mould. A monster
#     has no mounted pictures and its own walk: its standing head is carried along the Citizen's head in every
#     frame (a "rigid" source), which keeps the official pixels and never bobs out of step.
# Clean extraction: skin goes (the wearer's face shows), the source's hair goes (its head colour where the bare
# Citizen has hair, or all of it, per source), what only touches the head from the body goes (collars, weapons),
# stray pixels go; a closed helmet is SEALED (the few pixels of the wearer's head that would show around it are
# covered by the helmet's outline) so no hair or face shows under it.
# Every entry has kind tags (closed open horned winged crest hood hat brim pointed tophat cap crown circlet mask
# skull animal turban veil goggles...), a quality 1..5 (looked at in four ways, walking and mounted, on the body),
# and measures (face cover, leak, steadiness).
#
# API (library/tool):
#   lib = load()                         -> Library: .keys [(look, mask)], .names, .tags, .quality, .frames ...
#   lib.entries(min_quality=3, tag=None) -> [dict(key, look, parts, name, tags, quality, source, sex, ...)]
#   piece(sprites, (look, parts, "head"), frame) -> (picture 64x64x4, channel 64x64), as paperdoll_molds.piece
#   install()                            -> paperdoll_molds' head moulds see v4 + x5 (merged, no copy)
#   head_pools(min_quality=3)            -> {kind: [(look, parts, "head")]}  like paperdoll_molds.HEAD_POOLS
#   mould_for(entry)                     -> the x5 mould an item would take (kind_of -> x5 pool), or None
#   make_x5(sprites, entry)              -> a paperdoll_molds.Moulded on an x5 mould (demo engine), or None
#   python paperdoll_x5_libhead.py build <things> <pb2>          rebuilds paperdoll_x5_libhead.npz
#   python paperdoll_x5_libhead.py sheet <things> <pb2> <out>    contact sheets of the x5 entries
import json
import os
import sys

import numpy as np
from scipy import ndimage

from outfit_parts import FRAMES, HEAD as M_HEAD, frame_of, luma, mask_labels

HERE = os.path.dirname(os.path.abspath(__file__))
LIBRARY_FILE = os.path.join(HERE, "paperdoll_x5_libhead.npz")
STAND = {w: (w, False, 0, False) for w in range(4)}
STAND_S = (2, False, 0, False)
_cache = {}


def R():
    import paperdoll_v4_retrieval_head as r
    return r


# ------------------------------------------------------------------ the Citizen's head, frame by frame

def body(sprites):
    return R()._body(sprites)


def body_head(sprites, frame):
    """the bare body's head in a frame (its hair and face): what a headgear may have to hide"""
    key = ("bhead", frame)
    if key not in _cache:
        from body_puppet import HEAD
        base = body(sprites).base(frame)
        _cache[key] = (base["zones"] == HEAD) & base["alpha"]
    return _cache[key]


def _along(sprites, frame):
    """how far each pixel is above the neck, along the body's axis (neck to head top)"""
    key = ("along", frame)
    if key not in _cache:
        j = body(sprites).joints[frame]
        neck, top = np.array(j["neck"], float), np.array(j["head"], float)
        up = (top - neck) / max(1e-6, np.linalg.norm(top - neck))
        gy, gx = np.mgrid[0:64, 0:64]
        _cache[key] = (gx + 0.5 - neck[0]) * up[0] + (gy + 0.5 - neck[1]) * up[1]
    return _cache[key]


def _shift(a, d):
    return R().shifted(a, d)


def head_motion(sprites, frame):
    """where the Citizen's head is in a frame against his standing head of the same way: (dx, dy), by
    registration of the head pixels (the head is one picture moved along the walk and onto the mount)"""
    key = ("motion", frame)
    if key not in _cache:
        ref = body_head(sprites, STAND[frame[0]])
        cur = body_head(sprites, frame)
        best = (-1, (0, 0))
        (ry, rx), (cy, cx) = ndimage.center_of_mass(ref), ndimage.center_of_mass(cur)
        gx, gy = int(round(cx - rx)), int(round(cy - ry))
        for dx in range(gx - 3, gx + 4):
            for dy in range(gy - 3, gy + 4):
                m = _shift(ref, (dx, dy))
                v = (m & cur).sum() / max(1, (m | cur).sum())
                if v > best[0]:
                    best = (v, (dx, dy))
        _cache[key] = best[1]
    return _cache[key]


# ------------------------------------------------------------------ sources

# monster / NPC looktypes on the Citizen's skeleton with a human head wearing headgear (looked at one by one in
# four ways; tibia-outfits.json does not list them): look -> (sex of the skeleton, name)
MONSTERS = {
    1108: ("male", "white hood"), 1107: ("female", "white hood"), 1200: ("male", "grey pointed hood"),
    1217: ("male", "dark cowl"), 1199: ("male", "mitre hood"), 386: ("male", "chain coif"),
    1118: ("male", "white cowl"), 553: ("male", "hood"), 209: ("male", "black hood"), 57: ("female", "monk hood"),
    1117: ("male", "white helm"), 54: ("male", "witch hat"), 1112: ("male", "grey hood"),
    1110: ("female", "white hood"), 194: ("male", "closed helm"), 1115: ("female", "hood"),
    193: ("male", "wizard hat"), 1114: ("male", "cap"), 1113: ("male", "cap"), 1900: ("male", "black helm"),
    1137: ("male", "hood"), 1044: ("male", "hood"), 1072: ("male", "visored helm"), 1316: ("male", "chain coif"),
}
# (left out: the same hood or coif in other colours, 552 9 551 1078 225 206 75 1071 1317 1136; and the looks whose
# head is not where the Citizen's is: 1342 1341 96 97 195 1874 1875 1902 1920 1643 1642 1814 1815 1846 1640 1921)


def player_sources(sprites):
    """{look: (sex, name, mounted pictures?)} the player outfits on the Citizen's skeleton"""
    if "players" not in _cache:
        out = {}
        for look, sex, name in R().sources(sprites):
            info = list(sprites.outfits[look].frame_group)[-1].sprite_info
            out[look] = (sex, name, info.pattern_depth > 1)
        _cache["players"] = out
    return _cache["players"]


def registration(sprites, look, sex):
    """how far a monster's standing picture is from the Citizen's, per way: (dx, dy) that lays its figure below
    the neck and its face on the (male or female) Citizen's"""
    key = ("reg", look)
    if key in _cache:
        return _cache[key]
    ref_look = 136 if sex == "female" else 128
    out = {}
    for w in range(4):
        f = STAND[w]
        a = np.array(frame_of(sprites, look, f).convert("RGBA"))
        alpha = a[..., 3] > 0
        skin = alpha & R().is_skin(sprites, a[..., :3].astype(float))
        r = np.array(frame_of(sprites, ref_look, f).convert("RGBA"))
        ralpha = r[..., 3] > 0
        lab = mask_labels(frame_of(sprites, ref_look, f, layer=1))
        rface = ralpha & (lab == 0) & R().is_skin(sprites, r[..., :3].astype(float))
        ys = np.nonzero(lab == M_HEAD)[0]
        neck = int(ys.max()) if len(ys) else 20
        rows = np.zeros((64, 64), bool)
        rows[neck + 1:neck + 10] = True
        rface &= np.arange(64)[:, None] <= neck + 2
        near = ndimage.binary_dilation(lab == M_HEAD, iterations=4)
        skin &= _shift(np.ones((64, 64), bool), (0, 0))
        best = (-9, (0, 0))
        for dx in range(-5, 6):
            for dy in range(-6, 7):
                m, s = _shift(alpha, (dx, dy)), _shift(skin, (dx, dy)) & near
                v = (s & rface).sum() / max(1, (s | rface).sum())
                v += 0.3 * (m & ralpha & rows).sum() / max(1, ((m | ralpha) & rows).sum())
                v -= 0.01 * (abs(dx) + abs(dy))
                if v > best[0]:
                    best = (v, (dx, dy))
        off = best[1]
        if max(abs(off[0]), abs(off[1])) > 1:
            # on the Citizen's skeleton the figures are where his is: a farther match is a misreading (a hood's
            # shadow, a beard taken for the face), the picture stays where it is drawn
            off = (0, 0)
        if sex == "female":
            fo = R().female_offset(sprites, f)
            off = (off[0] + fo[0], off[1] + fo[1])
        out[w] = off
    _cache[key] = out
    return out


# ------------------------------------------------------------------ extraction

def skin_exact(sprites, rgb, step=6):
    """pixels of the official skin palette (within `step`)"""
    if "skinpal" not in _cache:
        _cache["skinpal"] = np.array(sorted(R()._skin_palette(sprites)), float)
    pal = _cache["skinpal"]
    a = np.asarray(rgb, float).reshape(-1, 3)
    d = np.abs(a[:, None, :] - pal[None]).max(-1).min(1)
    return (d <= step).reshape(np.asarray(rgb).shape[:-1])


def _raw(sprites, look, frame, addon, sex, src):
    """(rgba float, mask labels) of a source's picture laid on the male Citizen's head in `frame`"""
    if src == "rigid":
        w = frame[0]
        f = STAND[w]
        pic = np.array(frame_of(sprites, look, f, addon=addon).convert("RGBA")).astype(np.float32)
        lab = np.zeros((64, 64), np.uint8)
        off = registration(sprites, look, sex)[w]
        mv = head_motion(sprites, frame)
        d = (off[0] + mv[0], off[1] + mv[1])
        return _shift(pic, d), _shift(lab, d)
    if frame[3] and not player_sources(sprites)[look][2]:
        # no mounted pictures: the standing head carried onto the mount
        st = STAND[frame[0]]
        pic, lab = R()._raw(sprites, look, st, addon, sex)
        mv = head_motion(sprites, frame)
        return _shift(pic, mv), _shift(lab, mv)
    return R()._raw(sprites, look, frame, addon, sex)


def extract(sprites, look, addon, sex, frame, src="player", hair="zone", skin=True, tight=2):
    """one source part's headgear in one frame: rgba uint8 (official pixels) and mask labels.
    hair: "zone" its head colour inside the bare Citizen's hair goes, "all" its head colour goes, "keep" stays
          (a hood or hat painted in the head colour)
    skin: whether the source's skin goes (False for a bronze or golden helmet the skin test would eat)"""
    r = R()
    base_part = addon == 0
    region, head, face, hairzone = r.head_region(sprites, frame, 5, 1.5) if base_part else r.head_region(sprites, frame)
    if src == "rigid":
        region = r.head_region(sprites, frame, 6, 0.5)[0]
    pic, lab = _raw(sprites, look, frame, addon, sex, src)
    alpha = pic[..., 3] > 0
    if not base_part:
        keep = r._keep_head_pieces(alpha, region, head, need=0.0)
        if keep.any():
            j = body(sprites).joints[frame]
            neck, top = np.array(j["neck"], float), np.array(j["head"], float)
            up = (top - neck) / max(1e-6, np.linalg.norm(top - neck))
            gy, gx = np.mgrid[0:64, 0:64]
            along = (gx + 0.5 - neck[0]) * up[0] + (gy + 0.5 - neck[1]) * up[1]
            dist = ndimage.distance_transform_edt(~head)
            keep &= (along > 2.5) | (dist <= 2.5)
            keep = r._keep_head_pieces(keep, region, head, need=0.0)
        if hair == "all":
            keep &= lab != M_HEAD
    else:
        keep = alpha & region
        if skin:
            sk = r.is_skin(sprites, pic[..., :3]) & (lab == 0)
            if src == "rigid":
                # a monster's leather and bronze have the skin's hue: only the skin palette itself, or the skin's
                # hue on the face
                exact = skin_exact(sprites, pic[..., :3]) & (lab == 0)
                sk = (exact | sk) & ndimage.binary_dilation(face, iterations=1)
            keep &= ~sk
        if hair == "zone":
            keep &= ~((lab == M_HEAD) & ndimage.binary_dilation(hairzone, iterations=1))
        elif hair == "all":
            keep &= lab != M_HEAD
        dark = luma(pic[..., :3]) < (60 if src != "rigid" else 22)
        solid = keep & ~dark
        keep &= ~dark | ndimage.binary_dilation(solid, structure=np.ones((3, 3)))
        # what is beside the head low down is the outfit's collar or pauldrons, not its headgear: near the head
        # (2 pixels) or well above the neck
        keep &= (ndimage.distance_transform_edt(~body_head(sprites, frame)) <= tight) | (_along(sprites, frame) > 6)
        keep = r._keep_head_pieces(keep, region, head, need=0.0)
    out = np.zeros((64, 64, 4), np.uint8)
    out[keep] = np.clip(pic[keep], 0, 255).astype(np.uint8)
    return out, np.where(keep, lab, 0).astype(np.uint8)


def _despeckle(rgba, lab, least=4):
    """stray pieces (a few pixels apart from the headgear) go"""
    m = rgba[..., 3] > 0
    parts, n = ndimage.label(m, structure=np.ones((3, 3)))
    if n > 1:
        sizes = ndimage.sum(m, parts, range(1, n + 1))
        for k, s in enumerate(sizes, 1):
            if s < least and s < sizes.max():
                rgba[parts == k] = 0
                lab[parts == k] = 0
    return rgba, lab


def seal(sprites, rgba, lab, frame, reach=2):
    """a closed headgear hides the whole head: the pixels of the bare head that would show around it (within
    `reach` of it) take the outline (the darkest of the headgear's own pixels); returns how many were sealed and
    how many still show"""
    m = rgba[..., 3] > 0
    bh = body_head(sprites, frame)
    show = bh & ~m
    if not m.any() or not show.any():
        return 0, int(show.sum())
    near = ndimage.binary_dilation(m, iterations=reach) & show
    if near.any():
        l = luma(rgba[m][:, :3].astype(np.float32))
        ink = rgba[m][np.argmin(l)]
        ink = np.array([min(int(ink[0]), 40), min(int(ink[1]), 40), min(int(ink[2]), 40), 255], np.uint8)
        rgba[near] = ink
        lab[near] = 0
    return int(near.sum()), int((show & ~near).sum())


def templatize(stack, sprites):
    """the baked colours of a source without a mask (a monster's) as grey templates on mask channels: every
    colour group (skin and outline stay baked) becomes a mask channel, the largest the head colour, its pixels
    the grey of their brightness (the lightest about 235, as the official templates)"""
    r = R()
    rgb_all = []
    for f in (STAND[w] for w in range(4)):
        a = stack[FRAMES.index(f)]
        m = (a[..., 3] > 0) & (a[..., 4] == 0)
        rgb_all.append(a[m][:, :3].astype(np.float32))
    px = np.concatenate(rgb_all)
    if len(px) < 8:
        return stack
    l = luma(px)
    ink = min(34.0, 0.5 * float(np.median(l)))  # a black hood's own dark tones are its material
    use = (l >= ink) & ~r.is_skin(sprites, px)
    if use.sum() < 8:
        return stack
    labels, n = r._colour_groups(px[use], 3, merge=0.22)
    # one material per hue: the greys together (a steel's lights and shadows), and groups of one hue that differ
    # only in brightness
    from paperdoll_kit import hsv_of
    sat = hsv_of(px[use])[1]
    grey = [g for g in range(n) if (labels == g).any() and np.median(sat[labels == g]) < 0.22]
    for g in grey[1:]:
        labels[labels == g] = grey[0]
    for a in range(n):
        for b in range(a + 1, n):
            if not (labels == a).any() or not (labels == b).any() or a in grey or b in grey:
                continue
            ca, cb = r._chroma(px[use][labels == a]), r._chroma(px[use][labels == b])
            na, nb = np.linalg.norm(ca), np.linalg.norm(cb)
            if float(ca @ cb / max(1e-6, na * nb)) > 0.97 and min(na, nb) > 0.25:
                labels[labels == b] = a
    present = [g for g in range(n) if (labels == g).any()]
    labels = np.array([present.index(v) for v in labels])
    n = len(present)
    centres = np.array([np.median(px[use][labels == g], 0) for g in range(n)])
    sizes = np.array([(labels == g).sum() for g in range(n)])
    order = list(np.argsort(-sizes))
    channel_of = {g: (1, 2, 3, 4)[min(order.index(g), 3)] for g in range(n)}
    tops = {g: max(40.0, float(np.percentile(luma(px[use][labels == g]), 95))) for g in range(n)}
    out = stack.copy()
    for i in range(len(FRAMES)):
        a = out[i]
        m = (a[..., 3] > 0) & (a[..., 4] == 0)
        if not m.any():
            continue
        c = a[m][:, :3].astype(np.float32)
        cl = luma(c)
        ok = (cl >= ink) & ~r.is_skin(sprites, c)
        g = np.argmin(((c[:, None, :] - centres[None]) ** 2).sum(-1), 1)
        grey = np.clip(cl / np.array([tops[k] for k in g]) * 235.0, 0, 255)
        new = a[m].copy()
        newlab = a[m][:, 4].copy()
        sel = ok
        new[sel, 0] = new[sel, 1] = new[sel, 2] = grey[sel].astype(np.uint8)
        newlab[sel] = np.array([channel_of[k] for k in g[sel]], np.uint8)
        new[:, 4] = newlab
        a[m] = new
    return out


def build_entry(sprites, look, parts, sex, src="player", hair="zone", skin=True, closed=False):
    """the 72 frames (72, 64, 64, 5) of one headgear, and its measures"""
    frames = np.zeros((len(FRAMES), 64, 64, 5), np.uint8)
    sealed, leak = 0, 0
    for i, f in enumerate(FRAMES):
        rgba = np.zeros((64, 64, 4), np.uint8)
        lab = np.zeros((64, 64), np.uint8)
        for p in parts:
            h = hair if p == 0 else ("all" if hair == "all" else "zone")
            a, l = extract(sprites, look, p, sex, f, src, h, skin)
            sel = a[..., 3] > 0
            rgba[sel], lab[sel] = a[sel], l[sel]
        rgba, lab = _despeckle(rgba, lab)
        if closed:
            s, k = seal(sprites, rgba, lab, f)
            sealed += s
            leak += k
        frames[i, ..., :4], frames[i, ..., 4] = rgba, lab
    if src == "rigid" or baked_share(frames) > 0.7:
        # no mask (a monster) or a headgear of baked colours (a mummy's wraps): grey templates on mask channels
        frames = templatize(frames, sprites)
    return frames, measure(sprites, frames, sealed, leak)


def baked_share(frames):
    """how much of the standing headgear has no mask colour (skin and outline aside)"""
    tot, baked = 0, 0
    for w in range(4):
        a = frames[FRAMES.index(STAND[w])]
        m = (a[..., 3] > 0) & (luma(a[..., :3].astype(np.float32)) > 40)
        tot += m.sum()
        baked += (m & (a[..., 4] == 0)).sum()
    return baked / max(1, tot)


def measure(sprites, frames, sealed=0, leak=0):
    """face cover, size, steadiness (how much each frame is its way's standing frame carried along the head),
    empty frames, pieces"""
    sizes = (frames[..., 3] > 0).reshape(len(FRAMES), -1).sum(1)
    steady = []
    for i, f in enumerate(FRAMES):
        st = frames[FRAMES.index(STAND[f[0]]), ..., 3] > 0
        cur = frames[i, ..., 3] > 0
        mv = head_motion(sprites, f)
        m = _shift(st, mv)
        if m.any() or cur.any():
            steady.append((m & cur).sum() / max(1, (m | cur).sum()))
    s = frames[FRAMES.index(STAND_S)]
    region, head, face, hair = R().head_region(sprites, STAND_S)
    cover = (s[..., 3] > 0) & ~R().is_skin(sprites, s[..., :3].astype(np.float32))
    pieces = ndimage.label(s[..., 3] > 0, structure=np.ones((3, 3)))[1]
    ways = [int(sizes[FRAMES.index(STAND[w])]) for w in range(4)]
    return {"face": float((cover & face).sum()) / max(1, face.sum()), "size": ways,
            "steady": float(np.mean(steady)) if steady else 0.0, "steady_min": float(np.min(steady)) if steady else 0.0,
            "empty": int((sizes == 0).sum()), "pieces": int(pieces), "sealed": int(sealed), "leak": int(leak)}


def auto_quality(m):
    """a first quality from the measures (1..5); the curated table overrides it"""
    q = 5.0
    q -= max(0.0, 0.85 - m["steady"]) * 10
    q -= 0.5 * max(0, m["pieces"] - 1)
    q -= min(2.0, m["empty"] * 0.25)
    if min(m["size"]) < 12:
        q -= 1
    return int(np.clip(round(q), 1, 5))


# ------------------------------------------------------------------ the curated x5 entries

# (look, parts) -> (tags, quality 1..5, hair mode); parts: 0 the outfit itself, 1 and 2 its addons. Looked at in
# four ways, walking and mounted, on the body (paperdoll_x5_libhead sheets). The first tag is the entry's kind (a
# key of paperdoll_molds.HEAD_POOLS where one fits). Monsters' entries are the looks of MONSTERS (parts (0,)).
def _e(tags, q, hair="zone"):
    return (tuple(tags.split()), q, hair)


CURATED_X5 = {
    # player outfits wearing headgear in their own picture (not an addon)
    (697, (0,)): _e("jester hat", 4), (696, (0,)): _e("jester hat", 3),
    (1127, (0,)): _e("mask wrap closed", 4), (1128, (0,)): _e("mask wrap closed", 3),
    (1746, (0,)): _e("hood", 4), (1745, (0,)): _e("hood", 4), (725, (0,)): _e("hood", 3),
    (1445, (0,)): _e("dragon open helmet", 3), (1444, (0,)): _e("dragon open helmet", 4),
    (465, (0,)): _e("closed helmet animal", 3), (466, (0,)): _e("closed helmet animal", 3),
    (463, (0,)): _e("closed helmet crest", 3), (464, (0,)): _e("closed helmet", 3),
    (1675, (0,)): _e("mask", 3), (1676, (0,)): _e("mask", 3),
    (852, (0,)): _e("hood animal", 3), (853, (0,)): _e("hood animal", 3),
    (666, (0,)): _e("hood", 3), (667, (0,)): _e("hood", 3),
    (1386, (0,)): _e("turban hood", 3), (1387, (0,)): _e("hood", 3),
    (1331, (0,)): _e("open helmet", 3), (1332, (0,)): _e("open helmet", 3),
    (750, (0,)): _e("cap", 2, "all"), (1069, (0,)): _e("open helmet", 2), (1070, (0,)): _e("open helmet", 2),
    (874, (0,)): _e("goggles", 2, "all"), (873, (0,)): _e("goggles", 2, "all"),
    (1437, (0,)): _e("hat", 3), (329, (0,)): _e("veil", 3),
    (1618, (0,)): _e("hood", 2, "keep"), (1619, (0,)): _e("hood", 2, "keep"),
    (1243, (0,)): _e("hood", 2, "keep"), (1244, (0,)): _e("hood", 2, "keep"),
    (1725, (0,)): _e("open helmet", 3), (1726, (0,)): _e("open helmet horned", 2, "keep"),
    (1808, (0,)): _e("hood", 2, "keep"), (760, (0,)): _e("jester hat", 2), (759, (0,)): _e("jester hat", 2),
    # the outfit's headgear with an addon's over it
    (463, (0, 2)): _e("crest closed helmet", 4), (1444, (0, 2)): _e("horned open helmet dragon", 4),
    (1445, (0, 2)): _e("horned open helmet dragon", 3), (1725, (0, 2)): _e("winged open helmet", 4),
    (1726, (0, 2)): _e("winged open helmet", 3, "keep"), (1386, (0, 1)): _e("turban hood", 3),
    (1387, (0, 1)): _e("hood circlet", 3), (666, (0, 2)): _e("hood", 3), (667, (0, 2)): _e("hood", 3),
    (852, (0, 2)): _e("hood crown", 3), (853, (0, 2)): _e("hood crown", 3),
    # addons (and both addons) not in the v4 library
    (137, (2,)): _e("headdress feathers", 3), (147, (2,)): _e("horned", 3), (150, (2,)): _e("headdress veil", 2),
    (252, (2,)): _e("horned open helmet", 4), (324, (2,)): _e("closed helmet", 3), (325, (2,)): _e("closed helmet", 3),
    (367, (1, 2)): _e("brim hat", 4), (514, (1,)): _e("hood", 3), (542, (1, 2)): _e("horned", 3),
    (577, (1, 2)): _e("hood pointed", 3), (578, (1, 2)): _e("hood pointed", 3), (634, (2,)): _e("hat pointed", 3),
    (683, (1, 2)): _e("hood pointed", 3), (694, (2,)): _e("headdress feathers", 3),
    (695, (1,)): _e("headdress feathers", 3), (695, (2,)): _e("mask", 3), (695, (1, 2)): _e("mask headdress", 3),
    (699, (1, 2)): _e("mask headdress", 3), (750, (1,)): _e("cap", 3, "all"), (750, (2,)): _e("hat pirate", 4),
    (750, (1, 2)): _e("hat pirate", 3, "all"), (846, (2,)): _e("horned", 3),
    (908, (2,)): _e("horned antlers", 3), (909, (2,)): _e("horned antlers", 3), (929, (2,)): _e("circlet wreath", 2),
    (931, (2,)): _e("hat", 3), (931, (1, 2)): _e("hat", 3), (955, (1, 2)): _e("crown headdress", 4),
    (956, (2,)): _e("crown headdress", 3), (956, (1, 2)): _e("crown headdress", 3), (957, (2,)): _e("animal", 3),
    (957, (1, 2)): _e("animal hood", 3), (958, (2,)): _e("animal", 3), (958, (1, 2)): _e("animal hood", 3),
    (1020, (2,)): _e("hat", 3), (1021, (2,)): _e("hat", 3), (1023, (2,)): _e("crown headdress", 3, "all"),
    (1023, (1, 2)): _e("crown headdress", 3, "all"), (1024, (2,)): _e("crown headdress", 3, "all"),
    (1024, (1, 2)): _e("crown headdress", 3, "all"), (1042, (2,)): _e("open helmet", 3),
    (1043, (2,)): _e("open helmet", 3), (1056, (2,)): _e("hat pointed", 3), (1173, (1,)): _e("headdress animal", 3),
    (1252, (2,)): _e("hat", 3), (1331, (1, 2)): _e("closed helmet crest", 3), (1332, (1, 2)): _e("closed helmet crest", 3),
    (1386, (1,)): _e("circlet", 2), (1387, (1,)): _e("circlet", 2), (1437, (1,)): _e("hat", 3),
    (1456, (2,)): _e("crown", 3), (1490, (1,)): _e("circlet wreath", 3), (1568, (1, 2)): _e("closed helmet", 3, "all"),
    (1568, (2,)): _e("closed helmet", 3, "all"), (1569, (2,)): _e("closed helmet", 3, "all"),
    (1612, (2,)): _e("animal hood", 3), (1613, (2,)): _e("animal hood", 3), (1675, (2,)): _e("hood", 3),
    (1675, (1, 2)): _e("hood", 3), (1681, (1,)): _e("turban", 3), (1725, (2,)): _e("winged", 3),
    (1745, (2,)): _e("closed helmet", 4), (1774, (1, 2)): _e("hood", 3), (1775, (1, 2)): _e("hood", 3),
    (1688, (2,)): _e("closed helmet crest", 4), (1689, (2,)): _e("closed helmet crest", 4),
    # monsters and NPCs on the Citizen's skeleton (rigid sources, templated colours)
    (1108, (0,)): _e("hood", 4, "keep"), (1107, (0,)): _e("hood", 3, "keep"), (1200, (0,)): _e("hood pointed", 4, "keep"),
    (1217, (0,)): _e("hood", 2, "keep"), (1199, (0,)): _e("hood pointed", 3, "keep"), (386, (0,)): _e("open coif", 4, "keep"),
    (1118, (0,)): _e("hood", 3, "keep"), (553, (0,)): _e("hood", 4, "keep"), (209, (0,)): _e("hood", 3, "keep"),
    (57, (0,)): _e("hood", 4, "keep"), (1117, (0,)): _e("open helmet", 3, "keep"), (54, (0,)): _e("hat pointed brim", 4, "keep"),
    (1112, (0,)): _e("hood", 3, "keep"), (1110, (0,)): _e("hood", 3, "keep"), (194, (0,)): _e("closed helmet", 4, "keep"),
    (1115, (0,)): _e("hood", 2, "keep"), (193, (0,)): _e("hat pointed", 4, "keep"), (1114, (0,)): _e("cap", 3, "keep"),
    (1113, (0,)): _e("cap", 3, "keep"), (1900, (0,)): _e("closed helmet", 4, "keep"), (1137, (0,)): _e("hood", 3, "keep"),
    (1044, (0,)): _e("hood", 3, "keep"), (1072, (0,)): _e("closed helmet", 3, "keep"), (1316, (0,)): _e("open coif", 3, "keep"),
}
CLOSED_TAGS = {"closed", "wrap"}


def source_of(sprites, look):
    """(src, sex) of a look: a player outfit on the skeleton, or a monster carried rigidly"""
    if look in MONSTERS and look not in player_sources(sprites):
        return "rigid", MONSTERS[look][0]
    return "player", player_sources(sprites)[look][0]


def _mounted_fallback(sprites, frames, look, parts, sex, hair):
    """a player outfit whose mounted picture leaves its headgear off (or draws another): the standing headgear
    carried onto the mount where the two differ much"""
    for i, f in enumerate(FRAMES):
        if not f[3]:
            continue
        st = FRAMES.index((f[0], f[1], f[2], False))
        mv = (head_motion(sprites, f)[0] - head_motion(sprites, FRAMES[st])[0],
              head_motion(sprites, f)[1] - head_motion(sprites, FRAMES[st])[1])
        carried = _shift(frames[st], mv)
        a, b = frames[i, ..., 3] > 0, carried[..., 3] > 0
        if (a & b).sum() < 0.5 * max(1, (a | b).sum()):
            frames[i] = carried
    return frames


def build(sprites, out=LIBRARY_FILE, only=None, log=print):
    """every curated x5 headgear in all 72 frames, with tags, quality and measures, saved (npz)"""
    keys, names, kinds, tags, quality, meas, stacks, srcs = [], [], [], [], [], [], [], []
    for (look, parts), (tg, q, hair) in sorted(CURATED_X5.items()):
        if only and look not in only:
            continue
        src, sex = source_of(sprites, look)
        closed = bool(set(tg) & CLOSED_TAGS)
        frames, m = build_entry(sprites, look, parts, sex, src, hair, True, closed)
        if src == "player":
            frames = _mounted_fallback(sprites, frames, look, parts, sex, hair)
            m = measure(sprites, frames, m["sealed"], m["leak"])
        name = MONSTERS[look][1] if src == "rigid" else player_sources(sprites)[look][1]
        keys.append((look, sum(1 << p for p in parts)))
        names.append("%s %s" % (name, "+".join(map(str, parts))))
        kinds.append(tg[0])
        tags.append(" ".join(tg))
        quality.append(q)
        meas.append(json.dumps(dict(m, auto=auto_quality(m), sex=sex, src=src, hair=hair)))
        srcs.append(src)
        stacks.append(frames)
        log("%5d %-6s %-28s q%d auto%d steady %.2f face %.2f" % (look, "+".join(map(str, parts)), names[-1][:28], q,
                                                                 auto_quality(m), m["steady"], m["face"]))
    np.savez_compressed(out, keys=np.array(keys), names=np.array(names), kinds=np.array(kinds),
                        tags=np.array(tags), quality=np.array(quality), measures=np.array(meas),
                        sources=np.array(srcs), frames=np.stack(stacks))
    return out


# ------------------------------------------------------------------ the library: v4 and x5 together

class Library:
    """the x5 entries (and, merged, the v4 ones): keys (look, parts mask), names, kinds, tags, quality, frames"""

    def __init__(self, path=LIBRARY_FILE):
        with np.load(path) as f:
            self.keys = [tuple(int(v) for v in k) for k in f["keys"]]
            self.names, self.kinds = [str(n) for n in f["names"]], [str(k) for k in f["kinds"]]
            self.tags = [str(t).split() for t in f["tags"]]
            self.quality = [int(q) for q in f["quality"]]
            self.measures = [json.loads(str(m)) for m in f["measures"]]
            self.sources = [str(s) for s in f["sources"]]
            self.frames = f["frames"]
        self.index = {k: i for i, k in enumerate(self.keys)}

    def entries(self, min_quality=1, tag=None):
        out = []
        for i, k in enumerate(self.keys):
            if self.quality[i] < min_quality or (tag and tag not in self.tags[i]):
                continue
            parts = tuple(p for p in range(3) if k[1] >> p & 1)
            out.append(dict(key=k, look=k[0], parts=parts, mould=(k[0], parts, "head"), name=self.names[i],
                            kind=self.kinds[i], tags=self.tags[i], quality=self.quality[i],
                            source=self.sources[i], **{n: self.measures[i][n] for n in ("face", "steady", "sex")}))
        return out


def load():
    if "lib" not in _cache:
        _cache["lib"] = Library()
    return _cache["lib"]


class _Merged:
    """v4 frames and x5 frames seen as one array (index [i, j]) without copying them"""

    def __init__(self, a, b):
        self.a, self.b, self.n = a, b, len(a)

    def __getitem__(self, ij):
        i, rest = (ij[0], ij[1:]) if isinstance(ij, tuple) else (ij, ())
        src, i = (self.a, i) if i < self.n else (self.b, i - self.n)
        return src[(i,) + rest] if rest else src[i]

    def __len__(self):
        return self.n + len(self.b)


def install():
    """paperdoll_molds' head moulds take v4 and x5 headgear: (index, frames, names) in its cache, merged"""
    import paperdoll_molds as M
    index, frames, names = M.head_library()
    if "x5" in M._cache:
        return M._cache["heads"]
    lib = load()
    n = len(names)
    merged_index = dict(index)
    for i, k in enumerate(lib.keys):
        merged_index.setdefault(k, n + i)
    M._cache["heads"] = merged_index, _Merged(frames, lib.frames), list(names) + lib.names
    M._cache["x5"] = True
    return M._cache["heads"]


def piece(sprites, mould, frame):
    """one frame of a head mould (v4 or x5): picture 64x64x4 and its mask channel, as paperdoll_molds.piece"""
    install()
    import paperdoll_molds as M
    return M.piece(sprites, mould, frame)


# ------------------------------------------------------------------ pools and the demo engine

# x5 kinds -> the paperdoll_molds kind pools they extend
POOL_OF = {"closed": "closed", "open": "open", "coif": "open", "horned": "horned", "winged": "winged",
           "crest": "closed", "dragon": "dragon", "crown": "crown", "circlet": "crown", "hat": "hat", "brim": "brim",
           "pointed": "hat", "hood": "hood", "mask": "mask", "wrap": "mask", "skull": "skull", "turban": "turban",
           "cap": "cap", "jester": "jester", "animal": "animal", "headdress": "crown", "veil": "hood",
           "goggles": "mask"}


def head_pools(min_quality=3, with_v4=True):
    """{kind: [(look, parts, "head")]}: paperdoll_molds.HEAD_POOLS (with_v4) grown by the x5 entries of that
    quality and better, each under its first tag's pool"""
    import paperdoll_molds as M
    pools = {k: list(v) for k, v in M.HEAD_POOLS.items()} if with_v4 else {}
    for e in load().entries(min_quality):
        pool = POOL_OF.get(e["kind"], e["kind"])
        if e["mould"] not in pools.setdefault(pool, []):
            pools[pool].append(e["mould"])
    return pools


def mould_for(entry, min_quality=4):
    """the x5 mould an item takes: its kind (paperdoll_molds.kind_of) -> the x5 entries of that pool of this
    quality and better, one of them by the item's id; None when there is none"""
    import paperdoll_molds as M
    if entry.get("slot") != "head":
        return None
    kind = M.kind_of(entry)
    if kind is None:
        return None
    pool = [e["mould"] for e in load().entries(min_quality) if POOL_OF.get(e["kind"], e["kind"]) == kind]
    return pool[entry["id"] % len(pool)] if pool else None


def make_x5(sprites, entry):
    """demo engine: the item painted on an x5 mould of its kind (paperdoll_molds.Moulded), or None"""
    mould = mould_for(entry)
    if mould is None:
        return None
    install()
    import paperdoll_molds as M
    return M.Moulded(sprites, mould, M.icon_colours(sprites, entry["id"]))


# ------------------------------------------------------------------ contact sheets

SHEET_FRAMES = [(2, False, 0, False), (1, False, 0, False), (0, False, 0, False), (3, False, 0, False),
                (2, True, 3, False), (1, True, 6, False), (1, False, 0, True)]
DEMO_COLOURS = ({1: 79, 2: 94, 3: 82, 4: 88}, {1: 57, 2: 114, 3: 43, 4: 0})


def sheets(sprites, out_dir, entries=None, per=30, cols=3, zoom=3, prefix="x5_heads"):
    """contact sheets: per entry, the body wearing it (S E N W standing, walking S, walking E, mounted E) in test
    colours (head yellow, body red, legs green, feet blue; baked pixels in their own), then S and E in a metal
    and a leather-like colouring; its name, tags and quality above"""
    from PIL import Image, ImageDraw, ImageFont
    import paperdoll_all as A
    from paperdoll_molds import paint
    install()
    bd = body(sprites)
    lib = load()
    entries = entries if entries is not None else lib.entries()
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 11)
    except OSError:
        font = ImageFont.load_default()
    C = 30
    frames = SHEET_FRAMES + [(2, False, 0, False), (1, False, 0, False)]

    def box(f):
        a = bd.base(f)["alpha"]
        ys, xs = np.nonzero(a)
        top = ys.min()
        return int(xs[ys < top + 10].mean()) - C // 2, top - 7

    cw, ch = len(frames) * C * zoom + 12, C * zoom + 16
    paths = []
    os.makedirs(out_dir, exist_ok=True)
    for n in range(0, len(entries), per):
        chunk = entries[n:n + per]
        sh = Image.new("RGB", (cols * cw, ((len(chunk) + cols - 1) // cols) * ch), (88, 120, 60))
        d = ImageDraw.Draw(sh)
        for k, e in enumerate(chunk):
            x0, y0 = (k % cols) * cw, (k // cols) * ch
            d.text((x0 + 2, y0 + 1), "%d:%s %s  q%d  [%s]" % (e["look"], "+".join(map(str, e["parts"])),
                                                              e["name"][:22], e["quality"], " ".join(e["tags"])),
                   fill=(255, 255, 255), font=font)
            for j, f in enumerate(frames):
                pic, lab = piece(sprites, e["mould"], f)
                colours = DEMO_COLOURS[0] if j < len(SHEET_FRAMES) else DEMO_COLOURS[1] if j == len(SHEET_FRAMES) else {1: 132 - 2 * 19 + 1, 2: 59, 3: 40, 4: 21}
                layer = paint(pic, lab, colours)
                im = Image.fromarray(A.wearing(bd, layer, f, []))
                bx, by = box(f)
                c = im.crop((bx, by, bx + C, by + C)).resize((C * zoom, C * zoom), Image.NEAREST)
                sh.paste(c, (x0 + j * C * zoom + (6 if j >= len(SHEET_FRAMES) else 0), y0 + 15), c)
        path = os.path.join(out_dir, "%s_%02d.png" % (prefix, n // per))
        sh.save(path)
        paths.append(path)
    return paths


def _sprites(things, pb2):
    import paperdoll_all as A
    A._init(things, pb2, os.path.join(HERE, "tibia-body.json"))
    return A._state["sprites"]


if __name__ == "__main__":
    cmd = sys.argv[1]
    sp = _sprites(sys.argv[2], sys.argv[3])
    if cmd == "build":
        only = set(int(x) for x in sys.argv[4].split(",")) if len(sys.argv) > 4 else None
        print(build(sp, only=only))
    elif cmd == "sheet":
        print("\n".join(sheets(sp, sys.argv[4])))


# ------------------------------------------------------------------ the hand-picked table

TABLE_FILE = os.path.join(HERE, "paperdoll_x5_libhead.json")


def make_table(sprites, entry):
    """the items of paperdoll_x5_libhead.json (item -> an x5 head mould, picked by hand) as paperdoll_molds
    layers, or None for the others"""
    table = json.load(open(TABLE_FILE))
    if str(entry["id"]) not in table:
        return None
    install()
    import paperdoll_molds as M
    return M.make_mould(sprites, entry, table)
