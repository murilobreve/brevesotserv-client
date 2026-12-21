"""Paper doll: the golden helmet facing east, clean.

Its picture facing east (2026-12-21) is a noise of gold pixels with no visor,
so a golden set reads as one lump. The steel helmet is the same closed helmet
with a clean dome and a dark slit: its east pictures, every pose, in the gold
of the golden helmet's own other three ways. North, south and west stay.

    python3 tools/spriter/paperdoll_golden_east.py <things dir> <dir with appearances_pb2.py>
"""
import sys

import numpy as np
from PIL import Image

from paperdoll_held_east import EAST, Writer
from tibia_sprites import TibiaSprites

GOLDEN, STEEL = 3219, 3213  # layers (equipment_layers.lua)
LUMA = np.array([.299, .587, .114])
INK = 30  # darker than this is outline and slit, kept


def ramp(sprites, steps=9):
    """the helmet's golds, dark to light, from its other ways"""
    pixels = np.concatenate([np.asarray(sprites.outfit_frame(GOLDEN, way, addon=1)).reshape(-1, 4) for way in (0, 2, 3)]).astype(float)
    pixels = pixels[(pixels[:, 3] > 0) & (pixels[:, :3] @ LUMA > INK - 5)][:, :3]
    pixels = pixels[np.argsort(pixels @ LUMA, kind="stable")]
    centres = (np.linspace(.02, .99, steps) * len(pixels)).astype(int)
    return np.array([np.median(pixels[max(0, c - 12):c + 12], axis=0) for c in centres])


def gilded(steel, golds):
    out = np.asarray(steel).astype(float).copy()
    light = out[..., :3] @ LUMA
    lit = (out[..., 3] > 0) & (light > INK)
    rank = np.argsort(np.argsort(light[lit], kind="stable"), kind="stable") / max(1, lit.sum() - 1)
    out[lit, :3] = golds[np.minimum((rank * len(golds)).astype(int), len(golds) - 1)]
    return Image.fromarray(out.astype(np.uint8))


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sprites = TibiaSprites(*sys.argv[1:])
    writer, golds = Writer(*sys.argv[1:], keep_sheets=True), ramp(sprites)
    golden = next(o for o in writer.things.outfit if o.id == GOLDEN)
    for group in golden.frame_group:
        info, moving = group.sprite_info, group.fixed_frame_group == 1
        pw, ph, pd, n = (max(1, v) for v in (info.pattern_width, info.pattern_height, info.pattern_depth, info.layers))
        phases = max(1, len(info.animation.sprite_phase)) if info.HasField("animation") else 1
        for phase in range(phases):
            for z in range(pd):
                steel = sprites.outfit_frame(STEEL, EAST, phase=phase, addon=1, mounted=bool(z), moving=moving)
                info.sprite_id[(((phase * pd + z) * ph + 1) * pw + EAST) * n] = writer.sprite_id(gilded(steel, golds))
    writer.finish()
    print("golden helmet, pictures facing east:", writer.close())


if __name__ == "__main__":
    main()
