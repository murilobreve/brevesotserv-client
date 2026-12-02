# paperdoll_x5_body3d: a 3D foundation for the paper doll.
#
# A 3D human body RIGGED to the fitted Citizen skeleton (tibia-body.json) in all 72 frames, the camera that
# reproduces the official sprites, and a small numpy software renderer (z-buffer rasteriser, toon shading lit
# from the top left, Tibia's 1 px dark outline, depth / normal / part passes) that draws any geometry attached
# to the body's bones into 64 x 64 frames.  Build armour as meshes around the body in REST SPACE, attach each
# mesh to a bone, and render: the rig poses it in every frame (4 ways x stand + 8 walk phases x on foot/mounted).
#
# ============================================================================================ API (read me)
#
#   import paperdoll_x5_body3d as b3
#   rig = b3.get_rig()                        # cached; lifts the 2D joints to 3D once (~5 s) and caches to .npz
#
# REST SPACE (where you model): the body standing, facing SOUTH, arms hanging.
#     x = east = the body's LEFT, y = south = FORWARD (the face is +y), z = UP; origin on the ground between
#     the feet; 1 unit ~ 1 pixel (laterally exactly 1 px; vertically 1 px along the screen diagonal).
#     rig.rest[name] -> np.array(3)           rest joints: head (the head's centre), neck, pelvis, l_/r_ shoulder,
#                                             elbow, wrist, hip, knee, ankle, toe  ("l_" = the body's own left, +x)
#     rig.radii                              body radii (px): head_a (vertical), head_b, chest, waist, upper_arm,
#                                             forearm, hand, hip, thigh, shin, foot
#     rig.bones                              names: torso hips head neck upper_arm_l/_r forearm_l/_r hand_l/_r
#                                             thigh_l/_r shin_l/_r foot_l/_r   (BONES below: start joint, end, twist ref)
#
# GEOMETRY: b3.Mesh(verts (n,3) rest space, faces (m,3) int, normals=None (smooth from faces), bone="torso",
#           material=1 (int, or an (m,) array per face), uv=None (n,2) optional, name="")
#   helpers, all in rest space, all return a Mesh (pass bone=, material=, name=):
#     b3.tube(a, b, profile, side=(1,0,0), depth=0.8, seg=20, cap0=True, cap1=True)
#         a surface of revolution from point a to point b; profile = [(t, r), ...] t in 0..1 along a->b, r the
#         radius across (along `side`), radius front/back = r * depth (elliptic cross-section).  The workhorse:
#         cuirasses, skirts, greaves, helmets, sleeves.
#     b3.cylinder(a, b, r0, r1=None, depth=1, caps=True)   b3.capsule(a, b, r0, r1=None, depth=1)
#     b3.ellipsoid(centre, radii (rx, ry, rz), seg=16, rings=10, cut=None)   cut=(axis, value): keep the part
#         where (p - centre) . axis / |axis| >= value * radius along it (a dome: cut=((0,0,1), -0.15))
#     b3.box(centre, size (sx, sy, sz))      b3.merge([meshes]) (same bone)    mesh.moved(offset) / .scaled(s, about)
#     rig.shell(part, grow=1.0, ...)         the body's own proxy for a part ("torso", "head", "upper_arm_l", ...)
#                                             inflated by `grow` px: the simplest armour is a body shell.
#
# RENDERING (one frame; frame = (way 0N 1E 2S 3W, moving, phase 0..7, mounted) as in outfit_parts.FRAMES):
#   g = b3.render(rig, frame, meshes, body=True)   -> G-buffer dict, 64x64 arrays:
#       "id"      int, -1 background, 0.. index into g["names"] (body parts are named "body:<part>")
#       "body"    bool, pixel shows the body proxy (it hides your mesh there: an arm in front of the cuirass)
#       "mesh"    bool, pixel shows one of YOUR meshes
#       "depth"   float, toward the viewer (larger = nearer; only compare within a frame)
#       "normal"  (64,64,3) world unit normals (x east, y south, z up), "rest" (64,64,3) rest-space position of the
#                 surface (texture by it: stripes at rest z, rivets near a rest point...), "uv" (64,64,2),
#       "material" int, "front" bool (front face; False = you see the inside of an open mesh),
#       "light"   (64,64) n . light in -1..1 (light from the top left of the screen, b3.light(way))
#   rgba = b3.shade(g, materials, outline=True, base_alpha=None)  -> 64x64x4 uint8: your meshes only, toon
#       shaded on a ramp per material, a dark seam where one of your parts passes behind another, 1 px dark outline
#       where the layer meets the background (base_alpha: the real body's alpha, paperdoll Body.base(f)["alpha"],
#       so the outline does not run over the body; default: the body proxy).
#       materials: {material id: b3.Material(ramp, glint=True, bands=None)} or {id: ramp}; ramp = (k,3) dark->light,
#       b3.ramp((r,g,b), k=5) builds one from a colour (shadows toward purple, lights toward warm yellow).
#   layer = b3.Layer(meshes, materials, rig=None, sprites=None, body=None)   engine-compatible (make_x5 style):
#       layer.frame(f) -> 64x64x4, layer.on_top {way: True}; pass sprites (or a paperdoll.Body as body=) so the
#       outline is cut against the real Citizen; layer.gbuffer(f) gives the G-buffer for your own post-passes.
#   b3.zoom_sheet(path, layer, body, frames=b3.SHOW)   big-pixel sheet: bare body above, wearing the layer below.
#   b3.make_x5(sprites, entry)   a DEMO engine (cuirass+pauldrons for body items, dome for head items, icon colour)
#       so compare.py runs on this pipeline:  compare.py OUT paperdoll_x5_body3d:make_x5 3357,3351,...
#
# TIPS for the armour3d / helmet3d / legs3d / weapon3d agents:
#   - model around rig.rest and rig.radii (rest: pelvis z ~15.8, neck ~25.2, head centre ~31.9, shoulders x +-4.4
#     at z ~23.7, hips x +-2.4 at z ~11.9, knees z ~7.1, ankles z 0.9; b3.head_radii(rig.radii) = the head solid
#     (4.9, 4.05, 5.27) across/front-back/up).  Make a piece 0.8-1.5 px bigger than the body part under it, or
#     the body proxy hides it (the z-buffer holds the body: an arm in front of the cuirass hides it, as it should).
#   - one mesh per rigid piece, on the bone that carries it (a pauldron on upper_arm_x, a greave on shin_x, a skirt
#     on hips, a weapon on hand_x: its rest origin is the wrist, the forearm's direction is the bone's z).
#   - bones STRETCH along their length per frame (0.6..1.6) and the torso/hips also widen with the frame's
#     shoulders/hips (WIDEN): the art is not rigid; a sphere on a limb can get oval in some frames.
#   - shade() is deliberately simple (bands of n.l, a glint, seams, outline); for Tibia-grade pixels post-process
#     the G-buffer yourself (g["rest"] for patterns/rivets, g["uv"], g["id"] for per-part palettes).
#   - per frame ~25 ms for body + a few meshes: all 72 frames of an item in ~2 s.
#
# POSING / CAMERA (if you need them):
#   rig.joints(frame) -> {name: world xyz}        rig.pose_points(points, bone, frame) -> world xyz
#   rig.bone_transform(bone, frame) -> (origin_rest, origin_world, M 3x3) with world = origin_world + M (p - origin_rest)
#   b3.camera(way) -> 3x3 T: T @ world -> (screen x, screen y, depth)  (screen pixels, centre of pixel i at i + .5)
#   b3.project(way, points) -> (n,3)      b3.view_dir(way) toward the viewer      b3.light(way) toward the light
#   b3.screen_frame(way) -> (right, down, toward) world unit vectors: a normal n is seen as (n.right, n.down, n.toward)
#   b3.LIGHT_SCREEN = (-0.38, -0.46, 0.80): the light in those screen terms (the same on the screen in every way)
#
# THE CAMERA (worked out from the Citizen, verify with `python paperdoll_x5_body3d.py check OUT_DIR`):
#   Tibia does not draw creatures in the map's oblique view (x right, y down, height up-left at SLANT).  The
#   figure's height goes up the screen diagonal and its width ACROSS that diagonal in every way (shoulders along
#   (1,-1) whether it faces S or E), so a figure is a front view turned 45 degrees, with its depth (the axis toward
#   the viewer) drawn obliquely.  The 2D joints give: up -> (-c, -c), lateral -> (a, -a) for every way, and the
#   face, the walk and which limb is in front give the depth axis.  It is a rigid parallel camera per PAIR of
#   ways, the two mirror images of each other about the screen's diagonal:
#       S and N: world x -> (a, -a), y -> (B1, B2), z -> (-c, -c)   (viewer 23 deg east of south, 30 deg above)
#       E and W: world x -> (B2, B1), y -> (-a, a), z -> (-c, -c)   (viewer 23 deg south of east, 30 deg above)
#   B1 = 0.15, B2 = 0.75: the head's silhouette is longer along (0.63, 0.78) facing S and (0.85, 0.53) facing E
#   (the depth axis lengthens a round head), the face sits at (+0.8, +3.3) px from the head's centre facing S and
#   (+3.4, +0.5) facing E, and which limb hides which: the body proxy covers the Citizen's figure with the right
#   part on 77.5% of its pixels in all 72 frames (the fitted 2D puppet itself: 79.9%), silhouette IoU 0.81;
#   the depth axis within B2 0.5..1.0 changes that by under 2 points, so it is the face and the head that set it.
#   a = c = 1/sqrt(2) (1 px per unit across and up the diagonal).  So facing S the figure shows its front and its
#   left side, facing E its front and right side, N and W their back (as body_puppet.NEAR says).  Per-frame 3D
#   joints: each 2D joint is lifted along its camera ray (its projection stays exactly on the fitted 2D joint), the
#   depth chosen so the skeleton is a body: bone lengths alike in every frame and on both sides, shoulders and
#   hips level and square to the facing, the spine up, limbs swinging fore and aft, the feet on the ground.
#   Tibia's art is not a rigid body (an arm is shorter in one way than another), so bones STRETCH along their
#   length per frame (a mesh on a bone is scaled along the bone; the torso and hips also across, WIDEN): that
#   keeps every mesh on the sprite's limbs.  The rider (mounted frames) is lifted the same way and set at his
#   standing pelvis height (no mount is modelled).  Known weak spots: the mounted-N arms (its 2D joints put a
#   shoulder far up and an elbow behind the back), 10% of limb frames still stretch beyond +-30%.
#
#   python paperdoll_x5_body3d.py demo  OUT_DIR    demo sheets (cuirass, pauldrons, dome helmet; 4 ways, walk, mounted)
#   python paperdoll_x5_body3d.py check OUT_DIR    the body proxy overlaid on the Citizen, per frame, with scores
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
BODY_JSON = os.path.join(HERE, "tibia-body.json")
CACHE = os.path.join(HERE, "paperdoll_x5_body3d.npz")
VERSION = 6

