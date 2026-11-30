# Paper doll v4, "voxel": what is carried (weapons, shields) rebuilt as a small 3D voxel model from its 32 x 32
# icon and rendered in every frame from one rigid pose per way, so the four ways, the walk and the rider agree by
# construction. An exploration (see $S/pd/explore/BRIEF.md); the live engine is paperdoll_carried.py.
#
# The model. A Tibia icon of a weapon or a shield is the thing lying flat, seen from above: its pixels are the
# thing's face. Every icon pixel (its peeled outline aside) becomes a column of voxels, symmetric about the face's
# middle plane, as thick as the family says (THICK): parts that are thin in the icon (a grip, a shaft, a guard, a
# bow's limb) are round (as thick as wide), wide parts (a blade, an axe's head, a shield) are flat slabs that thin
# toward their edge (a blade's edge, a shield's rim); a shield is also domed (its face bulges) and its back is wood
# or leather, not its emblem. The colour of a column is the icon's pixel.
#
# The body. The fitted skeleton (tibia-body.json) gives, standing, the screen directions of the body's left (the
# shoulder line) and up (the spine): the anti-diagonal and the diagonal in every way. The third axis, forward, is
# set per way (toward the viewer and down facing south, right facing east, ...). By Pohlke's theorem any three
# screen vectors are a parallel projection of the body's three axes, so each way is a true parallel view of one
# rigid 3D body frame (VIEWS): the view direction is the projection's kernel, the light is screen top left.
#
# The poses (body space, pixels):
#   - on the back (Slung): along the spine (a 4 degree lean), its face on the back, the upper end (a sword's grip,
#     an axe's head) above and beside the head toward the left shoulder (SLING), raised a whole pixel at a time
#     (lift, the same in every way) until facing S and E enough of its upper part clears the body (the Warrior 134
#     addon 2 / Barbarian 143 addon 1 show little there; this shows more). It bobs with the Warrior's hilt (24
#     places over the 72 frames). Behind the body facing S/E (the client's figure hides it, specks between the
#     limbs dropped), over it facing N/W, where the puppet's depth cuts what the head hides;
#   - a shield on the forearm the Nightmare (268 addon 2) holds his on (the fitted "r" arm in every way), its face
#     forward, a little up and out: face on facing S and E, its back (wood, two straps, the rim) facing N and W, as
#     the Nightmare's. It follows the forearm (72 places);
#   - a wand or rod in the left hand, pointing where the Mage points his (130 addon 1; paperdoll_carried.InHand's
#     angles), lifted to 3D parallel to the screen; only the fist is drawn over it.
# Render: the icon's colours first brought down to QUANT (fewer speckles once shrunk); rays cast through the voxels
# (4 x 4 per pixel), the first voxel hit shaded by its normal (from the smoothed occupancy) against the light, in 5
# bands, as a factor on the icon's own colour relative to the item's face (the face keeps the artist's colours, the
# bevels, rounds and edges turn lighter or darker); each pixel the most common colour of its hits (kept where they
# cover 0.3 of it), a darker pixel where it passes behind a nearer part of itself, then Tibia's dark outline.
# Rendered once per way and mount at a fixed sub-pixel origin and moved by whole pixels for the walk, so it never
# shimmers.
#
#   make_v4(sprites, entry) -> layer (.frame(f) -> 64 x 64 x 4 uint8, .on_top {way: bool}) or None
import math
import os

import numpy as np
from scipy import ndimage

from outfit_parts import FRAMES, frame_of, luma
from paperdoll_kit import icon, shade_like
import paperdoll_carried as live

HERE = os.path.dirname(os.path.abspath(__file__))
R2 = 1 / math.sqrt(2)

# ------------------------------------------------------------------ the views

# per way (0 N, 1 E, 2 S, 3 W) the screen vectors of the body's left, forward and up (x right, y down)
LEFT_S = {0: (-R2, R2), 1: (R2, -R2), 2: (R2, -R2), 3: (-R2, R2)}
FORWARD_S = {0: (-0.22, -0.5), 1: (0.5, 0.22), 2: (0.22, 0.5), 3: (-0.5, -0.22)}
UP_S = (-R2, -R2)


class View:
    """a way's parallel projection of the body's space (left, forward, up): screen = P @ p"""

    def __init__(self, way):
        self.way = way
        self.P = np.array([LEFT_S[way], FORWARD_S[way], UP_S], float).T  # 2 x 3
        v = np.cross(self.P[0], self.P[1])
        v = v / np.linalg.norm(v)
        if v[2] < 0:  # seen from above
            v = -v
        self.toward = v  # toward the viewer: depth = toward . p
        pinv = np.linalg.pinv(self.P)
        upleft = pinv @ np.array([-R2, -R2])
        upleft = upleft - v * (upleft @ v)
        upleft /= np.linalg.norm(upleft)
        light = 0.62 * v + 0.78 * upleft
        self.light = light / np.linalg.norm(light)

    def lift(self, screen, forward=0.0):
        """the body point with this forward coordinate that lands on a screen offset (relative to the origin)"""
        screen = np.asarray(screen, float)
        lu = self.P[:, [0, 2]]
        rest = screen - self.P[:, 1] * forward
        l, u = np.linalg.solve(lu, rest.T) if rest.ndim > 1 else np.linalg.solve(lu, rest)
        return l, u


