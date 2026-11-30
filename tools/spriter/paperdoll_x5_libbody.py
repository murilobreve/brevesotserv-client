# Paper doll x5 "libbody": a big, CLEAN library of torso moulds cut from EVERY human outfit of the client.
#
# Today the torso moulds of paperdoll_molds.piece are cut on the fly by the Citizen's zones from ~55 male donors
# (base outfit only), and whatever the donor holds in that zone (a sword, a wand, a staff's shaft) comes along.
# This library takes every player outfit drawn on the Citizen's skeleton (tibia-outfits.json "fits" + the extra
# sources of paperdoll_v4_retrieval_head: male AND female, a female frame moved onto the male skeleton by
# female_offset), with every addon combination (0, 0+1, 0+2, 0+1+2), and cleans each of its 72 frames:
#
#   1. held things out, layer by layer: every piece of the base and of each addon (its non-outline pixels, baked and
#      masked apart) is judged by shape and position against the Citizen of the same frame: what sticks out of the
#      figure near the hands, what is long and thin (a shaft, a blade, a bow string, a sword on the back), what is
#      out past the figure and not cloth (a bird, a flame, a banner) goes. An addon's held thing removed shows the
#      base under it (no hole); a base's leaves a hole that is filled from the garment around it.
#      A held thing is drawn in the same colours in every frame, so the colours of what was taken out where it was
#      plain (out of the figure) are taken out where it lies in front of the body too (held_colours).
#   2. the torso: the Citizen's torso-and-arms zone, no skin, no head; the cape whole (CAPES, looked at on the back
#      views, + an automatic test): its material on the legs from behind, and what hangs past the legs from the
#      other ways; the robe region (torso + skirt) for the outfits whose torso material fills the gap between the
#      legs while walking.
#   3. thin stubs and loose bits left out past the figure are pruned; the outline that belonged only to what was
#      removed goes with it.
#
# Every mould is rated (complete in 72 frames, holes, what was cut/filled, leftover weapon-like stubs, stability
# along the walk) and tagged with a kind (plate scale leather cloth robe coat cape fur ornate) and flags.
#
#   mould = (look, addons, region)   region "body" (torso + arms + cape) or "robe" (+ skirt), as paperdoll_molds
#   piece(sprites, mould, frame) -> (picture 64x64x4 uint8, mask channel 64x64 uint8)   drop-in for paperdoll_molds
#   moulds(kind=None, region=None, min_quality=0.0) -> [info dict]   the library's index (sorted best first)
#   info(mould) -> dict (name, sex, kind, flags, quality, grade, metrics)
#   Moulded(sprites, mould, colours) -> a paperdoll layer (.frame(f), .on_top), as paperdoll_molds.Moulded
#   make_mould(sprites, entry, mould=None) -> layer for a catalog entry (icon colours), mould default by kind
#   make_x5(sprites, entry)       engine, drop-in: the body mould an item has today, from this library
#   make_x5_pick(sprites, entry)  engine: one of the best library moulds of the item's kind
#   The data: paperdoll_x5_libbody.npz (index json + every frame's pixels, sparse: rgba + mask channel).
#
#   python paperdoll_x5_libbody.py build [out.npz]            rebuilds the library (~40 min, one process; X5_CHUNKS=<dir>
#                                                             keeps each outfit done, so a stopped build goes on)
#   python paperdoll_x5_libbody.py rerate                     metrics, quality and REVIEW verdicts brought up to date
#   python paperdoll_x5_libbody.py sheets <out dir>           contact sheets of the whole library, painted neutrally
#   python paperdoll_x5_libbody.py demo <out.png> 134:0:body,289:1:body,130:0:robe   moulds painted, on the body
import json
import os
import sys

import numpy as np
from scipy import ndimage

from outfit_parts import BODY, FEET, FRAMES, HEAD, LEGS, Anatomy, frame_of, luma, mask_labels

HERE = os.path.dirname(os.path.abspath(__file__))
LIBRARY = os.environ.get("X5_LIBBODY", os.path.join(HERE, "paperdoll_x5_libbody.npz"))
CITIZEN_M = 128
STAND = {w: (w, False, 0, False) for w in range(4)}
EIGHT = np.ones((3, 3), bool)
CROSS = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], bool)
DARK = 55  # luma under which a pixel is a drawn line / the outline
REACH = 7  # nothing of a torso past this many pixels from the Citizen's figure (a cape's flare, a pauldron)
_cache = {}

# outfits whose torso is not a garment for a human body (creatures, costumes): left out
NOT_WEARABLE = {463, 464, 465, 466, 541, 542, 759, 760, 1127, 1128, 697, 696, 725, 724, 512, 513, 516, 514, 1371,
                1372, 1270, 1271, 1338, 1339}

