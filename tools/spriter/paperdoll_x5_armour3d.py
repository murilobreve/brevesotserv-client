# paper doll x5 "armour3d": body armour modelled in 3D and rendered into the paper doll's frames.
#
# Interface (engine, body slot):  make_x5(sprites, entry) -> Armour3D with .frame(f) -> 64x64x4 uint8 and
# .on_top {way: True}, or None (not a body item).
#
# How:
#   1. a 3D rig per frame from the 2D joints of tibia-body.json: Tibia's figures are drawn in a frame turned 45
#      degrees from the screen (height along the up-left diagonal, the shoulders along the other diagonal) and the
#      shoulder spans of the 4 ways fit a body yawed exactly +-45 / +-135 degrees from the viewer. Each joint keeps its
#      2D place; its depth comes from a rest pose (lateral and forward offsets) turned by the way's yaw, its height
#      from the screen position under an orthographic camera pitched PITCH degrees down (rig()).
#   2. the armour as parametric surfaces over that rig (cuirass with chest plate and abdomen lames, pauldrons,
#      sleeves, skirt / tassets / robe, cape, gorget, belt), sized from the icon's silhouette and coloured by
#      ramps taken from the icon's own regions (pauldron colours from its shoulders, skirt from its bottom...).
#      Materials (plate, scale, chain, leather, cloth, fur) are procedural patterns on the surface coordinates.
#   3. point splatting into a 4x supersampled z-buffer together with invisible body proxies (head, arms, legs:
#      they hide what is behind them), one sample per pixel centre, toon shading lit from the top left in 4-5
#      tones of the item's ramp, dark lines where regions (lames, plates, pieces) meet, 1px black outline where
#      the layer meets the background, a darker edge where it meets skin, single-pixel noise removed.
import json
import math
import os

import numpy as np
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
BODY_JSON = os.path.join(HERE, "tibia-body.json")
PITCH = math.radians(32.0)  # how far the camera looks down
YAW = {0: 135.0, 1: 45.0, 2: -45.0, 3: -135.0}  # the body's facing, from the viewer, per way (0 N 1 E 2 S 3 W)
SS = 4  # supersampling of the z-buffer
STEP = 0.16  # sample spacing on the surfaces, world units (= screen pixels)
# the light paperdoll.Body learns from the Citizen's shirt (tilted to the upper left: item_light, in screen
# normals x right, y down, z to the viewer), (-0.41, -0.46, 0.79), turned into this camera's world (light_world())
SCREEN_LIGHT = np.array([-0.409, -0.462, 0.787])
SQ2 = math.sqrt(2.0)
CP, SP = math.cos(PITCH), math.sin(PITCH)

# ------------------------------------------------------------------ camera and rig

CP, SP = math.cos(PITCH), math.sin(PITCH)


def project(P):
    """world (a, h, f) -> screen x, y (pixels) and depth (larger = nearer)"""
    a, h, f = P[..., 0], P[..., 1], P[..., 2]
    U = a
    V = -h * CP + f * SP
    depth = h * SP + f * CP
    return (V + U) / SQ2, (V - U) / SQ2, depth


def light_world(l=SCREEN_LIGHT, pitch=None):
    lx, ly, lz = l
    q = (lx + ly) / SQ2
    v = np.array([(lx - ly) / SQ2, -q * CP + lz * SP, q * SP + lz * CP])
    return v / np.linalg.norm(v)


def view_dir():
    return np.array([0.0, SP, CP])


SW, HW = 6.2, 3.1  # shoulder and hip half-widths (lateral)
REST = {  # lateral (+ = the figure's left), forward
    "head": (0.0, 0.6), "neck": (0.0, 0.0), "pelvis": (0.0, 0.0),
    "l_shoulder": (SW, 0.0), "r_shoulder": (-SW, 0.0), "l_elbow": (SW + 0.6, -0.4), "r_elbow": (-SW - 0.6, -0.4),
    "l_wrist": (SW + 0.8, 0.3), "r_wrist": (-SW - 0.8, 0.3), "l_hip": (HW, 0.0), "r_hip": (-HW, 0.0),
    "l_knee": (HW, 0.6), "r_knee": (-HW, 0.6), "l_ankle": (HW, 0.0), "r_ankle": (-HW, 0.0),
    "l_toe": (HW, 2.6), "r_toe": (-HW, 2.6),
}
_BODY = {}


def body_data():
    if not _BODY:
        d = json.load(open(BODY_JSON))
        _BODY["radii"] = d["radii"]
        _BODY["joints"] = {tuple(f["frame"]): f["joints"] for f in d["frames"]}
    return _BODY


def rig(frame):
    """the 3D joints of one frame: {name: (a, h, f)} plus the yaw's axes"""
    joints = body_data()["joints"][tuple(frame)]
    th = math.radians(YAW[frame[0]])
    c, s = math.cos(th), math.sin(th)
    def uv(p):
        return (p[0] - p[1]) / SQ2, (p[0] + p[1]) / SQ2
    U0, V0 = uv(joints["pelvis"])
    out = {}
    sx2, sy2 = 0.35 ** 2, 1.0
    D = sx2 * c * c + sy2 * s * s
    for name, p in joints.items():
        U, V = uv(p)
        x, y = REST[name]
        r = (U - U0) - (x * c + y * s)
        x += sx2 * c * r / D
        y += sy2 * s * r / D
        f = -x * s + y * c
        h = (f * SP - (V - V0)) / CP
        out[name] = np.array([U, h, f])
    # pelvis-relative h and f, absolute U: put the pelvis back at its absolute place
    base = np.array([0.0, -V0 / CP, 0.0])  # so that project() gives back the absolute V of the pelvis
    for k in out:
        out[k] = out[k] + base
    lateral = np.array([c, 0.0, -s])
    forward = np.array([s, 0.0, c])
    return out, lateral, forward


def frame_axes(J, lateral, forward):
    """the torso's axes in world: up (pelvis->neck), lat (the figure's left), fwd"""
    up = J["neck"] - J["pelvis"]
    up = up / np.linalg.norm(up)
    lat = J["l_shoulder"] - J["r_shoulder"]
    lat = lat - up * (lat @ up)
    if np.linalg.norm(lat) < 1e-3:
        lat = lateral.copy()
    lat = lat / np.linalg.norm(lat)
    lat = 0.5 * lat + 0.5 * (lateral - up * (lateral @ up))
    lat /= np.linalg.norm(lat)
    fwd = np.cross(lat, up)
    if fwd @ forward < 0:
        fwd = -fwd
    return up, lat, fwd


# ------------------------------------------------------------------ surfaces (point samples)

