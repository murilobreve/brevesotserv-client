"""ranking, today (calendar), season (hourglass), feats, wiki. The compass is a spare: nothing uses it."""
from base import *
from base import _m


def ranking(small):
    """The gold cup."""
    gd = richgold(.20, .72)
    base = paint('ebony', (.060, .018, .012), (.02, .006, .004), (.16, .06, .04), .22, .04)
    o = []
    k = 1.18 if small else 1.0
    prof = [(0, -.60), (.40, -.60), (.42, -.55), (.36, -.50), (.20, -.42), (.12 * k, -.30), (.11 * k, -.20), (.21, -.13), (.21, -.07), (.13 * k, -.01), (.22, .06), (.46, .20), (.61, .42), (.67, .68), (.70, .92), (.77, .985), (.77, 1.03), (.70, 1.04), (.64, .96), (.60, .70), (.50, .42), (0, .22)]
    o.append(lathe('cup', prof, gd))
    for s in (-1, 1):
        P = [(.64, .84), (.86, .93), (1.05, .78), (1.02, .50), (.80, .27), (.50, .20)]
        o.append(tube('handle', [(s * x, 0, z, .088 * k) for x, z in spline(P, 40)], gd))
    o.append(cyl('foot', (0, 0, -.72), .50, .22, base, r2=.46, bevel=.035))
    o.append(cyl('foot2', (0, 0, -.90), .62, .18, base, bevel=.035))
    o.append(cyl('line', (0, 0, -.815), .54, .035, gd, bevel=.012))
    red = gem((.62, .0, .012), .55)
    if not small:
        st = star('star', 5, .29, .125, .08, gd, back=.05, bevel=.008)
        st.location, st.rotation_euler = (0, -.665, .60), (math.radians(9), 0, 0)
        o.append(turn([st], (0, 0, -14)))
    return turn(o, (0, 0, 0))


def glass(name='glass', tint=(.50, .76, .95)):
    """Clear in the middle, bright at the edge: on a dark window you see its outline."""
    m, n, l, b = _m(name)
    b.inputs['Base Color'].default_value = (*tint, 1)
    b.inputs['Roughness'].default_value = .04
    b.inputs['Coat Weight'].default_value = 1
    lw = n.new('ShaderNodeLayerWeight')
    lw.inputs[0].default_value = .45
    r = n.new('ShaderNodeValToRGB')
    r.color_ramp.elements[0].position, r.color_ramp.elements[0].color = .10, (.05, .05, .05, 1)
    r.color_ramp.elements[1].position, r.color_ramp.elements[1].color = .85, (.85, .85, .85, 1)
    l.new(lw.outputs['Facing'], r.inputs[0])
    l.new(r.outputs[0], b.inputs['Alpha'])
    b.inputs['Emission Color'].default_value = (*tint, 1)
    b.inputs['Emission Strength'].default_value = .10
    return m


def season(small):
    """An hourglass with gold sand: the season ends on a date."""
    wd = dull(paint('mahogany', (.125, .034, .016), (.03, .008, .004), (.30, .092, .040), .8, .15, 6), .0)
    gd = goldy()
    sand = dull(paint('sand', (.74, .335, .012), (.40, .15, .005), (.94, .52, .05), .75, .5, 22), .10)
    n = sand.node_tree
    pb = n.nodes['Principled BSDF']
    n.links.new(pb.inputs['Base Color'].links[0].from_socket, pb.inputs['Emission Color'])
    pb.inputs['Emission Strength'].default_value = .16
    gl = glass()
    o = []
    for s in (-1, 1):
        o.append(cyl('plate', (0, 0, s * .90), .88, .20, wd, bevel=.06))
        o.append(cyl('ringp', (0, 0, s * .775), .70, .08, gd, bevel=.03))
    for a in (30, 150, 270):
        r = math.radians(a)
        x, y = .73 * math.cos(r), .73 * math.sin(r)
        if a == 270 and small:
            continue
        o.append(lathe('post', [(.0, -.84), (.085, -.84), (.085, -.70), (.055, -.62), (.055, -.12), (.095, -.07), (.095, .07), (.055, .12), (.055, .62), (.085, .70), (.085, .84), (0, .84)], gd, loc=(x, y, 0), seg=24))
    P = [(.44, -.76), (.59, -.60), (.61, -.40), (.42, -.17), (.085, 0), (.42, .17), (.61, .40), (.59, .60), (.44, .76)]
    o.append(lathe('bulbs', [(max(.05, r), z) for r, z in spline(P, 60)], gl))
    # sand below: a heap; above: what is left, with a hollow
    low = [(0, -.13), (.14, -.21), (.36, -.36), (.565, -.48), (.565, -.60), (.43, -.74), (0, -.74)]
    o.append(lathe('heap', low, sand))
    up = [(0, .02), (.06, .03), (.39, .185), (.52, .31), (.48, .345), (.24, .30), (0, .25)]
    o.append(lathe('rest', up, sand))
    o.append(cyl('stream', (0, 0, -.06), .030, .22, sand, bevel=0))
    turn(o, (0, 0, 20))


