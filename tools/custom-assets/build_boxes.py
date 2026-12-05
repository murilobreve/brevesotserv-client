"""The task boss's boxes (the server's scripts/task_boxes, items 60200-60229):
their 32x32 pictures, put in the custom asset pack and in the server's
appearances, without touching anything else.

Usage (needs pillow, numpy, protobuf; appearances_pb2.py in <pb2 dir>, made by
  python3 -m grpc_tools.protoc -I ../../src/protobuf --python_out=<pb2 dir> appearances.proto):
  python3 build_boxes.py <pb2 dir> ../../data/things/custom ../../data/things/1525 <server>/data/items/appearances.dat [--sheet out.png]

The owner (2026-12-05): "pode fazer as sprites novas, os ícones diferentes dos
baús". Each box is the official open supply crate (21155; art/boxes/crate.pix,
its colours as letters, pixel.py) with the official item of its kind standing
in it, hidden by the crate's south and east walls and showing above its north
rim: recognisable at a glance by the item, drawn by Tibia's own artists. The
level is the crate: I the official pale wood, II dark wood with silver edges,
III ebony with gold edges; the plaque on its south face is bronze, silver or
gold with one, two or three marks. Nothing is scaled or repainted: the item is
pasted pixel for pixel, the crate's letters change colour.

An item behaves as the official surprise cube (23488: usable, pickupable)
made stackable, with no market or NPC data (the server never buys a box).
Running it again replaces the boxes: their sheet (sprites-boxes-*) and their
items in both appearances. build_mounts.py rewrites the whole pack: run this
after it, as build_props.py.

The server also needs the items in data/items/items.xml (their names) and
scripts/task_boxes/00_config.lua (their order: FIRST + place).
"""
import hashlib
import json
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.join(HERE, 'art', 'boxes')
sys.path.insert(0, os.path.join(HERE, '..', 'spriter'))
from pack_outfits import sheet_bytes  # noqa: E402

PREFIX = 'sprites-boxes-'
FIRST = 60200
REF = 23488  # surprise cube: its flags
LEVELS = ('I', 'II', 'III')

# the crate's inside (x0, y0, x1, y1): an item shows here and above/left of
# it; the south wall (rows past y1) and the east wall (columns past x1) hide it
INSIDE = (5, 6, 21, 22)

# the crate's letters (art/boxes/crate.pix) by level: the light ones are the
# edges (they become the metal), the others the wood
WOOD = {
    'I': {},
    'II': {'O': 'd8dce0', 'N': 'a4aab0', 'M': '7c7f84', 'L': '7a4a2c', 'J': '5e3820', 'I': '552f1a', 'G': '45250f', 'E': '3a1f0c', 'C': '2e1807'},
    'III': {'O': 'ffe680', 'N': 'e0b030', 'M': 'a87a1c', 'L': '5a3a48', 'J': '48283a', 'I': '42223a', 'G': '361a2c', 'E': '2c1424', 'C': '221018'},
}
PLAQUE = {'I': ('b07038', '7a4a20'), 'II': ('e8ecf0', '9aa0a8'), 'III': ('fff090', 'd0a020')}

# what stands in each kind's crate: (official item, where the bottom right
# of its picture goes); in the order of the server's TaskBoxConfig.boxes
KINDS = [
    ('wand', [(3071, 25, 26)]),  # wand of inferno
    ('rod', [(3067, 24, 26)]),  # hailstorm rod
    ('melee', [(3318, 15, 25), (7385, 26, 24)]),  # knight axe, crimson sword
    ('distance', [(3349, 25, 25)]),  # crossbow
    ('helmet', [(3392, 22, 26)]),  # royal helmet
    ('armor', [(3357, 25, 27)]),  # plate armor
    ('boots', [(3079, 23, 25)]),  # boots of haste
    ('shield', [(3416, 22, 27)]),  # dragon shield
    ('jewel', [(3055, 18, 22), (3006, 22, 23)]),  # platinum amulet, ring of the sky
]
# the special ones, one level each: (key, level of its crate, items)
SPECIAL = [
    ('mystery', 'II', 'question'),
    ('supply', 'I', [(268, 15, 19), (266, 22, 24)]),  # mana and health potions
    ('rarity', 'III', [(37110, 15, 18), (37110, 21, 22)]),  # exalted cores
]

# the Misteriosa's mark: a question mark in gold, outlined
QUESTION = [
    '..KKKKK..',
    '.KYYYYYK.',
    'KYYKKKYYK',
    'KYK...KYK',
    '.K...KYYK',
    '....KYYK.',
    '...KYYK..',
    '...KYK...',
    '...KKK...',
    '...KYK...',
    '...KYK...',
    '...KKK...',
]


