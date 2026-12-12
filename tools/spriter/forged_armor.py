"""Fitted armor surfaces. Work at native resolution in joint space."""
import numpy as np
from scipy.ndimage import binary_erosion
from heraldry import STYLES, render_layer
from magic_plate import palette, GOLD, STEEL

SUN = palette(0x27141b, 0x562519, 0x914512, 0xc57b16, 0xf2ad21, 0xffda4b, 0xffec94, 0xfffbe3)
WINE = palette(0x190f1e, 0x39132a, 0x67152c, 0x951e33, 0xbf3138, 0xe65644, 0xff9465, 0xffd4a0)
JADE = palette(0x071a20, 0x073132, 0x07503d, 0x0f7752, 0x25a865, 0x58ce83, 0x98edac, 0xe2ffda)
FIRE = palette(0x1b0d1d, 0x420f24, 0x7c0f22, 0xbb1624, 0xe83125, 0xff5c31, 0xffae54, 0xffebac)
SAPPHIRE = palette(0x101a39, 0x243991, 0x2767de, 0x62bcff, 0xdfecff)
MATERIALS = {'golden armor': SUN, 'crown armor': WINE, 'dragon scale mail': JADE, 'demon armor': FIRE}


DIVINE = palette(0x1f1820, 0x53321e, 0x936023, 0xc69233, 0xe7b948, 0xffdf78, 0xfff4bd, 0xfffff1)
MOLTEN = palette(0x170f19, 0x391929, 0x692125, 0x9b301d, 0xd94b16, 0xff7b1c, 0xffca42, 0xffffb6)
FROST = palette(0x0d2030, 0x123e50, 0x126078, 0x1394a1, 0x3bc6c9, 0x86e6ed, 0xc7f7ff, 0xffffff)
VOLT = palette(0x1a112b, 0x30204e, 0x513784, 0x7851b6, 0xab78d9, 0xdb9feb, 0xffdcff, 0xffffff)
MATERIALS.update({'divine plate': DIVINE, 'molten plate': MOLTEN,
                  'frozen plate': FROST, 'voltage armor': VOLT})


