"""bosses, quests, events, roulette, bonuses."""
from base import *
from base import _m


def melt(name, balls, mat, voxel=.035, smooth=8, holes=()):
    """Soft bodies melted into one piece, then hollowed: (centre, radii, rotation in degrees)."""
    def mesh(nm, parts):
        bm = bmesh.new()
        for c, r, rot in parts:
            m = Matrix.Translation(c) @ Matrix.Rotation(math.radians(rot[2]), 4, 'Z') @ Matrix.Rotation(math.radians(rot[1]), 4, 'Y') @ Matrix.Rotation(math.radians(rot[0]), 4, 'X') @ Matrix.Diagonal((*r, 1))
            bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=20, radius=1, matrix=m)
        return add(nm, bm, mat, smooth=False)
    o = mesh(name, balls)
    def remesh(v):
        m = o.modifiers.new('r', 'REMESH')
        m.mode, m.voxel_size, m.use_smooth_shade = 'VOXEL', v, True
    def soften(k):
        m = o.modifiers.new('s', 'SMOOTH')
        m.factor, m.iterations = .5, k
    remesh(voxel)
    soften(smooth)
    if holes:
        h = mesh(name + '_holes', holes)
        r = h.modifiers.new('r', 'REMESH')
        r.mode, r.voxel_size = 'VOXEL', voxel
        cut(o, h)
        remesh(voxel * .8)
        soften(3)
    return o


def bosses(small):
    """A horned skull with embers in the eyes."""
    bone = graded('bone', ((0, (.004, .0015, .001)), (.28, (.045, .018, .008)), (.52, (.24, .14, .070)), (.76, (.52, .39, .24)), (1, (.80, .68, .49))), .58, .34, .22, .22, 3.4, 2.4, .62, .50)
    horn = graded('horn', ((0, (.018, .007, .004)), (.40, (.085, .034, .015)), (.76, (.34, .19, .09)), (1, (.74, .57, .37))), .36, .18, .3, .5, 8, 0, .35, .3)
    ember = fire('ember', .0, .0, 1.2)
    b = [((0, .14, .28), (.655, .72, .50), (0, 0, 0)), ((0, -.14, .25), (.60, .47, .40), (0, 0, 0))]
    for s in (-1, 1):
        b += [((s * .41, -.14, -.02), (.215, .38, .27), (0, 0, 0)),              # the side of the head, down to the cheek
              ((s * .30, -.52, .205), (.32, .17, .115), (0, s * -26, 0)),         # brow
              ((s * .43, -.42, -.175), (.185, .20, .10), (0, s * 24, 0)),        # cheekbone
              ((s * .29, -.42, -.29), (.17, .20, .16), (0, s * 40, 0)),
              ((s * .17, -.45, -.42), (.205, .22, .22), (0, 0, 0))]              # upper jaw
    b += [((0, -.565, -.02), (.105, .135, .25), (0, 0, 0)), ((0, -.50, -.20), (.20, .16, .14), (0, 0, 0))]
    eyes = [((s * .315, -.76, -.015), (.228, .54, .195), (0, s * -24, 0)) for s in (-1, 1)]
    nose = [((0, -.84, -.225), (.060, .34, .130), (0, 0, 0))] + [((s * .064, -.84, -.305), (.078, .34, .075), (0, 0, 0)) for s in (-1, 1)]
    h = eyes + nose
    sk = solid(melt('skull', b, bone, .034, 7, h))
    inv = [(Matrix.Translation(c) @ Matrix.Rotation(math.radians(r[1]), 4, 'Y') @ Matrix.Diagonal((*q, 1))).inverted() for c, q, r in eyes + nose]
    def depth(x, y, z):
        """High on the bone, 0 in the bottom of the sockets."""
        p = Vector((x, y, z))
        if min((m @ p).length for m in inv) > 1.10:
            return .72
        front = -.50 + .60 * x * x if min((m @ p).length for m in inv[:2]) < 1.10 else -.66
        return .72 * max(0, min(1, 1 - (y - front + .05) / .15))
    heat(sk, depth)
    o = [sk]
    back = paint('dark', (.005, .002, .001), (.003, .001, .001), (.008, .004, .002), .9, 0)
    o.append(ball('inside', (0, -.10, -.04), .40, back, (1.1, .62, .8)))
    for i in range(6):
        a = (i - 2.5) * .122
        if i in (0, 5):
            t = tube('fang', [(0, 0, .14 - .50 * k / 10, .078 * (1 - (k / 10) ** 2.2) + .004) for k in range(11)], bone)
        else:
            t = rbox('tooth', (0, 0, 0), (.106, .12, .24 if i in (2, 3) else .21), bone, .04, 4)
        t.location, t.rotation_euler = (a, -.63 + .85 * a * a, -.655 + .10 * a * a), (math.radians(-4), 0, a * .9)
        o.append(heat(t, lambda x, y, z: .80 - .5 * max(0, z)))
    r0 = .120 if small else .085
    for s in (-1, 1):
        e = heat(ball('ember', (0, 0, 0), r0, ember), lambda x, y, z: .82 - .46 * (math.hypot(x, z) / r0) ** 2)
        e.location = (s * .300, -.47, -.035)
        o.append(e)
        P = [(.40, .0, .42, .225), (.62, -.02, .52, .215), (.83, -.05, .69, .175), (.94, -.09, .92, .120), (.92, -.14, 1.15, .058), (.83, -.18, 1.32, .008)]
        pts = [(s * x, y, z, max(.008, r) * (1 + .06 * math.sin(i * 1.15) * (i < 32))) for i, (x, y, z, r) in enumerate(spline(P, 48))]
        t = tube('horn', pts, horn)
        heat(t, lambda x, y, z: .12 + .88 * max(0, min(1, (z - .42) / .92)) ** 1.1)
        o.append(t)
        o.append(heat(cyl('root', (s * .44, .0, .445), .250, .12, bone, bevel=.05, rot=(0, math.radians(s * 62), 0)), lambda x, y, z: .55))
    face(o, .6)
    m = Matrix.Rotation(math.radians(-24 * .6), 3, 'Z') @ Matrix.Rotation(math.radians(-17 * .6), 3, 'X')
    for s in (-1, 1):
        point(m @ Vector((s * .285, -.64, -.04)), .5, (1, .28, .03), .04)


