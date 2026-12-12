"""Paper doll finishes for the first-login outfits. Work at native pixel size."""
import numpy as np
from scipy.ndimage import binary_erosion, distance_transform_edt

from forged_armor import FROST, JADE, SUN, WINE
from heraldry import AMETHYST, AZURE, BRASS, COPPER, ONYX, PEARL, RUBY, TURQUOISE
from leg_plates import HIDE, MOSS
from magic_plate import STEEL, palette

FOREST = palette(0x06151c, 0x052526, 0x083d36, 0x086046, 0x11825a, 0x41aa68, 0x88d88a, 0xd6ffc0)
LATON = palette(0x241420, 0x482920, 0x79461e, 0xa96e29, 0xcc963a, 0xe6bf59, 0xffe691, 0xfff9d1)
INK = (0, 0, 0)
BODY = {"ranger's cloak", "magician's robe", "brass armor"}
HEAD = {"brass helmet", "legion helmet", "mage hat"}
LEGS = {"brass legs", "elven legs", "studded legs", "leather boots"}
HELD = {"dwarven shield", "spellbook", "wand of vortex", "snakebite rod",
        "spear", "steel axe", "jo staff", "bow", "quiver", "jagged sword"}
NAMES = HEAD | BODY | LEGS | HELD


def _stamp(out, left, top, rows, colors):
    for j, row in enumerate(rows):
        for i, key in enumerate(row):
            if key == '.':
                continue
            x, y = left + i, top + j
            if not (0 <= x < out.shape[1] and 0 <= y < out.shape[0]):
                raise ValueError("Starter motif outside frame")
            out[y, x, :3] = colors[key]
            out[y, x, 3] = 255


def _dwarven(frame, way, left, top):
    # Two projected faces. Keep the upper corner on the existing hand anchor.
    if way == 2:
        left -= 4
        outline = [(0, 0), (6, 4), (15, 7), (19, 18), (13, 25), (3, 17)]
        origin = (5, 8)
        mark = ('##.........', '#76##......', '#5766###...', '#4356564##.',
                '.##2355542#', '...#6#3321#', '...#64####.', '...#64#....',
                '....#53#...', '....#53#...', '....#64#...', '.....##....')
    else:
        top -= 4
        outline = [(0, 1), (10, 2), (17, 0), (25, 11), (21, 19), (9, 15)]
        origin = (7, 5)
        mark = ('..########..', '.#77666643#.', '#5546555442#',
                '.##34#53###.', '...###64#...', '......#64#..',
                '.......#53#.', '........#64#', '.........##.')
    out = np.zeros_like(frame)
    width = max(p[0] for p in outline) + 1
    height = max(p[1] for p in outline) + 1
    y, x = np.indices((height, width))
    edges = []
    for (a, b), (c, d) in zip(outline, outline[1:] + outline[:1]):
        edges.append(((c - a) * (y - b) - (d - b) * (x - a)) / np.hypot(c - a, d - b))
    # The two top edges meet in a shallow inward bend.
    depth = np.minimum(np.maximum(edges[0], edges[1]), np.min(edges[2:], axis=0))
    edge = np.argmin([np.maximum(edges[0], edges[1]), *edges[2:]], axis=0)
    mask = depth >= -0.4
    surface = out[top:top + height, left:left + width]
    surface[mask, 3] = 255
    timber = x - y * (0.18 if way == 2 else 0.73)
    grain = (np.floor(timber).astype(int) % 4)
    glow = 4.55 - 0.125 * x + 0.052 * y
    wood = glow + np.choose(grain, [-1.7, 0.7, 0.0, -0.3])
    value = np.where(depth < 3.4, 0.45, wood)
    fill = mask & (depth >= 2.6)
    surface[fill, :3] = COPPER[np.clip(np.rint(value[fill]).astype(int), 0, 6)]
    rim = mask & (depth >= 0.5) & (depth < 2.6)
    gleam = np.choose(edge, [6, 4, 3, 4, 6]) - (depth > 1.5) * 2
    gleam += ((x + 2 * y) % 11 < 2).astype(int)
    surface[rim, :3] = STEEL[gleam[rim]]
    colors = {str(i): SUN[i] for i in range(8)}
    colors['#'] = HIDE[0]
    _stamp(out, left + origin[0], top + origin[1], mark, colors)
    for i, j in ([(2, 3), (13, 8), (5, 16), (13, 22)] if way == 2 else
                 [(4, 3), (16, 2), (10, 13), (20, 16)]):
        surface[j, i, :3] = PEARL[7]
        surface[j + 1, i, :3] = ONYX[1]
    return out


