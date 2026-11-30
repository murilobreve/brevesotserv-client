# Paper doll v4 (exploration): every body item drawn by RETRIEVAL from the official outfits.
#
# The loved learned plate (paperdoll_learned.py) generalised: instead of three hand-picked plate donors, a library
# of the torsos (torso, arms, a skirt or a cape where the outfit has one) of every official male outfit that is
# drawn on the Citizen's skeleton (tibia-outfits.json "fits"), with and without its addons. For each donor and
# frame the library keeps a MATERIAL MAP: the official shading (the luma of the picture; under the colour masks
# the picture is grey, the true shading of the colourable parts) and which material group each pixel belongs to
# (the mask's four colours, the baked colours clustered in two groups, the dark lines). An item picks its donor by
# comparing its icon with the donors' features (skirt, cape, sleeves, pauldrons, plate vs cloth texture, number of
# colour groups, brightness) inside the category its name gives, then the donor's groups are recoloured with the
# icon's colour groups (largest to largest), each pixel's tone its rank in the donor's shading of that group.
#
#   make_v4(sprites, entry) -> RetrievedBody (.frame(f) -> 64x64x4, .on_top) or None
#   python paperdoll_v4_retrieval_body.py <things> <pb2>     rebuilds the donor index (tibia-v4-donors.json)
import json
import os
import sys

import numpy as np
from scipy import ndimage

from outfit_parts import BODY, FEET, FRAMES, HEAD, LEGS, Anatomy, frame_of, luma, mask_labels

HERE = os.path.dirname(os.path.abspath(__file__))
INDEX = os.path.join(HERE, "tibia-v4-donors.json")
CITIZEN = 128
BAKED_A, BAKED_B, LINE = 5, 6, 7
CROSS = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]])
STAND = {w: (w, False, 0, False) for w in range(4)}

# outfits whose torso is not a garment for a human body: creatures, costumes, a torso that is a weapon or a
# pumpkin (looked at one by one on the donor sheets)
NOT_WEARABLE = {463, 465, 541, 760, 1127, 697, 725, 512, 516, 695, 1245, 1173, 1270, 1371, 1774, 1831, 1338}

_cache = {}


def _skin(rgb, lab):
    h = rgb.astype(float)
    r, g, b = h[..., 0], h[..., 1], h[..., 2]
    mx = h.max(-1)
    mn = h.min(-1)
    s = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1), 0)
    return (lab == 0) & (r > 96) & (r > g + 12) & (g >= b) & (s > 0.12) & (s < 0.65) & (luma(h) > 70)


def citizen(sprites, frame):
    """the Citizen's parts in one frame (fit_body.target: 1 head, 2 shirt, 3 trousers, 4 shoes, 5 hands), his
    zones (every pixel the nearest part of his mask) and alpha"""
    key = ("cit", frame)
    if key not in _cache:
        from fit_body import target
        if "anatomy" not in _cache:
            _cache["anatomy"] = Anatomy(sprites, CITIZEN)
        parts = target(sprites, CITIZEN, frame)
        alpha = np.array(frame_of(sprites, CITIZEN, frame))[..., 3] > 0
        _cache[key] = (parts, _cache["anatomy"].zones(frame), alpha)
    return _cache[key]


def donor_picture(sprites, look, addons, frame):
    """the outfit with its addons on, and the mask labels of every pixel (0: baked colour)"""
    pic = np.zeros((64, 64, 4), np.float32)
    lab = np.zeros((64, 64), np.uint8)
    for a in (0,) + tuple(addons):
        p = np.array(frame_of(sprites, look, frame, addon=a)).astype(np.float32)
        on = p[..., 3] > 0
        if not on.any():
            continue
        m = mask_labels(frame_of(sprites, look, frame, addon=a, layer=1))
        pic[on] = p[on]
        lab[on] = m[on]
    return pic, lab


def joints():
    if "joints" not in _cache:
        from fit_body import load
        _cache["joints"] = load(os.path.join(HERE, "tibia-body.json"))[1]
    return _cache["joints"]


def leg_gap(sprites, frame):
    """the background between the Citizen's legs (inside pelvis, knees and ankles)"""
    from PIL import Image, ImageDraw
    j = joints()[frame]
    poly = [tuple(j[k]) for k in ("pelvis", "l_knee", "l_ankle", "r_ankle", "r_knee")]
    im = Image.new("L", (64, 64), 0)
    ImageDraw.Draw(im).polygon(poly, fill=1)
    _, zones, alpha = citizen(sprites, frame)
    return (np.array(im) > 0) & ~alpha


