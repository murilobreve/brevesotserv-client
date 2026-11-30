# Paper dolls by MOULDS: no shape is made up from the item's icon. Every layer is a piece of an official
# outfit (drawn by Tibia's artists, in all 72 frames, on the Citizen's skeleton like our body) painted the
# way the client paints outfits: the piece's grey template times a colour of the outfit palette, one colour
# per mask channel (head, body, legs, feet), the item giving 2 to 4 colours taken from its icon. The item's
# identity comes from its colours and the mould's silhouette; its look is Tibia's own.
#
#   mould  = (look, addons, region)
#            region: "head"  the headgear of an addon (the curated library of paperdoll_v4_retrieval_head)
#                    "body"  the donor's torso and arms (the Citizen's shirt zone)
#                    "robe"  the torso and the skirt (shirt and trousers zones)
#                    "legs"  the trousers zone, "feet" the shoes zone
#   colours = palette indices (0..132), the item's largest colour group first
#
# The table item -> mould is paperdoll_molds.json (written by hand or by the choose page; see molds_page.py).
#   python paperdoll_molds.py atlas <things> <pb2> <out dir>       the moulds of every donor, to choose from
import json
import os

import numpy as np

from outfit_parts import BODY, FEET, FRAMES, HEAD, LEGS, Anatomy, frame_of, grown, luma, mask_labels, outfit_colour

HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = os.path.join(HERE, "paperdoll_molds.json")
HEAD_LIBRARY = os.path.join(HERE, "tibia-headgear-v4.npz")
ZONES = {"body": (BODY,), "robe": (BODY, LEGS), "legs": (LEGS,), "feet": (FEET,)}
CHANNELS = (HEAD, BODY, LEGS, FEET)
REACH = 4  # how far past the Citizen's figure a mould may reach (pauldrons, a robe's flare)
_cache = {}


# ------------------------------------------------------------------ the palette

def palette_rgb():
    if "palette" not in _cache:
        _cache["palette"] = np.array([outfit_colour(i) for i in range(133)], float)
    return _cache["palette"]


def _lab(rgb):
    a = np.asarray(rgb, float) / 255.0
    a = np.where(a > 0.04045, ((a + 0.055) / 1.055) ** 2.4, a / 12.92)
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = a @ m.T / np.array([0.9505, 1.0, 1.089])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def nearest_colour(rgb):
    """the outfit palette index whose colour, on a light template (the grey of most outfit parts), gives rgb"""
    lifted = np.clip(np.asarray(rgb, float) * 1.25, 0, 255)  # templates are light greys, not white
    d = ((_lab(palette_rgb()) - _lab(lifted)) ** 2).sum(-1)
    return int(np.argmin(d))


def icon_colours(sprites, item_id, n=4):
    """the item's colours, its largest group first: palette indices (up to n, at least 2)"""
    from paperdoll_kit import clusters, icon
    picture = np.array(icon(sprites, item_id)).astype(np.float32)
    pixels = picture[picture[..., 3] > 0][:, :3]
    pixels = pixels[luma(pixels) > 38]  # the outline is not a colour of the item
    if len(pixels) < 8:
        pixels = picture[picture[..., 3] > 0][:, :3]
    labels, _ = clusters(pixels, min(n, 4))
    sizes = np.bincount(labels)
    out = []
    for group in np.argsort(-sizes):
        if sizes[group] < max(4, len(pixels) * 0.04):
            continue
        tone = pixels[labels == group]
        bright = tone[luma(tone) >= np.percentile(luma(tone), 60)]  # its lit side
        index = nearest_colour(bright.mean(0))
        if index not in out:
            out.append(index)
    while len(out) < 2:
        out.append(out[0] if out else 0)
    return out[:n]


# ------------------------------------------------------------------ the moulds

def zones(sprites, frame):
    if "anatomy" not in _cache:
        _cache["anatomy"] = Anatomy(sprites, 128)
    return _cache["anatomy"].zones(frame)


def compose(sprites, look, addons, frame):
    """an official outfit with its addons: picture (64x64x4) and mask channel per pixel (0: baked colour)"""
    picture = np.zeros((64, 64, 4), np.uint8)
    channel = np.zeros((64, 64), np.uint8)
    for addon in (0,) + tuple(addons):
        p = np.array(frame_of(sprites, look, frame, addon=addon, layer=0).convert("RGBA"))
        m = mask_labels(frame_of(sprites, look, frame, addon=addon, layer=1))
        sel = p[..., 3] > 0
        picture[sel] = p[sel]
        channel[sel] = m[sel]
    return picture, channel


