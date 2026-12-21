"""Paper doll: a weapon facing east held up from the fist, with the fist over its grip.

The weapon pictures of 2026-12-21 lay a weapon flat over the doll's feet facing
east, with a squared tip, and no hand is seen on the grip facing east or south
(the owner: "ta meio fora da mao a weapon"). Facing north the same weapon is
whole and upright. This makes the east pictures from the north one: its grip
goes to the east wrist of each pose (tibia-body.json: standing, the eight
steps, on foot and on a mount) and its rows lean forward as they go up, as far
as WANT, less where the frame's edge would cut the tip. A weapon with a head
(an axe, a hammer, a mace) is turned about the wrist instead. A small fist in the
doll's skin is then drawn on the wrist, east and south.

Only the weapons held by a low grip are touched: `behind = { 0, 3 }` in
equipment_layers.lua and the north picture's lower end at the wrist. Bows,
crossbows, claws and fists keep their own pose. North and west stay as they are.

    python3 tools/spriter/paperdoll_held_east.py <things dir> <dir with appearances_pb2.py> [--write] [--prune]

Without --write it only reports. The new pictures go in new sheets; --prune
also removes the doll sheets nothing uses any more. Needs Pillow, numpy and protobuf.
"""
import hashlib
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from pack_outfits import PREFIX, PackWriter, sheet_bytes  # noqa: E402
from paperdoll_hidden_ways import LAYERS  # noqa: E402
from tibia_sprites import TibiaSprites  # noqa: E402

NORTH, EAST, SOUTH = 0, 1, 2
WANT = .55  # columns forward for each row up
TURN = 32  # degrees forward for a weapon with a head: leaning its rows would bend the head out of shape
BROAD = 11, 4, 10  # a head is broad with 4 rows of 11 px or more, over 10 rows above the wrist (a guard is nearer)
HEADED = re.compile(r"mace|club|hammer|maul|cudgel|truncheon|klubba|sceptre|morning star|flail", re.I)
AIMED = re.compile(r"bow|arbalest|bolter|spitter|devileye|ironworker", re.I)  # crossbows: aimed, not raised
SQUARED = {"magic sword": .5}  # rows down for each column forward: the guard squared to the leaning blade
FIST = (".##.", "#ab#", "#bc#", ".##.")
SKIN = {"#": (0, 0, 0), "a": (232, 184, 136), "b": (204, 148, 100), "c": (156, 104, 64)}


class Writer(PackWriter):
    """PackWriter with its sheets compressed side by side"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.pool, self.sheets = ThreadPoolExecutor(min(4, os.cpu_count() or 1)), []

    def _flush(self):
        if self.pending:
            first = self.next_id + self.count - len(self.pending)
            self.sheets.append((first, len(self.pending), self.pool.submit(sheet_bytes, self.pending)))
            self.pending = []

    def finish(self):
        """the sheets on disk and in the catalog"""
        self._flush()
        for first, count, job in self.sheets:
            data = job.result()
            name = PREFIX + hashlib.sha256(data).hexdigest()[:16] + ".bmp.lzma"
            open(os.path.join(self.pack_dir, name), "wb").write(data)
            self.catalog.append({"type": "sprite", "file": name, "spritetype": 3, "firstspriteid": first,
                                 "lastspriteid": first + count - 1, "area": 64})
        self.sheets = []


def wrists():
    """(way, moving, phase, on a mount) -> where the weapon's wrist is"""
    frames = json.load(open(os.path.join(HERE, "tibia-body.json")))["frames"]
    return {tuple(f["frame"]): np.array(f["joints"]["r_wrist"]) for f in frames}


def held_low(north, wrist):
    """whether a north picture is a weapon held by its lower end"""
    ys = np.nonzero(north[..., 3])[0]
    return len(ys) > 5 and wrist[1] - 3 < ys.max() < wrist[1] + 8


