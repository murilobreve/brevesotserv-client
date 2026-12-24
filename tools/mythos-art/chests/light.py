"""The light that comes out of an open chest, and the open chest's pictures."""
import json
from paint import *

D = PASSES + '/'
CW, CH = 208, 236
EDGE = {'wood': ((1.0, .46, .13), (1.0, .72, .35)), 'silver': ((.13, .42, 1.0), (.66, .87, 1.0)), 'gold': ((1.0, .47, .04), (1.0, .77, .27))}
BODY, CORE, MIST = 1.15, 1.4, .34
WALL = {'wood': .80, 'silver': .92, 'gold': .92}
GAIN = {'wood': .62, 'silver': .85, 'gold': 1.0}
GEO = json.load(open(D + 'geo.json')) if os.path.exists(D + 'geo.json') else {}


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def poly(points, ss):
    im = Image.new('L', (CW * ss, CH * ss))
    ImageDraw.Draw(im).polygon([(x * ss, y * ss) for x, y in points], fill=255)
    return np.asarray(im).astype(np.float32) / 255


def beam(tier, power=1.0, phase=0.0, reach=1.0, ss=2):
    """Light standing in the air over the opening: linear, premultiplied, (CH*ss, CW*ss, 3)."""
    g = GEO[tier]
    o = np.array(g['opening'])
    cx, cy = o.mean(0)
    y, x = np.mgrid[0:CH * ss, 0:CW * ss].astype(np.float32) / ss
    # the near edges of the opening: no light under them
    (x0, y0), (x1, y1) = o[0], o[1]
    (x3, y3) = o[3]
    front = y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    side = y0 + (y3 - y0) * (x - x0) / (x3 - x0)
    cut = np.where(x < x0, side, front)
    above = step(.8, -2.0, y - cut)
    h = cy + 10 - y
    hp = np.maximum(h, 0)
    half = 50 + .34 * hp
    u = (x - (cx + .05 * h)) / half
    # shafts: they start from a point far under the chest, so they lean outwards
    a = np.arctan2(x - cx, h + 74)
    n = .50 * np.sin(a * 17 + 1.1 + phase) + .32 * np.sin(a * 31 - .7 - phase * 1.6) + .22 * np.sin(a * 53 + 2.1 + phase * .7)
    shaft = np.clip(1 + .85 * n * step(2, 46, h), .05, 2)
    fade = np.exp(-hp / (40 * reach)) * step(150, 60, h) * step(-14, 8, h)
    body = (1 - step(.30, 1.10, np.abs(u))) * fade
    # the source itself, low in the chest, behind the near edge
    sx, sy = cx - 2, cy + 7
    q = ((x - sx) / 40) ** 2 + ((y - sy + (x - sx) * .13) / 9.5) ** 2
    core = np.exp(-q) 
    mist = blur(poly(g['opening'], ss), 9.0 * ss)
    edge, hot = (np.array(c, np.float32) for c in EDGE[tier])
    k = GAIN[tier] * power
    warm = np.clip(hp / 55, 0, 1)[..., None]            # white-warm at the source, the tier's colour higher up
    tint = (edge * .35 + hot * .65) * (1 - warm) + (edge * .85 + hot * .15) * warm
    out = (body * shaft * BODY * k)[..., None] * tint + (core * CORE * k)[..., None] * (hot * .92 + .08) + (mist * MIST * k)[..., None] * (edge * .7 + hot * .3)
    return out * above[..., None]


_walls = {}


def walls(tier, ss):
    """The walls stand next to the lamp: a little of its light keeps their slope, the core burns before them."""
    if (tier, ss) not in _walls:
        _walls[tier, ss] = 1 - WALL[tier] * np.clip(blur(poly(GEO[tier]['opening'], ss), .8 * ss) * 1.3, 0, 1)
    return _walls[tier, ss]


def bloom(light, ss, amount=1.0):
    """What a camera adds around very bright things."""
    hot = np.maximum(light - .55, 0)
    small = resize(hot, light.shape[1] // ss, light.shape[0] // ss)
    b = blur(small, 1.6) * .30 + blur(small, 5) * .26 + blur(small, 13) * .22
    return resize(np.clip(b, 0, None) * amount, light.shape[1], light.shape[0])


def sparks(tier, t, ss, seed=4, count=13):
    """Dust in the light: a few points that rise and fade. t runs from 0 (closed) to 1 (open) and on."""
    r = np.random.default_rng(seed)
    g = np.array(GEO[tier]['opening']).mean(0)
    out = np.zeros((CH * ss, CW * ss, 3), np.float32)
    y, x = np.mgrid[0:CH * ss, 0:CW * ss].astype(np.float32) / ss
    hot = np.array(EDGE[tier][1], np.float32) * .6 + .4
    for i in range(count):
        px, born, speed, size, high = r.uniform(-46, 46), r.uniform(.25, .75), r.uniform(.7, 1.2), r.uniform(.42, .78), r.uniform(26, 78)
        a = (t - born) * speed / .8
        if a <= 0 or a >= 1:
            continue
        k = math_sin(a) * r.uniform(.6, 1.0)
        X, Y = g[0] + px * (1 + .25 * a), g[1] - 6 - high * (1 - (1 - a) ** 2)
        d = (x - X) ** 2 + (y - Y) ** 2
        out += (np.exp(-d / (2 * size ** 2)) * 1.5 * k + np.exp(-d / (2 * (size * 3.2) ** 2)) * .22 * k)[..., None] * hot
    return out


def math_sin(a):
    return float(np.sin(np.pi * a) ** .8)


def up(a, ss):
    return resize(a, CW * ss, CH * ss)


def open_picture(tier, base, inner, power=1.0, phase=0.0, spark=None, air=1.0, gem=None, gem_k=0.0, ss=3, floor=None, sharp=.35, reach=1.0, spark_k=1.0):
    """base, inner: passes (premultiplied linear). power: the light inside. air: how much of it stands in the air."""
    inner = inner[..., :3] * walls(tier, ss)[..., None]
    light = base[..., :3] + inner * power
    if gem is not None:
        light = light + gem * gem_k
    al = np.clip(base[..., 3], 0, 1)
    halo = up(beam(tier, air, phase, reach), ss) + bloom(inner * power, ss, .9)
    if spark is not None:
        halo = halo + up(sparks(tier, spark, 2), ss) * spark_k
    return finish(light, al, CW, CH, sharp, halo=np.clip(halo, 0, None), floor=floor)
