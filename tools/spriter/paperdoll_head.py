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
import math

import numpy as np
from scipy import ndimage

from body_puppet import HEAD, TORSO
from paperdoll import Item, joint
from paperdoll_kit import Generic, IconTexture, icon, ramp_of, shade_like, words
from outfit_parts import luma

# the items drawn by hand in paperdoll.py that this module draws itself (paperdoll_kit.make): the steel helmet and
# the leather helmet read as their sprites here; the demon helmet's hand-made fins and T still read better
TAKES_HAND_MADE = {3351, 3355}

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

    def width_of(self, radii):
        return 2 * radii["head_b"] + {"crown": 2.2, "tiara": 2.0, "wreath": 2.4, "band": 1.6}[self.kind()]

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


# Which helmet engine draws what, picked side by side on the same helmets (all five engines against this
# module's own drawing): the hybrid (an official helmet's shape painted with the item's pixels) for horns and
# wings, the example-based one (the nearest official headgear worn on an outfit) for dragons, the golden
# helmet, jesters and werewolves, the icon raised in 3D for skulls and the helmets of the ancients; the rest
# stays with the archetypes below.
HYBRID_NAMES = ("viking", "horned", "devil", "winged", "krimhorn", "ragnir", "antler",
                "maliceforged", "hellstalker")
PAIRS_NAMES = ("dragon scale helmet", "draken", "golden helmet", "jester", "werewolf", "mystic turban")
ICON3D_NAMES = ("skull helmet", "helmet of the ancients")


def other_engine(sprites, entry, pal):
    """the helmet drawn by another engine, when one of them is the better for it, else None"""
    name = entry["name"]
    try:
        if any(key in name for key in HYBRID_NAMES):
            import paperdoll_head_hybrid
            item = paperdoll_head_hybrid.choose_helmet(sprites, entry, pal)
            if item is not None:
                return item
        if any(key in name for key in PAIRS_NAMES) and "enchanted" not in name:
            import paperdoll_head_pairs
            item = paperdoll_head_pairs.choose_helmet(sprites, entry, pal)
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


def choose(sprites, entry, pal):
    name = entry["name"]
    item = other_engine(sprites, entry, pal)
    if item is not None:
        return item
    if words(name, "monocle", "goggles", "spectacles", "glasses"):
        return Glasses(sprites, entry, pal)
    if words(name, "crown", "tiara", "circlet", "diadem", "headband", "wreath", "halo", "laurel", "regalia",
             "headdress") \
            and not words(name, "helmet", "helm"):
        return Circlet(sprites, entry, pal)
    if words(name, "bandana"):
        return Wrap(sprites, entry, pal)
    if words(name, "mask", "veil", "visage", "mengu"):
        return Mask(sprites, entry, pal)
    if words(name, "turban"):
        return Turban(sprites, entry, pal)
    if words(name, "jester"):
        return Cap(sprites, entry, pal)
    if words(name, "hat", "tricorn", "fedora", "sombrero", "beret"):
        return Hat(sprites, entry, pal)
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
