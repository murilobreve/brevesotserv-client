"""hp (the Hunt Points token) and rxp (the Rarity XP gem): the two currencies."""
from base import *
from base import _m
from grupo2 import crystal


def token(small=False, size=1.0):
    """The hunter's token: gold rim and four-pointed star on green enamel. Faces the front; also spills from the `points` sack."""
    gd = richgold(.22, .82)
    shine = polished('star', (1.0, .50, .07), (.60, .22, .02), (1.0, .72, .24), .34, .06, .02, .50)       # even: the star is one bright shape
    side = polished('side', (.90, .42, .06), (.28, .10, .01), (1.0, .72, .26), .28, .10, .03, .80)
    m, n_, l_, green = _m('enamel')
    green.inputs['Base Color'].default_value = (.0040, .0760, .0290, 1)
    green.inputs['Roughness'].default_value = .30
    green.inputs['Coat Weight'].default_value = .60
    green.inputs['Coat Roughness'].default_value = .06
    green.inputs['Specular IOR Level'].default_value = .0
    R, T, n = 1.0, .19, 240
    o = []
    # the side, reeded
    bm = bmesh.new()
    ridges = 0 if small else 44
    a_, b_ = [], []
    for i in range(n):
        a = 2 * math.pi * i / n
        r = R - .012 + (.016 * math.cos(ridges * a) if ridges else 0)
        a_.append(bm.verts.new((r * math.cos(a), -T + .03, r * math.sin(a))))
        b_.append(bm.verts.new((r * math.cos(a), T - .03, r * math.sin(a))))
    for i in range(n):
        bm.faces.new((a_[i], a_[(i + 1) % n], b_[(i + 1) % n], b_[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o.append(add('side', bm, side))
    # rim on both faces, then the enamel, a little domed so that light slides on it
    k = .77 if small else .81
    rim = [(k, -T + .075), (k + .025, -T - .010), (k + .065, -T - .038), (.95, -T - .038), (.995, -T - .010), (1.004, -T + .05), (.98, -T + .05), (k, -T + .075)]
    rot = (-math.pi / 2, 0, 0)
    for s in (1, -1):
        o.append(lathe('rim', [(r, z * s) for r, z in rim], gd, rot=rot, seg=128))
        o.append(lathe('enamel', [(0, s * (-T + .020))] + [((k + .02) * i / 10, s * (-T + .020 + .045 * (i / 10) ** 2)) for i in range(1, 11)], m, rot=rot, seg=96))
    st = star('star', 4, .74 if small else .70, .285 if small else .235, .13, shine, back=.0, bevel=.0)
    st.location, st.scale = (0, -T + .035, 0), (.92, 1, 1.05)
    o.append(st)
    e = group('token', o)
    e.scale = (size,) * 3
    return e


def hp(small):
    """The Hunt Points currency."""
    e = token(small)
    e.rotation_mode = 'QUATERNION'
    e.rotation_quaternion = (Matrix.Rotation(math.radians(-50), 3, 'Z') @ Matrix.Rotation(math.radians(-27), 3, 'X') @ Matrix.Rotation(math.radians(-6), 3, 'Y')).to_quaternion()
    return e


GEM = ((0, (.035, .004, .12)), (.26, (.090, .014, .34)), (.50, (.20, .040, .64)), (.72, (.36, .11, .90)), (.90, (.56, .27, 1.0)), (1, (.86, .68, 1.0)))


def rxp(small):
    """One brilliant, violet."""
    m = crystal('brilliant', GEM, .74, rough=.10, tone=True)
    m.node_tree.nodes['Principled BSDF'].inputs['Coat Weight'].default_value = .35
    n = 8
    bm = bmesh.new()
    tone = bm.faces.layers.float.new('tone')
    def rg(r, z, k, off):
        return [bm.verts.new((r * math.cos(2 * math.pi * (i + off) / k), r * math.sin(2 * math.pi * (i + off) / k), z)) for i in range(k)]
    tb, cr, gi = rg(.60, .43, n, .5), rg(.865, .225, n, 0), rg(1.0, .045, n * 2, 0)
    gl = rg(1.0, -.02, n * 2, 0)
    pv = rg(.50, -.60, n, 0)
    tip = bm.verts.new((0, 0, -1.18))
    rs = random.Random(12)
    def f(vs, t):
        bm.faces.new(vs)[tone] = t
    f(tb, -.10)
    N = 2 * n
    for i in range(n):
        j = (i + 1) % n
        # crown: cr[i] stands over gi[2i]; tb[i] lies between cr[i] and cr[i+1]
        f((tb[i - 1], tb[i], cr[i]), rs.uniform(-.10, .26))
        f((tb[i], cr[j], cr[i]), rs.uniform(-.22, .10))
        a, b, c = gi[2 * i], gi[(2 * i + 1) % N], gi[(2 * i + 2) % N]
        f((cr[i], b, a), rs.uniform(-.16, .20))
        f((cr[i], cr[j], b), rs.uniform(-.20, .16))
        f((cr[j], c, b), rs.uniform(-.16, .20))
        # pavilion
        a, b, c = gl[2 * i], gl[(2 * i + 1) % N], gl[(2 * i + 2) % N]
        f((a, b, pv[i]), rs.uniform(-.12, .30))
        f((b, c, pv[j]), rs.uniform(-.22, .16))
        f((b, pv[j], pv[i]), rs.uniform(-.30, .06))
        f((pv[i], pv[j], tip), rs.uniform(-.10, .34) if i % 2 else rs.uniform(-.30, .02))
    for i in range(N):
        f((gi[i], gi[(i + 1) % N], gl[(i + 1) % N], gl[i]), .22)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    g = add('gem', bm, m, bevel=.010, segments=2, smooth=False)
    e = group('gem', [g])
    e.rotation_mode = 'QUATERNION'
    e.rotation_quaternion = (Matrix.Rotation(math.radians(-24), 3, 'Z') @ Matrix.Rotation(math.radians(-4), 3, 'X') @ Matrix.Rotation(math.radians(4), 3, 'Y') @ Matrix.Rotation(math.radians(11), 3, 'Z')).to_quaternion()
    return e


ICONS = {
    'hp': (hp, {'small': True, 'sizes': (64,)}),
    'rxp': (rxp, {'glow': .18, 'sizes': (64,)}),
}
