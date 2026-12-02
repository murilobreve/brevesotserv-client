# Paper doll x5 "legs3d": the legs and feet slots drawn as small 3D models posed by the body's skeleton.
#
# The idea: the fitted 2D puppet (tibia-body.json) gives every joint's place on the screen in all 72 frames. Tibia
# draws an oblique view (the ground as it is, height along the up-left diagonal: screen = (X - H, Y - H)), so a
# joint seen at (sx, sy) is anywhere on the ray (sx + H, sy + H, H); fixing the bone lengths (hip-knee, knee-ankle,
# ankle-toe) picks the point on that ray, and the facing way and the pose (walking, mounted) pick between the two
# answers. On that 3D skeleton each item is a few parametric solids, every one set from the item's icon:
#   trousers   tapered tubes over thigh and shin, a band over the hips and up the waist, a cuff at the hem;
#   shorts     the same, to the knee;
#   greaves    plate tubes, knee cops (a lens on the front of each knee), a fauld flare over the hips and a ridge
#              down the shin;
#   skirts     (kilts, loincloths, tabards; or a legs icon with no gap between its legs) a draped surface whose
#              every ring is the convex hull of the two legs' sections at that level, so it flares and swings with
#              the walk, its hem as long as the icon says;
#   boots      a shaft as tall as the icon's boot (paperdoll_legs.one_boot, shaft from its height), a foot from
#              heel to toe, a turned-down cuff, a dark sole; shoes are the same with no shaft.
# Every surface sample is lit (light from the upper left), snapped to a ramp of the icon's own colour family at
# that place of the icon (the icon is mapped on the solid: its rows down the leg, its columns across), splatted
# into a numpy z-buffer with the body's limbs as invisible occluders, and finished in Tibia's manner: whole tones,
# a darker line where one solid passes over another, a dark line against skin, a black outline against the
# background, lone pixels cleaned.
#
#   import paperdoll_x5_legs3d as L
#   layer = L.make_x5(sprites, entry)       # entry of paperdoll_kit.catalog, slot legs or feet; else None
#   picture = layer.frame((2, True, 3, False))   # 64x64x4 uint8; layer.on_top = {way: True} (over the body)
#   L.Rig(body).joints3d(frame)             # the 3D skeleton of one frame (world X east, Y south, H up)
#
# Interface: engine (make_x5). Runtime: some 1 to 2 s per item for all 72 frames (skirts and greaves the slower).
import math
import re

import numpy as np
from scipy import ndimage

from outfit_parts import FRAMES, luma

BODY_JSON = "/home/user/brevesotserv-client/tools/spriter/tibia-body.json"
FORWARD = {0: (0.0, -1.0, 0.0), 1: (1.0, 0.0, 0.0), 2: (0.0, 1.0, 0.0), 3: (-1.0, 0.0, 0.0)}
NEAR = {0: "r", 1: "r", 2: "l", 3: "l"}
UP = np.array([0.0, 0.0, 1.0])
VIEW = np.array([1.0, 1.0, 1.0]) / math.sqrt(3)  # toward the viewer: a point further along it is nearer
# the light: from above, a little from the north-west (the upper left of the screen), and toward the viewer
LIGHT = np.array([-0.55, -0.35, 1.0]) + 0.55 * VIEW
LIGHT = LIGHT / np.linalg.norm(LIGHT)
WAIST = 3.0
# the screen's x and y in the world (perpendicular to the view): to turn a world normal into the puppet's
EX = np.array([2.0, -1.0, -1.0]) / math.sqrt(6)
EY = np.array([-1.0, 2.0, -1.0]) / math.sqrt(6)  # how far up the torso a legs item reaches (pixels on the screen)

_STATE = {}
# the tones: "own" the icon's own families' ramps; "renderstyle" paperdoll_x5_renderstyle.to_tibia (official-like
# ramps, re-hued to the icon's colours); "auto" (default) renderstyle for metal legs (greaves read as steel and
# gold), own for cloth, leather and every boot (keeps the icon's colour: renderstyle darkens a light blue kilt to
# navy and silver steel boots to near black)
STYLE = "auto"


def project(p):
    """world (X, Y, H) -> screen x, y and depth (larger nearer)"""
    p = np.asarray(p, float)
    return p[..., 0] - p[..., 2], p[..., 1] - p[..., 2], p[..., 0] + p[..., 1] + p[..., 2]


def unproject(s, h):
    return np.array([s[0] + h, s[1] + h, h], float)


def body_of(sprites):
    """the paper doll body (paperdoll.Body), shared with paperdoll_all when it has one"""
    try:
        import paperdoll_all
        body = paperdoll_all._state.get("body")
        if body is not None:
            return body
    except Exception:
        pass
    if "body" not in _STATE:
        import paperdoll
        _STATE["body"] = paperdoll.Body(sprites, BODY_JSON)
    return _STATE["body"]


# ------------------------------------------------------------------ the 3D skeleton

def _min_length(off):
    a, b = off
    return a * a + b * b - (a + b) ** 2 / 3.0


