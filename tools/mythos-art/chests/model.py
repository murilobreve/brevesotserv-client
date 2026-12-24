"""The three chests of the window "Baús", built on the shared kit.

    build('gold', angle=0)      the large chest, the lid open by `angle` degrees
    mini('gold', straps=True)   the simple one, for 16 to 40 px

One camera and one body for the three, so that they line up. What changes is
the price: oak and iron with a keyhole; blue wood, silver and a sapphire; red
lacquer, gold, a ruby and light in the slit of the lid.
Units: 1 is about 80 px of the chest in the window. Front at -y, z up.
"""
import os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from kit import *

V = Vector
W, D, H = 1.72, 1.10, .70      # the body
R = D / 2
FL = .88                       # how round the lid is (1 = half a circle)
SLIT = .035                    # between the body's rim and the lid's
TAPER = .055                   # the body is narrower at the foot


# ------------------------------------------------------------------ shapes

def fillet(points, radii, seg=4):
    """A closed outline with round corners."""
    out, n = [], len(points)
    for i, p in enumerate(points):
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        p, a, b = V((*p, 0)), V((*points[i - 1], 0)), V((*points[(i + 1) % n], 0))
        if r <= 0:
            out.append((p.x, p.y))
            continue
        da, db = (a - p), (b - p)
        r = min(r, da.length * .49, db.length * .49)
        pa, pb = p + da.normalized() * r, p + db.normalized() * r
        for k in range(seg + 1):
            t = k / seg
            q = pa * (1 - t) ** 2 + p * 2 * t * (1 - t) + pb * t * t
            out.append((q.x, q.y))
    return out


def flat(w, h, r=.014, bulge=.007):
    mid = [(-w / 2 + r + (w - 2 * r) * k / 7, h + bulge * math.sin(math.pi * k / 7)) for k in range(1, 7)]
    a = fillet([(-w / 2, -.03), (-w / 2, h), (0, h)], [0, r, 0])[:-1]
    return a + mid + [(-x, y) for x, y in reversed(a)]


def dome(w, h, side=.35, seg=14):
    """A band with a round back: one bright line runs along it."""
    pts = [(-w / 2, -.03)]
    for k in range(seg + 1):
        t = math.pi * k / seg
        c = math.cos(t)
        pts.append((-w / 2 * math.copysign(abs(c) ** .8, c), h * (side + (1 - side) * math.sin(t) ** .8)))
    return pts + [(w / 2, -.03)]


def reed(w, h):
    """A round back between two thin lines."""
    pts = [(-w / 2, -.03), (-w / 2, h * .42), (-w / 2 + w * .035, h * .56), (-w / 2 + w * .09, h * .56), (-w / 2 + w * .135, h * .36)]
    for k in range(13):
        t = math.pi * k / 12
        pts.append((-w * .345 * math.cos(t), h * (.40 + .60 * math.sin(t) ** .8)))
    return pts + [(w / 2 - w * .135, h * .36), (w / 2 - w * .09, h * .56), (w / 2 - w * .035, h * .56), (w / 2, h * .42), (w / 2, -.03)]


def angle_iron(a, th, bulge=.010, r=.045, edge=0):
    """Wraps a corner; its two faces are a little round, so that they mirror more than one thing."""
    if edge:
        # a raised line along both sides, a sunken face between it and the round corner
        side = [(-a, 0), (-a, th + edge * .5), (-a + .008, th + edge), (-a + .024, th + edge), (-a + .034, th * .8)]
        for k in range(1, 6):
            t = k / 6
            side.append((-a + .034 + (a - .034 + th - r - .012) * t, th * .8 + bulge * math.sin(math.pi * t)))
        side += [(th - r - .010, th * .82), (th - r, th + edge * .8)]
        turn = [(th - r + (r + edge * .8) * math.sin(math.pi / 2 * k / 5), th - r + (r + edge * .8) * math.cos(math.pi / 2 * k / 5)) for k in range(1, 5)]
        return [(0, 0)] + side + turn + [(y, x) for x, y in reversed(side)]
    out = [(0, 0), (-a, 0), (-a, th * .55), (-a + .010, th)]
    for k in range(1, 7):
        t = k / 7
        out.append((-a + .010 + (a + th - r - .010) * t, th + bulge * math.sin(math.pi * t)))
    for k in range(6):
        g = math.pi / 2 * k / 5
        out.append((th - r + r * math.sin(g), th - r + r * math.cos(g)))
    for k in range(1, 7):
        t = k / 7
        out.append((th + bulge * math.sin(math.pi * t), th - r - (a + th - r - .010) * t))
    return out + [(th, -a + .010), (th * .55, -a), (0, -a)]


def mould(w, h, b, deep=.42, r=.011, bulge=.012):
    """A band with a raised edge on both sides and a sunken middle."""
    a = fillet([(-w / 2, -.03), (-w / 2, h), (-w / 2 + b, h), (-w / 2 + b * 1.35, h * deep), (0, h * deep)], [0, r, r, r * .6, 0], 3)[:-1]
    x0 = -w / 2 + b * 1.5
    mid = [(x0 * (1 - 2 * k / 7), h * deep + bulge * math.sin(math.pi * k / 7)) for k in range(1, 7)]
    return a + mid + [(-x, y) for x, y in reversed(a)]


