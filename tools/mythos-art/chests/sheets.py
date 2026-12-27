"""The cases' pictures of the game.

    sheets.py TIER... [still] [glint] [open] [scene] [icons]     (nothing named: all)

into data/images/mythos/chests (or $OUT/chests); of `simple`, which has no card,
only what the game shows, the opening and the icons:
TIER.png         the shut case (CARD), with its shadow
TIER_glow.png    what the seam lets out at its brightest (silver, gold)
TIER_glint.png   the glint: GLINTS frames, 8 a row
TIER_open.png    the opening: 14 frames of STAGE, 7 a row
TIER_full.png    the open case at rest (the opening's last frame, finer)
TIER_light.png   three moments of the light over it
TIER_scene.png   the opening over a character's head (game_reveal), of the
                 Store's gem cases only: the same 14 frames at half the size
Glow, glint and light carry only what they add to the case under them.
And the icons, into data/images/mythos/atlas."""
import sys
from case import *
from light import *

CARD = Canvas(184, 170, .1735, 92, 153)
STAGE = Canvas(208, 236, .1650, 104, 222)
CARD_BG, PAGE_BG = np.float32([0x49] * 3) / 255, np.float32([0x30, 0x30, 0x31]) / 255
SHARP = .45

#         0    1    2    3    4     5     6     7     8     9     10    11    12    13
LID =    [0,   2.2, .8,  7,   20,   38,   57,   75,   89,   97.5, 100.4, 98.8, 96.7, 95.7]
POWER =  [1,   1,   1,   1.2, 1.45, 1.75, 2.05, 2.25, 2.15, 1.85, 1.55, 1.30, 1.12, 1]
AIR =    [0,   .05, .05, .18, .40,  .80,  1.35, 1.90, 2.10, 1.90, 1.55, 1.28, 1.10, 1]
REACH =  [.1,  .1,  .1,  .12, .20,  .36,  .60,  .88,  1.15, 1.22, 1.16, 1.08, 1.03, 1]
CHANGE = [0,   .55, 1] + [1] * 11                       # from the shut body to the open one: the latches jump
LOCK = {1: (1, 1), 2: (5, 1), 3: (13, 1), 4: (26, .9), 5: (43, .6), 6: (55, .25)}   # the padlock drops: how far, how clear


def lit(tier, pre, view, light, floor, sharp=SHARP):
    """The case (work size) shrunk, on its shadow, with `light` (linear, any size) in the air."""
    a = shrink(np.concatenate([tone(pre[..., :3] / np.maximum(pre[..., 3:], 1e-3)) * pre[..., 3:], pre[..., 3:]], -1), view.w, view.h)
    im = np.asarray(shown(a, sharp)).astype(np.float32) / 255
    a = np.concatenate([linear(im[..., :3]) * im[..., 3:], im[..., 3:]], -1).astype(np.float32)
    f = cv2.resize(floor, (view.w, view.h), interpolation=cv2.INTER_AREA)[..., None]
    a = np.concatenate([a[..., :3], a[..., 3:] + f * (1 - a[..., 3:])], -1)
    if light is not None:
        a = light_over(a, np.clip(cv2.resize(light, (view.w, view.h), interpolation=cv2.INTER_AREA), 0, None))
    return shown(a)


def opening(out, tier):
    c, v = Case(tier), STAGE
    floor, mouth = shadow(v.at(shape.FOOT), v.w, v.h, 4), v.at(shape.MOUTH)
    def frame(i, air=None, phase=None, reach=None, dust=True):
        p = c.draw(v, LID[i], POWER[i], CHANGE[i], LOCK.get(i))
        if i == 0:
            p = over(c.layer(c.shut, v), p * 0)
        glow = beam(tier, mouth, v.w, v.h, AIR[i] if air is None else air, i * .22 if phase is None else phase, REACH[i] if reach is None else reach)
        b = bloom(p[..., :3] * c.layer(c.lit, v)[..., None], SS, .5 * AIR[i])
        glow = glow + cv2.resize(b, (v.w * 2, v.h * 2), interpolation=cv2.INTER_LINEAR)
        if dust and 4 < i < 13:
            glow = glow + sparks(tier, mouth, v.w, v.h, i / 10) * min(1, (13 - i) / 3)
        return lit(tier, p, v, glow if i else None, floor)
    return [frame(i) for i in range(14)], frame


def flat(im, bg):
    a = np.asarray(im).astype(np.float32) / 255
    return a[..., :3] * a[..., 3:] + bg * (1 - a[..., 3:])


