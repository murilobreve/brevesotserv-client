"""The framed pictures of the Opus's big bonuses (modules/game_trama/images/
z<n>/face_<sector>_<slot>.png): the picture of icons.lua cut to a hexagon like
its cell's and set in a metal frame, gold for a Grande Mito, steel for a Mito,
copper for a vow, a thin iron line for a small bonus, one file per zoom step at its final size (board.lua never scales it). The
owner, 2026-12-26: the square picture had no frame and sat off the centre. Run
from the repository root after make_icons.lua (needs Pillow):

    python3 tools/trama/build_faces.py
"""
import math
import os
import re

from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
CLIENT = os.path.normpath(os.path.join(HERE, '..', '..'))
OUT = os.path.join(CLIENT, 'modules', 'game_trama', 'images')
SS = 8
# zoom step: the picture's hexagon (centre to vertex) and the frame round it,
# for a Grande, a Mito and a small one. 32 is the art's own 64 px across: untouched
SIZES = {1: ((12, 2), (10, 1.6), (8, 1)), 2: ((22, 3.4), (18, 2.6), (15, 1.5)), 3: ((32, 5), (27, 3.6), (22, 2))}
METAL = {
    'G': ((255, 226, 140), (196, 138, 52), (96, 60, 22)),
    'M': ((214, 210, 204), (132, 126, 120), (58, 54, 52)),
    'J': ((248, 176, 112), (190, 98, 44), (88, 38, 18)),  # a vow: copper
    'C': ((134, 124, 112), (84, 77, 70), (40, 36, 34)),
}
TINT = {'fortuna': (24, 74, 70), 'coracao': (78, 66, 44)}


def hexa(c, r):
    return [(c[0] + r * math.cos(math.radians(60 * i)), c[1] + r * math.sin(math.radians(60 * i))) for i in range(6)]


def spells():
    """words -> index of the 32 px spell icon, from the client's own list"""
    text = open(os.path.join(CLIENT, 'modules', 'gamelib', 'spells.lua'), encoding='latin-1').read()
    out = {}
    for m in re.finditer(r"words = '([^']+)'[^\n]*?clientId = (\d+)|clientId = (\d+)[^\n]*?words = '([^']+)'", text):
        words, cid = (m[1], m[2]) if m[1] else (m[4], m[3])
        out.setdefault(words, int(cid))
    return out


def picture(kind, rest):
    if kind == 'asc':
        img = Image.open(os.path.join(CLIENT, 'modules/game_ascensao/images', rest + '.png')).convert('RGBA')
        if img.width != 64:  # (a ring of 96: its middle is the picture)
            m = (img.width - 64) // 2
            box = img.getbbox()
            img = img.crop(box) if box and box[2] - box[0] < img.width else img.crop((m, m, m + 64, m + 64))
        box = img.getbbox()
        if box and box[2] - box[0] < 60:
            img = img.crop(box)
        return img.resize((64, 64), Image.NEAREST if 64 % img.width == 0 else Image.LANCZOS)
    if kind == 'spell':
        sheet = Image.open(os.path.join(CLIENT, 'data/images/game/spells/spell-icons-32x32.png')).convert('RGBA')
        cid = spells()[rest]
        per = sheet.width // 32
        x, y = cid % per * 32, cid // per * 32
        return sheet.crop((x, y, x + 32, y + 32)).resize((64, 64), Image.NEAREST)
    if kind == 'art':
        return Image.open(os.path.join(HERE, 'pictures', rest + '.png')).convert('RGBA')
    return Image.open(os.path.join(OUT, 'sigil_' + rest + '.png')).convert('RGBA')


# brown on brown ran together at the board's size: the subject lit, the rest let
# go (how much, and what the light is)
LIT = {'knight_G1': (0.9, (255, 236, 214)), 'monk_G1': (0.6, (255, 226, 190))}


def lit(art, name):
    """darker away from the middle, brighter and warmer where it is already light"""
    if name not in LIT:
        return art
    k, tone = LIT[name]
    out = art.copy()
    px = out.load()
    for y in range(out.height):
        for x in range(out.width):
            r, g, b, a = px[x, y]
            v = (0.3 * r + 0.59 * g + 0.11 * b) / 255
            far = math.hypot(x - out.width / 2, y - out.height / 2) / (out.width / 2)
            gain = 0.45 + 1.35 * min(1, max(0, (v - 0.18) / 0.5)) ** 1.1
            gain *= 1.12 - 0.5 * far * far
            gain = 1 + (gain - 1) * k
            px[x, y] = tuple(min(255, int(c * gain * (0.75 + 0.25 * tone[i] / 255))) for i, c in enumerate((r, g, b))) + (a,)
    return out


