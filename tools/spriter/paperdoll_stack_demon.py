# The demon set (demon helmet 3229, demon armor 3355, demon legs 3509, steel boots 3573) as sprite-stacked
# pieces for paperdoll_stack.
#
#   python paperdoll_stack.py --skill <sprite-stacking skill dir> --set paperdoll_stack_demon --out <dir>
#
# Built as paperdoll_stack_golden.py: each piece sculpted once with the skill's VoxelVolume (x the body's left,
# y forward, z up; one voxel = one screen pixel), its features painted ON the voxels with mat(material, tone
# offset) so every way shows the side that faces it. Following the icons (items 3387, 3388, 3389, 3554):
#   helmet  dark red plate, tight to the head; the gold-rimmed Y face opening (eye slits wrapping round the sides,
#           nose guard, mouth slot), a gold brow band all round, a raised ridge from the brow over the top to the
#           nape (gold at the back), a gold lower rim, two horns (offset cylinders, 2-3 voxels thick) curving
#           out and up from the temples, so the back and the profiles show them too
#   armor   red cuirass with the icon's gold V collar, a raised centre ridge, pectoral and lame lines a tone
#           down; spiked pauldrons (a shell and two flat spikes 2 voxels thick, gold rim line); red arm plates
#   legs    red cuisses and greaves with flat black-red spikes on the outer side, a raised knee cop, the icon's
#           gold band at the ankle
#   boots   grey steel: a dark sole a voxel wider than the foot, a lighter toe cap, a shaft, a cuff a tone up
#           with a dark line under it, one bright glint on the toe
import numpy as np

from paperdoll_stack import Part, StackSet, fixed_ramp, mat
from paperdoll_stack_golden import grid, mirrored, paint, stacked

HELMET, ARMOR, LEGS, BOOTS = 3229, 3355, 3509, 3573
ITEMS = {HELMET: 3387, ARMOR: 3388, LEGS: 3389, BOOTS: 3554}
NAMES = {HELMET: "demon helmet", ARMOR: "demon armor", LEGS: "demon legs", BOOTS: "steel boots"}
LOOKS = {HELMET: "head", ARMOR: "body", LEGS: "legs", BOOTS: "feet"}

RED, GOLD, VOID, STEEL, SPIKE, HORN = 0, 1, 2, 3, 4, 5
# ink, 4 tones dark -> light, specular. A deeper red than the icon's (its brightest reds read as noise at 1x
# beside the official outfits), cool toward violet in the shadow, warm toward orange in the light
RED_RAMP = fixed_ramp(0x16020a, 0x420814, 0x740c18, 0xa8141c, 0xd63a26, 0xff8c66)
GOLD_RAMP = fixed_ramp(0x2a1203, 0x6e3c0a, 0xb47a12, 0xe2aa2a, 0xf8d84c, 0xfff6b0)
VOID_RAMP = fixed_ramp(0x0a0206, 0x16040a, 0x22060e, 0x2e0a12, 0x3a0e16)
STEEL_RAMP = fixed_ramp(0x0c1014, 0x262e2e, 0x48524e, 0x76807a, 0xa6aea4, 0xeef4ea)
# the spikes: the icon's near-black reds
SPIKE_RAMP = fixed_ramp(0x0a0206, 0x240610, 0x420a14, 0x6a1018, 0x96241e)
# the horns: bone, as the worn demon helmet has always drawn them (the icon's are red; red on red did not read)
HORN_RAMP = fixed_ramp(0x2a160a, 0x6a4a2c, 0xa8885a, 0xd8c08e, 0xf4e6c2, 0xfffaea)
RAMPS = [RED_RAMP, GOLD_RAMP, VOID_RAMP, STEEL_RAMP, SPIKE_RAMP, HORN_RAMP]


def polyline(vol, pts, r0, r1, col):
    """a curved horn or spike: offset capsules along pts, radius going from r0 to r1"""
    n = len(pts) - 1
    for i in range(n):
        ra = r0 + (r1 - r0) * i / n
        rb = r0 + (r1 - r0) * (i + 1) / n
        vol.tapered_limb(pts[i], pts[i + 1], ra, rb, col)


def fin(vol, x0, z0, pts_xz, y0, y1, col):
    """a flat plate in the x-z plane (the plane every way sees face on), y0..y1 thick: the polygon pts_xz"""
    z, y, x = grid(vol)
    poly = np.array(pts_xz, float) + [x0, z0]
    px, pz = x.astype(float), z.astype(float)
    inside = np.zeros(x.shape, bool)
    for (ax_, az_), (bx_, bz_) in zip(poly, np.roll(poly, -1, 0)):  # even-odd rule
        cross = (az_ > pz) != (bz_ > pz)
        xi = ax_ + (pz - az_) * (bx_ - ax_) / np.where(bz_ == az_, 1e-9, bz_ - az_)
        inside ^= cross & (px < xi)
    m = inside & (y >= y0) & (y <= y1)
    vol.occ |= m
    vol.rgb[m] = col
    return m