def has_skirt(sprites, look, addons):
    """how much of the Citizen's thighs (his trousers, upper half) the donor covers with the material of its torso
    (the mask's body or head colour) facing south, east and west: a robe, a dress, a long coat do, trousers not"""
    got, total = 0, 0
    for way in (2, 1, 3):
        frame = STAND[way]
        parts, zones, alpha = citizen(sprites, frame)
        j = joints()[frame]
        gy, gx = np.mgrid[0:64, 0:64]
        hips, knees = (j["l_hip"] + j["r_hip"]) / 2, (j["l_knee"] + j["r_knee"]) / 2
        axis = knees - hips
        along = ((gx + 0.5 - hips[0]) * axis[0] + (gy + 0.5 - hips[1]) * axis[1]) / max(1e-6, axis @ axis)
        thighs = (zones == LEGS) & (along > 0.15) & (along < 0.9)
        pic, lab = donor_picture(sprites, look, addons, frame)
        on = thighs & (pic[..., 3] > 0) & (luma(pic[..., :3]) > 50)
        got += (on & ((lab == BODY) | (lab == HEAD))).sum()
        total += on.sum()
    return float(got) / max(1, total)


def _majority_labels(lab, region, share):
    """the labels (0 baked, 1..4 mask) that make up at least `share` of a region"""
    values = lab[region]
    if len(values) == 0:
        return set()
    counts = np.bincount(values, minlength=5)
    return {int(i) for i in np.nonzero(counts >= share * len(values))[0]}


def thighs(sprites, frame):
    parts, zones, alpha = citizen(sprites, frame)
    j = joints()[frame]
    gy, gx = np.mgrid[0:64, 0:64]
    hips, knees = (j["l_hip"] + j["r_hip"]) / 2, (j["l_knee"] + j["r_knee"]) / 2
    axis = knees - hips
    along = ((gx + 0.5 - hips[0]) * axis[0] + (gy + 0.5 - hips[1]) * axis[1]) / max(1e-6, axis @ axis)
    return (zones == LEGS) & (along > 0.1) & (along < 1.0)


def skirt_and_cape_labels(sprites, look, addons, skirt, cape):
    """which labels are the skirt (on the thighs facing south and on the torso) and which the cape (on the legs
    seen from behind but not from the front)"""
    pic, lab = donor_picture(sprites, look, addons, STAND[2])
    parts, zones, alpha = citizen(sprites, STAND[2])
    on = pic[..., 3] > 0
    dark = luma(pic[..., :3]) < 58
    skin = _skin(pic[..., :3], lab)
    th = thighs(sprites, STAND[2]) & on & ~dark & ~skin
    torso = (zones == BODY) & on & ~dark & ~skin
    front_legs = _majority_labels(lab, th, 0.2)
    skirt_labels = ({0, 1, 2, 3, 4} if skirt else set())
    cape_labels = set()
    if cape:
        pic_n, lab_n = donor_picture(sprites, look, addons, STAND[0])
        on_n = (pic_n[..., 3] > 0) & (luma(pic_n[..., :3]) >= 58) & ~_skin(pic_n[..., :3], lab_n)
        back = thighs(sprites, STAND[0]) & on_n
        cape_labels = {0, 1, 2, 3, 4}
    return skirt_labels, cape_labels


def extract(sprites, look, addons, frame, skirt_labels=(), cape_labels=(), extras=True):
    """the donor's garment in one frame: (rgb, labels 1..4 masked / 0 baked, garment mask, line mask)"""
    pic, lab = donor_picture(sprites, look, addons, frame)
    parts, zones, cit_alpha = citizen(sprites, frame)
    alpha = pic[..., 3] > 0
    rgb = pic[..., :3]
    light = luma(rgb)
    skin = _skin(rgb, lab)
    dark = light < 58
    shirt = (parts == 2)
    near_shirt = ndimage.binary_dilation(shirt, structure=np.ones((3, 3)), iterations=3)
    garment = alpha & (zones == BODY) & near_shirt
    # a skirt (a robe, a long coat) is all the donor has on the legs, and a cape all it has on them seen from
    # behind; not the feet (its shoes)
    lower = alpha & (zones == LEGS) & ~skin
    if skirt_labels or (cape_labels and frame[0] == 0):
        garment |= lower
    # a cape or pauldrons past the figure: what joins the garment outside the Citizen, within 7 pixels of him and
    # not thin (a weapon's shaft, a strap)
    reach = ndimage.binary_dilation(cit_alpha, structure=np.ones((3, 3)), iterations=7 if cape_labels else 4)
    outside = ~ndimage.binary_dilation(cit_alpha, structure=CROSS)
    allowed = (zones == BODY) | ((zones != HEAD) & bool(cape_labels))
    extra = alpha & reach & outside & allowed & ~garment & ~skin & extras
    extra = ndimage.binary_opening(extra, structure=np.ones((3, 3)))
    if extra.any():
        joined, n = ndimage.label(extra | garment, structure=np.ones((3, 3)))
        keep = np.unique(joined[garment & (joined > 0)])
        garment |= extra & np.isin(joined, keep[keep > 0])
    garment &= ~skin & (zones != HEAD)
    # a hood or a collar standing by the head, away from the shoulders, is the helmet's place
    by_head = ndimage.binary_dilation(parts == 1, structure=np.ones((3, 3)), iterations=2)
    garment &= ~(by_head & ~ndimage.binary_dilation(shirt, structure=CROSS))
    lines = garment & (lab == 0) & dark
    return rgb, lab, garment, lines