def hexc(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def load_pix(path):
    palette, grid, part = {}, [], None
    for line in open(path, encoding='utf-8'):
        line = line.rstrip('\n')
        if line.startswith('# palette'):
            part = 'palette'
        elif line.startswith('# grid'):
            part = 'grid'
        elif not line.strip() or line.startswith('#'):
            continue
        elif part == 'palette':
            letter, colour = line.split()[:2]
            palette[letter] = hexc(colour)
        elif part == 'grid':
            grid.append(line)
    return palette, grid


def crate(level):
    palette, grid = load_pix(os.path.join(ART, 'crate.pix'))
    palette = dict(palette)
    for letter, colour in WOOD[level].items():
        palette[letter] = hexc(colour)
    a = np.zeros((32, 32, 4), np.uint8)
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch != '.':
                a[y, x, :3] = palette[ch]
                a[y, x, 3] = 255
    # the inside: empty and in shadow, darker by the north and west walls
    x0, y0, x1, y1 = INSIDE
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            a[y, x, :3] = palette['C'] if (y < y0 + 2 or x < x0 + 2) else palette['E']
    # the plaque of the south face: its metal and the level's marks
    hi, lo = (hexc(c) for c in PLAQUE[level])
    for x in range(17, 22):
        a[26, x, :3] = hi
        a[27, x, :3] = hi
    a[27, 17, :3] = lo
    a[27, 21, :3] = lo
    for x in {'I': [19], 'II': [18, 20], 'III': [18, 19, 20]}[level]:
        a[27, x, :3] = (40, 20, 10)
    return a


def stand(a, picture, ax, ay):
    """the official item in the crate: its picture's bottom right at (ax, ay),
    hidden past the inside's south and east sides"""
    b = np.array(picture.convert('RGBA'))
    ys, xs = np.where(b[..., 3] >= 128)
    dx, dy = ax - xs.max(), ay - ys.max()
    for y, x in zip(ys, xs):
        X, Y = x + dx, y + dy
        if 0 <= X <= INSIDE[2] and 0 <= Y <= INSIDE[3]:
            a[Y, X] = b[y, x]


def question(a):
    colours = {'K': (40, 20, 10, 255), 'Y': (255, 214, 64, 255)}
    top, left = 8, 9
    for y, row in enumerate(QUESTION):
        for x, ch in enumerate(row):
            if ch in colours:
                a[top + y, left + x] = colours[ch]


def pictures(official):
    """[(key, picture)] in item id order"""
    out = []
    for kind, parts in KINDS:
        for n, level in enumerate(LEVELS):
            a = crate(level)
            for item, ax, ay in parts:
                stand(a, official(item), ax, ay)
            out.append(('%s%d' % (kind, n + 1), Image.fromarray(a)))
    for key, level, parts in SPECIAL:
        a = crate(level)
        if parts == 'question':
            question(a)
        else:
            for item, ax, ay in parts:
                stand(a, official(item), ax, ay)
        out.append((key, Image.fromarray(a)))
    return out


def make_box(A, ref, item_id, name, sprite_id):
    o = A.Appearance()
    o.CopyFrom(ref)
    o.id = item_id
    o.name = name
    for field in ('market', 'npcsaledata', 'cyclopediaitem'):
        o.flags.ClearField(field)
    o.flags.cumulative = True
    o.flags.take = True
    o.flags.usable = True
    del o.frame_group[1:]
    info = o.frame_group[0].sprite_info
    del info.sprite_id[:]
    info.sprite_id.append(sprite_id)
    info.pattern_width = info.pattern_height = info.pattern_depth = info.layers = 1
    info.ClearField('animation')
    return o


def sheet_png(pics, out):
    img = Image.new('RGBA', (len(pics) * 36 + 4, 40), (40, 40, 40, 255))
    for n, (_, pic) in enumerate(pics):
        img.alpha_composite(pic, (4 + n * 36, 4))
    img.resize((img.width * 3, img.height * 3), Image.NEAREST).save(out)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    pb2_dir, pack_dir, official_dir, server_dat = args[:4]
    sys.path.insert(0, pb2_dir)
    import appearances_pb2 as A
    from tibia_sprites import TibiaSprites

    sprites = TibiaSprites(official_dir, pb2_dir)

    def official(item):
        info = sprites.objects[item].frame_group[0].sprite_info
        return sprites.sprite(info.sprite_id[0]).convert('RGBA')

    pics = pictures(official)
    if '--sheet' in sys.argv:
        sheet_png(pics, sys.argv[sys.argv.index('--sheet') + 1])

    catalog_path = os.path.join(pack_dir, 'catalog-content.json')
    catalog = json.load(open(catalog_path))
    dat_name = next(e['file'] for e in catalog if e['type'] == 'appearances')
    pack = A.Appearances()
    pack.ParseFromString(open(os.path.join(pack_dir, dat_name), 'rb').read())
    for entry in [e for e in catalog if e['type'] == 'sprite' and e['file'].startswith(PREFIX)]:
        catalog.remove(entry)
        path = os.path.join(pack_dir, entry['file'])
        if os.path.exists(path):
            os.remove(path)
    ids = {FIRST + n for n in range(len(pics))}
    kept = [o for o in pack.object if o.id not in ids]
    del pack.object[:]
    pack.object.extend(kept)

    ref = sprites.objects[REF]
    server = A.Appearances()
    server.ParseFromString(open(server_dat, 'rb').read())
    server_ref = next(o for o in server.object if o.id == REF)

    first = max(e['lastspriteid'] for e in catalog if e['type'] == 'sprite') + 1
    client_boxes, server_boxes = [], []
    for n, (key, _) in enumerate(pics):
        client_boxes.append(make_box(A, ref, FIRST + n, key + ' box', first + n))
        server_boxes.append(make_box(A, server_ref, FIRST + n, key + ' box', first + n))

    data = sheet_bytes([pic for _, pic in pics], 32)
    name = PREFIX + hashlib.sha256(data).hexdigest()[:16] + '.bmp.lzma'
    open(os.path.join(pack_dir, name), 'wb').write(data)
    catalog.append({'type': 'sprite', 'file': name, 'spritetype': 0, 'firstspriteid': first,
                    'lastspriteid': first + len(pics) - 1, 'area': 32})
    pack.object.extend(client_boxes)
    open(os.path.join(pack_dir, dat_name), 'wb').write(pack.SerializeToString())
    json.dump(catalog, open(catalog_path, 'w'), indent=2)

    kept = [o for o in server.object if o.id not in ids]
    del server.object[:]
    server.object.extend(kept)
    server.object.extend(server_boxes)
    open(server_dat, 'wb').write(server.SerializeToString())
    print('ok', len(pics), 'boxes, sprites', first, '-', first + len(pics) - 1, name)


if __name__ == '__main__':
    main()