class Rig:
    """the 3D legs of the fitted 2D puppet: bone lengths fixed over all frames, each joint put on its view ray"""

    def __init__(self, body):
        self.body = body
        need = {"thigh": [], "shin": [], "foot": []}
        for frame, j in body.joints.items():
            for side in "lr":
                for bone, (a, b) in (("thigh", ("hip", "knee")), ("shin", ("knee", "ankle")), ("foot", ("ankle", "toe"))):
                    off = np.asarray(j[side + "_" + b]) - np.asarray(j[side + "_" + a])
                    need[bone].append(math.sqrt(max(0.0, _min_length(off))))
        self.length = {k: float(np.percentile(v, 92)) for k, v in need.items()}
        self.length["foot"] = float(np.clip(np.median(need["foot"]), 2.0, 2.6))
        self.cache = {}

    @staticmethod
    def place(parent, screen, length, expect):
        """the point seen at `screen`, `length` away from `parent` (3D), the one along `expect` if two are"""
        ps = project(parent)
        a, b = screen[0] - ps[0], screen[1] - ps[1]
        # world offset (a + d, b + d, d): 3 d^2 + 2 (a + b) d + a^2 + b^2 - L^2 = 0
        A, B, C = 3.0, 2.0 * (a + b), a * a + b * b - length * length
        disc = B * B - 4 * A * C
        if disc <= 0:
            ds = [-B / (2 * A)]
        else:
            r = math.sqrt(disc)
            ds = [(-B - r) / (2 * A), (-B + r) / (2 * A)]
        best, score = None, -9
        for d in ds:
            off = np.array([a + d, b + d, d])
            sc = float(off @ expect) / max(1e-6, np.linalg.norm(off))
            if sc > score:
                best, score = off, sc
        return np.asarray(parent, float) + best

    def joints3d(self, frame):
        if frame in self.cache:
            return self.cache[frame]
        j = self.body.joints[frame]
        way, moving, phase, mounted = frame
        fwd = np.array(FORWARD[way])
        down = -UP
        hp = 12.0
        out = {"pelvis": unproject(j["pelvis"], hp), "neck": None}
        off = np.asarray(j["neck"]) - np.asarray(j["pelvis"])
        out["neck"] = out["pelvis"] + np.array([off[0], off[1], 0.0]) - (off[0] + off[1]) / 2.0 * np.array([1.0, 1.0, 1.0])
        if mounted:
            e_thigh, e_shin, e_foot = fwd + 0.35 * down, down + 0.25 * fwd, fwd + 0.4 * down
        else:
            e_thigh, e_shin, e_foot = down + 0.12 * fwd, down - 0.05 * fwd, fwd + 0.35 * down
        for side in "lr":
            hip = unproject(j[side + "_hip"], hp - 1.5)
            knee = self.place(hip, j[side + "_knee"], self.length["thigh"], e_thigh)
            ankle = self.place(knee, j[side + "_ankle"], self.length["shin"], e_shin)
            toe = self.place(ankle, j[side + "_toe"], self.length["foot"], e_foot)
            # a foot points the way the figure faces (the fitted toes wander): the fitted toe's screen place is
            # kept only as far as it agrees
            planned = ankle + self.length["foot"] * (fwd * 0.93 + down * 0.36)
            toe = 0.5 * toe + 0.5 * planned
            out.update({side + "_hip": hip, side + "_knee": knee, side + "_ankle": ankle, side + "_toe": toe})
        self.cache[frame] = out
        return out


def rig_of(body):
    key = ("rig", id(body))
    if key not in _STATE:
        _STATE[key] = Rig(body)
    return _STATE[key]


# ------------------------------------------------------------------ sampled solids

def frame_axes(d):
    d = d / max(1e-9, np.linalg.norm(d))
    ref = UP if abs(d @ UP) < 0.9 else np.array([1.0, 0.0, 0.0])
    e1 = np.cross(d, ref)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(d, e1)
    return d, e1, e2


class Samples:
    """surface samples: position, normal, u (0..1 across the icon), v (0..1 down the icon), part id, texture id,
    tone shift, occluder flag"""

    def __init__(self):
        self.chunks = []

    def add(self, pos, nrm, u, v, part, tex, shift=0.0, occluder=False):
        n = len(pos)
        if n == 0:
            return
        self.chunks.append((np.asarray(pos, float), np.asarray(nrm, float), np.broadcast_to(np.asarray(u, float), (n,)),
                            np.broadcast_to(np.asarray(v, float), (n,)), np.full(n, part, np.int32),
                            np.full(n, tex, np.int32), np.broadcast_to(np.asarray(shift, float), (n,)),
                            np.full(n, occluder, bool)))

    def arrays(self):
        cols = list(zip(*self.chunks))
        return [np.concatenate(c) for c in cols]


def tube(a, b, ra, rb, step=0.3, ang=None, tlim=(0.0, 1.0)):
    """a tapered tube a -> b: positions, normals, t along (0..1), phi around, and the screen-across unit (-1..1)"""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d, e1, e2 = frame_axes(b - a)
    length = float(np.linalg.norm(b - a))
    nt = max(2, int(length * (tlim[1] - tlim[0]) / step) + 2)
    nphi = ang or max(12, int(2 * math.pi * max(ra, rb) / step) + 1)
    t = np.linspace(tlim[0], tlim[1], nt)
    phi = np.linspace(0, 2 * math.pi, nphi, endpoint=False)
    T, P = np.meshgrid(t, phi, indexing="ij")
    T, P = T.ravel(), P.ravel()
    r = ra + (rb - ra) * T
    radial = np.cos(P)[:, None] * e1 + np.sin(P)[:, None] * e2
    pos = a + T[:, None] * (b - a) + r[:, None] * radial
    slope = (ra - rb) / max(1e-6, length)
    nrm = radial + slope * d
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
    # across: the side of the tube as seen on the screen
    sx, sy, _ = project(b - a + np.zeros(3))
    ax = np.array([sx, sy]) / max(1e-6, math.hypot(sx, sy))
    perp = np.array([-ax[1], ax[0]])
    px, py, _ = project(radial)
    across = np.clip(px * perp[0] + py * perp[1], -1, 1)
    return pos, nrm, T, P, across


