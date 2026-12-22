"""Paper doll: the helmets facing south turned to the lean of the head.

In Tibia what is high goes up and to the left, so a head facing south has its
crown towards the upper left. The helmets of 2026-12-21 were drawn upright
facing south, a front view on a leaning body (the owner: "ta estranha essa
perspectiva ... do capacete"). This turns them TURN degrees about the face.

Slanting the rows crushed the dome and resampling smeared the eyes, so the
turn is three shears of whole pixels: each pixel moves, none is mixed. The
outline is taken off first and drawn anew, one pixel, around the result.
Only closed or domed helmets: masks, tiaras, open crowns, hoods and hats
already follow the head. The other three ways stay.

    python3 tools/spriter/paperdoll_helmets_front.py <things dir> <dir with appearances_pb2.py> [--write]

Run it once on a pack (it does not know a helmet already turned). Without
--write it only reports. Needs Pillow, numpy and protobuf.
"""
import re
import sys

import numpy as np
from PIL import Image

from paperdoll_held_east import SOUTH, Writer
from paperdoll_hidden_ways import LAYERS
from paperdoll_item_colours import poses
from tibia_sprites import TibiaSprites

TURN = 16  # degrees; from 20 on the eyes break up
FACE = 37.5, 41.  # standing, the point it turns about
DOWN = 1  # px, so that the collar under the raised cheek stays covered
INK = 24
HELMETS = """alicorn headguard, amazon helmet, antler-horn helmet, bonelord helmet, brass helmet, broken visor,
chain helmet, crest of the deep seas, crown helmet, crusader helmet, damaged helmet, dark helmet, demon helmet,
demon mengu, demonfang mask, depth galea, devil helmet, dragon scale helmet, dreadfire headpiece, dwarven helmet,
elite draken helmet, enchanted werewolf helmet, falcon coif, full helmet of the ancients, galea mortis,
gnome helmet, golden helmet, golden horned helmet, green demon helmet, hellstalker visor, helmet of the ancients,
helmet of the deep, helmet of the lost, helmet of ultimate terror, horned helmet, horseman helmet, iron helmet,
krimhorn helmet, leather helmet, legion helmet, lion spangenhelm, maliceforged helmet,
mighty helm of green sparks, mining helmet, norcferatu skullguard, old dark helmet, old iron helmet,
old viking helmet, prismatic helmet, ragnir helmet, royal helmet, rusty winged helmet, shroud of despair,
skull helmet, soldier helmet, spiritthorn helmet, steel helmet, stoic iks casque, strange helmet, studded helmet,
terra helmet, viking helmet, visage of the end days, warrior helmet, werewolf helmet, winged helmet, zaoan helmet"""


def beside(mask):
    pad = np.pad(mask, 1)
    return np.stack([pad[:-2, 1:-1], pad[2:, 1:-1], pad[1:-1, :-2], pad[1:-1, 2:]])


def turned(picture, at, degrees=TURN):
    """the picture turned counter-clockwise about `at`"""
    solid = picture[..., 3] > 0
    rim = solid & ~beside(solid).all(0) & (picture[..., :3].max(-1) <= INK)
    y, x = np.nonzero(solid & ~rim)
    colours = picture[y, x]
    slip, rise = np.tan(np.radians(degrees) / 2), np.sin(np.radians(degrees))
    x = x + np.floor(slip * (y + .5 - at[1]) + .5).astype(int)
    y = y - np.floor(rise * (x + .5 - at[0]) + .5).astype(int)
    x = x + np.floor(slip * (y + .5 - at[1]) + .5).astype(int)
    y = y + DOWN
    fits = (x >= 1) & (y >= 1) & (x < 63) & (y < 63)
    out = np.zeros_like(picture)
    out[y[fits], x[fits]] = colours[fits]
    solid = out[..., 3] > 0
    for row, column in zip(*np.nonzero(~solid & (beside(solid).sum(0) >= 3))):  # a hole between two steps
        near = [out[row + j, column + i] for j, i in ((0, -1), (-1, 0), (0, 1), (1, 0)) if solid[row + j, column + i]]
        out[row, column] = sorted(near, key=lambda c: int(c[:3].sum()))[len(near) // 2]
    solid = out[..., 3] > 0
    out[beside(solid).any(0) & ~solid] = (0, 0, 0, 255)
    return out, int((~fits).sum())


def corner(picture):
    ys, xs = np.nonzero(picture[..., 3])
    return np.array([xs.min(), ys.min()])


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 2:
        sys.exit(__doc__)
    write = "--write" in sys.argv
    sprites, wanted = TibiaSprites(*args), {" ".join(n.split()) for n in HELMETS.split(",")}
    looks = {int(m[1]): m[2] for line in open(LAYERS, encoding="utf-8", errors="replace")
             for m in [re.search(r'look = (\d+), name = "([^"]*)", priority = 4', line)] if m and m[2] in wanted}
    print("helmets: %d looks of %d names | not found: %s" % (len(looks), len(wanted), sorted(wanted - set(looks.values()))))
    writer = Writer(*args, keep_sheets=True) if write else None
    target = {o.id: o for o in writer.things.outfit} if write else sprites.outfits
    cut = {}
    for look, name in looks.items():
        first = corner(np.asarray(sprites.outfit_frame(look, SOUTH, addon=1)))
        for ids, at, pose in poses(target[look]):
            if pose["direction"] != SOUTH:
                continue
            picture = np.asarray(sprites.outfit_frame(look, addon=1, **pose))
            if not picture[..., 3].any():
                continue
            new, lost = turned(picture, np.array(FACE) + corner(picture) - first)
            if lost:
                cut[name] = max(lost, cut.get(name, 0))
            if write:
                ids[at] = writer.sprite_id(Image.fromarray(new))
    print("pixels off the frame:", cut or "none")
    if write:
        writer.finish()
        print("new sprites:", writer.close())


if __name__ == "__main__":
    main()
