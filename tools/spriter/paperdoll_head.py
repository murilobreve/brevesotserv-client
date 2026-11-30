# Paper doll archetypes of the head slot: closed and open helmets, hoods,
# hats, crowns and bands, masks, glasses (see paperdoll_kit.py). choose()
# picks one by the item's name and its sprite.
#
# The archetype gives the shape; the colours are the item's own pixels
# (IconSkin): its sprite is laid over the shape, its front over the face
# facing south and east (its visor where the face is), a back without the
# visor facing north and west, a hat's crown and brim and a crown's band and
# points from the rows of the sprite they stand for, so that the layer shows
# the item's own ornaments, gems, colours and stripes. The body's light is
# added over them (a tone up or down), so the layer is lit as the body is.
#
# On top of the archetype, decorations read from the name (and coloured from
# the icon where it shows them): horns, wings, a plume or crest, a spike, a
# miner's lamp, ear muffs, a hood's drape over the neck. They are strokes
# built on the fitted joints of each frame, like the body, so they follow the
# walk. Tibia draws them big and thin at this size (the Knight's horned addon
# sticks 5 or 6 pixels out of the head with a stroke 1 or 2 pixels wide), so
# they are drawn so too.
#
# Where the icon itself shows what sticks out of its dome (IconParts: horns,
# wings, a crest, a spike, a lamp, eyestalks), those pixels replace the
# strokes: shrunk to the head's size and laid on the drawn helmet in every way
# (Protruding, lay_parts: as in the icon facing south, mirrored facing north,
# facing east and west the near one seen end on, a straight spike only a
# stub), each root on the helmet's or the head's own outline, no part smaller
# than a few pixels or bigger than the head allows. A gryphon's mask gets its
# beak in profile (Beaked). A hat with a wide brim
# is a flat ellipse round the head under its crown (BrimHat), a monocle an
# eyepiece and a chain on one eye (Monocle), and a flat back gets a seam and
# the light across it (back_relief).
#
# Some head items are drawn by modules of their own, picked first (choose): what is worn as a ring round the skull
# (wreaths, a tiara's band, circlets: paperdoll_head_ring), a miner's helmet with its lamp on the brow
# (paperdoll_head_miner), spectacles on the body's own eyes (paperdoll_head_glasses), and a pointed hat whose icon
# shows it lying stood up as a cone (paperdoll_head_cone).
import math

import numpy as np
from scipy import ndimage

from body_puppet import HEAD, TORSO
from paperdoll import Item, joint
from paperdoll_kit import Generic, IconTexture, icon, ramp_of, shade_like, words
from outfit_parts import luma

# the items drawn by hand in paperdoll.py that this module draws itself (paperdoll_kit.make): the steel helmet and
# the leather helmet read as their sprites here; the demon helmet keeps its hand-made dome and T, its fins are its
# icon's crest laid on it in every way (hand_made_with_parts)
TAKES_HAND_MADE = {3351, 3355, 3387}

SLIT = np.array([[14, 14, 16], [22, 22, 26], [30, 30, 34], [38, 38, 44], [46, 46, 52], [54, 54, 60]], float)
BONE = np.array([[92, 80, 60], [130, 116, 90], [168, 154, 124], [200, 188, 158], [226, 216, 190], [246, 240, 222]], float)
DARK_HORN = np.array([[28, 16, 14], [48, 26, 22], [72, 38, 30], [100, 54, 40], [130, 74, 54], [160, 98, 70]], float)
RED_PLUME = np.array([[70, 12, 12], [110, 20, 18], [150, 30, 26], [188, 46, 38], [216, 72, 58], [236, 110, 92]], float)
LAMP = np.array([[120, 60, 10], [170, 96, 16], [210, 140, 30], [240, 186, 60], [252, 222, 110], [255, 246, 180]], float)

DARK = 72  # a pixel whose brightest channel is under this is a line or an opening (a saturated red is not)


def value(rgb):
    return np.asarray(rgb, float).max(-1)


HORN_WORDS = ("viking", "horn", "horned", "devil", "bull", "antler", "ram", "krimhorn", "ragnir", "minotaur",
              "dreadfire", "maliceforged", "hellstalker", "fiend", "satyr", "goat")
WING_WORDS = ("wing", "winged", "eagle", "gryphon", "griffin", "angel", "valkyrie", "batwing", "harpy")
PLUME_WORDS = ("plume", "feather", "crest", "crested", "warrior", "legion", "crusader", "soldier", "roman", "galea",
               "spangenhelm", "amazon", "royal", "zaoan", "ancients", "centurion", "gladiator", "headdress",
               "gamsbart", "lion")
SPIKE_WORDS = ("spike", "spiked", "iron helmet", "horseman", "dark helmet", "strange", "skullguard", "eldritch",
               "spiritthorn", "thorn", "alicorn")


def head_axes(joints):
    head, neck = joint(joints, "head"), joint(joints, "neck")
    up = (head - neck) / max(1e-6, np.linalg.norm(head - neck))
    return head, up, np.array([-up[1], up[0]])


def icon_side_ramp(sprites, item):
    """the colours of what sticks out at the icon's sides (horns, wings): a ramp, or None"""
    picture = np.array(icon(sprites, item)).astype(np.float32)
    alpha = picture[..., 3] > 0
    if alpha.sum() < 20:
        return None
    ys, xs = np.nonzero(alpha)
    cx, w = (xs.min() + xs.max()) / 2, xs.max() - xs.min() + 1
    y0, h = ys.min(), ys.max() - ys.min() + 1
    yy, xx = np.mgrid[0:alpha.shape[0], 0:alpha.shape[1]]
    side = alpha & (np.abs(xx - cx) > w * 0.36) & (yy < y0 + h * 0.75)
    pixels = picture[side][:, :3]
    pixels = pixels[luma(pixels) > 45]
    if len(pixels) < 8:
        return None
    return ramp_of(pixels)


class Decorated:
    """decorations of a headgear, chosen by its name: horns, wings, plume, spike, lamp, ear muffs, drape"""
    drape = False

    def features(self):
        name = self.name
        found = set()
        if words(name, *HORN_WORDS):
            found.add("horns_up" if words(name, "devil", "dreadfire", "maliceforged", "hellstalker", "fiend",
                                          "satyr", "goat") else "horns")
        if words(name, "alicorn", "unicorn"):
            found.discard("horns")
            found.add("unihorn")
        if words(name, *WING_WORDS):
            found.add("wings")
        if words(name, *PLUME_WORDS):
            found.add("plume")
        if words(name, *SPIKE_WORDS) and "unihorn" not in found:
            found.add("spike")
        if words(name, "mining", "miner"):
            found.add("lamp")
        if words(name, "earmuff", "earmuffs"):
            found.add("muffs")
        if words(name, "jester"):
            found.add("jester")
        return found

    def decor_colours(self, sprites):
        side = icon_side_ramp(sprites, self.item_id)
        if "horns_up" in self.feats:
            horn = side if side is not None and luma(side).mean() < 120 else DARK_HORN
        else:
            horn = side if side is not None else BONE
        wing = side if side is not None else np.clip(self.pal["main"] * 1.15, 0, 255)
        plume = self.pal["accent"] if self.pal["accent"] is not None else RED_PLUME
        return {"horn": horn, "wing": wing, "plume": plume, "lamp": LAMP, "jest": self.accent("main", 1.0)}

    def decor(self, joints, radii, way):
        head, up, side = head_axes(joints)
        a, b = radii["head_a"], radii["head_b"]
        out = []

        def place(sign):
            """after which body shape a decoration on this side goes: the side away from the viewer behind the
            head (profile), the other over it"""
            toward = side * sign
            if way in (1, 3) and toward @ np.array([1.0, 1.0]) < 0:
                return "torso"
            return "head"

        for k, sign in enumerate((1.0, -1.0)):
            s = side * sign
            if "horns" in self.feats:
                root = head + s * (b * 0.85) + up * (a * 0.15)
                mid = root + s * 3.2 + up * 0.9
                tip = mid + up * 3.4 + s * 0.4
                out.append((place(sign), ("horn%da" % k, HEAD, "stroke", (root, mid, 1.45, 1.05))))
                out.append((place(sign), ("horn%db" % k, HEAD, "stroke", (mid, tip, 1.05, 0.35))))
            if "horns_up" in self.feats:
                root = head + s * (b * 0.6) + up * (a * 0.5)
                mid = root + s * 2.4 + up * 2.6
                tip = mid + up * 2.8 - s * 0.9
                out.append((place(sign), ("horn%da" % k, HEAD, "stroke", (root, mid, 1.35, 0.95))))
                out.append((place(sign), ("horn%db" % k, HEAD, "stroke", (mid, tip, 0.95, 0.3))))
            if "jester" in self.feats:
                root = head + s * (b * 0.35) + up * (a * 0.7)
                mid = root + s * 3.2 + up * 2.0
                tip = mid + s * 1.6 - up * 1.8
                out.append((place(sign), ("jest%da" % k, HEAD, "stroke", (root, mid, 2.0, 1.2))))
                out.append((place(sign), ("jest%da" % (k + 2), HEAD, "stroke", (mid, tip, 1.2, 0.8))))
                out.append((place(sign), ("jest%db" % k, HEAD, "stroke", (tip, tip, 1.1, 1.1))))
            if "wings" in self.feats:
                root = head + s * (b * 0.75) + up * (a * 0.15)
                for j, (out_k, up_k, length) in enumerate(((1.0, 0.35, 5.2), (0.7, 0.75, 6.0), (0.3, 1.0, 5.0))):
                    direction = s * out_k + up * up_k
                    direction = direction / np.linalg.norm(direction)
                    out.append((place(sign), ("wing%d%d" % (k, j), HEAD, "stroke",
                                              (root, root + direction * length, 1.5, 0.5))))
            if "muffs" in self.feats:
                centre = head + s * (b + 0.2) - up * (a * 0.1)
                out.append((place(sign), ("muff%d" % k, HEAD, "stroke", (centre, centre, 1.9, 1.9))))
        if "plume" in self.feats:
            root = head + up * (a * 0.7)
            tip = root + up * 2.9 - side * 0.8
            out.append(("head", ("plume0", HEAD, "stroke", (root, tip, 1.5, 0.7))))
        if "spike" in self.feats:
            root = head + up * (a * 0.75)
            out.append(("head", ("spike0", HEAD, "stroke", (root, root + up * 3.0, 1.0, 0.3))))
        if "unihorn" in self.feats:
            root = head + up * (a * 0.55) + side * 0.6
            out.append(("head", ("horn9b", HEAD, "stroke", (root, root + up * 3.6 + side * 1.4, 1.1, 0.3))))
        if "lamp" in self.feats:
            centre = head + up * (a + 0.6)
            out.append(("head", ("lamp0", HEAD, "stroke", (centre, centre, 1.6, 1.6))))
        if self.drape:
            neck = joint(joints, "neck")
            out.append(("torso", ("drape", TORSO, "stroke", (head - up * (a * 0.2), neck, b * 0.85, b * 0.7))))
        return out

    def decor_paint(self, name, px):
        """the paint of a decoration, or None if `name` is none"""
        t = px["t"]
        if name.startswith("horn"):
            ring = (np.floor(t * px["length"] * 1.2) % 2 == 0) if name.endswith("a") else np.zeros_like(t, bool)
            return "horn", 0.6 - 0.8 * ring + 0.6 * (name.endswith("b") * (t > 0.6))
        if name.startswith("wing"):
            return "wing", 0.8 - 0.9 * t
        if name.startswith("plume"):
            return "plume", 0.5 - 0.6 * (np.floor(t * px["length"]) % 2 == 1)
        if name.startswith("spike"):
            return "main", 1.0 - 0.8 * t
        if name.startswith("lamp"):
            return "lamp", 1.0 * (px["edge"] < 0.5)
        if name.startswith("muff"):
            return "main", 0.5 * (px["edge"] < 0.5)
        if name.startswith("jest"):
            tip = name.endswith("b")
            return ("jest" if tip else "main"), (0.8 if tip else 0.0) + np.zeros_like(t)
        if name == "drape":
            return "main", -0.6 + np.zeros_like(t)
        return None


# where the face is on the head's shell, in its own (s, t): s across (-1 to 1, toward the screen's upper right),
# t along it (0 the chin, 1 the top), measured on the fitted Citizen (the mean over his standing and walking
# frames; facing north and west the face does not show)
FACE = {2: (-0.24, 0.27), 1: (0.32, 0.30)}
TONES = (0.55, 0.72, 0.86, 1.0, 1.15, 1.3)  # a colour of the sprite between darker and lighter steps
LIGHT = 0.42  # how many tones up or down the body's light moves a colour of the sprite


