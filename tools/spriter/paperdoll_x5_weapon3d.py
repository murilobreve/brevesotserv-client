# Paper doll x5, "weapon3d": weapons and shields as small 3D MESHES built from the item's 32 x 32 icon, posed in
# the body's space as the official outfits carry theirs, rendered in every frame with the icon as their texture,
# shaded from the light at the screen's top left in a few bands and outlined as Tibia outlines. An exploration;
# the live engine is paperdoll_carried.py, the earlier 3D try paperdoll_v4_voxel.py (its views, poses, body depth
# and finishing are reused from there; only the model and the renderer are new here).
#
# The meshes. An icon of a weapon or a shield is the thing lying flat seen from above; its pixels are its face.
# The mesh is two height fields over the icon's silhouette (a front and a back surface, 4 x 4 samples per icon
# pixel) joined by a wall along the silhouette, each sample with an analytic normal and the icon texel it shows:
#   - a blade, an axe's head, a crossbow's stock: the silhouette extruded into a plate, its edges bevelled (thin at
#     the edge, a plateau inside), a blade with a ridge down its middle (a diamond section: one half lit, one dark);
#   - a grip, a shaft, a guard, a bow's limb (the parts at most ~3 pixels wide): turned (a lathe): a round section
#     as wide as the part, so they read as rods;
#   - a shield: a curved slab (domed face, concave back, as thick as a board), a raised rim along its edge; its face
#     is the icon (the emblem), its back is its own material darkened (the icon's colours with the emblem smoothed
#     out), the rim in the icon's rim colours and two leather straps, so that seen from behind it still reads as
#     this shield (its outline, its rim, its colour) and not as a brown blob.
# The part's local half width (the medial axis' distance) decides lathe or plate.
#
# The poses (body space, from paperdoll_v4_voxel's views, which are a true parallel projection of the body in every
# way): on the back as the Warrior (134 addon 2) and the Barbarian (143 addon 1) carry theirs; a shield on the right
# forearm as the Nightmare (268 addon 2) holds his (face out in S and E; in N and W his back is seen, as the
# Nightmare's is) or, SHIELD_MODE "near", on the near forearm with its face turned to the viewer in every way (as
# the live engine does); a wand or a rod in the left hand as the Mage (130 addon 1) holds his.
#
# The render: the mesh's samples projected (4 x 4 sub-pixels per screen pixel, z-buffered, back faces culled);
# each sample's colour is its texel's (the icon's colours brought down to QUANT first), shaded in BANDS by its
# normal against the light relative to the item's face (the face keeps the artist's colours; bevels, rounds, the
# dome and the rim turn lighter or darker); each pixel the most common shaded colour of its sub-pixels (kept where
# they cover KEEP of it), a darker pixel where the item passes behind a nearer part of itself, then the dark outline
# (not over the body in front). Rendered once per way and mount, moved by whole pixels for the walk.
#
#   make_x5(sprites, entry) -> layer (.frame(f) -> 64 x 64 x 4 uint8, .on_top {way: bool}) or None
import math

import numpy as np
from scipy import ndimage

import paperdoll_carried as live
import paperdoll_v4_voxel as vx
from outfit_parts import luma
from paperdoll_kit import icon, shade_like

VIEWS = vx.VIEWS

# ------------------------------------------------------------------ the mesh

FINE = 4  # samples per icon pixel, each way
QUANT = 12  # colours an icon is brought down to (0: all)
ROUND_HW = 1.6  # a part at most this half wide (icon pixels) is turned (round); wider ones are plates
PLATE = {"blade": 0.7, "dagger": 0.65, "heavy": 0.85, "pole": 0.8, "bow": 0.9, "crossbow": 0.9, "wand": 1.0,
         "rod": 1.0}  # a plate's half thickness (icon pixels)
RIDGE = {"blade": 0.55, "dagger": 0.5, "pole": 0.4, "heavy": 0.25}  # a blade's ridge, at its middle line
BEVEL = 1.6  # icon pixels from the edge to the plate's plateau
SHIELD = dict(thick=0.55, dome=2.2, rim_w=1.7, rim_h=0.7)


