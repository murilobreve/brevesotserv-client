#!/usr/bin/env python3
"""A pixel editor for the agent that draws sprites (the owner, 2026-11-30:
"n teria como fazer algum tipo de software para vc conseguir editar ai?").

A sprite is a text file, <name>.pix: a palette (one letter a colour) and a
grid (one letter a pixel, "." empty). The grid is read and written whole, so
every pixel has an address (column x, row y, from 0 at the top left), and
every command saves the previous version (<name>.pix.history/), so a step is
undone and two versions are compared. After each step, `preview` draws one
picture with everything needed to judge it: the sprite large with a grid and
its coordinates, at its real size and twice it, in a room of the game beside
official things, beside an official reference, and what changed since the
last version.

    python3 pixel.py new mesa.pix --size 32                    empty
    python3 pixel.py new mesa.pix --from-item 2319 --colors 12  an official item's sprite, its colours as letters
    python3 pixel.py new mesa.pix --from-png desenho.png --colors 16
    python3 pixel.py show mesa.pix                             the grid with its coordinates
    python3 pixel.py palette mesa.pix                          the letters and their colours
    python3 pixel.py palette mesa.pix --set Y=ffd200 R=d6161e  add or change colours
    python3 pixel.py set mesa.pix R 10,4 11,4 12,5             pixels
    python3 pixel.py line mesa.pix K 3,2 20,2
    python3 pixel.py rect mesa.pix Y 4,4 12,9 [--fill]
    python3 pixel.py fill mesa.pix Y 8,8                       a flood fill of the region of one colour
    python3 pixel.py replace mesa.pix a=Y b=Y c=Z [--rect 0,0 31,18]   recolour letters (in a region)
    python3 pixel.py stamp mesa.pix 6,5 logo.txt               a block of letters ("." leaves the pixel)
    python3 pixel.py shift mesa.pix 1 0 | mirror mesa.pix h|v
    python3 pixel.py outline mesa.pix K                         an outline around the whole shape
    python3 pixel.py shade mesa.pix dc --from 3,2 --to 20,17 [--range 0.10 -0.12] [--noise 0.025]
                                                               a light gradient and grain on letters (new colours)
    python3 pixel.py undo mesa.pix | history mesa.pix
    python3 pixel.py lint mesa.pix                              what breaks Tibia's look
    python3 pixel.py preview mesa.pix out.png [--ref 2319] [--scene table]
    python3 pixel.py export mesa.pix mesa.png

The scene and the reference read the client's own sprites
(data/things/1525, tibia_sprites.py), with appearances_pb2.py made in a cache
folder the first time (needs grpcio-tools).
"""
import argparse
import glob
import os
import shutil
import subprocess
import sys
from collections import deque

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
CLIENT = os.path.normpath(os.path.join(HERE, "..", ".."))
THINGS = os.path.join(CLIENT, "data", "things", "1525")
LETTERS = "KABCDEFGHIJLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"

# rooms to see a 32x32 thing in: (ground item, [(dx, dy, item)] around the middle tile, drawn in order)
SCENES = {
    # the Truco tavern's card room: the red carpet, a chair on each side of the table
    "table": (2576, [(0, -1, 2360), (-1, 0, 2359), (0, 0, None), (1, 0, 2361), (0, 1, 2358)]),
    "floor": (410, [(0, 0, None)]),
}


# ------------------------------------------------------------------ the file

class Sprite:
    def __init__(self, palette, grid):
        self.palette = palette  # letter -> (r, g, b)
        self.grid = grid  # list of lists of letters

    @property
    def size(self):
        return len(self.grid[0]), len(self.grid)

    def copy(self):
        return Sprite(dict(self.palette), [row[:] for row in self.grid])

    def image(self):
        w, h = self.size
        a = np.zeros((h, w, 4), np.uint8)
        for y, row in enumerate(self.grid):
            for x, ch in enumerate(row):
                if ch != ".":
                    a[y, x, :3] = self.palette[ch]
                    a[y, x, 3] = 255
        return Image.fromarray(a, "RGBA")

    def get(self, x, y):
        w, h = self.size
        return self.grid[y][x] if 0 <= x < w and 0 <= y < h else "."

    def put(self, x, y, ch):
        w, h = self.size
        if 0 <= x < w and 0 <= y < h:
            if ch != "." and ch not in self.palette:
                sys.exit(f"the letter {ch} is not in the palette (pixel.py palette <file> --set {ch}=rrggbb)")
            self.grid[y][x] = ch


