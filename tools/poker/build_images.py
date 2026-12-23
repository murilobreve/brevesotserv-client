"""The poker's pictures (modules/game_poker/images): the 52 cards, the chips, the dealer's button and the shouts.

    python3 tools/poker/build_images.py cards
    python3 tools/poker/build_images.py sheets <folder with fichas.png, gr1.png, gr2.png>

A card's id is the server's (scripts/lib/poker_rules.lua): (rank - 1) * 4 + suit, ranks 2 to ace, suits ouros, espadas,
copas, paus. cards/<id>.png (60 x 84) lies on the table and is read from afar: one big rank over one big suit;
cards/big/<id>.png (96 x 135) is the player's own hand. The sheets were painted by an image model
(tools/spriter/sheet_prompts/poker.txt), pixels of 7 x 7, and are read back pixel by pixel.
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "..", "modules", "game_poker", "images")
RANKS = ["2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A"]
RED, BLACK = (196, 28, 32), (26, 26, 32)
PAPER, SHADE, EDGE = (250, 247, 238), (222, 216, 200), (30, 26, 24)
FONT = "DejaVuSans-Bold.ttf"
S = 4  # drawn so many times larger and scaled down


def suit(d, which, cx, cy, r):
    color = RED if which in (0, 2) else BLACK
    k = r * 0.56
    if which == 0:
        d.polygon([(cx, cy - r * 1.25), (cx + r * 0.9, cy), (cx, cy + r * 1.25), (cx - r * 0.9, cy)], fill=color)
    elif which == 1:
        d.ellipse([cx - 2 * k, cy - k * 0.5, cx, cy + k * 1.5], fill=color)
        d.ellipse([cx, cy - k * 0.5, cx + 2 * k, cy + k * 1.5], fill=color)
        d.polygon([(cx - 1.86 * k, cy + k * 0.2), (cx + 1.86 * k, cy + k * 0.2), (cx, cy - r * 1.25)], fill=color)
        d.polygon([(cx, cy + k * 0.4), (cx + k * 0.75, cy + r * 1.3), (cx - k * 0.75, cy + r * 1.3)], fill=color)
    elif which == 2:
        d.ellipse([cx - 2 * k, cy - k * 1.6, cx, cy + k * 0.4], fill=color)
        d.ellipse([cx, cy - k * 1.6, cx + 2 * k, cy + k * 0.4], fill=color)
        d.polygon([(cx - 1.86 * k, cy - k * 0.2), (cx + 1.86 * k, cy - k * 0.2), (cx, cy + r * 1.2)], fill=color)
    else:
        k = r * 0.54
        for ox, oy in ((0, -k * 1.1), (-k * 1.05, k * 0.45), (k * 1.05, k * 0.45)):
            d.ellipse([cx + ox - k, cy + oy - k, cx + ox + k, cy + oy + k], fill=color)
        d.polygon([(cx, cy), (cx + k * 0.8, cy + r * 1.3), (cx - k * 0.8, cy + r * 1.3)], fill=color)


def blank(w, h, radius):
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w * S - 1, h * S - 1], radius=radius * S, fill=EDGE)
    d.rounded_rectangle([2 * S, 2 * S, (w - 2) * S - 1, (h - 2) * S - 1], radius=(radius - 2) * S, fill=PAPER)
    d.rounded_rectangle([3 * S, 3 * S, (w - 3) * S - 1, (h - 3) * S - 1], radius=(radius - 3) * S, outline=SHADE, width=S)
    return im, d


def fitted(d, text, size, room):
    while True:
        font = ImageFont.truetype(FONT, size)
        if d.textlength(text, font=font) <= room:
            return font
        size -= 2


def small(rank, which):
    w, h = 60, 84
    im, d = blank(w, h, 9)
    font = fitted(d, RANKS[rank], 44 * S, (w - 14) * S)
    box = d.textbbox((0, 0), RANKS[rank], font=font)  # (a J hangs under its line: every rank is centred as drawn)
    d.text((w * S / 2 - (box[0] + box[2]) / 2, 24 * S - (box[1] + box[3]) / 2), RANKS[rank], font=font, fill=RED if which in (0, 2) else BLACK)
    suit(d, which, w * S / 2, 60 * S, 15 * S)
    return im.resize((w, h), Image.LANCZOS)


def big(rank, which):
    w, h = 96, 135
    im, d = blank(w, h, 10)
    layer = Image.new("RGBA", (30 * S, 46 * S), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    font = fitted(ld, RANKS[rank], 25 * S, 28 * S)
    ld.text((15 * S, 12 * S), RANKS[rank], font=font, fill=RED if which in (0, 2) else BLACK, anchor="mm")
    suit(ld, which, 15 * S, 34 * S, 7 * S)
    im.alpha_composite(layer, (5 * S, 7 * S))
    im.alpha_composite(layer.rotate(180), ((w - 35) * S, (h - 53) * S))
    suit(d, which, w * S / 2, h * S / 2, 22 * S)
    return im.resize((w, h), Image.LANCZOS)


def back(w, h, radius):
    im, d = blank(w, h, radius)
    inset = max(4, w // 12)
    d.rounded_rectangle([inset * S, inset * S, (w - inset) * S - 1, (h - inset) * S - 1], radius=max(1, radius - 5) * S, fill=(150, 26, 34))
    step = w * S / 7
    for row in range(-1, 14):
        for column in range(-1, 9):
            cx, cy = column * step + (row % 2) * step / 2, row * step * 0.8
            if (inset + 3) * S < cx < (w - inset - 3) * S and (inset + 3) * S < cy < (h - inset - 3) * S:
                r = step * 0.24
                d.polygon([(cx, cy - r * 1.3), (cx + r, cy), (cx, cy + r * 1.3), (cx - r, cy)], fill=(232, 190, 96))
    return im.resize((w, h), Image.LANCZOS)


def cards():
    os.makedirs(os.path.join(OUT, "cards", "big"), exist_ok=True)
    for rank in range(13):
        for which in range(4):
            name = "%d.png" % (rank * 4 + which + 1)
            small(rank, which).save(os.path.join(OUT, "cards", name))
            big(rank, which).save(os.path.join(OUT, "cards", "big", name))
    back(60, 84, 9).save(os.path.join(OUT, "cards", "back.png"))
    back(96, 135, 10).save(os.path.join(OUT, "cards", "big", "back.png"))


def pixels(path):
    """a sheet of 7 x 7 squares as one RGBA pixel each (its ground is clear already)"""
    sheet = np.asarray(Image.open(path).convert("RGBA")).astype(np.int16)
    h, w = sheet.shape[0] // 7, sheet.shape[1] // 7
    cells = sheet[: h * 7, : w * 7].reshape(h, 7, w, 7, 4).transpose(0, 2, 1, 3, 4)[:, :, 1:6, 1:6].reshape(h, w, 25, 4)
    out = np.median(cells, axis=2).astype(np.uint8)
    solid = out[..., 3] > 200
    out[~solid] = 0
    out[solid, 3] = 255
    return out


def chips(path):
    names = ["chips1", "chips2", "chips3", "chips4", "chips5", "chips6", "button", "backs"]
    whole = pixels(path)
    os.makedirs(os.path.join(OUT, "chips"), exist_ok=True)
    h, w = whole.shape[0] / 2, whole.shape[1] / 4
    for index, name in enumerate(names):
        x, y = index % 4, index // 4
        cell = Image.fromarray(whole[int(y * h) : int((y + 1) * h), int(x * w) : int((x + 1) * w)], "RGBA")
        cell = cell.crop(cell.getbbox())
        cell.resize((cell.width * 2, cell.height * 2), Image.NEAREST).save(os.path.join(OUT, "chips", name + ".png"))
        print(name, cell.size)


def shouts(path, names):
    """ten words, two a row, each cut out whole (their flames cross the rows) and half as large"""
    from scipy.ndimage import find_objects, label

    sheet = np.asarray(Image.open(path).convert("RGBA")).copy()
    r, g, b = (sheet[..., k].astype(np.int16) for k in range(3))
    # the ground is the magenta that reaches the sheet's edge (a purple burst is not it)
    key, _ = label((np.minimum(r, b) > g + 60) & (np.abs(r - b) < 80) & (np.minimum(r, b) > 110) | (sheet[..., 3] < 128))
    solid = key != key[0, 0]
    marks, count = label(solid, np.ones((3, 3)))
    size = np.bincount(marks.ravel())
    boxes = find_objects(marks)
    middle = [((box[0].start + box[0].stop) / 2, (box[1].start + box[1].stop) / 2) for box in boxes]
    words = [k for k in range(count) if size[k + 1] > 8000]
    assert len(words) == len(names), len(words)
    words.sort(key=lambda k: (int(middle[k][0] / (sheet.shape[0] / 5)), middle[k][1]))
    os.makedirs(os.path.join(OUT, "cries"), exist_ok=True)
    # the loose stars and sparks go with the nearest word
    owner = np.zeros(count + 1, int)
    for k in range(count):
        if size[k + 1] > 12:
            near = min(range(len(words)), key=lambda w: abs(middle[words[w]][0] - middle[k][0]) * 3 + abs(middle[words[w]][1] - middle[k][1]))
            owner[k + 1] = near + 1
    for index, name in enumerate(names):
        part = sheet.copy()
        part[owner[marks] != index + 1] = 0
        image = Image.fromarray(part, "RGBA")
        image = image.crop(image.getbbox())
        image = image.resize((image.width // 2, image.height // 2), Image.LANCZOS)
        image.save(os.path.join(OUT, "cries", name + ".png"))
        print(name, image.size)


def sheets(folder):
    chips(os.path.join(folder, "fichas.png"))
    shouts(os.path.join(folder, "gr1.png"), ["allin", "aumento", "pago", "mesa", "corri", "aposto", "ganhou", "blefe", "quebrou", "dividiu"])
    shouts(os.path.join(folder, "gr2.png"), ["par", "doispares", "trinca", "sequencia", "flush", "fullhouse", "quadra", "straightflush", "royal", "carta"])


if __name__ == "__main__":
    if sys.argv[1] == "cards":
        cards()
    else:
        sheets(sys.argv[2])
