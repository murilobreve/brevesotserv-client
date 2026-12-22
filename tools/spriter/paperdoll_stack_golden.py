# The golden set (helmet 3219, armor 3344, legs 3505, boots 3574) as sprite-stacked pieces for paperdoll_stack.
#
#   python paperdoll_stack.py --skill <sprite-stacking skill dir> --set paperdoll_stack_golden --out <dir>
#
# Each piece is sculpted once in its own space (x the body's left, y forward, z up; one voxel = one screen pixel
# of the figure) with the skill's VoxelVolume primitives, and its detail is AUTHORED on the voxels: every voxel
# carries a material and a tone offset (mat()), so a visor slit, a band, a ridge or a fluting line is a run of
# voxels one tone down (engraved) or up (raised), or of the dark VOID material, and every way shows the part of
# it that faces the viewer. The shading only chooses the base tone per plane. The pieces follow the item ICONS
# (icons.png of a run): a closed great helm with a T visor, a cuirass with wing pauldrons, cuisses and greaves
# with side fins, boots with a wide cuff.
#
# Sizes come from the puppet's radii: the head is a sphere of radius ~5.2, the chest 4.8 wide, an upper arm 1.7,
# a thigh 2.0, a shin 1.7, a foot 1.4; a piece is about one voxel larger than what it covers.
import numpy as np

from paperdoll_stack import Part, StackSet, fixed_ramp, mat

HELMET, ARMOR, LEGS, BOOTS = 3219, 3344, 3505, 3574
ITEMS = {HELMET: 3365, ARMOR: 3360, LEGS: 3364, BOOTS: 3555}
NAMES = {HELMET: "golden helmet", ARMOR: "golden armor", LEGS: "golden legs", BOOTS: "golden boots"}
LOOKS = {HELMET: "head", ARMOR: "body", LEGS: "legs", BOOTS: "feet"}

GOLD, VOID = 0, 1
# the gold of the four icons in five tones (deep brown shadow, dark gold, gold, light gold, and a near white
# specular the renderer puts on 1-2 pixels of each big lit plane) plus an ink for the deepest lines
GOLD_RAMP = fixed_ramp(0x2a1203, 0x6b3a0b, 0xa8700f, 0xdaa521, 0xf7d84a, 0xfff6b0)
# the dark inside of the visor and of the slits: warm brown-black, as the icons' darks
VOID_RAMP = fixed_ramp(0x120704, 0x24100a, 0x351a0c, 0x472310, 0x5a2e12)


def mirrored(kit, vol):
    """the same piece for the other side (x flipped)"""
    out = kit.Volume(vol.W, vol.L, vol.H)
    out.occ = vol.occ[:, :, ::-1].copy()
    out.rgb = vol.rgb[:, :, ::-1].copy()
    out.emi = vol.emi[:, :, ::-1].copy()
    out.mat = vol.mat[:, :, ::-1].copy()
    return out


def stacked(vol, cx, cy, z0, z1, profile, col, r=1.5):
    """a solid built slice by slice: profile(u) -> (half width, half depth) for u from 0 (z0) to 1 (z1)"""
    for z in range(z0, z1 + 1):
        u = (z - z0) / max(1, z1 - z0)
        hw, hd = profile(u)
        if hw <= 0 or hd <= 0:
            continue
        vol.rrect_prism(cx - hw, cx + hw, cy - hd, cy + hd, z, z, min(r, hw, hd), col)


def paint(vol, sel, col):
    """recolour the occupied voxels where sel (a boolean [z, y, x] array) holds"""
    m = vol.occ & sel
    vol.rgb[m] = col


def grid(vol):
    return np.mgrid[0:vol.H, 0:vol.L, 0:vol.W]


