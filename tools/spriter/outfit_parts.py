# Equipment on a character, made of the official outfits' own pixels.
#
# What was learnt from the client's sprites:
#   - every outfit is drawn on one skeleton with one walk: in 238 of the 252
#     outfits of outfits.xml the middle of the figure moves with the Citizen's
#     within a pixel along the walk, in the other 14 within 1.3 (capes, long
#     weapons): learn_outfits.py, tibia-outfits.json. An outfit is 4 ways x
#     (1 standing + 8 walking frames) x (on foot, mounted), a picture and a
#     mask of its four colours each: 144 sprites, too many to draw by hand
#     for every item, which is why this is done from what exists;
#   - the mask's colours are not anatomy (the Knight's "legs" colour is on
#     his chest too), but the Citizen's are: yellow his head, red his torso
#     and arms, green his legs, blue his feet. So the Citizen's masks are the
#     map of the body: a pixel of any outfit's frame belongs to the part of
#     the Citizen that is nearest to it in the same frame;
#   - an official outfit is already a set of equipment (the Knight is a plate
#     armour and plate legs, the Retro Knight a closed helm), so a piece of
#     equipment is that part of a donor outfit, its grey pixels in the colours
#     of the item's own sprite;
#   - the Warrior carries his sword on his back (addon 2): where its hilt is in
#     every frame, that the body hides it going east and south, and its size
#     (20 pixels; an item's sprite is 32) are read from that addon, and the
#     weapon drawn there is the item's own sprite, made smaller.
#
#   anatomy = Anatomy(sprites)                      # the male body; Anatomy(sprites, 136) the female
#   base, mask = wear(sprites, anatomy, 128, {"body": Piece(131, 3357)}, frame)
#   base, mask = OnTheBack(sprites, 3281, 24).put(base, mask, frame)
# boneco.py makes the prototype with it. Not done: the female sword (her
# Warrior's addon was not measured), a weapon in the hand, shields, and
# showing it on any outfit in the game (boneco.py makes whole outfits, one for
# each combination; see the README).
import math

import numpy as np
from PIL import Image

HEAD, BODY, LEGS, FEET = 1, 2, 3, 4
PARTS = {"head": HEAD, "body": BODY, "legs": LEGS, "feet": FEET}
MASK = {HEAD: (255, 255, 0), BODY: (255, 0, 0), LEGS: (0, 255, 0), FEET: (0, 0, 255)}
# what is drawn over what, and how far (pixels) a part reaches past its place so that it brings its own edge
ORDER = [("feet", 1), ("legs", 1), ("body", 2), ("head", 2)]
# every picture of an outfit: (way 0..3 N E S W, moving, phase, mounted)
FRAMES = [(d, moving, phase, mounted) for mounted in (False, True) for d in range(4)
          for moving, phase in [(False, 0)] + [(True, p) for p in range(8)]]


