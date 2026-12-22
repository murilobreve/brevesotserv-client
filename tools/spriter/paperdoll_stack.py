# Paper doll "stack": worn equipment built as rigid sprite-stacked pieces (voxel volumes sculpted once) that ride
# the fitted puppet's joints (tibia-body.json), drawn in all 72 frames into one depth buffer, then split into the
# item layers (helmet, armour, legs, boots), each outlined once.
#
# It uses the sprite-stacking skill (ply2d/skills/sprite-stacking, MIT, Daniel White) from its own folder: the
# pieces are sculpted with its `VoxelVolume` primitives (box, cyl_*, ellipsoid, loft, tapered_limb, rrect_prism,
# mirror_x, engrave, bevel_edges, compute_cavity_ao), exported as slice strips with `export_part` and
# `write_rig_manifest`, and audited with `articulate.py rig.json --check --preview` before they are placed.
#
# The view. A piece is a stack: its slices drawn bottom to top, each lifted one pixel along the figure's own "up",
# the screen's up-left diagonal (Tibia: ground flat, height up and left). The four ways turn the same stack. The
# body's left, forward and up land on the screen as the fitted Citizen draws them (paperdoll_v4_voxel VIEWS: his
# shoulder line lies on the anti-diagonal in every way, the forward axis is short): a 3D body projected through
# one camera fits Tibia's drawn figures worse (README), so each way is its own parallel view of the same pieces,
# and a sphere of the head's radius lands on the fitted head's ellipse. Rendering is the skill's inverse mapping:
# one ray per screen pixel, nearest voxel, symmetric centres, the first hit kept in a depth buffer shared by every
# piece of the frame and by invisible proxies of the bare body (an arm in front hides what is behind it).
#
# The finish (the skill's rules): pieces are sculpted with a material index and a tone offset per voxel (engraved
# lines, insets), never colours; the tone is chosen per pixel from the voxel's smoothed normal against the light
# of the official outfits (screen upper left, toward the viewer) in 4 bands, plus the skill's cavity AO one band
# down; each material is a 4-tone hue-shifted ramp from the item's own icon (cool shadow, warm light) and an ink
# tone. No blending, no partial alpha. Per layer: a dark line where a piece ends in front of another or passes
# behind the body, Tibia's black outline where the layer meets the ground, lone pixels and pinholes cleaned.
# A rigid piece (helmet, cuirass) keeps one orientation per way and moves by whole pixels with its joint, so it
# cannot swim; a limb piece turns with its bone.
#
# A set (see paperdoll_stack_golden.py):
#   kit = Kit(skill_dir)                          # the skill's VoxelVolume & co, the sprites, the body
#   ramp = kit.ramp(3360)                          # a 4-tone ramp from an item's icon (all its colours; group=,
#                                                  #   picks= choose the colour group and which icon tones)
#   vol = kit.Volume(16, 14, 16)                   # VoxelVolume; colour every voxel with mat(index, offset)
#   vol.ellipsoid(7.5, 6.5, 6, 6.2, 6.2, 6.6, mat(0))
#   Part("helmet", vol, look=3219, bone="head", pivot=(7.5, 6.5, 6), ramps=[ramp, ...])
#   s = StackSet("golden", parts, looks={3219: "head", ...}); frames = s.render(kit)  # {look: 72x64x64x4}
#   python paperdoll_stack.py --skill <skill dir> --set paperdoll_stack_golden --out <dir>   (all outputs)
import argparse
import importlib
import json
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
CLIENT = os.path.normpath(os.path.join(HERE, "..", ".."))
OFFICIAL = os.path.join(CLIENT, "data", "things", "1525")
PACK = os.path.join(CLIENT, "data", "things", "custom")
PB2 = "/root/.cache/pixel-pb2"
BODY_JSON = os.path.join(HERE, "tibia-body.json")
BODY_LOOK = 3200
CITIZEN = 128
SLOT_PRIORITY = {"legs": 1, "feet": 2, "body": 3, "head": 4}
GRASS = (88, 120, 60, 255)

from outfit_parts import FRAMES, frame_of, luma, mask_labels  # noqa: E402

FRAME_INDEX = {f: i for i, f in enumerate(FRAMES)}

# ------------------------------------------------------------------ the view (per way: screen of left, fwd, up)
R2 = 1 / math.sqrt(2)
LEFT_S = {0: (-R2, R2), 1: (R2, -R2), 2: (R2, -R2), 3: (-R2, R2)}
FORWARD_S = {0: (-0.22, -0.5), 1: (0.5, 0.22), 2: (0.22, 0.5), 3: (-0.5, -0.22)}
UP_S = (-R2, -R2)
SCREEN_LIGHT = np.array([-0.409, -0.462, 0.787]) / np.linalg.norm([-0.409, -0.462, 0.787])


class View:
    """a way's parallel view of the body's space (left, forward, up): screen = P @ p; `toward` the viewer (unit,
    P @ toward = 0), depth = toward . p; `light` the official outfits' light (screen upper left, toward the viewer)"""

    def __init__(self, way, P=None):
        self.way = way
        self.P = np.array([LEFT_S[way], FORWARD_S[way], UP_S], float).T if P is None else np.asarray(P, float)
        v = np.cross(self.P[0], self.P[1])
        v /= np.linalg.norm(v)
        if v[2] < 0:
            v = -v
        self.toward = v
        self.LU = self.P[:, [0, 2]]
        self.LU_inv = np.linalg.inv(self.LU) if abs(np.linalg.det(self.LU)) > 1e-3 else None
        pinv = np.linalg.pinv(self.P)
        self.pinv = pinv
        upleft = pinv @ np.array([-R2, -R2])
        upleft -= v * (upleft @ v)
        upleft /= np.linalg.norm(upleft)
        light = 0.62 * v + 0.78 * upleft
        self.light = light / np.linalg.norm(light)

    def lit(self, normals):
        """how lit body-space normals are under the official outfits' light, which paperdoll.Body learns from the
        Citizen's shirt in screen terms (x right, y down, z toward the viewer): a normal is taken to the screen
        (its picture P n and its part toward the viewer) and dotted with that light"""
        ns = np.concatenate([normals @ self.P.T, (normals @ self.toward)[..., None]], -1)
        ns /= np.maximum(np.linalg.norm(ns, axis=-1, keepdims=True), 1e-6)
        return ns @ SCREEN_LIGHT

    def lift(self, screen, forward=0.0):
        """the body point with this forward coordinate seen at `screen` (..., 2)"""
        screen = np.asarray(screen, float)
        if self.LU_inv is None:  # a view where left and up are parallel: the nearest point, depth 0
            return screen @ self.pinv.T
        rest = screen - self.P[:, 1] * forward
        lu = rest @ self.LU_inv.T
        return np.stack([lu[..., 0], np.broadcast_to(forward, lu[..., 0].shape), lu[..., 1]], -1)

    def screen(self, p):
        return np.asarray(p, float) @ self.P.T


VIEWS = {w: View(w) for w in range(4)}