# the kind of each outfit's torso (by its name; female twins share it). A cape addon or a skirt refines it per mould
KINDS = {
    "Citizen": "cloth", "Hunter": "leather", "Mage": "robe", "Knight": "plate", "Nobleman": "cloth",
    "Noblewoman": "cloth", "Summoner": "robe", "Warrior": "plate", "Barbarian": "fur", "Druid": "robe",
    "Wizard": "robe", "Oriental": "cloth", "Pirate": "cloth", "Assassin": "leather", "Beggar": "cloth",
    "Shaman": "cloth", "Norseman": "fur", "Norsewoman": "fur", "Nightmare": "plate", "Jester": "cloth",
    "Brotherhood": "robe", "Demon Hunter": "leather", "Yalaharian": "robe", "Newly Wed": "coat", "Warmaster": "plate",
    "Wayfarer": "cloth", "Afflicted": "cloth", "Elementalist": "robe", "Deepling": "scale", "Insectoid": "scale",
    "Entrepreneur": "coat", "Crystal Warlord": "plate", "Soil Guardian": "leather", "Demon": "plate",
    "Cave Explorer": "leather", "Dream Warden": "cloth", "Glooth Engineer": "leather", "Jersey": "cloth",
    "Champion": "plate", "Conjurer": "robe", "Beastmaster": "fur", "Chaos Acolyte": "robe", "Death Herald": "robe",
    "Ranger": "leather", "Ceremonial Garb": "cloth", "Puppeteer": "coat", "Spirit Caller": "cloth",
    "Evoker": "robe", "Seaweaver": "robe", "Recruiter": "plate", "Sea Dog": "coat", "Royal Pumpkin": "cloth",
    "Rift Warrior": "plate", "Winter Warden": "fur", "Philosopher": "robe", "Arena Champion": "plate",
    "Lupine Warden": "fur", "Grove Keeper": "cloth", "Festive": "cloth", "Pharaoh": "ornate", "Trophy Hunter": "fur",
    "Retro Warrior": "plate", "Retro Summoner": "robe", "Retro Nobleman": "cloth", "Retro Noblewoman": "cloth",
    "Retro Mage": "robe", "Retro Knight": "plate", "Retro Hunter": "leather", "Retro Citizen": "cloth",
    "Herbalist": "cloth", "Sun Priest": "robe", "Makeshift Warrior": "plate", "Siege Master": "plate",
    "Mercenary": "leather", "Battle Mage": "robe", "Discoverer": "leather", "Sinister Archer": "leather",
    "Pumpkin Mummy": "cloth", "Dream Warrior": "plate", "Percht Raider": "fur", "Owl Keeper": "cloth",
    "Guidon Bearer": "plate", "Void Master": "robe", "Veteran Paladin": "plate", "Lion of War": "plate",
    "Golden": "ornate", "Hand of the Inquisition": "coat", "Breezy Garb": "cloth", "Orcsoberfest Garb": "cloth",
    "Poltergeist": "robe", "Herder": "robe", "Falconer": "leather", "Dragon Slayer": "scale", "Trailblazer": "leather",
    "Revenant": "robe", "Jouster": "plate", "Moth Cape": "cape", "Rascoohan": "fur", "Merry Garb": "cloth",
    "Rune Master": "robe", "Citizen of Issavi": "robe", "Forest Warden": "leather", "Royal Bounacean Advisor": "ornate",
    "Dragon Knight": "scale", "Arbalester": "leather", "Royal Costume": "ornate", "Formal Dress": "coat",
    "Ghost Blade": "plate", "Nordic Chieftain": "fur", "Fire-Fighter": "coat", "Fencer": "leather",
    "Shadowlotus Disciple": "coat", "Ancient Aucar": "ornate", "Frost Tracer": "coat", "Armoured Archer": "scale",
    "Decaying Defender": "plate", "Darklight Evoker": "robe", "Flamefury Mage": "robe", "Doom Knight": "plate",
    "Draccoon Herald": "plate", "Celestial Avenger": "ornate", "Blade Dancer": "leather", "Rootwalker": "cloth",
    "Beekeeper": "cloth", "Fiend Slayer": "leather", "Winged Druid": "robe", "Monk": "cloth",
    "Martial Artist": "cloth", "Illuminator": "robe",
}
# the outfits that wear a cape, looked at on the back views (male, and the female twin assumed alike): look -> the
# addon that brings it (0: the outfit itself). The automatic test (the torso's material over the legs from behind
# only) misses the capes whose material is the trousers' too, so these are listed
CAPES = {131: 0, 133: 2, 289: 1, 367: 1, 750: 1, 472: 1, 1069: 0, 1186: 1, 1202: 1, 1173: 0, 1206: 1, 1292: 1,
         1444: 0, 1662: 1, 1675: 1, 1680: 1, 1713: 0, 1837: 1, 667: 0,
         139: 1, 141: 2, 288: 1, 366: 1, 749: 1, 471: 1, 1070: 0, 1187: 1, 1174: 0, 1207: 1, 1293: 1, 1445: 0,
         1663: 1, 1676: 1, 1681: 1, 1714: 0, 1838: 1, 666: 0}
KIND_LIST = ("plate", "scale", "leather", "cloth", "robe", "coat", "cape", "fur", "ornate")


# ------------------------------------------------------------------ references: the Citizen in each frame

def _anatomy(sprites):
    if "anatomy" not in _cache:
        _cache["anatomy"] = Anatomy(sprites, CITIZEN_M)
    return _cache["anatomy"]


def ref(sprites, frame):
    """the male Citizen in a frame: alpha, zones (nearest mask part everywhere), parts (fit_body.target), hands,
    distance from the figure, the thighs"""
    key = ("ref", frame)
    if key not in _cache:
        from fit_body import target
        import paperdoll_v4_retrieval_body as VB
        alpha = np.array(frame_of(sprites, CITIZEN_M, frame).convert("RGBA"))[..., 3] > 0
        zones = _anatomy(sprites).zones(frame)
        parts = target(sprites, CITIZEN_M, frame)
        hands = parts == 5
        j = VB.joints()[frame]
        gy, gx = np.mgrid[0:64, 0:64]
        for w in ("l_wrist", "r_wrist"):
            p = np.asarray(j[w], float)
            hands |= (gx + 0.5 - p[0]) ** 2 + (gy + 0.5 - p[1]) ** 2 <= 2.3 ** 2
        hand_d = ndimage.distance_transform_edt(~hands)
        dist = ndimage.distance_transform_edt(~alpha)
        _cache[key] = dict(alpha=alpha, zones=zones, parts=parts, hands=hands, hand_d=hand_d, dist=dist,
                           thighs=VB.thighs(sprites, frame), shirt=parts == 2)
    return _cache[key]


def _female_shift(sprites, frame):
    from paperdoll_v4_retrieval_head import female_offset
    return female_offset(sprites, frame)


def _shift(a, s):
    from paperdoll_v4_retrieval_head import shifted
    return shifted(a, s)


def layers(sprites, look, sex, addons, frame):
    """[(addon, rgba float32, labels)] the outfit's own layers in a frame, a female one moved onto the male skeleton"""
    out = []
    for a in (0,) + tuple(addons):
        pic = np.array(frame_of(sprites, look, frame, addon=a).convert("RGBA")).astype(np.float32)
        lab = mask_labels(frame_of(sprites, look, frame, addon=a, layer=1))
        if sex == "female":
            s = _female_shift(sprites, frame)
            pic, lab = _shift(pic, s), _shift(lab, s)
        out.append((a, pic, lab))
    return out


def _skin(sprites, rgb, lab):
    from paperdoll_v4_retrieval_head import is_skin
    import paperdoll_v4_retrieval_body as VB
    on = lab == 0
    out = np.zeros(lab.shape, bool)
    if on.any():
        out[on] = is_skin(sprites, rgb[on])
    return out | VB._skin(rgb, lab)


# ------------------------------------------------------------------ 1. held things