def load(path):
    palette, grid, part = {}, [], None
    for line in open(path, encoding="utf-8"):
        line = line.rstrip("\n")
        if line.startswith("# palette"):
            part = "palette"
        elif line.startswith("# grid"):
            part = "grid"
        elif not line.strip() or line.startswith("#"):
            continue
        elif part == "palette":
            letter, colour = line.split()[:2]
            palette[letter] = tuple(int(colour[i:i + 2], 16) for i in (0, 2, 4))
        elif part == "grid":
            grid.append(list(line))
    return Sprite(palette, grid)


def save(path, sprite, keep=True):
    if keep and os.path.exists(path):
        folder = path + ".history"
        os.makedirs(folder, exist_ok=True)
        n = len(glob.glob(os.path.join(folder, "*.pix")))
        shutil.copy(path, os.path.join(folder, "%04d.pix" % (n + 1)))
    used = {ch for row in sprite.grid for ch in row}
    with open(path, "w", encoding="utf-8") as f:
        f.write("# palette (letter, colour; '.' is empty)\n")
        for letter, rgb in sprite.palette.items():
            f.write("%s %02x%02x%02x%s\n" % (letter, *rgb, "" if letter in used else "  (unused)"))
        f.write("# grid (%dx%d)\n" % sprite.size)
        for row in sprite.grid:
            f.write("".join(row) + "\n")


def point(text):
    x, y = text.split(",")
    return int(x), int(y)


# ------------------------------------------------------------------ the client's sprites

_sprites = None


def official():
    global _sprites
    if _sprites is None:
        cache = os.path.join(os.path.expanduser("~"), ".cache", "pixel-pb2")
        if not os.path.exists(os.path.join(cache, "appearances_pb2.py")):
            os.makedirs(cache, exist_ok=True)
            subprocess.check_call([sys.executable, "-m", "grpc_tools.protoc", "-I", os.path.join(CLIENT, "src", "protobuf"),
                                   "--python_out=" + cache, "appearances.proto"])
        sys.path.insert(0, HERE)
        from tibia_sprites import TibiaSprites
        _sprites = TibiaSprites(THINGS, cache)
    return _sprites


def item_image(item_id, pattern=0):
    s = official()
    info = s.objects[item_id].frame_group[0].sprite_info
    return s.sprite(info.sprite_id[pattern % len(info.sprite_id)]).convert("RGBA")


