# Draws the truco cards of modules/game_truco/images/cards: 1.png to 40.png
# (the server's card ids: (rank - 1) * 4 + suit, ranks 4 5 6 7 Q J K A 2 3,
# suits ouros, espadas, copas, paus) and back.png, 50 x 70 each, on worn
# parchment so they sit with the client's windows.
#
#   /usr/bin/python3.12 tools/truco/build_cards.py modules/game_truco/images/cards
import os
import sys

from PIL import Image, ImageDraw, ImageFont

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


os.makedirs(OUT, exist_ok=True)
for rank in range(10):
    for suit in range(4):
        card(rank, suit).save(os.path.join(OUT, "%d.png" % (rank * 4 + suit + 1)))
back().save(os.path.join(OUT, "back.png"))
print("41 cards in", OUT)
