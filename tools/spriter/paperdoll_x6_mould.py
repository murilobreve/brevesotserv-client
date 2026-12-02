# Paper doll x6 "inhand": the official Armoured Archer's bow and quiver as MOULDS (paperdoll_x6_ranged's bows,
# paperdoll_x6_quiver's quivers).
#
# The owner (2026-12-02), after showing the game to friends: "Only the BOW is still not in the correct hand, not the
# correct way ... maybe the bow can be made a bit different, according to this outfit I sent you. And look at the
# QUIVER too" (translated; his pictures: the Armoured Archer, outfit 1618 with its addons, facing south and west).
#
# The archer's second addon (1618/2) is the bow AND the quiver, in one layer, in all 72 frames (4 ways, standing,
# 8 walking phases, on foot and mounted), drawn over the body with what the body hides already left out; it draws
# no hand (the archer's base draws the arm). Its colours are baked (no mask channel). They are told apart here by
# colour: the bow is a wood ramp and a blue grey metal, the quiver an orange brown leather and grey feathers; the
# black outline, the string and the darkest browns (both use them) go to the part they touch (the nearest coloured
# pixel through the drawing itself, so a string goes to its bow).
#
# A mould is then painted in an item's colours: each of the donor's parts (the bow's wood and metal, the quiver's
# leather) takes a ramp from the item's icon (paperdoll_kit.palette: its main and accent groups), tone for tone by
# brightness, so the shape and the shading are the archer's and the colours the item's. The bow's tips (its last
# pixels of wood) take the accent as well: with the wood one or two pixels thick, a bow's second colour (the green
# of a composite hornbow, the gold of an elvish bow) shows there or not at all. The feathers stay as drawn (arrows
# are arrows), the black outline and the string stay black.
#
# On the bare Citizen (our body) the mould sits where the archer holds it: our hanging right fist is at the bow's
# grip going east and north and two pixels above it going south (the two bodies share the frame's anchor).
#
#   archer(sprites)                        -> Archer: .bow[f], .quiver[f] (64x64x4 uint8), .parts[f] ({name: mask}:
#                                             wood, metal, tips (the wood at the bow's ends), leather, feather)
#   painted(picture, parts, ramps)         -> the picture with each part in its ramp
#   item_ramps(sprites, entry)             -> {"main": 6 tones, "accent": 6 tones} of the item's icon
import numpy as np
from scipy import ndimage

from outfit_parts import FRAMES, frame_of, luma

LOOK, ADDON = 1618, 2
# the archer's own colours, by part (darkest first in each)
WOOD = [(52, 25, 15), (76, 40, 26), (96, 55, 35), (122, 78, 56), (150, 96, 69)]
METAL = [(66, 81, 86), (103, 121, 127), (153, 168, 173)]
LEATHER = [(25, 11, 6), (28, 10, 4), (38, 18, 8), (55, 21, 5), (69, 40, 30), (72, 37, 20), (116, 67, 43),
           (144, 79, 47), (149, 94, 67), (201, 126, 79)]
FEATHER = [(113, 93, 85), (132, 89, 73), (147, 126, 119), (173, 153, 146)]
# what decides a pixel's object: the bow's own colours and the quiver's; the rest (black, (52, 25, 15) which both
# use, a few greys) goes to the object it touches
BOW_SEED = WOOD[1:] + METAL
QUIVER_SEED = LEATHER + FEATHER
EIGHT = np.ones((3, 3), bool)
_cache = {}


def _is(picture, colours):
    rgb = picture[..., :3].astype(np.int64)
    code = (rgb[..., 0] << 16) | (rgb[..., 1] << 8) | rgb[..., 2]
    want = [(r << 16) | (g << 8) | b for r, g, b in colours]
    return (picture[..., 3] > 0) & np.isin(code, want)


def _split(picture):
    """the addon's pixels in two: (bow, quiver) masks. The seeds by colour; a black or shared dark pixel touching
    them goes to the side most of its coloured neighbours are on (an outline to what it outlines); one touching
    neither is the string, the bow's (a flood through the drawing gave the string to the quiver where it passes
    beside it)"""
    alpha = picture[..., 3] > 0
    bow, quiver = _is(picture, BOW_SEED), _is(picture, QUIVER_SEED)
    left = alpha & ~bow & ~quiver
    count = np.ones((3, 3), int)
    nb = ndimage.convolve(bow.astype(int), count, mode="constant")
    nq = ndimage.convolve(quiver.astype(int), count, mode="constant")
    quiver = quiver | (left & (nq > nb))
    # a speck of one or two pixels away from the quiver is the string peeking past the body
    pieces, count = ndimage.label(quiver, EIGHT)
    for k in range(1, count + 1):
        if (pieces == k).sum() <= 2:
            quiver &= pieces != k
    return alpha & ~quiver, quiver


