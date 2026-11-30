# Helmets for the paper doll, modelled in 3D: one rigid helmet per item, set on
# the head joint of every frame of the fitted body (tibia-body.json) and drawn
# by casting rays in Tibia's oblique view (the view of the voxel mounts,
# voxel_sprite.py: a point x east, y south, z up lands on the screen at
# x - SLANT z, y - SLANT z). One model, so the four ways, the walk and the
# rider agree, and the head turns the way the official figure's head turns.
#
# The model, all of it read from the item's sprite and name:
#   - the dome, a sphere as big as the head and a shell's width more, as tall
#     as the sprite is tall for its width (a tall helmet is an ellipsoid), cut
#     at the jaw in front (closed helmets cover the face, open ones stop at
#     the brow) and at the nape behind;
#   - its surface painted with the sprite seen from the front (the sprite is
#     shrunk to the head's size first, block by block, so a visor stays a
#     visor), from the back with the sprite's own colours and its openings
#     filled; dark openings are visors (a closed helmet keeps them dark, an
#     open helmet leaves the face of the body showing);
#   - what sticks out of the sprite's dome becomes a part of its own: horns
#     (curved tubes out and up, in the colours of what sticks out at the
#     sprite's sides), wings (flat fans), a crest or plume along the top
#     (what sticks out on top), spikes;
#   - a pointed or round hat: a brim (a flat disc at the brow) and a crown
#     (a cone).
# Lit like the official sprites: three bands of light (shadow, body, light)
# from the upper left, a small glint, a dark seam where parts meet and
# Tibia's black outline. Nothing is drawn below the neck, and the near hand,
# when it is in front of the head, stays in front.
#
#   choose_helmet(sprites, entry, pal) -> a layer (frame(frame) -> 64x64 RGBA) or None
#   python paperdoll_head_3d.py <things dir> <pb2 dir> <out dir> [item ids]   (showcase sheet)
import math
import os
import sys

import numpy as np
from scipy import ndimage

from outfit_parts import luma
from paperdoll_kit import hsv_of, icon, palette, words

HERE = os.path.dirname(os.path.abspath(__file__))
SLANT = 0.55
VIEW = np.array([SLANT, SLANT, 1.0]) / math.sqrt(1 + 2 * SLANT ** 2)  # toward the viewer
# the official sprites are lit almost from the viewer, a little from the upper left of the screen (learnt from the
# Citizen's shirt, paperdoll.Body._light: [-0.15, -0.22, 0.96] on the screen); the screen's upper left is the north
# west and up in the world
LIGHT = VIEW * 0.9 + np.array([-0.32, -0.32, 0.25])
LIGHT = LIGHT / np.linalg.norm(LIGHT)
HALF = (LIGHT + VIEW) / np.linalg.norm(LIGHT + VIEW)
_bodies, _turns = {}, {}


def body_of(sprites):
    key = id(sprites)
    if key not in _bodies:
        import paperdoll
        _bodies[key] = paperdoll.Body(sprites, os.path.join(HERE, "tibia-body.json"))
    return _bodies[key]


# ------------------------------------------------------------------ where the face looks

def face_turns(sprites):
    """the azimuth of the face for each way (radians, 0 = east, pi/2 = south on the ground), fitted so that the
    front of a sphere on the head lands where the official Citizen's face is (south and east; north and west are
    the opposite of south and east turned as the figure turns)"""
    key = id(sprites)
    if key in _turns:
        return _turns[key]
    body = body_of(sprites)
    turns = {}
    for way in (2, 1):
        f = (way, False, 0, False)
        base = body.base(f)
        ys, xs = np.nonzero(base["face"])
        head = np.array(body.joints[f]["head"], float)
        r = (body.radii["head_a"] + body.radii["head_b"]) / 2
        if len(xs) < 3:
            continue
        target = np.array([xs.mean() + 0.5, ys.mean() + 0.5]) - head
        best, best_d = 0.0, 1e9
        for a in np.linspace(0, 2 * math.pi, 360, endpoint=False):
            p = np.array([math.cos(a), math.sin(a), -0.15]) * r
            screen = np.array([p[0] - SLANT * p[2], p[1] - SLANT * p[2]])
            if (p @ VIEW) < 0:  # the face must face the viewer to be seen
                continue
            d = np.linalg.norm(screen * 0.8 - target)
            if d < best_d:
                best, best_d = a, d
        turns[way] = best
    turns.setdefault(2, math.radians(75))
    turns.setdefault(1, math.radians(10))
    turns[0] = turns[2] + math.pi
    # west: north mirrored across the viewer's axis (the south east diagonal), as east is south mirrored; the
    # official west figure shows the back of the head and a sliver of face, as this does
    turns[3] = (math.pi / 2 - turns[0]) % (2 * math.pi)
    _turns[key] = turns
    return turns


