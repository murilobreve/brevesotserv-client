# Helmets learnt from the official outfits, not drawn by rule (the helmet slot's counterpart of
# paperdoll_learned.py, the plate armour learnt from the Warrior).
#
# Every official outfit is drawn on the Citizen's skeleton, so the helmet an official outfit wears
# (most often one of its addons) sits on the paper doll's head in all 72 frames as it is: the same
# turn of the head, the same bob of the walk, the same seat on a mount. The library (tibia-helmets.npz,
# build_library) keeps, for each donor helmet below and each frame, the official shading (brightness)
# and a map of parts:
#   HELM     the helmet's body (its dome, its cheeks, its rim)
#   ORNAMENT what sticks out of the head: horns, antlers, a plume, fins, a stalk
#   OPENING  dark pixels inside the helmet: a visor's slit, the eyes of a mask
#   LINE     the dark lines and the outline
#   SKIN     the donor's own face seen through an open helmet (kept as it is)
# An item is drawn by matching that brightness to its own sprite's: the donor's darkest helmet pixels
# take the item's darkest colours, its lightest the item's lightest (tone_map, as paperdoll_learned);
# the ornaments take the colours of what sticks out of the item's sprite (horns of bone, a red plume)
# when it has such parts, else its own; openings stay dark, lines darker, the outline black.
#
#   choose_helmet(sprites, entry, pal) -> a LearnedHelmet for a helmet a donor matches, else None
#   python paperdoll_head_learned.py <things> <pb2> [out npz]   rebuilds the library
import os
import sys

import numpy as np
from scipy import ndimage

from outfit_parts import FRAMES, HEAD, frame_of, luma, mask_labels

HERE = os.path.dirname(os.path.abspath(__file__))
LIBRARY = os.path.join(HERE, "tibia-helmets.npz")
CITIZEN = 128
NONE, HELM, ORNAMENT, OPENING, LINE, SKIN = 0, 1, 2, 3, 4, 5

# style: (outfit, addon, what it is). Addon 0 is the outfit's own picture: its helmet is what its mask
# calls the head (its yellow colour), not its skin.
DONORS = {
    "round": (335, 2, "the Warmaster's round helmet with a visor"),
    "horned": (633, 1, "the Champion's helmet with a bull's horns"),
    "demon": (541, 2, "the Demon's dark helmet with swept horns"),
    "antler": (1809, 2, "the Fiend Slayer's antlers"),
    "curled": (1713, 2, "the Doom Knight's curled horns"),
    "plumed": (131, 2, "the Knight's helmet with a plume"),
    "norse": (251, 2, "the Norseman's helmet"),
    "cap": (1618, 1, "the Armoured Archer's kettle cap"),
    "brim": (289, 2, "the Demon Hunter's round hat"),
    "pumpkin": (760, 2, "the Royal Pumpkin's pumpkin"),
    "fish": (463, 2, "the Deepling's fish helmet"),
    "wolf": (278, 2, "the Brotherhood's wolf head"),
    "dragon": (1288, 2, "the Dragon Slayer's dragon helmet"),
    "open": (970, 0, "the Retro Knight's open helmet"),
    "visor": (268, 0, "the Nightmare's closed helmet"),
}


def _skin(rgb):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    return (r > 120) & (r > g + 18) & (g > b + 6) & (r - b > 40)


