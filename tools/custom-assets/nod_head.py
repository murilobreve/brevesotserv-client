"""The head of a mount moves with its step, and now and then while it stands.
  python3 nod_head.py art/capivara art/capivara_viva
  python3 nod_head.py art/capivara_fundador art/capivara_fundador_viva

Then build_mounts.py with --late-mounts 2903 and 2939. This reads <direction>.png and
<direction>_0..7.png, whose head is still, and writes them with the head moved, plus <direction>_parado_0..N.png, the standing animation
(IDLE; build_mounts.py puts it in for a mount with 'idle'). The legs and the body
stay as they are: only the pixels of HEAD move, half way at the neck and the whole
way at the snout, and what they leave behind takes the pixel just outside of them.
The golden one wears its crown before it comes here, so the crown goes along.
"""
import os, sys
import numpy as np
from PIL import Image

# the head of the standing frame: box (x0, y0, x1, y1), and where the half way and
# the whole way start, along x for the ones seen from the side, along y for the others
HEAD = {
    'leste': ((46, 26, 64, 53), 'x', 46, 56),
    'oeste': ((12, 26, 30, 53), 'x', 29, 19),
    'sul': ((34, 37, 49, 62), 'y', 38, 49),
    'norte': ((38, 8, 53, 25), 'y', 24, 18),
}
# the fore paw under the chin, that stays on the ground
PAW = {'sul': (43, 57)}
# above the ears, to the left, the cloth is the body's
CLOTH = {'sul': (38, 42)}
# what finds the head in a walking frame, that goes up and down with the body
FIND = {'sul': (34, 42, 50, 62), 'leste': (47, 38, 64, 51), 'norte': (39, 16, 53, 24), 'oeste': (12, 38, 29, 51)}
# (side, down) at the snout. Seen from the side only `down` counts: two nods a cycle, one
# for each fore leg; from the front and from behind it also swings to each side
STEP = {'side': [(0, 0), (0, 1), (0, 2), (0, 1), (0, 0), (0, 1), (0, 2), (0, 1)],
        'front': [(0, 0), (-1, 1), (-2, 1), (-1, 0), (0, 0), (1, 1), (2, 1), (1, 0)]}
IDLE = {'side': [(0, 0), (0, 1), (0, 2), (0, 1), (0, 0), (0, -1), (0, -1), (0, 0)],
        'front': [(0, 0), (-1, 0), (-2, 1), (-1, 0), (0, 0), (1, 0), (2, 0), (1, 0)]}


def found(still, frame, d):
    x0, y0, x1, y1 = FIND[d]
    piece = still[y0:y1, x0:x1].astype(int)
    solid = piece[..., 3] > 0
    best = None
    wide = np.pad(frame, ((4, 4), (4, 4), (0, 0))).astype(int)
    for dy in range(-3, 4):
        for dx in range(-3, 4):
            there = wide[y0 + dy + 4:y1 + dy + 4, x0 + dx + 4:x1 + dx + 4]
            miss = np.abs(there - piece)[solid].mean() + .01 * (abs(dx) + abs(dy))
            if best is None or miss < best[0]:
                best = (miss, dx, dy)
    return best[1:]


def moved(a, d, side, down, at):
    (x0, y0, x1, y1), axis, half, whole = HEAD[d]
    x0, x1, y0, y1 = max(0, x0 + at[0]), min(64, x1 + at[0]), max(0, y0 + at[1]), min(64, y1 + at[1])
    way = 1 if whole > half else -1
    whole += at[0] if axis == 'x' else at[1]

    def amount(where, much):
        return much if (where - whole) * way >= 0 else int(np.sign(much)) * (abs(much) // 2 + abs(much) % 2 * (abs(much) > 1))

    def shifted(line, lo, hi, s, keep=False):
        """line[lo:hi] goes s further; what it leaves takes the pixel just outside, or stays (keep)"""
        out = line.copy()
        if not s:
            return out
        outside = line[lo - 1] if s > 0 else (line[hi] if hi < 64 else np.zeros(4, line.dtype))
        if lo == 0 and s > 0:
            outside = np.zeros(4, line.dtype)
        for i in range(lo, hi):
            out[i] = outside if not keep and not lo <= i - s < hi else out[i]
        for i in range(lo, hi):
            if 0 <= i + s < 64 and line[i, 3]:
                out[i + s] = line[i]
            elif lo <= i + s < hi:
                out[i + s] = line[i]
        return out

    paw = PAW.get(d, (64, 64))
    paw = paw[0] + at[0], paw[1] + at[1]
    cloth = CLOTH.get(d, (0, 0))
    cloth = cloth[0] + at[0], cloth[1] + at[1]
    o = a.copy()
    if down:
        for x in range(x0, x1):
            o[:, x] = shifted(o[:, x], y0, min(y1, paw[1]) if x >= paw[0] else y1, amount(x, down) if axis == 'x' else down)
    if side:
        for y in range(y0, min(64, y1 + max(0, down))):
            low = y >= paw[1] + down
            left = max(x0, cloth[0]) if y < cloth[1] + down else x0
            o[y] = shifted(o[y], left, min(x1, paw[0]) if low else x1, amount(y, side), low and side < 0)
    # a pixel left alone in the air
    solid = np.pad(o[..., 3] > 0, 1).astype(int)
    near = sum(np.roll(solid, (i, j), (0, 1)) for i in (-1, 0, 1) for j in (-1, 0, 1))[1:-1, 1:-1]
    o[near == 1] = 0
    return o


def main(src, dst):
    os.makedirs(dst, exist_ok=True)
    for d in HEAD:
        view = 'side' if HEAD[d][1] == 'x' else 'front'
        read = lambda tail: np.array(Image.open(f'{src}/{d}{tail}.png').convert('RGBA'))
        still = read('')
        Image.fromarray(still).save(f'{dst}/{d}.png')
        for i, (side, down) in enumerate(STEP[view]):
            frame = read(f'_{i}')
            Image.fromarray(moved(frame, d, side, down, found(still, frame, d))).save(f'{dst}/{d}_{i}.png')
        for i, (side, down) in enumerate(IDLE[view]):
            Image.fromarray(moved(still, d, side, down, (0, 0))).save(f'{dst}/{d}_parado_{i}.png')


if __name__ == '__main__':
    main(*sys.argv[1:3])
