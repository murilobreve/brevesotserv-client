# The sports car ("esportivo"): a caricature of a rear engined roadster, open
# so the rider sits in it: frog eye headlights, wide hips over fat wheels, a
# duck tail, a light bar across the back. A round body is
# not boxes: it is a side profile (how high the body is along its length), a
# plan (how wide) and a rounded cross section, filled voxel by voxel.
#   python esportivo.py <style json> <outdir> [red|yellow|blue|silver]
# writes what tools/custom-assets/build_mounts.py reads, as carrinho.py does.
import json
import math
import os
import sys

import numpy as np

from voxel_sprite import BOBS, NAMES, frame_point, in_front, puff, render

PAINT, PAINT_LINE, RIM, CHROME, GLASS, TYRE, DARK, LEATHER, LAMP, TAIL, GOLD = range(1, 12)
SEAT = (17.0, 16.0, 10.0)  # where the rider sits, in the model
EXHAUST = (-1.0, 12.0, 4.0)
MID = 16.0  # the car's middle, across
# the colours, dark to light, are the official mounts' own: the paint from the mounts that are most
# of one colour, the rest from the machines (Tin Lizzard 375, Uniwheel 389, Walker 606)
PAINTS = {
    "red": [[42, 4, 0], [98, 3, 2], [147, 4, 0], [209, 58, 36], [246, 140, 110]],
    "yellow": [[91, 63, 21], [170, 125, 18], [255, 185, 49], [255, 219, 134], [255, 246, 214]],
    "blue": [[0, 17, 33], [11, 67, 104], [17, 102, 159], [64, 144, 217], [214, 236, 252]],
    "silver": [[27, 28, 32], [85, 91, 100], [141, 150, 164], [178, 192, 212], [241, 244, 249]],
}
RAMPS = {
    "steel": [[27, 28, 32], [59, 61, 68], [109, 112, 122], [178, 192, 212], [241, 244, 249]],
    "glass": [[13, 27, 53], [42, 70, 86], [68, 122, 151], [90, 147, 186], [214, 236, 252]],
    "leather": [[35, 20, 7], [54, 31, 11], [99, 58, 23], [135, 89, 34], [168, 114, 49]],
    "lamp": [[170, 125, 18], [255, 185, 49], [255, 219, 134], [246, 240, 224], [252, 249, 243]],
    "tail": [[98, 3, 2], [147, 4, 0], [209, 58, 36], [255, 124, 3], [255, 219, 134]],
    "gold": [[91, 63, 21], [170, 125, 18], [255, 185, 49], [255, 219, 134], [255, 240, 190]],
}


def along(points, x):
    """a line through points (x, value), read at x"""
    for (x0, v0), (x1, v1) in zip(points, points[1:]):
        if x <= x1:
            return v0 + (v1 - v0) * (min(max(x, x0), x1) - x0) / (x1 - x0)
    return points[-1][1]


# the side: the tail kicks up (the duck tail), the back falls from the cabin, the hood falls to the nose
PROFILE = [(0, 9.0), (1, 13.2), (2.5, 13.2), (4, 12.0), (11, 15.6), (25, 14.8), (30, 13.4), (36, 10.8), (40, 8.4), (42, 6.0)]
# the plan: wide hips, a waist at the doors, the front fenders
HALF_WIDTH = [(0, 12.6), (4, 13.8), (11, 13.8), (17, 12.6), (24, 12.6), (30, 13.2), (37, 13.2), (42, 12.0)]
LENGTH = 42


def body_top(x, y):
    """how high the body is over a point of the ground, 0 where there is none"""
    half = along(HALF_WIDTH, x) * (1 - abs((x - LENGTH / 2) / (LENGTH / 2 + 0.3)) ** 6) ** 0.4
    u = abs(y - MID) / max(0.1, half)
    if u >= 1:
        return 0.0, u
    top = along(PROFILE, x)
    if 0.5 < u < 0.97:  # the fenders stand over the hood and over the back
        bump = math.sin(math.pi * (u - 0.5) / 0.47)
        top += bump * (2.0 * min(1.0, max(0.0, (x - 24) / 4.0)) * min(1.0, (LENGTH - x) / 5.0) + 1.4 * min(1.0, max(0.0, (13 - x) / 4.0)))
    return 5.0 + (top - 5.0) * (1 - u ** 4) ** 0.45, u


def wheel(model, cx, radius, slab, turn):
    cz = radius - 0.5
    for x in range(model.shape[0]):
        for z in range(model.shape[2]):
            dx, dz = x + 0.5 - cx, z + 0.5 - cz
            r = math.hypot(dx, dz)
            if r > radius:
                continue
            if r > radius - 2.0:
                material = TYRE
            elif r < 1.3:
                material = GOLD
            else:  # five spokes of a polished rim
                material = RIM if (math.atan2(dz, dx) + turn) % (2 * math.pi / 5) < 0.75 else DARK
            model[x, slab[0]:slab[1] + 1, z] = material