def sweep(name, prof, frames, mat, loop=False, angle=38):
    """Pulls an outline (across, up) along frames (point, across, up)."""
    bm = bmesh.new()
    rings = [[bm.verts.new(V(o) + V(u) * a + V(n) * b) for a, b in prof] for o, u, n in frames]
    m = len(prof)
    for A, B in zip(rings, rings[1:] + rings[:1] if loop else rings[1:]):
        for k in range(m):
            bm.faces.new((A[k], A[(k + 1) % m], B[(k + 1) % m], B[k]))
    if not loop:
        bm.faces.new(rings[0])
        bm.faces.new(rings[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = add(name, bm, mat)
    o.data.set_sharp_from_angle(angle=math.radians(angle))
    return o


def around(w, d, z, r=.05, seg=5):
    """Frames around the chest, at height z, with round corners."""
    out = []
    for cx, cy, a0 in ((1, -1, -90), (1, 1, 0), (-1, 1, 90), (-1, -1, 180)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg)
            n = V((math.cos(a), math.sin(a), 0))
            out.append((V((cx * (w / 2 - r), cy * (d / 2 - r), z)) + n * r, V((0, 0, 1)), n))
    return out


def lid_at(deg, r=R):
    """Point and normal of the lid's back: 0 the front edge, 90 the top, 180 behind."""
    a = math.radians(deg)
    return V((0, -math.cos(a) * r, math.sin(a) * r * FL)), V((0, -math.cos(a) * FL, math.sin(a))).normalized()


def over(x, a0=0, a1=180, r=R, seg=44):
    """Frames over the lid, front to back."""
    out = []
    for k in range(seg + 1):
        p, n = lid_at(a0 + (a1 - a0) * k / seg, r)
        out.append((V((x, p.y, p.z)), V((1, 0, 0)), n))
    return out


def balls(name, spots, r, mat, press=1.0, seg=12):
    """Many round heads as one object: spots are (point, normal)."""
    bm = bmesh.new()
    for p, n in spots:
        q = V(n).to_track_quat('Z', 'Y').to_matrix().to_4x4()
        m = Matrix.Translation(V(p)) @ q @ Matrix.Diagonal((1, 1, press, 1))
        bmesh.ops.create_uvsphere(bm, u_segments=seg * 2, v_segments=seg, radius=r, matrix=m)
    return add(name, bm, mat)


def facing(name, outline, thick, mat, y, r=.012, seg=3, back=0):
    """A flat plate on the front (outline in x, z), its face at depth y, with a soft edge."""
    o = plate(name, outline, thick, mat, 0, loc=(0, y, 0))
    b = o.modifiers.new('b', 'BEVEL')
    b.width, b.segments, b.limit_method, b.angle_limit = r, seg, 'ANGLE', math.radians(35)
    return o


def _near(P, line, closed):
    """Distance from each point (n, 2) to a broken line, and the nearest point on it."""
    A = np.array(line, np.float64)
    B = np.roll(A, -1, 0) if closed else A[1:]
    A = A if closed else A[:-1]
    best, where = np.full(len(P), 1e9), np.zeros_like(P)
    for a, b in zip(A, B):
        d = b - a
        t = np.clip(((P - a) @ d) / max(d @ d, 1e-12), 0, 1)[:, None]
        q = a + t * d
        m = np.hypot(*(P - q).T)
        k = m < best
        best[k], where[k] = m[k], q[k]
    return best, where


def _inside(P, line):
    A = np.array(line, np.float64)
    B = np.roll(A, -1, 0)
    c = np.zeros(len(P), bool)
    for (x0, y0), (x1, y1) in zip(A, B):
        if y0 != y1:
            hit = (y0 > P[:, 1]) != (y1 > P[:, 1])
            c ^= hit & (P[:, 0] < (x1 - x0) * (P[:, 1] - y0) / (y1 - y0) + x0)
    return c


def relief(name, outline, y, profile, mat, grooves=(), dome=0, cell=.0055, extra=None):
    """Metal worked with a chisel, facing the front. `profile` gives its height by the distance to the
    edge [(distance, height) ...]; grooves are ((points, width, depth) ...); dome lifts the middle."""
    A = np.array(outline)
    (x0, z0), (x1, z1) = A.min(0) - cell, A.max(0) + cell
    nx, nz = int((x1 - x0) / cell) + 2, int((z1 - z0) / cell) + 2
    X, Z = np.meshgrid(x0 + np.arange(nx) * cell, z0 + np.arange(nz) * cell)
    Q = np.stack([X.ravel(), Z.ravel()], 1)
    d, q = _near(Q, outline, True)
    ins = _inside(Q, outline)
    h = np.interp(d, *zip(*profile))
    if dome:
        c = A.mean(0)
        h = h + dome * np.clip(1 - (((Q - c) / (np.ptp(A, 0) / 2)) ** 2).sum(1), 0, 1)
    if extra:
        h = h + extra(Q[:, 0], Q[:, 1], d)
    for pts, wide, deep in grooves:
        g, _ = _near(Q, pts, False)
        h = h - deep * np.clip(1 - g / wide, 0, 1)
    h[~ins] = 0
    Q[~ins] = q[~ins]                       # the rim sits on the outline itself, not on the grid
    bm = bmesh.new()
    vs = [bm.verts.new((a, y - b, c)) for (a, c), b in zip(Q, h)]
    I = ins.reshape(nz, nx)
    for j in range(nz - 1):
        for i in range(nx - 1):
            if I[j, i] or I[j, i + 1] or I[j + 1, i] or I[j + 1, i + 1]:
                k = j * nx + i
                try:
                    bm.faces.new((vs[k], vs[k + 1], vs[k + nx + 1], vs[k + nx]))
                except ValueError:
                    pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=cell * .05)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    for f in bm.faces:
        if f.normal.y > 0:
            f.normal_flip()
    o = add(name, bm, mat)
    o.data.set_sharp_from_angle(angle=math.radians(50))
    return o


def mirror(half):
    """An outline from its right half (from top to bottom)."""
    return half + [(-x, z) for x, z in reversed(half) if abs(x) > 1e-6]


def curve(points, n=10):
    """A smooth line through points (Catmull-Rom), for scrolls and leaves."""
    P = [V((*p, 0)) for p in points]
    P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    out = []
    for i in range(1, len(P) - 2):
        for k in range(n):
            t = k / n
            a, b, c, d = P[i - 1], P[i], P[i + 1], P[i + 2]
            q = .5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)
            out.append((q.x, q.y))
    return out + [tuple(points[-1])]


def wire(name, pts, r, mat, seg=8):
    """A thin round line through 3D points."""
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution = '3D', r, 3
    sp = cu.splines.new('POLY')
    sp.points.add(len(pts) - 1)
    for a, p in zip(sp.points, pts):
        a.co = (*p, 1)
    o = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(o)
    cu.materials.append(mat)
    return o


# --------------------------------------------------------------- materials

def grime(m, dark, reach=.07, power=.85):
    """Darkens what is tucked away (corners, seams, under the bands): it draws the shapes at small sizes."""
    n, l = m.node_tree.nodes, m.node_tree.links
    b = n['Principled BSDF']
    src = b.inputs['Base Color']
    ao = n.new('ShaderNodeAmbientOcclusion')
    ao.samples = 8
    ao.inputs['Distance'].default_value = reach
    r = n.new('ShaderNodeMapRange')
    r.inputs['From Min'].default_value, r.inputs['From Max'].default_value = .25, .85
    r.inputs['To Min'].default_value, r.inputs['To Max'].default_value = power, 0
    l.new(ao.outputs['AO'], r.inputs['Value'])
    mix = n.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    l.new(r.outputs[0], mix.inputs[0])
    if src.is_linked:
        l.new(src.links[0].from_socket, mix.inputs[6])
    else:
        mix.inputs[6].default_value = src.default_value
    mix.inputs[7].default_value = (*dark, 1)
    l.new(mix.outputs[2], src)
    return m