# ------------------------------------------------------------------ the sprite read

def sprite_array(sprites, item):
    return np.array(icon(sprites, item)).astype(np.float32)


def core_of(alpha, size):
    """the sprite's body without what sticks out (an opening by a disc of about a fifth of its width)"""
    r = max(2, int(round(size * 0.16)))
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
    disc = (xx * xx + yy * yy) <= r * r
    core = ndimage.binary_opening(alpha, structure=disc)
    if core.sum() < alpha.sum() * 0.35:
        core = alpha.copy()
    lab, n = ndimage.label(core)
    if n > 1:
        sizes = ndimage.sum(core, lab, range(1, n + 1))
        core = lab == (1 + int(np.argmax(sizes)))
    return ndimage.binary_fill_holes(core)


def quantised(rgb, alpha, k=6):
    """the sprite's colours reduced to k (dark lines kept as their own): every pixel takes its group's colour"""
    px = rgb[alpha]
    if len(px) < k:
        return rgb.copy()
    dark = px.max(1) < 60
    centres = []
    if dark.any():
        centres.append(px[dark].mean(0))
    rest = px[~dark] if (~dark).any() else px
    order = np.argsort(luma(rest))
    for i in range(k - len(centres)):
        part = rest[order[int(len(rest) * i / (k - len(centres))):int(len(rest) * (i + 1) / (k - len(centres)))]]
        if len(part):
            centres.append(part.mean(0))
    centres = np.array(centres)
    for _ in range(8):
        lab = np.argmin(((px[:, None] - centres[None]) ** 2).sum(-1), 1)
        for j in range(len(centres)):
            if (lab == j).any():
                centres[j] = px[lab == j].mean(0)
    out = rgb.copy()
    out[alpha] = centres[lab]
    return out


def shrink_blocks(rgb, alpha, w, h):
    """the sprite laid on a w x h grid, each cell the colour most of its pixels have (rare dark lines weighted up
    so a visor slit survives)"""
    H, W = alpha.shape
    out = np.zeros((h, w, 3)); has = np.zeros((h, w), bool)
    for j in range(h):
        for i in range(w):
            y0, y1 = int(j * H / h), max(int(j * H / h) + 1, int((j + 1) * H / h))
            x0, x1 = int(i * W / w), max(int(i * W / w) + 1, int((i + 1) * W / w))
            a = alpha[y0:y1, x0:x1]
            if a.mean() < 0.35:
                continue
            cols = rgb[y0:y1, x0:x1][a]
            keys, inv, counts = np.unique(cols.round().astype(int), axis=0, return_inverse=True, return_counts=True)
            weight = counts.astype(float) * np.where(keys.max(1) < 60, 1.8, 1.0)
            out[j, i] = keys[int(np.argmax(weight))]
            has[j, i] = True
    return out, has


