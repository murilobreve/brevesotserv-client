"""market, opus, maestria, outfit, points."""
from base import *
from base import _m
from grupo6 import token


def _stripes(n, a, b, w=960, h=480):
    im = Image.new('RGB', (w, h), b)
    d = ImageDraw.Draw(im)
    for i in range(0, n, 2):
        d.rectangle((w * i / n, 0, w * (i + 1) / n - 1, h), fill=a)
    k = clouds(w, h, 80, 5)[..., None]
    return Image.fromarray(np.clip(np.asarray(im).astype(np.float32) * (.90 + .18 * k), 0, 255).astype(np.uint8))


def market(small):
    """A market stall with a striped awning."""
    wd = matte(wood(mid=(.26, .11, .042), light=(.48, .24, .10)))
    wz = matte(wood(axis='Z', mid=(.26, .11, .042), light=(.48, .24, .10)))
    n = 5 if small else 7
    cl = dull(printed('awning%d' % n, _stripes(n, (176, 14, 16), (244, 226, 190)), .7, .05, scale=16), .15)
    W, D = 1.78, 1.05
    o = []
    # the counter
    for i in range(3):
        o.append(box('front', (0, -D / 2 + .05, .14 + .19 * i), (W - .20, .07, .178), wd, .02))
        o.append(box('side', (-W / 2 + .12, 0, .14 + .19 * i), (.07, D - .12, .178), wd, .02))
    o.append(box('top', (0, -.02, .66), (W + .02, D + .10, .10), wd, .03))
    shade = dull(paint('shade', (.045, .022, .012), (.02, .01, .005), (.08, .04, .025), .9, 0), 0)
    o.append(box('back', (0, D / 2 - .02, 1.0), (W - .10, .05, 1.0), shade, .01))
    for x in (-1, 1):
        o.append(box('post', (x * (W / 2 - .07), -D / 2 + .04, .77), (.11, .11, 1.52), wz, .02))
        o.append(box('post', (x * (W / 2 - .07), D / 2 - .06, 1.10), (.10, .10, 1.40), wz, .02))
    o.append(box('side2', (W / 2 - .09, .04, 1.10), (.04, D - .16, .86), shade, .01))
    # the awning: falls to the front, then hangs in rounds
    zb, zf, yb, yf = 1.98, 1.50, D / 2 + .06, -D / 2 - .30
    Wa = W + .22
    def roof(u, v):
        t = 1 - v
        return ((u - .5) * Wa, yb + (yf - yb) * t, zb + (zf - zb) * t + .10 * math.sin(math.pi * t))
    def hang(u, v):
        t = 1 - v
        k = abs(math.sin(math.pi * u * n)) ** .55
        return ((u - .5) * Wa, yf - .015 - .03 * math.sin(math.pi * t), zf - t * (.15 + .16 * k))
    o.append(bent('roof', roof, n * 10, 16, .05, cl))
    o.append(bent('hang', hang, n * 16, 6, .05, cl))
    # goods: apples, oranges, something green
    for cx, col in ((-.52, ((.42, .012, .010), (.12, .004, .003), (.75, .06, .03))), (0, ((.80, .28, .02), (.35, .10, .005), (1, .50, .08))), (.52, ((.20, .38, .035), (.05, .12, .01), (.42, .62, .12)))):
        f = paint('fruit', *col, .3, .03)
        for dx, dy, dz in ((-.13, 0, 0), (.13, 0, 0), (0, -.02, .15), (0, -.16, -.02)):
            o.append(ball('fruit', (cx + dx, -.30 + dy, .83 + dz), .135, f))
    turn(o, (0, 0, 4), (0, 0, -1.02))