def polish(name, base, deep, rough=.16, wave=.05, scale=3.2, fine=.02, glow=None, uneven=.05):
    """A polished metal: long soft waves in the reflection, a hint of wear, dirt in the corners."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, l, b = m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*base, 1)
    b.inputs['Metallic'].default_value = 1
    tc = n.new('ShaderNodeTexCoord')
    big, small = n.new('ShaderNodeTexNoise'), n.new('ShaderNodeTexNoise')
    big.inputs['Scale'].default_value, big.inputs['Detail'].default_value = scale, 1.5
    small.inputs['Scale'].default_value, small.inputs['Detail'].default_value = 26, 5
    l.new(tc.outputs['Object'], big.inputs['Vector'])
    l.new(tc.outputs['Object'], small.inputs['Vector'])
    b1, b2 = n.new('ShaderNodeBump'), n.new('ShaderNodeBump')
    b1.inputs['Strength'].default_value, b1.inputs['Distance'].default_value = 1, wave
    b2.inputs['Strength'].default_value, b2.inputs['Distance'].default_value = 1, fine * .1
    l.new(big.outputs[0], b1.inputs['Height'])
    l.new(small.outputs[0], b2.inputs['Height'])
    l.new(b1.outputs[0], b2.inputs['Normal'])
    l.new(b2.outputs[0], b.inputs['Normal'])
    mr = n.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = .35, .7
    mr.inputs['To Min'].default_value, mr.inputs['To Max'].default_value = rough, rough + uneven
    l.new(small.outputs[0], mr.inputs['Value'])
    l.new(mr.outputs[0], b.inputs['Roughness'])
    if glow:
        b.inputs['Emission Color'].default_value = (*glow, 1)
        b.inputs['Emission Strength'].default_value = 1
    return grime(m, deep)


def lacquer(name, base, deep, rough=.32):
    """Many coats of colour under a clear one."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, l, b = m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes['Principled BSDF']
    tc = n.new('ShaderNodeTexCoord')
    no = n.new('ShaderNodeTexNoise')
    no.inputs['Scale'].default_value, no.inputs['Detail'].default_value = 2.2, 3
    l.new(tc.outputs['Object'], no.inputs['Vector'])
    r = n.new('ShaderNodeValToRGB')
    r.color_ramp.elements[0].position, r.color_ramp.elements[0].color = .32, (*deep, 1)
    r.color_ramp.elements[1].position, r.color_ramp.elements[1].color = .68, (*base, 1)
    l.new(no.outputs[0], r.inputs[0])
    l.new(r.outputs[0], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = rough
    b.inputs['Coat Weight'].default_value = 1
    b.inputs['Coat Roughness'].default_value = .07
    return grime(m, tuple(c * .12 for c in deep), .10, .9)


def velvet(name, base):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*base, 1)
    b.inputs['Roughness'].default_value = .62
    b.inputs['Specular IOR Level'].default_value = .30
    b.inputs['Sheen Weight'].default_value = .25
    return m


def black():
    m = bpy.data.materials.new('black')
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (.004, .003, .003, 1)
    b.inputs['Roughness'].default_value = .8
    return m


def stone(name, dark, mid, bright, glow=1.0):
    """The light of each facet comes from its own `tone`; the clear coat mirrors the lamps."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, l, b = m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes['Principled BSDF']
    at = n.new('ShaderNodeAttribute')
    at.attribute_name = 'tone'
    r = n.new('ShaderNodeValToRGB')
    e = r.color_ramp.elements
    e[0].position, e[0].color = 0, (*dark, 1)
    e[1].position, e[1].color = 1, (*bright, 1)
    e[1].position = .80
    x = e.new(.46)
    x.color = (*mid, 1)
    x = e.new(.90)
    x.color = (*(min(1, .55 + .5 * c) for c in bright), 1)
    x = e.new(1.0)
    x.color = (1.6, 1.6, 1.6, 1)
    l.new(at.outputs['Fac'], r.inputs[0])
    l.new(r.outputs[0], b.inputs['Emission Color'])
    b.inputs['Base Color'].default_value = (*(c * .35 for c in mid), 1)
    b.inputs['Emission Strength'].default_value = glow
    b.inputs['Roughness'].default_value = .12
    b.inputs['Coat Weight'].default_value = .55
    b.inputs['Coat Roughness'].default_value = .02
    b.inputs['Coat IOR'].default_value = 1.6
    return m


def cut_stone(name, loc, rx, rz, mat, sides=8, high=.09, table=.56, spin=22.5, light_from=(-.62, .72), seed=3):
    """A brilliant seen from above: girdle, crown, table, and the star that shows through the table."""
    bm = bmesh.new()
    tone = bm.faces.layers.float.new('tone')
    rnd = random.Random(seed)

    def ring(k, y, off=0, count=sides):
        return [bm.verts.new((math.cos(math.radians(spin + 360 * (i + off) / count)) * rx * k, y, math.sin(math.radians(spin + 360 * (i + off) / count)) * rz * k)) for i in range(count)]
    g0, g1 = ring(1.0, .02), ring(1.0, -.012)
    mid = ring(.82, -high * .55, .5)
    t = ring(table, -high)
    c = bm.verts.new((0, -high * .93, 0))

    def face(vs, val):
        f = bm.faces.new(vs)
        f[tone] = max(0, min(1, val))
        return f

    def lit(vs):
        p = sum((v.co for v in vs), V()) / len(vs)
        d = V((p.x / rx, p.z / rz))
        d = d.normalized() if d.length else d
        return d.x * light_from[0] + d.y * light_from[1]
    for i in range(sides):
        j = (i + 1) % sides
        face((g0[i], g0[j], g1[j], g1[i]), .2)
        # the crown: a kite between two smaller triangles
        a = (g1[i], g1[j], mid[i])
        face(a, .40 + .34 * lit(a) + rnd.uniform(-.10, .10))
        a = (mid[i], g1[j], mid[j], t[j])
        face(a, 1.0 if lit(a) > .97 else .46 + .40 * lit(a) + rnd.uniform(-.08, .08))
        a = (t[i], mid[i], t[j])
        face(a, .36 + .40 * lit(a) + rnd.uniform(-.12, .12))
        # the table: the facets behind it, dark and light in turn; the light goes through to the far side
        a = (t[i], t[j], c)
        face(a, .34 - .22 * lit(a) + (.20 if i % 2 else -.10))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = add(name, bm, mat, smooth=False, loc=loc)
    return o


# --------------------------------------------------------------- the light

def card(name, azimuth, elevation, dist, size, energy, color, target=(0, 0, .55), diffuse=False):
    """A lamp that only the polished things see. Azimuth 0 is straight in front, positive to the right."""
    a, e = math.radians(azimuth), math.radians(elevation)
    loc = V(target) + V((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * dist
    o = area(name, loc, size, energy, color, target)
    o.visible_diffuse = diffuse
    return o


def room(floor, bounce, low, horizon, dark, sky, strength=.75):
    """The kit's world with the colours each metal wants to mirror (straight down to straight up).
    `bounce` is what an upright front mirrors, seen from this camera."""
    w = bpy.context.scene.world.node_tree
    r = [x for x in w.nodes if x.type == 'VALTORGB'][0].color_ramp
    while len(r.elements) > 1:
        r.elements.remove(r.elements[-1])
    r.elements[0].position, r.elements[0].color = 0, (*floor, 1)
    for p, c in ((.24, bounce), (.40, bounce), (.475, low), (.525, horizon), (.60, dark), (.78, dark), (1.0, sky)):
        x = r.elements.new(p)
        x.color = (*c, 1)
    [x for x in w.nodes if x.type == 'BACKGROUND'][0].inputs[1].default_value = strength


# --------------------------------------------------------------- the chests

def taper(objects):
    bpy.context.view_layer.update()
    for o in objects:
        if o.type != 'MESH':
            continue
        m, i = o.matrix_world.copy(), o.matrix_world.inverted()
        for v in o.data.vertices:
            p = m @ v.co
            k = 1 - TAPER * (1 - max(0, min(1.2, p.z / H)))
            v.co = i @ V((p.x * k, p.y * k, p.z))


LIGHT = {'wood': ((1.0, .60, .26), (1.0, .82, .56)), 'silver': ((.30, .60, 1.0), (.80, .93, 1.0)), 'gold': ((1.0, .55, .11), (1.0, .86, .46))}


def pool(tier):
    """The light inside: white-warm in the middle, the tier's colour towards the walls."""
    m = bpy.data.materials.new('pool')
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    b = n['Principled BSDF']
    b.inputs['Base Color'].default_value = (0, 0, 0, 1)
    b.inputs['Specular IOR Level'].default_value = 0
    tc, mp, gr = n.new('ShaderNodeTexCoord'), n.new('ShaderNodeMapping'), n.new('ShaderNodeTexGradient')
    gr.gradient_type = 'QUADRATIC_SPHERE'
    mp.inputs['Scale'].default_value = (1 / (W * .62), 1 / (D * .72), 1)
    l.new(tc.outputs['Object'], mp.inputs[0])
    l.new(mp.outputs[0], gr.inputs[0])
    r = n.new('ShaderNodeValToRGB')
    edge, hot = LIGHT[tier]
    r.color_ramp.elements[0].position, r.color_ramp.elements[0].color = 0, (*(c * .30 for c in edge), 1)
    r.color_ramp.elements[1].position, r.color_ramp.elements[1].color = .62, (*(c * 1.25 for c in hot), 1)
    x = r.color_ramp.elements.new(.22)
    x.color = (*edge, 1)
    l.new(gr.outputs[0], r.inputs[0])
    l.new(r.outputs[0], b.inputs['Emission Color'])
    b.inputs['Emission Strength'].default_value = 0
    return m


