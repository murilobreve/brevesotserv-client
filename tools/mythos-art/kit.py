"""Shared look of the Mythos art: one camera, one light, one set of materials.

    from kit import *
    start(size=512, samples=96)         # empty scene, transparent background, the light
    box('body', (0,0,.4), (1.6,1,.8), wood(), bevel=.03)
    shoot('/abs/out.png')               # Cycles, CPU
    sizes('/abs/out.png', '/abs/dir/name', (16,24,32,40))   # final pictures

Units: the object fits in a cube of about 2; z is up; the front looks at -y.
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector, Matrix
from PIL import Image, ImageFilter, ImageChops
import numpy as np

THREADS = 3


def start(size=512, samples=96, target=(0, 0, 0), dist=9.0, elev=17, turn=-24, lens=85, exposure=0.0):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = 'CYCLES'
    s.cycles.device = 'CPU'
    s.cycles.samples = samples
    s.cycles.use_denoising = True
    s.cycles.max_bounces = 8
    s.cycles.sample_clamp_indirect = 6
    s.render.threads_mode = 'FIXED'
    s.render.threads = THREADS
    s.render.film_transparent = True
    s.render.resolution_x = s.render.resolution_y = size
    s.render.resolution_percentage = 100
    s.render.image_settings.file_format = 'PNG'
    s.render.image_settings.color_mode = 'RGBA'
    s.view_settings.view_transform = 'Standard'
    s.view_settings.look = 'None'
    s.view_settings.exposure = exposure
    _world()
    _lights()
    cam = bpy.data.cameras.new('cam')
    cam.lens = lens
    ob = bpy.data.objects.new('cam', cam)
    s.collection.objects.link(ob)
    s.camera = ob
    t = Vector(target)
    e, a = math.radians(elev), math.radians(turn)
    ob.location = t + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * dist
    ob.rotation_euler = (t - ob.location).to_track_quat('-Z', 'Y').to_euler()
    return s


def _world():
    """What the metals mirror: a dark floor, a warm horizon, a pale blue sky."""
    w = bpy.data.worlds.new('w')
    bpy.context.scene.world = w
    w.use_nodes = True
    n, l = w.node_tree.nodes, w.node_tree.links
    n.clear()
    out = n.new('ShaderNodeOutputWorld')
    bg = n.new('ShaderNodeBackground')
    tc = n.new('ShaderNodeTexCoord')
    sep = n.new('ShaderNodeSeparateXYZ')
    ramp = n.new('ShaderNodeValToRGB')
    mp = n.new('ShaderNodeMapRange')
    mp.inputs['From Min'].default_value = -1
    mp.inputs['From Max'].default_value = 1
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.0, (.012, .012, .02, 1)
    e[1].position, e[1].color = 1.0, (.30, .38, .52, 1)
    for p, c in ((.44, (.05, .04, .04, 1)), (.52, (.55, .43, .30, 1)), (.60, (.16, .18, .25, 1))):
        x = e.new(p)
        x.color = c
    l.new(tc.outputs['Generated'], sep.inputs[0])
    l.new(sep.outputs['Z'], mp.inputs['Value'])
    l.new(mp.outputs[0], ramp.inputs[0])
    l.new(ramp.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = .75
    l.new(bg.outputs[0], out.inputs[0])


def area(name, loc, size, energy, color, target=(0, 0, 0)):
    d = bpy.data.lights.new(name, 'AREA')
    d.energy, d.color, d.shape = energy, color, 'RECTANGLE'
    d.size, d.size_y = size if isinstance(size, tuple) else (size, size)
    o = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return o


def _lights():
    area('key', (-3.6, -4.2, 5.2), 2.2, 620, (1.0, .90, .74))      # warm, from the top left
    area('fill', (4.6, -4.4, 1.2), 3.4, 120, (.62, .74, 1.0))       # cool and weak, from the right
    area('rim', (2.6, 4.6, 3.4), (3.0, 1.2), 620, (.70, .82, 1.0))  # the edge that takes it off the dark window
    area('kiss', (-4.6, 2.2, 1.6), (.8, 2.6), 200, (1.0, .82, .58))


def point(loc, energy, color, radius=.08):
    d = bpy.data.lights.new('p', 'POINT')
    d.energy, d.color, d.shadow_soft_size = energy, color, radius
    o = bpy.data.objects.new('p', d)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    return o


# ------------------------------------------------------------- materials

def _mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes['Principled BSDF']


def _worn(n, l, b, base, dark, light, rough, scale, bump, metal):
    """Colour with wear: dark in the hollows, light on the edges, a broken shine."""
    geo = n.new('ShaderNodeNewGeometry')
    pr = n.new('ShaderNodeValToRGB')
    e = pr.color_ramp.elements
    e[0].position, e[0].color = .43, (*dark, 1)
    e[1].position, e[1].color = .56, (*light, 1)
    x = e.new(.50)
    x.color = (*base, 1)
    l.new(geo.outputs['Pointiness'], pr.inputs[0])
    noise = n.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = scale
    noise.inputs['Detail'].default_value = 6
    tc = n.new('ShaderNodeTexCoord')
    l.new(tc.outputs['Object'], noise.inputs['Vector'])
    mix = n.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    mix.blend_type = 'MULTIPLY'
    mix.inputs[0].default_value = .35
    l.new(pr.outputs[0], mix.inputs[6])
    l.new(noise.outputs[0], mix.inputs[7])      # (the grey output: the coloured one tints the metal)
    l.new(mix.outputs[2], b.inputs['Base Color'])
    mr = n.new('ShaderNodeMapRange')
    mr.inputs['To Min'].default_value = max(.04, rough - .10)
    mr.inputs['To Max'].default_value = min(1, rough + .16)
    l.new(noise.outputs[0], mr.inputs['Value'])
    l.new(mr.outputs[0], b.inputs['Roughness'])
    bp = n.new('ShaderNodeBump')
    bp.inputs['Strength'].default_value = bump
    bp.inputs['Distance'].default_value = .02
    l.new(noise.outputs[0], bp.inputs['Height'])
    l.new(bp.outputs[0], b.inputs['Normal'])
    b.inputs['Metallic'].default_value = metal


def metal(name, base, dark, light, rough=.26, bump=.12, scale=9):
    m, n, l, b = _mat(name)
    _worn(n, l, b, base, dark, light, rough, scale, bump, 1.0)
    return m


def gold(rough=.24):
    return metal('gold', (.93, .56, .14), (.38, .17, .03), (1.0, .82, .42), rough)


def silver(rough=.24):
    return metal('silver', (.72, .76, .82), (.18, .21, .28), (.97, .98, 1.0), rough)


def iron(rough=.42):
    return metal('iron', (.30, .30, .33), (.06, .06, .07), (.62, .62, .66), rough, .3)


def bronze(rough=.34):
    return metal('bronze', (.62, .30, .12), (.20, .08, .03), (.95, .62, .34), rough, .2)


def paint(name, base, dark, light, rough=.5, bump=.15, scale=7):
    """Cloth, leather, lacquer, parchment, bone: anything that is not metal."""
    m, n, l, b = _mat(name)
    _worn(n, l, b, base, dark, light, rough, scale, bump, 0.0)
    return m


def wood(dark=(.045, .016, .006), mid=(.22, .085, .03), light=(.42, .19, .075), axis='X', scale=1.0, rough=.52):
    """Planks with grain along `axis`."""
    m, n, l, b = _mat('wood')
    tc = n.new('ShaderNodeTexCoord')
    mp = n.new('ShaderNodeMapping')
    k = {'X': (.55, 6, 6), 'Y': (6, .55, 6), 'Z': (6, 6, .55)}[axis]
    mp.inputs['Scale'].default_value = tuple(v * scale for v in k)
    info = n.new('ShaderNodeObjectInfo')
    add = n.new('ShaderNodeVectorMath')
    l.new(tc.outputs['Object'], add.inputs[0])
    rnd = n.new('ShaderNodeVectorMath')
    rnd.operation = 'SCALE'
    rnd.inputs[0].default_value = (7.3, 3.1, 5.7)
    l.new(info.outputs['Random'], rnd.inputs['Scale'])
    l.new(rnd.outputs[0], add.inputs[1])
    l.new(add.outputs[0], mp.inputs[0])
    no = n.new('ShaderNodeTexNoise')
    no.inputs['Scale'].default_value = 2.2
    no.inputs['Detail'].default_value = 9
    no.inputs['Roughness'].default_value = .62
    no.inputs['Distortion'].default_value = .5
    l.new(mp.outputs[0], no.inputs['Vector'])
    r = n.new('ShaderNodeValToRGB')
    e = r.color_ramp.elements
    e[0].position, e[0].color = .33, (*dark, 1)
    e[1].position, e[1].color = .70, (*light, 1)
    x = e.new(.50)
    x.color = (*mid, 1)
    l.new(no.outputs[0], r.inputs[0])
    hsv = n.new('ShaderNodeHueSaturation')          # each plank a little different
    mr = n.new('ShaderNodeMapRange')
    mr.inputs['To Min'].default_value, mr.inputs['To Max'].default_value = .75, 1.3
    l.new(info.outputs['Random'], mr.inputs['Value'])
    l.new(mr.outputs[0], hsv.inputs['Value'])
    l.new(r.outputs[0], hsv.inputs['Color'])
    l.new(hsv.outputs[0], b.inputs['Base Color'])
    bp = n.new('ShaderNodeBump')
    bp.inputs['Strength'].default_value = .45
    bp.inputs['Distance'].default_value = .03
    l.new(no.outputs[0], bp.inputs['Height'])
    l.new(bp.outputs[0], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = rough
    b.inputs['Coat Weight'].default_value = .25
    b.inputs['Coat Roughness'].default_value = .3
    return m


def gem(color, glow=1.2, rough=.05):
    """A cut stone lit from inside."""
    m, n, l, b = _mat('gem')
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Coat Weight'].default_value = 1
    lw = n.new('ShaderNodeLayerWeight')
    lw.inputs[0].default_value = .35
    r = n.new('ShaderNodeValToRGB')
    r.color_ramp.elements[0].color = (*(min(1, c * 1.5 + .12) for c in color), 1)
    r.color_ramp.elements[1].color = (*(c * .22 for c in color), 1)
    l.new(lw.outputs['Facing'], r.inputs[0])
    l.new(r.outputs[0], b.inputs['Emission Color'])
    b.inputs['Emission Strength'].default_value = glow
    return m


def light(color, strength):
    m, n, l, b = _mat('light')
    b.inputs['Base Color'].default_value = (0, 0, 0, 1)
    b.inputs['Emission Color'].default_value = (*color, 1)
    b.inputs['Emission Strength'].default_value = strength
    return m


# ----------------------------------------------------------------- shapes

def add(name, bm, mat, bevel=0, segments=3, smooth=True, loc=(0, 0, 0), rot=(0, 0, 0)):
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.location, o.rotation_euler = loc, rot
    if mat:
        me.materials.append(mat)
    if bevel:
        b = o.modifiers.new('b', 'BEVEL')
        b.width, b.segments, b.limit_method, b.angle_limit = bevel, segments, 'ANGLE', math.radians(35)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
        try:
            me.set_sharp_from_angle(angle=math.radians(40))
        except Exception:
            pass
    return o


def box(name, loc, size, mat, bevel=.02, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    return add(name, bm, mat, bevel, loc=loc, rot=rot)


def cyl(name, loc, r, h, mat, r2=None, bevel=.015, rot=(0, 0, 0), seg=64):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h)
    return add(name, bm, mat, bevel, loc=loc, rot=rot)


def ball(name, loc, r, mat, scale=(1, 1, 1), rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=24, radius=r)
    bmesh.ops.scale(bm, vec=scale, verts=bm.verts)
    return add(name, bm, mat, loc=loc, rot=rot)


def plate(name, points, thick, mat, bevel=.02, loc=(0, 0, 0), rot=(0, 0, 0)):
    """A flat outline (x, z) facing the front, `thick` deep."""
    bm = bmesh.new()
    f = bm.faces.new([bm.verts.new((x, 0, z)) for x, z in points])
    r = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, vec=(0, thick, 0), verts=[v for v in r['geom'] if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return add(name, bm, mat, bevel, loc=loc, rot=rot)


def lathe(name, profile, mat, loc=(0, 0, 0), rot=(0, 0, 0), seg=72):
    """A turned shape from its (radius, z) profile."""
    bm = bmesh.new()
    rings = [[bm.verts.new((r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), z)) for i in range(seg)] for r, z in profile]
    for a, b in zip(rings, rings[1:]):
        for i in range(seg):
            bm.faces.new((a[i], a[(i + 1) % seg], b[(i + 1) % seg], b[i]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return add(name, bm, mat, loc=loc, rot=rot)


def arc(name, r_in, r_out, a0, a1, width, mat, bevel=.015, loc=(0, 0, 0), rot=(0, 0, 0), seg=40):
    """A strap bent around the x axis, from angle a0 to a1 (degrees; 90 is up, 180 the front)."""
    bm = bmesh.new()
    rings = []
    for i in range(seg + 1):
        a = math.radians(a0 + (a1 - a0) * i / seg)
        ring = []
        for x, r in ((-width / 2, r_in), (width / 2, r_in), (width / 2, r_out), (-width / 2, r_out)):
            ring.append(bm.verts.new((x, math.cos(a) * r, math.sin(a) * r)))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for k in range(4):
            bm.faces.new((a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return add(name, bm, mat, bevel, loc=loc, rot=rot)


def group(name, objects, loc=(0, 0, 0)):
    """An empty that moves them all together (a lid that opens: turn it on x)."""
    e = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(e)
    e.location = loc
    bpy.context.view_layer.update()
    for o in objects:
        o.parent = e
        o.matrix_parent_inverse = e.matrix_world.inverted()
    return e


# ---------------------------------------------------------------- pictures

def shoot(path):
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return path


def finish(im, glow=.0):
    """The last touch on the big picture: a little more contrast and colour, a soft bloom."""
    a = np.asarray(im.convert('RGBA')).astype(np.float32) / 255
    rgb, al = a[..., :3], a[..., 3:]
    if glow:
        hot = Image.fromarray((np.clip((rgb - .72) / .28, 0, 1) * al * 255).astype(np.uint8))
        hot = np.asarray(hot.filter(ImageFilter.GaussianBlur(im.width / 40))).astype(np.float32) / 255
        rgb = 1 - (1 - rgb) * (1 - hot * glow)
        al = np.maximum(al, np.clip(hot.max(-1, keepdims=True) * glow * 1.4, 0, 1))
    g = rgb.mean(-1, keepdims=True)
    rgb = np.clip(g + (rgb - g) * 1.12, 0, 1)
    rgb = np.clip((rgb - .5) * 1.06 + .51, 0, 1)
    return Image.fromarray((np.concatenate([rgb, al], -1) * 255 + .5).astype(np.uint8))


def shrink(im, n, sharp=None):
    """Down to n px in linear light with premultiplied alpha, then sharpened for the size."""
    a = np.asarray(im.convert('RGBA')).astype(np.float32) / 255
    al = a[..., 3:]
    lin = np.where(a[..., :3] <= .04045, a[..., :3] / 12.92, ((a[..., :3] + .055) / 1.055) ** 2.4) * al
    ch = [Image.fromarray(np.ascontiguousarray(c), 'F').resize((n, n), Image.LANCZOS) for c in np.moveaxis(np.concatenate([lin, al], -1), -1, 0)]
    o = np.stack([np.asarray(c) for c in ch], -1)
    al = np.clip(o[..., 3:], 0, 1)
    rgb = np.clip(o[..., :3] / np.maximum(al, 1e-4), 0, 1)
    rgb = np.where(rgb <= .0031308, rgb * 12.92, 1.055 * rgb ** (1 / 2.4) - .055)
    out = Image.fromarray((np.concatenate([np.clip(rgb, 0, 1), al], -1) * 255 + .5).astype(np.uint8))
    p = sharp if sharp is not None else {16: 95, 24: 80, 32: 65, 40: 55}.get(n, 35)
    r, g, b, x = out.split()
    s = Image.merge('RGB', (r, g, b)).filter(ImageFilter.UnsharpMask(radius=.7, percent=p, threshold=0))
    return Image.merge('RGBA', (*s.split(), x))


def trim(im, margin=.03):
    """Cropped to the object and centred in a square, with a thin margin."""
    b = im.getchannel('A').point(lambda v: 255 if v > 8 else 0).getbbox()
    c = im.crop(b)
    n = int(max(c.size) * (1 + margin * 2))
    o = Image.new('RGBA', (n, n))
    o.paste(c, ((n - c.width) // 2, (n - c.height) // 2))
    return o


def sizes(src, stem, which=(16, 24, 32, 40), glow=.0, margin=.03):
    im = finish(trim(Image.open(src), margin), glow)
    for n in which:
        shrink(im, n).save(f'{stem}{n}.png')


def sheet(paths, out, cell=120, bg=(47, 46, 44), cols=8):
    """Pictures side by side on the game's window colour."""
    rows = math.ceil(len(paths) / cols)
    o = Image.new('RGB', (cols * cell, rows * cell), bg)
    for i, p in enumerate(paths):
        im = Image.open(p).convert('RGBA') if isinstance(p, str) else p
        o.paste(im, (i % cols * cell + (cell - im.width) // 2, i // cols * cell + (cell - im.height) // 2), im)
    o.save(out)
