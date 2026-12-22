"""Paper doll: common ground of the wardrobe's tools (paperdoll_wardrobe.py, paperdoll_atelier/, paperdoll_forge/).

A pose is (way, moving, phase, mounted): way 0 north, 1 east, 2 south, 3 west; phase 0 standing, 0 to 7
walking. A picture is a uint8 array 64 x 64 x 4 with alpha 0 or 255. A look is the number of an item's layer;
paperdoll_wardrobe_items.txt says which item it shows.

The body and the official outfits are read from the client's own things with tibia_sprites.py, which needs
appearances_pb2.py: its folder comes from the environment variable PAPERDOLL_PB2 (the option --pb2 of
paperdoll_wardrobe.py sets it).
"""

import functools
import json
import os
import re

import numpy as np
from PIL import Image

from tibia_sprites import TibiaSprites

HERE = os.path.dirname(os.path.abspath(__file__))
CLIENT = os.path.dirname(os.path.dirname(HERE))
LUMA = np.array([0.299, 0.587, 0.114])
BODY = 3200  # the looktype of the body with nothing on
STANDING, WALKING = [(False, 0)], [(True, phase) for phase in range(8)]
POSES = [
    (way, moving, phase, mounted)
    for mounted in (False, True)
    for steps in (STANDING, WALKING)
    for moving, phase in steps
    for way in range(4)
]


def _items():
    """paperdoll_wardrobe_items.txt: {look: (item id, slot, name)}"""
    out = {}
    for line in open(os.path.join(HERE, "paperdoll_wardrobe_items.txt"), encoding="utf-8"):
        if line.strip() and not line.startswith("#"):
            look, item, slot, name = (part.strip() for part in line.split("|"))
            out[int(look)] = int(item), slot, name
    return out


ITEMS = _items()
NAMES = {}  # name -> its first look: a few items share a name
for _look, (_item, _slot, _name) in ITEMS.items():
    NAMES.setdefault(_name, _look)


# ------------------------------------------------------------------ the client's own pictures
@functools.lru_cache(None)
def things(pack):
    """the client's sprites: '1525' (CipSoft's outfits and items) or 'custom' (the body, this server's items)"""
    if "PAPERDOLL_PB2" not in os.environ:
        raise SystemExit("say where appearances_pb2.py is: --pb2 <dir> or the variable PAPERDOLL_PB2")
    return TibiaSprites(os.path.join(CLIENT, "data", "things", pack), os.environ["PAPERDOLL_PB2"])


@functools.lru_cache(None)
def _frame(pack, looktype, pose, addon, layer):
    way, moving, phase, mounted = pose
    image = things(pack).outfit_frame(
        looktype, way, phase=phase, addon=addon, mounted=mounted, layer=layer, moving=moving
    )
    return np.zeros((64, 64, 4), np.uint8) if image is None else np.asarray(image).copy()


def body(pose):
    """the doll's bare body, the official Citizen's anatomy"""
    return _frame("custom", BODY, pose, 0, 0).copy()


def official(looktype, pose, addon=0):
    """an official outfit's picture and its mask (yellow head, red body, green legs, blue feet)"""
    return _frame("1525", looktype, pose, addon, 0).copy(), _frame("1525", looktype, pose, addon, 1).copy()


def coloured(looktype, pose, addons=(), colours=((150, 90, 50), (170, 40, 40), (90, 90, 110), (110, 80, 60))):
    """an official outfit with its addons, head, body, legs and feet coloured as the client does"""
    out = Image.new("RGBA", (64, 64))
    for addon in (0, *addons):
        picture, mask = official(looktype, pose, addon)
        picture = picture.astype(float)
        for key, colour in zip(((255, 255, 0), (255, 0, 0), (0, 255, 0), (0, 0, 255)), colours):
            part = (mask[..., :3] == key).all(-1) & (mask[..., 3] > 0)
            picture[part, :3] = picture[part, :3] * np.array(colour) / 255
        out.alpha_composite(Image.fromarray(picture.clip(0, 255).astype(np.uint8)))
    return out


