#!/usr/bin/env python3
"""The small pieces of the Menu Mythos (modules/game_brevespanel): the strips with
the black hole, the switches, the glyphs of the menu's foot, the market's stall
and the light of the VIP's button.

    python3 tools/mythos-art/menu.py        # writes data/images/mythos/*.png
"""
import math
import os
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', '..', 'data', 'images', 'mythos')


def toggle(on, w=20, h=10, up=8):
    """The bot's switch: green with its knob at the right, or grey."""
    im = Image.new('RGBA', (w * up, h * up))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w * up - 1, h * up - 1), h * up // 2, fill=(63, 191, 106, 255) if on else (74, 80, 88, 255))
    c, r = (w - h / 2 if on else h / 2) * up, (h / 2 - 1.6) * up
    d.ellipse((c - r, h * up / 2 - r, c + r, h * up / 2 + r), fill=(255, 255, 255, 255) if on else (200, 205, 210, 255))
    return im.resize((w, h), Image.LANCZOS)


def glyph(name, color=(190, 196, 203), up=16):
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


def gem_stall(size):
    """The market's stall with a crystal before it: what it sells is rare."""
    atlas = os.path.join(OUT, 'atlas')
    im = Image.open(os.path.join(atlas, 'market%d.png' % size)).convert('RGBA')
    gem = Image.open(os.path.join(atlas, 'bonuses%d.png' % (24 if size == 40 else 16))).convert('RGBA')
    gem = gem.crop(gem.getbbox())
    # (amber, not the violet of My bonuses' own crystals)
    h, s, v = gem.convert('RGB').convert('HSV').split()
    amber = Image.merge('HSV', (h.point(lambda _: 26), s.point(lambda c: min(255, round(c * 1.25))), v.point(lambda c: min(255, round(c * 1.08))))).convert('RGB')
    amber.putalpha(gem.getchannel('A'))
    gem = amber
    at = (size - gem.width, size - gem.height)
    # (a dark rim parts it from the stall)
    rim = Image.new('RGBA', im.size)
    dark = Image.new('RGBA', gem.size, (20, 14, 30, 255))
    dark.putalpha(gem.getchannel('A'))
    for dx, dy in ((-1, 0), (0, -1), (-1, -1), (1, 0), (0, 1)):
        layer = Image.new('RGBA', im.size)
        layer.paste(dark, (at[0] + dx, at[1] + dy))
        rim.alpha_composite(layer)
    im.alpha_composite(rim)
    layer = Image.new('RGBA', im.size)
    layer.paste(gem, at)
    im.alpha_composite(layer)
    return im


PANEL = (24, 22, 32)  # brevespanel.otui: #181620


def space(w, h, cx, cy, r, orbits, line=(184, 160, 255), up=4, light=1):
    """A strip of the universe of the hunts: its black hole (a dark disc in a
    white ring, the violet light around it) and the orbits, which fade into
    the panel's colour at the foot."""
    W, H = w * up, h * up
    im = Image.new('RGB', (W, H))
    px = im.load()
    for y in range(H):
        for x in range(W):
            X, Y = (x + .5) / up, (y + .5) / up
            # (the last of the strip is the panel's own colour)
            fade = min(1, max(0, (h - Y) / (h * .75)))
            fade = fade * fade * (3 - 2 * fade)
            base = [p + (q - p) * fade for p, q in zip(PANEL, (15, 11, 30))]
            d = math.hypot(X - cx, Y - cy)
            glow = (1.0 * math.exp(-max(0, d - r) / (r * .6)) + .45 * math.exp(-max(0, d - r) / (r * 4))) * ((.35 + .65 * fade) if light == 1 else light * fade)
            base = [b + (c - b) * min(1, glow * .8) for b, c in zip(base, (124, 72, 226))]
            for a in orbits:
                e = math.hypot((X - cx) / a, (Y - cy) / (a * .46))
                one = math.exp(-(((e - 1) * a * .6) / .42) ** 2) * .5 * fade
                base = [b + (c - b) * one for b, c in zip(base, line)]
            if light == 1:
                ring = math.exp(-((d - r) / .95) ** 2) + (.35 * math.exp(-(d - r) / 1.6) if d > r else 0)
                if d < r:
                    base = [5, 4, 10]
                base = [b + (c - b) * min(1, ring * 1.1) for b, c in zip(base, (250, 244, 255))]
            px[x, y] = tuple(round(b) for b in base)
    return im.resize((w, h), Image.LANCZOS)


def shine(w=296, h=24, gold=(233, 178, 84)):
    """The light behind the VIP's name."""
    im = Image.new('RGBA', (w, h))
    px = im.load()
    for y in range(h):
        for x in range(w):
            u, v = abs(x - (w - 1) / 2) / (w / 2), y / h
            px[x, y] = gold + (round(20 + 78 * math.exp(-(u / .45) ** 2) * (1 - .5 * v)),)
    return im


if __name__ == '__main__':
    # (the menu opens at the left of the block: the same hole lights both, and
    # its orbits go on from one into the other)
    space(170, 26, 21, 13, 8, (18, 29, 43, 62, 87, 118)).save(os.path.join(OUT, 'menu_head.png'))
    space(312, 26, 312 + 5 + 21, 13, 8, (43, 62, 87, 118, 156, 200, 250, 306), light=.99).save(os.path.join(OUT, 'menu_top.png'))
    for size in (24, 32, 40):
        gem_stall(size).save(os.path.join(OUT, 'atlas', 'rarity%d.png' % size))
    shine().save(os.path.join(OUT, 'menu_vip.png'))
    toggle(True).save(os.path.join(OUT, 'toggle_on.png'))
    toggle(False).save(os.path.join(OUT, 'toggle_off.png'))
    for name in ('outfit', 'wiki', 'interface', 'screen'):
        glyph(name).save(os.path.join(OUT, 'foot_%s.png' % name))
