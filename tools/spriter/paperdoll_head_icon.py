# Helmet engine "icon re-projected": a worn helmet is the item's own icon,
# turned for the figure's view.
#
# The icon is a front view. From it a 2.5D solid is built: every pixel of the
# icon is a column whose half thickness grows with its distance from the
# silhouette's edge (a dome for the helmet, thin for horns and plumes),
# symmetric left and right. Its front half is coloured by the icon; its back
# half by the icon with the visor and the dark openings filled in with the
# dome's colour (a helmet seen from behind shows no visor). The solid is then
# turned as Tibia draws a head (south: the face turned some 28 degrees toward
# the viewer, east and west: three quarter profiles, north: the back, all
# seen a little from above), rendered with a depth buffer at the icon's size,
# reduced to the head's real size by majority of a short palette (dark lines
# kept), outlined as Tibia outlines, and placed on the head of every frame
# (its centre follows the fitted head joint, so the 72 frames reuse four
# drawings and cost few sprites).
#
#   choose_helmet(sprites, entry, pal=None) -> IconHelmet or None
import math

import numpy as np
from PIL import Image
from scipy import ndimage

from body_puppet import NEAR
from outfit_parts import luma

# the figure's yaw by way (degrees, 0 = facing the viewer, positive = the face toward the screen's right) and
# the pitch every way is seen from above
YAW = {2: 24.0, 1: 58.0, 0: 200.0, 3: -58.0}
LIGHT = np.array([-0.45, -0.6, 0.66]) / np.linalg.norm([-0.45, -0.6, 0.66])  # screen: x right, y down, z to the viewer
PITCH = 24.0
HELMET_PAD = 1.0  # the helmet over the head: pixels wider than the head's box
DARK = 72  # brightest channel under this: a line, an opening