def added(base, lit_, bg, least=.010, knee=0):
    """The picture that drawn over `base` gives `lit_` (as shown, over the colour bg).
    What adds less than `least` is dropped; up to `knee` it comes in softly."""
    b, t = flat(base, bg), flat(lit_, bg)
    d = np.maximum(t - b, 0)
    a = (d / np.maximum(1 - b, 1e-3)).max(-1)
    c = b + d / np.maximum(a, 1e-4)[..., None]
    a = np.where(a < least, 0, a * (step(least, knee, a) if knee else 1))
    out = np.concatenate([np.clip(c, 0, 1), np.clip(a, 0, 1)[..., None]], -1)
    out[a <= 0] = 0
    return Image.fromarray((out * 255 + .5).astype(np.uint8))


def seam(tier, v):
    """The light behind the shut lid, where nothing stands before the seam."""
    edge, hot = (np.float32(c) for c in EDGE[tier])
    m = np.zeros((v.h * SS, v.w * SS), np.uint8)
    for a, b in shape.SLITS:
        p = [q for q in shape.CUT if a <= q[0] <= b]
        cv2.polylines(m, [np.round((v.at(p) + (0, .35)) * SS * 16).astype(np.int32)], False, 255, int(.9 * SS), cv2.LINE_AA, 4)
    m = m.astype(np.float32) / 255
    near, far = blur(m, .9 * SS), blur(m, 4.5 * SS)
    return (m * 1.5)[..., None] * (hot * .8 + .2) + (near * .9)[..., None] * (hot * .6 + edge * .4) + (far * 1.1)[..., None] * edge


def sweep(v):
    """How far along the case each pixel is for the light that runs over it: its
    front from left to right, a little slanted, then its side; and where the case is."""
    y, x = np.mgrid[0:v.h * SS, 0:v.w * SS].astype(np.float32) / SS
    y, x = (y - v.m[1, 2]) / v.scale, (x - v.m[0, 2]) / v.scale        # in the picture
    out = np.zeros(x.shape, np.float32)
    def face(corners, values):
        """`values`: of its four corners."""
        q = np.float32(corners)
        m = cv2.getPerspectiveTransform(q, np.float32([(0, 0), (1, 0), (1, 1), (0, 1)]))
        d = m[2, 0] * x + m[2, 1] * y + m[2, 2]
        a, b = (m[0, 0] * x + m[0, 1] * y + m[0, 2]) / d, (m[1, 0] * x + m[1, 1] * y + m[1, 2]) / d
        on = np.zeros(x.shape, np.uint8)
        c = q.mean(0)
        cv2.fillConvexPoly(on, np.round((v.at(c + (q - c) * 1.03)) * SS * 16).astype(np.int32), 1, cv2.LINE_8, 4)
        k = (values[0] * (1 - a) + values[1] * a) * (1 - b) + (values[3] * (1 - a) + values[2] * a) * b
        out[on > 0] = k[on > 0]
    face([(30, 763), (727, 874), (738, 1354), (59, 1226)], (0, 1, 1.16, .16))          # the front
    face([(727, 874), (989, 709), (962, 1185), (738, 1354)], (1.04, 1.30, 1.40, 1.16))  # the side
    f = {n: s for n, s, *_ in shape.faces(0)}
    face(f['lip'], (-.05, .95, .98, -.02))
    face(f['lipend'], (.99, 1.26, 1.28, 1.02))
    face(f['slope'], (-.02, .98, .92, -.08))
    face(f['end'], (.90, 1.16, 1.22, .96))
    face(f['top'], (-.04, .96, 1.18, .18))
    return out


GLINTS, SWEEP = 15, (-.16, 1.58)
GLINT = {'simple': (.55, .10), 'wood': (.55, .10), 'silver': (.75, .26), 'gold': (.70, .20)}     # how much brighter the paint, how much white on it


def still(out, tier):
    c, v = Case(tier), CARD
    floor, pre = shadow(v.at(shape.FOOT), v.w, v.h, 4), c.layer(c.shut, v)
    base = lit(tier, pre, v, None, floor)
    total = save(f'{out}/{tier}.png', base)
    if tier in ('silver', 'gold'):
        total += save(f'{out}/{tier}_glow.png', added(base, lit(tier, pre, v, seam(tier, v) * GAIN[tier], floor), CARD_BG, .012), 128)
    return total