def skin(sprites, picture, channel):
    from paperdoll_v4_retrieval_head import is_skin
    baked = (picture[..., 3] > 0) & (channel == 0)
    out = np.zeros(baked.shape, bool)
    if baked.any():
        out[baked] = is_skin(sprites, picture[baked][:, :3])
    return out


def head_library():
    if "heads" not in _cache:
        with np.load(HEAD_LIBRARY) as f:
            keys = [tuple(int(v) for v in k) for k in f["keys"]]
            _cache["heads"] = {k: i for i, k in enumerate(keys)}, f["frames"], list(f["names"])
    return _cache["heads"]


def piece(sprites, mould, frame):
    """one frame of a mould: picture (64x64x4 uint8) and its mask channel per pixel"""
    look, addons, region = mould
    if region == "head":
        index, frames, _ = head_library()
        key = (look, sum(1 << a for a in addons))
        f = frames[index[key], FRAMES.index(frame)]
        return f[..., :4].copy(), f[..., 4].copy()
    if region in ("legs", "feet"):
        # the lower body of the legs library (paperdoll_v4_retrieval_legs): trousers from the waist (the
        # Citizen's trousers zone starts below it), the boot with the shaft that climbs the shin
        import paperdoll_v4_retrieval_legs as L
        variants = L.library()["variants"]
        name = "+".join(str(a) for a in addons) or "0"
        variant = next((i for i, v in enumerate(variants) if int(v[0]) == look and v[2] == name), None)
        if variant is not None:
            picture, channel, legs, boot = L.regions(sprites, variant, frame)
            keep = (boot if region == "feet" else legs & ~boot) & (channel != L.SKIN)
            picture, channel = picture.copy(), channel.copy()
            picture[~keep] = 0
            channel[~keep | (channel > 4)] = 0
            return picture, channel
    picture, channel = compose(sprites, look, addons, frame)
    keep = (picture[..., 3] > 0) & np.isin(zones(sprites, frame), ZONES[region])
    keep &= ~skin(sprites, picture, channel)
    # what the donor holds (a weapon, a banner, a staff) is not his clothes: only what lies on the Citizen's
    # figure, grown by a few pixels (pauldrons, a robe's flare), and pieces touching it
    figure = np.array(frame_of(sprites, 128, frame).convert("RGBA"))[..., 3] > 0
    near = grown(figure, REACH)
    from scipy import ndimage
    pieces, count = ndimage.label(keep, structure=np.ones((3, 3)))
    for k in range(1, count + 1):
        part = pieces == k
        if (part & near).sum() < 0.7 * part.sum() or part.sum() <= 2:
            keep &= ~part
    keep &= near
    picture[~keep] = 0
    channel[~keep] = 0
    return picture, channel


def channel_order(sprites, mould):
    """the mould's colourable channels, the largest first (on the standing frame facing south)"""
    _, channel = piece(sprites, mould, (2, False, 0, False))
    counts = [(int((channel == c).sum()), c) for c in CHANNELS]
    return [c for n, c in sorted(counts, reverse=True) if n >= 3]


def paint(picture, channel, colours):
    """the client's outfit colouring: a masked pixel is its grey times the palette colour of its channel"""
    out = picture.astype(np.float32)
    rgb = palette_rgb()
    for c, index in colours.items():
        sel = channel == c
        out[sel, :3] = out[sel, :3] * rgb[index] / 255.0
    return out.astype(np.uint8)


class Moulded:
    """a layer: a mould painted in the item's colours (.frame(f) -> 64x64x4, as the carried items)"""
    on_top = {0: True, 1: True, 2: True, 3: True}

    def __init__(self, sprites, mould, colours, channels=None):
        self.sprites, self.mould = sprites, tuple(mould[:2]) + (mould[2],)
        order = channels or channel_order(sprites, self.mould)
        self.colours = {c: colours[min(i, len(colours) - 1)] for i, c in enumerate(order)}
        self.archetype = "mould %d%s %s" % (mould[0], "+" + "".join(map(str, mould[1])) if mould[1] else "",
                                             mould[2])
        self._frames = {}

    def frame(self, f):
        if f not in self._frames:
            picture, channel = piece(self.sprites, self.mould, f)
            self._frames[f] = paint(picture, channel, self.colours)
        return self._frames[f]


