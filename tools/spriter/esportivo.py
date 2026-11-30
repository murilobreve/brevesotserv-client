# The sports car ("esportivo"): a caricature of a rear engined roadster, short
# and fat, open so the rider sits in it: frog eye headlights, hips over fat
# tyres, a duck tail, a racing stripe, a light bar across the back. It is
# drawn in the official vehicles' view (voxel_sprite.py), where the ground is
# flat on the screen: the top of the car is what shows most, one voxel a
# pixel, so that is where the detail is painted (the lid's line, the grille,
# the stripes, the dash). A round body is not boxes: it is a side profile, a
# plan and a rounded cross section, filled voxel by voxel.
#   python esportivo.py <style json> <outdir> [red|yellow|blue|silver]
# writes what tools/custom-assets/build_mounts.py reads, as carrinho.py does.
import json
import math
import os
import sys

import numpy as np

from voxel_sprite import BOBS, NAMES, frame_point, in_front, puff, render

(PAINT, PAINT_LINE, STRIPE, CHROME, GLASS, GLARE, TYRE, RIM, DARK, LEATHER, STITCH, LAMP, TAIL, GOLD,
 AMBER, GAUGE) = range(1, 17)
LENGTH, WIDTH, MID = 34, 22, 11.0
SEAT = (13.5, MID, 4.0)  # where the rider sits, in the model: low, so the car can be long (the frame
# leaves about 16 pixels behind a rider going north and 23 before one going south)
EXHAUST = (-1.0, 8.5, 2.5)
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
    "cream": [[89, 82, 67], [162, 152, 130], [212, 203, 184], [246, 240, 224], [252, 249, 243]],
}


def along(points, x):
    """a line through points (x, value), read at x"""
    for (x0, v0), (x1, v1) in zip(points, points[1:]):
        if x <= x1:
            return v0 + (v1 - v0) * (min(max(x, x0), x1) - x0) / (x1 - x0)
    return points[-1][1]


# the side: the tail kicks up (the duck tail), the back falls from the cabin, the hood falls to the nose
PROFILE = [(0, 6.0), (1, 9.6), (2.4, 9.6), (4, 8.8), (9.5, 10.6), (20, 10.2), (25, 9.2), (30, 7.4), (33, 5.6), (34, 4.2)]
# the plan: wide hips, a waist at the doors, the front fenders
HALF_WIDTH = [(0, 9.6), (3, 11.0), (10, 11.0), (14, 10.2), (20, 10.2), (24, 10.8), (30, 10.8), (34, 9.4)]
WHEELS = ((7.0, 4.4), (26.5, 4.2))  # behind (fatter) and in front: where along the car, how big


def body_top(x, y):
    """how high the body is over a point of the ground (0: none), and how far from the middle (0..1)"""
    half = along(HALF_WIDTH, x) * (1 - abs((x - LENGTH / 2) / (LENGTH / 2 + 0.3)) ** 5) ** 0.4
    u = abs(y - MID) / max(0.1, half)
    if u >= 1:
        return 0.0, u
    top = along(PROFILE, x)
    if 0.5 < u < 0.97:  # the fenders stand over the hood and over the back
        bump = math.sin(math.pi * (u - 0.5) / 0.47)
        top += bump * (1.6 * min(1.0, max(0.0, (x - 20) / 3.0)) * min(1.0, (LENGTH - x) / 4.0) + 1.3 * min(1.0, max(0.0, (11 - x) / 3.0)))
    return 4.0 + (top - 4.0) * (1 - u ** 4) ** 0.45, u


def wheel(model, cx, radius, slab, turn):
    cz = radius - 0.5
    for x in range(model.shape[0]):
        for z in range(model.shape[2]):
            dx, dz = x + 0.5 - cx, z + 0.5 - cz
            r = math.hypot(dx, dz)
            if r > radius:
                continue
            if r > radius - 1.9:
                material = TYRE
            elif r < 1.1:
                material = GOLD
            else:  # five spokes of a polished rim
                material = RIM if (math.atan2(dz, dx) + turn) % (2 * math.pi / 5) < 0.8 else DARK
            model[x, slab[0]:slab[1] + 1, z] = material


