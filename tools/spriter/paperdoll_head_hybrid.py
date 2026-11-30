# Helmets on the paper doll body, the hybrid way: the SHAPE and the LIGHT of a
# helmet some official outfit wears (its silhouette, its visor, the brightness
# of every pixel, in all 72 frames), painted with the item's OWN colours and
# pattern (its sprite).
#
# Every official outfit is drawn on the Citizen's skeleton (fit_body.py), so a
# donor's helmet sits on our body's head frame by frame. The donors:
#   closed   Warmaster 335, addon 2: a closed helm with a visor
#   round    Retro Knight 970: the helm of its head colour, a round closed helm
#   crest    Arena Champion 884, addon 2: a helm with a crest
#   horns    Knight 131, addon 2: a helm with horns out and up
#   bighorns Doom Knight 1713, addon 2: a helm with big curled horns
#   wings    Makeshift Warrior 1042, addon 2: a pot helm with wings
# An item takes the donor that fits its name and sprite (choose_helmet); hats,
# crowns, hoods and masks are left to paperdoll_head.py (None).
#
# Painting: the item's sprite is split in colour groups (each a ramp, darkest
# first) and stamped upright over the donor's helm (its front facing south and
# east, a back without the visor facing north and west); each pixel takes its
# group's ramp at a tone from the donor's own brightness there (the official
# volume) nudged by its brightness in the sprite (the item's pattern). The
# donor's dark lines and visor stay dark, its horns, wings and crest take the
# colours of what sticks out of the item's sprite. Tibia's outline is redrawn.
import numpy as np
from PIL import Image
from scipy import ndimage

from outfit_parts import FRAMES, HEAD as MASK_HEAD, frame_of, luma, mask_labels
from paperdoll_kit import clusters, icon, ramp_of, words

DONORS = {
    "closed": (335, 2),
    "round": (970, 0),
    "crest": (884, 2),
    "horns": (131, 2),
    "bighorns": (1713, 2),
    "wings": (1042, 2),
}
_BODY = {}


def body_joints(body_json="tibia-body.json"):
    if "joints" not in _BODY:
        import os
        from fit_body import load
        path = body_json if os.path.isabs(body_json) else os.path.join(os.path.dirname(os.path.abspath(__file__)), body_json)
        _BODY["radii"], _BODY["joints"] = load(path)
    return _BODY["radii"], _BODY["joints"]


def head_frame(frame):
    """the fitted head of a frame: centre, up (neck to head), across, radii along and across"""
    radii, joints = body_joints()
    j = joints[frame]
    head, neck = np.array(j["head"], float), np.array(j["neck"], float)
    up = (head - neck) / max(1e-6, np.linalg.norm(head - neck))
    return head, neck, up, np.array([-up[1], up[0]]), radii["head_a"], radii["head_b"]


_DONOR_CACHE = {}


def donor(sprites, kind, frame):
    """the donor's helm in one frame: rgba (64x64x4 uint8), luma, and its parts: helm, core (on the head),
    sticking (horns, wings, crest), ink (outline and dark lines, the visor).

    Mounted, a donor's helm may sit a pixel or two off our body's head where it sits right on foot (the Knight's
    horned helm facing north and west: the hair showed under it): it is moved to where it is on the head on foot,
    in the same way and step"""
    key = (kind, frame)
    if key in _DONOR_CACHE:
        return _DONOR_CACHE[key]
    out = _donor(sprites, kind, frame)
    if frame[3]:
        def offset(d, f):
            ys, xs = np.nonzero(d["core"])
            if len(xs) == 0:
                return None
            head = head_frame(f)[0]
            return np.array([xs.mean() - head[0], ys.mean() - head[1]])

        foot = tuple(frame[:3]) + (False,)
        a, b = offset(donor(sprites, kind, foot), foot), offset(out, frame)
        if a is not None and b is not None:
            shift = np.round(a - b).astype(int)
            if np.abs(shift).max() >= 1:
                out = _donor(sprites, kind, frame, shift=(int(shift[0]), int(shift[1])))
    _DONOR_CACHE[key] = out
    return out


def shifted(picture, shift):
    """a 64x64 picture moved by (dx, dy) pixels, what leaves it dropped"""
    dx, dy = shift
    if (dx, dy) == (0, 0):
        return picture
    moved = np.zeros_like(picture)
    moved[max(0, dy):64 + min(0, dy), max(0, dx):64 + min(0, dx)] = \
        picture[max(0, -dy):64 + min(0, -dy), max(0, -dx):64 + min(0, -dx)]
    return moved


