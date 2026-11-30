# paper doll x5 "blender", the Blender side: builds a rigged low-poly human + simple modelled armour in Blender (bpy,
# headless) and renders the 72 frames' geometry passes (screen normals, depth, material id, part id) at 4x.
#
# Runs ONLY under the Python that has bpy (Python 3.11 + `pip install bpy==4.5.4 --target $S/pylibs-blender`), started by
# paperdoll_x5_blender.py (Python 3.12) which computes the job (camera, per-frame bone matrices) from tibia-body.json:
#   /usr/bin/python3.11 -I paperdoll_x5_blender_bpy.py job.json
# The job:  {"kit": "body"|"head", "res": 256, "frames": [[way, moving, phase, mounted], ...],
#            "bones": {name: [[4x4 matrix per frame], ...]}, "camera": 4x4, "ortho": 64, "radii": {...},
#            "params": {...}, "out": "passes.npz", "blend": "scene.blend" (optional)}
# Output npz: nor (F, H, W, 3) float16 screen-space normals (x right, y down, z to viewer), dep (F, H, W) float16
# (hi-res px, smaller = nearer, inf = empty), mat (F, H, W) uint8 (0 = empty or body), part (F, H, W) uint8.
#
# The rig: an armature whose bones all rest at the origin pointing +Y (bone-local x = the figure's left, y = along the
# bone, z = forward), every mesh skinned rigidly to one bone (vertex group, weight 1, Armature modifier). A frame
# poses each bone with an armature-space matrix (translation = joint, axes from the torso, Y scaled to the joint
# distance for "stretch" bones); the 72 poses are keyframes of one action, so the .blend is an ordinary animation.
import json
import math
import os
import sys
import time

import numpy as np
import bpy

T0 = time.time()
job = json.load(open(sys.argv[-1]))
KIT = job["kit"]
RES = int(job.get("res", 256))
R = job["radii"]
P = job.get("params", {})
F = len(job["frames"])

# ------------------------------------------------------------------ scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
scn.render.engine = "CYCLES"
scn.cycles.device = "CPU"
scn.cycles.samples = 1
scn.cycles.use_adaptive_sampling = False
scn.cycles.use_denoising = False
scn.cycles.max_bounces = 0
scn.cycles.pixel_filter_type = "BOX"
scn.cycles.filter_width = 0.01
scn.cycles.seed = 0
scn.render.film_transparent = True
scn.render.resolution_x = scn.render.resolution_y = RES
scn.render.resolution_percentage = 100
scn.render.threads_mode = "FIXED"
scn.render.threads = int(job.get("threads", 2))
scn.frame_start, scn.frame_end = 1, F
vl = scn.view_layers[0]
vl.use_pass_normal = True
vl.use_pass_z = True
vl.use_pass_material_index = True
vl.use_pass_object_index = True

cam_data = bpy.data.cameras.new("cam")
cam_data.type = "ORTHO"
cam_data.ortho_scale = float(job.get("ortho", 64.0))
cam_data.clip_start, cam_data.clip_end = 1.0, 1000.0
cam = bpy.data.objects.new("cam", cam_data)
scn.collection.objects.link(cam)
from mathutils import Matrix
cam.matrix_world = Matrix(job["camera"])
scn.camera = cam

MATS = {}


def material(idx):
    if idx not in MATS:
        m = bpy.data.materials.new("m%d" % idx)
        m.pass_index = idx
        m.diffuse_color = (0.5, 0.5, 0.5, 1)
        MATS[idx] = m
    return MATS[idx]


# ------------------------------------------------------------------ armature
arm_data = bpy.data.armatures.new("rig")
arm = bpy.data.objects.new("rig", arm_data)
scn.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="EDIT")
for name in job["bones"]:
    eb = arm_data.edit_bones.new(name)
    eb.head = (0, 0, 0)
    eb.tail = (0, 1, 0)
    eb.roll = 0.0
    eb.use_deform = True
bpy.ops.object.mode_set(mode="OBJECT")


# ------------------------------------------------------------------ meshes (numpy -> bpy), all in bone-local space
def grid_faces(nu, nv, wrap_v=True):
    f = []
    for i in range(nu - 1):
        for j in range(nv if wrap_v else nv - 1):
            j2 = (j + 1) % nv
            f.append((i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j2, i * nv + j2))
    return f


def add_mesh(name, verts, faces, bone, mat, part, keep=None):
    verts = np.asarray(verts, float).reshape(-1, 3)
    if keep is not None:  # drop faces whose vertices are not all kept
        faces = [f for f in faces if all(keep[k] for k in f)]
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.validate()
    me.update()
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    ob.data.materials.append(material(mat))
    ob.pass_index = part
    scn.collection.objects.link(ob)
    vg = ob.vertex_groups.new(name=bone)
    vg.add(list(range(len(verts))), 1.0, "REPLACE")
    mod = ob.modifiers.new("arm", "ARMATURE")
    mod.object = arm
    ob.parent = arm
    return ob


