"""Fitted paper doll hands. Everything here operates on RGBA costume layers."""
import numpy as np
from scipy.ndimage import binary_dilation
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
    # Front view. The crest runs down the visual centreline instead of
    # following the projected forearm across the face of the rider.
    rows = (
        '##............##',
        '#76##########67#',
        '#65766665676544#',
        '#53CCCCCCCCCC24#',
        '#63AabbbbbbaA24#',
        '#43aYSSSSSGba24#',
        '#53aGggGsSGba25#',
        '#53aabgGaabba24#',
        '#43babgGabbba24#',
        '#63aabgGaabba23#',
        '#43babgGabbba24#',
        '.#43abgGabba25#.',
        '.#63abSGabba24#.',
        '..#43abbbba24#..',
        '...#43abba24#...',
        '....#63aa26#....',
        '.....#5324#.....',
        '......#45#......',
        '.......##.......')
    palette = {str(i): STEEL[i] for i in range(8)}
    palette.update({'#': INK, 'A': SUN[6], 'a': COPPER[3], 'b': HIDE[2], 'C': HIDE[0],
                    'Y': SUN[7], 'S': SUN[5], 'G': SUN[3], 'g': BRASS[5], 's': BRASS[2]})
    out = np.zeros_like(frame)
    x, y = np.floor(pose['l_wrist']).astype(int)
    left = min(48, x - (1 if mounted else 9))
    top = y - (10 if mounted else 11)
    stamp(out, left, top, rows, palette)
    return out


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


# Control points in the doll tile, relative to the hand. The far arm
# passes behind the torso when looking west.
ARCS = (
    [(-10, -22), (-10, -19), (-6, -17), (-2, -12), (0, -5), (0, 4), (-2, 8), (-6, 10), (-7, 13)],
    [(-20, -2), (-17, -3), (-13, 0), (-8, 1), (0, 0), (6, -3), (10, -8), (10, -13), (12, -15)],
    [(-14, -17), (-13, -14), (-13, -10), (-10, -5), (-5, -2), (0, 0), (4, 4), (7, 7), (11, 8), (13, 10)],
    [(-29, -5), (-26, -5), (-22, -9), (-16, -11), (-10, -11), (-4, -9), (0, -5), (0, 0), (-2, 7), (-5, 10), (-5, 12)],
)


def bow(frame, center, way, colors):
    out = np.zeros_like(frame)
    points = np.array(ARCS[way]) + center
    # Rasterize each curve once per pose, including a single pixel string.
    def segment(a, b):
        return np.rint(np.linspace(a, b, int(abs(b-a).max()) + 1)).astype(int)

    x, y = segment(points[0], points[-1]).T
    out[y, x] = (183, 158, 112, 255)
    path = np.vstack([segment(a, b) for a, b in zip(points, points[1:])])
    mask = np.zeros((64, 64), bool)
    mask[path[:, 1], path[:, 0]] = True
    rim = binary_dilation(mask)
    out[binary_dilation(rim)] = (0, 0, 0, 255)
    out[rim, :3] = colors[1]
    out[mask, :3] = colors[4]
    out[rim & ~np.roll(rim, 1, axis=0), :3] = colors[6]
    for x, y in points[[1, 3, -3, -2]]:
        out[y-1:y+2, x, :3] = [SUN[6], BRASS[4], BRASS[1]]
    return palm(out, center, way)


def fit(frames, joints, entry):
    from heraldry import AMETHYST, AZURE, RUBY, TURQUOISE
    from leg_plates import MOSS
    name = entry['name'].lower()
    is_bow = entry['slot'] == 'weapon' and entry['behind'] == [2, 3]
    is_pole = 'spear' in name or 'staff' in name
    starter = name in ('steel axe', 'jagged sword', 'wand of vortex', 'snakebite rod')
    if name != 'dwarven shield' and not (is_bow or entry['slot'] == 'weapon' and entry['behind'] == [0, 3]):
        return frames
    if not (is_bow or is_pole or starter or name == 'dwarven shield'):
        # Only touch other items with a visible gap. Repair the entire
        # cycle together so fingers never flash on and off between steps.
        def detached(f):
            pixels = np.argwhere(frames[f][..., 3])[:, ::-1] + 0.5
            return len(pixels) and all(np.linalg.norm(pixels - joints[f][side], axis=1).min() > 4
                                       for side in ('r_wrist', 'l_wrist'))
        if not any(detached(f) for f in frames if f[0] in (1, 2)):
            return frames
    colors = COPPER
    if is_bow:
        for words, dye in [('vine hive jungle elvish', MOSS), ('umbral rift cataclysm', AMETHYST),
                           ('shimmer icicle silkweaver', AZURE), ('soulbleeder sanguine inferniarch', RUBY),
                           ('eldritch elemental', TURQUOISE), ('gilded amber lion warsinger falcon', BRASS),
                           ('destruction composite', STEEL)]:
            if any(word in name for word in words.split()):
                colors = dye
    # Equal source tiles share one sprite id in existing clients. Pick
    # the pose nearest their median wrist, including repeated walk phases.
    groups = {}
    result = frames.copy()
    for f, frame in frames.items():
        if not frame[..., 3].any() or (name == 'dwarven shield' and f[0] != 2):
            continue
        if not is_bow and f[0] not in (1, 2):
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
        elif is_bow:
            out = bow(frame, center, way, colors)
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