# the library: (look, addons, kind, skirt, cape, mask only, words). kind is what the torso is (plate, heavy plate,
# ornate, scale, leather, cloth, coat, robe, fur); skirt and cape say whether its lower part is a robe's skirt or a
# cape (the labels of each are then read from the masks); mask only: the baked pixels (a weapon over the chest) are
# left out and the holes filled from the armour around them; words: what an item's name may share with it
DONORS = [
    (134, (), "plate", False, False, True, "warrior plate steel knight"),
    (970, (), "plate", False, False, False, "retro knight plate"),
    (131, (), "plate", False, True, False, "knight plate cape"),
    (1713, (), "plate", False, False, False, "doom dark knight death"),
    (1489, (), "plate", False, False, False, "ghost dark blade ornate"),
    (1722, (), "plate", False, False, False, "draccoon herald"),
    (1725, (), "plate", False, False, False, "celestial avenger divine holy"),
    (335, (), "heavy", False, False, True, "warmaster heavy magic"),
    (633, (), "heavy", False, False, False, "champion heavy"),
    (268, (), "heavy", False, False, False, "nightmare demon dark"),
    (1210, (), "ornate", False, False, False, "golden gold"),
    (1288, (), "scale", False, False, False, "dragon slayer scale"),
    (1444, (), "scale", False, True, False, "dragon knight scale"),
    (1618, (), "scale", False, False, False, "armoured archer"),
    (129, (), "leather", False, False, False, "hunter leather ranger"),
    (972, (), "leather", False, False, False, "retro hunter leather"),
    (1575, (), "leather", False, False, False, "fencer leather"),
    (1745, (), "leather", False, False, False, "blade dancer"),
    (1282, (), "leather", False, False, False, "falconer"),
    (1809, (), "leather", False, False, False, "fiend slayer"),
    (610, (), "leather", False, False, False, "glooth engineer"),
    (974, (), "cloth", False, False, False, "citizen tunic shirt"),
    (151, (), "cloth", False, False, False, "pirate shirt"),
    (1251, (), "cloth", False, False, False, "orcsoberfest shirt"),
    (619, (), "cloth", False, False, False, "jersey shirt"),
    (146, (), "cloth", True, False, False, "oriental tunic"),
    (966, (), "cloth", False, False, False, "retro nobleman doublet noble"),
    (132, (), "cloth", False, False, False, "nobleman doublet noble"),
    (1449, (), "cloth", False, False, False, "arbalester jacket"),
    (931, (), "cloth", False, False, False, "festive"),
    (1776, (), "cloth", False, False, False, "beekeeper"),
    (1460, (), "coat", False, False, False, "formal dress coat suit"),
    (1612, (), "coat", False, False, False, "frost tracer coat"),
    (1568, (), "coat", False, False, False, "fire fighter coat"),
    (1581, (), "coat", False, False, False, "shadowlotus disciple coat"),
    (328, (), "coat", True, False, False, "newly wed coat"),
    (1243, (), "coat", True, False, False, "hand inquisition coat witchhunter"),
    (1837, (), "coat", False, False, False, "martial artist"),
    (130, (), "robe", True, False, False, "mage robe"),
    (968, (), "robe", True, False, False, "retro mage robe"),
    (964, (), "robe", True, False, False, "retro summoner robe"),
    (133, (), "robe", True, True, False, "summoner robe"),
    (634, (), "robe", True, True, False, "conjurer robe"),
    (1279, (), "robe", True, False, False, "herder robe"),
    (1386, (), "robe", True, False, False, "citizen issavi robe"),
    (1384, (), "robe", True, False, False, "rune master robe"),
    (144, (), "robe", True, False, False, "druid robe"),
    (853, (), "fur", False, False, False, "winter warden fur"),
    (251, (), "fur", True, False, False, "norseman fur"),
    (1500, (), "fur", False, False, False, "nordic chieftain fur"),
    (1161, (), "fur", False, False, False, "percht raider fur"),
    (1206, (), "fur", False, False, False, "lion war mane"),
    (289, (1, 2), "cape", False, True, False, "demon hunter cape"),
    (1292, (1, 2), "cape", False, True, False, "trailblazer cape"),
    (1069, (), "cape", False, True, False, "battle mage cape"),
]