# The head is drawn otherwise: Tibia's heads face the screen (south: the face frontal, eyes level; east and west:
# a profile; north: the back), seen a little from above, and stretched 1.13 along the up-left diagonal (the fitted
# head's ellipse, head_a / head_b), as paperdoll_x5_helmet3d found. A camera turned AZIMUTH degrees from the
# figure's front toward its left (the viewer stands south east: a little of the near side shows) and ELEVATION up.
HEAD_AZIMUTH = {0: 195.0, 1: -75.0, 2: 15.0, 3: 105.0}
HEAD_ELEVATION = 14.0
HEAD_STRETCH = 1.13


def head_projection(way):
    az, el = math.radians(HEAD_AZIMUTH[way]), math.radians(HEAD_ELEVATION)
    L, F, U = np.eye(3)
    d = math.cos(el) * (math.cos(az) * F + math.sin(az) * L) + math.sin(el) * U
    sx = math.cos(az) * L - math.sin(az) * F
    up = U - (U @ d) * d
    sy = -up / np.linalg.norm(up)
    P = np.stack([sx, sy])
    diag = np.array([-R2, -R2])
    S = np.eye(2) + (HEAD_STRETCH - 1) * np.outer(diag, diag)
    return S @ P


HEAD_VIEWS = {w: View(w, head_projection(w)) for w in range(4)}

# forward offset of each joint (body units = screen pixels) on foot and seated
REST_F = {"head": 0.3, "neck": 0.0, "pelvis": 0.0, "l_shoulder": 0.0, "r_shoulder": 0.0, "l_elbow": -0.6,
          "r_elbow": -0.6, "l_wrist": 0.2, "r_wrist": 0.2, "l_hip": 0.0, "r_hip": 0.0, "l_knee": 0.7, "r_knee": 0.7,
          "l_ankle": 0.0, "r_ankle": 0.0, "l_toe": 2.6, "r_toe": 2.6}
SEAT_F = dict(REST_F, l_elbow=1.0, r_elbow=1.0, l_wrist=3.0, r_wrist=3.0, l_knee=5.0, r_knee=5.0,
              l_ankle=4.5, r_ankle=4.5, l_toe=7.0, r_toe=7.0)

# a bone: (first joint = the pivot, second joint, primary axis) ; local axes: x the body's left, y forward, z up;
# a limb's z runs from its second joint to its first (up the limb), a foot's y from ankle to toe
BONES = {
    "head": ("head", None, None), "torso": ("neck", "pelvis", "z"), "hips": ("pelvis", "neck", "-z"),
    "l_upper_arm": ("l_shoulder", "l_elbow", "z"), "r_upper_arm": ("r_shoulder", "r_elbow", "z"),
    "l_forearm": ("l_elbow", "l_wrist", "z"), "r_forearm": ("r_elbow", "r_wrist", "z"),
    "l_hand": ("l_wrist", "l_elbow", "-z"), "r_hand": ("r_wrist", "r_elbow", "-z"),
    "l_thigh": ("l_hip", "l_knee", "z"), "r_thigh": ("r_hip", "r_knee", "z"),
    "l_shin": ("l_knee", "l_ankle", "z"), "r_shin": ("r_knee", "r_ankle", "z"),
    "l_foot": ("l_ankle", "l_toe", "y"), "r_foot": ("r_ankle", "r_toe", "y"),
}
RIGID_BONES = {"head", "torso", "hips"}  # one orientation per way and mount state, moved by whole pixels
# feet stay flat and point where the figure faces: the fitted toe joints are too noisy to steer a boot (they
# tipped boots on end in the side ways)
FLAT_BONES = {"l_foot", "r_foot"}
# joints smoothed over the walking cycle (Rig._smooth), each relative to the joint it hangs from
SMOOTH_JOINTS = [(s + "_" + j, s + "_hip") for s in "lr" for j in ("knee", "ankle", "toe")]


def _unit(v):
    n = np.linalg.norm(v)
    return v / n if n > 1e-9 else v


def bone_basis(primary, axis_kind):
    """a rotation (columns = the piece's x, y, z in body space) whose `axis_kind` axis is `primary`, x as close to
    the body's left as it can"""
    left, fwd, up = np.eye(3)
    if axis_kind == "y":
        y = _unit(primary)
        x = _unit(left - y * (left @ y))
        z = np.cross(x, y)
        if z @ up < 0:
            z = -z
        return np.stack([x, y, z], 1)
    z = _unit(primary)
    x = left - z * (left @ z)
    if np.linalg.norm(x) < 0.3:
        x = fwd - z * (fwd @ z)
    x = _unit(x)
    y = np.cross(z, x)
    return np.stack([x, y, z], 1)