def lean(north, at, to):
    """the north picture with its wrist `at` moved to `to`, leaning forward"""
    ys, xs = np.nonzero(north[..., 3])
    up = ys < at[1] - 4
    slope = np.median((xs[up] + .5 - at[0]) / (at[1] - ys[up])) if up.any() else 0
    k = float(np.clip(WANT - slope, 0, .8))
    left, top = int(round(to[0] - at[0])), int(round(to[1] - at[1]))
    while True:
        x = xs + left + np.floor((at[1] - ys) * k + .5).astype(int)
        if x.max() <= 63 or k <= -.3:
            break
        k -= .05
    y = ys + top
    out = np.zeros_like(north)
    fits = (x >= 0) & (x < 64) & (y >= 0) & (y < 64)
    out[y[fits], x[fits]] = north[ys[fits], xs[fits]]
    return out, int((~fits).sum())


def headed(north, at, name):
    """whether a weapon is a head on a handle"""
    width, rows, above = BROAD
    broad = ((north[:max(0, int(at[1]) - above), :, 3] > 0).sum(axis=1) >= width).sum() >= rows
    return broad or bool(HEADED.search(name))


def turn(north, at, to):
    """the north picture turned forward about its wrist, which goes to `to`, its outline drawn anew"""
    ys, xs = np.nonzero(north[..., 3])
    up = ys < at[1] - 4
    own = np.degrees(np.arctan(np.median((xs[up] + .5 - at[0]) / (at[1] - ys[up]))))
    degrees = float(np.clip(TURN - own, 20, 45))
    while True:
        cos, sin = np.cos(np.radians(degrees)), np.sin(np.radians(degrees))
        reach = to[0] + cos * (xs + .5 - at[0]) - sin * (ys + .5 - at[1])
        if reach.max() < 63.5 or degrees <= 0:
            break
        degrees -= 2
    yy, xx = np.mgrid[0:64, 0:64]
    dx, dy = xx + .5 - to[0], yy + .5 - to[1]
    sx, sy = np.floor(at[0] + cos * dx + sin * dy).astype(int), np.floor(at[1] - sin * dx + cos * dy).astype(int)
    fits = (sx >= 0) & (sx < 64) & (sy >= 0) & (sy < 64)
    turned = np.zeros_like(north)
    turned[fits] = north[sy[fits], sx[fits]]
    ink = (turned[..., 3] > 0) & (turned[..., :3].max(axis=-1) < 24)
    core = (turned[..., 3] > 0) & ~ink
    pad = np.pad(core, 1).astype(int)
    around = pad[:-2, 1:-1] + pad[2:, 1:-1] + pad[1:-1, :-2] + pad[1:-1, 2:]
    out = np.zeros_like(north)
    out[(around > 0) & ~core] = (0, 0, 0, 255)
    out[core] = turned[core]
    return out, int((reach >= 64).sum())


def squared(north, at, to, tilt):
    """lean() with the guard stepping down as it goes forward, so that it crosses the blade (the owner,
    2026-12-21, of the magic sword: its gold guard lay flat and was lost on golden armour)"""
    wide = (north[..., 3] > 0).sum(axis=1)
    rows = [y for y in range(int(at[1]) - 9, int(at[1]) + 2) if wide[y] >= 8]
    if not rows:
        return lean(north, at, to)
    first, last = min(rows) - 1, max(rows) + 1
    middle = np.nonzero(north[first - 4:first, :, 3])[1].mean()
    stem = slice(int(round(middle)) - 1, int(round(middle)) + 2)
    rest = north.copy()
    rest[first:last + 1] = 0
    rest[first:last + 1, stem] = north[first:last + 1, stem]
    out, lost = lean(rest, at, to)
    left = int(round(to[0] - at[0])) + int(np.floor((at[1] - (first + last) / 2) * WANT + .5))
    top = int(round(to[1] - at[1]))
    for y, x in zip(*np.nonzero(north[first:last + 1, :, 3])):
        row, column = y + first + top + int(np.floor((x - middle) * tilt + .5)), x + left
        if 0 <= row < 64 and 0 <= column < 64:
            out[row, column] = north[y + first, x]
        else:
            lost += 1
    return out, lost


