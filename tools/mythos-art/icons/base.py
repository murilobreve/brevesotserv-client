"""What the icons share, on top of kit.py: shapes for bent sheets, printed pictures, blades, and the way to the final sizes.

Every icon is a function in one of the grupo*.py files. To redo one: python fazer.py NAME [NAME ...]   (README.md)
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(1, os.path.dirname(HERE))           # kit.py is one folder up
from kit import *
import random
from PIL import ImageDraw

BIG, FINAL, TEX = HERE + '/big', HERE + '/final', HERE + '/tex'      # the renders, the icons, the pictures laid on cloth and paper
for d_ in (BIG, FINAL, TEX):
    os.makedirs(d_, exist_ok=True)


def studio(k=1.0):
    """A soft box over the camera that only shiny things see: metal gets a bright side, a dark side and a slope between them."""
    w = bpy.context.scene.world.node_tree
    n, l = w.nodes, w.links
    bg = next(x for x in n if x.bl_idname == 'ShaderNodeBackground')
    old = bg.inputs[0].links[0].from_socket
    tc = n.new('ShaderNodeTexCoord')
    lp = n.new('ShaderNodeLightPath')
    last = old
    for elev, turn_, lo, hi, col in ((60, -24, .45, .93, (1.25, 1.20, 1.10)), (14, 48, .86, .99, (.45, .60, .85))):
        e, a = math.radians(elev), math.radians(turn_)
        d = n.new('ShaderNodeVectorMath')
        d.operation = 'DOT_PRODUCT'
        d.inputs[1].default_value = (math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))
        l.new(tc.outputs['Generated'], d.inputs[0])
        mr = n.new('ShaderNodeMapRange')
        mr.interpolation_type = 'SMOOTHSTEP'
        mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = lo, hi
        l.new(d.outputs['Value'], mr.inputs['Value'])
        mu = n.new('ShaderNodeMath')
        mu.operation = 'MULTIPLY'
        l.new(mr.outputs[0], mu.inputs[0])
        l.new(lp.outputs['Is Glossy Ray'], mu.inputs[1])
        mx = n.new('ShaderNodeMix')
        mx.data_type, mx.blend_type = 'RGBA', 'ADD'
        l.new(mu.outputs[0], mx.inputs[0])
        l.new(last, mx.inputs[6])
        mx.inputs[7].default_value = (*(c * k for c in col), 1)
        last = mx.outputs[2]
    l.new(last, bg.inputs[0])


def rbox(name, loc, size, mat, r=.1, seg=6, rot=(0, 0, 0)):
    """A box with really round edges."""
    o = box(name, loc, size, mat, r, rot)
    o.modifiers['b'].segments = seg
    return o


def face(objects, k=1.0, spin=0, loc=(0, 0, 0), kz=None):
    """Turns things towards the camera (k=1: straight at it), so that flat ones show their face. spin: in their own plane."""
    e = group('face', objects)
    e.rotation_mode = 'QUATERNION'
    m = Matrix.Rotation(math.radians(-24 * (k if kz is None else kz)), 3, 'Z') @ Matrix.Rotation(math.radians(-17 * k), 3, 'X') @ Matrix.Rotation(math.radians(spin), 3, 'Y')
    e.rotation_quaternion = m.to_quaternion()
    e.location = loc
    return e


def turn(objects, rot=(0, 0, 0), loc=(0, 0, 0), pivot=(0, 0, 0)):
    e = group('turn', objects, pivot)
    e.rotation_euler = tuple(math.radians(v) for v in rot)
    e.location = Vector(pivot) + Vector(loc)
    return e


def bent(name, f, nu, nv, thick, mat, loc=(0, 0, 0), rot=(0, 0, 0)):
    """A sheet: f(u, v) gives the point; u and v also place a printed picture on it (v=1 is the top)."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new('uv')
    vs = [[bm.verts.new(f(i / nu, j / nv)) for i in range(nu + 1)] for j in range(nv + 1)]
    for j in range(nv):
        for i in range(nu):
            fc = bm.faces.new((vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i]))
            for lp, (a, b) in zip(fc.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lp[uv].uv = (a / nu, b / nv)
    o = add(name, bm, mat, loc=loc, rot=rot)
    if thick:
        s = o.modifiers.new('s', 'SOLIDIFY')
        s.thickness, s.offset = thick, 0
    return o


def lay(o):
    """Lays the picture of the material on the front of a plate, from edge to edge."""
    me = o.data
    uv = me.uv_layers.new(name='uv') if not me.uv_layers else me.uv_layers[0]
    xs, zs = [v.co.x for v in me.vertices], [v.co.z for v in me.vertices]
    x0, x1, z0, z1 = min(xs), max(xs), min(zs), max(zs)
    for lp in me.loops:
        c = me.vertices[lp.vertex_index].co
        uv.data[lp.index].uv = ((c.x - x0) / (x1 - x0), (c.z - z0) / (z1 - z0))
    return o


def tube(name, pts, mat, seg=20, cap=True):
    """A round bar along points (x, y, z, radius)."""
    bm = bmesh.new()
    rings = []
    n = len(pts)
    P = [Vector(p[:3]) for p in pts]
    up = None
    for i in range(n):
        d = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized()
        if up is None:
            up = Vector((0, 0, 1)) if abs(d.z) < .9 else Vector((0, 1, 0))
        a = d.cross(up).normalized()
        b = a.cross(d).normalized()
        up = b
        rings.append([bm.verts.new(P[i] + (a * math.cos(2 * math.pi * k / seg) + b * math.sin(2 * math.pi * k / seg)) * pts[i][3]) for k in range(seg)])
    for a, b in zip(rings, rings[1:]):
        for k in range(seg):
            bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k]))
    if cap:
        bm.faces.new(rings[0])
        bm.faces.new(rings[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return add(name, bm, mat)


def ring(name, r, thick, mat, loc=(0, 0, 0), rot=(0, 0, 0), flat=1.0):
    """A torus whose hole faces the front."""
    prof = []
    for i in range(25):
        a = 2 * math.pi * i / 24
        prof.append((r + math.cos(a) * thick, math.sin(a) * thick * flat))
    o = lathe(name, prof, mat, loc=loc, rot=(rot[0] + math.pi / 2, rot[1], rot[2]))
    return o


def disc(name, loc, r, h, mat, bevel=.02, seg=72, r2=None):
    """A coin that faces the front."""
    return cyl(name, loc, r, h, mat, r2=r2, bevel=bevel, rot=(math.pi / 2, 0, 0), seg=seg)


def polished(name, base, dark, light, rough=.26, dirt=.14, bump=.04, full=1.0):
    """Metal for small pictures: the kit's, but clean."""
    m = metal(name, base, dark, light, rough, bump, 3.5)
    n = m.node_tree.nodes
    for x in n:
        if x.bl_idname == 'ShaderNodeMix':
            x.inputs[0].default_value = dirt
    n['Principled BSDF'].inputs['Metallic'].default_value = full
    return m


def brass(rough=.27):
    return polished('brass', (.88, .47, .12), (.34, .13, .02), (1.0, .78, .38), rough)


def goldy(rough=.24, full=1.0):
    return polished('goldy', (1.0, .58, .13), (.45, .19, .03), (1.0, .84, .42), rough, full=full)


def richgold(rough=.25, full=.76):
    """Gold for big round or flat faces: keeps its colour where the plain metal would mirror the dark room."""
    return polished('rich gold', (1.0, .47, .06), (.45, .17, .02), (1.0, .72, .24), rough, .10, .03, full)


def steel(rough=.27):
    return polished('steel', (.66, .70, .77), (.14, .16, .22), (.98, .99, 1.0), rough)


def shades(m, lo=.72, hi=1.25):
    """Every object with this material gets its own shade of it (tiles, stones, leaves)."""
    n, l = m.node_tree.nodes, m.node_tree.links
    b = n['Principled BSDF']
    src = b.inputs['Base Color'].links[0].from_socket
    info, mr, hsv = n.new('ShaderNodeObjectInfo'), n.new('ShaderNodeMapRange'), n.new('ShaderNodeHueSaturation')
    mr.inputs['To Min'].default_value, mr.inputs['To Max'].default_value = lo, hi
    l.new(info.outputs['Random'], mr.inputs['Value'])
    l.new(mr.outputs[0], hsv.inputs['Value'])
    l.new(src, hsv.inputs['Color'])
    l.new(hsv.outputs[0], b.inputs['Base Color'])
    return m


def solid(o):
    """Makes the modifiers real, so that the points can be painted."""
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    o.modifiers.clear()
    o.data = me
    return o


def cut(o, cutter):
    """Takes the shape of `cutter` out of `o`."""
    m = o.modifiers.new('cut', 'BOOLEAN')
    m.operation, m.object, m.solver = 'DIFFERENCE', cutter, 'EXACT'
    cutter.hide_render = True
    return o


FIRE = ((0, (.20, .006, .002)), (.22, (.62, .035, .004)), (.46, (.98, .19, .010)), (.68, (1.0, .43, .03)), (.84, (1.0, .70, .16)), (1, (1.0, .93, .62)))
CYAN = ((0, (.0, .03, .07)), (.30, (.0, .16, .34)), (.60, (.0, .52, .86)), (.82, (.10, .85, 1.0)), (1, (.72, 1.0, 1.0)))


def fire(name='fire', edge=.55, noise=.16, strength=1.0, stops=FIRE):
    """Burning things: the point attribute `heat` (1 white hot, 0 dark red), cooler towards the edges."""
    m, n, l, b = _m(name)
    at = n.new('ShaderNodeAttribute')
    at.attribute_name = 'heat'
    lw = n.new('ShaderNodeLayerWeight')
    lw.inputs[0].default_value = .5
    no = n.new('ShaderNodeTexNoise')
    no.inputs['Scale'].default_value = 2.6
    no.inputs['Detail'].default_value = 3
    no.inputs['Distortion'].default_value = 1.2
    tc = n.new('ShaderNodeTexCoord')
    l.new(tc.outputs['Object'], no.inputs['Vector'])
    def math_(op, a, c):
        x = n.new('ShaderNodeMath')
        x.operation = op
        for i, v in enumerate((a, c)):
            if isinstance(v, (int, float)):
                x.inputs[i].default_value = v
            else:
                l.new(v, x.inputs[i])
        return x.outputs[0]
    e = math_('MULTIPLY', math_('POWER', lw.outputs['Facing'], 1.6), edge)
    h = math_('SUBTRACT', at.outputs['Fac'], e)
    h = math_('ADD', h, math_('MULTIPLY', math_('SUBTRACT', no.outputs[0], .5), noise))
    r = n.new('ShaderNodeValToRGB')
    el = r.color_ramp.elements
    el[0].position, el[0].color = stops[0][0], (*stops[0][1], 1)
    el[1].position, el[1].color = stops[-1][0], (*stops[-1][1], 1)
    for q, c in stops[1:-1]:
        x = el.new(q)
        x.color = (*c, 1)
    l.new(h, r.inputs[0])
    b.inputs['Base Color'].default_value = (0, 0, 0, 1)
    b.inputs['Specular IOR Level'].default_value = 0
    b.inputs['Roughness'].default_value = 1
    l.new(r.outputs[0], b.inputs['Emission Color'])
    b.inputs['Emission Strength'].default_value = strength
    return m


def graded(name, stops, rough=.5, noise=.10, bump=.12, spec=.3, scale=6, edge=0.0, ao=0.0, reach=.45):
    """Not shining by itself: the colour runs along the point attribute `heat` (0 to 1)."""
    m, n, l, b = _m(name)
    at = n.new('ShaderNodeAttribute')
    at.attribute_name = 'heat'
    no = n.new('ShaderNodeTexNoise')
    no.inputs['Scale'].default_value = scale
    no.inputs['Detail'].default_value = 5
    tc = n.new('ShaderNodeTexCoord')
    l.new(tc.outputs['Object'], no.inputs['Vector'])
    x = n.new('ShaderNodeMath')
    x.operation = 'MULTIPLY_ADD'
    l.new(no.outputs[0], x.inputs[0])
    x.inputs[1].default_value = noise
    l.new(at.outputs['Fac'], x.inputs[2])
    if edge:
        geo = n.new('ShaderNodeNewGeometry')
        y = n.new('ShaderNodeMath')
        y.operation = 'MULTIPLY_ADD'
        l.new(geo.outputs['Pointiness'], y.inputs[0])
        y.inputs[1].default_value = edge
        y.inputs[2].default_value = -edge / 2
        z = n.new('ShaderNodeMath')
        l.new(x.outputs[0], z.inputs[0])
        l.new(y.outputs[0], z.inputs[1])
        x = z
    if ao:                                     # darker where little light gets in: teeth, sockets, folds
        oc = n.new('ShaderNodeAmbientOcclusion')
        oc.inputs['Distance'].default_value = reach
        oc.samples = 8
        w = n.new('ShaderNodeMath')
        w.operation = 'MULTIPLY_ADD'
        l.new(oc.outputs['AO'], w.inputs[0])
        w.inputs[1].default_value = ao
        w.inputs[2].default_value = 1 - ao
        z = n.new('ShaderNodeMath')
        z.operation = 'MULTIPLY'
        l.new(x.outputs[0], z.inputs[0])
        l.new(w.outputs[0], z.inputs[1])
        x = z
    r = n.new('ShaderNodeValToRGB')
    el = r.color_ramp.elements
    el[0].position, el[0].color = stops[0][0], (*stops[0][1], 1)
    el[1].position, el[1].color = stops[-1][0], (*stops[-1][1], 1)
    for q, c in stops[1:-1]:
        e = el.new(q)
        e.color = (*c, 1)
    l.new(x.outputs[0], r.inputs[0])
    l.new(r.outputs[0], b.inputs['Base Color'])
    bp = n.new('ShaderNodeBump')
    bp.inputs['Strength'].default_value = bump
    bp.inputs['Distance'].default_value = .02
    l.new(no.outputs[0], bp.inputs['Height'])
    l.new(bp.outputs[0], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = rough
    b.inputs['Specular IOR Level'].default_value = spec
    return m


def spline(P, N):
    """A smooth line through the points (any number of values each)."""
    c = [np.array(p, float) for p in P]
    out = []
    for i in range(N + 1):
        t = i / N * (len(c) - 1)
        k = min(int(t), len(c) - 2)
        f = t - k
        p0, p1, p2, p3 = c[max(k - 1, 0)], c[k], c[k + 1], c[min(k + 2, len(c) - 1)]
        out.append(tuple(.5 * ((2 * p1) + (p2 - p0) * f + (2 * p0 - 5 * p1 + 4 * p2 - p3) * f * f + (3 * p1 - p0 - 3 * p2 + p3) * f ** 3)))
    return out


def heat(o, f):
    """Sets how hot each point is: f(x, y, z) in the object's own space."""
    a = o.data.attributes.new('heat', 'FLOAT', 'POINT')
    for v in o.data.vertices:
        a.data[v.index].value = f(*v.co)
    return o


def glow_picture(name, w, h, inner, outer, centre=(.5, .4), reach=.75):
    """Light that is brighter where the lamp is."""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.clip(np.hypot((x / w - centre[0]) * w / max(w, h), (1 - y / h - centre[1]) * h / max(w, h)) / reach, 0, 1)[..., None]
    a = np.array(inner, np.float32) * (1 - d) + np.array(outer, np.float32) * d
    return Image.fromarray(a.astype(np.uint8))


def clouds(w, h, cell, seed=1, octaves=4):
    """Soft noise from 0 to 1 (a numpy picture)."""
    rs = np.random.RandomState(seed)
    a, k, tot = np.zeros((h, w), np.float32), 1.0, 0
    for _ in range(octaves):
        g = rs.rand(max(2, int(h / cell) + 2), max(2, int(w / cell) + 2)).astype(np.float32)
        a += k * np.asarray(Image.fromarray(g, 'F').resize((w, h), Image.BICUBIC))
        tot += k
        k, cell = k * .5, max(2, cell / 2)
    return np.clip(a / tot, 0, 1)


def old_paper(w=256, h=256, base=(238, 212, 164), dark=(156, 104, 54), edge=.05, stain=.30, seed=3, sides='x'):
    """Parchment: warm, a little stained, brown at the edges."""
    n = clouds(w, h, 60, seed)
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    dx = np.minimum(x, w - 1 - x) / w
    dy = np.minimum(y, h - 1 - y) / h
    d = dx if sides == 'x' else np.minimum(dx, dy * h / w)
    e = np.clip(1 - d / (edge * (.5 + n)), 0, 1)
    k = np.clip(e * .85 + stain * np.clip((n - .45) * 3, 0, 1), 0, 1)[..., None]
    a = np.array(base, np.float32) * (1 - k) + np.array(dark, np.float32) * k
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def lamp_picture(name, im, strength):
    """A picture that shines by itself."""
    p = f'{TEX}/{name}.png'
    im.save(p)
    m, n, l, b = _m(name)
    t = n.new('ShaderNodeTexImage')
    t.image = bpy.data.images.load(p, check_existing=False)
    b.inputs['Base Color'].default_value = (0, 0, 0, 1)
    b.inputs['Roughness'].default_value = .3
    l.new(t.outputs[0], b.inputs['Emission Color'])
    b.inputs['Emission Strength'].default_value = strength
    return m


def dull(m, spec=.25):
    """Less white shine on cloth, stone and paper: the colour stays rich."""
    m.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value = spec
    return m


def matte(m):
    """Wood without varnish."""
    m.node_tree.nodes['Principled BSDF'].inputs['Coat Weight'].default_value = 0
    return dull(m, .15)


def masonry(name, c1, c2, mortar, w=.34, h=.17, gap=.022, rough=.8, bump=.9):
    """Walls of cut stones (front and sides of a thing that stands on the axes)."""
    m, n, l, b = _m(name)
    tc = n.new('ShaderNodeTexCoord')
    sep = n.new('ShaderNodeSeparateXYZ')
    l.new(tc.outputs['Object'], sep.inputs[0])
    ad = n.new('ShaderNodeMath')
    l.new(sep.outputs['X'], ad.inputs[0])
    l.new(sep.outputs['Y'], ad.inputs[1])
    cb = n.new('ShaderNodeCombineXYZ')
    l.new(ad.outputs[0], cb.inputs[0])
    l.new(sep.outputs['Z'], cb.inputs[1])
    br = n.new('ShaderNodeTexBrick')
    br.inputs['Color1'].default_value = (*c1, 1)
    br.inputs['Color2'].default_value = (*c2, 1)
    br.inputs['Mortar'].default_value = (*mortar, 1)
    br.inputs['Scale'].default_value = 1
    br.inputs['Mortar Size'].default_value = gap
    br.inputs['Mortar Smooth'].default_value = .4
    br.inputs['Brick Width'].default_value = w
    br.inputs['Row Height'].default_value = h
    l.new(cb.outputs[0], br.inputs['Vector'])
    l.new(br.outputs['Color'], b.inputs['Base Color'])
    bp = n.new('ShaderNodeBump')
    bp.invert = True
    bp.inputs['Strength'].default_value = bump
    bp.inputs['Distance'].default_value = .03
    l.new(br.outputs['Fac'], bp.inputs['Height'])
    l.new(bp.outputs[0], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = rough
    return dull(m)


def printed(name, im, rough=.6, bump=.1, coat=0.0, metal_=0.0, glow=0.0, scale=7):
    """A material from a picture (PIL), laid on the uv of `bent`."""
    p = f'{TEX}/{name}.png'
    im.save(p)
    m, n, l, b = _m(name)
    t = n.new('ShaderNodeTexImage')
    t.image = bpy.data.images.load(p, check_existing=False)
    t.interpolation = 'Smart'
    l.new(t.outputs[0], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal_
    b.inputs['Coat Weight'].default_value = coat
    if glow:
        l.new(t.outputs[0], b.inputs['Emission Color'])
        b.inputs['Emission Strength'].default_value = glow
    if bump:
        no = n.new('ShaderNodeTexNoise')
        no.inputs['Scale'].default_value = scale
        no.inputs['Detail'].default_value = 5
        bp = n.new('ShaderNodeBump')
        bp.inputs['Strength'].default_value = bump
        bp.inputs['Distance'].default_value = .02
        l.new(no.outputs[0], bp.inputs['Height'])
        l.new(bp.outputs[0], b.inputs['Normal'])
    return m


def _m(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes['Principled BSDF']


def blade(name, length, w, thick, tip, mat, taper=.86):
    """A sword blade from z=0 up: two bright slopes that meet in a ridge."""
    bm = bmesh.new()
    def cut(z, w):
        return [bm.verts.new(p) for p in ((-w / 2, 0, z), (0, -thick / 2, z), (w / 2, 0, z), (0, thick / 2, z))]
    a, b = cut(0, w), cut(length - tip, w * taper)
    t = bm.verts.new((0, 0, length))
    for k in range(4):
        bm.faces.new((a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k]))
        bm.faces.new((b[k], b[(k + 1) % 4], t))
    bm.faces.new(a)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return add(name, bm, mat, bevel=.006, segments=2)


def star(name, n, ro, ri, h, mat, back=.10, squeeze=1.0, bevel=.02):
    """A star of n points that rises to its middle, facing the front."""
    bm = bmesh.new()
    vs = []
    for i in range(2 * n):
        a = math.pi / 2 + math.pi * i / n
        r = ro if i % 2 == 0 else ri
        vs.append(bm.verts.new((r * math.cos(a) * squeeze, 0, r * math.sin(a))))
    c, d = bm.verts.new((0, -h, 0)), bm.verts.new((0, back, 0))
    for i in range(2 * n):
        j = (i + 1) % (2 * n)
        bm.faces.new((vs[i], vs[j], c))
        bm.faces.new((vs[j], vs[i], d))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return add(name, bm, mat, bevel=bevel, segments=3, smooth=False)


# ---------------------------------------------------------------- pictures

def deliver(name, src=None, small=None, glow=0.0, margin=.03, more=()):
    """big/NAME.png -> final/NAME{16,24,32,40}.png; `small`: another render, for 16 and 24."""
    src = src or f'{BIG}/{name}.png'
    sizes(src, f'{FINAL}/{name}', ((32, 40) if small else (16, 24, 32, 40)) + tuple(more), glow, margin)
    if small:
        sizes(small, f'{FINAL}/{name}', (16, 24), glow, margin)


def contact(names, out, zoom=3, bgs=((47, 46, 44), (28, 29, 32))):
    """Every icon at 40, 32, 24 and 16, at 1x and at `zoom`x, on the two window colours."""
    cw = 40 * zoom + 12
    w = 12 + cw * len(names)
    rows1, rowsz = 40 + 32 + 24 + 16 + 5 * 10, (40 + 32 + 24 + 16) * zoom + 5 * 10
    o = Image.new('RGB', (w, (rows1 + rowsz) * len(bgs)))
    y0 = 0
    for bg in bgs:
        o.paste(bg, (0, y0, w, y0 + rows1 + rowsz))
        for z in (1, zoom):
            y = y0 + 10
            for n in (40, 32, 24, 16):
                for i, nm in enumerate(names):
                    try:
                        im = Image.open(f'{FINAL}/{nm}{n}.png').convert('RGBA')
                    except FileNotFoundError:
                        continue
                    if z > 1:
                        # (the pixels as they are on the window, then enlarged)
                        t = Image.new('RGB', im.size, bg)
                        t.paste(im, (0, 0), im)
                        t = t.resize((n * z, n * z), Image.NEAREST)
                        o.paste(t, (12 + i * cw + (40 * z - n * z) // 2, y))
                    else:
                        o.paste(im, (12 + i * cw + (40 * zoom - n) // 2, y), im)
                y += n * z + 10
            y0 += rows1 if z == 1 else rowsz
    o.save(out)
    return out