class Reading:
    """what the model takes from the item's sprite"""

    def __init__(self, sprites, item, name):
        a = sprite_array(sprites, item)
        alpha = a[..., 3] > 0
        ys, xs = np.nonzero(alpha)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        rgb, alpha = a[y0:y1, x0:x1, :3], alpha[y0:y1, x0:x1]
        rgb = quantised(rgb, alpha)
        self.rgb, self.alpha = rgb, alpha
        size = max(alpha.shape)
        core = core_of(alpha, size)
        cy, cx = np.nonzero(core)
        self.core_box = (cy.min(), cy.max() + 1, cx.min(), cx.max() + 1)
        self.core_w = cx.max() - cx.min() + 1
        self.core_h = cy.max() - cy.min() + 1
        self.tall = self.core_h / max(1.0, self.core_w)
        # the core alone, its black outline peeled off
        inner = core & ~(ndimage.binary_dilation(~core) & (rgb.max(-1) < 50))
        crop = (slice(self.core_box[0], self.core_box[1]), slice(self.core_box[2], self.core_box[3]))
        self.front_rgb, self.front_alpha = rgb[crop], inner[crop]
        # the openings: dark pixels inside the core, away from its edge
        deep = ndimage.binary_erosion(core, iterations=2)
        self.opening = (deep & (rgb.max(-1) < 62))[crop]
        # the back: the front's colours with the openings filled by their surroundings
        back = self.front_rgb.copy()
        fill = self.opening | ~self.front_alpha
        if (~fill).any():
            _, (iy, ix) = ndimage.distance_transform_edt(fill, return_indices=True)
            back = self.front_rgb[iy, ix]
        # thin front lines (a cross, a visor's rim) are not on the back: a 3x3 median keeps the broad colours only
        back = np.stack([ndimage.median_filter(back[..., c], size=3) for c in range(3)], -1)
        self.back_rgb = back
        # what sticks out of the core: left, right, top
        out = alpha & ~ndimage.binary_dilation(core, iterations=1)
        lab, n = ndimage.label(out)
        self.sides = []
        H, W = alpha.shape
        mid = (self.core_box[2] + self.core_box[3]) / 2
        for i in range(1, n + 1):
            region = lab == i
            if region.sum() < 4:
                continue
            ry, rx = np.nonzero(region)
            colours = rgb[region]
            colours = colours[colours.max(1) > 50] if (colours.max(1) > 50).sum() >= 2 else colours
            if len(colours) >= 4:
                colours = colours[luma(colours) >= np.percentile(luma(colours), 60)]
            side = "top" if ry.mean() < self.core_box[0] + self.core_h * 0.2 and abs(rx.mean() - mid) < self.core_w * 0.3 \
                else ("left" if rx.mean() < mid else "right")
            self.sides.append({"side": side, "size": int(region.sum()), "colour": colours.mean(0),
                               "reach": float(max(abs(rx.mean() - mid) / max(1.0, self.core_w / 2), 0.0)),
                               "rise": float((self.core_box[0] + self.core_h * 0.5 - ry.min()) / max(1.0, self.core_h)),
                               "pixels": colours})
        main = rgb[core & (rgb.max(-1) >= 50)]
        self.main = main.mean(0) if len(main) else np.array([150.0, 150, 150])
        self.dark_share = float(self.opening.sum()) / max(1, self.front_alpha.sum())

    def protrusion(self, side):
        parts = [s for s in self.sides if s["side"] == side]
        if not parts:
            return None
        big = max(parts, key=lambda s: s["size"])
        return big


# ------------------------------------------------------------------ the model

def sd_ellipsoid(p, c, r):
    q = (p - c) / r
    k = np.linalg.norm(q, axis=-1)
    return (k - 1.0) * np.min(r)


def sd_capsule(p, a, b, ra, rb):
    ab = b - a
    t = np.clip(((p - a) @ ab) / max(1e-6, ab @ ab), 0, 1)
    q = a + t[..., None] * ab
    return np.linalg.norm(p - q, axis=-1) - (ra + (rb - ra) * t)


