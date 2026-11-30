# Paper doll x5 "matchbody": the mould of a body item picked by its LOOK, not by its name's pool and its id.
#
# Today (paperdoll_molds.auto_mould) a body item takes kind_of(name) -> a pool of moulds -> pool[id % len]. Here
# every usable torso / robe donor (paperdoll_v4_retrieval_body.DONORS less the ones that hold something or break in
# a way) is rendered as a mould painted in the item's colours (paperdoll_molds.Moulded), facing south, and scored
# against the item's icon:
#   colour   the painted mould's colours against the icon's (an earth mover's distance in Lab), the baked colours a
#            donor keeps (a dragon's green scales, a golden trim) included: a foreign colour costs
#   layout   a coarse thumbnail of each (the garment's box in 4 x 5 cells: coverage and mean colour), so a gold
#            collar sits at the top, a dark belt in the middle, a pale skirt at the bottom
#   material texture of the shading (plate: smooth fields between dark seams and a shine; scale and mail: a fine
#            busy grain; cloth: soft folds; fur: noise), as ranks within the icons and within the moulds
#   shape    the icon's length (a robe's skirt), its shoulders wider than the chest (pauldrons) and its bulk,
#            against the mould's skirt, pauldrons and what it adds past the figure (ranks again)
#   name     the old name rules as a prior: the kind kind_of() gives decides which donor kinds may be used and at
#            what cost (a robe takes a robe; a "plate" by default may still take a scale or an ornate donor)
# The best mould also picks which of the item's colours goes to which of the mould's mask channels.
#
#   choose(sprites, entry) -> (score, row, ranking)   row: {"look", "addons", "region", "colours", "channels"}
#   make_x5(sprites, entry) -> paperdoll_molds.Moulded (the table's mould) or None for a non-body item
#   python paperdoll_x5_matchbody.py <things> <pb2> [--items items.xml] [--ids a,b,c]
#       writes paperdoll_x5_matchbody.json: {item id: row} for every body item of the catalog (hand-set rows of
#       paperdoll_molds.json are kept as they are, marked "hand": true)
import itertools
import json
import os
import sys

import numpy as np
from scipy import ndimage
from scipy.optimize import linear_sum_assignment

import paperdoll_molds as M
from outfit_parts import BODY, FRAMES, HEAD, LEGS, frame_of, luma

HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = os.path.join(HERE, "paperdoll_x5_matchbody.json")
SOUTH, EAST, WEST = (2, False, 0, False), (1, False, 0, False), (3, False, 0, False)

# donors of paperdoll_v4_retrieval_body.DONORS left out: they hold something the mould keeps a piece of (a spear,
# blades, a bow, a staff, a wrench, an orb of fire, an axe) or lose the torso in a way (1161 facing south, 1206 and
# 1292 facing east) -- looked at one by one on the donor sheets (x5/matchbody/donors_*.png, z*.png)
HOLDERS = {335, 1745, 1282, 610, 1581, 634, 1279, 853, 1500, 1161, 1206, 1292, 1069, 1384}

# donors whose cape reads from behind (looked at on x5/matchbody/capes.png); their addons hold swords and shields
CAPES = [(131, ()), (1444, ()), (1713, ()), (289, (1, 2)), (133, ())]
# items whose live mould the owner approved: they keep it (the magic plate from the Warrior outfit)
PINNED = {3366: (134, (), "body")}

# the donor kinds an item's name kind (paperdoll_molds.kind_of) may take, and the cost of each
PRIOR = {
    "robe": {"robe": 0.0, "coat": 1.2, "cloth": 1.4, "fur": 2.0},
    "dress": {"robe": 0.0, "coat": 1.2, "cloth": 1.4},
    "cape": {"cape": 0.0, "robe": 0.6},
    "coat": {"coat": 0.0, "cloth": 0.6, "leather": 0.9},
    "cloth": {"cloth": 0.0, "coat": 0.6, "leather": 1.0},
    "leather": {"leather": 0.0, "cloth": 0.8, "scale": 0.9, "fur": 0.9, "coat": 1.0},
    "fur": {"fur": 0.0, "leather": 0.6},
    "scale": {"scale": 0.0, "plate": 0.8, "heavy": 0.9, "ornate": 1.2},
    "golden": {"ornate": 0.0, "plate": 2.0, "heavy": 2.0},  # 1210's baked gold is the only gold: the palette has none
    "plate": {"plate": 0.0, "heavy": 0.0, "ornate": 0.7, "scale": 0.7, "leather": 1.4},
}
# a few words that move the prior inside a kind
WORD_HINTS = [
    (("chain", "hauberk", "mail", "lorica", "elven"), {"scale": -0.8, "leather": -0.4}),
    (("heavy", "giant", "titan", "colossus", "leviathan", "master", "skullcracker", "lavos", "demon"), {"heavy": -0.3}),
    (("brass", "crown", "ornate", "royal", "noble", "gnom"), {"ornate": -0.4}),
    (("cuirass", "chestplate", "breastplate", "platemail"), {"plate": -0.2, "heavy": -0.2}),
]