# ------------------------------------------------------------------ the mould of an item, by its kind

# pools of moulds by kind; an item takes one of its kind's pool (by its id, so items alike vary a little)
H = lambda look, addon: (look, (addon,), "head")  # noqa: E731  a headgear of the library: look, its addon
HEAD_POOLS = {
    "closed": [H(970, 0), H(268, 1), H(1331, 2), H(1489, 1), H(1050, 2), H(884, 2)],
    "open": [H(963, 0), H(1662, 2)],
    "horned": [H(131, 2), H(1713, 2), H(1808, 2)],
    "demon": [H(541, 2), H(1808, 2)],
    "dragon": [H(1288, 2)],
    "golden": [H(1210, 2)],
    "winged": [H(1831, 2)],
    "crown": [H(133, 2), H(138, 2)],
    "hat": [H(130, 2), H(141, 2), H(1384, 1)],
    "hood": [H(278, 2), H(129, 1), H(577, 1), H(683, 2), H(1205, 2)],
    "mask": [H(154, 1), H(698, 2), H(1722, 2)],
    "skull": [H(145, 2), H(1322, 2)],
    "turban": [H(146, 2), H(288, 2)],
    "brim": [H(367, 2), H(1776, 2), H(1575, 2)],
    "cap": [H(152, 1), H(151, 2)],
    "pirate": [H(155, 2)],
    "jester": [H(270, 2)],
    "animal": [H(899, 2), H(1206, 2)],
    "pumpkin": [H(1127, 2)],
    "santa": [H(1382, 1)],
}
B = lambda look, region="body", addons=(): (look, tuple(addons), region)  # noqa: E731
BODY_POOLS = {
    "robe": [B(130, "robe"), B(133, "robe"), B(968, "robe"), B(964, "robe"), B(144, "robe"), B(1384, "robe")],
    "dress": [B(133, "robe"), B(130, "robe"), B(968, "robe")],
    "coat": [B(1243, "robe"), B(1460), B(1612), B(1568)],
    "cape": [B(289, "robe", (1, 2)), B(1292, "robe", (1, 2))],
    "leather": [B(129), B(972), B(1575), B(1809)],
    "cloth": [B(974), B(151), B(132), B(966), B(146), B(1449)],
    "fur": [B(251), B(1500), B(1161)],
    "scale": [B(1288), B(1444), B(1618)],
    "golden": [B(1210)],
    "plate": [B(134), B(970), B(131), B(633), B(1713), B(1725), B(268), B(1489), B(1722)],
}
LEGS_POOLS = {
    "skirt": [B(130, "legs"), B(133, "legs"), B(146, "legs")],
    "cloth": [B(974, "legs"), B(129, "legs"), B(132, "legs"), B(151, "legs"), B(1449, "legs")],
    "leather": [B(129, "legs"), B(972, "legs")],
    "fur": [B(251, "legs")],
    "scale": [B(1288, "legs")],
    "golden": [B(1210, "legs")],
    "plate": [B(134, "legs"), B(970, "legs"), B(131, "legs"), B(633, "legs"), B(1713, "legs"), B(268, "legs")],
}
FEET_POOLS = {
    "shoes": [B(974, "feet"), B(130, "feet"), B(146, "feet")],
    "boots": [B(129, "feet"), B(972, "feet"), B(151, "feet"), B(132, "feet")],
    "fur": [B(251, "feet")],
    "scale": [B(1288, "feet")],
    "golden": [B(1210, "feet")],
    "metal": [B(134, "feet"), B(970, "feet"), B(131, "feet"), B(633, "feet")],
}


def _has(name, *words):
    import re
    return any(re.search(r"\b" + w, name) for w in words)