def car(phase):
    model = np.zeros((LENGTH, 32, 24), dtype=np.uint8)
    nx, ny, nz = model.shape
    turn = phase * math.pi / 10
    wheels = ((8.5, 6.4), (32.5, 5.8))  # behind (fatter) and in front: where and how big
    for x in range(nx):
        for y in range(ny):
            top, u = body_top(x + 0.5, y + 0.5)
            bottom = 3.0 + 1.6 * u ** 6
            for z in range(nz):
                if bottom <= z + 0.5 <= top:
                    model[x, y, z] = PAINT
    # the chrome bumpers, the light bar across the back, the grille of the engine's lid
    for x in range(nx):
        for y in range(ny):
            for z in range(nz):
                if model[x, y, z] != PAINT:
                    continue
                if z in (4, 5) and (x >= 38 or x <= 2):
                    model[x, y, z] = CHROME
                elif z in (10, 11) and x <= 1:
                    model[x, y, z] = TAIL
                elif x in (5, 8) and 2.5 < abs(y + 0.5 - MID) < 7 and z >= 12:
                    model[x, y, z] = DARK  # the vents of the engine's lid
                elif x in (12, 24) and 5 <= z <= 12 and abs(y + 0.5 - MID) > 9:
                    model[x, y, z] = PAINT_LINE  # the door
    # the wheel wells and the wheels in them
    for cx, radius in wheels:
        for x in range(nx):
            for z in range(nz):
                if math.hypot(x + 0.5 - cx, z + 0.5 - (radius - 0.5)) <= radius + 1.0:
                    model[x, :7, z] = 0
                    model[x, 25:, z] = 0
                    if model[x, 7, z]:
                        model[x, 7, z] = DARK
                    if model[x, 24, z]:
                        model[x, 24, z] = DARK
        for slab in ((3, 6), (25, 28)):
            wheel(model, cx, radius, slab, turn)
    # the open cabin: dark inside, a leather bench with two head rests, the dash and its wheel
    for x in range(11, 24):
        for y in range(ny):
            if abs(y + 0.5 - MID) <= along(HALF_WIDTH, x + 0.5) - 3.2:
                model[x, y, 8:] = 0
                model[x, y, 6:8] = DARK
    model[14:21, 9:23, 8:10] = LEATHER
    model[11:14, 9:23, 8:16] = LEATHER
    for y in (10, 11, 12, 13, 18, 19, 20, 21):
        model[11:13, y, 16:18] = LEATHER
    model[22:24, 8:24, 8:13] = DARK
    for y in range(12, 20):
        for z in range(10, 17):
            if 1.8 < math.hypot(y + 0.5 - MID, z + 0.5 - 13.5) <= 3.3:
                model[21, y, z] = DARK
    # the windscreen, leaning back, in a chrome frame
    for z in range(14, 21):
        x = int(round(25 - (z - 14) * 0.45))
        half = 9.8 - max(0, z - 18) * 1.3
        for y in range(ny):
            off = abs(y + 0.5 - MID)
            if off <= half:
                model[x, y, z] = CHROME if off > half - 1 or z == 20 else GLASS
    # the frog eyes: two chrome balls on the fenders, the lamps looking ahead
    for side in (-1, 1):
        cx, cy, cz = 38.0, MID + side * 8.6, 11.4
        for x in range(nx):
            for y in range(ny):
                for z in range(nz):
                    r = math.dist((x + 0.5, y + 0.5, z + 0.5), (cx, cy, cz))
                    if r <= 3.0:
                        model[x, y, z] = LAMP if x + 0.5 > cx + 0.6 and r <= 2.6 else CHROME
        # a door handle
        y = 3 if side < 0 else 28
        model[15:17, y, 11] = CHROME
    # the two pipes under the tail
    for y in (11, 12, 19, 20):
        model[0:2, y, 3:5] = CHROME
    return model


def frames(style, paint):
    materials = {
        PAINT: {"ramp": PAINTS[paint], "gain": 0.92, "shine": 0.08},
        PAINT_LINE: {"ramp": PAINTS[paint], "gain": 0.35},
        RIM: {"ramp": RAMPS["steel"], "gain": 0.5, "lift": 0.45},
        CHROME: {"ramp": RAMPS["steel"], "gain": 0.9, "lift": 0.12, "shine": 0.4},
        GLASS: {"ramp": RAMPS["glass"], "gain": 1.0, "lift": 0.12, "shine": 0.6},
        TYRE: {"ramp": RAMPS["steel"], "gain": 0.34},
        DARK: {"ramp": RAMPS["steel"], "gain": 0.22},
        LEATHER: {"ramp": RAMPS["leather"], "gain": 1.0, "lift": 0.08, "grain": 0.05},
        LAMP: {"ramp": RAMPS["lamp"], "gain": 0.6, "lift": 0.42},
        TAIL: {"ramp": RAMPS["tail"], "gain": 0.5, "lift": 0.4},
        GOLD: {"ramp": RAMPS["gold"], "lift": 0.3},
    }
    out = {}
    for facing in "NESW":
        for phase in range(-1, 8):
            model = car(max(0, phase))
            bob = BOBS[phase] if phase >= 0 else 0
            whole, front = render(model, materials, facing, seat=SEAT, lift=bob, outline=tuple(style["outline"][0]), soft=3, seam=1.8)
            if phase >= 0:  # the engine coughs behind
                mouth = frame_point(model.shape, SEAT, EXHAUST, facing, bob)
                back = {"E": (-1.1, 0), "W": (1.1, 0), "S": (0, -1.2), "N": (0, 1.6)}[facing]
                puff(whole, phase, mouth, back, rise=1.0, born=(1,))
                if in_front(model.shape, SEAT, EXHAUST, facing):
                    puff(front, phase, mouth, back, rise=1.0, born=(1,))
            out[(facing, phase)] = (whole, front)
    return out


def main():
    style = json.load(open(sys.argv[1]))
    outdir = sys.argv[2]
    paint = sys.argv[3] if len(sys.argv) > 3 else "red"
    os.makedirs(outdir, exist_ok=True)
    for (facing, phase), (whole, front) in frames(style, paint).items():
        tail = "" if phase < 0 else "_%d" % phase
        whole.save(os.path.join(outdir, NAMES[facing] + tail + ".png"))
        front.save(os.path.join(outdir, NAMES[facing] + "_frente" + tail + ".png"))
    print("72 frames in", outdir)


if __name__ == "__main__":
    main()