def medial_half_width(dist, step):
    """per sample, the radius of the largest inscribed disk that covers it (a part's local half width)"""
    hw = np.zeros_like(dist)
    top = float(dist.max())
    r = step
    while r <= top + 1e-6:
        centres = dist >= r - 1e-6
        k = int(math.ceil(r * FINE))
        yy, xx = np.mgrid[-k:k + 1, -k:k + 1]
        disk = (xx ** 2 + yy ** 2) <= (r * FINE) ** 2
        cover = ndimage.binary_dilation(centres, disk)
        hw = np.where(cover, np.maximum(hw, r), hw)
        r += step
    return hw


def back_texture(rgb, mask, dist):
    """a shield's back: its own material darkened, the emblem smoothed out (a wide median of the face, so the
    back keeps the face's colour areas but not its drawing), warmed a little toward wood"""
    out = rgb.copy()
    big = np.zeros_like(rgb)
    for c in range(3):
        ch = np.where(mask, rgb[..., c], np.nan)
        filled = np.where(mask, rgb[..., c], np.nanmedian(ch))
        big[..., c] = ndimage.median_filter(filled, size=7)
    level = luma(rgb[mask])
    dark = rgb[mask][level <= np.percentile(level, 50)].mean(0)
    wood = np.array([100.0, 70.0, 42.0])
    base = 0.55 * big + 0.25 * dark[None, None] + 0.2 * wood[None, None] * (luma(dark[None])[0] / 90.0)
    out = base * BACK_DARK
    return np.clip(out, 0, 255)


BACK_DARK = 0.72


