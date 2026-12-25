# Writes outfits made by the sprite tools into a pack of things (a copy of
# data/things/custom): their sprite sheets, their entries in the pack's
# appearances and in its catalog. An outfit here is a dict
#   {"id": looktype, "name": text, "frames": {frame: (picture, mask)}}
# with a frame for every entry of outfit_parts.FRAMES (4 ways, standing and
# 8 walking phases, on foot and mounted), laid out as the players' outfits
# are: two frame groups, 4 x 1 x 2 patterns, two layers. Two more keys make
# a paper doll's layer (see paperdoll.py): "layers": 1 (a picture without a
# colour mask) and "addon": True (the frames in the first addon's place,
# 4 x 2 x 2 patterns, the outfit itself left empty: the client draws a paper
# doll registered with onlyAddon from there, mounted or not, once).
# Pictures alike are one sprite: the empty frames of the layers cost one.
#   add_outfits(pack_dir, pb2_dir, outfits)
# Running it again with the same ids replaces them.
#   replace_outfits(pack_dir, pb2_dir, outfits)
# replaces only these outfits: their pictures go to new sheets after the pack's last sprite, every other sheet
# and outfit stays as it was (their old sprites stay in their sheets, unused, until a whole rebuild).
import hashlib
import json
import lzma
import os
import struct
import sys

import numpy as np
from PIL import Image

PREFIX = "sprites-dolls-"