def donors(sprites):
    """every male outfit that fits the Citizen's skeleton, as (look, addons, name)"""
    data = json.load(open(os.path.join(HERE, "tibia-outfits.json")))["outfits"]
    out = []
    for key, value in data.items():
        look = int(key)
        if value["sex"] != "male" or not value["fits"] or look in NOT_WEARABLE or look == CITIZEN:
            continue
        if look not in sprites.outfits:
            continue
        out.append((look, (), value["name"]))
        out.append((look, (1, 2), value["name"] + " +addons"))
    return out


# ------------------------------------------------------------------ the material maps

def _hue_points(pixels):
    from paperdoll_kit import hsv_of
    h, s, v = hsv_of(pixels)
    w = np.clip(s * 1.6, 0, 1)
    return np.stack([np.cos(2 * np.pi * h) * w, np.sin(2 * np.pi * h) * w, v * 0.7], -1)


class Donor:
    """one donor of the library, its material map in every frame: light (the official shading, luma) and group
    (0 none, 1..4 the mask's colours, 5 and 6 the baked colours, 7 the dark lines)"""

    def __init__(self, sprites, row):
        self.sprites = sprites
        self.look, self.addons, self.kind, self.skirt, self.cape, self.mask_only, words = row
        self.words = set(words.split())
        self.name = words.split()[0]
        self.skirt_labels, self.cape_labels = skirt_and_cape_labels(sprites, self.look, self.addons, self.skirt,
                                                                    self.cape)
        # the baked colours of the garment in two groups (a leather and its buckles, a gold and its trims)
        baked = []
        for way in range(4):
            rgb, lab, garment, lines = extract(sprites, self.look, self.addons, STAND[way], self.skirt_labels,
                                               self.cape_labels)
            baked.append(rgb[garment & ~lines & (lab == 0)])
        baked = np.concatenate(baked) if baked else np.zeros((0, 3))
        self.centres = None
        if len(baked) >= 12:
            from paperdoll_kit import clusters
            labels, centres = clusters(baked, 2)
            sizes = np.bincount(labels, minlength=2)
            self.centres = centres if sizes.min() >= 0.15 * len(baked) else centres[[int(np.argmax(sizes))]]
        self.maps = {}

    def frame(self, frame):
        if frame not in self.maps:
            rgb, lab, garment, lines = extract(self.sprites, self.look, self.addons, frame, self.skirt_labels,
                                               self.cape_labels, not self.mask_only)
            group = np.zeros((64, 64), np.uint8)
            masked = garment & (lab > 0)
            group[masked] = lab[masked]
            baked = garment & (lab == 0) & ~lines
            if baked.any():
                if self.centres is None or self.mask_only:
                    group[baked] = BAKED_A
                else:
                    d = ((_hue_points(rgb[baked])[:, None, :] - self.centres[None]) ** 2).sum(-1)
                    group[baked] = BAKED_A + np.argmin(d, 1)
            group[lines] = LINE
            light = luma(rgb)
            if self.mask_only:
                # only the mask's armour and its lines: the baked pixels inside it (a weapon over the chest) take
                # the shading of the nearest armour
                armour = (group >= 1) & (group <= 4)
                holes = (group == BAKED_A)
                if armour.any() and holes.any():
                    _, (iy, ix) = ndimage.distance_transform_edt(~armour, return_indices=True)
                    inside = holes & ndimage.binary_fill_holes(armour | (group == LINE))
                    group[holes & ~inside] = 0
                    group[inside] = group[iy, ix][inside]
                    light = np.where(inside, light[iy, ix], light)
            self.maps[frame] = (light.astype(np.float32), group)
        return self.maps[frame]

    def stats(self):
        """for every group: its share of the garment (facing S, E, N, W standing) and its lights over all frames"""
        if not hasattr(self, "_stats"):
            share, lights = {}, {}
            for frame in FRAMES:
                light, group = self.frame(frame)
                for g in range(1, LINE):
                    sel = group == g
                    if sel.any():
                        lights.setdefault(g, []).append(light[sel])
                        if not frame[1] and not frame[3]:
                            share[g] = share.get(g, 0) + int(sel.sum())
            total = max(1, sum(share.values()))
            self._stats = ({g: share.get(g, 0) / total for g in lights},
                           {g: np.sort(np.concatenate(v)) for g, v in lights.items()})
        return self._stats