def _map_picture():
    W, H = 1000, 760
    im = old_paper(W, H, (236, 206, 150), (132, 82, 38), .035, .30, 5, 'xy')
    big = Image.new('L', (W, H), 0)
    d = ImageDraw.Draw(big)
    sea = [(0, 0), (430, 0), (395, 90), (440, 170), (380, 250), (300, 270), (250, 350), (160, 360), (100, 430), (0, 440)]
    d.polygon(sea, fill=255)
    big = big.filter(ImageFilter.GaussianBlur(9)).point(lambda v: 255 if v > 127 else 0)
    shore = ImageChops.subtract(big.filter(ImageFilter.MaxFilter(17)), big)
    water = Image.new('RGB', (W, H), (92, 150, 158))
    im.paste(water, (0, 0), big.filter(ImageFilter.GaussianBlur(1.2)).point(lambda v: int(v * .82)))
    im.paste((104, 62, 28), (0, 0, W, H), shore.filter(ImageFilter.GaussianBlur(1)))
    d = ImageDraw.Draw(im)
    ink = (96, 52, 22)
    for x, y, r in ((560, 150, 66), (660, 175, 50)):
        d.line([(x - r, y + r), (x, y - r * .5), (x + r, y + r)], fill=ink, width=20, joint='curve')
    trail = [(120, 640), (215, 600), (310, 625), (400, 590), (455, 510), (530, 455), (620, 470)]
    for (x0, y0), (x1, y1) in zip(trail, trail[1:]):
        dx, dy = x1 - x0, y1 - y0
        d.line([(x0 + dx * .12, y0 + dy * .12), (x0 + dx * .72, y0 + dy * .72)], fill=ink, width=26)
    cx, cy, r = 770, 480, 112
    for a in ((-1, -1, 1, 1), (-1, 1, 1, -1)):
        d.line([(cx + a[0] * r, cy + a[1] * r * .94), (cx + a[2] * r * 1.04, cy + a[3] * r)], fill=(196, 16, 12), width=62)
    a = np.asarray(im).astype(np.float32)
    x = np.arange(W) / W
    k = np.interp(x, (0, .333, .3331, .666, .6661, 1), (1.02, 1.10, .74, .86, 1.12, 1.0))       # three leaves: light, shade, light
    for c in (.333, .666):
        k = k * (1 - .30 * np.exp(-((x - c) * W / 5) ** 2))
    return Image.fromarray(np.clip(a * k[None, :, None], 0, 255).astype(np.uint8))