# ------------------------------------------------------------------ helmet
def helmet(kit):
    W, L, H = 22, 14, 18
    v = kit.Volume(W, L, H)
    cx, cy, cz = 10.5, 6.5, 7.0  # cz: the head's centre (the pivot); the bare head is a sphere of radius ~5.2

    def prof(u):  # z 1 (chin) .. 11; narrower at the chin (the cheek plates close in)
        if u < 0.3:
            t = u / 0.3
            return 4.2 + 1.0 * t, 4.6 + 0.9 * t
        return 5.2, 5.5
    stacked(v, cx, cy, 1, 11, prof, mat(RED), r=2.4)
    v.ellipsoid(cx, cy, 11.0, 5.0, 5.3, 2.3, mat(RED))  # the dome
    v.bevel_edges(1)
    z, y, x = grid(v)
    ax = np.abs(x - cx)
    front = y >= cy + 3.0
    back = y <= cy - 3.0
    # the face opening: eye slits (z 7-8) across the face and round the sides, the nose guard between them, the
    # mouth slot (z 2-5) under the nose guard widening to the chin: the icon's inverted Y
    face = y >= cy + 3.0
    # one T: the eye slit across, the mouth slot down the middle (a nose guard between the eyes made a gold
    # maze of corners at this size)
    eyes = face & (z >= 7) & (z <= 8) & (ax <= 3.6)
    mouth = face & (z >= 2) & (z <= 6) & (ax <= 1.0)
    void = v.occ & (eyes | mouth)
    # the icon's gold border round the opening, on the face only
    from scipy import ndimage
    near = ndimage.binary_dilation(void, structure=np.ones((3, 1, 3), bool)) & ~void & v.occ & face
    paint(v, near & (z <= 9), mat(GOLD, 1))
    paint(v, void, mat(VOID))
    # the gold brow band all round (z 9), the ridge from the brow over the dome to the nape
    paint(v, (z == 9), mat(GOLD))
    v.box(cx - 0.5, cx + 0.5, cy - 4, cy + 4, 13, 13, mat(RED, 1))
    z, y, x = grid(v)
    ax = np.abs(x - cx)
    back = y <= cy - 3.0
    paint(v, (ax <= 0.5) & (z >= 12), mat(RED, 1))
    # the back: a gold seam from the band down to the rim, and the plates either side a tone down along it
    paint(v, back & (ax <= 0.5) & (z <= 12), mat(GOLD))
    # the lower rim in gold
    paint(v, (z == 1) & ~void, mat(GOLD))
    # the horns: from the temples (above the band), out, then up and a little back, 3 voxels thick at the root
    for s in (-1, 1):
        # out, up, and forward at the tip: the profiles see the curve
        # (rooted high on the dome, so the profiles see them above the head, not as a patch on its side)
        pts = [(cx + s * 3.2, cy - 0.8, 11.2), (cx + s * 5.2, cy - 0.8, 12.4), (cx + s * 6.2, cy - 0.2, 14.0),
               (cx + s * 6.4, cy + 0.8, 15.6), (cx + s * 6.0, cy + 2.0, 16.8)]
        polyline(v, pts, 1.9, 1.1, mat(HORN))
    z, y, x = grid(v)
    horn = v.occ & (np.abs(x - cx) >= 5.0) & (z >= 10)
    paint(v, horn & (np.abs(x - cx) <= 5.6), mat(HORN, -1))  # the root ring, a tone down
    return Part("helmet", v, HELMET, "head", (cx, cy, cz), None, spec=(5, 1))