def lift(objects, dz):
    bpy.context.view_layer.update()
    for o in objects:
        o.location.z += dz


def materials(tier):
    if tier == 'wood':
        return dict(
            wood=grime(wood((.050, .019, .007), (.245, .110, .042), (.52, .280, .120), scale=1.0, rough=.46), (.012, .004, .002), .08, .92),
            side=grime(wood((.050, .019, .007), (.245, .110, .042), (.52, .280, .120), axis='Y', scale=1.0, rough=.46), (.012, .004, .002), .08, .92),
            metal=polish('iron', (.215, .200, .192), (.016, .011, .009), .29, .026, 7, .05, uneven=.13),
            rivet=polish('iron2', (.42, .385, .36), (.03, .02, .014), .22, .01, 6, .03),
            lining=wood((.030, .011, .004), (.15, .064, .022), (.30, .15, .06), scale=.8, rough=.7))
    if tier == 'silver':
        return dict(
            wood=grime(wood((.0035, .009, .034), (.0095, .030, .108), (.022, .068, .205), scale=1.7, rough=.34), (.002, .003, .010), .08, .92),
            side=grime(wood((.0035, .009, .034), (.0095, .030, .108), (.022, .068, .205), axis='Y', scale=1.7, rough=.34), (.002, .003, .010), .08, .92),
            metal=polish('silver', (.86, .88, .91), (.030, .040, .070), .13, .006, 2.4, .002),
            rivet=polish('silver2', (.95, .96, 1.0), (.05, .07, .12), .10, .004),
            gem=stone('sapphire', (.001, .004, .050), (.006, .050, .46), (.16, .46, 1.0), .80),
            lining=velvet('in', (.014, .040, .19)))
    return dict(
        wood=lacquer('lacquer', (.36, .006, .010), (.16, .002, .005)),
        side=lacquer('lacquer2', (.36, .006, .010), (.16, .002, .005)),
        metal=polish('gold', (1.0, .62, .19), (.17, .040, .004), .14, .007, 2.4, .002, glow=(.014, .0042, .0005)),
        rivet=polish('gold2', (1.0, .70, .28), (.24, .065, .007), .10, .003, glow=(.016, .005, .0007)),
        gem=stone('ruby', (.040, .000, .002), (.50, .003, .012), (1.0, .17, .13), .85),
        lining=velvet('in', (.24, .005, .009)))


def lamps(tier):
    """The kit's four lamps stay; these are the bright shapes the metal mirrors, and the room's colours."""
    warm, cool, white = (1.0, .84, .62), (.66, .80, 1.0), (1.0, .97, .93)
    if tier == 'gold':
        room((.05, .020, .008), (.40, .26, .14), (.05, .020, .008), (1.6, 1.25, .80), (.055, .024, .012), (.42, .31, .21), .9)
        a, b = (1.0, .90, .72), (1.0, .80, .56)
        bpy.data.objects['rim'].data.color = (1.0, .84, .62)
        bpy.data.objects['fill'].data.color = (1.0, .86, .70)
    elif tier == 'silver':
        room((.010, .014, .024), (.235, .255, .290), (.012, .017, .030), (1.35, 1.35, 1.35), (.020, .027, .045), (.33, .38, .47), .9)
        a, b = (1.0, 1.0, 1.0), (.74, .86, 1.0)
    else:
        room((.03, .025, .02), (.26, .22, .19), (.03, .025, .02), (.75, .62, .48), (.07, .065, .07), (.36, .38, .44), .85)
        a, b = (1.0, .94, .84), (.78, .86, 1.0)
    card('tall', 3, 8, 6.0, (.55, 5.0), 95, a)            # a line down every upright band
    card('side', 78, 14, 6.0, (1.6, 4.0), 90, b)          # the right edges
    card('low', 22, -34, 5.0, (4.2, .55), 42, a)          # a line under the rims
    card('left', -118, 12, 6.0, (1.4, 4.0), 45, a)        # the small side of the chest
    for name, k in (('rim', .45), ('kiss', .6), ('key', .95)):
        bpy.data.objects[name].data.energy *= k


