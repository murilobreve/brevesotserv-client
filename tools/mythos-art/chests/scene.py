"""Passes of a chest, in linear light, all on one grid of pixels.

One canvas for the three chests and for every angle of the lid: CW x CH px of
the game, drawn SS times larger. The card of the window shows a part of it
(CARD), the stage the whole.
"""
import sys, os, time
from model import *
import OpenEXR

SS = 3
CW, CH = 208, 236
P = 79.0                       # px of the game for one unit
FLOOR = 24                     # px under the foot of the chest, for its shadow
CARD = (12, 66, 184, 170)      # x, y, w, h of the closed chest in the canvas
DIR = os.environ.get('CHEST_PASSES') or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'passes')


def stage(ss=SS, samples=48, part=None):
    """The kit's scene seen through our canvas; part = (x, y, w, h) draws only that."""
    s = start(64, samples, target=(0, 0, .60), dist=9.2)
    cam = s.camera.data
    s.render.resolution_x, s.render.resolution_y = CW * ss, CH * ss
    cam.sensor_fit, cam.sensor_width = 'HORIZONTAL', 36
    cam.lens = P * 9.2 * 36 / CW
    # the ground line (the near foot) stands FLOOR px over the lower edge
    from bpy_extras.object_utils import world_to_camera_view as see
    bpy.context.view_layer.update()
    k = 1 - TAPER
    q = [see(s, s.camera, V((x * W / 2 * k, y * D / 2 * k, 0))) for x in (-1, 1) for y in (-1, 1)]
    low = min(p.y for p in q) * CH
    mid = sum(see(s, s.camera, V((x * W / 2, y * D / 2, z))).x for x in (-1, 1) for y in (-1, 1) for z in (0, H)) / 8 * CW
    cam.shift_y = (low - FLOOR) / CW
    cam.shift_x = (mid - CW / 2) / CW
    s.render.image_settings.file_format = 'OPEN_EXR'
    s.render.image_settings.color_mode = 'RGBA'
    s.render.image_settings.color_depth = '16'
    s.render.use_persistent_data = True
    if part:
        x, y, w, h = part
        s.render.use_border = s.render.use_crop_to_border = True
        s.render.border_min_x, s.render.border_max_x = x / CW, (x + w) / CW
        s.render.border_min_y, s.render.border_max_y = 1 - (y + h) / CH, 1 - y / CH
    return s


def read(path):
    """The picture as (h, w, 4), premultiplied, linear."""
    with OpenEXR.File(path) as f:
        ch = f.channels()
        if 'RGBA' in ch:
            return np.array(ch['RGBA'].pixels, np.float32)
        return np.stack([np.array(ch[c].pixels, np.float32) for c in 'RGBA'], -1)


def take(name):
    os.makedirs(DIR, exist_ok=True)
    p = f'{DIR}/{name}.exr'
    t = time.time()
    shoot(p)
    print('done', name, round(time.time() - t, 1), flush=True)
    return p


class Light:
    """Turns the lamps, the room, the stone and the slit on and off."""

    def __init__(self, tier, parts):
        self.lamps = [o for o in bpy.context.scene.objects if o.type == 'LIGHT' and not o.name.startswith('inner')]
        self.bg = [x for x in bpy.context.scene.world.node_tree.nodes if x.type == 'BACKGROUND'][0].inputs[1]
        self.room = self.bg.default_value
        g = parts['mats'].get('gem')
        self.gem = g and g.node_tree.nodes['Principled BSDF'].inputs['Emission Strength']
        self.rest = self.gem and self.gem.default_value
        self.metal = [parts['mats'][k].node_tree.nodes['Principled BSDF'].inputs['Emission Strength'] for k in ('metal', 'rivet')]
        self.shine = [m.default_value for m in self.metal]
        self.glow = parts['glow']

    def inside(self, k, slit=0):
        """The light inside the chest (0 to 1), and in the slit of the closed lid."""
        self.glow['pool'].default_value = 5.0 * k
        self.glow['lamp'].energy = 13 * k
        self.glow['heart'].energy = 15 * k
        self.glow['slit'].default_value = 3.0 * slit
        self.glow['strip'].hide_render = not slit

    def base(self, on=True):
        for o in self.lamps:
            o.hide_render = not on
        self.bg.default_value = self.room if on else 0
        for m, rest in zip(self.metal, self.shine):
            m.default_value = rest if on else 0
        if self.gem:
            self.gem.default_value = self.rest if on else 0


HOOP = []


def hoop(at=0, power=9, tilt=.30, color=(1, 1, 1)):
    """The glint: a hoop of light around the chest that slides along it, seen only by what shines."""
    c = V((0, 0, .50))
    if not HOOP or HOOP[0].name not in bpy.data.objects:
        HOOP.clear()
        for k in range(6):
            o = area('hoop', (0, -1, 0), (.15, .86), power, color)
            o.visible_camera = o.visible_diffuse = False
            HOOP.append(o)
    for k, o in enumerate(HOOP):
        a = math.radians(-26 + 33 * k)
        p = c + V((at + tilt * (math.sin(a) - .2), -math.cos(a) * 1.62, math.sin(a) * 1.50))
        o.location = p
        d = (c + V((p.x, 0, 0)) - p).normalized()
        # short side along x, long side along the hoop
        x = V((1, 0, 0))
        z = -d
        yv = z.cross(x).normalized()
        o.rotation_euler = Matrix((x, yv, z)).transposed().to_euler()
        o.data.energy = power
    return HOOP