def outfit_colour(colour):
    """a colour of the client's outfit palette (0..132) as r, g, b"""
    steps, values = 19, 7
    if colour >= steps * values:
        colour = 0
    if colour % steps != 0:
        loc1 = colour % steps / 18.0
        loc2, loc3 = {0: (0.25, 1.0), 1: (0.25, 0.75), 2: (0.5, 0.75), 3: (0.667, 0.75),
                      4: (1.0, 1.0), 5: (1.0, 0.75), 6: (1.0, 0.5)}[colour // steps]
    else:
        loc1, loc2 = 0, 0
        loc3 = 1 - colour / steps / values
    if loc3 == 0:
        return (0, 0, 0)
    if loc2 == 0:
        v = int(loc3 * 255)
        return (v, v, v)
    if loc1 < 1 / 6:
        r = loc3; b = loc3 * (1 - loc2); g = b + (loc3 - b) * 6 * loc1
    elif loc1 < 2 / 6:
        g = loc3; b = loc3 * (1 - loc2); r = g - (loc3 - b) * (6 * loc1 - 1)
    elif loc1 < 3 / 6:
        g = loc3; r = loc3 * (1 - loc2); b = r + (loc3 - r) * (6 * loc1 - 2)
    elif loc1 < 4 / 6:
        b = loc3; r = loc3 * (1 - loc2); g = b - (loc3 - r) * (6 * loc1 - 3)
    elif loc1 < 5 / 6:
        b = loc3; g = loc3 * (1 - loc2); r = g + (loc3 - g) * (6 * loc1 - 4)
    else:
        r = loc3; g = loc3 * (1 - loc2); b = r - (loc3 - g) * (6 * loc1 - 5)
    return (int(r * 255), int(g * 255), int(b * 255))


def mask_labels(mask):
    """which of the four colours each pixel of a mask is (0: none)"""
    a = np.array(mask.convert("RGBA")).astype(np.int32)
    r, g, b, alpha = a[..., 0] > 127, a[..., 1] > 127, a[..., 2] > 127, a[..., 3] > 0
    labels = np.zeros(a.shape[:2], dtype=np.uint8)
    labels[alpha & r & g & ~b] = HEAD
    labels[alpha & r & ~g & ~b] = BODY
    labels[alpha & ~r & g & ~b] = LEGS
    labels[alpha & ~r & ~g & b] = FEET
    return labels


def colourize(base, mask, colours):
    """a picture with its mask's colours on, as the client draws it: colours = (head, body, legs, feet)"""
    out = np.array(base.convert("RGBA")).astype(np.float32)
    labels = mask_labels(mask)
    for part, colour in zip((HEAD, BODY, LEGS, FEET), colours):
        rgb = np.array(outfit_colour(colour), dtype=np.float32)
        sel = labels == part
        out[sel, :3] = out[sel, :3] * rgb / 255.0
    return Image.fromarray(out.astype(np.uint8), "RGBA")


def frame_of(sprites, look, frame, addon=0, layer=0):
    d, moving, phase, mounted = frame
    picture = sprites.outfit_frame(look, d, phase, addon, mounted, layer, moving)
    return picture if picture is not None else Image.new("RGBA", (64, 64), (0, 0, 0, 0))


def grown(region, reach):
    """a region and what is within `reach` pixels of it (straight or diagonal)"""
    out = region.copy()
    for _ in range(reach):
        wider = out.copy()
        wider[1:, :] |= out[:-1, :]
        wider[:-1, :] |= out[1:, :]
        wider[:, 1:] |= out[:, :-1]
        wider[:, :-1] |= out[:, 1:]
        wider[1:, 1:] |= out[:-1, :-1]
        wider[:-1, :-1] |= out[1:, 1:]
        wider[1:, :-1] |= out[:-1, 1:]
        wider[:-1, 1:] |= out[1:, :-1]
        out = wider
    return out


class Anatomy:
    """the map of the body, frame by frame: the reference outfit's masks, spread to every pixel"""

    def __init__(self, sprites, reference=128):
        self.sprites, self.reference, self.cache = sprites, reference, {}

    def zones(self, frame):
        if frame not in self.cache:
            labels = mask_labels(frame_of(self.sprites, self.reference, frame, layer=1))
            ys, xs = np.nonzero(labels)
            if len(xs) == 0:
                self.cache[frame] = np.zeros((64, 64), dtype=np.uint8)
            else:
                gy, gx = np.mgrid[0:64, 0:64]
                distance = (gx[..., None] - xs[None, None, :]) ** 2 + (gy[..., None] - ys[None, None, :]) ** 2
                self.cache[frame] = labels[ys, xs][np.argmin(distance, axis=2)].astype(np.uint8)
        return self.cache[frame]


def luma(rgb):
    return 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]


