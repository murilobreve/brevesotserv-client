"""Joint-relative leg plates and knee guards for the fitted paper doll."""
import numpy as np
from scipy.ndimage import binary_erosion

from forged_armor import MOLTEN, VOLT, FROST, FIRE, JADE, SUN, WINE
from heraldry import AMETHYST, PEARL, AZURE, BRASS, COPPER, ONYX, RUBY, TURQUOISE
from magic_plate import palette, STEEL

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


MOSS = palette(0x11161a, 0x223119, 0x3a501b, 0x627622, 0x90992b, 0xb5c741, 0xdcec79, 0xfffcc6)
HIDE = palette(0x180f18, 0x311c1d, 0x53302a, 0x764337, 0x9a6146, 0xc08a5b, 0xe8ba88, 0xffedbd)
LIME = palette(0x101922, 0x173511, 0x256616, 0x439210, 0x6acc16, 0x9afa1e, 0xcdff69, 0xf3ffbf)

# Fabric or plate, binding, accent. Patterns track the bent leg.
FINISHES = {
    'blue legs': ('flute', AZURE, STEEL, FROST),
    'terra legs': ('leaf', COPPER, MOSS, JADE),
    'magma legs': ('rift', ONYX, MOLTEN, SUN),
    'lightning legs': ('rift', VOLT, PEARL, FROST),
    'glacier kilt': ('pleat', AZURE, FROST, PEARL),
    'studded legs': ('rivet', ONYX, COPPER, BRASS),
    'brass legs': ('flute', BRASS, COPPER, SUN),
    'elven legs': ('leaf', MOSS, BRASS, PEARL),
    'chain legs': ('mail', STEEL, ONYX, RUBY),
    'leather legs': ('strap', COPPER, HIDE, BRASS),
    'bast skirt': ('pleat', BRASS, COPPER, SUN),
    'pirate knee breeches': ('strap', ONYX, HIDE, PEARL),
    'mammoth fur shorts': ('fur', HIDE, COPPER, BRASS),
    'yalahari leg piece': ('kite', PEARL, BRASS, TURQUOISE),
    'leaf legs': ('leaf', JADE, MOSS, SUN),
    'trousers of the ancients': ('braid', JADE, PEARL, TURQUOISE),
    'zaoan legs': ('lamellar', COPPER, BRASS, RUBY),
    'depth ocrea': ('kite', ONYX, STEEL, BRASS),
    'ornate legs': ('flute', PEARL, BRASS, TURQUOISE),
    'grasshopper legs': ('strap', HIDE, BRASS, JADE),
    'gill legs': ('scale', JADE, FIRE, SUN),
    'prismatic legs': ('kite', AZURE, BRASS, AMETHYST),
    'icy culottes': ('braid', AZURE, MOSS, FROST),
    'alloy legs': ('lamellar', HIDE, COPPER, STEEL),
    'wereboar loincloth': ('fur', BRASS, HIDE, PEARL),
    'chocolatey dragon scale legs': ('scale', HIDE, WINE, BRASS),
    'tatty dragon scale legs': ('scale', MOSS, JADE, COPPER),
    'gnome legs': ('rivet', PEARL, STEEL, RUBY),
    'falcon greaves': ('wing', STEEL, COPPER, AZURE),
    'lederhosen': ('strap', BRASS, HIDE, COPPER),
    'fabulous legs': ('wing', WINE, SUN, RUBY),
    'soulful legs': ('pleat', PEARL, BRASS, MOSS),
    'soulshanks': ('wing', ONYX, PEARL, VOLT),
    'soulstrider': ('rift', WINE, MOLTEN, PEARL),
    'exotic legs': ('leaf', MOSS, HIDE, BRASS),
    'bast legs': ('braid', BRASS, HIDE, SUN),
    'eldritch breeches': ('braid', ONYX, TURQUOISE, AZURE),
    'green demon legs': ('rift', MOSS, JADE, LIME),
    'dawnfire pantaloons': ('pleat', HIDE, MOLTEN, SUN),
    'midnight sarong': ('pleat', AMETHYST, VOLT, BRASS),
    'broken iks faulds': ('lamellar', COPPER, HIDE, TURQUOISE),
    'stitched mutant hide legs': ('strap', ONYX, JADE, PEARL),
    'mutated skin legs': ('scale', ONYX, TURQUOISE, RUBY),
    'mutant bone kilt': ('pleat', PEARL, HIDE, RUBY),
    'sanguine legs': ('kite', RUBY, PEARL, WINE),
    'sanguine greaves': ('wing', ONYX, WINE, RUBY),
    'stoic iks culet': ('lamellar', HIDE, VOLT, COPPER),
    'stoic iks faulds': ('lamellar', ONYX, COPPER, VOLT),
    'sanguine trousers': ('braid', AZURE, WINE, RUBY),
    'mutant hide trousers': ('strap', HIDE, JADE, WINE),
    'jade legs': ('kite', JADE, ONYX, TURQUOISE),
    'jungle survivor legs': ('strap', COPPER, JADE, BRASS),
    'legs of wisdom': ('braid', BRASS, WINE, PEARL),
    'legs of enlightenment': ('braid', PEARL, BRASS, FROST),
    'norcferatu thornwraps': ('leaf', ONYX, AZURE, PEARL),
    'norcferatu bloodstrider': ('rift', TURQUOISE, WINE, RUBY),
    'norcferatu fleshguards': ('scale', WINE, ONYX, JADE),
    'old chain legs': ('mail', PEARL, STEEL, COPPER),
    'old tibia item': ('heritage', ONYX, BRASS, PEARL),
}
SETS.update(FINISHES)