class Rig:
    """the puppet's joints lifted into the body's space for every frame (2D place kept exactly), and each bone's
    rotation and pivot per frame"""

    def __init__(self, body_json=BODY_JSON):
        data = json.load(open(body_json))
        self.radii = data["radii"]
        self.joints2d = {tuple(f["frame"]): {k: np.array(v, float) for k, v in f["joints"].items()}
                         for f in data["frames"]}
        self.repaired = {}
        for frame, j in self.joints2d.items():
            self.repaired[frame] = self._repair(frame, j)
        self._smooth()
        self._rigid = {}

    def _smooth(self):
        """the fit's knees, ankles and toes jump from one walking phase to the next (a boot on the ankle wandered
        4-5 px): each is taken relative to its hip and replaced by the median of 3 over the phase cycle (the
        previous, this and the next phase; per way and mount state)"""
        for mounted in (False, True):
            for way in range(4):
                seq = [(way, True, ph, mounted) for ph in range(8)]
                if not all(f in self.joints2d for f in seq):
                    continue
                for joint, base in SMOOTH_JOINTS:
                    rel = np.array([self.joints2d[f][joint] - self.joints2d[f][base] for f in seq])
                    med = np.median(np.stack([np.roll(rel, 1, 0), rel, np.roll(rel, -1, 0)]), 0)
                    if mounted:  # a rider's legs hang still: one pose for the whole cycle and the standing frame
                        med = np.repeat(np.median(rel, 0)[None], len(seq), 0)
                        still = (way, False, 0, True)
                        if still in self.joints2d:  # whole pixels from the base's pixel, as below
                            b = self.joints2d[still][base]
                            self.joints2d[still][joint] = np.floor(b) + 0.5 + np.round(med[0])
                    for f, m in zip(seq, med):
                        # whole pixels from the base joint's pixel: the two boots (or a boot and its greave) then
                        # move together instead of crossing pixel boundaries at different phases
                        b = self.joints2d[f][base]
                        self.joints2d[f][joint] = np.floor(b) + 0.5 + np.round(m)

    def follow_feet(self, body):
        """put the ankles (and toes) where the drawn feet are: body(frame) -> (pic, alpha, zones), zone 4 = the
        Citizen's feet. Each foot blob's centre, plus that ankle's median offset from it (per way, mount state
        and side, so the fit's placement on the foot is kept), replaces the fitted ankle; the fitted ankles moved
        2-5 px against the drawn feet between walking phases. A foot the mount hides follows the visible one."""
        targets = {}
        for f in FRAMES:
            if f not in self.joints2d:
                continue
            zones = body(f)[2]
            lab, n = ndimage.label(zones == 4, np.ones((3, 3), bool))
            if n == 0:
                continue
            sizes = ndimage.sum(np.ones_like(lab), lab, range(1, n + 1))
            keep = [i + 1 for i in np.argsort(-sizes)[:2] if sizes[i] >= 4]
            cents = [np.array(ndimage.center_of_mass(lab == k))[::-1] + 0.5 for k in keep]
            J = self.joints2d[f]
            A = {s: J[s + "_ankle"] for s in "lr"}
            if len(cents) == 2:
                d0 = np.linalg.norm(A["l"] - cents[0]) + np.linalg.norm(A["r"] - cents[1])
                d1 = np.linalg.norm(A["l"] - cents[1]) + np.linalg.norm(A["r"] - cents[0])
                targets[f] = {"l": cents[0], "r": cents[1]} if d0 <= d1 else {"l": cents[1], "r": cents[0]}
            elif len(cents) == 1:
                near = min("lr", key=lambda s: np.linalg.norm(A[s] - cents[0]))
                targets[f] = {near: cents[0]}
        offsets = {}
        for f, t in targets.items():
            for s, c in t.items():
                offsets.setdefault((f[0], f[3], s), []).append(self.joints2d[f][s + "_ankle"] - c)
        offsets = {k: np.median(v, 0) for k, v in offsets.items()}
        for f, t in targets.items():
            J = self.joints2d[f]
            moved = {}
            for s, c in t.items():
                new = c + offsets[(f[0], f[3], s)]
                moved[s] = new - J[s + "_ankle"]
            for s in "lr":
                d = moved.get(s, next(iter(moved.values())))
                J[s + "_ankle"] = J[s + "_ankle"] + d
                J[s + "_toe"] = J[s + "_toe"] + d

    @staticmethod
    def _repair(frame, j):
        """the fit's middle joints where they make no limb (a knee above its hip, a leg folded shut: the far leg
        going west is such in every frame): put back between the two ends, a little forward. Rigid pieces on a
        wrong joint drew a plate across the hips; the bare body there is what the end joints say"""
        fixed = []
        if frame[3]:
            return fixed
        fwd = np.array(FORWARD_S[frame[0]])
        for side in "lr":
            for a, m, b, lo, push in (("hip", "knee", "ankle", 110, 0.8), ("shoulder", "elbow", "wrist", 40, -0.4)):
                A, M, B = j[side + "_" + a], j[side + "_" + m], j[side + "_" + b]
                u, v = A - M, B - M
                cos = (u @ v) / max(1e-6, np.linalg.norm(u) * np.linalg.norm(v))
                angle = math.degrees(math.acos(np.clip(cos, -1, 1)))
                if angle < lo:
                    j[side + "_" + m] = 0.5 * (A + B) + push * fwd
                    fixed.append(side + "_" + m)
        return fixed

    def joints3d(self, frame):
        view = VIEWS[frame[0]]
        fw = SEAT_F if frame[3] else REST_F
        return {k: view.lift(v, fw[k]) for k, v in self.joints2d[frame].items()}

    def raw_basis(self, frame, bone):
        first, second, kind = BONES[bone]
        if second is None:
            return np.eye(3)
        J = self.joints3d(frame)
        if kind == "-z":
            return bone_basis(J[second] - J[first], "z")
        if kind == "y":
            return bone_basis(J[second] - J[first], "y")
        return bone_basis(J[first] - J[second], "z")

    def basis(self, frame, bone):
        if bone in FLAT_BONES:
            return np.eye(3)
        if bone not in RIGID_BONES:
            return self.raw_basis(frame, bone)
        key = (frame[0], frame[3], bone)
        if key not in self._rigid:
            same = [f for f in FRAMES if f[0] == frame[0] and f[3] == frame[3]]
            if bone == "head":
                self._rigid[key] = np.eye(3)
            else:
                z = np.mean([self.raw_basis(f, bone)[:, 2] for f in same], 0)
                self._rigid[key] = bone_basis(z, "z")
        return self._rigid[key]

    def anchor(self, frame, bone, view=None):
        """the bone's pivot point in body space, its screen place snapped to a pixel centre (whole-pixel moves)"""
        first = BONES[bone][0]
        s = self.joints2d[frame][first]
        s = np.floor(s) + 0.5
        fw = (SEAT_F if frame[3] else REST_F)[first]
        return (view or VIEWS[frame[0]]).lift(s, fw)

    def proxies(self, frame, shrink=0.86):
        """the bare body as invisible capsules (a, b, ra, rb) in body space"""
        # only the limbs: Tibia draws the head whole over the torso and the torso whole over what is behind it,
        # so neither hides a piece (a chest proxy in front of the chin cut the helmet's face)
        J, r = self.joints3d(frame), self.radii
        caps = []
        for s in "lr":
            caps += [(J[s + "_shoulder"], J[s + "_elbow"], r["upper_arm"] * shrink, r["upper_arm"] * shrink),
                     (J[s + "_elbow"], J[s + "_wrist"], r["forearm"] * shrink, r["forearm"] * shrink),
                     (J[s + "_wrist"], J[s + "_wrist"], r["hand"], r["hand"]),
                     (J[s + "_hip"], J[s + "_knee"], r["thigh"] * shrink, r["thigh"] * shrink),
                     (J[s + "_knee"], J[s + "_ankle"], r["shin"] * shrink, r["shin"] * shrink),
                     (J[s + "_ankle"], J[s + "_toe"], r["foot"] * shrink, r["foot"] * shrink)]
        return caps


# ------------------------------------------------------------------ colours

def mat(index, offset=0):
    """a voxel's 'colour' in a piece: its material index (0..15) and a tone offset (-3..+2) for engraved lines,
    insets and raised ridges; the renderer chooses the tone, the item's ramp gives the colour"""
    return (int(index), 128 + int(offset), 0)


def _hsv(rgb):
    import colorsys
    return colorsys.rgb_to_hsv(*(np.asarray(rgb, float) / 255.0))


def _rgb(h, s, v):
    import colorsys
    return np.array(colorsys.hsv_to_rgb(h % 1.0, min(max(s, 0), 1), min(max(v, 0), 1))) * 255.0


def hue_toward(h, target, amount):
    d = ((target - h + 0.5) % 1.0) - 0.5
    return h + d * amount


def shifted_ramp(ramp6, picks=(1, 2, 3, 5), cool=0.66, warm=0.14, shift=0.10, ink=0.5):
    """4 tones from a 6-tone icon ramp (darkest first), hue-shifted: the shadows toward a cool hue, the lights
    toward a warm one; plus an ink tone (for lines) darker than the darkest. Returns 5 x 3 uint8: ink, 0..3"""
    tones = []
    for i, k in enumerate(picks):
        h, s, v = _hsv(ramp6[k])
        w = (i - 1.5) / 1.5  # -1 darkest .. +1 lightest
        if w < 0:
            h = hue_toward(h, cool, shift * -w)
            s = s * (1 + 0.12 * -w)
        else:
            h = hue_toward(h, warm, shift * w)
            s = s * (1 - 0.18 * w)
        tones.append(_rgb(h, s, v))
    h, s, v = _hsv(tones[0])
    ink_c = _rgb(hue_toward(h, cool, 0.08), min(1, s * 1.1), v * ink)
    return np.clip(np.array([ink_c] + tones), 0, 255).astype(np.uint8)


