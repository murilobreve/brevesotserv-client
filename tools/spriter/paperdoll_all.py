# Every wearable item as a paper doll layer (see paperdoll.py and paperdoll_kit.py).
#
#   python paperdoll_all.py <things dir> <pb2 dir> <body json> <out dir>
#       [--items <server items.xml>]     only the items the server has, named as it names them
#       [--slots head,body,...]          only these slots (to look at the drawings; nothing is packed)
#       [--without shield,weapon]        every slot but these: they get no layer at all (the pack is written)
#       [--inhand]                       weapons and shields HELD (paperdoll_x6_inhand: one pose seen from four
#                                        sides, the owner's test of 2026-12-02), not carried on the back
#       [--pack <pack dir>]              write the body and every layer as outfits there
#       [--client-lua <file>]            the client's table of layers (modules/game_paperdolls/equipment_layers.lua)
#       [--server-lua <file>]            the server's table of items (scripts/paperdoll/layers.lua)
#       [--custom <pack dir>]            the custom pack whose own items get layers too (default: --pack)
#       [--looks <file>]                 the registry of look numbers (default paperdoll_looks.json here)
#       [--renumber]                     number every layer anew, in catalog order (as before the registry)
#       [--workers N]
# writes in <out dir>: layers.json and contact sheets (sheet_<slot>_<n>.png: each item's sprite, then the body
# wearing it facing south and east).
import argparse
import json
import multiprocessing
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from outfit_parts import FRAMES, colourize
from paperdoll_kit import PRIORITY, catalog, icon, make

BASE_LOOK = 3200
FIRST_LAYER = 3201
LAST_LOOK = 4800  # the pack writer clears looks BASE_LOOK..here (more if the layers go past it)
HERE = os.path.dirname(os.path.abspath(__file__))
LOOKS = os.path.join(HERE, "paperdoll_looks.json")
SLOT_ORDER = ["head", "body", "legs", "feet", "shield", "weapon"]
COLOURS = (78, 69, 58, 76)

_state = {}


def _init(things, pb2, body_json, inhand=False, custom=None):
    sys.path.insert(0, pb2)
    _state["inhand"] = inhand
    from tibia_sprites import TibiaSprites
    from paperdoll_kit import with_custom
    import paperdoll
    sprites = with_custom(TibiaSprites(things, pb2), custom)
    _state["sprites"] = sprites
    # the base body of official skin and shorts (paperdoll_x5_basebody): same silhouette as paperdoll.Body
    from paperdoll_x5_basebody import BaseBodyX5
    _state["body"] = BaseBodyX5(sprites, body_json)
    _state["body_json"] = body_json


def is_carried(item):
    return hasattr(item, "frame")


# Black point, middle tone and specular peak of each material in the
# original art. Fixed across directions, steps and mounted poses.
_METAL = {
    "steel helmet": (34, 178, 262),
    "iron helmet": (29, 114, 186),
    "plate armor": (27, 139, 240),
    "knight armor": (20, 105, 200),
    "knight legs": (15, 91, 168),
    "plate legs": (26, 119, 200),
    "steel boots": (24, 114, 170),
}


def temper(frame, levels):
    """Shade broad metal planes in cool half-tones with narrow warm glints.
    Keep the original silhouette, ink, leather, gems and coloured trim.
    """
    rgb = frame[..., :3].astype(np.float32)
    y = rgb @ np.array([0.30, 0.59, 0.11], np.float32)
    low, mid, high = levels
    chroma = rgb.max(axis=2) - rgb.min(axis=2)
    metal = (frame[..., 3] != 0) & (y > low) & (chroma <= y * 0.32 + 6)
    # Pick out the lit side of ridges, never brightening an isolated dot.
    p = np.pad(y, 1, mode="edge")
    nw = np.maximum(p[:-2, 1:-1], p[1:-1, :-2])
    se = np.minimum(p[2:, 1:-1], p[1:-1, 2:])
    edge = np.clip((y - se) / 70, 0, 1) * np.clip(nw / mid, 0, 1)
    value = np.interp(y[metal], levels, [0, 0.47, 1]) + 0.11 * edge[metal]
    ramp = np.array([[21, 23, 32], [44, 53, 70], [77, 92, 112], [121, 143, 161],
                     [166, 191, 205], [217, 232, 235], [255, 252, 232]])
    tone = ramp[np.rint(6 * np.minimum(value, 1)).astype(int)]
    result = frame.copy()
    result[metal, :3] = np.rint(0.78 * tone + 0.22 * rgb[metal])
    return result


# Material response for these specific drawings, independent of the look
# registry (a partial build can assign different numbers).
_FINISH = {
    "demon helmet", "demon armor", "demon legs",
    "brass helmet", "brass armor", "brass legs",
    "leather helmet", "leather armor", "leather legs", "leather boots",
}