A = C = 1 / math.sqrt(2)
B1, B2 = 0.15, 0.75  # the depth axis on the screen (see THE CAMERA)
ANKLE_Z = 0.9

JOINTS = ["head", "neck", "pelvis", "l_shoulder", "r_shoulder", "l_elbow", "r_elbow", "l_wrist", "r_wrist",
          "l_hip", "r_hip", "l_knee", "r_knee", "l_ankle", "r_ankle", "l_toe", "r_toe"]
IX = {n: i for i, n in enumerate(JOINTS)}
FACING = {0: (0.0, -1.0, 0.0), 1: (1.0, 0.0, 0.0), 2: (0.0, 1.0, 0.0), 3: (-1.0, 0.0, 0.0)}
# bone: (start joint, end joint or (joint, joint) midpoint or ("+", joint, from joint, length key), twist reference pair)
SH, HP = ("r_shoulder", "l_shoulder"), ("r_hip", "l_hip")
BONES = {
    "torso": ("pelvis", "neck", SH),
    "hips": ("pelvis", ("l_hip", "r_hip"), HP),
    "neck": ("neck", "head", SH),
    "head": ("neck", "head", SH),
}
for _s, _n in (("l", "l"), ("r", "r")):
    BONES["upper_arm_" + _s] = (_n + "_shoulder", _n + "_elbow", SH)
    BONES["forearm_" + _s] = (_n + "_elbow", _n + "_wrist", SH)
    BONES["hand_" + _s] = (_n + "_wrist", ("+", _n + "_wrist", _n + "_elbow", 2.0), SH)
    BONES["thigh_" + _s] = (_n + "_hip", _n + "_knee", HP)
    BONES["shin_" + _s] = (_n + "_knee", _n + "_ankle", HP)
    BONES["foot_" + _s] = (_n + "_ankle", _n + "_toe", HP)
STRETCH = (0.6, 1.6)
WIDEN = {"torso": (0.85, 1.45), "hips": (0.8, 1.4)}


# ------------------------------------------------------------------ camera

def screen_matrix(way, b1=None, b2=None):
    """2x3: world (x east, y south, z up) -> screen offset (x right, y down), for the way's camera"""
    b1 = B1 if b1 is None else b1
    b2 = B2 if b2 is None else b2
    if way in (0, 2):
        return np.array([[A, b1, -C], [-A, b2, -C]])
    return np.array([[b2, -A, -C], [b1, A, -C]])


def view_dir(way, b1=None, b2=None):
    """unit world vector toward the viewer (the camera's rays), for the way"""
    m = screen_matrix(way, b1, b2)
    n = np.cross(m[0], m[1])
    if n[2] < 0:
        n = -n
    return n / np.linalg.norm(n)


def camera(way, b1=None, b2=None):
    """3x3 T: T @ world point -> (screen x, screen y, depth toward the viewer)"""
    return np.vstack([screen_matrix(way, b1, b2), view_dir(way, b1, b2)])


def project(way, points):
    return np.asarray(points, float) @ camera(way).T


def screen_frame(way):
    """orthonormal world vectors (right, down, toward the viewer) of the way's camera: a world normal n is seen
    as (n . right, n . down, n . toward)"""
    v = view_dir(way)
    t_inv = np.linalg.inv(camera(way))
    r = t_inv @ np.array([1.0, 0, 0])
    r -= (r @ v) * v
    r /= np.linalg.norm(r)
    d = np.cross(v, r)  # right x down = toward the viewer for a y-down screen
    if d @ (t_inv @ np.array([0, 1.0, 0])) < 0:
        d = -d
    return r, d, v


LIGHT_SCREEN = np.array([-0.38, -0.46, 0.80])  # toward the light, screen terms (right, down, toward the viewer)


def light(way, screen=None):
    """unit world vector toward the light: the official sprites' light, from the viewer's side and the top left of
    the screen, the same on the screen in every way"""
    ls = LIGHT_SCREEN if screen is None else np.asarray(screen, float)
    ls = ls / np.linalg.norm(ls)
    r, d, v = screen_frame(way)
    return ls[0] * r + ls[1] * d + ls[2] * v


# ------------------------------------------------------------------ lifting the 2D joints to 3D

def _load_2d(path=BODY_JSON):
    from outfit_parts import FRAMES
    with open(path) as fh:
        data = json.load(fh)
    j2 = {tuple(f["frame"]): f["joints"] for f in data["frames"]}
    frames = list(FRAMES)
    s2 = np.array([[j2[f][n] for n in JOINTS] for f in frames], float)
    return frames, s2, data["radii"]


_LIFT_BONES = [("pelvis", "neck", "spine"), ("neck", "head", "neck"), ("neck", "l_shoulder", "clav"),
               ("neck", "r_shoulder", "clav"), ("l_shoulder", "l_elbow", "uarm"), ("r_shoulder", "r_elbow", "uarm"),
               ("l_elbow", "l_wrist", "farm"), ("r_elbow", "r_wrist", "farm"), ("pelvis", "l_hip", "phip"),
               ("pelvis", "r_hip", "phip"), ("l_hip", "l_knee", "thigh"), ("r_hip", "r_knee", "thigh"),
               ("l_knee", "l_ankle", "shin"), ("r_knee", "r_ankle", "shin"), ("l_ankle", "l_toe", "foot"),
               ("r_ankle", "r_toe", "foot")]


