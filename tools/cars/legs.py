#!/usr/bin/env python3
"""Does a boot hang outside of a car? Seats every outfit of the client in every car, facing
north and south (from the side the door hides the legs), and counts the pixels of his legs
seen past the door, on the ground or over a step or a wheel: as he is, and with the cut the
client makes.

    python3 tools/cars/legs.py [picture.png]

The cut is CarSkins::seat of src/client/carskins.cpp: change the numbers in both. Run it after
a car or its size changes. The picture shows a few outfits in every car, without and with it.
"""
import bisect
import glob
import json
import lzma
import os
import struct
import sys

import numpy as np
from PIL import Image

from dress import lut, tinta, veste

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
THINGS = os.path.join(ROOT, "data", "things", "1525")
CELL, RIDER = 96, 16
TOP, BOOT = {0: 53, 2: 49}, 17  # where the boots are, facing north and south
SIDE = 60  # from this column on it is a leg, not what he holds in his right hand
SHOWN = (128, 136, 129, 132, 141, 146, 251)


def varints(data):
    out, value, shift = [], 0, 0
    for byte in data:
        value |= (byte & 127) << shift
        shift += 7
        if byte < 128:
            out.append(value)
            value = shift = 0
    return out


def fields(data):
    """the fields of a protobuf message: (number, value)"""
    at = 0

    def varint():
        nonlocal at
        start = at
        while data[at] > 127:
            at += 1
        at += 1
        return varints(data[start:at])[0]

    while at < len(data):
        tag = varint()
        kind = tag & 7
        if kind == 0:
            yield tag >> 3, varint()
            continue
        size = varint() if kind == 2 else 8 if kind == 1 else 4
        yield tag >> 3, data[at:at + size]
        at += size