def sheet_bytes(frames, size=64, soft=False):
    """a 384 x 384 sheet in the client's format: a 32 bit BMP, bottom up, in CIP's LZMA container
    (soft: pixels that are partly transparent stay so, the client draws them; else they are laid on the key colour)"""
    sheet = Image.new("RGBA", (384, 384), (255, 0, 255, 255))
    columns = 384 // size
    for i, frame in enumerate(frames):
        if soft:
            cell = np.array(frame.convert("RGBA"))
            cell[cell[:, :, 3] == 0] = (255, 0, 255, 255)
            cell = Image.fromarray(cell)
        else:
            cell = Image.new("RGBA", (size, size), (255, 0, 255, 255))
            cell.paste(frame, (0, 0), frame)
        sheet.paste(cell, ((i % columns) * size, (i // columns) * size))
    pixels = np.array(sheet)
    key = (pixels[:, :, 0] == 255) & (pixels[:, :, 1] == 0) & (pixels[:, :, 2] == 255)
    pixels[key, 3] = 0
    raw = pixels[::-1, :, [2, 1, 0, 3]].tobytes()
    bmp = b"BM" + struct.pack("<IHHI", 54 + len(raw), 0, 0, 54)
    bmp += struct.pack("<IiiHHIIiiII", 40, 384, 384, 1, 32, 0, len(raw), 2835, 2835, 0, 0)
    bmp += raw
    alone = lzma.compress(bmp, format=lzma.FORMAT_ALONE, filters=[{"id": lzma.FILTER_LZMA1, "preset": 9, "dict_size": 1 << 24}])
    body = alone[0:1] + alone[1:5] + struct.pack("<Q", len(bmp)) + alone[13:]
    n, size7 = len(body), bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        size7.append(b | (0x80 if n else 0))
        if not n:
            break
    head = bytes([0x70, 0x0A, 0xFA, 0x80, 0x24]) + bytes(size7)
    return bytes(32 - len(head)) + head + body


class PackWriter:
    """outfits written into a pack one by one, their sprite sheets as they fill (thousands of outfits do not
    stay in memory): PackWriter(pack_dir, pb2_dir, ids) clears the outfits `ids` and every earlier sheet of
    PREFIX (keep_sheets: keeps them, the new sprites follow the last one), add(outfit) adds one, close() writes
    the appearances and the catalog"""

    def __init__(self, pack_dir, pb2_dir, ids=(), keep_sheets=False):
        sys.path.insert(0, pb2_dir)
        import appearances_pb2 as A
        self.A = A
        self.pack_dir = pack_dir
        self.catalog_path = os.path.join(pack_dir, "catalog-content.json")
        self.catalog = json.load(open(self.catalog_path))
        self.dat_name = next(entry["file"] for entry in self.catalog if entry["type"] == "appearances")
        self.things = A.Appearances()
        self.things.ParseFromString(open(os.path.join(pack_dir, self.dat_name), "rb").read())
        for entry in [e for e in self.catalog if e["type"] == "sprite" and e["file"].startswith(PREFIX) and not keep_sheets]:
            self.catalog.remove(entry)
            path = os.path.join(pack_dir, entry["file"])
            if os.path.exists(path):
                os.remove(path)
        ids = set(ids)
        self.added = set()
        kept = [o for o in self.things.outfit if o.id not in ids]
        del self.things.outfit[:]
        self.things.outfit.extend(kept)
        self.next_id = max(entry["lastspriteid"] for entry in self.catalog if entry["type"] == "sprite") + 1
        self.count = 0  # sprites given an id
        self.pending = []  # pictures not yet in a sheet
        self.known = {}  # a picture's digest: its id, so that pictures alike are one sprite
        self.blank = Image.new("RGBA", (64, 64), (0, 0, 0, 0))

    def sprite_id(self, picture):
        picture = picture.convert("RGBA")
        key = hashlib.sha1(picture.tobytes()).digest()
        if key not in self.known:
            self.known[key] = self.next_id + self.count
            self.count += 1
            self.pending.append(picture)
            if len(self.pending) == 36:
                self._flush()
        return self.known[key]

    def _flush(self):
        if not self.pending:
            return
        first = self.next_id + self.count - len(self.pending)
        data = sheet_bytes(self.pending)
        name = PREFIX + hashlib.sha256(data).hexdigest()[:16] + ".bmp.lzma"
        open(os.path.join(self.pack_dir, name), "wb").write(data)
        self.catalog.append({"type": "sprite", "file": name, "spritetype": 3, "firstspriteid": first,
                             "lastspriteid": first + len(self.pending) - 1, "area": 64})
        self.pending = []

    def add(self, outfit):
        A = self.A
        if outfit["id"] in self.added:
            raise ValueError("outfit %d added twice" % outfit["id"])
        self.added.add(outfit["id"])
        thing = A.Appearance()
        thing.id, thing.name = outfit["id"], outfit["name"]
        layers = outfit.get("layers", 2)
        addon = outfit.get("addon", False)
        for group, (fixed, moving, phases) in enumerate([(A.FIXED_FRAME_GROUP_OUTFIT_IDLE, False, 1), (A.FIXED_FRAME_GROUP_OUTFIT_MOVING, True, 8)]):
            frame_group = thing.frame_group.add()
            frame_group.fixed_frame_group, frame_group.id = fixed, group
            info = frame_group.sprite_info
            info.pattern_width, info.pattern_height, info.pattern_depth, info.layers = 4, 2 if addon else 1, 2, layers
            for phase in range(phases):
                for mounted in (False, True):
                    for y in range(2 if addon else 1):
                        for way in range(4):
                            for layer in range(layers):
                                if addon and y == 0:
                                    picture = self.blank
                                else:
                                    picture = outfit["frames"][(way, moving, phase, mounted)][layer]
                                info.sprite_id.append(self.sprite_id(picture))
            if phases > 1:
                info.animation.synchronized = False
                info.animation.loop_type = A.ANIMATION_LOOP_TYPE_INFINITE
                for _ in range(phases):
                    step = info.animation.sprite_phase.add()
                    step.duration_min = step.duration_max = 300  # the players' outfits' own
            info.bounding_square = 50
            info.is_opaque = False
            for way in range(4):
                box = outfit["frames"][(way, moving, 0, False)][0].getbbox() or (0, 0, 1, 1)
                bounds = info.bounding_box_per_direction.add()
                bounds.x, bounds.y, bounds.width, bounds.height = box[0], box[1], box[2] - box[0], box[3] - box[1]
        thing.flags.shift.x = 8  # as every player outfit: drawn 8 pixels up and left of its tile
        thing.flags.shift.y = 8
        self.things.outfit.append(thing)

    def close(self):
        self._flush()
        open(os.path.join(self.pack_dir, self.dat_name), "wb").write(self.things.SerializeToString())
        json.dump(self.catalog, open(self.catalog_path, "w"), indent=2)
        return self.count


def add_outfits(pack_dir, pb2_dir, outfits):
    writer = PackWriter(pack_dir, pb2_dir, [outfit["id"] for outfit in outfits])
    for outfit in outfits:
        writer.add(outfit)
    return writer.close()


def replace_outfits(pack_dir, pb2_dir, outfits):
    """only these outfits written anew (see the top of the file); returns the number of new sprites"""
    sys.path.insert(0, pb2_dir)
    import appearances_pb2 as A
    catalog = json.load(open(os.path.join(pack_dir, "catalog-content.json")))
    things = A.Appearances()
    things.ParseFromString(open(os.path.join(pack_dir, next(e["file"] for e in catalog if e["type"] == "appearances")), "rb").read())
    place = {o.id: i for i, o in enumerate(things.outfit)}
    writer = PackWriter(pack_dir, pb2_dir, [outfit["id"] for outfit in outfits], keep_sheets=True)
    for outfit in outfits:
        writer.add(outfit)
    kept = sorted(writer.things.outfit, key=lambda o: place.get(o.id, len(place)))  # each where it was
    del writer.things.outfit[:]
    writer.things.outfit.extend(kept)
    return writer.close()


def register_on_server(server_dat, pb2_dir, pack_dir, ids):
    """the server refuses a looktype its own appearances do not have: copies the pack's outfits `ids` there"""
    sys.path.insert(0, pb2_dir)
    import appearances_pb2 as A

    catalog = json.load(open(os.path.join(pack_dir, "catalog-content.json")))
    dat_name = next(entry["file"] for entry in catalog if entry["type"] == "appearances")
    pack = A.Appearances()
    pack.ParseFromString(open(os.path.join(pack_dir, dat_name), "rb").read())
    server = A.Appearances()
    server.ParseFromString(open(server_dat, "rb").read())
    ids = set(ids)
    kept = [o for o in server.outfit if o.id not in ids]
    del server.outfit[:]
    server.outfit.extend(kept)
    server.outfit.extend(o for o in pack.outfit if o.id in ids)
    open(server_dat, "wb").write(server.SerializeToString())