def lift(b1=None, b2=None, path=BODY_JSON):
    """3D joints for all 72 frames: (frames, P (72,17,3) world, bone lengths {kind: median length}).
    Each joint stays on its camera ray through the fitted 2D joint; its height along the ray is solved so the
    skeleton is a body (see THE CAMERA)."""
    from scipy.optimize import least_squares
    from scipy.sparse import lil_matrix
    frames, s2, _ = _load_2d(path)
    nf, nj = len(frames), len(JOINTS)
    way = np.array([f[0] for f in frames])
    mov = np.array([f[1] for f in frames])
    mnt = np.array([f[3] for f in frames])
    fwd = np.array([FACING[w] for w in way])
    lft = np.stack([fwd[:, 1], -fwd[:, 0], 0 * fwd[:, 0]], 1)
    base, ray = np.zeros((nf, nj, 3)), np.zeros((nf, 3))
    for k in range(nf):
        m = screen_matrix(way[k], b1, b2)
        mi = np.linalg.inv(m[:, :2])
        base[k, :, :2] = (mi @ s2[k].T).T
        ray[k, :2] = -mi @ m[:, 2]
        ray[k, 2] = 1
    kinds = sorted(set(b[2] for b in _LIFT_BONES))
    ba = np.array([IX[b[0]] for b in _LIFT_BONES])
    bb = np.array([IX[b[1]] for b in _LIFT_BONES])
    bl = np.array([kinds.index(b[2]) for b in _LIFT_BONES])
    g = {n: IX[n] for n in JOINTS}

    def pts(z):
        return base + z[..., None] * ray[:, None, :]

    def dot(u, v):
        return (u * v).sum(-1)

    def residual(x):
        z = x[:nf * nj].reshape(nf, nj)
        lengths = x[nf * nj:]
        p = pts(z)
        r = [(np.linalg.norm(p[:, ba] - p[:, bb], axis=-1) - lengths[bl][None]) * 1.0]
        sh = p[:, g["l_shoulder"]] - p[:, g["r_shoulder"]]
        hp = p[:, g["l_hip"]] - p[:, g["r_hip"]]
        r += [dot(sh, fwd) * 0.6, sh[:, 2] * 0.6, dot(hp, fwd) * 0.8, hp[:, 2] * 0.8]
        mid = (p[:, g["l_shoulder"]] + p[:, g["r_shoulder"]]) / 2
        r += [dot(p[:, g["neck"]] - mid, fwd) * 0.5]
        pm = (p[:, g["l_hip"]] + p[:, g["r_hip"]]) / 2 - p[:, g["pelvis"]]
        r += [dot(pm, fwd) * 0.5]
        spn = p[:, g["neck"]] - p[:, g["pelvis"]]
        r += [dot(spn, lft) * 0.4, dot(spn, fwd) * 0.3]
        nh = p[:, g["head"]] - p[:, g["neck"]]
        r += [dot(nh, lft) * 0.2, dot(nh, fwd) * 0.15]
        for s in "lr":
            r += [dot(p[:, g[s + "_knee"]] - p[:, g[s + "_hip"]], lft) * 0.3,
                  dot(p[:, g[s + "_ankle"]] - p[:, g[s + "_knee"]], lft) * 0.3,
                  dot(p[:, g[s + "_elbow"]] - p[:, g[s + "_shoulder"]], lft) * 0.15,
                  dot(p[:, g[s + "_wrist"]] - p[:, g[s + "_elbow"]], lft) * 0.1,
                  np.minimum(0, dot(p[:, g[s + "_toe"]] - p[:, g[s + "_ankle"]], fwd) - 0.5) * 0.7,
                  # a knee bends forward, an elbow backward
                  np.minimum(0, dot(p[:, g[s + "_knee"]] - (p[:, g[s + "_hip"]] + p[:, g[s + "_ankle"]]) / 2, fwd)) * 0.5,
                  np.maximum(0, dot(p[:, g[s + "_elbow"]] - (p[:, g[s + "_shoulder"]] + p[:, g[s + "_wrist"]]) / 2, fwd)) * 0.3]
        za, zb = z[:, g["l_ankle"]], z[:, g["r_ankle"]]
        foot = ~mnt
        r += [np.where(foot & ~mov, (za - ANKLE_Z) * 2, 0), np.where(foot & ~mov, (zb - ANKLE_Z) * 2, 0),
              np.where(foot & mov, (np.minimum(za, zb) - ANKLE_Z) * 2, 0),
              np.where(foot, np.minimum(0, za - ANKLE_Z) * 2, 0), np.where(foot, np.minimum(0, zb - ANKLE_Z) * 2, 0),
              np.where(foot, np.minimum(0, z[:, g["l_toe"]] - 0.4) * 2, 0),
              np.where(foot, np.minimum(0, z[:, g["r_toe"]] - 0.4) * 2, 0)]
        return np.concatenate([np.ravel(v) for v in r])

    # first guess: height along the screen's diagonal above the feet (the rider: above where his feet would be)
    z0 = np.zeros((nf, nj))
    for k in range(nf):
        s = s2[k]
        feet = (s[g["l_ankle"]] + s[g["r_ankle"]]) / 2
        z0[k] = np.maximum(ANKLE_Z, ((feet - s) @ np.array([1.0, 1.0])) / math.sqrt(2) / C / math.sqrt(2) * 1.0)
    p0 = pts(z0)
    l0 = np.array([np.median(np.linalg.norm(p0[:, ba[bl == i]] - p0[:, bb[bl == i]], axis=-1)) for i in range(len(kinds))])
    # a better start: walk the skeleton from the pelvis, each child put on its ray at the bone's length from its
    # parent (of the two places, the one nearer the first guess's height), so that no bone starts squashed
    # (|d| - L has no slope along the ray where a bone is seen end on)
    lens = {kinds[i]: l0[i] for i in range(len(kinds))}
    for _ in range(2):
        z1 = z0.copy()
        for k in range(nf):
            for a_, b_, kind in _LIFT_BONES:
                pa_ = base[k, g[a_]] + z1[k, g[a_]] * ray[k]
                q = base[k, g[b_]] - pa_
                aa, bb_, cc = ray[k] @ ray[k], 2 * (q @ ray[k]), q @ q - lens[kind] ** 2
                disc = bb_ * bb_ - 4 * aa * cc
                if disc <= 0:
                    t = -bb_ / (2 * aa)
                else:
                    roots = [(-bb_ - math.sqrt(disc)) / (2 * aa), (-bb_ + math.sqrt(disc)) / (2 * aa)]
                    t = min(roots, key=lambda r_: abs(r_ - z0[k, g[b_]]))
                z1[k, g[b_]] = t
        p1 = pts(z1)
        lens = {kinds[i]: float(np.median(np.linalg.norm(p1[:, ba[bl == i]] - p1[:, bb[bl == i]], axis=-1)))
                for i in range(len(kinds))}
    z0 = z1
    x0 = np.concatenate([z0.ravel(), [lens[k_] for k_ in kinds]])
    m = len(residual(x0))
    sparsity = lil_matrix((m, len(x0)), dtype=np.int8)
    rows = np.arange(m)
    for j in range(nj):
        sparsity[rows, (rows % nf) * nj + j] = 1
    sparsity[:, nf * nj:] = 1
    res = least_squares(residual, x0, jac_sparsity=sparsity, method="trf", max_nfev=400)
    z = res.x[:nf * nj].reshape(nf, nj)
    p = pts(z)
    # the rider: no ground to stand on; put him where his pelvis would be on foot, at a seat height
    for k in range(nf):
        if mnt[k]:
            on_foot = frames.index((frames[k][0], False, 0, False))
            # slide along the rays so the pelvis is at the standing pelvis height + 0 (the mount is not modelled)
            dz = z[on_foot, g["pelvis"]] - z[k, g["pelvis"]]
            p[k] = p[k] + dz * ray[k][None, :]
    lengths = {kinds[i]: float(res.x[nf * nj + i]) for i in range(len(kinds))}
    return frames, p, lengths


# ------------------------------------------------------------------ the rig

def _frame_axes(u, lateral):
    """right handed axes: z along u, x the lateral reference made square to it, y = z x x"""
    z = u / max(1e-9, np.linalg.norm(u))
    x = lateral - (lateral @ z) * z
    for alt in (np.array([1.0, 0, 0]), np.array([0, 1.0, 0])):
        if np.linalg.norm(x) > 1e-3 * max(1e-9, np.linalg.norm(lateral)):
            break
        x = alt - (alt @ z) * z
    x = x / np.linalg.norm(x)
    y = np.cross(z, x)
    return np.stack([x, y, z], 1)


