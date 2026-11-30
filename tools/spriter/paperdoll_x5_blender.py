# paper doll x5 "blender": a REAL 3D tool pipeline. Blender 4.5 (bpy, headless, Cycles CPU) renders a rigged
# low-poly human wearing simple modelled armour (cuirass with keel + 3 lames + gorget, pauldrons with 2 lames each;
# a helmet with a rim, a nasal and a comb) in the 72 frames of our skeleton, under Tibia's oblique orthographic
# camera, at 4x. Blender outputs geometry passes only (screen normals, depth, material id, part id); the toon
# shading, inner lines, outline and the pixel-art-aware 4x -> 1x downscale are paperdoll_x5_renderstyle.to_tibia,
# with each item's colours taken from its icon (paperdoll_kit.palette).
#
# Interface: engine (body and head slots) + library/tool.
#   make_x5(sprites, entry) -> BlenderLayer (.frame(f) -> 64x64x4 uint8, .on_top {way: True}) for body / head items,
#                              None for other slots
#   passes(kit) -> dict of arrays (nor, dep, mat, part, frames) for kit "body" or "head"; rendered once by Blender
#                  and cached in $S/pd/x5/blender/cache/<kit>_<VERSION>.npz (the colours do not need Blender).
#   python paperdoll_x5_blender.py render body|head      (force a Blender render, prints its timing)
#
# Requirements (all inside the scratchpad, nothing system-wide):
#   /usr/bin/python3.11 -m pip install bpy==4.5.4 "numpy<2" --target $S/pylibs-blender     (787 MB; bpy 4.5 is cp311)
#   Cycles CPU needs no GL. (Workbench / EEVEE need libEGL: Mesa llvmpipe extracted from Ubuntu debs into
#   $S/pd/x5/blender/mesa works, see env.sh there, but EEVEE compiles shaders for ~160 s on llvmpipe.)
#
# Camera: armour3d's rig (paperdoll_x5_armour3d.rig / project): world (a, h, f), screen x = (V + U)/sqrt2,
# y = (V - U)/sqrt2 with U = a, V = -h cos(pitch) + f sin(pitch). That map is a rotation, so the Blender camera is an
# orthographic camera whose axes are its rows (right, up, back), ortho scale 64 = one world unit per sprite pixel.
import json
import math
import os
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
S = "/tmp/claude-0/-home-user/982a56b6-c70a-5d10-ad60-91d56c2c99f2/scratchpad"
WORK = os.path.join(S, "pd", "x5", "blender")
CACHE = os.path.join(WORK, "cache")
PY_BPY = "/usr/bin/python3.11"
BPY_LIBS = os.path.join(S, "pylibs-blender")
BPY_SCRIPT = os.path.join(HERE, "paperdoll_x5_blender_bpy.py")
VERSION = "v2"
RES = 256  # 4x of 64
_PASSES = {}


def _unit(v):
    v = np.asarray(v, float)
    return v / max(1e-9, float(np.linalg.norm(v)))


def _ortho(y, z_hint):
    """a right-handed frame (x, y, z) with y given and z as near z_hint as possible"""
    y = _unit(y)
    z = z_hint - y * (z_hint @ y)
    if np.linalg.norm(z) < 1e-4:
        z = np.cross(y, [1.0, 0, 0])
    z = _unit(z)
    x = np.cross(y, z)
    return x, y, z


def _mat(x, y, z, p, sy=1.0):
    M = np.eye(4)
    M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = x, y * sy, z, p
    return M


def camera():
    """the Blender camera's world matrix: columns right, up, back (toward the viewer), its place"""
    import paperdoll_x5_armour3d as A3
    cp, sp = A3.CP, A3.SP
    r = np.array([1.0, -cp, sp]) / math.sqrt(2)
    u = np.array([1.0, cp, -sp]) / math.sqrt(2)
    b = np.array([0.0, sp, cp])
    M = np.eye(4)
    M[:3, 0], M[:3, 1], M[:3, 2] = r, u, b
    M[:3, 3] = 32 * r - 32 * u + 300 * b
    return M


def bone_poses(frame):
    """armature-space matrices of every bone in one frame (bones rest at the origin along +Y)"""
    import paperdoll_x5_armour3d as A3
    J, lateral, forward = A3.rig(frame)
    up, lat, fwd = A3.frame_axes(J, lateral, forward)
    out = {}

    def stretch(name, a, b, zh=fwd):
        d = J[b] - J[a]
        L = max(float(np.linalg.norm(d)), 0.3)
        x, y, z = _ortho(d if np.linalg.norm(d) > 1e-3 else up, zh)
        out[name] = _mat(x, y, z, J[a], L)

    stretch("spine", "pelvis", "neck")
    hy = _unit(0.5 * _unit(J["head"] - J["neck"]) + 0.5 * up)
    x, y, z = _ortho(hy, fwd)
    out["head"] = _mat(x, y, z, J["head"])
    stretch("hips", "r_hip", "l_hip")
    for s in "lr":
        stretch(s + "_upper", s + "_shoulder", s + "_elbow")
        stretch(s + "_fore", s + "_elbow", s + "_wrist")
        stretch(s + "_thigh", s + "_hip", s + "_knee")
        stretch(s + "_shin", s + "_knee", s + "_ankle")
        stretch(s + "_foot", s + "_ankle", s + "_toe", zh=up)
        for j in ("shoulder", "elbow", "wrist", "knee", "ankle", "hip"):
            out["j_%s_%s" % (s, j)] = _mat(np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), np.array([0, 0, 1.0]),
                                           J["%s_%s" % (s, j)])
        outward = lat if s == "l" else -lat
        y = _unit(up)
        xo = _unit(outward - y * (outward @ y))
        z = np.cross(xo, y)
        out[s + "_pauldron"] = _mat(xo, y, z, J[s + "_shoulder"])
    return out