def _shape(comp):
    """length and width (pixels) of a piece along its main axis"""
    ys, xs = np.nonzero(comp)
    if len(xs) < 2:
        return float(len(xs)), 1.0
    pts = np.stack([xs, ys], 1).astype(float)
    pts -= pts.mean(0)
    ev, vec = np.linalg.eigh(np.cov(pts.T) + 1e-6 * np.eye(2))
    along = pts @ vec[:, 1]
    across = pts @ vec[:, 0]
    return float(along.max() - along.min() + 1), float(across.max() - across.min() + 1)


def held_pieces(pic, lab, r, base):
    """the pixels of one layer that are something held or carried (a weapon, a staff, a bird, a flame), not worn"""
    alpha = pic[..., 3] > 0
    light = luma(pic[..., :3])
    solid = alpha & (light >= DARK)
    held = np.zeros_like(alpha)
    near_fig = ndimage.binary_dilation(r["alpha"], structure=EIGHT)
    for value in range(5):
        # the baked pixels together, each mask colour apart (a weapon coloured by the feet's colour is no robe)
        masked = value > 0
        sel = solid & (lab == value)
        parts, n = ndimage.label(sel, structure=EIGHT)
        for i in range(1, n + 1):
            comp = parts == i
            size = int(comp.sum())
            d = r["dist"][comp]
            out_frac = float((d > 1.5).mean())
            dmax = float(d.max())
            hand = float(r["hand_d"][comp].min())
            length, width = _shape(comp)
            opened = ndimage.binary_opening(comp, structure=EIGHT)
            thin = 1.0 - opened.sum() / max(1, size)
            inside_torso = float((r["shirt"] & comp).sum()) / max(1, size)
            stick = length >= 9 and width <= 3.5 and thin >= 0.6  # a shaft, a blade, a bow
            if masked:
                # coloured cloth is worn; only a coloured thing well out in the hand (a banner's cloth, a wand)
                bad = out_frac >= 0.75 and dmax >= 4 and hand <= 3 and thin >= 0.45 and size <= 60
                bad |= out_frac >= 0.5 and dmax >= 4 and hand <= 1 and thin >= 0.6 and size <= 40
                bad |= stick and out_frac >= 0.5 and dmax >= 4
            elif base:
                # the base outfit's own baked pieces: its leather, belts and trims are worn; what sticks out of the
                # figure (in the hand, or long and thin) is not
                bad = out_frac >= 0.5 and dmax >= 3.5 and (hand <= 3 or thin >= 0.55 or length >= 8)
                bad |= stick and (out_frac >= 0.25 or hand <= 2) and inside_torso < 0.5
                bad |= out_frac >= 0.85 and dmax >= 3 and size <= 40 and hand <= 4
            else:
                # an addon's baked pieces: weapons, wands, orbs, birds, a sword on the back, flames
                bad = out_frac >= 0.4 and dmax >= 3 and (hand <= 3.5 or thin >= 0.5 or length >= 8)
                bad |= stick
                bad |= thin >= 0.9 and length >= 14 and size <= 90  # a blade, a shaft (with its guard, its head)
                bad |= hand <= 1.5 and size <= 30 and inside_torso < 0.3
                bad |= out_frac >= 0.8 and dmax >= 2.5 and size <= 50
            # a long thin thing in the hand that reaches out of the figure: a staff, a sword, a spear (a belt or a
            # sash across the chest stays on the figure)
            bad |= thin >= 0.9 and length >= 14 and size <= 90 and dmax >= 4 and hand <= 4
            if bad:
                held |= comp
    if held.any():
        # the outline that went round what was removed only
        dark = alpha & ~solid
        kept = solid & ~held
        held |= _outline_of(dark, held, kept)
    return held


def _outline_of(dark, held, kept):
    """the dark pixels (outline, inner lines) that belong to what is removed: next to it and not more next to what
    stays (a blade's edge drawn across a robe goes with the blade)"""
    k = np.ones((3, 3), np.float32)
    nh = ndimage.convolve(held.astype(np.float32), k, mode="constant")
    nk = ndimage.convolve(kept.astype(np.float32), k, mode="constant")
    return dark & (nh > 0) & (nh >= nk)


# ------------------------------------------------------------------ 2. per mould: cape and skirt

def _dominant(lab, region, share=0.2):
    v = lab[region]
    if len(v) == 0:
        return set()
    c = np.bincount(v, minlength=5)
    return {int(i) for i in np.nonzero(c >= share * len(v))[0]}


def _torso_bound(pic, lab, r, skin):
    """the donor's pixels joined to its torso by the same material (label), and lit enough to be no seam"""
    on = (pic[..., 3] > 0) & (luma(pic[..., :3]) >= 30) & ~skin
    out = np.zeros(on.shape, bool)
    seed = on & r["shirt"]
    for v in np.unique(lab[seed]):
        parts, n = ndimage.label(on & (lab == v), structure=EIGHT)
        ids = np.unique(parts[seed & (lab == v)])
        out |= np.isin(parts, ids[ids > 0])
    return out


def mould_traits(sprites, look, sex, addons):
    """(cape labels, cape shares a label with the trousers, skirt score) of an outfit with its addons.
    cape: the torso's material covers the legs from behind and not from the front, and fills the gap between the
    legs walking north; skirt: it covers the legs from the front and fills the gap walking south"""
    key = ("traits", look, sex, tuple(addons))
    if key in _cache:
        return _cache[key]
    cover, gap, labels, legs_labels = {}, {}, {}, {}
    for way in (0, 2):
        got = tot = 0
        for phase in (1, 2, 3, 5, 6, 7):
            f = (way, True, phase, False)
            g = _leg_gap(sprites, f)
            pic, lab = compose(sprites, look, sex, addons, f)[:2]
            on = (pic[..., 3] > 0) & ~_skin(sprites, pic[..., :3], lab)
            got += int((on & g).sum())
            tot += int(g.sum())
        gap[way] = got / max(1, tot)
        f = STAND[way]
        r = ref(sprites, f)
        pic, lab = compose(sprites, look, sex, addons, f)[:2]
        skin = _skin(sprites, pic[..., :3], lab)
        bound = _torso_bound(pic, lab, r, skin)
        legs = (r["parts"] == 3)
        cover[way] = (bound & legs).sum() / max(1, legs.sum())
        labels[way] = _dominant(lab, bound & legs, 0.15)
        on = (pic[..., 3] > 0) & (luma(pic[..., :3]) >= DARK) & ~skin
        legs_labels[way] = _dominant(lab, on & legs, 0.2)
    cape = []
    if look in CAPES:
        # a cape seen on the back views (CAPES): its materials are those of the back
        if CAPES[look] == 0 or CAPES[look] in addons:
            f = STAND[0]
            r = ref(sprites, f)
            pic, lab = compose(sprites, look, sex, addons, f)[:2]
            on = (pic[..., 3] > 0) & (luma(pic[..., :3]) >= DARK) & ~_skin(sprites, pic[..., :3], lab)
            cape = sorted(_dominant(lab, on & (r["zones"] == BODY), 0.15))
    elif cover[0] >= 0.45 and cover[0] - cover[2] >= 0.25 and gap[0] >= 0.5:
        cape = sorted(labels[0])
    shared = bool(set(cape) & legs_labels[2])
    skirt = cover[2] if gap[2] >= 0.45 else min(cover[2], gap[2])
    _cache[key] = (cape, shared, float(skirt))
    return _cache[key]


