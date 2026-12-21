"""Paper doll: armours, legs and boots in the colours of their own item.

Many layers of the pieces worn on the body had a good shape and another
item's colours: the knight armour, black and gold in the backpack, was white
and blue on the doll. This measures how far a layer's colours are from its
item's picture and, from FAR on, paints the layer with the item's: the
layer's pixels, dark to light over all its poses together, take the item's
colours, dark to light. One mapping per layer, so nothing flickers while
walking. Shape, outline, light and the skin drawn in a layer stay.

    python3 tools/spriter/paperdoll_item_colours.py <things dir> <dir with appearances_pb2.py> \\
        <item things dir> <server's scripts/paperdoll/layers.lua> [--write]

<item things dir> has the items' pictures (data/things/1525); the pack's own
items are read from <things dir>. Without --write it only reports.
Needs Pillow, numpy and protobuf.
"""
import re
import sys

import numpy as np
from PIL import Image

from paperdoll_held_east import Writer
from tibia_sprites import TibiaSprites

BODY = 3200  # the doll's own look
SLOTS = "body", "legs", "feet"
LUMA = np.array([.299, .587, .114])
INK = 26  # as dark as this is outline, kept
FAR = 5.5  # the mismatch from which a layer is painted (half of the layers are under 6)
STEPS = 24
KEPT = {  # looked at beside their item, better as they are
    3428, 3429, 3430, 3431, 3432, 3433, 3434, 3435, 3436, 3437, 3438, 3440, 3442,  # their element's colour says more
    3356, 3379, 3390, 3401, 3408, 3412, 3413, 3497, 3549, 3550, 3557, 3561,  # two materials that would mix
    3580, 3602, 3604, 3614, 3616, 3617,  # boots that would be lost on the skin or lose their one hue
}


def lab(colours):
    c = np.asarray(colours, float) / 255
    c = np.where(c > .04045, ((c + .055) / 1.055) ** 2.4, c / 12.92)
    c = c @ np.array([[.4124, .2126, .0193], [.3576, .7152, .1192], [.1805, .0722, .9505]]) / [.9505, 1, 1.089]
    f = np.where(c > .008856, np.cbrt(c), 7.787 * c + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def mismatch(one, other):
    """how far two sets of colours are: their spread along five axes, hue over light"""
    axes = np.array([[.3, 0, 0], [0, 1, 0], [0, 0, 1], [0, .7, .7], [0, .7, -.7]]).T
    steps = np.linspace(.05, .95, 19)
    a, b = (np.quantile(lab(c) @ axes, steps, axis=0) for c in (one, other))
    return float(np.abs(a - b).mean())


def ramp(colours):
    """an item's colours, dark to light; its darkest are the outline's shade and stay out"""
    colours = colours[np.argsort(colours @ LUMA, kind="stable")]
    colours = colours[int(len(colours) * .14):]
    reach = max(2, len(colours) // 22)
    centres = (np.linspace(.01, .99, STEPS) * len(colours)).astype(int)
    return np.array([np.median(colours[max(0, c - reach):c + reach + 1], axis=0) for c in centres])


def item_colours(item, packs):
    for pack in packs:
        if item in pack.objects:
            picture = np.asarray(pack.sprite(pack.objects[item].frame_group[0].sprite_info.sprite_id[0])).astype(float)
            return picture[(picture[..., 3] > 0) & (picture[..., :3] @ LUMA > INK)][:, :3]
    return np.zeros((0, 3))


def painted(picture, body):
    """the pixels of a layer that are the piece: neither its outline nor the body's skin drawn again"""
    skin = (np.abs(picture[..., :3] - body[..., :3]).max(-1) < 14) & (body[..., 3] > 0) & (picture[..., 0] > picture[..., 2] + 25)
    return (picture[..., 3] > 0) & (picture[..., :3] @ LUMA > INK) & ~skin


def pieces(path):
    """layer -> (item, name), the first item that wears it"""
    found = {}
    for line in open(path, encoding="utf-8", errors="replace"):
        m = re.match(r'\s*\[(\d+)\] = \{ (\d+), "(\w+)" \}, -- (.*)', line)
        if m and m[3] in SLOTS and "old tibia" not in m[4]:
            found.setdefault(int(m[2]), (int(m[1]), m[4].strip()))
    return found


def poses(thing):
    """(group's sprite ids, place of the picture in them, how to ask for it) of a layer, every way"""
    for group in thing.frame_group:
        info, moving = group.sprite_info, group.fixed_frame_group == 1
        pw, ph, pd, n = (max(1, v) for v in (info.pattern_width, info.pattern_height, info.pattern_depth, info.layers))
        phases = max(1, len(info.animation.sprite_phase)) if info.HasField("animation") else 1
        for phase in range(phases):
            for z in range(pd):
                for way in range(pw):
                    yield info.sprite_id, (((phase * pd + z) * ph + 1) * pw + way) * n, dict(
                        direction=way, phase=phase, mounted=bool(z), moving=moving)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 4:
        sys.exit(__doc__)
    things, pb2, items, layers = args
    write = "--write" in sys.argv
    sprites = TibiaSprites(things, pb2)
    packs = sprites, TibiaSprites(items, pb2)
    writer = Writer(things, pb2, keep_sheets=True) if write else None
    target = {o.id: o for o in writer.things.outfit} if write else sprites.outfits
    bodies, done, measured = {}, [], 0
    for look, (item, name) in sorted(pieces(layers).items()):
        colours = item_colours(item, packs)
        if look not in target or look in KEPT or len(colours) < 10:
            continue
        # standing first: most layers are near their item and need no more
        frames = []
        for ids, at, pose in poses(target[look]):
            key = tuple(pose.values())
            if key not in bodies:
                bodies[key] = np.asarray(sprites.outfit_frame(BODY, **pose)).astype(int)
            picture = np.asarray(sprites.outfit_frame(look, addon=1, **pose)).astype(int)
            frames.append((ids, at, picture, painted(picture, bodies[key])))
            if len(frames) == 4:
                own = np.concatenate([p[m][:, :3] for _, _, p, m in frames]).astype(float)
                far = mismatch(own, colours) if len(own) >= 20 else 0
                measured += 1
                if far < FAR:
                    break
        if far < FAR:
            continue
        light = np.sort(np.concatenate([p[m][:, :3] for _, _, p, m in frames]) @ LUMA)
        steps = ramp(colours)
        after = []
        for ids, at, picture, mask in frames:
            rank = np.searchsorted(light, picture[mask][:, :3] @ LUMA) / len(light)
            out = picture.copy()
            out[mask, :3] = steps[np.minimum((rank * STEPS).astype(int), STEPS - 1)]
            after.append(out[mask][:, :3])
            if write and mask.any():
                ids[at] = writer.sprite_id(Image.fromarray(out.astype(np.uint8)))
        done.append((far, mismatch(np.concatenate(after).astype(float), colours), look, name))
    for far, now, look, name in sorted(done, reverse=True):
        print("%d %-28s %5.1f -> %4.1f" % (look, name, far, now))
    print("layers measured: %d | painted: %d" % (measured, len(done)))
    if write:
        writer.finish()
        print("new sprites:", writer.close())


if __name__ == "__main__":
    main()
