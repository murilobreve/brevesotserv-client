"""The chests' sheets of the game, from the passes.

    sheets.py TIER... [still] [glint] [open] [icons]     (nothing named: all)

into data/images/mythos/chests (or $OUT/chests):
TIER.png         the closed chest (CARD's size), with its shadow
TIER_glow.png    what the stone (and the gold's slit) adds at its brightest
TIER_glint.png   the glint: GLINTS frames, side by side
TIER_open.png    the opening: 14 frames of the whole canvas, 7 a row
TIER_full.png    the open chest at rest (the opening's last frame, finer)
TIER_light.png   three moments of the light over it
Glow, glint and light carry only what they add to the chest under them.
And the icons, into data/images/mythos/atlas: 56, 80, 128 px of the large
chest, 32 and 40 of the simple one with straps, 16 and 24 of the simplest.
"""
from light import *
import imagequant, oxipng, io

SS = 3
CARD = (12, 66, 184, 170)
CARD_BG = np.array([0x49] * 3, np.float32) / 255
PAGE_BG = np.array([0x30, 0x30, 0x31], np.float32) / 255
GLINT = list(range(2, 17))      # the places of the hoop (render.py)
LEAST, GLINT_SAVE, SHEEN = (.03, .12), (96, 0), .28
GLINT_GAIN = {'wood': .44, 'silver': .62, 'gold': .46}
# how bright the inside is, and how much of its light stands in the air, by frame
#          0    1    2    3    4     5     6     7     8     9     10    11    12    13
POWER = [.00, .00, .00, .80, 1.25, 1.60, 1.90, 2.05, 1.95, 1.72, 1.48, 1.26, 1.10, 1.00]
AIR =   [.00, .00, .00, .15, .35,  .75, 1.35, 1.95, 2.20, 2.00, 1.65, 1.35, 1.12, 1.00]
REACH = [.10, .10, .10, .12, .20,  .36,  .60,  .88, 1.15, 1.22, 1.16, 1.08, 1.03, 1.00]
SLIT_REST, SLIT_LIT = 2.4, 7.0   # of the gold only
WARM = np.array([1, .84, .52], np.float32)
# the inner light of the open chest at rest, and how much more of it there is before (POWER)
STAND = {'wood': (2.1, .5), 'silver': (1.35, 1), 'gold': (1.35, 1)}


def quant(im, colors=256, q=(60, 96), dither=.75):
    """An RGBA picture with its own palette."""
    im = im.convert('RGBA')
    a = np.asarray(im).copy()
    a[a[..., 3] < 2] = 0
    im = Image.fromarray(a)
    out = imagequant.quantize_pil_image(im, dithering_level=dither, max_colors=colors, min_quality=0, max_quality=q[1])
    b = io.BytesIO()
    out.save(b, 'PNG')
    return oxipng.optimize_from_memory(b.getvalue(), level=5, strip=oxipng.StripChunks.all())


def save(path, im, colors=256, dither=.75):
    data = quant(im, colors, dither=dither) if colors else None
    if data is None:
        b = io.BytesIO()
        im.save(b, 'PNG')
        data = oxipng.optimize_from_memory(b.getvalue(), level=5, strip=oxipng.StripChunks.all())
    open(path, 'wb').write(data)
    print(os.path.basename(path), im.size, len(data), flush=True)
    return len(data)


def over(im, bg):
    a = np.asarray(im).astype(np.float32) / 255
    return a[..., :3] * a[..., 3:] + bg * (1 - a[..., 3:])


def added(base, lit, bg, least=.010, knee=0):
    """The picture that drawn over `base` gives `lit` (display values, over the colour bg).
    What adds less than `least` is dropped; up to `knee` it comes in softly."""
    b, t = over(base, bg), over(lit, bg)
    d = np.maximum(t - b, 0)
    a = (d / np.maximum(1 - b, 1e-3)).max(-1)
    c = b + d / np.maximum(a, 1e-4)[..., None]
    a = np.where(a < least, 0, a * (step(least, knee, a) if knee else 1))
    out = np.concatenate([np.clip(c, 0, 1), np.clip(a, 0, 1)[..., None]], -1)
    out[a <= 0] = 0
    return Image.fromarray((out * 255 + .5).astype(np.uint8))