def top_of(model, x, y):
    solid = np.nonzero(model[x, y])[0]
    return int(solid[-1]) if len(solid) else -1


def car(phase):
    model = np.zeros((LENGTH, WIDTH, 17), dtype=np.uint8)
    nx, ny, nz = model.shape
    turn = phase * math.pi / 10
    tops = np.zeros((nx, ny))
    for x in range(nx):
        for y in range(ny):
            top, u = body_top(x + 0.5, y + 0.5)
            tops[x, y] = top
            bottom = 2.5 + 1.4 * u ** 6
            for z in range(nz):
                if bottom <= z + 0.5 <= top:
                    model[x, y, z] = PAINT
    off = np.abs(np.arange(ny) + 0.5 - MID)  # how far from the middle, each row across

    # on the sides: the door lines, the bumpers, the light bar across the back
    for x in range(nx):
        for y in range(ny):
            for z in range(nz):
                if model[x, y, z] != PAINT:
                    continue
                if z in (3, 4) and (x >= 31 or x <= 1):
                    model[x, y, z] = CHROME
                elif z in (6, 7) and x <= 1:
                    model[x, y, z] = TAIL
                elif x in (9, 20) and off[y] > 7.8:
                    model[x, y, z] = PAINT_LINE
    # painted on the top: a racing stripe, the lid of the trunk, the crest, the engine's grille, the blinkers
    for x in range(nx):
        for y in range(ny):
            z = top_of(model, x, y)
            if z < 0 or model[x, y, z] != PAINT:
                continue
            lid = (x == 22 and off[y] <= 6) or (22 <= x <= 29 and 5.9 < off[y] <= 6.9) or (x == 30 and off[y] <= 5)
            if 2 <= x <= 7 and off[y] <= 4.5:
                edge = x in (2, 7) or off[y] > 3.5
                model[x, y, z] = CHROME if edge else (DARK if y % 2 == 0 else PAINT_LINE)
            elif x == 31 and off[y] < 1.0:
                model[x, y, z] = GOLD
            elif lid:
                model[x, y, z] = PAINT_LINE
            elif off[y] < 1.0:
                model[x, y, z] = STRIPE
            elif x == 33 and 4 <= off[y] <= 6:
                model[x, y, z] = AMBER
    # the wheel wells under the fenders, and the wheels in them
    for cx, radius in WHEELS:
        for x in range(nx):
            for z in range(nz):
                if math.hypot(x + 0.5 - cx, z + 0.5 - (radius - 0.5)) <= radius + 0.8:
                    for y in list(range(0, 5)) + list(range(17, ny)):
                        if z + 0.5 <= tops[x, y] - 1.5:
                            model[x, y, z] = 0
                    for y in (5, 16):
                        if model[x, y, z]:
                            model[x, y, z] = DARK
        for slab in ((0, 2), (19, 21)):
            wheel(model, cx, radius, slab, turn)
    # the open cabin: dark inside, a leather bench, the dash with its gauges, the wheel
    cabin = np.zeros((nx, ny), dtype=bool)
    for x in range(9, 20):
        for y in range(ny):
            if off[y] <= along(HALF_WIDTH, x + 0.5) - 2.6:
                cabin[x, y] = True
                model[x, y, 4:] = 0
                model[x, y, 2:4] = DARK
    for x in range(1, nx - 1):  # a dark line around the opening
        for y in range(1, ny - 1):
            if not cabin[x, y] and (cabin[x - 1, y] or cabin[x + 1, y] or cabin[x, y - 1] or cabin[x, y + 1]):
                z = top_of(model, x, y)
                if z >= 0 and model[x, y, z] in (PAINT, STRIPE):
                    model[x, y, z] = PAINT_LINE
    model[11:17, 5:17, 2:4] = LEATHER
    model[9:11, 5:17, 2:10] = LEATHER
    model[9:11, 8:14, 10] = LEATHER  # the head rest
    model[13, 5:17, 3] = STITCH
    model[11:17, 10:12, 3] = STITCH
    model[10, 5:17, 7] = STITCH
    model[18:20, 4:18, 2:9] = DARK
    for y in (7, 9, 12, 14):
        model[18, y, 8] = GAUGE
    for x in range(13, 19):
        for y in range(8, 14):
            if 1.6 < math.hypot(x + 0.5 - 16.0, y + 0.5 - MID) <= 2.7:
                model[x, y, 7] = DARK
    # the windscreen, leaning well back, in a chrome frame, the light on it
    for z in range(10, 16):
        x = int(round(20.6 - (z - 10) * 0.7))
        half = 8.2 - max(0, z - 13) * 1.3
        for y in range(ny):
            if off[y] <= half:
                frame = off[y] > half - 1 or z == 15
                model[x, y, z] = CHROME if frame else (GLARE if (y + z) % 6 == 0 else GLASS)
    # the frog eyes: two chrome balls on the fenders, the lamps looking ahead and up
    for side in (-1, 1):
        cx, cy, cz = 29.5, MID + side * 6.8, 8.2
        for x in range(nx):
            for y in range(ny):
                for z in range(nz):
                    r = math.dist((x + 0.5, y + 0.5, z + 0.5), (cx, cy, cz))
                    if r <= 2.6:
                        lens = r <= 2.0 and (x + 0.5 - cx) * 0.5 + (z + 0.5 - cz) > -0.2
                        model[x, y, z] = LAMP if lens else CHROME
        y = 1 if side < 0 else ny - 2
        model[19:21, y, 10:12] = CHROME  # a mirror
        model[12:14, 0 if side < 0 else ny - 1, 7] = CHROME  # a door handle
    for y in (8, 9, 13, 14):  # the two pipes under the tail
        model[0, y, 2:4] = CHROME
    return model


