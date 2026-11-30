# Paper doll: a pointed hat whose icon shows it lying (a party hat: a long cone, its point off to the side; see
# paperdoll_head.py). Laid upright on the head as it is, it lay across the head like a horn. Here it stands: a cone
# on the head, its round base at the brow (a flat ellipse a little narrower than the head), its point about a head
# above, leaning back a little, and every point of it coloured from the icon's own cone at the same place along and
# across it (the icon's long axis read from its pixels), so its stripes and spots go round it; the base's rim
# darker; what hangs from the icon's point (a party hat's tassel) a bob of its colour on the point. Seen from behind
# and from the west, mirrored.
import math

import numpy as np
from scipy import ndimage

from paperdoll_kit import icon, shade_like
from outfit_parts import luma

OPENING = 0.25  # the share of the icon's cone, from its base, that shows the hat's dark inside


def lying_cone(picture):
    """the icon read as a long cone lying on its side: its axis (base point, tip point), its half width along it, or
    None when it stands (or is not long)"""
    a = np.array(picture.convert("RGBA")).astype(float)
    alpha = a[..., 3] > 0
    if alpha.sum() < 30:
        return None
    # its body without what is thin (a string, a tassel's cord)
    body = ndimage.binary_opening(alpha, structure=np.ones((3, 3)))
    if body.sum() < 0.5 * alpha.sum():
        body = alpha
    lab, n = ndimage.label(body)
    if n > 1:
        body = lab == 1 + int(np.argmax(ndimage.sum(body, lab, range(1, n + 1))))
    ys, xs = np.nonzero(body)
    pts = np.stack([xs + 0.5, ys + 0.5], 1)
    mean = pts.mean(0)
    w, v = np.linalg.eigh(np.cov((pts - mean).T))
    axis = v[:, 1]
    tilt = math.degrees(math.atan2(axis[0], -axis[1]))
    tilt = (tilt + 90) % 180 - 90
    if w[1] < 3.0 * w[0] or abs(tilt) < 20:
        return None
    along = (pts - mean) @ axis
    perp = np.array([-axis[1], axis[0]])
    across = (pts - mean) @ perp
    lo, hi = along.min(), along.max()
    # the base: the end with the hat's dark opening (the tip's end has its cord and tassel, as wide)
    k = max(2, int(0.2 * len(along)))
    order = np.argsort(along)
    lum = luma(a[ys, xs, :3])
    if lum[order[:k]].mean() > lum[order[-k:]].mean():
        axis, perp, along, across = -axis, -perp, -along, -across
        lo, hi = -hi, -lo
    base, tip = mean + axis * lo, mean + axis * hi
    bins = 12
    half = np.zeros(bins)
    centre = np.zeros(bins)
    t = (along - lo) / max(1e-6, hi - lo)
    for i in range(bins):
        m = (t >= i / bins) & (t <= (i + 1) / bins)
        if m.any():
            half[i] = max(0.5, (across[m].max() - across[m].min()) / 2.0)
            centre[i] = (across[m].max() + across[m].min()) / 2.0
    return {"base": base, "tip": tip, "axis": axis, "perp": perp, "half": half, "centre": centre, "alpha": alpha,
            "body": body, "rgb": a[..., :3]}