def _leg_gap(sprites, frame):
    key = ("gap", frame)
    if key not in _cache:
        import paperdoll_v4_retrieval_body as VB
        _cache[key] = VB.leg_gap(sprites, frame)
    return _cache[key]


def _rgbkey(p):
    q = np.clip(p[..., :3], 0, 255).astype(np.int64)
    return (q[..., 0] << 16) | (q[..., 1] << 8) | q[..., 2]


def held_colours(sprites, look, sex, addon):
    """the colours of what a layer holds: those of the pieces taken out where it is plain (out of the figure, by
    the hand, long and thin) in a good share of the frames that show them. A held thing is drawn in the same colours
    in every frame, so where it lies in front of the body it is found by them"""
    key = ("heldcol", look, sex, addon)
    if key not in _cache:
        removed, present, count = {}, {}, {}
        for f in FRAMES:
            r = ref(sprites, f)
            for a, p, l in layers(sprites, look, sex, (addon,) if addon else (), f):
                if a != addon:
                    continue
                solid = (p[..., 3] > 0) & (luma(p[..., :3]) >= DARK)
                if not addon:
                    solid &= l == 0  # the outfit's own held things are baked; its coloured cloth is not one
                h = held_pieces(p, l, r, a == 0)
                k = _rgbkey(p)
                for c in np.unique(k[solid]).tolist():
                    present[c] = present.get(c, 0) + 1
                v, n = np.unique(k[solid & h], return_counts=True)
                for c, nn in zip(v.tolist(), n.tolist()):
                    removed[c] = removed.get(c, 0) + 1
                    count[c] = count.get(c, 0) + nn
        share = 0.2 if addon else 0.5
        _cache[key] = {c for c, n in removed.items() if count[c] >= 4 and n >= share * present[c]}
    return _cache[key]


def compose(sprites, look, sex, addons, frame, clean=True):
    """the outfit in a frame with what it holds taken out: rgba float, labels, removed (held pixels taken out of the
    base: holes), cut (every held pixel)"""
    r = ref(sprites, frame)
    pic = np.zeros((64, 64, 4), np.float32)
    lab = np.zeros((64, 64), np.uint8)
    holes = np.zeros((64, 64), bool)
    cut = np.zeros((64, 64), bool)
    for a, p, l in layers(sprites, look, sex, addons, frame):
        on = p[..., 3] > 0
        if clean:
            h = held_pieces(p, l, r, a == 0)
            colours = held_colours(sprites, look, sex, a)
            if colours:
                solid = on & (luma(p[..., :3]) >= DARK)
                skin = _skin(sprites, p[..., :3], l)
                if a:
                    # an addon: every pixel of those colours, and a piece mostly in them whole (the hand's grip)
                    by_colour = solid & np.isin(_rgbkey(p), list(colours))
                    parts, n = ndimage.label(solid, structure=EIGHT)
                    for i in range(1, n + 1):
                        c = parts == i
                        if (by_colour & c).sum() >= 0.4 * (c & ~skin).sum():
                            by_colour |= c
                else:
                    # the outfit itself: only a small baked piece mostly in those colours (a flame, an orb, a
                    # shaft in front of the chest), never pixels of its garment one by one
                    baked = solid & (l == 0)
                    hit = baked & np.isin(_rgbkey(p), list(colours))
                    by_colour = np.zeros_like(on)
                    parts, n = ndimage.label(baked, structure=EIGHT)
                    for i in range(1, n + 1):
                        c = parts == i
                        m = (c & ~skin).sum()
                        if m and (hit & c).sum() >= 0.6 * m and m <= 60:
                            by_colour |= c
                # a held thing's pixels and the small bits they enclose with it (its grip, a gem)
                grown_h = ndimage.binary_closing(h | by_colour, structure=EIGHT) & solid
                parts, n = ndimage.label(solid & ~(h | by_colour), structure=EIGHT)
                small = np.zeros_like(on)
                if n:
                    sizes = ndimage.sum(np.ones_like(parts), parts, index=np.arange(1, n + 1))
                    for i in np.nonzero(sizes <= 3)[0]:
                        c = parts == i + 1
                        if (grown_h & c).all():
                            small |= c
                h = h | by_colour | small
                dark = on & ~solid
                kept = solid & ~h
                h |= _outline_of(dark, h, kept)
            cut |= h
            if a == 0:
                holes |= h
            on &= ~h
        pic[on], lab[on] = p[on], l[on]
        holes &= ~on
    return pic, lab, holes, cut


# ------------------------------------------------------------------ 3. the torso of a frame

