# The Fusca (the server's "Blue Fusca" mount, outfit 2900): a caricature of
# the old rear engined beetle as a convertible, the rider in it. What makes it
# a beetle seen from above: four fat fenders standing apart from a narrow
# body, the running boards between them, a round hood that narrows to the
# nose with a chrome strip down its middle, the lamps in the front fenders,
# the louvres of the engine's lid, the folded top piled behind the seats,
# whitewall tyres. Drawn in the official vehicles' view (voxel_sprite.py).
#   python fusca.py <style json> <outdir> [blue|red|yellow|silver]
# writes what tools/custom-assets/build_mounts.py reads.
import json
import math
import os
import sys

import numpy as np

from esportivo import PAINTS, RAMPS, along, top_of
from voxel_sprite import BOBS, NAMES, frame_point, in_front, puff, render

(PAINT, PAINT_LINE, CHROME, GLASS, GLARE, TYRE, WHITEWALL, DARK, LEATHER, STITCH, LAMP, TAIL, AMBER,
 GAUGE, IVORY, TOP, TOP_LINE, BOARD) = range(1, 19)
LENGTH, WIDTH, MID = 34, 23, 11.5
SEAT = (13.5, MID, 4.0)  # where the rider sits, in the model (low: see esportivo.py)
EXHAUST = (-1.0, 9.0, 2.5)
# the Fusca's sky blue, from the official mounts' blues
SKY = [[2, 47, 77], [23, 83, 110], [43, 135, 182], [81, 164, 226], [214, 236, 252]]
# the body between the fenders: its side (how high along its length) and its plan (how wide)
PROFILE = [(0, 4.6), (1.5, 7.4), (5, 9.4), (9.5, 10.4), (20.5, 10.2), (24, 9.5), (28, 8.2), (31, 6.4), (33, 4.8), (34, 3.6)]
HALF_WIDTH = [(0, 4.6), (4, 6.2), (9, 7.2), (10.5, 8.6), (21, 8.6), (24, 6.4), (29, 5.0), (34, 3.8)]
# the fenders: where (along, from the middle, up), how big (along, across, up)
FENDERS = (((7.0, 8.4, 4.2), (6.4, 3.1, 4.8)), ((27.0, 8.3, 4.0), (6.2, 3.2, 4.5)))
WHEELS = ((7.0, 4.3), (27.0, 4.1))


def body_top(x, y):
    half = along(HALF_WIDTH, x) * (1 - abs((x - LENGTH / 2) / (LENGTH / 2 + 0.3)) ** 6) ** 0.5
    u = abs(y - MID) / max(0.1, half)
    if u >= 1:
        return 0.0, u
    return 3.6 + (along(PROFILE, x) - 3.6) * (1 - u ** 3.2) ** 0.5, u


def wheel(model, cx, radius, slab, turn):
    cz = radius - 0.5
    for x in range(model.shape[0]):
        for z in range(model.shape[2]):
            dx, dz = x + 0.5 - cx, z + 0.5 - cz
            r = math.hypot(dx, dz)
            if r > radius:
                continue
            if r > radius - 1.2:
                material = TYRE
            elif r > radius - 2.0:
                material = WHITEWALL
            else:  # the round chrome cap, two dark holes going around
                hole = r > 0.9 and (math.atan2(dz, dx) + turn) % math.pi < 0.6
                material = DARK if hole else CHROME
            model[x, slab[0]:slab[1] + 1, z] = material