def surface(frame, joints, way, name):
    if name in STYLES:
        return render_layer(frame, joints, way, name)
    metal = MATERIALS[name]
    mask = frame[..., 3] != 0
    y, x = np.nonzero(mask)
    inside = binary_erosion(mask)[y, x]
    xy = np.column_stack((x, y)) + 0.5
    rgb = np.zeros((len(y), 3), np.uint8)
    # Preserve the fitted mould's local occlusion under the chin and hands.
    light = frame[y, x, :3] @ [0.30, 0.59, 0.11]
    base = np.interp(light, [0, 28, 85, 155, 240], [0.4, 1.7, 3.6, 5.4, 7])
    if metal is FIRE or metal is JADE:
        base = np.minimum(base * 1.17, 7)

    def paint(sel, colors, tone):
        use = sel & inside
        v = np.broadcast_to(tone, x.shape)[use]
        rgb[use] = colors[np.clip(np.rint(v).astype(int), 0, len(colors)-1)]

    neck, hip = joints['neck'], joints['pelvis']
    axis = hip - neck
    length = max(1., np.linalg.norm(axis))
    axis = axis / length
    t = (xy - neck) @ axis
    u = (xy - neck) @ [-axis[1], axis[0]]
    front = way in (1, 2)
    paint(inside, metal, base)
    torso = abs(u) < 6.5
    seam = t - 0.88 * length + abs(u) * 0.45
    if metal is DIVINE:
        # Ivory inlaid breastplate, stepped gold ribs.
        paint(torso, DIVINE, 2.9 + 0.51 * base - 0.36 * abs(u))
        for band in (-2.9, 0, 2.9):
            paint(torso & (abs(seam - band) < 0.6), DIVINE, 1.5 + 0.24 * base)
            paint(torso & (abs(seam - band + 1) < 0.54), DIVINE, 6.6 - 0.37 * abs(u))
    elif metal is MOLTEN:
        # Jagged seams in dark volcanic plates. Quantize in body space.
        crack = (t + 0.78 * abs(u) + np.floor(abs(u) / 2) % 2) % 4.8
        paint(torso, MOLTEN, np.minimum(3.6, 0.55 * base))
        paint(torso & (crack < 1.35), MOLTEN, 6.6 - abs(u) * 0.41)
        paint(torso & (crack > 4.1), MOLTEN, 0)
    elif metal is FROST:
        facet = (abs(u) + t * 0.56) % 4
        paint(torso, FROST, 0.38 * base + 0.9 * facet + 0.5)
        paint(torso & (facet < 0.82), FROST, 6.6 - abs(u) * 0.35)
        paint(torso & (abs(seam) < 0.64), FROST, 1)
    elif metal is VOLT:
        paint(torso, VOLT, 1 + base * 0.5)
        trace = abs(u) - np.where(seam < -1, 3, 4.5)
        paint(torso & (abs(trace) < 0.65), VOLT, 6)
        paint(torso & (abs(seam - 1) < 0.6), VOLT, 1)
    elif metal is JADE:
        # Staggered scallops; one lit lip on each overlapping row.
        rank = np.floor(t / 3)
        dist = abs((u + rank * 2) % 4 - 2)
        line = (t + dist * 0.58) % 3
        paint(torso, JADE, 0.48 * base + 2.5 - dist + np.where(line < 1, -1.7, 1))
        paint(torso & (abs(u) < 0.75), GOLD, 2 + np.sin(t * 1.8))
    elif metal is FIRE:
        # Blackened ribs split around a narrow incandescent core.
        rib = (t + abs(u) * 0.7) % 3.5
        paint(torso, FIRE, np.where(rib < 1.1, 1, base + 0.4))
        paint(torso & (abs(u) < 1.25), FIRE, 5.8 - 0.18 * abs(seam))
    else:
        paint(torso, metal, 0.48 * base + 3.8 - abs(u) * 0.42)
        for band in (0, 3.2):
            paint(torso & (abs(seam - band) < 0.55), metal, 1)
            paint(torso & (abs(seam - band + 1) < 0.55), GOLD, 3.7 - abs(u)*0.35)
        if metal is SUN:
            paint(torso & (abs(u) < 0.85), SUN, 6.6 - np.maximum(seam, 0))
        else:
            paint(torso & (abs(abs(u)-3.2) < 0.55), GOLD, 2.6 - 0.2 * u)

    for hand in ('l', 'r'):
        shoulder, elbow, wrist = (joints[hand + '_' + k] for k in ('shoulder', 'elbow', 'wrist'))
        fore = wrist - elbow
        span = max(1., np.linalg.norm(fore))
        along = (xy - elbow) @ (fore / span)
        arm = (abs(u) > 5) & (along > 0) & (along < span) & (np.linalg.norm(xy - elbow, axis=1) < span + 1)
        if metal is VOLT or metal is FROST:
            paint(arm, STEEL, base + 0.25)
            paint(arm & (along > span - 1.6), metal, 3.5)
        else:
            paint(arm & (along > span - 1.6), FIRE if metal is FIRE else GOLD, base * 0.58)
        center = shoulder * 0.58 + elbow * 0.42
        dx, dy = ((xy - center) / [4.9, 4.5]).T
        radius = np.hypot(dx, dy)
        cap = radius < 1.14
        light = 5.9 - radius * 3.6 - 2.6 * dx - 2.1 * dy
        shine = 0.72 * light + 0.28 * base
        paint(cap, metal, 1)
        paint(radius < 0.98, GOLD, 0.62 * shine)
        paint(radius < 0.79, metal, shine + 0.35)
        if metal is DIVINE:
            ray = np.cos(9 * np.arctan2(dy - 0.35, dx))
            paint(radius < 0.91, DIVINE, shine - 0.45 + 1.45 * ray)
            paint((radius < 0.9) & (dy > 0.3), DIVINE, 2.5 - dx)
            paint((radius < 0.92) & (dy > 0.56), DIVINE, 5.4 - dx)
        elif metal is MOLTEN:
            paint(cap, MOLTEN, 0.59 * shine)
            fissure = abs(dx + 0.36 * dy - np.where(dy < 0, -0.24, 0.22))
            paint(cap & (fissure < 0.15), MOLTEN, 6 - dy)
            paint((radius < 1) & (radius > 0.75), MOLTEN, 5.1 - 1.6 * dy)
            paint(cap & (dy > 0.62), MOLTEN, 1)
        elif metal is FROST:
            # Split each crystal face into two planes.
            cut = dx + 0.48 * dy
            paint(cap, FROST, 0.64 * shine + np.where(cut < 0, 1.85, -0.56))
            paint(cap & (abs(cut) < 0.13), FROST, 7)
            paint(cap & (dy + abs(dx) * 0.8 > 0.65), FROST, 1.9 - dx)
            paint(cap & (radius > 0.91), FROST, 4.9 - dy)
        elif metal is VOLT:
            paint(cap, VOLT, 0.81 * shine)
            paint(cap & (radius > 0.84), VOLT, 1)
            bolt = dx + dy * 0.72 - np.where(dy < 0, -0.19, 0.23)
            paint((radius < 0.84) & (abs(bolt) < 0.16), VOLT, 7)
            paint((radius < 0.85) & (dy > 0.48), VOLT, 2.1)
        elif metal is SUN:
            # Raised fan ribs converge at the shoulder pivot.
            fan = np.cos(7 * np.arctan2(dy - 0.58, dx))
            paint(radius < 0.84, SUN, shine + 1.55 * fan - 0.35)
            paint((radius < 0.87) & (dy > 0.43), SUN, 2.8 - 2 * dx)
        elif metal is WINE:
            # Gilded three-point coronet on crimson enamel.
            height = 0.12 - 0.62 * np.cos(6 * dx) ** 4
            paint((radius < 0.77) & (dy >= height) & (dy < 0.45), GOLD, 3.1 - dx - dy)
            paint((radius < 0.72) & (dy >= 0.45), WINE, 2)
        elif metal is JADE:
            paint(radius < 1, JADE, shine)
            crest = dy + abs(dx) * 0.65
            for edge in (-0.28, 0.32, 0.92):
                paint(cap & (abs(crest - edge) < 0.13), JADE, 1)
                paint(cap & (abs(crest - edge + 0.23) < 0.11), JADE, shine + 1.6)
        else:
            paint(radius < 1, FIRE, shine - 0.55)
            slash = dy + abs(dx) * 1.2
            paint(cap & (abs(slash - 0.4) < 0.19), FIRE, 0)
            paint(cap & (abs(slash - 0.1) < 0.12), FIRE, 5.3 - dx)
            paint(cap & (dy > 0.6), FIRE, 1)
            paint((radius < 0.94) & (dy > 0.48) & (dy < 0.71), GOLD, 2.6 - dx)

    if front:
        cx, cy = np.floor(neck + 0.43 * (hip - neck) + ([1.9, 0.5] if way == 1 else [0.5, 1.9]))
        d = abs(x - cx) + abs(y - cy)
        if metal is DIVINE:
            paint(d <= 3, DIVINE, 2)
            paint(d <= 2, DIVINE, 5)
            paint((d <= 2) & ((x == cx) | (y == cy)), DIVINE, 7)
        elif metal is MOLTEN:
            paint(d <= 3, MOLTEN, 1)
            paint(d <= 2, MOLTEN, 7 - d)
        elif metal is FROST:
            shard = abs(x - cx) * 1.55 + abs(y - cy)
            paint(shard <= 3.5, FROST, 1)
            paint(shard <= 2.6, FROST, 6.7 - (x - cx) * 1.7 - (y - cy) * 0.6)
        elif metal is VOLT:
            bolt = abs(x - cx + (y - cy) * 0.7 - np.where(y < cy, -1, 0.7))
            paint((d <= 4) & (bolt <= 1.55), VOLT, 1)
            paint((d <= 4) & (bolt <= 0.69), FROST, 6.9 - 0.48 * d)
        elif metal is WINE or metal is SUN:
            paint(d <= 3, metal, 1)
            paint(d <= 2, GOLD, 2.6 - 0.67 * (x - cx + y - cy))
            paint(d <= 1, SAPPHIRE if metal is WINE else WINE,
                  np.where(d == 0, 4 if metal is WINE else 6, 2 - (x - cx + y - cy)))
        elif metal is FIRE:
            flame = abs(x - cx) * 1.5 + abs(y - cy)
            paint(flame < 3.2, FIRE, 0)
            paint(flame < 2.1, FIRE, 7 - flame)
        else:
            paint(d <= 2, JADE, 1)
            paint(d <= 1, GOLD, 3 - (x - cx + y - cy))
    out = np.zeros_like(frame)
    out[y, x, :3] = rgb
    out[..., 3] = frame[..., 3]
    return out


def dress(frames, joints, name):
    # A shared fitted sprite has one look across steps. Match PackWriter's
    # phase, mount, direction order so the first occurrence is canonical.
    cache, result = {}, {}
    for f in sorted(frames, key=lambda f: (f[1], f[2], f[3], f[0])):
        key = frames[f].tobytes()
        if key not in cache:
            cache[key] = surface(frames[f], joints[f], f[0], name)
        result[f] = cache[key]
    return result
