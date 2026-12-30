"""What the quest A Segunda Mensagem brings (the server's scripts/lib/signal_quest.lua): its machines and the
Messenger, the game's own creatures in other colours, the Baú do Buraco Negro (item 60290) and the Mochila do
Buraco Negro (60291: both were 60241 and 60242 until main took those numbers), put in the custom asset pack and in the server's appearances, without touching anything else.

  python3 build_signal.py <pb2 dir> ../../data/things/custom ../../data/things/1525 <server>/data/items/appearances.dat [--sheet out.png]

(from tools/custom-assets; the needs of build_boxes.py). An outfit keeps every frame, step and time of the one it
comes from: only its colours change, by a rule of RECIPES. Running it again replaces them (sprites-signal-*).
build_mounts.py rewrites the whole pack: run this after it. The chest is
made as build_chests.py makes the cases (tools/mythos-art/chests/source/blackhole-mini.webp).
"""
import hashlib
import json
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'spriter')]
from build_boxes import REF, make_box  # noqa: E402
from build_chests import picture as chest_picture  # noqa: E402
from pack_outfits import sheet_bytes  # noqa: E402

PREFIX = 'sprites-signal-'
CHEST = 60290
BACKPACK, BACKPACK_FROM = 60291, 2870
# the lights of each, from the darkest to the brightest
CYAN = ((4, 14, 30), (8, 84, 130), (32, 190, 226), (206, 255, 255))
MAGENTA = ((22, 4, 28), (112, 14, 110), (228, 48, 190), (255, 214, 250))
GOLD = ((14, 7, 2), (124, 52, 6), (246, 160, 32), (255, 246, 214))
# looktype here: (the game's, its name, the light, how bright its metal stays, how strong a colour is a light)
RECIPES = {
    4760: (605, 'Echo Drone', CYAN, .62, .42),
    4761: (600, 'Echo Sentinel', CYAN, .62, .52),
    4762: (326, 'Echo Breaker', CYAN, .70, .45),
    4763: (326, 'Hollow Machine', MAGENTA, .55, .45),
    4764: (326, 'The Messenger', GOLD, .38, .45),
    4765: (879, 'The Messenger freed', GOLD, .45, .45),
}


def ramp(colors, t):
    t = np.clip(t, 0, 1)[..., None] * (len(colors) - 1)
    low = np.clip(np.floor(t).astype(int), 0, len(colors) - 2)
    table = np.float32(colors)
    return table[low[..., 0]] * (1 - (t - low)) + table[low[..., 0] + 1] * (t - low)


def recolour(picture, recipe):
    source, _, light, metal, strong = recipe
    a = np.array(picture.convert('RGBA'))
    rgb = a[..., :3].astype(np.float32)
    high, low = rgb.max(-1), rgb.min(-1)
    sat = (high - low) / np.maximum(high, 1)
    value = rgb @ np.float32([.30, .52, .18]) / 255
    glows = sat > strong
    if source in (605, 600):  # brown and brass are metal here: only the green glass glows
        glows &= (rgb[..., 1] > rgb[..., 0] * 1.06) & (high > 60)
    gray = (value * metal * 255)[..., None] * np.float32([.90, .97, 1.12])
    # (the war golem is fire all over: most of it goes dark, and what burns brightest stays lit)
    lit = ramp(light, value ** 2.1 * 2.5 if source == 326 else value * (1.5 if source == 879 else 1.35) + .06)
    out = np.where(glows[..., None], lit, gray)
    a[..., :3] = np.where(a[..., 3:] > 0, np.clip(out, 0, 255), a[..., :3]).astype(np.uint8)
    # (the pack's key colour is not a colour of the game)
    key = (a[..., 0] == 255) & (a[..., 1] == 0) & (a[..., 2] == 255) & (a[..., 3] > 0)
    a[key] = (254, 0, 254, 255)
    return Image.fromarray(a)