class Helm3D:
    """a helmet modelled in 3D on the head; frame(frame) -> 64 x 64 RGBA"""
    slot = "head"

    def __init__(self, sprites, entry, pal=None, kind=None):
        self.sprites, self.entry = sprites, entry
        self.key = "item_%d" % entry["id"]
        self.item_id, self.name = entry["id"], entry["name"]
        self.pal = pal or palette(sprites, entry["id"])
        self.read = Reading(sprites, entry["id"], self.name)
        self.body = body_of(sprites)
        self.turns = face_turns(sprites)
        self.on_top = {0: True, 1: True, 2: True, 3: True}
        name = self.name
        if kind is None:
            if words(name, "hat", "tricorn"):
                kind = "hat"
            elif self.read.dark_share > 0.06 and not words(name, "coif", "hood", "cap"):
                kind = "closed"
            else:
                kind = "open"
        self.kind = kind
        self.archetype = {"closed": "closed helmet (3d)", "open": "open helmet (3d)", "hat": "hat (3d)"}[kind]
        r = self.read
        self.horns = None
        left, right = r.protrusion("left"), r.protrusion("right")
        side = max([s for s in (left, right) if s], key=lambda s: s["size"], default=None)
        if side is not None and side["size"] >= 6 and kind != "hat":
            self.horns = {"colour": side["colour"], "reach": float(np.clip(side["reach"], 0.6, 1.8)),
                          "rise": float(np.clip(side["rise"], -0.2, 1.2)),
                          "wing": words(name, "wing", "eagle", "falcon", "feather"), "size": side["size"]}
        elif words(name, "viking", "horned", "horn", "devil", "bull") and kind != "hat":
            self.horns = {"colour": np.array([225.0, 215, 190]), "reach": 1.0, "rise": 0.8, "wing": False, "size": 10}
        top = r.protrusion("top")
        self.crest = None
        if top is not None and top["size"] >= 4 and kind != "hat":
            self.crest = {"colour": top["colour"], "rise": float(np.clip(top["rise"], 0.2, 1.0))}
        elif words(name, "crusader", "royal", "legion", "warrior", "plume", "crest") and kind != "hat":
            accent = self.pal["accent"] if self.pal["accent"] is not None else self.pal["main"]
            self.crest = {"colour": np.asarray(accent, float)[3], "rise": 0.4}
        # the front texture laid at the head's size: a w x h grid of blocks
        self.tex_w = 12
        self.tex_h = max(10, min(15, int(round(12 * r.tall))))
        self.front, self.front_has = shrink_blocks(r.front_rgb, r.front_alpha, self.tex_w, self.tex_h)
        op, _ = shrink_blocks(np.repeat(r.opening[..., None], 3, -1).astype(float) * 255, r.front_alpha | r.opening,
                              self.tex_w, self.tex_h)
        self.front_open = op[..., 0] > 127
        self.back, self.back_has = shrink_blocks(r.back_rgb, r.front_alpha | r.opening, self.tex_w, self.tex_h)
        self.part_colour = {"horn": None, "crest": None}

    # -------------------------------------------------------------- one frame

    def frame(self, frame):
        body = self.body
        way = frame[0]
        joints = body.joints[frame]
        base = body.base(frame)
        head = np.array(joints["head"], float)
        neck = np.array(joints["neck"], float)
        R = (body.radii["head_a"] + body.radii["head_b"]) / 2 + 0.3
        az = self.turns[way]
        fwd = np.array([math.cos(az), math.sin(az), 0.0])
        right = np.array([-fwd[1], fwd[0], 0.0])
        up = np.array([0.0, 0.0, 1.0])
        # the oblique view stretches height along the diagonal: a round head on the screen is a squashed sphere
        tall = float(np.clip(self.read.tall, 0.85, 1.3)) * 0.74
        C = np.array([head[0], head[1], 0.0]) + up * (R * 0.08)
        dome_r = np.array([R, R, R * tall])
        parts = [("dome", lambda p: sd_ellipsoid(p, C, dome_r))]
        if self.kind == "hat":
            brim_c = C + up * (R * 0.25)
            wide = 1.35 if words(self.name, "witch", "magician", "mage", "wizard") else 1.25
            parts = [("dome", lambda p: sd_ellipsoid(p, C, np.array([R * 0.97, R * 0.97, R * 0.97]))),
                     ("brim", lambda p, c=brim_c: sd_ellipsoid(p, c, np.array([R * wide, R * wide, R * 0.16])))]
            tip = C + up * (R * 3.1) - fwd * (R * 0.7)
            pointed = words(self.name, "witch", "magician", "mage", "wizard", "pointed")
            parts.append(("cone", lambda p, t=tip: sd_capsule(p, brim_c + up * (R * 0.1), t, R * 0.85, 0.35 if pointed else R * 0.55)))
        if self.horns is not None:
            h = self.horns
            for s in (-1, 1):
                root = C + right * (s * R * 0.8) + up * (R * tall * 0.35)
                mid = root + right * (s * R * 0.6 * h["reach"]) + up * (R * 0.1)
                tip = mid + right * (s * R * 0.2 * h["reach"]) + up * (R * 0.6 * (0.6 + h["rise"]))
                if h["wing"]:
                    parts.append(("horn", lambda p, a=root, b=tip: sd_capsule(p, a, b, R * 0.45, R * 0.18)))
                else:
                    parts.append(("horn", lambda p, a=root, b=mid: sd_capsule(p, a, b, R * 0.27, R * 0.21)))
                    parts.append(("horn", lambda p, a=mid, b=tip: sd_capsule(p, a, b, R * 0.21, R * 0.08)))
        if self.crest is not None:
            a = C + up * (R * tall * 0.98) + fwd * (R * 0.35)
            b = C + up * (R * tall * (1.0 + self.crest["rise"] * 0.6)) - fwd * (R * 0.6)
            parts.append(("crest", lambda p, a=a, b=b: sd_capsule(p, a, b, R * 0.15, R * 0.2)))

        # the window around the head
        x0, x1 = int(head[0] - 3 * R), int(head[0] + 3 * R) + 1
        y0, y1 = int(head[1] - 3.4 * R), int(head[1] + 2 * R) + 1
        x0, y0 = max(0, x0), max(0, y0)
        x1, y1 = min(64, x1), min(64, y1)
        gx, gy = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        zs = np.arange(R * 4.0, -R * 3.0, -0.2)
        P = np.stack([gx[..., None] + SLANT * zs, gy[..., None] + SLANT * zs, np.broadcast_to(zs, gx.shape + zs.shape)], -1)
        dists = np.stack([f(P) for _, f in parts], 0)  # parts x h x w x z
        sd = dists.min(0)
        inside = sd < 0
        hit = inside.any(-1)
        first = np.argmax(inside, -1)
        H, W = gx.shape
        iy, ix = np.mgrid[0:H, 0:W]
        point = P[iy, ix, first]
        part = np.argmin(dists[:, iy, ix, first], 0)
        names = [n for n, _ in parts]
        # normals by differences of the distance of the part hit
        eps = 0.25
        normal = np.zeros(point.shape)
        for k, (_, f) in enumerate(parts):
            sel = hit & (part == k)
            if not sel.any():
                continue
            q = point[sel]
            g = np.stack([(f(q + np.eye(3)[d] * eps) - f(q - np.eye(3)[d] * eps)) for d in range(3)], -1)
            normal[sel] = g / np.maximum(np.linalg.norm(g, axis=-1, keepdims=True), 1e-6)

        rel = point - C
        lr = rel @ right / R
        fw = rel @ fwd / R
        hu = rel[..., 2] / (R * tall)
        # cut the dome: closed helmets reach the jaw in front, open ones the brow; the nape behind
        dome = hit & (np.array(names)[part] == "dome")
        front = fw > 0
        if self.kind == "closed":
            low = np.where(front, -0.62, -0.42)
        elif self.kind == "hat":
            low = np.where(front, 0.05, -0.25)
        else:
            low = np.where(front, 0.0, -0.4)
        keep = hit & ~(dome & (hu < low))
        # nothing below the neck line on the screen (a line across the neck joint, perpendicular to the head axis)
        axis = (head - neck) / max(1e-6, np.linalg.norm(head - neck))
        below = ((np.stack([gx, gy], -1) - neck) @ axis) < -0.5
        keep &= ~(below & dome)

        colour = np.zeros((H, W, 3))
        tone = np.zeros((H, W))
        hole = np.zeros((H, W), bool)
        # the dome: the sprite stamped upright on the screen over the whole dome as it is seen (Tibia draws a figure's
        # face from the front, not from the ground's high view): its front facing south and east, its back facing
        # north and west; the stamp's middle column through the point the face (or the nape) lands on
        seen_front = way in (1, 2)
        pole_az = az if seen_front else az + math.pi
        pole = C + np.array([math.cos(pole_az), math.sin(pole_az), 0.0]) * R
        px_ = pole[0] - SLANT * pole[2]
        dome_seen = dome & keep
        if dome_seen.any():
            yy, xx = np.nonzero(dome_seen)
            top_y, bottom_y = gy[yy, xx].min() - 0.5, gy[yy, xx].max() + 0.5
            half = max(px_ - gx[yy, xx].min(), gx[yy, xx].max() - px_) + 0.5
        else:
            top_y, bottom_y, half = head[1] - R, head[1] + R, R
        if way in (1, 3):  # in profile the sprite's front spreads over the side of the dome that faces the viewer
            half = half * 1.15
        u = np.clip(((gx - px_) / (2 * half) + 0.5) * self.tex_w, 0, self.tex_w - 1).astype(int)
        v = np.clip(((gy - top_y) / max(1.0, bottom_y - top_y)) * self.tex_h, 0, self.tex_h - 1).astype(int)
        if seen_front:
            tex, has = self.front[v, u], self.front_has[v, u]
        else:
            tex, has = self.back[v, u], self.back_has[v, u]
        tex = tex.copy()
        missing = ~has
        tex[missing] = self.read.main
        opening = seen_front & self.front_open[v, u]
        sel = dome & keep
        colour[sel] = tex[sel]
        if self.kind == "closed":
            hole |= sel & opening
        else:
            # an open helmet: its openings are the face of the body, left showing
            keep &= ~(sel & opening)
        for k, n in enumerate(names):
            s = keep & (part == k)
            if n == "horn":
                colour[s] = self.horns["colour"]
            elif n == "crest":
                colour[s] = self.crest["colour"]
            elif n in ("brim", "cone"):
                colour[s] = tex[s] if n == "brim" else self.read.main
        if self.kind == "hat":
            s = keep & (np.array(names)[part] == "dome")
            colour[s] = self.read.main
        # light: three bands and a glint
        lit = normal @ LIGHT
        spec = normal @ HALF
        band = np.where(lit > 0.88, 1.15, np.where(lit > 0.45, 1.0, 0.72))
        textured = dome & keep
        band = np.where(textured, np.where(band > 1.0, 1.06, np.where(band < 1.0, 0.86, 1.0)), band)
        light = band > 1.0
        out_rgb = np.where(light[..., None], colour + (255 - colour) * (band[..., None] - 1.0), colour * np.minimum(band, 1.0)[..., None])
        glint = (spec > 0.985) & keep & ~hole
        out_rgb[glint] = colour[glint] + (255 - colour[glint]) * 0.55
        out_rgb[hole] = np.array([22.0, 22, 26]) + 10 * (band[hole, None] > 1.0)
        out_rgb = np.clip(out_rgb, 0, 255)

        # into the frame
        layer = np.zeros((64, 64, 4), np.uint8)
        mask = np.zeros((64, 64), bool)
        mask[y0:y1, x0:x1] = keep
        layer[y0:y1, x0:x1, :3] = out_rgb.astype(np.uint8)
        # the near hand in front of the head stays in front
        mask &= ~(base["zones"] == 5)
        # seams: between parts, and where the helmet meets the bare body
        pid = np.full((64, 64), -1)
        pid[y0:y1, x0:x1] = np.where(keep, part, -1)
        seam = np.zeros((64, 64), bool)
        skin = base["alpha"] & ~base["dark"]
        for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            other = np.roll(np.roll(pid, dy, 0), dx, 1)
            om = np.roll(np.roll(mask, dy, 0), dx, 1)
            seam |= mask & om & (other != pid) & (other >= 0) & (pid >= 0) & (other < pid)
            seam |= mask & ~om & np.roll(np.roll(skin, dy, 0), dx, 1)
        layer[..., 3] = mask * 255
        layer[seam, :3] = (layer[seam, :3].astype(float) * 0.5).astype(np.uint8)
        # crumbs out, then Tibia's outline where the helmet meets nothing
        lab, n = ndimage.label(mask, structure=np.ones((3, 3)))
        if n > 1:
            sizes = ndimage.sum(mask, lab, range(1, n + 1))
            crumbs = np.isin(lab, 1 + np.nonzero(sizes <= 2)[0])
            if crumbs.sum() < mask.sum():
                mask &= ~crumbs
                layer[~mask] = 0
        ring = ndimage.binary_dilation(mask, structure=np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]])) & ~mask
        outline = ring & ~skin
        layer[outline] = (0, 0, 0, 255)
        return layer