TIP = 2.5  # pixels of wood at a tip of the bow that take the item's accent (its nocks, as most bows' icons have)


def _tips(wood, metal):
    """the wood at the bow's two tips: in each limb (a piece of the bow's colours: the body cuts the bow in two in
    every way) the pixels near its end farthest from the grip (the frame's middle of the bow's pixels between the
    pieces)"""
    pieces, count = ndimage.label(wood | metal, EIGHT)
    sizes = [(pieces == k).sum() for k in range(1, count + 1)]
    limbs = [k + 1 for k in np.argsort(sizes)[::-1][:2] if sizes[k] >= 6]
    out = np.zeros_like(wood)
    if not limbs:
        return out
    ys, xs = np.nonzero(np.isin(pieces, limbs))
    if len(limbs) == 2:
        # the grip: between the two limbs' nearest ends
        a = np.argwhere(pieces == limbs[0])
        b = np.argwhere(pieces == limbs[1])
        d = ((a[:, None, :] - b[None]) ** 2).sum(-1)
        i, j = np.unravel_index(np.argmin(d), d.shape)
        grip = (a[i] + b[j]) / 2.0
    else:
        grip = np.array([ys.mean(), xs.mean()])
    for k in limbs:
        own = np.argwhere(pieces == k)
        end = own[np.argmax(((own - grip) ** 2).sum(1))]
        near = ((own - end) ** 2).sum(1) <= TIP ** 2
        out[own[near][:, 0], own[near][:, 1]] = True
    return out & wood


class Archer:
    """the archer's bow and quiver in each of the 72 frames, apart, with the parts each is painted by"""

    def __init__(self, sprites):
        self.bow, self.quiver, self.parts = {}, {}, {}
        for f in FRAMES:
            p = np.array(frame_of(sprites, LOOK, f, addon=ADDON).convert("RGBA"))
            b, q = _split(p)
            self.bow[f] = np.where(b[..., None], p, 0).astype(np.uint8)
            self.quiver[f] = np.where(q[..., None], p, 0).astype(np.uint8)
            wood = b & _is(p, WOOD)
            self.parts[f] = {"wood": wood, "metal": b & _is(p, METAL), "tips": _tips(wood, b & _is(p, METAL)),
                             "leather": q & _is(p, LEATHER), "feather": q & _is(p, FEATHER)}


def archer(sprites):
    key = id(sprites)
    if key not in _cache:
        _cache[key] = Archer(sprites)
    return _cache[key]


# ------------------------------------------------------------------ painting
DONOR_TONES = {"wood": WOOD, "tips": WOOD, "metal": METAL, "leather": LEATHER}


def item_ramps(sprites, entry):
    """the item's colours as ramps of 6 tones, darkest first: its main group and its accent (a second group of
    another hue: a gold trim, a gem, a glow); without an accent, the main's light end does"""
    from paperdoll_kit import palette
    pal = palette(sprites, entry["id"])
    main = np.asarray(pal["main"], float)
    accent = pal["accent"] if pal["accent"] is not None else main[2:].repeat(2, 0)[:6]
    return {"main": main, "accent": np.asarray(accent, float)}


def painted(picture, parts, ramps):
    """the picture with each named part tone for tone in its ramp: the donor part's colours sorted by brightness,
    the k-th of n taking the ramp's tone at the same place. ramps: {part: 6 tones or None (kept)}"""
    out = picture.copy()
    for name, mask in parts.items():
        ramp = ramps.get(name)
        if ramp is None or not mask.any():
            continue
        tones = sorted(DONOR_TONES[name], key=lambda c: luma(np.array(c, float)))
        lum = luma(np.array(tones, float))
        lo, hi = lum[0], lum[-1]
        ys, xs = np.nonzero(mask)
        level = luma(picture[ys, xs, :3].astype(float))
        at = np.clip((level - lo) / max(hi - lo, 1.0), 0, 1) * (len(ramp) - 1)
        low = np.floor(at).astype(int)
        high = np.minimum(low + 1, len(ramp) - 1)
        mix = (at - low)[:, None]
        # the nearest tone, not a blend: a pixel art ramp has its own steps
        colour = np.where(mix < 0.5, ramp[low], ramp[high])
        out[ys, xs, :3] = np.clip(np.round(colour), 0, 255).astype(np.uint8)
    return out