class Rig:
    def __init__(self, frames, world, rest, radii, lengths):
        self.frames = list(frames)
        self.index = {f: i for i, f in enumerate(self.frames)}
        self.world = world  # (72, 17, 3)
        self.rest = {n: rest[i] for i, n in enumerate(JOINTS)}
        self._rest = rest
        self.radii = dict(radii)
        self.lengths = lengths
        self.bones = list(BONES)
        self._body = None

    # joints
    def joints(self, frame):
        p = self.world[self.index[tuple(frame)]]
        return {n: p[i] for i, n in enumerate(JOINTS)}

    def _end(self, spec, p):
        if isinstance(spec, str):
            return p[IX[spec]]
        if spec[0] == "+":
            _, at, frm, length = spec
            d = p[IX[at]] - p[IX[frm]]
            return p[IX[at]] + d / max(1e-6, np.linalg.norm(d)) * length
        return (p[IX[spec[0]]] + p[IX[spec[1]]]) / 2

    def _bone_axes(self, bone, p):
        start, end, ref = BONES[bone]
        s = p[IX[start]]
        e = self._end(end, p)
        lat = p[IX[ref[1]]] - p[IX[ref[0]]]
        return s, e, _frame_axes(e - s, lat)

    def bone_transform(self, bone, frame):
        """(origin_rest, origin_world, M): a rest-space point p goes to origin_world + M @ (p - origin_rest)"""
        key = (bone, tuple(frame))
        cache = self.__dict__.setdefault("_tcache", {})
        if key in cache:
            return cache[key]
        s_r, e_r, f_r = self._bone_axes(bone, self._rest)
        s_w, e_w, f_w = self._bone_axes(bone, self.world[self.index[tuple(frame)]])
        k = np.linalg.norm(e_w - s_w) / max(1e-6, np.linalg.norm(e_r - s_r))
        if bone in ("head", "neck"):
            k = 1.0
        k = float(np.clip(k, *STRETCH))
        kx = 1.0
        if bone in WIDEN:
            # the torso and the hips also widen with the shoulders / the hips of the frame (the art's widths vary)
            ref = BONES[bone][2]
            pw, pr = self.world[self.index[tuple(frame)]], self._rest
            wr = pr[IX[ref[1]]] - pr[IX[ref[0]]]
            ww = pw[IX[ref[1]]] - pw[IX[ref[0]]]
            wr = np.linalg.norm(wr - (wr @ f_r[:, 2]) * f_r[:, 2])
            ww = np.linalg.norm(ww - (ww @ f_w[:, 2]) * f_w[:, 2])
            kx = float(np.clip(ww / max(1e-6, wr), *WIDEN[bone]))
        stretch = np.diag([kx, 1.0, k])  # along the bone (local z), and across for the torso and hips
        m = f_w @ stretch @ f_r.T
        cache[key] = (s_r, s_w, m)
        return cache[key]

    def pose_points(self, points, bone, frame):
        o_r, o_w, m = self.bone_transform(bone, frame)
        return o_w + (np.asarray(points, float) - o_r) @ m.T

    def pose_normals(self, normals, bone, frame):
        _, _, m = self.bone_transform(bone, frame)
        n = np.asarray(normals, float) @ np.linalg.inv(m)  # inverse transpose
        return n / np.maximum(1e-9, np.linalg.norm(n, axis=-1, keepdims=True))

    # the body proxy
    def body_meshes(self):
        if self._body is None:
            self._body = [self.shell(part, 0.0, material=-1) for part in BODY_PARTS]
        return self._body

    def shell(self, part, grow=1.0, material=1, name=None, seg=None):
        """the body proxy for one part, inflated by `grow` pixels (rest space, attached to its bone)"""
        r, j = self.radii, self.rest
        g = grow
        nm = name or ("body:" + part if material == -1 else part)
        if part == "head":
            c = j["head"]
            hx, hy, hz = head_radii(r)
            return ellipsoid(c, (hx + g, hy + g, hz + g), seg=seg or 18, rings=12, bone="head", material=material, name=nm)
        if part == "torso":
            a, b = j["pelvis"] + np.array([0, 0, -0.5]), j["neck"] + np.array([0, 0, 0.6])
            prof = [(0.0, r["waist"] * 0.75 + g), (0.12, r["waist"] + g), (0.55, (r["waist"] + r["chest"]) / 2 + g),
                    (0.85, r["chest"] + g), (1.0, r["chest"] * 0.9 + g)]
            return tube(a, b, prof, depth=0.72, seg=seg or 22, bone="torso", material=material, name=nm)
        if part == "hips":
            a, b = j["r_hip"] + np.array([-0.3, 0, 0]), j["l_hip"] + np.array([0.3, 0, 0])
            return capsule(a, b, r["hip"] + g, depth=0.95, bone="hips", material=material, name=nm, seg=seg or 14)
        side = part[-1]
        kind = part[:-2]
        if kind == "hand":
            return ellipsoid(j[side + "_wrist"] + np.array([0, 0, -r["hand"] * 0.6]), (r["hand"] + g,) * 3, seg=10, rings=6,
                             bone=part, material=material, name=nm)
        spec = {"upper_arm": ("_shoulder", "_elbow", r["upper_arm"], r["upper_arm"] * 0.92),
                "forearm": ("_elbow", "_wrist", r["forearm"], r["forearm"] * 0.9),
                "thigh": ("_hip", "_knee", r["thigh"], r["thigh"] * 0.92),
                "shin": ("_knee", "_ankle", r["shin"], r["shin"] * 0.9),
                "foot": ("_ankle", "_toe", r["foot"], r["foot"] * 0.9)}[kind]
        a, b = j[side + spec[0]], j[side + spec[1]]
        return capsule(a, b, spec[2] + g, spec[3] + g, bone=part, material=material, name=nm, seg=seg or 12)


def head_radii(r):
    """the head's 3D radii (across, front-back, up) whose picture is the fitted 2D head (head_a along the body's
    axis, head_b across): the oblique depth axis lengthens a head on the screen, so the solid is a little flatter"""
    m = screen_matrix(2)
    ry = 0.78 * r["head_b"]
    dep = m[:, 1]
    along = abs(dep @ np.array([1.0, 1.0])) / math.sqrt(2) * ry
    across = abs(dep @ np.array([1.0, -1.0])) / math.sqrt(2) * ry
    rz = math.sqrt(max(1.0, r["head_a"] ** 2 - along ** 2))
    rx = math.sqrt(max(1.0, r["head_b"] ** 2 - across ** 2))
    return rx, ry, rz


BODY_PARTS = ["torso", "hips", "head", "upper_arm_l", "forearm_l", "hand_l", "upper_arm_r", "forearm_r", "hand_r",
              "thigh_l", "shin_l", "foot_l", "thigh_r", "shin_r", "foot_r"]


def _rest_pose(frames, world, lengths):
    """a clean symmetric rest pose (rest space) from the lifted standing frames"""
    sel = [i for i, f in enumerate(frames) if not f[3] and not f[1]]
    loc = []
    for i in sel:
        way = frames[i][0]
        fwd = np.array(FACING[way])
        lft = np.array([fwd[1], -fwd[0], 0.0])
        p = world[i]
        origin = (p[IX["l_ankle"]] + p[IX["r_ankle"]]) / 2
        origin = np.array([origin[0], origin[1], 0.0])
        q = p - origin
        loc.append(np.stack([q @ lft, q @ fwd, q[:, 2]], 1))
    loc = np.median(np.array(loc), 0)
    # symmetric: average each pair with the mirror of the other
    out = loc.copy()
    for n in JOINTS:
        if n.startswith("l_"):
            a, b = loc[IX[n]], loc[IX["r_" + n[2:]]]
            m = (a + b * np.array([-1, 1, 1])) / 2
            m[0] = abs(m[0])
            out[IX[n]], out[IX["r_" + n[2:]]] = m, m * np.array([-1, 1, 1])
        elif not n.startswith("r_"):
            out[IX[n]][0] = 0.0
    L = lengths
    # straighten: legs and arms hang, the spine is up; heights from the bone lengths
    pel = out[IX["pelvis"]]
    hip_w = abs(out[IX["l_hip"]][0])
    sh_w = max(abs(out[IX["l_shoulder"]][0]), 2.5)
    leg = L["thigh"] + L["shin"]
    hip_z = ANKLE_Z + leg
    ph = math.sqrt(max(0.5, L["phip"] ** 2 - hip_w ** 2))
    pel_z = hip_z + ph
    neck_z = pel_z + L["spine"]
    sd = math.sqrt(max(0.3, L["clav"] ** 2 - sh_w ** 2))
    sh_z = neck_z - min(sd, 1.5)
    rest = np.zeros((len(JOINTS), 3))

    def put(n, x, y, z):
        rest[IX[n]] = (x, y, z)
    put("pelvis", 0, 0, pel_z)
    put("neck", 0, 0, neck_z)
    put("head", 0, 0.2, neck_z + L["neck"])
    for s, sign in (("l", 1), ("r", -1)):
        put(s + "_hip", sign * hip_w, 0, hip_z)
        put(s + "_knee", sign * hip_w, 0.3, hip_z - L["thigh"])
        put(s + "_ankle", sign * hip_w, 0, ANKLE_Z)
        put(s + "_toe", sign * hip_w * 1.05, math.sqrt(max(0.5, L["foot"] ** 2 - (ANKLE_Z - 0.4) ** 2)), 0.4)
        put(s + "_shoulder", sign * sh_w, 0, sh_z)
        ex = sh_w + 0.8
        put(s + "_elbow", sign * ex, -0.3, sh_z - L["uarm"])
        put(s + "_wrist", sign * (ex + 0.4), 0.2, sh_z - L["uarm"] - L["farm"])
    return rest