def sweep(name, bone, ts, rx_fn, rz_fn, mat, part, nphi=28, bump=None, phi0=0.0, phi1=2 * math.pi, closed=True):
    """rings across a bone: x = rx(t) cos(phi), y = t, z = rz(t) sin(phi) (+ bump(t, phi) outward)"""
    phis = phi0 + (phi1 - phi0) * np.arange(nphi) / (nphi if closed else nphi - 1)
    V = []
    for t in ts:
        for ph in phis:
            rx, rz = rx_fn(t), rz_fn(t)
            b = bump(t, ph) if bump is not None else 0.0
            V.append(((rx + b) * math.cos(ph), t, (rz + b) * math.sin(ph)))
    return add_mesh(name, V, grid_faces(len(ts), nphi, closed), bone, mat, part)


def ellipsoid(name, bone, c, radii, mat, part, nu=16, nv=24, keep_fn=None):
    """a UV ellipsoid (poles along y); keep_fn(unit dir (n, 3)) -> bool mask keeps a cut of it"""
    th = np.linspace(0, math.pi, nu)
    ph = np.arange(nv) * 2 * math.pi / nv
    T, Ph = np.meshgrid(th, ph, indexing="ij")
    d = np.stack([np.sin(T) * np.cos(Ph), np.cos(T), np.sin(T) * np.sin(Ph)], -1).reshape(-1, 3)
    V = np.asarray(c) + d * np.asarray(radii)
    keep = keep_fn(d) if keep_fn is not None else None
    return add_mesh(name, V, grid_faces(nu, nv), bone, mat, part, keep)


def torus(name, bone, c, R_, r, mat, part, axis_y=True, nu=24, nv=8, scale=(1, 1, 1), keep_fn=None):
    u = np.arange(nu) * 2 * math.pi / nu
    v = np.arange(nv) * 2 * math.pi / nv
    U, Vv = np.meshgrid(u, v, indexing="ij")
    x = (R_ + r * np.cos(Vv)) * np.cos(U)
    z = (R_ + r * np.cos(Vv)) * np.sin(U)
    y = r * np.sin(Vv)
    P = np.stack([x, y, z], -1).reshape(-1, 3) * np.asarray(scale) + np.asarray(c)
    f = []
    for i in range(nu):
        for j in range(nv):
            i2, j2 = (i + 1) % nu, (j + 1) % nv
            f.append((i * nv + j, i2 * nv + j, i2 * nv + j2, i * nv + j2))
    keep = keep_fn(np.stack([np.cos(U), np.zeros_like(U), np.sin(U)], -1).reshape(-1, 3)) if keep_fn else None
    return add_mesh(name, P, f, bone, mat, part, keep)