VIEWS = {w: View(w) for w in range(4)}
BANDS = np.array([0.55, 0.72, 0.87, 1.0, 1.13])
GAIN = 0.75  # shading factors on the icon's colours (1: as the icon)


def band_of(view, normals, face):
    """the shading band of each normal (body space): the item's face (the icon's plane, `face` its normal toward
    the viewer) keeps the icon's own colours, already shaded by Tibia's artists; what turns from it (a blade's
    bevel, a shaft's round, the thickness at an edge, a shield's dome) is lighter toward the light, darker away"""
    def shade(n):
        return 0.42 + 0.58 * np.clip(n @ view.light, 0, 1)
    factor = 1 + GAIN * (shade(normals) / shade(face[None])[0] - 1)
    return np.abs(factor[:, None] - BANDS[None]).argmin(1)


# ------------------------------------------------------------------ the model

DZ = 0.5  # the voxels' depth, in icon pixels


class Model:
    """an icon as voxels: occ[z, y, x], colour index per voxel, normals (item space x right, y down, z out of the
    icon's face), the colour table"""

    def __init__(self, picture, family):
        a = np.array(picture.convert("RGBA")).astype(np.float32)
        inside = live.inside_of(a.astype(np.uint8))
        ys, xs = np.nonzero(inside)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        self.mask = inside[y0:y1, x0:x1]
        rgb = a[y0:y1, x0:x1, :3]
        if QUANT:
            rgb = quantized(rgb, self.mask, QUANT)
        self.h, self.w = self.mask.shape
        dist = ndimage.distance_transform_edt(np.pad(self.mask, 1))[1:-1, 1:-1]  # 1 on the edge pixels
        # the local half width: the largest distance near a pixel (the medial axis' value)
        half_width = ndimage.maximum_filter(dist, size=3)
        half_width = ndimage.maximum_filter(half_width, size=3)
        centre = np.zeros_like(dist)
        if family == "shield":
            thick = np.full_like(dist, 0.9)
            top = dist.max()
            centre = 1.6 * np.clip(dist / max(1.0, top * 0.6), 0, 1)  # domed: the middle bulges out
        else:
            round_part = half_width <= 2.0  # a grip, a shaft, a guard, a limb: as thick as wide
            flat = np.clip(0.35 + 0.3 * (dist - 1), 0.45, THICK.get(family, 1.1))  # a blade: thin at its edge
            thick = np.where(round_part, np.clip(dist - 0.35, 0.5, 2.0), flat)
        thick[~self.mask] = 0
        zmax = float((centre + thick).max()) + DZ
        zmin = float((centre - thick).min()) - DZ
        self.nz = int(math.ceil((zmax - zmin) / DZ))
        self.zmin = zmin
        zc = zmin + (np.arange(self.nz) + 0.5) * DZ
        occ = (np.abs(zc[:, None, None] - centre[None]) <= thick[None] + 1e-6) & self.mask[None]
        self.occ = occ
        # colours: every icon colour; a shield's back is its wood or leather, its rim the icon's
        codes = (rgb[..., 0].astype(np.int64) << 16) | (rgb[..., 1].astype(np.int64) << 8) | rgb[..., 2].astype(np.int64)
        colour = np.broadcast_to(codes[None], occ.shape).copy()
        if family == "shield":
            back = back_colour(rgb[self.mask])
            behind = zc[:, None, None] < centre[None] - 0.25
            rim = (dist <= 1.5)[None]
            colour[behind & ~rim] = back
            # darker under the rim on the back: the rim's inside
            colour[behind & (dist > 1.5)[None] & (dist <= 2.5)[None]] = darker_code(back, 0.7)
            # two leather straps across the back, where the forearm goes through
            ys = np.arange(self.h)[:, None] + 0.5
            straps = (np.abs(ys - self.h * 0.38) < 1.1) | (np.abs(ys - self.h * 0.62) < 1.1)
            colour[behind & ((dist > 2.5) & straps)[None]] = strap_code(back)
        table, index = np.unique(colour[occ], return_inverse=True)
        self.table = np.stack([(table >> 16) & 255, (table >> 8) & 255, table & 255], 1).astype(np.float32)
        self.colour = np.full(occ.shape, -1, np.int32)
        self.colour[occ] = index.reshape(-1)
        smooth = ndimage.gaussian_filter(np.pad(occ.astype(np.float32), 2), (1.6, 0.9, 0.9))[2:-2, 2:-2, 2:-2]
        gz, gy, gx = np.gradient(smooth, DZ, 1.0, 1.0)
        n = -np.stack([gx, gy, gz], -1)
        norm = np.linalg.norm(n, axis=-1, keepdims=True)
        self.normal = n / np.maximum(norm, 1e-6)
        self.weak = norm[..., 0] < 1e-4

    def bounds(self):
        return np.array([0.0, 0.0, self.zmin]), np.array([float(self.w), float(self.h), self.zmin + self.nz * DZ])


