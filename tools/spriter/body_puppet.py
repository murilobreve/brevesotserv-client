# The Tibia body as the outfits' artists draw it: a flat puppet of round
# shapes (a head, a torso, hips, arms, hands, legs, feet) laid on the picture,
# its joints where the official frames have them. Tibia draws a character
# along the screen's diagonal but with a round head and limbs as strokes of
# even width, and a figure facing south is turned some 28 degrees toward the
# viewer: no projection of a 3D body gives those pictures (fit_body.py tried),
# a puppet does. fit_body.py places its joints in each of the 72 frames of the
# official Citizen; paperdoll.py draws equipment on it.
#
# Every pixel the puppet covers gets: its part, the shape it belongs to, how
# far along that shape it is (t, 0 at the first joint, 1 at the second), how
# far across (s, -1 to 1 from one edge to the other), how near its edge (edge,
# 0 in the middle, 1 on the edge) and the normal of a round surface there (x
# right, y down, z toward the viewer), from which the light and the patterns
# of the equipment are drawn.
import math

import numpy as np

BG, HEAD, TORSO, LEGS, FEET, HANDS = 0, 1, 2, 3, 4, 5
JOINTS = ["head", "neck", "pelvis", "l_shoulder", "r_shoulder", "l_elbow", "r_elbow", "l_wrist", "r_wrist",
          "l_hip", "r_hip", "l_knee", "r_knee", "l_ankle", "r_ankle", "l_toe", "r_toe"]
# shared sizes, in pixels: (start, lowest, highest)
RADII = {
    "head_a": (5.2, 3.5, 7.0), "head_b": (5.0, 3.5, 7.0), "chest": (4.6, 2.5, 7.0), "waist": (3.6, 2.0, 6.0),
    "upper_arm": (1.7, 0.8, 3.0), "forearm": (1.5, 0.8, 3.0), "hand": (1.3, 0.6, 2.4),
    "hip": (2.4, 1.2, 4.0), "thigh": (2.0, 1.0, 3.4), "shin": (1.7, 0.9, 3.0), "foot": (1.4, 0.7, 2.6),
}
# which side of the body faces the viewer, by the way the figure faces (0 N, 1 E, 2 S, 3 W): the viewer is
# south east of everything, so facing south a figure shows its left side, facing east its right
NEAR = {0: "r", 1: "r", 2: "l", 3: "l"}


def shapes(joints, radii, way):
    """the puppet's shapes, back to front: (name, part, kind, data)"""
    near = NEAR[way]
    far = "l" if near == "r" else "r"
    j, r = joints, radii

    def arm(side):
        return [("%s_upper_arm" % side, TORSO, "stroke", (j[side + "_shoulder"], j[side + "_elbow"], r["upper_arm"], r["upper_arm"] * 0.92)),
                ("%s_forearm" % side, TORSO, "stroke", (j[side + "_elbow"], j[side + "_wrist"], r["forearm"], r["forearm"] * 0.9)),
                ("%s_hand" % side, HANDS, "stroke", (j[side + "_wrist"], j[side + "_wrist"], r["hand"], r["hand"]))]

    def leg(side):
        return [("%s_thigh" % side, LEGS, "stroke", (j[side + "_hip"], j[side + "_knee"], r["thigh"], r["thigh"] * 0.92)),
                ("%s_shin" % side, LEGS, "stroke", (j[side + "_knee"], j[side + "_ankle"], r["shin"], r["shin"] * 0.9)),
                ("%s_foot" % side, FEET, "stroke", (j[side + "_ankle"], j[side + "_toe"], r["foot"], r["foot"] * 0.9))]

    head_axis = np.array(j["head"]) - np.array(j["neck"])
    angle = math.atan2(head_axis[1], head_axis[0])
    return (arm(far) + leg(far)
            + [("hips", LEGS, "stroke", (j["l_hip"], j["r_hip"], r["hip"], r["hip"]))]
            + leg(near)
            + [("torso", TORSO, "stroke", (j["neck"], j["pelvis"], r["chest"], r["waist"])),
               ("head", HEAD, "ellipse", (j["head"], r["head_a"], r["head_b"], angle))]
            + arm(near))


