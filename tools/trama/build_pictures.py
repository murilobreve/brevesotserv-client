"""The Opus bonuses' own pictures that no older art had (tools/trama/pictures/
<sector>_<slot>.png, 64 px, drawn in pixels of 2): the game's own sprites put
together over a light in the colour of the bonus's kind. The owner, 2026-12-26:
"um desenho próprio para cada bônus médio". icons.lua names them ('art:<name>'),
build_faces.py frames them. Run from the repository root (needs Pillow and
protobuf), with the game's assets and the server's working copy at hand:

    python3 tools/trama/build_pictures.py <data/things/1525> <server working copy>
"""
import glob
import math
import os
import sys

from PIL import Image, ImageEnhance

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'pictures')

# the light behind the picture, by the bonus's kind
TONE = {
    'aco': (84, 90, 108), 'sangue': (128, 26, 30), 'guarda': (44, 78, 128), 'mira': (128, 54, 40),
    'sagrado': (138, 104, 34), 'fogo': (140, 54, 16), 'gelo': (26, 84, 132), 'terra': (44, 96, 38),
    'energia': (84, 48, 150), 'morte': (70, 40, 98), 'cura': (28, 104, 70), 'harmonia': (124, 84, 26),
    'passo': (40, 98, 110), 'marca': (124, 88, 24), 'sorte': (22, 98, 86), 'risco': (122, 34, 60),
}

