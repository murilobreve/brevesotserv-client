"""The Rarity Scroll and the Ascension Scroll (the server's hunt_tasks items
28488 and 19132): their own 32x32 pictures, instead of the two old parchments
of the official client, which look the same.

Rebuild (from tools/custom-assets; pillow, numpy, protobuf; <pb2 dir> as in
build_boxes.py):
  python3 build_scrolls.py <pb2 dir> ../../data/things/custom ../../data/things/1525

The owner (2026-12-27): "gere novas duas sprites dos pergaminhos da ascensao e
raridade com o gpt". The item ids stay the official ones: the client puts the
pack over the official files, so the scrolls players already have change too,
and the server needs nothing. The same ids are two quest papers (The
Gravedigger of Drefia, The Secret Library), which already looked like the
scrolls and still do.

art/scrolls/<name>-painted.webp is the painting, <name>.png the picture made
from it (area average to 31 px, a little sharper, one dark pixel all round).
Running it again replaces both. build_mounts.py rewrites the whole pack: run
this after it, as build_props.py.
"""
import hashlib
import json
import os
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.join(HERE, 'art', 'scrolls')
sys.path.insert(0, os.path.join(HERE, '..', 'spriter'))
from pack_outfits import sheet_bytes  # noqa: E402

PREFIX = 'sprites-scrolls-'
SCROLLS = [(28488, 'rarity'), (19132, 'ascension')]


def main():
    pb2_dir, pack_dir, official_dir = sys.argv[1:4]
    sys.path.insert(0, pb2_dir)
    import appearances_pb2 as A
    from tibia_sprites import TibiaSprites

    official = TibiaSprites(official_dir, pb2_dir).objects
    catalog_path = os.path.join(pack_dir, 'catalog-content.json')
    catalog = json.load(open(catalog_path))
    dat_path = os.path.join(pack_dir, next(e['file'] for e in catalog if e['type'] == 'appearances'))
    pack = A.Appearances()
    pack.ParseFromString(open(dat_path, 'rb').read())

    for entry in [e for e in catalog if e['type'] == 'sprite' and e['file'].startswith(PREFIX)]:
        catalog.remove(entry)
        path = os.path.join(pack_dir, entry['file'])
        if os.path.exists(path):
            os.remove(path)
    kept = [o for o in pack.object if o.id not in dict(SCROLLS)]
    del pack.object[:]
    pack.object.extend(kept)

    first = max(e['lastspriteid'] for e in catalog if e['type'] == 'sprite') + 1
    for n, (item, _) in enumerate(SCROLLS):
        o = A.Appearance()
        o.CopyFrom(official[item])
        assert len(o.frame_group) == 1 and len(o.frame_group[0].sprite_info.sprite_id) == 1, item
        o.frame_group[0].sprite_info.sprite_id[0] = first + n
        pack.object.append(o)

    data = sheet_bytes([Image.open(os.path.join(ART, name + '.png')).convert('RGBA') for _, name in SCROLLS], 32)
    name = PREFIX + hashlib.sha256(data).hexdigest()[:16] + '.bmp.lzma'
    open(os.path.join(pack_dir, name), 'wb').write(data)
    catalog.append({'type': 'sprite', 'file': name, 'spritetype': 0, 'firstspriteid': first,
                    'lastspriteid': first + len(SCROLLS) - 1, 'area': 32})
    open(dat_path, 'wb').write(pack.SerializeToString())
    json.dump(catalog, open(catalog_path, 'w'), indent=2)
    print('ok 2 scrolls, sprites', first, '-', first + 1, name)


if __name__ == '__main__':
    main()