_RIG = None


def get_rig(rebuild=False):
    """the rig, lifted once and cached in paperdoll_x5_body3d.npz"""
    global _RIG
    if _RIG is not None and not rebuild:
        return _RIG
    frames, _, radii = _load_2d()
    data = None
    if os.path.exists(CACHE) and not rebuild:
        z = np.load(CACHE, allow_pickle=False)
        if int(z["version"]) == VERSION and abs(float(z["b1"]) - B1) < 1e-9 and abs(float(z["b2"]) - B2) < 1e-9 \
                and float(z["mtime"]) == os.path.getmtime(BODY_JSON):
            kinds = [str(k) for k in z["kinds"]]
            data = (z["world"], z["rest"], dict(zip(kinds, z["lengths"].tolist())))
    if data is None:
        fr, world, lengths = lift()
        rest = _rest_pose(fr, world, lengths)
        kinds = sorted(lengths)
        try:
            np.savez(CACHE, version=VERSION, b1=B1, b2=B2, mtime=os.path.getmtime(BODY_JSON), world=world, rest=rest,
                     kinds=np.array(kinds), lengths=np.array([lengths[k] for k in kinds]))
        except OSError:
            pass
        data = (world, rest, lengths)
    _RIG = Rig(frames, data[0], data[1], radii, data[2])
    return _RIG


# ------------------------------------------------------------------ meshes

class Mesh:
    def __init__(self, verts, faces, normals=None, bone="torso", material=1, uv=None, name=""):
        self.verts = np.asarray(verts, float)
        self.faces = np.asarray(faces, np.int64).reshape(-1, 3)
        self.normals = _smooth_normals(self.verts, self.faces) if normals is None else np.asarray(normals, float)
        self.bone = bone
        self.material = material
        self.uv = np.zeros((len(self.verts), 2)) if uv is None else np.asarray(uv, float)
        self.name = name

    def moved(self, offset):
        return Mesh(self.verts + np.asarray(offset, float), self.faces, self.normals, self.bone, self.material, self.uv, self.name)

    def scaled(self, s, about=(0, 0, 0)):
        s = np.broadcast_to(np.asarray(s, float), (3,))
        about = np.asarray(about, float)
        n = self.normals / s
        n /= np.maximum(1e-9, np.linalg.norm(n, axis=1, keepdims=True))
        return Mesh(about + (self.verts - about) * s, self.faces, n, self.bone, self.material, self.uv, self.name)

    def with_(self, **kw):
        m = Mesh(self.verts, self.faces, self.normals, self.bone, self.material, self.uv, self.name)
        for k, v in kw.items():
            setattr(m, k, v)
        return m


def _smooth_normals(v, f):
    n = np.zeros_like(v)
    if len(f) == 0:
        return n
    fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    for i in range(3):
        np.add.at(n, f[:, i], fn)
    return n / np.maximum(1e-9, np.linalg.norm(n, axis=1, keepdims=True))


def merge(meshes, name=None):
    meshes = list(meshes)
    verts, faces, normals, uvs, mats, off = [], [], [], [], [], 0
    for m in meshes:
        verts.append(m.verts)
        faces.append(m.faces + off)
        normals.append(m.normals)
        uvs.append(m.uv)
        mats.append(np.broadcast_to(np.asarray(m.material), (len(m.faces),)))
        off += len(m.verts)
    return Mesh(np.concatenate(verts), np.concatenate(faces), np.concatenate(normals), meshes[0].bone,
                np.concatenate(mats), np.concatenate(uvs), name or meshes[0].name)


def _grid_faces(rows, cols, wrap=True):
    f = []
    cc = cols if wrap else cols - 1
    for i in range(rows - 1):
        for j in range(cc):
            a, b = i * cols + j, i * cols + (j + 1) % cols
            c, d = a + cols, b + cols
            f += [(a, c, b), (b, c, d)]
    return f