W_COLOUR, W_LAYOUT, W_MATERIAL, W_SHAPE = 1.0, 0.8, 0.45, 0.35
EMD_L = float(os.environ.get("X5_EMD_L", "0.5"))  # how much lightness counts in the colour distance

_cache = {}


# ------------------------------------------------------------------ the candidates

def candidates():
    """every mould to choose from: (look, addons, region, kind, has a skirt, has a cape)"""
    if "cands" not in _cache:
        import paperdoll_v4_retrieval_body as V
        out = []
        for look, addons, kind, skirt, cape, _mask_only, _words in V.DONORS:
            if look in HOLDERS:
                continue
            region = "robe" if skirt else "body"
            out.append((look, tuple(addons), region, kind, skirt, cape))
        # the capes: the donor's torso with its cape to the calves seen from behind (the robe region), for the items
        # named a cape, cloak or mantle (the body region cuts a cape at the waist)
        for look, addons in CAPES:
            out.append((look, addons, "robe", "cape", False, True))
        _cache["cands"] = out
    return _cache["cands"]


def mould_of(c):
    return (c[0], c[1], c[2])


def citizen(sprites, frame):
    key = ("cit", frame)
    if key not in _cache:
        fig = np.array(frame_of(sprites, 128, frame).convert("RGBA"))[..., 3] > 0
        _cache[key] = (fig, M.zones(sprites, frame))
    return _cache[key]


def piece(sprites, mould, frame):
    key = ("piece", mould, frame)
    if key not in _cache:
        _cache[key] = M.piece(sprites, mould, frame)
    return _cache[key]


def order_of(sprites, mould):
    key = ("order", mould)
    if key not in _cache:
        _cache[key] = M.channel_order(sprites, mould)
    return _cache[key]


# ------------------------------------------------------------------ pictures to features

def lab(rgb):
    return M._lab(rgb)


def inner(alpha, rgb):
    """the picture's own pixels, its outline (dark border) peeled"""
    edge = alpha & ~ndimage.binary_erosion(alpha)
    return alpha & ~(edge & (luma(rgb) < 60))


def stratified(pixels, n=96):
    """n pixels standing for the set: sorted by brightness, every len/n-th"""
    if len(pixels) == 0:
        return np.zeros((n, 3))
    order = np.argsort(luma(pixels), kind="stable")
    idx = ((np.arange(n) + 0.5) * len(pixels) / n).astype(int)
    return pixels[order][idx]


def emd(a, b):
    """earth mover's distance between two equal-sized samples of Lab colours (lightness counted half)"""
    w = np.array([EMD_L, 1.0, 1.0])
    cost = np.sqrt((((a[:, None, :] - b[None, :, :]) * w) ** 2).sum(-1))
    r, c = linear_sum_assignment(cost)
    return float(cost[r, c].mean())


def thumbnail(rgb, alpha, nx=4, ny=5):
    """the picture's box in ny x nx cells: coverage and mean Lab colour of each"""
    ys, xs = np.nonzero(alpha)
    if len(ys) == 0:
        return np.zeros((ny, nx)), np.zeros((ny, nx, 3))
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    cov = np.zeros((ny, nx))
    col = np.zeros((ny, nx, 3))
    L = lab(rgb)
    for j in range(ny):
        for i in range(nx):
            ya, yb = y0 + (y1 - y0) * j // ny, y0 + max((y1 - y0) * (j + 1) // ny, (y1 - y0) * j // ny + 1)
            xa, xb = x0 + (x1 - x0) * i // nx, x0 + max((x1 - x0) * (i + 1) // nx, (x1 - x0) * i // nx + 1)
            cell = alpha[ya:yb, xa:xb]
            cov[j, i] = cell.mean()
            if cell.any():
                col[j, i] = L[ya:yb, xa:xb][cell].mean(0)
    return cov, col


