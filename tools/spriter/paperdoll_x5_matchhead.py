# Paper doll x5 "matchhead": every head item's MOULD (paperdoll_molds, region "head") chosen by LOOK among the 124
# headgears of the curated library (tibia-headgear-v4.npz), not by a keyword of its name.
#
# For an item, every headgear of the library is painted as the client would paint it for that item
# (paperdoll_molds.Moulded: the grey templates times the item's icon colours, baked pixels kept) and scored against
# the item's icon:
#   shape    the retrieval engine's description (paperdoll_v4_retrieval_head: IconInfo vs donor_desc): silhouette
#            IoU, aspect, what sticks out (horns, wings, crest), a closed or open face, a brim, a pointed top, and
#            the donor's own oddities (ornate, a mantle, a pattern, a face inside the hood);
#   colour   the painted headgear's pixels against the icon's in Lab: colours the donor brings that the icon does
#            not have (a baked gold, a baked green), colours of the icon the donor cannot show, and how the area
#            is shared between the icon's colour groups (a grey helmet with a small red plume must not come out
#            half red);
#   name     a prior only: a word of the name (hat, hood, crown, mask, horn...) makes the donors of its family
#            cheaper; a donor the name names (golden helmet, santa, dragon...) cheaper still.
# The best scores were then looked at by eye, side by side (sheets in $S/pd/x5/matchhead/cand_*.png) and where the
# eye disagreed the pick is set in LOOKED (each with the reason).
#
#   python paperdoll_x5_matchhead.py table           writes paperdoll_x5_matchhead.json (all head items)
#   python paperdoll_x5_matchhead.py rank ID,ID      the top candidates with their scores
#   make_x5(sprites, entry) -> paperdoll_molds.Moulded from the table (for compare.py), or None
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = os.path.join(HERE, "paperdoll_x5_matchhead.json")
STAND_S, STAND_E = (2, False, 0, False), (1, False, 0, False)
_cache = {}


def library_moulds():
    """the 124 headgears as moulds: [(look, addons)] in library order, with their kind and name"""
    if "moulds" not in _cache:
        import paperdoll_molds as M
        with np.load(M.HEAD_LIBRARY) as f:
            keys, kinds, names = f["keys"], f["kinds"], f["names"]
        out = []
        for (look, bits), kind, name in zip(keys, kinds, names):
            addons = tuple(a for a in range(3) if int(bits) & (1 << a))
            out.append({"look": int(look), "addons": addons, "kind": str(kind), "name": str(name)})
        _cache["moulds"] = out
    return _cache["moulds"]


# ------------------------------------------------------------------ colour

def _lab(rgb):
    import paperdoll_molds as M
    return M._lab(rgb)


def icon_pixels(sprites, item):
    from outfit_parts import luma
    from paperdoll_kit import icon
    a = np.array(icon(sprites, item)).astype(np.float32)
    px = a[a[..., 3] > 0][:, :3]
    keep = px[luma(px) > 38]
    return keep if len(keep) >= 8 else px


def render_pixels(picture):
    from outfit_parts import luma
    px = picture[picture[..., 3] > 0][:, :3].astype(np.float32)
    keep = px[luma(px) > 38]
    return keep if len(keep) >= 4 else px


def colour_cost(icon_px, icon_lab, centres, icon_share, render_px):
    """(foreign, missing, shares): the mean Lab distance of the render's pixels to the icon's colours, of the
    icon's colours to the render's, and the L1 distance of the area shares over the icon's colour groups"""
    if len(render_px) == 0:
        return 1.0, 1.0, 1.0
    rl = _lab(render_px)
    w = np.array([0.6, 1.0, 1.0])  # brightness matters less: a template's ramp is not the icon's
    d = np.sqrt((((rl[:, None, :] - icon_lab[None, :, :]) * w) ** 2).sum(-1))
    foreign = float(np.minimum(d.min(1), 60).mean()) / 40.0
    missing = float(np.minimum(d.min(0), 60).mean()) / 40.0
    dc = np.sqrt((((rl[:, None, :] - centres[None]) * w) ** 2).sum(-1))
    share = np.bincount(dc.argmin(1), minlength=len(centres)) / float(len(rl))
    return foreign, missing, float(np.abs(share - icon_share).sum()) / 2.0