def item_ramp(sprites, item):
    """the colours of an item's own sprite as a ramp: for each brightness 0..255 the colour the item has there"""
    thing = sprites.objects[item]
    picture = np.array(sprites.sprite(thing.frame_group[0].sprite_info.sprite_id[0]).convert("RGBA")).astype(np.float32)
    pixels = picture[picture[..., 3] > 0][:, :3]
    pixels = pixels[luma(pixels) > 12]  # not its outline
    order = np.argsort(luma(pixels))
    pixels, lumas = pixels[order], luma(pixels)[order]
    # the item's colour at a brightness: the mean of its pixels around it
    ramp = np.zeros((256, 3), dtype=np.float32)
    for level in range(256):
        weight = np.exp(-((lumas - level) / 14.0) ** 2)
        if weight.sum() < 1e-3:
            nearest = pixels[np.argmin(np.abs(lumas - level))]
            scale = level / max(1.0, float(luma(nearest)))
            ramp[level] = np.clip(nearest * scale, 0, 255)
        else:
            ramp[level] = (pixels * weight[:, None]).sum(axis=0) / weight.sum()
    return ramp, (float(np.percentile(lumas, 3)), float(np.percentile(lumas, 97)))


class Piece:
    """a piece of equipment: a part of a donor outfit, in the colours of an item's sprite (or the donor's own).
    addon: 1 or 2, an addon of the donor instead of its body (a helmet worn over the wearer's own head)"""

    def __init__(self, donor, item=None, addon=0):
        self.donor, self.item, self.addon = donor, item, addon


def neutral(rgb, spread=14):
    """the grey pixels: metal, and what a mask colours"""
    return (np.abs(rgb[..., 0] - rgb[..., 1]) <= spread) & (np.abs(rgb[..., 1] - rgb[..., 2]) <= spread) & (np.abs(rgb[..., 0] - rgb[..., 2]) <= spread)


def in_item_colours(picture, ramp, span, donor_span=(40.0, 235.0)):
    """the grey pixels of a picture in an item's colours, their brightness kept inside the item's own range"""
    a = np.array(picture.convert("RGBA")).astype(np.float32)
    rgb = a[..., :3]
    grey = (a[..., 3] > 0) & neutral(rgb) & (luma(rgb) > 18)
    level = luma(rgb)
    scaled = span[0] + (np.clip(level, donor_span[0], donor_span[1]) - donor_span[0]) * (span[1] - span[0]) / (donor_span[1] - donor_span[0])
    index = np.clip(np.round(scaled), 0, 255).astype(np.int32)
    out = a.copy()
    out[grey, :3] = ramp[index[grey]]
    return Image.fromarray(out.astype(np.uint8), "RGBA"), grey


def wear(sprites, anatomy, wearer, pieces, frame, ramps=None):
    """one picture of `wearer` with the pieces on: (picture, mask). pieces: part name -> Piece"""
    zones = anatomy.zones(frame)
    base = np.zeros((64, 64, 4), dtype=np.uint8)
    mask = np.zeros((64, 64, 4), dtype=np.uint8)

    def paste(picture, colours, take, baked):
        p, m = np.array(picture), np.array(colours)
        take = take & (p[..., 3] > 0)
        base[take] = p[take]
        mask[take] = (0, 0, 0, 0) if baked else m[take]

    def dressed(piece, picture):
        if piece.item is None:
            return picture, False
        ramp, span = (ramps or {}).get(piece.item) or item_ramp(sprites, piece.item)
        return in_item_colours(picture, ramp, span)[0], True

    for name, reach in ORDER:
        piece = pieces.get(name)
        place = zones == PARTS[name]
        # the part itself, and from the pixels around it only the dark ones: its own edge, not its neighbour
        def region(picture):
            dark = luma(np.array(picture).astype(np.float32)[..., :3]) < 70
            return place | (grown(place, reach) & dark)
        if piece is None or piece.addon:
            own = frame_of(sprites, wearer, frame)
            paste(own, frame_of(sprites, wearer, frame, layer=1), region(own), False)
        if piece is not None and piece.addon:
            # an addon is the piece whole, wherever it reaches (a helmet's horns)
            extra, baked = dressed(piece, frame_of(sprites, piece.donor, frame, addon=piece.addon))
            paste(extra, frame_of(sprites, piece.donor, frame, addon=piece.addon, layer=1), np.ones((64, 64), dtype=bool), baked)
        elif piece is not None:
            picture, baked = dressed(piece, frame_of(sprites, piece.donor, frame))
            paste(picture, frame_of(sprites, piece.donor, frame, layer=1), region(picture), baked)
    return Image.fromarray(base, "RGBA"), Image.fromarray(mask, "RGBA")