def quantized(rgb, mask, k):
    """the icon's colours brought down to k (k-means on brightness and hue; each group then takes its most common
    actual colour): fewer colours make bigger flat areas, and a shrunk item keeps them instead of turning to
    speckles (an emblem's one pixel lines and the artist's dithering go)"""
    pixels = rgb[mask]
    codes = (pixels[:, 0].astype(np.int64) << 16) | (pixels[:, 1].astype(np.int64) << 8) | pixels[:, 2].astype(np.int64)
    uniq, inverse, counts = np.unique(codes, return_inverse=True, return_counts=True)
    if len(uniq) <= k:
        return rgb
    colours = np.stack([(uniq >> 16) & 255, (uniq >> 8) & 255, uniq & 255], 1).astype(np.float32)
    feats = np.concatenate([luma(colours)[:, None] * 1.0, (colours - luma(colours)[:, None]) * 2.0], 1)
    order = np.argsort(luma(colours))
    centres = feats[order[np.linspace(0, len(order) - 1, k).astype(int)]].copy()
    for _ in range(15):
        d = ((feats[:, None] - centres[None]) ** 2).sum(-1)
        label = d.argmin(1)
        for j in range(k):
            sel = label == j
            if sel.any():
                centres[j] = np.average(feats[sel], axis=0, weights=counts[sel])
    out_colour = np.zeros_like(colours)
    for j in range(k):
        sel = np.nonzero(label == j)[0]
        if len(sel):
            out_colour[sel] = colours[sel[np.argmax(counts[sel])]]
    out = rgb.copy()
    out[mask] = out_colour[inverse.reshape(-1)]
    return out


QUANT = 10  # colours an icon is brought down to before it is modelled (0: all of them)


THICK = {"blade": 0.75, "dagger": 0.7, "heavy": 1.0, "pole": 0.9, "bow": 1.0, "crossbow": 1.1, "wand": 1.2,
         "rod": 1.2}


def back_colour(pixels):
    """a shield's back: the dark of its icon's colours, warmed toward wood"""
    level = luma(pixels)
    dark = pixels[level <= np.percentile(level, 35)].mean(0)
    wood = np.array([96.0, 64.0, 38.0])
    c = np.clip(0.5 * dark + 0.5 * wood * max(0.55, luma(dark[None])[0] / 70.0), 20, 200)
    c = c * (62.0 / max(1.0, luma(c[None])[0]))
    c = np.clip(c, 0, 255).astype(np.int64)
    return int((c[0] << 16) | (c[1] << 8) | c[2])


def strap_code(back):
    """a strap on a shield's back: leather, lighter than the wood under it"""
    rgb = np.array([(back >> 16) & 255, (back >> 8) & 255, back & 255], float)
    leather = np.array([120.0, 84.0, 50.0])
    c = np.clip(0.4 * rgb + 0.6 * leather, 0, 255).astype(np.int64)
    return int((c[0] << 16) | (c[1] << 8) | c[2])


def darker_code(code, factor):
    rgb = np.array([(code >> 16) & 255, (code >> 8) & 255, code & 255], float) * factor
    rgb = rgb.astype(np.int64)
    return int((rgb[0] << 16) | (rgb[1] << 8) | rgb[2])


# ------------------------------------------------------------------ the renderer

SUB = 4  # rays per pixel, each way
KEEP = 0.3  # a pixel is kept where the item covers this share of it
OUTLINE = (12, 10, 8, 255)