def icon_colour_groups(icon_px, k=4):
    from paperdoll_kit import clusters
    labels, _ = clusters(icon_px, min(k, len(icon_px)))
    lab = _lab(icon_px)
    centres, share = [], []
    for g in range(labels.max() + 1):
        sel = labels == g
        if sel.sum() == 0:
            continue
        centres.append(lab[sel].mean(0))
        share.append(sel.sum() / float(len(labels)))
    return np.array(centres), np.array(share)


def fit_colours(sprites, item, mould, permute=True):
    """the palette colours (in the mould's channel order) that make the painted mould look most like the icon:
    every channel is given each of the icon's colour groups in turn, the palette colour for it chosen so that the
    channel's own grey template times it lands on the group's mean colour (a dark template takes a lighter colour);
    the assignment whose painting is nearest the icon (colour_cost) wins. None when the mould has no channel."""
    import itertools
    import paperdoll_molds as M
    from paperdoll_kit import clusters
    from outfit_parts import luma
    mould = (mould[0], tuple(mould[1]), "head")
    order = M.channel_order(sprites, mould)
    if not order:
        return None
    icon_px = icon_pixels(sprites, item)
    labels, _ = clusters(icon_px, min(4, len(icon_px)))
    groups = []
    for g in range(labels.max() + 1):
        sel = labels == g
        if sel.sum() >= max(4, 0.04 * len(icon_px)):
            groups.append((sel.sum(), icon_px[sel].mean(0)))
    groups = [rgb for n, rgb in sorted(groups, key=lambda t: -t[0])][:4]
    pal = M.palette_rgb()
    pal_lab = _lab(pal)
    pieces = [M.piece(sprites, mould, f) for f in (STAND_S, STAND_E)]
    choice = {}
    for c in order:
        tem = np.concatenate([p[ch == c][:, :3] for p, ch in pieces]).astype(float)
        tem = tem[luma(tem) > 20] if (luma(tem) > 20).sum() >= 3 else tem
        tmean = tem.mean(0)
        painted = _lab(np.clip(tmean[None, :] * pal / 255.0, 0, 255))
        for gi, rgb in enumerate(groups):
            d = ((painted - _lab(rgb)[None]) ** 2).sum(-1)
            choice[(c, gi)] = int(np.argmin(d))
    icon_lab = _lab(np.unique(icon_px, axis=0))
    centres, ishare = icon_colour_groups(icon_px)
    best = None
    combos = itertools.product(range(len(groups)), repeat=len(order)) if permute else \
        [tuple(min(i, len(groups) - 1) for i in range(len(order)))]
    for combo in combos:
        colours = {c: choice[(c, gi)] for c, gi in zip(order, combo)}
        px = np.concatenate([render_pixels(M.paint(p, ch, colours)) for p, ch in pieces])
        f, m, s = colour_cost(icon_px, icon_lab, centres, ishare, px)
        cost = W_FOREIGN * f + W_MISSING * m + W_SHARE * s
        if best is None or cost < best[0]:
            best = (cost, [colours[c] for c in order])
    return best[1]


# ------------------------------------------------------------------ the name, a prior only

def name_kinds(entry, info):
    """the donor kinds the name points to (a soft prior), or None: no mould at all (glasses, a monocle)"""
    import paperdoll_v4_retrieval_head as R
    name = entry["name"].lower()
    if R.words(name, "monocle", "goggles", "spectacles", "glasses"):
        return None
    if R.words(name, "crown", "tiara", "circlet", "diadem", "headband", "wreath", "laurel", "regalia",
               "headdress") and not R.words(name, "helmet", "helm"):
        return {"crown"}
    if R.words(name, "earmuff", "earmuffs"):
        return None  # two muffs on a band: no headgear of the library is like them (the live engine keeps them)
    if R.words(name, "golden"):
        return {"closed", "horned", "crown"}
    return R.item_kinds(entry, info) or {"closed", "open", "hood", "hat"}


