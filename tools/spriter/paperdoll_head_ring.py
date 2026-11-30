# Paper doll head items that are a ring round the head (see paperdoll_head.py): a wreath, a tiara's band, a circlet.
#
# Their icon shows the ring standing up, seen from the front and a little from above (an ellipse, its bottom the
# front). Laid upright on the head (a Stamp) it was a hoop round the face. Here the ring goes round the skull, its
# near side on the brow: a flat ellipse on the screen, the same in every way (it is round), placed by the drawn
# head's outline, two pixels thick, its far half behind the skull, each point of it in the colours the icon has at
# the same angle round its own ellipse, turned with the head (its front at the face facing south, at the right
# facing east, behind facing north, at the left facing west). An open wreath (its gap at the top of the icon) is worn
# with its gap at the brow; a wreath's leaves stick up over the band's upper edge.
#
# What stands inside the icon's ring (a tiara's ornament) stands on the ring's front, upright, a few pixels tall,
# seen edge on from the side and hidden by the head from behind; what sticks out at the band's sides (a charmer's tiara's wings) is laid
# at the ring's ends (IconParts, as on the helmets), the near one seen end on from the side; a bridal wreath's veil
# hangs behind the head.
import math

import numpy as np
from scipy import ndimage

from paperdoll_kit import icon, shade_like, words
from outfit_parts import luma

R_IN = 0.62  # inside this share of the icon ring's radius: an ornament, not the ring
THICK = 2.0  # the ring's thickness on the screen (pixels)
ORNAMENT = 4.5  # the most an ornament stands over the ring (pixels)


def _value(rgb):
    return np.asarray(rgb, float).max(-1)


def _kmeans(points, k, rounds=10):
    points = np.asarray(points, float)
    k = max(1, min(k, len(points)))
    order = np.argsort(luma(points))
    centres = points[order[np.linspace(0, len(points) - 1, k).astype(int)]].copy()
    for _ in range(rounds):
        d = ((points[:, None, :] - centres[None]) ** 2).sum(-1)
        lab = d.argmin(1)
        for i in range(k):
            if (lab == i).any():
                centres[i] = points[lab == i].mean(0)
    return centres


def _nearest(rgb, colours):
    return ((np.asarray(rgb, float)[:, None, :] - colours[None]) ** 2).sum(-1).argmin(1)


