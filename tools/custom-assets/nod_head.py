"""The body and the head of a mount move with its step, and it breathes while it stands.
  python3 nod_head.py art/capivara art/capivara_viva
  python3 nod_head.py art/capivara_fundador art/capivara_fundador_viva

Then build_mounts.py with --late-mounts 2903 and 2939. This reads <direction>.png and
<direction>_0..7.png, where only the legs walk, and writes them alive, plus
<direction>_parado_0..N.png, the standing animation (IDLE; build_mounts.py puts it in
for a mount with 'idle').

The head (moved): only the pixels of HEAD move, half way at the neck and the whole way at
the snout, and what they leave behind takes the pixel just outside of them. The golden
one wears its crown before it comes here, so the crown goes along.

The body (alive): every official mount's saddle moves with RIDER, the way every official
rider drawn on a mount does (measured on both), so ours does exactly that. The rest of the
body follows the saddle as a wave: the shoulders a little before, the haunches and the
belly a little after. The paws stay on the ground.

The seat (seated): the saddle goes under the rider, where the official mounts have it.
"""
import os, sys
import numpy as np
from PIL import Image
from scipy import ndimage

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
STEP = {'side': [(0, 0), (0, 1), (0, 1), (0, 0), (0, 0), (0, 1), (0, 1), (0, 0)],
        'front': [(0, 0), (-1, 1), (-2, 1), (-1, 0), (0, 0), (1, 1), (2, 1), (1, 0)]}
# the standing head (side, down) and how full of air the body is, 0 to 2: four breaths, a look to
# one side in the second and to the other in the fourth
LOOK = {'side': [(0, 0), (0, 1), (0, 2), (0, 1), (0, 0), (0, -1)],
        'front': [(0, 0), (-1, 0), (-2, 1), (1, 0), (2, 0), (1, 0)]}
IDLE = [(0, 0), (0, 1), (0, 2), (0, 1), (0, 0), (1, 1), (2, 2), (2, 1), (2, 0), (1, 1), (0, 2), (0, 1), (0, 0), (5, 1), (5, 2), (0, 1)]
IDLE_FRONT = [(0, 0), (0, 1), (0, 2), (0, 1), (0, 0), (1, 1), (2, 2), (2, 1), (2, 0), (1, 1), (0, 2), (0, 1), (0, 0), (3, 1), (4, 2), (3, 1)]

# how far a rider and the saddle go in each walking phase, on their axis: the same in every official mount
RIDER = {'leste': ('y', lambda p: 1 - np.cos(np.pi * p / 2)), 'oeste': ('y', lambda p: np.sin(np.pi * p / 2)),
         'sul': ('x', lambda p: 1 - np.cos(np.pi * p / 2)), 'norte': ('x', lambda p: np.sin(np.pi * p / 2))}
# the saddle: box (x0, y0, x1, y1), moves in one piece
SADDLE = {'leste': (27, 32, 45, 50), 'oeste': (31, 31, 49, 50), 'sul': (35, 23, 52, 42), 'norte': (35, 25, 52, 39)}
# seen from the side: the belly's last row (the paws are below), the ends of the haunches and where the head begins
SIDE = {'leste': (55, 20, 47), 'oeste': (54, 55, 29)}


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
            # the corner of the saddle comes down to here
            o[:, x] = shifted(o[:, x], y0 + 2 if d == 'sul' and x < 39 + at[0] else y0, min(y1, paw[1]) if x >= paw[0] else y1, amount(x, down) if axis == 'x' else down, d == 'sul')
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


def level(value):
    """to whole pixels, a half always the same way"""
    return int(np.floor(value + .5))


def ramp(value, start, end):
    """0 at start, 1 at end"""
    return float(np.clip((value - start) / (end - start), 0, 1))


