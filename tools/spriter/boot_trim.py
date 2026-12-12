"""Boot finishes for the fitted paper doll, after material correction."""
import numpy as np
from scipy.ndimage import binary_erosion

from forged_armor import FROST, JADE, MOLTEN, SUN, VOLT
from heraldry import AZURE, BRASS, COPPER, ONYX, PEARL, RUBY, TURQUOISE
from magic_plate import STEEL

# Upper, toe cap and binding.
STYLES = {
    'terra boots': (COPPER, JADE, BRASS),
    'magma boots': (ONYX, MOLTEN, SUN),
    'glacier shoes': (AZURE, FROST, PEARL),
    'lightning boots': (VOLT, PEARL, VOLT),
    'boots of haste': (COPPER, COPPER, BRASS),
    'pair of soft boots': (VOLT, VOLT, TURQUOISE),
    'steel boots': (STEEL, STEEL, ONYX),
    'golden boots': (SUN, SUN, RUBY),
}


def draw(frame, pose, name):
    upper, cap, trim = STYLES[name]
    mask = frame[..., 3] > 0
    inside = binary_erosion(mask)
    y, x = np.nonzero(inside)
    pixels = np.column_stack((x, y)) + 0.5
    feet = []
    for side in ('l_', 'r_'):
        ankle, toe = pose[side + 'ankle'], pose[side + 'toe']
        axis = toe - ankle
        length = max(np.linalg.norm(axis), 1e-6)
        axis = axis / length
        delta = pixels - ankle
        t = delta @ axis
        distance = np.linalg.norm(delta - np.clip(t, 0, length)[:, None] * axis, axis=1)
        feet.append((distance, t, delta @ [-axis[1], axis[0]], delta[:, 1]))

    # Give each pixel to one foot even when the two silhouettes touch.
    near = np.argmin([foot[0] for foot in feet], axis=0)
    old = frame[y, x, :3]
    light = np.interp(old @ [0.30, 0.59, 0.11], [0, 48, 108, 190], [1, 3, 5, 7])
    colors = np.zeros_like(old)

    def paint(region, ramp, shade):
        levels = np.broadcast_to(shade, y.shape)[region]
        colors[region] = ramp[np.clip(np.rint(levels).astype(int), 0, 7)]

    for index, (_, t, u, dy) in enumerate(feet):
        use = near == index
        ridge = abs(u + 0.35)
        value = light * 0.52 + 3.05 - 0.76 * ridge
        seam = t + 0.32 * abs(u)
        paint(use, upper, value)
        paint(use & (seam > 1.1), cap, value + 0.6)
        if name == 'magma boots':
            crack = u + np.sin(t * 1.6)
            paint(use & (abs(crack) < 1.45), MOLTEN, value)
            paint(use & (abs(crack) < 0.58), SUN, value + 0.4)
        elif name == 'lightning boots':
            bolt = abs(u - np.sign(np.cos(t * 1.6)) * 0.8)
            paint(use & (bolt < 1.3), VOLT, value - 1.4)
            paint(use & (bolt < 0.62), PEARL, value + 1.8)
        elif name == 'boots of haste':
            wing = dy + 0.62 * abs(u)
            paint(use & (abs(wing) < 1.45), trim, value)
            paint(use & (abs(wing) < 0.63), PEARL, value + 1.5)
        elif name in ('steel boots', 'golden boots'):
            paint(use & (abs(seam - 1.15) < 0.58), upper, 1)
            paint(use & (abs(seam - 2.2) < 0.56), cap, value + 1.55)
            paint(use & (abs(dy + 0.8) + abs(u) < 1.65), trim, value)
        elif name == 'terra boots':
            paint(use & (abs(dy + abs(u) * 0.7) < 0.65), trim, value + 0.6)
            paint(use & (ridge < 0.78), JADE, value + 0.65)
        else:
            paint(use & (abs(seam) < 0.72), trim, value + 1)
            paint(use & (abs(u) < 0.6) & (t > 1), cap, value + 1.4)

    sole = ~inside[y + 1, x]
    paint(sole, upper, light * 0.55)
    result = np.zeros_like(frame)
    result[..., 3] = frame[..., 3]
    result[y, x, :3] = np.rint(0.85 * colors + 0.15 * old)
    return result


def dress(frames, joints, name):
    cache, result = {}, {}
    for f in sorted(frames, key=lambda f: (f[1], f[2], f[3], f[0])):
        key = frames[f].tobytes()
        if key not in cache:
            cache[key] = draw(frames[f], joints[f], name)
        result[f] = cache[key]
    return result