def materials(paint):
    return {
        PAINT: {"ramp": PAINTS[paint], "gain": 0.88, "shine": 0.12},
        PAINT_LINE: {"ramp": PAINTS[paint], "gain": 0.5},
        STRIPE: {"ramp": RAMPS["cream"], "gain": 0.95, "lift": 0.1},
        CHROME: {"ramp": RAMPS["steel"], "gain": 0.85, "lift": 0.08, "shine": 0.4},
        GLASS: {"ramp": RAMPS["glass"], "gain": 0.8, "lift": 0.14},
        GLARE: {"ramp": RAMPS["glass"], "gain": 0.6, "lift": 0.55},
        TYRE: {"ramp": RAMPS["steel"], "gain": 0.3},
        RIM: {"ramp": RAMPS["steel"], "gain": 0.5, "lift": 0.45},
        DARK: {"ramp": RAMPS["steel"], "gain": 0.2},
        LEATHER: {"ramp": RAMPS["leather"], "gain": 0.9, "lift": 0.12, "grain": 0.05},
        STITCH: {"ramp": RAMPS["leather"], "gain": 0.4},
        LAMP: {"ramp": RAMPS["lamp"], "gain": 0.55, "lift": 0.3},
        TAIL: {"ramp": RAMPS["tail"], "gain": 0.5, "lift": 0.4},
        GOLD: {"ramp": RAMPS["gold"], "gain": 0.5, "lift": 0.4},
        AMBER: {"ramp": RAMPS["tail"], "gain": 0.3, "lift": 0.6},
        GAUGE: {"ramp": RAMPS["cream"], "lift": 0.8},
    }


def frames(style, paint):
    look = materials(paint)
    out = {}
    for facing in "NESW":
        for phase in range(-1, 8):
            model = car(max(0, phase))
            bob = BOBS[phase] if phase >= 0 else 0
            whole, front = render(model, look, facing, seat=SEAT, lift=bob, outline=tuple(style["outline"][0]), soft=3, seam=1.6)
            if phase >= 0:  # the engine coughs behind
                mouth = frame_point(model.shape, SEAT, EXHAUST, facing, bob)
                back = {"E": (-1.1, 0), "W": (1.1, 0), "S": (0, -1.6), "N": (0, 1.6)}[facing]
                puff(whole, phase, mouth, back, rise=0.8, born=(1,))
                if in_front(model.shape, SEAT, EXHAUST, facing):
                    puff(front, phase, mouth, back, rise=0.8, born=(1,))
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
