"""Joint-relative leg plates and knee guards for the fitted paper doll."""
import numpy as np
from scipy.ndimage import binary_erosion

from forged_armor import FIRE, JADE, SUN, WINE
from heraldry import AZURE, BRASS, COPPER, ONYX, RUBY, TURQUOISE
from magic_plate import STEEL

# Thigh, knee, rim and inset. All palettes run from ink to glint.
SETS = {
    "dragon scale legs": (JADE, JADE, BRASS, JADE),
    "golden legs": (SUN, SUN, BRASS, RUBY),
    "knight legs": (STEEL, STEEL, BRASS, STEEL),
    "crown legs": (WINE, BRASS, SUN, AZURE),
    "demon legs": (FIRE, FIRE, ONYX, FIRE),
    "dwarven legs": (ONYX, COPPER, BRASS, ONYX),
    "plate legs": (STEEL, STEEL, STEEL, TURQUOISE),
}


def _leg(points, hip, knee, ankle):
    axis = knee - hip
    if np.linalg.norm(axis) < 2:
        axis = ankle - hip
    axis = axis / max(np.linalg.norm(axis), 1e-6)
    # Negative distance is above the knee, positive below.
    d = points - knee
    along = d @ axis
    cross = d @ [-axis[1], axis[0]]
    def distance(a, b):
        v = b - a
        t = np.clip((points - a) @ v / max(0.01, v @ v), 0, 1)
        return np.linalg.norm(points - a - t[:, None] * v, axis=1)
    return np.minimum(distance(hip, knee), distance(knee, ankle)), along, cross


def draw(frame, joints, way, name):
    cloth, guard, trim, jewel = SETS[name]
    mask = frame[..., 3] > 0
    y, x = np.nonzero(mask)
    interior = binary_erosion(mask)[y, x]
    xy = np.column_stack((x, y)) + 0.5
    rgb = np.zeros((len(y), 3), np.uint8)
    old = frame[y, x, :3] @ [0.3, 0.59, 0.11]
    # Fixed material response avoids flashes from per-frame normalization.
    shade = np.interp(old, (0, 24, 72, 134, 220), (0.45, 1.6, 3.3, 5.1, 7))

    def paint(region, ramp, value):
        take = interior & region
        levels = np.broadcast_to(value, x.shape)[take]
        rgb[take] = ramp[np.clip(np.rint(levels).astype(int), 0, 7)]

    parts = []
    for side in ('l', 'r'):
        hip, knee, ankle = (joints[side + '_' + k] for k in ('hip', 'knee', 'ankle'))
        distance, along, across = _leg(xy, hip, knee, ankle)
        parts.append((distance, along, across, knee))
    near = np.argmin([p[0] for p in parts], axis=0)
    front = way in (1, 2)
    for i, (_, t, u, knee) in enumerate(parts):
        use = near == i
        ridge = np.abs(u)
        light = shade * 0.48 + 2.94 - np.abs(u + 0.45) * 0.89
        seam = t + 0.4 * ridge
        paint(use, cloth, light)
        if cloth is JADE:
            # Small overlapping scales with alternating peaks.
            row = np.floor(t / 2.9)
            edge = (t + abs((u + 2 * row) % 4 - 2) * 0.67) % 2.9
            paint(use, JADE, light + np.where(edge < 0.92, -2.2, 1.1))
        elif cloth is FIRE:
            line = (t + ridge * 0.88) % 3.6
            paint(use, FIRE, light - 0.55)
            paint(use & (line < 1), ONYX, 1)
            paint(use & (line > 2.85), FIRE, 5.8 - ridge * 0.7)
        elif cloth is WINE:
            paint(use & (abs(ridge - 2) < 0.56), BRASS, 5.6 - 0.5 * u)
            paint(use & (ridge < 0.6), WINE, light - 1.6)
        elif cloth is ONYX:
            paint(use, ONYX, light - 0.4)
            paint(use & (abs(t + 4.2) < 0.72), BRASS, light)
        else:
            paint(use & (abs(seam + 3.7) < 0.6), cloth, 1)
            paint(use & (abs(seam + 4.8) < 0.6), trim, light + 0.7)
            paint(use & (ridge < 0.52), cloth, light + 1.4)
        # A strap behind the joint, a convex plate facing forward.
        if not front:
            paint(use & (abs(t) < 0.75), ONYX, 1)
            paint(use & (abs(t + 1.15) < 0.48), trim, light + 0.4)
            continue
        dx, dy = (xy - knee).T
        r = np.hypot(t, u)
        if cloth is ONYX:
            r = np.maximum(abs(t), ridge) + 0.16 * np.minimum(abs(t), ridge)
        elif cloth is JADE or cloth is WINE:
            r = (abs(t) + ridge) * 0.8
        shine = 5.6 - 1.14 * r - 0.68 * dx - 0.54 * dy
        paint(use & (r < 3.3), cloth, 0)
        paint(use & (r < 2.72), trim, shine + 0.25)
        paint(use & (r < 2.03), guard, shine)
        if name == 'knight legs':
            paint(use & (r < 1.9) & (ridge < 0.5), STEEL, shine - 1.6)
        elif cloth is FIRE:
            paint(use & (r < 1.9) & (ridge < 0.7), FIRE, 6.8 - abs(t))
        else:
            paint(use & (r < 1.16), jewel, shine - 0.8)
    out = np.zeros_like(frame)
    out[y, x, :3] = rgb
    out[..., 3] = frame[..., 3]
    return out


def dress(frames, joints, name):
    # Keep one drawing per shared sprite in the same order as PackWriter.
    cache, result = {}, {}
    for f in sorted(frames, key=lambda f: (f[1], f[2], f[3], f[0])):
        key = frames[f].tobytes()
        if key not in cache:
            cache[key] = draw(frames[f], joints[f], f[0], name)
        result[f] = cache[key]
    return result