def _page(side):
    """A lit page: writing, brighter towards the spine."""
    W, H = 560, 720
    im = Image.new('RGB', (W * 2, H * 2), (246, 224, 176))
    d = ImageDraw.Draw(im)
    ink = (134, 74, 22)
    for i, w in enumerate((.68, .68, .60, .68, .42) if side < 0 else (.68, .62, .68, .68, .34)):
        y = H * 2 * (.17 + .148 * i)
        d.rounded_rectangle((W * 2 * .16, y, W * 2 * (.16 + w), y + 70), 30, fill=ink)
    im = im.resize((W, H), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32)
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    x = x / W if side > 0 else 1 - x / W                     # 0 at the spine
    k = np.clip(1.06 - .45 * x ** 1.6, 0, 1.2)[..., None]
    return Image.fromarray(np.clip(a * k, 0, 255).astype(np.uint8))


def opus(small):
    """An open spell book, lit by the sign that rises from it."""
    hide = dull(paint('hide', (.150, .012, .030), (.04, .003, .008), (.34, .04, .07), .42, .22, 8), .4)
    gd = goldy()
    edge = dull(paint('edge', (.74, .52, .26), (.35, .21, .09), (.95, .78, .50), .7, .1), .2)
    o = []
    W, H, T = 1.02, 1.34, .24
    rise = lambda t: T * (math.sin(math.pi * min(1, t * 1.02 + .05)) ** .6 * .85 + .25 * (1 - t))
    for s in (-1, 1):
        q = []
        pic = dull(printed('page%d' % s, _page(s), .7, .0, glow=.10), .15)
        def top(u, v, s=s):
            t = u if s > 0 else 1 - u
            return (s * t * W, (v - .5) * H, rise(t) + .012)
        q.append(bent('page', top, 40, 4, .012, pic))
        prof = [(s * i / 40 * W, rise(i / 40)) for i in range(41)] + [(s * W, 0), (0, 0)]
        q.append(plate('block', prof, H - .01, edge, 0, loc=(0, -H / 2 + .005, 0)))
        q.append(box('cover', (s * (W / 2 + .05), 0, -.045), (W + .14, H + .18, .075), hide, .03))
        for y in (-1, 1):
            q.append(box('corner', (s * (W + .02), y * (H / 2 + .00), -.042), (.26, .26, .105), gd, .035))
        e = group('half', q)
        e.rotation_euler = (0, math.radians(-s * 13), 0)              # both halves lift from the spine
        o.append(e)
    o.append(cyl('spine', (0, 0, -.06), .105, H + .18, hide, bevel=.02, rot=(math.pi / 2, 0, 0)))
    e = group('book', o)
    e.rotation_mode = 'QUATERNION'
    e.rotation_quaternion = (Matrix.Rotation(math.radians(-20), 3, 'Z') @ Matrix.Rotation(math.radians(34), 3, 'X')).to_quaternion()
    e.location = (0, 0, -.45)
    # the sign
    sun = fire('sign', .0, .0, 1.15, ((0, (.55, .10, .003)), (.35, (.98, .28, .012)), (.66, (1.0, .47, .05)), (.86, (1.0, .66, .18)), (1, (1.0, .90, .58))))
    st = heat(star('sign', 4, .56, .175, .16, sun, squeeze=.9, bevel=0), lambda x, y, z: 1.02 - 1.30 * math.hypot(x, z))
    f = face([st], 1)
    f.location = (-.10, -.30, .62)
    point((-.14, -.55, .50), 26, (1.0, .62, .18), .22)


def _leaf(L, w, mat, lift=.05):
    """A pointed leaf along +x, with a fold in the middle."""
    def f(u, v):
        t = u
        k = (math.sin(math.pi * t ** .8) ** .75) * w / 2 * (1 - .15 * t)
        y = (v - .5) * 2
        return (t * L, -.02 - lift * math.sin(math.pi * t) + abs(y) * k * -.42, y * k)
    return bent('leaf', f, 14, 6, .018, mat)


