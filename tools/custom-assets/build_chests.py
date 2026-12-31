"""The ten cases monsters drop and the Mythos Key that opens them (the server's
scripts/lib/coin_chests.lua, items 60230-60239 and 60240), and the chest of the week's task
ranking (60241) and those of the events (60242, 60243): their 32x32 pictures, put in the custom asset pack and in the
server's appearances, without touching anything else.

Rebuild (from tools/custom-assets; the needs and <pb2 dir> of build_boxes.py):
  python3 build_chests.py <pb2 dir> ../../data/things/custom ../../data/things/1525 <server>/data/items/appearances.dat [--sheet out.png]

The picture is the painted case's small one (tools/mythos-art/chests:
source/<case>-mini.webp) at 32 px, with hard edges and a dark outline as the
game's items have. An item behaves as the official surprise cube (23488:
usable, pickupable) made stackable, sold on the market of the game (among the
"Others"). The key is a painting of its own (source/key-mini.webp).
Running it again replaces them (sprites-gems-*). build_mounts.py rewrites the
whole pack: run this after it, as build_boxes.py.
"""
import hashlib
import json
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_boxes import REF, make_box  # noqa: E402
from pack_outfits import sheet_bytes  # noqa: E402

SOURCE = os.path.join(HERE, '..', 'mythos-art', 'chests', 'source')
PREFIX = 'sprites-gems-'
FIRST = 60230
GEMS = ('wand', 'weapon', 'distance', 'armor', 'helmet', 'legs', 'boots', 'shield', 'mount', 'utility', 'key', 'champion', 'eventbox', 'eventsilver')
# the week's task ranking's and the events', bound to who wins them: never on the market
NAMES = {'key': 'mythos key', 'champion': 'weekly chest', 'eventbox': 'event chest', 'eventsilver': 'silver event chest'}
UNSOLD = ('champion', 'eventbox', 'eventsilver')


def picture(gem):
    a = Image.open(os.path.join(SOURCE, gem + '-mini.webp')).convert('RGBA')
    a = a.crop(a.getchannel('A').point(lambda v: 255 if v > 96 else 0).getbbox())
    # 30 px at most: one all around for the outline
    k = 30 / max(a.size)
    p = np.asarray(a.convert('RGBa').resize((max(1, round(a.width * k)), max(1, round(a.height * k))), Image.LANCZOS).convert('RGBA')).copy()
    out = np.zeros((32, 32, 4), np.uint8)
    h, w = p.shape[:2]
    y, x = 31 - h, (32 - w) // 2
    p[..., 3] = np.where(p[..., 3] >= 120, 255, 0)
    out[y:y + h, x:x + w][p[..., 3] > 0] = p[p[..., 3] > 0]
    solid = out[..., 3] > 0
    near = np.zeros_like(solid)
    near[1:] |= solid[:-1]
    near[:-1] |= solid[1:]
    near[:, 1:] |= solid[:, :-1]
    near[:, :-1] |= solid[:, 1:]
    out[near & ~solid] = (12, 12, 16, 255)
    return Image.fromarray(out)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    pics = [(gem, picture(gem)) for gem in GEMS]
    if '--sheet' in sys.argv:
        out = sys.argv[sys.argv.index('--sheet') + 1]
        args.remove(out)
        big = Image.new('RGBA', (len(pics) * 200, 200), (60, 60, 60, 255))
        for n, (_, pic) in enumerate(pics):
            big.alpha_composite(pic, (n * 200 + 4, 4))
            big.alpha_composite(pic.resize((160, 160), Image.NEAREST), (n * 200 + 38, 38))
        big.save(out)
    pb2_dir, pack_dir, official_dir, server_dat = args[:4]
    sys.path.insert(0, pb2_dir)
    import appearances_pb2 as A
    from tibia_sprites import TibiaSprites

    official = TibiaSprites(official_dir, pb2_dir)
    catalog_path = os.path.join(pack_dir, 'catalog-content.json')
    catalog = json.load(open(catalog_path))
    dat_name = next(e['file'] for e in catalog if e['type'] == 'appearances')
    pack, server = A.Appearances(), A.Appearances()
    pack.ParseFromString(open(os.path.join(pack_dir, dat_name), 'rb').read())
    server.ParseFromString(open(server_dat, 'rb').read())
    for entry in [e for e in catalog if e['type'] == 'sprite' and e['file'].startswith(PREFIX)]:
        catalog.remove(entry)
        if os.path.exists(os.path.join(pack_dir, entry['file'])):
            os.remove(os.path.join(pack_dir, entry['file']))
    server_ref = next(o for o in server.object if o.id == REF)
    first = max(e['lastspriteid'] for e in catalog if e['type'] == 'sprite') + 1
    for book, ref in ((pack, official.objects[REF]), (server, server_ref)):
        kept = [o for o in book.object if not FIRST <= o.id < FIRST + len(pics)]
        new = [make_box(A, ref, FIRST + n, NAMES.get(gem, gem + ' case'), first + n) for n, (gem, _) in enumerate(pics)]
        for (gem, _), o in zip(pics, new):
            if gem in UNSOLD:
                o.flags.ClearField('market')
                continue
            o.flags.market.category = A.ITEM_CATEGORY_OTHERS
            o.flags.market.trade_as_object_id = o.flags.market.show_as_object_id = o.id
        del book.object[:]
        book.object.extend(kept + new)

    data = sheet_bytes([pic for _, pic in pics], 32)
    name = PREFIX + hashlib.sha256(data).hexdigest()[:16] + '.bmp.lzma'
    open(os.path.join(pack_dir, name), 'wb').write(data)
    catalog.append({'type': 'sprite', 'file': name, 'spritetype': 0, 'firstspriteid': first,
                    'lastspriteid': first + len(pics) - 1, 'area': 32})
    open(os.path.join(pack_dir, dat_name), 'wb').write(pack.SerializeToString())
    json.dump(catalog, open(catalog_path, 'w'), indent=2)
    open(server_dat, 'wb').write(server.SerializeToString())
    print('ok', len(pics), 'pictures, sprites', first, '-', first + len(pics) - 1, name)


if __name__ == '__main__':
    main()