def _helmet_of(sprites, look, addon, frame, head_zone, neck_y, face):
    """one donor helmet in one frame: (brightness, parts)"""
    picture = np.array(frame_of(sprites, look, frame, addon=addon)).astype(np.float32)
    rgb, alpha = picture[..., :3], picture[..., 3] > 0
    light = luma(rgb)
    head = ndimage.binary_dilation(head_zone, structure=np.ones((3, 3)), iterations=1)
    if addon == 0:
        labels = mask_labels(frame_of(sprites, look, frame, layer=1))
        helm = alpha & head & ((labels == HEAD) | (light < 60)) & ~_skin(rgb)
        pieces, n = ndimage.label(helm, structure=np.ones((3, 3)))
    else:
        pieces, n = ndimage.label(alpha, structure=np.ones((3, 3)))
        helm = np.zeros_like(alpha)
        for i in range(1, n + 1):
            piece = pieces == i
            if (piece & head).any():
                helm |= piece
    # nothing of the torso: below the neck only what hangs close to the head (cheek guards, a mane)
    yy = np.mgrid[0:64, 0:64][0]
    near_head = ndimage.distance_transform_edt(~head_zone) <= 3
    helm &= ~((yy > neck_y + 1) & ~near_head)
    if not helm.any():
        return np.zeros((64, 64), np.uint8), np.zeros((64, 64), np.uint8)
    part = np.zeros((64, 64), np.uint8)
    skin = helm & _skin(rgb) & head_zone
    edge = helm & ~ndimage.binary_erosion(helm, structure=np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]]))
    dark = helm & (light < 58)
    inner_dark = dark & ~edge
    # the openings: the darkest pixels inside the helmet where the Citizen has his face (a visor, eyes)
    opening = inner_dark & (light < 44) & ndimage.binary_dilation(face, iterations=1)
    # ornaments: what reaches more than 3 pixels out of the head (horns, antlers, a plume, a stalk)
    # (thin parts: what a disc of radius 2 cannot fill, away from the head; a big dome is not an ornament)
    disc = np.hypot(*np.mgrid[-3:4, -3:4]) <= 3.0
    thick = ndimage.binary_opening(helm, structure=disc)
    ornament = helm & ~ndimage.binary_dilation(thick, iterations=1) & (ndimage.distance_transform_edt(~head_zone) > 1.5)
    part[helm] = HELM
    part[ornament] = ORNAMENT
    part[opening] = OPENING
    part[dark & edge] = LINE
    part[dark & ~opening & ~edge] = LINE
    part[skin & ~dark] = SKIN
    return np.clip(light, 0, 255).astype(np.uint8), part


def build_library(sprites, body_json=None, out=LIBRARY):
    from fit_body import load, target
    radii, joints = load(body_json or os.path.join(HERE, "tibia-body.json"))
    zones = {f: target(sprites, CITIZEN, f) for f in FRAMES}
    faces = {}
    for f in FRAMES:
        citizen = np.array(frame_of(sprites, CITIZEN, f)).astype(np.float32)
        faces[f] = (zones[f] == 1) & _skin(citizen[..., :3]) & (citizen[..., 3] > 0)
    data = {}
    for style, (look, addon, _) in DONORS.items():
        lights, parts = [], []
        for f in FRAMES:
            neck_y = joints[f]["neck"][1]
            light, part = _helmet_of(sprites, look, addon, f, zones[f] == 1, neck_y, faces[f])
            lights.append(light)
            parts.append(part)
        data[style + "_light"] = np.stack(lights)
        data[style + "_part"] = np.stack(parts)
        # the donor's own colours too: a skin seen through the helmet stays as it is
        rgbs = []
        for f in FRAMES:
            rgbs.append(np.array(frame_of(sprites, look, f, addon=addon))[..., :3])
        data[style + "_rgb"] = np.stack(rgbs).astype(np.uint8) * (np.stack(parts) == SKIN)[..., None]
    np.savez_compressed(out, **data)
    return out


_library = {}


def library():
    if not _library:
        if not os.path.exists(LIBRARY):
            raise FileNotFoundError("tibia-helmets.npz: run python paperdoll_head_learned.py first")
        with np.load(LIBRARY) as f:
            _library.update({k: f[k] for k in f.files})
    return _library


def _icon_parts(sprites, item):
    """the item's sprite split: its core (the dome) and what sticks out of it (horns, a plume, wings)"""
    from paperdoll_kit import icon
    a = np.array(icon(sprites, item)).astype(np.float32)
    alpha = a[..., 3] > 0
    light = luma(a[..., :3])
    edge = alpha & ~ndimage.binary_erosion(alpha)
    keep = alpha & ~(edge & (light < 45))
    size = max(2, int(round(np.sqrt(alpha.sum()) * 0.28)))
    disc = np.hypot(*np.mgrid[-size:size + 1, -size:size + 1]) <= size
    core = ndimage.binary_opening(alpha, structure=disc)
    if core.sum() < 0.3 * alpha.sum():
        core = alpha
    sticking = keep & ~ndimage.binary_dilation(core, iterations=1)
    return a[..., :3], keep, core & keep, sticking


