"""Small motifs for the fitted head layers. Keep the existing face opening."""
import numpy as np
from scipy.ndimage import binary_erosion
from magic_plate import palette, STEEL
from heraldry import AZURE, BRASS, COPPER, ONYX, PEARL, RUBY, TURQUOISE, AMETHYST
from forged_armor import SUN, FIRE, JADE, WINE, FROST, MOLTEN, VOLT
from leg_plates import HIDE, MOSS, LIME

BONE = palette(0x170f1b, 0x32232a, 0x55423a, 0x857255, 0xae9b78, 0xd6c79f, 0xf8ebc9, 0xfffbe9)
BRONZE = palette(0x140e1a, 0x30202a, 0x513734, 0x79584a, 0xaa8066, 0xd4ae8c, 0xf3d8b1, 0xfff6e1)

# Relief, shell, binding, focal color. Legacy head items have generic names.
STYLES = {
    'mining helmet': ('lamp', BRASS, HIDE, SUN),
    'glacier mask': ('frost', AZURE, FROST, PEARL),
    'damaged helmet': ('scar', ONYX, STEEL, COPPER),
    'helmet of the ancients': ('socket', ONYX, SUN, ONYX),
    'full helmet of the ancients': ('socket', ONYX, SUN, RUBY),
    'steel helmet': ('rib', STEEL, BONE, PEARL),
    'chain helmet': ('mail', STEEL, TURQUOISE, PEARL),
    'iron helmet': ('stud', STEEL, RUBY, PEARL),
    'brass helmet': ('rim', BRASS, SUN, BONE),
    'leather helmet': ('hide', HIDE, COPPER, BRASS),
    'devil helmet': ('horn', ONYX, BRASS, FIRE),
    'golden helmet': ('chased', SUN, BRASS, SUN),
    'viking helmet': ('horn', ONYX, BRASS, BONE),
    'winged helmet': ('chased', STEEL, SUN, PEARL),
    'warrior helmet': ('flute', BRONZE, BONE, BRASS),
    'strange helmet': ('rib', ONYX, PEARL, VOLT),
    'legion helmet': ('chased', STEEL, PEARL, ONYX),
    'soldier helmet': ('chased', STEEL, BRASS, PEARL),
    'studded helmet': ('stud', HIDE, BRONZE, PEARL),
    'dark helmet': ('shadow', ONYX, STEEL, BRASS),
    'crown helmet': ('chased', WINE, SUN, RUBY),
    'demon helmet': ('chased', FIRE, SUN, MOLTEN),
    'horned helmet': ('horn', ONYX, PEARL, STEEL),
    'crusader helmet': ('cross', STEEL, SUN, BRASS),
    'royal helmet': ('chased', BRASS, SUN, RUBY),
    'amazon helmet': ('crown', AMETHYST, SUN, RUBY),
    'ceremonial mask': ('mail', PEARL, BONE, BRASS),
    'dwarven helmet': ('stud', STEEL, COPPER, BRASS),
    'dragon scale helmet': ('chased', JADE, BRASS, JADE),
    'horseman helmet': ('socket', STEEL, PEARL, AZURE),
    'bonelord helmet': ('eye', MOSS, BONE, JADE),
    'helmet of the deep': ('eye', STEEL, BRASS, FROST),
    'skull helmet': ('bone', BONE, ONYX, MOSS),
    'krimhorn helmet': ('bar', STEEL, RUBY, PEARL),
    'ragnir helmet': ('bar', ONYX, BRASS, BONE),
    'yalahari mask': ('crown', BRASS, AZURE, FROST),
    'helmet of ultimate terror': ('gourd', MOLTEN, COPPER, JADE),
    'helmet of nature': ('leaf', MOLTEN, JADE, SUN),
    'mighty helm of green sparks': ('rib', BONE, BRONZE, LIME),
    'zaoan helmet': ('bar', ONYX, BRASS, SUN),
    'elite draken helmet': ('rib', BRASS, SUN, MOLTEN),
    'depth galea': ('stud', STEEL, BRASS, FROST),
    'gill gugel': ('leaf', JADE, WINE, RUBY),
    'prismatic helmet': ('crown', AZURE, SUN, FROST),
    'helmet of the lost': ('horn', ONYX, BRONZE, AMETHYST),
    'broken visor': ('scar', STEEL, FROST, PEARL),
    'werewolf helmet': ('pelt', ONYX, PEARL, RUBY),
    'enchanted werewolf helmet': ('pelt', BONE, BRASS, FROST),
    'visage of the end days': ('socket', ONYX, PEARL, RUBY),
    'rusty winged helmet': ('scar', ONYX, COPPER, RUBY),
    'gnome helmet': ('stud', BRONZE, PEARL, RUBY),
    'falcon coif': ('mail', ONYX, STEEL, BRASS),
    'gryphon mask': ('pelt', HIDE, BRONZE, BRASS),
    'silver mask': ('bar', STEEL, PEARL, ONYX),
    'terra helmet': ('rib', ONYX, TURQUOISE, BRASS),
    'galea mortis': ('bone', ONYX, STEEL, RUBY),
    'lion spangenhelm': ('lion', STEEL, SUN, BRASS),
    'golden horned helmet': ('horn', COPPER, SUN, SUN),
    'green demon helmet': ('fiend', JADE, LIME, FIRE),
    'spiritthorn helmet': ('leaf', ONYX, STEEL, TURQUOISE),
    'alicorn headguard': ('rib', BONE, BRASS, PEARL),
    'broken iks headpiece': ('scar', BRASS, BONE, AZURE),
    'antler-horn helmet': ('horn', HIDE, COPPER, BONE),
    'stoic iks casque': ('crown', BRASS, BONE, VOLT),
    'stoic iks headpiece': ('crown', BONE, BRASS, AZURE),
    'maliceforged helmet': ('socket', ONYX, PEARL, FIRE),
    'hellstalker visor': ('fiend', WINE, BONE, FIRE),
    'dreadfire headpiece': ('fiend', ONYX, RUBY, MOLTEN),
    'demonfang mask': ('bar', ONYX, COPPER, MOLTEN),
    'demon mengu': ('bone', WINE, BONE, RUBY),
    'norcferatu skullguard': ('crown', ONYX, STEEL, WINE),
    'old dark helmet': ('shadow', ONYX, STEEL, ONYX),
    'old iron helmet': ('stud', STEEL, RUBY, PEARL),
}
STYLES['old viking helmet'] = STYLES['viking helmet']
LEGACY = {24532: ('crown', WINE, SUN, RUBY), 24535: STYLES['old dark helmet'],
          24637: ('hide', HIDE, BRONZE, COPPER)}


