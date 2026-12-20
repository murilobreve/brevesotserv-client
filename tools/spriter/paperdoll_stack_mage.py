# The mage set (magician hat 3573, blue robe 3567, blue legs 645, pair of soft boots 3549) as sprite-stacked pieces
# for paperdoll_stack; layers 3242 (head), 3367 (body), 3498 (legs), 3568 (feet).
#
#   python paperdoll_stack.py --skill <sprite-stacking skill dir> --set paperdoll_stack_mage --out <dir>
#
# Cloth, not plate. Each piece is sculpted once with the skill's VoxelVolume (x the body's left, y forward, z up;
# one voxel = one screen pixel) and kept TIGHT to the body; the item's features are authored on the voxels with
# mat() (a material and a tone offset): the hat's band and brim edge, the robe's front trim, collar, waist cord and
# dark hem, fold lines one tone down, lit ridges one tone up, the trousers' seams, the boots' sole, toe and cuff.
#
# The robe's skirt is two halves that hang from the pelvis and swing half as far as their thigh (two bones
# blended, see _skirt_bones), so the hem sways with the stride instead of staying a rigid bell, and the front
# trim parts between the legs as a robe opens.
import sys

import numpy as np

import paperdoll_stack as ps
from paperdoll_stack import Part, StackSet, fixed_ramp, mat

HAT, ROBE, LEGS, BOOTS = 3242, 3367, 3498, 3568
ITEMS = {HAT: 3573, ROBE: 3567, LEGS: 645, BOOTS: 3549}
NAMES = {HAT: "magician hat", ROBE: "blue robe", LEGS: "blue legs", BOOTS: "soft boots"}
LOOKS = {HAT: "head", ROBE: "body", LEGS: "legs", BOOTS: "feet"}

# ramps: ink, darkest .. lightest, specular (the icons' own colours, hue-shifted: cool shadows, warmer lights)
# the hat's dusk indigo (icon 1b276e .. 44559e) and its pale band
HAT_RAMP = fixed_ramp(0x0a0c2c, 0x1a2262, 0x2b3988, 0x3f52a8, 0x5e74c6, 0x9aaae4)
BAND_RAMP = fixed_ramp(0x1c2458, 0x4a5a9c, 0x7d90cc, 0xaab8e6, 0xd4dcf6, 0xf0f4ff)
# the robe's bright sea blue (icon 00337a .. 90dbff), its ice trim, and a dark inside (collar, sash)
ROBE_RAMP = fixed_ramp(0x03112e, 0x082c66, 0x0f4b9c, 0x1f72cc, 0x45a2e8, 0x9adcff)
TRIM_RAMP = fixed_ramp(0x0a2a52, 0x3a7ab8, 0x72b6e6, 0xa8e0fa, 0xd6f6ff, 0xf4ffff)
DARK_RAMP = fixed_ramp(0x02060f, 0x061428, 0x0b2040, 0x122d55, 0x1a3b68)
# the trousers' navy (icon 081b58 .. 334ca1, 7489cd)
LEGS_RAMP = fixed_ramp(0x02071a, 0x0a1a52, 0x16307c, 0x274596, 0x4060b2, 0x7489cd)
# the soft boots' violet (icon 24095d .. 8b70c4) and the sole
BOOT_RAMP = fixed_ramp(0x0f0031, 0x2a0e60, 0x4a2e84, 0x6c51a5, 0x8f74c6, 0xc2aef0)
SOLE_RAMP = fixed_ramp(0x07001a, 0x12062a, 0x1e0e3c, 0x2a184e, 0x382460)
CUFF_RAMP = fixed_ramp(0x1a0846, 0x5a3e96, 0x8a70c2, 0xb29ae0, 0xd6c8f6)

# a tan cord round the waist (today's robe has one; a dark blue sash was lost in the robe's own shadows)
CORD_RAMP = fixed_ramp(0x241006, 0x5a3818, 0x8a6030, 0xb68a4e, 0xdcbe86)

ROBE_M, TRIM_M, DARK_M, CORD_M = 0, 1, 2, 3