# ------------------------------------------------------------------ choosing

HELMET_WORDS = ("helmet", "helm", "casque", "galea", "headguard", "visor", "headpiece")
NOT_HELMET = ("crown", "tiara", "circlet", "diadem", "mask", "hood", "cowl", "coif", "headband", "bandana",
              "wreath", "spectacles", "monocle", "goggles", "turban", "cap", "wig")


def choose_helmet(sprites, entry, pal=None, everything=False):
    """a modelled helmet for a head item, or None. Side by side with the stamped helmets of paperdoll_head.py (v3)
    the model wins where the sprite has things sticking out at its sides (horns, wings: they become parts with a
    depth, the far one behind the head) and loses on plain domes, plumes and hats: by default only helmets with
    side protrusions are modelled (everything=True models every helmet and hat)"""
    if entry.get("slot") != "head":
        return None
    name = entry["name"]
    if any(words(name, w) for w in NOT_HELMET):
        return None
    if words(name, "hat", "tricorn"):
        return Helm3D(sprites, entry, pal, kind="hat") if everything else None
    if not any(words(name, w) for w in HELMET_WORDS):
        return None
    helm = Helm3D(sprites, entry, pal)
    if everything or helm.horns is not None:
        return helm
    return None


# ------------------------------------------------------------------ showcase

