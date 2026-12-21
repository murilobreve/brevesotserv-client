#!/usr/bin/env python3
"""Art of the unique items' find, made from the Mythicus art.

    python3 tools/unique-art/build.py        (from the client's root; needs Pillow and numpy)

Writes, in modules/game_raritybonus/images/loot:
    unicus/loot_unicus_{chao,feixe,gema,coleta}.png   the four layers of a drop, in ember
    unicus/loot_unicus_rasgo.png                      the tear: a jagged crack of light (new)
    unicus/loot_unicus_onda.png                       the wave that runs over the floor (new)
    skin_unicus.png                                   the card's and the banner's skin
and the sixth frame of data/images/ui/item_rarity_frames.png (and the seventh of
modules/game_raritymarket/images/frames.png).

A unique is not one more grade, so its light is not one more gem: where the grades are jade,
sapphire, amethyst, gold and opal, a unique burns. Every layer is the Mythicus one read as a
height (its brightness) and painted again from black through blood red and ember to a pale
yellow, its alpha kept. Run again whenever the Mythicus art changes.
"""
import math, os, random, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LOOT = os.path.join(ROOT, 'modules', 'game_raritybonus', 'images', 'loot')
# the ember ramp: (position, r, g, b)
RAMP = [(0.00, 26, 4, 8), (0.30, 122, 14, 16), (0.55, 236, 72, 24), (0.78, 255, 150, 52), (0.92, 255, 222, 150), (1.00, 255, 250, 232)]
UNIQUE = (255, 106, 44)  # the colour players read as "unique" (items.lua itemRarity.unique)


def ramp(values):
    out = np.zeros(values.shape + (3,), dtype=np.float32)
    for (p0, *c0), (p1, *c1) in zip(RAMP, RAMP[1:]):
        t = np.clip((values - p0) / (p1 - p0), 0, 1)[..., None]
        mask = ((values >= p0) & (values <= p1))[..., None]
        out = np.where(mask, np.array(c0) * (1 - t) + np.array(c1) * t, out)
    return out


def ember(image, gain=1.0, gamma=1.0):
    data = np.asarray(image.convert('RGBA')).astype(np.float32)
    lum = (0.299 * data[..., 0] + 0.587 * data[..., 1] + 0.114 * data[..., 2]) / 255.0
    lum = np.clip(lum * gain, 0, 1) ** gamma
    rgb = ramp(lum)
    return Image.fromarray(np.dstack([rgb, data[..., 3:4]]).clip(0, 255).astype(np.uint8), 'RGBA')


def glow(mask, colours):
    """Layers of blurred `mask` (an L image) in `colours` [(radius, (r, g, b), strength)], added up."""
    size = mask.size
    out = np.zeros((size[1], size[0], 4), dtype=np.float32)
    for radius, colour, strength in colours:
        layer = np.asarray(mask.filter(ImageFilter.GaussianBlur(radius)) if radius > 0 else mask).astype(np.float32) / 255.0
        layer = np.clip(layer * strength, 0, 1)
        for i in range(3):
            out[..., i] = out[..., i] * (1 - layer) + colour[i] * layer
        out[..., 3] = np.maximum(out[..., 3], layer * 255)
    return Image.fromarray(out.clip(0, 255).astype(np.uint8), 'RGBA')


def tear(size=256, seed=7):
    """A crack of light from the top to the bottom, with two short branches."""
    rng = random.Random(seed)
    mask = Image.new('L', (size, size), 0)
    draw = ImageDraw.Draw(mask)
    points, x = [], size / 2
    for i in range(13):
        y = 18 + i * (size - 36) / 12
        x = size / 2 + (rng.random() - 0.5) * 34 * math.sin(math.pi * i / 12) + (rng.random() - 0.5) * 8
        points.append((x, y))
    for (a, b), width in zip(zip(points, points[1:]), [2, 3, 4, 5, 6, 7, 7, 6, 5, 4, 3, 2]):
        draw.line([a, b], fill=255, width=width)
    for start, side in ((4, -1), (8, 1)):
        bx, by = points[start]
        branch = [(bx, by)]
        for _ in range(4):
            bx += side * (7 + rng.random() * 9)
            by += 5 + rng.random() * 10
            branch.append((bx, by))
        draw.line(branch, fill=230, width=2)
    return glow(mask, [(14, (150, 16, 18), 1.6), (6, (255, 96, 30), 1.8), (2, (255, 200, 110), 2.0), (0, (255, 250, 236), 1.0)])