def quests(small):
    """A treasure map with a red cross."""
    m = dull(printed('map', _map_picture(), .7, .10, scale=5), .15)
    W, H = 2.0, 1.56
    rs = random.Random(4)
    jag = [rs.uniform(-.026, .026) for _ in range(40)]
    rough = lambda k: jag[int(k) % 40] * (1 - k % 1) + jag[(int(k) + 1) % 40] * (k % 1)
    def f(u, v):
        t = u * 3
        k = abs((t % 2) - 1)                       # folds: 1 .. 0 .. 1
        x, z = (u - .5) * W * .96, (v - .5) * H
        z += .17 * (k - .5) + (v * 2 - 1) * rough(u * 13 + 20 * v)
        x += (u * 2 - 1) * rough(v * 9 + 11 * u)
        return (x, .26 * (k - .5), z)
    o = [bent('map', f, 60, 40, .03, m)]
    for p in o[0].data.polygons:
        p.use_smooth = False
    face(o, .85, 3)


def _banner_picture():
    W, H = 780, 760
    n = clouds(W, H, 90, 8)[..., None]
    im = Image.new('RGB', (W * 2, H * 2), (150, 8, 12))
    d = ImageDraw.Draw(im)
    g = (226, 156, 44)
    b = 92
    d.rectangle((0, 0, b, H * 2), fill=g)
    d.rectangle((W * 2 - b, 0, W * 2, H * 2), fill=g)
    d.rectangle((0, H * 2 - b * 1.05, W * 2, H * 2), fill=g)
    cx, cy = W, H * .80
    pts = []
    for i in range(8):
        a = math.pi / 2 + math.pi * i / 4
        r = 470 if i % 2 == 0 else 165
        pts.append((cx + r * math.cos(a) * .86, cy - r * math.sin(a)))
    d.polygon(pts, fill=g)
    im = im.resize((W, H), Image.LANCZOS)
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    x, y = x / W, y / H
    fold = np.sin(2 * math.pi * _phase(x, 1 - y) + .9)
    k = 1 + .34 * fold * (.40 + .60 * y)
    a = np.asarray(im).astype(np.float32) * (.90 + .20 * n) * k[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def _phase(u, v):
    return u * 1.7 + .02 + .14 * (1 - v) * (1 - .8 * u)


def events(small):
    """A red war banner on a gold pole."""
    gd = goldy()
    cloth = dull(printed('banner', _banner_picture(), .62, .05, scale=20), .2)
    W, H = 1.56, 1.46
    def wave(u, v):
        low = 1 - v
        w = math.sin(2 * math.pi * _phase(u, v))
        x = (u - .5) * W * (1 - .10 * math.sin(math.pi * min(1, low * 1.1)) + .03 * low) + .05 * low * low
        y = -.17 * w * (.35 + .75 * low)
        notch = .36 * (1 - abs(u - .5) * 2) * low ** 1.5
        return x, y, .66 - H * low + notch + .060 * w * low + .05 * low * (u - .5) * 2
    o = [bent('cloth', wave, 90, 60, .04, cloth)]
    o.append(tube('bar', [(x, 0, .70, .066) for x in (-.88, -.4, 0, .4, .88)], gd))
    for s in (-1, 1):
        o.append(ball('end', (s * .92, 0, .70), .12, gd))
    o.append(cyl('pole', (0, .20, -.05), .07, 1.84, gd, bevel=.01))
    o.append(ball('knob', (0, .06, .72), .125, gd))
    o.append(lathe('spear', [(0, .80), (.10, .82), (.06, .87), (.17, .96), (.0, 1.28)], gd, loc=(0, .10, 0)))
    face(o, .6, -4)


GRADES = ((128, 130, 136), (62, 158, 52), (40, 102, 214), (142, 52, 204), (238, 168, 28))


def _wheel_picture(n):
    S = 1024
    im = Image.new('RGB', (S, S), (30, 20, 10))
    d = ImageDraw.Draw(im)
    for i in range(n):
        d.pieslice((0, 0, S, S), -90 - 180 / n + 360 * i / n, -90 + 180 / n + 360 * i / n, fill=GRADES[(i + 3) % 5])
    a = np.asarray(im).astype(np.float32)
    y, x = np.mgrid[0:S, 0:S].astype(np.float32) / S - .5
    r = np.hypot(x, y)[..., None] * 2
    a = a * (1.12 - .42 * np.clip(r, 0, 1) ** 3)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def roulette(small):
    """The wheel of the item grades."""
    n = 5 if small else 10
    gd = goldy()
    enamel = printed('wheel%d' % n, _wheel_picture(n), .22, .0, coat=.6)
    o = []
    R = .92
    pts = [(R * math.cos(2 * math.pi * i / 90), R * math.sin(2 * math.pi * i / 90)) for i in range(90)]
    face_ = plate('face', pts, .10, enamel, 0, loc=(0, -.05, 0))
    lay(face_)
    o.append(face_)
    for i in range(n):
        a = 2 * math.pi * (i + .5) / n
        o.append(rbox('spoke', (math.sin(a) * R / 2, -.06, math.cos(a) * R / 2), (.035, .05, R), gd, .012, 3, rot=(0, a, 0)))
    o.append(lathe('rim', [(.86, .06), (.88, -.10), (.93, -.155), (1.03, -.155), (1.09, -.09), (1.09, .10), (.86, .10), (.86, .06)], gd, rot=(-math.pi / 2, 0, 0)))
    for i in range(n * (2 if small else 1)):
        a = 2 * math.pi * (i + .5) / (n * (2 if small else 1))
    o.append(lathe('hub', [(.0, -.24), (.10, -.225), (.17, -.17), (.20, -.10), (.27, -.09), (.29, -.02), (.0, -.02)], gd, rot=(-math.pi / 2, 0, 0)))
    ptr = [(-.25, .17), (.25, .17), (.21, -.02), (0, -.50), (-.21, -.02)]
    o.append(plate('pointer', ptr, .14, gd, .05, loc=(0, -.36, 1.05)))
    ruby = gem((.62, .0, .01), .55)
    o.append(ball('ruby', (0, -.37, 1.07), .115, ruby, (1, .6, 1)))
    face(o, .9)


def _shard(name, r, top, low, belly, mat, spin=0):
    """A cut crystal standing on its point."""
    bm = bmesh.new()
    n = 6
    def ringv(z, k):
        return [bm.verts.new((r * k * math.cos(2 * math.pi * (i + .5) / n + spin), r * k * math.sin(2 * math.pi * (i + .5) / n + spin), z)) for i in range(n)]
    t, a, b, u = bm.verts.new((0, 0, top)), ringv(top - belly, 1), ringv(low + belly * .7, .92), bm.verts.new((0, 0, low))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], t))
        bm.faces.new((b[i], b[j], a[j], a[i]))
        bm.faces.new((b[j], b[i], u))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return add(name, bm, mat, bevel=.012, segments=2, smooth=False)