def render(model, R, scale, pivot, view, origin):
    """the model drawn: item point q (x, y in icon pixels, z) goes to body p = scale * R @ (q - pivot) and to the
    screen origin + P @ p. Returns rgba (64 x 64 x 4) and depth (64 x 64, toward the viewer, -inf where empty)"""
    M = scale * view.P @ R  # 2 x 3
    k = np.cross(M[0], M[1])
    k /= np.linalg.norm(k)
    if view.toward @ (R @ k) < 0:
        k = -k  # t grows toward the viewer
    Minv = np.linalg.pinv(M)
    low, high = model.bounds()
    corners = np.array([[x, y, z] for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])])
    screen = (M @ (corners - pivot).T).T + origin
    sx0, sy0 = np.floor(screen.min(0)).astype(int) - 1
    sx1, sy1 = np.ceil(screen.max(0)).astype(int) + 1
    sx0, sy0, sx1, sy1 = max(sx0, -40), max(sy0, -40), min(sx1, 104), min(sy1, 104)
    steps = (np.arange(SUB) + 0.5) / SUB
    gy, gx = np.mgrid[sy0:sy1, sx0:sx1]
    px, py = np.broadcast_arrays(gx[..., None, None] + steps[None, None, None, :],
                                 gy[..., None, None] + steps[None, None, :, None])
    px, py = px.reshape(-1), py.reshape(-1)
    pts = np.stack([px, py], 1) - origin
    q0 = (Minv @ pts.T).T + pivot  # on the ray, the point nearest the item's pivot plane
    # where each ray is inside the box (slab method)
    with np.errstate(divide="ignore", invalid="ignore"):
        t1 = (low[None] - q0) / k[None]
        t2 = (high[None] - q0) / k[None]
    tmin = np.where(np.abs(k[None]) > 1e-9, np.minimum(t1, t2), -1e9).max(1)
    tmax = np.where(np.abs(k[None]) > 1e-9, np.maximum(t1, t2), 1e9).min(1)
    hit_any = tmax > tmin
    n_rays = len(px)
    span = float(np.max(np.where(hit_any, tmax - tmin, 0))) if hit_any.any() else 0.0
    step = 0.25
    n_steps = int(math.ceil(span / step)) + 2
    first = np.full(n_rays, -1)
    vox = np.zeros((n_rays, 3), int)
    rays = np.nonzero(hit_any)[0]
    # march from the viewer's side (tmax) back
    found = np.zeros(n_rays, bool)
    for s in range(n_steps):
        live_rays = rays[~found[rays]]
        if len(live_rays) == 0:
            break
        t = tmax[live_rays] - s * step
        ok = t >= tmin[live_rays] - step
        live_rays, t = live_rays[ok], t[ok]
        q = q0[live_rays] + t[:, None] * k[None]
        ix = np.floor(q[:, 0]).astype(int)
        iy = np.floor(q[:, 1]).astype(int)
        iz = np.floor((q[:, 2] - model.zmin) / DZ).astype(int)
        inside = (ix >= 0) & (iy >= 0) & (iz >= 0) & (ix < model.w) & (iy < model.h) & (iz < model.nz)
        hit = np.zeros(len(live_rays), bool)
        hit[inside] = model.occ[iz[inside], iy[inside], ix[inside]]
        r = live_rays[hit]
        found[r] = True
        first[r] = s
        vox[r] = np.stack([ix[hit], iy[hit], iz[hit]], 1)
    hits = found
    out = np.zeros((64, 64, 4), np.uint8)
    depth = np.full((64, 64), -np.inf)
    if not hits.any():
        return out, depth
    hx, hy, hz = vox[hits, 0], vox[hits, 1], vox[hits, 2]
    normals_item = model.normal[hz, hy, hx]
    weak = model.weak[hz, hy, hx]
    normals = (R @ normals_item.T).T
    normals[weak] = view.toward
    facing = normals @ view.toward
    normals[facing < 0.05] = view.toward  # numerical: a hit face always faces the viewer
    face = R @ np.array([0.0, 0.0, 1.0])
    face = face if face @ view.toward >= 0 else -face
    band = band_of(view, normals, face)
    code = model.colour[hz, hy, hx] * len(BANDS) + band
    t_hit = tmax[hits] - first[hits] * step
    q_hit = q0[hits] + t_hit[:, None] * k[None]
    d_hit = scale * ((R @ (q_hit - pivot).T).T @ view.toward)
    W, H = sx1 - sx0, sy1 - sy0
    pixel = np.full(n_rays, -1)
    pixel[:] = np.arange(n_rays) // (SUB * SUB)
    hit_pixel = pixel[hits]
    counts = np.bincount(hit_pixel, minlength=W * H)
    keep = counts >= KEEP * SUB * SUB
    # the most common colour of each pixel's hits
    n_codes = len(model.table) * len(BANDS)
    pair = hit_pixel.astype(np.int64) * n_codes + code
    uniq, cnt = np.unique(pair, return_counts=True)
    pix_of, code_of = uniq // n_codes, uniq % n_codes
    order = np.lexsort((-cnt, pix_of))
    pix_sorted = pix_of[order]
    firsts = np.ones(len(order), bool)
    firsts[1:] = pix_sorted[1:] != pix_sorted[:-1]
    best_code = np.full(W * H, -1)
    best_code[pix_sorted[firsts]] = code_of[order][firsts]
    near = np.full(W * H, -np.inf)
    np.maximum.at(near, hit_pixel, d_hit)
    colours = np.zeros((len(model.table), len(BANDS), 3))
    for b, factor in enumerate(BANDS):
        colours[:, b] = shade_like(model.table, np.full(len(model.table), factor))
    colours = colours.reshape(-1, 3)
    for p in np.nonzero(keep)[0]:
        x, y = sx0 + p % W, sy0 + p // W
        if 0 <= x < 64 and 0 <= y < 64:
            out[y, x, :3] = colours[best_code[p]]
            out[y, x, 3] = 255
            depth[y, x] = near[p]
    return out, depth


def outline(out, forbid=None):
    """Tibia's dark edge around the solid pixels, not where `forbid` is (the body in front)"""
    solid = out[..., 3] > 0
    edge = ndimage.binary_dilation(solid, np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], bool)) & ~solid
    if forbid is not None:
        edge &= ~forbid
    out[edge] = OUTLINE
    return out


def seams(out, depth, gap=2.0):
    """a darker pixel where the item passes behind a nearer part of itself (a guard over its blade)"""
    solid = out[..., 3] > 0
    d = np.where(solid, depth, -np.inf)
    behind = np.zeros_like(solid)
    for dy, dx in ((-1, 0), (0, -1), (1, 0), (0, 1)):
        nb = np.roll(np.roll(d, dy, 0), dx, 1)
        behind |= solid & (nb > d + gap) & np.isfinite(nb)
    rgb = out[..., :3].astype(np.float32)
    rgb[behind] *= 0.62
    out[..., :3] = rgb.astype(np.uint8)
    return out


def inside_frame(out, margin=2, top_left_only=False):
    """the whole-pixel move that keeps a standing render (and its outline) `margin` pixels inside the frame, so the
    walk's bob does not cut it"""
    ys, xs = np.nonzero(out[..., 3] > 0)
    if len(xs) == 0:
        return 0, 0
    dx = max(0, margin - xs.min()) or (0 if top_left_only else -max(0, xs.max() - (63 - margin)))
    dy = max(0, margin - ys.min()) or (0 if top_left_only else -max(0, ys.max() - (63 - margin)))
    return int(dx), int(dy)


