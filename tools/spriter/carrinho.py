# The steam buggy ("carrinho"): a mount in the look of the official
# mechanical mounts (Uniwheel, Tin Lizzard, Walker): planks, brass, a leather
# bench for the rider, spoked wheels with iron tyres, a boiler with its
# chimney behind the bench. One voxel model, drawn for the four ways and the
# eight walking phases (the wheels turn, the buggy bobs, the chimney puffs).
#   python carrinho.py <style json> <outdir>
# writes, in the format tools/custom-assets/build_mounts.py reads,
# <outdir>/norte|leste|sul|oeste.png (standing), <way>_frente.png (the part
# drawn over the rider) and the same with _0 .. _7 (walking).
import json
import math
import os
import sys

import numpy as np

from voxel_sprite import BOBS, NAMES, box, cylinder_z, frame_point, in_front, planks, puff, render

WOOD, SEAM, WOOD_DARK, BRASS, LEATHER, STEEL, IRON, GLOW, HOLLOW, STITCH = range(1, 11)
SEAT = (21.5, 16.0, 12.0)  # where the rider sits, in the model
CHIMNEY = (7.5, 9.5, 29.0)  # its mouth
# the colours, dark to light, are the most used of the official machines (Tin Lizzard 375, Uniwheel 389,
# Walker 606), picked by hue from their sprites
RAMPS = {
    "wood": [[37, 21, 0], [78, 44, 14], [121, 86, 36], [159, 119, 63], [215, 176, 85]],
    "brass": [[91, 63, 21], [170, 125, 18], [255, 185, 49], [255, 219, 134], [255, 240, 190]],
    "steel": [[27, 28, 32], [59, 61, 68], [109, 112, 122], [178, 192, 212], [241, 244, 249]],
    "leather": [[45, 12, 5], [77, 22, 9], [115, 38, 19], [165, 39, 32], [202, 139, 107]],
    "glow": [[170, 125, 18], [255, 130, 6], [255, 185, 49], [255, 219, 134], [252, 249, 243]],
}


def wheel(model, cx, radius, slab, turn):
    cz = radius - 0.5
    for x in range(model.shape[0]):
        for z in range(model.shape[2]):
            dx, dz = x + 0.5 - cx, z + 0.5 - cz
            r = math.hypot(dx, dz)
            if r > radius:
                continue
            if r > radius - 1.6:
                material = IRON
            elif r < 1.7:
                material = BRASS
            else:
                angle = (math.atan2(dz, dx) + turn) % (math.pi / 3)
                material = WOOD_DARK if angle < 0.36 else HOLLOW
            model[x, slab[0]:slab[1] + 1, z] = material