# ------------------------------------------------------------------ armor
def cuirass(kit):
    v = kit.Volume(15, 11, 13)
    cx, cy = 7, 5

    def prof(u):
        chest = 5.4 * (0.80 + 0.20 * np.sin(np.clip(u, 0, 1) * np.pi * 0.85))
        depth = 3.3 + 0.8 * np.sin(np.clip(u, 0, 1) * np.pi * 0.8)
        if u > 0.92:
            chest -= 1.4
            depth -= 0.6
        return chest, depth
    stacked(v, cx, cy, 0, 12, prof, mat(RED), r=2.2)
    v.bevel_edges(1)
    for zz in range(2, 11):  # the raised centre ridge
        ys = np.nonzero(v.occ[zz, :, cx])[0]
        if len(ys) and ys.max() + 1 < v.L:
            v.box(cx, cx, ys.max() + 1, ys.max() + 1, zz, zz, mat(RED, 1))
    z, y, x = grid(v)
    ax = np.abs(x - cx)
    front = y >= cy + 2
    # the icon's gold V collar: the neck rim and a V down the chest, 1 voxel, a tone up
    paint(v, z >= 12, mat(GOLD))
    vline = front & (z >= 8) & (np.abs(ax - (z - 8) * 1.1) < 0.6)
    paint(v, vline, mat(GOLD, 1))
    # the pectoral plates a tone up above a dark line, the ridge, two lames
    pect = front & (z >= 7) & (z <= 10) & (ax >= 1) & (ax <= 4) & ~vline & (ax >= (z - 8) * 1.1 + 0.6)
    paint(v, pect, mat(RED, 1))
    paint(v, front & (ax >= 1) & (ax <= 5) & (np.abs(z - (6 + (ax >= 3))) < 0.5), mat(RED, -2))
    paint(v, front & (ax == 0) & (z >= 2) & (z <= 10), mat(RED, 1))
    paint(v, (z == 4) & (ax >= 1), mat(RED, -1))
    paint(v, (z == 2) & (ax >= 1), mat(RED, -1))
    # the back: a dark centre seam (north shows plate, not a blank)
    paint(v, (y <= cy - 2) & (ax == 0) & (z >= 2) & (z <= 11), mat(RED, -2))
    paint(v, (y <= cy - 2) & (z == 7) & (ax >= 1), mat(RED, -1))
    return Part("cuirass", v, ARMOR, "torso", (cx, cy, 11), None)


def pauldron(kit, side):
    """a shoulder shell with a gold rim and two flat spikes (2 voxels thick, in the plane every way sees face on)
    rising up and out from it"""
    W, L, H = 12, 9, 13
    v = kit.Volume(W, L, H)
    cx, cy, cz = 3.5, 4.0, 3.5
    v.ellipsoid(cx, cy, cz, 4.4, 3.6, 3.3, mat(RED))
    v.box(0, W - 1, 0, L - 1, 0, 2, fill=False)  # open below
    v.bevel_edges(1)
    z, y, x = grid(v)
    shell = v.occ.copy()
    # the spikes: flat blades, out and up
    fin(v, cx, 0, [(0.5, 5.0), (3.5, 5.0), (6.5, 11.5)], cy - 1.0, cy + 0.0, mat(RED))
    fin(v, cx, 0, [(3.0, 4.5), (4.8, 3.0), (8.5, 7.0)], cy - 1.0, cy + 0.0, mat(RED))
    z, y, x = grid(v)
    ring = np.sqrt(((x - cx) / 4.4) ** 2 + ((z - cz) / 3.3) ** 2)
    paint(v, shell & (z == 3), mat(GOLD))  # the gold rim along the lower edge
    paint(v, shell & (np.abs(ring - 0.6) < 0.1) & (x >= cx) & (z >= 4), mat(RED, -1))
    spikes = v.occ & ~shell
    paint(v, spikes, mat(RED, 1))  # the spikes a tone up, their tips the icon's light red
    paint(v, spikes & ((z >= 9) | (x >= cx + 6.5)), mat(RED, 2))
    if side == "r":
        v = mirrored(kit, v)
        piv, off = (W - 1 - (cx - 0.5), cy, cz), (-4.4, 0, -0.8)
    else:
        piv, off = (cx - 0.5, cy, cz), (4.4, 0, -0.8)
    return Part("pauldron_" + side, v, ARMOR, "torso", piv, None, offset=off)


def arm_plates(kit, side):
    up = kit.Volume(7, 7, 9)
    up.tapered_limb((3, 3, 7.0), (3, 3, 1.5), 2.1, 1.9, mat(RED))
    z, y, x = grid(up)
    for zz in (3, 5):
        paint(up, (z == zz), mat(RED, -1))
    fore = kit.Volume(7, 7, 9)
    fore.tapered_limb((3, 3, 6.5), (3, 3, 1.5), 2.0, 1.8, mat(RED))
    z, y, x = grid(fore)
    paint(fore, (z == 4), mat(RED, -1))
    paint(fore, (z <= 2), mat(GOLD))  # the gold cuff
    fore.ellipsoid(3, 3.0, 7.0, 2.2, 2.2, 1.8, mat(RED, 1))  # the couter
    return [Part("rerebrace_" + side, up, ARMOR, side + "_upper_arm", (3, 3, 7.0), None, length=6.0),
            Part("vambrace_" + side, fore, ARMOR, side + "_forearm", (3, 3, 6.5), None, length=4.8)]