def shifted(a, dx, dy, fill=0):
    out = np.full_like(a, fill)
    h, w = a.shape[:2]
    xs0, xs1 = max(0, -dx), min(w, w - dx)
    ys0, ys1 = max(0, -dy), min(h, h - dy)
    if xs1 > xs0 and ys1 > ys0:
        out[ys0 + dy:ys1 + dy, xs0 + dx:xs1 + dx] = a[ys0:ys1, xs0:xs1]
    return out


# ------------------------------------------------------------------ the body's depth

_cache = {}


def sprites_cache(sprites, key, make):
    k = (id(sprites), key)
    if k not in _cache:
        _cache[k] = make()
    return _cache[k]


def body_depth(sprites, frame):
    """for a frame: the silhouette of the Citizen (the base body) and the depth of its surface toward the viewer
    (body space, the frame's head joint at depth 0), from the fitted puppet: each shape a round solid at the
    body's middle plane"""
    def make():
        from body_puppet import rasterize, shapes
        radii, joints = live.body()
        j = joints[frame]
        view = VIEWS[frame[0]]
        items = shapes(j, radii, frame[0])
        det = rasterize(items, detail=True)
        index = det["index"]
        radius = np.zeros(64 * 64)
        size = {"head": radii["head_a"], "torso": radii["chest"], "hips": radii["hip"]}
        for i, (name, part, kind, data) in enumerate(items):
            r = size.get(name)
            if r is None:
                r = data[2] if kind == "stroke" else data[1]
            radius[index.reshape(-1) == i] = r
        radius = radius.reshape(64, 64)
        thick = radius * np.sqrt(np.clip(1 - det["edge"] ** 2, 0, 1))
        alpha = np.array(frame_of(sprites, 128, frame))[..., 3] > 0
        on = index >= 0
        if on.any():
            _, (iy, ix) = ndimage.distance_transform_edt(~on, return_indices=True)
            thick = thick[iy, ix]
        gy, gx = np.mgrid[0:64, 0:64]
        rel = np.stack([gx + 0.5 - j["head"][0], gy + 0.5 - j["head"][1]], -1).reshape(-1, 2)
        sign = 1.0 if view.toward[1] > 0 else -1.0  # the surface toward the viewer: the front or the back
        f = (thick.reshape(-1) * sign)
        lu = view.P[:, [0, 2]]
        rest = rel - view.P[:, 1][None] * f[:, None]
        l, u = np.linalg.solve(lu, rest.T)
        depth = (view.toward[0] * l + view.toward[1] * f + view.toward[2] * u).reshape(64, 64)
        silhouette = alpha | on
        depth[~silhouette] = -np.inf
        return silhouette, depth
    return sprites_cache(sprites, ("depth", frame), make)


# ------------------------------------------------------------------ reading the icon

def item_axes(sprites, entry, kind):
    """the icon's long axis as unit vectors in icon space: (up, side) where `up` points to the end carried up (a
    sword's grip, an axe's head) and `side` across it toward the heavy side (an axe's blade)"""
    picture = icon(sprites, entry["id"])
    a = np.array(picture)
    alpha = a[..., 3] > 0
    angle = live.handle_angle(alpha)
    grip = np.array([math.cos(math.radians(angle)), math.sin(math.radians(angle))])
    ys, xs = np.nonzero(alpha)
    pts = np.stack([xs + 0.5, ys + 0.5], 1)
    c = pts.mean(0)
    # refine the snapped angle with the pixels' principal axis when they agree
    _, _, vt = np.linalg.svd(pts - c, full_matrices=False)
    axis = vt[0] if vt[0] @ grip >= 0 else -vt[0]
    if axis @ grip > math.cos(math.radians(20)):
        grip = axis / np.linalg.norm(axis)
    if entry["id"] in live.GRIP_AT_TOP:
        grip = -grip
    u = (pts - c) @ grip
    # the grip is the end of the longest straight run's lower end; head_up kinds carry the other end up
    up = grip
    if kind in ("heavy", "pole", "crossbow"):
        third = (u.max() - u.min()) / 3
        at_grip, at_head = (u > u.max() - third).sum(), (u < u.min() + third).sum()
        up = -grip if not at_grip > at_head * 1.4 else grip
    side = np.array([-up[1], up[0]])
    ua = (pts - c) @ up
    head = ua > ua.max() - (ua.max() - ua.min()) * 0.4
    shaft = ua < ua.max() - (ua.max() - ua.min()) * 0.55
    v = (pts - c) @ side
    if head.any() and shaft.any() and v[head].mean() < np.median(v[shaft]):
        side = -side
    return up, side


# ------------------------------------------------------------------ the layers

SLING = {  # upper end above the head's middle (up), toward the left shoulder (left), behind (back); lean; length
    "blade": dict(up=3.0, left=6.0, back=5.0, tilt=4, length=(26, 30), width=10),
    "dagger": dict(up=1.0, left=6.0, back=5.0, tilt=4, length=(19, 21), width=8),
    "heavy": dict(up=-2.0, left=9.0, back=6.0, tilt=4, length=(24, 27), width=14),
    "pole": dict(up=7.0, left=6.0, back=5.0, tilt=4, length=(32, 34), width=10),
    "crossbow": dict(up=-2.0, left=9.0, back=7.0, tilt=4, length=(22, 23), width=16),
    "bow": dict(up=4.0, left=6.0, back=6.0, tilt=4, length=(26, 27), width=11),
}


