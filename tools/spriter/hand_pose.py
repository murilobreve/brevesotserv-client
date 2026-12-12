"""Fitted paper doll hands. Everything here operates on RGBA costume layers."""
import numpy as np
from heraldry import BRASS, COPPER
from leg_plates import HIDE
from forged_armor import SUN
from magic_plate import STEEL

INK = (0, 0, 0)
FINGERS = ('.###.', '#652#', '#5431', '#432#', '.###.')
MITT = {'#': INK, '1': HIDE[1], '2': HIDE[2], '3': COPPER[3],
        '4': COPPER[4], '5': COPPER[5], '6': COPPER[6]}


def stamp(out, left, top, rows, colors):
    for j, row in enumerate(rows):
        for i, ch in enumerate(row):
            if ch == '.':
                continue
            x, y = left + i, top + j
            if not (0 <= x < 64 and 0 <= y < 64):
                raise ValueError('Detail outside doll tile')
            out[y, x, :3] = colors[ch]
            out[y, x, 3] = 255


def grip(pose, way, mounted):
    # A rider's hands are closer together. Keep both outside the faceplate.
    offsets = ((1, 0), (0, -1), (-1, 1), (-1, 0))
    if mounted:
        offsets = ((1, 0), (-1, -1), (-2, 1), (-1, 0))
    return np.floor(pose['r_wrist'] + offsets[way]).astype(int)


def shield(frame, pose, mounted):
    # South: the top recedes left, the boss follows the same diagonal as
    # the timber and the crest. The two dark rim pixels are the return edge.
    rows = (
        '##.............',
        '#7###..........',
        '#6576###.......',
        '#53C5546###....',
        '.#6aCC2576#....',
        '.#4aYSaCC4#....',
        '.#5bgSSSa21#...',
        '..#4agaGba2#...',
        '..#6baGagb2#...',
        '..#3bagGba21#..',
        '...#5baGaba2#..',
        '...#6aagGba2#..',
        '...#4abaGba21#.',
        '....#6abSaba2#.',
        '....#35abba61#.',
        '.....#45abb2#..',
        '......#46a42#..',
        '.......#454#...',
        '........#43#...',
        '.........##....')
    palette = {str(i): STEEL[i] for i in range(8)}
    palette.update({'#': INK, 'a': COPPER[3], 'b': HIDE[2], 'C': HIDE[0],
                    'Y': SUN[7], 'S': SUN[5], 'G': SUN[3], 'g': BRASS[5]})
    out = np.zeros_like(frame)
    x, y = np.floor(pose['l_wrist']).astype(int)
    left = min(64 - len(rows[0]), x - (1 if mounted else 8))
    stamp(out, left, y - (10 if mounted else 11), rows, palette)
    return out


def fire_axe_east(frame, center):
    # Native pixel grid. Keep the ember hook above the shaft and the broad
    # bright crescent below it, as on the south sprite. Anchor at the palm.
    rows = (
        '...........##.....',
        '..........#Y#.....',
        '.........#YF#.....',
        '.........#FO#.....',
        '........#FRR###...',
        '......###OR#54#...',
        '...###765RYO##....',
        '.##76532#ORR#.....',
        '#5432###FRFO##....',
        '.####..#OYFYFY#...',
        '......#YFYYWYY#...',
        '.....#WYYYWWY#....',
        '......#WWYY##.....',
        '.......####.......')
    colors = {str(i): STEEL[i] for i in range(8)}
    colors.update({'#': INK, 'R': (171, 25, 12), 'O': (251, 65, 11),
                   'F': (255, 148, 19), 'Y': (255, 222, 58), 'W': (255, 248, 153)})
    out = np.zeros_like(frame)
    x, y = center
    stamp(out, min(x - 2, 64 - len(rows[0])), min(y - 8, 64 - len(rows)), rows, colors)
    return palm(out, center, 1)


def shift(frame, delta):
    out = np.zeros_like(frame)
    y, x = np.nonzero(frame[..., 3])
    dx, dy = np.clip(delta, [-x.min(), -y.min()], [63 - x.max(), 63 - y.max()])
    out[y + dy, x + dx] = frame[y, x]
    return out