# ------------------------------------------------------------------ scoring

W_SHAPE, W_FOREIGN, W_MISSING, W_SHARE, W_KIND, W_HINT = 1.0, 0.9, 0.5, 0.6, 0.6, 0.8


def score_all(sprites, entry):
    """every library headgear for an item, best first: [(score, mould dict, parts dict)]"""
    import paperdoll_molds as M
    import paperdoll_v4_retrieval_head as R
    info = R.IconInfo(sprites, entry["id"])
    kinds = name_kinds(entry, info)
    if kinds is None:
        return []
    if kinds & R.HELMETS and "brim" in info.flags:
        kinds = kinds | {"brim", "hat"}
    hinted = [look for word, look in R.HINTS if word in entry["name"].lower()]
    icon_px = icon_pixels(sprites, entry["id"])
    icon_lab = _lab(np.unique(icon_px, axis=0))
    centres, ishare = icon_colour_groups(icon_px)
    colours = M.icon_colours(sprites, entry["id"])
    donors = R.library(sprites)
    out = []
    for mould, donor in zip(library_moulds(), donors):
        desc = R.donor_desc(sprites, donor)
        shape = R.distance(info, desc, donor)
        layer = M.Moulded(sprites, (mould["look"], mould["addons"], "head"), colours)
        px = np.concatenate([render_pixels(layer.frame(STAND_S)), render_pixels(layer.frame(STAND_E))])
        foreign, missing, share = colour_cost(icon_px, icon_lab, centres, ishare, px)
        kind = 0.0 if mould["kind"] in kinds else W_KIND
        hint = -W_HINT if mould["look"] in hinted else 0.0
        total = W_SHAPE * shape + W_FOREIGN * foreign + W_MISSING * missing + W_SHARE * share + kind + hint
        out.append((total, mould, {"shape": shape, "foreign": foreign, "missing": missing, "share": share,
                                   "kind": kind, "hint": hint}))
    out.sort(key=lambda t: t[0])
    return out