def _mage_hat(frame, pose, way):
    """The old projected hat can be a whole brim away from the skull.
    Place the velvet crown and brim together on the rig's head instead.
    """
    cx, cy = np.floor(pose['head']).astype(int)
    # A deeper back brim hides the nape. Leave the face open to the south.
    cx += (0, -1, 0, -1)[way]
    cy += (2, 1, -1, 2)[way]
    y, x = np.indices(frame.shape[:2])
    u, v = x - cx, y - cy
    lean = (-1, -1, 1, 1)[way]
    slope = (0.06, -0.15, 0.04, 0.14)[way]
    t = v - slope * u
    brim = (u / 9.5)**2 + (t / 3.55)**2
    # Wider near the temples. The fold bends away from the direction of travel.
    z = u - lean * np.minimum(5, np.maximum(0, -v - 5)**2 * 0.046)
    width = np.interp(v, [-16, -14, -11, -8, -5, -1, 1], [0.8, 2.2, 3.6, 5.3, 6.8, 7.0, 6.6])
    cone = (v >= -16) & (t <= 0.3 - 0.025 * u**2) & (abs(z) <= width)
    mask = (brim <= 1) | cone
    if way == 2:
        # Let the center of the brim rise over the forehead.
        mask &= ~((v >= 3) & (u >= -2) & (u <= 1))
    inner = binary_erosion(mask)
    out = np.zeros_like(frame)
    out[mask, 3] = 255

    def paint(area, ramp, value):
        use = inner & area
        levels = np.broadcast_to(value, x.shape)[use]
        out[use, :3] = ramp[np.clip(np.rint(levels).astype(int), 0, 7)]

    # Use the source dye for a slight difference in light between poses.
    dye = frame[..., 0][frame[..., 3] > 0].mean()
    light = 5.25 - 0.53 * abs(z + width * 0.43) + 0.002 * (dye - 110)
    paint(mask, WINE, 4.4 - 0.27 * u - 0.7 * t)
    paint((brim > 0.41) & (t > 0), RUBY, 5.1 - 0.2 * u)
    paint(cone, RUBY, light)
    paint(cone & (abs(z + width * 0.45) < 0.66) & (v < -6), RUBY, 6)
    fold = t - 0.65 * z
    paint(cone & (abs(fold + 7.2) < 0.6) & (z > -1), WINE, light - 1.35)
    band = t + 0.028 * u**2
    paint(cone & (band > -3.1), WINE, 1)
    paint(cone & (abs(band + 1.65) < 0.55), BRASS, 4.8 - 0.27 * u)
    if way in (1, 2):
        dx = u - (4 if way == 1 else -2)
        dy = v + (3 if way == 1 else 2)
        paint(abs(dx) + abs(dy) <= 2, SUN, 4.6 - dx - dy)
        paint(abs(dx) + abs(dy) <= 1, AMETHYST, 5 - dx - dy)
    # Preserve a little of the original velvet texture in crown space.
    yy, xx = np.nonzero(frame[..., 3])
    ly, lx = np.nonzero(inner & cone & (band < -3.1))
    sy = yy.min() + (ly - ly.min()) * np.ptp(yy) // max(1, np.ptp(ly))
    sx = xx.min() + (lx - lx.min()) * np.ptp(xx) // max(1, np.ptp(lx))
    delta = np.rint((frame[sy, sx, 0].astype(float) - dye) / 24)
    out[ly, lx, 0] = np.clip(out[ly, lx, 0] + delta, 0, 255)
    return out