def loop_spots(w, d, z, step, n_up=0, front_only=False):
    """Points evenly around the chest at height z, with their normals."""
    out = []
    path = [(p, n) for p, _, n in around(w, d, z, .05, 6)]
    path.append(path[0])
    left = step / 2
    for (p, n), (q, m) in zip(path, path[1:]):
        length = (q - p).length
        while left < length:
            t = left / length
            out.append((p.lerp(q, t), n.lerp(m, t).normalized()))
            left += step
        left -= length
    return [x for x in out if not front_only or x[1].y < .3]


def build(tier='gold', angle=0):
    M = materials(tier)
    wd, sd, mt, rv = M['wood'], M['side'], M['metal'], M['rivet']
    rich = {'wood': 0, 'silver': 1, 'gold': 2}[tier]
    foot = (0, .065, .105)[rich]
    body, lid = [], []

    # ---- the body
    n = (4, 4, 1)[rich]
    gap = (.012, .010, 0)[rich]
    bev = (.020, .014, .01)[rich]
    rnd = random.Random(5)
    for i in range(n):
        z, h = H / n * (i + .5), H / n - gap
        out = rnd.uniform(-.008, .008) if rich == 0 else 0     # honest planks are not all flush
        body.append(box(f'f{i}', (0, -D / 2 + .035 + out, z), (W - .02, .07, h), wd, bev))
        body.append(box(f'b{i}', (0, D / 2 - .035, z), (W - .02, .07, h), wd, bev))
        for s in (-1, 1):
            body.append(box(f's{i}{s}', (s * (W / 2 - .035), 0, z), (.07, D - .02, h), sd, bev))
    t = .075
    # (its walls take the colour of the light: oak, ice, gilding)
    walls = M['lining'] if rich == 0 else velvet('walls', (0, (.20, .36, .66), (.62, .33, .055))[rich])
    for s in (-1, 1):
        body.append(box('in', (0, s * (D / 2 - t - .006), H / 2), (W - .16, .012, H - .03), walls, 0))
        body.append(box('in', (s * (W / 2 - t - .006), 0, H / 2), (.012, D - .16, H - .03), walls, 0))
    body.append(box('floor', (0, 0, .07), (W - .10, D - .10, .06), walls, 0))

    # ---- its bands
    skirt = (flat(.13, .040, .016), reed(.135, .056), mould(.15, .055, .030))[rich]
    rim = (flat(.105, .042, .016), reed(.115, .058), mould(.135, .058, .027))[rich]
    strap = (flat(.165, .034, .013), mould(.17, .036, .030), mould(.185, .042, .032))[rich]
    sw = (.165, .17, .185)[rich]
    body.append(sweep('skirt', skirt, around(W, D, (.062, .062, .075)[rich]), mt, True))
    zr = H - (.045, .045, .060)[rich]
    body.append(sweep('rim', rim, around(W, D, zr), mt, True))
    X = .505
    for s in (-1, 1):
        fr = [(V((s * X, -D / 2, z)), V((1, 0, 0)), V((0, -1, 0))) for z in (.05, H * .33, H * .66, H - .05)]
        body.append(sweep('strap', strap, fr, mt))
        # the corners: an angle iron, round outside
        for y in (-1, 1):
            a, th = (.115, .130, .145)[rich], (.030, .034, .038)[rich]
            L = angle_iron(a, th, edge=(0, .012, .014)[rich])
            fr = [(V((s * W / 2, y * D / 2, z)), V((s, 0, 0)), V((0, y, 0))) for z in (.05, H * .33, H * .66, H - .05)]
            body.append(sweep('corner', L, fr, mt))
    if rich == 0:
        spots = [((s * X, -D / 2 - .034, z), (0, -1, 0)) for s in (-1, 1) for z in (.20, .37, .54)]
        spots += [((s * (W / 2 - .055), -D / 2 - .030, z), (0, -1, 0)) for s in (-1, 1) for z in (.20, .54)]
        spots += [((-W / 2 - .030, -D / 2 + .055, z), (-1, 0, 0)) for z in (.20, .54)]
        body.append(balls('rivets', spots, .034, rv, .62))
    elif rich == 1:
        spots = [((s * X, -D / 2 - .020, z), (0, -1, 0)) for s in (-1, 1) for z in (.19, .355, .52)]
        body.append(balls('rivets', spots, .036, rv, .75))
        spots = [((s * (W / 2 - .052), -D / 2 - .034, z), (0, -1, 0)) for s in (-1, 1) for z in (.19, .52)]
        spots += [((-W / 2 - .034, -D / 2 + .052, z), (-1, 0, 0)) for z in (.19, .52)]
        body.append(balls('rivets', spots, .027, rv, .75))
    else:
        # beads all along the rims, and set in the bands
        body.append(balls('beads', loop_spots(W + .052, D + .052, zr, .062), .0215, rv, 1, 8))
        body.append(balls('beads', loop_spots(W + .050, D + .050, .075, .072), .0235, rv, 1, 8))
        spots = [((s * X, -D / 2 - .022, z), (0, -1, 0)) for s in (-1, 1) for z in (.22, .36, .50)]
        body.append(balls('studs', spots, .040, rv, .7))

    # ---- the ring on the small side
    x = -W / 2
    if rich < 2:
        body.append(cyl('boss', (x - .012, .02, .46), .085, .03, mt, r2=.07, bevel=.008, rot=(0, -math.pi / 2, 0), seg=32))
        body.append(ring_handle('ring', (x - .055, .02, .455), .115, .021, rv))
    else:
        body.append(cyl('boss', (x - .012, .02, .46), .095, .035, mt, r2=.078, bevel=.008, rot=(0, -math.pi / 2, 0), seg=32))
        body.append(ring_handle('ring', (x - .058, .02, .455), .12, .025, rv))

    # ---- the lock, on the body; its crown, on the lid
    y = -D / 2 - .05
    if rich == 0:
        sh = mirror([(0, H + .005), (.165, H + .005), (.175, H - .10), (.150, H - .25), (.085, H - .33), (0, H - .355)])
        body.append(facing('lock', fillet(sh, .02), .06, mt, y - .022, .014))
        body.append(balls('rivets', [((s * .118, y - .022, H - .052), (0, -1, 0)) for s in (-1, 1)] + [((0, y - .022, H - .305), (0, -1, 0))], .022, rv, .7))
        key = [(math.sin(math.radians(a)) * .040, math.cos(math.radians(a)) * .040 + H - .135) for a in range(-145, 146, 12)]
        body.append(plate('keyhole', [(.026, H - .245), (-.026, H - .245)] + key, .02, black(), 0, loc=(0, y - .026, 0)))
        body.append(sweep('scutcheon', dome(.030, .016), [(V((math.sin(a) * .066, y - .022, math.cos(a) * .080 + H - .165)), V((math.sin(a), 0, math.cos(a))), V((0, -1, 0))) for a in [2 * math.pi * k / 40 for k in range(40)]], rv, True))
        # the hasp: a tongue from the lid that ends over the lock
        hasp = mirror([(0, .20), (.050, .195), (.085, .15), (.085, -.018), (.060, -.036), (0, -.040)])
        lid.append(facing('hasp', fillet(hasp, .014), .05, mt, -R - .072, .012))
        lid.append(balls('rivets', [((0, -R - .072, .125), (0, -1, 0)), ((0, -R - .072, .050), (0, -1, 0))], .024, rv, .7))
    else:
        k = (1, .92, 1.0)[rich]
        cz = H - .145
        gx, gz = (0, .118, .142)[rich], (0, .150, .160)[rich]
        if rich == 1:
            sh = mirror(curve([(0, H + .010), (.10, H + .010), (.185, H - .005), (.205, H - .10), (.165, H - .22), (.090, H - .335), (0, H - .405)], 6))
        else:
            sh = mirror(curve([(0, H + .012), (.13, H + .012), (.222, H + .004), (.240, H - .08), (.212, H - .20), (.150, H - .315), (.066, H - .385), (0, H - .455)], 6))
        body.append(facing('lock', sh, .05, mt, y - .010, .010, 2))
        body.append(relief('shield', sh, y - .012, [(0, 0), (.016, .026), (.030, .026), (.044, .006), (.2, .010)], mt))
        # the claw ring that holds the stone
        sd2 = 48
        bez = [(V((math.cos(a) * gx, y - .022, math.sin(a) * gz + cz)), V((math.cos(a), 0, math.sin(a))), V((0, -1, 0))) for a in [2 * math.pi * q / sd2 for q in range(sd2)]]
        body.append(sweep('bezel', dome(.062, .070), bez, rv, True))
        body.append(cut_stone('gem', (0, y - .050, cz), gx * .98, gz * .98, M['gem'], 8, .085))
        if rich == 2:
            body.append(balls('claws', [((math.cos(math.radians(a)) * gx * 1.02, y - .088, math.sin(math.radians(a)) * gz * 1.02 + cz), (0, -1, 0)) for a in (45, 135, 225, 315)], .026, rv, .8))
            body.append(balls('drops', [((s * .176, y - .030, H - .045), (0, -1, 0)) for s in (-1, 1)], .024, rv, .8))
            # a crown with five points
            half = [(0, .400), (.052, .212), (.112, .330), (.150, .180), (.258, .262), (.226, .078), (.214, -.014), (0, -.034)]
            crown = mirror(fillet(half, [0, .02, 0, .02, 0, .05, .02, 0], 4))
            band = [(-.224, .078), (-.12, .066), (0, .060), (.12, .066), (.224, .078)]
            lid.append(facing('crown0', crown, .05, mt, -R - .072, .008, 2))
            lid.append(relief('crown', crown, -R - .073, [(0, 0), (.012, .014), (.050, .046), (.2, .046)], mt, [(band, .016, .034)]))
            lid.append(balls('crownballs', [((x, -R - .085, z), (0, -1, 0)) for x, z in ((0, .408), (-.114, .338), (.114, .338), (-.264, .268), (.264, .268))], .036, rv, 1))
            lid.append(balls('crownbeads', [((x, -R - .112, z), (0, -1, 0)) for x, z in ((0, .014), (-.075, .016), (.075, .016), (-.150, .024), (.150, .024))], .023, rv, .8))
        else:
            half = curve([(0, .285), (.030, .225), (.052, .165), (.040, .120)], 5) + curve([(.046, .118), (.085, .165), (.140, .178), (.178, .140), (.168, .092), (.130, .072)], 5) + [(.186, .052), (.196, -.012), (0, -.030)]
            leaf = mirror(half)
            lid.append(facing('leaf0', leaf, .05, mt, -R - .070, .008, 2))
            lid.append(relief('leaf', leaf, -R - .071, [(0, 0), (.012, .014), (.046, .040), (.2, .040)], mt, [([(-.19, .060), (0, .056), (.19, .060)], .013, .026)]))

    # ---- thin gold lines laid in the lacquer
    if rich == 2:
        for a, b in ((-W / 2 + .135 + .045, -X - sw / 2 - .035), (-X + sw / 2 + .045, -.305), (.305, X - sw / 2 - .045), (X + sw / 2 + .035, W / 2 - .135 - .045)):
            z0, z1, c = .205, H - .175, .045
            if b - a < .12:
                continue
            q = [(a + c, z0), (b - c, z0), (b, z0 + c), (b, z1 - c), (b - c, z1), (a + c, z1), (a, z1 - c), (a, z0 + c), (a + c, z0)]
            body.append(wire('inlay', [(u, -D / 2 - .001, v) for u, v in q], .0085, rv))

    # ---- the lid
    n = (6, 6, 1)[rich]
    for i in range(n):
        a0, a1 = 180 * i / n, 180 * (i + 1) / n
        g = (.75, .65, 0)[rich]
        r = R + (rnd.uniform(-.008, .006) if rich == 0 else 0)
        fr = over(0, a0 + g, a1 - g, r, 8 if n > 1 else 48)
        lid.append(sweep(f'l{i}', fillet([(-W / 2 + .01, -.06), (-W / 2 + .01, 0), (W / 2 - .01, 0), (W / 2 - .01, -.06)], .012, 3), fr, wd, angle=30))
    for s in (-1, 1):
        half = [(lid_at(a, R - .02)[0].y, lid_at(a, R - .02)[0].z) for a in range(0, 181, 5)]
        lid.append(plate('end', half, .06, sd, .008, loc=(s * (W / 2 - .03) + .03, 0, 0), rot=(0, 0, math.pi / 2)))
        # the arched edge: a band over the end and a ring on its face
        eb = (.120, .125, .140)[rich]
        lid.append(sweep('edge', (flat(eb, .036, .014), reed(eb, .054), mould(eb, .052, .028))[rich], over(s * (W / 2 - eb / 2 + .026)), mt))
        ring = [(V((s * W / 2, p.y, p.z)), n_ * 1.0, V((s, 0, 0))) for p, n_ in [lid_at(a, R - .045) for a in range(0, 181, 4)]]
        lid.append(sweep('face', (flat(.105, .032, .012), dome(.100, .040), dome(.115, .046))[rich], ring, mt))
        lid.append(sweep('strap', strap, over(s * X), mt))
        if rich == 0:
            lid.append(balls('rivets', [((s * X, *lid_at(a, R + .034)[0].yz), lid_at(a)[1]) for a in (16, 46, 76, 106)], .034, rv, .62))
            lid.append(balls('rivets', [((s * (W / 2 - .035), *lid_at(a, R + .036)[0].yz), lid_at(a)[1]) for a in (24, 58, 92)], .026, rv, .62))
        elif rich == 1:
            lid.append(balls('rivets', [((s * X, *lid_at(a, R + .020)[0].yz), lid_at(a)[1]) for a in (17, 47, 77, 107)], .036, rv, .75))
        else:
            lid.append(balls('studs', [((s * X, *lid_at(a, R + .022)[0].yz), lid_at(a)[1]) for a in (20, 45, 70, 95, 120)], .040, rv, .7))
            lid.append(balls('beads', [((s * (W / 2 - eb / 2 + .026), *lid_at(a, R + .024)[0].yz), lid_at(a)[1]) for a in range(8, 172, 7)], .0225, rv, 1, 8))
    lz = (.042, .042, .052)[rich]
    lrim = (flat(.090, .042, .016), reed(.098, .058), mould(.112, .056, .024))[rich]
    lid.append(sweep('lidrim', lrim, around(W, D, lz), mt, True))
    if rich == 2:
        for a, b in ((-W / 2 + .16, -X - sw / 2 - .035), (-X + sw / 2 + .045, X - sw / 2 - .045), (X + sw / 2 + .035, W / 2 - .16)):
            if b - a < .12:
                continue
            for k in (0,):
                lo, hi, c = 36, 128, .05
                q = [(a + c, lo), (b - c, lo), (b, lo + 6), (b, hi - 6), (b - c, hi), (a + c, hi), (a, hi - 6), (a, lo + 6), (a + c, lo)]
                pts = []
                for (x0, t0), (x1, t1) in zip(q, q[1:]):
                    m = max(1, int(abs(t1 - t0) / 4))
                    pts += [(x0 + (x1 - x0) * j / m, t0 + (t1 - t0) * j / m) for j in range(m)]
                pts.append(q[-1])
                lid.append(wire('inlay', [(u, *lid_at(v, R + .001)[0].yz) for u, v in pts], .0085, rv))
    # inside the lid, seen when it is open: planks and the straps' iron, or pleated velvet
    if rich == 0:
        for i in range(6):
            fr = over(0, 30 * i + 1, 30 * i + 29, R - .075, 6)
            lid.append(sweep('inlid', fillet([(-W / 2 + .07, 0), (-W / 2 + .07, .012), (W / 2 - .07, .012), (W / 2 - .07, 0)], .008, 2), [(p, u, -n_) for p, u, n_ in fr], M['lining'], angle=30))
        for s in (-1, 1):
            lid.append(sweep('inband', flat(.12, .014, .006, .003), [(p, u, -n_) for p, u, n_ in over(s * X, 2, 178, R - .088, 40)], mt))
    else:
        bm = bmesh.new()
        nx, na, wide = 96, 40, W - .14
        pleats = 9
        rows = []
        for j in range(na + 1):
            a = 180 * j / na
            row = []
            for i in range(nx + 1):
                f = i / nx * pleats
                puff = .030 * abs(math.sin(math.pi * f)) ** .75
                q = lid_at(a, R - .072 - puff)[0]
                row.append(bm.verts.new((-wide / 2 + wide * i / nx, q.y, q.z)))
            rows.append(row)
        for A, B in zip(rows, rows[1:]):
            for k in range(nx):
                bm.faces.new((A[k], A[k + 1], B[k + 1], B[k]))
        lid.append(add('inlid', bm, M['lining']))
        lid[-1].data.set_sharp_from_angle(angle=math.radians(85))

    # ---- the hinges, seen when it is open
    for s in (-1, 1):
        body.append(cyl('hinge', (s * X, D / 2 + .030, H + SLIT), .036, .24, rv, bevel=.008, rot=(0, math.pi / 2, 0), seg=24))
        lid.append(box('leafh', (s * X, D / 2 - .035, .012), (.20, .11, .018), mt, .006))

    # ---- feet
    taper(body)
    lift(body, foot)
    if rich == 1:
        for sx in (-1, 1):
            for sy in (-1, 1):
                k = 1 - TAPER
                body.append(box('foot', (sx * (W / 2 - .06) * k, sy * (D / 2 - .06) * k, foot / 2 + .01), (.22, .22, foot + .02), mt, .022))
    if rich == 2:
        for sx in (-1, 1):
            for sy in (-1, 1):
                k = 1 - TAPER
                body.append(ball('foot', (sx * (W / 2 - .055) * k, sy * (D / 2 - .055) * k, .072), .108, mt, (1, 1, .74)))
    hinge = H + foot + SLIT
    # ---- the light: a pool just under the rim, a lamp in it, and the line that shows through the slit
    pm, sm = pool(tier), light(LIGHT[tier][1], 0)
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=.5)
    bmesh.ops.scale(bm, vec=(W - .17, D - .17, 1), verts=bm.verts)
    add('pool', bm, pm, loc=(0, 0, H + foot - .31))
    lamp = area('inner', (0, .10, H + foot - .27), (W * .60, D * .40), 0, tuple(a * .55 + b * .45 for a, b in zip(*LIGHT[tier])), (0, .30, 9))
    lamp.data.spread = math.radians(172)
    lamp.visible_camera = False
    # (and a round one near the rim: it lights the lid from the hinge up)
    heart = point((0, .12, H + foot - .06), 0, tuple(a * .6 + b * .4 for a, b in zip(*LIGHT[tier])), .16)
    heart.name = 'inner2'
    heart.visible_camera = heart.visible_glossy = False
    slit = sweep('slit', [(-.055, 0), (-.055, .004), (.055, .004), (.055, 0)], around(W - .030, D - .030, H + foot + .005), sm, True)
    e = group('lid', [], (0, 0, 0))
    for o in lid:
        o.parent = e
    e.location = (0, 0, hinge)
    turn = group('hinge', [], (0, D / 2, hinge))
    bpy.context.view_layer.update()
    e.parent = turn
    e.matrix_parent_inverse = turn.matrix_world.inverted()
    turn.rotation_euler = (math.radians(-angle), 0, 0)
    bpy.context.view_layer.update()
    glow = dict(pool=pm.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'], slit=sm.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'], lamp=lamp.data, heart=heart.data, strip=slit)
    return dict(body=body, lid=lid, turn=turn, foot=foot, hinge=hinge, mats=M, glow=glow)