# ------------------------------------------------------------------ helmet
def helmet(kit):
    """the icon's closed great helm: a rounded box, slightly narrower at the chin, a low flat cap with a dark rim
    under it, a raised brow band all round, the T visor (a wide eye slit wrapping 3 voxels round the sides and a
    breath slit down the middle), a centre ridge from the brow over the top to the back, cheek-plate seams on the
    sides and a centre seam at the back"""
    v = kit.Volume(16, 16, 16)
    cx, cy, cz = 7.5, 7.5, 7.0  # cz: the head's centre (the pivot)

    def prof(u):  # z 1 (chin) .. 12 (under the cap)
        if u < 0.25:
            t = u / 0.25
            return 4.4 + 1.1 * t, 4.9 + 1.0 * t
        return 5.5, 5.9
    stacked(v, cx, cy, 1, 12, prof, mat(GOLD), r=2.2)
    v.rrect_prism(cx - 4.9, cx + 4.9, cy - 5.3, cy + 5.3, 13, 13, 2.2, mat(GOLD))  # the low cap
    v.bevel_edges(1)
    # the brow band: a ring standing out by a voxel, one tone up
    v.rrect_prism(cx - 6.1, cx + 6.1, cy - 6.5, cy + 6.5, 9, 9, 2.6, mat(GOLD, 1))
    # the centre ridge, two voxels wide (x 7, 8), raised over the top from the brow to the nape
    v.box(7, 8, 2, 13, 14, 14, mat(GOLD, 1))
    z, y, x = grid(v)
    ax = np.abs(x - cx)
    front = y >= cy + 3.5
    side = ax >= 4.0
    back = y <= cy - 3.5
    # the dark rim under the cap
    paint(v, z == 12, mat(GOLD, -2))
    # the ridge runs down the face plate to the brow band
    paint(v, front & (ax <= 1) & (z >= 10), mat(GOLD, 1))
    # T visor: the eye slit (z 7-8) across the face and 3 voxels round each side; the breath slit (x 7-8) below
    paint(v, (z >= 7) & (z <= 8) & (y >= cy + 1.5) & ~((ax <= 1) & (y < cy + 3.5)), mat(VOID))
    paint(v, front & (ax <= 1) & (z >= 2) & (z <= 6), mat(VOID))
    # the raised edges of the T (the icon's light lines either side of the breath slit and over the eye slit)
    paint(v, front & (ax > 1) & (ax <= 2) & (z >= 2) & (z <= 6), mat(GOLD, 1))
    # the cheek plates: a seam down each side in front of the ear, from the eye slit to the chin
    paint(v, side & (np.abs(y - (cy + 1.0)) < 0.6) & (z >= 1) & (z <= 6), mat(GOLD, -1))
    # the back: the centre seam under the band
    paint(v, back & (ax <= 0.5 + 0.01) & (z >= 1) & (z <= 9), mat(GOLD, -1))
    # the lower edge, one tone up (the icon's rim at the chin)
    paint(v, z == 1, mat(GOLD, 1))
    return Part("helmet", v, HELMET, "head", (cx, cy, cz), None)


# ------------------------------------------------------------------ armor
def cuirass(kit):
    v = kit.Volume(15, 11, 13)
    cx, cy = 7, 5
    # pelvis at z ~1.5, chest widest at z 8-10, neck at z 11

    def prof(u):
        chest = 5.6 * (0.80 + 0.20 * np.sin(np.clip(u, 0, 1) * np.pi * 0.85))
        depth = 3.4 + 0.8 * np.sin(np.clip(u, 0, 1) * np.pi * 0.8)
        if u > 0.92:
            chest -= 1.2
            depth -= 0.5
        return chest, depth
    stacked(v, cx, cy, 0, 12, prof, mat(GOLD), r=2.2)
    v.bevel_edges(1)
    # the centre ridge down the breastplate: a raised voxel line, one tone up
    for zz in range(2, 11):
        ys = np.nonzero(v.occ[zz, :, cx])[0]
        if len(ys) and ys.max() + 1 < v.L:
            v.box(cx, cx, ys.max() + 1, ys.max() + 1, zz, zz, mat(GOLD, 1))
    z, y, x = grid(v)
    ax = np.abs(x - cx)
    front = y >= cy + 2
    # the gorget: one tone up round the neck
    paint(v, z >= 12, mat(GOLD, 1))
    # few features, each 2+ px on screen (the front is foreshortened in every way; the first try with a filled
    # collar, a pectoral line and two lames read as camouflage): the V collar as a dark line, the chest planes a
    # tone up above the pectoral line, the ridge, one lame line at the waist
    vline = front & (z >= 8) & (np.abs(ax - (z - 8) * 1.0) < 0.6)
    paint(v, vline, mat(GOLD, -2))
    paint(v, front & (z >= 7) & (z <= 9) & (ax >= 1) & (ax <= 4) & ~vline & (ax >= (z - 8) + 0.5), mat(GOLD, 1))
    paint(v, front & (ax >= 1) & (ax <= 5) & (np.abs(z - (6 + (ax >= 3))) < 0.5), mat(GOLD, -1))
    paint(v, front & (ax == 0) & (z >= 2) & (z <= 10), mat(GOLD, 1))
    paint(v, (z == 3) & (y >= cy - 1) & (ax >= 1), mat(GOLD, -1))
    return Part("cuirass", v, ARMOR, "torso", (cx, cy, 11), None)


