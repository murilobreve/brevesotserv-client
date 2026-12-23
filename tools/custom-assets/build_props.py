"""Adds the custom props (furniture and the like) to the custom asset pack and
to the server's appearances, without touching anything else in the pack.

Usage (needs pillow, protobuf; appearances_pb2.py in <pb2 dir>, made by
  python3 -m grpc_tools.protoc -I ../../src/protobuf --python_out=<pb2 dir> appearances.proto):
  python3 build_props.py <pb2 dir> ../../data/things/custom ../../data/things/1525 <server>/data/items/appearances.dat

A prop is a new item that behaves as an official one (`ref`: its flags,
height, the way it blocks) with a picture of ours, 32x32: art/props/<file>.pix,
a sprite of tools/spriter/pixel.py (the agent's pixel editor: a palette and a
grid of letters, edited a step at a time and previewed in a room of the
game; the owner, 2026-11-30, after drawings scaled down and repainted:
"ta fora a perspectiva", "ficou muito ruim"), or art/props/<file>.png.
Running it again replaces the props: their sheet (sprites-props-*) and their
items in both appearances. build_mounts.py rewrites the whole pack: run this
after it (and the paper doll tools after both, as their notes say).

The server also needs the item in data/items/items.xml (its name), and a
map that uses it is rebuilt by its own tool (tools/maps in the server).
"""
import hashlib
import json
import os
import sys
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.join(HERE, 'art')
sys.path.insert(0, os.path.join(HERE, '..', 'spriter'))
from pack_outfits import sheet_bytes  # noqa: E402

PREFIX = 'sprites-props-'

# `drop`: flags of the official item the prop must not have (a shop that
# buys it, a furniture kit it packs into); `set`: flags it gets on top
# `look: 'ref'`: no picture of ours, the official item's own sprites (an
# official thing that behaves otherwise)
TRUCO_SETS = ('school', 'yellow', 'red', 'checked')

PROPS = [
    # (the Truco tavern's yellow bar table, 60150, was tried here and taken
    # back on 2026-11-30: the owner, "ta muito ruim esquece")
    # the Bomb Arena's bomb: the explosive barrel with its fuse lit (23486;
    # the owner: "usa outro barril como bomba para ficar mais diferenciado"),
    # but nobody walks into it ("n pode passar emcima da bomba n?"); who
    # stands on it when it is dropped walks off, as in the classic game
    {'id': 60151, 'name': 'powder barrel', 'ref': 23486, 'look': 'ref',
     'drop': ['npcsaledata', 'wrap'], 'set': {'unpass': True, 'unmove': True}},
] + [
    # the Truco tavern's furniture (the owner, 2026-12-23: "aquelas mesas de
    # bar, ou talvez da escola"), painted by an image model over a sheet with
    # an official table and chair and read back pixel by pixel. A set a room:
    # a school desk, two folding bar tables and one with a checked cloth.
    # A table is 3 x 3 tiles, row by row (60300 + 9 per set)
    {'id': 60300 + s * 9 + row * 3 + column, 'name': 'card table', 'ref': 2303, 'file': 'truco-%s-table-%d%d' % (name, row, column),
     'set': {'unpass': True, 'unmove': True}}
    for s, name in enumerate(TRUCO_SETS) for row in range(3) for column in range(3)
] + [
    # ... and four chairs: the one north, east, south, west of it (60340 + 4 per set)
    {'id': 60340 + s * 4 + side, 'name': 'bar chair', 'ref': ref, 'file': 'truco-%s-chair-%s' % (name, where), 'set': {'unmove': True}}
    for s, name in enumerate(TRUCO_SETS) for side, (where, ref) in enumerate((('north', 2360), ('east', 2361), ('south', 2358), ('west', 2359)))
]


def picture_of(prop):
    """the prop's 32x32 picture: its .pix (pixel.py) or its .png"""
    pix = os.path.join(ART, 'props', prop['file'] + '.pix')
    if os.path.exists(pix):
        from pixel import load
        return load(pix).image()
    return Image.open(os.path.join(ART, 'props', prop['file'] + '.png')).convert('RGBA')