def buggy(phase):
    model = np.zeros((49, 32, 32), dtype=np.uint8)
    turn = phase * math.pi / 12
    for slab in ((2, 4), (27, 29)):
        wheel(model, 13.0, 6.5, slab, turn)  # the big ones behind
        wheel(model, 38.0, 5.0, slab, turn * 1.3)
    box(model, (12, 13), (5, 26), (5, 6), IRON)  # the axles
    box(model, (37, 38), (5, 26), (4, 5), IRON)
    # the floor of planks with its brass edge
    box(model, (3, 44), (6, 25), (6, 8), WOOD)
    box(model, (3, 44), (6, 6), (8, 8), BRASS)
    box(model, (3, 44), (25, 25), (8, 8), BRASS)
    # the tub the rider sits in: low sides with a brass rim
    box(model, (14, 32), (6, 7), (9, 15), WOOD)
    box(model, (14, 32), (24, 25), (9, 15), WOOD)
    box(model, (14, 32), (6, 7), (16, 16), BRASS)
    box(model, (14, 32), (24, 25), (16, 16), BRASS)
    # the bench and its back, in leather on a wooden frame
    box(model, (17, 26), (8, 23), (9, 11), LEATHER)
    box(model, (14, 16), (8, 23), (9, 20), LEATHER)
    box(model, (16, 16), (8, 23), (15, 15), STITCH)
    box(model, (13, 13), (6, 25), (9, 21), WOOD_DARK)
    box(model, (13, 14), (6, 25), (22, 22), BRASS)
    # the hood: a round wooden lid with brass bands, a brass grille, two lanterns
    for x in range(33, 45):
        for y in range(model.shape[1]):
            for z in range(9, 20):
                if (y + 0.5 - 16.0) ** 2 + (z + 0.5 - 9.0) ** 2 <= 8.6 ** 2:
                    model[x, y, z] = BRASS if x in (34, 42) else WOOD
    for y in range(model.shape[1]):
        for z in range(7, 20):
            if (y + 0.5 - 16.0) ** 2 + (z + 0.5 - 9.0) ** 2 <= 6.8 ** 2:
                model[45, y, z] = BRASS if (y + z) % 2 else IRON
    for y in (5, 24):
        box(model, (43, 45), (y, y + 2), (10, 13), BRASS)
        box(model, (46, 46), (y, y + 2), (10, 13), GLOW)
    box(model, (46, 47), (5, 26), (5, 6), IRON)  # the bumper
    # the steering rod and its brass wheel
    for step in range(7):
        box(model, (32 - step // 2, 32 - step // 2), (15, 16), (15 + step, 15 + step), IRON)
    for y in range(11, 21):
        for z in range(18, 27):
            r = math.hypot(y + 0.5 - 16.0, z + 0.5 - 22.5)
            if 2.6 < r <= 4.3:
                model[28:30, y, z] = BRASS
    # the boiler behind the bench: a steel drum with brass bands, a dome, the chimney to one side
    cylinder_z(model, 8.0, 17.0, 5.6, (9, 17), STEEL)
    cylinder_z(model, 8.0, 17.0, 5.9, (11, 11), BRASS)
    cylinder_z(model, 8.0, 17.0, 5.9, (16, 16), BRASS)
    cylinder_z(model, 8.0, 17.0, 4.4, (18, 18), STEEL)
    cylinder_z(model, 8.0, 17.0, 2.8, (19, 19), BRASS)
    cylinder_z(model, CHIMNEY[0], CHIMNEY[1], 2.2, (9, 26), IRON)
    cylinder_z(model, CHIMNEY[0], CHIMNEY[1], 2.9, (27, 28), BRASS)
    cylinder_z(model, CHIMNEY[0], CHIMNEY[1], 2.9, (19, 19), BRASS)
    planks(model, WOOD, SEAM)
    return model


def frames(style):
    ramps = RAMPS
    materials = {
        WOOD: {"ramp": ramps["wood"], "gain": 0.6, "grain": 0.04},
        SEAM: {"ramp": ramps["wood"], "gain": 0.36},
        WOOD_DARK: {"ramp": ramps["wood"], "gain": 0.45, "grain": 0.05},
        BRASS: {"ramp": ramps["brass"], "gain": 0.92},
        LEATHER: {"ramp": ramps["leather"], "gain": 0.9, "grain": 0.06},
        STITCH: {"ramp": ramps["leather"], "gain": 0.5},
        STEEL: {"ramp": ramps["steel"], "gain": 1.05, "lift": 0.04},
        IRON: {"ramp": ramps["steel"], "gain": 0.5},
        GLOW: {"ramp": ramps["glow"], "lift": 0.6},
        HOLLOW: {"ramp": ramps["wood"], "gain": 0.15},
    }
    out = {}
    for facing in "NESW":
        for phase in range(-1, 8):
            model = buggy(max(0, phase))
            bob = BOBS[phase] if phase >= 0 else 0
            whole, front = render(model, materials, facing, seat=SEAT, lift=bob, outline=tuple(style["outline"][0]), view="pitched")
            if phase >= 0:
                mouth = frame_point(model.shape, SEAT, CHIMNEY, facing, bob, view="pitched")
                back = {"E": (-1, 0), "W": (1, 0), "S": (0, -0.6), "N": (0, 0.6)}[facing]
                puff(whole, phase, mouth, back)
                if in_front(model.shape, SEAT, CHIMNEY, facing, view="pitched"):  # the steam hides the rider when the chimney does
                    puff(front, phase, mouth, back)
            out[(facing, phase)] = (whole, front)
    return out


def main():
    style = json.load(open(sys.argv[1]))
    outdir = sys.argv[2]
    os.makedirs(outdir, exist_ok=True)
    for (facing, phase), (whole, front) in frames(style).items():
        tail = "" if phase < 0 else "_%d" % phase
        whole.save(os.path.join(outdir, NAMES[facing] + tail + ".png"))
        front.save(os.path.join(outdir, NAMES[facing] + "_frente" + tail + ".png"))
    print("72 frames in", outdir)


if __name__ == "__main__":
    main()