def icon(look):
    """the item's own 32 x 32 picture"""
    item = ITEMS[look][0]
    pack = next(p for p in map(things, ("custom", "1525")) if item in p.objects)
    return np.asarray(pack.sprite(pack.objects[item].frame_group[0].sprite_info.sprite_id[0])).copy()


@functools.lru_cache(None)
def joints():
    """tibia-body.json: {pose: {joint: (x, y)}}, fitted to the official Citizen by fit_body.py"""
    data = json.load(open(os.path.join(HERE, "tibia-body.json")))
    return {tuple(f["frame"]): {k: np.array(v) for k, v in f["joints"].items()} for f in data["frames"]}


@functools.lru_cache(None)
def order():
    """the client's table: {look: (priority, ways drawn behind the body, on a mount)}"""
    out, path = {}, os.path.join(CLIENT, "modules", "game_paperdolls", "equipment_layers.lua")
    for line in open(path, encoding="latin-1"):
        row = re.search(r"look = (\d+),.*?priority = (-?\d+)(?:, behind = \{([^}]*)\})?(?:, behindMounted = \{([^}]*)\})?", line)
        if row:
            ways = [[int(way) for way in re.findall(r"\d+", part or "")] for part in (row[3], row[4] or row[3])]
            out[int(row[1])] = int(row[2]), *ways
    return out


def dressed(layers, pose):
    """the body wearing pictures, in the client's order. layers: {look: picture}"""
    looks = sorted(layers, key=lambda look: (order()[look][0], look))
    behind = [look for look in looks if pose[0] in order()[look][2 if pose[3] else 1]]
    before = [look for look in looks if look not in behind]
    out = Image.new("RGBA", (64, 64))
    for picture in (*map(layers.get, behind), body(pose), *map(layers.get, before)):
        out.alpha_composite(Image.fromarray(picture))
    return out


# ------------------------------------------------------------------ pictures
def rgb(text):
    """'ffcc33' -> (255, 204, 51)"""
    return tuple(int(text[i : i + 2], 16) for i in (0, 2, 4))


def key(look, pose):
    """the name of a picture in the .npz files: <look>_<way>_<moving>_<phase>_<mounted>"""
    return "_".join(map(str, (look, *map(int, pose))))


def spread(mask, times=1):
    """the mask and its neighbours above, below, left and right"""
    for _ in range(times):
        p = np.pad(mask, 1)
        mask = mask | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
    return mask


def outlined(picture):
    """a closed black line of one pixel round what is drawn"""
    drawn = picture[..., 3] > 0
    out = picture.copy()
    out[spread(drawn) & ~drawn] = (0, 0, 0, 255)
    return out


XYZ = np.array([[0.4124, 0.2126, 0.0193], [0.3576, 0.7152, 0.1192], [0.1805, 0.0722, 0.9505]])


def lab(colour):
    """RGB 0 to 255 -> CIELAB"""
    c = np.asarray(colour, float) / 255
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    c = c @ XYZ / [0.9505, 1, 1.089]
    f = np.where(c > 0.008856, np.cbrt(c), 7.787 * c + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def rgb_of_lab(colour):
    """CIELAB -> the nearest RGB, as whole numbers"""
    fy = (colour[0] + 16) / 116
    f = np.array([fy + colour[1] / 500, fy, fy - colour[2] / 200])
    c = np.where(f > 0.206893, f**3, (f - 16 / 116) / 7.787) * [0.9505, 1, 1.089]
    c = np.clip(np.linalg.solve(XYZ.T, c), 0, 1)
    c = np.where(c > 0.0031308, 1.055 * c ** (1 / 2.4) - 0.055, 12.92 * c)
    return tuple(int(round(v * 255)) for v in c)