def ring_handle(name, loc, r, thick, mat):
    """A ring that hangs flat against the left side."""
    prof = [(r + math.cos(2 * math.pi * i / 16) * thick, math.sin(2 * math.pi * i / 16) * thick) for i in range(17)]
    return lathe(name, prof, mat, loc=(loc[0], loc[1], loc[2] - r + .02), rot=(0, math.radians(90 + 6), 0), seg=48)


def mini(tier, straps=True):
    """The same chest in few thick parts, for the pictures of 16 to 40 px."""
    M = materials(tier)
    wd, sd, mt, rv = M['wood'], M['side'], M['metal'], M['rivet']
    rich = {'wood': 0, 'silver': 1, 'gold': 2}[tier]
    bright = polish('lockplate', (.86, .74, .52), (.10, .05, .02), .22, .006) if rich == 0 else rv
    w, d, h, r = 1.62, 1.06, .72, .53
    k = 1.0 if straps else 1.28
    foot = (0, .05, .09)[rich]
    body, lid = [], []
    n = 2 if rich < 2 else 1
    for i in range(n):
        z, hh = h / n * (i + .5), h / n - (.030 if n > 1 else 0)
        for s in (-1, 1):
            body.append(box('f', (0, s * (d / 2 - .035), z), (w - .02, .07, hh), wd, .02))
            body.append(box('s', (s * (w / 2 - .035), 0, z), (.07, d - .02, hh), sd, .02))
    body.append(box('core', (0, 0, h / 2), (w - .16, d - .16, h - .04), black(), 0))
    def band(a, up, bulge=.022):
        return flat(a, up, .024, bulge)
    body.append(sweep('skirt', band(.17 * k, .05), around(w, d, .085 * k, .07), mt, True))
    body.append(sweep('rim', band(.12 * k, .05), around(w, d, h - .05 * k, .07), mt, True))
    a = .175 * k
    for s in (-1, 1):
        for y in (-1, 1):
            fr = [(V((s * w / 2, y * d / 2, z)), V((s, 0, 0)), V((0, y, 0))) for z in (.04, h - .04)]
            body.append(sweep('corner', angle_iron(a, .045, .016, .07), fr, mt))
    X = .43
    e_ = (1, .8 * r)
    def ov(x, a0=0, a1=180, rr=r, seg=40):
        out = []
        for q in range(seg + 1):
            t = math.radians(a0 + (a1 - a0) * q / seg)
            out.append((V((x, -math.cos(t) * rr, math.sin(t) * rr * FL)), V((1, 0, 0)), V((0, -math.cos(t) * FL, math.sin(t))).normalized()))
        return out
    if straps:
        for s in (-1, 1):
            body.append(sweep('strap', band(.19, .045), [(V((s * X, -d / 2, z)), V((1, 0, 0)), V((0, -1, 0))) for z in (.04, h - .04)], mt))
            lid.append(sweep('strap', band(.19, .045), ov(s * X), mt))
    n = 3 if rich < 2 else 1
    for i in range(n):
        a0, a1 = 180 * i / n, 180 * (i + 1) / n
        g = 1.4 if n > 1 else 0
        lid.append(sweep('l', fillet([(-w / 2 + .01, -.06), (-w / 2 + .01, 0), (w / 2 - .01, 0), (w / 2 - .01, -.06)], .02, 3), ov(0, a0 + g, a1 - g, r, 14 if n > 1 else 40), wd, angle=30))
    for s in (-1, 1):
        half = [(-math.cos(math.radians(q)) * (r - .02), math.sin(math.radians(q)) * (r - .02) * FL) for q in range(0, 181, 5)]
        lid.append(plate('end', half, .06, sd, .008, loc=(s * (w / 2 - .03) + .03, 0, 0), rot=(0, 0, math.pi / 2)))
        eb = .185 * k
        lid.append(sweep('edge', band(eb, .050), ov(s * (w / 2 - eb / 2 + .035)), mt))
        lid.append(sweep('face', band(.135 * k, .045), [(V((s * w / 2, p.y, p.z)), q, V((s, 0, 0))) for p, _, q in ov(0, 0, 180, r - .055 * k)], mt))
    lid.append(sweep('lidrim', band(.11 * k, .05), around(w, d, .055 * k, .07), mt, True))
    y = -d / 2 - .05
    if rich == 0:
        q = 1.0 if straps else 1.2
        sh = fillet([(-.19 * q, h + .10), (.19 * q, h + .10), (.19 * q, h - .20 * q), (.10 * q, h - .34 * q), (-.10 * q, h - .34 * q), (-.19 * q, h - .20 * q)], .04)
        body.append(facing('lock', sh, .09, bright, y - .05, .03, 4))
        key = [(math.sin(math.radians(t)) * .062 * q, math.cos(math.radians(t)) * .062 * q + h - .060) for t in range(-145, 146, 12)]
        body.append(plate('keyhole', [(.045 * q, h - .23 * q), (-.045 * q, h - .23 * q)] + key, .02, black(), 0, loc=(0, y - .056, 0)))
    else:
        q = 1.0 if straps else 1.22
        gx, gz, cz = .185 * q, .205 * q, h - .06
        bez = [(V((math.cos(t) * gx, y - .03, math.sin(t) * gz + cz)), V((math.cos(t), 0, math.sin(t))), V((0, -1, 0))) for t in [2 * math.pi * i / 48 for i in range(48)]]
        body.append(sweep('bezel', dome(.13 * q, .10), bez, rv, True))
        body.append(cut_stone('gem', (0, y - .07, cz), gx, gz, M['gem'], 8, .10, .60))
        if rich == 2 and straps:
            half = [(0, .56), (.075, .33), (.165, .47), (.215, .27), (.33, .36), (.27, .10), (0, .06)]
            crown = mirror([(a_ * q, b_ * (1.06 if q > 1 else 1)) for a_, b_ in half])
            lid.append(facing('crown0', crown, .06, mt, -r - .10, .01, 2))
            lid.append(relief('crown', crown, -r - .10, [(0, 0), (.060, .055), (.2, .055)], rv, cell=.009))
    lift(body, foot)
    if rich:
        for sx in (-1, 1):
            for sy in (-1, 1):
                if rich == 1:
                    body.append(box('foot', (sx * (w / 2 - .08), sy * (d / 2 - .08), foot / 2 + .02), (.30, .30, foot + .04), mt, .03))
                else:
                    body.append(ball('foot', (sx * (w / 2 - .06), sy * (d / 2 - .06), .085), .135 * k, mt, (1, 1, .72)))
    hinge = h + foot + (.07 if straps else .10)
    e = group('lid', [], (0, 0, 0))
    for o in lid:
        o.parent = e
    e.location = (0, 0, hinge)
    return dict(body=body, lid=lid, turn=e, foot=foot, hinge=hinge, mats=M)