class Sprites:
    SIZES = {0: (32, 32), 1: (32, 64), 2: (64, 32), 3: (64, 64)}

    def __init__(self):
        with open(os.path.join(THINGS, "catalog-content.json")) as file:
            self.sheets = sorted((entry for entry in json.load(file) if entry["type"] == "sprite"), key=lambda entry: entry["firstspriteid"])
        self.first = [entry["firstspriteid"] for entry in self.sheets]
        self.kept = {}

    def sheet(self, name):
        if name not in self.kept:
            with open(os.path.join(THINGS, name), "rb") as file:
                data = file.read()
            at = next(i for i, byte in enumerate(data) if byte) + 5
            while data[at] & 0x80:
                at += 1
            at += 1
            props, size = data[at], struct.unpack("<I", data[at + 1:at + 5])[0]
            chain = [{"id": lzma.FILTER_LZMA1, "dict_size": size, "lc": props % 9, "lp": props // 9 % 5, "pb": props // 45}]
            raw = lzma.LZMADecompressor(lzma.FORMAT_RAW, filters=chain).decompress(data[at + 13:])
            start = struct.unpack("<I", raw[10:14])[0]
            image = np.frombuffer(raw, np.uint8, 384 * 384 * 4, start).reshape(384, 384, 4)[::-1][..., [2, 1, 0, 3]].copy()
            image[(image[..., 0] == 255) & (image[..., 1] == 0) & (image[..., 2] == 255)] = 0
            if len(self.kept) > 40:
                self.kept.clear()
            self.kept[name] = image
        return self.kept[name]

    def get(self, sprite):
        entry = self.sheets[bisect.bisect_right(self.first, sprite) - 1]
        w, h = self.SIZES[entry["spritetype"]]
        row, column = divmod(sprite - entry["firstspriteid"], 384 // w)
        out = np.zeros((64, 64, 4), np.uint8)
        out[64 - h:, 64 - w:] = self.sheet(entry["file"])[row * h:(row + 1) * h, column * w:(column + 1) * w]
        return out


def riders():
    """{outfit: {direction: every picture of him on a mount, with both addons}}"""
    with open(glob.glob(os.path.join(THINGS, "appearances-*.dat"))[0], "rb") as file:
        data = file.read()
    sprites, out = Sprites(), {}
    for number, outfit in fields(data):
        if number != 2:
            continue
        parts = list(fields(outfit))
        seated = {0: [], 2: []}
        for group in (value for key, value in parts if key == 2):
            for info in (value for key, value in fields(group) if key == 3):
                size, ids = {1: 1, 2: 1, 3: 1, 4: 1}, []
                for key, value in fields(info):
                    if key == 5:
                        ids += varints(value) if isinstance(value, bytes) else [value]
                    elif key in size:
                        size[key] = value
                w, h, z, layers = (size[i] for i in (1, 2, 3, 4))
                # who has no picture on a mount, or no addons, is a monster
                if z < 2 or w != 4 or h != 3:
                    continue
                for phase in range(len(ids) // (w * h * z * layers)):
                    for direction in seated:
                        whole = np.zeros((64, 64, 4), np.uint8)
                        for y in range(h):
                            part = sprites.get(ids[(((phase * z + 1) * h + y) * w + direction) * layers])
                            whole = np.where(part[..., 3:] > 0, part, whole)
                        seated[direction].append(whole)
        if seated[0]:
            out[next(value for key, value in parts if key == 1)] = {key: np.stack(value) for key, value in seated.items()}
    return out


def cut(front, direction):
    """what the client does not draw of the driver"""
    top = TOP[direction]
    ends = [max(np.nonzero(front[y, :, 3] > 127)[0], default=-1) + 1 for y in range(top, top + BOOT)]
    end = sorted(ends)[BOOT // 2]
    out = np.zeros((CELL, CELL), bool)
    out[top:, end:] = True
    return out


def main():
    outfits = riders()
    paint, rim = lut(tinta("d02020")), lut(tinta("b9c0c9"))
    bodies = {}
    for direction in TOP:
        seen = np.concatenate([outfit[direction] for outfit in outfits.values()])[..., 3] > 0
        bodies[direction] = np.zeros((len(seen), CELL, CELL), bool)
        bodies[direction][:, RIDER:RIDER + 64, RIDER:RIDER + 64] = seen

    failed, rows = False, []
    print("%d outfits" % len(outfits))
    for path in sorted(glob.glob(os.path.join(ROOT, "data", "cars", "*.png"))):
        sheet = np.asarray(Image.open(path))
        told, row = [], []
        for direction, top in TOP.items():
            whole, front = veste(sheet, 4 + direction, paint, rim)
            gone = cut(front, direction)
            # on the ground, or over what is past the door
            leg = (whole[..., 3] < 128) | gone
            leg[:top], leg[top + BOOT:], leg[:, :SIDE] = False, False, False
            before = (bodies[direction] & leg).sum((1, 2))
            after = (bodies[direction] & leg & ~gone).sum((1, 2))
            failed = failed or after.max() > 0
            told.append("%s %5.1f, now %d at most" % ("north" if direction == 0 else "south", before.mean(), after.max()))
            for number in SHOWN:
                for cutting in (False, True):
                    picture = np.zeros((CELL, CELL, 4), np.uint8)
                    picture[:] = (74, 86, 98, 255)
                    rider = np.zeros((CELL, CELL, 4), np.uint8)
                    rider[RIDER:RIDER + 64, RIDER:RIDER + 64] = outfits[number][direction][0]
                    if cutting:
                        rider[gone] = 0
                    for layer in (whole, rider, front):
                        picture = np.where(layer[..., 3:] > 127, layer, picture)
                    row.append(picture[20:92, 20:80])
        rows.append(np.concatenate(row, 1))
        print("%-10s %s" % (os.path.basename(path)[:-4], "; ".join(told)))

    if len(sys.argv) > 1:
        Image.fromarray(np.concatenate(rows)).convert("RGB").save(sys.argv[1])
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