def fixed_ramp(*hexes):
    """a ramp given as 5 hex colours: ink, darkest .. lightest"""
    return np.array([[(h >> 16) & 255, (h >> 8) & 255, h & 255] for h in hexes], np.uint8)


# ------------------------------------------------------------------ a piece

class Part:
    """a rigid piece: a VoxelVolume (voxel 'colours' made with mat()), the item layer (look) it belongs to, the bone
    it rides, the voxel point (x, y, z; voxel centres are whole numbers) that sits on the bone's first joint, its
    ramps (index = material: an array 5 x 3 from shifted_ramp / fixed_ramp), and optional per-part settings:
    `bands` thresholds of light -> tones, `ao` the cavity amount that drops a tone"""

    def __init__(self, name, vol, look, bone, pivot, ramps, bands=(-0.15, 0.25, 0.8), ao=0.5, offset=(0, 0, 0),
                 length=None, stretch=(0.75, 1.3), view=None, spec=(8, 2), behind_body=True):
        self.name, self.vol, self.look, self.bone = name, vol, look, bone
        # spec: (smallest lit plane, pixels): on every lit plane (a cluster of the top tone) at least that big, that
        # many pixels of its upper-left edge take the ramp's specular tone (a 6th row), when it has one; None: never
        self.spec = spec
        # behind_body: the body's limb proxies may hide the piece (a layer whose pieces all say False is drawn
        # whole over the body, as the client draws every layer; boots, which the fitted shins cut to blinking bits)
        self.behind_body = behind_body
        # view: "head" draws the piece as Tibia draws heads (HEAD_VIEWS); default: "head" for the head bone
        self.view = view or ("head" if bone == "head" else "body")
        # length: the bone's rest length in voxels (pivot to the second joint); with it the piece is stretched
        # along the bone each frame (within `stretch`) so that it reaches the second joint
        self.length, self.stretch = length, stretch
        self.pivot = np.array(pivot, float)
        self.ramps = ramps
        self.bands = bands
        self.ao = ao
        self.offset = np.array(offset, float)  # moved in the bone's local axes after placing (fine seating)
        self._prepared = False

    def prepare(self, kit):
        if self._prepared:
            return
        v = self.vol
        occ = v.occ
        self.occ = occ
        self.mat = v.rgb[..., 0].astype(np.int16)
        self.off = v.rgb[..., 1].astype(np.int16) - 128
        smooth = ndimage.gaussian_filter(occ.astype(np.float32), 1.5)
        gz, gy, gx = np.gradient(smooth)
        n = -np.stack([gx, gy, gz], -1)
        n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6)
        self.normals = n
        probe = kit.VoxelVolume(v.W, v.L, v.H)
        probe.occ = occ.copy()
        probe.rgb[:] = 200
        probe.compute_cavity_ao(1.0)
        self.cavity = 1.0 - probe.rgb[..., 0].astype(np.float32) / 200.0
        if os.environ.get("STACK_PLAIN"):  # debugging: the bare forms, no engraving, no AO
            self.off[:] = 0
            self.cavity[:] = 0
        self.shape = np.array([v.W, v.L, v.H])
        self._prepared = True

    def corners(self):
        W, L, H = self.shape
        return np.array([[x, y, z] for x in (-0.5, W - 0.5) for y in (-0.5, L - 0.5) for z in (-0.5, H - 0.5)])