class Layer:
    def __init__(self, sprites, entry):
        self.sprites, self.entry = sprites, entry
        self.item_id, self.name, self.slot = entry["id"], entry["name"], entry["slot"]
        self.key = "item_%d" % entry["id"]
        self._standing = {}


LIFT_MAX, UPPER = 8, 0.3
SHOW = {2: 0.6, 1: 0.45}  # facing south, east: the share of its upper part (UPPER) that shows
DEBUG = False


class Slung(Layer):
    """on the back: one rigid pose in the body's space, the Warrior's hilt's bob"""
    archetype = "voxel: on the back"
    on_top = {0: True, 1: False, 2: False, 3: True}

    def __init__(self, sprites, entry, kind):
        Layer.__init__(self, sprites, entry)
        self.kind = kind
        self.model = Model(icon(sprites, entry["id"]), kind)
        up, side = item_axes(sprites, entry, kind)
        self.up_i, self.side_i = up, side
        ys, xs = np.nonzero(self.model.mask)
        pts = np.stack([xs + 0.5, ys + 0.5], 1)
        # offsets of the icon crop: the model is the icon cropped to its inside
        a = np.array(icon(sprites, entry["id"]))
        ins = live.inside_of(a)
        iy, ix = np.nonzero(ins)
        self.crop = np.array([ix.min(), iy.min()], float)
        u = pts @ up
        v = pts @ side
        s = SLING[kind]
        length = s["length"][1 if entry.get("two_handed") else 0]
        self.scale = min(length / (u.max() - u.min() + 1), s["width"] / (v.max() - v.min() + 1))
        top = pts[np.argmax(u)]
        self.pivot = np.array([top[0] + up[0] * 0.5, top[1] + up[1] * 0.5, 0.0])
        if kind == "bow":  # a bow's middle on the sling, not its end
            mid = pts.mean(0)
            self.pivot = np.array([mid[0], mid[1], 0.0])
        self.sling = s
        t = math.radians(s["tilt"])
        # body space: left, forward, up
        L, F, U = np.eye(3)
        along = U * math.cos(t) + L * math.sin(t)  # the item's up end leans to the left shoulder
        across = L * math.cos(t) - U * math.sin(t)
        normal = -F  # its face on the back, toward behind
        # item space (x, y, z) -> body: up_i -> along, side_i -> across, z -> normal
        A = np.array([[up[0], side[0], 0.0], [up[1], side[1], 0.0], [0.0, 0.0, 1.0]])  # columns: up, side, z
        B = np.stack([along, across, normal], 1)
        self.R = B @ np.linalg.inv(A)
        self.anchor = live.hilt_anchor(sprites)

    def place(self, way, mounted):
        """where the pivot is in the body's space, relative to the head"""
        s = self.sling
        L, F, U = np.eye(3)
        if self.kind == "bow":
            return U * (s["up"] - 9 + self.lift) + L * s["left"] - F * s["back"]
        return U * (s["up"] + self.lift) + L * s["left"] - F * s["back"]

    @property
    def lift(self):
        """how much higher than SLING says the item is slung, so that facing south and east (behind the body) its
        upper part shows: the least lift (whole pixels, at most LIFT_MAX) at which SHOW of the upper UPPER of it is
        clear of the body in both ways. One lift for every way: the item stays one rigid thing"""
        if getattr(self, "_lift", None) is None:
            self._lift = 0.0
            L, F, U = np.eye(3)
            along = self.R @ np.array([-self.up_i[0], -self.up_i[1], 0.0])  # from the upper end down the item
            for k in range(LIFT_MAX + 1):
                self._lift = float(k)
                ok = True
                for way in (2, 1):
                    view = VIEWS[way]
                    j = live.body()[1][(way, False, 0, False)]
                    pos = self.place(way, False)
                    origin = np.array(j["head"]) + view.P @ pos
                    out, _ = render(self.model, self.R, self.scale, self.pivot, view, origin)
                    ys, xs = np.nonzero(out[..., 3] > 0)
                    if len(xs) == 0:
                        continue
                    d = view.P @ along
                    t = (xs - origin[0]) * d[0] + (ys - origin[1]) * d[1]
                    upper = t <= t.min() + (t.max() - t.min()) * UPPER
                    silhouette, _ = body_depth(self.sprites, (way, False, 0, False))
                    cover = ndimage.binary_dilation(silhouette)
                    shown = (~cover[ys[upper], xs[upper]]).mean()
                    ok &= shown >= SHOW[way]
                    if DEBUG: print("lift", k, way, round(float(shown), 2))
                if ok:
                    break
        return self._lift

    def standing(self, way, mounted):
        key = (way, mounted)
        if key not in self._standing:
            view = VIEWS[way]
            j = live.body()[1][(way, False, 0, mounted)]
            p = self.place(way, mounted)
            origin = np.array(j["head"]) + view.P @ p
            out, depth = render(self.model, self.R, self.scale, self.pivot, view, origin)
            # the depth relative to the head (at depth 0)
            depth = depth + float(view.toward @ p)
            out = seams(out, depth)
            dx, dy = inside_frame(out, 2, True)
            out, depth = shifted(out, dx, dy), shifted(depth, dx, dy, -np.inf)
            self._standing[key] = (out, depth)
        return self._standing[key]

    def frame(self, frame):
        way, mounted = frame[0], frame[3]
        out, depth = self.standing(way, mounted)
        at, rest = self.anchor.hilt(frame), self.anchor.hilt((way, False, 0, mounted))
        dx, dy = (0, 0) if at is None or rest is None else (at[0] - rest[0], at[1] - rest[1])
        out, depth = shifted(out, dx, dy), shifted(depth, dx, dy, -np.inf)
        return finish(self.sprites, frame, out, depth, self.on_top[way], tidy=not self.on_top[way])