def extract(sprites, look, sex, addons, frame, region, cape=(), clean=True, shared=False):
    """one frame of a mould: (rgba uint8, channel uint8, stats dict)"""
    r = ref(sprites, frame)
    pic, lab, holes, cut = compose(sprites, look, sex, addons, frame, clean)
    alpha = pic[..., 3] > 0
    rgb = pic[..., :3]
    skin = _skin(sprites, rgb, lab)
    zones = r["zones"]
    garment = alpha & (zones == BODY)
    if region == "robe":
        garment |= alpha & (zones == LEGS)
    elif cape:
        # the cape whole: its material on the legs joined to the torso (from behind it covers them; from the other
        # ways, when the trousers are of the same material, only what hangs out past the legs)
        skin0 = _skin(sprites, rgb, lab)
        capeish = alpha & (zones == LEGS) & np.isin(lab, list(cape)) & _torso_bound(pic, lab, r, skin0)
        if shared and frame[0] != 0:
            capeish &= r["dist"] >= 1
            parts, n = ndimage.label(capeish, structure=EIGHT)
            if n:
                sizes = ndimage.sum(np.ones_like(parts), parts, index=np.arange(1, n + 1))
                capeish &= np.isin(parts, 1 + np.nonzero(sizes >= 4)[0])
        garment |= capeish
    garment &= ~skin & (r["dist"] <= REACH)
    # a hood or a collar by the head, away from the shoulders, is the helmet's place
    by_head = ndimage.binary_dilation(r["parts"] == 1, structure=EIGHT, iterations=2)
    garment &= ~(by_head & ~ndimage.binary_dilation(r["shirt"], structure=CROSS))
    # holes left by a base's held thing, inside the garment: filled from the garment around them
    hole = holes & (np.isin(zones, (BODY, LEGS) if region == "robe" else (BODY,)) | (zones == LEGS) & bool(cape))
    hole &= r["alpha"] | ndimage.binary_fill_holes(garment | holes)
    hole &= ~garment
    filled = 0
    if hole.any() and garment.any():
        solid = garment & (luma(rgb) >= DARK)
        src = solid if solid.any() else garment
        _, (iy, ix) = ndimage.distance_transform_edt(~src, return_indices=True)
        far = ndimage.distance_transform_edt(~src)
        hole &= far <= 4
        # only small holes are filled (a shaft's crossing): a big one would be smeared, it is left and rated
        hp, hn = ndimage.label(hole, structure=EIGHT)
        if hn:
            sizes = ndimage.sum(np.ones_like(hp), hp, index=np.arange(1, hn + 1))
            hole &= np.isin(hp, 1 + np.nonzero(sizes <= 15)[0])
        pic[hole] = pic[iy[hole], ix[hole]]
        lab[hole] = lab[iy[hole], ix[hole]]
        garment |= hole
        filled = int(hole.sum())
    # loose bits out past the figure: pieces that do not join the part on the figure, and thin stubs
    on_fig = garment & ndimage.binary_dilation(r["alpha"], structure=EIGHT)
    parts, n = ndimage.label(garment, structure=EIGHT)
    keep_ids = np.unique(parts[on_fig])
    garment &= np.isin(parts, keep_ids[keep_ids > 0])
    solid = garment & (luma(pic[..., :3]) >= DARK)
    outside = solid & (r["dist"] > 1.5)
    stubs = 0
    if outside.any():
        body_part = ndimage.binary_opening(solid, structure=EIGHT) | (solid & (r["dist"] <= 1.5))
        thin = outside & ~ndimage.binary_dilation(body_part, structure=EIGHT)
        sp, m = ndimage.label(thin, structure=EIGHT)
        for i in range(1, m + 1):
            c = sp == i
            length, width = _shape(c)
            if length >= 3 and r["hand_d"][c].min() <= 4 and (lab[c] == 0).mean() > 0.5:
                garment &= ~c
                stubs += int(c.sum())
    # an outline pixel with nothing of the garment next to it is gone too
    dark = garment & (luma(pic[..., :3]) < DARK)
    lone = dark & ~ndimage.binary_dilation(garment & ~dark, structure=EIGHT)
    garment &= ~lone
    # what is left that may still be a held thing's: small loose pieces, and what is far out by the hands
    parts, n = ndimage.label(garment, structure=EIGHT)
    stray = 0
    if n > 1:
        sizes = ndimage.sum(np.ones_like(parts), parts, index=np.arange(1, n + 1))
        stray += int(sizes[sizes < 8].sum())
    stray += int((garment & (r["dist"] >= 4) & (r["hand_d"] <= 5)).sum()) if not cape and region == "body" else 0
    out = np.zeros((64, 64, 4), np.uint8)
    out[garment] = np.clip(pic[garment], 0, 255).astype(np.uint8)
    out[garment, 3] = 255
    ch = np.where(garment, lab, 0).astype(np.uint8)
    stats = dict(n=int(garment.sum()), cut=int((cut & r["dist"].__le__(REACH) & np.isin(zones, (BODY, LEGS))).sum()),
                 filled=filled, stubs=stubs, stray=stray)
    return out, ch, stats


# ------------------------------------------------------------------ the library: build, store, read

def sources(sprites):
    import paperdoll_v4_retrieval_head as H
    return [(look, sex, name) for look, sex, name in H.sources(sprites) if look not in NOT_WEARABLE]


def _combos(sprites, look, sex):
    out = [()]
    has = []
    for a in (1, 2):
        n = 0
        for way in range(4):
            p = np.array(frame_of(sprites, look, STAND[way], addon=a).convert("RGBA"))
            n += int((p[..., 3] > 0).sum())
        if n >= 12:
            has.append(a)
    for a in has:
        out.append((a,))
    if len(has) == 2:
        out.append((1, 2))
    return out


def _signature(frames):
    return np.stack([f[..., 3] > 0 for f in frames])


def holes_of(sprites, frames, source=None):
    """holes, standing in the 4 ways: background enclosed by the torso where the Citizen wears his shirt and the
    outfit itself had something that is not skin (what cleaning took away and did not fill; a neckline or a bare
    chest the outfit shows is no hole), and background enclosed anywhere. source: (look, sex, addons)"""
    holes, enclosed = 0, 0
    for way in range(4):
        f = STAND[way]
        on = frames[FRAMES.index(f)][..., 3] > 0
        inside = ndimage.binary_fill_holes(on) & ~on
        enclosed += int(inside.sum())
        inside &= ref(sprites, f)["shirt"]
        if source is not None:
            pic = np.zeros((64, 64, 4), np.float32)
            lab = np.zeros((64, 64), np.uint8)
            for a, p, l in layers(sprites, source[0], source[1], source[2], f):
                sel = p[..., 3] > 0
                pic[sel], lab[sel] = p[sel], l[sel]
            inside &= (pic[..., 3] > 0) & ~_skin(sprites, pic[..., :3], lab)
        holes += int(inside.sum())
    return holes, enclosed


def score(m):
    """the quality (0..1) and grade of a mould from its metrics"""
    q = 1.0
    q -= (72 - m["complete"]) / 72.0 * 1.5          # frames missing (or with a torso cut to a stub)
    q -= min(0.3, m["holes"] * 0.03)                # the shirt showing through where cleaning cut
    q -= max(0.0, m["bare"] - 0.15) * 1.2           # the Citizen's shirt left bare (an open vest, a bare chest)
    q -= min(0.25, m["filled"] * 0.02)              # pixels painted in where a base's held thing was
    q -= min(0.2, m["stubs"] * 0.05)                # thin stubs cut by the hands
    q -= min(0.15, m["cut"] * 0.003)                # how much was cut out at all (risk of leftovers)
    q -= min(0.3, m["stray"] * 0.06)                # loose bits, things far out by the hands
    q -= max(0.0, m["wobble"] - 0.45) * 0.5         # its size jumping along the walk
    q = float(np.clip(q, 0, 1))
    return round(q, 3), "A" if q >= 0.85 else "B" if q >= 0.65 else "C"