def pauldron(kit, side):
    """a wing pauldron: a shoulder cap and a flat fin, 3 voxels thick, rising up and out from the shoulder, with
    a raised rim along its top edge and two fluting lines parallel to it"""
    # a broad shell over the shoulder (as deep as the shoulder, so a side view sees a plate, not a spike) whose
    # outer edge flares up and out in a lip; fluting as arcs round the shoulder, a tone down
    W, L, H = 11, 9, 10
    v = kit.Volume(W, L, H)
    cx, cy, cz = 3.5, 4.0, 3.5
    v.ellipsoid(cx, cy, cz, 4.6, 3.7, 3.4, mat(GOLD))
    # the flared lip: low and broad, since out + up is straight up on the screen in the south view
    v.ellipsoid(cx + 3.6, cy, cz + 1.4, 2.2, 3.6, 1.4, mat(GOLD))
    v.box(0, W - 1, 0, L - 1, 0, 2, fill=False)  # open below
    v.bevel_edges(1)
    z, y, x = grid(v)
    ring = np.sqrt(((x - cx) / 4.6) ** 2 + ((z - cz) / 3.4) ** 2)
    shell = v.occ & (z >= 3)
    for k in (0.55, 0.85):
        paint(v, shell & (np.abs(ring - k) < 0.09) & (x >= cx), mat(GOLD, -1))
    paint(v, (x >= cx + 3.5) & (z >= cz + 1.5), mat(GOLD, 1))  # the lip's raised edge
    paint(v, (z == 3), mat(GOLD, 1))  # the lower rim
    # it rides the torso (rigid: one pose per way, whole-pixel moves), placed at the cuirass's shoulder: the
    # fitted upper arms lie near level in some frames and stood a pauldron riding them on end
    if side == "r":
        v = mirrored(kit, v)
        piv, off = (W - 1 - (cx - 0.5), cy, cz), (-4.6, 0, -0.8)
    else:
        piv, off = (cx - 0.5, cy, cz), (4.6, 0, -0.8)
    return Part("pauldron_" + side, v, ARMOR, "torso", piv, None, offset=off)


def arm_plates(kit, side):
    up = kit.Volume(7, 7, 9)
    up.tapered_limb((3, 3, 7.0), (3, 3, 1.5), 2.3, 2.1, mat(GOLD))
    z, y, x = grid(up)
    for zz in (3, 5):  # three bands, a dark line between them
        paint(up, (z == zz), mat(GOLD, -1))
    fore = kit.Volume(7, 7, 9)
    fore.tapered_limb((3, 3, 6.5), (3, 3, 1.5), 2.2, 2.0, mat(GOLD))
    z, y, x = grid(fore)
    paint(fore, (z == 4), mat(GOLD, -1))
    paint(fore, (z <= 2), mat(GOLD, 1))  # the cuff
    paint(fore, (z == 3), mat(GOLD, -1))
    fore.ellipsoid(3, 3.0, 7.0, 2.4, 2.4, 1.9, mat(GOLD, 1))  # the couter, one tone up
    return [Part("rerebrace_" + side, up, ARMOR, side + "_upper_arm", (3, 3, 7.0), None, length=6.0),
            Part("vambrace_" + side, fore, ARMOR, side + "_forearm", (3, 3, 6.5), None, length=4.8)]


def fauld(kit):
    """the belt and the pointed fauld of the icon: a ring round the hips and a tasset pointing down in front"""
    v = kit.Volume(13, 10, 9)
    cx, cy = 6, 4.5
    stacked(v, cx, cy, 4, 8, lambda u: (5.0 - 0.6 * (1 - u), 3.7 - 0.3 * (1 - u)), mat(GOLD), r=2.0)
    z, y, x = grid(v)
    ax = np.abs(x - cx)
    tas = (y >= cy + 1.5) & (y <= cy + 3.6) & (ax <= 3.5) & (z >= 1 + ax * 0.9) & (z <= 4)
    v.occ |= tas
    v.rgb[tas] = mat(GOLD)
    v.bevel_edges(1)
    z, y, x = grid(v)
    ax = np.abs(x - cx)
    paint(v, (z == 6), mat(GOLD, -1))
    paint(v, (z == 8), mat(GOLD, 1))  # the belt's top
    paint(v, (z <= 4) & (ax == 0), mat(GOLD, -1))  # the tasset's centre line
    paint(v, (z <= 4) & (np.abs(z - (1 + ax * 0.9)) < 0.7) & (ax >= 1), mat(GOLD, 1))  # its raised edge
    return Part("fauld", v, ARMOR, "hips", (cx, cy, 8), None)