def finish(sprites, frame, out, depth, on_top, tidy=False):
    """the body's cut and the outline. Drawn over the body: what the body hides is cut (its depth is nearer the
    viewer), and no outline over the body there. Drawn behind it: the client's body hides it; what peeks out between
    the limbs in specks of fewer than 5 pixels is dropped"""
    out = out.copy()
    silhouette, body = body_depth(sprites, frame)
    solid = out[..., 3] > 0
    if on_top:
        # the head joint is at depth 0 in both; the body is in front where it is nearer by a pixel
        hidden = solid & silhouette & (body > depth + 0.5)
        # no specks: a hidden pixel alone is shown, a shown piece of under 4 pixels is hidden
        hidden = ndimage.binary_opening(hidden, np.ones((2, 2), bool))
        left = solid & ~hidden
        lab, n = ndimage.label(left)
        if n:
            sizes = ndimage.sum(left, lab, range(1, n + 1))
            hidden |= np.isin(lab, np.nonzero(sizes < 4)[0] + 1)
        out[hidden] = 0
        forbid = hidden | (silhouette & grown_hidden(hidden))
        outline(out, forbid)
    else:
        outline(out)
        if tidy:
            shown = (out[..., 3] > 0) & ~silhouette
            lab, n = ndimage.label(shown)
            if n:
                sizes = ndimage.sum(shown, lab, range(1, n + 1))
                small = np.isin(lab, np.nonzero(sizes < 5)[0] + 1)
                # drop the whole piece of item behind the body that the speck belongs to? only the speck
                out[small] = 0
    return out


def grown_hidden(hidden):
    return ndimage.binary_dilation(hidden, iterations=1)


class OnTheArm(Layer):
    """a shield on the forearm the Nightmare holds his on (the fitted "r" arm), one rigid pose per way in the
    forearm's place (72 places), its face out and forward"""
    archetype = "voxel: shield on the arm"
    on_top = {0: True, 1: True, 2: True, 3: True}
    LARGEST = 18
    SCALE = 0.62

    def __init__(self, sprites, entry):
        Layer.__init__(self, sprites, entry)
        self.model = Model(icon(sprites, entry["id"]), "shield")
        m = self.model
        self.scale = min(self.LARGEST / max(m.w, m.h), self.SCALE)
        ys, xs = np.nonzero(m.mask)
        self.pivot = np.array([xs.mean() + 0.5, ys.mean() + 0.5, 0.0])
        self._R = {}

    def rotation(self, way):
        if way not in self._R:
            L, F, U = np.eye(3)
            # its face forward and a little up and out (to the body's right, the "r" arm): face on to the viewer
            # facing south and east, its back seen facing north and west
            n = F + U * FACE_UP - L * FACE_OUT
            n /= np.linalg.norm(n)
            h = np.cross(U, n)  # the viewer's right, facing the shield
            h /= np.linalg.norm(h)
            down = np.cross(n, h)  # down the face, square to its normal (the face leans back as it looks up)
            # item x -> h, item y (down) -> down, item z -> n
            self._R[way] = np.stack([h, down, n], 1)
        return self._R[way]

    def centre(self, frame):
        j = live.body()[1][frame]
        wrist, elbow = np.array(j["r_wrist"]), np.array(j["r_elbow"])
        return elbow + (wrist - elbow) * 0.55

    def standing(self, way, mounted):
        key = (way, mounted)
        if key not in self._standing:
            view = VIEWS[way]
            R = self.rotation(way)
            frame = (way, False, 0, mounted)
            centre = self.centre(frame)
            j = live.body()[1][frame]
            # the forearm's place in body space (on the middle plane), the shield out from it by its thickness
            l, u = view.lift(centre - np.array(j["head"]))
            L, F, U = np.eye(3)
            p = L * l + U * u + R[:, 2] * 2.0 - L * SIDE_OUT
            origin = np.array(j["head"]) + view.P @ p
            out, depth = render(self.model, R, self.scale, self.pivot, view, origin)
            depth = depth + float(view.toward @ p)
            out = seams(out, depth)
            dx, dy = inside_frame(out)
            out, depth = shifted(out, dx, dy), shifted(depth, dx, dy, -np.inf)
            self._standing[key] = (out, depth, centre)
        return self._standing[key]

    def frame(self, frame):
        way, mounted = frame[0], frame[3]
        out, depth, rest = self.standing(way, mounted)
        at = self.centre(frame)
        dx, dy = int(round(at[0] - rest[0])), int(round(at[1] - rest[1]))
        out, depth = shifted(out, dx, dy), shifted(depth, dx, dy, -np.inf)
        return finish(self.sprites, frame, out, depth, True)