def _seat_metal(frame, pose, way, brass):
    """Keep the fitted faceplate and fill behind open seams with a coif."""
    y, x = np.nonzero(frame[..., 3])
    cx, cy = np.floor(pose['head']).astype(int)
    dx = dy = 0
    if brass:
        dx = cx - (int(x.min()) + int(x.max()) + 1) // 2 + (0, -1, 0, -1)[way]
        dy = cy + (4, 5, 4, 4)[way] - int(y.max())
    out = np.zeros_like(frame)
    if min(y) + dy < 0 or min(x) + dx < 0 or max(y) + dy >= len(out) or max(x) + dx >= out.shape[1]:
        raise ValueError("Helmet outside fitted frame")
    yy, xx = np.indices(frame.shape[:2])
    u, v = xx - cx, yy - cy
    if way in (1, 3):
        u += 1
    mask = (u / 6.8)**2 + (v / 7.4)**2 <= 1
    if way == 2:
        mask &= (v <= 2) | ((abs(u) >= 4) & (v < 5))
    elif way == 1:
        mask &= (u < 4) & (v <= 4)
    out[mask, 3] = 255
    inside = binary_erosion(mask)
    tone = np.clip(np.rint(3.6 - u * 0.27 - v * 0.43), 1, 6).astype(int)
    out[inside, :3] = (LATON if brass else STEEL)[tone[inside]]
    out[y + dy, x + dx] = frame[y, x]
    return out