def library(sprites):
    if "donors" not in _cache:
        _cache["donors"] = {row[0]: Donor(sprites, row) for row in DONORS}
    return _cache["donors"]


def donor(sprites, look):
    key = ("donor", look)
    if key not in _cache:
        row = next(r for r in DONORS if r[0] == look)
        _cache[key] = Donor(sprites, row)
    return _cache[key]


# ------------------------------------------------------------------ the item's colours

def _chroma_points(pixels):
    from paperdoll_kit import hsv_of
    h, s, v = hsv_of(pixels)
    w = np.clip(s * 1.8, 0, 1)
    return np.stack([np.cos(2 * np.pi * h) * w, np.sin(2 * np.pi * h) * w, v * 0.3], -1)


def item_groups(sprites, item_id, k=4):
    """the icon's colour groups, largest first: [(share, tones darkest first)]. The groups are apart by hue and
    saturation, hardly by brightness, so a steel's shadows and its gloss are one group; each has 8 tones, the mean
    colour of the group's pixels at that rank of brightness"""
    from paperdoll_kit import icon
    a = np.array(icon(sprites, item_id)).astype(np.float32)
    alpha = a[..., 3] > 0
    edge = alpha & ~ndimage.binary_erosion(alpha)
    light = luma(a[..., :3])
    keep = alpha & ~(edge & (light < 45))
    pixels = a[keep][:, :3]
    if len(pixels) < 10:
        pixels = a[alpha][:, :3]
    pts = _chroma_points(pixels)
    k = min(k, len(pixels))
    centres = [pts[np.argmax(np.linalg.norm(pts[:, :2], axis=1))]]
    while len(centres) < k:
        d = np.min([((pts - c) ** 2).sum(1) for c in centres], axis=0)
        centres.append(pts[int(np.argmax(d))])
    centres = np.array(centres)
    for _ in range(15):
        labels = np.argmin(((pts[:, None, :] - centres[None]) ** 2).sum(-1), 1)
        for j in range(k):
            if (labels == j).any():
                centres[j] = pts[labels == j].mean(0)
    sizes = np.bincount(labels, minlength=k)
    order = [int(j) for j in np.argsort(-sizes)]
    # a group counts when it is big enough and apart from the bigger ones (merged otherwise)
    big = []
    for j in order:
        if sizes[j] < 0.06 * len(pixels):
            continue
        if big and min(np.linalg.norm(centres[j] - centres[b]) for b in big) < 0.22:
            continue
        big.append(j)
    big = big or order[:1]
    near = np.argmin(((pts[:, None, :] - centres[big][None]) ** 2).sum(-1), 1)
    out = []
    for n, j in enumerate(big):
        sel = pixels[near == n]
        if len(sel):
            out.append((len(sel) / len(pixels), _tones(sel)))
    return sorted(out, key=lambda x: -x[0])


def _tones(pixels, n=8):
    pixels = pixels[np.argsort(luma(pixels))]
    out = []
    for i in range(n):
        lo, hi = int(len(pixels) * (0.02 + 0.96 * i / n)), int(len(pixels) * (0.02 + 0.96 * (i + 1) / n))
        out.append(pixels[lo:max(hi, lo + 1)].mean(0))
    out = np.array(out)
    v = luma(out)
    if v[-1] - v[0] < 70:  # a flat colour: spread it as Tibia's tones are spread (a black stays dark)
        mid = float(np.clip(v.mean(), 22, 200))
        spread = min(90.0, 1.4 * mid)
        want = np.maximum(8, mid + (np.arange(n) - (n - 1) / 2) * (spread / (n - 1)))
        out = np.clip(out * (want / np.maximum(v, 1))[:, None], 0, 255)
    return out


# ------------------------------------------------------------------ the layer

MODE = os.environ.get("V4_MODE", "hybrid")


