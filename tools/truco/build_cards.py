# Draws the truco cards of modules/game_truco/images/cards: 1.png to 40.png
# (the server's card ids: (rank - 1) * 4 + suit, ranks 4 5 6 7 Q J K A 2 3,
# suits ouros, espadas, copas, paus) and back.png, 50 x 70 each, on worn
# parchment so they sit with the client's windows; the same cards at 64 x 90
# with an index in two corners for the hand (cards/big/), a 10 x 14 back for
# the cards a seat still holds (cards/mini.png) and the table's felt
# (images/felt.png, the size of the window's felt).
#
#   /usr/bin/python3.12 tools/truco/build_cards.py modules/game_truco/images/cards
import os
import random
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = sys.argv[1]
W, H, S = 50, 70, 4  # drawn S times as large and scaled down
RANKS = ["4", "5", "6", "7", "Q", "J", "K", "A", "2", "3"]
RED, BLACK = (168, 30, 30), (34, 30, 28)
PAPER, PAPER_DARK, EDGE = (236, 224, 190), (214, 198, 158), (70, 52, 32)
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"


def ouros(d, cx, cy, r, color):
    d.polygon([(cx, cy - r * 1.25), (cx + r * 0.85, cy), (cx, cy + r * 1.25), (cx - r * 0.85, cy)], fill=color)


def copas(d, cx, cy, r, color):
    k = r * 0.56
    d.ellipse([cx - 2 * k, cy - k * 1.6, cx, cy + k * 0.4], fill=color)
    d.ellipse([cx, cy - k * 1.6, cx + 2 * k, cy + k * 0.4], fill=color)
    d.polygon([(cx - 1.86 * k, cy - k * 0.2), (cx + 1.86 * k, cy - k * 0.2), (cx, cy + r * 1.2)], fill=color)


def espadas(d, cx, cy, r, color):
    k = r * 0.56
    d.ellipse([cx - 2 * k, cy - k * 0.5, cx, cy + k * 1.5], fill=color)
    d.ellipse([cx, cy - k * 0.5, cx + 2 * k, cy + k * 1.5], fill=color)
    d.polygon([(cx - 1.86 * k, cy + k * 0.2), (cx + 1.86 * k, cy + k * 0.2), (cx, cy - r * 1.25)], fill=color)
    d.polygon([(cx, cy + k * 0.4), (cx + k * 0.75, cy + r * 1.3), (cx - k * 0.75, cy + r * 1.3)], fill=color)


def paus(d, cx, cy, r, color):
    k = r * 0.52
    for ox, oy in ((0, -k * 1.1), (-k * 1.05, k * 0.45), (k * 1.05, k * 0.45)):
        d.ellipse([cx + ox - k, cy + oy - k, cx + ox + k, cy + oy + k], fill=color)
    d.polygon([(cx, cy), (cx + k * 0.8, cy + r * 1.3), (cx - k * 0.8, cy + r * 1.3)], fill=color)


SUITS = [(ouros, RED), (espadas, BLACK), (copas, RED), (paus, BLACK)]


def blank():
    im = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, W * S - 1, H * S - 1], radius=5 * S, fill=EDGE)
    d.rounded_rectangle([S, S, W * S - 1 - S, H * S - 1 - S], radius=4 * S, fill=PAPER)
    # the paper's worn edge
    d.rounded_rectangle([2 * S, 2 * S, W * S - 1 - 2 * S, H * S - 1 - 2 * S], radius=3 * S, outline=PAPER_DARK, width=S)
    return im, d


def card(rank, suit):
    im, d = blank()
    shape, color = SUITS[suit]
    font = ImageFont.truetype(FONT, 17 * S)
    text = RANKS[rank]
    d.text((6 * S, 3 * S), text, font=font, fill=color)
    shape(d, 12 * S, 30 * S, 5 * S, color)
    shape(d, 30 * S, 44 * S, 12 * S, color)
    return im.resize((W, H), Image.LANCZOS)


def back():
    im, d = blank()
    d.rounded_rectangle([5 * S, 5 * S, W * S - 1 - 5 * S, H * S - 1 - 5 * S], radius=2 * S, fill=(112, 34, 30), outline=EDGE, width=S)
    step = 7 * S
    for row in range(-2, 12):
        for col in range(-2, 10):
            cx = 9 * S + col * step + (row % 2) * step // 2
            cy = 9 * S + row * step * 0.75
            if 8 * S < cx < W * S - 8 * S and 8 * S < cy < H * S - 8 * S:
                ouros(d, cx, cy, 2.0 * S, (196, 150, 70))
    return im.resize((W, H), Image.LANCZOS)


# ------------------------------------------------------------ the hand's cards
BW, BH = 64, 90


def blank_big():
    im = Image.new("RGBA", (BW * S, BH * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, BW * S - 1, BH * S - 1], radius=6 * S, fill=EDGE)
    d.rounded_rectangle([S, S, BW * S - 1 - S, BH * S - 1 - S], radius=5 * S, fill=PAPER)
    d.rounded_rectangle([2 * S, 2 * S, BW * S - 1 - 2 * S, BH * S - 1 - 2 * S], radius=4 * S, outline=PAPER_DARK, width=S)
    return im, d