def _donor(sprites, kind, frame, shift=(0, 0)):
    look, addon = DONORS[kind]
    picture = shifted(np.array(frame_of(sprites, look, frame, addon=addon)).astype(np.float32), shift)
    alpha = picture[..., 3] > 0
    if kind == "round":
        labels = shifted(np.asarray(mask_labels(frame_of(sprites, look, frame, addon=0, layer=1))), shift)
        helm = alpha & (labels == MASK_HEAD)
        # its outline: the dark pixels around it
        ring = ndimage.binary_dilation(helm, iterations=1) & alpha & ~helm & (luma(picture[..., :3]) < 70)
        helm = helm | ring
    else:
        helm = alpha.copy()
    head, neck, up, side, ra, rb = head_frame(frame)
    gy, gx = np.mgrid[0:64, 0:64]
    p = np.stack([gx + 0.5, gy + 0.5], -1)
    rel = p - neck
    above = rel @ up > -1.0  # nothing below the neck
    near = np.linalg.norm(p - head, axis=-1) < (ra + rb) * 1.35 + 7
    helm &= above & near
    l = luma(picture[..., :3])
    rh = (p - head)
    u, v = rh @ up, rh @ side
    near_head = (u / (ra + 3.0)) ** 2 + (v / (rb + 3.0)) ** 2 <= 1.0
    # the helm's own pieces: those touching the head (a weapon or a feather on the shoulder falls away)
    lab, n = ndimage.label(helm, structure=np.ones((3, 3)))
    if n:
        keep = np.zeros_like(helm)
        for i in range(1, n + 1):
            piece = lab == i
            if (piece & near_head).any():
                keep |= piece
        helm = keep
    # its dome: what is left of it once thin parts (horns, wings, a crest) are opened away
    core = ndimage.binary_opening(helm, structure=np.ones((3, 3)), iterations=2)
    lab, n = ndimage.label(core)
    if n > 1:
        sizes = ndimage.sum(core, lab, range(1, n + 1))
        core = lab == (1 + int(np.argmax(sizes)))
    if core.sum() < 12:
        core = helm & near_head
    core = helm & ndimage.binary_dilation(core, iterations=1)
    sticking = helm & ~core
    edge = helm & ~ndimage.binary_erosion(helm)
    # outline and dark lines (a visor): dark for this donor, which may be a dark helm all over
    ref = float(np.median(l[helm])) if helm.any() else 128.0
    ink = helm & (((l < 52) & edge) | (l < min(52.0, 0.42 * ref)))
    return {"rgba": picture.astype(np.uint8), "luma": l, "helm": helm, "core": core, "sticking": sticking,
            "ink": ink, "edge": edge}


class Skin:
    """an item's sprite as colour groups (ramps) and an upright stamp: front and back (the back: the visor and
    other dark middle pixels filled with the colours around them)"""

    def __init__(self, sprites, item, groups=4):
        a = np.array(icon(sprites, item)).astype(np.float32)
        alpha = a[..., 3] > 0
        rgb = a[..., :3]
        l = luma(rgb)
        edge = alpha & ~ndimage.binary_erosion(alpha)
        body = alpha & ~(edge & (l < 45))  # the outline peeled off
        if body.sum() < 12:
            body = alpha
        # its core (the dome) and what sticks out (horns, wings, a crest): an opening takes thin parts away
        core = ndimage.binary_opening(body, structure=np.ones((3, 3)), iterations=2)
        if core.sum() < 0.3 * body.sum():
            core = ndimage.binary_opening(body, structure=np.ones((3, 3)), iterations=1)
        if core.sum() < 0.3 * body.sum():
            core = body
        lab, n = ndimage.label(core)
        if n > 1:
            sizes = ndimage.sum(core, lab, range(1, n + 1))
            core = lab == (1 + int(np.argmax(sizes)))
        sticking = body & ~ndimage.binary_dilation(core, iterations=1)
        ys, xs = np.nonzero(core)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        self.box = (x0, y0, x1, y1)
        pixels = rgb[body & (l >= 30)]
        if len(pixels) < 8:
            pixels = rgb[alpha]
        k = 4 if len(pixels) > 60 else 3
        labels, _ = clusters(pixels, k)
        self.ramps = []
        means = []
        for g in range(k):
            group = pixels[labels == g]
            if len(group) < 3:
                self.ramps.append(None)
                means.append(None)
                continue
            self.ramps.append(ramp_of(group))
            gl = luma(group)
            means.append((float(gl.mean()), float(gl.std() + 6)))
        self.means = means
        # every icon pixel's group: the nearest group centre in colour
        centres = np.array([np.median(pixels[labels == g], 0) if (labels == g).any() else np.array([1e6] * 3) for g in range(k)])
        flat = rgb.reshape(-1, 3)
        group = np.argmin(((flat[:, None, :] - centres[None]) ** 2).sum(-1), 1).reshape(rgb.shape[:2])
        # the front: the core's pixels; the back: the dark middle filled from around
        dark = core & (l < 55) & ndimage.binary_erosion(core, iterations=1)
        filled_back = rgb.copy()
        if dark.any() and (core & ~dark).any():
            _, (iy, ix) = ndimage.distance_transform_edt(~(core & ~dark), return_indices=True)
            filled_back[dark] = rgb[iy[dark], ix[dark]]
        group_back = np.argmin(((filled_back.reshape(-1, 3)[:, None, :] - centres[None]) ** 2).sum(-1), 1).reshape(rgb.shape[:2])
        # every point of the box coloured by the core's nearest pixel
        _, (cy, cx) = ndimage.distance_transform_edt(~core, return_indices=True)
        self.front = (rgb[cy, cx], group[cy, cx], (l < 55)[cy, cx] & core[cy, cx])
        self.back = (filled_back[cy, cx], group_back[cy, cx], np.zeros(core.shape, bool))
        # what sticks out: its colours (or the lightest group's when there is none)
        if sticking.sum() >= 4:
            sp = rgb[sticking & (l >= 35)]
            self.sticking_ramp = ramp_of(sp) if len(sp) >= 4 else ramp_of(rgb[sticking])
        else:
            light = max((g for g in range(k) if self.ramps[g] is not None), key=lambda g: self.means[g][0])
            self.sticking_ramp = self.ramps[light]
        self.sticking_share = float(sticking.sum()) / max(1.0, float(body.sum()))
        darkest = np.min([r[0] for r in self.ramps if r is not None], axis=0)
        self.dark_ink = np.clip(darkest * 0.35 + np.array([26.0, 24.0, 28.0]) * 0.65, 0, 60)  # near black, a hint of the item
        self.luma = l

    def sample(self, u, v, back):
        x0, y0, x1, y1 = self.box
        x = np.clip((x0 + u * (x1 - x0)).astype(int), x0, x1 - 1)
        y = np.clip((y0 + v * (y1 - y0)).astype(int), y0, y1 - 1)
        rgb, group, dark = self.back if back else self.front
        return rgb[y, x], group[y, x], dark[y, x], self.luma[y, x]


