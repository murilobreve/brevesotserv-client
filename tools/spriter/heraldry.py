"""Small-scale armor motifs in the fitted pose, lit from upper left."""
import numpy as np
from scipy.ndimage import binary_erosion
from magic_plate import palette, STEEL

BRASS = palette(0x211620, 0x512524, 0x824524, 0xb6752f, 0xdba145, 0xf2c464, 0xffe6a2, 0xfff9d8)
RUBY = palette(0x1c101f, 0x3c0f23, 0x72182a, 0xaa1e29, 0xd0342a, 0xf25439, 0xff9d68, 0xffdfac)
PEARL = palette(0x141222, 0x372b3d, 0x62556a, 0x968b98, 0xb7b0b6, 0xdbd6cf, 0xfff8e2, 0xffffff)
ONYX = palette(0x0b0917, 0x191527, 0x28233a, 0x3e3951, 0x575774, 0x85849c, 0xbebdce, 0xeaeafa)
TURQUOISE = palette(0x091522, 0x0b2e40, 0x0b515d, 0x13808b, 0x2eb8b6, 0x64e3d1, 0xabfcf5, 0xebffff)
AMETHYST = palette(0x190d25, 0x361735, 0x592468, 0x813998, 0xb458be, 0xe189df, 0xffb9fa, 0xfff3ff)
AZURE = palette(0x0f1123, 0x12204a, 0x193989, 0x295abc, 0x338cde, 0x65c6ff, 0xa3eeff, 0xf4ffff)
COPPER = palette(0x1c1220, 0x421d1b, 0x6a3321, 0x975031, 0xc07545, 0xe59e65, 0xffcb89, 0xfff1b8)

# Breastplate, shoulder, trim and inset.
STYLES = {
    'yalahari armor': (PEARL, ONYX, BRASS, TURQUOISE),
    'zaoan armor': (COPPER, COPPER, BRASS, RUBY),
    'knight armor': (STEEL, STEEL, BRASS, RUBY),
    'paladin armor': (ONYX, RUBY, BRASS, PEARL),
    'dwarven armor': (ONYX, ONYX, BRASS, COPPER),
    'elite draken mail': (ONYX, AMETHYST, ONYX, AMETHYST),
    'royal draken mail': (BRASS, RUBY, BRASS, RUBY),
    'ornate chestplate': (PEARL, PEARL, BRASS, TURQUOISE),
    'prismatic armor': (BRASS, AZURE, BRASS, AMETHYST),
    'falcon plate': (STEEL, PEARL, COPPER, AZURE),
}


