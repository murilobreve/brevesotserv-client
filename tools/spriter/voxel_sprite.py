# Draws a sprite the way the official mounts are drawn, from a small model
# made of voxels: one model, turned for the four ways a mount faces and
# changed a little for each walking phase, so every frame agrees with the
# others (what drawing each frame by hand never gave).
#   model: a numpy array [x, y, z] of material numbers, 0 empty; x east, y
#          south, z up, the thing facing east (+x)
#   render(model, materials, facing, seat=..., seat_at=...) -> (whole, front)
# two 64 x 64 RGBA images: the whole thing, and the part of it that stands
# between the rider and the viewer (our mounts' layer drawn over the rider).
# The view is the official vehicles' (Cony Cart 1181, Gloothomotive 1459,
# Rolling Barrel 1257), "oblique": the ground is seen flat from above, one
# pixel a voxel, and what is high is drawn up and to the left, SLANT pixels a
# voxel of height; so a thing shows its top, its south side and its east side,
# a wheel on the south side is a low wide ellipse and one on the east side a
# tall narrow one (the cart's 16 pixel wheel is 9 pixels across the short way).
# The first view of this tool, "pitched" (from the south, looking down at
# ELEVATION), is a side view no official mount has; only carrinho.py is in it. The
# rules of the look come from tibia-mounts.json (learn_style.py): a black
# outline on the whole edge, the light from the top left, colours on ramps
# of the mounts' own, darker lines where a part ends in front of another, a
# lighter pixel on the edges that face the light.
import math

import numpy as np
from PIL import Image

ELEVATION = math.radians(38)
SLANT = 0.55
# toward the light, each view: from the west and above (the south side gets a little, the east side none)
LIGHTS = {"pitched": np.array([-0.55, 0.45, 0.70]), "oblique": np.array([-0.42, 0.16, 0.89])}
LIGHTS = {name: light / np.linalg.norm(light) for name, light in LIGHTS.items()}
TURNS = {"E": 0, "N": 1, "W": 2, "S": 3}  # quarter turns of the model, counter clockwise from above
NAMES = {"N": "norte", "E": "leste", "S": "sul", "W": "oeste"}
BOBS = [0, 0, 1, 1, 0, 0, 1, 1]  # how many pixels a mount is lifted, each walking phase
# where a rider's seat is in the 64 x 64 frame, each way (measured on the client's riders: the rider is
# always drawn at the same place, it is the mount that goes under him)
SEAT_AT = {"E": (31, 45), "W": (41, 45), "S": (39, 39), "N": (38, 46)}


def turned(model, facing):
    # y points south, so a counter clockwise turn on the screen is rot90 from y to x
    return np.rot90(model, TURNS[facing], axes=(1, 0))


def turned_point(shape, point, facing):
    """where a point of the model (x, y, z; may be fractional) is after the turn"""
    x, y, z = point
    nx, ny = shape[0], shape[1]
    for _ in range(TURNS[facing]):
        x, y, nx, ny = y, nx - x, ny, nx
    return x, y, z


def frame_point(shape, seat, point, facing, lift=0, view="oblique"):
    """where a point of the model is in the frame, the seat being on SEAT_AT"""
    at, to = turned_point(shape, seat, facing), turned_point(shape, point, facing)
    if view == "oblique":
        up = (to[2] - at[2]) * SLANT
        return SEAT_AT[facing][0] + to[0] - at[0] - up, SEAT_AT[facing][1] - lift + to[1] - at[1] - up
    return (SEAT_AT[facing][0] + to[0] - at[0],
            SEAT_AT[facing][1] - lift + (to[1] - at[1]) * math.sin(ELEVATION) - (to[2] - at[2]) * math.cos(ELEVATION))


def in_front(shape, seat, point, facing, view="oblique"):
    """is a point of the model between the rider and the viewer"""
    at, to = turned_point(shape, seat, facing), turned_point(shape, point, facing)
    if view == "oblique":
        return to[0] + to[1] > at[0] + at[1] + 2.0
    return to[1] > at[1] + 1.5


def _blur(volume, radius):
    out = volume.astype(np.float32)
    for axis in range(3):
        total = np.zeros_like(out)
        for shift in range(-radius, radius + 1):
            total += np.roll(out, shift, axis=axis)
        out = total / (2 * radius + 1)
    return out


def ramp_colour(ramp, shade):
    """a colour of a 5 tone ramp for a shade 0..1, in 9 steps (the tones and the ones between)"""
    shade = min(1.0, max(0.0, shade))
    step = round(shade * 8) / 2  # 0, 0.5, ..., 4
    low = int(math.floor(step))
    high = min(4, low + 1)
    part = step - low
    return tuple(int(round(ramp[low][i] * (1 - part) + ramp[high][i] * part)) for i in range(3))


