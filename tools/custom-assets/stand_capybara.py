"""The capybaras' frames, from the painted ones.
  python3 stand_capybara.py art/capivara art/capivara_viva
  python3 stand_capybara.py art/capivara_fundador art/capivara_fundador_viva

Then build_mounts.py with --late-mounts 2903 and 2939. This reads leste.png, oeste.png and
<leste|oeste>_0..7.png (64x64, tools/spriter/PAINTED_SHEETS.md says how they were painted)
and writes the four directions plus <direction>_parado_0..15.png, the standing animation.

Only the east and the west are drawn. In the game's camera whatever is high goes up and left
by the same amount, so the south is the east with x and y changed and the north is the west
the same way. The official mounts keep to it pixel by pixel in every phase (War Bear, Water
Buffalo, Rapid Boar, Noble Lion, Donkey, Stone Rhino).

Standing, the head goes down one pixel and back four times, and blinks twice.
"""
import os, sys
import numpy as np
from PIL import Image

OTHER = {'leste': 'sul', 'oeste': 'norte'}
# the eye: its rows (the last one stays as the closed lid) and its columns
EYE = {'leste': (40, 41, 47, 50), 'oeste': (40, 41, 25, 27)}
LID = (52, 26, 22, 255)
BLINK = (5, 13)
CROWN = 39  # above this row the outline is added around, not taken from the crown


def head(way):
    y, x = np.mgrid[:64, :64]
    return (x >= 38) & (y < 38 + (x - 37) * 1.15) if way == 'leste' else (x <= 33) & (y < 38 + (33 - x) * 1.2)


def lowered(a, way):
    part = head(way) & (a[..., 3] > 0)
    out = a.copy()
    out[part & ~np.roll(part, 1, 0)] = 0
    for y, x in zip(*np.nonzero(part)):
        if y + 1 < 64:
            out[y + 1, x] = a[y, x]
    return out


def blink(a, way):
    top, last, x0, x1 = EYE[way]
    out = a.copy()
    out[top:last, x0:x1 + 1] = a[top - 2, x0:x1 + 1]
    out[last, x0:x1 + 1] = LID
    return out


def outlined(a):
    """One black pixel all around"""
    out = a.copy()
    for _ in range(2):
        full = out[..., 3] > 0
        for y, x in zip(*np.nonzero(full & (out[..., :3].astype(int).sum(-1) > 40))):
            open_ = [(i, j) for i, j in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1))
                     if 0 <= i < 64 and 0 <= j < 64 and not full[i, j]]
            if open_ and y >= CROWN:
                out[y, x] = (0, 0, 0, 255)
            else:
                for i, j in open_:
                    out[i, j] = (0, 0, 0, 255)
    return out


def main(source, target):
    os.makedirs(target, exist_ok=True)

    def save(a, way, suffix):
        picture = Image.fromarray(outlined(a))
        picture.save(f'{target}/{way}{suffix}.png')
        picture.transpose(Image.Transpose.TRANSPOSE).save(f'{target}/{OTHER[way]}{suffix}.png')

    for way in OTHER:
        still = np.array(Image.open(f'{source}/{way}.png').convert('RGBA'))
        save(still, way, '')
        for phase in range(8):
            save(np.array(Image.open(f'{source}/{way}_{phase}.png').convert('RGBA')), way, f'_{phase}')
        for n in range(16):
            save(blink(still, way) if n in BLINK else still if n % 4 < 2 else lowered(still, way), way, f'_parado_{n}')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