class Samples:
    """points with normals and paint attributes: piece id, region key, tone shift, ramp index, occluder flag"""

    def __init__(self):
        self.parts = []

    def add(self, P, N, piece, region=0, shift=0.0, ramp=0, occ=False, spec=1.0):
        P = P.reshape(-1, 3)
        N = N.reshape(-1, 3)
        n = len(P)
        N = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-6)
        def b(v, dt):
            return np.broadcast_to(np.asarray(v, dt).reshape(-1) if np.ndim(v) else np.asarray(v, dt), (n,)).copy()
        self.parts.append((P, N, b(piece, np.int32), b(region, np.int64), b(shift, np.float32), b(ramp, np.int8),
                           b(occ, bool), b(spec, np.float32)))

    def cat(self):
        cols = list(zip(*self.parts))
        return [np.concatenate(c) for c in cols]


def grid(n_u, n_v):
    u = (np.arange(n_u) + 0.5) / n_u
    v = (np.arange(n_v) + 0.5) / n_v
    return np.meshgrid(u, v, indexing="ij")


def capsule(S, A, B, ra, rb, piece, occ=True, ramp=0, region=0, shift=0.0, t_range=(0, 1), caps=True,
            phi_range=(0, 2 * math.pi), shift_fn=None):
    """a tapered tube from A to B (radii ra, rb), sampled; spheres at the ends when caps"""
    axis = B - A
    L = max(np.linalg.norm(axis), 1e-3)
    w = axis / L
    tmp = np.array([0.0, 0.0, 1.0]) if abs(w[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    e1 = np.cross(w, tmp); e1 /= np.linalg.norm(e1)
    e2 = np.cross(w, e1)
    rm = max(ra, rb)
    nu = max(4, int(L * (t_range[1] - t_range[0]) / STEP))
    nv = max(8, int(rm * (phi_range[1] - phi_range[0]) / STEP))
    t, ph = grid(nu, nv)
    t = t_range[0] + t * (t_range[1] - t_range[0])
    ph = phi_range[0] + ph * (phi_range[1] - phi_range[0])
    r = ra + (rb - ra) * t
    n = np.cos(ph)[..., None] * e1 + np.sin(ph)[..., None] * e2
    P = A + t[..., None] * axis + r[..., None] * n
    sh = shift if shift_fn is None else shift_fn(t, ph)
    S.add(P, n, piece, region, sh, ramp, occ)
    if caps:
        for C, r in ((A, ra), (B, rb)):
            sphere(S, C, r, piece, occ, ramp, region, shift if shift_fn is None else 0.0)


def sphere(S, C, r, piece, occ=True, ramp=0, region=0, shift=0.0, scale=(1, 1, 1)):
    n = max(10, int(2 * math.pi * r / STEP))
    u, v = grid(n, n // 2)
    ph, th = u * 2 * math.pi, v * math.pi
    d = np.stack([np.sin(th) * np.cos(ph), np.cos(th), np.sin(th) * np.sin(ph)], -1) * np.array(scale)
    S.add(C + r * d, d / np.array(scale) ** 2, piece, region, shift, ramp, occ)


# ------------------------------------------------------------------ the icon

def luma(rgb):
    rgb = np.asarray(rgb, float)
    return 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]


def ramp_of(pixels, tones=6):
    """as paperdoll_kit.ramp_of (darkest first, evenly spaced in brightness, each the hue of the pixels of about
    that brightness), but a flat colour keeps its own brightness: a black plate stays black, not grey"""
    pixels = np.asarray(pixels, float)
    values = luma(pixels)
    low, high = np.percentile(values, 3), np.percentile(values, 97)
    if high - low < 60:
        middle = (low + high) / 2
        span = 30 + 0.25 * middle
        low, high = max(6.0, middle - span), min(245.0, middle + span)
    # half evenly spaced, half at the pixels' quantiles: a mostly black item keeps mostly dark tones
    qs = np.percentile(values, np.linspace(3, 97, tones))
    out = []
    for i in range(tones):
        q = 0.5 if np.median(values) < 80 else 0.0
        wanted = (1 - q) * (low + (high - low) * i / (tones - 1)) + q * qs[i]
        nearest = np.argsort(np.abs(values - wanted))[:max(3, len(pixels) // 8)]
        colour = pixels[nearest].mean(axis=0)
        out.append(np.clip(colour * wanted / max(1.0, luma(colour[None])[0]), 0, 255))
    return np.array(out)


class IconInfo:
    """what the icon says: its silhouette's proportions and the colours of its regions"""

    def __init__(self, sprites, item_id):
        from paperdoll_kit import icon, palette
        a = np.array(icon(sprites, item_id)).astype(np.float32)
        self.pal = palette(sprites, item_id)
        m = a[..., 3] > 0
        ys, xs = np.nonzero(m)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        self.rgba = a[y0:y1, x0:x1]
        # the icon's pixels without its black outline ring (dark plates inside it are the item's colour)
        mm = m[y0:y1, x0:x1]
        dark = luma(self.rgba[..., :3]) < 30
        ring = mm & ~ndimage.binary_erosion(mm)
        self.mask = mm & ~(ring & dark) & (luma(self.rgba[..., :3]) > 12)
        H, W = self.mask.shape
        widths = np.array([np.ptp(np.nonzero(r)[0]) + 1 if r.any() else 0 for r in m[y0:y1, x0:x1]], float)
        self.H, self.W = H, W
        top = widths[: max(1, int(H * 0.45))].max()
        mid = np.median(widths[int(H * 0.45): max(int(H * 0.45) + 1, int(H * 0.72))])
        low = widths[int(H * 0.75):].max() if H > 4 else mid
        self.shoulder = float(top / max(mid, 1))  # > 1.25: pauldrons
        self.flare = float(low / max(mid, 1))  # > 1.1: a skirt or tassets
        self.long = float(H / max(top, 1))

    def region_ramp(self, x0, x1, y0, y1, fallback=None):
        """the ramp of the icon's pixels in a box (fractions of its size), from its largest colour group"""
        from paperdoll_kit import clusters
        H, W = self.mask.shape
        sub = self.rgba[int(y0 * H): max(int(y0 * H) + 1, int(y1 * H)), int(x0 * W): max(int(x0 * W) + 1, int(x1 * W))]
        msk = self.mask[int(y0 * H): max(int(y0 * H) + 1, int(y1 * H)), int(x0 * W): max(int(x0 * W) + 1, int(x1 * W))]
        px = sub[msk][:, :3]
        if len(px) < 10:
            return fallback if fallback is not None else self.pal["main"]
        labels, centres = clusters(px, 2)
        sizes = np.bincount(labels, minlength=2)
        big = px[labels == np.argmax(sizes)]
        # two groups of the same hue (light and dark of one metal) are one colour: its whole ramp
        if np.linalg.norm(centres[0][:2] - centres[1][:2]) < 0.18 or len(big) < 8:
            big = px
        return ramp_of(big)


# ------------------------------------------------------------------ the armour's design

def words(name, *keys):
    import re
    return any(re.search(r"\b" + k, name) for k in keys)


class Design:
    """the pieces an armour has and their sizes, from its name and icon"""

    def __init__(self, entry, info):
        import paperdoll_molds
        name = entry["name"].lower()
        kind = paperdoll_molds.kind_of(entry) or "plate"
        if words(name, "chain", "mail") and kind == "plate" and not words(name, "plate"):
            kind = "chain"
        self.kind = kind
        mat = {"golden": "plate", "plate": "plate", "scale": "scale", "chain": "chain", "leather": "leather",
               "fur": "fur", "cloth": "cloth", "coat": "cloth", "robe": "cloth", "dress": "cloth", "cape": "cloth"}[kind]
        if kind == "plate" and info.pal["material"] != "metal" and words(name, "native", "zaoan", "lavos"):
            mat = "scale" if words(name, "native") else "plate"
        self.material = mat
        self.metal = mat in ("plate", "scale", "chain")
        sh = info.shoulder
        self.pauldron = 0.0
        if mat in ("plate", "scale") or kind in ("golden",):
            self.pauldron = float(np.clip(2.9 + (sh - 1.15) * 3.0, 2.9, 3.8))
        elif mat in ("leather", "fur") and sh > 1.3:
            self.pauldron = 1.6
        # skirt length, as a fraction of pelvis->knee (1.0) ... ankle (2.0)
        if kind in ("robe", "dress"):
            self.skirt = 1.95
        elif kind == "coat":
            self.skirt = 1.25
        elif kind == "cape":
            self.skirt = 0.0
        else:
            self.skirt = float(np.clip(0.3 + (info.flare - 0.85) * 0.8, 0.3, 0.55))
            if info.long > 1.3 and mat in ("cloth", "leather"):
                self.skirt = 1.0
        self.tassets = mat == "plate" and self.skirt < 1.0
        if self.tassets:
            self.tasset_len = float(np.clip(0.35 + (info.flare - 0.85) * 0.6, 0.35, 0.6))
            self.skirt = 0.0
        self.sleeves = {"plate": 0.0, "scale": 0.45, "chain": 0.5, "leather": 0.35, "fur": 0.4, "cloth": 0.7}[mat]
        if kind in ("robe", "dress"):
            self.sleeves = 1.6  # down to the wrist, wide
        if kind == "cape":
            self.sleeves = 0.0
        self.rerebrace = False  # plates over the upper arm under the pauldron
        self.cape = kind == "cape" or words(name, "cape", "cloak", "mantle", "paladin")
        self.gorget = mat in ("plate", "scale")
        self.belt = mat in ("leather", "cloth", "chain", "fur") and kind not in ("cape",)
        self.cuirass = True


class Ramps:
    def __init__(self, info, design):
        P = info.pal
        main = info.region_ramp(0.25, 0.75, 0.15, 0.55, P["main"])
        self.r = {
            "chest": main,
            "abdomen": info.region_ramp(0.3, 0.7, 0.5, 0.78, main),
            "pauldron": info.region_ramp(0.0, 0.3, 0.0, 0.35, main) * 0.5 + info.region_ramp(0.7, 1.0, 0.0, 0.35, main) * 0.5,
            "skirt": info.region_ramp(0.15, 0.85, 0.78, 1.0, main),
            "sleeve": info.region_ramp(0.0, 0.22, 0.3, 0.65, main) * 0.5 + info.region_ramp(0.78, 1.0, 0.3, 0.65, main) * 0.5,
            "accent": P["accent"] if P["accent"] is not None else np.clip(np.asarray(main) * 0.72, 0, 255),
            "cape": info.region_ramp(0.0, 1.0, 0.5, 1.0, main) if design.kind == "cape" else
            info.region_ramp(0.0, 0.25, 0.3, 1.0, main) * 0.5 + info.region_ramp(0.75, 1.0, 0.3, 1.0, main) * 0.5,
        }
        for k in list(self.r):
            self.r[k] = np.asarray(self.r[k], float)
        self.names = list(self.r)

    def index(self, name):
        return self.names.index(name)


# ------------------------------------------------------------------ the armour in one frame

PIECES = ["occ", "cuirass", "pauldron_l", "pauldron_r", "sleeve_l", "sleeve_r", "skirt", "cape", "gorget", "belt",
          "rere_l", "rere_r"]
PID = {n: i for i, n in enumerate(PIECES)}


def torso_point(J, ax, t, phi, rx, ry):
    """a point of an elliptic tube around the torso axis: t 0 at the pelvis, 1 at the neck; phi 0 at the front,
    pi/2 at the figure's left; rx, ry half-widths (lateral, forward)"""
    up, lat, fwd = ax
    centre = J["pelvis"][None, None] * 0 + (J["pelvis"] + (J["neck"] - J["pelvis"]) * t[..., None])
    d = np.sin(phi)[..., None] * lat * rx[..., None] + np.cos(phi)[..., None] * fwd * ry[..., None]
    nrm = np.sin(phi)[..., None] * lat / rx[..., None] + np.cos(phi)[..., None] * fwd / ry[..., None]
    return centre + d, nrm


def chest_profile(t):
    """the torso's half-widths along t (lateral, forward), skin"""
    rx = np.interp(t, [-0.3, 0.0, 0.35, 0.7, 0.92, 1.0], [4.3, 4.2, 4.0, 5.0, 5.4, 5.0])
    ry = np.interp(t, [-0.3, 0.0, 0.35, 0.7, 0.92, 1.0], [2.9, 2.8, 2.7, 3.3, 3.2, 2.8])
    return rx, ry


def build(frame, design, ramps):
    J, lateral, forward = rig(frame)
    ax = frame_axes(J, lateral, forward)
    up, lat, fwd = ax
    R = body_data()["radii"]
    S = Samples()
    occ = PID["occ"]
    # --- body proxies: they hide what is behind them
    sphere(S, J["head"], R["head_a"] * 0.95, occ)
    capsule(S, J["neck"], J["head"], 1.8, 2.5, occ)
    for side in "lr":
        capsule(S, J[side + "_shoulder"], J[side + "_elbow"], R["upper_arm"], R["upper_arm"] * 0.92, occ)
        capsule(S, J[side + "_elbow"], J[side + "_wrist"], R["forearm"], R["forearm"] * 0.9, occ)
        sphere(S, J[side + "_wrist"], R["hand"] * 1.1, occ)
        capsule(S, J[side + "_hip"], J[side + "_knee"], R["thigh"], R["thigh"] * 0.92, occ)
        capsule(S, J[side + "_knee"], J[side + "_ankle"], R["shin"], R["shin"] * 0.9, occ)
        capsule(S, J[side + "_ankle"], J[side + "_toe"], R["foot"], R["foot"] * 0.9, occ)
    L = np.linalg.norm(J["neck"] - J["pelvis"])
    # --- the cuirass
    th = 0.75 if design.metal else 0.55
    t0 = -0.12
    nt = int(L * 1.15 / STEP)
    nph = int(2 * math.pi * 6.0 / STEP)
    t, ph = grid(nt, nph)
    t = t0 + t * (1.0 - t0)
    ph = ph * 2 * math.pi
    rx, ry = chest_profile(t)
    rx, ry = rx + th, ry + th
    # the chest bulges forward
    ry = ry + np.where(np.cos(ph) > 0, 0.5 * np.clip((t - 0.45) / 0.3, 0, 1) * np.cos(ph) ** 2, 0)
    P, N = torso_point(J, ax, t, ph, rx, ry)
    region, shift, rmp = paint_cuirass(design, ramps, t, ph, L)
    S.add(P, N, PID["cuirass"], region, shift, rmp)
    # the top: from the shoulder line in to the neck (a yoke seen from above)
    nk, nph2 = int(5 / STEP), nph
    k, ph2 = grid(nk, nph2)
    ph2 = ph2 * 2 * math.pi
    rx1, ry1 = chest_profile(np.ones(1))
    rxa = (rx1[0] + th) * (1 - k) + (1.9 + th) * k
    rya = (ry1[0] + th) * (1 - k) + (1.6 + th) * k
    rise = 0.5 * np.sin(k * math.pi / 2) / L
    P, N0 = torso_point(J, ax, 1.0 + rise, ph2, rxa, rya)
    N = N0 / np.linalg.norm(N0, axis=-1, keepdims=True) * 0.5 + up * 0.9
    reg = np.full(k.shape, 1, np.int64)
    S.add(P, N, PID["cuirass"], reg, -0.2, ramps.index("chest"))
    # --- gorget: a ring round the neck
    if design.gorget:
        g, ph3 = grid(int(1.6 / STEP), int(2 * math.pi * 3 / STEP))
        ph3 = ph3 * 2 * math.pi
        P, N = torso_point(J, ax, 1.0 + (1.3 + g * 1.2) / L, ph3, np.full(g.shape, 2.6 + th), np.full(g.shape, 2.3 + th))
        S.add(P, N + up * 0.3, PID["gorget"], 0, 0.0, ramps.index("accent") if design.kind != "golden" else ramps.index("chest"))
    # --- belt
    if design.belt:
        b, ph4 = grid(int(1.4 / STEP), nph)
        ph4 = ph4 * 2 * math.pi
        tb = 0.08 + b * 1.4 / L
        rxb, ryb = chest_profile(tb)
        P, N = torso_point(J, ax, tb, ph4, rxb + th + 0.35, ryb + th + 0.35)
        buckle = (np.cos(ph4) > 0.93)
        S.add(P, N, PID["belt"], buckle.astype(np.int64), np.where(buckle, 1.2, 0.0), ramps.index("accent"))
    # --- skirt / tassets / robe
    if design.skirt > 0:
        skirt(S, J, ax, design, ramps, L)
    if design.tassets:
        for side, sg in (("l", 1), ("r", -1)):
            tasset(S, J, ax, side, sg, design, ramps)
    # --- sleeves and rerebraces
    for side, sg in (("l", 1), ("r", -1)):
        sh, el, wr = J[side + "_shoulder"], J[side + "_elbow"], J[side + "_wrist"]
        if design.sleeves > 0:
            ua = R["upper_arm"]
            if design.sleeves <= 1.0:
                end = sh + (el - sh) * min(1.0, design.sleeves * 1.6)
                capsule(S, sh, end, ua + th + 0.25, ua + th + 0.1, PID["sleeve_" + side], occ=False,
                        ramp=ramps.index("sleeve"), caps=False, shift_fn=lambda t, p: sleeve_shift(design, t, p))
                sphere(S, sh, ua + th + 0.25, PID["sleeve_" + side], occ=False, ramp=ramps.index("sleeve"))
            else:
                capsule(S, sh, el, ua + th + 0.3, ua + th + 0.6, PID["sleeve_" + side], occ=False,
                        ramp=ramps.index("sleeve"), caps=False, shift_fn=lambda t, p: sleeve_shift(design, t, p))
                sphere(S, sh, ua + th + 0.3, PID["sleeve_" + side], occ=False, ramp=ramps.index("sleeve"))
                capsule(S, el, el + (wr - el) * 0.85, ua + th + 0.6, ua + th + 1.5, PID["sleeve_" + side], occ=False,
                        ramp=ramps.index("sleeve"), caps=False, shift_fn=lambda t, p: sleeve_shift(design, t, p) - 0.2)
        if design.rerebrace:
            end = sh + (el - sh) * 0.8
            capsule(S, sh, end, R["upper_arm"] + 0.7, R["upper_arm"] + 0.55, PID["rere_" + side], occ=False,
                    ramp=ramps.index("pauldron"), caps=False,
                    shift_fn=lambda t, p: np.where((t * 3) % 1 < 0.28, -1.0, 0.25),
                    region=0)
        if design.pauldron > 0:
            pauldron(S, J, ax, side, sg, design, ramps)
    # --- cape
    if design.cape:
        cape(S, J, ax, design, ramps, L)
    return S, J, ax


def sleeve_shift(design, t, p):
    if design.material == "chain":
        return 0.0
    return np.where(t > 0.85, -0.6, 0.0)


def paint_cuirass(design, ramps, t, ph, L):
    """region keys, tone shifts and ramps of the cuirass's samples"""
    front = np.cos(ph)
    region = np.zeros(t.shape, np.int64)
    shift = np.zeros(t.shape, np.float32)
    rmp = np.full(t.shape, ramps.index("chest"), np.int8)
    m = design.material
    tl = t * L  # world units along the torso
    arc = ph * 6.0  # world units round it
    if m == "plate":
        # chest plate: t > 0.48; abdomen: lames below, each a region; back plate one region
        lame = np.clip(((0.48 - t) * L / 3.2).astype(int) + 1, 0, 5)
        region = np.where(t > 0.48, 10, 20 + lame)
        region = np.where(front < -0.15, 30, region)  # the back plate
        # each lame lighter at its top (it overlaps the one below)
        shift = np.zeros(t.shape)
        # the chest plate's ridge down the middle, the rim of the armholes
        shift = shift + np.where((t > 0.48) & (np.abs(np.sin(ph)) < 0.12) & (front > 0), 0.7, 0.0)
        rmp = np.where((t <= 0.48) & (front >= -0.15), ramps.index("abdomen"), rmp)
        if ramps.r["accent"] is not None:
            # trims: the chest plate's lower rim
            trim = (t > 0.48) & (t < 0.48 + 0.9 / L) & (front > -0.15)
            rmp = np.where(trim, ramps.index("accent"), rmp)
            region = np.where(trim, 11, region)
    elif m == "scale":
        row = np.floor(tl / 1.6)
        off = (row % 2) * 0.5
        cell = (arc / 2.0 + off) % 1
        inrow = (tl / 1.6) % 1
        # a scale: lit at its top, dark at its lower rim
        shift = np.where(inrow > 0.72, 0.8, np.where(inrow < 0.28, -0.9, 0.0)) + np.where(np.abs(cell - 0.5) > 0.4, -0.5, 0)
        rmp = np.where(t < 0.45, ramps.index("abdomen"), rmp)
    elif m == "chain":
        a = np.floor(arc / 1.0) + np.floor(tl / 1.0)
        shift = np.where(a % 2 == 0, 0.45, -0.45)
    elif m == "leather":
        # a front panel, stitched seams down the sides, a darker lower half
        seam = np.abs(np.abs(np.sin(ph)) - 0.55) < 0.06
        region = np.where(np.abs(np.sin(ph)) < 0.55, 1, 2) + np.where(front < 0, 2, 0)
        shift = np.where(seam, -0.8, 0.0) + np.where(t < 0.4, -0.3, 0.0)
        shift = shift + np.where((np.abs(np.sin(ph)) < 0.5) & (front > 0) & ((tl / 2.0) % 1 < 0.2) & (t > 0.45), -0.7, 0)
    elif m == "fur":
        n = np.sin(arc * 2.3 + 1.7 * np.sin(tl * 1.3)) + np.sin(tl * 2.9 + arc * 0.7)
        shift = np.where(n > 1.0, 0.6, np.where(n < -1.0, -0.6, 0.0))
    else:  # cloth: folds and a front opening for coats and robes
        fold = np.sin(arc * 1.3 + 0.6 * np.sin(tl * 0.5))
        shift = np.where(fold > 0.85, -0.5, 0.0)
        if design.kind in ("robe", "coat", "dress"):
            opening = (np.abs(np.sin(ph)) < 0.09) & (front > 0) & (t > 0.55)
            shift = np.where(opening, -1.0, shift)
            rmp = np.where((np.abs(np.sin(ph)) < 0.2) & (front > 0) & (t > 0.62), ramps.index("accent"), rmp)
    return region, shift, rmp


def pauldron(S, J, ax, side, sg, design, ramps):
    """a dome over the shoulder in 2-3 lames"""
    up, lat, fwd = ax
    sh, el = J[side + "_shoulder"], J[side + "_elbow"]
    r = design.pauldron
    arm = (el - sh) / max(np.linalg.norm(el - sh), 1e-3)
    out = lat * sg
    axis = out * 0.55 + up * 0.75 - arm * 0.15
    axis /= np.linalg.norm(axis)
    C = sh + out * 1.7 + up * 0.4
    e1 = np.cross(axis, fwd); e1 /= np.linalg.norm(e1)
    e2 = np.cross(axis, e1)
    n = max(12, int(2 * math.pi * r / STEP))
    u, v = grid(n, n // 2)
    ph = u * 2 * math.pi
    pol = v * math.radians(125)  # from the top down past the equator: a deep dome
    d = (np.cos(pol)[..., None] * axis + np.sin(pol)[..., None] * (np.cos(ph)[..., None] * e1 + np.sin(ph)[..., None] * e2))
    scale = np.array([1.0, 1.0, 1.0])
    # an ellipsoid: flatter along its axis, wider out over the arm
    ca, c1, c2 = d @ axis, d @ e1, d @ e2
    sa, s1, s2 = 0.75, 1.0, 1.15
    P = C + r * (ca[..., None] * axis * sa + c1[..., None] * e1 * s1 + c2[..., None] * e2 * s2)
    d = ca[..., None] * axis / sa + c1[..., None] * e1 / s1 + c2[..., None] * e2 / s2
    lame = np.clip((pol / math.radians(125) * 3).astype(int), 0, 2)
    frac = (pol / math.radians(125) * 3) % 1
    shift = np.where(frac < 0.25, 0.5, 0.0)
    if design.material == "scale":
        shift = np.where(((ph * r / 1.8 + lame * 0.5) % 1) > 0.75, -0.7, shift)
    rim = pol > math.radians(112)
    rmp = np.where(rim & (design.kind in ("plate", "golden")), ramps.index("accent"), ramps.index("pauldron"))
    if design.kind == "golden":
        rmp = np.full(pol.shape, ramps.index("pauldron"))
    region = lame + 1 + np.where(rim, 10, 0)
    S.add(P, d, PID["pauldron_" + side], region, shift, rmp)
    # the underside (seen from below the rim in some ways): darker
    S.add(C + (r - 0.25) * d, -d, PID["pauldron_" + side], 9, -0.6, ramps.index("pauldron"))


def tube(S, A, B, ra, rb, ref, piece, phi_range, paint, occ=False, flip=False):
    """a part of a tapered tube from A to B, phi 0 toward `ref` (made perpendicular to the axis);
    paint(t, phi) -> (region, shift, ramp)"""
    axis = B - A
    L = max(np.linalg.norm(axis), 1e-3)
    w = axis / L
    e2 = ref - w * (ref @ w)
    e2 /= max(np.linalg.norm(e2), 1e-6)
    e1 = np.cross(w, e2)
    nu = max(4, int(L / STEP))
    nv = max(8, int(max(ra, rb) * (phi_range[1] - phi_range[0]) / STEP))
    t, ph = grid(nu, nv)
    ph = phi_range[0] + ph * (phi_range[1] - phi_range[0])
    r = ra + (rb - ra) * t
    n = np.cos(ph)[..., None] * e2 + np.sin(ph)[..., None] * e1
    P = A + t[..., None] * axis + r[..., None] * n
    region, shift, rmp = paint(t, ph)
    S.add(P, n, piece, region, shift, rmp, occ)
    S.add(P - n * 0.15, -n, piece, 99, -1.0, rmp, occ)


def tasset(S, J, ax, side, sg, design, ramps):
    """two lames of plate over the front and outer side of a thigh, moving with it"""
    up, lat, fwd = ax
    hip, knee = J[side + "_hip"], J[side + "_knee"]
    A = hip + up * 1.2
    B = hip + (knee - hip) * design.tasset_len
    ref = fwd * 0.8 + lat * sg * 0.6
    R = body_data()["radii"]["thigh"]
    def paint(t, ph):
        lame = (t * 2.0).astype(int)
        frac = (t * 2.0) % 1
        shift = np.where(frac < 0.3, 0.6, 0.0)
        hem = t > 0.88
        rmp = np.where(hem, ramps.index("accent"), ramps.index("skirt"))
        return 200 + lame, shift, rmp
    tube(S, A, B, R + 1.3, R + 2.0, ref, PID["skirt"], (-1.7, 1.7), paint)


def skirt(S, J, ax, design, ramps, L):
    """a skirt round the hips, down to design.skirt (1 knee, 2 ankle), enclosing the legs as they move"""
    up, lat, fwd = ax
    pel = J["pelvis"]
    length_knee = np.mean([np.linalg.norm(J[s + "_knee"] - J[s + "_hip"]) for s in "lr"]) + 1.0
    length_ank = np.mean([np.linalg.norm(J[s + "_ankle"] - J[s + "_knee"]) for s in "lr"])
    total = length_knee * min(design.skirt, 1.0) + length_ank * max(design.skirt - 1.0, 0.0)
    top = pel + up * 0.2 * L
    nt = max(6, int((total + 0.2 * L) / STEP))
    nph = int(2 * math.pi * 7 / STEP)
    t, ph = grid(nt, nph)
    ph = ph * 2 * math.pi
    s = t * (total + 0.2 * L)  # distance down from the top
    # the legs' points at that depth down, in the body's frame: the skirt encloses them
    def leg_at(side, dist):
        hip, knee, ank = J[side + "_hip"], J[side + "_knee"], J[side + "_ankle"]
        l1 = np.linalg.norm(knee - hip)
        a = np.clip(dist / max(l1, 1e-3), 0, 1)[..., None]
        p1 = hip + (knee - hip) * a
        b = np.clip((dist - l1) / max(np.linalg.norm(ank - knee), 1e-3), 0, 1)[..., None]
        return np.where((dist > l1)[..., None], knee + (ank - knee) * b, p1)
    d_leg = np.clip(s - 0.2 * L, 0, None)
    lp, rp = leg_at("l", d_leg), leg_at("r", d_leg)
    mid = (lp + rp) / 2
    centre_base = top - up * s[..., None]
    # follow the legs' mean, sideways and forward only
    off = mid - centre_base
    off = off - up * (off @ up)[..., None]
    w = np.clip(s / (0.2 * L + 2.0), 0, 1)[..., None]
    centre = centre_base + off * w
    spread_lat = np.abs(((lp - rp) @ lat)) / 2
    spread_fwd = np.abs(((lp - rp) @ fwd)) / 2
    flare = 1.0 + 0.45 * np.clip(s / max(total, 1), 0, 1) * (1.5 if design.skirt > 1.2 else 1.0)
    rx0, ry0 = chest_profile(np.zeros(1))
    th = 0.75 if design.metal else 0.55
    rx = np.maximum((rx0[0] + th) * flare, spread_lat + 2.6 + th * 1.4)
    ry = np.maximum((ry0[0] + th) * flare, spread_fwd + 2.4 + th * 1.4)
    d = np.sin(ph)[..., None] * lat * rx[..., None] + np.cos(ph)[..., None] * fwd * ry[..., None]
    P = centre + d
    N = np.sin(ph)[..., None] * lat / rx[..., None] + np.cos(ph)[..., None] * fwd / ry[..., None]
    N = N / np.linalg.norm(N, axis=-1, keepdims=True) + up * 0.25
    m = design.material
    region = np.zeros(t.shape, np.int64)
    shift = np.zeros(t.shape, np.float32)
    rmp = np.full(t.shape, ramps.index("skirt"))
    hem = s > total + 0.2 * L - 1.0
    if design.tassets:
        # plates: front-left, front-right, sides, back; each in 2 lames
        sector = np.floor(((ph + math.pi / 8) % (2 * math.pi)) / (math.pi / 4)).astype(int)
        lame = (s / 2.2).astype(int)
        region = 100 + sector * 10 + lame
        shift = np.where(((s / 2.2) % 1) < 0.3, 0.6, 0.0)
        rmp = np.where(hem, ramps.index("accent"), rmp)
    elif m == "scale":
        row = np.floor(s / 1.6); cell = (ph * 7 / 2.0 + (row % 2) * 0.5) % 1; inrow = (s / 1.6) % 1
        shift = np.where(inrow < 0.28, 0.8, np.where(inrow > 0.72, -0.9, 0.0)) + np.where(np.abs(cell - 0.5) > 0.4, -0.5, 0)
    elif m == "chain":
        a = np.floor(ph * 7 / 1.0) + np.floor(s / 1.0)
        shift = np.where(a % 2 == 0, 0.45, -0.45)
    elif m in ("leather", "fur"):
        strip = np.floor(ph / (2 * math.pi) * 10).astype(int)
        region = 1 + strip
        shift = np.where(((ph / (2 * math.pi) * 10) % 1) < 0.15, -0.6, 0.0)
    else:
        fold = np.sin(ph * 7 + 0.4 * s)
        shift = np.where(fold > 0.8, -0.6, np.where(fold < -0.6, 0.3, 0.0))
        rmp = np.where(hem & (design.kind in ("robe", "dress")), ramps.index("accent"), rmp)
    S.add(P, N, PID["skirt"], region, shift, rmp)
    # inside of the skirt (seen through the gap between the legs / at the hem): dark
    S.add(P - d * 0.06, -N, PID["skirt"], 99, -1.0, ramps.index("skirt"))


def cape(S, J, ax, design, ramps, L):
    """a cloth hanging from the back of the shoulders down to the calves, flaring backward"""
    up, lat, fwd = ax
    neck = J["neck"]
    knee = (J["l_knee"] + J["r_knee"]) / 2
    ank = (J["l_ankle"] + J["r_ankle"]) / 2
    length = np.linalg.norm(neck - (knee * 0.5 + ank * 0.5))
    nu, nv = int(2 * 8 / STEP), int(length / STEP)
    u, v = grid(nu, nv)
    x = (u * 2 - 1)  # -1 right .. 1 left
    s = v * length
    half = 5.6 + 1.2 * v  # wider toward the hem
    back = 3.5 + 1.2 * v  # behind the back, flaring out a little
    wrap = np.cos(x * math.pi / 2 * 0.9)  # the cape wraps round the sides
    P = (neck - up * s[..., None] + lat * (x * half)[..., None]
         - fwd * (back * (0.35 + 0.65 * wrap))[..., None] + fwd * ((1 - wrap) * 1.5)[..., None])
    # the top rolls over the shoulders
    top = v < 0.08
    P = P + up * (np.where(top, 0.8, 0.0))[..., None]
    dPdx = np.gradient(P, axis=0)
    dPdv = np.gradient(P, axis=1)
    N = np.cross(dPdv, dPdx)
    N = np.where(((N @ fwd) > 0)[..., None], -N, N)  # outward = backward
    fold = np.sin(x * 9 + v * 2.0)
    shift = np.where(fold > 0.75, 0.5, np.where(fold < -0.7, -0.6, 0.0))
    hem = v > 0.96
    rmp = np.where(hem, ramps.index("accent"), ramps.index("cape"))
    S.add(P, N, PID["cape"], 0, shift, rmp)
    S.add(P + fwd * 0.12, -N, PID["cape"], 98, -0.6, ramps.index("cape"))  # its inside


# ------------------------------------------------------------------ rendering

def resolve(S):
    """the samples splatted into a SS-times z-buffer, then one sample per pixel (the one nearest its centre of the
    pixel's majority class: empty, body proxy, armour)"""
    P, N, piece, region, shift, ramp, occ, spec = S.cat()
    x, y, depth = project(P)
    n = 64 * SS
    ix, iy = np.floor(x * SS).astype(int), np.floor(y * SS).astype(int)
    ok = (ix >= 0) & (ix < n) & (iy >= 0) & (iy < n)
    idx = np.nonzero(ok)[0]
    pix = iy[idx] * n + ix[idx]
    order = np.lexsort((depth[idx], pix))
    pix_sorted = pix[order]
    last = np.r_[pix_sorted[1:] != pix_sorted[:-1], True]
    win = idx[order[last]]
    wpix = pix_sorted[last]
    sub = np.full(n * n, -1, np.int64)
    sub[wpix] = win
    sub = sub.reshape(64, SS, 64, SS).transpose(0, 2, 1, 3).reshape(64, 64, SS * SS)
    cls = np.where(sub < 0, 0, np.where(occ[np.maximum(sub, 0)], 1, 2))
    counts = np.stack([(cls == k).sum(-1) for k in range(3)], -1)
    # an armour pixel needs half of the pixel; a proxy over it wins when it covers more than the armour
    is_arm = counts[..., 2] * 2 >= SS * SS * 0.9
    is_arm &= counts[..., 2] >= counts[..., 1]
    # the sample nearest the pixel's centre among the armour's
    cy, cx = np.meshgrid(np.arange(SS), np.arange(SS), indexing="ij")
    dist = ((cy - (SS - 1) / 2) ** 2 + (cx - (SS - 1) / 2) ** 2).reshape(-1)
    pref = np.where(cls == 2, dist[None, None], 1e9)
    k = np.argmin(pref, -1)
    chosen = np.take_along_axis(sub, k[..., None], -1)[..., 0]
    chosen = np.where(is_arm, chosen, -1)
    front_occ = (counts[..., 1] * 2 >= SS * SS) & ~is_arm
    return chosen, dict(N=N, P=P, piece=piece, region=region, shift=shift, ramp=ramp, depth=depth), front_occ


def shade(frame_px, A, ramps, design, J=None):
    """tones of the chosen samples: toon light from the top left, 4-5 tones of each piece's ramp"""
    sel = frame_px >= 0
    out = np.zeros((64, 64, 3))
    tone = np.full((64, 64), -1, np.int32)
    if not sel.any():
        return out, tone
    i = frame_px[sel]
    Nn = A["N"][i]
    Lw = light_world()
    lam = Nn @ Lw
    # higher on the body is lighter (Tibia's shirts and armours lighten toward the shoulders)
    hn = 0.0
    if J is not None:
        L = np.linalg.norm(J["neck"] - J["pelvis"])
        hn = np.clip((A["P"][i][:, 1] - J["pelvis"][1]) / L - 0.5, -1.5, 1.0)
    v = lam + 0.22 * A["shift"][i] + 0.18 * hn
    # toon: fixed bands, blended with the rank so that every item uses its ramp's range
    rank = (v.argsort().argsort() + 0.5) / len(v)
    vn = np.clip((v + 0.35) / 1.25, 0, 1)
    w = 0.55 * vn + 0.45 * rank
    cuts = [0.14, 0.38, 0.68, 0.90] if design.metal else [0.16, 0.44, 0.78, 2.0]
    levels = 1 + np.searchsorted(cuts, w)
    levels = np.where(A["shift"][i] >= 0.5, np.minimum(levels + 1, 5 if design.metal else 4), levels)
    if design.metal:
        Hh = Lw + view_dir(); Hh /= np.linalg.norm(Hh)
        specv = (Nn @ Hh)
        levels = np.where((specv > 0.97) & (A["shift"][i] >= 0), 5, levels)
    levels = np.where(A["shift"][i] <= -1.4, 0, levels)
    names = ramps.names
    rgb = np.zeros((len(i), 3))
    for k in np.unique(A["ramp"][i]):
        m = A["ramp"][i] == k
        rgb[m] = ramps.r[names[k]][levels[m]]
    out[sel] = rgb
    tone[sel] = levels
    return out, tone


def smooth_tones(tone, rgb, chosen, A, ramps):
    """a 3x3 mode filter of the tones inside each region (no speckles), recoloured from the ramps"""
    item = chosen >= 0
    c = np.maximum(chosen, 0)
    key = np.where(item, A["piece"][c] * 1000 + A["region"][c], -1)
    best = tone.copy()
    bestc = np.zeros(tone.shape, int)
    for lv in range(6):
        cnt = np.zeros(tone.shape, int)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                cnt += (np.roll(np.roll(tone, dy, 0), dx, 1) == lv) & (np.roll(np.roll(key, dy, 0), dx, 1) == key)
        better = cnt > bestc
        best = np.where(better, lv, best)
        bestc = np.where(better, cnt, bestc)
    own = np.zeros(tone.shape, int)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            own += (np.roll(np.roll(tone, dy, 0), dx, 1) == tone) & (np.roll(np.roll(key, dy, 0), dx, 1) == key)
    change = item & (own <= 2) & (bestc >= 4) & (tone != 0)
    tone = np.where(change, best, tone)
    out = rgb.copy()
    ri = A["ramp"][c]
    for k in np.unique(ri[change]) if change.any() else []:
        m = change & (ri == k)
        out[m] = ramps.r[ramps.names[k]][tone[m]]
    return tone, out


class Armour3D:
    archetype = "x5 armour3d"

    def __init__(self, sprites, entry, body=None):
        self.entry = entry
        self.info = IconInfo(sprites, entry["id"])
        self.design = Design(entry, self.info)
        self.ramps = Ramps(self.info, self.design)
        self.body = body
        self.on_top = {0: True, 1: True, 2: True, 3: True}
        self.cache = {}

    def frame(self, f):
        f = tuple(f)
        if f in self.cache:
            return self.cache[f]
        S, J, ax = build(f, self.design, self.ramps)
        chosen, A, front_occ = resolve(S)
        rgb, tone = shade(chosen, A, self.ramps, self.design, J)
        if self.design.material not in ("scale", "chain", "fur"):
            tone, rgb = smooth_tones(tone, rgb, chosen, A, self.ramps)
        item = chosen >= 0
        base = self.body.base(f) if self.body is not None else None
        if base is not None:
            from paperdoll import HEAD
            # the head is drawn over the collar and the cuirass; a pauldron nearer than the head stays over it
            pc = A["piece"][np.maximum(chosen, 0)]
            near_piece = np.isin(pc, [PID["pauldron_l"], PID["pauldron_r"], PID["cape"]])
            item &= (base["zones"] != HEAD) | near_piece
        # lines: where two regions or pieces meet, on the side that is further / below
        piece = np.where(item, A["piece"][np.maximum(chosen, 0)], -1)
        region = np.where(item, A["region"][np.maximum(chosen, 0)], -1)
        depth = np.where(item, A["depth"][np.maximum(chosen, 0)], -1e9)
        key = piece * 1000 + region
        line = np.zeros((64, 64), bool)
        for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            ok = np.roll(np.roll(item, dy, 0), dx, 1)
            k2 = np.roll(np.roll(key, dy, 0), dx, 1)
            d2 = np.roll(np.roll(depth, dy, 0), dx, 1)
            p2 = np.roll(np.roll(piece, dy, 0), dx, 1)
            diff = item & ok & (k2 != key)
            # between pieces: the one behind gets the line; between regions of a piece: the one below (dy < 0
            # means the neighbour is above on screen, i.e. it overlaps this one)
            line |= diff & (p2 != piece) & (d2 > depth + 0.15)
            line |= diff & (p2 == piece) & ((dy == 1) | (dx == 1) & (dy == 0)) & (k2 % 1000 != key % 1000) & (region != 99)
        # no noise: a pixel whose tone none of its 4 neighbours shares takes the most common neighbour tone
        tone2 = tone.copy()
        rgb2 = rgb.copy()
        same = np.zeros((64, 64), int)
        for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            same += (np.roll(np.roll(tone, dy, 0), dx, 1) == tone)
        lonely = item & (same == 0) & ~line
        ys, xs = np.nonzero(lonely)
        for y, x in zip(ys, xs):
            best, bc = None, 0
            for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
                yy, xx = y + dy, x + dx
                if 0 <= yy < 64 and 0 <= xx < 64 and item[yy, xx] and piece[yy, xx] == piece[y, x]:
                    c = sum(1 for ey, ex in ((0, 1), (1, 0), (0, -1), (-1, 0))
                            if 0 <= y + ey < 64 and 0 <= x + ex < 64 and tone[y + ey, x + ex] == tone[yy, xx])
                    if c > bc:
                        best, bc = (yy, xx), c
            if best is not None:
                rgb2[y, x] = rgb[best]
                tone2[y, x] = tone[best]
        rgb = rgb2
        ri = np.where(item, A["ramp"][np.maximum(chosen, 0)], 0)
        for k in np.unique(ri[line]):
            m = line & (ri == k)
            rgb[m] = self.ramps.r[self.ramps.names[k]][0] * 0.85
        # crumbs
        lab, cnt = ndimage.label(item)
        if cnt > 1:
            sizes = ndimage.sum(item, lab, range(1, cnt + 1))
            crumbs = np.isin(lab, 1 + np.nonzero(sizes <= 3)[0])
            if crumbs.sum() < item.sum():
                item &= ~crumbs
        out = np.zeros((64, 64, 4), np.uint8)
        out[item, :3] = np.clip(rgb[item], 0, 255)
        out[item, 3] = 255
        cross = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]])
        ring = ndimage.binary_dilation(item, structure=cross) & ~item
        if base is not None:
            skin = base["alpha"] & ~base["dark"]
            edge_on_skin = item & ndimage.binary_dilation(ring & skin, structure=cross)
            out[edge_on_skin, :3] = (out[edge_on_skin, :3] * 0.6).astype(np.uint8)
            outline = ring & ~skin
        else:
            outline = ring
        out[outline] = (0, 0, 0, 255)
        self.cache[f] = out
        return out


_BODY_OBJ = {}


def _body(sprites):
    try:
        import paperdoll_all
        b = paperdoll_all._state.get("body")
        if b is not None:
            return b
    except Exception:
        pass
    if "b" not in _BODY_OBJ:
        import paperdoll
        _BODY_OBJ["b"] = paperdoll.Body(sprites, BODY_JSON)
    return _BODY_OBJ["b"]


ADOPT_KINDS = ("robe", "coat")  # where the 3D render beat the moulds on the comparison sheets
# clear wins on compare_2_robes.png; robes the v4 engine draws from official robes keep their drawing
ADOPT_IDS = {3567, 8039, 10439, 826, 3562, 8041, 8064, 9400}


def make_x5_all(sprites, entry):
    """every body item drawn in 3D (for comparison sheets)"""
    if entry.get("slot") != "body":
        return None
    return Armour3D(sprites, entry, _body(sprites))


def make_x5(sprites, entry):
    """the 3D render for the body items it draws better than the moulds (long garments: robes, dresses, coats);
    None for the others (they keep their mould)"""
    if entry.get("slot") != "body":
        return None
    import paperdoll_molds
    from paperdoll_kit import V4_ENGINES
    if paperdoll_molds.kind_of(entry) not in ADOPT_KINDS or entry["id"] in V4_ENGINES["body"][1]:
        return None
    return Armour3D(sprites, entry, _body(sprites))


if __name__ == "__main__":
    import sys
    S_ = "/tmp/claude-0/-home-user/982a56b6-c70a-5d10-ad60-91d56c2c99f2/scratchpad"
    sys.path.insert(0, S_ + "/mapper")
    import paperdoll_all as A
    A._init("/home/user/brevesotserv-client/data/things/1525", S_ + "/mapper", BODY_JSON)
    from paperdoll_kit import catalog
    from PIL import Image
    cat = {e["id"]: e for e in catalog(A._state["sprites"], "/home/user/brevesotserv/data/items/items.xml")}
    ids = [int(x) for x in sys.argv[2].split(",")]
    row = []
    for i in ids:
        a = make_x5(A._state["sprites"], cat[i])
        print(i, cat[i]["name"], vars(a.design))
        pics = [A.wearing(A._state["body"], a.frame((w, False, 0, False)), (w, False, 0, False), []) for w in (2, 1, 0, 3)]
        row.append(np.concatenate(pics, 1))
    Image.fromarray(np.concatenate(row, 0)).resize((256 * 4, 64 * 4 * len(ids)), Image.NEAREST).save(sys.argv[1])