def kind_of(entry):
    """the kind of an item (a key of its slot's pools), or None: no mould fits it (the live engine draws it)"""
    name, slot = entry["name"].lower(), entry["slot"]
    if slot == "head":
        if _has(name, "glasses", "spectacles", "monocle"):
            return None
        for kind, words in (("santa", ("santa",)), ("jester", ("jester",)), ("pumpkin", ("pumpkin", "terror")),
                            ("pirate", ("pirate hat",)), ("animal", ("werewolf", "wolf", "bear", "lion", "rascoohan")),
                            ("dragon", ("dragon", "draken", "scale")), ("golden", ("golden",)),
                            ("demon", ("demon", "devil", "fiend", "hellstalker", "malice", "dreadfire", "mengu")),
                            ("horned", ("horn", "viking", "ragnir", "antler")), ("winged", ("wing",)),
                            ("crown", ("crown", "tiara", "circlet", "wreath", "diadem", "regalia", "headband", "headdress",
                                       "laurel")),
                            ("skull", ("skull", "bone", "mortis")), ("turban", ("turban",)), ("mask", ("mask",)),
                            ("hood", ("hood", "cowl", "cape", "coif", "whispers", "shroud", "visage", "gugel")),
                            ("hat", ("magician", "mage", "witch", "wizard", "ferumbras", "batwing", "party", "candy")),
                            ("brim", ("sedge", "coned", "conical", "jade", "brass helmet", "gamsbart", "hat")),
                            ("cap", ("cap", "bandana", "earmuff")),
                            ("open", ("chain", "damaged", "dwarven", "legion", "broken", "iks"))):
            if _has(name, *words):
                return kind
        return "closed"
    if slot == "body":
        for kind, words in (("golden", ("golden", "divine")), ("dress", ("dress", "gown", "frock")),
                            ("robe", ("robe", "raiment", "tabard", "sherwani", "toga", "shroud", "soulgarb",
                                      "embrace", "spirit bind")),
                            ("cape", ("cape", "cloak", "mantle", "bonecloak", "soulmantle")),
                            ("coat", ("coat",)), ("fur", ("fur", "bear skin", "leopard", "mammoth")),
                            ("scale", ("scale", "dragon", "draken", "naga", "lorica")),
                            ("cloth", ("shirt", "tunic", "doublet", "jacket", "nanbando")),
                            ("leather", ("leather", "studded", "harness", "buckle", "bracers", "native", "hide",
                                         "skin", "ranger", "goo", "elven"))):
            if _has(name, *words):
                return kind
        return "plate"
    if slot == "legs":
        for kind, words in (("skirt", ("kilt", "skirt", "sarong", "loincloth", "faulds", "culet", "piece")),
                            ("golden", ("golden",)), ("scale", ("scale", "dragon", "draken")),
                            ("fur", ("fur", "mammoth")), ("leather", ("leather", "studded", "hide", "ranger")),
                            ("plate", ("plate", "knight", "crown", "brass", "alloy", "steel", "ornate", "prismatic",
                                       "depth", "greaves", "dwarven", "demon", "soul", "zaoan", "gnome", "ocrea",
                                       "magma", "lightning", "terra", "glacier", "bloodstrider", "fleshguards")),
                            ("cloth", ("legs", "trousers", "breeches", "pantaloons", "culottes", "lederhosen",
                                       "shorts", "thornwraps"))):
            if _has(name, *words):
                return kind
        return "cloth"
    if slot == "feet":
        if _has(name, "fish tail"):
            return None
        for kind, words in (("golden", ("golden",)), ("scale", ("dragon", "draken", "cobra", "crocodile")),
                            ("fur", ("fur", "yeti", "badger")),
                            ("shoes", ("shoe", "sandal", "slipper", "footwrap", "calcei", "dreamwalker")),
                            ("metal", ("steel", "guardian", "plate", "crystal", "spats", "prismatic", "lightning",
                                       "magma", "treader", "sanguine", "norcferatu", "soul", "void", "glacier",
                                       "stoic", "depth"))):
            if _has(name, *words):
                return kind
        return "boots"
    return None


def auto_mould(entry):
    """the mould an item takes when the table has none: its kind's pool, one of them by the item's id"""
    kind = kind_of(entry)
    pools = {"head": HEAD_POOLS, "body": BODY_POOLS, "legs": LEGS_POOLS, "feet": FEET_POOLS}.get(entry["slot"])
    if kind is None or pools is None:
        return None
    pool = pools[kind]
    return pool[entry["id"] % len(pool)]


def load_table(path=TABLE):
    return json.load(open(path)) if os.path.exists(path) else {}


def make_mould(sprites, entry, table=None):
    """the item's mould layer, or None when the table has no mould for it"""
    table = load_table() if table is None else table
    row = table.get(str(entry["id"]))
    if row:
        mould = (int(row["look"]), tuple(row.get("addons", ())), row["region"])
    else:
        row, mould = {}, auto_mould(entry)
        if mould is None:
            return None
    colours = row.get("colours") or icon_colours(sprites, entry["id"])
    return Moulded(sprites, mould, colours, row.get("channels"))