SHOWCASE = [3351, 3365, 3391, 3367, 3387, 3392, 3400, 3229, 3369, 3390, 5741, 3573]


def showcase(sprites, ids, out_path, items_xml=None):
    from PIL import Image, ImageDraw, ImageFont
    import paperdoll as pd
    from outfit_parts import colourize
    from paperdoll_kit import catalog, make
    body = body_of(sprites)
    entries = {e["id"]: e for e in catalog(sprites, items_xml)}
    frames = [(2, False, 0, False), (1, False, 0, False), (0, False, 0, False), (3, False, 0, False),
              (2, True, 2, False), (1, True, 5, False), (0, True, 1, True), (1, True, 3, True)]
    crop, z = 30, 6
    cw = crop * z
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 16)
    except OSError:
        font = ImageFont.load_default()
    rows = []
    for i in ids:
        e = entries.get(i)
        if e is None:
            continue
        new = choose_helmet(sprites, e, everything=True) or Helm3D(sprites, e)
        old = make(sprites, e)
        rows.append((e, old, new))
    sheet = Image.new("RGB", (cw * (1 + len(frames)), len(rows) * 2 * (cw + 22)), (88, 120, 60))
    d = ImageDraw.Draw(sheet)

    def put(layer, f, x, y):
        b = body.base(f)
        fig = colourize(Image.fromarray(b["picture"]), Image.fromarray(b["mask"]), (78, 69, 58, 76))
        out = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        out.alpha_composite(fig)
        out.alpha_composite(Image.fromarray(layer))
        hx, hy = body.joints[f]["head"]
        cx, cy = int(hx), int(hy) + 4
        im = out.crop((cx - crop // 2, cy - crop // 2, cx + crop // 2, cy + crop // 2)).resize((cw, cw), Image.NEAREST)
        sheet.paste(im, (x, y), im)

    for r, (e, old, new) in enumerate(rows):
        for k, (label, item) in enumerate((("v3", old), ("3D", new))):
            y = (2 * r + k) * (cw + 22)
            d.text((6, y + 2), "%d %s  %s  (%s)" % (e["id"], e["name"], label, getattr(item, "archetype", "")),
                   fill=(255, 235, 150), font=font)
            if k == 0:
                ic = icon(sprites, e["id"])
                ic = ic.resize((ic.width * 5, ic.height * 5), Image.NEAREST)
                sheet.paste(ic, (6, y + 26), ic)
            for c, f in enumerate(frames):
                layer = item.frame(f) if hasattr(item, "frame") else pd.draw_item(body, item, f)
                put(layer, f, cw * (1 + c), y + 22)
    sheet.save(out_path)
    return out_path


def main():
    from tibia_sprites import TibiaSprites
    sprites = TibiaSprites(sys.argv[1], sys.argv[2])
    out = sys.argv[3]
    os.makedirs(out, exist_ok=True)
    ids = [int(x) for x in sys.argv[4].split(",")] if len(sys.argv) > 4 else SHOWCASE
    items_xml = "/home/user/brevesotserv/data/items/items.xml"
    print(showcase(sprites, ids, os.path.join(out, "helm3d.png"), items_xml if os.path.exists(items_xml) else None))


if __name__ == "__main__":
    main()
