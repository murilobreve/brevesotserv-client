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


def load_table(path=TABLE):
    return json.load(open(path)) if os.path.exists(path) else {}


def make_mould(sprites, entry, table=None):
    """the item's mould layer, or None when the table has no mould for it"""
    table = load_table() if table is None else table
    row = table.get(str(entry["id"]))
    if not row:
        return None
    mould = (int(row["look"]), tuple(row.get("addons", ())), row["region"])
    colours = row.get("colours") or icon_colours(sprites, entry["id"])
    return Moulded(sprites, mould, colours, row.get("channels"))
