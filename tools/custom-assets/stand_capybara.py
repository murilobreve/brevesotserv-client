"""The capybaras' frames, from the painted ones.
  python3 stand_capybara.py art/capivara art/capivara_viva
  python3 stand_capybara.py art/capivara_fundador art/capivara_fundador_viva --crown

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
# the eye: the rows that fill with fur when it closes, their columns, the column that fur comes from, and the lid
EYE = {'leste': ((45, 46), (51, 53), 54, (46, 51, 53)), 'oeste': ((48, 49), (23, 25), 22, (49, 23, 25))}
LID = (52, 26, 22, 255)
BLINK = (5, 13)
# the golden one's crown: always upright, so not in leste.png and oeste.png, which are turned to make the other two
CROWN = ('H...H...H',
         'YY.YHY.YY',
         'YHYYHYYHY',
         'DYRYYYPYD',
         'BBBBBBBBB')
CROWN_TONES = {'H': (255, 244, 168), 'Y': (255, 201, 40), 'D': (190, 112, 10), 'R': (222, 28, 60), 'P': (255, 124, 140),
               'B': (74, 38, 8)}
CROWN_RIM = (96, 48, 8, 255)
CROWN_AT = {'leste': (41, 33), 'sul': (37, 38), 'oeste': (17, 35), 'norte': (40, 19)}  # column and row of its corner
# how the head moves in the eight steps: down going east and west, to the right going south and north
STEPS = {'leste': (0, 1, 2, 1, 0, 1, 2, 1), 'oeste': (0, 1, 0, -1, 0, 1, 0, -1)}


def head(way):
    y, x = np.mgrid[:64, :64]
    # up to the saddle on one side; where the throat or the shoulder is under it, only down to them
    here, free = (x >= 38, x >= 54) if way == 'leste' else (x <= 32, x <= 28)
    return here & (y <= np.where(free, 53, 49))


def lowered(a, way):
    part = head(way) & (a[..., 3] > 0)
    out = a.copy()
    out[part & ~np.roll(part, 1, 0)] = 0
    for y, x in zip(*np.nonzero(part)):
        if y + 1 < 64:
            out[y + 1, x] = a[y, x]
    return out


def blink(a, way):
    rows, (x0, x1), fur, (last, l0, l1) = EYE[way]
    out = a.copy()
    for y in rows:
        out[y, x0:x1] = a[y, fur]
    out[last, l0:l1] = LID
    return out


def outlined(a):
    """One black pixel all around"""
    out = a.copy()
    for _ in range(2):
        full = out[..., 3] > 0
        for y, x in zip(*np.nonzero(full & (out[..., :3].astype(int).sum(-1) > 40))):
            open_ = [(i, j) for i, j in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1))
                     if 0 <= i < 64 and 0 <= j < 64 and not full[i, j]]
            if open_:
                out[y, x] = (0, 0, 0, 255)
    return out


def crowned(a, way, move):
    out = a.copy()
    x0, y0 = CROWN_AT[way]
    x0, y0 = (x0, y0 + move) if way in OTHER else (x0 + move, y0)
    spots = [(y0 + j, x0 + i, c) for j, row in enumerate(CROWN) for i, c in enumerate(row) if c != '.']
    for y, x, c in spots:
        out[y, x] = (*CROWN_TONES[c], 255)
    for y, x, _ in spots:
        for i, j in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
            if not out[i, j, 3]:
                out[i, j] = (0, 0, 0, 255)
            elif (i, j) not in {(b, a) for b, a, _ in spots}:
                out[i, j] = CROWN_RIM  # over the fur, or gold on gold does not show
    return out


def main(source, target, crown):
    os.makedirs(target, exist_ok=True)

    def save(a, way, suffix, move=0):
        east = outlined(a)
        for to, picture in ((way, east), (OTHER[way], east.transpose(1, 0, 2))):
            Image.fromarray(crowned(picture, to, move) if crown else picture).save(f'{target}/{to}{suffix}.png')

    for way in OTHER:
        still = np.array(Image.open(f'{source}/{way}.png').convert('RGBA'))
        save(still, way, '')
        for phase in range(8):
            save(np.array(Image.open(f'{source}/{way}_{phase}.png').convert('RGBA')), way, f'_{phase}', STEPS[way][phase])
        for n in range(16):
            down = n not in BLINK and n % 4 >= 2
            save(blink(still, way) if n in BLINK else lowered(still, way) if down else still, way, f'_parado_{n}', int(down))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], '--crown' in sys.argv)