class IconSkin:
    """an item's sprite made ready to colour a headgear: the sprite without its outline (IconTexture), its core
    (the box of the dome or the hat, without the horns, wings and plumes that stick out of it), the place of its
    visor (its dark opening), a back (the visor filled with the colours around it), the extent of every row, the
    colours of what sticks out at the sides and on top along their length, and every colour of it as a ramp"""

    def __init__(self, sprites, item):
        tex = IconTexture.of(sprites, item)
        self.tex = tex
        alpha, rgb = tex.alpha, tex.rgb
        h, w = alpha.shape
        self.h, self.w = h, w
        # the core: what is left of the sprite once its thin parts (horns, wings, plumes, points) are opened away
        r = max(1, int(round(min(w, h) * 0.12)))
        yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
        disk = xx * xx + yy * yy <= r * r + 0.5
        thick = ndimage.binary_opening(alpha, structure=disk)
        if thick.sum() < 0.35 * alpha.sum():
            thick = alpha
        labels, count = ndimage.label(thick)
        if count > 1:
            sizes = ndimage.sum(np.ones_like(labels), labels, range(1, count + 1))
            thick = labels == (int(np.argmax(sizes)) + 1)
        ys, xs = np.nonzero(thick)
        self.cx0, self.cx1 = int(xs.min()), int(xs.max()) + 1
        self.cy0, self.cy1 = int(ys.min()), int(ys.max()) + 1
        self.thick = thick
        # rows: the extent of the item on each row (its leftmost and rightmost pixel)
        self.row_x0 = np.zeros(h, int)
        self.row_x1 = np.full(h, w, int)
        for y in range(h):
            xs = np.nonzero(alpha[y])[0]
            if len(xs):
                self.row_x0[y], self.row_x1[y] = xs.min(), xs.max() + 1
        # the visor: dark pixels inside the core, away from its edge
        lum = value(rgb)
        inner = ndimage.binary_erosion(alpha, iterations=1)
        core = np.zeros_like(alpha)
        core[self.cy0:self.cy1, self.cx0:self.cx1] = True
        dark = inner & core & (lum < DARK)
        self.visor = bool(dark.sum() >= 3)
        if self.visor:
            ys, xs = np.nonzero(dark)
            self.uf = (xs.mean() + 0.5 - self.cx0) / max(1, self.cx1 - self.cx0)
            self.vf = (ys.mean() + 0.5 - self.cy0) / max(1, self.cy1 - self.cy0)
        else:
            self.uf, self.vf = 0.5, 0.62
        self.uf, self.vf = float(np.clip(self.uf, 0.3, 0.7)), float(np.clip(self.vf, 0.4, 0.8))
        # the back: the dark inside filled with the colours around it
        keep = alpha & ~(inner & (lum < DARK))
        if keep.any():
            _, (iy, ix) = ndimage.distance_transform_edt(~keep, return_indices=True)
            self.back_rgb = tex.rgb[iy, ix]
        else:
            self.back_rgb = tex.filled
        # what sticks out of the core: on its right, on its left, above it
        self.strips, self.shapes = {}, {}
        out_of_core = alpha & ~ndimage.binary_dilation(thick)
        yy, xx = np.mgrid[0:h, 0:w]
        mid_x = (self.cx0 + self.cx1) / 2
        for key, mask, dist in (("right", out_of_core & (xx >= mid_x) & (yy >= self.cy0 - 1), xx - self.cx1),
                                ("left", out_of_core & (xx < mid_x) & (yy >= self.cy0 - 1), self.cx0 - 1 - xx),
                                ("top", out_of_core & (yy < self.cy0), self.cy0 - 1 - yy)):
            if mask.sum() < 4:
                continue
            d = np.maximum(dist[mask].astype(float), 0) + np.maximum(self.cy0 - yy[mask], 0) * (key != "top")
            d = d / max(1.0, d.max())
            colours = rgb[mask]
            strip = []
            for k in range(6):
                pick = (d >= k / 6 - 1e-6) & (d <= (k + 1) / 6 + 1e-6)
                if not pick.any():
                    strip.append(strip[-1] if strip else colours[np.argsort(luma(colours))[len(colours) // 2]])
                    continue
                c = colours[pick]
                strip.append(c[np.argsort(luma(c))[(len(c) * 2) // 3]])
            self.strips[key] = np.array(strip)
            # its shape: from where it leaves the core, which way it goes and how far (in core widths)
            ys, xs = np.nonzero(mask)
            if key == "top":
                base_x, base_y = (self.cx0 + self.cx1) / 2, self.cy0
            else:
                edge_x = self.cx1 if key == "right" else self.cx0
                near = np.argsort(np.abs(xs - edge_x))[:max(2, len(xs) // 4)]
                base_x, base_y = edge_x, ys[near].mean()
            far = np.argmax((xs - base_x) ** 2 + (ys - base_y) ** 2)
            vx, vy = xs[far] - base_x, ys[far] - base_y
            size = max(1.0, float(self.cx1 - self.cx0))
            self.shapes[key] = {"out": abs(vx) / size, "up": -vy / size, "count": int(mask.sum()),
                                "at": (base_y - self.cy0) / max(1.0, self.cy1 - self.cy0),
                                "offset": (base_x - (self.cx0 + self.cx1) / 2) / size}
        # the sprite seen from the size of a head: each colour the mean of its neighbours of about its brightness
        # (the noise of a 24 pixel sprite on 12 pixels goes, its dark lines and openings stay)
        smooth = smoothed(tex.filled, alpha)
        back_smooth = smoothed(self.back_rgb, alpha)
        # a few colours only (as a Tibia sprite at this size has): the sprite's colours in at most PALETTE groups
        found = np.concatenate([smooth[alpha], back_smooth[alpha]])
        self.colours = palette_of(found, PALETTE)
        # then the sprite in blocks as big as a pixel of the head (the core is laid over some HEAD_PIXELS pixels):
        # each block the colour most of its pixels have, so that the layer shows areas, not specks
        block = max(1.0, (self.cx1 - self.cx0) / HEAD_PIXELS)
        self.block = block
        self.smooth = blocky(smooth, alpha, self.colours, block, (self.cx0, self.cy0))
        self.back_smooth = blocky(back_smooth, alpha, self.colours, block, (self.cx0, self.cy0))
        for key in list(self.strips):
            self.strips[key] = self.colours[nearest(self.strips[key], self.colours)]
        self.ramps = {"c%d" % i: shade_like(np.repeat(c[None], len(TONES), 0), np.array(TONES))
                      for i, c in enumerate(self.colours)}

    def names(self, rgb):
        """the ramp of each colour: the sprite's colour nearest to it"""
        return np.array(["c%d" % i for i in nearest(rgb, self.colours)])

    def at(self, u, v, back=False):
        """the colour at (u, v) of the core (0 to 1 each way; outside it, the sprite's edge)"""
        x = np.clip((self.cx0 + np.asarray(u) * (self.cx1 - self.cx0)).astype(int), 0, self.w - 1)
        y = np.clip((self.cy0 + np.asarray(v) * (self.cy1 - self.cy0)).astype(int), 0, self.h - 1)
        source = self.back_smooth if back else self.smooth
        return source[y, x], self.tex.alpha[y, x]

    def row(self, s, v):
        """the colour at s (-1 to 1 across the item's row v, 0 top to 1 bottom of the whole sprite)"""
        y = np.clip((np.asarray(v) * self.h).astype(int), 0, self.h - 1)
        x0, x1 = self.row_x0[y], self.row_x1[y]
        x = np.clip((x0 + (np.asarray(s) + 1) / 2 * (x1 - x0)).astype(int), 0, self.w - 1)
        return self.smooth[y, x]

    def strip(self, key, t):
        if key not in self.strips:
            return None
        strip = self.strips[key]
        i = np.clip((np.asarray(t) * len(strip)).astype(int), 0, len(strip) - 1)
        return strip[i]

    def head(self, s, t, way):
        """the colour of a point of the head's shell: the sprite's front over the face facing south and east (its
        visor centred on the face), its back facing north and west"""
        if way in FACE:
            sf, tf = FACE[way]
            u = self.uf + (s - sf) * (0.5 if way == 2 else 0.42)
            v = self.vf + (tf - t) * (self.vf / (1 - tf))
            return self.at(u, v)
        # from behind: the sprite's sides (the front's ornaments do not show), split down the middle
        side = s * (1 if way == 0 else -1)
        u = 0.5 + np.sign(side) * (0.18 + 0.32 * np.abs(side))
        v = (1 - t) * 1.05
        return self.at(u, v, back=True)


def stamp_at(skin, dx, dy, way, filled=False):
    """the sprite laid upright on the screen, one block of it a pixel: the colour at (dx, dy) screen pixels from
    the face's centre (facing south or east: the front, its visor there) or from the head's centre (facing north or
    west: the back). Facing east the front is narrower (seen half from the side)"""
    dx, dy = np.asarray(dx, float), np.asarray(dy, float)
    block = skin.block
    if way in FACE:
        ref_x = skin.cx0 + skin.uf * (skin.cx1 - skin.cx0)
        ref_y = skin.cy0 + skin.vf * (skin.cy1 - skin.cy0)
        squash = 1.0 if way == 2 else 1.45
        source = skin.back_smooth if filled else skin.smooth
    else:
        ref_x = (skin.cx0 + skin.cx1) / 2.0
        ref_y = skin.cy0 + 0.42 * (skin.cy1 - skin.cy0)
        squash = 1.0
        dx = dx * (1 if way == 0 else -1)
        source = skin.back_smooth
    x = ref_x + (dx * squash) * block
    y = ref_y + dy * block
    # the middle of the block it falls in: one colour a pixel, the blocks' grid kept
    x = skin.cx0 + (np.floor((x - skin.cx0) / block) + 0.5) * block
    y = skin.cy0 + (np.floor((y - skin.cy0) / block) + 0.5) * block
    xi = np.clip(x.astype(int), 0, skin.w - 1)
    yi = np.clip(y.astype(int), 0, skin.h - 1)
    return source[yi, xi], skin.tex.alpha[yi, xi]


def stamp_any(skin, dx, dy, anchor, block, source, flip=False, squash=1.0):
    """the sprite laid upright: the colour and whether the item is there at (dx, dy) screen pixels from the screen
    point standing for `anchor` (x, y in the sprite's pixels), `block` sprite pixels a screen pixel"""
    dx, dy = np.asarray(dx, float), np.asarray(dy, float)
    if flip:
        dx = -dx
    x = anchor[0] + (dx * squash + 0.5) * block
    y = anchor[1] + (dy + 0.5) * block
    xi = np.floor(x).astype(int)
    yi = np.floor(y).astype(int)
    inside = (xi >= 0) & (xi < skin.w) & (yi >= 0) & (yi < skin.h)
    xc, yc = np.clip(xi, 0, skin.w - 1), np.clip(yi, 0, skin.h - 1)
    return source[yc, xc], skin.tex.alpha[yc, xc] & inside


def smoothed(rgb, alpha, dark=DARK, spread=55.0):
    """each pixel the mean of its 3 x 3 neighbours on the item whose brightness is within `spread` of its own;
    dark pixels (lines, openings) are kept as they are"""
    rgb = np.asarray(rgb, float)
    lum = value(rgb)
    total = np.zeros_like(rgb)
    weight = np.zeros(lum.shape)
    h, w = lum.shape
    padded = np.pad(rgb, ((1, 1), (1, 1), (0, 0)), mode="edge")
    plum = np.pad(lum, 1, mode="edge")
    palpha = np.pad(alpha, 1)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            nb = padded[1 + dy:1 + dy + h, 1 + dx:1 + dx + w]
            nl = plum[1 + dy:1 + dy + h, 1 + dx:1 + dx + w]
            na = palpha[1 + dy:1 + dy + h, 1 + dx:1 + dx + w]
            ok = (na | ((dy == 0) & (dx == 0))) & (np.abs(nl - lum) < spread) & (nl >= dark)
            total += nb * ok[..., None]
            weight += ok
    out = np.where(weight[..., None] > 0, total / np.maximum(weight, 1)[..., None], rgb)
    return np.where((lum < dark)[..., None], rgb, out)


PALETTE = 6  # colours of a headgear's sprite kept
HEAD_PIXELS = 12.0  # pixels across a head on the body: the sprite's core is shrunk to about that


def nearest(rgb, colours):
    rgb = np.asarray(rgb, float).reshape(-1, 3)
    return np.argmin(((rgb[:, None, :] - colours[None]) ** 2).sum(-1), 1)


def palette_of(pixels, k):
    """at most k colours standing for the pixels: their dark lines kept as a colour of their own, the rest in
    groups (k-means), groups closer than a few steps merged"""
    pixels = np.asarray(pixels, float)
    lum = value(pixels)
    dark = pixels[lum < DARK]
    light = pixels[lum >= DARK]
    centres = []
    if len(dark) >= max(3, 0.03 * len(pixels)):
        centres.append(dark.mean(0))
    rest = k - len(centres)
    if len(light):
        uniq = np.unique(np.round(light / 4) * 4, axis=0)
        groups = kmeans(light, min(rest, len(uniq)))
        # weight: drop groups almost no pixel falls in
        labels = nearest(light, groups)
        counts = np.bincount(labels, minlength=len(groups))
        groups = groups[counts >= max(2, 0.02 * len(light))]
        centres.extend(list(groups))
    centres = np.array(centres) if centres else pixels[:1]
    merged = []
    for c in centres[np.argsort(luma(centres))]:
        if merged and np.linalg.norm(merged[-1] - c) < 22:
            merged[-1] = (merged[-1] + c) / 2
        else:
            merged.append(c)
    return np.array(merged)


def blocky(rgb, alpha, colours, block, origin):
    """the sprite in blocks of `block` pixels (from `origin`), each the colour of the sprite most of its item
    pixels are nearest to (a dark line weighs a little more, so that visors and seams stay)"""
    h, w = alpha.shape
    idx = nearest(rgb.reshape(-1, 3), colours).reshape(h, w)
    dark = value(colours) < DARK
    ox, oy = origin
    bx = np.floor((np.arange(w) - ox) / block).astype(int)
    by = np.floor((np.arange(h) - oy) / block).astype(int)
    bx -= bx.min()
    by -= by.min()
    out = colours[idx].copy()
    k = len(colours)
    votes = np.zeros((by.max() + 1, bx.max() + 1, k))
    # rare colours (an ornament's line, a gem) weigh more than the sprite's ground: thin lines win their blocks
    counts = np.bincount(idx[alpha], minlength=k).astype(float)
    share = counts / max(1.0, counts.sum())
    weights = np.clip((share.max() / np.maximum(share, 1e-3)) ** 0.4, 1.0, 2.2)
    weights = np.where(dark, np.maximum(weights, 1.4), weights)
    for y in range(h):
        for x in range(w):
            if alpha[y, x]:
                votes[by[y], bx[x], idx[y, x]] += weights[idx[y, x]]
    best = np.argmax(votes, -1)
    has = votes.sum(-1) > 0
    best = despeckled(best, has)
    for y in range(h):
        for x in range(w):
            if has[by[y], bx[x]]:
                out[y, x] = colours[best[by[y], bx[x]]]
    return out


def despeckled(grid, has, rounds=2):
    """blocks of a colour none of their four neighbours has, among neighbours that mostly agree, take the
    neighbours' colour: specks go, lines (which have neighbours of their colour along them) stay"""
    grid = grid.copy()
    h, w = grid.shape
    for _ in range(rounds):
        changed = False
        new = grid.copy()
        for y in range(h):
            for x in range(w):
                if not has[y, x]:
                    continue
                around = [grid[y + dy, x + dx] for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1))
                          if 0 <= y + dy < h and 0 <= x + dx < w and has[y + dy, x + dx]]
                if len(around) < 3 or grid[y, x] in around:
                    continue
                values, counts = np.unique(around, return_counts=True)
                if counts.max() >= len(around) - 1:
                    new[y, x] = values[np.argmax(counts)]
                    changed = True
        grid = new
        if not changed:
            break
    return grid


def kmeans(points, k, rounds=10):
    points = np.asarray(points, float)
    order = np.argsort(luma(points))
    centres = points[order[np.linspace(0, len(points) - 1, k).astype(int)]].copy()
    for _ in range(rounds):
        labels = np.argmin(((points[:, None] - centres[None]) ** 2).sum(-1), 1)
        for j in range(k):
            if (labels == j).any():
                centres[j] = points[labels == j].mean(0)
    return centres


class Base(Decorated, Generic, Item):
    """a headgear in its sprite's own colours: the archetype's shapes (shells, extras, keep) coloured by IconSkin"""
    slot = "head"
    shells = {"head": (0.5, 0, 1)}
    open_face = True

    auto = True  # what sticks out of the sprite is drawn even when the name does not say what it is

    def __init__(self, sprites, entry, pal):
        self.name = entry["name"]
        self.item_id = entry["id"]
        self.skin = IconSkin(sprites, entry["id"])
        self.feats = self.features()
        Generic.__init__(self, sprites, entry, pal)
        self.contrast = LIGHT
        self.shine = 0.6 if pal["material"] == "metal" else 0.0

    def colours(self, sprites):
        out = self.decor_colours(sprites)
        out["main"] = self.pal["main"]
        out.update(self.skin.ramps)
        return out

    def extras(self, joints, radii, way):
        # draw_item asks for the extras first: the frame's joints are kept for the paint of its pixels
        self._frame = (joints, radii, way)
        found = self.own_extras(joints, radii, way) + self.decor(joints, radii, way) + self.auto_extras(joints, radii, way)
        self._geo = {element[0]: (element[2], element[3]) for _, element in found}
        return found

    def head_screen(self, s, t, thickness=None):
        """the screen position of points (s, t) of the head's shell in the current frame"""
        joints, radii, way = self._frame
        head, up, side = head_axes(joints)
        if thickness is None:
            thickness = self.shells.get("head", (0.5, 0, 1))[0]
        ra, rb = radii["head_a"] + thickness, radii["head_b"] + thickness
        u = 2 * np.asarray(t, float) - 1
        v = np.asarray(s, float)
        angle = math.atan2(up[1], up[0])
        ca, sa = math.cos(angle), math.sin(angle)
        x = head[0] + u * ra * ca - v * rb * sa
        y = head[1] + u * ra * sa + v * rb * ca
        return x, y

    def stamped(self, s, t, way):
        """the sprite's colours at these points of the head, laid upright on the screen (stamp_at)"""
        x, y = self.head_screen(s, t)
        if way in FACE:
            fx, fy = self.head_screen(np.array([FACE[way][0]]), np.array([FACE[way][1]]))
        else:
            fx, fy = self.head_screen(np.array([0.0]), np.array([0.5]))
        return stamp_at(self.skin, np.floor(x) - np.floor(fx[0]), np.floor(y) - np.floor(fy[0]), way,
                        filled=getattr(self, "opening", False))

    def shape_screen(self, name, px):
        """the screen position of the pixels of a shape of this frame (the head's shell or an extra of its own)"""
        if name == "head":
            return self.head_screen(px["s"], px["t"])
        kind, data = self._geo[name]
        t, s = np.asarray(px["t"], float), np.asarray(px["s"], float)
        if kind == "ellipse":
            c, ra, rb, angle = data
            ca, sa = math.cos(angle), math.sin(angle)
            u = 2 * t - 1
            return c[0] + u * ra * ca - s * rb * sa, c[1] + u * ra * sa + s * rb * ca
        a, b, ra, rb = np.array(data[0], float), np.array(data[1], float), data[2], data[3]
        ab = b - a
        unit = ab / max(1e-6, np.linalg.norm(ab))
        r = ra + (rb - ra) * t
        return a[0] + ab[0] * t - s * r * unit[1], a[1] + ab[1] * t + s * r * unit[0]

    def own_extras(self, joints, radii, way):
        return []

    def auto_extras(self, joints, radii, way):
        """what sticks out of the sprite's core and no named decoration stands for: a stroke the way it goes, as
        long as it is (in head widths), on each side and on top"""
        if not self.auto:
            return []
        named_side = self.feats & {"horns", "horns_up", "wings", "jester", "muffs"}
        named_top = self.feats & {"plume", "spike", "unihorn", "lamp", "horns_up"}
        head, up, side = head_axes(joints)
        a, b = radii["head_a"], radii["head_b"]
        width = 2 * b
        out = []
        for key, sign in (("right", 1.0), ("left", -1.0)):
            shape = self.skin.shapes.get(key)
            if named_side or shape is None or shape["count"] < 8:
                continue
            if shape["up"] < 0 and shape["at"] > 0.7:
                continue  # what hangs from the core's foot (a strap, a cheek guard) is no horn: no stroke out
            s = side * sign
            length = float(np.clip(np.hypot(shape["out"], shape["up"]) * width, 2.0, 7.0))
            direction = s * max(shape["out"], 0.1) + up * shape["up"]
            direction = direction / max(1e-6, np.linalg.norm(direction))
            root = head + s * (b * 0.85) + up * (a * float(np.clip(0.55 - shape["at"], -0.4, 0.6)))
            place = "torso" if way in (1, 3) and s @ np.array([1.0, 1.0]) < 0 else "head"
            thick = 1.6 if shape["count"] > 30 else 1.2
            out.append((place, ("auto%s" % key[0], HEAD, "stroke", (root, root + direction * length, thick, 0.45))))
        shape = self.skin.shapes.get("top")
        if not named_top and shape is not None and shape["count"] >= 8:
            length = float(np.clip(shape["up"] * width, 1.5, 6.0))
            root = head + up * (a * 0.7) + side * (b * shape["offset"] * 2)
            out.append(("head", ("autot", HEAD, "stroke", (root, root + up * length, 1.4 if shape["count"] > 20 else 1.0, 0.45))))
        return out

    @staticmethod
    def across(s, way):
        """s across the head made relative to its front: 0 the middle of the face facing south or east (the
        sprite's middle goes there), mirrored seen from behind"""
        s = np.asarray(s, float)
        if way in FACE:
            return np.clip((s - FACE[way][0]) * (1.0 if way == 2 else 0.8), -1, 1)
        return -s if way == 3 else s

    def coloured(self, rgb, extra=0.0):
        """ramp names and shifts that give these colours of the sprite, lit by the body"""
        names = self.skin.names(rgb)
        return names, 0.5 + np.zeros(len(names)) + extra

    def decor_from_icon(self, name, px):
        """a decoration in the colours of what sticks out of the sprite there, or None"""
        t = px["t"]
        if name.startswith(("horn", "wing", "jest", "muff")):
            k = name[4] if name.startswith(("horn", "wing", "jest", "muff")) and len(name) > 4 else "0"
            key = "right" if k in "02" else "left"
            if self.skin.strip(key, t) is None:
                key = "left" if key == "right" else "right"
            # a horn is drawn in two strokes, its root (a) and its tip (b)
            along = t * 0.5 + (0.5 if name.endswith("b") else 0.0) if name.startswith(("horn", "jest")) else t
            rgb = self.skin.strip(key, along)
            if rgb is None:
                return None
            return self.coloured(rgb, 0.3 * (1 - t))
        if name.startswith("auto"):
            key = {"r": "right", "l": "left", "t": "top"}[name[4]]
            rgb = self.skin.strip(key, t)
            return self.coloured(rgb, 0.3 * (1 - t))
        if name.startswith(("plume", "spike", "lamp")):
            rgb = self.skin.strip("top", 1 - t)
            if rgb is None:
                return None
            return self.coloured(rgb, 0.4 * (1 - t))
        return None

    def paint(self, name, px):
        if name == "drape":
            return self.skin_paint(name, px)
        decor = self.decor_from_icon(name, px)
        if decor is not None:
            return decor
        decor = self.decor_paint(name, px)
        if decor is not None:
            return decor
        return self.skin_paint(name, px)

    def skin_paint(self, name, px):
        if name == "drape":
            rgb = self.skin.row(px["s"], 0.8 + 0.18 * px["t"])
            return self.coloured(rgb, -0.4)
        rgb, _ = self.stamped(px["s"], px["t"], px["way"])
        return self.coloured(rgb)


class ClosedHelmet(Base):
    """a helmet over the whole head and the face: the sprite's visor where the face is"""
    archetype = "closed helmet"
    open_face = False
    shells = {"head": (0.5, 0, 1)}


class OpenHelmet(Base):
    """a helmet that leaves the face open"""
    archetype = "open helmet"
    shells = {"head": (0.5, 0, 1)}


class Hood(Base):
    """a hood, a cowl, a coif: the head covered but the face, the cloth falling over the neck"""
    archetype = "hood"
    drape = True
    opening = True  # the sprite's dark middle is the opening for the face: the front is filled around it
    shells = {"head": (0.6, 0, 1)}


class Stamp(Base):
    """a headgear drawn as its own sprite laid upright over the head (a hat, a cap, a crown): `anchor_row` of the
    sprite (a fraction of its height: its brim, its band, its lowest row) at the brow, centred on the head, the
    sprite `extra` pixels wider than the head; only where the sprite has pixels. Seen from behind it is mirrored,
    from the side a little narrower. One shape, so no seams inside it"""
    auto = False
    shells = {}
    anchor_at = 0.32  # where the anchor row sits: head_a times this above the head's centre
    extra = 2.0

    def anchor_row(self):
        return 1.0

    def width_of(self, radii):
        return 2 * radii["head_b"] + self.extra

    def decor(self, joints, radii, way):
        return []  # what the sprite has (feathers, lobes, muffs, points) comes with it

    def layout(self, radii):
        """sprite pixels a screen pixel, the anchor in the sprite's pixels"""
        skin = self.skin
        x0, x1 = skin.row_x0.min(), skin.row_x1.max()
        block = max(1.0, (x1 - x0) / self.width_of(radii))
        return block, ((x0 + x1) / 2.0, min(self.anchor_row() * skin.h, skin.h - 0.5))

    def own_extras(self, joints, radii, way):
        head, up, side = head_axes(joints)
        a = radii["head_a"]
        angle = math.atan2(up[1], up[0])
        self._brow = head + up * (a * self.anchor_at)
        block, anchor = self.layout(radii)
        above = anchor[1] / block + 1.0
        below = (self.skin.h - anchor[1]) / block + 1.0
        half_w = (self.skin.row_x1.max() - self.skin.row_x0.min()) / block / 2.0 + 1.5
        # room for the sprite: a disc as tall and as wide as it is laid
        centre = self._brow + up * ((above - below) / 2.0)
        return [("head", ("stamp", HEAD, "ellipse", (centre, (above + below) / 2.0 + 1.0, half_w, angle)))]

    def _stamp(self, name, px):
        joints, radii, way = self._frame
        x, y = self.shape_screen(name, px)
        block, anchor = self.layout(radii)
        squash = 1.2 if way in (1, 3) else 1.0
        return stamp_any(self.skin, np.floor(x) - np.floor(self._brow[0]), np.floor(y) - np.floor(self._brow[1]),
                         anchor, block, self.skin.smooth, flip=way in (0, 3), squash=squash)

    def keep(self, name, px):
        if name != "stamp":
            return None
        _, on = self._stamp(name, px)
        return on

    def paint(self, name, px):
        if name == "stamp":
            rgb, _ = self._stamp(name, px)
            return self.coloured(rgb, 0.2)
        return Base.paint(self, name, px)

    def covers(self, name, t):
        return np.zeros_like(t, dtype=bool)


class Cap(Stamp):
    """a cap, a bandana, a jester's hat, ear muffs: the sprite's lowest row at the brow"""
    archetype = "cap"
    anchor_at = 0.15
    extra = 1.0


class Wrap(Base):
    """a bandana, a cap of cloth, a wig: the top of the head covered, in the sprite's colours laid upright on it
    (its front over the brow facing south and east, its back facing north and west)"""
    archetype = "wrap"
    auto = False
    opening = True
    shells = {"head": (0.5, 0, 1)}
    low = 0.4  # what of the head it covers: t above this

    def decor(self, joints, radii, way):
        return []

    def keep(self, name, px):
        if name != "head":
            return None
        return px["t"] > self.low


class Turban(Wrap):
    """a turban: a wrap of cloth bigger than the head"""
    archetype = "turban"
    shells = {"head": (1.0, 0, 1)}
    low = 0.33


class Hat(Stamp):
    """a hat: its sprite upright on the head, its brim (the widest row of its lower part) at the brow and wider
    than the head (wide and low hats wider still)"""
    archetype = "hat"
    anchor_at = 0.3

    def kind(self):
        name = self.name
        if words(name, "sedge", "coned", "conical", "jade hat", "straw", "rice"):
            return "cone"
        if words(name, "witch", "wizard", "pointed", "mage", "magician", "party", "santa", "candy", "ferumbras",
                 "odd", "batwing"):
            return "pointed"
        if words(name, "pirate", "tricorn", "admiral", "captain"):
            return "tricorn"
        return "round"

    def width_of(self, radii):
        return 2 * radii["head_b"] + {"cone": 6.0, "pointed": 3.0, "tricorn": 4.0, "round": 3.0}[self.kind()]

    def anchor_row(self):
        if not hasattr(self, "_brim"):
            skin = self.skin
            widths = skin.row_x1 - skin.row_x0
            lower = np.arange(skin.h) >= skin.h * 0.4
            y = int(np.argmax(np.where(lower, widths, -1)))
            self._brim = (y + 0.5) / skin.h
        return self._brim


class Circlet(Stamp):
    """a crown, a tiara, a circlet, a wreath or a headband: the item's own sprite laid upright over the top of the
    head, its band at the brow, as wide as the head (a crown's points stand above it, a ring of a tiara goes round
    the head as an oval), only where the sprite has pixels. Its outline is Tibia's black, so a gold band shows on
    blond hair"""
    archetype = "circlet"
    anchor_at = 0.38

    def kind(self):
        if words(self.name, "headband", "bandana", "band"):
            return "band"
        if words(self.name, "wreath", "laurel", "leaf", "flower", "arboreal", "bridal"):
            return "wreath"
        if words(self.name, "tiara", "diadem", "circlet", "regalia", "cobra"):
            return "tiara"
        return "crown"

    wide = 1.0

    def width_of(self, radii):
        return (2 * radii["head_b"] + {"crown": 2.2, "tiara": 2.0, "wreath": 2.4, "band": 1.6}[self.kind()]) * self.wide

    def without(self, parts, wide=1.0):
        """the band alone: what sticks out at its sides (IconParts, in the icon's pixels) is left to Protruding"""
        raw = np.array(icon(self.sprites, self.item_id)).astype(np.float32)
        alpha = raw[..., 3] > 0
        edge = alpha & ~ndimage.binary_erosion(alpha)
        peeled = alpha & ~(edge & (luma(raw[..., :3]) < 40))
        if not peeled.any():
            peeled = alpha
        ys, xs = np.nonzero(peeled)
        oy, ox = ys.min(), xs.min()
        drop = np.zeros_like(alpha)
        for p in parts.parts:
            drop |= p["mask"]
        drop = ndimage.binary_dilation(drop) & ~parts.core
        skin = self.skin
        cut = drop[oy:oy + skin.h, ox:ox + skin.w]
        skin.tex.alpha = skin.tex.alpha & ~cut
        for y in range(skin.h):
            xs = np.nonzero(skin.tex.alpha[y])[0]
            if len(xs):
                skin.row_x0[y], skin.row_x1[y] = xs.min(), xs.max() + 1
            else:
                skin.row_x0[y], skin.row_x1[y] = skin.w // 2, skin.w // 2
        self.wide = wide
        if hasattr(self, "_band"):
            del self._band

    def anchor_row(self):
        """the sprite's band: its lowest dense rows (a fraction of its height)"""
        if not hasattr(self, "_band"):
            skin = self.skin
            widths = skin.row_x1 - skin.row_x0
            dense = skin.tex.alpha.sum(1)
            score = np.where(np.arange(skin.h) >= skin.h * 0.45, dense + 0.3 * widths, -1)
            self._band = (int(np.argmax(score)) + 0.5) / skin.h
        return self._band


class Mask(Base):
    """a mask over the face: the item's own sprite laid upright on the front of the head, centred on the face and
    as wide as the head (a big mask, its fringes and fangs, comes over the cheeks), only where the sprite has
    pixels; from behind only its strap shows"""
    archetype = "mask"
    open_face = False
    auto = False
    shells = {"head": (0.4, 0, 1)}
    width = 1.15  # the sprite's width in head widths

    def features(self):
        # what a mask has (horns, wings, a beak) is in its own sprite, stamped on the face or laid on it as parts:
        # nothing is added by its name (a gryphon mask has a beak, not wings)
        return set()

    def own_extras(self, joints, radii, way):
        if way not in FACE:
            return []
        # room for a mask bigger than the face: a disc on the face, over the cheeks and the chin
        fx, fy = self.head_screen_at(joints, radii, FACE[way][0], FACE[way][1])
        r = radii["head_b"] * self.width * 0.75
        return [("head", ("maskzone", HEAD, "ellipse", (np.array([fx, fy]), r * 1.1, r, 0.0)))]

    def head_screen_at(self, joints, radii, s, t):
        self._frame = (joints, radii, self._frame[2] if hasattr(self, "_frame") else 2)
        x, y = self.head_screen(np.array([s]), np.array([t]))
        return float(x[0]), float(y[0])

    def _stamp(self, px, name="head"):
        joints, radii, way = self._frame
        skin = self.skin
        x, y = self.shape_screen(name, px)
        fx, fy = self.head_screen(np.array([FACE[way][0]]), np.array([FACE[way][1] + 0.04]))
        width = (2 * radii["head_b"] + 1) * self.width
        block = max(1.0, (skin.cx1 - skin.cx0) / width)
        anchor = (skin.cx0 + skin.uf * (skin.cx1 - skin.cx0), skin.cy0 + skin.vf * (skin.cy1 - skin.cy0))
        return stamp_any(skin, np.floor(x) - np.floor(fx[0]), np.floor(y) - np.floor(fy[0]), anchor, block,
                         skin.smooth, squash=1.0 if way == 2 else 1.5)

    def keep(self, name, px):
        if name == "maskzone":
            _, on = self._stamp(px, name)
            return on
        if name != "head":
            return None
        if px["way"] not in FACE:
            # the strap round the back of the head
            return np.abs(px["t"] - 0.6) * px["size"][0] < 0.8
        _, on = self._stamp(px)
        return on

    def skin_paint(self, name, px):
        if px["way"] not in FACE:
            return self.coloured(np.repeat(self.skin.colours[[0]], len(px["t"]), 0), -0.3)
        rgb, _ = self._stamp(px, name)
        return self.coloured(rgb)

    def paint(self, name, px):
        return self.skin_paint(name, px)

    def covers(self, name, t):
        return np.zeros_like(t, dtype=bool)


BEAK_WORDS = ("gryphon", "griffin", "eagle", "falcon", "hawk", "crow", "raven", "owl", "bird", "beak", "plague")


def snout_of(picture):
    """a beak or a snout under a mask's middle (its last rows much narrower than the mask, centred): its length and
    width in icon pixels and its colours (darkest first), or None"""
    a = np.array(picture.convert("RGBA")).astype(np.float32)
    alpha = a[..., 3] > 0
    if alpha.sum() < 40:
        return None
    ys, xs = np.nonzero(alpha)
    mid = (xs.min() + xs.max() + 1) / 2.0
    widths = alpha.sum(1)
    top, bottom = ys.min(), ys.max()
    run = 0
    for y in range(bottom, top, -1):
        row = np.nonzero(alpha[y])[0]
        if len(row) and widths[y] <= 0.3 * widths.max() and abs((row.min() + row.max() + 1) / 2.0 - mid) <= 2.5 \
                and row.max() + 1 - row.min() == len(row):
            run += 1
        else:
            break
    if run < 4 or run > 0.45 * (bottom - top + 1):
        return None
    rows = slice(bottom - run + 1, bottom + 1)
    body = alpha.copy()
    body[: bottom - run + 1] = False
    rgb = a[..., :3][body & (value(a[..., :3]) >= 45)]
    if len(rgb) < 4:
        return None
    colours = np.array(sorted(map(tuple, kmeans(rgb, min(3, len(rgb)))), key=lambda c: float(np.mean(c))), float)
    return {"length": run, "width": float(widths[rows].mean()), "colours": colours}


class Beaked:
    """a mask with a beak (or a snout) under its middle: the mask as its archetype draws it (the beak is in its
    stamp facing south), and facing east, where the face is seen from the side, the beak sticking out of the
    face's front, hooked down at its tip"""

    def __init__(self, inner, snout, scale):
        self.inner, self.snout, self.scale = inner, snout, scale
        self.entry = getattr(inner, "entry", None)
        self.key, self.item_id, self.name = inner.key, inner.item_id, inner.name
        self.slot = "head"
        self.archetype = getattr(inner, "archetype", "mask") + " + beak"
        self.on_top = {0: True, 1: True, 2: True, 3: True}
        self.sprites = getattr(inner, "sprites", None)

    def base(self, frame):
        import paperdoll
        from paperdoll_head_icon import body_for
        return paperdoll.draw_item(body_for(self.sprites), self.inner, frame)

    def frame(self, frame):
        layer = self.base(frame)
        if frame[0] != 1:
            return layer
        alpha = layer[..., 3] > 0
        if not alpha.any():
            return layer
        from paperdoll_head_hybrid import head_frame
        head, _, up, side, a, b = head_frame(frame)
        ys = np.nonzero(alpha.any(1))[0]
        y = int(round(ys.min() + 0.62 * (ys.max() + 1 - ys.min())))
        row = np.nonzero(alpha[y])[0]
        if not len(row):
            return layer
        # the face's front: the head's own edge at that row (the mask may stop short of it)
        gx = np.arange(64) + 0.5
        rel = np.stack([gx - head[0], np.full(64, y + 0.5 - head[1])], 1)
        inside = (rel @ up / (a + 0.5)) ** 2 + (rel @ side / (b + 0.5)) ** 2 <= 1.0
        x = int(max(row.max(), np.nonzero(inside)[0].max() if inside.any() else row.max()))
        length = int(np.clip(round(self.snout["length"] * self.scale * 0.8), 2, 4))
        dark, mid, light = self.snout["colours"][0], self.snout["colours"][len(self.snout["colours"]) // 2], \
            self.snout["colours"][-1]
        out = layer.copy()
        new = np.zeros((64, 64), bool)
        # the upper edge lit, the under side dark, the tip bent down
        for k in range(1, length + 1):
            down = 1 if k == length else 0
            for dy, c in ((0, light if k < length else mid), (1, dark)):
                if k == length and dy == 0:
                    continue
                yy, xx = y + dy + down - (1 if k == length else 0), x + k
                if 0 <= xx < 64 and 0 <= yy < 64:
                    out[yy, xx, :3] = np.clip(c, 0, 255).astype(np.uint8)
                    out[yy, xx, 3] = 255
                    new[yy, xx] = True
        tip_y, tip_x = y + 1, x + length
        if 0 <= tip_x < 64 and 0 <= tip_y + 1 < 64:
            out[tip_y + 1, tip_x, :3] = np.clip(dark, 0, 255).astype(np.uint8)
            out[tip_y + 1, tip_x, 3] = 255
            new[tip_y + 1, tip_x] = True
        ring = ndimage.binary_dilation(new, structure=np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]])) & ~new & ~alpha
        out[ring, :3] = 0
        out[ring, 3] = 255
        return out


class Glasses(Mask):
    """spectacles, a monocle, goggles: the sprite laid on the eyes' row of the face, as wide as the face"""
    archetype = "glasses"
    shells = {"head": (0.2, 0, 1)}
    width = 0.75

    def own_extras(self, joints, radii, way):
        return []

    def keep(self, name, px):
        if name != "head":
            return None
        if px["way"] not in FACE:
            return np.zeros_like(px["t"], dtype=bool)
        _, on = self._stamp(px)
        return on


def dark_middle(sprites, item):
    """whether the icon has a dark opening in its middle (a visor): a closed helmet"""
    picture = np.array(icon(sprites, item)).astype(np.float32)
    alpha = picture[..., 3] > 0
    if alpha.sum() < 20:
        return False
    ys, xs = np.nonzero(alpha)
    cy, cx = (ys.min() + ys.max()) / 2, (xs.min() + xs.max()) / 2
    h, w = ys.max() - ys.min() + 1, xs.max() - xs.min() + 1
    yy, xx = np.mgrid[0:picture.shape[0], 0:picture.shape[1]]
    middle = alpha & (np.abs(yy - cy - h * 0.08) < h * 0.22) & (np.abs(xx - cx) < w * 0.2)
    if middle.sum() < 6:
        return False
    return float((luma(picture[middle][:, :3]) < 55).mean()) > 0.25


def face_opening(sprites, item):
    """whether the icon's dark middle is an opening for the face (a hood, a coif: much darker than the rest of
    the sprite), not a visor or a dark metal"""
    picture = np.array(icon(sprites, item)).astype(np.float32)
    alpha = picture[..., 3] > 0
    if alpha.sum() < 20:
        return False
    ys, xs = np.nonzero(alpha)
    cy, cx = (ys.min() + ys.max()) / 2, (xs.min() + xs.max()) / 2
    h, w = ys.max() - ys.min() + 1, xs.max() - xs.min() + 1
    yy, xx = np.mgrid[0:picture.shape[0], 0:picture.shape[1]]
    middle = alpha & (np.abs(yy - cy - h * 0.08) < h * 0.22) & (np.abs(xx - cx) < w * 0.2)
    v = picture[..., :3].max(-1)
    mid, whole = float((v[middle] < DARK).mean()), float((v[alpha] < DARK).mean())
    return mid >= 0.78 and mid - whole >= 0.18


# ------------------------------------------------------------------ a monocle

class Monocle:
    """a monocle: a tiny eyepiece on the figure's right eye (a ring round the eye, its glass on it) and a chain
    hanging from it down the cheek, in the icon's colours; facing north and west that eye does not show, nor does
    the monocle"""
    slot = "head"
    archetype = "monocle"

    def __init__(self, sprites, entry):
        from paperdoll_head_icon import body_for
        self.sprites, self.entry = sprites, entry
        self.key = "item_%d" % entry["id"]
        self.item_id, self.name = entry["id"], entry["name"]
        self.on_top = {0: True, 1: True, 2: True, 3: True}
        self.body = body_for(sprites)
        a = np.array(icon(sprites, entry["id"])).astype(np.float32)
        px = a[a[..., 3] > 0][:, :3]
        px = px[value(px) >= 60]
        groups = kmeans(px, 2) if len(px) >= 2 else np.array([[200, 60, 30], [220, 180, 90]], float)
        labels = nearest(px, groups)
        redness = groups[:, 0] - groups[:, 1]  # the glass: the redder group; the chain and rim: the other
        glass, metal = int(np.argmax(redness)), int(np.argmin(redness))
        lens = px[labels == glass] if (labels == glass).any() else groups[[glass]]
        self.glass = lens[np.argmax(lens[:, 0] - lens[:, 2] * 0.5 + value(lens) * 0.3)]  # its brightest red
        metal_px = px[labels == metal] if (labels == metal).any() else groups[[metal]]
        # the rim and the chain darker than the icon's gold: they lie on skin, as light as the gold
        self.metal = np.percentile(metal_px, 60, axis=0) * 0.78
        self.metal_dark = self.metal * 0.5

    # the figure's right eye on the head's shell (s across, t up from the chin, as FACE), measured on the Citizen
    EYE = {2: (-0.65, 0.38), 1: (0.13, 0.2)}

    def eye(self, frame):
        """the figure's right eye on the screen in this frame, or None where it does not show"""
        if frame[0] not in self.EYE:
            return None
        from paperdoll_head_hybrid import head_frame
        head, _, up, side, a, b = head_frame(frame)
        s, t = self.EYE[frame[0]]
        p = head + up * (a * (2 * t - 1)) + side * (b * s)
        return int(math.floor(p[0])), int(math.floor(p[1]))

    def frame(self, frame):
        out = np.zeros((64, 64, 4), np.uint8)
        at = self.eye(frame)
        if at is None:
            return out
        ex, ey = at

        def put(x, y, rgb):
            if 0 <= x < 64 and 0 <= y < 64:
                out[y, x, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
                out[y, x, 3] = 255

        # the rim round the eye (lit at the top left), the glass on it
        for dx, dy in ((-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1)):
            put(ex + dx, ey + dy, self.metal if dx + dy < 0 else self.metal_dark)
        put(ex, ey, shade_like(self.glass[None], np.array([1.15]))[0])
        # the chain: from the rim's lower outer corner down the cheek, a link light, a link dark
        out_x = -1  # the figure's right: the screen's left facing south, the back of the head facing east
        x, y = ex + out_x, ey + 2
        for k in range(5):
            put(x, y, self.metal if k % 2 == 0 else self.metal_dark)
            y += 1
            if k % 2 == 1:
                x += out_x
        return out


# ------------------------------------------------------------------ a hat with a wide brim

def brim_of(picture):
    """an icon read as a hat with a wide brim, or None: its pixels without the outline, the brim's row (the widest of
    its lower part), how wide the brim is against the crown, and whether a fringe hangs under it"""
    a = np.array(picture.convert("RGBA")).astype(np.float32)
    alpha = a[..., 3] > 0
    if alpha.sum() < 30:
        return None
    rgb = a[..., :3]
    edge = alpha & ~ndimage.binary_erosion(alpha)
    body = alpha & ~(edge & (value(rgb) < 45))
    ys, xs = np.nonzero(alpha)
    y0, y1 = ys.min(), ys.max() + 1
    widths = np.array([(np.ptp(np.nonzero(alpha[y])[0]) + 1) if alpha[y].any() else 0 for y in range(alpha.shape[0])])
    lower = (np.arange(alpha.shape[0]) >= y0 + 0.3 * (y1 - y0))
    brim = int(np.argmax(np.where(lower, widths, -1)))
    crown_h = brim - y0
    if crown_h < 3:
        return None
    mid_row = int(round(brim - 0.6 * crown_h))
    ratio = widths[brim] / max(1.0, widths[mid_row])
    # a fringe: wide rows under the brim, filled (not a strap's loop)
    below = [y for y in range(brim + 1, y1) if widths[y] >= 0.55 * widths[brim] and alpha[y].sum() >= 0.6 * widths[y]]
    return {"rgb": rgb, "alpha": alpha, "body": body, "brim": brim, "top": y0, "bottom": y1, "ratio": float(ratio),
            "widths": widths, "fringe": len(below) >= 4, "fringe_rows": (brim + 1, max(below) + 1 if below else brim + 1)}


class BrimHat:
    """a hat with a wide brim (a straw cone, a sedge hat, a jade hat): its brim a flat ellipse round the head, wider
    than the head and the same in every way (it is round), its crown the icon's rows above the brim laid upright on
    it (mirrored from behind), a fringe that hangs under the brim (a jade hat's strings) round the back and the sides
    but not over the face"""
    slot = "head"
    archetype = "brimmed hat"

    def __init__(self, sprites, entry, info):
        self.sprites, self.entry, self.info = sprites, entry, info
        self.key = "item_%d" % entry["id"]
        self.item_id, self.name = entry["id"], entry["name"]
        self.on_top = {0: True, 1: True, 2: True, 3: True}
        from paperdoll_head_hybrid import body_joints
        radii, _ = body_joints()
        b = radii["head_b"]
        brim_w = info["widths"][info["brim"]]
        self.rx = float(np.clip(b * info["ratio"] * 0.85, b + 2.5, 2.0 * b))
        self.ry = max(2.0, self.rx * 0.36)
        self.scale = 2 * self.rx / brim_w
        body = info["body"]
        # every point coloured by the nearest pixel of the hat (the outline peeled off)
        _, (iy, ix) = ndimage.distance_transform_edt(~body, return_indices=True)
        self.filled = info["rgb"][iy, ix]
        xs = np.nonzero(info["alpha"].any(0))[0]
        self.mid_x = (xs.min() + xs.max() + 1) / 2.0
        self.palette = kmeans(self.filled[body], min(6, int(body.sum())))

    def snap(self, rgb):
        return self.palette[nearest(rgb, self.palette)]

    def frame(self, frame):
        from paperdoll_head_hybrid import head_frame
        info = self.info
        way = frame[0]
        head, _, up, side, a, b = head_frame(frame)
        out = np.zeros((64, 64, 4), np.uint8)
        c = head + up * (a * 0.5)
        cx, cy = c[0], c[1]
        flip = way in (0, 3)
        gy, gx = np.mgrid[0:64, 0:64]
        X, Y = gx + 0.5 - cx, gy + 0.5 - cy
        # the crown: the icon's rows above the brim, upright, the brim's row on the ellipse's middle
        iy = info["brim"] + Y / self.scale
        ix = self.mid_x + (-X if flip else X) / self.scale
        xi, yi = np.floor(ix).astype(int), np.floor(iy).astype(int)
        inside = (xi >= 0) & (xi < info["alpha"].shape[1]) & (yi >= info["top"]) & (yi <= info["brim"])
        crown = np.zeros((64, 64), bool)
        crown[inside] = info["alpha"][yi[inside], xi[inside]] & (Y[inside] <= 0)
        ell = (X / self.rx) ** 2 + (Y / self.ry) ** 2 <= 1.0
        # the icon is seen from the front, a little from below: its rows next to the brim show the hat's underside.
        # Seen from above, the brim and the crown's foot show the top: the colours of a row up the crown's slope
        ref = int(round(info["brim"] - 0.35 * (info["brim"] - info["top"])))
        top_of = crown & (yi <= ref)
        brim = (ell | crown) & ~top_of
        hat = crown | ell
        colour = np.zeros((64, 64, 3))
        colour[top_of] = self.filled[yi[top_of], xi[top_of]]
        # the brim: the slope's colours across it, lit from the upper left, its front edge darker
        u = np.clip(X / self.rx, -1, 1)
        half = max(1.0, info["widths"][ref] / 2.0 - 1)
        bx = self.mid_x + (-u if flip else u) * half
        bxi = np.clip(np.floor(bx).astype(int), 0, info["alpha"].shape[1] - 1)
        byi = np.full_like(bxi, ref)
        base = self.filled[byi, bxi]
        r = np.sqrt((X / self.rx) ** 2 + (Y / self.ry) ** 2)
        light = 1.0 + 0.22 * np.clip(-(X / self.rx) - (Y / self.ry), -1.5, 1.5) / 1.5
        rim = (r > 0.78) & (Y > 0)
        light = np.where(rim, light * 0.72, light)
        colour[brim] = shade_like(base[brim], light[brim])
        # a fringe under the brim, round the back and the sides
        if info["fringe"]:
            f0, f1 = info["fringe_rows"]
            length = int(round((f1 - f0) * self.scale * 0.75))
            edge_y = cy + self.ry * np.sqrt(np.clip(1 - (X / self.rx) ** 2, 0, 1))
            drop = (gy + 0.5 > edge_y) & (gy + 0.5 <= edge_y + length) & (np.abs(X) < self.rx * 0.92)
            face = np.zeros_like(drop)
            if way == 2:
                face = np.abs(X) < b * 0.75
            elif way in (1, 3):
                face = (X * (1 if way == 1 else -1)) > -1.0
            drop &= ~face & ~hat
            fy = f0 + np.clip((gy + 0.5 - edge_y) / max(1, length), 0, 0.999) * (f1 - f0)
            fx = self.mid_x + (-u if flip else u) * (info["widths"][info["brim"]] / 2.0 - 1)
            fyi = np.clip(fy.astype(int), 0, info["alpha"].shape[0] - 1)
            fxi = np.clip(np.floor(fx).astype(int), 0, info["alpha"].shape[1] - 1)
            colour[drop] = self.filled[fyi[drop], fxi[drop]] * 0.9
            hat = hat | drop
        colour[hat] = self.snap(colour[hat].reshape(-1, 3)) if hat.any() else colour[hat]
        colour[brim] = shade_like(colour[brim], light[brim])
        out[hat, :3] = np.clip(colour[hat], 0, 255).astype(np.uint8)
        out[hat, 3] = 255
        ring = ndimage.binary_dilation(hat, structure=np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]])) & ~hat
        out[ring, :3] = 0
        out[ring, 3] = 255
        return out


# ------------------------------------------------------------------ what sticks out of the icon, in 2.5D
#
# Horns, wings, a crest, a spike, a lamp, eyestalks: the parts of the icon outside its main dome. The archetypes
# draw the dome; these parts are then laid on the drawn helmet in every way, at the size of the body's head:
#   south  as in the icon, each part's root on the same place of the helmet's box (its edge, its top);
#   north  the same, mirrored (seen from behind), a little darker;
#   east and west  the two side parts overlap into one (the near one) a little behind the middle of the head's
#          profile, as tall as in front; what went out to the side now points at the viewer, so its reach across is
#          shortened (SIDE_SQUEEZE; a straight spike to a stub, FLAT_SQUEEZE); what stands on top keeps its height,
#          its spread squeezed (two eyestalks overlap).
# In every way a part's root is moved onto the outline of the helmet or of the head under it (on_surface), a thin
# stalk lost at the head's size is drawn again (joined), and a side part the icon shows on one side only is
# mirrored to the other (IconParts.mirror_missing).
# A part is a little picture at the screen's scale (offsets from its root, colours) with Tibia's outline drawn anew.

def head_box(frame):
    """the box of the fitted head on the screen in a frame (x0, y0, x1, y1)"""
    from paperdoll_head_hybrid import head_frame
    head, _, up, side, a, b = head_frame(frame)
    ex = math.hypot(a * up[0], b * side[0]) + 0.5
    ey = math.hypot(a * up[1], b * side[1]) + 0.5
    return head[0] - ex, head[1] - ey, head[0] + ex, head[1] + ey


def layer_box(layer, frame, with_head=True):
    """the box of the helmet drawn in a layer (its thick part near the head, strokes left out), grown to the head's
    own box (a mask or a band covers less than the head; horns go on the head)"""
    from paperdoll_head_hybrid import head_frame
    head, _, _, _, a, b = head_frame(frame)
    alpha = layer[..., 3] > 0
    gy, gx = np.mgrid[0:64, 0:64]
    near = np.hypot(gx + 0.5 - head[0], gy + 0.5 - head[1]) < max(a, b) + 4
    thick = ndimage.binary_opening(alpha & near, structure=np.ones((3, 3)))
    box = list(head_box(frame)) if with_head else None
    if thick.any():
        ys, xs = np.nonzero(thick)
        own = [xs.min(), ys.min(), xs.max() + 1, ys.max() + 1]
        box = own if box is None else [min(box[0], own[0]), min(box[1], own[1]), max(box[2], own[2]),
                                       max(box[3], own[3])]
    return box


class Part:
    """one part sticking out of a helmet, seen from the front at the screen's scale: offsets (dx, dy) of its pixels
    from its root, their colours; where it is ("left", "right", "top"), its root as fractions of the helmet's box,
    and which way it reaches out (+1 to the right of the picture, -1 to the left)"""

    def __init__(self, offsets, rgb, where, root, drop=None):
        self.offsets, self.rgb = np.asarray(offsets, int).reshape(-1, 2), np.asarray(rgb, float).reshape(-1, 3)
        self.where, self.root = where, root
        self.drop = drop  # the root's height under the top of the helmet's box, in pixels (else root[1] of its height)
        self.out = -1 if where == "left" else 1
        self.merge = False  # the dome's own top (a spike, a fin): no line between it and the dome
        self.sink = 0.0  # how far its root goes into the dome (pixels): a spike or a band that is the dome's top

    def mirrored(self):
        """seen from behind: left and right swapped"""
        where = {"left": "right", "right": "left"}.get(self.where, self.where)
        offsets = self.offsets.copy()
        offsets[:, 0] = -offsets[:, 0] - 1
        part = Part(offsets, self.rgb, where, (1 - self.root[0], self.root[1]), self.drop)
        part.merge, part.sink = self.merge, self.sink
        return part

    def squeezed(self, factor, backward):
        """its reach across the screen shortened (factor), turned so that it reaches `backward` (+1 or -1): from
        the side, a horn that went out to the side goes back, a little"""
        offsets = self.offsets.astype(float).copy()
        dx = offsets[:, 0] + 0.5
        if self.where in ("left", "right"):
            dx = dx * self.out * backward  # outward becomes backward
        x = np.floor(dx * factor).astype(int)
        # where pixels fall on one place, the farthest one from the root (the horn's outline) wins
        order = np.argsort(np.abs(dx))
        seen = {}
        for i in order:
            seen[(x[i], int(offsets[i, 1]))] = i
        keys = list(seen)
        idx = [seen[k] for k in keys]
        part = Part(np.array(keys, int), self.rgb[idx], self.where, self.root, self.drop)
        part.merge, part.sink = self.merge, self.sink
        return part


MIN_PART = 4.0  # screen pixels: a part smaller than this across (a short spike) is drawn this big
SIDE_MAX = (0.4, 0.75)  # a part at the side at most this share of the head's width (its reach) and height
TOP_MAX = (1.7, 0.85)  # what stands on top: of the head's width and height (a demon helmet's fins are wider than it)


def joined(offs, rgb, sample):
    """a part's pixels made one piece that starts at its root (0, 0): a thin stalk (an eyestalk, a horn's neck)
    lost at the head's size is drawn again, a straight line in the colour the icon has there (sample(dx, dy))"""
    if not len(offs):
        return offs, rgb
    lo = offs.min(0) - 1
    shape = offs.max(0) - lo + 2
    grid = np.zeros((shape[1], shape[0]), bool)
    grid[offs[:, 1] - lo[1], offs[:, 0] - lo[0]] = True
    lab, n = ndimage.label(grid, structure=np.ones((3, 3)))
    pix = {(int(x), int(y)) for x, y in offs}
    extra = []

    def line(a, b):
        steps = int(max(abs(b[0] - a[0]), abs(b[1] - a[1])))
        for k in range(1, steps):
            q = (int(round(a[0] + (b[0] - a[0]) * k / steps)), int(round(a[1] + (b[1] - a[1]) * k / steps)))
            if q not in pix:
                pix.add(q)
                extra.append(q)

    comps = [offs[lab[offs[:, 1] - lo[1], offs[:, 0] - lo[0]] == i] for i in range(1, n + 1)]
    # the piece nearest the root, joined to it; every other piece joined to the nearest one already joined
    comps.sort(key=lambda c: np.hypot(c[:, 0], c[:, 1]).min())
    first = comps[0][np.argmin(np.hypot(comps[0][:, 0], comps[0][:, 1]))]
    if max(abs(first[0]), abs(first[1])) > 1:
        line((0, 0), tuple(first))
        pix.add((0, 0))
        extra.append((0, 0))
    done = [comps[0]]
    for c in comps[1:]:
        have = np.concatenate(done)
        d = np.hypot(c[:, None, 0] - have[None, :, 0], c[:, None, 1] - have[None, :, 1])
        i, j = np.unravel_index(np.argmin(d), d.shape)
        line(tuple(have[j]), tuple(c[i]))
        done.append(c)
    if not extra:
        return offs, rgb
    more = np.array(extra, int)
    return np.concatenate([offs, more]), np.concatenate([rgb, np.array([sample(x, y) for x, y in extra], float)])


def part_pixels(mask, colours, root, scale, palette=None, cover=0.3, ss=4, whole=None):
    """an icon's part (mask, its colours without the outline) laid at the screen's scale: offsets from the root
    (icon pixels, x y) and colours. A screen pixel is the part's where `cover` of its area falls on it (thin lines
    stay), coloured by the mean of its samples, snapped to the part's own colours"""
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return np.zeros((0, 2), int), np.zeros((0, 3))
    h, w = mask.shape
    lo_x = int(math.floor((xs.min() - root[0]) * scale)) - 1
    hi_x = int(math.ceil((xs.max() + 1 - root[0]) * scale)) + 1
    lo_y = int(math.floor((ys.min() - root[1]) * scale)) - 1
    hi_y = int(math.ceil((ys.max() + 1 - root[1]) * scale)) + 1
    offs, out = [], []
    sub = (np.arange(ss) + 0.5) / ss
    for dy in range(lo_y, hi_y + 1):
        for dx in range(lo_x, hi_x + 1):
            px = root[0] + (dx + sub[None, :]) / scale
            py = root[1] + (dy + sub[:, None]) / scale
            px, py = np.broadcast_arrays(px, py)
            xi, yi = np.floor(px).astype(int), np.floor(py).astype(int)
            ok = (xi >= 0) & (xi < w) & (yi >= 0) & (yi < h)
            hit = np.zeros(xi.shape, bool)
            hit[ok] = mask[yi[ok], xi[ok]]
            if hit.mean() < cover:
                # a thin blade: its outline counts too, so that it does not vanish at the head's size
                full = np.zeros(xi.shape, bool)
                if whole is not None:
                    full[ok] = whole[yi[ok], xi[ok]]
                if full.mean() < 0.5 or not hit.any():
                    continue
            c = colours[yi[hit], xi[hit]].mean(0)
            if palette is not None and len(palette):
                c = palette[nearest(c[None], palette)[0]]
            offs.append((dx, dy))
            out.append(c)

    def sample(dx, dy):
        xi = int(np.clip(math.floor(root[0] + (dx + 0.5) / scale), 0, w - 1))
        yi = int(np.clip(math.floor(root[1] + (dy + 0.5) / scale), 0, h - 1))
        c = colours[yi, xi]
        return palette[nearest(c[None], palette)[0]] if palette is not None and len(palette) else c

    return joined(np.array(offs, int).reshape(-1, 2), np.array(out, float).reshape(-1, 3), sample)


class IconParts:
    """what sticks out of an item's icon: its parts at the sides and on top (not what hangs below), each with its
    colours, its root (where it leaves the dome) and where that root is on the dome's box.

    core_half: the dome is the middle columns (this fraction of the width each side of the middle) instead of what
    an opening leaves (a band with big wings or horns, thicker than it is). sides, top: which parts are taken."""

    def __init__(self, picture, core_half=None, sides=True, top=True, narrow_top=True, accent_horns=False,
                 symmetric=True):
        a = np.array(picture.convert("RGBA")).astype(np.float32)
        alpha = a[..., 3] > 0
        rgb = a[..., :3]
        lum = value(rgb)
        edge = alpha & ~ndimage.binary_erosion(alpha)
        body = alpha & ~(edge & (lum < 45))  # the outline peeled off
        self.parts = []
        if alpha.sum() < 20:
            self.core_box = (0, 0, 1, 1)
            return
        ys, xs = np.nonzero(alpha)
        H, W = ys.max() - ys.min() + 1, xs.max() - xs.min() + 1
        mid_x = (xs.min() + xs.max() + 1) / 2.0
        gy, gx = np.mgrid[0:alpha.shape[0], 0:alpha.shape[1]]
        if core_half is not None:
            core = alpha & (np.abs(gx + 0.5 - mid_x) <= core_half * W)
        else:
            r = max(2, int(round(min(H, W) * 0.14)))
            yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
            disk = xx * xx + yy * yy <= r * r + 0.5
            core = ndimage.binary_opening(np.pad(alpha, r + 1), structure=disk)[r + 1:-r - 1, r + 1:-r - 1]
            lab, n = ndimage.label(core)
            if n > 1:
                sizes = ndimage.sum(core, lab, range(1, n + 1))
                core = lab == 1 + int(np.argmax(sizes))
            if core.sum() < 0.3 * alpha.sum():
                core = alpha
            core = ndimage.binary_dilation(core) & alpha
        cys, cxs = np.nonzero(core)
        cx0, cx1, cy0, cy1 = cxs.min(), cxs.max() + 1, cys.min(), cys.max() + 1
        band = np.zeros_like(alpha)
        if top and core_half is None:
            # a crest that spreads at the top, wider than the dome under it (a demon helmet's fins): its rows
            full = np.array([np.ptp(np.nonzero(alpha[y])[0]) + 1 if alpha[y].any() else 0
                             for y in range(alpha.shape[0])])
            y_top = ys.min()
            below = full[y_top + max(2, int(0.2 * H)):y_top + int(0.7 * H)]
            ref = float(np.median(below)) if len(below) else 0.0
            run, started = 0, False
            for y in range(y_top, y_top + int(0.35 * H)):
                solid = alpha[y].sum() >= 0.75 * full[y]  # one band, not horns apart from the dome
                if full[y] >= 1.25 * ref > 0 and solid:
                    run, started = y - y_top + 1, True
                elif started or y - y_top >= 2:
                    break  # the band's rows follow one another from the top (its first row may be its tip)
            if 2 <= run:
                band[y_top:y_top + run] = alpha[y_top:y_top + run]
                core = core & ~band
                cys, cxs = np.nonzero(core)
                cx0, cx1, cy0, cy1 = cxs.min(), cxs.max() + 1, cys.min(), cys.max() + 1
        spike = np.zeros_like(alpha)
        if narrow_top and top:
            # a dome that ends in a spike, a fin or a lamp: its top rows much narrower than the dome (a spike: a few
            # rows under half its width; a tall pointed fin: a quarter of its height under two thirds of its width)
            widths = core.sum(1)

            def narrow_run(share):
                run = 0
                for y in range(cy0, cy1):
                    if widths[y] <= share * widths.max():
                        run += 1
                    else:
                        break
                return run

            run = narrow_run(0.45)
            if run >= 3 and narrow_run(0.66) >= 0.25 * (cy1 - cy0):
                run = narrow_run(0.66)
            if run >= max(3, 0.15 * (cy1 - cy0)):
                spike[cy0:cy0 + run] = core[cy0:cy0 + run]
                core = core & ~spike
                cy0 = cy0 + run
        accent = np.zeros_like(alpha)
        if accent_horns:
            # horns of another colour at the dome's upper corners, as thick as the dome there (an opening keeps them):
            # what is far from the dome's main colour in its upper outer corners, on its outline
            lab_rgb = rgb[core & body & (lum >= 45)]
            if len(lab_rgb) > 20:
                main = np.median(lab_rgb, 0)
                far = np.linalg.norm(rgb - main, axis=-1) > 90
                corner = (gy < cy0 + 0.4 * (cy1 - cy0)) & (np.abs(gx + 0.5 - mid_x) > 0.15 * (cx1 - cx0))
                cand = core & body & far & corner & (lum >= 60)
                lab, n = ndimage.label(cand)
                outer = ndimage.binary_dilation(~alpha, iterations=2)
                for i in range(1, n + 1):
                    m = lab == i
                    if m.sum() >= 4 and (m & outer).any():
                        accent |= m
                        core = core & ~ndimage.binary_dilation(m, iterations=1) | (core & ~alpha)
                cys, cxs = np.nonzero(core)
                if len(cxs):
                    cx0, cx1, cy0, cy1 = cxs.min(), cxs.max() + 1, cys.min(), cys.max() + 1
        self.core_box = (cx0, cy0, cx1, cy1)
        self.core = core
        rest = alpha & ~core
        lab, n = ndimage.label(rest, structure=np.ones((3, 3)))
        dist = ndimage.distance_transform_edt(~core)
        cw, ch = float(cx1 - cx0), float(cy1 - cy0)
        for i in range(1, n + 1):
            m = lab == i
            pm = m & body
            if pm.sum() < 4:
                continue
            ys, xs = np.nonzero(m)
            out_px = (xs < cx0 - 1).sum() + (xs > cx1).sum() + (ys < cy0 - 1).sum()
            if out_px < 3 and not (m & accent).any():
                continue
            centre_y, centre_x = ys.mean(), xs.mean()
            if centre_y > cy0 + 0.6 * ch:
                continue  # what hangs below (cheek guards, a chin strap, a lamp's cord) is the dome's
            near = dist[ys, xs] <= dist[ys, xs].min() + 1.0
            root = (float(xs[near].mean()) + 0.5, float(ys[near].mean()) + 0.5)
            if (spike & m).any() or (band & m).sum() > 0.5 * m.sum() \
                    or (centre_y < cy0 + 0.15 * ch and cx0 + 0.15 * cw <= centre_x < cx1 - 0.15 * cw):
                where = "top"
            else:
                where = "left" if centre_x < mid_x else "right"
            beside = where == "top" and abs(centre_x - mid_x) > 0.3 * W
            if beside:
                where = "left" if centre_x < mid_x else "right"  # a wing up at the side is a side's part
            if where == "top" and not top or where != "top" and not sides:
                continue
            width, tall = int(np.ptp(xs)) + 1, int(np.ptp(ys)) + 1
            if core_half is None and where != "top" and centre_y >= cy0 + 0.25 * ch and m.sum() >= 20 \
                    and tall >= 2.5 * width and max(cx0 - xs.min(), xs.max() + 1 - cx1) <= 2:
                continue  # a tall sliver along the dome's side (a mask's cheek) is the dome's own edge, not a part
            # the root on the dome's box: on its edge for a side part, on its top for one on top
            fx = (root[0] - cx0) / max(1.0, cw)
            fy = (root[1] - cy0) / max(1.0, ch)
            if where == "left":
                fx = min(fx, 0.0)
            elif where == "right":
                fx = max(fx, 1.0)
            else:
                fy = min(fy, 0.0)
            # every point of the part coloured by its nearest pixel that is not outline
            own = pm if pm.any() else m
            _, (iy, ix) = ndimage.distance_transform_edt(~own, return_indices=True)
            colours = rgb[iy, ix]
            palette = np.unique(np.round(rgb[own]), axis=0)
            if len(palette) > 5:
                palette = kmeans(rgb[own], 5)
            self.parts.append({"mask": pm if pm.sum() >= 4 else m, "colours": colours, "root": root, "whole": m,
                               "size": (width, tall),
                               "merge": not beside and bool((spike & m).any() or (band & m).sum() > 0.5 * m.sum()),
                               "sink": 0.0 if beside else 2.0 if (band & m).sum() > 0.5 * m.sum()
                               else (1.0 if (spike & m).any() else 0.0),
                               "where": where, "at": (float(np.clip(fx, -0.2, 1.2)), float(np.clip(fy, -0.3, 1.0))),
                               "count": int(m.sum()), "palette": palette})
        if symmetric and core_half is None:
            self.mirror_missing(mid_x)

    def mirror_missing(self, mid_x):
        """a helmet is the same on both sides: a side part the icon shows on one side only (drawn in perspective,
        the other wing hidden behind the dome) is copied, mirrored, to the other"""
        have = {p["where"] for p in self.parts}
        for p in list(self.parts):
            other = {"left": "right", "right": "left"}.get(p["where"])
            if other is None or other in have:
                continue
            h, w = p["mask"].shape
            xs = np.arange(w)
            src = np.clip(np.round(2 * mid_x - 1 - xs).astype(int), 0, w - 1)  # the column each one mirrors
            q = dict(p)
            for key in ("mask", "whole"):
                q[key] = np.zeros_like(p[key])
                q[key][:, src] = p[key][:, xs]
            q["colours"] = p["colours"].copy()
            q["colours"][:, src] = p["colours"][:, xs]
            q["root"] = (2 * mid_x - p["root"][0], p["root"][1])
            q["at"] = (1.0 - p["at"][0], p["at"][1])
            q["where"] = other
            self.parts.append(q)

    def even_sides(self, mid_x, share=0.85):
        """a pair of wings drawn in perspective (one seen flat, the other foreshortened behind the dome): the
        smaller side part goes and the bigger one, mirrored, stands for both"""
        sides = [p for p in self.parts if p["where"] in ("left", "right")]
        if len(sides) != 2 or sides[0]["where"] == sides[1]["where"]:
            return
        small, big = sorted(sides, key=lambda p: p["count"])
        if small["count"] >= share * big["count"]:
            return
        self.parts = [p for p in self.parts if p is not small]
        self.mirror_missing(mid_x)

    @classmethod
    def empty(cls):
        out = cls.__new__(cls)
        out.parts, out.core_box = [], (0, 0, 1, 1)
        return out

    def __bool__(self):
        return bool(self.parts)

    @property
    def core_width(self):
        return float(self.core_box[2] - self.core_box[0])

    def baked(self, scale, head=None):
        """the parts at the screen's scale, as seen from the front. head: the drawn helmet's box (width, height)
        facing south, which bounds each part's size: a part too small to read at the head's size is drawn bigger
        (MIN_PART), one bigger than the head allows smaller (ram horns curl round the sides of a head, they are
        not as big as it)"""
        out = []
        height = (self.core_box[3] - self.core_box[1]) * scale
        for p in self.parts:
            own = scale
            w, h = p.get("size", (1, 1))
            if max(w, h) * own < MIN_PART:
                own = min(scale * 2.2, MIN_PART / max(w, h))
            if head is not None:
                bw, bh = head
                if p["where"] == "top":
                    own = min(own, TOP_MAX[0] * bw / w, TOP_MAX[1] * bh / h)
                else:
                    own = min(own, SIDE_MAX[0] * bw / w, SIDE_MAX[1] * bh / h)
            offs, rgb = part_pixels(p["mask"], p["colours"], p["root"], own, p["palette"], whole=p["whole"])
            if len(offs):
                part = Part(offs, rgb, p["where"], p["at"], p["at"][1] * height + p["sink"])
                part.merge, part.sink = p["merge"], p["sink"]
                out.append(part)
        return out


def parts_of_layer(layer, frame):
    """what sticks out of a drawn helmet (a layer seen from the front): its thin parts outside the head's box, as
    Parts (offsets from their roots, colours without the outline), and the box they were measured on"""
    box = layer_box(layer, frame, with_head=False)
    alpha = layer[..., 3] > 0
    if box is None:
        return [], None
    rgb = layer[..., :3].astype(float)
    lum = value(rgb)
    x0, y0, x1, y1 = box
    gy, gx = np.mgrid[0:64, 0:64]
    inside = (gx >= x0) & (gx < x1) & (gy >= y0) & (gy < y1)
    rest = alpha & ~inside
    lab, n = ndimage.label(rest, structure=np.ones((3, 3)))
    parts = []
    mid = (x0 + x1) / 2.0
    for i in range(1, n + 1):
        m = lab == i
        if m.sum() < 3:
            continue
        ys, xs = np.nonzero(m)
        if ys.mean() > y0 + 0.6 * (y1 - y0):
            continue
        own = m & (lum >= 40)
        if not own.any():
            continue
        # the root: where it meets the box
        d = np.minimum.reduce([np.maximum(x0 - xs, 0) + np.maximum(xs - x1 + 1, 0), np.maximum(y0 - ys, 0)])
        near = d <= d.min() + 1
        root = (float(xs[near].mean()) + 0.5, float(ys[near].mean()) + 0.5)
        if ys.mean() < y0 and x0 <= xs.mean() < x1:
            where = "top"
        else:
            where = "left" if xs.mean() < mid else "right"
        fx = (root[0] - x0) / max(1.0, x1 - x0)
        fy = (root[1] - y0) / max(1.0, y1 - y0)
        oy, ox = np.nonzero(own)
        offs = np.stack([ox - int(math.floor(root[0])), oy - int(math.floor(root[1]))], 1)
        parts.append(Part(offs, rgb[oy, ox], where, (float(fx), float(fy))))
    return parts, box


SIDE_SQUEEZE = 0.55  # a side part seen from the side: how much of its reach across is left (it points at us)
WING_SQUEEZE = 0.8  # a wing seen from the side: broader than a horn (its feathers spread back)
FLAT_SQUEEZE = 0.3  # a straight spike out to the side (much longer than tall) seen end on: a short stub
TOP_SQUEEZE = 0.6


def rising(part):
    """whether a side part goes up from its root more than out (an eyestalk, a horn up) rather than out"""
    dx, dy = part.offsets[:, 0] + 0.5, part.offsets[:, 1] + 0.5
    return float(-dy.mean()) > float(np.abs(dx).mean())


HUG = 0.3  # how much of a curled side part's width lies over the side of the head


def curled(part):
    """a side part much taller than it is wide that does not rise from its root (a ram's horn hanging in a curl
    beside the head): it hugs the head's side instead of standing off it"""
    return np.ptp(part.offsets[:, 1]) + 1 >= 1.6 * (np.ptp(part.offsets[:, 0]) + 1)


def flat_out(part):
    """a straight spike out to the side: far longer than it is tall"""
    reach = float(np.abs(part.offsets[:, 0] + 0.5).max())
    return reach >= 1.6 * (np.ptp(part.offsets[:, 1]) + 1)


def on_surface(alpha, x, y, centre, limit=10):
    """(x, y) moved along the line from the helmet's centre to the helmet's outermost pixel: outward from inside it,
    inward from outside (a part's root on the box's corner falls outside a round or pointed dome, and its part
    floated there; on the line to the centre it lands on the dome's shoulder)"""
    def solid(p):
        xi, yi = int(math.floor(p[0])), int(math.floor(p[1]))
        return 0 <= xi < 64 and 0 <= yi < 64 and alpha[yi, xi]

    d = np.array([x - centre[0], y - centre[1]], float)
    n = float(np.hypot(*d))
    if n < 1e-6:
        return x, y
    d = d / n * 0.5
    p = np.array([x, y], float)
    if solid(p):
        for _ in range(2 * limit):
            if not solid(p + d):
                break
            p = p + d
    else:
        for _ in range(2 * limit):
            p = p - d
            if solid(p):
                break
        else:
            return x, y
    return float(p[0]), float(p[1])


def lay_parts(layer, frame, parts, box=None, ways=(0, 1, 2, 3), darker=0.86, cut=None, wings=False):
    """the layer with the parts (as seen from the front, Part) laid on its helmet in this frame's way; `cut`: a
    mask of the layer's own pixels taken away first (a donor's horn redrawn). Each part's root sits on the
    helmet's own outline (on_surface), so that nothing floats beside a round dome"""
    way = frame[0]
    out = layer.copy()
    if cut is not None:
        out[cut] = 0
    if way not in ways or not parts:
        return out
    if box is None:
        box = layer_box(out, frame)
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0
    # what a part may sit on: the helmet, and the head under it (a band or a mask covers less than the head, and
    # a tiara's wings sit on the head's sides)
    from paperdoll_head_hybrid import head_frame
    head, _, up, side, a, b = head_frame(frame)
    gy, gx = np.mgrid[0:64, 0:64]
    rel = np.stack([gx + 0.5 - head[0], gy + 0.5 - head[1]], -1)
    alpha = (out[..., 3] > 0) | ((rel @ up / (a + 0.5)) ** 2 + (rel @ side / (b + 0.5)) ** 2 <= 1.0)
    placed = []  # (part, root x, root y, shade)

    def height(p):
        """the root's height: as far under the helmet's top as facing south (the boxes differ in height)"""
        return y0 + (p.drop if p.drop is not None else p.root[1] * bh)

    def sink(p):
        return p.sink

    centre = ((x0 + x1) / 2.0, (y0 + y1) / 2.0)

    def front(p, shade):
        rx, ry = on_surface(alpha, x0 + p.root[0] * bw, height(p) - sink(p), centre)
        if p.where != "top" and rising(p):
            ry -= 1.0  # an eyestalk's foot shows over the dome's outline
        elif p.where != "top" and curled(p):
            rx -= p.out * HUG * (np.ptp(p.offsets[:, 0]) + 1)  # a ram's horn curls round the side of the head
        placed.append((p, rx, ry + sink(p), shade))

    if way == 2:
        for p in parts:
            front(p, 1.0)
    elif way == 0:
        for p in parts:
            front(p.mirrored(), darker)
    else:
        backward = -1 if way == 1 else 1
        sides = [p for p in parts if p.where != "top"]
        if sides:
            # the near side's part: facing east the figure's right (the icon's left), facing west its left; the
            # other when that one is much the smaller (a horn hidden behind the dome facing south). Seen from the
            # side, what went out to the side points at us: its reach across shortened (a straight spike to a
            # stub), its height kept, its root on the side of the head a little behind the middle of the profile
            want = "left" if way == 1 else "right"
            biggest = max(len(q.offsets) for q in sides)
            pick = [p for p in sides if p.where == want and len(p.offsets) >= 0.6 * biggest] or sides
            p = max(pick, key=lambda q: len(q.offsets))
            q = p.squeezed(FLAT_SQUEEZE if flat_out(p) else WING_SQUEEZE if wings else SIDE_SQUEEZE, backward)
            y = int(np.clip(math.floor(height(p)), 0, 63))
            row = np.nonzero(alpha[y])[0]
            row = row[np.abs(row + 0.5 - (x0 + x1) / 2.0) <= bw * 0.5 + 3]
            if len(row):
                cx = (row.min() + row.max() + 1) / 2.0 + backward * 0.15 * (row.max() + 1 - row.min())
            else:
                cx = x0 + bw * (0.5 + 0.15 * backward)
            ry = height(p)
            if rising(p):
                cx, ry = on_surface(alpha, cx, ry, (cx, ry + 1.0))
            if flat_out(p):
                q.stub = True  # a spike seen end on, a knob on the helmet: lit, and ringed black to show
            placed.append((q, cx, ry, 1.12 if flat_out(p) else 0.95))
        for p in parts:
            if p.where != "top":
                continue
            q = p.squeezed(TOP_SQUEEZE, 1)
            cx = x0 + bw * (0.5 + (p.root[0] - 0.5) * 0.3 * (-backward))
            cx, ry = on_surface(alpha, cx, height(p) - sink(p), (cx, height(p) + 1.0))
            placed.append((q, cx, ry + sink(p), 0.95))
    new = np.zeros((64, 64), bool)
    merged = np.zeros((64, 64), bool)
    stubs = np.zeros((64, 64), bool)
    for part, rx, ry, shade in placed:
        xs = int(math.floor(rx)) + part.offsets[:, 0]
        ys = int(math.floor(ry)) + part.offsets[:, 1]
        ok = (xs >= 0) & (xs < 64) & (ys >= 0) & (ys < 64)
        out[ys[ok], xs[ok], :3] = np.clip(part.rgb[ok] * shade, 0, 255).astype(np.uint8)
        out[ys[ok], xs[ok], 3] = 255
        new[ys[ok], xs[ok]] = True
        if part.merge:
            merged[ys[ok], xs[ok]] = True
        if getattr(part, "stub", False):
            stubs[ys[ok], xs[ok]] = True
    if new.any():
        # Tibia's outline round the new parts: black on nothing, a dark line where they cross the helmet
        ring = ndimage.binary_dilation(new, structure=np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]])) & ~new
        empty = ring & (out[..., 3] == 0)
        out[empty, :3] = 0
        out[empty, 3] = 255
        over = ring & ~empty & (layer[..., 3] > 0) & ~ndimage.binary_dilation(merged)
        out[over, :3] = (out[over, :3].astype(float) * 0.45).astype(np.uint8)
        dark = ring & ndimage.binary_dilation(stubs, structure=np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]]))
        out[dark, :3] = (out[dark, :3].astype(float) * 0.2).astype(np.uint8)
    return out