# name -> tone, then what stands on it from the back to the front:
#   (what, id, size, x, y, options)  what: item | effect; size is how much of the
#   picture its longer side takes; x and y are its middle, from the picture's
#   middle, in px of the 64; options: frame, flip, turn (degrees), dim (0..1),
#   half ('left' | 'right'), grey (0..1), light (times), cell (the sprite's
#   own number, for a pile)
# The board shows it through a hexagon: the corners are lost.
P = {
    # knight
    'knight_C1': ('sangue', [('effect', 249, 0.98, 0, 0, {'frame': 1}), ('item', 3318, 0.8, 0, 0, {})]),
    'knight_C2': ('sangue', [('effect', 215, 0.9, 4, 0, {'frame': 3, 'dim': 0.6}), ('item', 3453, 0.86, 0, 0, {})]),
    'knight_C3': ('aco', [('effect', 168, 0.98, 0, 0, {'frame': 3}), ('item', 3268, 0.62, 0, 0, {})]),
    'knight_C4': ('terra', [('effect', 51, 1, 0, 0, {'frame': 9})]),
    'knight_C5': ('sangue', [('effect', 1, 1, 0, 0, {'frame': 1}), ('item', 7416, 0.84, 0, 0, {})]),
    'knight_C7': ('aco', [('item', 3011, 0.8, 0, 5, {}), ('item', 3288, 0.86, 0, -3, {})]),
    'knight_C8': ('guarda', [('item', 22796, 0.96, 0, 0, {})]),
    'knight_C9': ('guarda', [('effect', 347, 1.05, 0, 0, {'frame': 3, 'light': 2.2}), ('item', 3357, 0.6, 0, 0, {})]),
    'knight_M2': ('marca', [('effect', 246, 0.98, 0, 0, {'frame': 11, 'dim': 0.75}), ('item', 3332, 0.78, 0, 0, {})]),
    'knight_M4': ('aco', [('item', 3288, 0.86, 0, 0, {'flip': True}), ('item', 3288, 0.86, 0, 0, {})]),
    'knight_J1': ('aco', [('effect', 245, 1.1, 0, 0, {'frame': 3, 'dim': 0.45}), ('item', 3265, 0.92, 0, 0, {})]),
    # fortuna
    'fortuna_G1': ('risco', [('item', 3115, 0.86, 0, 0, {}), ('item', 3115, 0.86, 0, 0, {'flip': True}), ('item', 5797, 0.52, 0, 0, {'grey': 0.5, 'light': 1.5})]),
    'fortuna_G2': ('sangue', [('effect', 171, 1, 0, 0, {'frame': 5, 'dim': 0.55}), ('item', 7404, 0.9, 0, 0, {})]),
    'fortuna_G3': ('morte', [('item', 36626, 0.96, 0, 0, {})]),
    'fortuna_J1': ('sorte', [('item', 3031, 0.84, 0, 5, {'cell': 7}), ('item', 5797, 0.4, 0, -8, {})]),
    'fortuna_C1': ('sorte', [('item', 24935, 0.5, -11, 7, {}), ('item', 24934, 0.5, 9, -6, {})]),
    'fortuna_C2': ('sorte', [('item', 6538, 0.8, 0, 0, {})]),
    'fortuna_C3': ('sorte', [('effect', 4, 1, 0, 0, {'frame': 6}), ('item', 5797, 0.62, 0, 0, {})]),
    'fortuna_C4': ('morte', [('item', 19140, 0.84, 0, 0, {})]),
    'fortuna_C5': ('risco', [('item', 3482, 0.84, 0, 0, {})]),
    'fortuna_C6': ('aco', [('item', 5792, 0.66, 0, 0, {'grey': 0.85})]),
    'fortuna_C8': ('morte', [('item', 18993, 0.8, 0, 0, {})]),
    'fortuna_C9': ('sorte', [('item', 30319, 0.66, 0, 1, {})]),
    'fortuna_M1': ('sorte', [('item', 24390, 0.78, 0, 0, {})]),
    'fortuna_M2': ('sorte', [('effect', 245, 1.1, 0, 0, {'frame': 3}), ('item', 14143, 0.7, 0, 0, {})]),
    'fortuna_M3': ('morte', [('item', 32583, 0.66, 7, 5, {}), ('item', 5797, 0.42, -13, -9, {})]),
    'fortuna_M4': ('risco', [('item', 34062, 0.88, 0, 0, {}), ('effect', 1, 0.62, 5, 6, {'frame': 1})]),
    # the heart
    'coracao_H0': ('sangue', [('item', 19077, 0.96, 0, 0, {})]),
    'coracao_H1': ('aco', [('item', 2771, 0.76, 0, 0, {})]),
    'coracao_H2': ('mira', [('item', 44746, 0.8, 0, 0, {})]),
    'coracao_H3': ('cura', [('item', 5881, 0.72, 4, 7, {}), ('item', 8746, 0.56, -7, -7, {})]),
    'coracao_H4': ('energia', [('effect', 38, 0.86, 0, 0, {'frame': 4})]),
    'coracao_H5': ('sorte', [('effect', 245, 1.05, 0, 0, {'frame': 3, 'dim': 0.8}), ('item', 35572, 0.56, 0, 0, {})]),
    'coracao_H6': ('terra', [('item', 9097, 0.9, 0, 0, {})]),
    # between two vocations
    'fronteira_druid_sorcerer_F1': ('gelo', [('item', 43734, 0.82, 0, 0, {'half': 'left'}), ('item', 43732, 0.82, 0, 0, {'half': 'right'})]),
    'fronteira_druid_sorcerer_F2': ('gelo', [('item', 23365, 0.95, -5, 2, {}), ('item', 4840, 0.62, 8, -4, {})]),
    'fronteira_druid_sorcerer_F3': ('gelo', [('item', 17850, 0.72, 0, 5, {}), ('effect', 42, 0.9, 0, -4, {'frame': 10})]),
    'fronteira_fortuna_monk_F3': ('passo', [('item', 25244, 0.84, 0, 0, {})]),
    'fronteira_knight_paladin_F1': ('guarda', [('item', 3419, 0.66, -7, 0, {}), ('item', 3288, 0.82, 5, 0, {})]),
    'fronteira_knight_paladin_F2': ('aco', [('item', 3288, 0.84, 0, 0, {}), ('item', 3447, 0.84, 0, 0, {'turn': -45})]),
    'fronteira_knight_paladin_F3': ('mira', [('item', 31674, 0.86, 0, 0, {})]),
    'fronteira_monk_knight_F1': ('guarda', [('item', 3366, 0.76, 0, 0, {})]),
    'fronteira_monk_knight_F2': ('aco', [('effect', 4, 1, 0, -10, {'frame': 6}), ('item', 3458, 0.66, 0, 2, {})]),
    'fronteira_monk_knight_F3': ('aco', [('item', 23734, 0.76, 0, 0, {})]),
    'fronteira_paladin_druid_F1': ('terra', [('item', 17152, 1, 0, 12, {}), ('effect', 40, 0.86, 0, -4, {'frame': 2})]),
    'fronteira_paladin_druid_F3': ('terra', [('item', 37008, 0.78, 0, 0, {})]),
    'fronteira_sorcerer_fortuna_F1': ('energia', [('item', 8077, 0.76, 0, 0, {})]),
    'fronteira_sorcerer_fortuna_F3': ('morte', [('item', 30317, 0.8, 0, 0, {})]),
    # what the older art did not have
    'druid_M2': ('fogo', [('item', 23365, 0.86, -4, 6, {}), ('effect', 3, 0.66, 8, -9, {'frame': 4})]),
    'druid_M3': ('gelo', [('item', 6966, 0.96, 0, 0, {})]),
    'druid_C3': ('terra', [('item', 23816, 0.94, 0, 0, {})]),
    'monk_C7': ('sangue', [('effect', 282, 0.9, 0, 0, {'frame': 3, 'dim': 0.5}), ('item', 5893, 0.72, 0, 0, {})]),
    'sorcerer_M4': ('morte', [('effect', 337, 1, 0, 0, {'frame': 6, 'dim': 0.8}), ('effect', 18, 0.72, 0, 0, {'frame': 4})]),
    'fortuna_C7': ('fogo', [('item', 23365, 1, 0, 2, {}), ('item', 38650, 0.74, 0, 0, {})]),
    'paladin_M2': ('mira', [('item', 3003, 0.84, 0, 0, {})]),
    'sorcerer_M2': ('energia', [('effect', 324, 1.05, 0, 0, {'frame': 6}), ('item', 14143, 0.6, 0, 0, {})]),
}