def backpack(picture):
    """The grey backpack in black, with the hole and its disc on the flap."""
    a = np.array(picture.convert('RGBA'))
    solid = a[..., 3] > 0
    value = a[..., :3].astype(np.float32).mean(-1) / 255
    a[..., :3] = np.clip((value ** 1.5 * 118)[..., None] * np.float32([.92, .94, 1.1]) + 6, 0, 255).astype(np.uint8)
    ys, xs = np.where(solid)
    cx, cy = (xs.min() + xs.max()) / 2 - 2.5, (ys.min() + ys.max()) / 2 + 3.5
    y, x = np.mgrid[0:a.shape[0], 0:a.shape[1]].astype(np.float32)
    u, v = x - cx, y - cy
    r = np.hypot(u, v)
    ring = np.exp(-((r - 4.6) / .85) ** 2)
    disc = np.exp(-((v + u * .32) / .75) ** 2) * (np.abs(u) < 8.4) * np.clip((9 - np.abs(u)) / 3, 0, 1)
    disc = np.where((r < 4) & (v < .4), 0, disc)
    light = np.clip(np.maximum(ring, disc) * (1 - .25 * np.sign(u) * np.abs(u) / 9), 0, 1)
    a[(r < 4) & solid, :3] = (3, 3, 6)
    on = solid & (light > .3)
    a[on, :3] = ramp(GOLD, .30 + light * .66)[on].astype(np.uint8)
    return Image.fromarray(a)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    out = sys.argv[sys.argv.index('--sheet') + 1] if '--sheet' in sys.argv else None
    if out:
        args.remove(out)
    pb2_dir, pack_dir, official_dir, server_dat = args[:4]
    sys.path.insert(0, pb2_dir)
    import appearances_pb2 as A
    from tibia_sprites import TibiaSprites

    official = TibiaSprites(official_dir, pb2_dir)
    if out:
        big = Image.new('RGBA', (len(RECIPES) * 200 + 200, 400), (70, 74, 70, 255))
        for n, recipe in enumerate(RECIPES.values()):
            for row, way in enumerate((2, 1)):
                pic = recolour(official.outfit_frame(recipe[0], way), recipe)
                big.alpha_composite(pic.resize((192, 192), Image.NEAREST), (n * 200, row * 200))
        pic = backpack(official.sprite(official.objects[BACKPACK_FROM].frame_group[0].sprite_info.sprite_id[0]))
        big.alpha_composite(pic.resize((160, 160), Image.NEAREST), (len(RECIPES) * 200 + 10, 10))
        big.alpha_composite(pic, (len(RECIPES) * 200 + 60, 220))
        big.save(out)
        return

    catalog_path = os.path.join(pack_dir, 'catalog-content.json')
    catalog = json.load(open(catalog_path))
    dat_name = next(e['file'] for e in catalog if e['type'] == 'appearances')
    for entry in [e for e in catalog if e['type'] == 'sprite' and e['file'].startswith(PREFIX)]:
        catalog.remove(entry)
        if os.path.exists(os.path.join(pack_dir, entry['file'])):
            os.remove(os.path.join(pack_dir, entry['file']))
    first = max(e['lastspriteid'] for e in catalog if e['type'] == 'sprite') + 1

    pictures, places = {64: [], 32: []}, {}

    def place(picture):
        if picture.width not in pictures or picture.width != picture.height:
            sys.exit('a sprite of %d x %d' % picture.size)
        key = (picture.width, hashlib.sha1(picture.tobytes()).digest())
        if key not in places:
            places[key] = (picture.width, len(pictures[picture.width]))
            pictures[picture.width].append(picture)
        return places[key]

    outfits, wanted = [], []
    for look, recipe in RECIPES.items():
        thing = A.Appearance()
        thing.CopyFrom(official.outfits[recipe[0]])
        thing.id = look
        thing.name = recipe[1].encode() if isinstance(thing.name, bytes) else recipe[1]
        for group in thing.frame_group:
            for index, sprite in enumerate(group.sprite_info.sprite_id):
                wanted.append((group.sprite_info, index, place(recolour(official.sprite(sprite), recipe))))
        outfits.append(thing)
    server = A.Appearances()
    server.ParseFromString(open(server_dat, 'rb').read())
    bags = []
    for ref in (official.objects[BACKPACK_FROM], next(o for o in server.object if o.id == BACKPACK_FROM)):
        thing = A.Appearance()
        thing.CopyFrom(ref)
        thing.id = BACKPACK
        thing.name = b'black hole backpack' if isinstance(thing.name, bytes) else 'black hole backpack'
        for field in ('market', 'npcsaledata', 'cyclopediaitem'):
            thing.flags.ClearField(field)
        info = thing.frame_group[0].sprite_info
        for index, sprite in enumerate(official.objects[BACKPACK_FROM].frame_group[0].sprite_info.sprite_id):
            wanted.append((info, index, place(backpack(official.sprite(sprite)))))
        chest = make_box(A, official.objects[REF] if not bags else next(o for o in server.object if o.id == REF), CHEST, 'black hole chest', 0)
        chest.flags.market.category = A.ITEM_CATEGORY_OTHERS
        chest.flags.market.trade_as_object_id = chest.flags.market.show_as_object_id = CHEST
        info = chest.frame_group[0].sprite_info
        for index in range(len(info.sprite_id)):
            wanted.append((info, index, place(chest_picture('blackhole'))))
        bags.append((thing, chest))

    start = {64: first, 32: first + len(pictures[64])}
    for info, index, (size, at) in wanted:
        info.sprite_id[index] = start[size] + at
    for size, a_sheet, kind in ((64, 36, 3), (32, 144, 0)):
        for at in range(0, len(pictures[size]), a_sheet):
            chunk = pictures[size][at:at + a_sheet]
            data = sheet_bytes(chunk, size)
            name = PREFIX + hashlib.sha256(data).hexdigest()[:16] + '.bmp.lzma'
            open(os.path.join(pack_dir, name), 'wb').write(data)
            catalog.append({'type': 'sprite', 'file': name, 'spritetype': kind, 'firstspriteid': start[size] + at,
                            'lastspriteid': start[size] + at + len(chunk) - 1, 'area': size})

    pack = A.Appearances()
    pack.ParseFromString(open(os.path.join(pack_dir, dat_name), 'rb').read())
    for book, bag in ((pack, bags[0]), (server, bags[1])):
        for kind, new, mine in ((book.outfit, outfits, set(RECIPES)), (book.object, list(bag), {CHEST, BACKPACK})):
            kept = [o for o in kind if o.id not in mine]
            del kind[:]
            kind.extend(kept + new)
    open(os.path.join(pack_dir, dat_name), 'wb').write(pack.SerializeToString())
    json.dump(catalog, open(catalog_path, 'w'), indent=2)
    open(server_dat, 'wb').write(server.SerializeToString())
    print('ok', len(outfits), 'outfits,', len(pictures[64]), '+', len(pictures[32]), 'sprites from', first)


if __name__ == '__main__':
    main()