def back_relief(layer, frame, strength=1.4):
    """a helmet seen from behind or the side made less flat: the light from the upper left across its dome, its rim
    darker, and a ridge (a light line with its shadow) down the middle of its back facing north, along its top facing
    east and west"""
    way = frame[0]
    if way not in (0, 1, 3):
        return layer
    out = layer.copy()
    rgb = out[..., :3].astype(float)
    lum = value(rgb)
    alpha = out[..., 3] > 0
    box = layer_box(layer, frame, with_head=False)
    if box is None:
        return layer
    x0, y0, x1, y1 = box
    m = alpha & (lum > 45)
    m &= (np.mgrid[0:64, 0:64][1] >= x0 - 1) & (np.mgrid[0:64, 0:64][1] < x1 + 1)
    if m.sum() < 10:
        return layer
    gy, gx = np.mgrid[0:64, 0:64]
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    dx, dy = (gx + 0.5 - cx) / max(1.0, (x1 - x0) / 2.0), (gy + 0.5 - cy) / max(1.0, (y1 - y0) / 2.0)
    factor = 1.0 + strength * 0.2 * np.clip(-(dx + dy) / 1.4, -1, 1)
    inner = ndimage.binary_erosion(alpha)
    factor = np.where(m & ~inner, factor * 0.85, factor)
    if way == 0:
        rx = int(math.floor(cx))
        rows = (gy < y0 + 0.62 * (y1 - y0))
        # a seam down the middle of the back (a dark line, as Tibia draws the joins of plates), lit on its left
        factor = np.where(m & rows & (gx == rx) & inner, factor * (1 - 0.32 * strength), factor)
        factor = np.where(m & rows & (gx == rx - 1) & inner, factor * (1 + 0.15 * strength), factor)
    else:
        for x in range(int(x0 + 0.15 * (x1 - x0)), int(math.ceil(x1 - 0.15 * (x1 - x0)))):
            col = np.nonzero(m[:, x])[0]
            if len(col) < 4:
                continue
            top = col.min()
            if inner[top + 1, x]:
                factor[top + 1, x] *= 1 + 0.15 * strength
            if inner[top + 2, x]:
                factor[top + 2, x] *= 1 - 0.27 * strength
    rgb[m] = shade_like(rgb[m], factor[m])
    out[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    return out


def flat_back(layer):
    """whether a helmet's back is one flat colour (its brightness hardly varies)"""
    rgb = layer[..., :3].astype(float)
    m = (layer[..., 3] > 0) & (value(rgb) > 45)
    if m.sum() < 10:
        return False
    v = luma(rgb[m])
    return float(v.std() / max(1.0, v.mean())) < FLAT


FLAT = 0.33  # under this spread of brightness (over its mean), a helmet's back is flat


class Protruding:
    """a head item (an archetype of this module or another engine's) with the parts that stick out of its icon laid
    on it in every way (lay_parts). scale: icon pixels to screen pixels (else the drawn helmet's width facing
    south over the icon's dome)"""

    relief = False  # back_relief facing north and west (a flat back)
    wings = False  # its side parts are wings: seen from the side, broader than horns

    def __init__(self, sprites, inner, parts, scale=None, cut_sticking=False, ways=(0, 1, 2, 3)):
        self.inner, self.sprites, self.icon_parts = inner, sprites, parts
        self.entry = getattr(inner, "entry", None)
        self.key, self.item_id, self.name = inner.key, inner.item_id, inner.name
        self.slot = "head"
        self.archetype = getattr(inner, "archetype", "hand made") + " + parts"
        self.on_top = {0: True, 1: True, 2: True, 3: True}
        self.cut_sticking, self.ways = cut_sticking, ways
        self._scale = scale
        self._baked = None

    def base(self, frame):
        if self.cut_sticking and hasattr(self.inner, "painted"):
            return self.inner.painted(frame)  # the donor's helm without its horns redrawn facing east and west
        if hasattr(self.inner, "frame"):
            return self.inner.frame(frame)
        import paperdoll
        from paperdoll_head_icon import body_for
        return paperdoll.draw_item(body_for(self.sprites), self.inner, frame)

    def box(self, frame, layer):
        """the helmet's box in a frame: a donor's dome (the hybrid engine), else the drawn layer's"""
        if self.cut_sticking:
            from paperdoll_head_hybrid import core_box, donor
            return core_box(donor(self.sprites, self.inner.kind, frame))
        return layer_box(layer, frame)

    def baked(self):
        if self._baked is None:
            if not self.icon_parts:
                self._baked = []
                return self._baked
            scale = self._scale
            stand = (2, False, 0, False)
            x0, y0, x1, y1 = self.box(stand, self.base(stand))
            if scale is None:
                scale = (x1 - x0) / max(4.0, self.icon_parts.core_width)
            self._baked = self.icon_parts.baked(scale, head=(x1 - x0, y1 - y0))
        return self._baked

    def frame(self, frame):
        layer = self.base(frame)
        if self.cut_sticking:
            # the donor's own horns go: the icon's parts take their place
            from paperdoll_head_hybrid import donor
            d = donor(self.sprites, self.inner.kind, frame)
            cut = d["sticking"] & ~d["core"]
            cut = ndimage.binary_dilation(cut, structure=np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]])) & d["helm"] \
                & ~(d["core"] & ~d["edge"])
            layer = layer.copy()
            layer[cut] = 0
        if self.relief and frame[0] in (0, 3):
            layer = back_relief(layer, frame)
        return lay_parts(layer, frame, self.baked(), box=self.box(frame, layer), ways=self.ways,
                         wings=self.wings)