def quantize(img, colors):
    """an image -> a sprite: its opaque colours reduced to `colors` letters (black first, as K)"""
    a = np.array(img.convert("RGBA"))
    h, w = a.shape[:2]
    opaque = a[..., 3] >= 128
    rgb = Image.fromarray(a[..., :3])
    q = rgb.quantize(colors=colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    pal = q.getpalette()[:colors * 3]
    idx = np.array(q)
    used = sorted(set(idx[opaque].tolist()), key=lambda i: sum(pal[i * 3:i * 3 + 3]))
    palette, names = {}, {}
    for n, i in enumerate(used):
        letter = LETTERS[n]
        names[i] = letter
        palette[letter] = tuple(pal[i * 3:i * 3 + 3])
    grid = [[names[idx[y, x]] if opaque[y, x] else "." for x in range(w)] for y in range(h)]
    return Sprite(palette, grid)


# ------------------------------------------------------------------ the picture to judge a step by

def zoomed(sprite, zoom=14, previous=None):
    """the sprite large on a checker, a grid, the coordinates every pixel; changed pixels ringed"""
    w, h = sprite.size
    pad = 22
    img = Image.new("RGBA", (pad + w * zoom + 2, pad + h * zoom + 2), (30, 30, 30, 255))
    d = ImageDraw.Draw(img)
    for y in range(h):
        for x in range(w):
            c = (64, 64, 64) if (x + y) % 2 else (80, 80, 80)
            d.rectangle([pad + x * zoom, pad + y * zoom, pad + (x + 1) * zoom - 1, pad + (y + 1) * zoom - 1], fill=c)
    img.alpha_composite(sprite.image().resize((w * zoom, h * zoom), Image.NEAREST), (pad, pad))
    for i in range(w + 1):
        strong = i % 4 == 0
        d.line([pad + i * zoom, pad, pad + i * zoom, pad + h * zoom], fill=(120, 120, 120) if strong else (50, 50, 50))
    for i in range(h + 1):
        strong = i % 4 == 0
        d.line([pad, pad + i * zoom, pad + w * zoom, pad + i * zoom], fill=(120, 120, 120) if strong else (50, 50, 50))
    for x in range(w):
        d.text((pad + x * zoom + 1, 2 + (x % 2) * 9), str(x), fill=(220, 220, 120) if x % 4 == 0 else (150, 150, 150))
    for y in range(h):
        d.text((1, pad + y * zoom + 1), str(y), fill=(220, 220, 120) if y % 4 == 0 else (150, 150, 150))
    if previous is not None and previous.size == sprite.size:
        for y in range(h):
            for x in range(w):
                if previous.grid[y][x] != sprite.grid[y][x]:
                    d.rectangle([pad + x * zoom, pad + y * zoom, pad + (x + 1) * zoom - 1, pad + (y + 1) * zoom - 1], outline=(0, 255, 255))
    return img


def scene(sprite_img, name):
    ground, things = SCENES[name]
    img = Image.new("RGBA", (96, 96), (0, 0, 0, 255))
    for ty in range(3):
        for tx in range(3):
            g = item_image(ground, tx % 2 + (ty % 2) * 2)
            img.alpha_composite(g, (tx * 32 + 32 - g.width, ty * 32 + 32 - g.height))
    for dx, dy, item in things:
        pic = sprite_img if item is None else item_image(item)
        img.alpha_composite(pic, ((1 + dx) * 32 + 32 - pic.width, (1 + dy) * 32 + 32 - pic.height))
    return img


def label(img, text):
    out = Image.new("RGBA", (max(img.width, 8 * len(text)), img.height + 14), (20, 20, 20, 255))
    out.alpha_composite(img, (0, 14))
    ImageDraw.Draw(out).text((2, 1), text, fill=(230, 230, 230))
    return out


def preview(path, out, ref=None, scene_name="floor"):
    sprite = load(path)
    history = sorted(glob.glob(path + ".history/*.pix"))
    previous = load(history[-1]) if history else None
    pic = sprite.image()
    parts = [label(zoomed(sprite, previous=previous), "%s (%dx%d, %d colours)%s" % (
        os.path.basename(path), *sprite.size, len({c for r in sprite.grid for c in r} - {"."}),
        "  cyan: changed since the last version" if previous else ""))]
    side = []
    side.append(label(pic, "1x"))
    side.append(label(pic.resize((pic.width * 2, pic.height * 2), Image.NEAREST), "2x"))
    try:
        room = scene(pic, scene_name)
        side.append(label(room.resize((room.width * 3, room.height * 3), Image.NEAREST), "in the game (3x)"))
        if ref is not None:
            other = scene(item_image(ref), scene_name)
            side.append(label(other.resize((other.width * 3, other.height * 3), Image.NEAREST), "official %d (3x)" % ref))
    except Exception as exc:  # no client sprites here: the rest still helps
        side.append(label(Image.new("RGBA", (200, 20), (20, 20, 20, 255)), "no scene: %s" % exc))
    if previous is not None:
        pp = previous.image()
        side.append(label(pp.resize((pp.width * 3, pp.height * 3), Image.NEAREST), "previous (3x)"))
    width = parts[0].width + 12 + max(p.width for p in side)
    height = max(parts[0].height, sum(p.height + 8 for p in side))
    sheet = Image.new("RGBA", (width, height), (20, 20, 20, 255))
    sheet.alpha_composite(parts[0], (0, 0))
    y = 0
    for p in side:
        sheet.alpha_composite(p, (parts[0].width + 12, y))
        y += p.height + 8
    sheet.save(out)
    print("preview:", out)


# ------------------------------------------------------------------ what breaks the look

def lint(sprite):
    w, h = sprite.size
    notes = []
    dark = {ch for ch, rgb in sprite.palette.items() if sum(rgb) < 120}
    filled = lambda x, y: sprite.get(x, y) != "."
    # the edge of the shape is a dark line (the official sprites' black outline)
    gaps = []
    for y in range(h):
        for x in range(w):
            if filled(x, y) and sprite.get(x, y) not in dark:
                if any(not filled(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    gaps.append((x, y))
    if gaps:
        notes.append("edge pixels that are not dark (outline gaps): %s" % " ".join("%d,%d" % p for p in gaps[:40]))
    # a pixel far from all four neighbours in brightness (noise; a step of a
    # shade ramp is close to one of them and is not counted)
    def bright(ch):
        r, g, b = sprite.palette[ch]
        return 0.3 * r + 0.59 * g + 0.11 * b
    lonely = []
    for y in range(h):
        for x in range(w):
            ch = sprite.get(x, y)
            if ch == "." or ch in dark:
                continue
            around = [sprite.get(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))]
            # (beside the outline a lit or a shaded pixel is the official look, not noise)
            if all(a != "." and a not in dark for a in around) and all(abs(bright(a) - bright(ch)) > 45 for a in around):
                lonely.append((x, y))
    if lonely:
        notes.append("lonely pixels (unlike their 4 neighbours): %s" % " ".join("%d,%d" % p for p in lonely[:40]))
    # (no limit on colours: the official small table has some 240, its grain;
    # few flat colours read as a lower resolution, see `shade`)
    # light from the top left: the upper left half is brighter than the lower right
    img = np.array(sprite.image()).astype(float)
    lum = (0.3 * img[..., 0] + 0.59 * img[..., 1] + 0.11 * img[..., 2])
    mask = img[..., 3] > 0
    ys, xs = np.nonzero(mask)
    if len(xs):
        cx, cy = xs.mean(), ys.mean()
        upper = mask & ((np.arange(w)[None, :] - cx) + (np.arange(h)[:, None] - cy) < 0)
        lower = mask & ~upper
        if upper.any() and lower.any() and lum[upper].mean() < lum[lower].mean():
            notes.append("the lower right is brighter than the upper left: Tibia's light comes from the top left")
    return notes or ["nothing to say"]


# ------------------------------------------------------------------ commands

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("new"); p.add_argument("file"); p.add_argument("--size", type=int, default=32)
    p.add_argument("--from-item", type=int); p.add_argument("--from-png"); p.add_argument("--colors", type=int, default=12)
    p = sub.add_parser("show"); p.add_argument("file")
    p = sub.add_parser("palette"); p.add_argument("file"); p.add_argument("--set", nargs="*", default=[])
    p = sub.add_parser("set"); p.add_argument("file"); p.add_argument("letter"); p.add_argument("points", nargs="+")
    p = sub.add_parser("line"); p.add_argument("file"); p.add_argument("letter"); p.add_argument("a"); p.add_argument("b")
    p = sub.add_parser("rect"); p.add_argument("file"); p.add_argument("letter"); p.add_argument("a"); p.add_argument("b"); p.add_argument("--fill", action="store_true")
    p = sub.add_parser("fill"); p.add_argument("file"); p.add_argument("letter"); p.add_argument("at")
    p = sub.add_parser("replace"); p.add_argument("file"); p.add_argument("pairs", nargs="+"); p.add_argument("--rect", nargs=2)
    p = sub.add_parser("stamp"); p.add_argument("file"); p.add_argument("at"); p.add_argument("block")
    p = sub.add_parser("shift"); p.add_argument("file"); p.add_argument("dx", type=int); p.add_argument("dy", type=int)
    p = sub.add_parser("mirror"); p.add_argument("file"); p.add_argument("axis", choices=["h", "v"])
    p = sub.add_parser("outline"); p.add_argument("file"); p.add_argument("letter")
    p = sub.add_parser("shade"); p.add_argument("file"); p.add_argument("letters")
    p.add_argument("--from", dest="start", default="0,0"); p.add_argument("--to", dest="end", default="31,31")
    p.add_argument("--range", nargs=2, type=float, default=[0.10, -0.12]); p.add_argument("--noise", type=float, default=0.025)
    p.add_argument("--steps", type=int, default=7)
    p = sub.add_parser("undo"); p.add_argument("file")
    p = sub.add_parser("history"); p.add_argument("file")
    p = sub.add_parser("lint"); p.add_argument("file")
    p = sub.add_parser("preview"); p.add_argument("file"); p.add_argument("out"); p.add_argument("--ref", type=int); p.add_argument("--scene", default="floor", choices=sorted(SCENES))
    p = sub.add_parser("export"); p.add_argument("file"); p.add_argument("out")
    a = ap.parse_args()

    if a.cmd == "new":
        if a.from_item:
            sprite = quantize(item_image(a.from_item), a.colors)
        elif a.from_png:
            sprite = quantize(Image.open(a.from_png), a.colors)
        else:
            sprite = Sprite({"K": (0, 0, 0)}, [["."] * a.size for _ in range(a.size)])
        save(a.file, sprite, keep=False)
        print("new", a.file, "%dx%d" % sprite.size, len(sprite.palette), "colours")
        return
    if a.cmd == "history":
        for f in sorted(glob.glob(a.file + ".history/*.pix")):
            print(os.path.basename(f))
        return
    if a.cmd == "undo":
        history = sorted(glob.glob(a.file + ".history/*.pix"))
        if not history:
            sys.exit("nothing to undo")
        shutil.copy(history[-1], a.file)
        os.remove(history[-1])
        print("back to", os.path.basename(history[-1]))
        return
    sprite = load(a.file)
    w, h = sprite.size
    if a.cmd == "show":
        print("    " + "".join(str(x // 10) if x % 10 == 0 else " " for x in range(w)))
        print("    " + "".join(str(x % 10) for x in range(w)))
        for y, row in enumerate(sprite.grid):
            print("%3d " % y + "".join(row))
        return
    if a.cmd == "palette":
        for item in a.set:
            letter, colour = item.split("=")
            sprite.palette[letter] = tuple(int(colour[i:i + 2], 16) for i in (0, 2, 4))
        if a.set:
            save(a.file, sprite)
        used = {c for r in sprite.grid for c in r}
        for letter, rgb in sprite.palette.items():
            count = sum(r.count(letter) for r in sprite.grid)
            print("%s %02x%02x%02x  %4d px%s" % (letter, *rgb, count, "" if letter in used else "  unused"))
        return
    if a.cmd == "lint":
        for note in lint(sprite):
            print("-", note)
        return
    if a.cmd == "preview":
        preview(a.file, a.out, a.ref, a.scene)
        return
    if a.cmd == "export":
        sprite.image().save(a.out)
        print("exported", a.out)
        return

    before = sprite.copy()
    if a.cmd == "set":
        for p in a.points:
            sprite.put(*point(p), a.letter)
    elif a.cmd == "line":
        (x0, y0), (x1, y1) = point(a.a), point(a.b)
        n = max(abs(x1 - x0), abs(y1 - y0), 1)
        for i in range(n + 1):
            sprite.put(round(x0 + (x1 - x0) * i / n), round(y0 + (y1 - y0) * i / n), a.letter)
    elif a.cmd == "rect":
        (x0, y0), (x1, y1) = point(a.a), point(a.b)
        for y in range(min(y0, y1), max(y0, y1) + 1):
            for x in range(min(x0, x1), max(x0, x1) + 1):
                if a.fill or x in (x0, x1) or y in (y0, y1):
                    sprite.put(x, y, a.letter)
    elif a.cmd == "fill":
        x0, y0 = point(a.at)
        target = sprite.get(x0, y0)
        queue, seen = deque([(x0, y0)]), {(x0, y0)}
        while queue:
            x, y = queue.popleft()
            sprite.put(x, y, a.letter)
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (x + dx, y + dy)
                if n not in seen and 0 <= n[0] < w and 0 <= n[1] < h and before.get(*n) == target:
                    seen.add(n)
                    queue.append(n)
    elif a.cmd == "replace":
        mapping = dict(pair.split("=") for pair in a.pairs)
        (x0, y0), (x1, y1) = (point(a.rect[0]), point(a.rect[1])) if a.rect else ((0, 0), (w - 1, h - 1))
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                if before.get(x, y) in mapping:
                    sprite.put(x, y, mapping[before.get(x, y)])
    elif a.cmd == "stamp":
        x0, y0 = point(a.at)
        lines = open(a.block).read().splitlines() if os.path.exists(a.block) else a.block.split("/")
        for j, line in enumerate(lines):
            for i, ch in enumerate(line):
                if ch not in ". ":
                    sprite.put(x0 + i, y0 + j, ch)
    elif a.cmd == "shift":
        sprite.grid = [[before.get(x - a.dx, y - a.dy) for x in range(w)] for y in range(h)]
    elif a.cmd == "mirror":
        sprite.grid = [row[::-1] for row in before.grid] if a.axis == "h" else [row[:] for row in before.grid[::-1]]
    elif a.cmd == "shade":
        # the official sprites are not flat: a light gradient across a surface and
        # a little grain on each pixel (the small table has some 240 colours, a
        # flat fill of 6 reads as a lower resolution). Each pixel of `letters`
        # gets its colour lighter or darker along --from -> --to (--range: the
        # change at each end) plus a grain that is the same for the same pixel;
        # the results are rounded to --steps levels and become new letters.
        (x0, y0), (x1, y1) = point(a.start), point(a.end)
        dx, dy = x1 - x0, y1 - y0
        length = max(1e-6, dx * dx + dy * dy)
        made = {}
        free = [ch for ch in LETTERS if ch not in sprite.palette]
        for y in range(h):
            for x in range(w):
                ch = before.get(x, y)
                if ch not in a.letters:
                    continue
                t = min(1.0, max(0.0, ((x - x0) * dx + (y - y0) * dy) / length))
                grain = (((x * 73856093) ^ (y * 19349663)) % 1000 / 1000.0 - 0.5) * 2 * a.noise
                amount = a.range[0] + (a.range[1] - a.range[0]) * t + grain
                amount = round(amount * a.steps / 0.3) * 0.3 / a.steps
                base = sprite.palette[ch]
                if amount >= 0:
                    rgb = tuple(int(round(c + (255 - c) * amount)) for c in base)
                else:
                    rgb = tuple(int(round(c * (1 + amount))) for c in base)
                if rgb == base:
                    continue
                key = (ch, rgb)
                if key not in made:
                    same = [l for l, v in sprite.palette.items() if v == rgb]
                    if same:
                        made[key] = same[0]
                    else:
                        if not free:
                            sys.exit("no letters left for new colours")
                        made[key] = free.pop(0)
                        sprite.palette[made[key]] = rgb
                sprite.grid[y][x] = made[key]
        print("shade: %d new colours" % len(set(made.values())))
    elif a.cmd == "outline":
        for y in range(h):
            for x in range(w):
                if before.get(x, y) == "." and any(before.get(x + dx, y + dy) != "." for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    sprite.put(x, y, a.letter)
    save(a.file, sprite)
    changed = sum(1 for y in range(h) for x in range(w) if before.grid[y][x] != sprite.grid[y][x])
    print("%s: %d pixels changed" % (a.cmd, changed))


if __name__ == "__main__":
    main()