def car(phase):
    model = np.zeros((LENGTH, WIDTH, 17), dtype=np.uint8)
    nx, ny, nz = model.shape
    turn = phase * math.pi / 8
    off = np.abs(np.arange(ny) + 0.5 - MID)  # how far from the middle, each row across
    for x in range(nx):
        for y in range(ny):
            top, u = body_top(x + 0.5, y + 0.5)
            bottom = 2.4 + 1.2 * u ** 6
            for z in range(nz):
                if bottom <= z + 0.5 <= top:
                    model[x, y, z] = PAINT
    # the four fenders, each a fat drop of its own beside the body
    fender = np.zeros(model.shape, dtype=bool)
    for (cx, side, cz), (rx, ry, rz) in FENDERS:
        for x in range(nx):
            for y in range(ny):
                for z in range(2, nz):
                    d = ((x + 0.5 - cx) / rx) ** 2 + ((off[y] - side) / ry) ** 2 + ((z + 0.5 - cz) / rz) ** 2
                    if d <= 1.0:
                        if model[x, y, z] == 0:
                            fender[x, y, z] = True
                        model[x, y, z] = PAINT
    # the running boards between the fenders, a chrome strip along them
    for x in range(11, 23):
        for y in range(ny):
            if 8.0 < off[y] <= 10.6:
                model[x, y, 2:4] = BOARD
                if 9.0 < off[y] <= 10.0:
                    model[x, y, 3] = CHROME
    # on the sides and the ends: the door lines, the bumpers, the lamps behind
    for x in range(nx):
        for y in range(ny):
            for z in range(nz):
                if model[x, y, z] == PAINT and x in (10, 20) and off[y] > 6.4 and not fender[x, y, z]:
                    model[x, y, z] = PAINT_LINE
    for x in (0, nx - 1):
        for y in range(ny):
            if off[y] <= 8.0:
                model[x, y, 3:5] = CHROME
    for side in (-1, 1):
        y = int(MID + side * 8.4)
        model[0:2, y - 1:y + 1, 5:7] = TAIL
    # painted on the top: the chrome strip of the hood and its badge, the louvres of the engine's lid
    for x in range(nx):
        for y in range(ny):
            z = top_of(model, x, y)
            if z < 0 or model[x, y, z] != PAINT or fender[x, y, z]:
                continue
            if 23 <= x <= 31 and off[y] < 0.6:
                model[x, y, z] = CHROME
            elif x == 32 and off[y] < 1.6:
                model[x, y, z] = CHROME
            elif x == 22 and off[y] <= 7:
                model[x, y, z] = PAINT_LINE  # the back edge of the hood
            elif 2 <= x <= 5 and 1.0 <= off[y] <= 4.6:
                model[x, y, z] = DARK if x % 2 == 0 else PAINT_LINE
            elif x == 1 and off[y] < 1.6:
                model[x, y, z] = CHROME  # the lid's handle
    # the wheels under the fenders
    for cx, radius in WHEELS:
        for x in range(nx):
            for z in range(nz):
                if math.hypot(x + 0.5 - cx, z + 0.5 - (radius - 0.5)) <= radius + 0.7:
                    for y in list(range(0, 4)) + list(range(ny - 4, ny)):
                        if fender[x, y, z] and z + 2.5 <= top_of(model, x, y):
                            model[x, y, z] = 0
                    for y in (4, ny - 5):
                        if model[x, y, z] and z + 2.5 <= top_of(model, x, y):
                            model[x, y, z] = DARK
        for slab in ((1, 3), (ny - 4, ny - 2)):
            wheel(model, cx, radius, slab, turn)
    # the open cabin: dark inside, a leather bench, the dash in the body's colour with its one dial, the ivory wheel
    cabin = np.zeros((nx, ny), dtype=bool)
    for x in range(10, 21):
        for y in range(ny):
            if off[y] <= 6.6:
                cabin[x, y] = True
                model[x, y, 4:] = 0
                model[x, y, 2:4] = DARK
    for x in range(1, nx - 1):
        for y in range(1, ny - 1):
            if not cabin[x, y] and (cabin[x - 1, y] or cabin[x + 1, y] or cabin[x, y - 1] or cabin[x, y + 1]):
                z = top_of(model, x, y)
                if z >= 0 and model[x, y, z] == PAINT:
                    model[x, y, z] = PAINT_LINE
    model[12:18, 6:17, 2:4] = LEATHER
    model[10:12, 6:17, 2:9] = LEATHER
    model[14, 6:17, 3] = STITCH
    model[12:18, 11, 3] = STITCH
    model[11, 6:17, 6] = STITCH
    model[19:21, 5:18, 2:9] = PAINT
    model[19, 5:18, 8] = PAINT_LINE
    model[19, 10:13, 8] = CHROME
    model[19, 11, 8] = GAUGE
    for x in range(14, 20):
        for y in range(8, 15):
            if 1.7 < math.hypot(x + 0.5 - 17.0, y + 0.5 - MID) <= 2.8:
                model[x, y, 7] = IVORY
    # the flat windscreen, nearly upright, in a chrome frame
    for z in range(10, 16):
        x = int(round(21.4 - (z - 10) * 0.5))
        half = 7.6 - max(0, z - 14) * 1.0
        for y in range(ny):
            if off[y] <= half:
                frame = off[y] > half - 1 or z == 15
                model[x, y, z] = CHROME if frame else (GLARE if (y + z) % 6 == 0 else GLASS)
    # the folded top piled behind the seats: a fat roll of cloth with its straps
    for x in range(6, 10):
        for y in range(ny):
            for z in range(8, 14):
                if off[y] <= 8.2 and ((x + 0.5 - 8.0) / 2.2) ** 2 + ((z + 0.5 - 9.5) / 3.6) ** 2 <= 1.0:
                    model[x, y, z] = TOP_LINE if (off[y] > 7.2 or 3.0 < off[y] <= 4.0) else TOP
    # the lamps in the front fenders, a blinker on top of each, the mirrors, the door handles
    for side in (-1, 1):
        for x in range(nx):  # a lamp is a lens in a chrome ring, set in the fender
            for y in range(ny):
                r = math.hypot(x + 0.5 - 30.6, y + 0.5 - (MID + side * 8.3))
                z = top_of(model, x, y)
                if r <= 2.6 and z >= 0 and fender[x, y, z]:
                    model[x, y, z] = LAMP if r <= 1.7 else CHROME
        y = int(MID + side * 8.3)
        model[26, y, top_of(model, 26, y)] = AMBER
        edge = int(MID + side * 9.0)
        model[20:22, edge, 10:12] = CHROME
        model[13:15, int(MID + side * 8.6), 7] = CHROME
    for y in (8, 9, 13, 14):  # the two pipes under the tail
        model[0, y, 2] = CHROME
    return model