def render_layer(frame, joints, way, name):
    metal, guard, trim, inset = STYLES[name]
    mask = frame[..., 3] > 0
    y, x = np.nonzero(mask)
    points = np.column_stack((x, y)) + 0.5
    inner = binary_erosion(mask)[y, x]
    rgb = np.zeros((len(y), 3), np.uint8)
    # Keep shadows cast by adjacent fitted parts.
    old = frame[y, x, :3] @ [0.3, 0.59, 0.11]
    light = np.interp(old, (0, 34, 90, 165, 238), (0.7, 2.5, 4.2, 5.8, 7))

    def ink(region, colors, level):
        sel = inner & region
        value = np.broadcast_to(level, x.shape)[sel]
        rgb[sel] = colors[np.clip(np.rint(value).astype(int), 0, 7)]

    neck, waist = joints['neck'], joints['pelvis']
    axis = waist - neck
    span = max(1., np.linalg.norm(axis))
    axis = axis / span
    u = (points - neck) @ [-axis[1], axis[0]]
    v = (points - neck) @ axis
    a = abs(u)
    front = way in (1, 2)
    chest = a < 6.3
    seam = v - 0.86 * span + a * 0.46
    shine = 0.53 * light + 3.25 - a * 0.32
    ink(inner, metal, light)
    ink(chest, metal, shine)
    ink(chest & (abs(seam) < 0.56), metal, 1)
    ink(chest & (abs(seam + 1) < 0.56), trim, 5.8 - a * 0.42)
    if name == 'zaoan armor':
        # Lacquered lamellae tied with vertical cords.
        band = (v + 0.18 * a) % 3.2
        ink(chest, metal, 1.4 + band + 0.26 * light)
        ink(chest & (band < 0.86), ONYX, 0)
        ink(chest & (abs(a - 2.7) < 0.58), BRASS, 4.8)
    elif 'draken' in name:
        edge = (v + abs((u + 2) % 4 - 2) * 0.68) % 3.4
        ink(chest, metal, shine + np.where(edge < 1, -2.6, 0.4))
        ink(chest & (a < 0.78), inset, 5.5 - 0.25 * seam)
    elif name == 'paladin armor':
        ink(chest & (abs(seam - 2.8) < 1.4), RUBY, light)
        ink(chest & (abs(u + v * 0.5 - 3) < 1.05), BRASS, light + 0.7)
    elif name == 'dwarven armor':
        ink(chest & (abs(seam) < 1.5), BRASS, 4.2 - seam)
        ink(chest & (abs(seam) < 0.51), COPPER, 2)
    elif name == 'prismatic armor':
        ink(chest & (u < -1.2), RUBY, shine)
        ink(chest & (u > 1.2), AZURE, shine)
        ink(chest & (a < 1.25), BRASS, 5.6)
    elif name == 'knight armor':
        ink(chest & (a < 1.1), STEEL, np.where(u > 0, 2, 6))
        ink(chest & (abs(seam - 2.5) < 0.54), ONYX, 1)
    elif name == 'falcon plate':
        ink(chest & (abs(seam + 3) < 0.84), PEARL, 6.8 - 0.34 * a)
        ink(chest & (abs(seam - 2) < 0.65), STEEL, 1)
    else:
        ink(chest & (abs(a - 3.4) < 0.68), trim, 5.4 - u * 0.28)
        ink(chest & (seam > 2.0), ONYX, light)

    for hand in ('l', 'r'):
        shoulder, elbow, wrist = (joints[hand + '_' + k] for k in ('shoulder', 'elbow', 'wrist'))
        limb = wrist - elbow
        length = max(1., np.linalg.norm(limb))
        along = (points - elbow) @ (limb / length)
        arm = (a > 5.1) & (along >= 0) & (np.linalg.norm(points - elbow, axis=1) <= length + 1)
        ink(arm, guard if 'draken' in name else metal, light)
        ink(arm & (abs(along - length + 1.6) < 0.8), trim, light + 0.4)
        origin = shoulder * 0.58 + elbow * 0.42
        dx, dy = ((points - origin) / [4.8, 4.5]).T
        r = np.hypot(dx, dy)
        if name in ('zaoan armor', 'dwarven armor', 'knight armor'):
            r = (abs(dx)**4 + abs(dy)**4)**0.25
        glint = 0.29 * light + 4.4 - 2.4 * r - 1.8 * dx - 1.6 * dy
        cap = r < 1.13
        ink(cap, metal, 0)
        ink(r < 1.01, trim, glint)
        ink(r < 0.8, guard, glint)
        if name == 'yalahari armor':
            ink(r < 0.58, BRASS, glint + 0.4)
            ink(r < 0.47, ONYX, 1)
            ink(r < 0.29, TURQUOISE, 6.5 - dx - dy)
        elif name == 'zaoan armor':
            slat = (dy + 0.23 * abs(dx)) * 4.5
            ink(r < 0.91, COPPER, glint - 0.7)
            ink((r < 0.96) & (slat % 2.7 < 1.1), ONYX, 0)
            ink((r < 0.93) & (abs(dx) < 0.14), BRASS, 4.7)
        elif name == 'knight armor':
            ink(r < 0.88, STEEL, glint + 0.32)
            ink((r < 0.83) & (abs(dx - 0.38 * dy) < 0.15), STEEL, glint - 1.9)
            ink((r < 0.9) & (dy > 0.42), STEEL, 2.9 - dx)
        elif name == 'paladin armor':
            ink(r < 0.88, RUBY, glint - 0.9)
            ink((r < 0.79) & ((abs(dx) < 0.15) | (abs(dy + 0.1) < 0.15)), BRASS, 5.5 - dx)
        elif name == 'dwarven armor':
            ink(r < 0.77, ONYX, glint - 1.25)
            ink((r < 0.8) & (abs(abs(dx) - 0.5) < 0.16) & (abs(abs(dy) - 0.47) < 0.16), BRASS, 6)
            ink(r < 0.31, COPPER, glint)
        elif 'draken' in name:
            ridge = dy + abs(dx) * 0.97
            ink(r < 1, guard, glint - 0.45)
            ink(cap & (abs(ridge - 0.47) < 0.16), ONYX, 0)
            ink(cap & (abs(ridge - 0.18) < 0.14), guard if metal is ONYX else BRASS, glint + 1.65)
            ink(cap & (dy > 0.62), metal, 2)
        elif name == 'ornate chestplate':
            ink(r < 0.74, PEARL, glint + 0.65)
            ink((r < 0.73) & (abs(dy - 0.65 * abs(dx)) < 0.15), TURQUOISE, 3.5 - dx)
        elif name == 'prismatic armor':
            for plane, colors in enumerate((AZURE, AMETHYST, TURQUOISE)):
                cut = dx + dy * 0.4
                ink((r < 0.86) & (cut > plane * 0.6 - 0.95), colors, glint + 0.4)
        else:
            feather = dy - dx * 0.48
            ink(r < 1.02, PEARL, glint + 0.5)
            ink(cap & ((feather * 4.6) % 2.9 < 0.98), STEEL, glint - 2.5)
            ink(cap & (dy > 0.65), COPPER, glint)

    if front:
        cx, cy = np.floor(neck + 0.43 * (waist - neck) + ([1.9, 0.5] if way == 1 else [0.5, 1.9]))
        d = abs(x - cx) + abs(y - cy)
        if name in ('ornate chestplate', 'yalahari armor', 'prismatic armor'):
            ink(d <= 3, ONYX, 1)
            ink(d <= 2, trim, 4.7 - 0.7 * (x - cx + y - cy))
            ink(d <= 1, inset, np.where(d == 0, 7, 4 - (x - cx + y - cy)))
        elif name == 'falcon plate':
            ink(d <= 2, ONYX, 1)
            ink(d <= 1, AZURE, 5.7 - (x - cx + y - cy))
        else:
            ink(d <= 2, trim, 4.9 - (x - cx + y - cy))
            ink(d <= 1, inset, 4 - 1.4 * (x - cx + y - cy))
    out = np.zeros_like(frame)
    out[y, x, :3] = rgb
    out[..., 3] = frame[..., 3]
    return out