def rank01(values):
    order = np.argsort(np.argsort(values))
    return (order + 0.5) / max(1, len(values))


class HybridHelmet:
    """a helmet layer: the donor's shape and light, the item's colours"""

    def __init__(self, sprites, entry, kind):
        self.sprites, self.entry, self.kind = sprites, entry, kind
        self.key = "item_%d" % entry["id"]
        self.item_id, self.name, self.slot = entry["id"], entry["name"], entry["slot"]
        self.archetype = "helmet (official %s)" % kind
        self.on_top = {0: True, 1: True, 2: True, 3: True}
        self.skin = Skin(sprites, entry["id"])

    # facing east and west the donors' horns are drawn as a tall thin hook over the head, unlike the short horns
    # spread to the sides facing south: there they are redrawn from the south frame's horns (paperdoll_head.lay_parts:
    # the near horn, as tall as in front, its reach turned backward)
    SIDE_FROM_FRONT = ("horns", "bighorns")

    def frame(self, frame):
        way = frame[0]
        if self.kind not in self.SIDE_FROM_FRONT or way not in (1, 3):
            return self.painted(frame)
        from paperdoll_head import lay_parts
        layer = self.painted(frame)
        d = donor(self.sprites, self.kind, frame)
        cut = d["sticking"] & ~d["core"]
        cut = ndimage.binary_dilation(cut, structure=np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]])) & d["helm"] & ~(d["core"] & ~d["edge"])
        return lay_parts(layer, frame, self.front_parts(frame), box=core_box(d), cut=cut)

    def front_parts(self, frame):
        """the horns of the south frame at the same step: Parts (paperdoll_head) measured on the donor's dome"""
        from paperdoll_head import Part
        south = (2,) + tuple(frame[1:])
        d = donor(self.sprites, self.kind, south)
        layer = self.painted(south)
        x0, y0, x1, y1 = core_box(d)
        stick = d["sticking"] & ~d["core"] & (luma(layer[..., :3].astype(np.float32)) >= 40)
        lab, n = ndimage.label(stick, structure=np.ones((3, 3)))
        parts = []
        mid = (x0 + x1) / 2.0
        for i in range(1, n + 1):
            m = lab == i
            if m.sum() < 3:
                continue
            ys, xs = np.nonzero(m)
            if ys.mean() > y0 + 0.6 * (y1 - y0):
                continue
            # the root: its pixels nearest the dome
            dist = ndimage.distance_transform_edt(~d["core"])
            near = dist[ys, xs] <= dist[ys, xs].min() + 1.0
            rx, ry = float(xs[near].mean()) + 0.5, float(ys[near].mean()) + 0.5
            where = "left" if xs.mean() < mid else "right"
            offs = np.stack([xs - int(np.floor(rx)), ys - int(np.floor(ry))], 1)
            parts.append(Part(offs, layer[ys, xs, :3].astype(float), where,
                              ((rx - x0) / max(1.0, x1 - x0), (ry - y0) / max(1.0, y1 - y0)), ry - y0))
        return parts

    def painted(self, frame):
        d = donor(self.sprites, self.kind, frame)
        out = np.zeros((64, 64, 4), np.uint8)
        helm = d["helm"]
        if not helm.any():
            return out
        way = frame[0]
        back = way in (0, 3)
        skin = self.skin
        core = d["core"] & ~d["ink"]
        ys, xs = np.nonzero(d["core"] | d["ink"] & d["core"])
        if len(xs) == 0:
            ys, xs = np.nonzero(helm)
        x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
        colour = np.zeros((64, 64, 3))
        # the core: the sprite's group at that point, the donor's light for the tone
        cy, cx = np.nonzero(core)
        if len(cx):
            u = (cx + 0.5 - x0) / max(1, x1 - x0)
            v = (cy + 0.5 - y0) / max(1, y1 - y0)
            if way == 3:  # facing west, the side seen is the sprite's left half... mirrored for the back
                u = 1 - u
            rgb, group, dark, il = skin.sample(u, v, True)  # the item's colours without its own opening: the donor
            # brings its visor
            light = rank01(d["luma"][cy, cx])
            for g in np.unique(group):
                ramp = skin.ramps[g] if g < len(skin.ramps) else None
                pick = group == g
                if ramp is None:
                    colour[cy[pick], cx[pick]] = rgb[pick]
                    continue
                mean, std = skin.means[g]
                own = np.clip((il[pick] - mean) / std, -1.5, 1.5)
                level = (len(ramp) - 1) * np.clip(0.18 + 0.68 * light[pick] + 0.16 * own, 0, 1)
                colour[cy[pick], cx[pick]] = ramp[np.clip(np.round(level).astype(int), 0, len(ramp) - 1)]
        # horns, wings, crest: what sticks out of the item, lit by the donor
        st = d["sticking"] & ~d["ink"]
        sy, sx = np.nonzero(st)
        if len(sx):
            ramp = skin.sticking_ramp
            light = rank01(d["luma"][sy, sx])
            level = (len(ramp) - 1) * np.clip(0.15 + 0.8 * light, 0, 1)
            colour[sy, sx] = ramp[np.clip(np.round(level).astype(int), 0, len(ramp) - 1)]
        # the donor's dark lines and visor stay dark (in the item's darkest colour), its outline black
        ink = d["ink"]
        inner_ink = ink & ~d["edge"]
        colour[inner_ink] = skin.dark_ink
        colour[ink & d["edge"]] = (0, 0, 0)
        out[helm, :3] = np.clip(colour[helm], 0, 255).astype(np.uint8)
        out[helm, 3] = 255
        # Tibia's outline: the helm's own edge black where it meets nothing
        edge_px = helm & ~ndimage.binary_erosion(helm, structure=np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]]))
        out[edge_px, :3] = 0
        return out


