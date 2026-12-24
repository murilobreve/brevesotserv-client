"""Renders every pass of a chest; what is there already is kept.

    python render.py TIER [closed] [open] [glint] [mini]

closed: the shut chest, its stone, its slit    glint: a hoop of light at each place of GLINT
open: the lid at each angle of LID, in the room's light and in its own
mini: the simple chests of 16 to 40 px
"""
from scene import *

GLINT = {i: round(-1.9 + .2 * i, 2) for i in range(2, 17)}
# the lid: a rattle, then up, a little too far, and back to rest
LID = [0, 2.6, 1.0, 8, 22, 41, 62, 82, 97, 106.5, 109.5, 107.8, 105.4, 104]
HIDE_SLIT = 12


def places():
    """Where the opening, the stone and the ground fall in the canvas: geo.json."""
    import json
    from bpy_extras.object_utils import world_to_camera_view as see
    s = stage(1, 1)
    bpy.context.view_layer.update()
    def at(x, y, z):
        p = see(s, s.camera, V((x, y, z)))
        return [round(p.x * CW, 2), round((1 - p.y) * CH, 2)]
    out = {}
    for i, t in enumerate(('wood', 'silver', 'gold')):
        f = (0, .065, .105)[i]
        k = 1 - TAPER
        a, b, z = W / 2 - .09, D / 2 - .09, H + f
        out[t] = dict(
            ground=[at(x * (W / 2 + .03) * k, y * (D / 2 + .03) * k, 0) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))],
            opening=[at(x * a, y * b, z) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))],
            rim=[at(x * (W / 2 + .06), y * (D / 2 + .06), z) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))],
            gem=at(0, -D / 2 - .1, H - .145 + f), top=at(0, 0, z + R * FL))
    json.dump(out, open(DIR + '/geo.json', 'w'), indent=1)


def minis(tier, samples):
    for kind in 'ab':              # a: with straps (32, 40); b: without (16, 24)
        s = start(384, samples, target=(.02, 0, .60), dist=9.2, lens=134)
        lamps(tier)
        mini(tier, kind == 'a')
        s.render.image_settings.file_format = 'OPEN_EXR'
        s.render.image_settings.color_depth = '16'
        take(f'mini-{tier}-{kind}')


if __name__ == '__main__':
    t, what = sys.argv[1], sys.argv[2:]
    smp = int(os.environ.get('SAMPLES', 40))
    os.makedirs(DIR, exist_ok=True)
    places()
    have = lambda n: os.path.exists(f'{DIR}/{n}.exr') and not os.environ.get('AGAIN')
    if 'closed' in what or 'glint' in what:
        sc = stage(SS, smp, CARD)
        lamps(t)
        g = Light(t, build(t, 0))
        if 'closed' in what:
            g.inside(0)
            if not have(f'{t}-base'):
                take(f'{t}-base')
            g.base(False)
            sc.cycles.samples = 32
            if g.gem and not have(f'{t}-gem'):
                g.gem.default_value = g.rest * 1.6
                take(f'{t}-gem')
                g.gem.default_value = 0
            if not have(f'{t}-slit'):
                g.inside(.5, 1)
                take(f'{t}-slit')
            g.inside(0)
        if 'glint' in what:
            g.inside(0)
            g.base(False)
            sc.cycles.samples = 16
            sc.cycles.max_bounces = 3
            # (only light that adds: two thirds of the pixels are enough)
            sc.render.resolution_percentage = 67
            for i, x in GLINT.items():
                hoop(x)
                if not have(f'{t}-glint{i:02d}'):
                    take(f'{t}-glint{i:02d}')
            for o in HOOP:
                o.hide_render = True
    if 'open' in what:
        s = stage(SS, smp)
        lamps(t)
        p = build(t, 0)
        g = Light(t, p)
        turn = p['turn']
        for i, a in enumerate(LID + [LID[-1]]):
            turn.rotation_euler = (math.radians(-a), 0, 0)
            turn.keyframe_insert('rotation_euler', frame=i)
        try:
            for fc in turn.animation_data.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = 'LINEAR'
        except AttributeError:      # (Blender 5: the curves live in the action's layers)
            for la in turn.animation_data.action.layers:
                for st in la.strips:
                    for bag in st.channelbags:
                        for fc in bag.fcurves:
                            for kp in fc.keyframe_points:
                                kp.interpolation = 'LINEAR'
        s.frame_start, s.frame_end = 0, len(LID)
        s.render.use_motion_blur = True
        s.render.motion_blur_shutter = .32
        s.render.motion_blur_position = 'CENTER'
        for o in s.objects:
            if hasattr(o, 'cycles'):
                try:
                    o.cycles.use_deform_motion = False
                except AttributeError:
                    pass
        for i in range(len(LID)):
            s.frame_set(i)
            # what moves needs fewer pixels and samples than the frame it rests on
            last = i == len(LID) - 1
            s.render.resolution_percentage = 100 if last else 67
            for kind in ('base', 'inner'):
                n = f'{t}-open{i:02d}-{kind}'
                if have(n):
                    continue
                if kind == 'base':
                    g.base(True)
                    g.inside(0)
                    s.cycles.samples = smp if last else smp // 2
                else:
                    g.base(False)
                    g.inside(1, 1 if LID[i] < HIDE_SLIT else 0)
                    s.cycles.samples = smp * 2 // 3 if last else 12
                take(n)
    if 'mini' in what:
        minis(t, 64)