# Which helmet engine draws what, picked side by side on the same helmets (all five engines against this
# module's own drawing): the hybrid (an official helmet's shape painted with the item's pixels) for horns,
# the example-based one (the nearest official headgear worn on an outfit) for dragons, the golden helmet,
# jesters and werewolves, the icon raised in 3D for skulls; the rest stays with the archetypes below, with what
# sticks out of the icon laid on them (winged helmets: the wings donor's pot helm sat askew on the head and its
# wings were bigger than it; the helmets of the ancients: their icon raised in 3D was a jumble facing east)
RELIEF_NAMES = ("golden helmet",)  # example helmets whose back gets back_relief (the Golden's back is smooth)
OWN_HORNS = ("krimhorn",)  # hybrid helmets drawn with their icon's own horns instead of the donor's
HYBRID_NAMES = ("viking", "horned", "devil", "krimhorn", "ragnir", "antler",
                "maliceforged", "hellstalker")
PAIRS_NAMES = ("dragon scale helmet", "golden helmet", "jester", "werewolf", "mystic turban")
ICON3D_NAMES = ("skull helmet",)


def other_engine(sprites, entry, pal):
    """the helmet drawn by another engine, when one of them is the better for it, else None"""
    name = entry["name"]
    try:
        if any(key in name for key in HYBRID_NAMES):
            import paperdoll_head_hybrid
            item = paperdoll_head_hybrid.choose_helmet(sprites, entry, pal)
            if item is not None and words(name, *OWN_HORNS):
                # its icon's horns are not the donor's: a pole on top, straight spikes at the sides
                parts = IconParts(icon(sprites, entry["id"]))
                if parts:
                    return Protruding(sprites, item, parts, cut_sticking=True)
            if item is not None:
                return item
        if any(key in name for key in PAIRS_NAMES) and "enchanted" not in name:
            import paperdoll_head_pairs
            item = paperdoll_head_pairs.choose_helmet(sprites, entry, pal)
            if item is not None and any(key in name for key in RELIEF_NAMES):
                # the example's back reads as one smooth blob: a ridge and its light drawn on it
                out = Protruding(sprites, item, IconParts.empty())
                out.relief, out.archetype = True, item.archetype
                return out
            if item is not None:
                return item
        if any(key in name for key in ICON3D_NAMES):
            import paperdoll_head_icon
            item = paperdoll_head_icon.choose_helmet(sprites, entry, pal)
            if item is not None:
                return item
    except Exception:  # an engine that fails on an item leaves it to the archetypes
        return None
    return None