def shrunk(picture, scale):
    """an item's sprite at the size the outfits carry things (an item is drawn larger than a character holds
    it): the inside scaled by most common colour, then a black edge drawn around it again"""
    a = np.array(picture.convert("RGBA"))
    inside = (a[..., 3] > 0) & (luma(a[..., :3].astype(np.float32)) > 14)
    size = int(math.ceil(a.shape[0] * scale))
    out = np.zeros((size + 2, size + 2, 4), dtype=np.uint8)
    for ty in range(size):
        for tx in range(size):
            y0, y1, x0, x1 = ty / scale, (ty + 1) / scale, tx / scale, (tx + 1) / scale
            votes, covered, area = {}, 0.0, 0.0
            for sy in range(int(y0), min(a.shape[0], int(math.ceil(y1)))):
                for sx in range(int(x0), min(a.shape[1], int(math.ceil(x1)))):
                    w = (min(y1, sy + 1) - max(y0, sy)) * (min(x1, sx + 1) - max(x0, sx))
                    area += w
                    if inside[sy, sx]:
                        covered += w
                        key = tuple(int(v) for v in a[sy, sx, :3])
                        votes[key] = votes.get(key, 0.0) + w
            if area > 0 and covered / area >= 0.5:
                out[ty + 1, tx + 1, :3] = max(votes.items(), key=lambda kv: kv[1])[0]
                out[ty + 1, tx + 1, 3] = 255
    solid = out[..., 3] > 0
    edge = grown(solid, 0)
    edge = np.zeros_like(solid)
    edge[1:, :] |= solid[:-1, :]
    edge[:-1, :] |= solid[1:, :]
    edge[:, 1:] |= solid[:, :-1]
    edge[:, :-1] |= solid[:, 1:]
    edge &= ~solid
    out[edge] = (0, 0, 0, 255)
    return Image.fromarray(out, "RGBA")


class OnTheBack:
    """a weapon carried on the back as the Warrior carries his sword (outfit 134, addon 2): the place of its
    hilt in every frame is that addon's, and so is the rule that going east and south the body hides it"""
    CARRIER, ADDON, LENGTH = 134, 2, 20  # the Warrior's sword is 20 pixels long

    def __init__(self, sprites, item, length=None):
        self.sprites = sprites
        thing = sprites.objects[item]
        picture = sprites.sprite(thing.frame_group[0].sprite_info.sprite_id[0]).convert("RGBA")
        # an item's weapon points up and to the right; on a back its hilt is at the top left, its tip down right
        picture = picture.transpose(Image.FLIP_TOP_BOTTOM)
        box = picture.getbbox()
        scale = (length or self.LENGTH) / float(max(box[2] - box[0], box[3] - box[1]))
        small = shrunk(picture, scale) if scale < 0.98 else picture
        self.picture = small.crop(small.getbbox())

    def hilt(self, frame):
        box = frame_of(self.sprites, self.CARRIER, frame, addon=self.ADDON).getbbox()
        return (box[0], box[1]) if box else None

    def put(self, base, mask, frame):
        """the weapon on a picture: over the body seen from behind (north, west), behind it otherwise"""
        at = self.hilt(frame)
        if at is None:
            return base, mask
        weapon = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        weapon.alpha_composite(self.picture, at)
        if frame[0] in (0, 3):
            out = base.copy()
            out.alpha_composite(weapon)
            cleared = np.array(mask)
            cleared[np.array(weapon)[..., 3] > 0] = (0, 0, 0, 0)
            return out, Image.fromarray(cleared, "RGBA")
        weapon.alpha_composite(base)
        return weapon, mask