def tones_of(pixels, tones=10):
    """`tones` colours, darkest first, each the mean of the pixels at that rank of brightness"""
    pixels = np.asarray(pixels, float)
    pixels = pixels[np.argsort(luma(pixels))]
    out = []
    for i in range(tones):
        lo, hi = int(len(pixels) * (0.03 + 0.95 * i / tones)), int(len(pixels) * (0.03 + 0.95 * (i + 1) / tones))
        out.append(pixels[lo:max(hi, lo + 1)].mean(0))
    return np.array(out)


class LearnedHelmet:
    """a helmet drawn from an official outfit's helmet, in the item's own colours (see the top)"""

    def __init__(self, sprites, entry, pal, style, ornaments=None):
        self.sprites, self.entry, self.pal, self.style = sprites, entry, pal, style
        self.ornaments = ornaments
        self.key = "item_%d" % entry["id"]
        self.item_id, self.name, self.slot = entry["id"], entry["name"], entry["slot"]
        self.archetype = "learned helmet (%s%s)" % (style, " + " + ornaments if ornaments else "")
        self.on_top = {0: True, 1: True, 2: True, 3: True}
        rgb, keep, core, sticking = _icon_parts(sprites, entry["id"])
        lit = luma(rgb) >= 50  # the item's colours, its drawn lines left out
        body = (core if core.sum() >= 12 else keep)
        self.tones = tones_of(rgb[body & lit] if (body & lit).sum() >= 8 else rgb[body])
        self.ornament_tones = tones_of(rgb[sticking & lit]) if (sticking & lit).sum() >= 6 else self.tones
        metal = pal.get("material") == "metal" or float(pal.get("saturation", 1)) < 0.3
        self.contrast = 1.15 if metal else 1.05
        lib = library()
        self.light = lib[style + "_light"]
        self.part = lib[style + "_part"]
        self.rgb = lib[style + "_rgb"]
        # the donor's brightness over all its frames, sorted, for the helmet and for the ornaments
        self.ranks = np.sort(self.light[self.part == HELM].astype(float))
        if ornaments:
            # another donor's ornaments (horns, antlers) on this dome: its thin parts only
            self.o_light = lib[ornaments + "_light"]
            self.o_part = lib[ornaments + "_part"]
            orn = self.o_light[self.o_part == ORNAMENT].astype(float)
        else:
            orn = self.light[self.part == ORNAMENT].astype(float)
        self.ornament_ranks = np.sort(orn) if len(orn) > 20 else self.ranks

    def _paint(self, light, mask, ranks, tones):
        t = np.searchsorted(ranks, light[mask], side="right") / max(1, len(ranks))
        t = np.clip(0.5 + (t - 0.5) * self.contrast, 0, 1)
        n = len(tones)
        return tones[np.clip(np.round(t * (n - 1)), 0, n - 1).astype(int)]

    def frame(self, frame):
        i = FRAMES.index(frame)
        light, part = self.light[i].astype(float), self.part[i].copy()
        if self.ornaments:
            # the dome's own ornaments give way to the other donor's, which go where the dome is not
            part[part == ORNAMENT] = 0
            o_part, o_light = self.o_part[i], self.o_light[i].astype(float)
            horns = (o_part == ORNAMENT) & (part == 0)
            ring = ndimage.binary_dilation(horns, iterations=1) & (o_part == LINE) & (part == 0)
            part[horns] = ORNAMENT
            part[ring] = LINE
            light = np.where(horns | ring, o_light, light)
        out = np.zeros((64, 64, 4), np.uint8)
        helmet = part > 0
        if not helmet.any():
            return out
        colour = np.zeros((64, 64, 3))
        # the donor's dither smoothed a little: each pixel half its own rank, half its neighbours' median
        smooth = ndimage.median_filter(light, size=3)
        light = np.where((part == HELM) | (part == ORNAMENT), 0.5 * light + 0.5 * smooth, light)
        body = part == HELM
        if body.any():
            colour[body] = self._paint(light, body, self.ranks, self.tones)
        orn = part == ORNAMENT
        if orn.any():
            colour[orn] = self._paint(light, orn, self.ornament_ranks, self.ornament_tones)
        opening = part == OPENING
        colour[opening] = np.clip(self.tones[0] * 0.45, 0, 255)
        lines = part == LINE
        colour[lines] = np.clip(self.tones[0] * 0.55, 0, 255)
        skin = part == SKIN
        colour[skin] = self.rgb[i][skin]
        # where the helmet ends against nothing: black
        cross = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]])
        border = helmet & ndimage.binary_dilation(~helmet, structure=cross)
        outside = border & ~ndimage.binary_erosion(self.figure(frame) | helmet, structure=cross)
        colour[outside & (part != SKIN)] = 0
        out[helmet, :3] = np.clip(colour[helmet], 0, 255).astype(np.uint8)
        out[helmet, 3] = 255
        return out

    def figure(self, frame):
        cache = self.__dict__.setdefault("_figures", {})
        if frame not in cache:
            cache[frame] = np.array(frame_of(self.sprites, CITIZEN, frame))[..., 3] > 0
        return cache[frame]