def fist(picture, wrist):
    out = picture.copy()
    left, top = int(np.floor(wrist[0])) - 2, int(np.floor(wrist[1])) - 2
    for j, row in enumerate(FIST):
        for i, ch in enumerate(row):
            if ch != "." and 0 <= top + j < 64 and 0 <= left + i < 64:
                out[top + j, left + i] = (*SKIN[ch], 255)
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 2:
        sys.exit(__doc__)
    things, pb2 = args
    write = "--write" in sys.argv
    sprites, joints = TibiaSprites(things, pb2), wrists()
    looks = {int(m.group(1)): m.group(2) for line in open(LAYERS, encoding="utf-8", errors="replace")
             for m in [re.search(r'look = (\d+), name = "([^"]*)", priority = 6, behind = \{ 0, 3 \}', line)]
             if m and not AIMED.search(m.group(2))}
    writer = Writer(things, pb2, keep_sheets=True) if write else None
    target = {o.id: o for o in writer.things.outfit} if write else sprites.outfits
    at, done, cut, new = joints[(NORTH, False, 0, False)], 0, [], set()
    for look, name in looks.items():
        north = sprites.outfit_frame(look, NORTH, addon=1)
        north = None if north is None else np.asarray(north).copy()
        if north is None or not held_low(north, at):
            continue
        done += 1
        for group in target[look].frame_group:
            info, moving = group.sprite_info, group.fixed_frame_group == 1
            pw, ph, pd, n = (max(1, v) for v in (info.pattern_width, info.pattern_height, info.pattern_depth, info.layers))
            phases = max(1, len(info.animation.sprite_phase)) if info.HasField("animation") else 1
            for phase in range(phases):
                for z in range(pd):
                    for way in (EAST, SOUTH):
                        wrist = joints[(way, moving, phase % 8 if moving else 0, bool(z))]
                        if way == EAST:
                            picture, lost = (
                                squared(north, at, wrist, SQUARED[name]) if name in SQUARED
                                else turn(north, at, wrist) if headed(north, at, name) else lean(north, at, wrist))
                            if lost:
                                cut.append((lost, look))
                        else:
                            frame = sprites.outfit_frame(look, way, phase=phase, addon=1, mounted=bool(z), moving=moving)
                            picture = np.asarray(frame)
                            if not picture[..., 3].any():
                                continue
                        picture = Image.fromarray(fist(picture, wrist))
                        new.add(picture.tobytes())
                        if write:
                            info.sprite_id[(((phase * pd + z) * ph + 1) * pw + way) * n] = writer.sprite_id(picture)
    print("weapons: %d of %d | pictures: %d | weapons with pixels off the frame: %d (most %s)" % (
        done, len(looks), len(new), len({look for _, look in cut}), max(cut, default=(0, 0))))
    if write:
        writer.finish()
    if write and "--prune" in sys.argv:
        used = np.array(sorted({i for kind in (writer.things.outfit, writer.things.object, writer.things.effect, writer.things.missile)
                                for thing in kind for group in thing.frame_group for i in group.sprite_info.sprite_id}))
        dropped = 0
        for entry in [e for e in writer.catalog if e["type"] == "sprite" and e["file"].startswith(PREFIX)]:
            place = np.searchsorted(used, entry["firstspriteid"])
            if place == len(used) or used[place] > entry["lastspriteid"]:
                writer.catalog.remove(entry)
                if not any(e.get("file") == entry["file"] for e in writer.catalog):
                    os.remove(os.path.join(things, entry["file"]))
                dropped += 1
        print("sheets nothing uses, removed:", dropped)
    if write:
        writer.close()


if __name__ == "__main__":
    main()