def layout_distance(t1, t2):
    (c1, l1), (c2, l2) = t1, t2
    both = np.minimum(c1, c2)
    colour = (np.sqrt((((l1 - l2) * np.array([0.5, 1, 1])) ** 2).sum(-1)) * both).sum() / max(1e-6, both.sum())
    return float(colour + 25.0 * np.abs(c1 - c2).mean())


def material(L, m):
    """texture of the shading inside a region: [grain (neighbour difference over spread), seams (share of dark
    pixels), shine (share of bright pixels), contrast]"""
    if m.sum() < 8:
        return np.zeros(4)
    diffs = []
    for dy, dx in ((0, 1), (1, 0)):
        both = m & np.roll(np.roll(m, dy, 0), dx, 1)
        diffs.append(np.abs(L - np.roll(np.roll(L, dy, 0), dx, 1))[both])
    d = np.concatenate(diffs)
    v = L[m]
    med = max(1.0, float(np.median(v)))
    return np.array([float(np.mean(d) / max(8.0, np.std(v))), float((v < 0.6 * med).mean()),
                     float((v > 1.3 * med).mean()), float(np.std(v) / med)])


# ------------------------------------------------------------------ the item's icon

def icon_info(sprites, entry):
    key = ("icon", entry["id"])
    if key in _cache:
        return _cache[key]
    from paperdoll_kit import icon
    a = np.array(icon(sprites, entry["id"])).astype(np.float32)
    alpha = a[..., 3] > 0
    rgb = a[..., :3]
    keep = inner(alpha, rgb)
    if keep.sum() < 10:
        keep = alpha
    L = luma(rgb)
    ys, xs = np.nonzero(alpha)
    h, w = ys.max() - ys.min() + 1, xs.max() - xs.min() + 1
    rows = alpha[ys.min():ys.max() + 1, xs.min():xs.max() + 1].sum(1).astype(float)
    q = max(1, len(rows) // 4)
    middle = max(1.0, float(np.median(rows[q:3 * q])))
    shape = np.array([h / max(1, w),                       # long: a robe to the feet
                      rows[:q].max() / middle,             # shoulders wider than the chest: pauldrons
                      alpha.sum() / float(h * w),          # bulk: how much of its box it fills
                      np.median(rows[3 * q:]) / middle])   # flare: a skirt wider at the hem
    info = {"pixels": lab(stratified(rgb[keep])), "thumb": thumbnail(rgb, keep),
            "material": material(L, ndimage.binary_erosion(alpha)), "shape": shape,
            "colours": M.icon_colours(sprites, entry["id"])}
    _cache[key] = info
    return info


# ------------------------------------------------------------------ a mould

def mould_shape(sprites, c):
    """the mould's own shape, whatever its colours: [skirt, pauldrons, bulk, flare] and its material"""
    key = ("mshape", c)
    if key in _cache:
        return _cache[key]
    import paperdoll_v4_retrieval_body as V
    mould = mould_of(c)
    skirt, pads, bulk, flare, mats = 0.0, 0.0, 0.0, 0.0, []
    for frame in (SOUTH, EAST, WEST):
        pic, ch = piece(sprites, mould, frame)
        on = pic[..., 3] > 0
        fig, zones = citizen(sprites, frame)
        torso = max(1, int((on & (zones == BODY)).sum()))
        skirt += (on & (zones == LEGS)).sum() / torso
        outside = on & ~fig
        bulk += outside.sum() / max(1, on.sum())
        j = V.joints()[frame]
        gy, gx = np.mgrid[0:64, 0:64]
        for side in "lr":
            s = j[side + "_shoulder"]
            pads += float((outside & ((gx + 0.5 - s[0]) ** 2 + (gy + 0.5 - s[1]) ** 2 < 4.5 ** 2)).sum())
        rows = on.sum(1)
        rows = rows[rows > 0].astype(float)
        flare += rows[-3:].mean() / max(1.0, float(np.median(rows)))
        # the material of the template: grey under the masks, the baked colours as they are
        mats.append(material(luma(pic[..., :3].astype(float)), ndimage.binary_erosion(on)))
    out = (np.array([skirt / 3, pads / 3, bulk / 3, flare / 3]), np.mean(mats, 0))
    _cache[key] = out
    return out


def painted(sprites, c, colours, channels):
    """the mould facing south (and east, west) in these colours: Lab sample of its pixels, its thumbnail"""
    mould = mould_of(c)
    cmap = {ch: colours[min(i, len(colours) - 1)] for i, ch in enumerate(channels)}
    px = []
    thumb = None
    for frame in (SOUTH, EAST, WEST):
        pic, ch = piece(sprites, mould, frame)
        out = M.paint(pic, ch, cmap)
        on = out[..., 3] > 0
        rgb = out[..., :3].astype(float)
        keep = inner(on, rgb)
        px.append(rgb[keep])
        if frame == SOUTH:
            thumb = thumbnail(rgb, keep)
    px = np.concatenate(px) if px else np.zeros((0, 3))
    return lab(stratified(px)), thumb


# ------------------------------------------------------------------ ranks: icons and moulds on one scale

def zscores(rows):
    rows = np.asarray(rows, float)
    mu, sd = rows.mean(0), rows.std(0)
    return lambda v: (np.asarray(v, float) - mu) / np.where(sd > 1e-6, sd, 1.0)


def scalers(sprites, entries):
    """the icons' and the moulds' features on one scale: each measured in its own population's spread"""
    if "scalers" not in _cache:
        ish = [icon_info(sprites, e)["shape"] for e in entries]
        imat = [icon_info(sprites, e)["material"] for e in entries]
        ms = [mould_shape(sprites, c) for c in candidates()]
        _cache["scalers"] = (zscores(ish), zscores(imat), zscores([m[0] for m in ms]), zscores([m[1] for m in ms]))
    return _cache["scalers"]


# shape: the icon's [long, pauldrons, bulk, flare] against the mould's [skirt, pauldrons, bulk, flare]
SHAPE_W = np.array([1.0, 0.6, 0.3, 0.3])
MAT_W = np.array([1.0, 0.6, 0.4, 0.5])


# ------------------------------------------------------------------ the choice

def prior(entry, c):
    """the cost the name puts on a candidate (None: not allowed)"""
    from paperdoll_kit import words
    kind = M.kind_of(entry)
    table = PRIOR.get(kind, PRIOR["plate"])
    if kind in ("robe", "dress") and not c[4]:
        return None  # a robe must be a robe: only donors with a skirt
    if kind == "cape" and c[2] != "robe":
        return None  # a cape must hang from the shoulders to the calves
    if kind != "cape" and c[3] == "cape":
        return None
    cost = table.get(c[3])
    if cost is None:
        return None
    for keys, moves in WORD_HINTS:
        if any(words(entry["name"], k) for k in keys):
            cost += moves.get(c[3], 0.0)
    return cost


def assignments(colours, nch):
    """ways to give the mould's channels (largest first) the item's colours: the default (in order) first"""
    n = min(nch, 3)
    if n == 0:
        return [list(colours)]
    out, seen = [], set()
    for combo in itertools.chain([tuple(colours[min(i, len(colours) - 1)] for i in range(n))],
                                 itertools.product(colours, repeat=n)):
        if combo[0] not in colours[:2] or combo in seen:
            continue
        if len(set(combo)) < min(len(set(colours)), n, 2):
            continue
        seen.add(combo)
        out.append(list(combo))
    return out


def choose(sprites, entry, entries=None, top=6):
    """the best mould for a body item: (score, row, ranking [(score, mould, parts)])"""
    entries = entries or [entry]
    info = icon_info(sprites, entry)
    zi_shape, zi_mat, zm_shape, zm_mat = scalers(sprites, entries)
    ish, imat = zi_shape(info["shape"]), zi_mat(info["material"])
    colours = info["colours"]
    first = []
    for c in candidates():
        p = prior(entry, c)
        if p is None:
            continue
        ms, mm = mould_shape(sprites, c)
        shape = float((SHAPE_W * np.abs(zm_shape(ms) - ish)).sum() / SHAPE_W.sum())
        mat = float((MAT_W * np.abs(zm_mat(mm) - imat)).sum() / MAT_W.sum())
        order = order_of(sprites, mould_of(c))
        pix, thumb = painted(sprites, c, colours, order)
        col = emd(pix, info["pixels"]) / 10.0
        lay = layout_distance(thumb, info["thumb"]) / 10.0
        parts = {"prior": p, "colour": col, "layout": lay, "material": mat, "shape": shape}
        first.append((score_of(parts), c, parts, colours, order))
    first.sort(key=lambda x: x[0])
    # the best few: which colour on which channel
    best = []
    for s, c, parts, cols, order in first[:top]:
        cols = [cols[min(i, len(cols) - 1)] for i in range(max(len(order), 1))]
        for combo in assignments(colours, len(order))[1:]:
            full = combo + [combo[0]] * (len(order) - len(combo))
            pix, thumb = painted(sprites, c, full, order)
            p2 = dict(parts, colour=emd(pix, info["pixels"]) / 10.0, layout=layout_distance(thumb, info["thumb"]) / 10.0)
            if score_of(p2) < s - 0.05:
                s, parts, cols = score_of(p2), p2, full
        # then each channel's shade: the same hue in the palette's other rows (a red on a light template turns
        # pink, a gold olive: a darker or more saturated row may look more like the icon on this mould)
        for i in range(min(3, len(order))):
            for row in range(7):
                trial = list(cols)
                trial[i] = row * 19 + cols[i] % 19
                if trial[i] == cols[i]:
                    continue
                pix, thumb = painted(sprites, c, trial, order)
                p2 = dict(parts, colour=emd(pix, info["pixels"]) / 10.0,
                          layout=layout_distance(thumb, info["thumb"]) / 10.0)
                if score_of(p2) < s - 0.03:
                    s, parts, cols = score_of(p2), p2, trial
        best.append((s, c, parts, cols, order))
    best.sort(key=lambda x: x[0])
    s, c, parts, cols, order = best[0]
    row = {"look": c[0], "addons": list(c[1]), "region": c[2], "colours": [int(x) for x in cols],
           "channels": [int(x) for x in order]}
    ranking = [(round(b[0], 3), mould_of(b[1]), {k: round(v, 2) for k, v in b[2].items()}) for b in best]
    return s, row, ranking


def score_of(parts):
    return (parts["prior"] + W_COLOUR * parts["colour"] + W_LAYOUT * parts["layout"]
            + W_MATERIAL * parts["material"] + W_SHAPE * parts["shape"])


# ------------------------------------------------------------------ the table and the engine

def load_table(path=TABLE):
    if "table" not in _cache:
        _cache["table"] = json.load(open(path)) if os.path.exists(path) else {}
    return _cache["table"]


def make_x5(sprites, entry):
    """the body item's mould from this table (paperdoll_molds.make_mould on it), or None (not a body item, or no
    row: the live engine keeps it)"""
    if entry.get("slot") != "body":
        return None
    table = load_table()
    if str(entry["id"]) not in table:
        return None
    return M.make_mould(sprites, entry, table)


def build(sprites, entries, path=TABLE, log=print):
    hand = M.load_table()
    bodies = [e for e in entries if e["slot"] == "body"]
    table = {}
    for e in bodies:
        if str(e["id"]) in hand and hand[str(e["id"])]["region"] in ("body", "robe"):
            table[str(e["id"])] = dict(hand[str(e["id"])], hand=True)
            continue
        if e["id"] in PINNED:
            look, addons, region = PINNED[e["id"]]
            table[str(e["id"])] = {"look": look, "addons": list(addons), "region": region, "pinned": True}
            continue
        s, row, ranking = choose(sprites, e, bodies)
        row["score"] = round(s, 3)
        table[str(e["id"])] = row
        log("%d %-30s %s | %s" % (e["id"], e["name"][:30], row["look"], " ".join(
            "%d%s:%.2f" % (r[1][0], "r" if r[1][2] == "robe" else "", r[0]) for r in ranking[:4])))
    json.dump(table, open(path, "w"), indent=1, sort_keys=True)
    _cache.pop("table", None)
    return table


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("things")
    ap.add_argument("pb2")
    ap.add_argument("--items", default="/home/user/brevesotserv/data/items/items.xml")
    ap.add_argument("--ids", default="")
    ap.add_argument("--out", default=TABLE)
    args = ap.parse_args()
    sys.path.insert(0, args.pb2)
    from tibia_sprites import TibiaSprites
    from paperdoll_kit import catalog
    sp = TibiaSprites(args.things, args.pb2)
    entries = catalog(sp, args.items)
    if args.ids:
        want = {int(x) for x in args.ids.split(",")}
        bodies = [e for e in entries if e["slot"] == "body"]
        for e in bodies:
            if e["id"] in want:
                s, row, ranking = choose(sp, e, bodies)
                print(e["id"], e["name"], M.kind_of(e), row)
                for r in ranking:
                    print("   ", r)
    else:
        build(sp, entries, args.out)