class RingIcon:
    """an icon read as a ring: its pixels by angle round the ring's ellipse (normalised, so that the angles of a
    flat ellipse match a round one's), their depth in the band, their colours; what stands inside it; a veil"""

    def __init__(self, picture, veil=False, keep=None, standing=True):
        a = np.array(picture.convert("RGBA")).astype(np.float32)
        alpha = a[..., 3] > 0
        if keep is not None:
            alpha &= keep
        rgb = a[..., :3]
        edge = alpha & ~ndimage.binary_erosion(alpha)
        body = alpha & (_value(rgb) >= 45)
        if body.sum() < 6:
            body = alpha
        _, (iy, ix) = ndimage.distance_transform_edt(~body, return_indices=True)
        filled = rgb[iy, ix]
        ys, xs = np.nonzero(alpha)
        x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
        self.veil_rgb = None
        if veil:
            # the wreath is the top of the icon, as tall as a ring as wide seen from above; the veil hangs under it
            h = min(y1 - y0, int(round(0.62 * (y1 - y0))))
            low = alpha & (np.arange(alpha.shape[0])[:, None] >= y0 + h)
            self.veil_rgb = np.median(filled[low & body], 0) if (low & body).any() else None
            y1 = y0 + h
        self.cx, self.cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        self.hw, self.hh = max(2.0, (x1 - x0) / 2.0), max(2.0, (y1 - y0) / 2.0)
        gy, gx = np.mgrid[0:alpha.shape[0], 0:alpha.shape[1]]
        u, v = (gx + 0.5 - self.cx) / self.hw, (gy + 0.5 - self.cy) / self.hh
        r, th = np.hypot(u, v), np.arctan2(v, u)
        inside_box = (gy >= y0) & (gy < y1)
        ring = alpha & (r >= R_IN) & inside_box
        # the colour of a ring pixel: its own, its dark lines (the outline between leaves) the colour beside them
        colour = np.where((_value(rgb) < 45)[..., None], filled, rgb)
        self.th, self.r, self.rgb = th[ring], r[ring], colour[ring]
        self.palette = _kmeans(colour[ring & body] if (ring & body).sum() >= 6 else colour[ring], 7)
        # an open ring: a gap of no pixels round the top of the icon (a laurel) is worn at the brow
        bins = np.zeros(36, bool)
        bins[((self.th + math.pi) / (2 * math.pi) * 36).astype(int) % 36] = True
        empty = ~bins
        top = [int(((-math.pi / 2 + d) + math.pi) / (2 * math.pi) * 36) % 36 for d in (-0.2, 0.0, 0.2)]
        self.open_top = bool(empty[top[1]] and empty.sum() <= 12)
        # what stands inside the ring: the biggest piece there that is not a thin line (a tiara's ornament)
        inner = alpha & (r < R_IN) & inside_box & (np.abs(u) < 0.4) & standing
        self.ornament = None
        if inner.sum() >= 8:
            lab, n = ndimage.label(inner, structure=np.ones((3, 3)))
            sizes = ndimage.sum(inner, lab, range(1, n + 1))
            m = lab == 1 + int(np.argmax(sizes))
            oys, oxs = np.nonzero(m)
            tall = np.ptp(oys) + 1
            if m.sum() >= 8 and tall >= 0.6 * self.hh and oys.min() < self.cy - 0.2 * self.hh \
                    and np.ptp(oxs) + 1 <= 1.2 * tall and not veil:  # it stands up (not the ring's far side)
                # the ornament with what joins it to the ring in front of it (down to the ring's bottom)
                col = (np.abs(gx + 0.5 - (oxs.mean() + 0.5)) <= max(1.5, 0.5 * (np.ptp(oxs) + 1))) & alpha \
                    & (gy >= oys.min()) & (gy < y1)
                lab2, _ = ndimage.label(col | m, structure=np.ones((3, 3)))
                m = lab2 == lab2[oys[0], oxs[0]]
                self.ornament = {"mask": m & body, "whole": m, "colours": filled,
                                 "foot": (float(oxs.mean()) + 0.5, float(np.nonzero(m)[0].max()) + 1.0),
                                 "palette": _kmeans(filled[m & body] if (m & body).any() else filled[m], 5)}

    def sample(self, theta, depth):
        """the ring's colour at angle theta (radians, normalised, 0 to the right, pi/2 the front) and depth across
        its band (0 its outer edge, 1 its inner), or None where the ring has a gap"""
        d = np.abs((self.th - theta + math.pi) % (2 * math.pi) - math.pi)
        near = d < 0.22
        if not near.any():
            return None
        r, rgb, d = self.r[near], self.rgb[near], d[near]
        lo, hi = r.min(), r.max()
        want = hi - depth * (hi - lo)
        k = int(np.argmin(np.abs(r - want) + 2.0 * d))
        return rgb[k]