def fauld(kit):
    v = kit.Volume(13, 10, 9)
    cx, cy = 6, 4.5
    stacked(v, cx, cy, 4, 8, lambda u: (4.8 - 0.6 * (1 - u), 3.6 - 0.3 * (1 - u)), mat(RED), r=2.0)
    z, y, x = grid(v)
    ax = np.abs(x - cx)
    tas = (y >= cy + 1.5) & (y <= cy + 3.6) & (ax <= 3.5) & (z >= 1 + ax * 0.9) & (z <= 4)
    v.occ |= tas
    v.rgb[tas] = mat(RED)
    v.bevel_edges(1)
    z, y, x = grid(v)
    ax = np.abs(x - cx)
    paint(v, (z == 8), mat(GOLD))  # the belt's gold top
    paint(v, (z == 6), mat(RED, -1))
    paint(v, (z <= 4) & (ax == 0), mat(RED, -2))
    paint(v, (z <= 4) & (np.abs(z - (1 + ax * 0.9)) < 0.7) & (ax >= 1), mat(GOLD))  # the tasset's gold edge
    return Part("fauld", v, ARMOR, "hips", (cx, cy, 8), None)


# ------------------------------------------------------------------ legs
def leg_plates(kit, side):
    """cuisse with a spike on its outer side; greave with two; the knee cop a tone up; a gold band at the ankle"""
    th = kit.Volume(10, 8, 10)
    th.tapered_limb((3.5, 3.5, 8.0), (3.5, 3.5, 1.5), 2.3, 2.0, mat(RED))
    z, y, x = grid(th)
    paint(th, (z == 5), mat(RED, -1))
    fin(th, 3.5, 0, [(1.5, 3.0), (1.5, 6.0), (5.5, 7.5)], 3, 4, mat(SPIKE))
    sh = kit.Volume(10, 8, 9)
    sh.tapered_limb((3.5, 3.5, 6.5), (3.5, 3.5, 0.5), 1.9, 1.8, mat(RED))
    fin(sh, 3.5, 0, [(1.2, 1.0), (1.2, 4.0), (5.2, 4.4)], 3, 4, mat(SPIKE))
    z, y, x = grid(sh)
    paint(sh, (z <= 1) & (x <= 6), mat(GOLD))  # the gold band at the ankle
    paint(sh, (z == 3) & (x <= 5), mat(RED, -1))
    sh.ellipsoid(3.5, 4.4, 6.6, 2.2, 1.9, 1.8, mat(RED, 1))  # the knee cop
    if side == "r":
        th, sh = mirrored(kit, th), mirrored(kit, sh)
        pt, ps = (th.W - 1 - 3.5, 3.5, 8.0), (sh.W - 1 - 3.5, 3.5, 6.5)
    else:
        pt, ps = (3.5, 3.5, 8.0), (3.5, 3.5, 6.5)
    return [Part("cuisse_" + side, th, LEGS, side + "_thigh", pt, None, length=6.2),
            Part("greave_" + side, sh, LEGS, side + "_shin", ps, None, length=5.0)]


def leg_belt(kit):
    v = kit.Volume(12, 9, 4)
    stacked(v, 5.5, 4, 0, 2, lambda u: (4.5, 3.2), mat(RED), r=2.0)
    z, y, x = grid(v)
    paint(v, z == 2, mat(RED, 1))
    paint(v, z == 0, mat(RED, -1))
    return Part("leg_belt", v, LEGS, "hips", (5.5, 4, 3), None)


# ------------------------------------------------------------------ boots
def boot(kit, side):
    v = kit.Volume(9, 12, 11)
    cx = 4.0
    # the sole two voxels high (the layer's ground outline takes the lower one), a voxel wider than the foot
    v.rrect_prism(cx - 2.6, cx + 2.6, 0.0, 8.0, 0, 1, 1.8, mat(STEEL, -2))
    v.rrect_prism(cx - 2.2, cx + 2.2, 0.5, 7.0, 2, 3.0, 1.6, mat(STEEL), taper_top=0.6)
    v.ellipsoid(cx, 6.8, 2.6, 2.2, 1.9, 1.4, mat(STEEL, 1))  # the toe cap, a tone up
    v.cyl_z(cx, 2.5, 2.0, 2, 6, mat(STEEL, -1))  # the shaft, a tone down
    v.cyl_z(cx, 2.5, 2.6, 7, 8, mat(STEEL, 1))  # the cuff, a tone up
    z, y, x = grid(v)
    paint(v, (z == 6), mat(STEEL, -2))  # the dark line under the cuff
    paint(v, (np.abs(y - 5.0) < 0.5) & (z >= 2) & (z <= 3), mat(STEEL, -1))  # where the toe cap meets the foot
    return [Part("boot_" + side, v, BOOTS, side + "_foot", (cx, 2.5, 1.0), None, behind_body=False, spec=(3, 1),
                 bands=(0.1, 0.45, 0.85))]


def build(kit):
    parts = [helmet(kit), cuirass(kit), fauld(kit), leg_belt(kit)]
    for s in "lr":
        parts += [pauldron(kit, s)] + arm_plates(kit, s) + leg_plates(kit, s) + boot(kit, s)
    for p in parts:
        p.ramps = RAMPS
    return StackSet("demon", parts, LOOKS)