def render(model, materials, facing="E", size=64, seat=None, seat_at=None, lift=0, outline=(0, 0, 0), soft=1, seam=1.2, view="oblique", light=(0.06, 0.66, 0.20)):
    """seat: the point of the model the rider sits on; it lands on seat_at in the frame (SEAT_AT of the
    facing when not given), lift pixels higher. soft: how round the edges are lit (more for curved bodies);
    seam: how far apart in depth two materials must be for a dark line between them; light: how bright a
    surface is with no light on it, how much the light adds, how much open air around it adds"""
    if seat_at is None:
        seat_at = SEAT_AT[facing]
    grid = turned(model, facing)
    nx, ny, nz = grid.shape
    solid = grid > 0
    smooth = _blur(solid, soft)
    gx, gy, gz = np.gradient(smooth)
    far = _blur(solid, 2)

    oblique = view == "oblique"
    LIGHT = LIGHTS[view]
    if oblique:
        view = np.array([-SLANT, -SLANT, -1.0])  # into the scene: down, to the north west
        view = view / np.linalg.norm(view)
        down = np.array([0.0, 1.0, 0.0])  # down the screen: south, the ground being flat on it
    else:
        sin_e, cos_e = math.sin(ELEVATION), math.cos(ELEVATION)
        view = np.array([0.0, -cos_e, -sin_e])  # into the scene: north and down
        down = np.array([0.0, sin_e, -cos_e])  # down the screen: south on the ground, lower in height
    if seat is None:
        seat = (model.shape[0] / 2.0, model.shape[1] / 2.0, 0.0)
    centre = np.array(turned_point(model.shape, seat, facing), dtype=np.float64)

    px, py = np.meshgrid(np.arange(size), np.arange(size))
    sx = (px - seat_at[0]).astype(np.float32)
    sy = (py - seat_at[1] + lift).astype(np.float32)
    reach = float(nx + ny + nz)
    origin = centre[None, None, :] + sx[..., None] * np.array([1.0, 0.0, 0.0]) + sy[..., None] * down - view * reach
    hit = np.zeros((size, size), dtype=bool)
    material = np.zeros((size, size), dtype=np.int32)
    depth = np.full((size, size), 1e9, dtype=np.float32)
    cell = np.zeros((size, size, 3), dtype=np.int32)
    pace = 0.25 if oblique else 0.5
    for step in range(int(reach * 2 / pace)):
        t = step * pace
        point = origin + view * t
        index = np.floor(point).astype(np.int32)
        inside = (index[..., 0] >= 0) & (index[..., 0] < nx) & (index[..., 1] >= 0) & (index[..., 1] < ny) & (index[..., 2] >= 0) & (index[..., 2] < nz)
        safe = np.where(inside[..., None], index, 0)
        value = grid[safe[..., 0], safe[..., 1], safe[..., 2]]
        new = inside & (value > 0) & ~hit
        material[new] = value[new]
        depth[new] = t
        cell[new] = safe[new]
        hit |= new

    shade = np.zeros((size, size), dtype=np.float32)
    ys, xs = np.nonzero(hit)
    for y, x in zip(ys, xs):
        cx, cy, cz = cell[y, x]
        normal = -np.array([gx[cx, cy, cz], gy[cx, cy, cz], gz[cx, cy, cz]])
        length = np.linalg.norm(normal)
        normal = normal / length if length > 1e-6 else np.array([0.0, 0.0, 1.0])
        lit = max(0.0, float(normal @ LIGHT))
        # what stands close around a surface darkens it (corners, under the seat)
        ax, ay, az = np.clip(np.round(np.array([cx, cy, cz]) + normal * 2.5).astype(int), 0, [nx - 1, ny - 1, nz - 1])
        open_air = 1.0 - min(1.0, float(far[ax, ay, az]) * 1.6)
        spec = materials[int(material[y, x])]
        shade[y, x] = (light[0] + light[1] * lit + light[2] * open_air) * spec.get("gain", 1.0) + spec.get("lift", 0.0)
        if "shine" in spec:  # polished things: a bright spot where the light bounces to the viewer
            half = LIGHT - view
            half = half / np.linalg.norm(half)
            shade[y, x] += spec["shine"] * max(0.0, float(normal @ half)) ** 14
        if "grain" in spec:  # the uneven surface of wood and leather: the same speck on the same voxel, every phase
            speck = ((int(cx) * 73856093) ^ (int(cy) * 19349663) ^ (int(cz) * 83492791)) % 1000 / 1000.0
            shade[y, x] += (speck - 0.5) * 2 * spec["grain"]

    # the edges of the parts: the one behind gets a dark line, the one in front a lit or a shaded pixel
    line = np.zeros((size, size), dtype=bool)
    for y, x in zip(ys, xs):
        for dx, dy in ((1, 0), (0, 1)):
            ox, oy = x + dx, y + dy
            if ox >= size or oy >= size or not hit[oy, ox]:
                continue
            gap = depth[oy, ox] - depth[y, x]
            if abs(gap) > 3.0 or (material[oy, ox] != material[y, x] and abs(gap) > seam):
                if gap > 0:  # this pixel is in front, its right or lower edge: away from the light
                    line[oy, ox] = True
                    shade[y, x] -= 0.07
                else:  # the next pixel is in front, its left or upper edge: toward the light
                    line[y, x] = True
                    shade[oy, ox] += 0.12
    # the same on the silhouette: lit along the top and the left, shaded along the bottom and the right
    for y, x in zip(ys, xs):
        if (y == 0 or not hit[y - 1, x]) or (x == 0 or not hit[y, x - 1]):
            shade[y, x] += 0.08
        elif (y == size - 1 or not hit[y + 1, x]) or (x == size - 1 or not hit[y, x + 1]):
            shade[y, x] -= 0.10

    image = np.zeros((size, size, 4), dtype=np.uint8)
    for y, x in zip(ys, xs):
        spec = materials[int(material[y, x])]
        colour = ramp_colour(spec["ramp"], shade[y, x])
        if line[y, x]:
            colour = tuple(int(c * 0.45) for c in colour)
        image[y, x, :3] = colour
        image[y, x, 3] = 255
    # the outline: black, one pixel, around the whole shape
    edge = np.zeros_like(hit)
    edge[1:, :] |= hit[:-1, :]
    edge[:-1, :] |= hit[1:, :]
    edge[:, 1:] |= hit[:, :-1]
    edge[:, :-1] |= hit[:, 1:]
    edge &= ~hit
    image[edge, :3] = outline
    image[edge, 3] = 255

    # what is nearer the viewer than the rider goes over him
    front = np.zeros_like(image)
    if oblique:
        near = hit & (cell[..., 0] + cell[..., 1] > centre[0] + centre[1] + 2.0)
    else:
        near = hit & (cell[..., 1] > centre[1] + 1.5)
    near_edge = np.zeros_like(near)
    near_edge[1:, :] |= near[:-1, :]
    near_edge[:-1, :] |= near[1:, :]
    near_edge[:, 1:] |= near[:, :-1]
    near_edge[:, :-1] |= near[:, 1:]
    keep = near | (near_edge & edge)
    front[keep] = image[keep]
    return Image.fromarray(image, "RGBA").copy(), Image.fromarray(front, "RGBA").copy()