def maestria(small):
    """A gold star on a laurel."""
    gd = richgold(.26, .74)
    green = shades(dull(paint('laurel', (.060, .235, .030), (.012, .060, .008), (.17, .44, .07), .42, .12, 6), .4), .78, 1.30)
    o = []
    R = .84
    n = 5 if small else 7
    for s in (-1, 1):
        pts = []
        for i in range(31):
            a = math.radians(-96 + s * 0) if False else math.radians(270 + s * (4 + 142 * i / 30))
            pts.append((R * math.cos(a), .04, R * math.sin(a), .035 * (1 - .5 * i / 30)))
        o.append(tube('branch', pts, green))
        for i in range(n):
            a = 270 + s * (12 + 134 * (i + .35) / n)
            r = math.radians(a)
            along = a + s * 90
            for k in (-1, 1):
                L = (.50 if small else .43) * (1 - .20 * i / n)
                lf = _leaf(L, L * (.56 if small else .50), green)
                lf.rotation_euler = (0, -math.radians(along + k * 38), 0)
                lf.location = (R * math.cos(r), -.02 - .02 * k, R * math.sin(r))
                o.append(lf)
        lf = _leaf(.34, .17, green)
        a = 270 + s * 146
        lf.rotation_euler = (0, -math.radians(a + s * 90), 0)
        lf.location = (R * math.cos(math.radians(a)), 0, R * math.sin(math.radians(a)))
        o.append(lf)
    ro, ri, h = (.92, .41, .30) if small else (.82, .355, .28)
    st = star('star', 5, ro, ri, h, gd)
    st.location = (0, -.20, .06)
    o.append(st)
    o.append(rbox('knot', (0, -.06, -.86), (.30, .16, .20), gd, .06, 5))
    face(o, .9)


def outfit(small):
    """A knight's helmet with a red plume."""
    st, br = polished('plate', (.74, .78, .85), (.22, .25, .32), (1, 1, 1), .30, .12, .03, .80), goldy()
    dk = paint('dark', (.004, .004, .006), (.002, .002, .003), (.01, .01, .012), .8, 0)
    red = shades(dull(paint('feather', (.34, .008, .010), (.10, .002, .003), (.62, .04, .03), .55, .25, 12), .25), .80, 1.25)
    o = []
    prof = [(0, .86), (.18, .845), (.36, .78), (.50, .66), (.585, .50), (.62, .30), (.62, .05), (.60, -.20), (.57, -.42), (.60, -.56), (.70, -.68), (.72, -.72), (.66, -.72), (.0, -.70)]
    fine = [(max(0, r), z) for r, z in spline(prof[:11], 60)] + prof[11:]
    helm = lathe('helm', fine, st)
    helm.scale = (.94, 1.10, 1)
    o.append(helm)
    # the visor: a second skin that comes to a keel in front
    def vis(u, v):
        a = math.radians(-98 + 196 * u)
        keel = max(0, math.cos(a)) ** 3
        r = .655 + .20 * keel * math.sin(math.pi * (.15 + .75 * v)) ** 1.2
        z = -.46 + .98 * v
        return (r * math.sin(a) * .96, -r * math.cos(a) * 1.08, z)
    v = bent('visor', vis, 60, 30, .05, st)
    slit = rbox('slit', (0, -.75, .20), (1.06, .9, .115), None, .02, 2)
    cut(v, slit)
    o += [v, slit]
    o.append(ball('inside', (0, 0, .1), .60, dk, (.97, 1.12, .8)))
    for i in range(4):
        for s in (-1, 1):
            a = s * (13 + 10 * i)
            r = math.radians(a)
            k = .655 + .20 * math.cos(r) ** 3 * .93
            o.append(rbox('breath', (k * math.sin(r) * .96, -k * math.cos(r) * 1.08 - .01, -.16), (.060, .07, .28), dk, .02, 2, rot=(0, 0, r)))
    # gold: the ridge, the brow, the hinges, the collar
    o.append(bent('ridge', lambda u, v: ((v - .5) * .13, *_arc(u)), 40, 1, .07, br))
    def brow(z, h, out):
        return bent('brow', lambda u, v: tuple(c for c in _band(u, z + (v - .5) * h, out)), 60, 1, .05, br)
    o.append(brow(.335, .095, .02))
    for s in (-1, 1):
        o.append(cyl('hinge', (s * .64, -.02, .20), .13, .10, br, bevel=.03, rot=(0, math.pi / 2, 0)))
    o.append(lathe('collar', [(.60, -.60), (.70, -.66), (.745, -.72), (.745, -.78), (.66, -.78), (.60, -.60)], br))
    o[-1].scale = (.94, 1.10, 1)
    # the plume: falls behind
    rs = random.Random(3)
    for i in range(11):
        k = (i - 5) / 5
        P = [(.0, -.10, .80, .06), (.05 * k, -.06, 1.16, .15), (.17 * k, .26, 1.42 - .05 * abs(k), .19), (.26 * k, .74, 1.24 - .12 * abs(k), .19), (.30 * k, 1.05, .72 + rs.uniform(-.05, .05), .13), (.28 * k, 1.12 + .10 * (1 - abs(k)), .26 + rs.uniform(-.14, .14), .012)]
        o.append(tube('feather', [(x, y, z, max(.01, r)) for x, y, z, r in spline(P, 36)], red))
    o.append(cyl('socket', (0, -.10, .84), .13, .18, br, r2=.09, bevel=.02))
    turn(o, (0, 0, 34), (0, 0, -.25))