def palm(out, center, way):
    x, y = center
    rows = FINGERS if way == 2 else tuple(row[::-1] for row in FINGERS)
    stamp(out, x - 2, y - 2, rows, MITT)
    return out


def pole(frame, center, way, mounted, spear):
    # Align the old sprite's local pivot with the hand. The pixel samples
    # stay on the original grid, with a longer profile in the east view.
    y, x = np.nonzero(frame[..., 3])
    if way == 2:
        origin = np.array([x.max() - 3, y.min() + 2])
        transform = np.array([[0.93, 0.08], [-0.10, 1.02]]) if spear else np.eye(2)
    else:
        origin = np.array([x.min() + 3, y.max() - 3])
        transform = np.array([[1.0, -0.08], [-0.50, 1.0]])
    yy, xx = np.indices((64, 64))
    xy = np.stack((xx - center[0], yy - center[1]), axis=-1)
    sample = np.rint(xy @ np.linalg.inv(transform).T + origin).astype(int)
    sx, sy = sample[..., 0], sample[..., 1]
    use = (sx >= 0) & (sx < 64) & (sy >= 0) & (sy < 64)
    out = np.zeros_like(frame)
    out[use] = frame[sy[use], sx[use]]
    return palm(out, center, way)


def fit(frames, joints, entry):
    name = entry['name'].lower()
    if name == 'pair of monk fists':
        # North on a mount both hands are behind the torso. Suppress the
        # eight-pixel sliver that blinks out for two steps of this cycle.
        hidden = [f for f in frames if f[0] == 0 and f[3]]
        sizes = [np.count_nonzero(frames[f][..., 3]) for f in hidden]
        if sizes and min(sizes) == 0 and max(sizes) < 12:
            frames = frames.copy()
            for f in hidden:
                frames[f] = np.zeros_like(frames[f])
        return frames
    is_pole = 'spear' in name or 'staff' in name
    starter = name in ('steel axe', 'jagged sword', 'wand of vortex', 'snakebite rod')
    if name != 'dwarven shield' and not (entry['slot'] == 'weapon' and entry['behind'] == [0, 3]):
        return frames
    if not (name == 'fire axe' or is_pole or starter or name == 'dwarven shield'):
        # Only touch other items with a visible gap. Repair the entire
        # cycle together so fingers never flash on and off between steps.
        def detached(f):
            pixels = np.argwhere(frames[f][..., 3])[:, ::-1] + 0.5
            return len(pixels) and all(np.linalg.norm(pixels - joints[f][side], axis=1).min() > 4
                                       for side in ('r_wrist', 'l_wrist'))
        if not any(detached(f) for f in frames if f[0] in (1, 2)):
            return frames
    # Equal source tiles share one sprite id in existing clients. Pick
    # the pose nearest their median wrist, including repeated walk phases.
    groups = {}
    result = frames.copy()
    for f, frame in frames.items():
        if not frame[..., 3].any() or (name == 'dwarven shield' and f[0] != 2):
            continue
        if f[0] not in (1, 2):
            continue
        groups.setdefault((f[0], frame.tobytes()), []).append(f)
    for (way, _), group in groups.items():
        wrist = 'l_wrist' if name == 'dwarven shield' else 'r_wrist'
        mean = np.median([joints[f][wrist] for f in group], axis=0)
        f = min(group, key=lambda k: (np.linalg.norm(joints[k][wrist]-mean), k))
        frame, pose, mounted = frames[f], joints[f], f[3]
        center = grip(pose, way, mounted)
        if name == 'dwarven shield':
            out = shield(frame, pose, mounted)
        elif name == 'fire axe':
            if way != 1:
                continue
            out = fire_axe_east(frame, center + (1, 2) if mounted else center)
        elif is_pole:
            out = pole(frame, center, way, mounted, 'spear' in name)
        else:
            pixels = np.argwhere(frame[..., 3])[:, ::-1]
            dist = np.linalg.norm(pixels + 0.5 - pose[wrist], axis=1)
            delta = center - pixels[dist.argmin()] if dist.min() > 2 else (0, 0)
            out = palm(shift(frame, delta), center, way)
        for k in group:
            result[k] = out
    return result