# icons whose dome is a band between big wings or horns thicker than it: the dome is the middle columns
# (the half width, and the drawn dome's width in head widths: the regalia's skull is small between its horns)
CORE_HALF = {"charmer's tiara": (0.3, 1.0), "arcanomancer regalia": (0.2, 0.62),
             "rusty winged helmet": (0.22, 1.0)}  # (its wings, seen in perspective, start well inside its box)
PART_DECOR = {"horns", "horns_up", "wings", "spike", "lamp", "unihorn"}


def with_parts(sprites, entry, item):
    """the item with what sticks out of its icon laid on it (Protruding), or the item as it is when its icon has
    nothing sticking out (or the archetype draws it already: hats, caps, hoods, wraps)"""
    if not isinstance(item, (ClosedHelmet, OpenHelmet, Mask, Circlet)) or isinstance(item, Glasses):
        return item
    name = entry["name"]
    if isinstance(item, Mask) and words(name, *BEAK_WORDS):
        snout = snout_of(icon(sprites, entry["id"]))
        if snout is not None:
            item.sprites = sprites
            return Beaked(item, snout, HEAD_PIXELS / 24.0)
    circlet = isinstance(item, Circlet)
    if circlet and name not in CORE_HALF:
        return item  # a crown's points, a wreath's flowers, a headdress's feathers: its stamp shows them as they are
    feats = getattr(item, "feats", set())
    half, wide = CORE_HALF.get(name, (None, 1.0))
    if half is None and words(name, "wing", "winged") and not circlet:
        half = 0.3  # a winged helmet's wings are as thick as its dome where they leave it: the dome is its middle
    parts = IconParts(icon(sprites, entry["id"]), core_half=half, sides=True,
                      top=not circlet and "plume" not in feats, narrow_top=not circlet,
                      accent_horns=words(name, *HORN_WORDS, "demon", "fang"), symmetric=not words(name, "broken"))
    if circlet:
        parts.parts = [p for p in parts.parts if p["count"] >= 12]
    if words(name, "wing", "winged") and not circlet:
        ys, xs = np.nonzero(np.array(icon(sprites, entry["id"]).convert("RGBA"))[..., 3] > 0)
        parts.even_sides((xs.min() + xs.max() + 1) / 2.0)
    relief = False
    if not circlet and not isinstance(item, Mask):
        import paperdoll
        from paperdoll_head_icon import body_for
        relief = flat_back(paperdoll.draw_item(body_for(sprites), item, (0, False, 0, False)))
    if not parts and not relief:
        return item
    if parts:
        # the parts replace the strokes the archetype would draw for them
        item.feats = set(feats) - PART_DECOR
        item.auto = False
    scale = None
    if circlet:
        item.without(parts, wide)
        scale = 1.0 / item.layout(body_radii())[0]
    out = Protruding(sprites, item, parts, scale=scale)
    out.relief = relief
    out.wings = words(name, *WING_WORDS) and not circlet
    if not parts:
        out.archetype = getattr(item, "archetype", "?")
    return out