def cast(view, R, J, pivot, occ, step=0.3, window=(0, 0, 64, 64), corners=None):
    """the skill's inverse mapping for one piece: one ray per pixel centre, nearest voxel; returns depth (-inf where
    nothing), and the hit voxel's (z, y, x) per pixel"""
    H, L, W = occ.shape
    if corners is None:
        corners = np.array([[x, y, z] for x in (-0.5, W - 0.5) for y in (-0.5, L - 0.5) for z in (-0.5, H - 0.5)])
    world = (corners - pivot) @ R.T + J
    scr = view.screen(world)
    x0 = max(window[0], int(math.floor(scr[:, 0].min())) - 1)
    x1 = min(window[2], int(math.ceil(scr[:, 0].max())) + 1)
    y0 = max(window[1], int(math.floor(scr[:, 1].min())) - 1)
    y1 = min(window[3], int(math.ceil(scr[:, 1].max())) + 1)
    depth = np.full((64, 64), -np.inf, np.float32)
    hit = np.zeros((64, 64, 3), np.int16)
    if x0 >= x1 or y0 >= y1:
        return depth, hit
    d_all = world @ view.toward
    dmin, dmax = d_all.min() - 0.5, d_all.max() + 0.5
    ds = np.arange(dmax, dmin, -step)
    gx, gy = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
    pix = np.stack([gx.ravel(), gy.ravel()], 1)
    p0 = view.lift(pix, 0.0)
    base = p0 @ view.toward
    # points: (pixels, steps, 3)
    t = ds[None, :] - base[:, None]
    pts = p0[:, None, :] + t[..., None] * view.toward[None, None, :]
    q = (pts - J) @ np.linalg.inv(R).T + pivot  # R: the piece's axes in body space (columns), maybe stretched
    qi = np.floor(q + 0.5).astype(np.int32)
    inside = (qi[..., 0] >= 0) & (qi[..., 0] < W) & (qi[..., 1] >= 0) & (qi[..., 1] < L) & (qi[..., 2] >= 0) & (qi[..., 2] < H)
    xi = np.clip(qi[..., 0], 0, W - 1)
    yi = np.clip(qi[..., 1], 0, L - 1)
    zi = np.clip(qi[..., 2], 0, H - 1)
    occupied = inside & occ[zi, yi, xi]
    any_hit = occupied.any(1)
    first = np.argmax(occupied, 1)
    rows = np.nonzero(any_hit)[0]
    k = first[rows]
    py = (rows // (x1 - x0)) + y0
    px = (rows % (x1 - x0)) + x0
    depth[py, px] = ds[k]
    hit[py, px] = np.stack([zi[rows, k], yi[rows, k], xi[rows, k]], 1)
    return depth, hit


def cast_capsules(view, caps, step=0.3):
    """depth of the body's invisible proxies (capsules) per pixel"""
    depth = np.full((64, 64), -np.inf, np.float32)
    gx, gy = np.meshgrid(np.arange(64) + 0.5, np.arange(64) + 0.5)
    pix = np.stack([gx.ravel(), gy.ravel()], 1)
    p0 = view.lift(pix, 0.0)
    base = p0 @ view.toward
    for a, b, ra, rb in caps:
        a, b = np.asarray(a, float), np.asarray(b, float)
        rmax = max(ra, rb)
        lo = np.minimum(a, b) - rmax
        hi = np.maximum(a, b) + rmax
        box = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
        scr = view.screen(box)
        sel = ((pix[:, 0] >= scr[:, 0].min() - 1) & (pix[:, 0] <= scr[:, 0].max() + 1) &
               (pix[:, 1] >= scr[:, 1].min() - 1) & (pix[:, 1] <= scr[:, 1].max() + 1))
        if not sel.any():
            continue
        d_all = box @ view.toward
        ds = np.arange(d_all.max() + 0.5, d_all.min() - 0.5, -step)
        P0, B = p0[sel], base[sel]
        pts = P0[:, None, :] + (ds[None, :] - B[:, None])[..., None] * view.toward
        ab = b - a
        L2 = float(ab @ ab)
        if L2 < 1e-9:
            tt = np.zeros(pts.shape[:2])
        else:
            tt = np.clip(((pts - a) @ ab) / L2, 0, 1)
        close = pts - (a + tt[..., None] * ab)
        dist = np.linalg.norm(close, axis=-1)
        inside = dist <= ra + (rb - ra) * tt
        hitany = inside.any(1)
        first = np.argmax(inside, 1)
        idx = np.nonzero(sel)[0][hitany]
        dd = ds[first[hitany]]
        flat = depth.ravel()
        flat[idx] = np.maximum(flat[idx], dd)
        depth = flat.reshape(64, 64)
    return depth


# ------------------------------------------------------------------ the kit (skill + sprites + body)

class Kit:
    def __init__(self, skill_dir, official=OFFICIAL, pack=PACK, pb2=PB2, body_json=BODY_JSON):
        self.skill_dir = os.path.abspath(skill_dir)
        scripts = os.path.join(self.skill_dir, "scripts")
        if scripts not in sys.path:
            sys.path.insert(0, scripts)
        import articulate  # the skill's module
        self.articulate = articulate
        self.VoxelVolume = articulate.VoxelVolume
        from tibia_sprites import TibiaSprites
        self.sprites = TibiaSprites(official, pb2)
        self.pack = TibiaSprites(pack, pb2)
        self.rig = Rig(body_json)
        self._body = {}
        self.rig.follow_feet(self.body)

    def Volume(self, W, L, H):
        return self.VoxelVolume(W, L, H)

    def icon(self, item):
        from paperdoll_kit import icon
        return icon(self.sprites, item)

    def ramp(self, item, group="all", **kw):
        """a hue-shifted 4-tone ramp (+ ink) from an item's icon: all of its colours ('all', default), its main
        colour group ('main') or its accent ('accent'); `picks` which of the icon's 6 tones become the 4"""
        from paperdoll_kit import palette
        pal = palette(self.sprites, item)
        r = pal[group] if pal.get(group) is not None else pal["main"]
        return shifted_ramp(np.asarray(r, float), **kw)

    def body(self, frame):
        """the bare body (3200) as packed: RGBA, alpha, zones (the Citizen's colour mask: 1 head 2 torso 3 legs 4 feet)"""
        if frame not in self._body:
            pic = np.array(frame_of(self.pack, BODY_LOOK, frame))
            zones = mask_labels(frame_of(self.sprites, CITIZEN, frame, layer=1))
            self._body[frame] = (pic, pic[..., 3] > 0, zones)
        return self._body[frame]

    def before(self, look, frame):
        return np.array(frame_of(self.pack, look, frame, addon=1))


# ------------------------------------------------------------------ a set

FOUR = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], bool)
SHIFTS = ((0, 1), (1, 0), (0, -1), (-1, 0))


def _neighbour(a, dy, dx, fill):
    out = np.full_like(a, fill)
    ys = slice(max(0, dy), 64 + min(0, dy))
    yd = slice(max(0, -dy), 64 + min(0, -dy))
    xs = slice(max(0, dx), 64 + min(0, dx))
    xd = slice(max(0, -dx), 64 + min(0, -dx))
    out[yd, xd] = a[ys, xs]
    return out


