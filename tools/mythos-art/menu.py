#!/usr/bin/env python3
"""The small pieces of the Menu Mythos (modules/game_brevespanel), cut from the
client's own stone: the button with the black hole, the places sunk into the
panel, the menu's window, the switches, the glyphs of its foot.

    python3 tools/mythos-art/menu.py        # writes data/images/mythos/*.png
"""
import math
import os
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', '..', 'data', 'images', 'mythos')


def toggle(on, w=16, h=9, up=8):
    """The bot's switch: green with its knob at the right, or grey."""
    im = Image.new('RGBA', (w * up, h * up))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w * up - 1, h * up - 1), h * up // 2, fill=(63, 191, 106, 255) if on else (74, 80, 88, 255))
    c, r = (w - h / 2 if on else h / 2) * up, (h / 2 - 1.6) * up
    d.ellipse((c - r, h * up / 2 - r, c + r, h * up / 2 + r), fill=(255, 255, 255, 255) if on else (200, 205, 210, 255))
    return im.resize((w, h), Image.LANCZOS)


def glyph(name, color=(208, 210, 213), up=16):
    """A flat 16 px picture of one colour, drawn large and brought down."""
    im = Image.new('L', (16 * up, 16 * up))
    d = ImageDraw.Draw(im)

    def poly(points, fill=255):
        d.polygon([(x * up, y * up) for x, y in points], fill=fill)

    def box(x0, y0, x1, y1, fill=255):
        d.rectangle((x0 * up, y0 * up, x1 * up - 1, y1 * up - 1), fill=fill)

    def disc(x, y, r, fill=255):
        d.ellipse(((x - r) * up, (y - r) * up, (x + r) * up, (y + r) * up), fill=fill)

    if name == 'outfit':  # a shirt
        poly([(5, 2), (11, 2), (15, 5), (13, 8.5), (12, 8), (12, 14), (4, 14), (4, 8), (3, 8.5), (1, 5)])
        disc(8, 1.8, 2, 0)
    elif name == 'wiki':  # an open book
        poly([(1, 3), (7.5, 4.5), (7.5, 14), (1, 12.5)])
        poly([(15, 3), (8.5, 4.5), (8.5, 14), (15, 12.5)])
    elif name == 'interface':  # a gear
        for k in range(8):
            a = math.pi / 4 * k
            c, s = math.cos(a), math.sin(a)
            poly([(8 + c * x - s * y, 8 + s * x + c * y) for x, y in ((3, -1.4), (7, -1.1), (7, 1.1), (3, 1.4))])
        disc(8, 8, 5)
        disc(8, 8, 2.1, 0)
    else:  # the four corners of a screen
        for x, y, dx, dy in ((1, 2, 1, 1), (15, 2, -1, 1), (1, 14, 1, -1), (15, 14, -1, -1)):
            for w, h in ((5, 2), (2, 4)):
                box(min(x, x + dx * w), min(y, y + dy * h), max(x, x + dx * w), max(y, y + dy * h))
    out = Image.new('RGBA', im.size, color + (0,))
    out.putalpha(im)
    return out.resize((16, 16), Image.BOX)


GREY, VIOLET, GOLD = (1, 1, 1), (.74, .56, 1.24), (1.50, 1.02, .40)


def stone(w, h, tint=GREY, light=1, at=(0, 0)):
    """The client's own stone, coloured the way the Store's button is."""
    tile = Image.open(os.path.join(OUT, '..', 'ui', 'background.png')).convert('L')
    im = Image.new('RGB', (w, h))
    im.putdata([tuple(min(255, round(tile.getpixel(((x + at[0]) % tile.width, (y + at[1]) % tile.height)) * light * c)) for c in tint)
                for y in range(h) for x in range(w)])
    return im


def edge(im, box, tint, first, last):
    """One pixel round the box: `first` at its top and left, `last` at its
    bottom and right (greys, before the tint)."""
    x0, y0, x1, y1 = box
    a, b = (tuple(min(255, round(g * c)) for c in tint) for g in (first, last))
    for x in range(x0, x1 + 1):
        im.putpixel((x, y0), a)
        im.putpixel((x, y1), b)
    for y in range(y0, y1 + 1):
        im.putpixel((x0, y), a)
        im.putpixel((x1, y), b)
    im.putpixel((x1, y0), tuple((p + q) // 2 for p, q in zip(a, b)))
    im.putpixel((x0, y1), tuple((p + q) // 2 for p, q in zip(a, b)))


def well(w, h, at=(0, 0)):
    """Sunk into the panel, like a place of the inventory."""
    im = stone(w, h, light=.56, at=at)
    edge(im, (0, 0, w - 1, h - 1), GREY, 16, 116)
    return im


def fade(im, last=.72, over=90):
    """Its light goes out from the black hole at the left. (The rest is even:
    the client repeats it in a wider menu.)"""
    px = im.load()
    for x in range(im.width):
        k = max(last, 1 - (1 - last) * x / over)
        for y in range(im.height):
            px[x, y] = tuple(round(c * k) for c in px[x, y])
    return im


def raised(w, h, tint=GREY, light=1):
    """Standing out of the panel, like the Store's button."""
    im = stone(w, h, tint, light)
    edge(im, (0, 0, w - 1, h - 1), tint, 114 * light, 40 * light)
    return im


def hole(im, cx, cy, r, up=4):
    """The black hole of the hunts' universe: a dark disc in a white ring, and
    its violet light on the stone round it."""
    W, H = im.width * up, im.height * up
    big = im.resize((W, H), Image.NEAREST)
    px = big.load()
    for y in range(up, H - up):
        for x in range(up, W - up):
            d = math.hypot((x + .5) / up - cx, (y + .5) / up - cy)
            out = max(0, d - r)
            glow = .8 * math.exp(-out / (r * .6)) + .4 * math.exp(-out / (r * 3))
            for a in (16, 26, 40):  # the orbits
                e = math.hypot(((x + .5) / up - cx) / a, ((y + .5) / up - cy) / (a * .46))
                glow += .55 * math.exp(-((e - 1) * a * .9) ** 2) * (1 - a / 60) if out > 0 else 0
            base = [b + (c - b) * min(1, glow) for b, c in zip(px[x, y], (166, 116, 255))]
            if d < r:
                base = [5, 4, 10]
            ring = min(1, 1.1 * math.exp(-((d - r) / .8) ** 2))
            px[x, y] = tuple(round(b + (c - b) * ring) for b, c in zip(base, (250, 244, 255)))
    return big.resize(im.size, Image.LANCZOS)


def window(w=312, h=330):
    """The frame of the client's own windows."""
    im = stone(w, h)
    edge(im, (0, 0, w - 1, h - 1), GREY, 118, 40)
    edge(im, (1, 1, w - 2, h - 2), GREY, 112, 48)
    return im


if __name__ == '__main__':
    pieces = {
        'menu_head': hole(fade(raised(160, 22, VIOLET)), 17, 11, 7),
        'menu_window': window(),
        'menu_tiles': well(160, 84),
        'menu_well': well(296, 176, (31, 17)),
        'menu_stone': raised(160, 22),
        'menu_vip': raised(150, 22, GOLD, .7),
        'menu_bar': hole(fade(raised(296, 22, VIOLET)), 17, 11, 7),
        'toggle_on': toggle(True),
        'toggle_off': toggle(False),
    }
    for name, picture in pieces.items():
        picture.save(os.path.join(OUT, name + '.png'))
    for name in ('outfit', 'wiki', 'interface', 'screen'):
        glyph(name).save(os.path.join(OUT, 'foot_%s.png' % name))