def multiply(ramp, shade):
    """Tibia's own colouring of an outfit (its grey times the colour) in the item's tones: the brightness a pixel
    of shade `shade` (0..1, the official grey) has in the item's colour, then the item's tone nearest that
    brightness; past the lightest tone a gloss toward white, under the darkest the darkest made darker"""
    ramp = np.asarray(ramp, float)
    values = luma(ramp)
    reference = values[int(round(0.8 * (len(ramp) - 1)))]
    want = np.clip(shade, 0, 1.25) * reference
    idx = np.argmin(np.abs(want[:, None] - values[None, :]), 1)
    out = ramp[idx].copy()
    low = want < values[0] * 0.85
    out[low] = ramp[0] * np.clip(want[low] / max(1.0, values[0]), 0.45, 1)[:, None]
    high = want > values[-1] + 12
    gain = np.clip((want[high] - values[-1]) / max(1.0, 255 - values[-1]), 0, 0.5)[:, None]
    out[high] = ramp[-1] + (255 - ramp[-1]) * gain
    return out


class RetrievedBody:
    """a body item drawn as the donor's garment in the item's colours"""

    def __init__(self, sprites, entry, donor_obj, groups=None):
        self.sprites, self.entry, self.donor = sprites, entry, donor_obj
        self.item_id, self.name, self.slot = entry["id"], entry["name"], entry["slot"]
        self.key = "item_%d" % entry["id"]
        self.archetype = "v4 retrieval: %s %d (%s)" % (donor_obj.name, donor_obj.look, donor_obj.kind)
        self.on_top = {0: True, 1: True, 2: True, 3: True}
        self.groups = groups or item_groups(sprites, entry["id"])
        share, self.lights = donor_obj.stats()
        order = [g for g in sorted(share, key=lambda g: -share[g]) if share[g] > 0]
        order += [g for g in self.lights if g not in order]
        # the donor's largest group takes the item's main colour; each other colour of the item goes to the donor's
        # group whose share of the garment is nearest its own; the donor's groups left over take the main colour a
        # step darker or lighter, so the donor's parts stay apart
        self.ramp = {order[0]: self.groups[0][1]}
        free = order[1:]
        for share_i, tones in self.groups[1:]:
            if not free:
                break
            g = min(free, key=lambda g: abs(np.log(max(share[g], 1e-3) / share_i)))
            self.ramp[g] = tones
            free.remove(g)
        for n, g in enumerate(free):
            self.ramp[g] = np.clip(self.groups[0][1] * (0.8 if n % 2 == 0 else 1.1), 0, 255)
        main = self.groups[0][1]
        self.line = np.clip(main[0] * 0.55, 0, 255)
        from paperdoll_kit import palette
        pal = palette(sprites, entry["id"])
        self.contrast = 1.15 if pal["material"] == "metal" else 1.05

    def frame(self, frame):
        light, group = self.donor.frame(frame)
        group = group.copy()
        out = np.zeros((64, 64, 4), np.uint8)
        fig = self.figure(frame)
        head = self.head(frame)
        on = (group > 0) & ~head
        group[~on] = 0
        if not on.any():
            return out
        # crumbs (a weapon's end, a hood's tip cut off by the head) are dropped
        # crumbs and what does not touch the body (a weapon's blade, a hood's tip cut off by the head) are dropped
        pieces, count = ndimage.label(on, structure=np.ones((3, 3)))
        if count > 1:
            sizes = ndimage.sum(on, pieces, range(1, count + 1))
            body = ndimage.binary_dilation(citizen(self.sprites, frame)[0] == 2, structure=np.ones((3, 3)))
            touching = set(np.unique(pieces[body & on]))
            drop = [i + 1 for i in range(count) if sizes[i] < 8 or (i + 1) not in touching]
            if len(drop) < count:
                small = np.isin(pieces, drop)
                on &= ~small
                group[small] = 0
        colour = np.zeros((64, 64, 3))
        for g, ramp in self.ramp.items():
            sel = group == g
            if not sel.any():
                continue
            ranks = self.lights[g]
            if MODE == "rank" or (MODE == "hybrid" and g >= BAKED_A):
                t = np.searchsorted(ranks, light[sel], side="right") / max(1, len(ranks))
                t = np.clip(0.5 + (t - 0.5) * self.contrast, 0, 1)
                idx = np.clip(np.round(t * (len(ramp) - 1)), 0, len(ramp) - 1).astype(int)
                colour[sel] = ramp[idx]
            else:
                colour[sel] = multiply(ramp, light[sel] / max(1.0, float(np.percentile(ranks, 97))))
        lines = group == LINE
        colour[lines] = self.line
        # where the garment ends: black outside the figure, a darker tone against the skin under it
        border = on & ndimage.binary_dilation(~on, structure=CROSS)
        against_skin = border & ndimage.binary_erosion(fig | on, structure=CROSS)
        outer = border & ~against_skin
        colour[outer] = 0
        colour[against_skin & ~lines] = np.clip(colour[against_skin & ~lines] * 0.55, 0, 255)
        out[on, :3] = np.clip(colour[on], 0, 255).astype(np.uint8)
        out[on, 3] = 255
        return out

    def head(self, frame):
        key = ("head", frame)
        if key not in _cache:
            parts, zones, alpha = citizen(self.sprites, frame)
            _cache[key] = ndimage.binary_dilation(parts == 1) & (zones == HEAD)
        return _cache[key]

    def figure(self, frame):
        return citizen(self.sprites, frame)[2]