def finish_material(frame, name):
    """Light raised edges from above left. No screen coordinates, random
    texture or per-frame normalization: translated pixels keep their tones.
    """
    out = frame.copy()
    rgb = frame[..., :3].astype(np.float32)
    r, g, b = rgb.transpose(2, 0, 1)
    y = rgb @ np.array([0.30, 0.59, 0.11], np.float32)
    solid = frame[..., 3] > 0
    p = np.pad(np.where(solid, y, 0), 1)
    upper = (p[:-2, 1:-1] + p[1:-1, :-2]) * 0.5
    lower = (p[2:, 1:-1] + p[1:-1, 2:]) * 0.5
    lip = np.clip((y - upper) / 65, 0, 1)
    shade = np.clip((upper - y) / 70, 0, 1)
    bevel = lip - 0.55 * shade - 0.35 * np.clip((y - lower) / 70, 0, 1)

    def paint(mask, value, ramp, mix=0.85):
        mask = mask & solid
        index = np.rint(np.clip(value[mask], 0, len(ramp) - 1)).astype(int)
        out[mask, :3] = np.rint(mix * np.asarray(ramp)[index] + (1 - mix) * rgb[mask])

    if name.startswith("demon"):
        # Deep garnet, vermilion and a small hot reflection on the enamel.
        red = (r > 32) & (r > 1.36 * g) & (g <= b + 12)
        level = np.interp(y, [10, 40, 65, 100, 165, 220], [0, 1, 2.6, 4.1, 6, 7])
        if name == "demon helmet":
            # A raised, curved ridge across the dome, relative to its own
            # bounding box so it follows the bob of the rider's head.
            rows, cols = np.nonzero(solid)
            if not len(rows):
                return out
            dy, dx = np.indices(y.shape)
            dy -= rows.min()
            dx -= cols.min()
            center = (cols.max() - cols.min()) // 2
            ridge = dx - center + (dy // 4)
            dome = (dy >= 2) & (dy <= 8)
            level += dome * np.where(ridge == -1, 1.45, np.where(ridge == 0, -1.25, 0))
        paint(red, level + 1.1 * bevel,
              [(43, 9, 28), (82, 10, 35), (133, 13, 38), (182, 23, 40),
               (224, 39, 38), (250, 76, 49), (255, 136, 84), (255, 216, 164)])
        gold = (g > b + 16) & (r > g * 1.15)
        paint(gold, (y - 42) / 36 + 1.5 * bevel,
              [(69, 26, 20), (121, 55, 20), (180, 92, 23), (229, 145, 36),
               (255, 200, 75), (255, 238, 160)])
    elif name.startswith("brass"):
        paint((y > 22) & (r >= g * 0.92) & (g > b + 6),
              (y - 30) / 31 + 1.2 * bevel,
              [(53, 31, 31), (91, 48, 29), (134, 76, 32), (176, 112, 42),
               (207, 148, 60), (234, 186, 89), (251, 217, 136), (255, 244, 202)])
    else:
        # Matte leather: a lighter rolled edge, with the buckle left alone.
        leather = (y > 15) & (r > g) & (g >= b) & (g < 0.85 * r)
        light = y * (1.42 if name == "leather boots" else 1)
        paint(leather, (light - 18) / 23 + 0.95 * bevel,
              [(40, 19, 23), (69, 32, 26), (102, 51, 32), (141, 76, 42),
               (175, 105, 58), (201, 136, 79), (223, 169, 110), (240, 204, 148)], 0.73)
    return out


def horned_helm(frame, way):
    """Crescent horns with chased brass sockets, anchored to the helmet
    layer after its mounted/foot fit. N/E/S/W use the body frame's axes.
    """
    ys, xs = np.nonzero(frame[..., 3])
    if not len(xs):
        return frame
    ox, oy = int(xs.min()), int(ys.min())
    out = frame.copy()
    ink = {'#': 0x100912, 'd': 0x42202a, 's': 0x835035, 'o': 0xb67938,
           'g': 0xf7b843, 'i': 0xffe3a3, 'w': 0xfff6d8, 'b': 0xc1996b,
           'r': 0xa5162b, 'v': 0xfa4125, 'f': 0xff8d37, 'p': 0x541125}

    def stamp(x, y, rows, mirror=False, inside=False):
        for j, row in enumerate(rows):
            for i, c in enumerate(row[::-1] if mirror else row):
                if c == '.':
                    continue
                u, v = ox + x + i, oy + y + j
                if not (0 <= u < out.shape[1] and 0 <= v < out.shape[0]):
                    raise ValueError("horn outside helmet frame")
                if inside and not frame[v, u, 3]:
                    continue
                rgb = ink[c]
                out[v, u] = (rgb >> 16, rgb >> 8 & 255, rgb & 255, 255)

    crescent = ('...##..', '..#i#..', '.#wb#..', '#wi#...', '#ibd#..',
                '.#ibsg#', '.#bsig#', '..#god#', '...#d#.')
    side = ('...##...', '..#i#...', '.#ib#...', '#wid#...',
            '#ib#....', '#ibs##..', '.#ibog#.', '..#igro#', '...#os#.', '....##..')
    if way in (0, 2):
        x = 1 if way == 0 else 0
        stamp(x - 4, -2, crescent)
        stamp(x + 11, -2, crescent, mirror=True)
        if way == 2:
            stamp(2, 7, ('...ogd....', '..ogigd...', 'igggvgggoo',
                         'd###g####d', '#if#o##fi#', '.dp#o##pd.',
                         '..d#od#d..', '...#gd#...', '....os....'), inside=True)
        else:
            stamp(5, 8, ('..o..', '.gdo.', 'orvro', '.opo.', '..s..'), inside=True)
    else:
        # The far socket is hidden by the dome. The near horn sweeps back.
        stamp(10, -3, ('.##..', '#i#..', '#ib#.', '#bsd#', '.#ds#'), mirror=way == 3)
        stamp(0, -1, side)
        if way == 1:
            stamp(11, 6, ('.gooo', '.o#..', 'iggo.', 'd###.', '.#fi#', '.#d#.', '.od..'), inside=True)
        else:
            stamp(9, 10, ('..g.', '.oro', '..o.'), inside=True)
    return out


_HEADGEAR = {'winged helmet', 'warrior helmet', 'legion helmet', 'soldier helmet',
             'royal helmet', 'crown helmet', 'dragon scale helmet', 'golden helmet'}


def fit_warrior(frame, way, mounted):
    """Align the closed helm to the head mask. Use a fixed anchor through
    each walk cycle so the visor never jumps between animation phases."""
    foot = ((1, 3), (1, 2), (2, 2), (3, 2))
    ride = ((0, 0), (0, 1), (0, 0), (0, 0))
    dx, dy = (ride if mounted else foot)[way]
    if not (dx or dy):
        return frame
    height, width = frame.shape[:2]
    crop = frame[:height - dy, :width - dx]
    if np.count_nonzero(crop[..., 3]) != np.count_nonzero(frame[..., 3]):
        raise ValueError("Warrior Helmet would be clipped")
    out = np.zeros_like(frame)
    out[dy:, dx:] = crop
    return out


def warrior_plate(frame, way):
    """Closed bronze helm. Work inside the fitted shell so the neck guard
    keeps its occlusion against the shoulders, including mounted steps."""
    y, x = np.nonzero(frame[..., 3])
    if not len(x):
        return frame
    out = frame.copy()
    # From cool reflected shadow to a warm highlight on the beaten ridge.
    ramp = np.array(((15, 12, 19), (46, 31, 36), (79, 51, 47),
                     (114, 82, 75), (151, 115, 99), (190, 154, 130),
                     (225, 190, 162), (248, 219, 192), (255, 244, 220)))
    red = frame[y, x, 0]
    for i in range(3):
        out[y, x, i] = np.rint(np.interp(red, [0, 35, 64, 86, 115, 142, 168, 200, 230], ramp[:, i]))
    # Paired hinges, a folded brow, narrow eye slit, fluted breathing plate.
    # The small plates share the head origin, never the canvas origin.
    plates = (
        (1, 2, ('.....754.....', '....8754.....', '...87654.....',
                '..876543.....', '.876543.64...', '.76543.532...',
                '.62...432....', '..523432.....', '...54322223..',
                '....76555432.', '.....322221..')),
        (3, 2, ('..765.......', '.78654......', '78765565....',
                '65554583765.', '433334234432', '....23211112',
                '...573576542', '...342515152', '....13515142',
                '.....2351422', '......123432', '.......1321.')),
        (1, 1, ('.....75.....', '....8754....', '...887544...',
                '..78765443..', '.778765443..', '678887655432',
                '455676544232', '211122111232', '67678765432.',
                '.6161715042.', '..151615132.', '...4151412..',
                '....35432...', '.....121....')),
        (1, 2, ('....765......', '...87654.....', '..876544.....',
                '.862.........', '7655543......', '22222243.....',
                '...653243....', '..5832.243...', '...32...243..',
                '....54322343.', '......654322.')),
    )
    dx, dy, relief = plates[way]
    left, top = int(x.min()) + dx, int(y.min()) + dy
    for j, row in enumerate(relief):
        for i, tone in enumerate(row):
            if tone == '.':
                continue
            u, v = left + i, top + j
            if frame[v, u, 3] and frame[v, u, 0] > 0:
                out[v, u, :3] = ramp[int(tone)]
    return out


def dress_helm(frame, way, name):
    """Accessories in local helmet coordinates. Keep the face opening and
    chin of the fitted layer, including its mounted occlusion."""
    if name == 'warrior helmet':
        return warrior_plate(frame, way)
    y, x = np.nonzero(frame[..., 3])
    if not len(x):
        return frame
    left, top = int(x.min()), int(y.min())
    out = frame.copy()
    colors = dict(zip('#dsbgiywactnprvf',
                      (0x0e101b, 0x43202a, 0x844221, 0xbe742b, 0xf7b839, 0xffed9e,
                       0x7198bc, 0xf4fbff, 0xbddcec, 0x53ded7, 0x16849a, 0x233852,
                       0x701538, 0xba2034, 0xf43c34, 0xff8960)))

    def place(u, v, rows, reverse=False, inset=False):
        for j, row in enumerate(rows):
            for i, key in enumerate(row[::-1] if reverse else row):
                if key == '.':
                    continue
                xx, yy = left + u + i, top + v + j
                if not (0 <= xx < out.shape[1] and 0 <= yy < out.shape[0]):
                    raise ValueError("helmet outside sprite")
                if inset and not frame[yy, xx, 3]:
                    continue
                color = colors[key]
                out[yy, xx] = color >> 16, color >> 8 & 255, color & 255, 255

    side = way in (1, 3)
    if name == 'winged helmet':
        # The old horned mould is transposed for the side views. Cut only
        # the two projecting tips; the sockets follow the skull.
        # Transfer the fitted plume's foreshortening to the blue shadows.
        # This also preserves distinct steps when the tips bend out of sight.
        blue = int(np.clip(len(x) - 175, -24, 24))
        colors['y'] += blue
        colors['a'] += blue // 2
        long_axis = (y - top) if side else (x - left)
        out[y[(long_axis < 8) | (long_axis > 18)], x[(long_axis < 8) | (long_axis > 18)]] = 0
        wing = ('##........', '#wa#......', '.#wwa#....', '#a#awwa#..',
                '#way#awy#.', '.#awwayny#', '..#yyynig#', '..#aaygbs#', '...##nsg#.', '......##..')
        if side:
            place(1, 4, ('..##.', '.#wa#', '.#ay#', '#wy#.', '#an#.'))
            place(-4, 7, wing)
        else:
            place(0, -5, wing)
            place(16, -5, wing, reverse=True)
        if not side:
            place(11, 0, ('.ig.', '.gb.', '.gb.', '.bs.'), inset=True)
        return out

    if name == 'legion helmet':
        plume = ('...######....', '..#fvvvrr##..', '.#fvvrvrprr#.',
                 '#vvrprprppp#.', '#rp#p#pd####.', '#p#..#igb#...', '.#...#bs#....')
        if side:
            place(0, -5, plume, reverse=way == 3)
            place(3, 4, ('..g..', '.gig.', 'bgsgb', '.bgb.', '..s..'), inset=True)
        else:
            place(4, -6, ('..##..', '.#fv#.', '#fvrp#', '#vrvp#', '#vrrp#',
                          '.#rp#.', '.#ig#.', '.#bs#.', '..g...'))
            place(5, 3, ('.ig.', '.gb.', '.gb.', '.gb.', '.bs.'), inset=True)

    elif name == 'soldier helmet':
        # Low steel cap, rolled brass brow and a riveted blue badge.
        if side:
            place(3, 1, ('..igb..', '.igb...', 'igb....', 'gb.....', 'b......'), inset=True)
            place(0, 6, ('iggiggggbbs', 'sbbsbbbssss'), inset=True)
            place(3, 5, ('.ig.', 'gyng', '.bs.'), inset=True)
        else:
            place(6, 0, ('igb','igb','gbb','gbs','gbs','gbs','gbs'), inset=True)
            place(0, 7, ('biggigggggbgbs','ssbbssssssbsds'), inset=True)
            place(5, 5, ('..i..','.igi.','gyayb','.bnb.','..s..'), inset=True)

    elif name == 'royal helmet':
        # Crimson plume with a split tip and a bright leading edge.
        plume = {
            2: (0, -3, ('.....######..', '...##fvvvrr#.', '..#fvvrprppr#', '.#fvrprp#..#.', '.#vrprp#.....', '#vrp#p#......', '#rp#.........', '#p#..........')),
            0: (0, -3, ('...##...', '..#fv##.', '.#fvrvr#', '#fvrprp#', '#vrprp#.', '#rp#p#..')),
            1: (-2, -2, ('.....####...', '...##fvvr##.', '..#fvvrprvr#', '.#fvrprp#p#.', '#vrprp#.....', '#rp#p#......', '.#..........')),
            3: (-1, -2, ('...######....', '..#ffvvvr##..', '.#fvrvrprvr#.', '#vrprp#p#prr#', '#rp#......#p#', '.#.........#.')),
        }
        place(*plume[way])
        if way == 2:
            place(5, 8, ('....ig.....', '.iigygiggb.', 'gbbgnysbbbs', '.s..bs...s.'), inset=True)
            place(5, 11, ('b.........b', 'gb.......gb', 'bs.......bs'), inset=True)
        else:
            place(*{0: (8, 7), 1: (6, 8), 3: (6, 7)}[way],
                  ('..i..', '.igi.', 'gyayb', '.bnb.', '..s..'), inset=True)

    elif name == 'crown helmet':
        # Velvet under the gold circlet. Keep the fitted plume's folds.
        r, g, b = frame[..., :3].astype(float).transpose(2, 0, 1)
        cloth = (r > 40) & (r > 1.8 * g) & (frame[..., 3] > 0)
        out[cloth, :3] = np.stack([r * 0.36, g * 0.56, r * 0.70], axis=2)[cloth]
        circlet = ('......#......', '..#..#i#..#..', '.#i#.#g#.#i#.',
                   '.#g#.igi#gb#.', '.#bgiywgigb#.', '.#gggytggbs#.', '..sbgbgbbs...')
        if way in (2, 0):
            place(4 if way == 2 else 3, -2, circlet)
            place(5 if way == 2 else 4, 7, ('iiiggiiggbs', 'bsbgywygsbs', '...sntns...', '....sb.....'), inset=True)
        else:
            place(3, -1, circlet, reverse=way == 3)
            place(3, 7, ('iigiggggbb', 'bsbywysbbs', '...ntn....'), inset=True)

    elif name == 'dragon scale helmet':
        colors.update(e=0x075442, m=0x17a16b, l=0x8bee9a, k=0x05302f)
        spine = ('#......', '#i#....', '#lg#...', '.#mb#..', '.#elmk.', '..#meek', '...#kk.')
        if side:
            place(-3, -3, spine)
            place(2, -4, spine)
            place(3, 4, ('..lm...', '.meek..', 'kigbk..', '.krek..', '..kk...'), inset=True)
        else:
            place(-3, -2, spine)
            place(9, -2, spine, reverse=True)
            place(4, -4, ('..#..', '.#i#.', '.#g#.', '#lmb#', '#mek#', '.#k#.'))
            if way == 2:
                place(1, 6, ('lmmeelmemme', 'ekkkmekkkke', '.fikekkkif.', '..kekekek..'), inset=True)
            else:
                place(4, 4, ('.lml.', 'memem', '.kle.', 'ememe', '.kek.'), inset=True)

    elif name == 'golden helmet':
        # Sunburst, shown edge-on in the side views.
        if side:
            place(1, -4, ('....##...', '...#ig#..', '..#igb#..', '.#igbs#..', '#igbs#...', '#bs##....'), reverse=way == 3)
            place(1, 3, ('...i...', '.gigi..', 'igbrbgi', '.gbfgb.', '...g...'), inset=True)
        else:
            place(1 if way == 2 else 2, -5,
                  ('.....#.....', '.#..#i#..#.', '.#i.#g#.i#.', '..#gbibg#..',
                   '#iggiwiggi#', '.#bsgrgsb#.', '...#bgb#...'))
            place(1 if way == 2 else 2, 4,
                  ('....igi....', '..iigigi...', 'iggbvfvbgig', 'bssbbrbbss.', '....sgs....'), inset=True)
    return out


def render(entry):
    """an entry's 72 frames, its archetype and its preview (south and east, standing, on the body)"""
    import paperdoll
    sprites, body = _state["sprites"], _state["body"]
    try:
        # every layer as the v5 integration draws it (paperdoll_x5_final: official moulds, the item's colours,
        # seams, the gate of paperdoll_x5_critic); it falls back to the engines of paperdoll_kit.make
        item = None
        if _state.get("inhand") and entry["slot"] in ("weapon", "shield"):
            from paperdoll_x6_inhand import make_x6
            item = make_x6(sprites, entry, _state["body_json"])
        if item is None:
            from paperdoll_x5_final import make_final
            item = make_final(sprites, entry)
        if is_carried(item):
            frames = {f: item.frame(f) for f in FRAMES}
        else:
            frames = {f: paperdoll.draw_item(body, item, f) for f in FRAMES}
        archetype = getattr(item, "archetype", "hand made")
        if entry["slot"] == "shield" and not getattr(item, "final", False) and not archetype.startswith("inhand"):
            # Tibia-ized (paperdoll_v4_stylepass): a shield is an icon resampled, the pass takes its noise out
            from paperdoll_v4_stylepass import stylise
            frames = stylise(frames, "shield", {f: body.base(f)["picture"] for f in FRAMES})
            archetype += " + stylepass"
        name = entry["name"].lower()
        levels = _METAL.get(name)
        if name == "magic plate armor" and entry["slot"] == "body":
            from magic_plate import draw as draw_plate
            frames = {f: draw_plate(frame[..., 3] > 0, body.joints[f], f[0]) for f, frame in frames.items()}
            archetype += " + magic plate"
        elif levels is not None:
            frames = {f: temper(frame, levels) for f, frame in frames.items()}
        elif name in _FINISH:
            frames = {f: finish_material(frame, name) for f, frame in frames.items()}
        if name == "demon helmet":
            frames = {f: horned_helm(frame, f[0]) for f, frame in frames.items()}
        if name in _HEADGEAR:
            frames = {f: dress_helm(frame, f[0], name) for f, frame in frames.items()}
        if name == "warrior helmet" and entry["slot"] == "head":
            frames = {f: fit_warrior(frame, f[0], f[3]) for f, frame in frames.items()}
        if entry["slot"] == "head":
            import helm_relief
            style = helm_relief.STYLES.get(name) or helm_relief.LEGACY.get(entry["id"])
            if style:
                frames = {f: helm_relief.finish(frame, f[0], name, style) for f, frame in frames.items()}
                archetype += " + helm relief"
        if entry["slot"] == "body":
            from forged_armor import MATERIALS, STYLES, dress
            if name in MATERIALS or name in STYLES:
                frames = dress(frames, body.joints, name)
                archetype += " + forged armor"
        if entry["slot"] == "weapon" and _state.get("inhand"):
            import relic_colors
            if name in relic_colors.STYLES:
                frames = {f: relic_colors.draw(frame, f[0], name) for f, frame in frames.items()}
                archetype += " + relic colors"
        if entry["slot"] == "feet":
            import boot_trim
            if name in boot_trim.STYLES:
                frames = boot_trim.dress(frames, body.joints, name)
                archetype += " + boot trim"
        if entry["slot"] == "legs":
            import leg_plates
            if name in leg_plates.SETS:
                frames = leg_plates.dress(frames, body.joints, name)
                archetype += " + leg plates"
        import starter_attire
        if name in starter_attire.NAMES and (name not in starter_attire.HELD or _state.get("inhand")):
            frames = starter_attire.dress(frames, body.joints, name)
            archetype += " + starter attire"
        drawn = drawn_layer(name)
        if drawn is not None:
            frames = {f: drawn[i] for i, f in enumerate(FRAMES)}
            archetype = "drawn from an example"
        entry = dict(entry, behind=behind_ways(item, entry["slot"]))
        if entry["slot"] == "body":
            import wardrobe
            frames = wardrobe.tailor(frames, body.joints, entry)
            archetype += " + tailored"
        if entry["slot"] in ("weapon", "shield") and _state.get("inhand"):
            import hand_pose
            frames = hand_pose.fit(frames, body.joints, entry)
            if entry["slot"] == "weapon" and entry["behind"] == [2, 3]:
                entry["behind"] = [3]  # front-facing bow held in front of the tunic
    except Exception as error:  # one item that fails is reported, the others go on
        return entry, None, "error: %s" % error, None
    preview = [wearing(body, frames[(way, False, 0, False)], (way, False, 0, False), entry["behind"]) for way in (2, 1)]
    stack = np.stack([frames[f] for f in FRAMES])
    return entry, stack, archetype, preview


def drawn_layer(name):
    """the 72 frames of an item drawn from an example picture (paperdoll_example.py, paperdoll_drawn.npz), or None"""
    if "drawn" not in _state:
        path = os.path.join(HERE, "paperdoll_drawn.npz")
        _state["drawn"] = dict(np.load(path)) if os.path.exists(path) else {}
    return _state["drawn"].get(name)


def behind_ways(item, slot):
    """the ways (0 N, 1 E, 2 S, 3 W) in which the client draws the layer behind the body: an item says so itself
    (on_top, a way -> bool); a weapon or shield on the back that does not is behind going east and south"""
    on_top = getattr(item, "on_top", None)
    if on_top is None:
        on_top = {0: True, 1: False, 2: False, 3: True} if slot in ("weapon", "shield") else {}
    return sorted(way for way, top in on_top.items() if not top)


def wearing(body, layer, frame, behind):
    """the body wearing one layer, as the client draws it (behind it in the ways `behind` lists)"""
    base = body.base(frame)
    figure = colourize(Image.fromarray(base["picture"]), Image.fromarray(base["mask"]), COLOURS)
    out = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    picture = Image.fromarray(layer)
    if frame[0] in behind:
        out.alpha_composite(picture)
        out.alpha_composite(figure)
    else:
        out.alpha_composite(figure)
        out.alpha_composite(picture)
    return np.array(out)


def contact_sheets(out_dir, slot, done, sprites, per_sheet=48):
    """the items of one slot: icon, south, east, the name and archetype under them"""
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 10)
    except OSError:
        font = ImageFont.load_default()
    crop, zoom, columns = 44, 2, 6
    cell_w, cell_h = (32 + 2 * crop) * zoom + 8, crop * zoom + 26
    for n, first in enumerate(range(0, len(done), per_sheet)):
        chunk = done[first:first + per_sheet]
        rows = (len(chunk) + columns - 1) // columns
        sheet = Image.new("RGB", (columns * cell_w, rows * cell_h), (88, 120, 60))
        draw = ImageDraw.Draw(sheet)
        for k, (entry, archetype, preview) in enumerate(chunk):
            x, y = (k % columns) * cell_w, (k // columns) * cell_h
            sheet.paste(icon(sprites, entry["id"]).resize((32 * zoom, 32 * zoom), Image.NEAREST), (x, y),
                        icon(sprites, entry["id"]).resize((32 * zoom, 32 * zoom), Image.NEAREST))
            for j, picture in enumerate(preview):
                p = Image.fromarray(picture).crop((64 - crop, 64 - crop, 64, 64)).resize((crop * zoom, crop * zoom), Image.NEAREST)
                sheet.paste(p, (x + 32 * zoom + j * crop * zoom, y), p)
            draw.text((x + 2, y + crop * zoom + 1), "%d %s" % (entry["id"], entry["name"][:26]), fill=(255, 255, 255), font=font)
            draw.text((x + 2, y + crop * zoom + 12), archetype[:40], fill=(255, 230, 140), font=font)
        sheet.save(os.path.join(out_dir, "sheet_%s_%02d.png" % (slot, n)))


# ------------------------------------------------------------------ stable look numbers
# A layer's look number was its place in the catalog, so an item added in the middle moved every later look by one,
# and a client and a server a version apart drew the wrong item (a wand shown as a crossbow). Now a layer keeps its
# look: the registry (paperdoll_looks.json) holds every look given, by what makes a layer (its slot and its icon's
# sprite) with its items; a new layer gets the next look after the highest ever given, and a layer gone leaves a hole
# (its row stays, "retired", so its number is never given to another item).

def server_rows(path, sprites):
    """the registry's rows read off the server's table (scripts/paperdoll/layers.lua): the looks in use before the
    registry existed, each with its slot, its items and its icon (the icon of its first item in the sprites)"""
    import re
    rows = {}
    for line in open(path, encoding="utf-8", errors="replace"):
        match = re.match(r'\s*\[(\d+)\] = \{ (\d+), "(\w+)" \}, -- (.*)', line)
        if not match:
            continue
        item_id, look, slot, name = int(match.group(1)), int(match.group(2)), match.group(3), match.group(4)
        row = rows.setdefault(look, {"look": look, "slot": slot, "ids": [], "name": name.strip()})
        row["ids"].append(item_id)
    for row in rows.values():
        thing = sprites.objects.get(row["ids"][0])
        row["icon"] = int(thing.frame_group[0].sprite_info.sprite_id[0]) if thing is not None else None
    return sorted(rows.values(), key=lambda row: row["look"])


def known_looks(registry, server_lua, sprites):
    """the looks given so far: the registry's, or, before there was one, the server table's"""
    if registry and os.path.exists(registry):
        return json.load(open(registry))["layers"]
    if server_lua and os.path.exists(server_lua):
        return server_rows(server_lua, sprites)
    return []


def number_layers(unique, known, entries=()):
    """each layer's look (layer["look"]): the one it had (by slot and icon, else by one of its items), or the next
    after the highest ever given. A layer kept is drawn and named from the item it was before (its row's first id,
    from `entries`): an item added to it (a range's id below the others) would rename it. Returns the registry's
    rows: every layer, then the looks no layer has now"""
    entry_of = {entry["id"]: entry for entry in entries}
    by_key = {(row["slot"], row["icon"]): row for row in known if not row.get("retired")}
    by_id = {item_id: row for row in known if not row.get("retired") for item_id in row["ids"]}
    taken = set()
    for layer in unique:
        row = by_key.get((layer["slot"], layer["icon"]))
        if row is None:
            row = next((by_id[i] for i in layer["ids"] if i in by_id and by_id[i]["slot"] == layer["slot"]), None)
        if row is not None and row["look"] not in taken:
            first = row["ids"][0]
            if first != layer["id"] and first in layer["ids"] and first in entry_of:
                ids = [first] + [i for i in layer["ids"] if i != first]
                layer.clear()
                layer.update(dict(entry_of[first], ids=ids))
            layer["look"] = row["look"]
            taken.add(row["look"])
    top = max([row["look"] for row in known] + [FIRST_LAYER - 1])
    for layer in unique:
        if "look" not in layer:
            top += 1
            layer["look"] = top
            taken.add(top)
    rows = [{"look": layer["look"], "slot": layer["slot"], "icon": layer["icon"], "ids": layer["ids"],
             "name": layer["name"]} for layer in unique]
    rows += [dict(row, retired=True) for row in known if row["look"] not in taken]
    return sorted(rows, key=lambda row: row["look"])


def write_looks(path, rows):
    """the registry, a row a line (a new layer is one new line in a diff)"""
    lines = [json.dumps(row, ensure_ascii=False, sort_keys=True) for row in rows]
    open(path, "w", encoding="utf-8").write('{"base": %d, "layers": [\n%s\n]}\n' % (BASE_LOOK, ",\n".join(lines)))


def lua_string(text):
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("things"), parser.add_argument("pb2"), parser.add_argument("body"), parser.add_argument("out")
    parser.add_argument("--items"), parser.add_argument("--slots"), parser.add_argument("--pack")
    parser.add_argument("--client-lua"), parser.add_argument("--server-lua")
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2)))
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--without", default="")
    parser.add_argument("--inhand", action="store_true")
    parser.add_argument("--custom")
    parser.add_argument("--looks", default=LOOKS)
    parser.add_argument("--renumber", action="store_true")
    args = parser.parse_args()
    os.makedirs(args.out, exist_ok=True)
    custom = args.custom or args.pack
    _init(args.things, args.pb2, args.body, args.inhand, custom)
    sprites, body = _state["sprites"], _state["body"]

    entries = catalog(sprites, args.items, quivers=args.inhand, fists=args.inhand, held=args.inhand)
    slots = args.slots.split(",") if args.slots else SLOT_ORDER
    slots = [s for s in slots if s not in args.without.split(",")]
    entries = [e for e in entries if e["slot"] in slots]
    entries.sort(key=lambda e: (SLOT_ORDER.index(e["slot"]), e["id"]))
    # items alike (the same sprite, the same slot) share one layer
    layer_of, unique = {}, []
    for entry in entries:
        key = (entry["slot"], entry["icon"])
        if key in layer_of:
            layer_of[key]["ids"].append(entry["id"])
        else:
            layer_of[key] = dict(entry, ids=[entry["id"]])
            unique.append(layer_of[key])
    if args.limit:
        unique = unique[:args.limit]
    whole = not args.slots and not args.limit and not args.without
    registry = None
    if args.renumber or not whole:
        for look, layer in enumerate(unique, FIRST_LAYER):
            layer["look"] = look
    else:
        registry = number_layers(unique, known_looks(args.looks, args.server_lua, sprites), entries)
        # drawn and packed in look order: the layers kept get the same sprites as before, the new ones follow
        unique.sort(key=lambda layer: layer["look"])
    print("%d items, %d layers, looks up to %d" % (len(entries), len(unique), max([l["look"] for l in unique] + [0])),
          flush=True)

    writer = None
    if args.pack and not args.slots:
        from pack_outfits import PackWriter
        last = max([layer["look"] for layer in unique] + [row["look"] for row in registry or []] + [FIRST_LAYER])
        writer = PackWriter(args.pack, args.pb2, list(range(BASE_LOOK, max(last, LAST_LOOK) + 1)))
        writer.add({"id": BASE_LOOK, "name": "Body (paper doll base)",
                    "frames": {f: (Image.fromarray(body.base(f)["picture"]), Image.fromarray(body.base(f)["mask"])) for f in FRAMES}})

    table, done, failed = [], {s: [] for s in slots}, []
    initargs = (args.things, args.pb2, args.body, args.inhand, custom)
    with multiprocessing.Pool(args.workers, initializer=_init, initargs=initargs) as pool:
        for n, (entry, stack, archetype, preview) in enumerate(pool.imap(render, unique, chunksize=2)):
            look = entry["look"]
            if stack is None:
                failed.append((entry["id"], entry["name"], archetype))
                continue
            if writer:
                writer.add({"id": look, "name": entry["name"] + " (paper doll)", "layers": 1, "addon": True,
                            "frames": {f: (Image.fromarray(stack[i]),) for i, f in enumerate(FRAMES)}})
            table.append({"look": look, "ids": entry["ids"], "name": entry["name"], "slot": entry["slot"],
                          "priority": PRIORITY[entry["slot"]], "archetype": archetype,
                          "behind": entry["behind"]})
            done[entry["slot"]].append((entry, archetype, preview))
            if n % 100 == 0:
                print("  %d/%d" % (n, len(unique)), flush=True)
    if writer:
        print("%d sprites in %s" % (writer.close(), args.pack))
    if registry is not None and writer:
        write_looks(args.looks, registry)
        print("looks kept in", args.looks)
    for slot in slots:
        contact_sheets(args.out, slot, done[slot], sprites)
    json.dump({"base": BASE_LOOK, "layers": table, "failed": failed}, open(os.path.join(args.out, "layers.json"), "w"), indent=0)
    counts = {}
    for row in table:
        counts[row["archetype"]] = counts.get(row["archetype"], 0) + 1
    print("archetypes:", json.dumps(counts, indent=0))
    if failed:
        print("failed:", failed[:20])

    if args.client_lua:
        lines = ["-- Generated by tools/spriter/paperdoll_all.py: every paper doll layer, its outfit, the order it is",
                 "-- drawn in and the ways (0 N, 1 E, 2 S, 3 W) it is drawn behind the body. Do not edit; run the tool again.",
                 "EquipmentDolls = EquipmentDolls or {}", "EquipmentDolls.LAYERS = {"]
        for row in table:
            behind = ", behind = { %s }" % ", ".join(str(w) for w in row["behind"]) if row["behind"] else ""
            lines.append("    { look = %d, name = %s, priority = %d%s }," % (
                row["look"], lua_string(row["name"]), row["priority"], behind))
        lines.append("}")
        open(args.client_lua, "w", encoding="latin-1", errors="replace").write("\n".join(lines) + "\n")
    if args.server_lua:
        lines = ["-- Generated by tools/spriter/paperdoll_all.py in brevesotserv-client: the paper doll layer of every",
                 "-- item that has one, by item id (slot: head, body, legs, feet, shield, weapon). Do not edit.",
                 "PaperdollEquipment = PaperdollEquipment or {}", "PaperdollEquipment.LAYERS = {"]
        for row in table:
            for item_id in row["ids"]:
                lines.append('\t[%d] = { %d, "%s" }, -- %s' % (item_id, row["look"], row["slot"], row["name"].replace("\n", " ")))
        lines.append("}")
        open(args.server_lua, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("ok", len(table), "layers")


if __name__ == "__main__":
    main()