def wave(size=256):
    """A thin ring seen from above the floor (twice as wide as tall), for the shock wave."""
    scale = 4
    big = Image.new('L', (size * scale, size * scale), 0)
    draw = ImageDraw.Draw(big)
    cx, cy, rx, ry = size * scale / 2, size * scale / 2, size * scale * 0.46, size * scale * 0.23
    draw.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], outline=255, width=5 * scale)
    draw.ellipse([cx - rx * 0.86, cy - ry * 0.86, cx + rx * 0.86, cy + ry * 0.86], outline=120, width=2 * scale)
    mask = big.resize((size, size), Image.LANCZOS)
    return glow(mask, [(9, (150, 16, 18), 1.5), (4, (255, 96, 30), 1.7), (1, (255, 214, 140), 1.6)])


def skin(source):
    """The card's skin: the Mythicus one with its border in the unique's colour."""
    image = Image.open(source).convert('RGBA')
    data = np.asarray(image).astype(np.float32)
    lum = (0.299 * data[..., 0] + 0.587 * data[..., 1] + 0.114 * data[..., 2]) / 255.0
    # the border is the light part; the body stays dark, a little warmer
    light = np.clip((lum - 0.25) / 0.5, 0, 1)[..., None]
    body = data[..., :3] * np.array([1.25, 0.85, 0.80])
    data[..., :3] = body * (1 - light) + np.array(UNIQUE) * light
    return Image.fromarray(data.clip(0, 255).astype(np.uint8), 'RGBA')


def frame():
    """The item frame, 34 x 34: ember corners with a notch, a small flame at the top."""
    f = Image.new('RGBA', (34, 34), (0, 0, 0, 0))
    px = f.load()
    ink, deep, mid, hot = (20, 4, 6, 255), (150, 26, 18, 255), UNIQUE + (255,), (255, 214, 140, 255)

    def put(x, y, colour):
        for sx, sy in ((x, y), (33 - x, y), (x, 33 - y), (33 - x, 33 - y)):
            px[sx, sy] = colour

    for i in range(0, 11):          # the corner brackets, two pixels thick, inked outside
        put(i, 0, ink); put(0, i, ink)
        put(i, 1, mid if i > 0 else ink); put(1, i, mid if i > 0 else ink)
        if 2 <= i <= 8:
            put(i, 2, deep); put(2, i, deep)
    put(2, 2, hot); put(3, 3, mid); put(4, 4, deep)   # a spark running into the corner
    put(11, 0, ink); put(0, 11, ink); put(11, 1, ink); put(1, 11, ink)
    for x, y, colour in ((16, 0, ink), (17, 0, ink), (15, 1, ink), (18, 1, ink), (16, 1, hot), (17, 1, hot),   # the flame, top centre
                         (15, 2, mid), (16, 2, hot), (17, 2, hot), (18, 2, mid), (16, 3, mid), (17, 3, mid), (14, 2, ink), (19, 2, ink)):
        px[x, y] = colour
    for x in range(13, 21):         # embers along the bottom
        if x % 2 == 1:
            px[x, 32] = mid
            px[x, 33] = ink
    for y in (15, 18):              # one on each side
        px[1, y] = mid; px[32, y] = mid; px[0, y] = ink; px[33, y] = ink
    return f


def widen(path, tile, index, width=34):
    """Puts `tile` as the frame number `index` (from 0) of the strip at `path`."""
    strip = Image.open(path).convert('RGBA')
    need = (index + 1) * width
    if strip.width < need:
        wider = Image.new('RGBA', (need, strip.height), (0, 0, 0, 0))
        wider.alpha_composite(strip)
        strip = wider
    strip.paste(tile, (index * width, 0))
    strip.save(path)


def main():
    out = os.path.join(LOOT, 'unicus')
    os.makedirs(out, exist_ok=True)
    for layer, gain, gamma in (('chao', 1.05, 0.95), ('feixe', 1.0, 0.9), ('gema', 1.0, 1.0), ('coleta', 1.05, 0.95)):
        ember(Image.open(os.path.join(LOOT, 'mythicus', f'loot_mythicus_{layer}.png')), gain, gamma).save(os.path.join(out, f'loot_unicus_{layer}.png'))
    tear().save(os.path.join(out, 'loot_unicus_rasgo.png'))
    wave().save(os.path.join(out, 'loot_unicus_onda.png'))
    skin(os.path.join(LOOT, 'skin_mythicus.png')).save(os.path.join(LOOT, 'skin_unicus.png'))
    widen(os.path.join(ROOT, 'data', 'images', 'ui', 'item_rarity_frames.png'), frame(), 5)
    market = os.path.join(ROOT, 'modules', 'game_raritymarket', 'images', 'frames.png')
    if os.path.exists(market):
        widen(market, frame(), 6)
    print('unique art written')


if __name__ == '__main__':
    sys.exit(main())