def corner(rank, suit):
    """the index of a corner: the rank over a small pip, on its own layer"""
    shape, color = SUITS[suit]
    layer = Image.new("RGBA", (22 * S, 34 * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    font = ImageFont.truetype(FONT, 15 * S)
    text = RANKS[rank]
    width = d.textlength(text, font=font)
    d.text(((22 * S - width) / 2, 0), text, font=font, fill=color)
    shape(d, 11 * S, 24 * S, 4.2 * S, color)
    return layer


def card_big(rank, suit):
    im, d = blank_big()
    shape, color = SUITS[suit]
    index = corner(rank, suit)
    im.alpha_composite(index, (3 * S, 4 * S))
    im.alpha_composite(index.rotate(180), ((BW - 25) * S, (BH - 38) * S))
    shape(d, 32 * S, 46 * S, 13 * S, color)
    return im.resize((BW, BH), Image.LANCZOS)


def back_big(w=BW, h=BH):
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    radius = max(2, min(6, w // 10))
    d.rounded_rectangle([0, 0, w * S - 1, h * S - 1], radius=radius * S, fill=EDGE)
    d.rounded_rectangle([S, S, w * S - 1 - S, h * S - 1 - S], radius=(radius - 1) * S, fill=PAPER)
    inset = 2 if w < 30 else 5
    d.rounded_rectangle([inset * S, inset * S, w * S - 1 - inset * S, h * S - 1 - inset * S], radius=max(1, radius - 3) * S, fill=(112, 34, 30), outline=EDGE, width=S)
    if w >= 30:
        step = 7 * S
        for row in range(-2, 16):
            for col in range(-2, 12):
                cx = 9 * S + col * step + (row % 2) * step // 2
                cy = 9 * S + row * step * 0.75
                if 8 * S < cx < w * S - 8 * S and 8 * S < cy < h * S - 8 * S:
                    ouros(d, cx, cy, 2.0 * S, (196, 150, 70))
    else:
        ouros(d, w * S / 2, h * S / 2, w * S * 0.18, (196, 150, 70))
    return im.resize((w, h), Image.LANCZOS)


# ------------------------------------------------------------ the felt
FW, FH = 488, 280  # the window's felt (truco.otui, felt)


def felt():
    k = 2
    w, h = FW * k, FH * k
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    rim, radius = 9 * k, 46 * k
    # the wooden rail: dark edge, the wood, a lighter line on its inner side
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=(42, 26, 14))
    d.rounded_rectangle([k, k, w - 1 - k, h - 1 - k], radius=radius - k, fill=(104, 66, 34))
    d.rounded_rectangle([3 * k, 3 * k, w - 1 - 3 * k, h - 1 - 3 * k], radius=radius - 3 * k, fill=(86, 54, 28))
    d.rounded_rectangle([rim - 2 * k, rim - 2 * k, w - rim + 2 * k, h - rim + 2 * k], radius=radius - rim + 2 * k, fill=(132, 92, 52))
    d.rounded_rectangle([rim - k, rim - k, w - rim + k, h - rim + k], radius=radius - rim + k, fill=(30, 18, 10))
    # the cloth: lighter in the middle, darker toward the rail
    cloth = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    cd = ImageDraw.Draw(cloth)
    steps = 28
    for i in range(steps):
        t = i / (steps - 1)
        color = (int(20 + 12 * t), int(60 + 30 * t), int(36 + 16 * t), 255)
        inset_x = rim + int(t * (w * 0.34))
        inset_y = rim + int(t * (h * 0.30))
        r = max(8 * k, radius - rim - int(t * 20 * k))
        cd.rounded_rectangle([inset_x, inset_y, w - inset_x, h - inset_y], radius=r, fill=color)
    cloth = cloth.filter(ImageFilter.GaussianBlur(14 * k))
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([rim, rim, w - rim, h - rim], radius=radius - rim, fill=255)
    im.paste(cloth, (0, 0), mask)
    # a thin line drawn on the cloth, where the cards are played
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([rim + 16 * k, rim + 16 * k, w - rim - 16 * k, h - rim - 16 * k], radius=radius - rim - 8 * k, outline=(60, 110, 70, 90), width=k)
    im = im.resize((FW, FH), Image.LANCZOS)
    # a little grain, so the cloth is not a flat colour
    rnd = random.Random(7)
    px = im.load()
    for y in range(FH):
        for x in range(FW):
            r, g, b, a = px[x, y]
            if a == 255 and g > r + 15:
                n = rnd.randint(-4, 4)
                px[x, y] = (max(0, r + n), max(0, g + n), max(0, b + n), a)
    return im


os.makedirs(OUT, exist_ok=True)
os.makedirs(os.path.join(OUT, "big"), exist_ok=True)
for rank in range(10):
    for suit in range(4):
        card_big(rank, suit).save(os.path.join(OUT, "big", "%d.png" % (rank * 4 + suit + 1)), optimize=True)
back_big().save(os.path.join(OUT, "big", "back.png"), optimize=True)
back_big(10, 14).save(os.path.join(OUT, "mini.png"), optimize=True)
felt().save(os.path.join(OUT, "..", "felt.png"), optimize=True)
for rank in range(10):
    for suit in range(4):
        card(rank, suit).save(os.path.join(OUT, "%d.png" % (rank * 4 + suit + 1)))
back().save(os.path.join(OUT, "back.png"))
print("41 cards in", OUT, "(and big/, mini.png, ../felt.png)")
