"""The words of the Bomb Arena, pictures (modules/game_minigame/images/{win,ready,go}.png), the bombs' cousins of football's
gol.png: thick slanted letters full of fire, a dark edge, and behind the winner's and the start's a burst.

    python3 -B tools/minigames/draw_win.py
"""
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..', '..')
OVER = 4
WORDS = (('win', 'VITÓRIA!', 390, 118, 58, True), ('ready', 'PREPARE-SE!', 330, 60, 36, False), ('go', 'VALENDO!', 310, 96, 44, True))


def draw(name, word, W, H, size, burst):
    font = ImageFont.truetype(os.path.join(ROOT, 'data', 'fonts', 'ttf', 'verdana-bold-italic.ttf'), size * OVER)
    w, h = W * OVER, H * OVER
    letters = Image.new('L', (w, h))
    pen = ImageDraw.Draw(letters)
    lean = (3.5 if name == 'go' else 5 if burst else .4) * OVER * size / 58
    # letter by letter: they lean on each other and step up and down
    widths = [font.getlength(c) - lean for c in word]
    scale = min(1, (w - (60 if burst else 24) * OVER) / sum(widths))
    font = font.font_variant(size=int(size * OVER * scale))
    widths = [font.getlength(c) - lean * scale for c in word]
    # the "!" is drawn apart: the font's own closes up under the thickness below and reads as an I
    tall = size * OVER * scale * .78
    last = tall * .36 + 4 * OVER
    widths[-1] = last
    x = (w - sum(widths)) / 2
    for i, c in enumerate(word):
        base = h * .74 + (3 if i % 2 else -3) * OVER * size / 58
        if c != '!':
            pen.text((x, base), c, font=font, fill=255, anchor='ls', stroke_width=2 * OVER, stroke_fill=255)
        else:
            lean_, wide, dot = .2, tall * .30, tall * .27
            foot = base - dot - 9 * OVER * max(.8, size / 58)  # the gap: 5 pixels are left of it under the thickness
            at = lambda u, y: (x + 5 * OVER + u + (base - y) * lean_, y)
            pen.polygon([at(0, base - tall), at(wide, base - tall), at(wide * .74, foot), at(wide * .26, foot)], fill=255)
            pen.polygon([at(wide * .04, base - dot), at(wide * .96, base - dot), at(wide * .92, base + OVER), at(0, base + OVER)], fill=255)
        x += widths[i]
    grow = lambda im, r: im.filter(ImageFilter.GaussianBlur(r * OVER * .6)).point(lambda v: 255 if v > 24 else 0)
    out = Image.new('RGBA', (w, h))
    # the burst: spikes round the word
    pen = ImageDraw.Draw(out)
    rng = np.random.RandomState(5)
    count = 44
    for size, colour in () if not burst else ((1.0, (52, 10, 8, 255)), (.955, (214, 40, 14, 255)), (.86, (255, 122, 20, 255))):
        spikes = []
        r = np.random.RandomState(5)
        for k in range(count):
            a = 2 * np.pi * k / count
            far = (1 if k % 2 else .80) * (.93 + .07 * r.rand()) * size
            spikes.append((w / 2 + np.cos(a) * w * .495 * far, h * .52 + np.sin(a) * h * .485 * far))
        pen.polygon(spikes, fill=colour)
    shadow = grow(letters, 5)
    for dy in range(0, 6):
        out.paste((40, 8, 8, 255), (dy * OVER // 2, dy * OVER), shadow)
    out.paste((40, 8, 8, 255), (0, 0), shadow)
    # the thickness, then the face: from pale yellow above to orange below
    for dy in range(4, 0, -1):
        out.paste((176, 46, 10, 255), (dy * OVER // 2, dy * OVER), letters)
    yy = np.linspace(0, 1, h)[:, None] * np.ones((1, w))
    t = np.clip((yy - .30) / .46, 0, 1)[..., None]
    face = np.where(t < .5, np.array([255, 250, 200]) + (np.array([255, 214, 40]) - np.array([255, 250, 200])) * t * 2, np.array([255, 196, 30]) + (np.array([255, 120, 16]) - np.array([255, 196, 30])) * (t - .5) * 2)
    out.paste(Image.fromarray(face.astype(np.uint8)), (0, 0), letters)
    out = out.resize((W, H), Image.LANCZOS)
    out.quantize(200, method=Image.Quantize.FASTOCTREE).save(os.path.join(ROOT, 'modules', 'game_minigame', 'images', name + '.png'), optimize=True)


if __name__ == '__main__':
    for one in WORDS:
        draw(*one)