class StackSet:
    """the pieces of a set and its layers: looks = {look: slot}"""

    def __init__(self, name, parts, looks, seam_gap=2.5, outline=(0, 0, 0), joined=()):
        """joined: pairs of part names that meet without a line (one plate in two pieces)"""
        self.name, self.parts, self.looks = name, parts, looks
        self.joined = list(joined)
        self.seam_gap = seam_gap
        self.outline = np.array(outline, np.uint8)

    def frame(self, kit, frame):
        """{look: 64x64x4} for one frame"""
        view = VIEWS[frame[0]]
        rig = kit.rig
        for p in self.parts:
            p.prepare(kit)
        depths, hits = [], []
        for p in self.parts:
            R = rig.basis(frame, p.bone)
            M = R.copy()
            if p.length:
                first, second, kind = BONES[p.bone]
                J3 = rig.joints3d(frame)
                s = np.linalg.norm(J3[second] - J3[first]) / p.length
                M[:, 1 if kind == "y" else 2] *= float(np.clip(s, *p.stretch))
            vw = HEAD_VIEWS[frame[0]] if p.view == "head" else view
            J = rig.anchor(frame, p.bone, vw) + R @ p.offset
            d, h = cast(vw, M, J, p.pivot, p.occ)
            depths.append(d)
            hits.append((h, R))
        body_d = cast_capsules(view, rig.proxies(frame))
        body_pic, body_alpha, _ = kit.body(frame)
        out = {}
        for look in self.looks:
            idx = [i for i, p in enumerate(self.parts) if p.look == look]
            # the body's proxies are in the body's view: a layer drawn in the head's view is never hidden by them
            hidden = any(self.parts[i].view == "body" and self.parts[i].behind_body for i in idx)
            occl = body_d if hidden else np.full((64, 64), -np.inf, np.float32)
            stack = np.stack([depths[i] for i in idx] + [occl], 0)
            win = np.argmax(stack, 0)
            best = np.max(stack, 0)
            mine = (win < len(idx)) & np.isfinite(best)
            part_of = np.where(mine, win, -1)
            # what the body or another piece leaves of a piece in a 1 px sliver goes (it would blink): the skill's
            # "thin parts at least 2 px", applied to what is seen
            # (the pixel then shows what is behind it)
            changed = False
            for k in range(len(idx)):
                vis = part_of == k
                if vis.any():
                    sliver = vis & ~ndimage.binary_opening(vis, structure=np.ones((2, 2), bool))
                    if sliver.any():
                        stack[k][sliver] = -np.inf
                        changed = True
            if changed:
                win = np.argmax(stack, 0)
                best = np.max(stack, 0)
                mine = (win < len(idx)) & np.isfinite(best)
                part_of = np.where(mine, win, -1)
            tone = np.zeros((64, 64), np.int16)
            matix = np.zeros((64, 64), np.int16)
            for k, i in enumerate(idx):
                p = self.parts[i]
                sel = part_of == k
                if not sel.any():
                    continue
                h, R = hits[i]
                z, y, x = h[sel, 0], h[sel, 1], h[sel, 2]
                n = p.normals[z, y, x] @ R.T
                lit = (HEAD_VIEWS[frame[0]] if p.view == "head" else view).lit(n)
                band = np.digitize(lit, p.bands).astype(np.int16)
                band = band - (p.cavity[z, y, x] > p.ao).astype(np.int16) + p.off[z, y, x]
                tone[sel] = np.clip(band, -1, 3)
                matix[sel] = p.mat[z, y, x]
            # a dark line on a piece where another piece of the layer ends in front of it, or the body passes in front
            tone = self._despeckle(tone, part_of, mine)
            seam = np.zeros((64, 64), bool)
            deep = np.zeros((64, 64), bool)
            names = [self.parts[i].name for i in idx]
            finite = np.where(np.isfinite(best), best, -1e9)
            for dy, dx in SHIFTS:
                n_part = _neighbour(part_of, dy, dx, -1)
                n_best = _neighbour(finite, dy, dx, -1e9)
                n_body = _neighbour((win == len(idx)) & np.isfinite(best), dy, dx, False)
                n_skin = _neighbour(~mine & body_alpha, dy, dx, False)
                other = mine & (n_part >= 0) & (n_part != part_of) & (n_best > finite)
                if self.joined:
                    pa = np.where(other, part_of, 0)
                    pb = np.where(other, n_part, 0)
                    for a, b in self.joined:
                        if a in names and b in names:
                            ia, ib = names.index(a), names.index(b)
                            other &= ~(((pa == ia) & (pb == ib)) | ((pa == ib) & (pb == ia)))
                seam |= other
                deep |= other & (n_best - finite > self.seam_gap)
                seam |= mine & n_body
                seam |= mine & n_skin & (part_of >= 0)
            tone[seam] = np.minimum(tone[seam], 0)
            tone[deep] = -1
            # specular: a glint on the upper-left edge of each big lit plane, a few pixels, never a gradient
            for k, i in enumerate(idx):
                p = self.parts[i]
                if not p.spec:
                    continue
                lab, n = ndimage.label(mine & (part_of == k) & (tone == 3), FOUR)
                for c in range(1, n + 1):
                    m = lab == c
                    if m.sum() < p.spec[0]:
                        continue
                    edge = m & (~_neighbour(m, -1, 0, False) | ~_neighbour(m, 0, -1, False))
                    ys, xs = np.nonzero(edge)
                    order = np.lexsort((ys, xs + ys))[:p.spec[1]]
                    tone[ys[order], xs[order]] = 4
            # clean: lone pixels go, 1-2 pixel holes are filled with their neighbours' piece
            mine = self._clean(mine)
            rgba = np.zeros((64, 64, 4), np.uint8)
            for k, i in enumerate(idx):
                p = self.parts[i]
                sel = mine & (part_of == k)
                for m in np.unique(matix[sel]):
                    s2 = sel & (matix == m)
                    ramp = p.ramps[int(m)]
                    rgba[s2, :3] = ramp[np.minimum(tone[s2] + 1, len(ramp) - 1)]
            filled = mine & (part_of < 0)
            if filled.any():  # holes filled: the colour of a neighbour
                for dy, dx in SHIFTS:
                    src = _neighbour(rgba, dy, dx, 0)
                    take = filled & (rgba[..., 3] == 0) & (src[..., 3] > 0)
                    rgba[take] = src[take]
            rgba[mine, 3] = 255
            # Tibia's outline: the layer's own edge where it meets the ground
            ground = ~mine & ~body_alpha
            edge = mine & ndimage.binary_dilation(ground, structure=FOUR)
            rgba[edge, :3] = self.outline
            out[look] = rgba
        return out

    @staticmethod
    def _despeckle(tone, part_of, mine):
        """a lone tone pixel (none of its same-piece neighbours shares it, three or more of them agree on
        another) takes their tone: grit at 1x, not form"""
        out = tone.copy()
        neigh_t = [_neighbour(tone, dy, dx, -9) for dy, dx in SHIFTS]
        neigh_p = [_neighbour(part_of, dy, dx, -2) for dy, dx in SHIFTS]
        same = [(np_ == part_of) for np_ in neigh_p]
        equal = sum((s & (nt == tone)).astype(int) for s, nt in zip(same, neigh_t))
        count = sum(s.astype(int) for s in same)
        lone = mine & (part_of >= 0) & (equal == 0) & (count >= 3)
        if lone.any():
            stack = np.stack([np.where(s, nt, 99) for s, nt in zip(same, neigh_t)], 0).astype(float)
            stack[stack == 99] = np.nan
            med = np.nanmedian(np.where(lone[None], stack, np.nan), 0)
            out[lone] = np.round(med[lone]).astype(np.int16)
        return out

    @staticmethod
    def _clean(mask):
        m = mask.copy()
        for _ in range(2):
            n = ndimage.convolve(m.astype(int), np.array([[0, 1, 0], [1, 0, 1], [0, 1, 0]]), mode="constant")
            m &= n > 0
        filled = ndimage.binary_fill_holes(m)
        holes, count = ndimage.label(filled & ~m)
        if count:
            sizes = ndimage.sum(np.ones_like(holes), holes, range(1, count + 1))
            small = np.isin(holes, [i + 1 for i, s in enumerate(sizes) if s <= 2])
            m |= small
        return m

    def render(self, kit, frames=FRAMES):
        out = {look: np.zeros((len(FRAMES), 64, 64, 4), np.uint8) for look in self.looks}
        for f in frames:
            res = self.frame(kit, f)
            for look, a in res.items():
                out[look][FRAME_INDEX[f]] = a
        return out

    # -------------------------------------------------------- the skill's export and check
    def export_rig(self, kit, out_dir, check=True):
        """every piece as the skill's slice strip + rig.json, then the skill's --check --preview"""
        os.makedirs(out_dir, exist_ok=True)
        metas, seen = [], set()
        x_at = y_at = row_l = 0
        maxw = maxl = maxh = 0
        for p in self.parts:
            p.prepare(kit)
            if p.name in seen:
                continue
            seen.add(p.name)
            disp = kit.VoxelVolume(p.vol.W, p.vol.L, p.vol.H)
            disp.occ = p.occ.copy()
            ramp = np.stack([p.ramps[int(m)][3] if int(m) < len(p.ramps) else np.array([200, 200, 200])
                             for m in range(16)])
            rgb = ramp[np.clip(p.mat, 0, 15)].astype(np.float32)
            dark = np.stack([p.ramps[int(m)][1] if int(m) < len(p.ramps) else np.array([90, 90, 90]) for m in range(16)])
            low = p.off < 0
            rgb[low] = dark[np.clip(p.mat, 0, 15)][low]
            disp.rgb = rgb.astype(np.uint8)
            disp.shade_surface()
            # parts laid out in rows of four for the check sheet (an exploded catalogue, not the worn pose)
            if len(metas) and len(metas) % 4 == 0:
                x_at, y_at = 0, y_at + row_l + 3
                row_l = 0
            meta = kit.articulate.export_part(disp, out_dir, p.name, origin=(x_at, y_at, 0), export_normals=True)
            metas.append(meta)
            x_at += p.vol.W + 3
            row_l = max(row_l, p.vol.L)
            maxw, maxl, maxh = max(maxw, x_at), y_at + row_l, max(maxh, p.vol.H)
        rig_path = kit.articulate.write_rig_manifest(out_dir, metas, (maxw, maxl, maxh))
        result = None
        if check:
            script = os.path.join(kit.skill_dir, "scripts", "articulate.py")
            preview = os.path.join(os.path.dirname(out_dir.rstrip("/")), "rig_check.png")
            result = subprocess.run([sys.executable, script, str(rig_path), "--check", "--preview", preview],
                                    capture_output=True, text=True, cwd=os.path.join(kit.skill_dir, "scripts"))
        return rig_path, result