def shift(d, x, y, phase, air):
    """how far (right, down) the body goes at (x, y) of the still drawing"""
    x0, y0, x1, y1 = SADDLE[d]
    axis, rider = RIDER[d]
    if axis == 'y':
        belly, haunch, head = SIDE[d]
        back = ramp(x, x0, haunch) if d == 'leste' else ramp(x, x1 - 1, haunch)
        front = ramp(x, x1, head) if d == 'leste' else ramp(x, x0, head)
        under = ramp(y, y1 - 1, belly)
        if air is not None:
            return 0, level(air / 2 * under) - (level(air / 2 * back) if y < 46 else 0)
        low = rider(phase - back) - rider(3 if d == 'oeste' else 0)
        out = -1 if d == 'leste' else 1
        return (out if back > .4 and low > 1.5 else 0), level((1 - .5 * under) * rider(phase - .9 * back + .9 * front - .5 * under * (1 - front)))
    if d == 'sul':  # the haunches are at the top, to the right
        behind = max(ramp(x, x1 - 1, x1 + 4), ramp(y, y0, y0 - 4)) if y < 44 else 0
        if air is not None:
            return (level(air / 2 * behind) if x > x1 else 0), -level(air / 2 * behind) if y < y0 else 0
        sink = 0
    else:
        behind = ramp(y, y1 - 1, y1 + 3) if y < 52 else 0
        if air is not None:
            return 0, level(air / 2 * behind)
        sink = level(.6 * behind * (1 - np.cos(np.pi * (phase - 1) / 2)))
    # the haunches swing against the head, and from behind they sink a little on each step
    return level(rider(phase)) + level(1.2 * behind * np.sin(np.pi * phase / 4)), sink


def alive(a, d, phase=0, air=None):
    o, open_air = np.zeros_like(a), np.zeros((64, 64), bool)
    edge = bare(a)
    side = RIDER[d][0] == 'y'
    ground = SIDE[d][0] if side else 63
    for y in range(64):
        for x in range(64):
            dx, dy = shift(d, x, y, phase, air)
            dx, dy = shift(d, min(63, max(0, x - dx)), min(63, max(0, y - dy)), phase, air)
            if side and y > ground + dy:
                dx = dy = 0
            X, Y = x - dx, y - dy
            if 0 <= X < 64 and 0 <= Y < 64:
                o[y, x], open_air[y, x] = a[Y, X], edge[Y, X]
            if side and y > ground and not o[y, x, 3]:
                o[y, x], open_air[y, x] = a[y, x], edge[y, x]
    # where the motion opened the outline
    o[(o[..., 3] > 0) & bare(o) & ~open_air] = (0, 0, 0, 255)
    return o


# where the whole animal goes (right, down) and which part of the still drawing grows or shrinks (axis, first, last,
# pixels it becomes), so that the saddle is where the official ones are: their middle is near (33, 42) to the
# east, (42, 42) to the west, (42, 31) to the south and (41, 41) to the north. Seen from the side the neck grows and the
# head stays; from the front the forehead loses a row, so that the paws fit; from behind the saddle was drawn on the shoulders, and short: it grows over the haunches
SEAT = {'leste': (-3, 0), 'oeste': (0, 0), 'sul': (-2, 0), 'norte': (0, 5)}
PARTS = {'leste': ('x', [(45, 46, 5)]), 'oeste': ('x', [(30, 30, 3)]), 'sul': ('y', [(47, 48, 1)]), 'norte': ('y', [(29, 33, 7), (40, 50, 9)])}


def bare(a):
    """the pixels that touch the air"""
    there = np.pad(a[..., 3] > 0, 1)
    return ~(there[2:, 1:-1] & there[:-2, 1:-1] & there[1:-1, 2:] & there[1:-1, :-2])


