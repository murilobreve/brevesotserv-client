"""Magic Plate Armor. The fitted layer supplies only its coverage mask.
Rebuild the surfaces in the character's joint space for every pose.
"""
import numpy as np
from scipy.ndimage import binary_erosion


def palette(*values):
    return np.array([[(v >> 16) & 255, (v >> 8) & 255, v & 255] for v in values], np.uint8)


STEEL = palette(0x0e1321, 0x1e2c4a, 0x33496a, 0x617f9b, 0x95b2c4, 0xc0d5df, 0xe4f4fa, 0xfffbee)
GOLD = palette(0x412932, 0x985625, 0xd69a45, 0xffdf87, 0xfff6d7)
GEM = palette(0x09203a, 0x046078, 0x04b2c6, 0x56f7ef, 0xeeffff)


def draw(coverage, joints, way):
    y, x = np.nonzero(coverage)
    if not len(y):
        raise ValueError("empty plate fit")
    pts = np.column_stack((x, y)) + 0.5
    inside = binary_erosion(coverage)[y, x]
    rgb = np.zeros((len(x), 3), np.uint8)

    def paint(mask, ramp, level):
        levels = np.broadcast_to(level, x.shape)
        rgb[mask] = ramp[np.clip(np.rint(levels[mask]).astype(int), 0, len(ramp) - 1)]

    def axes(origin, end):
        axis = end - origin
        length = max(1.0, np.linalg.norm(axis))
        axis = axis / length
        return (pts - origin) @ axis, (pts - origin) @ [-axis[1], axis[0]], length

    def gloss(dx, dy):
        # Curved metal, lit from the upper left. Discrete bands at native resolution.
        z = np.sqrt(np.maximum(0, 1 - dx * dx - dy * dy))
        light = 0.78 * z - 0.48 * dx - 0.41 * dy
        hot = np.maximum(0, 0.87 * z - 0.34 * dx - 0.36 * dy)
        return 1.25 + 4.3 * light + 2.1 * hot ** 16

    neck, hip = joints['neck'], joints['pelvis']
    center = neck * 0.59 + hip * 0.41
    t, u, length = axes(neck, hip)
    dx, dy = ((pts - center) / [7.0, 6.8]).T
    light = np.clip(gloss(dx, dy) + 1.6, 3.6, 7)
    front = way in (1, 2)
    # Cuirass: two overlapping chevrons and a dark rolled hem.
    seam = t - 0.86 * length + abs(u) * 0.32
    paint(inside, STEEL, light + (abs(u) < 1.1))
    paint(inside & (seam > 0), STEEL, 5.9 - abs(u) * 0.49)
    paint(inside & (seam > 2.7), STEEL, 4.9 - abs(u) * 0.43)
    for edge in (0, 3.1):
        paint(inside & (abs(seam - edge) < 0.5), STEEL, 1)
        paint(inside & (abs(seam - edge + 1) < 0.5), GOLD if edge == 0 else STEEL, 3.7 - abs(u) * 0.3)
    # Fluted bracers and elbow cops, each aligned with its own limb.
    for hand in ('l', 'r'):
        shoulder, elbow, wrist = (joints[hand + '_' + k] for k in ('shoulder', 'elbow', 'wrist'))
        for a, b in ((shoulder, elbow), (elbow, wrist)):
            v, h, span = axes(a, b)
            arm = inside & (v >= 0) & (v < span) & (abs(h) <= 3.3) & (abs(u) > 5)
            paint(arm, STEEL, np.maximum(2, 6.1 - 1.55 * abs(h + 0.35)))
            paint(arm & (v > span - 1.8), GOLD, np.maximum(1, 3.5 - abs(h)))
    # A cut stone sits in the breastplate. The back has a simple central spine.
    if not front:
        paint(inside & (abs(u) < 1.25), STEEL, np.where(u > 0, 2, 6))

    for hand in ('l', 'r'):
        shoulder = joints[hand + '_shoulder']
        elbow = joints[hand + '_elbow']
        # Cap follows the shoulder, skirt extends towards the elbow.
        origin = 0.59 * shoulder + 0.41 * elbow
        ax, ay = ((pts - origin) / [4.6, 4.3]).T
        radius = (abs(ax)**3 + abs(ay)**3)**(1/3)
        light = gloss(ax, ay)
        cap = inside & (radius < 1.16)
        paint(cap, STEEL, 1)
        paint(cap & (radius < 1.02), GOLD, 1.3 + light * 0.42)
        paint(cap & (radius < 0.83), STEEL, light + 0.4)
        flute = ax - ay * 0.42
        paint(cap & (radius < 0.8) & (abs(flute) < 0.13), STEEL, light - 1.65)
        paint(cap & (radius < 0.8) & (abs(flute + 0.23) < 0.12), STEEL, light + 1.4)
        paint(cap & (radius < 0.85) & (ay > 0.48), STEEL, 4.6 - ax * 2)
    # The inset stone and the ridge of its setting sit above the gorget.
    if front:
        cx, cy = np.floor(center + ([1.9, 0.5] if way == 1 else [0.5, 1.9]))
        d = abs(x - cx) + abs(y - cy)
        paint(inside & (d <= 3), STEEL, 1)
        paint(inside & (d <= 2), GOLD, 2.25 - 0.6 * (x - cx + y - cy))
        paint(inside & (d <= 1), GEM, np.where(d == 0, 4, 2.5 - (x - cx + y - cy) * 0.8))
    out = np.zeros((*coverage.shape, 4), np.uint8)
    out[y, x, :3] = rgb
    out[y, x, 3] = 255
    return out
