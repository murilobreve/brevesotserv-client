"""The football event's stadium: the pitch, the goals, the painted walls and the crowd, as pictures for build_props.py.

    python3 tools/football/build_pitch.py --pb2 <dir> --crowd <folder of sheets> [--show out.png]

writes tools/custom-assets/art/props/pitch/*.png. The owner, 2026-12-23: "pensa em como fazer umas sprites pro campo...
que pareçam um time de futebol brasileiro". Each picture is laid over the map as one item whose pattern follows the
position (build_props.py, `pattern`), so a line is 3 pixels wide and a circle is round whatever the tiles.

- the grass is the official grass (106), its light and dark kept and its colours ours: two greens in stripes, earth where
  it is trodden (the goals' mouths, the middle, the touchline);
- the goals and walls are drawn here in the game's own projection: what is h pixels high moves h up and h left;
- the crowd is painted by an image model (tools/spriter/sheet_prompts/football_crowd.txt; `--crowd` reads the sheets n1, n2, s1, w1 and
  their second frames n1b...), with MAGENTA for a team's first colour and CYAN for its second: KITS turns them into each
  kit's, so the stands wear the colours of who plays.
"""
import argparse
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "spriter"))
OUT = os.path.join(HERE, "..", "custom-assets", "art", "props", "pitch")
CROWD = os.path.join(OUT, "crowd")

T = 32
W, H = 27, 15  # the pitch, in tiles (the server's MinigameMap.pitch)
LEFT, TOP, COLS, ROWS = 3, 1, 33, 17  # the ground's picture: so many tiles around it
GOAL = (160, 320)  # the goal's mouth, in pixels down the pitch
HIGH = 27  # the goal's height

# first and second colour of each kit (scripts/minigames/21_football_kits.lua, the same order)
KITS = [
    ("brasil", (255, 214, 36), (24, 146, 66)),
    ("alemanha", (240, 240, 240), (44, 44, 50)),
    ("argentina", (122, 196, 246), (244, 244, 244)),
    ("portugal", (196, 32, 42), (22, 122, 62)),
    ("verdao", (24, 134, 70), (244, 244, 244)),
    ("timao", (240, 240, 240), (44, 44, 50)),
    ("mengao", (212, 28, 32), (40, 38, 42)),
    ("tricolor", (240, 240, 240), (208, 30, 36)),
    ("vascao", (52, 52, 60), (244, 244, 244)),
    ("gremio", (52, 146, 220), (44, 44, 50)),
    ("colorado", (222, 28, 36), (244, 244, 244)),
    ("galo", (52, 52, 60), (244, 244, 244)),
]

ADS = [
    ("MYTHOS", (24, 40, 92), (255, 214, 60)),
    ("BOTECO DO TROLL", (250, 206, 40), (170, 20, 24)),
    ("PADARIA DO ORC", (236, 236, 230), (24, 104, 52)),
    ("DEMON GÁS", (176, 24, 24), (250, 240, 220)),
    ("TRUCO 24H", (22, 96, 56), (250, 230, 90)),
    ("ÁGUA DE COCO", (120, 200, 236), (16, 60, 110)),
    ("BORRACHARIA CYCLOPS", (32, 32, 36), (250, 140, 30)),
    ("REI DA PICANHA", (240, 240, 236), (180, 30, 30)),
]