def _dark_middle(sprites, item):
    from paperdoll_kit import icon
    a = np.array(icon(sprites, item)).astype(np.float32)
    alpha = a[..., 3] > 0
    ys, xs = np.nonzero(alpha)
    if len(xs) < 20:
        return False
    cy, cx = (ys.min() + ys.max()) / 2, (xs.min() + xs.max()) / 2
    h, w = ys.max() - ys.min() + 1, xs.max() - xs.min() + 1
    yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
    middle = alpha & (np.abs(yy - cy - h * 0.08) < h * 0.22) & (np.abs(xx - cx) < w * 0.2)
    return middle.sum() >= 6 and float((luma(a[middle][:, :3]) < 55).mean()) > 0.25


# by name, first match wins: (words, dome, ornaments); None: the slot's own drawing (crowns, masks, hoods,
# glasses, most hats)
NAMED = [
    (("pumpkin", "ultimate terror"), "pumpkin", None),
    (("deep", "depth", "fish", "shark", "deepling"), "fish", None),
    (("werewolf", "wolf", "beast", "werebear", "wereboar", "werefox"), "wolf", None),
    (("devil", "demon", "hell", "infern", "fiend", "maliceforged"), "visor", "demon"),
    (("antler", "deer", "moose", "krimhorn", "stag"), "visor", "antler"),
    (("ram", "curl", "doom"), "visor", "curled"),
    (("viking", "horned", "bull", "ragnir", "minotaur", "horn"), "visor", "horned"),
    (("norse", "barbarian", "nordic", "fur"), "norse", None),
    (("soldier", "kettle", "chain helmet", "studded", "iron helmet", "brass helmet", "copper"), "cap", None),
]
NOT_HELMETS = ("crown", "tiara", "circlet", "diadem", "headband", "bandana", "mask", "monocle", "glasses",
               "spectacles", "goggles", "hood", "cowl", "coif", "wig", "turban", "wreath", "veil")


def choose_helmet(sprites, entry, pal):
    """a LearnedHelmet for a helmet an official donor matches; None for the rest (crowns, masks, hoods, hats)"""
    if entry["slot"] != "head":
        return None
    name = entry["name"]
    if any(word in name for word in NOT_HELMETS):
        return None
    if "hat" in name.split() and "brim" not in name:
        return None
    for words_, dome, ornaments in NAMED:
        if any(word in name for word in words_):
            return LearnedHelmet(sprites, entry, pal, dome, ornaments)
    if any(word in name for word in ("helmet", "helm", "casque", "galea", "headguard", "headpiece")):
        return LearnedHelmet(sprites, entry, pal, "visor" if _dark_middle(sprites, entry["id"]) else "open")
    return None


if __name__ == "__main__":
    sys.path.insert(0, sys.argv[2])
    from tibia_sprites import TibiaSprites
    sp = TibiaSprites(sys.argv[1], sys.argv[2])
    print(build_library(sp, None, sys.argv[3] if len(sys.argv) > 3 else LIBRARY))
