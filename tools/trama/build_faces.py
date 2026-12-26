"""The framed pictures of the Opus's big bonuses (modules/game_trama/images/
z<n>/face_<sector>_<slot>.png): the picture of icons.lua cut to a hexagon like
its cell's and set in a metal frame, gold for a Grande Mito, steel for a Mito,
one file per zoom step at its final size (board.lua never scales it). The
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
# for a Grande and for a Mito. 32 is the art's own 64 px across: untouched
SIZES = {1: ((12, 2), (10, 1.6)), 2: ((22, 3.4), (18, 2.6)), 3: ((32, 5), (27, 3.6))}
METAL = {
    'G': ((255, 226, 140), (196, 138, 52), (96, 60, 22)),
    'M': ((214, 210, 204), (132, 126, 120), (58, 54, 52)),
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
    return Image.open(os.path.join(OUT, 'sigil_' + rest + '.png')).convert('RGBA')


def face(name, kind, rest, z, rank):
    r, rim = SIZES[z][0 if rank == 'G' else 1]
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
    art = picture(kind, rest)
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
        if z < 3 or kind != 'sigil' and rank == 'M':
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
        if slot[0] == 'J':  # a vow's round seal is its own frame
            continue
        for z in SIZES:
            face(sector + '_' + slot, kind, rest, z, 'G' if slot[0] in 'GH' else 'M')
            n += 1
    print('wrote', n, 'faces')


if __name__ == '__main__':
    main()