# ------------------------------------------------------------------ pictures and metrics

def compose(kit, frame, layers, looks_order):
    """the body and the given layers drawn as the client draws them (by priority)"""
    body_pic, _, _ = kit.body(frame)
    out = Image.fromarray(body_pic)
    for look in looks_order:
        a = layers.get(look)
        if a is not None:
            out.alpha_composite(Image.fromarray(a))
    return out


def figure_box(images):
    box = None
    for im in images:
        b = im.getbbox()
        if b:
            box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
    return box


def sheet_compare(kit, before, after, order, path, scale=6):
    """before above, after below; on foot then mounted; the four ways standing + two walking phases"""
    poses = [(False, 0), (True, 2), (True, 6)]
    blocks = []
    for mounted in (False, True):
        frames = [(w, mv, ph, mounted) for (mv, ph) in poses for w in (2, 1, 0, 3)]
        pics = {"before": [], "after": []}
        for f in frames:
            i = FRAME_INDEX[f]
            pics["before"].append(compose(kit, f, {k: v[i] for k, v in before.items()}, order))
            pics["after"].append(compose(kit, f, {k: v[i] for k, v in after.items()}, order))
        box = figure_box(pics["before"] + pics["after"])
        box = (box[0] - 3, box[1] - 3, box[2] + 3, box[3] + 3)  # a grass margin: nothing touches the cell edge
        blocks.append((frames, pics, box))
    cw = max(b[2][2] - b[2][0] for b in blocks) * scale
    out_rows = []
    for frames, pics, box in blocks:
        ch = (box[3] - box[1]) * scale
        for key in ("before", "after"):
            row = Image.new("RGBA", (len(frames) * (cw + 6) + 70, ch + 6), GRASS)
            d = ImageDraw.Draw(row)
            d.text((4, 4), key + (" mounted" if frames[0][3] else ""), fill=(255, 255, 255, 255))
            for j, im in enumerate(pics[key]):
                c = im.crop(box).resize(((box[2] - box[0]) * scale, ch), Image.NEAREST)
                row.alpha_composite(c, (70 + j * (cw + 6), 3))
            out_rows.append(row)
    W = max(r.width for r in out_rows)
    H = sum(r.height for r in out_rows) + 8 * len(out_rows)
    sheet = Image.new("RGBA", (W, H), (40, 60, 40, 255))
    y = 0
    for k, r in enumerate(out_rows):
        sheet.alpha_composite(r, (0, y))
        y += r.height + (16 if k % 2 else 2)
    sheet.save(path)
    return path


def sheet_single(kit, after, order, names, path, scale=5):
    """each item alone on the bare body, the four ways standing"""
    frames = [(w, False, 0, False) for w in (2, 1, 0, 3)]
    rows = []
    for look in order:
        pics = [compose(kit, f, {look: after[look][FRAME_INDEX[f]]}, [look]) for f in frames]
        rows.append((look, pics))
    box = figure_box([p for _, ps in rows for p in ps])
    box = (box[0] - 3, box[1] - 3, box[2] + 3, box[3] + 3)  # a grass margin: nothing touches the cell edge
    cw, ch = (box[2] - box[0]) * scale, (box[3] - box[1]) * scale
    sheet = Image.new("RGBA", (110 + 4 * (cw + 6), len(rows) * (ch + 6)), GRASS)
    d = ImageDraw.Draw(sheet)
    for r, (look, pics) in enumerate(rows):
        d.text((4, r * (ch + 6) + 6), "%s\n%d" % (names.get(look, ""), look), fill=(255, 255, 255, 255))
        for j, im in enumerate(pics):
            sheet.alpha_composite(im.crop(box).resize((cw, ch), Image.NEAREST), (110 + j * (cw + 6), r * (ch + 6) + 3))
    sheet.save(path)
    return path


def walk_gif(kit, layers, order, path, scale=4, mounted=False):
    frames_out = []
    all_pics = []
    for ph in range(8):
        pics = [compose(kit, (w, True, ph, mounted), {k: v[FRAME_INDEX[(w, True, ph, mounted)]] for k, v in layers.items()}, order)
                for w in (2, 1, 0, 3)]
        all_pics.append(pics)
    box = figure_box([p for ps in all_pics for p in ps])
    box = (box[0] - 3, box[1] - 3, box[2] + 3, box[3] + 3)
    cw, ch = (box[2] - box[0]) * scale, (box[3] - box[1]) * scale
    for pics in all_pics:
        canvas = Image.new("RGBA", (4 * cw, ch), GRASS)
        for j, im in enumerate(pics):
            canvas.alpha_composite(im.crop(box).resize((cw, ch), Image.NEAREST), (j * cw, 0))
        frames_out.append(canvas.convert("RGB"))
    frames_out[0].save(path, save_all=True, append_images=frames_out[1:], duration=120, loop=0)
    return path


class _CheckBody:
    """what paperdoll_check.frame_metrics needs of a body: .base(frame) -> alpha, zones"""

    def __init__(self, kit):
        self.kit = kit

    def base(self, frame):
        _, alpha, zones = self.kit.body(frame)
        return {"alpha": alpha, "zones": zones}


def layer_metrics(kit, stack, slot):
    """paperdoll_check's metrics of one layer's 72 frames (the same computations as its check())"""
    import paperdoll_check as pc
    pc._body_cache.clear()
    body = _CheckBody(kit)
    per = {f: pc.frame_metrics(stack[FRAME_INDEX[f]], body, f, slot) for f in FRAMES}
    m = {"specks": max(v["specks"] for v in per.values()), "pinholes": max(v["pinholes"] for v in per.values()),
         "spill": max(v["spill"] for v in per.values()), "colours": max(v["colours"] for v in per.values()),
         "outline": max((v["breaks"] / v["border"]) if v["border"] >= 6 else 0.0 for v in per.values()),
         "noise": float(np.mean([v["noise"] for v in per.values() if v["count"]]))}
    flick, wand = 0.0, 0.0
    for mounted in (False, True):
        for way in range(4):
            seq = [(way, True, p, mounted) for p in range(8)]
            counts = [per[f]["count"] for f in seq]
            mean = max(1.0, float(np.mean(counts)))
            for a, b in zip(seq, seq[1:] + seq[:1]):
                bj = abs(pc.body_frame(body, b)[2] - pc.body_frame(body, a)[2])
                j = abs(per[b]["count"] - per[a]["count"])
                flick = max(flick, max(0.0, j - bj) / mean if mean >= 10 else 0.0)
                if per[a]["centre"] is not None and per[b]["centre"] is not None:
                    moved = np.linalg.norm(per[b]["centre"] - per[a]["centre"])
                    bm = np.linalg.norm(pc.body_frame(body, b)[3] - pc.body_frame(body, a)[3])
                    wand = max(wand, max(0.0, moved - bm - 0.5))
    m["flicker"], m["wander"] = flick, wand
    standing = [per[(w, False, 0, False)]["count"] for w in range(4)]
    m["empty"] = min(standing) / max(1, max(standing))
    m["pixels"] = int(np.mean([v["count"] for v in per.values()]))
    return m