def box(name, bone, c, half, mat, part):
    hx, hy, hz = half
    V = [(sx * hx, sy * hy, sz * hz) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    V = np.asarray(V) + np.asarray(c)
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    ob = add_mesh(name, V, faces, bone, mat, part)
    for p in ob.data.polygons:
        p.use_smooth = False
    return ob


# ------------------------------------------------------------------ the body (occluder, material 0 = not drawn)
BODY = 0
chest, waist = R["chest"], R["waist"]


def torso_rx(t):
    # waist at the pelvis, chest at 3/4, rounding into the neck
    if t < 0.75:
        return waist + (chest - waist) * max(t, 0) / 0.75
    return chest - (chest - 2.6) * ((t - 0.75) / 0.3) ** 2


sweep("b_torso", "spine", np.linspace(-0.12, 1.05, 14), torso_rx, lambda t: 0.62 * torso_rx(t), BODY, 0)
ellipsoid("b_head", "head", (0, 0, 0), (R["head_b"], R["head_a"], R["head_b"]), BODY, 0)
ellipsoid("b_hips", "hips", (0, 0.5, 0), (R["hip"] * 0.9, 0.75, R["hip"] * 0.9), BODY, 0)
for s in "lr":
    for b, ra, rb in (("upper", R["upper_arm"], R["upper_arm"] * 0.92), ("fore", R["forearm"], R["forearm"] * 0.9),
                      ("thigh", R["thigh"], R["thigh"] * 0.92), ("shin", R["shin"], R["shin"] * 0.9),
                      ("foot", R["foot"], R["foot"] * 0.9)):
        sweep("b_%s_%s" % (s, b), "%s_%s" % (s, b), np.linspace(0, 1, 4), lambda t, ra=ra, rb=rb: ra + (rb - ra) * t,
              lambda t, ra=ra, rb=rb: ra + (rb - ra) * t, BODY, 0, nphi=12)
    for j, r in (("shoulder", R["upper_arm"]), ("elbow", R["forearm"]), ("wrist", R["hand"]), ("knee", R["shin"]),
                 ("ankle", R["foot"]), ("hip", R["thigh"])):
        ellipsoid("b_%s_%s" % (s, j), "j_%s_%s" % (s, j), (0, 0, 0), (r, r, r), BODY, 0, nu=8, nv=12)

# ------------------------------------------------------------------ the armour
MAIN, TRIM, DARK = 1, 2, 3
if KIT == "body":
    pad = P.get("pad", 0.85)

    def cu_rx(t):  # the cuirass: the torso grown by `pad`, a little flared at the bottom
        return torso_rx(min(t, 0.98)) + pad + 0.25 * max(0.0, 0.3 - t)

    def keel(t, ph):  # a raised ridge down the front of the breastplate
        return 0.55 * math.exp(-((ph - math.pi / 2) / 0.32) ** 2) * (1 if t > 0.42 else 0.4)

    # breastplate (part 1), up to a collar
    sweep("a_breast", "spine", np.linspace(0.42, 1.0, 9), cu_rx, lambda t: 0.62 * torso_rx(min(t, 0.98)) + pad, MAIN, 1,
          bump=keel)
    # two deep lames over the belly, each flaring at its lower edge so the one above overlaps the one below
    edges = [0.42, 0.22, 0.0]
    for k in range(2):
        top, bot = edges[k], edges[k + 1]
        ts = np.linspace(bot, top + 0.03, 5)
        fl = lambda t, top=top, bot=bot: 0.7 * (top - t) / (top - bot)
        sweep("a_lame%d" % k, "spine", ts, lambda t, fl=fl: cu_rx(t) - 0.3 + fl(t),
              lambda t, fl=fl: 0.62 * torso_rx(t) + pad - 0.3 + fl(t), MAIN, 2 + k, bump=keel)
    # arm plates: a rerebrace on each upper arm, a vambrace on each forearm
    for s in "lr":
        sweep("a_%s_rere" % s, "%s_upper" % s, np.linspace(0.25, 0.95, 4), lambda t: R["upper_arm"] + 0.75,
              lambda t: R["upper_arm"] + 0.75, MAIN, 12 if s == "l" else 14, nphi=14)
        sweep("a_%s_vamb" % s, "%s_fore" % s, np.linspace(0.2, 0.95, 4), lambda t: R["forearm"] + 0.55 + 0.35 * t,
              lambda t: R["forearm"] + 0.55 + 0.35 * t, TRIM, 13 if s == "l" else 15, nphi=14)
    # gorget: a ring at the neck
    torus("a_gorget", "spine", (0, 1.0, 0), 2.6, 0.75, TRIM, 5, scale=(1.0, 0.09, 0.85))
    # pauldrons: a dome over each shoulder, a rim, two lames hanging toward the arm
    pr = P.get("pauldron", 3.6)
    for s in "lr":
        bone = "%s_pauldron" % s
        out = np.array([0.62, 0.78, 0.0])  # bone-local: x outward, y up
        out /= np.linalg.norm(out)
        ellipsoid("a_%s_dome" % s, bone, (0, -0.6, 0), (pr, pr * 0.9, pr * 0.95), MAIN, 6 if s == "l" else 9,
                  keep_fn=lambda d: d @ out > -0.15)
        ellipsoid("a_%s_lame1" % s, bone, (0, -0.6, 0), (pr + 0.35, pr * 0.9 + 0.35, pr * 0.95 + 0.3), MAIN,
                  7 if s == "l" else 10, keep_fn=lambda d: (d @ out <= -0.05) & (d @ out > -0.5) & (d[:, 0] > -0.2))
        ellipsoid("a_%s_lame2" % s, bone, (0, -0.6, 0), (pr + 0.7, pr * 0.9 + 0.7, pr * 0.95 + 0.6), MAIN,
                  8 if s == "l" else 11, keep_fn=lambda d: (d @ out <= -0.4) & (d @ out > -0.8) & (d[:, 0] > -0.1))
elif KIT == "head":
    hb, ha = R["head_b"], R["head_a"]
    g = P.get("grow", 1.06)
    # shell: the head grown, open over the face (cut higher at the front than at the back)
    def shell_keep(d):
        front = np.clip(d[:, 2], 0, 1)
        return d[:, 1] > -0.62 + 0.95 * front ** 1.2
    ellipsoid("h_shell", "head", (0, 0.3, 0), (hb * g, ha * g, hb * g), MAIN, 20, nu=24, nv=36, keep_fn=shell_keep)
    # rim: a band along the shell's lower edge
    ellipsoid("h_rim", "head", (0, 0.3, 0), (hb * g + 0.45, ha * g + 0.3, hb * g + 0.45), TRIM, 21, nu=30, nv=36,
              keep_fn=lambda d: (d[:, 1] <= -0.52 + 0.95 * np.clip(d[:, 2], 0, 1) ** 1.2 + 0.2)
              & (d[:, 1] > -0.72 + 0.95 * np.clip(d[:, 2], 0, 1) ** 1.2))
    # nasal: a bar down the middle of the face
    box("h_nasal", "head", (0, 0.4, hb * g + 0.15), (0.6, 2.6, 0.45), TRIM, 22)
    # comb: a low ridge from the brow over the top to the back
    ellipsoid("h_comb", "head", (0, 0.6, -0.3), (0.55, ha * g + 0.9, hb * g + 0.6), TRIM, 23, nu=18, nv=12,
              keep_fn=lambda d: d[:, 1] > 0.15)

# ------------------------------------------------------------------ the 72 poses, keyframed
for pb in arm.pose.bones:
    pb.rotation_mode = "QUATERNION"
for fi in range(F):
    for name, mats in job["bones"].items():
        pb = arm.pose.bones[name]
        pb.matrix = Matrix(mats[fi])
    bpy.context.view_layer.update()
    for pb in arm.pose.bones:
        for prop in ("location", "rotation_quaternion", "scale"):
            pb.keyframe_insert(prop, frame=fi + 1)
for fc in arm.animation_data.action.fcurves:
    for kp in fc.keyframe_points:
        kp.interpolation = "CONSTANT"
t_build = time.time() - T0

# ------------------------------------------------------------------ render the passes through the compositor
outdir = os.path.splitext(job["out"])[0] + "_exr"
os.makedirs(outdir, exist_ok=True)
scn.use_nodes = True
nt = scn.node_tree
for n in list(nt.nodes):
    nt.nodes.remove(n)
rl = nt.nodes.new("CompositorNodeRLayers")
fo = nt.nodes.new("CompositorNodeOutputFile")
fo.base_path = outdir
fo.format.file_format = "OPEN_EXR"
fo.format.color_depth = "32"
fo.format.exr_codec = "ZIP"
fo.file_slots.clear()
SLOTS = [("nor_", "Normal"), ("dep_", "Depth"), ("mat_", "IndexMA"), ("obj_", "IndexOB"), ("alp_", "Alpha")]
for slot, out_name in SLOTS:
    fo.file_slots.new(slot)
    nt.links.new(rl.outputs[out_name], fo.inputs[slot])
comp = nt.nodes.new("CompositorNodeComposite")
nt.links.new(rl.outputs["Image"], comp.inputs["Image"])
scn.render.filepath = os.path.join(outdir, "img_")
scn.render.image_settings.file_format = "PNG"
if job.get("blend"):
    bpy.ops.wm.save_as_mainfile(filepath=job["blend"])
t1 = time.time()
bpy.ops.render.render(animation=True)
t_render = time.time() - t1

# ------------------------------------------------------------------ read back, to screen space, save
cm = np.array(job["camera"])[:3, :3]  # columns: camera right, up, back (toward the viewer) in world
nor = np.zeros((F, RES, RES, 3), np.float16)
dep = np.full((F, RES, RES), np.inf, np.float16)
mat = np.zeros((F, RES, RES), np.uint8)
part = np.zeros((F, RES, RES), np.uint8)


def load(slot, fi):
    img = bpy.data.images.load(os.path.join(outdir, "%s%04d.exr" % (slot, fi + 1)))
    a = np.empty(RES * RES * 4, np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return a.reshape(RES, RES, 4)[::-1]


for fi in range(F):
    n = load("nor_", fi)[..., :3]
    z = load("dep_", fi)[..., 0]
    m = load("mat_", fi)[..., 0]
    o = load("obj_", fi)[..., 0]
    a = load("alp_", fi)[..., 0]
    cov = a > 0.5
    sn = n @ cm  # world -> camera axes (right, up, back)
    sn[..., 1] *= -1  # y down
    nor[fi] = sn.astype(np.float16)
    dep[fi] = np.where(cov, z * RES / job.get("ortho", 64.0), np.inf).astype(np.float16)
    mat[fi] = np.where(cov, np.round(m), 0).astype(np.uint8)
    part[fi] = np.where(cov & (m > 0.5), np.round(o), 0).astype(np.uint8)
np.savez_compressed(job["out"], nor=nor, dep=dep, mat=mat, part=part,
                    frames=np.array(job["frames"], np.int16))
print("BLENDER_DONE %s frames=%d build=%.2fs render=%.2fs total=%.2fs" % (KIT, F, t_build, t_render,
                                                                          time.time() - T0))