def ellipsoid(c, radii_axes, step=0.3):
    """an ellipsoid: centre, [(axis unit, radius)] x3"""
    rmax = max(r for _, r in radii_axes)
    n = max(10, int(2 * math.pi * rmax / step))
    th = np.linspace(0, math.pi, n // 2 + 1)
    ph = np.linspace(0, 2 * math.pi, n, endpoint=False)
    TH, PH = np.meshgrid(th, ph, indexing="ij")
    TH, PH = TH.ravel(), PH.ravel()
    unit = np.stack([np.sin(TH) * np.cos(PH), np.sin(TH) * np.sin(PH), np.cos(TH)], 1)
    (a1, r1), (a2, r2), (a3, r3) = radii_axes
    A = np.stack([a1, a2, a3], 1)
    pos = c + (unit * [r1, r2, r3]) @ A.T
    nrm = (unit / [r1, r2, r3]) @ A.T
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
    return pos, nrm, unit


# ------------------------------------------------------------------ the icon

class Look:
    """what the icon says: its colour families (a ramp each), and textures (label of family and tone shift per
    pixel) of its parts: the two legs (left half of the icon = the wearer's right), the whole, one boot"""

    def __init__(self, sprites, entry):
        from paperdoll_kit import IconTexture, clusters, ramp_of
        self.entry = entry
        full = IconTexture.of(sprites, entry["id"])
        self.full = full
        pixels = full.rgb[full.alpha]
        k = 4 if len(pixels) > 140 else 3
        labels, _ = clusters(pixels, k)
        sizes = np.bincount(labels, minlength=k)
        from paperdoll_kit import hsv_of
        # families: clusters of one hue are one family (a dark and a light brown of leather, two greys of steel are
        # one ramp: the light makes the difference, not the texture), a cluster of another hue (gold trim, a gem)
        # its own
        hue_sat = []
        for j in range(k):
            g = pixels[labels == j] if sizes[j] else np.zeros((1, 3))
            hh, ss, _ = hsv_of(g)
            hue_sat.append((float(np.median(hh)), float(np.median(ss))))

        def alike(a, b):
            (ha, sa), (hb, sb) = a, b
            if sa < 0.2 and sb < 0.2:
                return True
            dh = min(abs(ha - hb), 1 - abs(ha - hb))
            return dh < 0.06 and max(sa, sb) < 2.8 * max(0.05, min(sa, sb))

        merge = list(range(k))
        for j in np.argsort(-sizes):
            for m in np.argsort(-sizes):
                if m == j or sizes[m] < sizes[j] or merge[m] != m:
                    continue
                if alike(hue_sat[j], hue_sat[m]):
                    merge[j] = m
                    break
        groups = sorted(set(merge), key=lambda g: -sum(sizes[j] for j in range(k) if merge[j] == g))
        groups = [g for g in groups if sum(sizes[j] for j in range(k) if merge[j] == g) >= max(4, 0.04 * len(pixels))] or groups[:1]
        to_family = np.array([groups.index(merge[j]) if merge[j] in groups else 0 for j in range(k)])
        self.ramps, self.mid = [], []
        fam_sizes = []
        for g in groups:
            group = pixels[np.isin(labels, [j for j in range(k) if merge[j] == g])]
            self.ramps.append(ramp_of(group, 5))
            self.mid.append(float(np.median(luma(group))))
            fam_sizes.append(len(group))
        self.ramps = np.array(self.ramps)
        self.order = np.argsort(-np.array(fam_sizes))
        centres = np.array([pixels[labels == j].mean(0) if sizes[j] else np.full(3, 1e4) for j in range(k)])

        def family_of(rgb):
            near = np.argmin(((rgb.reshape(-1, 3)[:, None, :] - centres[None]) ** 2).sum(-1), 1)
            return to_family[near].reshape(rgb.shape[:2])

        self.family_of = family_of
        lab = family_of(full.filled)
        # the tone the icon is drawn in on average (index in its families' ramps): the layer's light centres there
        fam_px = family_of(full.rgb)[full.alpha]
        lum_px = luma(full.rgb[full.alpha])
        idx = [np.argmin(np.abs(luma(self.ramps[fp]) - lv)) for fp, lv in zip(fam_px, lum_px)]
        self.centre = float(np.clip(np.mean(idx), 1.5, 2.6))
        step = np.maximum(1.0, (self.ramps[:, -1].mean(1) - self.ramps[:, 0].mean(1)) / 4.0)
        lum = luma(full.filled)
        shift = (lum - np.array(self.mid)[lab]) / step[lab]
        self.lab, self.shift = lab, np.clip(shift, -1.5, 1.5)
        self.alpha = full.alpha
        from paperdoll_legs import reduced
        palette = np.unique(np.round(full.rgb[full.alpha]).reshape(-1, 3), axis=0).astype(np.float32)

        def lab_of(tex, fx, fy):
            """a texture at about the size it is drawn: family and tone shift of each of its pixels"""
            small = reduced(tex, fx, fy, palette) if fx < 1 or fy < 1 else tex
            rgb = small.filled
            lb = family_of(rgb)
            sh = np.clip((luma(rgb) - np.array(self.mid)[lb]) / step[lb], -1.5, 1.5)
            return lb, sh, small.alpha

        self.textures = {"whole": lab_of(full, 0.45, 0.4)}
        self.textures["r"] = lab_of(full.half("left"), 0.6, 0.55)
        self.textures["l"] = lab_of(full.half("right"), 0.6, 0.55)
        self.boot = None
        if entry["slot"] == "feet":
            from paperdoll_legs import one_boot
            boot = one_boot(full) if full.w >= 6 else None
            if boot is not None:
                self.textures["boot"] = lab_of(boot, 0.55, 0.45)
                self.boot = boot
            else:
                self.textures["boot"] = lab_of(full.half("right"), 0.55, 0.45)
        self.tex_ids = {name: i for i, name in enumerate(self.textures)}
        self.tex_list = [self.textures[n] for n in self.textures]

    def sample(self, tex, u, v):
        """family and shift at u, v (0..1) of a texture id (arrays of ids allowed)"""
        fam = np.zeros(len(u), np.int32)
        sh = np.zeros(len(u))
        for i, (lab, shift, alpha) in enumerate(self.tex_list):
            sel = tex == i
            if not sel.any():
                continue
            h, w = lab.shape
            x = np.clip((u[sel] * w).astype(int), 0, w - 1)
            y = np.clip((v[sel] * h).astype(int), 0, h - 1)
            fam[sel] = lab[y, x]
            sh[sel] = shift[y, x]
        return fam, sh

    def column_gap(self):
        """how much of the middle columns of the icon's lower part is empty: legs apart (trousers) near 1, a skirt 0"""
        a = self.alpha
        h, w = a.shape
        mid = a[int(h * 0.55):, int(w * 0.42):int(np.ceil(w * 0.58))]
        return 1.0 - float(mid.mean()) if mid.size else 1.0

    def row_family(self, v):
        lab = self.lab
        y = int(np.clip(v * lab.shape[0], 0, lab.shape[0] - 1))
        row = lab[y][self.alpha[y]] if self.alpha[y].any() else lab[y]
        return int(np.bincount(row).argmax())

    def darkest(self):
        return int(np.argmin(self.ramps.mean((1, 2))))

    def brightest(self):
        return int(np.argmax(self.ramps[:, 2].mean(1)))


# ------------------------------------------------------------------ what kind of item

def words(name, *keys):
    return any(re.search(r"\b" + k, name) for k in keys)


METAL = ("plate", "greave", "steel", "iron", "golden", "gold", "knight", "dwarven", "crown", "royal", "crystal",
         "guardian", "ocrea", "fauld", "zaoan", "alloy", "metal", "silver", "demon", "brass", "bronze", "dragon scale",
         "chain", "warrior", "depth", "falcon", "soulshank", "hellforged", "ferumbras", "ornate", "magma", "yalahari",
         "draken", "gnome", "prismatic", "spats", "calcei", "treader", "titan", "terra", "frozen", "lightning")
SKIRT = ("kilt", "skirt", "loincloth", "tabard", "sarong", "robe", "dress", "wrap", "toga", "soulstrider")
SHORT = ("breeches", "shorts", "culottes", "lederhosen", "pantaloon", "loincloth")
SHOES = ("shoe", "sandal", "slipper", "moccasin", "clog", "sabaton")


def kind_of(entry, look):
    name = entry["name"]
    if entry["slot"] == "feet":
        return "shoes" if any(k in name for k in SHOES) else "boots"
    if any(k in name for k in SKIRT) or look.column_gap() < 0.35:
        return "skirt"
    if any(k in name for k in SHORT):
        return "shorts"
    if any(k in name for k in METAL) or look.ramps[look.order[0]].std() < 0 or _is_metal(look):
        return "greaves"
    return "trousers"


def _is_metal(look):
    from paperdoll_kit import hsv_of
    main = look.ramps[look.order[0]]
    _, s, _ = hsv_of(main[1:4])
    return float(np.median(s)) < 0.16


# ------------------------------------------------------------------ the engine

class Layer:
    """an item's layer: frame(f) -> 64x64x4 uint8, drawn over the body in every way"""

    def __init__(self, sprites, entry, body=None):
        self.entry = entry
        self.slot = entry["slot"]
        self.body = body or body_of(sprites)
        self.rig = rig_of(self.body)
        self.look = Look(sprites, entry)
        self.kind = kind_of(entry, self.look)
        self.archetype = "legs3d " + self.kind
        self.metal = self.kind == "greaves" or (self.slot == "feet" and (_is_metal(self.look)
                                                                         or words(entry["name"], *METAL)))
        self.on_top = {0: True, 1: True, 2: True, 3: True}
        self.style = STYLE
        self.cache = {}
        r = self.body.radii
        self.r = dict(r)
        name = entry["name"]
        # parameters from the icon
        if self.slot == "feet":
            bh = self.look.boot.h if self.look.boot is not None else self.look.full.h
            self.shaft = 0.0 if self.kind == "shoes" else float(np.clip((bh - 17) / 10.0, 0.15, 1.0)) * 0.85
            if words(name, "wing", "flame", "fire"):
                self.shaft = min(self.shaft, 0.45)
        else:
            if self.kind == "skirt":
                hem = 0.62
                if words(name, "loincloth"):
                    hem = 0.36
                elif words(name, "robe", "dress", "toga"):
                    hem = 0.9
                elif words(name, "tabard"):
                    hem = 0.55
                aspect = self.look.full.h / max(1.0, self.look.full.w)
                self.hem = float(np.clip(hem * (0.75 + 0.25 * aspect), 0.3, 0.95))
            self.bottom = 0.55 if self.kind == "shorts" else 1.0

    def frame(self, f):
        if f not in self.cache:
            self.cache[f] = self.render(f)
        return self.cache[f]

    # -------------------------------------------------- geometry
    def geometry(self, f):
        J = self.rig.joints3d(f)
        way, moving, phase, mounted = f
        fwd = np.array(FORWARD[way])
        S = Samples()
        look, r = self.look, self.r
        tid = look.tex_ids
        th = 0.55 if self.metal else 0.4  # cloth over skin
        if self.slot == "feet":
            th = -0.15 if not self.metal else 0.0  # a boot's pixels: the splats' own spread is its thickness
        legs = {}
        for side in "lr":
            legs[side] = [J[side + "_hip"], J[side + "_knee"], J[side + "_ankle"], J[side + "_toe"]]
        # the body's legs as occluders (a skirt's back behind them, one leg's boot behind the other)
        for k, side in enumerate("lr"):
            hip, knee, ankle, toe = legs[side]
            for a, b, ra, rb in ((hip, knee, r["thigh"], r["thigh"] * 0.92), (knee, ankle, r["shin"], r["shin"] * 0.9),
                                 (ankle, toe, r["foot"], r["foot"] * 0.9)):
                pos, nrm, *_ = tube(a, b, ra * 0.9, rb * 0.9, step=0.4)
                S.add(pos, nrm, 0, 0, 20 + k, 0, occluder=True)
        if self.slot == "legs":
            self.legs_geometry(S, J, legs, fwd, th, f)
        else:
            self.feet_geometry(S, J, legs, fwd, th, f)
        return S

    def legs_geometry(self, S, J, legs, fwd, th, f):
        look, r, tid = self.look, self.r, self.look.tex_ids
        pelvis, neck = J["pelvis"], J["neck"]
        up = (neck - pelvis) / np.linalg.norm(neck - pelvis)
        # the icon's v: 0 at the waist band's top, v_hip at the hips, 1 at the ankle (trousers)
        thigh_len = self.rig.length["thigh"]
        shin_len = self.rig.length["shin"]
        top_len = 2.2
        total = top_len + thigh_len + shin_len * (self.bottom if self.kind != "skirt" else 1.0)
        v_hip = top_len / total
        v_knee = (top_len + thigh_len) / total
        # waist band: from the hips up the torso; a straight tube across the hips
        waist_r = r["waist"] + 0.1
        hip_c = 0.5 * (J["l_hip"] + J["r_hip"])
        wtop = pelvis + up * (WAIST / math.sqrt(2) + 0.3)
        pos, nrm, T, P, across = tube(hip_c, wtop, waist_r + 0.2, waist_r - 0.1)
        u = 0.5 + 0.5 * across
        v = (1 - T) * v_hip * 0.9
        if self.kind == "skirt":  # a skirt's band: the icon's top rows, its middle (a buckle) left out
            u = np.where(np.abs(across) < 0.35, 0.5 + 0.9 * np.sign(across + 1e-6) * 0.4, u)
            v = np.full(len(T), 0.04)
        band = T > 0.78
        S.add(pos, nrm, u, v, 1, tid["whole"], np.where(band, -0.8, 0.0))
        if self.kind == "skirt":
            self.skirt(S, J, legs, fwd, th, f)
            return
        pos, nrm, T, P, across = tube(J["l_hip"], J["r_hip"], r["hip"] + th * 0.4, r["hip"] + th * 0.4)
        # across the hips: the icon's top row, its two halves at the two hips (the wearer's right = icon's left)
        S.add(pos, nrm, 0.5 + 0.5 * (2 * T - 1) * 0.8, np.full(len(T), v_hip), 1, tid["whole"])
        for k, side in enumerate("lr"):
            hip, knee, ankle, toe = legs[side]
            tex = tid[side]
            part = 2 + k
            # thigh
            pos, nrm, T, P, across = tube(hip, knee, r["thigh"] + th, r["thigh"] * 0.92 + th)
            S.add(pos, nrm, 0.5 + 0.5 * across, v_hip + (v_knee - v_hip) * T, part, tex)
            # shin, to the hem
            stop = self.bottom if self.kind != "shorts" else 0.0
            if self.kind == "shorts":
                tl = (0.0, 0.25)
            else:
                tl = (0.0, 1.02)
            pos, nrm, T, P, across = tube(knee, ankle, r["shin"] + th * 0.95, r["shin"] * 0.9 + th, tlim=tl)
            v = v_knee + (1 - v_knee) * T / max(tl[1], 1e-6)
            hem = T > tl[1] - 0.16
            S.add(pos, nrm, 0.5 + 0.5 * across, np.clip(v, 0, 0.999), part, tex,
                  np.where(hem, -0.5 if self.kind != "greaves" else 0.4, 0.0))
            if self.kind == "greaves":
                # knee cop: a lens on the front of the knee, of the icon's knee colour, lighter
                kd = (ankle - hip)
                kd /= np.linalg.norm(kd)
                front = fwd - kd * (fwd @ kd)
                if np.linalg.norm(front) < 1e-3:
                    front = fwd
                front /= np.linalg.norm(front)
                side_ax = np.cross(kd, front)
                c = knee + front * (r["thigh"] * 0.8 + th)
                pos, nrm, unit = ellipsoid(c, [(front, 1.1), (side_ax, r["thigh"] + 0.2), (kd, 1.6)])
                S.add(pos, nrm, 0.5 + 0.35 * unit[:, 1], v_knee + 0.06 * unit[:, 2], part + 10, tex, 1.0)
                # a ridge down the shin's front: lighter
                pos, nrm, T, P, across = tube(knee, ankle, r["shin"] + th * 1.05, r["shin"] * 0.9 + th * 1.05,
                                              tlim=(0.15, 0.95))
                frontness = (nrm @ front)
                ridge = frontness > 0.82
                S.add(pos[ridge], nrm[ridge], 0.5, v_knee + (1 - v_knee) * T[ridge], part, tex, 0.6)

    def skirt(self, S, J, legs, fwd, th, f, hem=None, flare=None, tex="whole", vmax=1.0, bands=False):
        """a draped surface from the hips down to `hem` (a fraction of the leg's length): ring k is the convex hull
        of the two legs' sections at that level, widened by the flare"""
        look, r = self.look, self.r
        hem = self.hem if hem is None else hem
        flare = (1.1 if not words(self.entry["name"], "loincloth") else 0.5) if flare is None else flare
        tid = look.tex_ids[tex]
        chains = {}
        for side in "lr":
            hip, knee, ankle, toe = legs[side]
            seg = [np.linalg.norm(knee - hip), np.linalg.norm(ankle - knee)]
            chains[side] = (hip, knee, ankle, seg)

        def at(side, frac):
            hip, knee, ankle, seg = chains[side]
            dist = frac * (seg[0] + seg[1])
            if dist <= seg[0]:
                return hip + (knee - hip) * dist / seg[0]
            return knee + (ankle - knee) * min(1.0, (dist - seg[0]) / seg[1])

        nlev = 14
        nang = 64
        ang = np.linspace(0, 2 * math.pi, nang, endpoint=False)
        dirs = np.stack([np.cos(ang), np.sin(ang)], 1)
        rings = []
        cosmat = dirs @ dirs.T  # [d, n]
        e1 = None
        for i in range(nlev + 1):
            s = i / nlev
            frac = s * hem
            pts = np.array([at("l", frac), at("r", frac)])
            # the skirt's axis at this level: the mean way the two legs go there; the ring lies across it
            axis = sum(at(sd, min(1.0, frac + 0.04)) - at(sd, max(0.0, frac - 0.04)) for sd in "lr")
            axis = axis / max(1e-6, np.linalg.norm(axis))
            if e1 is None:
                e1 = np.cross(axis, np.array(FORWARD[f[0]]))
                if np.linalg.norm(e1) < 1e-3:
                    e1 = np.cross(axis, np.array([1.0, 0.0, 0.0]))
            e1 = e1 - (e1 @ axis) * axis  # carried along without twisting
            e1 /= np.linalg.norm(e1)
            e2 = np.cross(axis, e1)
            rad = (r["hip"] + th) * (1 - s) + (r["shin"] + th + flare) * s + 0.25 * math.sin(math.pi * s)
            c3 = pts.mean(0)
            q = np.stack([(pts - c3) @ e1, (pts - c3) @ e2], 1)
            # the convex hull of the two discs: its support h(n), and the radial function from its middle
            # rho(d) = min over normals n facing d of h(n) / (d . n)
            h = (q @ dirs.T).max(0) + rad
            ratio = np.where(cosmat > 0.05, h[None, :] / np.maximum(cosmat, 1e-6), 1e9)
            rho = ratio.min(1)
            # along the axis: of the nearer leg's point (the hem follows the leg that is under it)
            along = (pts - c3) @ axis
            side_w = np.clip(0.5 + (dirs @ (q[0] - q[1])) / max(1e-6, 2 * np.linalg.norm(q[0] - q[1]) + 1e-6), 0, 1)
            ring = (c3 + (rho * dirs[:, 0])[:, None] * e1 + (rho * dirs[:, 1])[:, None] * e2
                    + (side_w * along[0] + (1 - side_w) * along[1])[:, None] * axis)
            rings.append(ring)
        rings = np.array(rings)  # (lev, ang, 3)
        # sample densely between rings
        sub = 4
        P, N, U, V, SH = [], [], [], [], []
        view2 = np.array([1.0, 1.0]) / math.sqrt(2)
        for i in range(nlev):
            for a in range(sub):
                w = a / sub
                ring = rings[i] * (1 - w) + rings[i + 1] * w
                for b in range(3):
                    wb = b / 3
                    pr = ring * (1 - wb) + np.roll(ring, -1, 0) * wb
                    P.append(pr)
                    s = (i + w) / nlev
                    V.append(np.full(nang, s))
        P = np.concatenate(P)
        V = np.concatenate(V)
        # normals: from the ring's tangent and the level's direction
        lev_t = np.gradient(rings, axis=0)
        ang_t = (np.roll(rings, -1, 1) - np.roll(rings, 1, 1))
        nr = np.cross(ang_t, lev_t)
        c = rings.mean(1, keepdims=True)
        outward = rings - c
        flip = (nr * outward).sum(-1) < 0
        nr[flip] *= -1
        nr /= np.maximum(1e-6, np.linalg.norm(nr, axis=-1, keepdims=True))
        # the normal of each sample: of its nearest ring point
        lev_idx = np.clip(np.round(V * nlev).astype(int), 0, nlev)
        ang_idx = np.tile(np.repeat(np.arange(nang)[None], 1, 0).ravel(), len(P) // nang)
        Nn = nr[lev_idx, ang_idx]
        # u across: the screen side of the point from the skirt's middle
        cen = c[lev_idx, 0]
        sx, sy, _ = project(P - cen)
        u = 0.5 + 0.5 * np.clip((sx - sy) / max(1e-6, np.abs(sx - sy).max()), -1, 1)
        v = V * vmax if vmax < 1 else V
        shift = np.zeros(len(P))
        if bands:
            shift = np.where((V * 4) % 1 < 0.28, -0.7, 0.25)
        shift = shift + np.where(V > 0.93, -0.6, 0.0)  # the hem's edge
        if vmax >= 1:
            v = 0.08 + 0.92 * V
        S.add(P, Nn, u, np.clip(v, 0, 0.999), 6, tid, shift)

    def feet_geometry(self, S, J, legs, fwd, th, f):
        look, r, tid = self.look, self.r, self.look.tex_ids
        tex = tid["boot"]
        shaft = self.shaft
        # the icon's boot: rows 0..v_ankle the shaft, v_ankle..1 the foot
        bh = look.boot.h if look.boot is not None else look.full.h
        v_ankle = float(np.clip(1 - 7.0 / max(8, bh), 0.15, 0.8))
        if shaft <= 0.01:
            v_ankle = 0.0
        for k, side in enumerate("lr"):
            hip, knee, ankle, toe = legs[side]
            part = 2 + k
            t0 = 1 - shaft  # along knee -> ankle
            if shaft > 0.01:
                top = knee + (ankle - knee) * t0 if shaft < 0.95 else knee + (hip - knee) * 0.18
                pos, nrm, T, P, across = tube(top, ankle, r["shin"] + th + 0.05, r["shin"] * 0.9 + th + 0.1)
                S.add(pos, nrm, 0.5 + 0.5 * across, v_ankle * T, part, tex)
                if self.kind == "boots":
                    # the cuff: a ring at the top, a little wider, turned over (lighter on top, a shadow under)
                    cdir = (ankle - top) / np.linalg.norm(ankle - top)
                    pos, nrm, T, P, across = tube(top, top + cdir * 1.2, r["shin"] + th + 0.45,
                                                  r["shin"] + th + 0.35)
                    S.add(pos, nrm, 0.5 + 0.5 * across, np.full(len(T), 0.02), part + 10, tex,
                          np.where(T < 0.5, 0.5, -0.4))
            # the foot: heel behind the ankle to the toe, its sole flat
            d = toe - ankle
            heel = ankle - d * 0.3 - UP * 0.4
            tip = toe - UP * 0.15
            pos, nrm, T, P, across = tube(heel, tip, r["foot"] * 0.85 + th + 0.1, r["foot"] * 0.75 + th)
            # flatten the bottom: points below the sole's plane come up to it
            sole_h = min(heel[2], tip[2]) - 0.1
            low = pos[:, 2] < sole_h + 0.35
            pos[low, 2] = np.maximum(pos[low, 2], sole_h)
            nrm[low] = nrm[low] * 0.3 - UP * 0.7
            nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
            sole = pos[:, 2] < sole_h + 0.45
            vv = v_ankle + (1 - v_ankle) * np.clip(0.3 + 0.7 * (1 - (pos[:, 2] - sole_h) / 2.2), 0, 0.999)
            S.add(pos, nrm, 0.5 + 0.5 * across, np.clip(vv, 0, 0.999), part, tex, np.where(sole, -2.2, 0.0))
            # the ankle's joint closed (shaft to foot)
            pos, nrm, unit = ellipsoid(ankle, [(np.array([1.0, 0, 0]), r["shin"] + th + 0.2),
                                               (np.array([0, 1.0, 0]), r["shin"] + th + 0.2), (UP, 1.3)])
            S.add(pos, nrm, 0.5 + 0.5 * unit[:, 0], np.full(len(unit), max(0.0, v_ankle - 0.02) if shaft > 0.01 else 0.3),
                  part, tex)

    # -------------------------------------------------- render
    def render(self, f):
        body = self.body
        base = body.base(f)
        S = self.geometry(f)
        pos, nrm, u, v, part, tex, shift, occ = S.arrays()
        sx, sy, depth = project(pos)
        px = np.floor(sx).astype(int)
        py = np.floor(sy).astype(int)
        ok = (px >= 0) & (px < 64) & (py >= 0) & (py < 64)
        # outward samples only (the back of a tube shows through nowhere, it only costs depth fights)
        facing = (nrm @ VIEW) > -0.25
        ok &= facing | occ
        pos, nrm, u, v, part, tex, shift, occ = (x[ok] for x in (pos, nrm, u, v, part, tex, shift, occ))
        px, py, depth = px[ok], py[ok], depth[ok]
        idx = py * 64 + px

        def zbuffer(sel):
            """the nearest sample of those selected at every pixel (-1: none) and its depth"""
            ids = np.nonzero(sel)[0]
            order = ids[np.argsort(depth[ids], kind="stable")]
            winner = np.full(64 * 64, -1, np.int64)
            winner[idx[order]] = order
            z = np.full(64 * 64, -1e9)
            z[winner >= 0] = depth[winner[winner >= 0]]
            return winner, z

        winner, zbuf = zbuffer(~occ)
        win = winner.reshape(64, 64)
        item = win >= 0
        w = np.where(item, win, 0)
        # the body's legs hide what is behind them, but a leg never hides its own trouser leg or boot
        item_side = np.where(np.isin(part[w] % 10, (2, 3)), part[w] % 10 - 2, -1)
        for k in (0, 1):
            _, oz = zbuffer(occ & (part == 20 + k))
            oz = oz.reshape(64, 64)
            item &= ~((oz > zbuf.reshape(64, 64) + 0.25) & (item_side != k) & base["alpha"])
        # 1. colour: family at the icon place, tone from the light
        fam, tshift = self.look.sample(tex[w[item]], u[w[item]], v[w[item]])
        n = nrm[w[item]]
        # the normal as the puppet's (x right, y down, z toward the viewer), lit as the body's items are lit
        ns = np.stack([n @ EX, n @ EY, n @ VIEW], 1)
        ns /= np.maximum(1e-6, np.linalg.norm(ns, axis=1, keepdims=True))
        raw = ns @ body.item_light
        far_part = (part[w[item]] % 10) == (2 if NEAR[f[0]] == "r" else 3)
        raw = raw - 0.3 * far_part
        order = raw.argsort().argsort()
        shade = (order + 0.5) / max(1, len(raw))
        shade = 0.6 * shade + 0.4 * np.clip(0.5 + 0.6 * raw, 0, 1)
        contrast = 1.0 if self.metal else 0.85
        tw = (0.35 if not self.metal else 0.2) if self.slot == "legs" else 0.2
        level = self.look.centre + (shade - 0.5) * 3.4 * contrast + tw * tshift + shift[w[item]]
        if self.metal:
            level = level + (shade > 0.94)  # a glint where the light is strongest
        lowest = np.where(shift[w[item]] < -1.0, 0, 1)  # the darkest tone only for soles and drawn lines
        level = np.clip(np.round(level), lowest, 4).astype(int)
        colour = np.zeros((64, 64, 3))
        colour[item] = self.look.ramps[fam, level]
        famap = np.full((64, 64), -1)
        famap[item] = fam
        nsmap = np.zeros((64, 64, 3))
        nsmap[..., 2] = 1
        nsmap[item] = ns
        tsmap = np.zeros((64, 64))
        tsmap[item] = tw * tshift + shift[w[item]]
        # 2. the body's own parts in front: the near arm and hand, the head
        near = NEAR[f[0]]
        names = base["names"]
        front_parts = np.zeros((64, 64), bool)
        for i, name in enumerate(names):
            if name.startswith(near + "_") and ("arm" in name or "hand" in name):
                front_parts |= base["nearest"] == i
        front_parts &= base["alpha"]
        blocked = front_parts | (base["zones"] == 1) | (base["zones"] == 5)
        if self.slot == "legs":
            # nothing above the waist band's line on the torso, and the band no wider than the body
            torso_len = float(np.linalg.norm(np.asarray(body.joints[f]["pelvis"]) - np.asarray(body.joints[f]["neck"])))
            for i, name in enumerate(names):
                if name == "torso" or "arm" in name or "hand" in name:
                    blocked |= (base["nearest"] == i) & (base["nearest_t"] < 1 - WAIST / max(1.0, torso_len)) & base["alpha"]
            inside = base["alpha"]
            pm = np.where(item, part[w], -1)
            blocked |= (pm == 1) & ~inside
            blocked |= ~ndimage.binary_dilation(base["alpha"], iterations=4)  # nothing far from the body (a skirt's flare is within it)
        item &= ~blocked
        # 3. cover the body's skin that the item must cover (the Citizen's trousers / shoes zones)
        must = self.must_cover(f, base) & ~item & ~blocked
        if must.any() and item.any():
            _, (iy, ix) = ndimage.distance_transform_edt(~item, return_indices=True)
            colour[must] = colour[iy[must], ix[must]]
            famap[must] = famap[iy[must], ix[must]]
            nsmap[must] = nsmap[iy[must], ix[must]]
            tsmap[must] = tsmap[iy[must], ix[must]]
            w = np.where(must, w[iy, ix], w)
            item = item | must
        # crumbs
        lab, cnt = ndimage.label(item, structure=np.ones((3, 3)))
        if cnt > 1:
            sizes = ndimage.sum(item, lab, range(1, cnt + 1))
            crumbs = np.isin(lab, 1 + np.nonzero(sizes <= 2)[0])
            if crumbs.sum() < item.sum():
                item &= ~crumbs
        if (self.style == "renderstyle" or (self.style == "auto" and self.metal and self.slot == "legs")) and item.any():
            colour = self.restyle(colour, item, famap, nsmap, tsmap, np.where(item, part[w], -1),
                                  np.where(item, zbuf.reshape(64, 64), -1e9))
        # despeckle lone tones
        colour = _despeckle(colour, item)
        out = np.zeros((64, 64, 4), np.uint8)
        out[item, :3] = np.clip(colour[item], 0, 255)
        out[item, 3] = 255
        # 4. lines: one part over another (depth jumps), the item meeting bare skin, the outline
        pmap = np.where(item, part[w], -1)
        zmap = np.where(item, zbuf.reshape(64, 64), -1e9)
        line = np.zeros((64, 64), bool)
        skin = base["alpha"] & ~base["dark"] & ~item
        for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            op = np.roll(np.roll(pmap, dy, 0), dx, 1)
            oz = np.roll(np.roll(zmap, dy, 0), dx, 1)
            oi = np.roll(np.roll(item, dy, 0), dx, 1)
            legs_meet = ((pmap % 10 == 2) & (op % 10 == 3)) | ((pmap % 10 == 3) & (op % 10 == 2))
            cop = (op >= 10) & (pmap < 10) & (pmap > 1)
            line |= item & oi & (op >= 0) & (oz > zmap + 0.2) & (legs_meet | cop | ((op != pmap) & (oz > zmap + 1.5)
                                                                                    & (pmap % 10 != op % 10) & (pmap != 1)))
            line |= item & np.roll(np.roll(skin, dy, 0), dx, 1) & (zmap < oz + 99)
        dark = np.array([self.look.ramps[famap[line].clip(0)][np.arange(line.sum()), 0]]) if line.any() else None
        if line.any():
            fm = famap[line].clip(0)
            out[line, :3] = np.clip(self.look.ramps[fm, 0] * 0.6, 0, 255).astype(np.uint8)
        ring = ndimage.binary_dilation(item, structure=np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]])) & ~item
        outline = ring & ~(base["alpha"] & ~base["dark"])
        out[outline] = (0, 0, 0, 255)
        return out

    def restyle(self, colour, item, famap, nsmap, tsmap, pmap, zmap):
        """the colours of the item's pixels by paperdoll_x5_renderstyle (official-like ramps and tone shares) from
        the same passes: its families as materials, the screen normals, the depth, the parts"""
        import paperdoll_x5_renderstyle as R
        from paperdoll_kit import hsv_of
        palette = {}
        for k, rp in enumerate(self.look.ramps):
            h, sat, val = hsv_of(rp[2:3])
            h, sat = float(h[0]), float(sat[0])
            if sat < 0.2:
                kind = "steel" if self.metal else "cloth"
            elif 0.08 < h < 0.17 and sat > 0.45 and self.metal:
                kind = "gold"
            elif 0.02 < h < 0.12 and sat > 0.3 and not self.metal:
                kind = "leather"
            else:
                kind = "steel" if self.metal and sat < 0.3 else "cloth"
            palette[k + 1] = R.Material(kind, colour=tuple(int(c) for c in rp[2]))
        mats = np.where(item, famap + 1, 0)
        depth = np.where(item, -zmap, np.inf)
        try:
            out = R.to_tibia(None, depth, nsmap, mats, palette, parts=np.where(item, pmap % 10 + 1, 0), out_size=64,
                             scale=1, outline="none", lines=("part",), detail=np.where(item, 0.06 * tsmap, 0.0))
        except Exception:
            return colour
        got = item & (out[..., 3] > 0)
        colour = colour.copy()
        colour[got] = out[got, :3]
        return colour

    def must_cover(self, f, base):
        zones, alpha, dark = base["zones"], base["alpha"], base["dark"]
        names, nearest, nt = base["names"], base["nearest"], base["nearest_t"]
        sel = np.zeros((64, 64), bool)
        if self.slot == "legs":
            if self.kind == "skirt":
                for i, name in enumerate(names):
                    if name == "hips":
                        sel |= nearest == i
                    elif name.endswith("_thigh"):
                        sel |= (nearest == i) & (nt < 0.5 + self.hem)
            elif self.kind == "shorts":
                for i, name in enumerate(names):
                    if name == "hips" or name.endswith("_thigh"):
                        sel |= nearest == i
            else:
                sel = zones == 3
                for i, name in enumerate(names):
                    if name == "hips" or name.endswith("_thigh") or name.endswith("_shin"):
                        sel |= nearest == i
            sel &= zones != 4
        else:
            sel = zones == 4
            for i, name in enumerate(names):
                if name.endswith("_foot"):
                    sel |= nearest == i
                elif name.endswith("_shin") and self.shaft > 0.01:
                    sel |= (nearest == i) & (nt > 1 - self.shaft * 0.9)
        return sel & alpha & ~dark & (zones != 1) & (zones != 5)


def _despeckle(colour, mask):
    from paperdoll_legs import despeckled
    out = colour.copy()
    ys, xs = np.nonzero(mask)
    if len(ys) == 0:
        return out
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    sub = despeckled(colour[y0:y1, x0:x1], rounds=1)
    m = mask[y0:y1, x0:x1]
    out[y0:y1, x0:x1][m] = sub[m]
    return out


def make_x5(sprites, entry):
    """the engine: a Layer for an item of the legs or feet slot, else None"""
    if entry.get("slot") not in ("legs", "feet"):
        return None
    try:
        return Layer(sprites, entry)
    except Exception:
        return None


def make_x5_styled(sprites, entry):
    """the engine with paperdoll_x5_renderstyle's tones (official-like ramps) in place of the icon's own"""
    layer = make_x5(sprites, entry)
    if layer is not None:
        layer.style = "renderstyle"
    return layer