def mirrored(kit, vol):
    """the same piece for the other side (x flipped)"""
    out = kit.Volume(vol.W, vol.L, vol.H)
    out.occ = vol.occ[:, :, ::-1].copy()
    out.rgb = vol.rgb[:, :, ::-1].copy()
    out.emi = vol.emi[:, :, ::-1].copy()
    out.mat = vol.mat[:, :, ::-1].copy()
    return out


def stacked(vol, cx, cy, z0, z1, profile, col, r=1.5):
    """a solid built slice by slice (sprite stacking proper): profile(u) -> (half width, half depth[, dx, dy])
    for u from 0 (z0) to 1 (z1); dx, dy move the slice's centre (a bent cone)"""
    for z in range(z0, z1 + 1):
        u = (z - z0) / max(1, z1 - z0)
        res = profile(u)
        hw, hd = res[0], res[1]
        dx, dy = (res[2], res[3]) if len(res) > 2 else (0.0, 0.0)
        if hw <= 0 or hd <= 0:
            continue
        vol.rrect_prism(cx + dx - hw, cx + dx + hw, cy + dy - hd, cy + dy + hd, z, z, min(r, hw, hd), col)


def paint(vol, sel, col):
    """recolour the occupied voxels where sel (a boolean [z, y, x] array) holds"""
    m = vol.occ & sel
    vol.rgb[m] = col


def grid(vol):
    return np.mgrid[0:vol.H, 0:vol.L, 0:vol.W]


# ------------------------------------------------------------------ hat
HAT_LEAN = 3.5  # voxels the tip leans to the screen's left (Tibia's hats lean with the figure's up-left)


def hat(kit, way):
    """the icon's magician hat: a 2-voxel brim disc wider than the head (its top one tone down, its outer edge
    a lit rim, its underside darker), a dark line and the pale band round the cone's foot, and the cone stacked
    slice by slice from the band to a point. The head is drawn facing the screen in every way, so the cone
    leans toward the screen's left as today's hat and the official ones do: one volume per way, the lean along
    that way's screen x (ps.head_projection)"""
    W = L = 19
    H = 16
    v = kit.Volume(W, L, H)
    cx = cy = 9.0
    v.cyl_z(cx, cy, 7.2, 0, 1, mat(0))  # the brim
    az = np.radians(ps.HEAD_AZIMUTH[way])
    sx = np.array([np.cos(az), -np.sin(az)])  # the screen's x in the body's (left, forward)
    lean = lambda u: -HAT_LEAN * u ** 1.5 * sx

    def cone(u):
        r = 4.6 * (1 - u) ** 0.95 + 0.6
        d = lean(u)
        return r, r, d[0], d[1]
    stacked(v, cx, cy, 2, H - 1, cone, mat(0), r=4.0)
    z, y, x = grid(v)
    rad = np.sqrt((x - cx) ** 2 + (y - cy) ** 2)
    paint(v, (z == 0), mat(0, -1))  # the underside
    paint(v, (z == 1) & (rad < 6.0), mat(0, -1))  # the brim's top, in the cone's shade
    paint(v, (z == 2), mat(0, -2))  # the dark line where the cone meets the brim
    paint(v, (z == 3), mat(1))  # the band
    paint(v, (z == 4), mat(0, -1))  # the shadow over the band
    # a fold half way up on the side away from the lean
    mid = lean(0.55)
    away = (x - cx - mid[0]) * sx[0] + (y - cy - mid[1]) * sx[1] > 0.5
    paint(v, (z == 9) & away, mat(0, -1))
    # the head's centre sits 3.5 voxels under the brim: the brim crosses the brow, the face shows under it
    return Part("hat", v, HAT, "head", (cx, cy, -3.5), [HAT_RAMP, BAND_RAMP])