def render(joints, radii, way, window=(0, 0, 64, 64), detail=False):
    """the puppet drawn: part of every pixel, and with detail its shape index, t, s and normal"""
    return rasterize(shapes(joints, radii, way), window, detail)


def rasterize(items, window=(0, 0, 64, 64), detail=False):
    """shapes drawn back to front: (name, part, kind, data) with kind "stroke" (a, b, radius at a, at b) or
    "ellipse" (centre, radius along, radius across, angle of the long axis); the part of every pixel and, with
    detail, which shape is on top there (index), t, s and the normal of that shape"""
    x0, y0, x1, y1 = window
    gx, gy = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
    h, w = gx.shape
    part = np.zeros((h, w), dtype=np.int16)
    index = np.full((h, w), -1, dtype=np.int16)
    t_map = np.zeros((h, w)); s_map = np.zeros((h, w)); d_map = np.zeros((h, w))
    n_map = np.zeros((h, w, 3)); n_map[..., 2] = 1
    for i, (name, label, kind, data) in enumerate(items):
        if kind == "stroke":
            a, b, ra, rb = np.array(data[0], float), np.array(data[1], float), data[2], data[3]
            ab = b - a
            length2 = float(ab @ ab)
            if length2 < 1e-6:
                t = np.zeros_like(gx)
            else:
                t = np.clip(((gx - a[0]) * ab[0] + (gy - a[1]) * ab[1]) / length2, 0, 1)
            px, py = a[0] + t * ab[0], a[1] + t * ab[1]
            dx, dy = gx - px, gy - py
            dist = np.sqrt(dx * dx + dy * dy)
            radius = ra + (rb - ra) * t
            inside = dist <= radius
            if detail:
                if length2 < 1e-6:
                    s = np.zeros_like(gx)
                else:
                    unit = ab / math.sqrt(length2)
                    s = np.clip((dx * -unit[1] + dy * unit[0]) / np.maximum(radius, 1e-6), -1, 1)
                nx, ny = dx / np.maximum(radius, 1e-6), dy / np.maximum(radius, 1e-6)
                nz = np.sqrt(np.clip(1 - nx * nx - ny * ny, 0, 1))
                rel = dist / np.maximum(radius, 1e-6)
        else:  # ellipse
            c, ra, rb, angle = np.array(data[0], float), data[1], data[2], data[3]
            ca, sa = math.cos(angle), math.sin(angle)
            dx, dy = gx - c[0], gy - c[1]
            u = (dx * ca + dy * sa) / ra  # along the long axis
            v = (-dx * sa + dy * ca) / rb
            dist2 = u * u + v * v
            inside = dist2 <= 1
            if detail:
                t = np.clip((u + 1) / 2, 0, 1)
                s = np.clip(v, -1, 1)
                nx = (u * ca - v * sa)
                ny = (u * sa + v * ca)
                nz = np.sqrt(np.clip(1 - dist2, 0, 1))
                rel = np.sqrt(dist2)
        part = np.where(inside, label, part)
        index = np.where(inside, i, index)
        if detail:
            t_map = np.where(inside, t, t_map)
            s_map = np.where(inside, s, s_map)
            d_map = np.where(inside, rel, d_map)
            n = np.stack([nx, ny, nz], axis=-1)
            n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6)
            n_map = np.where(inside[..., None], n, n_map)
    if not detail:
        return part
    return {"part": part, "index": index, "t": t_map, "s": s_map, "edge": d_map, "normal": n_map, "names": [item[0] for item in items]}


def to_frame(window, array, fill=0):
    """a window's array placed in a 64 x 64 frame"""
    x0, y0, x1, y1 = window
    out = np.full((64, 64) + array.shape[2:], fill, dtype=array.dtype)
    out[y0:y1, x0:x1] = array
    return out