def colossus():
    """a stone fist that breaks the ground: the spell's own icon is rubble, which
    at the board's size said nothing"""
    n = 16
    img = Image.new('RGBA', (32 * n, 32 * n), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    def pts(p):
        return [(x * n, y * n) for x, y in p]
    # the light the blow throws up, from the ground
    for k in range(40, 0, -1):
        r = 0.55 * k
        v = 1 - k / 40
        d.ellipse([(16 - r) * n, (24 - r * 0.9) * n, (16 + r) * n, (24 + r * 0.9) * n], fill=(int(38 + 200 * v ** 1.5), int(14 + 96 * v ** 1.7), int(10 + 24 * v ** 2), 255))
    d.rectangle([0, 0, 32 * n, 3 * n], fill=(38, 14, 10, 255))
    for a in range(0, 360, 24):  # rays
        x, y = math.cos(math.radians(a)), math.sin(math.radians(a))
        d.polygon(pts([(16 + 7 * x - 1.1 * y, 23 + 7 * y + 1.1 * x), (16 + 21 * x, 23 + 21 * y), (16 + 7 * x + 1.1 * y, 23 + 7 * y - 1.1 * x)]), fill=(255, 150, 60, 90))
    # the ground, cracked
    d.polygon(pts([(0, 26), (7, 24.4), (16, 25.6), (25, 24.4), (32, 26), (32, 32), (0, 32)]), fill=(52, 40, 36, 255))
    for p in ([(16, 25), (10, 28), (4, 28.4)], [(16, 25), (13, 29), (12, 32)], [(16, 25), (20, 28.6), (20, 32)], [(16, 25), (23, 27.4), (29, 28.6)]):
        d.line(pts(p), fill=(255, 176, 74, 255), width=int(1.1 * n), joint='curve')
    for x, y, r in ((4.4, 19, 1.7), (27.6, 18, 1.9), (7, 13.4, 1.2), (25.6, 12, 1.2), (2.6, 24, 1.3), (29.6, 24, 1.2)):
        d.polygon(pts([(x - r, y + r * 0.4), (x - r * 0.2, y - r), (x + r, y - r * 0.2), (x + r * 0.3, y + r)]), fill=(150, 132, 118, 255), outline=(30, 20, 16, 255))
    # the fist: the arm, the back of the hand, four fingers, the thumb
    line, dark, mid, light, top = (24, 16, 14, 255), (96, 86, 84, 255), (146, 134, 128, 255), (196, 184, 174, 255), (232, 224, 214, 255)

    def block(x1, y1, x2, y2, r=1.4):
        d.rounded_rectangle([(x1 - 0.9) * n, (y1 - 0.9) * n, (x2 + 0.9) * n, (y2 + 0.9) * n], radius=int((r + 0.7) * n), fill=line)
        d.rounded_rectangle([x1 * n, y1 * n, x2 * n, y2 * n], radius=int(r * n), fill=dark)
        d.rounded_rectangle([x1 * n, y1 * n, (x2 - 0.9) * n, (y2 - 1.1) * n], radius=int(r * n), fill=mid)
        d.rounded_rectangle([(x1 + 0.4) * n, (y1 + 0.4) * n, (x2 - 1.8) * n, (y1 + (y2 - y1) * 0.45) * n], radius=int(r * 0.8 * n), fill=light)
        d.rounded_rectangle([(x1 + 0.7) * n, (y1 + 0.5) * n, (x2 - 2.6) * n, (y1 + 1.3) * n], radius=int(0.4 * n), fill=top)
    block(11, -3, 21, 7, 0.8)
    block(9.4, 4.4, 22.6, 7.6, 0.8)
    block(7.6, 8.4, 24.4, 17, 2.2)
    for i in range(4):
        block(7.2 + 4.5 * i, 15.4, 10.9 + 4.5 * i, 23.4, 1.4)
    block(5.6, 12.4, 9, 19, 1.5)
    return img.resize((32, 32), Image.BOX).resize((64, 64), Image.NEAREST)


OWN = {'knight_G2': colossus}


def face(name, kind, rest, z, rank):
    r, rim = SIZES[z]['GMC'.index(rank.replace('J', 'M'))]
    w, h = 2 * math.ceil(r + rim) + 1, 2 * math.ceil((r + rim) * math.sqrt(3) / 2) + 1
    c = (w / 2 * SS, h / 2 * SS)
    light, mid, dark = METAL[rank]
    big = Image.new('RGBA', (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    # the frame: a dark edge, the metal lit from above, a dark line inside
    d.polygon(hexa(c, (r + rim) * SS), fill=(14, 11, 9, 255))
    metal = Image.new('RGBA', big.size, (0, 0, 0, 0))
    md = ImageDraw.Draw(metal)
    for y in range(h * SS):
        t = y / (h * SS)
        a, b, k = (light, mid, t / 0.5) if t < 0.5 else (mid, dark, (t - 0.5) / 0.5)
        md.line([(0, y), (w * SS, y)], fill=tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3)) + (255,))
    mask = Image.new('L', big.size, 0)
    ImageDraw.Draw(mask).polygon(hexa(c, (r + rim * 0.8) * SS), fill=255)
    big.paste(metal, (0, 0), mask)
    if rank == 'G' and z > 1:  # an inner fillet, lit from below
        mask = Image.new('L', big.size, 0)
        ImageDraw.Draw(mask).polygon(hexa(c, (r + rim * 0.36) * SS), fill=255)
        big.paste(metal.transpose(Image.FLIP_TOP_BOTTOM), (0, 0), mask)
    d.polygon(hexa(c, (r + 0.7) * SS), fill=(14, 11, 9, 255))
    img = big.resize((w, h), Image.LANCZOS)
    # the picture, at its own pixels when the size lets it
    art = OWN[name]() if name in OWN else lit(picture(kind, rest), name)
    inner = Image.new('L', big.size, 0)
    ImageDraw.Draw(inner).polygon(hexa(c, (r - 0.2) * SS), fill=255)
    inner = inner.resize((w, h), Image.LANCZOS)
    plate = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    if kind == 'sigil':
        sector = rest.split('_')[0]
        tone = TINT.get(sector, (60, 52, 46))
        pd = ImageDraw.Draw(plate)
        for y in range(h):
            k = 1.15 - 0.7 * y / h
            pd.line([(0, y), (w, y)], fill=tuple(int(v * k) for v in tone) + (255,))
        s = int(r * 1.5)
        art = art.resize((s, s), Image.LANCZOS)
    else:
        s = 2 * r
        if z < 3 or kind != 'sigil' and rank != 'G':
            # (a Mito's window is 54 of the 64: scaled, not cut, or the
            # subject loses its head)
            art = art.resize((s, s), Image.LANCZOS)
    plate.alpha_composite(art, ((w - art.width) // 2, max(0, (h - art.height) // 2)) if art.height <= h else (0, 0)) if art.height <= h else plate.alpha_composite(art.crop((0, (art.height - h) // 2, art.width, (art.height - h) // 2 + h)), ((w - art.width) // 2, 0))
    # a soft shade inside the rim, so the picture sits in the frame
    soft = Image.new('L', big.size, 0)
    ImageDraw.Draw(soft).polygon(hexa(c, (r - rim * 0.7) * SS), fill=255)
    soft = soft.filter(ImageFilter.GaussianBlur(rim * 0.55 * SS)).resize((w, h), Image.LANCZOS)
    shade = Image.new('RGBA', (w, h), (0, 0, 0, 255))
    shade.putalpha(soft.point(lambda v: int((255 - v) * 0.55)))
    plate.alpha_composite(shade)
    plate.putalpha(Image.composite(plate.split()[3], Image.new('L', (w, h), 0), inner))
    base = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    base.alpha_composite(img)
    base.alpha_composite(plate)
    base.save(os.path.join(OUT, 'z%d' % z, 'face_' + name + '.png'))
    return base


def main():
    text = open(os.path.join(CLIENT, 'modules/game_trama/icons.lua'), encoding='utf-8').read()
    n = 0
    for key, kind, rest in re.findall(r"\['([^']+)'\] = '(\w+):([^']+)'", text):
        sector, slot = key.split('/')
        rank = 'G' if slot[0] == 'G' or slot == 'H0' else 'J' if slot[0] == 'J' else 'M' if slot[0] == 'M' or slot in ('F1', 'F2') else 'C'
        for z in SIZES:
            face(re.sub(r'\W', '_', sector) + '_' + slot, kind, rest, z, rank)
            n += 1
    print('wrote', n, 'faces')


if __name__ == '__main__':
    main()