# ------------------------------------------------------------------ robe
def robe_torso(kit):
    """the robe's body from the waist to a standing collar: close over the chest, the ice trim down the front
    from the collar to the sash, a dark sash at the waist, fold lines under the arms"""
    v = kit.Volume(13, 10, 14)
    cx, cy = 6, 4.5

    def prof(u):
        chest = 4.3 + 0.7 * np.sin(np.clip(u, 0, 1) * np.pi * 0.85)
        depth = 3.1 + 0.6 * np.sin(np.clip(u, 0, 1) * np.pi * 0.8)
        if u > 0.9:
            chest -= 1.0
            depth -= 0.4
        return chest, depth
    stacked(v, cx, cy, 0, 11, prof, mat(ROBE_M), r=2.4)
    # the standing collar: a ring round the neck, open in front
    v.cyl_z(cx, cy - 0.5, 3.0, 12, 13, mat(TRIM_M), r_in=1.6)
    v.bevel_edges(1)
    z, y, x = grid(v)
    ax = np.abs(x - cx)
    front = y >= cy + 1.5
    paint(v, (z >= 12) & (y >= cy + 1), mat(DARK_M))  # the collar's open front (the dark inside of the icon)
    paint(v, (z >= 12) & (y < cy + 1), mat(TRIM_M, -1))
    paint(v, front & (ax <= 0.5 + 0.01) & (z >= 5) & (z <= 11), mat(TRIM_M))  # the trim down the front
    paint(v, (z >= 3) & (z <= 4), mat(CORD_M))  # the cord
    paint(v, front & (ax <= 1.01) & (z >= 3) & (z <= 4), mat(CORD_M, 1))  # its knot
    paint(v, (ax >= 3.5) & (z >= 5) & (z <= 8) & (np.abs(y - cy) <= 1) & ~front, mat(ROBE_M, -1))  # under the arms
    paint(v, ~front & (y <= cy - 2.5) & (ax <= 0.5 + 0.01) & (z >= 4) & (z <= 11), mat(ROBE_M, -1))  # back seam
    return Part("robe", v, ROBE, "torso", (cx, cy, 11), None)


def shoulders(kit, side):
    """a soft shoulder cap where the sleeve starts (rides the torso, as the golden pauldrons)"""
    v = kit.Volume(7, 7, 6)
    v.ellipsoid(3, 3, 3, 2.6, 2.8, 2.3, mat(ROBE_M))
    z, y, x = grid(v)
    paint(v, z >= 5, mat(ROBE_M, 1))
    if side == "r":
        return Part("shoulder_r", mirrored(kit, v), ROBE, "torso", (3, 3, 3), None, offset=(-4.0, 0, -1.4))
    return Part("shoulder_l", v, ROBE, "torso", (3, 3, 3), None, offset=(4.0, 0, -1.4))


def sleeves(kit, side):
    """sleeves as tapered limbs, the lower one flaring to a bell with an ice cuff"""
    up = kit.Volume(7, 7, 9)
    up.tapered_limb((3, 3, 7.0), (3, 3, 1.0), 2.0, 2.0, mat(ROBE_M))
    z, y, x = grid(up)
    paint(up, (z == 3) & (y >= 3), mat(ROBE_M, -1))  # a fold in the crook
    fore = kit.Volume(8, 8, 9)
    fore.tapered_limb((3.5, 3.5, 6.5), (3.5, 3.5, 1.0), 1.9, 2.6, mat(ROBE_M))
    z, y, x = grid(fore)
    paint(fore, (z <= 1), mat(TRIM_M, -1))  # the cuff
    paint(fore, (z == 2), mat(ROBE_M, -1))
    return [Part("sleeve_up_" + side, up, ROBE, side + "_upper_arm", (3, 3, 7.0), None, length=6.0),
            Part("sleeve_lo_" + side, fore, ROBE, side + "_forearm", (3.5, 3.5, 6.5), None, length=4.8)]


SKIRT_TOP = 0      # voxels above the pelvis
SKIRT_DROP = 11    # voxels below the pelvis to the hem


