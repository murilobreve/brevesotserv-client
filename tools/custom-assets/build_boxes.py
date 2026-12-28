"""The task boss's boxes (the server's scripts/task_boxes, items 60200-60229):
their 32x32 pictures, put in the custom asset pack and in the server's
appearances, without touching anything else.

Rebuild (from tools/custom-assets; needs pillow, numpy, protobuf; appearances_pb2.py
in <pb2 dir>, made by
  python3 -m grpc_tools.protoc -I ../../src/protobuf --python_out=<pb2 dir> appearances.proto):
  python3 build_boxes.py <pb2 dir> ../../data/things/custom ../../data/things/1525 <server>/data/items/appearances.dat [--sheet out.png]
--sheet also writes the 30 pictures, at 1x on the game's item slot and at 4x.

The owner (2026-12-05): "pode fazer as sprites novas, os ícones diferentes dos
baús"; then, of the first set: "os itens estão desproporcionalmente maiores
que deveriam estar" (the crossbow came out of the crate). So: each box is the
official open supply crate (21155; art/boxes/crate.pix, its colours as
letters) seen from above, empty, with a SMALL picture of its kind lying whole
on its floor, inside the rims: art/boxes/<kind>.pix, drawn by hand (pixel.py)
at 9 to 15 px from the official item, in its palette, black outline, light
from the top left. Nothing is resampled here; the ring of the Joias and the
core of the Raridade are official sprites at their own size (they fit).

The level shows twice: the crate's wood and metal (I the official pale wood,
II walnut with iron edges, III ebony with gold edges) and a dark plate on its
south face with one, two or three rivets of that metal. The three special
boxes keep the official label in that place (no level).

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
CLIENT = os.path.normpath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(HERE, '..', 'spriter'))
from pack_outfits import sheet_bytes  # noqa: E402

PREFIX = 'sprites-boxes-'
FIRST = 60200
REF = 23488  # surprise cube: its flags
LEVELS = ('I', 'II', 'III')

# the crate's floor, inside the rims and the inner faces of the north and west
# walls: (x0, y0, x1, y1); a picture lies centred on it
FLOOR = (5, 6, 21, 22)
CENTRE = (13, 14)

# the crate's letters (art/boxes/crate.pix) by level: the light ones are the
# edges (they become the metal), the others the wood
WOOD = {
    'I': {},
    'II': {'O': 'd8dce0', 'N': 'a4aab0', 'M': '7c7f84', 'L': '7a4a2c', 'J': '5e3820', 'I': '552f1a', 'G': '45250f', 'E': '3a1f0c', 'C': '2e1807'},
    'III': {'O': 'ffe680', 'N': 'e0b030', 'M': 'a87a1c', 'L': '5a3a48', 'J': '48283a', 'I': '42223a', 'G': '361a2c', 'E': '2c1424', 'C': '221018'},
}
# the rivets' metal: (light, mid, shadow)
RIVET = {'I': ('f0b070', 'c07838', '6a3a14'), 'II': ('ffffff', 'b8bec6', '5e646c'), 'III': ('fff4a0', 'f0c030', '8a5c08')}
PLATE = ((40, 22, 8), (18, 10, 3))  # the plate: its face, its rim

# what lies in each kind's crate, in the order of the server's TaskBoxConfig.boxes:
# 'name' is art/boxes/name.pix, a number an official item at its own size
KINDS = [
    ('wand', 'wand'),  # wand of inferno
    ('rod', 'rod'),  # hailstorm rod
    ('melee', 'melee'),  # a sword over an axe: swords, axes, clubs
    ('distance', 'distance'),  # crossbow
    ('helmet', 'helmet'),  # royal helmet
    ('armor', 'armor'),  # plate armor
    ('boots', 'boots'),  # boots of haste
    ('shield', 'shield'),  # a red heater shield
    ('jewel', 3006),  # ring of the sky
]
# the special ones, one crate each: (key, wood of its crate, picture)
SPECIAL = [
    ('mystery', 'II', 'mystery'),
    ('supply', 'I', 'supply'),  # mana and health potions
    ('rarity', 'III', 'rarity'),  # an exalted core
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


def pix_image(name):
    palette, grid = load_pix(os.path.join(ART, name + '.pix'))
    a = np.zeros((len(grid), len(grid[0]), 4), np.uint8)
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch != '.':
                a[y, x, :3] = palette[ch]
                a[y, x, 3] = 255
    return a


def trimmed(picture):
    """an official sprite cut to its opaque pixels, nothing scaled"""
    a = np.array(picture.convert('RGBA'))
    a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
    ys, xs = np.where(a[..., 3] > 0)
    return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def crate(wood, rivets):
    """the empty crate in its level's wood; rivets: their metal's level, or
    None for the official label"""
    palette, grid = load_pix(os.path.join(ART, 'crate.pix'))
    palette = dict(palette)
    for letter, colour in WOOD[wood].items():
        palette[letter] = hexc(colour)
    a = np.zeros((32, 32, 4), np.uint8)
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch != '.':
                a[y, x, :3] = palette[ch]
                a[y, x, 3] = 255
    # the floor: boards running east-west, in the shadow of the north and
    # west walls (light from the top left)
    x0, y0, x1, y1 = FLOOR
    board = np.array(palette['C'])
    dark = (board * 0.7).astype(np.uint8)
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            shade = y < y0 + 2 or x < x0 + 2
            seam = (y - y0) % 4 == 3
            a[y, x, :3] = dark if (shade or seam) else board
    if rivets is None:
        return a
    # the plate on the south face, over the official label, and its rivets
    face, rim = PLATE
    for y in range(25, 29):
        for x in range(12 + (y - 25), 23 + (y - 25)):
            a[y, x, :3] = rim if y in (25, 28) or x in (12 + (y - 25), 22 + (y - 25)) else face
    light, mid, dark = (hexc(c) for c in RIVET[rivets])
    for cx in {'I': [17], 'II': [15, 19], 'III': [14, 17, 20]}[rivets]:
        a[26, cx, :3], a[26, cx + 1, :3] = light, mid
        a[27, cx + 1, :3], a[27, cx + 2, :3] = mid, dark
    return a


def lay(a, b):
    """a picture lying on the crate's floor, centred, with its shadow down and right"""
    h, w = b.shape[:2]
    left, top = CENTRE[0] - w // 2, CENTRE[1] - h // 2
    x0, y0, x1, y1 = FLOOR
    assert left >= x0 - 1 and top >= y0 - 1 and left + w - 1 <= x1 and top + h - 1 <= y1, (w, h)
    shadow = (np.array(a[CENTRE[1], CENTRE[0], :3], float) * 0.55).astype(np.uint8)
    for y in range(h):
        for x in range(w):
            X, Y = left + x + 1, top + y + 1
            if b[y, x, 3] and X <= x1 and Y <= y1 and not (y + 1 < h and x + 1 < w and b[y + 1, x + 1, 3]):
                a[Y, X, :3] = shadow
    for y in range(h):
        for x in range(w):
            if b[y, x, 3]:
                a[top + y, left + x] = b[y, x]