def core_box(d):
    """the box of a donor's dome in a frame (x0, y0, x1, y1)"""
    ys, xs = np.nonzero(d["core"])
    if len(xs) == 0:
        ys, xs = np.nonzero(d["helm"])
    return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1


def kind_for(sprites, entry, pal=None):
    """which donor fits an item, or None when it is not a helmet this engine draws"""
    name = entry["name"]
    if entry["slot"] != "head":
        return None
    if words(name, "hat", "crown", "tiara", "circlet", "diadem", "headband", "bandana", "wreath", "hood", "cowl",
             "coif", "cap", "mask", "monocle", "goggles", "spectacles", "glasses", "turban", "wig", "hair",
             "scarf", "veil", "headdress", "cape"):
        return None
    if not words(name, "helmet", "helm", "casque", "galea", "headpiece", "headguard", "visor", "skull"):
        return None
    if words(name, "wing", "winged", "eagle", "falcon", "griffin", "gryphon"):
        return "wings"
    if words(name, "demon", "devil", "doom", "hell", "fiend", "malice"):
        return "bighorns"
    if words(name, "viking", "horn", "horned", "bull", "antler", "ragnir", "krimhorn"):
        return "horns"
    if words(name, "royal", "crusader", "legion", "crest", "crested", "plume", "champion"):
        return "crest"
    # a plain helm: paperdoll_head.py's stamp of the item reads better than any donor's dome
    return None


def choose_helmet(sprites, entry, pal=None, kind=None):
    """the hybrid helmet for an entry, or None (not a helmet this engine draws)"""
    kind = kind or kind_for(sprites, entry, pal)
    if kind is None:
        return None
    return HybridHelmet(sprites, entry, kind)