def _arc(u):
    a = math.radians(-8 + 150 * u)
    return (-math.cos(a) * .64 * 1.02, .30 + math.sin(a) * .575)


def _band(u, z, out):
    a = math.radians(-100 + 200 * u)
    keel = max(0, math.cos(a)) ** 3
    v = (z + .46) / .98
    r = .655 + .20 * keel * max(0, math.sin(math.pi * (.15 + .75 * v))) ** 1.2 + out
    return (r * math.sin(a) * .96, -r * math.cos(a) * 1.08, z)


def _token(loc, rot, r, small):
    """A token lying as its angles say (degrees; 0, 0, 0 faces the front)."""
    e = token(small, r)
    e.rotation_euler, e.location = tuple(math.radians(v) for v in rot), loc
    return e


def points(small):
    """A purse with the hunter's tokens coming out."""
    c = 1.45 if small else 1.0
    lt = dull(paint('leather', (.165 * c, .062 * c, .024 * c), (.030, .010, .004), (.36 * c, .165 * c, .070 * c), .46, .35, 7), .4)
    cord = goldy(.35)
    o = []
    prof = [(0, -.80), (.40, -.80), (.66, -.70), (.80, -.48), (.80, -.22), (.68, .06), (.48, .28), (.36, .40), (.34, .46), (.42, .58), (.56, .72), (.54, .74), (.40, .62), (.30, .50), (.0, .46)]
    seg = 96
    bm = bmesh.new()
    rows = []
    for r, z in [(max(0, a), b) for a, b in spline(prof, 70)]:
        w = max(0, min(1, (z + .35) / .75))                         # gathered towards the neck
        rows.append([bm.verts.new((r * (1 + .10 * w * math.cos(11 * t)) * math.cos(t), r * (1 + .10 * w * math.cos(11 * t)) * math.sin(t), z + .05 * w * math.sin(3 * t + 1) * (z > .5))) for t in (2 * math.pi * i / seg for i in range(seg))])
    for a, b in zip(rows, rows[1:]):
        for i in range(seg):
            bm.faces.new((a[i], a[(i + 1) % seg], b[(i + 1) % seg], b[i]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o.append(add('purse', bm, lt))
    o.append(ring('cord', .385, .062, cord, (0, 0, .43), (-math.pi / 2, 0, 0)))
    if small:
        o.append(_token((-.10, -.10, .80), (-10, 4, -20), .40, True))
        o.append(_token((.60, -1.16, -.36), (-20, 8, -28), .56, True))
    else:
        o.append(_token((-.17, -.12, .82), (-12, -6, -26), .36, False))
        o.append(_token((.20, .06, .80), (-6, 14, -6), .34, False))
        o.append(_token((.54, -1.10, -.40), (-22, 8, -30), .50, False))
    turn(o, (0, 0, 0))


ICONS = {
    'market': (market, {'small': True}),
    'opus': (opus, {'glow': .35}),
    'maestria': (maestria, {'small': True}),
    'outfit': (outfit, {}),
    'points': (points, {'small': True}),
}