def pictures(official):
    """[(key, picture)] in item id order"""
    def art(what):
        return trimmed(official(what)) if isinstance(what, int) else pix_image(what)

    out = []
    for kind, what in KINDS:
        for n, level in enumerate(LEVELS):
            a = crate(level, level)
            lay(a, art(what))
            out.append(('%s%d' % (kind, n + 1), Image.fromarray(a)))
    for key, wood, what in SPECIAL:
        a = crate(wood, None)
        lay(a, art(what))
        out.append((key, Image.fromarray(a)))
    return out


def make_box(A, ref, item_id, name, sprite_id):
    o = A.Appearance()
    o.CopyFrom(ref)
    o.id = item_id
    o.name = name.encode() if isinstance(o.name, bytes) else name  # (as the pb2 in use has it)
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
    """the boxes by kind (columns) and level (rows): at 1x on the game's item
    slot (data/images/ui/item.png), and at 4x"""
    slot = Image.open(os.path.join(CLIENT, 'data', 'images', 'ui', 'item.png')).convert('RGBA')
    cols = 10
    small = Image.new('RGBA', (cols * 36 + 4, 3 * 36 + 4), (24, 24, 24, 255))
    big = Image.new('RGBA', (cols * 132 + 4, 3 * 132 + 4), (40, 40, 40, 255))
    for n, (_, pic) in enumerate(pics):
        c, r = (n // 3, n % 3) if n < 27 else (9, n - 27)
        small.alpha_composite(slot, (2 + c * 36, 2 + r * 36))
        small.alpha_composite(pic, (3 + c * 36, 3 + r * 36))
        big.alpha_composite(pic.resize((128, 128), Image.NEAREST), (4 + c * 132, 4 + r * 132))
    img = Image.new('RGBA', (big.width, small.height + big.height + 8), (40, 40, 40, 255))
    img.alpha_composite(small, (0, 0))
    img.alpha_composite(big, (0, small.height + 8))
    img.save(out)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if '--sheet' in sys.argv:
        args.remove(sys.argv[sys.argv.index('--sheet') + 1])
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