# ------------------------------------------------------------------ looked at by eye: where the scores were overruled
# item id -> (look, addons, colour fit: None (the live icon colours) | 'tone' | 'perm', why)
LOOKED = {
    139: (884, (2,), None, "a lamp on a dome: the Arena Champion's crest reads as the lamp, a brown closed dome"),
    875: (884, (2,), None, 'as 139'),
    828: (133, (2,), None, "a headband: the Summoner's thin ring"),
    829: (699, (2,), None, "a face mask with hair: the Spirit Caller's mask"),
    830: (957, (1,), 'perm', "a plain open hood (the Trophy Hunter's), olive"),
    894: (273, (2,), None, "the jester's own hat"),
    3011: (138, (2,), None, "a big crown: the Mage's crown with its prongs"),
    3022: (133, (2,), None, 'a thin ring with a gem'),
    3210: (132, (2,), 'tone', "a top hat: the Nobleman's (the dome of the Wayfarer read as a mushroom)"),
    3226: (963, (0,), None, 'an open coif-helmet'),
    3229: (1713, (2,), None, 'black and gold with curved horns'),
    3230: (1713, (2,), None, 'as 3229'),
    3351: (970, (0,), None, 'hand-set, kept: the Nightmare\'s visor brings a baked cyan glass the steel helmet has not'),
    3352: (963, (0,), None, 'a coif with the face open'),
    3353: (970, (0,), None, 'a round closed helmet'),
    3354: (1776, (2,), None, 'a conical hat with a brim'),
    3355: (129, (1,), None, 'a leather hood (hand-set, kept)'),
    3356: (541, (2,), None, "dark with horns and gold (the Demon's)"),
    3365: (1210, (2,), None, 'the golden helmet'),
    3367: (1713, (2,), None, "dark iron with big horns (the Knight's horned helm comes out all white)"),
    3368: (1831, (2,), None, 'wings at the sides'),
    3369: (970, (0,), None, 'a round closed bascinet'),
    3373: (512, (1,), None, 'dark, spikes flaring at the top'),
    3374: (970, (0,), None, 'a closed iron helm (the Nightmare\'s cyan glass reads as a diving visor)'),
    3375: (970, (0,), None, 'a closed iron helm'),
    3376: (1050, (2,), None, 'a small studded closed helm'),
    3384: (1713, (2,), None, 'black, horned, gold trim (was a white open dome)'),
    3385: (1331, (2,), None, 'hand-set, kept'),
    3387: (541, (2,), None, 'hand-set, kept'),
    3390: (131, (2,), None, 'white horns out to the sides'),
    3391: (268, (1,), None, 'closed, a cross visor'),
    3392: (884, (2,), 'tone', 'a closed helmet with a crest on top, gold and red'),
    3393: (970, (0,), None, 'a closed helmet (purple)'),
    3395: (138, (2,), None, 'gold, ornate, flaring'),
    3396: (963, (0,), None, 'hand-set, kept'),
    3400: (1288, (2,), None, "the dragon slayer's helm"),
    3403: (698, (2,), None, 'a tribal mask'),
    3405: (1415, (2,), None, 'a tall pointed helmet'),
    3406: (138, (2,), None, 'upright prongs (feathers)'),
    3407: (138, (2,), None, 'a tiara with prongs'),
    3408: (1288, (2,), None, 'green, with a crest of stalks (was a white skull)'),
    3573: (431, (0,), None, "a blue pointed wizard's hat"),
    3574: (146, (2,), None, 'the turban'),
    3575: (1270, (0,), 'perm', 'a hood (was the spiky Brotherhood hood)'),
    3576: (151, (2,), None, 'a cap with a peak'),
    5460: (268, (1,), None, 'a diving helmet: a closed helmet with a glass visor'),
    5741: (145, (2,), None, 'a white skull'),
    5903: (141, (2,), None, 'a pointed hat with a brim and a red gem'),
    5917: (151, (2,), None, 'the bandana'),
    6096: (155, (2,), None, 'the pirate hat'),
    6531: (1382, (1,), None, 'the santa hat'),
    6578: (431, (0,), 'perm', 'a cone, red and gold'),
    7458: (251, (2,), None, 'a fur hood (black and white)'),
    7461: (131, (2,), None, 'horns out to the sides'),
    7462: (131, (2,), None, 'white, horns out to the sides'),
    7992: (431, (0,), None, 'a red pointed hat'),
    8864: (1210, (2,), None, 'a gold face plate'),
    9013: (133, (2,), None, 'a ring (wreath)'),
    9103: (141, (2,), None, 'a pointed hat with a brim (dark)'),
    9221: (133, (2,), None, 'a ring (wreath)'),
    9374: (1575, (2,), None, 'nothing closer (a cake), kept'),
    9381: (1127, (2,), None, 'the pumpkin'),
    9382: (1050, (2,), None, 'nothing closer (flowers), kept'),
    9399: (268, (1,), None, 'as the steel helmet'),
    9653: (141, (2,), None, 'a black witch hat with a brim'),
    10385: (1489, (1,), None, 'hand-set, kept'),
    10451: (1776, (2,), None, 'a conical hat with a brim'),
    11585: (268, (1,), None, 'as 5460'),
    11674: (133, (2,), None, 'a thin ring (the snake)'),
    11689: (1210, (2,), None, 'a gold closed helmet (was the green dragon helm)'),
    11700: (1776, (2,), None, 'a flat conical hat'),
    12599: (970, (0,), None, 'a round closed cap-helmet, red'),
    13995: (1489, (1,), None, 'a closed helmet with a cage visor and gold'),
    14258: (1489, (1,), None, 'as 13995'),
    16104: (957, (1,), None, 'a hood'),
    16109: (1713, (2,), None, 'horned (gold horns, blue)'),
    17852: (1713, (2,), None, 'horned'),
    20184: (963, (0,), None, 'an open dome'),
    21165: (152, (1,), None, 'a round cap'),
    21892: (970, (0,), None, 'a round closed red helmet'),
    22062: (899, (2,), None, "the wolf's head"),
    22192: (1722, (2,), None, 'a wooden face mask'),
    22754: (1205, (2,), None, 'a dark helmet-hood'),
    22757: (577, (1,), None, 'a red hood'),
    23474: (133, (2,), None, 'a ring with gems'),
    23475: (133, (2,), None, 'as 23474'),
    24397: (431, (0,), None, 'a pointed hat, red and white'),
    24405: (1831, (2,), None, 'wings'),
    25088: (145, (2,), None, 'a white face (was a brown mask)'),
    26187: (138, (2,), None, 'a crown with prongs (leaves)'),
    26188: (138, (2,), None, 'a crown with prongs (iron spikes)'),
    26189: (138, (2,), None, 'a crown with prongs'),
    26190: (138, (2,), None, 'a crown with prongs'),
    27647: (268, (1,), None, 'closed, a dark visor'),
    28714: (133, (2,), None, 'a thin ring'),
    28715: (963, (0,), None, 'a coif with the face open'),
    29427: (577, (1,), None, 'a dark wrap over the head'),
    30275: (138, (2,), None, 'a crown with prongs (flames)'),
    30276: (138, (2,), None, 'a crown with prongs (icicles)'),
    30397: (577, (1,), None, 'a hood'),
    31369: (1282, (1,), None, "a beaked mask: the falconer's bird head"),
    31370: (1489, (1,), None, 'a mask over the eyes'),
    31371: (145, (2,), None, 'a white face'),
    31372: (145, (2,), None, 'a pale face'),
    31577: (884, (2,), None, 'closed with a crest'),
    31582: (145, (2,), None, 'a skull'),
    32100: (1251, (2,), None, 'an alpine hat with a feather'),
    32630: (1270, (0,), 'perm', 'a ghostly hood, pale'),
    32925: (138, (2,), None, 'a crown (was the golden helmet)'),
    34156: (1415, (2,), 'perm', 'a pointed spangenhelm, steel grey'),
    36670: (431, (0,), None, 'a pointed cowl'),
    36671: (129, (1,), None, 'a hood (cyan trims)'),
    37164: (1713, (2,), None, 'big curved horns (was the golden helmet without horns)'),
    37336: (967, (0,), None, 'a white veil'),
    37609: (970, (0,), None, 'a round closed helmet, green'),
    39148: (268, (1,), None, 'closed with a visor'),
    39149: (1415, (2,), None, 'a pointed helmet'),
    39151: (1279, (2,), None, "ram's horns"),
    39153: (138, (2,), None, 'a crown with prongs (the Fiend Slayer\'s antlers stay pink: baked)'),
    40532: (1776, (2,), None, 'a dome with a wide brim'),
    40588: (1713, (2,), None, 'horned'),
    44636: (1245, (1,), None, 'a round dome with a small brim'),
    44637: (1776, (2,), None, 'a dome with a wide brim'),
    49531: (1808, (2,), None, 'a demon helm with horns up'),
    49532: (541, (2,), None, 'dark, horned (the Fiend Slayer\'s horns stay pink: baked)'),
    49533: (542, (2,), None, 'horns out to the sides'),
    49534: (541, (2,), None, 'dark, demonic'),
    50188: (1776, (2,), None, 'a wide conical hat'),
    50189: (1322, (2,), None, 'a horned demon face'),
    50190: (151, (2,), None, 'a bandana'),
    50193: (1776, (2,), None, 'a conical hat with a brim'),
    50194: (151, (2,), None, 'a bandana'),
    50274: (1776, (2,), None, 'a wide conical hat'),
    51260: (1322, (2,), None, 'a horned skull'),
    51261: (577, (1,), None, 'a red hood'),
    22088: (899, (2,), None, 'the wolf\'s head (as the werewolf helmet)'),
    22113: (899, (2,), None, 'the wolf\'s head (as the werewolf helmet)'),
    22114: (899, (2,), None, 'the wolf\'s head (as the werewolf helmet)'),
    22115: (899, (2,), None, 'the wolf\'s head (as the werewolf helmet)'),
    22116: (899, (2,), None, 'the wolf\'s head (as the werewolf helmet)'),
    22127: (899, (2,), None, 'the wolf\'s head (as the werewolf helmet)'),
    22128: (899, (2,), None, 'the wolf\'s head (as the werewolf helmet)'),
    22129: (899, (2,), None, 'the wolf\'s head (as the werewolf helmet)'),
    22130: (899, (2,), None, 'the wolf\'s head (as the werewolf helmet)'),
    22132: (899, (2,), None, 'the wolf\'s head (as the werewolf helmet)'),
    50191: (899, (2,), None, 'the wolf\'s head (as the werewolf helmet)'),
    50192: (899, (2,), None, 'the wolf\'s head (as the werewolf helmet)'),
}