def tube(a, b, profile, side=(1.0, 0.0, 0.0), depth=0.8, seg=20, cap0=True, cap1=True, bone="torso", material=1,
         name="", angles=None):
    """a surface of revolution along a->b. profile [(t, r)] (t 0..1 along, r across along `side`, r * depth front
    to back). `angles` (a0, a1) radians limits it to an arc (0 = side, pi/2 = front): an open shell."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ax = _frame_axes(b - a, np.asarray(side, float))
    ex, ey = ax[:, 0], ax[:, 1]
    prof = np.asarray(profile, float)
    full = angles is None
    th = np.linspace(0, 2 * np.pi, seg, endpoint=False) if full else np.linspace(angles[0], angles[1], seg)
    verts, norms, uv = [], [], []
    length = np.linalg.norm(b - a)
    for i, (t, r) in enumerate(prof):
        c = a + (b - a) * t
        # slope of the profile for the normal
        i0, i1 = max(0, i - 1), min(len(prof) - 1, i + 1)
        dr = (prof[i1, 1] - prof[i0, 1]) / max(1e-6, (prof[i1, 0] - prof[i0, 0]) * length)
        for k, angle in enumerate(th):
            ca, sa = math.cos(angle), math.sin(angle)
            verts.append(c + ex * r * ca + ey * r * depth * sa)
            nrm = ex * ca / 1.0 + ey * sa / max(1e-6, depth) - ax[:, 2] * dr
            norms.append(nrm / np.linalg.norm(nrm))
            uv.append((k / max(1, len(th) - (0 if full else 1)), t))
    rows, cols = len(prof), len(th)
    faces = _grid_faces(rows, cols, wrap=full)
    verts, norms, uv = list(verts), list(norms), list(uv)
    for cap, row, sign in ((cap0, 0, -1), (cap1, rows - 1, 1)):
        if cap and full and prof[row, 1] > 1e-6:
            ci = len(verts)
            verts.append(a + (b - a) * prof[row, 0])
            norms.append(ax[:, 2] * sign)
            uv.append((0.5, prof[row, 0]))
            for j in range(cols):
                p, q = row * cols + j, row * cols + (j + 1) % cols
                faces.append((ci, q, p) if sign > 0 else (ci, p, q))
    return Mesh(np.array(verts), np.array(faces), np.array(norms), bone, material, np.array(uv), name)


def capsule(a, b, r0, r1=None, depth=1.0, seg=12, rings=4, bone="torso", material=1, name=""):
    r1 = r0 if r1 is None else r1
    a, b = np.asarray(a, float), np.asarray(b, float)
    length = max(1e-3, np.linalg.norm(b - a))
    u = (b - a) / length
    # extend by the radii and round the ends
    a2, b2 = a - u * r0, b + u * r1
    total = length + r0 + r1
    prof = []
    for i in range(rings + 1):
        ang = -math.pi / 2 + math.pi / 2 * i / rings
        prof.append(((r0 + r0 * math.sin(ang)) / total, r0 * math.cos(ang)))
    for i in range(rings + 1):
        ang = math.pi / 2 * i / rings
        prof.append(((r0 + length + r1 * math.sin(ang)) / total, r1 * math.cos(ang)))
    prof[0] = (0.0, 0.0)
    prof[-1] = (1.0, 0.0)
    return tube(a2, b2, prof, depth=depth, seg=seg, cap0=False, cap1=False, bone=bone, material=material, name=name)


def cylinder(a, b, r0, r1=None, depth=1.0, caps=True, seg=16, bone="torso", material=1, name=""):
    r1 = r0 if r1 is None else r1
    return tube(a, b, [(0.0, r0), (1.0, r1)], depth=depth, seg=seg, cap0=caps, cap1=caps, bone=bone,
                material=material, name=name)


def ellipsoid(centre, radii, seg=16, rings=10, cut=None, bone="torso", material=1, name=""):
    """an ellipsoid (rx, ry, rz) about the rest axes; cut=(axis, value) keeps (p-c).axis_unit >= value * extent"""
    c = np.asarray(centre, float)
    rx, ry, rz = radii
    th = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    ph = np.linspace(-np.pi / 2, np.pi / 2, rings + 1)
    unit = np.array([[math.cos(p) * math.cos(t), math.cos(p) * math.sin(t), math.sin(p)] for p in ph for t in th])
    verts = c + unit * np.array([rx, ry, rz])
    norms = unit / np.array([rx, ry, rz])
    norms /= np.linalg.norm(norms, axis=1, keepdims=True)
    faces = np.array(_grid_faces(len(ph), seg))
    uv = np.array([(t / (2 * np.pi), (p + np.pi / 2) / np.pi) for p in ph for t in th])
    mesh = Mesh(verts, faces, norms, bone, material, uv, name)
    if cut is not None:
        axis, value = np.asarray(cut[0], float), cut[1]
        axis = axis / np.linalg.norm(axis)
        extent = np.sqrt(((axis * np.array([rx, ry, rz])) ** 2).sum())
        keep = (unit * np.array([rx, ry, rz])) @ axis >= value * extent - 1e-9
        fk = keep[faces].any(1)
        # clamp vertices below the cut onto the cut plane (a clean rim)
        v = verts.copy()
        d = (v - c) @ axis - value * extent
        low = d < 0
        v[low] -= np.outer(d[low], axis)
        mesh = Mesh(v, faces[fk], norms, bone, material, uv, name)
    return mesh


def box(centre, size, bone="torso", material=1, name=""):
    c = np.asarray(centre, float)
    h = np.asarray(size, float) / 2
    verts, faces, norms = [], [], []
    for axis in range(3):
        for sign in (-1, 1):
            n = np.zeros(3)
            n[axis] = sign
            u, v = [i for i in range(3) if i != axis]
            base = len(verts)
            for du, dv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                p = np.zeros(3)
                p[axis] = sign * h[axis]
                p[u], p[v] = du * h[u], dv * h[v]
                verts.append(c + p)
                norms.append(n)
            f = [(base, base + 1, base + 2), (base, base + 2, base + 3)]
            if sign * np.cross(np.eye(3)[u], np.eye(3)[v])[axis] < 0:
                f = [(x, z, y) for x, y, z in f]
            faces += f
    return Mesh(np.array(verts), np.array(faces), np.array(norms), bone, material, None, name)


# ------------------------------------------------------------------ the rasteriser

def _rasterize(tri, attrs, size=64):
    """tri (T,3,3) screen (x, y, depth); attrs (T,3,K). Returns (tri index (H,W) -1 none, depth, attrs (H,W,K))"""
    T = len(tri)
    out_i = np.full((size, size), -1, np.int64)
    out_d = np.full((size, size), -np.inf)
    out_a = np.zeros((size, size, attrs.shape[2]))
    if T == 0:
        return out_i, out_d, out_a
    x, y = tri[:, :, 0], tri[:, :, 1]
    x0 = np.clip(np.floor(x.min(1) - 0.5).astype(int), 0, size - 1)
    x1 = np.clip(np.ceil(x.max(1) - 0.5).astype(int), 0, size - 1)
    y0 = np.clip(np.floor(y.min(1) - 0.5).astype(int), 0, size - 1)
    y1 = np.clip(np.ceil(y.max(1) - 0.5).astype(int), 0, size - 1)
    w, h = np.maximum(0, x1 - x0 + 1), np.maximum(0, y1 - y0 + 1)
    area = (x[:, 1] - x[:, 0]) * (y[:, 2] - y[:, 0]) - (x[:, 2] - x[:, 0]) * (y[:, 1] - y[:, 0])
    ok = (np.abs(area) > 1e-9) & (x.max(1) >= 0) & (x.min(1) < size) & (y.max(1) >= 0) & (y.min(1) < size)
    n = np.where(ok, w * h, 0)
    total = int(n.sum())
    if total == 0:
        return out_i, out_d, out_a
    ti = np.repeat(np.arange(T), n)
    start = np.repeat(np.cumsum(n) - n, n)
    local = np.arange(total) - start
    px = x0[ti] + local % w[ti]
    py = y0[ti] + local // w[ti]
    cx, cy = px + 0.5, py + 0.5
    xa, ya = x[ti], y[ti]
    l1 = ((xa[:, 2] - cx) * (ya[:, 0] - cy) - (xa[:, 0] - cx) * (ya[:, 2] - cy)) / area[ti]
    l2 = ((xa[:, 0] - cx) * (ya[:, 1] - cy) - (xa[:, 1] - cx) * (ya[:, 0] - cy)) / area[ti]
    l0 = 1 - l1 - l2
    eps = -1e-7
    inside = (l0 >= eps) & (l1 >= eps) & (l2 >= eps)
    if not inside.any():
        return out_i, out_d, out_a
    ti, px, py, l0, l1, l2 = ti[inside], px[inside], py[inside], l0[inside], l1[inside], l2[inside]
    d = tri[ti, 0, 2] * l0 + tri[ti, 1, 2] * l1 + tri[ti, 2, 2] * l2
    pix = py * size + px
    order = np.lexsort((-d, pix))
    pix_s = pix[order]
    first = np.ones(len(order), bool)
    first[1:] = pix_s[1:] != pix_s[:-1]
    win = order[first]
    p = pix[win]
    yy, xx = p // size, p % size
    out_i[yy, xx] = ti[win]
    out_d[yy, xx] = d[win]
    lam = np.stack([l0[win], l1[win], l2[win]], 1)
    out_a[yy, xx] = np.einsum("nv,nvk->nk", lam, attrs[ti[win]])
    return out_i, out_d, out_a


def render(rig, frame, meshes, body=True, size=64):
    """the G-buffer of one frame (see the API at the top)"""
    frame = tuple(frame)
    way = frame[0]
    T = camera(way)
    all_meshes = (rig.body_meshes() if body else []) + list(meshes)
    tris, attrs, owner, mats, facen = [], [], [], [], []
    names = []
    for mi, m in enumerate(all_meshes):
        if len(m.faces) == 0:
            continue
        wv = rig.pose_points(m.verts, m.bone, frame)
        wn = rig.pose_normals(m.normals, m.bone, frame)
        sv = wv @ T.T
        f = m.faces
        tris.append(sv[f])
        attrs.append(np.concatenate([wn[f], m.verts[f], m.uv[f], wv[f]], axis=2))
        owner.append(np.full(len(f), len(names)))
        mats.append(np.broadcast_to(np.asarray(m.material), (len(f),)))
        fn = np.cross(wv[f[:, 1]] - wv[f[:, 0]], wv[f[:, 2]] - wv[f[:, 0]])
        facen.append(fn)
        names.append(m.name or ("mesh%d" % mi))
    if not tris:
        tri, att = np.zeros((0, 3, 3)), np.zeros((0, 3, 11))
        owner_a = mats_a = np.zeros(0, int)
        facen_a = np.zeros((0, 3))
    else:
        tri, att = np.concatenate(tris), np.concatenate(attrs)
        owner_a, mats_a, facen_a = np.concatenate(owner), np.concatenate(mats), np.concatenate(facen)
    ti, depth, a = _rasterize(tri, att, size)
    hit = ti >= 0
    idx = np.where(hit, ti, 0)
    ids = np.where(hit, owner_a[idx] if len(owner_a) else -1, -1)
    material = np.where(hit, mats_a[idx] if len(mats_a) else 0, 0)
    normal = a[..., 0:3]
    normal /= np.maximum(1e-9, np.linalg.norm(normal, axis=-1, keepdims=True))
    v = view_dir(way)
    front = np.ones((size, size), bool)
    if len(facen_a):
        # winding is not trusted; a face is "front" when its smooth normal agrees with the view
        front = (normal @ v) >= -0.05
    normal = np.where(front[..., None], normal, -normal)
    is_body = np.array([nm.startswith("body:") for nm in names] + [False])
    body_px = hit & is_body[np.where(hit, ids, len(names))]
    lv = light(way)
    return {"id": ids, "names": names, "body": body_px, "mesh": hit & ~body_px, "depth": depth, "normal": normal,
            "rest": a[..., 3:6], "uv": a[..., 6:8], "world": a[..., 8:11], "material": material, "front": front & hit,
            "light": np.where(hit, normal @ lv, 0.0), "view": v, "frame": frame}


# ------------------------------------------------------------------ shading

class Material:
    def __init__(self, ramp, glint=True, bands=None, inside=0.55):
        self.ramp = np.asarray(ramp, float)
        self.glint = glint
        # thresholds on n.l for the ramp's tones (len(ramp) - 1 cut points); default spread for Tibia's look:
        # most pixels in the middle tones, the lightest only facing the light
        k = len(self.ramp)
        self.bands = np.asarray(bands, float) if bands is not None else np.interp(np.linspace(0, 1, k - 1), np.linspace(0, 1, 4), [0.2, 0.5, 0.74, 0.91])
        self.inside = inside


def ramp(rgb, k=5, spread=0.55):
    """a Tibia-like ramp, dark -> light, from one colour: shadows cooler and darker, lights warmer"""
    c = np.asarray(rgb, float)
    out = []
    for i in range(k):
        t = i / (k - 1) * 2 - 1  # -1 .. 1
        if t < 0:
            col = c * (1 + t * spread) + np.array([0, 0, 18]) * (-t)
        else:
            col = c + (np.array([255, 248, 220]) - c) * t * spread * 0.8
        out.append(np.clip(col, 0, 255))
    return np.array(out)


OUTLINE = np.array([18, 14, 12])


def shade(g, materials, outline=True, base_alpha=None, seam_darken=0.62):
    """toon-shaded RGBA of the non-body meshes in a G-buffer (see the API)"""
    size = g["id"].shape[0]
    out = np.zeros((size, size, 4), np.uint8)
    mesh = g["mesh"]
    if not mesh.any():
        return out
    rgb = np.zeros((size, size, 3))
    mats = {}
    for key, m in materials.items():
        mats[key] = m if isinstance(m, Material) else Material(m)
    lit = g["light"]
    half = g["view"] + light(g["frame"][0])
    half /= np.linalg.norm(half)
    spec = g["normal"] @ half
    for key, m in mats.items():
        sel = mesh & (g["material"] == key)
        if not sel.any():
            continue
        level = np.searchsorted(m.bands, lit[sel])
        col = m.ramp[np.clip(level, 0, len(m.ramp) - 1)]
        if m.glint:
            gl = spec[sel] > 0.97
            col[gl] = np.minimum(255, m.ramp[-1] * 1.08 + 12)
        inner = ~g["front"][sel]
        col[inner] = m.ramp[0] * m.inside
        rgb[sel] = col
    # seams: a mesh pixel next to a nearer pixel of another part (or the body) gets darker
    ids, depth = g["id"], g["depth"]
    seam = np.zeros((size, size), bool)
    for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
        oi = np.roll(np.roll(ids, dy, 0), dx, 1)
        od = np.roll(np.roll(depth, dy, 0), dx, 1)
        seam |= mesh & (oi >= 0) & (oi != ids) & (od > depth + 1.0)
    rgb[seam] *= seam_darken
    out[mesh, :3] = np.clip(np.round(rgb[mesh]), 0, 255).astype(np.uint8)
    out[mesh, 3] = 255
    if outline:
        figure = (base_alpha if base_alpha is not None else g["body"]) | mesh
        ring = np.zeros((size, size), bool)
        for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            nb = np.roll(np.roll(figure, dy, 0), dx, 1)
            ring |= mesh & ~nb
        # the edge of the frame counts as outside
        ring[0, :] |= mesh[0, :]
        ring[-1, :] |= mesh[-1, :]
        ring[:, 0] |= mesh[:, 0]
        ring[:, -1] |= mesh[:, -1]
        out[ring, :3] = OUTLINE
    return out


_BODIES = {}


def _body_of(sprites):
    """paperdoll.Body (the real Citizen base), once per sprites object"""
    if id(sprites) not in _BODIES:
        import paperdoll
        _BODIES[id(sprites)] = paperdoll.Body(sprites, BODY_JSON)
    return _BODIES[id(sprites)]


class Layer:
    """an engine-style layer: frame(f) -> 64x64x4, on_top {way: True}"""

    def __init__(self, meshes, materials, rig=None, sprites=None, body=None):
        self.meshes = list(meshes)
        self.materials = materials
        self.rig = rig or get_rig()
        self.on_top = {0: True, 1: True, 2: True, 3: True}
        self._body = body
        if body is None and sprites is not None:
            self._body = _body_of(sprites)

    def gbuffer(self, frame):
        return render(self.rig, frame, self.meshes)

    def frame(self, frame):
        g = self.gbuffer(frame)
        alpha = self._body.base(tuple(frame))["alpha"] if self._body is not None else None
        return shade(g, self.materials, base_alpha=alpha)


# ------------------------------------------------------------------ demo armour

def demo_meshes(rig=None):
    """plain geometric armour: a cylinder cuirass, sphere pauldrons, a dome helmet"""
    rig = rig or get_rig()
    j, r = rig.rest, rig.radii
    out = []
    # cuirass: a tube from the waist to just under the neck, a shell's width over the body
    a = j["pelvis"] + np.array([0, 0, -1.2])
    b = j["neck"] + np.array([0, 0, -0.2])
    prof = [(0.0, r["waist"] + 1.3), (0.5, (r["waist"] + r["chest"]) / 2 + 1.1), (0.85, r["chest"] + 1.0),
            (1.0, r["chest"] * 0.75 + 0.8)]
    out.append(tube(a, b, prof, depth=0.75, seg=24, bone="torso", material=1, name="cuirass"))
    # pauldrons: spheres on the shoulders, carried by the upper arms
    for s, sign in (("l", 1), ("r", -1)):
        c = j[s + "_shoulder"] + np.array([sign * 1.3, 0, 0.2])
        out.append(ellipsoid(c, (3.3, 3.2, 2.9), seg=14, rings=8, bone="upper_arm_" + s, material=2,
                             name="pauldron_" + s))
    # helmet: the upper part of an ellipsoid a little bigger than the head
    hx, hy, hz = head_radii(r)
    out.append(ellipsoid(j["head"] + np.array([0, -0.2, 0.3]), (hx + 1.0, hy + 1.0, hz + 1.0),
                         seg=20, rings=12, cut=((0, -0.8, 1), -0.1), bone="head", material=3, name="helmet"))
    return out


def demo_materials():
    steel = ramp((150, 156, 168), 5)
    return {1: Material(steel), 2: Material(ramp((178, 58, 44), 5)), 3: Material(ramp((140, 146, 160), 5))}


def make_x5(sprites, entry):
    """a demo engine for compare.py: body items get the demo cuirass + pauldrons, head items the dome helmet, in
    the icon's mean colour (to see the 3D pipeline in the game's sheets; not an item engine)"""
    slot = entry.get("slot")
    if slot not in ("body", "head"):
        return None
    from paperdoll_kit import icon
    ic = np.array(icon(sprites, entry["id"]).convert("RGBA")).astype(float)
    sel = ic[..., 3] > 0
    lum = ic[..., :3].mean(-1)
    sel &= (lum > 40) & (lum < 235)
    base = np.median(ic[sel][:, :3], 0) if sel.sum() > 4 else np.array([150, 150, 160])
    rig = get_rig()
    meshes = [m for m in demo_meshes(rig) if (m.name == "helmet") == (slot == "head")]
    mats = {1: Material(ramp(base)), 2: Material(ramp(base * 0.85)), 3: Material(ramp(base))}
    return Layer(meshes, mats, rig=rig, sprites=sprites)


# ------------------------------------------------------------------ sheets

def _setup():
    S = "/tmp/claude-0/-home-user/982a56b6-c70a-5d10-ad60-91d56c2c99f2/scratchpad"
    sys.path.insert(0, HERE)
    sys.path.insert(0, S + "/mapper")
    import paperdoll_all as pa
    pa._init("/home/user/brevesotserv-client/data/things/1525", S + "/mapper", BODY_JSON)
    return pa, pa._state["sprites"], pa._state["body"]


SHOW = [(2, False, 0, False), (1, False, 0, False), (0, False, 0, False), (3, False, 0, False),
        (2, True, 2, False), (1, True, 5, False), (2, True, 6, False), (1, False, 0, True), (2, False, 0, True)]


def _crop(pic, crop):
    """a crop x crop window around the figure (the rider sits up and to the left of the walker)"""
    ys, xs = np.nonzero(pic[..., 3] > 0)
    if len(xs) == 0:
        return pic[64 - crop:, 64 - crop:]
    cx, cy = (xs.min() + xs.max() + 1) // 2, (ys.min() + ys.max() + 1) // 2
    x0, y0 = int(np.clip(cx - crop // 2, 0, 64 - crop)), int(np.clip(cy - crop // 2, 0, 64 - crop))
    return pic[y0:y0 + crop, x0:x0 + crop]


def zoom_sheet(path, layer, body, frames=SHOW, z=8, crop=40):
    """big pixels: the body alone above, wearing the layer below"""
    from PIL import Image
    import paperdoll_all as pa
    tiles = []
    for f in frames:
        bare = pa.wearing(body, np.zeros((64, 64, 4), np.uint8), f, [])
        worn = pa.wearing(body, layer.frame(f), f, [])
        both = np.concatenate([bare, worn], 2)
        both = _crop(both.reshape(64, 64, 8), crop)
        col = np.concatenate([both[..., :4], both[..., 4:]], 0)
        tiles.append(col)
    im = np.concatenate(tiles, 1)
    bg = np.zeros(im.shape[:2] + (3,), np.uint8) + np.array([88, 120, 60], np.uint8)
    a = im[..., 3:4] / 255.0
    out = (im[..., :3] * a + bg * (1 - a)).astype(np.uint8)
    Image.fromarray(out).resize((out.shape[1] * z, out.shape[0] * z), Image.NEAREST).save(path)


def demo_sheet(out_dir):
    from PIL import Image, ImageDraw
    pa, sprites, body = _setup()
    rig = get_rig()
    layer = Layer(demo_meshes(rig), demo_materials(), rig=rig, body=body)
    os.makedirs(out_dir, exist_ok=True)
    z, crop = 4, 48
    walk = [(w, True, p, False) for w in (2, 1, 0, 3) for p in range(8)]
    rows = [SHOW, walk[:8], walk[8:16], walk[16:24], walk[24:32], [(w, False, 0, True) for w in (2, 1, 0, 3)]]
    width = max(len(r) for r in rows) * crop * z
    sheet = Image.new("RGB", (width, len(rows) * crop * z), (88, 120, 60))
    for ri, row in enumerate(rows):
        for ci, f in enumerate(row):
            pic = pa.wearing(body, layer.frame(f), f, [])
            img = Image.fromarray(_crop(pic, crop)).resize((crop * z, crop * z), Image.NEAREST)
            sheet.paste(img, (ci * crop * z, ri * crop * z), img)
    path = os.path.join(out_dir, "demo.png")
    sheet.save(path)
    zoom_sheet(os.path.join(out_dir, "demo_zoom.png"), layer, body)
    # passes: depth / normal / part of one frame per way
    pas = Image.new("RGB", (4 * 64 * 3, 3 * 64 * 3), (0, 0, 0))
    for ci, w in enumerate((2, 1, 0, 3)):
        g = render(rig, (w, False, 0, False), layer.meshes)
        hit = g["id"] >= 0
        d = g["depth"].copy()
        if hit.any():
            lo, hi = d[hit].min(), d[hit].max()
            d = np.where(hit, (d - lo) / max(1e-6, hi - lo), 0)
        dep = (np.stack([d] * 3, -1) * 255).astype(np.uint8)
        nor = np.where(hit[..., None], (g["normal"] * 0.5 + 0.5) * 255, 0).astype(np.uint8)
        rng = np.random.RandomState(3)
        cols = rng.randint(60, 255, (len(g["names"]) + 1, 3))
        part = np.where(hit[..., None], cols[g["id"]], 0).astype(np.uint8)
        for ri, arr in enumerate((dep, nor, part)):
            im = Image.fromarray(arr).resize((192, 192), Image.NEAREST)
            pas.paste(im, (ci * 192, ri * 192))
    pas.save(os.path.join(out_dir, "passes.png"))
    print("ok", path)


def check_sheet(out_dir):
    """the body proxy over the Citizen: per frame, how many of the Citizen's pixels the proxy covers with the
    same part (head, torso+arms, legs, feet, hands)"""
    from PIL import Image
    import paperdoll
    from outfit_parts import frame_of
    pa, sprites, body = _setup()
    rig = get_rig()
    part_of = {"head": 1, "torso": 2, "hips": 3}
    for p in BODY_PARTS:
        if p.startswith(("upper_arm", "forearm")):
            part_of[p] = 2
        elif p.startswith(("thigh", "shin")):
            part_of[p] = 3
        elif p.startswith("foot"):
            part_of[p] = 4
        elif p.startswith("hand"):
            part_of[p] = 5
    scores = []
    os.makedirs(out_dir, exist_ok=True)
    z = 4
    from outfit_parts import FRAMES
    sheet = Image.new("RGB", (9 * 64 * z // 2 * 2, 8 * 64 * z // 2 * 2 // 2), (0, 0, 0))
    tiles = []
    for f in FRAMES:
        want = paperdoll.citizen_target(sprites, paperdoll.CITIZEN, f)
        g = render(rig, f, [])
        names = g["names"]
        lab = np.zeros((64, 64), int)
        hit = g["id"] >= 0
        lab[hit] = [part_of[names[i][5:]] for i in g["id"][hit]]
        fig = want > 0
        agree = (lab == want) & fig
        scores.append((f, agree.sum() / max(1, fig.sum()), (hit & fig).sum() / max(1, (hit | fig).sum())))
        if not f[1] or f[2] in (2, 6):
            pic = np.array(frame_of(sprites, paperdoll.CITIZEN, f).convert("RGBA")).astype(float)
            cols = np.array([[0, 0, 0], [255, 230, 0], [230, 40, 40], [40, 200, 40], [40, 80, 255], [255, 150, 200]])
            over = pic[..., :3] * 0.45 + cols[lab] * 0.55
            over = np.where(hit[..., None], over, pic[..., :3] * 0.6)
            img = Image.fromarray(np.clip(over, 0, 255).astype(np.uint8)).resize((64 * z // 2, 64 * z // 2), Image.NEAREST)
            tiles.append(img)
    # big pixels for the frames of SHOW: the Citizen, the proxy's parts (shaded by the light), the two blended
    cols = np.array([[0, 0, 0], [255, 230, 0], [230, 40, 40], [40, 200, 40], [40, 80, 255], [255, 150, 200]])
    big = []
    for f in SHOW:
        pic = np.array(frame_of(sprites, paperdoll.CITIZEN, f).convert("RGBA")).astype(float)
        g = render(rig, f, [])
        hit = g["id"] >= 0
        lab = np.zeros((64, 64), int)
        lab[hit] = [part_of[g["names"][i][5:]] for i in g["id"][hit]]
        prox = np.where(hit[..., None], cols[lab] * (0.55 + 0.45 * np.clip(g["light"], 0, 1))[..., None], 0)
        cit = np.where(pic[..., 3:4] > 0, pic[..., :3], 0)
        mix = np.where(hit[..., None], cit * 0.5 + cols[lab] * 0.5, cit * 0.5)
        al = np.where((pic[..., 3] > 0) | hit, 255, 0)
        col = np.concatenate([_crop(np.dstack([x, al]).astype(np.uint8), 44)[..., :3] for x in (cit, prox, mix)], 0)
        big.append(col)
    big = np.concatenate(big, 1)
    Image.fromarray(big).resize((big.shape[1] * 5, big.shape[0] * 5), Image.NEAREST).save(os.path.join(out_dir, "check_zoom.png"))
    cols_n = 12
    rows_n = (len(tiles) + cols_n - 1) // cols_n
    sheet = Image.new("RGB", (cols_n * 128, rows_n * 128), (0, 0, 0))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % cols_n) * 128, (i // cols_n) * 128))
    sheet.save(os.path.join(out_dir, "check.png"))
    s = np.array([x[1] for x in scores])
    iou = np.array([x[2] for x in scores])
    print("part agreement mean %.3f min %.3f | silhouette IoU mean %.3f" % (s.mean(), s.min(), iou.mean()))
    for w in range(4):
        sel = [i for i, x in enumerate(scores) if x[0][0] == w]
        print("  way %d: parts %.3f iou %.3f" % (w, s[sel].mean(), iou[sel].mean()))
    return s.mean()


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "demo":
        demo_sheet(sys.argv[2])
    elif len(sys.argv) >= 3 and sys.argv[1] == "check":
        check_sheet(sys.argv[2])
    else:
        print("usage: python paperdoll_x5_body3d.py demo OUT_DIR | check OUT_DIR   (the API is at the top of the file)")