def today(small):
    """A tear-off calendar with a sun on today's page."""
    red = dull(paint('band', (.44, .010, .012), (.14, .003, .004), (.68, .05, .04), .40, .06, 6), .35)
    page = dull(paint('page', (.84, .81, .73), (.52, .46, .36), (.95, .93, .87), .7, .04, 6), .15)
    leaves = dull(paint('leaves', (.62, .57, .48), (.30, .25, .18), (.82, .77, .67), .8, .05, 6), .1)
    gd = richgold(.22)
    sun = polished('sun', (1.0, .33, .015), (.62, .16, .005), (1.0, .56, .08), .32, .06, .02, .30)
    o = []
    W, H, T = 1.66, 1.62, .26
    # the block of days, the page of today over it: its foot comes away
    for i in range(4):
        o.append(rbox('leaf', (.012 * (i % 2), -T / 2 + .035 + i * .065, -.02 - .012 * (i % 2)), (W - .02, .052, H - .02), leaves, .012, 2))
    def sheet_(u, v):
        t = max(0, (u + 1.15 * (1 - v) - 1.56) / .59)                # only the free corner comes away
        return ((u - .5) * W - .05 * t ** 2, -T / 2 - .02 - .40 * t ** 1.6, (v - .5) * H + .20 * t ** 1.7)
    o.append(bent('page', sheet_, 24, 40, .022, page))
    # the red head and its rings
    top = H / 2
    h = .50 if small else .44
    o.append(rbox('band', (0, -.01, top - h / 2 + .10), (W + .10, T + .13, h), red, .07, 5))
    for s in (-1, 1):
        o.append(rbox('hole', (s * .43, -T / 2 - .082, top - .02), (.17, .03, .12), paint('dark', (.02, .004, .004), (.01, .002, .002), (.04, .01, .01), .8, 0), .012, 3))
        g = ring('ring', .205, .072 if small else .058, gd, (s * .43, -T / 2 - .02, top + .12), (0, 0, math.pi / 2))
        o.append(g)
    # the sun
    k = 1.08 if small else .96
    z = -.17
    y = -T / 2 - .095
    r_ = star('rays', 8, .58 * k, .30 * k, .08, sun, back=.02, bevel=.008)
    r_.location = (0, y, z)
    o.append(r_)
    d = ball('disc', (0, y - .02, z), .27 * k, sun, (1, .42, 1))
    o.append(d)
    face(o, .62)