def big(a, w, h):
    """A pass drawn at fewer pixels, brought to the size of the others."""
    return a if a.shape[:2] == (h, w) else np.clip(resize(a, w, h), 0, None)


def floor(tier, part=None):
    f = shadow((CW, CH), SS, GEO[tier]['ground'])
    if part:
        x, y, w, h = part
        f = f[y * SS:(y + h) * SS, x * SS:(x + w) * SS]
    return f


class Tier:
    def __init__(self, t):
        self.t = t
        self.base = load(f'{t}-base')
        self.al = np.clip(self.base[..., 3], 0, 1)
        self.gem = load(f'{t}-gem')[..., :3] if os.path.exists(D + f'{t}-gem.exr') else None
        self.slit = load(f'{t}-slit')[..., :3] * (WARM if t == 'gold' else 1)
        self.floor = floor(t, CARD)

    def closed(self, gem=0, slit=None, glint=None, gain=0, size=None, sharp=.35, with_floor=True):
        light = self.base[..., :3].copy()
        rest = SLIT_REST if self.t == 'gold' else 0
        s = rest if slit is None else slit
        halo = None
        if self.gem is not None and gem:
            light = light + self.gem * gem
            halo = bloom(self.gem * gem * 1.6, SS, .8)
        if s:
            light = light + self.slit * s
            b = bloom(self.slit * s * 1.4, SS, .9)
            halo = b if halo is None else halo + b
        if glint is not None:
            light = light + glint * gain
            b = bloom(glint * gain, SS, .35)
            halo = b if halo is None else halo + b
        w, h = size or (CARD[2], CARD[3])
        return finish(light, self.al, w, h, sharp, halo=halo, floor=self.floor if with_floor else None)


def still(out, t):
    c = Tier(t)
    b = c.closed()
    total = save(f'{out}/{t}.png', b)
    if t != 'wood':
        total += save(f'{out}/{t}_glow.png', added(b, c.closed(gem=1.0 if t == "gold" else 1.7, slit=SLIT_LIT if t == 'gold' else 0), CARD_BG), 128)
    return total


def satin(c, g):
    """The glint as the eye wants it: sharp on the metal, a soft sheen on lacquer and wood."""
    if c.t == 'wood':
        return g
    r, gr, b = (np.maximum(c.base[..., k], 1e-4) for k in range(3))
    metal = step(.14, .34, gr / r) if c.t == 'gold' else step(.42, .72, r / b)
    metal = blur(metal, .35 * SS)[..., None]
    # (its own light only: what shines on the metal beside it must not wash it out)
    own = (1 - metal) * (c.al > .5)[..., None]
    sheen = blur(g * own, 5 * SS) / np.maximum(blur(own, 5 * SS), .08)
    return g * metal + np.minimum(sheen, .5) * own * SHEEN