def _finish(style, base, edge, gem, paint, use, t, u, light, front):
    r = abs(u)
    if style in ('wing', 'flute', 'kite', 'lamellar'):
        seam = t - 0.68 * r
        if style == 'lamellar':
            seam = (t + r * 0.36 + 1) % 3.5 - 1
            paint(use & (seam < 0), base, 1)
            paint(use & (seam > 1.6), edge, light + 0.7)
            paint(use & (r < 0.64) & (seam >= 0), gem, light)
            return
        if style == 'wing':
            paint(use, base, light + np.where(seam % 3 < 1, -2, 0.8))
            paint(use & (r > 2.1), edge, light + 0.8)
        else:
            paint(use & (r < 0.59), base, light + 1.6)
            paint(use & (abs(seam + 4) < 0.6), edge, light)
        if front:
            d = abs(t) + r if style == 'kite' else np.hypot(t, u) * 1.3
            paint(use & (d < 3.9), base, 0)
            paint(use & (d < 3.1), edge, 5.5 - t - u - 0.6 * d)
            paint(use & (d < 1.85), gem, 4.8 - t - u)
        else:
            paint(use & (abs(t) < 0.8), edge, light - 1.5)
    elif style in ('scale', 'mail', 'fur'):
        pitch = {'mail': 2.5, 'scale': 4, 'fur': 3.2}[style]
        row = np.floor(t / (pitch * 0.74))
        tip = abs((u / pitch + row / 2) % 1 - 0.5)
        fold = (t / (pitch * 0.74) + tip) % 1
        paint(use, base, light + np.where(fold < 0.36, -1.9, 1.1))
        band = t + tip * (4 if style == 'fur' else 1)
        paint(use & (abs(band) < 0.86), edge, light)
        paint(use & (abs(band) < 0.8) & (r < 0.82), gem, light + 1.1)
    elif style in ('pleat', 'braid', 'strap', 'rivet'):
        if style == 'pleat':
            paint(use, base, light + 1.35 * np.cos(1.8 * u))
            band = t + 0.38 * r - 1
        elif style == 'braid':
            band = r - 1.8 + 0.65 * np.cos(t * 1.4)
        else:
            band = (t + 0.45 * u + 2) % 5 - 2
        paint(use & (abs(band) < 1.38), base, 1)
        paint(use & (abs(band) < 0.78), edge, light + 0.3)
        pin = abs(r - 1.6) if style == 'rivet' else r
        if style == 'braid':
            pin = abs(t)
        paint(use & (abs(band) < 0.72) & (pin < 0.65), gem, light + 1.45)
    elif style in ('leaf', 'rift'):
        vein = u + 1.25 * np.sin(t * 1.3) if style == 'rift' else (t + r) % 4 - 2
        paint(use & (abs(vein) < 1.5), edge, light - 1)
        paint(use & (abs(vein) < 0.66), gem, light + 1.4)
        if style == 'leaf':
            paint(use & (r < 0.55), edge, light + 1)
    elif style == 'heritage':
        paint(use & (abs(t + 0.35 * u) < 0.7), edge, light)
        paint(use & (abs(t) < 0.6) & (r < 0.6), gem, 6)
    else:
        raise ValueError(style)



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
    style = None
    if name in FINISHES:
        style, cloth, trim, jewel = FINISHES[name]
    else:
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
        if style:
            _finish(style, cloth, trim, jewel, paint, use, t, u, light, front)
            continue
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
    if style:
        # Retain original dye variations, especially for unnamed legacy pieces.
        mix = 0.75 if style == 'heritage' else 0.14
        rgb[interior] = np.rint(rgb[interior] * (1 - mix) + frame[y[interior], x[interior], :3] * mix)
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