def glint(out, tier):
    c, v = Case(tier), CARD
    floor, pre = shadow(v.at(shape.FOOT), v.w, v.h, 4), c.layer(c.shut, v)
    base, along = lit(tier, pre, v, None, floor), sweep(v)
    l = srgb(pre[..., :3]).max(-1)
    # what shines: the edges and the clear parts more than the flat paint, dirt and the label less
    w = np.clip(.35 + 1.1 * step(.0, .16, l - blur(l, 5 * SS)) + .35 * l, .3, 1.5)[..., None]
    paint, white = GLINT[tier]
    sheet = Image.new('RGBA', (v.w * 8, v.h * 2))
    for i in range(GLINTS):
        t = SWEEP[0] + (SWEEP[1] - SWEEP[0]) * i / (GLINTS - 1)
        g = np.exp(-((along - t) / .075) ** 2) + .30 * np.exp(-((along - t + .19) / .035) ** 2)
        g = (g * step(-.16, .02, t) * step(1.60, 1.40, t))[..., None] * w
        p = np.concatenate([pre[..., :3] * (1 + paint * g) + white * g * pre[..., 3:] * np.float32([1, .97, .90] if tier != 'silver' else [.95, .98, 1]), pre[..., 3:]], -1).astype(np.float32)
        sheet.paste(added(base, lit(tier, p, v, None, floor), CARD_BG, .03, .10), (i % 8 * v.w, i // 8 * v.h))
    return save(f'{out}/{tier}_glint.png', sheet, 96, 0)


def opened(out, tier):
    frames, frame = opening(out, tier)
    v = STAGE
    sheet = Image.new('RGBA', (v.w * 7, v.h * 2))
    for i, im in enumerate(frames):
        sheet.paste(im, (i % 7 * v.w, i // 7 * v.h))
    total = save(f'{out}/{tier}_open.png', sheet) + save(f'{out}/{tier}_full.png', frames[13])
    # the light goes on breathing over the last frame
    three = Image.new('RGBA', (v.w * 3, v.h))
    for k in range(3):
        three.paste(added(frames[13], frame(13, 1.9, 13 * .22 + k * 2.1, 1.12, False), PAGE_BG, .012), (k * v.w, 0))
    return total + save(f'{out}/{tier}_light.png', three, 128)


def scene(out, tier):
    frames, _ = opening(out, tier)
    w, h = STAGE.w // 2, STAGE.h // 2
    sheet = Image.new('RGBA', (w * 7, h * 2))
    for i, im in enumerate(frames):
        a = np.asarray(im).astype(np.float32) / 255
        small = shrink(np.concatenate([linear(a[..., :3]) * a[..., 3:], a[..., 3:]], -1).astype(np.float32), w, h)
        sheet.paste(shown(small, .35), (i % 7 * w, i // 7 * h))
    return save(f'{out}/{tier}_scene.png', sheet)


ICONS = {16: .8, 24: .7, 32: .6, 40: .55, 56: .5, 80: .45, 128: .35}


def icons(out, tier):
    total, whole, simple = 0, read(f'{HERE}/source/{tier}-shut.webp'), read(f'{HERE}/source/{tier}-mini.webp')
    for n, sharp in ICONS.items():
        a = simple if n <= 40 else whole
        ys, xs = np.where(a[..., 3] > .3)
        x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
        side = max(x1 - x0, y1 - y0) * (1.0 if n < 40 else 1.03)
        k = n * 8 / side
        m = np.array([[k, 0, n * 4 - k * (x0 + x1) / 2], [0, k, n * 4 - k * (y0 + y1) / 2], [0, 0, 1]], float)
        big = cv2.warpPerspective(blur(a, max(0, .35 / k)), m, (n * 8, n * 8), flags=cv2.INTER_LINEAR)
        total += save(f'{out}/{tier}{n}.png', shown(shrink(big, n, n), sharp, 1.06, 1.10), 256 if n >= 80 else 0)
    return total


if __name__ == '__main__':
    root = os.environ.get('OUT') or os.path.join(HERE, '..', '..', '..', 'data', 'images', 'mythos')
    names = [a for a in sys.argv[1:] if a in EDGE]
    what = [a for a in sys.argv[1:] if a not in EDGE] or ['still', 'glint', 'open', 'scene', 'icons']
    for tier in names or EDGE:
        for w in what:
            gem = tier in ('emerald', 'sapphire', 'amethyst', 'ruby')
            if w in ('still', 'glint') and (tier == 'simple' or gem) or w == 'open' and gem or w == 'scene' and not gem:
                continue
            to = os.path.join(root, 'atlas' if w == 'icons' else 'chests')
            os.makedirs(to, exist_ok=True)
            {'still': still, 'glint': glint, 'open': opened, 'scene': scene, 'icons': icons}[w](to, tier)