def rate(frames, chans, stats, sprites):
    """quality metrics of a mould: complete (frames with a full torso), holes, cut, filled, stubs, stability"""
    counts = np.array([s["n"] for s in stats], float)
    groups = {}
    for i, f in enumerate(FRAMES):
        groups.setdefault((f[0], f[3]), []).append(i)
    complete = 0
    wobble = []
    for g, idx in groups.items():
        c = counts[idx]
        med = np.median(c)
        complete += int(((c >= 0.75 * med) & (c >= 25)).sum())
        if med > 0:
            wobble.append(float(np.abs(c - med).max() / med))
    holes, enclosed = holes_of(sprites, frames)
    bare, shirt_total = 0, 0
    for way in range(4):
        on = frames[FRAMES.index(STAND[way])][..., 3] > 0
        sh = ndimage.binary_erosion(ref(sprites, STAND[way])["shirt"], structure=CROSS)
        bare += int((sh & ~on).sum())
        shirt_total += int(sh.sum())
    mean = lambda k: float(np.mean([s.get(k, 0) for s in stats]))  # noqa: E731
    m = dict(complete=complete, holes=holes, enclosed=enclosed, bare=round(bare / max(1, shirt_total), 3),
             cut=round(mean("cut"), 1), filled=round(mean("filled"), 1), stubs=round(mean("stubs"), 2),
             stray=round(mean("stray"), 2), wobble=round(max(wobble) if wobble else 1.0, 3),
             pixels=int(np.median(counts)))
    m["quality"], m["grade"] = score(m)
    return m


