"""The Bomb Arena's pictures (the owner, 2026-12-29: "deixar bonitao o bomberman"), for tools/custom-assets/build_props.py.

    python3 -B tools/bomb-arena/draw_arena.py [--show out.png]

writes tools/custom-assets/art/props/bomb/*.png. Everything is made here by formula, nothing is painted by hand or by a
model: solid.py is a small sculptor (solids lit from one side and seen from the game's angle), pieces.py what stands in the
arena, ground.py the slabs, the border and the magma, flames.py the blast. So a pillar, a crate and a power have the same
light, and another colour is one number away.
"""
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flames  # noqa: E402
import ground  # noqa: E402
import pieces  # noqa: E402
from solid import image  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'custom-assets', 'art', 'props', 'bomb')
MAGMA, BOMB, HOT, GLINT, FIRE = 6, 8, 6, 12, 8  # frames


def strip(frames):
    """the frames one under the other"""
    out = Image.new('RGBA', (frames[0].width, frames[0].height * len(frames)))
    for n, frame in enumerate(frames):
        out.paste(frame, (0, n * frames[0].height))
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    opaque = lambda c: image(np.dstack([c, np.ones(c.shape[:2], np.float32)]))
    made = {
        'floor': image(ground.floor()),
        'marks': image(ground.marks()),
        'border': image(ground.arena()),
        'border-room': image(ground.arena(True)),
        'magma': strip([opaque(ground.magma(n, MAGMA)) for n in range(MAGMA)]),
        'pillar': image(pieces.pillar()),
        'crate': strip([image(pieces.crate(n)) for n in range(3)]),
        'stone': image(pieces.stone()),
        'bomb': strip([pieces.bomb(n / BOMB) for n in range(BOMB)]),
        'bomb-hot': strip([pieces.bomb(n / HOT, True) for n in range(HOT)]),
        'brazier': strip([pieces.brazier(n / FIRE) for n in range(FIRE)]),
        'blast-splinters': strip([flames.splinters(n) for n in range(6)]),
        'landing': strip([flames.landing(n) for n in range(7)]),
        'glow': strip([flames.warning(n) for n in range(4)]),
    }
    for n in range(3):
        made['falling-%d' % (3 - n)] = flames.falling(n)
    for hue in ('gold', 'blue', 'red'):
        made['firework-' + hue] = strip([flames.firework(hue, n) for n in range(9)])
    for kind in pieces.POWERS:
        made['power-' + kind] = strip([pieces.power(kind, n / 5 if n < 5 else -1) for n in range(GLINT)])
    for kind in flames.KINDS:
        made['blast-' + kind] = strip([flames.flame(kind, n) for n in range(flames.FRAMES)])
    for name, picture in made.items():
        picture.save(os.path.join(OUT, name + '.png'), optimize=True)
    print(len(made), 'pictures in', os.path.normpath(OUT))


if __name__ == '__main__':
    main()