def skirt_half(kit, side):
    """one half of the skirt, hanging from the pelvis: an elliptic frustum about the body's centre line cut at the
    middle (x >= centre for the left half), widening to the hem; a dark hem band with a lit edge over it, the ice
    trim on its front inner edge (the robe's opening), fold lines one tone down"""
    H = SKIRT_TOP + SKIRT_DROP + 1
    W, L = 9, 12
    v = kit.Volume(W, L, H)
    c, cy = 0.5, 5.5  # the body's centre line (x = 0.5: the half's inner edge overlaps the other half by a voxel)
    z, y, x = grid(v)
    u = 1 - z / (H - 1)  # 0 at the waist .. 1 at the hem
    rx = 4.6 + 1.6 * u
    ry = 3.4 + 1.3 * u
    inside = ((x - c) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0
    v.occ |= inside
    v.rgb[inside] = mat(ROBE_M)
    v.bevel_edges(1)
    z, y, x = grid(v)
    front = y >= cy + 1.5
    paint(v, z <= 2, mat(DARK_M, 2))  # the hem band (its lowest row becomes the outline on the ground)
    paint(v, z == 3, mat(ROBE_M, 1))  # its lit edge
    paint(v, front & (x < c) & (z >= 3), mat(TRIM_M))  # the front trim (the opening)
    sx = np.round(c + 3.0)
    paint(v, (np.abs(x - sx) < 0.5) & front & (z >= 3) & (z <= H - 5), mat(ROBE_M, -1))  # a front fold
    paint(v, (y <= cy - 2) & (np.abs(x - (c + 2.5)) < 0.5) & (z >= 3) & (z <= H - 5), mat(ROBE_M, -1))  # back fold
    piv = (c, cy, H - 1 - SKIRT_TOP)
    if side == "r":
        v = mirrored(kit, v)
        piv = (W - 1 - c, cy, H - 1 - SKIRT_TOP)
    return Part("skirt_" + side, v, ROBE, side + "_skirt", piv, None)


SWAY = 0.5  # how far the skirt halves follow their thigh (0 rigid with the hips, 1 the thigh's swing)


def _skirt_bones(rig):
    """two bones the pipeline lacks: a skirt half anchored at the pelvis whose axis is half way between the hips'
    up and its thigh. Added to this process's BONES and wrapped round this kit's Rig (paperdoll_stack itself is
    not changed)"""
    # the rig's own module: run as a script, paperdoll_stack is __main__, a second copy from this import
    for mod in {ps, sys.modules[type(rig).__module__]}:
        for s in "lr":
            mod.BONES[s + "_skirt"] = ("pelvis", s + "_knee", "z")
    raw = rig.raw_basis

    def raw_basis(frame, bone):
        if not bone.endswith("_skirt"):
            return raw(frame, bone)
        s = bone[0]
        J = rig.joints3d(frame)
        thigh = ps._unit(J[s + "_hip"] - J[s + "_knee"])
        up = rig.basis(frame, "hips")[:, 2]
        return ps.bone_basis(ps._unit(SWAY * thigh + (1 - SWAY) * up), "z")
    rig.raw_basis = raw_basis


# ------------------------------------------------------------------ legs
def trousers(kit, side):
    """slim cloth legs: thigh and shin as tapered limbs, a fold behind the knee, a lit crease down the front,
    a dark seam down the outer side; the cuff tucked in the boot"""
    th = kit.Volume(8, 8, 10)
    th.tapered_limb((3.5, 3.5, 8.0), (3.5, 3.5, 1.0), 2.4, 2.1, mat(0))
    z, y, x = grid(th)
    paint(th, (y >= 5.5) & (np.abs(x - 3.5) <= 0.5) & (z >= 2), mat(0, 1))  # the front crease
    paint(th, (x >= 5.5) & (np.abs(y - 3.5) <= 0.5), mat(0, -1))  # the outer seam
    paint(th, (z <= 1), mat(0, -1))  # the knee fold
    sh = kit.Volume(8, 8, 9)
    sh.tapered_limb((3.5, 3.5, 7.0), (3.5, 3.5, 0.5), 2.1, 1.9, mat(0))
    z, y, x = grid(sh)
    paint(sh, (y >= 5.0) & (np.abs(x - 3.5) <= 0.5) & (z >= 1) & (z <= 5), mat(0, 1))
    paint(sh, (x >= 5.0) & (np.abs(y - 3.5) <= 0.5), mat(0, -1))
    paint(sh, (z >= 7) & (y <= 2.5), mat(0, -1))  # the fold behind the knee
    if side == "r":
        th, sh = mirrored(kit, th), mirrored(kit, sh)
        pt, pl = (th.W - 1 - 3.5, 3.5, 8.0), (sh.W - 1 - 3.5, 3.5, 7.0)
    else:
        pt, pl = (3.5, 3.5, 8.0), (3.5, 3.5, 7.0)
    return [Part("thigh_" + side, th, LEGS, side + "_thigh", pt, None, length=6.2),
            Part("shin_" + side, sh, LEGS, side + "_shin", pl, None, length=5.0)]


def seat(kit):
    """the trousers' seat over the hips (covers the body's short pants), a waistband a tone up with a dark line
    under it"""
    v = kit.Volume(12, 9, 7)
    stacked(v, 5.5, 4, 0, 5, lambda u: (4.0 + 0.6 * u, 3.0 + 0.3 * u), mat(0), r=2.0)
    z, y, x = grid(v)
    paint(v, z == 5, mat(0, 1))
    paint(v, z == 4, mat(0, -1))
    paint(v, (z <= 3) & (np.abs(x - 5.5) <= 0.5) & (y >= 5), mat(0, -1))  # the fly seam
    return Part("seat", v, LEGS, "hips", (5.5, 4, 5), None)


# ------------------------------------------------------------------ boots
def boot(kit, side):
    """the icon's soft boot: a dark sole, a rounded toe a tone up, a soft shaft and a folded-down cuff (wider,
    lit, a dark line under it)"""
    v = kit.Volume(9, 11, 9)
    cx = 4.0
    v.rrect_prism(cx - 2.1, cx + 2.1, 0.5, 6.5, 0, 2.5, 1.6, mat(0), taper_top=0.5)
    v.ellipsoid(cx, 6.6, 1.8, 2.1, 2.2, 1.6, mat(0, 1))  # the rounded toe
    v.cyl_z(cx, 2.4, 1.9, 1, 5, mat(0))  # the shaft
    v.cyl_z(cx, 2.4, 2.4, 6, 6, mat(2))  # the folded cuff, its light inside turned out: one row
    z, y, x = grid(v)
    paint(v, (z == 5), mat(0, -2))  # the shadow under the cuff
    # the sole: two rows (the lowest becomes the outline where it meets the ground)
    paint(v, (z <= 1), mat(1, 1))
    paint(v, (np.abs(y - 4.6) < 0.5) & (z >= 2) & (z <= 3), mat(0, -1))  # where the toe meets the foot
    return [Part("boot_" + side, v, BOOTS, side + "_foot", (cx, 2.4, 1.0), [BOOT_RAMP, SOLE_RAMP, CUFF_RAMP],
                 behind_body=False)]


class WaySet(StackSet):
    """a StackSet whose pieces may differ per way (the pipeline draws one volume in all four): `per_way` maps a
    piece's name to its four variants; each frame draws with its way's"""

    def __init__(self, name, parts, looks, per_way, **kw):
        super().__init__(name, parts, looks, **kw)
        self.per_way = per_way
        self._base = list(parts)

    def frame(self, kit, frame):
        self.parts = [self.per_way[p.name][frame[0]] if p.name in self.per_way else p for p in self._base]
        try:
            return super().frame(kit, frame)
        finally:
            self.parts = list(self._base)


def build(kit):
    _skirt_bones(kit.rig)
    robe = [robe_torso(kit), skirt_half(kit, "l"), skirt_half(kit, "r")]
    for s in "lr":
        robe += [shoulders(kit, s)] + sleeves(kit, s)
    for p in robe:
        p.ramps = [ROBE_RAMP, TRIM_RAMP, DARK_RAMP, CORD_RAMP]
        p.spec = None  # cloth: no glints (they read as plate)
    legs = [seat(kit)]
    for s in "lr":
        legs += trousers(kit, s)
    for p in legs:
        p.ramps = [LEGS_RAMP]
        p.spec = None
    hats = {w: hat(kit, w) for w in range(4)}
    parts = [hats[2]] + robe + legs + boot(kit, "l") + boot(kit, "r")  # the south hat in the rig export
    joined = [("skirt_l", "skirt_r"), ("robe", "skirt_l"), ("robe", "skirt_r"),
              ("robe", "shoulder_l"), ("robe", "shoulder_r"),
              ("seat", "thigh_l"), ("seat", "thigh_r"), ("thigh_l", "shin_l"), ("thigh_r", "shin_r")]
    return WaySet("mage", parts, LOOKS, {"hat": hats}, joined=joined)