def _frames_of(lib, i):
    out = []
    for j in range(len(FRAMES)):
        k = i * len(FRAMES) + j
        a, b = lib["offsets"][k], lib["offsets"][k + 1]
        pos = lib["coords"][a:b].astype(np.int64)
        p = np.zeros((64, 64, 4), np.uint8)
        p[pos // 64, pos % 64] = lib["values"][a:b, :4]
        out.append(p)
    return out


def rerate(sprites, path=LIBRARY):
    """the library's metrics, quality and the hand-checked verdicts (REVIEW) brought up to date, frames kept"""
    with np.load(path) as f:
        lib = dict(index=json.loads(str(f["index"])), offsets=f["offsets"], coords=f["coords"], values=f["values"])
    for i, e in enumerate(lib["index"]):
        if not e.get("holes_checked"):
            e["holes"], e["enclosed"] = holes_of(sprites, _frames_of(lib, i), (e["look"], e["sex"], tuple(e["addons"])))
            e["holes_checked"] = True
        if e["kind"] == "cape" and not CAPES.get(e["look"], 0) in e["addons"]:
            e["kind"] = KINDS.get(e["name"], "cloth")
        e["quality"], e["grade"] = score(e)
        verdict = REVIEW.get((e["look"], tuple(e["addons"]), e["region"])) or REVIEW.get((e["look"], None, None))
        if verdict:
            e.update(verdict)
            if "grade" in verdict and "quality" not in verdict:
                e["quality"] = min(e["quality"], {"A": 1.0, "B": 0.84, "C": 0.64, "X": 0.0}[verdict["grade"]])
    np.savez_compressed(path, index=json.dumps(lib["index"]), offsets=lib["offsets"], coords=lib["coords"],
                        values=lib["values"])
    _cache.pop("lib", None)
    return path


# verdicts from looking at the contact sheets: (look, addons, region) or (look, None, None) for all of an outfit ->
# fields that override the automatic ones (kind, grade "X" = rejected: still in the library, never auto-picked)
REVIEW = {(132, (1,), "body"): {"kind": "coat"}, (133, (2,), "body"): {"kind": "cape"},
          (133, (2,), "robe"): {"kind": "robe"}, (472, (1,), "robe"): {"kind": "coat"},
          (472, (1, 2), "robe"): {"kind": "coat"}}


def build_outfit(sprites, look, sex, name, log=sys.stderr):
    """the moulds of one outfit: [(info dict, coords per frame, values per frame)]"""
    import time
    t0 = time.time()
    kind = KINDS.get(name, "cloth")
    seen, out = {}, []
    for addons in _combos(sprites, look, sex):
        cape, shared, skirt = mould_traits(sprites, look, sex, addons)
        regions = ["body"] + (["robe"] if skirt >= 0.4 or (skirt >= 0.25 and kind in ("robe", "coat")) else [])
        for region in regions:
            frames, chans, stats = [], [], []
            for f in FRAMES:
                p, c, s = extract(sprites, look, sex, addons, f, region, cape, shared=shared)
                frames.append(p), chans.append(c), stats.append(s)
            sig = _signature(frames)
            # an addon that adds nothing to the torso (a hat, a held thing taken out) is not a new mould
            if any((sig ^ other).sum() < 72 * 4 for other in seen.get(region, [])):
                continue
            seen.setdefault(region, []).append(sig)
            m = rate(frames, chans, stats, sprites)
            k = kind
            flags = []
            if cape:
                flags.append("cape")
                if CAPES.get(look, 0) in addons:
                    k = "cape"  # the cape is the addon's (a curated one: the automatic test also takes long coats)
            if skirt >= 0.4:
                flags.append("skirt")
            if region == "robe" and k not in ("robe", "coat", "cape"):
                flags.append("as-robe")
            if m["cut"] > 0:
                flags.append("cleaned")
            e = dict(look=look, addons=list(addons), region=region, sex=sex, name=name, kind=k, flags=flags,
                     skirt=round(skirt, 2), cape_channels=cape, **m)
            cs, vs = [], []
            for p, c in zip(frames, chans):
                on = p[..., 3] > 0
                ys, xs = np.nonzero(on)
                cs.append((ys * 64 + xs).astype(np.uint16))
                vs.append(np.concatenate([p[on], c[on][:, None]], 1).astype(np.uint8))
            out.append((e, cs, vs))
            print("%5.0fs %d %s %s %s %s q=%.2f %s" % (time.time() - t0, look, name, addons, region, k,
                                                       m["quality"], flags), file=log, flush=True)
    return out


def build(sprites, out=LIBRARY, only=None, log=sys.stderr, chunks=None):
    """every outfit x addon combination x region, cleaned, rated, tagged; stored sparse in an npz. chunks: a
    directory keeping each outfit's moulds as it is done (a build stopped half way goes on from there)"""
    import pickle
    index, coords, values, offsets = [], [], [], [0]
    for look, sex, name in sources(sprites):
        if only and look not in only:
            continue
        path = os.path.join(chunks, "%d.pkl" % look) if chunks else None
        if path and os.path.exists(path):
            done = pickle.load(open(path, "rb"))
        else:
            done = build_outfit(sprites, look, sex, name, log)
            if path:
                os.makedirs(chunks, exist_ok=True)
                pickle.dump(done, open(path + ".tmp", "wb"))
                os.replace(path + ".tmp", path)
        for e, cs, vs in done:
            index.append(e)
            for c, v in zip(cs, vs):
                coords.append(c), values.append(v)
                offsets.append(offsets[-1] + len(c))
    np.savez_compressed(out, index=json.dumps(index), offsets=np.array(offsets, np.int64),
                        coords=np.concatenate(coords), values=np.concatenate(values))
    return out


def library():
    if "lib" not in _cache:
        with np.load(LIBRARY) as f:
            index = json.loads(str(f["index"]))
            _cache["lib"] = dict(index=index, offsets=f["offsets"], coords=f["coords"], values=f["values"],
                                 keys={(e["look"], tuple(e["addons"]), e["region"]): i for i, e in enumerate(index)})
    return _cache["lib"]


def _key(mould):
    look, addons, region = mould
    return int(look), tuple(sorted(int(a) for a in addons if a)), region


def has(mould):
    return _key(mould) in library()["keys"]


def info(mould):
    lib = library()
    return lib["index"][lib["keys"][_key(mould)]]


def moulds(kind=None, region=None, min_quality=0.0, sex=None):
    """the library's index, best first: dicts with look, addons, region, name, sex, kind, flags, quality, grade..."""
    out = [e for e in library()["index"] if (kind is None or e["kind"] == kind) and
           (region is None or e["region"] == region) and e["quality"] >= min_quality and (sex is None or e["sex"] == sex)]
    return sorted(out, key=lambda e: -e["quality"])


def piece(sprites, mould, frame):
    """one frame of a mould: picture (64x64x4 uint8) and its mask channel per pixel (0 baked, 1..4 head body legs
    feet), as paperdoll_molds.piece. A mould the library does not have (head, legs, feet) is paperdoll_molds'"""
    lib = library()
    i = lib["keys"].get(_key(mould))
    if i is None:
        import paperdoll_molds
        return paperdoll_molds.piece(sprites, mould, frame)
    k = i * len(FRAMES) + FRAMES.index(frame)
    a, b = lib["offsets"][k], lib["offsets"][k + 1]
    pos = lib["coords"][a:b].astype(np.int64)
    v = lib["values"][a:b]
    picture = np.zeros((64, 64, 4), np.uint8)
    channel = np.zeros((64, 64), np.uint8)
    picture[pos // 64, pos % 64] = v[:, :4]
    channel[pos // 64, pos % 64] = v[:, 4]
    return picture, channel


# ------------------------------------------------------------------ layers painted in an item's colours

def channel_order(sprites, mould):
    from outfit_parts import HEAD as _H
    _, channel = piece(sprites, mould, STAND[2])
    counts = [(int((channel == c).sum()), c) for c in (_H, BODY, LEGS, FEET)]
    return [c for n, c in sorted(counts, reverse=True) if n >= 3]


class Moulded:
    """a layer: a library mould painted in palette colours (.frame(f) -> 64x64x4, .on_top), as paperdoll_molds'"""
    on_top = {0: True, 1: True, 2: True, 3: True}

    def __init__(self, sprites, mould, colours, channels=None):
        self.sprites, self.mould = sprites, _key(mould)
        order = channels or channel_order(sprites, self.mould)
        colours = list(colours) or [0]
        self.colours = {c: colours[min(i, len(colours) - 1)] for i, c in enumerate(order)}
        self.archetype = "x5 libbody %d%s %s" % (self.mould[0], "+" + "".join(map(str, self.mould[1]))
                                                  if self.mould[1] else "", self.mould[2])
        self._frames = {}

    def frame(self, f):
        if f not in self._frames:
            from paperdoll_molds import paint
            picture, channel = piece(self.sprites, self.mould, f)
            self._frames[f] = paint(picture, channel, self.colours)
        return self._frames[f]


# the library's mould for an item when none is given: its kind (paperdoll_molds.kind_of) -> the best moulds of the
# library of that kind, one of them by the item's id (so items alike vary a little)
ITEM_KIND = {"robe": ("robe", "robe"), "dress": ("robe", "robe"), "coat": ("coat", None), "cape": ("cape", None),
             "leather": ("leather", "body"), "cloth": ("cloth", "body"), "fur": ("fur", "body"),
             "scale": ("scale", "body"), "golden": ("ornate", "body"), "plate": ("plate", "body")}


def auto_mould(entry, top=6):
    import paperdoll_molds
    kind = paperdoll_molds.kind_of(entry)
    if entry.get("slot") != "body" or kind not in ITEM_KIND:
        return None
    k, region = ITEM_KIND[kind]
    pool = [e for e in moulds(kind=k, region=region) if e["grade"] == "A" and e["sex"] == "male"][:top]
    if not pool:
        pool = [e for e in moulds(kind=k, region=region) if e["grade"] in ("A", "B")][:top]
    if not pool:
        return None
    e = pool[entry["id"] % len(pool)]
    return e["look"], tuple(e["addons"]), e["region"]


def make_mould(sprites, entry, mould=None, colours=None):
    """a body item's layer from the library: its mould (given, else by its kind) in its icon's colours"""
    import paperdoll_molds
    mould = mould or auto_mould(entry)
    if mould is None:
        return None
    colours = colours or paperdoll_molds.icon_colours(sprites, entry["id"])
    return Moulded(sprites, mould, colours)


def live_mould(entry):
    """the body mould paperdoll_molds gives an item today (its table, else its kind's pool), as a library key"""
    import paperdoll_molds
    row = paperdoll_molds.load_table().get(str(entry["id"]))
    if row:
        return int(row["look"]), tuple(a for a in row.get("addons", ()) if a), row["region"]
    m = paperdoll_molds.auto_mould(entry)
    return _key(m) if m else None


def make_x5(sprites, entry):
    """engine interface, DROP-IN: a body item keeps the mould it has today (paperdoll_molds' table or pool), cut
    from this clean library instead of on the fly; None when the library has no such mould (or it is rejected)"""
    if entry.get("slot") != "body":
        return None
    mould = live_mould(entry)
    if mould is None or not has(mould) or info(mould)["grade"] == "X":
        return None
    return make_mould(sprites, entry, mould)


def make_x5_pick(sprites, entry):
    """engine interface, PICK: a body item takes one of the best library moulds of its kind (auto_mould)"""
    if entry.get("slot") != "body":
        return None
    return make_mould(sprites, entry)


# ------------------------------------------------------------------ contact sheets

NEUTRAL = {HEAD: 2, BODY: 0, LEGS: 12, FEET: 16}  # the template grey (white), pale tints for the other channels


def sheets(sprites, body, out_dir, per=40, z=2, crop=46, entries=None, name="libbody"):
    """the whole library on the naked body, painted neutrally: S E N W standing, walking S and E, mounted E; the
    raw (uncleaned) S and E for the moulds that were cleaned; name, kind, flags, quality"""
    from PIL import Image, ImageDraw, ImageFont
    import paperdoll_all as A
    from paperdoll_molds import paint
    os.makedirs(out_dir, exist_ok=True)
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 10)
    fr = [STAND[2], STAND[1], STAND[0], STAND[3], (2, True, 2, False), (1, True, 5, False), (1, False, 0, True)]
    entries = entries if entries is not None else sorted(library()["index"], key=lambda e: (KIND_LIST.index(
        e["kind"]) if e["kind"] in KIND_LIST else 99, -e["quality"]))
    cols = 2
    cw = (len(fr) + 2) * crop * z + 14
    rh = crop * z + 14
    paths = []
    gcol = {"A": (150, 255, 150), "B": (255, 230, 120), "C": (255, 130, 110), "X": (200, 120, 255)}
    for s in range(0, len(entries), per):
        chunk = entries[s:s + per]
        sh = Image.new("RGB", (cols * cw, ((len(chunk) + cols - 1) // cols) * rh), (88, 120, 60))
        d = ImageDraw.Draw(sh)
        for k, e in enumerate(chunk):
            x0, y0 = (k % cols) * cw, (k // cols) * rh
            mould = (e["look"], tuple(e["addons"]), e["region"])
            label = "%s %d%s %s %s %s q%.2f %s" % (e["grade"], e["look"], "+" + "".join(map(str, e["addons"]))
                                                   if e["addons"] else "", e["region"], e["name"][:18], e["kind"],
                                                   e["quality"], ",".join(e["flags"]))
            d.text((x0 + 2, y0), label, fill=gcol[e["grade"]], font=font)
            for j, f in enumerate(fr):
                p, c = piece(sprites, mould, f)
                layer = paint(p, c, NEUTRAL)
                im = Image.fromarray(A.wearing(body, layer, f, [])).crop((64 - crop, 64 - crop, 64, 64))
                im = im.resize((crop * z, crop * z), Image.NEAREST)
                sh.paste(im, (x0 + j * crop * z, y0 + 12), im)
            # the raw outfit (what was cut from), S and E, dimmed background
            for j, f in enumerate(fr[:2]):
                pic = Image.new("RGBA", (64, 64))
                for a, p, l in layers(sprites, e["look"], e["sex"], e["addons"], f):
                    pic.alpha_composite(Image.fromarray(np.clip(p, 0, 255).astype(np.uint8)))
                im = pic.crop((64 - crop, 64 - crop, 64, 64)).resize((crop * z, crop * z), Image.NEAREST)
                x = x0 + (len(fr) + j) * crop * z + 6
                d.rectangle((x, y0 + 12, x + crop * z - 1, y0 + 12 + crop * z - 1), fill=(70, 90, 50))
                sh.paste(im, (x, y0 + 12), im)
        path = os.path.join(out_dir, "%s_%02d.png" % (name, s // per))
        sh.save(path)
        paths.append(path)
    return paths


def demo(sprites, body, out, specs, colours=(94, 114, 79, 76)):
    """a strip per mould ("look:addons:region", e.g. "134:12:body"), painted in palette colours, on the body: S E N W
    standing, walking S and E, mounted E"""
    from PIL import Image
    import paperdoll_all as A
    fr = [STAND[2], STAND[1], STAND[0], STAND[3], (2, True, 2, False), (1, True, 5, False), (1, False, 0, True)]
    z, crop = 3, 46
    sheet = Image.new("RGB", (len(fr) * crop * z, len(specs) * crop * z), (88, 120, 60))
    for i, spec in enumerate(specs):
        look, addons, region = spec.split(":")
        layer = Moulded(sprites, (int(look), tuple(int(c) for c in addons if c != "0"), region), list(colours))
        for j, f in enumerate(fr):
            im = Image.fromarray(A.wearing(body, layer.frame(f), f, [])).crop((64 - crop, 64 - crop, 64, 64))
            im = im.resize((crop * z, crop * z), Image.NEAREST)
            sheet.paste(im, (j * crop * z, i * crop * z), im)
    sheet.save(out)
    return out


def _init():
    S = "/tmp/claude-0/-home-user/982a56b6-c70a-5d10-ad60-91d56c2c99f2/scratchpad"
    import paperdoll_all as A
    A._init("/home/user/brevesotserv-client/data/things/1525", S + "/mapper", os.path.join(HERE, "tibia-body.json"))
    return A._state["sprites"], A._state["body"]


if __name__ == "__main__":
    sp, bd = _init()
    if sys.argv[1] == "build":
        only = set(int(x) for x in sys.argv[3].split(",")) if len(sys.argv) > 3 else None
        print(build(sp, sys.argv[2] if len(sys.argv) > 2 else LIBRARY, only, chunks=os.environ.get("X5_CHUNKS")))
    elif sys.argv[1] == "rerate":
        print(rerate(sp, sys.argv[2] if len(sys.argv) > 2 else LIBRARY))
    elif sys.argv[1] == "demo":
        print(demo(sp, bd, sys.argv[2], sys.argv[3].split(",")))
    elif sys.argv[1] == "sheets":
        for p in sheets(sp, bd, sys.argv[2]):
            print(p)
