"""Adds the custom props (furniture and the like) to the custom asset pack and
to the server's appearances, without touching anything else in the pack.

Usage (needs pillow, protobuf; appearances_pb2.py in <pb2 dir>, made by
  python3 -m grpc_tools.protoc -I ../../src/protobuf --python_out=<pb2 dir> appearances.proto):
  python3 build_props.py <pb2 dir> ../../data/things/custom ../../data/things/1525 <server>/data/items/appearances.dat

A prop is a new item that behaves as an official one (`ref`: its flags,
height, the way it blocks) with a picture of ours, 32x32 (64x64: `file` alone,
a .png of that size, its foot at the lower right): art/props/<file>.pix,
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
AREA_64 = 64

# `drop`: flags of the official item the prop must not have (a shop that
# buys it, a furniture kit it packs into); `set`: flags it gets on top
# `pattern`, `at`, `pick`, `frames`: one item over a whole picture (tiles_of).
# `cells`: 64, for a `pattern` whose picture has a 64x64 piece a tile
# `large`: a 64x64 one that moves, its `frames` one under the other
# `look: 'ref'`: no picture of ours, the official item's own sprites (an
# official thing that behaves otherwise)
BLACKHOLE = (5436, 976)  # the map position of the first tile of draw_blackhole.py's picture
WORMHOLE = (5408, 1172, 5592)  # and of the wormhole's inside, and where its east end begins
UNIVERSE = (5500, 1360)  # the middle of the hub of the hunts as a universe, and from there its thirteen pieces
PIECES = ((-70, -6), (-56, -28), (-34, -42), (-8, -47), (19, -45), (44, -37), (64, -19), (70, 6), (56, 28), (34, 42), (8, 47), (-19, 45), (-44, 37))
TRUCO_SETS = ('school', 'yellow', 'red', 'checked')
POKER_SETS = ('green', 'red')



def pitch_props():
    """the football stadium's (tools/football/build_pitch.py draws it; the server's tools/maps/build_minigames.py lays it).

    One item covers a whole picture: its pattern goes by the position on the map, `at` being the map position of the
    picture's first tile. The ids: 60360 the grass, 60361 the same where nobody walks, 60362-60365 the walls (north, south,
    west, east), 60366-60367 the goals, 60368-60369 the corner flags, 60380 + 4 per kit the crowd (north, south, west, east)."""
    still = {'unmove': True}
    solid = {'unmove': True, 'unpass': True}
    x, y = 4460, 1600  # the pitch's first tile
    grass = {'ref': 4526, 'name': 'grass', 'file': 'pitch/ground', 'pattern': (33, 17), 'at': (x - 3, y - 1)}
    props = [
        {'id': 60360, **grass, 'set': still},
        {'id': 60361, **grass, 'set': solid},
        # (lit: the pitch is as bright at night)
        {'id': 60362, 'name': 'painted wall', 'ref': 2222, 'file': 'pitch/wall-north', 'pattern': (33, 1), 'at': (x - 3, 0), 'set': solid, 'light': (8, 215)},
        {'id': 60363, 'name': 'wall', 'ref': 2222, 'file': 'pitch/wall-south', 'pattern': (2, 1), 'at': (x - 3, 0), 'set': solid, 'light': (8, 215)},
        {'id': 60364, 'name': 'painted wall', 'ref': 2224, 'file': 'pitch/wall-west', 'pattern': (1, 2), 'at': (0, y - 1), 'set': solid},
        {'id': 60365, 'name': 'wall', 'ref': 2224, 'file': 'pitch/wall-east', 'pattern': (1, 2), 'at': (0, y - 1), 'set': solid},
        # (`top`: the net is over who stands in the goal)
        {'id': 60366, 'name': 'goal', 'ref': 2222, 'file': 'pitch/goal-west', 'pattern': (4, 6), 'at': (x - 3, y + 4), 'drop': ['unpass'], 'set': {'unmove': True, 'top': True}},
        {'id': 60367, 'name': 'goal', 'ref': 2222, 'file': 'pitch/goal-east', 'pattern': (4, 6), 'at': (x + 25, y + 4), 'drop': ['unpass'], 'set': {'unmove': True, 'top': True}},
        {'id': 60368, 'name': 'corner flag', 'ref': 2222, 'file': 'pitch/corner-west', 'set': solid},
        {'id': 60369, 'name': 'corner flag', 'ref': 2222, 'file': 'pitch/corner-east', 'set': solid},
    ]
    crowds = (
        # (the second tier is the same picture moved, so that nobody sees it repeat)
        ('north', 'north', (12, 6), (x, y - 7), lambda c, r: (c + 6 * (r // 3), r % 3)),
        ('south', 'south', (6, 6), (x, y + 16), lambda c, r: (c + 3 * (r // 3), r % 3)),
        ('west', 'side', (6, 6), (x - 9, y), lambda c, r: (c % 3, r + 3 * (c // 3))),
        ('east', 'side', (6, 6), (x + 30, y), lambda c, r: (2 - c % 3, r + 3 * (c // 3))),
    )
    for index, kit in enumerate('brasil alemanha argentina portugal verdao timao mengao tricolor vascao gremio colorado galo'.split()):
        for side, (where, picture, pattern, at, pick) in enumerate(crowds):
            props.append({'id': 60380 + index * 4 + side, 'name': 'crowd', 'ref': 2222, 'file': 'pitch/%s-%s' % (picture, kit),
                          'pattern': pattern, 'at': at, 'pick': pick, 'mirror': where == 'east', 'frames': 2, 'set': solid})
    return props


def blackhole_props():
    """the black hole in the middle of Thais, the hub of the hunts (draw_blackhole.py draws it; the server's tools/mapper/blackhole.py
    lays it): 60500-60515 the picture over the city, 32 x 32 tiles an item, 60516 the void where nobody walks, 60517 nothing, but nobody
    walks there, 60518 the light round the hole. The portals, each kind a shape of its own: 60519-60521 a hunt's (green, violet
    and red, from weak to strong), 60522 a boss's and 60523 a great quest's (an eclipse, red and gold), 60530-60533 the gates to
    more portals, 2 x 2 tiles (the three of the hunts, blue the other places; the picture is on the lower right tile, 60529,
    nothing to see, on the other three), 60524 the great hole made small, the way between the temple and the hub, and 60525 what
    lies under the great one: nothing to see, who steps there falls to the temple.
    60473 is the wormhole of the Linked Tasks, small, and 60526-60528 the inside of the great one and its two ends, grounds."""
    x, y = BLACKHOLE
    over = {'ref': 4531, 'name': 'the void', 'set': {'clip': True, 'unmove': True, 'ignore_look': True}}
    veil = [{'id': 60500 + c * 4 + r, **over, 'file': 'blackhole/veil-%d%d' % (c, r), 'pattern': (32, 32), 'at': (x + 32 * c, y + 32 * r)}
            for c in range(4) for r in range(4) if os.path.exists(os.path.join(ART, 'props', 'blackhole', 'veil-%d%d.png' % (c, r)))]
    return veil + [
        {'id': 60516, 'name': 'the void', 'ref': 4526, 'file': 'blackhole/void', 'pattern': (8, 8), 'at': (x, y), 'drop': ['automap'], 'set': {'unmove': True, 'unpass': True}},
        {'id': 60517, 'name': 'the void', 'ref': 2222, 'file': 'blackhole/nothing', 'set': {'unmove': True, 'unpass': True, 'ignore_look': True}},
        {'id': 60518, **over, 'name': 'black hole', 'file': 'blackhole/hole', 'pattern': (8, 8), 'at': (x + 60, y + 60), 'frames': 16, 'phase': 110, 'light': (6, 213)},
    ] + [
        {'id': 60519 + n, 'name': 'rift', 'ref': 22761, 'file': 'blackhole/portal-' + name, 'pattern': (1, 1), 'at': (0, 0), 'frames': 24, 'phase': 120, 'light': (3, light)}
        for n, (name, light) in enumerate((('green', 60), ('violet', 142), ('red', 180), ('boss', 180), ('gold', 210)))
    ] + [
        {'id': 60530 + n, 'name': 'rift', 'ref': 22761, 'file': 'blackhole/portal-gate-' + name, 'large': True, 'frames': 24, 'phase': 160, 'light': (4, light)}
        for n, (name, light) in enumerate((('green', 60), ('violet', 142), ('red', 180), ('blue', 125)))
    ] + [
        {'id': 60529, 'name': 'rift', 'ref': 22761, 'file': 'blackhole/nothing'},
        {'id': 60524, 'name': 'black hole', 'ref': 22761, 'file': 'blackhole/portal-small', 'pattern': (1, 1), 'at': (0, 0), 'frames': 24, 'phase': 120, 'light': (4, 213)},
        {'id': 60525, 'name': 'black hole', 'ref': 22761, 'file': 'blackhole/nothing'},
        {'id': 60473, 'name': 'wormhole', 'ref': 22761, 'file': 'blackhole/portal-worm', 'pattern': (1, 1), 'at': (0, 0), 'frames': 16, 'phase': 90, 'light': (4, 125)},
    ] + [
        {'id': 60526 + n, 'name': 'the wormhole', 'ref': 4526, 'file': 'blackhole/tube' + part, 'pattern': (16, 16), 'at': (WORMHOLE[2 if part == '-east' else 0], WORMHOLE[1]), 'drop': ['automap'], 'set': {'unmove': True}}
        for n, part in enumerate(('', '-west', '-east'))
    ]


def universe_props():
    """the other hub of the hunts (the server's tools/mapper/universe.py lays it): 60534 a wormhole's end, nothing to see on it (the
    client's shader draws it, modules/game_shaders), 60535 the floor of glass and 60549 the space where nobody walks, both of the one
    flat colour that the shader takes for its own, and 60536-60548 what the tiles of the map cannot show of the thirteen pieces of
    the world: their broken edges, the rock under them, loose stones (the server's tools/mapper/pieces.py draws them)."""
    x, y = UNIVERSE
    over = {'ref': 4531, 'name': 'the void', 'set': {'clip': True, 'unmove': True, 'ignore_look': True}}
    ground = {'ref': 4526, 'file': 'universe/space', 'drop': ['automap']}
    return [
        {'id': 60534, 'name': 'wormhole', 'ref': 22761, 'file': 'blackhole/nothing'},
        {'id': 60535, 'name': 'glass over the void', **ground, 'set': {'unmove': True}},
        {'id': 60549, 'name': 'the void', **ground, 'set': {'unmove': True, 'unpass': True}},
    ] + [
        {'id': 60536 + n, **over, 'file': 'universe/piece-%02d' % (n + 1), 'pattern': (32, 32), 'at': (x + a - 16, y + b - 16)} for n, (a, b) in enumerate(PIECES)
        if os.path.exists(os.path.join(ART, 'props', 'universe', 'piece-%02d.png' % (n + 1)))
    ]


def horizon_props():
    """the way from the temple to the events' room (the server's tools/mapper/horizon.py): a small black hole with its disc of light"""
    return [{'id': 60550, 'name': 'black hole', 'ref': 22761, 'file': 'blackhole/portal-horizon', 'pattern': (1, 1), 'at': (0, 0), 'frames': 24, 'phase': 120, 'light': (4, 210)}]


def workshop_props():
    """the car workshop on Ventera's square (the server's npc/biela.lua): the turntable under the show car, 3 x 3 tiles to walk on, and
    what stands round it. Painted by an image model beside official furniture, in the game's angle (the owner, 2026-12-27)"""
    solid = {'unpass': True, 'unmove': True}
    return [{'id': 60551, 'name': 'turntable', 'ref': 4531, 'file': 'workshop/turntable', 'pattern': (3, 3), 'at': (610, 1046), 'set': {'clip': True, 'unmove': True}}] + [
        {'id': 60552 + n, 'name': name, 'ref': 2303, 'file': 'workshop/' + file, 'set': solid}
        for n, (name, file) in enumerate((('stack of tyres', 'tyre-stack'), ('pile of tyres', 'tyre-pile'), ('tool chest', 'tool-chest'), ('petrol pump', 'gas-pump'), ('workshop sign', 'sign')))
    ]


BOMB_POWERS = ('bomb', 'range', 'speed', 'kick', 'pierce', 'fullfire', 'heart', 'skull')


def bomb_props():
    """the Bomb Arena's (tools/bomb-arena/draw_arena.py draws it; the server's tools/maps/build_minigames.py lays it and its
    scripts/minigames/10_bombs.lua puts the crates, the bombs and the powers): 60600 the slabs, 60601-60602 what is painted on
    them (the hour's arena, a room's), 60603-60604 the border round them, 60605 the magma, 60606 the pillar, 60607 the crate,
    60608 the stone the lava leaves, 60609 a bomb about to go off, 60610-60617 the powers, 60618 the braziers,
    60619 the floor a bomb is about to burn, 60620-60622 the one the lava takes in 3, 2 and 1. The bomb itself
    keeps the number it always had, 60151: nobody walks into it, but who stands on it when it is dropped walks off."""
    hour, room = (4400, 1600), (4365, 1740)  # an arena's first tile; the rooms are 45 tiles apart
    still, solid = {'unmove': True}, {'unmove': True, 'unpass': True}
    ground = {'ref': 410, 'drop': ['automap']}
    over = {'ref': 4531, 'set': {'clip': True, 'unmove': True, 'ignore_look': True}}
    single = {'pattern': (1, 1), 'at': (0, 0)}
    border = {'ref': 2222, 'name': 'stone border', 'set': {**solid, 'ignore_look': True}, 'drop': ['bottom']}
    return [
        {'id': 60151, 'name': 'bomb', 'ref': 23486, 'file': 'bomb/bomb', **single, 'frames': 8, 'phase': 90, 'drop': ['npcsaledata', 'wrap', 'height'], 'set': solid, 'light': (3, 206)},
        {'id': 60600, 'name': 'stone slabs', **ground, 'file': 'bomb/floor', 'pattern': (8, 8), 'at': (0, 0), 'set': still},
        {'id': 60601, 'name': 'stone slabs', **over, 'file': 'bomb/marks', 'pattern': (15, 11), 'at': hour},
        {'id': 60602, 'name': 'stone slabs', **over, 'file': 'bomb/marks', 'pattern': (15, 11), 'at': room},
        {'id': 60603, **border, 'file': 'bomb/border', 'pattern': (20, 18), 'at': (hour[0] - 2, hour[1] - 4)},
        {'id': 60604, **border, 'file': 'bomb/border-room', 'pattern': (45, 18), 'at': (room[0] - 2, room[1] - 4), 'pick': lambda c, r: (c, r) if c < 20 else (0, 0)},
        {'id': 60605, 'name': 'magma', 'ref': 727, 'file': 'bomb/magma', 'pattern': (7, 7), 'at': (0, 0), 'frames': 6, 'phase': 380, 'set': solid, 'light': (2, 193)},
        {'id': 60606, 'name': 'pillar', 'ref': 1772, 'file': 'bomb/pillar', 'set': solid},
        {'id': 60607, 'name': 'crate', 'ref': 116, 'file': 'bomb/crate', 'pattern': (3, 5), 'at': (0, 0), 'pick': lambda c, r: (0, (c + 2 * r) % 3), 'set': solid},
        {'id': 60608, 'name': 'stone of the lava', 'ref': 1772, 'file': 'bomb/stone', 'set': solid, 'light': (2, 193)},
        {'id': 60609, 'name': 'bomb', 'ref': 23486, 'file': 'bomb/bomb-hot', **single, 'frames': 6, 'phase': 45, 'drop': ['npcsaledata', 'wrap', 'height'], 'set': solid, 'light': (4, 200)},
    ] + [
        {'id': 60610 + n, 'name': 'power', 'ref': 4531, 'file': 'bomb/power-' + kind, **single, 'frames': 12, 'phase': 110, 'drop': ['clip'], 'set': still, 'light': (2, 215)}
        for n, kind in enumerate(BOMB_POWERS)
    ] + [
        {'id': 60618, 'name': 'brazier', 'ref': 2222, 'file': 'bomb/brazier', 'large': True, 'frames': 8, 'phase': 95, 'set': solid, 'light': (6, 206)},
        {'id': 60619, 'name': 'hot slabs', **over, **single, 'file': 'bomb/glow', 'frames': 4, 'phase': 75, 'light': (2, 193)},
    ] + [
        {'id': 60620 + n, 'name': 'shadowed slabs', **over, **single, 'file': 'bomb/falling-%d' % (3 - n)}
        for n in range(3)
    ]


# effects of our own, over the official ones (their last is 349). `loops` once; `phase`: ms a frame; a 64 x 64 one has its foot
# on the lower right tile. 400-406 the Bomb Arena's blast, a tile each: the middle, across, down and the four ends; 407 a crate's
# splinters; 410-412 the winner's fireworks (gold, blue, red); 413 a stone of the lava's comes down (0.12 s in the air)
EFFECTS = [
    {'id': 400 + n, 'file': 'bomb/blast-' + kind, 'frames': 8, 'phase': 62, 'light': (5, 206)}
    for n, kind in enumerate(('middle', 'across', 'down', 'east', 'west', 'south', 'north'))
] + [
    {'id': 407, 'file': 'bomb/blast-splinters', 'frames': 6, 'phase': 60, 'large': True},
    {'id': 413, 'file': 'bomb/landing', 'frames': 7, 'phase': 60, 'large': True, 'light': (3, 206)},
] + [
    {'id': 410 + n, 'file': 'bomb/firework-' + hue, 'frames': 9, 'phase': 80, 'large': True, 'light': (5, light)}
    for n, (hue, light) in enumerate((('gold', 210), ('blue', 35), ('red', 180)))
]


def temple_props():
    """Ventera's temple in marble and lapis (the owner, 2026-12-28: "um templo com sprites novos"): 60560 its floor and 60561 the same under
    who arrives, 60562, 60563 and 60574-60579 the building itself, an item a floor from the ground (7) to the highest there is (0): a gothic
    cathedral after Cologne's ("na maior altura possivel"), in pale stone with coloured windows since 2026-12-29 (sheets temple/cathedral-*.png
    painted by the owner's other tool over the same outline; the grey and blue ones are in the history). An item covers the whole
    footprint, a 64x64 picture a tile (`cells`), each pixel on the tile where what it shows stands. The building is a volume drawn by formula
    in the game's projection (what is z high shows z to the left and z up). The rest: 60564 a column, 60565-60566 the stair and its upper end,
    60567 the way down, 60568-60569 the angels, 60570-60571 the braziers, 60572-60573 the crystal of the middle and its tip"""
    at = (597, 1028)
    solid = {'unpass': True, 'unmove': True}
    over = {'ref': 2222, 'drop': ['unpass', 'unsight'], 'set': {'unmove': True, 'top': True}}
    floor = {'ref': 409, 'file': 'temple/floor', 'pattern': (17, 14), 'at': at, 'drop': ['shift']}
    return [
        {'id': 60560, 'name': 'lapis floor', **floor},
        {'id': 60561, 'name': 'lapis altar', **floor, 'light': (3, 125)},
        {'id': 60580, 'name': 'lapis floor', **floor, 'file': 'temple/floor-upper', 'pattern': (4, 4)},   # the plain one of the storeys above
        {'id': 60564, 'name': 'marble column', 'ref': 2263, 'file': 'temple/column'},
        {'id': 60565, 'name': 'marble stairs', 'ref': 23857, 'file': 'temple/stairs'},
        {'id': 60566, 'name': 'marble stairs', 'ref': 23858, 'file': 'temple/stairs-top'},
        {'id': 60567, 'name': 'stairs', 'ref': 4823, 'file': 'temple/stairs-down'},
        {'id': 60568, 'name': 'guardian angel', 'ref': 2263, 'file': 'temple/angel-west'},
        {'id': 60569, 'name': 'guardian angel', 'ref': 2263, 'file': 'temple/angel-east'},
        {'id': 60570, 'name': 'brazier', 'ref': 2263, 'file': 'temple/brazier', 'large': True, 'frames': 4, 'phase': 160, 'light': (6, 206), 'set': solid},
        {'id': 60571, 'name': 'brazier', 'ref': 2263, 'file': 'temple/brazier-small', 'large': True, 'frames': 4, 'phase': 160, 'light': (5, 206), 'set': solid},
        {'id': 60572, 'name': 'celestial crystal', 'ref': 1841, 'file': 'temple/crystal', 'light': (4, 119)},
        {'id': 60573, 'name': 'celestial crystal', **over, 'file': 'temple/crystal-top'},
    ] + [
        {'id': item, 'name': 'marble wall' if z > 4 else 'cathedral', 'ref': 42583, 'file': 'temple/cathedral-%d' % z, 'pattern': (17, 14), 'at': at, 'cells': 64}
        for z, item in ((7, 60562), (6, 60563), (5, 60574), (4, 60575), (3, 60576), (2, 60577), (1, 60578), (0, 60579))
    ] + [   # the parapet of the upper floor: the official one of light stone, in the temple's grey (draw_shops.py)
        {'id': 60585 + n, 'name': 'stone parapet', 'ref': 17469 + n, 'file': 'temple/parapet-%d' % (n + 1)} for n in range(10)
    ]


def shop_props():
    """Gersao's and Archery's shops on Ventera's square (draw_shops.py): 5 x 5 tiles, a 64x64 picture a tile. 60581 and 60583 are what is
    up to 32 high, 60582 and 60584 what is over it, on the same tile, drawn 32 up and left; 60623 and 60626 the floor one walks on, over the paving, 60629 and
    60630 the low wall before who walks there, drawn over them. The
    storey above holds the roof: 60624 and 60627 over the house, a wall for the client (it goes away over who walks in), 60625 and
    60628 the same picture past the house, which takes nothing away. One `pattern` a shop, at its first tile"""
    solid, over = {'unpass': True, 'unmove': True}, {'unmove': True}
    shops = []
    for n, (name, at) in enumerate((('gersao', (597, 1045)), ('archery', (610, 1045)))):
        ground = {'pattern': (5, 5), 'at': at, 'cells': 64}
        roof = {'name': 'shop', 'ref': 42583, 'file': 'shops/%s-roof' % name, 'pattern': (6, 6), 'at': at, 'cells': 64}
        shops += [{'id': 60581 + 2 * n, 'name': 'shop', 'ref': 42583, 'file': 'shops/%s-low' % name, 'set': solid, 'light': (4, 206), **ground},
                  {'id': 60582 + 2 * n, 'name': 'shop', 'ref': 42583, 'file': 'shops/%s-high' % name, 'set': over, 'drop': ['unpass', 'unsight'], 'shift': (32, 32), **ground},
                  {'id': 60623 + 3 * n, 'name': 'shop floor', 'ref': 409, 'file': 'shops/%s-floor' % name, 'drop': ['bank', 'fullbank', 'shift'], 'set': {'clip': True, 'unmove': True}, 'light': (4, 206), **ground},
                  {'id': 60624 + 3 * n, **roof, 'set': solid},
                  {'id': 60625 + 3 * n, **roof, 'ref': 2222, 'drop': ['unpass', 'unsight'], 'set': {'unmove': True, 'top': True}},
                  {'id': 60629 + n, 'name': 'shop', 'ref': 2222, 'file': 'shops/%s-front' % name, 'drop': ['unpass', 'unsight'], 'set': {'unmove': True, 'top': True}, **ground}]
    return shops


PROPS = [
    # (the Truco tavern's yellow bar table, 60150, was tried here and taken
    # back on 2026-11-30: the owner, "ta muito ruim esquece")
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
] + [
    # the poker's tables (the owner, 2026-12-23: "faz um poker também"), 5 x 3 tiles, row by row (60430 + 15 per set)
    # and their chairs: one that stands north, east, south, west of the table (60460 + 4 per set)
    {'id': 60430 + s * 15 + row * 5 + column, 'name': 'poker table', 'ref': 2303, 'file': 'poker-%s-table-%d%d' % (name, row, column),
     'set': {'unpass': True, 'unmove': True}}
    for s, name in enumerate(POKER_SETS) for row in range(3) for column in range(5)
] + [
    {'id': 60460 + s * 4 + side, 'name': 'club chair', 'ref': ref, 'file': 'poker-%s-chair-%s' % (name, where), 'set': {'unmove': True}}
    for s, name in enumerate(POKER_SETS) for side, (where, ref) in enumerate((('north', 2360), ('east', 2361), ('south', 2358), ('west', 2359)))
] + [
    # the Christmas village of the hunts (the server's tools/mapper/hub.py): the winners' pedestals, gold, silver and bronze with their
    # number (`height`: how high the champion stands), and the ring of chain that is the portal of the Linked Tasks. Drawn in the game's
    # angle by formula, then painted by an image model beside official sprites (the owner, 2026-12-24)
    {'id': 60470 + n, 'name': 'winner\'s pedestal', 'ref': 477, 'file': 'podium-%d' % (n + 1), 'height': height} for n, height in enumerate((22, 18, 15))
] + pitch_props() + blackhole_props() + universe_props() + horizon_props() + workshop_props() + bomb_props() + temple_props() + shop_props()


def picture_of(prop):
    """the prop's 32x32 picture: its .pix (pixel.py) or its .png"""
    pix = os.path.join(ART, 'props', prop['file'] + '.pix')
    if os.path.exists(pix):
        from pixel import load
        return load(pix).image()
    return Image.open(os.path.join(ART, 'props', prop['file'] + '.png')).convert('RGBA')


def tiles_of(prop):
    """the 32x32 pictures of a prop with a `pattern`, in the client's order: every row and column of it, frame by frame

    The client shows column (map x % columns), row (map y % rows), so the picture is turned until `at` falls on its first
    tile. Its frames are one under the other. `pick(column, row)`: which tile of the picture goes there (else the same)"""
    picture = Image.open(os.path.join(ART, 'props', prop['file'] + '.png')).convert('RGBA')
    columns, rows = prop['pattern']
    frames = prop.get('frames', 1)
    size = prop.get('cells', 32)
    wide, high = picture.width // size, picture.height // size // frames
    for frame in range(frames):
        for row in range(rows):
            for column in range(columns):
                c, r = (column - prop['at'][0]) % columns, (row - prop['at'][1]) % rows
                if 'pick' in prop:
                    c, r = prop['pick'](c, r)
                c, r = c % wide, r % high + frame * high
                tile = picture.crop((c * size, r * size, c * size + size, r * size + size))
                yield tile.transpose(Image.FLIP_LEFT_RIGHT) if prop.get('mirror') else tile


def official_objects(A, things_dir):
    catalog = json.load(open(os.path.join(things_dir, 'catalog-content.json')))
    name = next(e['file'] for e in catalog if e['type'] == 'appearances')
    things = A.Appearances()
    things.ParseFromString(open(os.path.join(things_dir, name), 'rb').read())
    return {o.id: o for o in things.object}


def make_prop(A, prop, ref, sprite_ids):
    o = A.Appearance()
    o.CopyFrom(ref)
    o.id = prop['id']
    o.name = prop['name']
    for flag in prop.get('drop', []):
        o.flags.ClearField(flag)
    for flag, value in prop.get('set', {}).items():
        setattr(o.flags, flag, value)
    if 'height' in prop:
        o.flags.height.elevation = prop['height']
    if 'shift' in prop:
        o.flags.shift.x, o.flags.shift.y = prop['shift']
    if 'light' in prop:
        o.flags.light.brightness, o.flags.light.color = prop['light']
    if sprite_ids is None:  # the official item's own look
        return o
    del o.frame_group[1:]
    info = o.frame_group[0].sprite_info
    del info.sprite_id[:]
    info.sprite_id.extend(sprite_ids)
    info.pattern_width, info.pattern_height = prop.get('pattern', (1, 1))
    info.pattern_depth = info.layers = 1
    info.ClearField('animation')
    if prop.get('frames', 1) > 1:
        info.animation.synchronized = True
        info.animation.loop_type = A.ANIMATION_LOOP_TYPE_INFINITE
        for _ in range(prop['frames']):
            info.animation.sprite_phase.add(duration_min=prop.get('phase', 420), duration_max=prop.get('phase', 420))
    return o


def make_effect(A, effect, sprite_ids):
    e = A.Appearance(id=effect['id'])
    group = e.frame_group.add(fixed_frame_group=A.FIXED_FRAME_GROUP_OBJECT_INITIAL, id=0)
    info = group.sprite_info
    info.pattern_width = info.pattern_height = info.pattern_depth = info.layers = 1
    info.sprite_id.extend(sprite_ids)
    info.animation.synchronized = False
    info.animation.loop_type = A.ANIMATION_LOOP_TYPE_COUNTED
    info.animation.loop_count = 1
    for _ in sprite_ids:
        info.animation.sprite_phase.add(duration_min=effect['phase'], duration_max=effect['phase'])
    info.bounding_square = 64 if effect.get('large') else 32
    info.is_opaque = False
    e.flags.SetInParent()
    if 'light' in effect:
        e.flags.light.brightness, e.flags.light.color = effect['light']
    return e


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
    effect_ids = {e['id'] for e in EFFECTS}
    kept = [e for e in pack.effect if e.id not in effect_ids]
    del pack.effect[:]
    pack.effect.extend(kept)

    official = official_objects(A, official_dir)
    server = A.Appearances()
    server.ParseFromString(open(server_dat, 'rb').read())
    server_refs = {o.id: o for o in server.object}

    first = max(e['lastspriteid'] for e in catalog if e['type'] == 'sprite') + 1
    pictures, client_props, server_props, seen = [], [], [], {}
    large = [prop for prop in PROPS if prop.get('large') or prop.get('cells') or 'pattern' not in prop and prop.get('look') != 'ref' and picture_of(prop).size == (64, 64)]
    for prop in PROPS:
        if prop.get('look') == 'ref':
            client_props.append(make_prop(A, prop, official[prop['ref']], None))
            server_props.append(make_prop(A, prop, server_refs[prop['ref']], None))
            continue
        if prop in large:
            continue
        ids_of = []
        for picture in tiles_of(prop) if 'pattern' in prop else [picture_of(prop)]:
            if picture.size != (32, 32):
                raise ValueError(f"{prop['file']}: {picture.size}, a prop is 32x32")
            key = picture.tobytes()
            if key not in seen:  # (the same picture twice is one sprite)
                seen[key] = first + len(pictures)
                pictures.append(picture)
            ids_of.append(seen[key])
        client_props.append(make_prop(A, prop, official[prop['ref']], ids_of))
        server_props.append(make_prop(A, prop, server_refs[prop['ref']], ids_of))

    effects = []
    for effect in EFFECTS:
        if effect.get('large'):
            continue
        picture = picture_of(effect)
        numbers = []
        for n in range(effect['frames']):
            numbers.append(first + len(pictures))
            pictures.append(picture.crop((0, n * 32, 32, n * 32 + 32)))
        effects.append(make_effect(A, effect, numbers))

    sheets = 0
    for start in range(0, len(pictures), 144):  # (a sheet holds 12 x 12)
        part = pictures[start:start + 144]
        data = sheet_bytes(part, 32, soft=True)
        name = PREFIX + hashlib.sha256(data).hexdigest()[:16] + '.bmp.lzma'
        open(os.path.join(pack_dir, name), 'wb').write(data)
        catalog.append({'type': 'sprite', 'file': name, 'spritetype': 0, 'firstspriteid': first + start,
                        'lastspriteid': first + start + len(part) - 1, 'area': 32})
        sheets += 1
    large_effects = [effect for effect in EFFECTS if effect.get('large')]
    if large or large_effects:  # the 64x64 ones, a sheet of their own after the others (6 x 6)
        first += len(pictures)
        moving = []
        for prop in large:
            if prop.get('cells'):
                numbers, known = [], {}
                for piece in tiles_of(prop):  # (most tiles of a ring of walls are empty: one sprite)
                    if known.setdefault(piece.tobytes(), first + len(moving)) == first + len(moving):
                        moving.append(piece)
                    numbers.append(known[piece.tobytes()])
            else:
                picture = picture_of(prop)
                numbers = [first + len(moving) + n for n in range(prop.get('frames', 1))]
                moving += [picture.crop((0, n * 64, 64, n * 64 + 64)) for n in range(len(numbers))]
            client_props.append(make_prop(A, prop, official[prop['ref']], numbers))
            server_props.append(make_prop(A, prop, server_refs[prop['ref']], numbers))
        for effect in large_effects:
            picture = picture_of(effect)
            numbers = [first + len(moving) + n for n in range(effect['frames'])]
            moving += [picture.crop((0, n * 64, 64, n * 64 + 64)) for n in range(len(numbers))]
            effects.append(make_effect(A, effect, numbers))
        for start in range(0, len(moving), 36):
            part = moving[start:start + 36]
            data = sheet_bytes(part, 64, soft=True)
            name = PREFIX + hashlib.sha256(data).hexdigest()[:16] + '.bmp.lzma'
            open(os.path.join(pack_dir, name), 'wb').write(data)
            catalog.append({'type': 'sprite', 'file': name, 'spritetype': 3, 'firstspriteid': first + start,
                            'lastspriteid': first + start + len(part) - 1, 'area': AREA_64})
            sheets += 1
    pack.object.extend(client_props)
    pack.effect.extend(effects)
    open(os.path.join(pack_dir, dat_name), 'wb').write(pack.SerializeToString())
    json.dump(catalog, open(catalog_path, 'w'), indent=2)

    kept = [o for o in server.object if o.id not in ids]
    del server.object[:]
    server.object.extend(kept)
    server.object.extend(server_props)
    # (the server only sends an effect it knows)
    kept = [e for e in server.effect if e.id not in effect_ids]
    del server.effect[:]
    server.effect.extend(kept)
    server.effect.extend(effects)
    open(server_dat, 'wb').write(server.SerializeToString())
    print('ok', len(PROPS), 'props,', len(effects), 'effects,', len(pictures), 'new sprites in', sheets, 'sheets')


if __name__ == '__main__':
    main()