def peel(picture):
    """the icon's pixels without its black outline: rgb (h, w, 3), alpha (h, w)"""
    a = np.array(picture.convert("RGBA")).astype(np.float32)
    alpha = a[..., 3] > 0
    if alpha.sum() > 30:
        edge = alpha & ~ndimage.binary_erosion(alpha)
        alpha &= ~(edge & (a[..., :3].max(-1) < 48))
    ys, xs = np.nonzero(alpha)
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    alpha = alpha[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    return a[..., :3], alpha


def core_of(alpha):
    """the dome: the silhouette opened so that horns, wings and plumes fall off it"""
    h, w = alpha.shape
    radius = max(2, int(round(min(h, w) * 0.12)))
    yy, xx = np.mgrid[-radius:radius + 1, -radius:radius + 1]
    disk = (xx * xx + yy * yy) <= radius * radius
    core = ndimage.binary_opening(alpha, structure=disk)
    if core.sum() < alpha.sum() * 0.3:
        core = alpha.copy()
    lab, n = ndimage.label(core)
    if n > 1:
        sizes = ndimage.sum(core, lab, range(1, n + 1))
        core = lab == (1 + int(np.argmax(sizes)))
    return core


def openings(rgb, alpha, core):
    """dark regions inside the dome: the visor's slits (small) or a face opening (large)"""
    dark = alpha & (rgb.max(-1) < DARK) & core
    filled = ndimage.binary_fill_holes(core)
    lab, n = ndimage.label(dark)
    slits = np.zeros_like(dark)
    face = np.zeros_like(dark)
    area = max(1, core.sum())
    ys, xs = np.nonzero(core)
    width = xs.max() - xs.min() + 1
    for i in range(1, n + 1):
        region = lab == i
        ry, rx = np.nonzero(region)
        touches_bottom = ry.max() >= ys.max() - 1
        if region.sum() > 0.14 * area and (rx.max() - rx.min() + 1) > 0.34 * width and (ry.max() - ry.min() + 1) > 0.25 * (ys.max() - ys.min() + 1):
            face |= region
        else:
            slits |= region
    # a face opening that is not wholly dark (the icon shows the inside of a hood): grow it over the dark middle
    if face.any():
        face = ndimage.binary_closing(face, iterations=1) & filled
    return slits, face


def inpaint(rgb, keep):
    """colours of the pixels outside `keep` taken from the nearest pixel inside it"""
    if not keep.any():
        return rgb
    _, (iy, ix) = ndimage.distance_transform_edt(~keep, return_indices=True)
    return rgb[iy, ix]


def palette_of(rgb, alpha, k=6):
    """a short palette of the icon: k colours, its darkest kept as one of them"""
    pixels = rgb[alpha].reshape(-1, 3)
    if len(pixels) <= k:
        return pixels
    order = np.argsort(luma(pixels))
    centres = pixels[order[np.linspace(0, len(order) - 1, k).astype(int)]].copy()
    for _ in range(10):
        d = ((pixels[:, None, :] - centres[None]) ** 2).sum(-1)
        lab = d.argmin(1)
        for j in range(k):
            if (lab == j).any():
                centres[j] = pixels[lab == j].mean(0)
    return centres


class Solid:
    """the icon as a 2.5D solid: per pixel a half thickness, a front and a back colour"""

    def __init__(self, picture, open_face=None):
        self.rgb, self.alpha = peel(picture)
        self.h, self.w = self.alpha.shape
        self.core = core_of(self.alpha)
        slits, face = openings(self.rgb, self.alpha, self.core)
        if open_face is False:
            slits, face = slits | face, np.zeros_like(face)
        self.face_hole = face
        dist = ndimage.distance_transform_edt(np.pad(self.alpha, 1))[1:-1, 1:-1]
        core_dist = ndimage.distance_transform_edt(np.pad(self.core, 1))[1:-1, 1:-1]
        r = max(1.0, core_dist.max())
        # the dome: a sphere's cap over the core; what sticks out (horns, plumes) as thin as it is wide
        dome = np.sqrt(np.clip(core_dist * (2.0 * r - core_dist), 0, None)) * 0.95
        thin = np.clip(dist, 0, None) * 0.8
        self.half = np.where(self.core, np.maximum(dome, thin), thin) * self.alpha
        solid_mask = self.alpha & ~face
        dome_colour = self.alpha & ~slits & ~face & (self.rgb.max(-1) >= DARK)
        self.front = self.rgb.copy()
        self.back = self.back_of(dome_colour)
        self.mask = solid_mask
        gy, gx = np.gradient(ndimage.gaussian_filter(self.half, 0.8))
        norm = np.maximum(1e-6, np.hypot(gx, gy))
        self.out_x, self.out_y = -gx / norm, -gy / norm  # toward the edge
        self.palette = palette_of(self.rgb, self.alpha & ~face, 6)

    def back_of(self, dome_colour):
        """the back: each row of the dome coloured by its sides (the outer quarter of the row, read from the edge
        inward), so the front's visor, cross and ornaments are not on the back; what sticks out keeps its colours"""
        back = inpaint(self.rgb, dome_colour)
        out = back.copy()
        lit = self.rgb.max(-1) >= DARK
        whole = self.rgb[self.core & lit] if (self.core & lit).any() else self.rgb[self.alpha]
        base = np.median(whole, axis=0)
        for y in range(self.h):
            xs = np.nonzero(self.core[y] & lit[y])[0]
            row = np.median(self.rgb[y, xs], axis=0) if len(xs) >= 2 else base
            # a row of the back is one colour (the light of the solid shades it), half the row's, half the dome's
            out[y, self.core[y]] = (row + base) / 2.0
        return out

    def render(self, yaw, pitch=PITCH, scale=3):
        """the solid seen turned by yaw (around the vertical) and from above by pitch: rgb, alpha, and the screen
        place of the icon's core centre, at `scale` times the icon's size"""
        ys, xs = np.nonzero(self.mask)
        cx, cy = (self.w - 1) / 2.0, (self.h - 1) / 2.0
        n = max(2, int(math.ceil(2 * self.half.max() * scale)) + 1)
        u = np.linspace(-1, 1, n)
        offs = (np.arange(scale) + 0.5) / scale
        ox_, oy_ = np.meshgrid(offs, offs)
        ox_, oy_ = ox_.ravel(), oy_.ravel()
        P = len(xs)
        px = (xs[:, None, None] + ox_[None, :, None] - cx) * np.ones((1, 1, n))
        py = (ys[:, None, None] + oy_[None, :, None] - cy) * np.ones((1, 1, n))
        pz = self.half[ys, xs][:, None, None] * u[None, None, :] * np.ones((1, len(ox_), 1))
        front = self.front[ys, xs][:, None, None, :] * np.ones((1, len(ox_), n, 1))
        back = self.back[ys, xs][:, None, None, :] * np.ones((1, len(ox_), n, 1))
        cols = np.where((pz >= 0)[..., None], front, back).reshape(-1, 3)
        corep = (self.core[ys, xs][:, None, None] * np.ones((1, len(ox_), n), bool)).ravel()
        front_side = (pz >= 0).ravel()
        uu = (np.ones((P, len(ox_), 1)) * u[None, None, :]).ravel()
        ring = np.sqrt(np.clip(1 - uu * uu, 0, 1))
        ex = (self.out_x[ys, xs][:, None, None] * np.ones((1, len(ox_), n))).ravel()
        ey = (self.out_y[ys, xs][:, None, None] * np.ones((1, len(ox_), n))).ravel()
        nrm = np.stack([ex * ring, ey * ring, uu], 1)
        pts = np.stack([px.ravel(), py.ravel(), pz.ravel()], 1)
        a, b = math.radians(yaw), math.radians(pitch)
        # the light of the turned solid: the back fully, the front (already shaded by the icon) a little
        nx2 = nrm[:, 0] * math.cos(a) + nrm[:, 2] * math.sin(a)
        nz2 = -nrm[:, 0] * math.sin(a) + nrm[:, 2] * math.cos(a)
        ny3 = nrm[:, 1] * math.cos(b) - nz2 * math.sin(b)
        nz3 = nz2 * math.cos(b) + nrm[:, 1] * math.sin(b)
        lam = np.clip(nx2 * LIGHT[0] + ny3 * LIGHT[1] + nz3 * LIGHT[2], 0, 1)
        shade = np.where(front_side, 0.82 + 0.3 * lam, 0.62 + 0.62 * lam)
        cols = np.clip(cols * shade[:, None], 0, 255)
        x2 = pts[:, 0] * math.cos(a) + pts[:, 2] * math.sin(a)
        z2 = -pts[:, 0] * math.sin(a) + pts[:, 2] * math.cos(a)
        y3 = pts[:, 1] * math.cos(b) - z2 * math.sin(b)
        d3 = z2 * math.cos(b) - pts[:, 1] * math.sin(b)
        size = int(max(self.w, self.h) * 2.2 * scale)
        ox, oy = size / 2.0, size / 2.0
        sxp = np.floor(x2 * scale + ox).astype(int)
        syp = np.floor(y3 * scale + oy).astype(int)
        ok = (sxp >= 0) & (sxp < size) & (syp >= 0) & (syp < size)
        sxp, syp, d3, cols, corep = sxp[ok], syp[ok], d3[ok], cols[ok], corep[ok]
        order = np.argsort(d3)  # far first, near overwrites
        img = np.zeros((size, size, 3))
        al = np.zeros((size, size), bool)
        img[syp[order], sxp[order]] = cols[order]
        al[syp[order], sxp[order]] = True
        # the core's box on the screen: its centre and size
        cxs, cys = sxp[corep], syp[corep]
        box = (cxs.min(), cys.min(), cxs.max() + 1, cys.max() + 1)
        return img, al, ((box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0), (box[2] - box[0], box[3] - box[1])


def reduce(img, alpha, centre, factor, palette, coverage=0.45):
    fx, fy = factor if isinstance(factor, tuple) else (factor, factor)
    return _reduce(img, alpha, centre, fx, fy, palette, coverage)


def _reduce(img, alpha, centre, fx, fy, palette, coverage):
    """the rendering reduced by `factor` (source pixels per target pixel): each target pixel the majority colour
    of the palette among its source pixels, dark lines favoured; its alpha where enough of the block is covered.
    The grid is laid so that the core's centre falls in the middle of a pixel"""
    h, w = alpha.shape
    ox = centre[0] - fx * (math.floor(centre[0] / fx) + 0.5)
    oy = centre[1] - fy * (math.floor(centre[1] / fy) + 0.5)
    tw, th = int(math.ceil((w - ox) / fx)) + 1, int(math.ceil((h - oy) / fy)) + 1
    pal = np.asarray(palette, float)
    idx = np.argmin(((img[..., None, :] - pal[None, None]) ** 2).sum(-1), -1)
    dark_pal = pal.max(-1) < DARK
    out = np.zeros((th, tw, 3))
    out_a = np.zeros((th, tw), bool)
    for ty in range(th):
        for tx in range(tw):
            y0, y1 = int(round(oy + ty * fy)), int(round(oy + (ty + 1) * fy))
            x0, x1 = int(round(ox + tx * fx)), int(round(ox + (tx + 1) * fx))
            y0, x0 = max(0, y0), max(0, x0)
            y1, x1 = min(h, y1), min(w, x1)
            if y1 <= y0 or x1 <= x0:
                continue
            block = alpha[y0:y1, x0:x1]
            if block.mean() < coverage:
                continue
            counts = np.bincount(idx[y0:y1, x0:x1][block], minlength=len(pal)).astype(float)
            counts[dark_pal] *= 1.6  # a line or a slit keeps its pixel
            out[ty, tx] = pal[int(np.argmax(counts))]
            out_a[ty, tx] = True
    # the core centre in target pixels
    return out, out_a, ((centre[0] - ox) / fx, (centre[1] - oy) / fy)


def despeckle(rgb, alpha):
    """a pixel whose colour none of its four neighbours share, while three or more of them agree, takes theirs"""
    out = rgb.copy()
    h, w = alpha.shape
    for y in range(h):
        for x in range(w):
            if not alpha[y, x]:
                continue
            nb = [tuple(rgb[yy, xx]) for yy, xx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1))
                  if 0 <= yy < h and 0 <= xx < w and alpha[yy, xx]]
            if len(nb) < 3 or tuple(rgb[y, x]) in nb:
                continue
            values, counts = np.unique(np.array(nb), axis=0, return_counts=True)
            if counts.max() >= 3 and values[np.argmax(counts)].max() >= DARK:
                out[y, x] = values[np.argmax(counts)]
    return out


