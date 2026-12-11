"""Four fitted armor surfaces. Work at native resolution in joint space."""
import numpy as np
from scipy.ndimage import binary_erosion
from magic_plate import palette, GOLD

SUN = palette(0x27141b, 0x562519, 0x914512, 0xc57b16, 0xf2ad21, 0xffda4b, 0xffec94, 0xfffbe3)
WINE = palette(0x190f1e, 0x39132a, 0x67152c, 0x951e33, 0xbf3138, 0xe65644, 0xff9465, 0xffd4a0)
JADE = palette(0x071a20, 0x073132, 0x07503d, 0x0f7752, 0x25a865, 0x58ce83, 0x98edac, 0xe2ffda)
FIRE = palette(0x1b0d1d, 0x420f24, 0x7c0f22, 0xbb1624, 0xe83125, 0xff5c31, 0xffae54, 0xffebac)
SAPPHIRE = palette(0x101a39, 0x243991, 0x2767de, 0x62bcff, 0xdfecff)
MATERIALS = {'golden armor': SUN, 'crown armor': WINE, 'dragon scale mail': JADE, 'demon armor': FIRE}


def surface(frame, joints, way, name):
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
    if metal is JADE:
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
        if metal is SUN:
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
        if metal is WINE or metal is SUN:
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