class Ring:
    """a head item worn as a ring round the skull (see the top of this module)"""
    slot = "head"
    archetype = "ring"
    lift = 0.52  # the ring's middle: head_a times this above the head's centre, where the head has no outline
    below_top = 1.2  # its far side: this many pixels under the top of the head's outline
    wider = 0.2  # the ring's half width: the head's half width plus this
    flat = 0.45  # its height over its width (seen from above at Tibia's angle)

    def __init__(self, sprites, entry, parts=None, keep=None):
        self.sprites, self.entry = sprites, entry
        self.key = "item_%d" % entry["id"]
        self.item_id, self.name = entry["id"], entry["name"]
        self.on_top = {0: True, 1: True, 2: True, 3: True}
        self.icon = RingIcon(icon(sprites, entry["id"]), veil=words(self.name, "bridal", "veil"), keep=keep,
                             standing=not words(self.name, "wreath", "laurel"))
        self.parts = parts  # IconParts of what sticks out at the band's sides, or None
        self._baked = None
        self._body = None
        self.leafy = words(self.name, "wreath", "laurel", "leaf")

    def geometry(self, frame):
        """the ring's middle and radii in this frame: its far side a little under the top of the head's outline,
        centred on the head's outline at that height (the fitted head's axis leans far over facing west and east,
        so the ring follows the drawn head, not the axis)"""
        from paperdoll_head_hybrid import head_frame
        head, _, up, side, a, b = head_frame(frame)
        rx = b + self.wider
        ry = rx * self.flat
        alpha = self.body_alpha(frame)
        gy, gx = np.mgrid[0:64, 0:64]
        region = alpha & (np.abs(gx + 0.5 - head[0]) <= b + 2) & (gy + 0.5 <= head[1] + 2) \
            & (gy + 0.5 >= head[1] - a - 4)
        c = head + up * (a * self.lift)
        if region.any():
            top = np.nonzero(region.any(1))[0].min()
            cy = top + self.below_top + ry
            row = np.nonzero(region[int(cy)])[0]
            cx = (row.min() + row.max() + 1) / 2.0 if len(row) else c[0]
            c = np.array([cx, cy])
        return head, up, side, a, b, c, rx, ry

    def body_alpha(self, frame):
        if self._body is None:
            from paperdoll_head_icon import body_for
            self._body = body_for(self.sprites)
        return self._body.base(frame)["picture"][..., 3] > 0

    def baked_parts(self, rx):
        if self._baked is None:
            self._baked = []
            if self.parts:
                scale = rx / max(2.0, self.parts.core_width / 2.0)
                self._baked = self.parts.baked(scale, head=(2 * rx, 2 * rx))
        return self._baked

    def frame(self, frame):
        way = frame[0]
        head, up, side, a, b, c, rx, ry = self.geometry(frame)
        ic = self.icon
        out = np.zeros((64, 64, 4), np.uint8)
        gy, gx = np.mgrid[0:64, 0:64]
        X, Y = gx + 0.5 - c[0], gy + 0.5 - c[1]
        nr = np.hypot(X / rx, Y / ry)
        grad = np.hypot(X / rx ** 2, Y / ry ** 2) / np.maximum(nr, 1e-6)
        d = (nr - 1.0) / np.maximum(grad, 1e-6)  # about the distance to the ellipse, in pixels (outside > 0)
        # two pixels thick at its near side, one at its far side (seen from above, over the hair)
        near = np.clip((Y / ry + 1.0) / 2.0, 0, 1)
        thick = 1.0 + (THICK - 1.0) * near
        band = (d <= thick / 2.0) & (d > -thick / 2.0)
        theta = np.arctan2(Y / ry, X / rx)
        front = {2: math.pi / 2, 1: 0.0, 0: -math.pi / 2, 3: math.pi}[way]
        turn = math.pi / 2 - front + (math.pi if ic.open_top else 0.0)
        depth = np.clip((thick / 2.0 - d) / thick, 0, 1)
        colour = np.zeros((64, 64, 3))
        ring = np.zeros((64, 64), bool)
        for y, x in zip(*np.nonzero(band)):
            # facing east and west the ring is seen from the side: the icon's front turns to the face
            rgb = ic.sample(theta[y, x] + turn, depth[y, x])
            if rgb is None:
                continue
            ring[y, x] = True
            colour[y, x] = rgb
        # its far half is behind the skull
        ring &= ~(Y < 0.0)
        if self.leafy and ring.any():
            # a wreath's leaves: a row of them over the band's upper edge, a lit one and a shaded one by turns
            top = ring & ~np.roll(ring, 1, 0)
            for y, x in zip(*np.nonzero(top)):
                if y > 0 and not ring[y - 1, x]:
                    ring[y - 1, x] = True
                    colour[y - 1, x] = shade_like(colour[y, x][None], np.array([1.2 if (x + y) % 2 else 0.72]))[0]
        if ring.any():
            # lit from the upper left; its far half and the lower edge of its near half in shadow
            light = 1.0 + 0.16 * np.clip(-(X / rx) - 0.6 * (Y / ry), -1, 1)
            light = np.where(Y < -0.3, light * 0.86, light)
            light = np.where((Y > 0) & (depth < 0.5), light * 0.84, light)
            colour[ring] = shade_like(colour[ring], light[ring])
            colour[ring] = ic.palette[_nearest(colour[ring], ic.palette)]
            colour[ring] = shade_like(colour[ring], light[ring] * 0.5 + 0.5)
        layer_mask = ring.copy()
        out[ring, :3] = np.clip(colour[ring], 0, 255).astype(np.uint8)
        out[ring, 3] = 255
        # a veil behind the head: down from the ring's far half to the shoulders, where the body does not hide it
        if ic.veil_rgb is not None:
            length = 1.9 * a
            spread = rx * (0.95 + 0.25 * np.clip(Y / length, 0, 1))
            veil = (Y >= 0) & (Y <= length) & (np.abs(X) <= spread) & ~ring
            if way != 0:
                veil &= ~self.body_alpha(frame)
            if way in (1, 3):
                back = -1 if way == 1 else 1
                veil &= (X * back >= -rx * 0.2)
            shade = 1.0 + 0.12 * np.clip(-(X / rx), -1, 1) - 0.14 * np.clip(Y / length, 0, 1)
            folds = np.where((gx % 3) == 0, 0.9, 1.0)
            vc = shade_like(np.repeat(ic.veil_rgb[None], veil.sum(), 0), (shade * folds)[veil])
            out[veil, :3] = np.clip(vc, 0, 255).astype(np.uint8)
            out[veil, 3] = 255
            layer_mask |= veil
        # the ornament: upright on the ring's front
        if ic.ornament is not None and way != 0:  # facing north the head hides it
            o = ic.ornament
            scale = rx / ic.hw
            fx = {2: 0.0, 1: rx, 0: 0.0, 3: -rx}[way]
            fy = {2: ry, 1: 0.0, 0: -ry, 3: 0.0}[way]
            foot = np.array([c[0] + fx, c[1] + fy - 0.5])
            from paperdoll_head import part_pixels
            tall = np.ptp(np.nonzero(o["whole"])[0]) + 1
            scale = min(max(scale, 0.42), ORNAMENT / tall)  # it stands a few pixels over the brow, no more
            offs, rgb = part_pixels(o["mask"], o["colours"], o["foot"], scale, o["palette"], whole=o["whole"])
            if way in (0, 3):
                offs = offs.copy()
                offs[:, 0] = -offs[:, 0] - 1
            if way in (1, 3):
                offs = offs.copy()
                offs[:, 0] = np.floor((offs[:, 0] + 0.5) * 0.45).astype(int)
            xs = int(math.floor(foot[0])) + offs[:, 0]
            ys = int(math.floor(foot[1])) + offs[:, 1]
            ok = (xs >= 0) & (xs < 64) & (ys >= 0) & (ys < 64)
            xs, ys, rgb = xs[ok], ys[ok], rgb[ok]
            out[ys, xs, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
            out[ys, xs, 3] = 255
            layer_mask[ys, xs] = True
        # what sticks out at the band's sides: at the ring's ends, the near one seen end on from the side
        parts = self.baked_parts(rx)
        if parts:
            from paperdoll_head import FLAT_SQUEEZE, SIDE_SQUEEZE, flat_out
            placed = []
            if way in (0, 2):
                for p in parts:
                    q = p.mirrored() if way == 0 else p
                    if q.where == "top":
                        continue
                    root = (c[0] + (rx - 0.5) * q.out, c[1])
                    placed.append((q, root, 1.0 if way == 2 else 0.86))
            else:
                backward = -1 if way == 1 else 1
                want = "left" if way == 1 else "right"
                sides = [p for p in parts if p.where != "top"]
                if sides:
                    p = max([q for q in sides if q.where == want] or sides, key=lambda q: len(q.offsets))
                    q = p.squeezed(FLAT_SQUEEZE if flat_out(p) else SIDE_SQUEEZE, backward)
                    placed.append((q, (c[0], c[1] + ry - 0.5), 0.95))
            for q, root, shade in placed:
                xs = int(math.floor(root[0])) + q.offsets[:, 0]
                ys = int(math.floor(root[1])) + q.offsets[:, 1]
                ok = (xs >= 0) & (xs < 64) & (ys >= 0) & (ys < 64)
                out[ys[ok], xs[ok], :3] = np.clip(q.rgb[ok] * shade, 0, 255).astype(np.uint8)
                out[ys[ok], xs[ok], 3] = 255
                layer_mask[ys[ok], xs[ok]] = True
        # Tibia's dark outline round all of it
        line = ndimage.binary_dilation(layer_mask, structure=np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]])) & ~layer_mask
        out[line, :3] = 0
        out[line, 3] = 255
        return out


RING_NAMES = ("wreath", "laurel", "leaf crown", "tiara of power", "ancient tiara", "falcon circlet", "iron crown",
              "incandescent crown", "charmer's tiara")


def choose(sprites, entry):
    """a Ring for a head item worn as one, else None"""
    name = entry["name"]
    if not any(n in name for n in RING_NAMES):
        return None
    parts, keep = None, None
    if "charmer" in name:
        # the band between two wings: the wings are parts at its ends, the band the ring
        from paperdoll_head import IconParts
        parts = IconParts(icon(sprites, entry["id"]), core_half=0.3, top=False, narrow_top=False)
        if parts:
            whole = np.zeros_like(parts.core)
            for p in parts.parts:
                whole |= p["whole"]
            keep = ~ndimage.binary_dilation(whole)
    return Ring(sprites, entry, parts=parts if parts else None, keep=keep)