def _rose(plain=False):
    S = 1024
    im = Image.new('RGB', (S, S), (22, 62, 150))
    d = ImageDraw.Draw(im)
    c = S / 2
    cream, gold_ = (214, 160, 70), (226, 164, 58)
    d.ellipse((c - 440, c - 440, c + 440, c + 440), outline=gold_, width=16)
    for i in range(24):
        a = 2 * math.pi * i / 24
        r0, w = (380, 18) if i % 6 == 0 else (404, 10)
        d.line([(c + r0 * math.sin(a), c - r0 * math.cos(a)), (c + 440 * math.sin(a), c - 440 * math.cos(a))], fill=gold_, width=w)
    def ray(a, R, w, c1, c2):
        t, q = (math.sin(a), -math.cos(a)), (math.cos(a), math.sin(a))
        tip, base_ = (c + R * t[0], c + R * t[1]), w
        k = .30 * R
        l_ = (c + t[0] * k * .55 - q[0] * w, c + t[1] * k * .55 - q[1] * w)
        r_ = (c + t[0] * k * .55 + q[0] * w, c + t[1] * k * .55 + q[1] * w)
        d.polygon([tip, l_, (c, c)], fill=c1)
        d.polygon([tip, r_, (c, c)], fill=c2)
    for i in range(0 if plain else 4):
        ray(math.pi / 4 + i * math.pi / 2, 280, 56, (70, 118, 206), (44, 86, 176))
    for i in range(0 if plain else 4):
        ray(i * math.pi / 2, 372, 70, cream, (150, 98, 34))
    y, x = np.mgrid[0:S, 0:S].astype(np.float32) / S - .5
    r = np.hypot(x, y)[..., None] * 2
    a = np.asarray(im).astype(np.float32) * (1.10 - .40 * np.clip(r, 0, 1) ** 3)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def compass(small):
    """A compass: brass and blue enamel."""
    br = brass(.24)
    en = printed('rose%d' % small, _rose(small), .20, .0, coat=.6)
    red = paint('needle', (.62, .012, .012), (.2, .003, .003), (.95, .10, .07), .25, .02)
    wh = paint('needle2', (.86, .84, .78), (.4, .38, .33), (1, 1, .96), .25, .02)
    o = []
    R = .84
    pts = [(R * math.cos(2 * math.pi * i / 90), R * math.sin(2 * math.pi * i / 90)) for i in range(90)]
    f = plate('dial', pts, .10, en, 0, loc=(0, -.03, 0))
    lay(f)
    o.append(f)
    o.append(lathe('case', [(.79, .02), (.82, -.12), (.88, -.20), (.98, -.20), (1.04, -.13), (1.05, .02), (1.0, .18), (.70, .26), (0, .26)], br, rot=(-math.pi / 2, 0, 0)))
    # the needle: two long roofs
    def half(m, up):
        bm = bmesh.new()
        L, w, h = .76, .22 if small else .165, .09
        v = [bm.verts.new(p) for p in ((-w, 0, 0), (w, 0, 0), (0, 0, up * L), (0, -h, 0), (0, -h * .25, up * L * .98))]
        for q in ((0, 3, 4, 2), (3, 1, 2, 4), (0, 1, 3)):
            bm.faces.new([v[i] for i in q])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        return add('needle', bm, m, smooth=False)
    nd = [half(red, 1), half(wh, -1)]
    nd.append(ball('pin', (0, -.08, 0), .115, br, (1, .6, 1)))
    e = group('needles', nd)
    e.location, e.rotation_euler = (0, -.13, 0), (0, math.radians(32), 0)
    o.append(e)
    o.append(cyl('neck', (0, .02, 1.06), .15, .14, br, bevel=.03))
    o.append(ring('loop', .125, .052, br, (0, .02, 1.21)))
    face(o, .85, 0)


def feats(small):
    """A medal on a blue ribbon."""
    gd = richgold(.22, .80)
    W, H = 256, 512
    def silk():
        im = Image.new('RGB', (W, H), (24, 66, 178))
        d = ImageDraw.Draw(im)
        d.rectangle((W * .39, 0, W * .61, H), fill=(232, 236, 244))
        y, x = np.mgrid[0:H, 0:W].astype(np.float32)
        k = (1.04 + .07 * np.sin(y / 5) + .10 * np.sin(x / W * math.pi * 2 + .6))[..., None]
        return Image.fromarray(np.clip(np.asarray(im).astype(np.float32) * k, 0, 255).astype(np.uint8))
    sk = dull(printed('silk', silk(), .45, .0), .35)
    o = []
    w = .27
    for s, y in ((1, .06), (-1, -.02)):
        a, b = Vector((s * .54, 0, .92)), Vector((-s * .10, 0, -.16))
        t = (b - a).normalized()
        q = Vector((-t.z, 0, t.x))
        if q.x < 0:
            q = -q
        def strap(u, v, a=a, b=b, q=q, y=y, s=s):
            p = b + (a - b) * v + q * ((u - .5) * 2 * w)
            z = p.z
            if v > .999:
                z = .92
            return (p.x, y - .05 * math.sin(math.pi * v) - .02 * math.cos((u - .5) * math.pi), z)
        o.append(bent('strap', strap, 10, 24, .05, sk))
    o.append(rbox('clasp', (0, -.04, .92), (1.66, .18, .19), gd, .05, 4))
    c = Vector((0, -.12, -.42))
    n, R = 12, .70
    pts = []
    for i in range(n * 10):
        a = 2 * math.pi * i / (n * 10)
        r = R * (1 + .055 * math.cos(n * a))
        pts.append((r * math.cos(a), r * math.sin(a)))
    m = [plate('disc', pts, .16, gd, .035)]
    m.append(ring('rim', R * .80, .045, gd, (0, -.005, 0)))
    st = star('star', 5, .47, .20, .13, gd, bevel=.012)
    st.location = (0, -.015, -.01)
    m.append(st)
    m.append(rbox('eye', (0, .02, R + .06), (.30, .13, .20), gd, .05, 4))
    e = group('medal', m)
    e.location = c
    o.append(e)
    face(o, .8, 0)


