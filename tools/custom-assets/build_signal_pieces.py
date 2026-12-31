"""The pieces of the antenna one carries in the quest A Segunda Mensagem (the server's scripts/lib/signal_quest.lua,
items 60292 to 60294), drawn by draw_signal_pieces.py, put in the custom asset pack and in the server's appearances,
without touching anything else (the owner, 2026-12-31: "se puder realmente gerar um item ... para ele levar").

  python3 build_signal_pieces.py <pb2 dir> ../../data/things/custom <server>/data/items/appearances.dat

(from tools/custom-assets; the needs of build_boxes.py). Running it again replaces them (sprites-pieces-*).
build_mounts.py rewrites the whole pack: run this after it.
"""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'spriter')]
from draw_signal_pieces import PHASES, pictures  # noqa: E402
from pack_outfits import sheet_bytes  # noqa: E402

PREFIX = 'sprites-pieces-'
# in the order of the reactor's sockets
PIECES = [(60292, 'iron', 'antenna iron'), (60293, 'glass', 'antenna glass'), (60294, 'voice', 'antenna voice')]


def thing(A, item, name, frames, first):
    o = A.Appearance()
    o.id = item
    o.name = name.encode() if isinstance(o.name, bytes) else name
    o.flags.usable = True
    o.flags.take = True
    group = o.frame_group.add()
    group.fixed_frame_group = A.FIXED_FRAME_GROUP_OBJECT_INITIAL
    group.id = 2
    info = group.sprite_info
    info.pattern_width = info.pattern_height = info.pattern_depth = info.layers = 1
    info.is_opaque = False
    info.sprite_id.extend(range(first, first + len(frames)))
    box = frames[0].getbbox()
    info.bounding_square = max(box[2] - box[0], box[3] - box[1])
    info.bounding_box_per_direction.add(x=box[0], y=box[1], width=box[2] - box[0], height=box[3] - box[1])
    info.animation.synchronized = False
    info.animation.loop_type = A.ANIMATION_LOOP_TYPE_INFINITE
    for _, ms in PHASES:
        info.animation.sprite_phase.add(duration_min=ms, duration_max=ms)
    return o


def main():
    pb2_dir, pack_dir, server_dat = sys.argv[1:4]
    sys.path.insert(0, pb2_dir)
    import appearances_pb2 as A

    catalog_path = os.path.join(pack_dir, 'catalog-content.json')
    catalog = json.load(open(catalog_path))
    dat_path = os.path.join(pack_dir, next(e['file'] for e in catalog if e['type'] == 'appearances'))
    for entry in [e for e in catalog if e['type'] == 'sprite' and e['file'].startswith(PREFIX)]:
        catalog.remove(entry)
        path = os.path.join(pack_dir, entry['file'])
        if os.path.exists(path):
            os.remove(path)
    first = max(e['lastspriteid'] for e in catalog if e['type'] == 'sprite') + 1

    drawn, sheet, things = pictures(), [], []
    for item, key, name in PIECES:
        things.append(thing(A, item, name, drawn[key], first + len(sheet)))
        sheet += drawn[key]
    data = sheet_bytes(sheet, 32)
    name = PREFIX + hashlib.sha256(data).hexdigest()[:16] + '.bmp.lzma'
    open(os.path.join(pack_dir, name), 'wb').write(data)
    catalog.append({'type': 'sprite', 'file': name, 'spritetype': 0, 'firstspriteid': first,
                    'lastspriteid': first + len(sheet) - 1, 'area': 32})
    mine = {item for item, _, _ in PIECES}
    for path in (dat_path, server_dat):
        book = A.Appearances()
        book.ParseFromString(open(path, 'rb').read())
        kept = [o for o in book.object if o.id not in mine]
        del book.object[:]
        book.object.extend(kept + things)
        open(path, 'wb').write(book.SerializeToString())
    json.dump(catalog, open(catalog_path, 'w'), indent=2)
    print('ok', len(things), 'pieces, sprites', first, '-', first + len(sheet) - 1, name)


if __name__ == '__main__':
    main()