def official_objects(A, things_dir):
    catalog = json.load(open(os.path.join(things_dir, 'catalog-content.json')))
    name = next(e['file'] for e in catalog if e['type'] == 'appearances')
    things = A.Appearances()
    things.ParseFromString(open(os.path.join(things_dir, name), 'rb').read())
    return {o.id: o for o in things.object}


def make_prop(A, prop, ref, sprite_id):
    o = A.Appearance()
    o.CopyFrom(ref)
    o.id = prop['id']
    o.name = prop['name']
    for flag in prop.get('drop', []):
        o.flags.ClearField(flag)
    for flag, value in prop.get('set', {}).items():
        setattr(o.flags, flag, value)
    if sprite_id is None:  # the official item's own look
        return o
    del o.frame_group[1:]
    info = o.frame_group[0].sprite_info
    del info.sprite_id[:]
    info.sprite_id.append(sprite_id)
    info.pattern_width = info.pattern_height = info.pattern_depth = info.layers = 1
    info.ClearField('animation')
    return o


def main():
    pb2_dir, pack_dir, official_dir, server_dat = sys.argv[1:5]
    if not PROPS:
        sys.exit('no props to build (PROPS is empty)')
    sys.path.insert(0, pb2_dir)
    import appearances_pb2 as A

    catalog_path = os.path.join(pack_dir, 'catalog-content.json')
    catalog = json.load(open(catalog_path))
    dat_name = next(e['file'] for e in catalog if e['type'] == 'appearances')
    pack = A.Appearances()
    pack.ParseFromString(open(os.path.join(pack_dir, dat_name), 'rb').read())
    # the props of an earlier run go away first
    for entry in [e for e in catalog if e['type'] == 'sprite' and e['file'].startswith(PREFIX)]:
        catalog.remove(entry)
        path = os.path.join(pack_dir, entry['file'])
        if os.path.exists(path):
            os.remove(path)
    ids = {p['id'] for p in PROPS}
    kept = [o for o in pack.object if o.id not in ids]
    del pack.object[:]
    pack.object.extend(kept)

    official = official_objects(A, official_dir)
    server = A.Appearances()
    server.ParseFromString(open(server_dat, 'rb').read())
    server_refs = {o.id: o for o in server.object}

    first = max(e['lastspriteid'] for e in catalog if e['type'] == 'sprite') + 1
    pictures, client_props, server_props = [], [], []
    for prop in PROPS:
        if prop.get('look') == 'ref':
            client_props.append(make_prop(A, prop, official[prop['ref']], None))
            server_props.append(make_prop(A, prop, server_refs[prop['ref']], None))
            continue
        picture = picture_of(prop)
        if picture.size != (32, 32):
            raise ValueError(f"{prop['file']}: {picture.size}, a prop is 32x32")
        sprite_id = first + len(pictures)
        pictures.append(picture)
        client_props.append(make_prop(A, prop, official[prop['ref']], sprite_id))
        server_props.append(make_prop(A, prop, server_refs[prop['ref']], sprite_id))

    name = '(no sheet: every prop has an official look)'
    if pictures:
        data = sheet_bytes(pictures, 32)
        name = PREFIX + hashlib.sha256(data).hexdigest()[:16] + '.bmp.lzma'
        open(os.path.join(pack_dir, name), 'wb').write(data)
        catalog.append({'type': 'sprite', 'file': name, 'spritetype': 0, 'firstspriteid': first,
                        'lastspriteid': first + len(pictures) - 1, 'area': 32})
    pack.object.extend(client_props)
    open(os.path.join(pack_dir, dat_name), 'wb').write(pack.SerializeToString())
    json.dump(catalog, open(catalog_path, 'w'), indent=2)

    kept = [o for o in server.object if o.id not in ids]
    del server.object[:]
    server.object.extend(kept)
    server.object.extend(server_props)
    open(server_dat, 'wb').write(server.SerializeToString())
    print('ok', len(PROPS), 'props,', len(pictures), 'new sprites', name)


if __name__ == '__main__':
    main()