def materials(paint):
    ramp = SKY if paint == "blue" else PAINTS[paint]
    return {
        PAINT: {"ramp": ramp, "gain": 0.66, "shine": 0.14},
        PAINT_LINE: {"ramp": ramp, "gain": 0.36},
        CHROME: {"ramp": RAMPS["steel"], "gain": 0.85, "lift": 0.1, "shine": 0.4},
        GLASS: {"ramp": RAMPS["glass"], "gain": 0.8, "lift": 0.14},
        GLARE: {"ramp": RAMPS["glass"], "gain": 0.6, "lift": 0.55},
        TYRE: {"ramp": RAMPS["steel"], "gain": 0.3},
        WHITEWALL: {"ramp": RAMPS["cream"], "gain": 0.6, "lift": 0.35},
        DARK: {"ramp": RAMPS["steel"], "gain": 0.2},
        LEATHER: {"ramp": RAMPS["leather"], "gain": 0.9, "lift": 0.14, "grain": 0.05},
        STITCH: {"ramp": RAMPS["leather"], "gain": 0.4},
        LAMP: {"ramp": RAMPS["lamp"], "gain": 0.55, "lift": 0.3},
        TAIL: {"ramp": RAMPS["tail"], "gain": 0.5, "lift": 0.18},
        AMBER: {"ramp": RAMPS["tail"], "gain": 0.3, "lift": 0.6},
        GAUGE: {"ramp": RAMPS["cream"], "lift": 0.8},
        IVORY: {"ramp": RAMPS["cream"], "gain": 0.5, "lift": 0.45},
        TOP: {"ramp": RAMPS["cream"], "gain": 0.6, "grain": 0.04},
        TOP_LINE: {"ramp": RAMPS["cream"], "gain": 0.3},
        BOARD: {"ramp": RAMPS["steel"], "gain": 0.4},
    }


def frames(style, paint):
    look = materials(paint)
    out = {}
    for facing in "NESW":
        for phase in range(-1, 8):
            model = car(max(0, phase))
            bob = BOBS[phase] if phase >= 0 else 0
            whole, front = render(model, look, facing, seat=SEAT, lift=bob, outline=tuple(style["outline"][0]), soft=3, seam=1.6, light=(0.16, 0.54, 0.2))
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
    paint = sys.argv[3] if len(sys.argv) > 3 else "blue"
    os.makedirs(outdir, exist_ok=True)
    for (facing, phase), (whole, front) in frames(style, paint).items():
        tail = "" if phase < 0 else "_%d" % phase
        whole.save(os.path.join(outdir, NAMES[facing] + tail + ".png"))
        front.save(os.path.join(outdir, NAMES[facing] + "_frente" + tail + ".png"))
    print("72 frames in", outdir)


if __name__ == "__main__":
    main()