class IconHelmet:
    """a head item drawn as its own icon turned for each way and placed on the head of every frame"""
    archetype = "icon re-projected"
    slot = "head"

    def __init__(self, sprites, entry, body, open_face=None):
        from paperdoll_kit import icon
        self.sprites, self.entry, self.body = sprites, entry, body
        self.key = "item_%d" % entry["id"]
        self.item_id, self.name = entry["id"], entry["name"]
        self.on_top = {0: True, 1: True, 2: True, 3: True}
        self.solid = Solid(icon(sprites, entry["id"]), open_face)
        self.cache = {}
        self.drawings = {}

    def _head(self, frame):
        """the head of the base in a frame: its pixels, their box and centre"""
        base = self.body.base(frame)
        head = (base["zones"] == 1) & base["alpha"]
        ys, xs = np.nonzero(head)
        return head, (xs.min(), ys.min(), xs.max(), ys.max()), np.array([xs.mean() + 0.5, ys.mean() + 0.5])

    def _drawing(self, way, mounted):
        """the helmet for a way, at the head's size: rgb, alpha, and where its core centre is"""
        key = (way, mounted)
        if key in self.drawings:
            return self.drawings[key]
        _, box, _ = self._head((way, False, 0, mounted))
        head_w, head_h = box[2] - box[0] + 1, box[3] - box[1] + 1
        scale = 3
        img, al, centre, (core_w, core_h) = self.solid.render(YAW[way], PITCH, scale)
        # the dome over the head: as wide as the head and a pixel each side, as high as the head and a pixel
        fx = max(1.0, core_w / (head_w + HELMET_PAD))
        fy = max(1.0, core_h / (head_h + HELMET_PAD * 0.6))
        # not stretched more than half again one way than the other: the icon's proportions stay
        if fx > fy * 1.5:
            fy = fx / 1.5
        if fy > fx * 1.5:
            fx = fy / 1.5
        out, out_a, c = reduce(img, al, centre, (fx, fy), self.solid.palette)
        out = despeckle(out, out_a)
        self.drawings[key] = (out, out_a, c)
        return self.drawings[key]

    def frame(self, frame):
        if frame in self.cache:
            return self.cache[frame]
        way, moving, phase, mounted = frame
        out_rgb, out_a, c = self._drawing(way, mounted)
        joints = self.body.joints[frame]
        still = self.body.joints[(way, False, 0, mounted)]
        _, _, head_c = self._head((way, False, 0, mounted))
        # the drawing's core centre on the standing head's centre (a little up: the helmet sits on the skull),
        # moved with the head joint along the walk
        shift = np.array(joints["head"]) - np.array(still["head"])
        up = np.array(still["head"]) - np.array(still["neck"])
        up = up / max(1e-6, np.linalg.norm(up))
        target = head_c + shift + up * 0.6
        dx = int(round(target[0] - c[0] - 0.5))
        dy = int(round(target[1] - c[1] - 0.5))
        layer = np.zeros((64, 64, 4), np.uint8)
        ys, xs = np.nonzero(out_a)
        X, Y = xs + dx, ys + dy
        ok = (X >= 0) & (X < 64) & (Y >= 0) & (Y < 64)
        # nothing below the neck
        neck = np.array(joints["neck"])
        up_f = np.array(joints["head"]) - neck
        up_f = up_f / max(1e-6, np.linalg.norm(up_f))
        above = ((np.stack([X + 0.5, Y + 0.5], 1) - neck) @ up_f) > 0.5
        ok &= above
        layer[Y[ok], X[ok], :3] = np.clip(out_rgb[ys[ok], xs[ok]], 0, 255)
        layer[Y[ok], X[ok], 3] = 255
        # Tibia's outline: black where the helmet meets the background; over the body a dark line
        a = layer[..., 3] > 0
        ring = ndimage.binary_dilation(a, structure=np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]])) & ~a
        base = self.body.base(frame)
        ring_above = ring & (((np.stack(np.meshgrid(np.arange(64) + 0.5, np.arange(64) + 0.5), -1) - neck) @ up_f) > -0.5)
        outside = ring_above & ~base["alpha"]
        layer[outside] = (0, 0, 0, 255)
        # the helmet's own edge where it lies on the body: its darkest tone, so it does not melt into the skin
        edge = a & ndimage.binary_dilation(ring_above & base["alpha"] & ~base["dark"], structure=np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]]))
        layer[edge, :3] = (layer[edge, :3].astype(float) * 0.55).astype(np.uint8)
        self.cache[frame] = layer
        return layer


_body = {}


def body_for(sprites):
    if "body" not in _body:
        import os
        import paperdoll
        _body["body"] = paperdoll.Body(sprites, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tibia-body.json"))
    return _body["body"]


def choose_helmet(sprites, entry, pal=None):
    """the helmet drawn by this engine, or None for the head items it does not take (hats, crowns, masks, glasses:
    their icons are not a head seen from the front)"""
    if entry.get("slot") != "head":
        return None
    from paperdoll_kit import words
    name = entry["name"]
    if words(name, "hat", "crown", "tiara", "circlet", "diadem", "headband", "bandana", "wreath", "mask", "monocle",
             "spectacles", "glasses", "goggles", "turban", "wig", "cap"):
        return None
    return IconHelmet(sprites, entry, body_for(sprites))