class Game:
    def __init__(self, folder, server):
        sys.path.insert(0, os.path.join(server, 'tools'))
        import render_sprites
        self.sprites = render_sprites.Sprites(folder)
        all_ = render_sprites.load_pb2().Appearances()
        with open(glob.glob(os.path.join(folder, 'appearances-*.dat'))[0], 'rb') as f:
            all_.ParseFromString(f.read())
        self.things = {'item': {o.id: o for o in all_.object}, 'effect': {o.id: o for o in all_.effect}, 'missile': {o.id: o for o in all_.missile}}

    def sprite(self, what, thing, frame=0, cell=0):
        info = self.things[what][thing].frame_group[0].sprite_info
        per = max(1, info.pattern_width) * max(1, info.pattern_height) * max(1, info.pattern_depth) * max(1, info.layers)
        img = self.sprites.get(info.sprite_id[(frame * per + cell) % len(info.sprite_id)]).convert('RGBA')
        return img.crop(img.getbbox())


def light(tone):
    """the ground: lit in the middle, near black at the rim, in the art's own pixels"""
    img = Image.new('RGBA', (32, 32))
    px = img.load()
    for y in range(32):
        for x in range(32):
            far = min(1, math.hypot(x - 15.5, y - 14.5) / 19)
            k = 1.05 - 0.92 * far ** 0.8
            px[x, y] = tuple(max(6, int(c * k)) for c in tone) + (255,)
    return img.resize((64, 64), Image.NEAREST)


def put(base, img, size, x, y, flip=False, turn=0, dim=1, half=None, grey=0, light=1, frame=0, cell=0):
    if flip:
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
    if turn:
        img = img.rotate(turn, Image.NEAREST, expand=True)
        img = img.crop(img.getbbox())
    alpha = img.getchannel('A')
    if grey:
        img = Image.blend(img, img.convert('L').convert('RGBA'), grey)
    if light != 1:
        img = ImageEnhance.Brightness(img).enhance(light)
    img.putalpha(alpha)
    # (hard pixels larger than the size, then brought down to it)
    k = size * 64 / max(img.size)
    big = img.resize((img.width * 6, img.height * 6), Image.NEAREST)
    img = big.resize((max(1, round(img.width * k)), max(1, round(img.height * k))), Image.BOX)
    if dim < 1:
        img.putalpha(img.getchannel('A').point(lambda v: int(v * dim)))
    if half:
        cut = Image.new('L', img.size, 0)
        w = img.width // 2
        cut.paste(255, (0, 0, w, img.height) if half == 'left' else (w, 0, img.width, img.height))
        img.putalpha(Image.composite(img.getchannel('A'), Image.new('L', img.size, 0), cut))
    layer = Image.new('RGBA', base.size, (0, 0, 0, 0))
    at = (round(32 + x - img.width / 2), round(32 + y - img.height / 2))
    # a dark line round it, so it reads on any ground
    if dim == 1:
        shape = Image.new('L', base.size, 0)
        shape.paste(img.getchannel('A').point(lambda v: 255 if v > 90 else 0), at)
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (1, 1), (0, 2)):
            layer.paste((8, 6, 8, 210), (dx, dy), shape)
    top = Image.new('RGBA', base.size, (0, 0, 0, 0))
    top.paste(img, at)
    layer.alpha_composite(top)
    base.alpha_composite(layer)


def main():
    game = Game(sys.argv[1], sys.argv[2])
    only = sys.argv[3:]
    os.makedirs(OUT, exist_ok=True)
    for name, (tone, parts) in P.items():
        if only and name not in only:
            continue
        base = light(TONE[tone])
        for what, thing, size, x, y, more in parts:
            put(base, game.sprite(what, thing, more.get('frame', 0), more.get('cell', 0)), size, x, y, **more)
        base = ImageEnhance.Contrast(base).enhance(1.05)
        base.save(os.path.join(OUT, name + '.png'))
    print('drew', len(only or P), 'pictures')


if __name__ == '__main__':
    main()