def box(model, x, y, z, material):
    model[x[0]:x[1] + 1, y[0]:y[1] + 1, z[0]:z[1] + 1] = material


def cylinder_z(model, cx, cy, radius, z, material):
    for x in range(model.shape[0]):
        for y in range(model.shape[1]):
            if (x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2 <= radius ** 2:
                model[x, y, z[0]:z[1] + 1] = material


def planks(model, wood, seam, every=4):
    """lines between the boards of everything made of `wood`: along the length, on the tops and on the sides"""
    nx, ny, nz = model.shape
    for x in range(nx):
        for y in range(ny):
            for z in range(nz):
                if model[x, y, z] != wood:
                    continue
                top = z + 1 >= nz or model[x, y, z + 1] == 0
                if (top and y % every == 1) or (not top and z % every == 2):
                    model[x, y, z] = seam


# the steam and the smoke of the official machines: cream, without a black line, growing and thinning
PUFFS = [
    [".oo.", "oOOo", "oOO+", ".o+."],
    ["..oo..", ".oOOo.", "oOOOO+", "oOOO++", ".o++o."],
    ["..ooo..", ".oOOOo.", "oOOOOOo", "oOOOO++", ".oOO++.", "..o++.."],
    [".oo....", "oOOo...", "oOO+.o.", ".o+.oOo", "....o+."],
    ["oo...", "o+...", "....o", "...o+"],
]
PUFF_COLOURS = {"O": (252, 249, 243, 255), "o": (220, 191, 146, 255), "+": (162, 152, 130, 255)}


def puff(image, phase, mouth, drift, rise=2.6, born=(0, 4), colours=PUFF_COLOURS):
    """the clouds a mouth (a point of the frame) puffs at a walking phase; drift: pixels a phase, sideways and down"""
    pixels = image.load()
    for start in born:
        age = (phase - start) % 8
        if age > 4:
            continue
        shape = PUFFS[age]
        left = int(round(mouth[0] + drift[0] * age * 2.2)) - len(shape[0]) // 2
        top = int(round(mouth[1] - 2 - age * rise + drift[1] * age)) - len(shape) // 2
        for row, text in enumerate(shape):
            for col, char in enumerate(text):
                x, y = left + col, top + row
                if char in colours and 0 <= x < image.width and 0 <= y < image.height:
                    pixels[x, y] = colours[char]