# ------------------------------------------------------------------ retrieval

def texture(light, mask):
    """how hard the shading changes from pixel to pixel inside a region (plate lines, scales: high; cloth: low),
    as the mean absolute difference to the 4 neighbours, in units of the region's own spread"""
    if mask.sum() < 6:
        return 0.0
    diffs = []
    for dy, dx in ((0, 1), (1, 0)):
        both = mask & np.roll(np.roll(mask, dy, 0), dx, 1)
        diffs.append(np.abs(light - np.roll(np.roll(light, dy, 0), dx, 1))[both])
    d = np.concatenate(diffs)
    return float(np.mean(d) / max(8.0, np.std(light[mask])))


def donor_features(sprites, d):
    """what an icon can be compared with: colour groups, texture, pauldrons (garment outside the figure by the
    shoulders), how far down it reaches, a cape"""
    share, _ = d.stats()
    groups = sum(1 for g, v in share.items() if v >= 0.1)
    tex, pads, low = [], 0, 0
    for way in (2, 1, 3):
        frame = STAND[way]
        light, group = d.frame(frame)
        on = (group > 0) & (group != LINE)
        tex.append(texture(light, on))
        parts, zones, alpha = citizen(sprites, frame)
        j = joints()[frame]
        gy, gx = np.mgrid[0:64, 0:64]
        for side in "lr":
            c = j[side + "_shoulder"]
            near = (gx + 0.5 - c[0]) ** 2 + (gy + 0.5 - c[1]) ** 2 < 4.5 ** 2
            pads += int((on & near & ~alpha).sum())
        low += int(((group > 0) & (zones == LEGS)).sum())
    return {"groups": groups, "texture": float(np.mean(tex)), "pads": pads / 3.0, "low": low / 3.0}