# ------------------------------------------------------------------ legs
def leg_plates(kit, side):
    """cuisse; greave with the icon's side fin; the knee cop a tone lighter than both"""
    th = kit.Volume(8, 8, 10)
    th.tapered_limb((3.5, 3.5, 8.0), (3.5, 3.5, 1.5), 2.4, 2.1, mat(GOLD))
    z, y, x = grid(th)
    paint(th, (z == 5), mat(GOLD, -1))
    sh = kit.Volume(10, 8, 9)
    sh.tapered_limb((3.5, 3.5, 6.5), (3.5, 3.5, 0.5), 2.0, 1.8, mat(GOLD))
    z, y, x = grid(sh)
    # the fin on the outer side (x up = the body's left; mirrored for the right leg), 2 voxels thick
    fin = (x >= 5) & (x <= 7 + (z >= 3) * 1) & (np.abs(y - 3.5) <= 0.6) & (z >= 1) & (z <= 1 + (8 - x) * 1.6)
    sh.occ |= fin
    sh.rgb[fin] = mat(GOLD)
    paint(sh, fin & (x >= 6), mat(GOLD, 1))
    paint(sh, (z == 2) & ~fin, mat(GOLD, -1))
    sh.ellipsoid(3.5, 4.4, 6.6, 2.3, 2.0, 1.9, mat(GOLD, 1))  # the knee cop
    if side == "r":
        sh = mirrored(kit, sh)
        piv = (sh.W - 1 - 3.5, 3.5, 6.5)
    else:
        piv = (3.5, 3.5, 6.5)
    return [Part("cuisse_" + side, th, LEGS, side + "_thigh", (3.5, 3.5, 8.0), None, length=6.2),
            Part("greave_" + side, sh, LEGS, side + "_shin", piv, None, length=5.0)]


def leg_belt(kit):
    v = kit.Volume(12, 9, 4)
    stacked(v, 5.5, 4, 0, 2, lambda u: (4.6, 3.3), mat(GOLD), r=2.0)
    z, y, x = grid(v)
    paint(v, z == 2, mat(GOLD, 1))
    return Part("leg_belt", v, LEGS, "hips", (5.5, 4, 3), None)


# ------------------------------------------------------------------ boots
def boot(kit, side):
    """the icon's boot: a sole with a rounded toe cap, a shaft and a wide cuff a tone lighter with a dark line
    under it; one rigid piece on the foot (the ankle is its pivot)"""
    v = kit.Volume(9, 11, 10)
    cx = 4.0
    v.rrect_prism(cx - 2.3, cx + 2.3, 0.5, 6.5, 0, 2.5, 1.6, mat(GOLD), taper_top=0.6)
    v.ellipsoid(cx, 6.6, 1.6, 2.3, 2.2, 1.6, mat(GOLD, 1))  # the toe cap
    v.cyl_z(cx, 2.5, 2.0, 1, 5, mat(GOLD))  # the shaft
    v.cyl_z(cx, 2.5, 2.7, 6, 7, mat(GOLD, 1))  # the wide cuff
    z, y, x = grid(v)
    paint(v, (z == 5), mat(GOLD, -1))  # the dark line under the cuff
    paint(v, (z == 0), mat(VOID, 1))  # the sole
    paint(v, (np.abs(y - 4.8) < 0.5) & (z <= 2) & (z >= 1), mat(GOLD, -1))  # where the toe cap meets the foot
    # the ankle sits 1 voxel over the sole: the bare feet reach the frame's bottom right corner, so a boot hung
    # lower is cut by the 64x64 frame
    return [Part("boot_" + side, v, BOOTS, side + "_foot", (cx, 2.5, 1.0), None, behind_body=False)]


def build(kit):
    parts = [helmet(kit), cuirass(kit), fauld(kit), leg_belt(kit)]
    for s in "lr":
        parts += [pauldron(kit, s)] + arm_plates(kit, s) + leg_plates(kit, s) + boot(kit, s)
    for p in parts:
        p.ramps = [GOLD_RAMP, VOID_RAMP]
    return StackSet("golden", parts, LOOKS)
