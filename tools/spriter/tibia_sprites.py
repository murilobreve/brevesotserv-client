# The client's own sprites, for the sprite tools: the pictures of an outfit
# (a creature, a mount) or of an item, read from data/things/<version>.
#   sprites = TibiaSprites("<client>/data/things/1525", "<dir with appearances_pb2.py>")
#   sprites.outfit_frames(looktype) -> { "directions": [[frame, ...] x4], "phases", "layers", "pattern" }
#   sprites.outfit_frame(looktype, direction, phase, addon, mounted, layer, moving) -> one 64 x 64 picture
#   ride(mount frame, rider frame, mount shift) -> the two as the client draws them
# appearances_pb2.py comes from src/protobuf/appearances.proto:
#   python -m grpc_tools.protoc -I <client>/src/protobuf --python_out=<dir> appearances.proto
import json
import lzma
import os
import sys
from io import BytesIO

from PIL import Image

SIZES = {0: (32, 32), 1: (32, 64), 2: (64, 32), 3: (64, 64)}


class TibiaSprites:
    def __init__(self, things_dir, pb2_dir):
        sys.path.insert(0, pb2_dir)
        import appearances_pb2

        self.dir = things_dir
        catalog = json.load(open(os.path.join(things_dir, "catalog-content.json")))
        self.sheets = sorted((entry["firstspriteid"], entry["lastspriteid"], entry["spritetype"], entry["file"]) for entry in catalog if entry["type"] == "sprite")
        self.appearances = appearances_pb2.Appearances()
        dat = next(entry["file"] for entry in catalog if entry["type"] == "appearances")
        self.appearances.ParseFromString(open(os.path.join(things_dir, dat), "rb").read())
        self.outfits = {thing.id: thing for thing in self.appearances.outfit}
        self.objects = {thing.id: thing for thing in self.appearances.object}
        self.sheet_cache = {}

    def _load(self, name):
        data = open(os.path.join(self.dir, name), "rb").read()
        at = 0
        while data[at] == 0:
            at += 1
        at += 5
        while data[at] & 0x80:
            at += 1
        at += 1
        header = data[at:at + 5] + b"\xff" * 8
        raw = lzma.LZMADecompressor(format=lzma.FORMAT_ALONE).decompress(header + data[at + 13:])
        return Image.open(BytesIO(raw)).convert("RGBA")

    def sprite(self, sprite_id):
        low, high = 0, len(self.sheets) - 1
        while low <= high:
            mid = (low + high) // 2
            first, last, kind, name = self.sheets[mid]
            if sprite_id < first:
                high = mid - 1
            elif sprite_id > last:
                low = mid + 1
            else:
                if name not in self.sheet_cache:
                    if len(self.sheet_cache) > 300:
                        self.sheet_cache.clear()
                    self.sheet_cache[name] = self._load(name)
                sheet = self.sheet_cache[name]
                width, height = SIZES[kind]
                index = sprite_id - first
                columns = sheet.width // width
                left, top = (index % columns) * width, (index // columns) * height
                image = sheet.crop((left, top, left + width, top + height))
                pixels = image.load()
                for y in range(height):
                    for x in range(width):
                        r, g, b, a = pixels[x, y]
                        if (r, g, b) == (255, 0, 255):
                            pixels[x, y] = (0, 0, 0, 0)
                return image
        return None

    def shift(self, looktype):
        """how far up and left the client draws an outfit from its tile"""
        flags = self.outfits[looktype].flags
        return (flags.shift.x, flags.shift.y) if flags.HasField("shift") else (0, 0)

    def outfit_frames(self, looktype, moving=True, mounted=False):
        """the base layer of an outfit: its walking (or standing) frames, a list per direction N, E, S, W;
        mounted: the pictures of the outfit sitting on a mount (its z pattern 1)"""
        thing = self.outfits.get(looktype)
        if thing is None:
            return None
        groups = list(thing.frame_group)
        group = next((g for g in groups if g.fixed_frame_group == (1 if moving else 0)), groups[-1 if moving else 0])
        info = group.sprite_info
        pw, ph, pd, layers = max(1, info.pattern_width), max(1, info.pattern_height), max(1, info.pattern_depth), max(1, info.layers)
        phases = max(1, len(info.animation.sprite_phase)) if info.HasField("animation") else 1
        directions = []
        for x in range(min(4, pw)):
            frames = []
            for phase in range(phases):
                index = (((phase * pd + (1 if mounted and pd > 1 else 0)) * ph + 0) * pw + x) * layers
                frames.append(self.sprite(info.sprite_id[index]) if index < len(info.sprite_id) else None)
            directions.append(frames)
        return {"directions": directions, "phases": phases, "layers": layers, "pattern": (pw, ph, pd)}


    def outfit_frame(self, looktype, direction, phase=0, addon=0, mounted=False, layer=0, moving=False):
        """one picture of an outfit: direction 0..3 (N, E, S, W), addon 0 (the outfit) 1 or 2, layer 0 (the
        picture) or 1 (the mask of its four colours: yellow head, red body, green legs, blue feet)"""
        thing = self.outfits.get(looktype)
        if thing is None:
            return None
        groups = list(thing.frame_group)
        group = next((g for g in groups if g.fixed_frame_group == (1 if moving else 0)), groups[-1 if moving else 0])
        info = group.sprite_info
        pw, ph, pd, layers = max(1, info.pattern_width), max(1, info.pattern_height), max(1, info.pattern_depth), max(1, info.layers)
        phases = max(1, len(info.animation.sprite_phase)) if info.HasField("animation") else 1
        if addon >= ph or layer >= layers or direction >= pw:
            return None
        z = 1 if mounted and pd > 1 else 0
        index = ((((phase % phases) * pd + z) * ph + addon) * pw + direction) * layers + layer
        image = self.sprite(info.sprite_id[index]) if index < len(info.sprite_id) else None
        if image is None:
            return None
        frame = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        frame.alpha_composite(image, (64 - image.width, 64 - image.height))
        return frame


def ride(mount, rider, mount_shift=(0, 0), front=None, seated=None):
    """a rider on a mount as the client draws them: the mount, moved up and left by its own shift, the rider
    over it, then the mount's front layer (our cars' y pattern 1) over the rider. seated: as the client draws
    a rider of a mount with a front layer (true when a front is given): from the top of the front layer down,
    nothing of him shows past the mount's right side or under it"""
    pad = 16
    if seated is None:
        seated = front is not None
    out = Image.new("RGBA", (64 + pad, 64 + pad), (0, 0, 0, 0))
    place = (pad - mount_shift[0] + 64 - mount.width, pad - mount_shift[1] + 64 - mount.height)
    out.alpha_composite(mount.convert("RGBA"), place)
    man = Image.new("RGBA", out.size, (0, 0, 0, 0))
    man.alpha_composite(rider.convert("RGBA"), (pad + 64 - rider.width, pad + 64 - rider.height))
    box, cover = mount.getbbox(), front.getbbox() if front is not None else None
    if seated and box and cover:
        top = place[1] + cover[1]
        right, bottom = place[0] + box[2], place[1] + box[3]
        pixels = man.load()
        for y in range(top, man.height):
            for x in range(man.width):
                if x >= right or y >= bottom:
                    pixels[x, y] = (0, 0, 0, 0)
    out.alpha_composite(man)
    if front is not None:
        out.alpha_composite(front.convert("RGBA"), (pad - mount_shift[0], pad - mount_shift[1]))
    return out