def glint(out, t):
    c = Tier(t)
    b = c.closed()
    n = len(GLINT)
    per = 8
    rows = -(-n // per)
    sheet = Image.new('RGBA', (CARD[2] * per, CARD[3] * rows))
    for k, i in enumerate(GLINT):
        g = satin(c, big(load(f'{t}-glint{i:02d}')[..., :3], CARD[2] * SS, CARD[3] * SS))
        im = added(b, c.closed(glint=g, gain=GLINT_GAIN[t]), CARD_BG, *LEAST)
        sheet.paste(im, (k % per * CARD[2], k // per * CARD[3]))
    return save(f'{out}/{t}_glint.png', sheet, *GLINT_SAVE)


def opening(out, t):
    f = floor(t)
    frames = []
    stand, more = STAND[t]
    c = Tier(t)
    first = Image.new('RGBA', (CW, CH))
    first.paste(c.closed(), CARD[:2])
    for i in range(14):
        if i == 0:
            frames.append(first)
            continue
        b, n = (big(load(f'{t}-open{i:02d}-{k}'), CW * SS, CH * SS) for k in ('base', 'inner'))
        early = i < 3
        p = {1: 1.6, 2: 1.2}[i] if early else POWER[i] ** more * stand
        frames.append(open_picture(t, b, n, p, i * .22, i / 10 if 4 < i < 13 else None, AIR[i], floor=f, reach=REACH[i], spark_k=min(1, (13 - i) / 3)))
    sheet = Image.new('RGBA', (CW * 7, CH * 2))
    for i, im in enumerate(frames):
        sheet.paste(im, (i % 7 * CW, i // 7 * CH))
    total = save(f'{out}/{t}_open.png', sheet) + save(f'{out}/{t}_full.png', frames[13])
    # the light goes on breathing over the last frame
    b, n = load(f'{t}-open13-base'), load(f'{t}-open13-inner')
    s2 = Image.new('RGBA', (CW * 3, CH))
    for k in range(3):
        im = open_picture(t, b, n, 1.25 * stand, 13 * .22 + k * 2.1, None, 1.9, floor=f, reach=1.12)
        s2.paste(added(frames[13], im, PAGE_BG, .012), (k * CW, 0))
    return total + save(f'{out}/{t}_light.png', s2, 128)


SHARP = {16: .90, 24: .75, 32: .60, 40: .55, 56: .60, 80: .45, 128: .35}
MARGIN = {16: .0, 24: .0, 32: .01, 40: .015, 56: .015, 80: .02, 128: .025}


def square(light, al, margin):
    on = al > .03
    ys, xs = np.where(on.any(1))[0], np.where(on.any(0))[0]
    y0, y1, x0, x1 = ys[0], ys[-1] + 1, xs[0], xs[-1] + 1
    n = int(max(y1 - y0, x1 - x0) * (1 + 2 * margin))
    o = np.zeros((n, n, 4), np.float32)
    y, x = (n - (y1 - y0)) // 2, (n - (x1 - x0)) // 2
    o[y:y + y1 - y0, x:x + x1 - x0, :3] = light[y0:y1, x0:x1]
    o[y:y + y1 - y0, x:x + x1 - x0, 3] = al[y0:y1, x0:x1]
    return o


def icon(t, n):
    if n <= 40:
        a = load(f'mini-{t}-' + ('b' if n < 32 else 'a'))
        light, al, sat, con = a[..., :3], np.clip(a[..., 3], 0, 1), 1.16, 1.16
    else:
        c = Tier(t)
        light = c.base[..., :3] + (c.slit * 2.2 if t == 'gold' else 0)
        if c.gem is not None:
            light = light + c.gem * .35
        al, sat, con = c.al, 1.12, 1.10
    o = square(light, al, MARGIN[n])
    return finish(o[..., :3], o[..., 3], n, n, SHARP[n], sat=sat, contrast=con)



def icons(out, t):
    return sum(save(f'{out}/{t}{n}.png', icon(t, n), 256 if n >= 80 else 0) for n in SHARP)


if __name__ == '__main__':
    root = os.environ.get('OUT') or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'data', 'images', 'mythos')
    names = [a for a in sys.argv[1:] if a in EDGE]
    what = [a for a in sys.argv[1:] if a not in EDGE] or ['still', 'glint', 'open', 'icons']
    for t in names:
        for w in what:
            to = os.path.join(root, 'atlas' if w == 'icons' else 'chests')
            os.makedirs(to, exist_ok=True)
            {'still': still, 'glint': glint, 'open': opening, 'icons': icons}[w](to, t)