def swept(a, d):
    """The golden one's saddle is white and violet: gold left alone on it takes the colour around. And a hole
    of a pixel or two in a paw is closed"""
    x0, y0, x1, y1 = SADDLE[d]
    if RIDER[d][0] == 'y':
        y1 = 46  # below it the strap and its buckle keep their gold
    for _ in range(2):
        c = a.astype(int)
        saddle = (a[..., 3] > 0) & (c[..., 2] >= c[..., 0]) & (c.max(2) > 40) & (c[..., 2] >= c[..., 1])
        o = a.copy()
        for y, x in np.argwhere((a[..., 3] > 0) & (c[..., 0] > c[..., 2] + 25)):
            if y0 - 2 <= y < y1 and x0 <= x < x1:
                near = saddle[y - 1:y + 2, x - 1:x + 2]
                if near.sum() >= 4:
                    around = c[y - 1:y + 2, x - 1:x + 2][near]
                    o[y, x] = around[np.argsort(around[:, :3].sum(1))[len(around) * 3 // 4]]
        a = o
    holes, many = ndimage.label(a[..., 3] == 0)
    for n in range(1, many + 1):
        hole = np.argwhere(holes == n)
        if len(hole) <= 4 and hole.min() > 0 and hole.max() < 63:
            for y, x in hole:
                around = a[y - 1:y + 2, x - 1:x + 2].reshape(-1, 4)
                around = around[around[:, 3] > 0]
                a[y, x] = around[np.argsort(around[:, :3].astype(int).sum(1))[len(around) * 3 // 4]]
    return a


def seated(a, d, lower=0):
    axis, parts = PARTS[d]
    lines, at = [], 0
    for first, last, becomes in parts:
        lines += list(range(at, first)) + [first + i * (last - first + 1) // becomes for i in range(becomes)]
        at = last + 1
    lines += list(range(at, 64))
    right, down = SEAT[d]
    a = np.take(a, lines, 1 if axis == 'x' else 0)
    if d == 'oeste':  # the neck grows with its fur, not with the edge of the saddle
        first, _, becomes = parts[0]
        for x in range(first, first + becomes - 1):
            edge = a[:, x, :3].max(1) < 40
            a[edge, x] = a[edge, first - 1]
    wide = np.pad(a, ((8, 16), (8, 16), (0, 0)))
    return wide[8 - down - lower:72 - down - lower, 8 - right:72 - right].copy()


def level_frame(still, frame, d, lower):
    """the frames of some directions were drawn a pixel off the still one. They come `lower` rows above it, not
    to lose the paws under the edge, and seated() brings them down"""
    x0, y0, x1, y1 = SADDLE[d]
    piece = still[y0 + 3:y1 - 3, x0 + 3:x1 - 3].astype(int)
    wide = np.pad(frame, ((3, 3), (3, 3), (0, 0)))
    best = min((np.abs(wide[y0 + 6 + dy:y1 + dy, x0 + 6 + dx:x1 + dx].astype(int) - piece).mean() + .01 * (abs(dx) + abs(dy)), dx, dy)
               for dx in range(-2, 3) for dy in range(-2, 3))
    best = best[0], best[1], best[2] + lower
    return wide[3 + best[2]:67 + best[2], 3 + best[1]:67 + best[1]].copy()


def main(src, dst):
    os.makedirs(dst, exist_ok=True)
    for d in HEAD:
        view = 'side' if HEAD[d][1] == 'x' else 'front'
        read = lambda tail: np.array(Image.open(f'{src}/{d}{tail}.png').convert('RGBA'))
        read = lambda tail, one=read: swept(one(tail), d)
        still = read('')
        lower = 1 if d == 'sul' else 0
        save = lambda a, tail, lower=0: Image.fromarray(seated(a, d, lower)).save(f'{dst}/{d}{tail}.png')
        save(still, '')
        for i, (side, down) in enumerate(STEP[view]):
            frame = level_frame(still, read(f'_{i}'), d, lower)
            save(alive(moved(frame, d, side, down, found(still, frame, d)), d, i), f'_{i}', lower)
        for i, (look, air) in enumerate(IDLE if view == 'side' else IDLE_FRONT):
            save(alive(moved(still, d, *LOOK[view][look], (0, 0)), d, air=air), f'_parado_{i}')


if __name__ == '__main__':
    main(*sys.argv[1:3])