def crystal(name, stops, strength=.8, rough=.08, rise=.0, tone=False):
    """Cut stone: every facet has its own depth of colour."""
    m, n, l, b = _m(name)
    geo = n.new('ShaderNodeNewGeometry')
    d = n.new('ShaderNodeVectorMath')
    d.operation = 'DOT_PRODUCT'
    d.inputs[1].default_value = Vector((-.62, -.50, .60)).normalized()
    l.new(geo.outputs['Normal'], d.inputs[0])
    mr = n.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = -.65, 1
    val = d.outputs['Value']
    if rise:
        tc, sp, ma, ad = n.new('ShaderNodeTexCoord'), n.new('ShaderNodeSeparateXYZ'), n.new('ShaderNodeMath'), n.new('ShaderNodeMath')
        l.new(tc.outputs['Object'], sp.inputs[0])
        ma.operation = 'MULTIPLY'
        l.new(sp.outputs['Z'], ma.inputs[0])
        ma.inputs[1].default_value = rise
        l.new(val, ad.inputs[0])
        l.new(ma.outputs[0], ad.inputs[1])
        val = ad.outputs[0]
    if tone:                                   # each facet its own depth: the face attribute `tone`
        at, ad = n.new('ShaderNodeAttribute'), n.new('ShaderNodeMath')
        at.attribute_name = 'tone'
        l.new(val, ad.inputs[0])
        l.new(at.outputs['Fac'], ad.inputs[1])
        val = ad.outputs[0]
    l.new(val, mr.inputs['Value'])
    r = n.new('ShaderNodeValToRGB')
    el = r.color_ramp.elements
    el[0].position, el[0].color = stops[0][0], (*stops[0][1], 1)
    el[1].position, el[1].color = stops[-1][0], (*stops[-1][1], 1)
    for q, c in stops[1:-1]:
        x = el.new(q)
        x.color = (*c, 1)
    l.new(mr.outputs[0], r.inputs[0])
    l.new(r.outputs[0], b.inputs['Emission Color'])
    dk = n.new('ShaderNodeMix')
    dk.data_type, dk.blend_type = 'RGBA', 'MULTIPLY'
    dk.inputs[0].default_value = 1
    l.new(r.outputs[0], dk.inputs[6])
    dk.inputs[7].default_value = (.30, .30, .30, 1)
    l.new(dk.outputs[2], b.inputs['Base Color'])
    b.inputs['Emission Strength'].default_value = strength
    b.inputs['Roughness'].default_value = rough
    b.inputs['Coat Weight'].default_value = 1
    b.inputs['Coat Roughness'].default_value = .04
    return m


VIOLET = ((0, (.018, .001, .06)), (.32, (.070, .008, .26)), (.60, (.22, .030, .66)), (.80, (.44, .13, .98)), (1, (.88, .66, 1.0)))


def bonuses(small):
    """A violet crystal."""
    m = crystal('violet', VIOLET, .78, rise=.34)
    o = []
    for r, top, low, belly, tilt, x, z, y, spin in ((.46, 1.15, -1.0, .52, 9, .04, .0, 0, .25), (.31, .62, -.66, .36, -27, -.52, -.36, -.12, .1), (.27, .50, -.56, .30, 36, .60, -.50, -.10, .4)):
        c = _shard('shard', r, top, low, belly, m, spin)
        e = group('g', [c])
        e.rotation_euler = (0, math.radians(tilt), 0)
        e.location = (x, y, z)
        o.append(e)
    face(o, .7)


ICONS = {
    'bosses': (bosses, {'small': True, 'glow': .35}),
    'quests': (quests, {}),
    'events': (events, {}),
    'roulette': (roulette, {'small': True}),
    'bonuses': (bonuses, {'glow': .25}),
}