def wiki(small):
    """A closed book, blue leather and gold."""
    hide = dull(paint('blue hide', (.016, .062, .260), (.004, .015, .07), (.06, .17, .50), .40, .22, 8), .45)
    gd = richgold()
    W, H, T = 1.40, 1.86, .46
    y, x = np.mgrid[0:256, 0:64].astype(np.float32)
    leaves = np.clip(np.array((238, 214, 164), np.float32) * (.90 + .14 * np.sin(x[..., None] * 1.1)), 0, 255).astype(np.uint8)
    paper = dull(paint('leaves', (.80, .62, .36), (.38, .25, .11), (.96, .84, .58), .7, .1), .2)
    o = []
    o.append(rbox('front', (.02, -T / 2, 0), (W, .085, H), hide, .03, 4))
    o.append(rbox('back', (.02, T / 2, 0), (W, .085, H), hide, .03, 4))
    o.append(box('block', (.0, 0, 0), (W - .12, T - .05, H - .13), paper, .01))
    # the back of the book, round, with raised bands
    prof = [(math.cos(a) * (T / 2 + .042), math.sin(a)) for a in (math.radians(-90 + 180 * i / 24) for i in range(25))]
    def spine(z0, z1, k, mat):
        pts = [(-W / 2 + .03 - (.17 + k) * math.cos(a), (T / 2 + .042 + k) * math.sin(a)) for a in (math.radians(-90 + 7.5 * i) for i in range(25))]
        bm = bmesh.new()
        f = bm.faces.new([bm.verts.new((px, py, z0)) for px, py in pts])
        r = bmesh.ops.extrude_face_region(bm, geom=[f])
        bmesh.ops.translate(bm, vec=(0, 0, z1 - z0), verts=[v for v in r['geom'] if isinstance(v, bmesh.types.BMVert)])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        return add('spine', bm, mat, bevel=.02)
    o.append(spine(-H / 2, H / 2, 0, hide))
    for z in (-.62, .62):
        o.append(spine(z - .055, z + .055, .028, gd))
    # gold on the cover
    f = -T / 2 - .05
    for sz in (-1, 1):
        cx, cz = .02 + W / 2, sz * (H / 2)
        tri = [(cx + .03, cz + sz * .03), (cx - .42, cz + sz * .03), (cx + .03, cz - sz * .42)]
        o.append(plate('corner', tri, .15, gd, .035, loc=(0, f - .03, 0)))
        o.append(plate('corner', tri, .15, gd, .035, loc=(0, -f - .12, 0)))
    st = star('st', 4, .56, .20, .13, gd, squeeze=.86, bevel=.012)
    em = [st, ring('halo', .37, .045, gd, (0, .02, 0))]
    e = group('emblem', em)
    e.location = (-.02, f - .02, 0)
    o.append(e)
    e = group('book', o)
    e.rotation_mode = 'QUATERNION'
    e.rotation_quaternion = (Matrix.Rotation(math.radians(-24), 3, 'Z') @ Matrix.Rotation(math.radians(14), 3, 'X') @ Matrix.Rotation(math.radians(-30), 3, 'Z')).to_quaternion()


ICONS = {
    'ranking': (ranking, {'small': True}),
    'today': (today, {'small': True}),
    'season': (season, {'small': True}),
    'feats': (feats, {}),
    'wiki': (wiki, {}),
}