class ConeHat:
    slot = "head"
    archetype = "cone hat"

    def __init__(self, sprites, entry, cone):
        self.sprites, self.entry, self.cone = sprites, entry, cone
        self.key = "item_%d" % entry["id"]
        self.item_id, self.name = entry["id"], entry["name"]
        self.on_top = {0: True, 1: True, 2: True, 3: True}
        rgb, alpha = cone["rgb"], cone["alpha"]
        lit = alpha & (rgb.max(-1) >= 45)
        _, (iy, ix) = ndimage.distance_transform_edt(~lit, return_indices=True)
        self.filled = rgb[iy, ix]
        # the bob on the point: the colour of what the icon has beyond its cone's body (its tassel), else its tip's
        extra = lit & ~ndimage.binary_dilation(cone["body"], iterations=1)
        self.bob = np.median(rgb[extra], 0) if extra.sum() >= 3 else self.sample(0.0, 0.98)

    def sample(self, u, t):
        """the icon's colour at t along its cone (0 base, 1 tip) and u across it (-1 to 1)"""
        c = self.cone
        bins = len(c["half"])
        i = int(np.clip(t * bins, 0, bins - 1))
        p = c["base"] + c["axis"] * t * np.linalg.norm(c["tip"] - c["base"]) \
            + c["perp"] * (c["centre"][i] + u * c["half"][i] * 0.9)
        x = int(np.clip(math.floor(p[0]), 0, self.filled.shape[1] - 1))
        y = int(np.clip(math.floor(p[1]), 0, self.filled.shape[0] - 1))
        return self.filled[y, x]

    def frame(self, frame):
        from paperdoll_head_hybrid import head_frame
        way = frame[0]
        head, _, up, side, a, b = head_frame(frame)
        out = np.zeros((64, 64, 4), np.uint8)
        c = head + up * (a * 0.4)
        rx = b - 0.2
        ry = rx * 0.4
        height = 1.9 * a
        lean = {2: -1.0, 1: -1.5, 0: 1.0, 3: 1.5}[way]  # the point a little back from the face
        apex = np.array([c[0] + lean, c[1] - height])
        gy, gx = np.mgrid[0:64, 0:64]
        X, Y = gx + 0.5 - c[0], gy + 0.5 - c[1]
        # the cone: between the base ellipse's front half and the apex
        t = np.clip(-Y / height, 0, 1)
        axis_x = c[0] + lean * t - c[0]
        half = rx * (1 - t)
        side_x = X - axis_x
        cone = (Y <= 0) & (Y >= -height) & (np.abs(side_x) <= half + 0.3)
        base = (X / rx) ** 2 + (Y / ry) ** 2 <= 1.0
        hat = cone | base
        flip = way in (0, 3)
        colour = np.zeros((64, 64, 3))
        for y, x in zip(*np.nonzero(hat)):
            u = float(np.clip(side_x[y, x] / max(0.6, half[y, x]), -1, 1))
            # the icon's cone from above its dark opening (the inside of the hat) to its point
            tt = OPENING + (1 - OPENING) * float(t[y, x])
            if base[y, x] and Y[y, x] > 0:
                # the base's front half: the icon's lowest band of the outside, round the head
                tt = OPENING
                u = float(np.clip(X[y, x] / rx, -1, 1))
            colour[y, x] = self.sample(-u if flip else u, tt)
        # lit from the upper left, the rim of its base darker
        light = 1.0 + 0.2 * np.clip(-side_x / np.maximum(half, 0.6), -1, 1)
        rim = base & (Y > 0) & ~np.roll(base, -1, 0)
        light = np.where(rim, light * 0.7, light)
        colour[hat] = shade_like(colour[hat], light[hat])
        out[hat, :3] = np.clip(colour[hat], 0, 255).astype(np.uint8)
        out[hat, 3] = 255
        # the bob on the point
        bx, by = int(math.floor(apex[0])), int(math.floor(apex[1]))
        bob = np.zeros((64, 64), bool)
        for dx, dy, k in ((0, -1, 1.25), (1, -1, 1.0), (0, 0, 1.0), (1, 0, 0.75)):
            if 0 <= bx + dx < 64 and 0 <= by + dy < 64:
                out[by + dy, bx + dx, :3] = np.clip(shade_like(self.bob[None], np.array([k]))[0], 0, 255)
                out[by + dy, bx + dx, 3] = 255
                bob[by + dy, bx + dx] = True
        every = hat | bob
        line = ndimage.binary_dilation(every, structure=np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]])) & ~every
        out[line, :3] = 0
        out[line, 3] = 255
        return out


def choose(sprites, entry):
    from paperdoll_kit import words
    # a pointed hat (as Hat.kind calls one), not a jester's cap or a wide straw cone
    if not words(entry["name"], "witch", "wizard", "pointed", "mage", "magician", "party", "santa", "candy",
                 "ferumbras", "odd", "batwing"):
        return None
    cone = lying_cone(icon(sprites, entry["id"]))
    return ConeHat(sprites, entry, cone) if cone is not None else None