def body_radii():
    from paperdoll_head_hybrid import body_joints
    return body_joints()[0]


def hand_made_with_parts(sprites, entry):
    """a helmet drawn by hand in paperdoll.py, its own strokes for what sticks out (fins) replaced by its icon's
    parts laid on it in every way (the hand-made fins went missing facing north)"""
    import paperdoll
    cls = paperdoll.HAND_MADE[entry["id"]]
    finless = type(cls.__name__ + "Dome", (cls,), {"extras": lambda self, joints, radii, way: []})
    item = finless(sprites)
    item.entry = entry
    item.archetype = "hand made"
    parts = IconParts(icon(sprites, entry["id"]))
    return Protruding(sprites, item, parts) if parts else cls(sprites)


def choose(sprites, entry, pal):
    if entry["id"] == 3387:
        return hand_made_with_parts(sprites, entry)
    import paperdoll_head_cone
    import paperdoll_head_glasses
    import paperdoll_head_miner
    import paperdoll_head_ring
    for module in (paperdoll_head_ring, paperdoll_head_miner, paperdoll_head_glasses, paperdoll_head_cone):
        item = module.choose(sprites, entry)
        if item is not None:
            return item
    return with_parts(sprites, entry, choose_item(sprites, entry, pal))


def choose_item(sprites, entry, pal):
    name = entry["name"]
    item = other_engine(sprites, entry, pal)
    if item is not None:
        return item
    if words(name, "monocle"):
        return Monocle(sprites, entry)
    if words(name, "monocle", "goggles", "spectacles", "glasses"):
        return Glasses(sprites, entry, pal)
    if words(name, "crown", "tiara", "circlet", "diadem", "headband", "wreath", "halo", "laurel", "regalia",
             "headdress") \
            and not words(name, "helmet", "helm"):
        return Circlet(sprites, entry, pal)
    if words(name, "bandana"):
        return Wrap(sprites, entry, pal)
    if words(name, "demonfang"):
        return ClosedHelmet(sprites, entry, pal)  # a headpiece like the dreadfire's of its set, not a face mask
    if words(name, "mask", "veil", "visage", "mengu"):
        return Mask(sprites, entry, pal)
    if words(name, "turban"):
        return Turban(sprites, entry, pal)
    if words(name, "jester"):
        return Cap(sprites, entry, pal)
    if words(name, "hat", "tricorn", "fedora", "sombrero", "beret") or words(name, "brass helmet"):
        hat = Hat(sprites, entry, pal) if not words(name, "brass helmet") else None
        if hat is None or hat.kind() == "cone":
            info = brim_of(icon(sprites, entry["id"]))
            if info is not None and info["ratio"] >= 1.4:
                return BrimHat(sprites, entry, info)
        if hat is not None:
            return hat
    if words(name, "cape", "cowl", "hood"):
        return Hood(sprites, entry, pal)
    if words(name, "earmuff", "earmuffs"):
        return Cap(sprites, entry, pal)
    if words(name, "cap", "wig", "hair"):
        return Wrap(sprites, entry, pal) if not words(name, "mage's") else Hood(sprites, entry, pal)
    if words(name, "hood", "cowl", "coif", "gugel", "scarf", "shroud", "whispers", "bonehood", "cape"):
        return Hood(sprites, entry, pal)
    if words(name, "helmet", "helm", "casque", "visor", "head", "headguard", "headpiece", "galea", "skullguard",
             "crest", "spangenhelm"):
        if face_opening(sprites, entry["id"]):
            if pal["material"] == "metal":
                helmet = OpenHelmet(sprites, entry, pal)
                helmet.opening = True
                return helmet
            return Hood(sprites, entry, pal)
        if dark_middle(sprites, entry["id"]):
            return ClosedHelmet(sprites, entry, pal)
        return OpenHelmet(sprites, entry, pal)
    if pal["material"] == "metal":
        return OpenHelmet(sprites, entry, pal)
    return Hood(sprites, entry, pal)