def draw(frame, pose, way, name):
    y, x = np.nonzero(frame[..., 3])
    # The tiny east-facing quiver fragments are shared by other quivers.
    if not len(x) or (name == 'quiver' and way == 1):
        return frame
    if name == 'mage hat':
        return _mage_hat(frame, pose, way)
    left, top = int(x.min()), int(y.min())
    if name == 'dwarven shield' and way in (2, 3):
        return _dwarven(frame, way, left, top)
    u, v = x - left, y - top
    width, height = int(u.max()) + 1, int(v.max()) + 1
    old = frame[y, x, :3].astype(float)
    shade = np.interp(old @ [0.30, 0.59, 0.11], [0, 28, 70, 135, 218], [0.6, 2, 3.6, 5.1, 7])
    mask = frame[..., 3] > 0
    inner = binary_erosion(mask)[y, x]
    colored = old.max(axis=1) > 9
    rgb = old.copy()
    points = np.column_stack((x, y)) + 0.5
    front = way in (1, 2)

    def paint(region, ramp, light):
        chosen = region & colored
        levels = np.broadcast_to(light, x.shape)[chosen]
        rgb[chosen] = ramp[np.clip(np.rint(levels).astype(int), 0, 7)]

    if name in BODY:
        neck, hip = pose['neck'], pose['pelvis']
        axis = hip - neck
        length = max(1, np.linalg.norm(axis))
        axis = axis / length
        t = (points - neck) @ axis
        z = (points - neck) @ [-axis[1], axis[0]]
        r = abs(z)
        light = 0.55 * shade + 2.75 - 0.27 * abs(z + 1.25)
        if name == 'brass armor':
            paint(inner, LATON, light + 0.65)
            seam = t + 0.46 * r
            paint(inner & (seam % 4.0 < 0.95), HIDE, 1.4)
            paint(inner & (seam % 4.0 > 3.15), LATON, light + 1.5)
            paint(inner & (r < 0.68), LATON, light + 1.45)
            for side in ('l_', 'r_'):
                dx, dy = (points - pose[side + 'shoulder']).T
                d = np.hypot(dx, dy)
                use = inner & (d < 5)
                paint(use, COPPER, 1)
                paint(use & (d < 4.25), LATON, 6.1 - 0.37 * d - 0.55 * dx - 0.38 * dy)
                paint(use & (d < 3.5) & (dy > 1), BRASS, light - 1)
                paint(use & (abs(dx + 1.2) < 0.7) & (abs(dy + 1.5) < 0.7), LATON, 7)
            paint(inner & (abs(t - length + 0.5) < 0.87), HIDE, 2.8)
            paint(inner & (abs(t - length + 0.5) + r < 1.6), SUN, 5.5)
        else:
            ranger = name == "ranger's cloak"
            cloth = FOREST if ranger else WINE
            piping = JADE if ranger else RUBY
            fold = np.cos(z * 1.55 / (1 + np.maximum(t, 0) * 0.045))
            paint(inner, cloth, light + 0.88 * fold - 0.3)
            paint(inner & (r > 6), cloth, shade - 0.25)
            edge = t - 0.49 * r
            paint(inner & (abs(edge - 1.1) < 0.74), piping, light + 0.9)
            if ranger:
                sash = z - 0.8 * t + 3
                paint(inner & (abs(sash) < 1.45), HIDE, 1.25)
                paint(inner & (abs(sash) < 0.78), COPPER, light - 0.9)
                paint(inner & (abs(edge - 2.4) < 0.52), FOREST, 1)
            else:
                paint(inner & (abs(r - 1.6) < 0.55), RUBY, light + 0.75)
                paint(inner & (abs(t - length) < 1.1), WINE, 1)
                paint(inner & (abs(t - length + 0.8) < 0.5), BRASS, light)
                paint(inner & (abs(t + r * 0.28 - 16) < 0.6), BRASS, light + 0.4)
            clasp = abs(t - 3.5) + abs(z + (0.4 if front else 0))
            paint(inner & (clasp < 2.9), ONYX, 1)
            paint(inner & (clasp < 2.25), SUN, light + 0.7)
            paint(inner & (clasp < 1.3), JADE if ranger else AMETHYST, 5 - z)
    elif name in HEAD:
        center = u - width // 2
        ridge = abs(center)
        if name == 'legion helmet':
            plume = (old[:, 0] > old[:, 2] * 1.45) & (v < height * 0.43)
            paint(plume, RUBY, shade + 0.65)
            use = inner & ~plume & (v > height * 0.28)
            paint(use, STEEL, shade * 0.72 - 0.4 + 0.9 * (center < 0))
            line = v - height * 0.62 - 0.26 * ridge
            paint(use & (ridge <= 1), STEEL, 4.6 - center * 1.85)
            if front:
                paint(use & (abs(line) < 0.88) & (ridge > 1), ONYX, 0)
                paint(use & (abs(line + 1.4) < 0.52), PEARL, shade + 1.3)
                paint(use & (v > height - 6) & (u % 2 == 1), ONYX, 1)
        else:
            arc = v - height * 0.61 - ridge * 0.18
            paint(inner, LATON, shade - 0.1 - 0.27 * abs(center + 2))
            paint(inner & (abs(arc) < 0.62), COPPER, 1)
            paint(inner & (abs(arc + 1.1) < 0.54), LATON, shade + 1.1)
            paint(inner & (ridge < 1) & (arc < 0), LATON, 6.4)
    elif name in LEGS:
        feet = name == 'leather boots'
        nearest = []
        for side in ('l_', 'r_'):
            start, end = (pose[side + k] for k in (('ankle', 'toe') if feet else ('hip', 'knee')))
            axis = end - start
            length = max(0.1, np.linalg.norm(axis))
            axis = axis / length
            delta = points - start
            along = delta @ axis
            d = np.linalg.norm(delta - np.clip(along, 0, length)[:, None] * axis, axis=1)
            nearest.append((d, along, delta @ [-axis[1], axis[0]], length))
        near = np.argmin([p[0] for p in nearest], axis=0)
        for i, (_, t, z, length) in enumerate(nearest):
            use = (near == i) & inner
            light = 0.45 * shade + 3.0 - 0.85 * abs(z + 0.45)
            if feet:
                paint(use, HIDE, light)
                paint(use & (t > 1.8), COPPER, light + 0.4)
                paint(use & (abs(t + 0.4 * abs(z)) < 0.85), HIDE, 1.6)
                paint(use & (abs(t) + abs(z) < 1.08), BRASS, 5.7)
            elif name == 'elven legs':
                paint(use, MOSS, light)
                paint(use & ((t + abs(z)) % 4 < 1.15), FOREST, light - 0.65)
                paint(use & (abs(t - length) < 0.67), BRASS, light + 0.8)
            elif name == 'brass legs':
                paint(use, LATON, light + 0.45)
                paint(use & ((t + abs(z) * 0.46) % 3.6 < 0.95), COPPER, light - 1.5)
                paint(use & (np.hypot(t - length, z) < 1.9), LATON, light + 0.9)
            else:
                paint(use, HIDE, light - 0.5)
                paint(use & (abs(t - length) < 0.85), ONYX, 2)
                paint(use & (t % 3.5 < 1.1) & (abs(z) < 0.95), STEEL, 5.4)
    elif name == 'spellbook':
        page = v - height + 2 + 0.37 * u
        paint(colored, HIDE, shade - 0.6)
        paint(inner, AMETHYST, shade - 1.45)
        paint(inner & (page > 0.6) & (v > height * 0.6), BRASS, shade)
        if way == 2:
            rgb_frame = frame.copy()
            _stamp(rgb_frame, left + 3, top + 3,
                   ('..544..', '.a3654.', 'aaa3753', '.a3376.', '...465.', '..465..', '..54...'),
                   {**{str(i): AZURE[i] for i in range(8)}, 'a': SUN[6]})
            changed = np.any(rgb_frame[y, x, :3] != old, axis=1)
            rgb[changed] = rgb_frame[y[changed], x[changed], :3]
    elif name == 'dwarven shield':
        edge = distance_transform_edt(mask)[y, x]
        paint(colored, HIDE, shade + 0.7)
        paint(inner & (edge < 2.4), STEEL, shade + 0.8)
        paint(inner & (edge > 3) & ((u + v) % 6 < 2), HIDE, 1)
    else:
        red, green, blue = old.T
        if name == 'wand of vortex':
            paint(colored, PEARL, shade - 0.6)
            paint(blue > red + 18, AZURE, shade + 0.8)
            paint((blue > red + 35) & (green > 89), FROST, shade + 1.3)
        elif name == 'snakebite rod':
            paint(colored, FOREST, shade + 0.5)
            paint(green > red + 10, JADE, shade + 0.9)
            paint(red > green, SUN, shade + 0.8)
        elif name == 'jo staff':
            paint(colored, WINE, shade + 0.7)
            paint(blue > red, STEEL, shade + 1.25)
            paint((blue > red) & (shade > 3.85), TURQUOISE, shade + 1)
        elif name in ('spear', 'bow', 'quiver'):
            paint(colored, HIDE, shade + 0.25)
            paint((red > green + 30) & inner, COPPER, shade + 0.45)
            if name == 'spear':
                paint((abs(red - blue) < 30) & (shade > 1.2), STEEL, shade + 0.4)
            else:
                paint((red > 145) & (green > 92), BRASS, shade + 0.55)
        else:
            paint(colored, STEEL, shade + 0.35)
            paint((red > blue + 24), COPPER, shade + 0.2)
            paint((red > green + 38) & inner, RUBY, shade + 0.45)
            paint((green > blue + 24) & (red > 122), SUN, shade + 0.65)
    out = frame.copy()
    out[y, x, :3] = np.rint(old * 0.12 + rgb * 0.88)
    if name in ('brass helmet', 'legion helmet'):
        return _seat_metal(out, pose, way, name == 'brass helmet')
    return out


def dress(frames, joints, name):
    cache, result = {}, {}
    for f in sorted(frames, key=lambda f: (f[1], f[2], f[3], f[0])):
        key = frames[f].tobytes()
        if key not in cache:
            cache[key] = draw(frames[f], joints[f], f[0], name)
        result[f] = cache[key]
    return result