def item_features(sprites, entry, groups):
    from paperdoll_kit import icon
    a = np.array(icon(sprites, entry["id"])).astype(np.float32)
    alpha = a[..., 3] > 0
    light = luma(a[..., :3])
    inner = ndimage.binary_erosion(alpha)
    ys, xs = np.nonzero(alpha)
    h, w = ys.max() - ys.min() + 1, xs.max() - xs.min() + 1
    # pauldrons: the icon's top quarter wider than its middle
    rows = alpha[ys.min():ys.max() + 1, xs.min():xs.max() + 1].sum(1)
    q = max(1, len(rows) // 4)
    pads = float(rows[:q].max() / max(1, np.median(rows[q:3 * q])))
    return {"groups": sum(1 for sh, _ in groups if sh >= 0.1), "texture": texture(light, inner),
            "long": float(h / max(1, w)), "pads": pads}


# the kinds of donor an item's name asks for, most wanted first
NAME_KINDS = [
    (("bracer", "bracers", "buckle", "harness", "heat core", "goo shell", "strap"), None),
    (("cape", "cloak", "mantle", "bonecloak"), ("cape", "robe")),
    (("robe", "gown", "raiment", "shroud", "toga", "sherwani", "habit", "vestment", "frock", "kimono", "dress",
      "soulgarb"), ("robe",)),
    (("golden", "gold", "brass", "crown", "ornate", "royal"), ("ornate", "plate", "heavy")),
    (("scale", "draken", "lizard", "naga", "lorica"), ("scale", "plate")),
    (("chain", "hauberk", "mail", "elven"), ("scale", "plate", "leather")),
    (("fur", "pelt", "bear", "mammoth", "skin", "hide"), ("fur", "leather")),
    (("native", "tribal", "feather", "leaf", "nature", "spiritthorn"), ("native", "fur", "leather")),
    (("leather", "studded", "ranger", "hunter", "archer", "amazon", "leopard"), ("leather", "scale")),
    (("coat", "jacket", "tunic", "doublet", "jerkin", "tabard", "suit", "garb"), ("coat", "cloth", "leather")),
    (("shirt", "t-shirt", "vest", "blouse"), ("cloth",)),
    (("magic plate", "giant", "titan", "colossus", "leviathan", "demon", "lavos", "heavy", "master", "fireborn",
      "earthborn", "windborn", "oceanborn", "lion", "mooh", "skullcracker", "oyoroi", "tanko", "nanbando",
      "soulshell", "tuskplate", "chestplate", "living"), ("heavy", "plate")),
    (("armor", "armour", "plate", "cuirass", "platemail", "shell", "carapace", "breastplate"), ("plate", "heavy")),
]


def kinds_for(entry, pal):
    from paperdoll_kit import words
    name = entry["name"]
    for keys, kinds in NAME_KINDS:
        if any((" " in k and k in name) or words(name, k) for k in keys):
            return kinds
    if pal["material"] == "leather":
        return ("leather", "cloth")
    if pal["material"] == "cloth":
        return ("robe", "cloth", "coat")
    return ("plate", "heavy")


def features_index(sprites):
    """the donors' features, read from tibia-v4-donors.json (made by index_build)"""
    if "index" not in _cache:
        if os.path.exists(INDEX):
            _cache["index"] = {int(k): v for k, v in json.load(open(INDEX)).items()}
        else:
            _cache["index"] = index_build(sprites)
    return _cache["index"]


def index_build(sprites, out=INDEX):
    index = {}
    for row in DONORS:
        index[row[0]] = donor_features(sprites, donor(sprites, row[0]))
    json.dump({str(k): v for k, v in index.items()}, open(out, "w"), indent=1)
    return index


def retrieve(sprites, entry, pal=None, groups=None, top=1):
    """the donors for an item, best first: [(score, look)]"""
    from paperdoll_kit import palette, words
    pal = pal or palette(sprites, entry["id"])
    kinds = kinds_for(entry, pal)
    if kinds is None:
        return []
    groups = groups or item_groups(sprites, entry["id"])
    f = item_features(sprites, entry, groups)
    index = features_index(sprites)
    name_words = set(entry["name"].replace("'", " ").replace("-", " ").split())
    metal = pal["material"] == "metal"
    scored = []
    for look, kind, skirt, cape, words_ in ((r[0], r[2], r[3], r[4], r[6]) for r in DONORS):
        if kind not in kinds:
            continue
        d = index[look]
        score = 1.2 * kinds.index(kind)
        score -= 2.5 * len(name_words & set(words_.split()))
        score += 0.6 * abs(min(d["groups"], 4) - min(f["groups"], 4))
        score += 2.0 * abs(d["texture"] - f["texture"])
        # pauldrons: an icon wider at the top wants a donor with them, and the other way round
        score += 0.08 * abs(d["pads"] - 12 * max(0.0, f["pads"] - 1.0))
        # a long icon (a robe to the feet) wants a long skirt
        if kind == "robe":  # a long icon (to the feet) wants the longer skirts
            score += 0.012 * abs(d["low"] - (120 + 120 * np.clip(f["long"] - 1.0, 0, 0.5)))
        if cape and "cape" not in kinds and kind != "robe":
            score += 0.8
        if metal and kind in ("cloth", "coat", "robe"):
            score += 0.5
        scored.append((score, look))
    scored.sort()
    return scored[:top] if top else scored


# where the retrieval beat the live engine on the comparison sheets: plain robes and dresses (a cloth falling to the
# feet in official folds). Everywhere else (plates, scales, leather, capes, coats, fur, the motif armours) it lost
# or tied, so make_v4 leaves those to the live engine unless V4_ALL=1 (the whole slot, for the sheets).
WINS = ("robe",)


def make_v4(sprites, entry):
    """the item drawn from its retrieved donor, or None (the live engine keeps it)"""
    if entry.get("slot") != "body":
        return None
    from paperdoll_kit import palette
    pal = palette(sprites, entry["id"])
    if os.environ.get("V4_ALL") != "1":
        from paperdoll_body import motif_spec
        from paperdoll_kit import words
        robe_words = next(keys for keys, kinds in NAME_KINDS if kinds == ("robe",))
        kinds = kinds_for(entry, pal)
        if (kinds is None or kinds[0] not in WINS or not words(entry["name"], *robe_words)
                or motif_spec(entry) is not None or "mind raiment" in entry["name"]):
            return None
    groups = item_groups(sprites, entry["id"])
    best = retrieve(sprites, entry, pal, groups)
    if not best:
        return None
    return RetrievedBody(sprites, entry, donor(sprites, best[0][1]), groups)


if __name__ == "__main__":
    sys.path.insert(0, sys.argv[2])
    from tibia_sprites import TibiaSprites
    sp = TibiaSprites(sys.argv[1], sys.argv[2])
    for look, f in index_build(sp).items():
        print(look, f)