class Mesh:
    """an icon as a mesh: surface samples (pos item space x right, y down, z out of the face; normal; colour
    index; part: 0 face, 1 back, 2 wall) and the colour table. mask, w, h as the voxel Model (the icon's inside,
    cropped)"""

    def __init__(self, picture, family):
        a = np.array(picture.convert("RGBA"))
        inside = live.inside_of(a)
        ys, xs = np.nonzero(inside)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        self.mask = inside[y0:y1, x0:x1]
        rgb = a[y0:y1, x0:x1, :3].astype(np.float32)
        if QUANT:
            rgb = vx.quantized(rgb, self.mask, QUANT)
        self.h, self.w = self.mask.shape
        self.family = family
        F = FINE
        fm = np.kron(self.mask, np.ones((F, F), bool))
        dist = ndimage.distance_transform_edt(np.pad(fm, 1))[1:-1, 1:-1] / F  # icon pixels, ~1/(2F) at the edge
        dist = np.where(fm, dist, 0.0)
        self.dist_px = ndimage.distance_transform_edt(np.pad(self.mask, 1))[1:-1, 1:-1]
        if family == "shield":
            front, back = self.shield_surfaces(fm, dist)
        else:
            hw = medial_half_width(dist, 0.25)
            front = self.weapon_surface(fm, dist, hw, family)
            back = -front
        self.front, self.back = front, back
        # normals from the smoothed surfaces
        def normals(z, sign):
            zs = ndimage.gaussian_filter(np.where(fm, z, 0.0), 0.6 * F / 2)
            wsum = ndimage.gaussian_filter(fm.astype(float), 0.6 * F / 2)
            zs = np.where(fm, zs / np.maximum(wsum, 1e-6), 0.0)
            gy, gx = np.gradient(zs, 1.0 / F)
            n = np.stack([-gx * sign, -gy * sign, np.full_like(gx, sign)], -1)
            return n / np.linalg.norm(n, axis=-1, keepdims=True)
        nf, nb = normals(front, 1.0), normals(back, -1.0)
        iy, ix = np.nonzero(fm)
        px, py = (ix + 0.5) / F, (iy + 0.5) / F
        tx, ty = ix // F, iy // F
        # colours: the face's, the back's (a shield's own back), as codes
        face_rgb = rgb
        back_rgb = back_texture(rgb, self.mask, self.dist_px) if family == "shield" else rgb
        if family == "shield":
            rim = self.dist_px <= RIM_PIX
            back_rgb = np.where(rim[..., None], rgb * 0.92, back_rgb)
            straps = self.straps()
            back_rgb = np.where((straps & ~rim)[..., None], np.array(STRAP, float)[None, None], back_rgb)
        pos, nor, col, part = [], [], [], []
        pos.append(np.stack([px, py, front[iy, ix]], 1)); nor.append(nf[iy, ix]); col.append(face_rgb[ty, tx])
        part.append(np.zeros(len(ix), np.int8))
        pos.append(np.stack([px, py, back[iy, ix]], 1)); nor.append(nb[iy, ix]); col.append(back_rgb[ty, tx])
        part.append(np.ones(len(ix), np.int8))
        # the wall along the silhouette: from the back surface to the front one, its normal out of the silhouette
        edge = fm & ~ndimage.binary_erosion(fm, np.ones((3, 3), bool), border_value=0)
        outside = ndimage.gaussian_filter((~fm).astype(float), F * 0.5)
        oy, ox = np.gradient(outside)
        ey, ex = np.nonzero(edge)
        z0, z1 = back[ey, ex], front[ey, ex]
        n2 = np.stack([ox[ey, ex], oy[ey, ex]], 1)
        n2 /= np.maximum(np.linalg.norm(n2, axis=1, keepdims=True), 1e-6)
        steps = int(math.ceil(float((z1 - z0).max()) / (1.0 / F))) + 1 if len(ex) else 0
        wall_rgb = rgb if family != "shield" else rgb * 0.85
        for s in range(steps + 1):
            t = s / max(1, steps)
            z = z0 + (z1 - z0) * t
            pos.append(np.stack([(ex + 0.5) / F, (ey + 0.5) / F, z], 1))
            nor.append(np.concatenate([n2, np.zeros((len(ex), 1))], 1))
            col.append(wall_rgb[ey // F, ex // F])
            part.append(np.full(len(ex), 2, np.int8))
        self.pos = np.concatenate(pos).astype(np.float64)
        self.normal = np.concatenate(nor)
        part = np.concatenate(part)
        self.part = part
        colours = np.concatenate(col).astype(np.int64)
        codes = (colours[:, 0] << 16) | (colours[:, 1] << 8) | colours[:, 2]
        table, index = np.unique(codes, return_inverse=True)
        self.table = np.stack([(table >> 16) & 255, (table >> 8) & 255, table & 255], 1).astype(np.float32)
        self.colour = index.reshape(-1)
        self.zmin, self.zmax = float(self.pos[:, 2].min()), float(self.pos[:, 2].max())

    def weapon_surface(self, fm, dist, hw, family):
        """the front height of a weapon: round (a lathe) where the part is thin, a bevelled plate (with a ridge on
        a blade) where it is wide"""
        r = np.maximum(hw, 0.3)
        rounded = np.sqrt(np.clip(r ** 2 - (r - np.minimum(dist, r)) ** 2, 0, None))
        rounded = np.minimum(rounded, 1.25)  # a thick shaft stays a shaft
        plate_t = PLATE.get(family, 0.8)
        bevel = np.clip(0.18 + (plate_t - 0.18) * dist / BEVEL, 0, plate_t)
        ridge = RIDGE.get(family, 0.0) * np.clip(dist / np.maximum(hw, 1e-3), 0, 1) ** 1.5
        ridge = np.where(hw <= 6.0, ridge, ridge * 0.3)  # a wide head (an axe's) is a plate, not a blade
        plate = bevel + ridge
        w = np.clip((hw - ROUND_HW) / 0.8, 0, 1)
        z = rounded * (1 - w) + plate * w
        return np.where(fm, z, 0.0)

    def shield_surfaces(self, fm, dist):
        s = SHIELD
        top = float(dist.max())
        sm = ndimage.gaussian_filter(dist, FINE * 1.2)
        sm = sm / max(1e-6, float(sm[fm].max()))
        dome = s["dome"] * (1 - (1 - np.clip(sm, 0, 1)) ** 2) * min(1.0, top / 8.0)
        rim = s["rim_h"] * np.clip(1 - np.abs(dist - s["rim_w"] * 0.5) / (s["rim_w"] * 0.5), 0, 1) ** 0.6
        front = dome + s["thick"] + rim
        back = dome - s["thick"] - rim * 0.8
        return np.where(fm, front, 0.0), np.where(fm, back, 0.0)

    def straps(self):
        h, w = self.mask.shape
        ys = np.arange(h)[:, None] + 0.5
        return ((np.abs(ys - h * 0.36) < 0.9) | (np.abs(ys - h * 0.64) < 0.9)) & self.mask

    def bounds(self):
        return np.array([0.0, 0.0, self.zmin]), np.array([float(self.w), float(self.h), self.zmax])


RIM_PIX = 1.5
STRAP = (112, 76, 44)

# ------------------------------------------------------------------ the renderer

SUB = 4  # sub-pixels per screen pixel, each way
KEEP = 0.3
BANDS = np.array([0.5, 0.68, 0.84, 1.0, 1.16])
GAIN = 0.8
BACK_GAIN = 1.0


def shading(view, normals, face):
    def shade(n):
        return 0.4 + 0.6 * np.clip(n @ view.light, 0, 1)
    return 1 + GAIN * (shade(normals) / shade(face[None])[0] - 1)


def render(mesh, R, scale, pivot, view, origin, fit=None):
    """the mesh drawn: item point q goes to body p = scale * R @ (q - pivot) and to the screen origin + P @ p.
    Returns rgba (64 x 64 x 4) and depth (64 x 64, toward the viewer, -inf where empty). fit: (left, top, right,
    bottom) margins (None: no limit on that side): the whole-pixel move that keeps it inside the frame is made
    before drawing, so nothing is cut"""
    q = mesh.pos - pivot
    body = scale * (R @ q.T).T
    screen = (view.P @ body.T).T + origin
    if fit is not None:
        low, high = screen.min(0), screen.max(0)
        move = np.zeros(2)
        for a in (0, 1):
            m0, m1 = fit[a], fit[a + 2]
            if m0 is not None and low[a] < m0:
                move[a] = math.ceil(m0 - low[a])
            elif m1 is not None and high[a] > 64 - m1:
                move[a] = -math.ceil(high[a] - (64 - m1))
        screen = screen + move
    depth = body @ view.toward
    normals = (R @ mesh.normal.T).T
    facing = normals @ view.toward
    ok = (facing > -0.15) & (screen[:, 0] > -8) & (screen[:, 1] > -8) & (screen[:, 0] < 72) & (screen[:, 1] < 72)
    # the face the item shows: its front if that is toward the viewer
    face = R @ np.array([0.0, 0.0, 1.0])
    face = face if face @ view.toward >= 0 else -face
    factor = shading(view, normals[ok], face)
    code = mesh.colour[ok]
    part_ok = mesh.part[ok]
    nscreen = np.concatenate([(view.P @ normals[ok].T).T, (normals[ok] @ view.toward)[:, None]], 1)
    sx = np.floor((screen[ok, 0] + 8) * SUB).astype(int)
    sy = np.floor((screen[ok, 1] + 8) * SUB).astype(int)
    G = 80 * SUB
    inb = (sx >= 0) & (sy >= 0) & (sx < G) & (sy < G)
    sx, sy, code, d, factor = sx[inb], sy[inb], code[inb], depth[ok][inb], factor[inb]
    part_ok, nscreen = part_ok[inb], nscreen[inb]
    idx = sy * G + sx
    order = np.argsort(d, kind="stable")  # far first: the nearest written last wins
    zbuf = np.full(G * G, -np.inf)
    cbuf = np.full(G * G, -1, np.int64)
    fbuf = np.ones(G * G)
    zbuf[idx[order]] = d[order]
    cbuf[idx[order]] = code[order]
    fbuf[idx[order]] = factor[order]
    if STYLE == "renderstyle":
        styled = via_renderstyle(mesh, cbuf, zbuf, idx, order, part_ok, nscreen, G)
        if styled is not None:
            return styled
    def tiles(b):
        return b.reshape(80, SUB, 80, SUB).transpose(0, 2, 1, 3).reshape(80, 80, SUB * SUB)[8:72, 8:72]
    cb, zb, fb = tiles(cbuf), tiles(zbuf), tiles(fbuf)
    covered = (cb >= 0).sum(-1)
    keep = covered >= KEEP * SUB * SUB
    out = np.zeros((64, 64, 4), np.uint8)
    dep = np.full((64, 64), -np.inf)
    if not keep.any():
        return out, dep
    # each pixel: the most common texel of its sub-pixels, shaded by their mean factor (in BANDS)
    for y, x in zip(*np.nonzero(keep)):
        sel = cb[y, x] >= 0
        c = cb[y, x][sel]
        values, counts = np.unique(c, return_counts=True)
        best = values[counts.argmax()]
        f = float(fb[y, x][sel][c == best].mean())
        f = BANDS[np.abs(BANDS - f).argmin()]
        out[y, x, :3] = shade_like(mesh.table[best][None], np.array([f]))[0]
        out[y, x, 3] = 255
        dep[y, x] = zb[y, x].max()
    return out, dep


STYLE = "own"  # "own": the bands above; "renderstyle": paperdoll_x5_renderstyle.to_tibia on the 4x passes


def via_renderstyle(mesh, cbuf, zbuf, idx, order, part, nscreen, G):
    """the 4x passes handed to paperdoll_x5_renderstyle.to_tibia: each icon colour family a "texture" material
    (its painted colours kept, put on an official-like ramp of its hue), parts (face, back, wall) for its contour
    lines. None if that module is missing"""
    try:
        import paperdoll_x5_renderstyle as rs
    except Exception:
        return None
    pbuf = np.zeros(G * G, np.int32)
    pbuf[idx[order]] = part[order] + 1
    nbuf = np.zeros((G * G, 3))
    nbuf[idx[order]] = nscreen[order]
    cut = slice(8 * SUB, 72 * SUB)
    c = cbuf.reshape(G, G)[cut, cut]
    z = zbuf.reshape(G, G)[cut, cut]
    covered = c >= 0
    rgb = np.zeros(c.shape + (3,))
    rgb[covered] = mesh.table[c[covered]]
    rgba = np.dstack([rgb, covered * 255.0]).astype(np.uint8)
    # colour families: greys, then hue sextants
    t = mesh.table / 255.0
    mx, mn = t.max(1), t.min(1)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    hue = np.zeros(len(t))
    for i, (r, g, b) in enumerate(t):
        import colorsys
        hue[i] = colorsys.rgb_to_hsv(r, g, b)[0]
    fam = np.where(sat < 0.18, 0, 1 + (np.floor(hue * 6 + 0.5).astype(int) % 6))
    palette = {}
    for f in np.unique(fam):
        cols = mesh.table[fam == f]
        kind = "steel" if f == 0 else "texture"
        palette[int(f) + 1] = rs.Material("texture", colour=tuple(int(v) for v in cols.mean(0)), n=6)
    mats = np.zeros(c.shape, np.int32)
    mats[covered] = fam[c[covered]] + 1
    nor = nbuf.reshape(G, G, 3)[cut, cut]
    nor = nor / np.maximum(np.linalg.norm(nor, axis=-1, keepdims=True), 1e-6)
    depth = np.where(covered, -z * SUB, np.inf)
    out = rs.to_tibia(rgba, depth, nor, mats, palette, parts=pbuf.reshape(G, G)[cut, cut], scale=SUB,
                      outline="none")
    dep = np.full((64, 64), -np.inf)
    zb = z.reshape(64, SUB, 64, SUB).max(axis=(1, 3))
    solid = out[..., 3] > 0
    dep[solid] = zb[solid]
    return out, dep


# ------------------------------------------------------------------ the icon's grid on the screen's

SYMMETRIES = [np.array(m, float) for m in ([[1, 0], [0, 1]], [[0, -1], [1, 0]], [[-1, 0], [0, -1]], [[0, 1], [-1, 0]],
                                           [[-1, 0], [0, 1]], [[1, 0], [0, -1]], [[0, 1], [1, 0]], [[0, -1], [-1, 0]])]


def aligned(R, view, limit=46.0, only=None):
    """R turned about the item's own normal (its face's axis) so that the icon's pixel grid lands on the screen's
    (its rows along the screen's rows or columns): a texture turned by a right angle keeps its pixels, one turned
    by 30 degrees turns to speckles. Turns of at most `limit` degrees; `only`: the symmetries allowed (indices in
    SYMMETRIES; a shield's: 0, upright)"""
    best, best_err = R, None
    for deg in np.arange(-limit, limit + 0.01, 1.0):
        t = math.radians(deg)
        Rz = np.array([[math.cos(t), -math.sin(t), 0], [math.sin(t), math.cos(t), 0], [0, 0, 1.0]])
        Rt = R @ Rz
        M = view.P @ Rt[:, :2]
        s = math.sqrt(abs(np.linalg.det(M))) or 1.0
        cands = SYMMETRIES if only is None else [SYMMETRIES[i] for i in only]
        err = min(float(((M / s - Q) ** 2).sum()) for Q in cands) + abs(deg) * 1e-4
        if best_err is None or err < best_err:
            best, best_err = Rt, err
    return best


ALIGN = True

# ------------------------------------------------------------------ the layers (the voxel poses, the mesh render)

# the sling, fitted on the official addons (134 addon 2, 143 addon 1: their upper end in the four ways solved for
# one point of the body's space): the upper end this far up from the head's middle, to its left, behind it; the
# item along the spine (tilt 0, as theirs lie on the screen's diagonal facing N and W); its length and widest
SLING = {
    "blade": dict(up=7.0, left=2.0, back=10.0, tilt=0, length=(24, 28), width=10),
    "dagger": dict(up=4.0, left=2.0, back=10.0, tilt=0, length=(17, 19), width=8),
    "heavy": dict(up=0.0, left=5.0, back=10.0, tilt=10, length=(23, 26), width=14),
    "pole": dict(up=13.0, left=4.0, back=10.0, tilt=12, length=(30, 33), width=10),
    "crossbow": dict(up=2.0, left=3.0, back=11.0, tilt=0, length=(21, 22), width=16),
    "bow": dict(up=6.0, left=3.0, back=11.0, tilt=0, length=(25, 26), width=11),
}
HALF = (0.44, 0.6)  # a scale in this range is made 0.5
SHOW = {2: 0.3, 1: 0.3}  # facing S, E (behind the body): the share of its upper part that must show


class Slung(vx.Slung):
    archetype = "mesh: on the back"

    def __init__(self, sprites, entry, kind):
        vx.Layer.__init__(self, sprites, entry)
        self.kind = kind
        self.model = Mesh(icon(sprites, entry["id"]), kind)
        up, side = vx.item_axes(sprites, entry, kind)
        self.up_i, self.side_i = up, side
        ys, xs = np.nonzero(self.model.mask)
        pts = np.stack([xs + 0.5, ys + 0.5], 1)
        u, v = pts @ up, pts @ side
        s = SLING[kind]
        length = s["length"][1 if entry.get("two_handed") else 0]
        self.scale = min(length / (u.max() - u.min() + 1), s["width"] / (v.max() - v.min() + 1))
        if HALF[0] <= self.scale <= HALF[1]:
            self.scale = 0.5  # every 2 x 2 icon pixels one screen pixel: the cleanest shrink there is
        top = pts[np.argmax(u)]
        self.pivot = np.array([top[0] + up[0] * 0.5, top[1] + up[1] * 0.5, 0.0])
        if kind == "bow":
            mid = pts.mean(0)
            self.pivot = np.array([mid[0], mid[1], 0.0])
        self.sling = s
        t = math.radians(s["tilt"])
        L, F, U = np.eye(3)
        along = U * math.cos(t) + L * math.sin(t)
        across = L * math.cos(t) - U * math.sin(t)
        normal = -F
        A = np.array([[up[0], side[0], 0.0], [up[1], side[1], 0.0], [0.0, 0.0, 1.0]])
        B = np.stack([along, across, normal], 1)
        self.R = B @ np.linalg.inv(A)
        self.anchor = live.hilt_anchor(sprites)
        self._Rw = {}

    def R_of(self, way):
        if way not in self._Rw:
            self._Rw[way] = aligned(self.R, VIEWS[way], 30.0) if ALIGN else self.R
        return self._Rw[way]

    @property
    def lift(self):
        if getattr(self, "_lift", None) is None:
            self._lift = 0.0
            along = self.R @ np.array([-self.up_i[0], -self.up_i[1], 0.0])
            for k in range(vx.LIFT_MAX + 1):
                self._lift = float(k)
                ok = True
                for way in (2, 1):
                    view = VIEWS[way]
                    j = live.body()[1][(way, False, 0, False)]
                    origin = np.array(j["head"]) + view.P @ self.place(way, False)
                    out, _ = render(self.model, self.R_of(way), self.scale, self.pivot, view, origin)
                    ys, xs = np.nonzero(out[..., 3] > 0)
                    if len(xs) == 0:
                        continue
                    d = view.P @ along
                    t = (xs - origin[0]) * d[0] + (ys - origin[1]) * d[1]
                    upper = t <= t.min() + (t.max() - t.min()) * vx.UPPER
                    silhouette, _ = vx.body_depth(self.sprites, (way, False, 0, False))
                    cover = ndimage.binary_dilation(silhouette)
                    ok &= (~cover[ys[upper], xs[upper]]).mean() >= SHOW[way]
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
            out, depth = render(self.model, self.R_of(way), self.scale, self.pivot, view, origin, fit=(2, 2, None, None))
            depth = depth + float(view.toward @ p)
            out = vx.seams(out, depth)
            self._standing[key] = (out, depth)
        return self._standing[key]


# "official": the Nightmare's right forearm in every way, rigid (its back seen facing N and W, as his);
# "facing": his right forearm facing S, E and N, the left facing W (the right is behind the body there), its face
# turned to the viewer in every way; "near": the near forearm (as the live engine), face to the viewer
SHIELD_MODE = "facing"
FACING_ARM = {0: "r", 1: "r", 2: "r", 3: "l"}
TURN_OUT, TURN_UP = 0.15, 0.1
FACE_UP, FACE_OUT, SIDE_OUT = 0.45, 0.25, 4.0


class OnTheArm(vx.Layer):
    archetype = "mesh: shield on the arm"
    on_top = {0: True, 1: True, 2: True, 3: True}
    LARGEST, SCALE = 19, 0.6

    def __init__(self, sprites, entry):
        vx.Layer.__init__(self, sprites, entry)
        self.model = Mesh(icon(sprites, entry["id"]), "shield")
        m = self.model
        self.scale = min(self.LARGEST / max(m.w, m.h), self.SCALE)
        if 26 <= max(m.w, m.h) <= 36:
            self.scale = 0.5  # every 2 x 2 icon pixels one screen pixel
        ys, xs = np.nonzero(m.mask)
        self.pivot = np.array([xs.mean() + 0.5, ys.mean() + 0.5, 0.0])

    def arm(self, way):
        if SHIELD_MODE == "near":
            return "r" if live.RIGHT_ARM[way] else "l"
        if SHIELD_MODE == "facing":
            return FACING_ARM[way]
        return "r"

    def rotation(self, way):
        L, F, U = np.eye(3)
        if SHIELD_MODE in ("near", "facing"):
            # the face in the body's front or back plane (the plane every way draws undistorted: Tibia's
            # projection keeps the body's left and up square and as long), toward the viewer, a little out and up
            # so its rim's thickness shows on one side
            view = VIEWS[way]
            out = -L if self.arm(way) == "r" else L
            n = (F if view.toward[1] > 0 else -F) + TURN_OUT * out + TURN_UP * U
        else:
            n = F + U * FACE_UP - L * FACE_OUT
        n = n / np.linalg.norm(n)
        down = -(U - n * (U @ n))  # the icon's down: the body's down, square to the face
        down /= np.linalg.norm(down)
        h = np.cross(down, n)  # the icon's right, so that (right, down, out) is turned, not mirrored
        R = np.stack([h, down, n], 1)
        return aligned(R, VIEWS[way], 60.0, only=[0]) if ALIGN else R

    def centre(self, frame):
        j = live.body()[1][frame]
        a = self.arm(frame[0])
        wrist, elbow = np.array(j[a + "_wrist"]), np.array(j[a + "_elbow"])
        return elbow + (wrist - elbow) * 0.55

    def standing(self, way, mounted):
        key = (way, mounted)
        if key not in self._standing:
            view = VIEWS[way]
            R = self.rotation(way)
            frame = (way, False, 0, mounted)
            centre = self.centre(frame)
            j = live.body()[1][frame]
            l, u = view.lift(centre - np.array(j["head"]))
            L, F, U = np.eye(3)
            side = -L if self.arm(way) == "r" else L
            p = L * l + U * u + R[:, 2] * 2.0 + side * SIDE_OUT
            origin = np.array(j["head"]) + view.P @ p
            out, depth = render(self.model, R, self.scale, self.pivot, view, origin, fit=(2, 2, 2, 2))
            depth = depth + float(view.toward @ p)
            out = vx.seams(out, depth)
            self._standing[key] = (out, depth, centre)
        return self._standing[key]

    def frame(self, frame):
        way, mounted = frame[0], frame[3]
        out, depth, rest = self.standing(way, mounted)
        at = self.centre(frame)
        dx, dy = int(round(at[0] - rest[0])), int(round(at[1] - rest[1]))
        out, depth = vx.shifted(out, dx, dy), vx.shifted(depth, dx, dy, -np.inf)
        return vx.finish(self.sprites, frame, out, depth, True)


class InHand(vx.Layer):
    archetype = "mesh: in the hand"
    on_top = {0: True, 1: True, 2: True, 3: True}
    LENGTH = {"wand": 15, "rod": 17}

    def __init__(self, sprites, entry, kind):
        vx.Layer.__init__(self, sprites, entry)
        self.kind = kind
        self.model = Mesh(icon(sprites, entry["id"]), kind)
        up, side = vx.item_axes(sprites, entry, "blade")
        self.grip_dir = up
        ys, xs = np.nonzero(self.model.mask)
        pts = np.stack([xs + 0.5, ys + 0.5], 1)
        u = pts @ up
        g = pts[np.argmax(u)]
        self.pivot = np.array([g[0], g[1], 0.0])
        self.scale = self.LENGTH[kind] / (u.max() - u.min() + 1)
        self._turns = {}

    def frame(self, frame):
        view = VIEWS[frame[0]]
        angle = (live.InHand.MOUNTED if frame[3] else live.InHand.ANGLE)[frame[0]]
        key = (frame[0], angle)
        if key not in self._turns:
            t = math.radians(angle)
            d2 = np.array([math.cos(t), math.sin(t)])
            a3 = np.linalg.pinv(view.P) @ d2
            a3 -= view.toward * (a3 @ view.toward)
            a3 /= np.linalg.norm(a3)
            c3 = view.toward
            b3 = np.cross(c3, a3)
            head = -self.grip_dir
            perp = np.array([-head[1], head[0]])
            A = np.array([[head[0], perp[0], 0], [head[1], perp[1], 0], [0, 0, 1.0]])
            R = np.stack([a3, b3, c3], 1) @ np.linalg.inv(A)
            # (not turned to the screen's grid: the Mage's angles matter more than crisp pixels on a thin wand)
            k = self.scale / max(0.3, np.linalg.norm(view.P @ a3))
            self._turns[key] = render(self.model, R, k, self.pivot, view, np.array([32.0, 32.0]) - d2 * 1.5)
        out, depth = self._turns[key]
        out = vx.seams(out.copy(), depth)
        wrist = live.body()[1][frame]["l_wrist"]
        out = vx.shifted(out, int(math.floor(wrist[0])) - 32, int(math.floor(wrist[1])) - 32)
        fist = vx.hand_mask("l", frame) | live.in_front_of("l", frame, "hand")
        out[fist] = 0
        lab, n = ndimage.label(out[..., 3] > 0)
        if n > 1:
            sizes = ndimage.sum(out[..., 3] > 0, lab, range(1, n + 1))
            out[np.isin(lab, np.nonzero(sizes < 3)[0] + 1)] = 0
        return vx.outline(out, fist)


# ------------------------------------------------------------------ the entry point

def make_x5(sprites, entry):
    """the mesh layer of a weapon or a shield, or None (the live engine keeps it: off-hand things, instruments)"""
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