def noise(rng, h, w, size):
    """soft noise of blobs about `size` pixels wide, 0 to 1"""
    small = rng.random((h // size + 3, w // size + 3)).astype(np.float32)
    big = np.array(Image.fromarray(small).resize(((small.shape[1]) * size, (small.shape[0]) * size), Image.BICUBIC))
    return big[size : size + h, size : size + w]


def texture(sprites, thing, columns, rows):
    """an official ground's picture, its pattern whole, repeated"""
    info = sprites.objects[thing].frame_group[0].sprite_info
    pw, ph = info.pattern_width, info.pattern_height
    out = Image.new("RGB", (columns * T, rows * T))
    for y in range(rows):
        for x in range(columns):
            out.paste(sprites.sprite(info.sprite_id[(y % ph) * pw + x % pw]).convert("RGB"), (x * T, y * T))
    return np.asarray(out).astype(np.float32)


def light_of(picture):
    grey = picture.mean(axis=2)
    return (grey - grey.mean()) / (grey.std() + 1e-6)


def shades(level, tones):
    """`level` (0 to 1) turned into the few tones of a palette, as pixel art has them"""
    index = np.clip((level * len(tones)).astype(int), 0, len(tones) - 1)
    return np.array(tones, np.float32)[index]


def ground(sprites):
    rng = np.random.default_rng(11)
    w, h = COLS * T, ROWS * T
    grain = light_of(texture(sprites, 106, COLS, ROWS))
    earth = light_of(texture(sprites, 351, COLS, ROWS))
    yy, xx = np.mgrid[0:h, 0:w]
    px, py = xx - LEFT * T, yy - TOP * T  # from the pitch's own corner
    inside = (px >= 0) & (px < W * T) & (py >= 0) & (py < H * T)
    level = 0.5 + grain * 0.17
    bright = [(66, 122, 38), (78, 138, 44), (92, 152, 50), (106, 166, 58), (122, 180, 68)]
    dark = [(48, 100, 34), (58, 114, 38), (68, 126, 42), (80, 138, 48), (94, 150, 56)]
    out_ = [(44, 88, 34), (52, 98, 36), (60, 108, 40), (70, 118, 44), (82, 128, 50)]
    stripe = ((px // (3 * T)) % 2 == 0)
    image = np.where(stripe[..., None], shades(level, bright), shades(level, dark))
    image = np.where(inside[..., None], image, shades(level, out_))

    # the trodden earth: how worn each pixel is, broken by noise into tufts
    def spot(cx, cy, rx, ry):
        return np.exp(-(((px - cx) / rx) ** 2 + ((py - cy) / ry) ** 2))

    mid = (GOAL[0] + GOAL[1]) / 2
    worn = np.zeros((h, w), np.float32)
    for goal in (26, W * T - 26):
        worn = np.maximum(worn, 1.02 * spot(goal, mid, 44, 70))
    for x in (208, W * T - 208):
        worn = np.maximum(worn, 0.62 * spot(x, mid, 26, 20))
    worn = np.maximum(worn, 0.66 * spot(W * T / 2, mid, 40, 32))
    worn = np.maximum(worn, 0.55 * spot(W * T * 0.3, H * T + 6, 210, 13))
    worn = np.maximum(worn, 0.55 * spot(W * T * 0.72, -6, 210, 13))
    broken = noise(rng, h, w, 9) * 0.6 + noise(rng, h, w, 3) * 0.4
    clay = [(112, 74, 40), (128, 86, 46), (146, 100, 54), (162, 114, 64), (178, 130, 76)]
    bare = worn > broken * 0.95 + 0.12
    thin = (worn > broken * 0.85 + 0.02) & ~bare  # a yellowed edge between grass and earth
    image = np.where(thin[..., None], shades(level, [(104, 116, 42), (120, 130, 48), (136, 144, 54), (150, 154, 62), (164, 164, 72)]), image)
    image = np.where(bare[..., None], shades(0.5 + earth * 0.2, clay), image)

    # the chalk: every line 3 pixels wide
    chalk = Image.new("L", (w, h))
    d = ImageDraw.Draw(chalk)

    def at(x, y):
        return x + LEFT * T, y + TOP * T

    def box(x0, y0, x1, y1):
        d.rectangle((*at(x0, y0), *at(x1, y1)), outline=255, width=3)

    def ring(cx, cy, r, start=0, end=360):
        x, y = at(cx, cy)
        d.arc((x - r, y - r, x + r, y + r), start, end, fill=255, width=3)

    def dot(cx, cy, r):
        x, y = at(cx, cy)
        d.ellipse((x - r, y - r, x + r, y + r), fill=255)

    fw, fh = W * T - 1, H * T - 1
    box(0, 0, fw, fh)
    cx, cy = fw / 2, fh / 2
    d.rectangle((*at(cx - 1, 0), *at(cx + 1, fh)), fill=255)
    ring(cx, cy, 96)
    dot(cx, cy, 4)
    angle = math.degrees(math.acos(32 / 68))
    for side in (0, 1):
        def m(x):
            return fw - x if side else x
        for depth, low, high in ((240, 64, fh - 64), (80, 118, fh - 118)):
            box(min(m(0), m(depth)), low, max(m(0), m(depth)), high)
        dot(m(208), cy, 3)
        ring(m(208), cy, 68, 180 - angle if side else -angle, 180 + angle if side else angle)
        ring(m(0), 0, 18, 90 if side else 0, 180 if side else 90)
        ring(m(0), fh, 18, 180 if side else 270, 270 if side else 360)
    line = np.asarray(chalk) > 0
    rub = noise(rng, h, w, 7) * 0.5 + rng.random((h, w)) * 0.5
    line &= rub > np.where(bare, 0.42, 0.16)
    image = np.where(line[..., None], shades(np.clip(0.55 + grain * 0.12, 0, 0.99), [(196, 204, 186), (214, 220, 204), (230, 234, 222), (244, 246, 238)]), image)
    return Image.fromarray(image.astype(np.uint8)).convert("RGBA")


def grid(d, corners, across, down, color):
    """a net between four corners (a, b along the top, then d, c under them)"""
    a, b, c, e = corners

    def lerp(p, q, t):
        return p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t

    for i in range(across + 1):
        t = i / across
        d.line((*lerp(a, b, t), *lerp(e, c, t)), fill=color)
    for i in range(down + 1):
        t = i / down
        d.line((*lerp(a, e, t), *lerp(b, c, t)), fill=color)


def goal(east):
    """a goal over the tiles from (left, 4) to (right, 9): 4 x 6 of them, the goal line at x = `gx`"""
    im = Image.new("RGBA", (4 * T, 6 * T))
    gx = 2 * T - 1 if east else 2 * T + T - 1  # (west: columns -3..0; east: columns 25..28)
    top, low = GOAL[0] - 4 * T, GOAL[1] - 4 * T
    out = 1 if east else -1
    h, roof, deep = HIGH, 14, 50
    posts = [(gx, top), (gx, low)]
    bar = [(x - h, y - h) for x, y in posts]
    back = [(x + out * roof, y) for x, y in bar]
    foot = [(x + out * deep, y) for x, y in posts]
    # (a sprite's pixel is there or not: no half transparent ones)
    nd = ImageDraw.Draw(im)
    white, dim = (226, 232, 230, 255), (158, 178, 150, 255)
    # the far side, the back, the roof, the near side
    grid(nd, (bar[0], back[0], foot[0], posts[0]), 5, 5, dim)
    grid(nd, (back[0], back[1], foot[1], foot[0]), 20, 6 if east else 2, white)
    grid(nd, (bar[0], bar[1], back[1], back[0]), 20, 2, white)
    grid(nd, (bar[1], back[1], foot[1], posts[1]), 5, 5, white)
    d = ImageDraw.Draw(im)

    def tube(p, q, width, color, edge=(24, 26, 30, 255)):
        d.line((*p, *q), fill=edge, width=width + 2)
        for end in (p, q):
            r = (width + 1) / 2
            d.ellipse((end[0] - r, end[1] - r, end[0] + r, end[1] + r), fill=edge)
        d.line((*p, *q), fill=color, width=width)
        d.line((p[0] - 1, p[1], q[0] - 1, q[1]), fill=(255, 255, 255, 255))

    steel = (176, 184, 190, 255)
    for i in (0, 1):
        tube(back[i], foot[i], 1, steel)
    tube(posts[0], bar[0], 3, (226, 230, 232, 255))
    tube(bar[0], bar[1], 3, (226, 230, 232, 255))
    tube(posts[1], bar[1], 3, (226, 230, 232, 255))
    return im


def wall_north(font):
    """the painted wall on the far side: its face with the shops of the town, 33 tiles long"""
    w = COLS * T
    im = Image.new("RGBA", (w, T))
    d = ImageDraw.Draw(im)
    rng = random.Random(5)
    x, k = 0, 0
    while x < w:
        name, back, ink = ADS[k % len(ADS)]
        length = int(d.textlength(name, font=font)) + 26
        end = w - 1 if w - (x + length) < 90 else x + length - 1
        d.rectangle((x, 6, end, 30), fill=back)
        for _ in range((end - x) // 4):  # old paint
            a, b = rng.randrange(x, end), rng.randrange(8, 30)
            d.point((a, b), fill=tuple(int(c * 0.82) for c in back))
        d.line((x, 28, end, 28), fill=tuple(int(c * 0.8) for c in back))
        d.line((x, 29, end, 30), fill=tuple(int(c * 0.62) for c in back))
        d.fontmode = "1"
        tx = x + (end - x - d.textlength(name, font=font)) // 2
        d.text((tx + 1, 9), name, font=font, fill=tuple(int(c * 0.45) for c in back))
        d.text((tx, 8), name, font=font, fill=ink)
        d.line((end, 6, end, 30), fill=(20, 20, 22))
        x, k = end + 1, k + 1
    d.rectangle((0, 1, w, 5), fill=(188, 186, 178))
    d.line((0, 1, w, 1), fill=(222, 220, 212))
    d.line((0, 0, w, 0), fill=(26, 26, 28))
    d.line((0, 6, w, 6), fill=(26, 26, 28))
    d.line((0, 31, w, 31), fill=(20, 24, 18))
    return im


def wall_south():
    """the near wall, from behind: bare blocks"""
    im = Image.new("RGBA", (2 * T, T))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 6, 63, 30), fill=(150, 146, 138))
    for row in range(3):
        y = 7 + row * 8
        d.line((0, y + 7, 63, y + 7), fill=(112, 108, 102))
        for x in range(0 if row % 2 else 8, 64, 16):
            d.line((x, y, x, y + 6), fill=(118, 114, 108))
            d.line((x + 1, y, x + 14, y), fill=(168, 164, 156))
    d.rectangle((0, 1, 63, 5), fill=(188, 186, 178))
    d.line((0, 1, 63, 1), fill=(222, 220, 212))
    for y in (0, 6, 31):
        d.line((0, y, 63, y), fill=(26, 26, 28))
    return im


def wall_side(color_a, color_b):
    """a wall that runs down the screen: its top and the strip of its east face"""
    im = Image.new("RGBA", (T, 2 * T))
    d = ImageDraw.Draw(im)
    for part, color in ((0, color_a), (1, color_b)):
        y = part * T
        d.rectangle((16, y, 30, y + 31), fill=color)
        d.rectangle((27, y, 30, y + 31), fill=tuple(int(c * 0.75) for c in color))
        d.line((17, y + 31, 30, y + 31), fill=tuple(int(c * 0.6) for c in color))
    d.rectangle((11, 0, 15, 63), fill=(188, 186, 178))
    d.line((11, 0, 11, 63), fill=(222, 220, 212))
    for x in (10, 16, 31):
        d.line((x, 0, x, 63), fill=(26, 26, 28))
    return im


def corner_flag(left, color=(250, 206, 40)):
    """a corner's flag: its foot is a tile's lower corner, on the pitch's side"""
    im = Image.new("RGBA", (T, T))
    d = ImageDraw.Draw(im)
    x = 3 if left else 30
    tip = (x - 2, 6) if left else (x - 9, 8)
    d.line((x, 31, *tip), fill=(24, 24, 26), width=3)
    d.line((x, 31, *tip), fill=(236, 236, 230))
    way = 1
    flag = [(tip[0] + way, tip[1]), (tip[0] + 12 * way, tip[1] + 4), (tip[0] + 2 * way, tip[1] + 9)]
    d.polygon(flag, fill=color, outline=(24, 24, 26))
    return im


# ------------------------------------------------------------ the crowd
def pixels_of(path, box):
    """a painted sheet read back pixel by pixel: the middle of each 7 x 7 square"""
    sheet = np.asarray(Image.open(path).convert("RGB")).astype(np.int16)
    x0, y0, w, h = box
    out = np.zeros((h, w, 3), np.int16)
    for y in range(h):
        for x in range(w):
            cell = sheet[(y0 + y) * 7 + 2 : (y0 + y) * 7 + 5, (x0 + x) * 7 + 2 : (x0 + x) * 7 + 5].reshape(-1, 3)
            out[y, x] = np.median(cell, axis=0)
    return out


def read_crowd(folder):
    """the four sheets, two frames each -> crowd/north.png (12 x 3 tiles), south.png (6 x 3), side.png (3 x 6): frame under frame"""
    os.makedirs(CROWD, exist_ok=True)

    def both(build):
        return np.concatenate([build(""), build("b")])

    def piece(name, box):
        return pixels_of(os.path.join(folder, name + ".png"), box)

    north = both(lambda f: np.concatenate([piece("n1" + f, (0, 0, 192, 96)), piece("n2" + f, (0, 0, 192, 96))], axis=1))
    south = both(lambda f: piece("s1" + f, (0, 0, 192, 96)))
    side = both(lambda f: np.concatenate([piece("w1" + f, (0, 0, 96, 96)), piece("w1" + f, (96, 0, 96, 96))]))
    for name, picture in (("north", north), ("south", south), ("side", side)):
        Image.fromarray(picture.astype(np.uint8)).save(os.path.join(CROWD, name + ".png"))


def dress(picture, first, second):
    """magenta and cyan turned into a kit's two colours, their light and dark kept"""
    p = picture.astype(np.float32)
    r, g, b = p[..., 0], p[..., 1], p[..., 2]
    out = p.copy()
    for mask, value, color in (
        ((np.minimum(r, b) > g + 22) & (np.maximum(r, b) > g + 45), np.maximum(r, b) / 255, first),
        ((np.minimum(g, b) > r + 45), np.maximum(g, b) / 255, second),
    ):
        color = np.array(color, np.float32)
        tone = np.clip(value, 0, 1)[..., None]
        out = np.where(mask[..., None], color * (0.25 + 0.75 * tone), out)
    # few tones: the sheets of the pack stay small
    return (np.round(out / 8) * 8).clip(0, 255).astype(np.uint8)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--pb2", required=True)
    p.add_argument("--things", default=os.path.join(HERE, "..", "..", "data", "things", "1525"))
    p.add_argument("--crowd")
    p.add_argument("--show")
    a = p.parse_args()
    from tibia_sprites import TibiaSprites

    os.makedirs(OUT, exist_ok=True)
    if a.crowd:
        read_crowd(a.crowd)
    sprites = TibiaSprites(a.things, a.pb2)
    font = ImageFont.truetype("DejaVuSans-Bold.ttf", 14)
    ground(sprites).save(os.path.join(OUT, "ground.png"))
    goal(False).save(os.path.join(OUT, "goal-west.png"))
    goal(True).save(os.path.join(OUT, "goal-east.png"))
    wall_north(font).save(os.path.join(OUT, "wall-north.png"))
    wall_south().save(os.path.join(OUT, "wall-south.png"))
    wall_side((24, 104, 52), (250, 206, 40)).save(os.path.join(OUT, "wall-west.png"))
    wall_side((150, 146, 138), (142, 138, 130)).save(os.path.join(OUT, "wall-east.png"))
    corner_flag(False).save(os.path.join(OUT, "corner-west.png"))
    corner_flag(True).save(os.path.join(OUT, "corner-east.png"))
    for name in ("north", "south", "side"):
        picture = np.asarray(Image.open(os.path.join(CROWD, name + ".png")).convert("RGB"))
        for kit, first, second in KITS:
            Image.fromarray(dress(picture, first, second)).save(os.path.join(OUT, "%s-%s.png" % (name, kit)))
    if a.show:
        show(a.show)


def show(path):
    """the stadium put together, to look at"""
    def art(name):
        return Image.open(os.path.join(OUT, name + ".png")).convert("RGBA")

    left, up = 9, 7
    out = Image.new("RGBA", ((W + 18) * T, (H + 14) * T), (60, 60, 62, 255))

    def put(im, x, y):
        out.alpha_composite(im, (int((x + left) * T), int((y + up) * T)))

    put(art("ground"), -LEFT, -TOP)
    for x in range(-9, W + 9, 6):
        kit = "brasil" if x < 13 else "mengao"
        n = art("north-" + kit).crop((0, 0, 384, 96))
        for row, shift in ((-4, 0), (-7, 6)):
            k = ((x + 9 + shift) % 12) * T
            put(n.crop((k, 0, k + 192, 96)), x, row)
        s = art("south-" + kit).crop((0, 0, 192, 96))
        put(s, x, H + 1)
        put(s, x, H + 4)
    for x in range(-3, W + 3):
        put(art("wall-south").crop((x % 2 * T, 0, x % 2 * T + T, T)), x, H)
    w = art("side-brasil").crop((0, 0, 96, 192))
    e = art("side-mengao").crop((0, 0, 96, 192)).transpose(Image.FLIP_LEFT_RIGHT)
    for y in (-1, 5, 11):
        for column in (-6, -9):
            put(w.crop((0, 0, 96, min(192, (H + 1 - y) * T))), column, y)
        for column in (W + 3, W + 6):
            put(e.crop((0, 0, 96, min(192, (H + 1 - y) * T))), column, y)
    for y in range(-1, H + 1):
        put(art("wall-west").crop((0, y % 2 * T, T, y % 2 * T + T)), -3, y)
        put(art("wall-east").crop((0, y % 2 * T, T, y % 2 * T + T)), W + 2, y)
    put(art("wall-north"), -3, -1)
    put(art("goal-west"), -3, 4)
    put(art("goal-east"), W - 2, 4)
    for y in (-1, H - 1):
        put(art("corner-west"), -1, y)
        put(art("corner-east"), W, y)
    out.save(path)


if __name__ == "__main__":
    main()