def choose(sprites, entry):
    """the item's mould row for the table, or None"""
    if entry["id"] in LOOKED:
        look, addons, mode, why = LOOKED[entry["id"]]
        row = {"look": look, "addons": list(addons), "region": "head", "why": "looked: " + why}
        if mode:
            colours = fit_colours(sprites, entry["id"], (look, addons), permute=mode == "perm")
            if colours:
                row["colours"] = colours
        return row
    ranked = score_all(sprites, entry)
    if not ranked:
        return None
    score, mould, parts = ranked[0]
    return {"look": mould["look"], "addons": list(mould["addons"]), "region": "head",
            "why": "score %.2f (%s)" % (score, mould["name"])}


def load_table(path=TABLE):
    if "table" not in _cache:
        _cache["table"] = json.load(open(path)) if os.path.exists(path) else {}
    return _cache["table"]


def make_x5(sprites, entry):
    """the item worn as the mould of this table (paperdoll_molds.Moulded), or None"""
    if entry.get("slot") != "head":
        return None
    import paperdoll_molds as M
    row = load_table().get(str(entry["id"]))
    if not row:
        return None
    return M.make_mould(sprites, entry, {str(entry["id"]): row})


def _sprites():
    sys.path.insert(0, HERE)
    import paperdoll_all as A
    S = "/tmp/claude-0/-home-user/982a56b6-c70a-5d10-ad60-91d56c2c99f2/scratchpad"
    A._init("/home/user/brevesotserv-client/data/things/1525", S + "/mapper", os.path.join(HERE, "tibia-body.json"))
    return A._state["sprites"]


def head_entries(sprites):
    from paperdoll_kit import catalog
    return [e for e in catalog(sprites, "/home/user/brevesotserv/data/items/items.xml") if e["slot"] == "head"]


if __name__ == "__main__":
    sp = _sprites()
    entries = {e["id"]: e for e in head_entries(sp)}
    if sys.argv[1] == "table":
        table = {}
        for iid, e in entries.items():
            row = choose(sp, e)
            if row:
                table[str(iid)] = row
        json.dump(table, open(TABLE, "w"), indent=1)
        print(len(table), "rows ->", TABLE)
    elif sys.argv[1] == "rank":
        for iid in [int(x) for x in sys.argv[2].split(",")]:
            print(iid, entries[iid]["name"])
            for score, m, p in score_all(sp, entries[iid])[:8]:
                print("  %.2f %5d%-6s %-8s %-22s %s" % (score, m["look"], "+" + "".join(map(str, m["addons"])), m["kind"],
                                                       m["name"], " ".join("%s=%.2f" % kv for kv in p.items())))