def real_size(kit, after, order, path, before=None, reference=(131, (79, 79, 79, 79)), scale_list=(1, 2, 4)):
    """on grass tiles, standing south and east: the stacked figure, today's figure (before) and an official
    outfit (default: the Knight 131, coloured yellow); one row per scale (1x, 2x, 4x)"""
    from outfit_parts import colourize
    tile = Image.new("RGBA", (64, 64), GRASS)
    look, colours = reference
    pics, labels = [], []
    for w in (2, 1):
        f = (w, False, 0, False)
        i = FRAME_INDEX[f]
        pics.append(compose(kit, f, {k: v[i] for k, v in after.items()}, order))
        labels.append("stacked")
        if before is not None:
            pics.append(compose(kit, f, {k: v[i] for k, v in before.items()}, order))
            labels.append("today")
        ref = frame_of(kit.sprites, look, f)
        mask = frame_of(kit.sprites, look, f, layer=1)
        try:
            ref = colourize(ref, mask, colours)
        except Exception:
            pass
        pics.append(ref)
        labels.append("reference")
    gap = 8
    W = max(len(pics) * (64 * s + gap) for s in scale_list) + gap
    H = sum(64 * s + 18 for s in scale_list) + gap
    out = Image.new("RGBA", (W, H), (30, 40, 30, 255))
    d = ImageDraw.Draw(out)
    y = gap
    for s in scale_list:
        x = gap
        for p, lab in zip(pics, labels):
            t = tile.copy()
            t.alpha_composite(p.convert("RGBA"))
            out.alpha_composite(t.resize((64 * s, 64 * s), Image.NEAREST), (x, y + 12))
            d.text((x, y), "%s %dx" % (lab, s), fill=(255, 255, 255, 255))
            x += 64 * s + gap
        y += 64 * s + 18
    out.save(path)
    return path


def sheet_zoom(kit, before, after, order, path, scale=12):
    """the four ways standing at 12x, today's above, the stacked below, to judge plate detail"""
    frames = [(w, False, 0, False) for w in (2, 1, 0, 3)]
    rows = []
    for key, data in (("today", before), ("stacked", after)):
        rows.append((key, [compose(kit, f, {k: v[FRAME_INDEX[f]] for k, v in data.items()}, order) for f in frames]))
    box = figure_box([p for _, ps in rows for p in ps])
    box = (box[0] - 2, box[1] - 2, box[2] + 2, box[3] + 2)
    cw, ch = (box[2] - box[0]) * scale, (box[3] - box[1]) * scale
    sheet = Image.new("RGBA", (4 * (cw + 8) + 8, len(rows) * (ch + 22) + 8), (30, 40, 30, 255))
    d = ImageDraw.Draw(sheet)
    for r, (key, pics) in enumerate(rows):
        y = 8 + r * (ch + 22)
        d.text((8, y), key, fill=(255, 255, 255, 255))
        for j, im in enumerate(pics):
            cell = Image.new("RGBA", (box[2] - box[0], box[3] - box[1]), GRASS)
            cell.alpha_composite(im.crop(box))
            sheet.alpha_composite(cell.resize((cw, ch), Image.NEAREST), (8 + j * (cw + 8), y + 14))
    sheet.save(path)
    return path


# ------------------------------------------------------------------ main

def run(skill, set_module, out_dir, frames_only=False, previous=None):
    kit = Kit(skill)
    mod = importlib.import_module(set_module)
    st = mod.build(kit)
    os.makedirs(out_dir, exist_ok=True)
    rig_path, res = st.export_rig(kit, os.path.join(out_dir, "rig"))
    if res is not None:
        with open(os.path.join(out_dir, "rig_check.txt"), "w") as fh:
            fh.write(res.stdout + res.stderr)
        print(res.stdout[-3000:], res.stderr[-2000:])
    after = st.render(kit)
    looks = list(st.looks)
    order = sorted(looks, key=lambda l: SLOT_PRIORITY[st.looks[l]])
    before = {l: np.stack([kit.before(l, f) for f in FRAMES]) for l in looks}
    np.savez_compressed(os.path.join(out_dir, "frames.npz"), **{str(l): after[l] for l in looks},
                        frames=np.array([[f[0], int(f[1]), f[2], int(f[3])] for f in FRAMES]))
    sheet_compare(kit, before, after, order, os.path.join(out_dir, "compare.png"))
    names = getattr(mod, "NAMES", {})
    sheet_single(kit, after, order, names, os.path.join(out_dir, "single.png"))
    walk_gif(kit, before, order, os.path.join(out_dir, "walk_before.gif"))
    walk_gif(kit, after, order, os.path.join(out_dir, "walk_after.gif"))
    real_size(kit, after, order, os.path.join(out_dir, "real.png"), before=before)
    sheet_zoom(kit, before, after, order, os.path.join(out_dir, "zoom.png"))
    if frames_only:
        return
    lines = ["metric per layer (paperdoll_check computations; thresholds %s)" % json.dumps(__import__("paperdoll_check").THRESHOLDS)]
    keys = ["flicker", "wander", "specks", "pinholes", "outline", "spill", "noise", "colours", "empty", "pixels"]
    lines.append("%-8s %-14s %-7s " % ("look", "name", "when") + " ".join("%8s" % k for k in keys))
    passes = [("before", before)]
    if previous:  # an earlier run's frames.npz, for before / previous / after
        prev = np.load(previous)
        passes.append(("previous", {l: prev[str(l)] for l in looks if str(l) in prev.files}))
    passes.append(("after", after))
    for l in order:
        for when, data in passes:
            if l not in data:
                continue
            m = layer_metrics(kit, data[l], st.looks[l])
            lines.append("%-8d %-14s %-7s " % (l, names.get(l, "")[:14], when) + " ".join("%8.3f" % m[k] if isinstance(m[k], float) else "%8d" % m[k] for k in keys))
    open(os.path.join(out_dir, "metrics.txt"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--skill", required=True, help="the sprite-stacking skill's folder")
    ap.add_argument("--set", default="paperdoll_stack_golden", help="module with build(kit) -> StackSet")
    ap.add_argument("--out", required=True)
    ap.add_argument("--no-metrics", action="store_true")
    ap.add_argument("--previous", help="an earlier run's frames.npz: its metrics are listed between before and after")
    a = ap.parse_args()
    run(a.skill, a.set, a.out, a.no_metrics, a.previous)


if __name__ == "__main__":
    main()