FACE_UP, FACE_OUT = 0.45, 0.25
SIDE_OUT = 4.0  # pixels: strapped on the outer side of the forearm


_wand = {}


def mage_wand(sprites):
    """the Mage's wand (130 addon 1) in every frame: (grip, tip) screen points, the tip being its orb (blue)"""
    key = id(sprites)
    if key not in _wand:
        table = {}
        for f in FRAMES:
            a = np.array(frame_of(sprites, 130, f, addon=1)).astype(np.float32)
            solid = a[..., 3] > 0
            if solid.sum() < 3:
                continue
            blue = solid & (a[..., 2] > a[..., 0] + 30)
            ys, xs = np.nonzero(solid)
            pts = np.stack([xs + 0.5, ys + 0.5], 1)
            if blue.any():
                by, bx = np.nonzero(blue)
                tip = np.array([bx.mean() + 0.5, by.mean() + 0.5])
            else:
                tip = pts[0]
            grip = pts[np.argmax(((pts - tip) ** 2).sum(1))]
            table[f] = (grip, tip)
        _wand[key] = table
    return _wand[key]


class InHand(Layer):
    """a wand or rod held as the Mage holds his: in each frame along his wand's line (from his addon), its grip
    in his wand's grip, lifted to 3D parallel to the screen and lit as one object"""
    archetype = "voxel: in the hand"
    on_top = {0: True, 1: True, 2: True, 3: True}
    LENGTH = {"wand": 15, "rod": 17}

    def __init__(self, sprites, entry, kind):
        Layer.__init__(self, sprites, entry)
        self.kind = kind
        self.model = Model(icon(sprites, entry["id"]), kind)
        up, side = item_axes(sprites, entry, "blade")  # up: toward the grip
        self.grip_dir = up
        m = self.model
        ys, xs = np.nonzero(m.mask)
        pts = np.stack([xs + 0.5, ys + 0.5], 1)
        u = pts @ up
        self.length = u.max() - u.min() + 1
        g = pts[np.argmax(u)]
        self.pivot = np.array([g[0], g[1], 0.0])
        self.scale = self.LENGTH[kind] / self.length
        self._turns = {}

    def frame(self, frame):
        view = VIEWS[frame[0]]
        # where its head points: the Mage's (live.InHand.ANGLE, MOUNTED: measured on his addon), one rigid pose per
        # way and mount, the grip in the fitted left hand (72 places: it swings with the hand)
        angle = (live.InHand.MOUNTED if frame[3] else live.InHand.ANGLE)[frame[0]]
        key = (frame[0], angle)
        if key not in self._turns:
            t = math.radians(angle)
            d2 = np.array([math.cos(t), math.sin(t)])
            pinv = np.linalg.pinv(view.P)
            a3 = pinv @ d2
            a3 -= view.toward * (a3 @ view.toward)
            a3 /= np.linalg.norm(a3)
            c3 = view.toward
            b3 = np.cross(c3, a3)
            # item: -grip_dir (toward the head) -> a3, its perpendicular -> b3, z -> c3
            head = -self.grip_dir
            perp = np.array([-head[1], head[0]])
            A = np.array([[head[0], perp[0], 0], [head[1], perp[1], 0], [0, 0, 1.0]])
            R = np.stack([a3, b3, c3], 1) @ np.linalg.inv(A)
            k = self.scale / max(0.3, np.linalg.norm(view.P @ a3))
            # the grip a pixel and a half inside the fist (the hand is drawn over it)
            out, depth = render(self.model, R, k, self.pivot, view, np.array([32.0, 32.0]) - d2 * 1.5)
            self._turns[key] = (out, depth)
        out, depth = self._turns[key]
        j = live.body()[1][frame]
        wrist = j["l_wrist"]
        dx, dy = int(math.floor(wrist[0])) - 32, int(math.floor(wrist[1])) - 32
        out = shifted(out, dx, dy)
        fist = hand_mask("l", frame) | live.in_front_of("l", frame, "hand")
        out[fist] = 0
        lab, n = ndimage.label(out[..., 3] > 0)
        if n > 1:
            sizes = ndimage.sum(out[..., 3] > 0, lab, range(1, n + 1))
            out[np.isin(lab, np.nonzero(sizes < 3)[0] + 1)] = 0
        return outline(out, fist)


_hands = {}


def hand_mask(side, frame):
    key = (side, frame)
    if key not in _hands:
        from body_puppet import rasterize, shapes
        radii, joints = live.body()
        items = [item for item in shapes(joints[frame], radii, frame[0]) if item[0] == side + "_hand"]
        _hands[key] = rasterize(items) > 0
    return _hands[key]


# ------------------------------------------------------------------ the entry point

def make_v4(sprites, entry):
    """the voxel layer of a weapon or a shield, or None (the live engine keeps it)"""
    if entry["slot"] == "shield":
        if live.off_hand(entry["name"]):
            return None
        return OnTheArm(sprites, entry)
    if entry["slot"] != "weapon":
        return None
    if any(word in entry["name"] for word in live.INSTRUMENTS):
        return None
    kind = live.kind_of(entry)
    if kind in ("wand", "rod"):
        return InHand(sprites, entry, kind)
    return Slung(sprites, entry, kind)