def job_for(kit, frames=None, out=None, blend=None):
    import paperdoll_x5_armour3d as A3
    from outfit_parts import FRAMES
    frames = list(frames or FRAMES)
    poses = [bone_poses(tuple(f)) for f in frames]
    bones = {k: [p[k].tolist() for p in poses] for k in poses[0]}
    return {"kit": kit, "res": RES, "frames": [list(map(int, f)) for f in frames], "bones": bones,
            "camera": camera().tolist(), "ortho": 64.0, "radii": A3.body_data()["radii"], "params": {},
            "threads": 2, "out": out, "blend": blend}


def render(kit, frames=None, tag=None):
    """run Blender on one kit; returns (npz path, seconds, Blender's own timing line)"""
    os.makedirs(CACHE, exist_ok=True)
    tag = tag or "%s_%s" % (kit, VERSION)
    out = os.path.join(CACHE, tag + ".npz")
    job = job_for(kit, frames, out, os.path.join(CACHE, tag + ".blend"))
    jp = os.path.join(CACHE, tag + ".json")
    json.dump(job, open(jp, "w"))
    env = dict(os.environ)
    env["PYTHONPATH"] = BPY_LIBS
    t = time.time()
    r = subprocess.run([PY_BPY, BPY_SCRIPT, jp], env=env, capture_output=True, text=True)
    dt = time.time() - t
    line = [l for l in r.stdout.splitlines() if l.startswith("BLENDER_DONE")]
    if r.returncode != 0 or not line:
        raise RuntimeError("blender failed (%d): %s %s" % (r.returncode, r.stdout[-1500:], r.stderr[-1500:]))
    return out, dt, line[0]


def passes(kit):
    if kit not in _PASSES:
        path = os.path.join(CACHE, "%s_%s.npz" % (kit, VERSION))
        if not os.path.exists(path):
            render(kit)
        d = np.load(path)
        _PASSES[kit] = {k: d[k] for k in d.files}
        _PASSES[kit]["index"] = {tuple(bool(v) if i in (1, 3) else int(v) for i, v in enumerate(f)): k
                                 for k, f in enumerate(d["frames"])}
    return _PASSES[kit]


# ------------------------------------------------------------------ colours from the icon
def _words(name, *keys):
    import re
    return any(re.search(r"\b" + k, name) for k in keys)


def materials_for(sprites, entry):
    from paperdoll_kit import palette
    from paperdoll_x5_renderstyle import Material
    pal = palette(sprites, entry["id"])
    name = entry.get("name", "").lower()
    main = pal["main"][3]
    if _words(name, "gold", "golden", "brass", "bronze", "copper"):
        kind = "gold"
    elif _words(name, "plate", "steel", "iron", "helmet", "mail", "knight", "crown", "demon", "dragon") \
            or pal["material"] == "metal":
        kind = "steel"
    elif _words(name, "leather", "fur", "hide", "studded") or pal["material"] == "leather":
        kind = "leather"
    else:
        kind = "template"
    if kind == "steel":  # the icon's main group can be its shadow (a dark helmet icon): take a lit middle tone
        lum = lambda c: 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]
        main = pal["main"][4] if lum(pal["main"][4]) >= 120 else pal["all"][3]
    acc = pal["accent"]
    if acc is not None:
        ak = "gold" if (0.08 < float(np.median(_hue(acc))) < 0.17) else kind
        trim = Material(ak, acc[3])
    else:
        trim = Material(kind, np.clip(np.asarray(main, float) * 0.78, 0, 255))
    return {1: Material(kind, main), 2: trim, 3: Material(kind, np.asarray(main, float) * 0.5)}, kind


def _hue(rgb):
    from paperdoll_kit import hsv_of
    return hsv_of(np.asarray(rgb, float))[0]


class BlenderLayer:
    archetype = "x5 blender"

    def __init__(self, sprites, entry, kit, body=None):
        self.entry, self.kit, self.body = entry, kit, body
        self.P = passes(kit)
        self.pal, self.kind = materials_for(sprites, entry)
        self.on_top = {0: True, 1: True, 2: True, 3: True}
        self.cache = {}

    def frame(self, f):
        from paperdoll_x5_renderstyle import to_tibia
        f = tuple(f)
        if f in self.cache:
            return self.cache[f]
        i = self.P["index"][f]
        dep = self.P["dep"][i].astype(np.float32)
        out = to_tibia(None, dep, self.P["nor"][i].astype(np.float32), self.P["mat"][i], self.pal,
                       parts=self.P["part"][i], outline="outside")
        if self.kit == "body" and self.body is not None:
            from paperdoll import HEAD
            base = self.body.base(f)
            out[base["zones"] == HEAD] = 0  # the head is drawn over the collar
        self.cache[f] = out
        return out


def _body(sprites):
    try:
        import paperdoll_all
        b = paperdoll_all._state.get("body")
        if b is not None:
            return b
    except Exception:
        pass
    import paperdoll
    return paperdoll.Body(sprites, os.path.join(HERE, "tibia-body.json"))


def make_x5(sprites, entry):
    kit = {"body": "body", "head": "head"}.get(entry.get("slot"))
    if kit is None:
        return None
    return BlenderLayer(sprites, entry, kit, _body(sprites) if kit == "body" else None)


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "render":
        path, dt, line = render(sys.argv[2])
        print(path, "%.1fs wall" % dt, line)
