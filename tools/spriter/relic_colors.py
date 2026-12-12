"""Sprite-local highlights for held fantasy items on the paper doll."""
import numpy as np

from forged_armor import FIRE, FROST, JADE, MOLTEN, SUN, VOLT, WINE
from heraldry import AZURE, BRASS, COPPER, ONYX, PEARL, RUBY, TURQUOISE
from magic_plate import STEEL

# Main ramp, trim and accent.
STYLES = {
    'magic longsword': (VOLT, SUN, TURQUOISE),
    'war hammer': (STEEL, COPPER, SUN),
    'fire sword': (MOLTEN, RUBY, SUN),
    'giant sword': (STEEL, ONYX, BRASS),
    'ice rapier': (FROST, SUN, AZURE),
    'mace': (BRASS, ONYX, RUBY),
    'magic sword': (STEEL, SUN, RUBY),
    'bright sword': (PEARL, BRASS, AZURE),
    'knight axe': (STEEL, BRASS, RUBY),
    'stonecutter axe': (PEARL, COPPER, JADE),
    'fire axe': (MOLTEN, ONYX, FIRE),
    'dragon hammer': (AZURE, ONYX, TURQUOISE),
    'skull staff': (PEARL, WINE, JADE),
}


def draw(frame, way, name):
    # Keep the original black contour and all hand occlusion pixels.
    y, x = np.nonzero((frame[..., 3] > 0) & (frame[..., :3].max(axis=2) > 10))
    if not len(x):
        return frame
    main, trim, accent = STYLES[name]
    old = frame[y, x, :3].astype(float)
    tone = np.interp(old @ [0.30, 0.59, 0.11], [0, 42, 100, 178, 255],
                     [0.6, 2.2, 3.9, 5.4, 7.0])
    # Use relative coordinates so glints move with the drawing through the walk.
    xy = np.column_stack((x - x.min(), y - y.min()))
    axis = np.array([(0.19, -1), (1, 0.45), (-1, 0.47), (-1, -0.45)][way])
    axis /= np.linalg.norm(axis)
    along = xy @ axis
    depth = along.max() - along
    fraction = depth / max(1, np.ptp(along))
    side = xy @ [-axis[1], axis[0]]
    side -= np.median(side[fraction < 0.45])
    if way == 2:
        side *= -1
    rgb = np.zeros_like(old)

    def paint(mask, ramp, value):
        levels = np.broadcast_to(value, x.shape)[mask]
        rgb[mask] = ramp[np.clip(np.rint(levels).astype(int), 0, 7)]

    if 'sword' in name or name == 'ice rapier':
        warm = (old[:, 0] > old[:, 2] + 28) & (fraction > 0.42)
        metal = ~(warm | (fraction > 0.82))
        paint(~metal, trim, tone + 0.6)
        paint(~metal & (old[:, 0] > old[:, 1] * 1.7), accent, tone + 1)
        shine = 0.49 * tone + 2.1 - side * 1.45
        paint(metal, main, shine)
        paint(metal & (abs(side) < 0.49), main, tone * 0.48 + 3.65)
        paint(metal & (abs(depth + side * 0.65 - 3.5) < 0.68), main, shine + 2.3)
        if name == 'fire sword':
            paint(metal, FIRE, tone - 1.15)
            paint(metal & (abs(side + 0.65 * np.sin(depth)) < 1.16), MOLTEN, tone + 1.2)
        elif name == 'giant sword':
            paint(metal, STEEL, shine - 1.3)
            paint(metal & (abs(side) < 0.6), ONYX, tone - 1.2)
            paint(metal & (side < -1), STEEL, shine + 0.5)
        elif name == 'bright sword':
            paint(metal & (side > 0.6), FROST, shine + 0.6)
        elif name == 'magic longsword':
            paint(metal & (abs(side) < 0.55), accent, 5.8)
        elif name == 'magic sword':
            paint(metal & (side > 0.5), AZURE, shine - 0.3)
        gem = abs(fraction - 0.71) * np.ptp(along) + abs(side)
        paint(gem < 1.5, accent, 5.4 - side)
    else:
        end = {'mace': 0.46, 'skull staff': 0.32, 'war hammer': 0.34}.get(name, 0.53)
        face = fraction < end
        paint(~face, trim, tone + 0.85 - side * 0.55)
        paint(~face & (abs(fraction - 0.68) < 0.05), BRASS, tone + 1.1)
        value = tone * 0.64 + 2.25 - 0.25 * side
        paint(face, main, value)
        if name == 'skull staff':
            paint(face & (tone < 3.6), ONYX, 1)
            paint(face & (old[:, 0] > old[:, 1] + 45), accent, 5.6)
        elif name == 'fire axe':
            paint(face, FIRE, tone - 0.25)
            paint(face & (tone > 4.5), MOLTEN, tone + 0.7)
        else:
            paint(face & (depth < 1.15), main, value + 1.45)
            paint(face & (abs(side) < 1.6), trim, value - 1)
            jewel = abs(side) + abs(depth - end * np.ptp(along) * 0.52)
            paint(face & (jewel < 1.6), accent, 5.3 - side)
            if name == 'dragon hammer':
                paint(face & (tone > 4), TURQUOISE, value + 0.8)
    result = frame.copy()
    result[y, x, :3] = np.rint(rgb * 0.88 + old * 0.12)
    return result