def draw(frame, way, style):
    kind, metal, trim, inset = style
    # Several poses of the two helms are aliases in the pack.
    front = way in (1, 2)
    if kind == 'lion' and not front:
        kind = 'cross'
    mask = frame[..., 3] != 0
    y, x = np.nonzero(mask)
    if not len(x):
        return frame
    old = frame[y, x, :3].astype(float)
    inside = binary_erosion(mask)[y, x] & (old.max(axis=1) > 5)
    luminance = old @ [0.30, 0.59, 0.11]
    shade = np.interp(luminance, [0, 28, 68, 120, 188, 245], [0.6, 1.9, 3.3, 4.7, 6, 7])
    # Work in local pixels, not screen coordinates. The side view turns the
    # brow towards the profile while the crown keeps its overhead highlight.
    u = x - int(np.rint(np.ptp(x) / 2)) - x.min()
    v = y - y.min()
    height = np.ptp(v)
    side = way in (1, 3)
    mid = (3 if way == 1 else -3) if side else (-1 if front else 0)
    ridge = u - mid
    r = abs(ridge)
    brow = v - round(height * (0.58 if front else 0.65))
    arch = brow - np.floor(r * 0.33)
    tone = shade * 0.76 + 1.6 - 0.18 * abs(u + 2) - 0.12 * np.maximum(brow, 0)
    rgb = old.copy()
    marked = np.zeros_like(inside)

    def paint(region, ramp, light):
        take = inside & region
        levels = np.broadcast_to(light, v.shape)[take]
        rgb[take] = ramp[np.clip(np.rint(levels).astype(int), 0, 7)]
        marked[take] = True

    def jewel(cy, radius, color):
        d = abs(brow - cy) + r
        paint(d <= radius + 1, trim, 4.4 - 0.75 * (ridge + brow - cy))
        paint(d <= radius, color, 4.7 - 1.4 * (ridge + brow - cy))

    if kind in ('chased', 'flute'):
        # Retain the previously drawn wings, vents, plumes, and horns.
        highlight = np.interp(luminance, [0, 40, 120, 220, 255], [0, -6, 4, 13, 0])
        rgb[inside] = np.clip(old[inside] + highlight[inside, None], 0, 255)
        paint((arch == -2) & (r == 4) & (shade > 2.6), trim, 6)
        paint((brow == -4) & (ridge == -2) & (shade > 3.5), metal, 7)
    else:
        paint(inside, metal, tone)
        marked[:] = False
        if kind in ('hide', 'mail', 'pelt'):
            if kind == 'mail':
                link = (u + 2 * (v % 2)) % 4
                paint(brow >= -2, metal, tone + np.where(link == 1, 1.3, -0.85))
            if kind == 'pelt':
                paint(brow < 0, metal, tone + np.where((u + v // 2) % 3 == 0, 1.1, -0.4))
                paint((abs(arch + 2) < 1) & (r < 5), trim, tone + 1)
                if front:
                    paint((brow == 0) & (r == 2), inset, 6)
            else:
                paint(arch == -1, trim, tone + 0.3)
                paint((arch == -2) & (u % 3 == 0), inset, tone + 0.8)
        elif kind in ('rib', 'stud', 'cross', 'lion', 'bar', 'rim', 'scar'):
            if kind != 'rim':
                paint((ridge == 1) & (brow <= 0), metal, tone - 2.1)
                paint((ridge == 0) & (brow <= 0), trim, tone + 1.2)
            paint(arch == 0, metal, tone - 1.9)
            paint(arch == -1, trim, tone + 0.5)
            if kind == 'stud':
                paint((ridge == 0) & (v % 3 == 1), inset, 6.3)
                paint((arch == -1) & (r % 4 == 0), inset, 6)
            if kind in ('cross', 'lion') and front:
                paint((brow == 0) & (r < 5), ONYX, 0)
                paint((r < 1) & (brow >= -2), trim, tone + 1)
                if kind == 'lion':
                    jewel(-2, 1, BRASS)
            if kind == 'bar' and front:
                paint((brow == 0) & (r <= 4), ONYX, 0)
                paint((brow == 1) & (r <= 4), inset, tone + 0.3)
            if kind == 'scar':
                paint((ridge == 2 - v // 2) & (brow < 0), ONYX, 1)
            if inset is LIME:
                paint((u % 4 == 0) & (v % 5 == 2), LIME, 6)
        elif kind in ('socket', 'crown', 'lamp', 'eye'):
            paint((r == 0) & (brow < 0), trim, tone + 0.8)
            paint((arch == -2) | ((r == 4) & (brow > -2)), trim, tone + 0.7)
            if kind == 'socket':
                paint((r >= 7) & (brow <= 0), BONE, tone + 0.4)
            if front:
                if kind in ('lamp', 'eye'):
                    d = np.hypot(r, brow + 1)
                    paint(d <= 3.5, ONYX, 1)
                    paint(d <= 2.9, trim, 4.3 - 0.8 * (ridge + brow + 1))
                    paint(d <= 1.9, inset, 5 - ridge - brow - 1)
                    paint((ridge == -1) & (brow == -2), PEARL, 7)
                else:
                    jewel(-2, 1, inset)
        elif kind in ('horn', 'shadow', 'fiend'):
            horn = BONE if inset is FIRE else inset
            paint((abs(u) >= 6) & (brow < 1), horn if kind == 'horn' else trim, tone + 0.7)
            if kind == 'horn' and inset is FIRE:
                paint((abs(ridge) == 1) & (v % 3 == 1), FIRE, 5)
            paint((r == 0) & (brow <= -1), trim, tone + 1.3)
            paint(arch == -1, trim, tone + 0.4)
            if front:
                paint((brow == 0) & (r <= 4), ONYX, 0)
                if kind == 'fiend':
                    paint((brow == 0) & (r == 2), inset, 5.9)
                    paint((r == 0) & (brow > 0), trim, tone + 1)
                elif kind == 'shadow':
                    paint((brow == 1) & (r < 5), inset, tone)
        elif kind in ('leaf', 'frost', 'gourd'):
            vein = (v + abs(u)) % 4
            paint(vein == 0, metal, tone - 1.4)
            paint(vein == 1, trim, tone + 0.7)
            paint((ridge == 0) & (brow < 0), trim, tone + 1)
            if front:
                jewel(-2, 1, inset)
        elif kind == 'bone':
            paint((r > 5) & (brow < 0), BONE, tone + 0.7)
            if front:
                paint((abs(r - 2) <= 1) & (abs(brow) <= 1), ONYX, 1)
                paint((r == 2) & (brow == 0), inset, 5.2)
                paint((r <= 3) & (r % 2 == 1) & (brow > 2), trim, 1.6)
        else:
            raise ValueError(kind)
        # Preserve dye variations that separate adjacent animation frames.
        rgb = old + (rgb - old) * np.where(marked, 0.85, 0.64)[:, None]
    result = frame.copy()
    result[y, x, :3] = np.rint(rgb)
    return result

# Tall details draw from the surface upwards. The anchor follows the actual
# opaque column, even where the rider uses a different perspective.
CRESTS = {
    'mining helmet': (MOLTEN, ('..0..', '.050.', '.6760', '03750', '.020.', '.070.', '05430')),
    'krimhorn helmet': (COPPER, ('..0..', '.050.', '.0630', '.0630', '.0520', '.0520', '076420')),
    'ragnir helmet': (STEEL, ('..0..', '.050.', '.0630', '076430', '042210')),
    'helmet of ultimate terror': (MOSS, ('...00', '..052', '..030', '.0630', '05220')),
    'helmet of nature': (JADE, ('00...00', '0650050', '.043640', '..0320.', '..020..')),
    'terra helmet': (BRASS, ('..0..', '.050.', '.0630', '.0520', '06420')),
    'prismatic helmet': (SUN, ('..0..', '.060.', '.0630', '075320', '043210')),
    'horseman helmet': (STEEL, ('..0..', '.060.', '.0630', '075320', '043210')),
}


def crest(frame, way, name):
    ramp, rows = CRESTS[name]
    y, x = np.nonzero(frame[..., 3])
    if not len(x):
        return frame
    lo, hi = int(x.min()), int(x.max())
    cx = (lo + hi) // 2 + (0, 1, -1, -1)[way]
    cy = int(y[x == cx].min())
    left = cx - len(rows[0]) // 2
    top = cy - len(rows) + 2
    if top < 0 or left < 0 or left + max(map(len, rows)) > frame.shape[1]:
        raise ValueError('Crest would clip: ' + name)
    for j, row in enumerate(rows):
        for i, value in enumerate(row):
            if value != '.':
                frame[top + j, left + i, :3] = ramp[int(value)] if value != '0' else 0
                frame[top + j, left + i, 3] = 255
    return frame


def finish(frame, way, name, style):
    out = draw(frame, way, style)
    return crest(out, way, name) if name in CRESTS else out
