"""The light that stands in the air over an open case, and what the shut one lets out."""
from paint import *

# the tier's colour, and the hot one near the source
EDGE = {'simple': ((.62, .60, .52), (1.0, .98, .90)), 'wood': ((1.0, .46, .13), (1.0, .72, .35)), 'silver': ((.13, .42, 1.0), (.66, .87, 1.0)), 'gold': ((1.0, .47, .04), (1.0, .77, .27)),
        # the cases monsters drop
        'wand': ((.48, .13, 1.0), (.84, .66, 1.0)), 'weapon': ((1.0, .09, .07), (1.0, .62, .42)), 'distance': ((.05, .85, .28), (.62, 1.0, .72)),
        'armor': ((.06, .34, 1.0), (.58, .82, 1.0)), 'helmet': ((.75, .80, 1.0), (1.0, 1.0, 1.0)), 'legs': ((.35, .45, .75), (.80, .88, 1.0)),
        'boots': ((1.0, .58, .18), (1.0, .86, .58)), 'shield': ((1.0, .30, .02), (1.0, .72, .30)), 'mount': ((.80, .30, .06), (1.0, .74, .42)), 'utility': ((.03, .75, .90), (.60, 1.0, 1.0)),
        # the week's task ranking
        'champion': ((1.0, .47, .04), (1.0, .77, .27)),
        # the events, football and the Bomb Arena
        'eventbox': ((.20, .80, .12), (.80, 1.0, .55)), 'eventsilver': ((.13, .42, 1.0), (.66, .87, 1.0)),
        # the Baú do Buraco Negro (blackhole.py): the light of the hole's disc
        'blackhole': ((1.0, .40, .05), (1.0, .82, .46))}
GAIN = {'simple': .40, 'wood': .55, 'silver': .80, 'gold': 1.0, 'wand': .95, 'weapon': 1.0, 'distance': .75, 'armor': .85, 'helmet': .55, 'legs': .75, 'boots': .80, 'shield': .95, 'mount': .95, 'utility': .75, 'champion': 1.0, 'eventbox': .85, 'eventsilver': .80, 'blackhole': 1.0}
# (these have no card in the Mythos window: only the opening over the head and the icons)
DROPPED = ('wand', 'weapon', 'distance', 'armor', 'helmet', 'legs', 'boots', 'shield', 'mount', 'utility', 'champion', 'eventbox', 'eventsilver', 'blackhole')


def poly(points, w, h, ss):
    m = np.zeros((h * ss, w * ss), np.uint8)
    cv2.fillPoly(m, [np.round(np.float32(points) * ss * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
    return m.astype(np.float32) / 255


def beam(tier, mouth, w, h, power=1.0, phase=0.0, reach=1.0, ss=2):
    """mouth: the opening's corners (front left, front right, back right, back left) in the game's pixels.
    Linear light, (h * ss, w * ss, 3)."""
    o = np.asarray(mouth, float)
    cx, cy = o.mean(0)
    y, x = np.mgrid[0:h * ss, 0:w * ss].astype(np.float32) / ss
    # the near edges of the opening, front and right: no light under them
    (x0, y0), (x1, y1), (x2, y2) = o[:3]
    cut = np.where(x < x1, y0 + (y1 - y0) * (x - x0) / (x1 - x0), y1 + (y2 - y1) * (x - x1) / (x2 - x1))
    above = step(.8, -2.0, y - cut)
    up = cy + 10 - y
    high = np.maximum(up, 0)
    u = (x - (cx - .04 * up)) / (50 + .34 * high)
    # shafts: they start from a point far under the case, so they lean outwards
    a = np.arctan2(x - cx, up + 74)
    n = .50 * np.sin(a * 17 + 1.1 + phase) + .32 * np.sin(a * 31 - .7 - phase * 1.6) + .22 * np.sin(a * 53 + 2.1 + phase * .7)
    shaft = np.clip(1 + .80 * n * step(2, 46, up), .05, 2)
    body = (1 - step(.30, 1.10, np.abs(u))) * np.exp(-high / (40 * reach)) * step(150, 60, up) * step(-14, 8, up) * shaft
    mist = blur(poly(o, w, h, ss), 8.0 * ss)
    edge, hot = (np.array(c, np.float32) for c in EDGE[tier])
    warm = np.clip(high / 55, 0, 1)[..., None]
    tint = (edge * .35 + hot * .65) * (1 - warm) + (edge * .85 + hot * .15) * warm
    k = GAIN[tier] * power
    return (((body * .62 * k)[..., None] * tint + (mist * .20 * k)[..., None] * (edge * .7 + hot * .3)) * above[..., None]).astype(np.float32)


def bloom(light, ss, amount=1.0, least=.42):
    """What a camera adds around very bright things."""
    small = cv2.resize(np.maximum(light - least, 0), None, fx=1 / ss, fy=1 / ss, interpolation=cv2.INTER_AREA)
    b = blur(small, 1.6) * .22 + blur(small, 5) * .24 + blur(small, 13) * .24
    return b * amount


def sparks(tier, mouth, w, h, t, ss=2, seed=4, count=13):
    """Dust in the light: a few points that rise and fade; t runs from 0 (shut) to 1 (open) and on."""
    r = np.random.default_rng(seed)
    cx, cy = np.asarray(mouth, float).mean(0)
    out = np.zeros((h * ss, w * ss, 3), np.float32)
    y, x = np.mgrid[0:h * ss, 0:w * ss].astype(np.float32) / ss
    hot = np.array(EDGE[tier][1], np.float32) * .6 + .4
    for _ in range(count):
        px, born, speed, size, high = r.uniform(-46, 46), r.uniform(.25, .75), r.uniform(.7, 1.2), r.uniform(.42, .78), r.uniform(26, 78)
        a = (t - born) * speed / .8
        if not 0 < a < 1:
            continue
        k = np.sin(np.pi * a) ** .8 * r.uniform(.6, 1.0)
        d = (x - cx - px * (1 + .25 * a)) ** 2 + (y - cy + 6 + high * (1 - (1 - a) ** 2)) ** 2
        out += (np.exp(-d / (2 * size ** 2)) * 1.5 * k + np.exp(-d / (2 * (size * 3.2) ** 2)) * .22 * k).astype(np.float32)[..., None] * hot
    return out


def shadow(foot, w, h, ss):
    """What the case leaves on the floor: its foot's outline, blurred twice."""
    p = np.asarray(foot, float)
    a, b = poly(p + (2.5, 2.0), w, h, ss), poly(p + (.5, .8), w, h, ss)
    return np.clip(np.maximum(blur(a, 5.0 * ss) * .72, blur(b, 1.5 * ss) * .95), 0, 1) * .62
