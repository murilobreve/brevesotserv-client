"""interface, screen, vip, portal, forge."""
from base import *
from base import _m


def interface(small):
    """A brass cogwheel."""
    br = polished('cog', (.92, .43, .085), (.34, .12, .02), (1.0, .70, .28), .28, .16, .05, .82)
    st = steel(.30)
    n = 8
    ro, ri = 1.0, .74
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        for da, r in ((-.235, ri), (-.155, ro), (.155, ro), (.235, ri)):
            pts.append((r * math.sin(a + da), r * math.cos(a + da)))
        for k in range(1, 4):
            b = a + .235 + (2 * math.pi / n - .47) * k / 4
            pts.append((ri * math.sin(b), ri * math.cos(b)))
    body = plate('cog', pts[::-1], .36, br, .05, loc=(0, -.18, 0))
    hole = cyl('hole', (0, 0, 0), .33, 2, None, rot=(math.pi / 2, 0, 0), bevel=0)
    groove = lathe('groove', [(.42, -.40), (.62, -.40), (.60, -.11), (.44, -.11), (.42, -.40)], None, rot=(-math.pi / 2, 0, 0))
    cut(body, hole)
    if not small:
        cut(body, groove)
    else:
        groove.hide_render = True
    o = [body, hole, groove]
    o.append(lathe('hub', [(.27, -.20), (.30, -.25), (.38, -.25), (.42, -.20), (.42, .20), (.27, .20), (.27, -.20)], st if False else br, rot=(-math.pi / 2, 0, 0)))
    face(o, .62, 11)


def _screen_picture():
    W, H = 960, 640
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    x, y = x / W, y / H
    a = np.array((14, 30, 58), np.float32) + (np.array((58, 128, 196), np.float32) - np.array((14, 30, 58), np.float32)) * np.clip(1.15 - np.hypot((x - .32) * 1.1, (y - .18) * 1.2) * 1.25, 0, 1)[..., None] ** 1.3
    band = ((x + y * .55) > .52) & ((x + y * .55) < .68)
    a = a + band[..., None] * np.array((26, 34, 40), np.float32)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def screen(small):
    """Fill the screen: a dark frame, gold corners that reach out."""
    dk = polished('gun', (.10, .11, .14), (.02, .02, .03), (.34, .36, .42), .34, .1, .03, .9)
    gd = richgold()
    pic = lamp_picture('screen', _screen_picture(), .85)
    m = pic.node_tree.nodes['Principled BSDF']
    m.inputs['Coat Weight'].default_value = .5
    o = [rbox('case', (0, 0, 0), (1.62, .16, 1.12), dk, .06, 5)]
    g = plate('glass', [(-.70, -.45), (.70, -.45), (.70, .45), (-.70, .45)], .02, pic, 0, loc=(0, -.092, 0))
    lay(g)
    o.append(g)
    t = .19 if small else .155
    L, X, Z = .56, 1.0, .76
    for sx in (-1, 1):
        for sz in (-1, 1):
            p = [(X, Z), (X - L, Z), (X - L, Z - t), (X - t, Z - t), (X - t, Z - L * .92), (X, Z - L * .92)]
            q = [(sx * a, sz * b) for a, b in p]
            o.append(plate('corner', q if sx * sz < 0 else q[::-1], .20, gd, .035, loc=(0, -.16, 0)))
    face(o, .72)


def vip(small):
    """A crown: gold, red velvet, stones."""
    gd = richgold(.22, .66)
    vel = dull(paint('velvet', (.36, .006, .014), (.08, .001, .003), (.66, .03, .04), .8, .12, 10), .1)
    ruby, saph = gem((.60, .0, .008), .55), gem((.0, .16, .95), .75)
    o = []
    n = 8
    R = .84
    def rad(z):
        return R + .07 * max(0, z) ** 1.3
    def f(u, v):
        a = 2 * math.pi * u - math.pi / 2
        t = abs(((u * n) % 1) - .5) * 2                      # 0 in a valley, 1 at a point
        top = .40 + .72 * (t ** 1.5) * (1.0 if int(round(u * n)) % 2 == 0 else .72)
        z = v * top
        r = rad(z)
        return (r * math.cos(a), r * math.sin(a), z)
    b = bent('crown', f, n * 24, 24, .075, gd)
    o.append(b)
    o.append(lathe('low', [(R - .06, -.02), (R + .06, -.03), (R + .085, .03), (R + .06, .09), (R - .02, .09)], gd))
    o.append(lathe('high', [(R + .0, .33), (R + .065, .335), (R + .085, .375), (R + .07, .415), (R + .0, .42)], gd))
    for i in range(n):
        a = 2 * math.pi * i / n - math.pi / 2
        big = i % 2 == 0
        z = .40 + .72 * (1 if big else .72)
        r = rad(z)
        o.append(ball('tip', (r * math.cos(a), r * math.sin(a), z + .05), .115 if big else .090, gd))
        s = ball('stone', (0, 0, 0), .135 if big else .10, ruby if big else saph, (1, .55, 1))
        s.location = ((R + .045) * math.cos(a), (R + .045) * math.sin(a), .215)
        s.rotation_euler = (0, 0, a + math.pi / 2)
        o.append(s)
    # velvet, gathered in the middle
    def cap(u, v):
        a = 2 * math.pi * u
        k = 1 - v
        r = .80 * math.sin(math.pi / 2 * min(1, k * 1.12)) ** .8 * (1 + .05 * math.cos(8 * a))
        z = .30 + .52 * (1 - k ** 2.4) + .04 * math.cos(8 * a) * k
        return (r * math.cos(a), r * math.sin(a), z)
    o.append(bent('velvet', cap, 96, 24, .02, vel))
    o.append(ball('button', (0, 0, .86), .12, gd))
    turn(o, (9, 0, 0), (0, 0, -.52))


def _swirl():
    S = 768
    y, x = np.mgrid[0:S, 0:S].astype(np.float32) / S * 2 - 1
    r = np.hypot(x, y) + 1e-3
    a = np.arctan2(y, x)
    n = clouds(S, S, 120, 11)
    w = .5 + .5 * np.sin(3 * a + 7.5 * np.log(r + .06) + (n - .5) * 2.4)
    k = np.clip(w * .85 + (n - .5) * .4, 0, 1)
    c = np.stack([np.interp(k, (0, .35, .7, 1), v) for v in ((44, 92, 84, 150), (10, 34, 104, 206), (112, 206, 246, 255))], -1)
    core = np.clip(1 - r / .52, 0, 1)[..., None] ** 1.5
    c = c * (1 - core) + np.array((236, 240, 255), np.float32) * core
    c = c * np.clip(1.28 - r * .62, .25, 1.1)[..., None]
    return Image.fromarray(np.clip(c, 0, 255).astype(np.uint8))


def portal(small):
    """A stone arch with something turning inside."""
    st = shades(dull(paint('stone', (.30, .285, .27), (.10, .095, .09), (.50, .48, .45), .8, .45, 5), .25), .72, 1.25)
    sw = lamp_picture('swirl', _swirl(), 1.15)
    o = []
    ri, ro, D, leg = .58, .96, .52, .72
    n = 7
    for i in range(n):
        a0, a1 = math.pi * i / n + .018, math.pi * (i + 1) / n - .018
        key = i == n // 2
        r1 = ro + (.12 if key else 0)
        r0 = ri - (.03 if key else 0)
        p = [(r0 * math.cos(a), r0 * math.sin(a)) for a in np.linspace(a0, a1, 5)] + [(r1 * math.cos(a), r1 * math.sin(a)) for a in np.linspace(a1, a0, 5)]
        d = D + (.10 if key else 0)
        o.append(plate('stone', p[::-1], d, st, .035, loc=(0, -d / 2, 0)))
    hs = (.27, .22, .23)
    for s in (-1, 1):
        z = 0
        for i, h in enumerate(hs):
            w = ro - ri + (.03 if i % 2 else 0)
            o.append(rbox('stone', (s * (ri + (ro - ri) / 2), 0, z - h / 2), (w - .01, D + (.03 if i % 2 else 0), h - .022), st, .035, 3))
            z -= h
        o.append(rbox('foot', (s * (ri + (ro - ri) / 2), 0, z - .06), (.54, D + .16, .15), st, .04, 3))
    pts = [(.60 * math.cos(a), .60 * math.sin(a)) for a in np.linspace(0, math.pi, 30)] + [(-.60, -leg - .05), (.60, -leg - .05)]
    g = plate('gate', pts, .04, sw, 0, loc=(0, .02, 0))
    lay(g)
    o.append(g)
    turn(o, (0, 0, -8), (0, 0, 0))
    for x, z in ((0, .2), (0, -.5)):
        point((x - .1, -.55, z), 5, (.38, .40, 1.0), .2)


def forge(small):
    """A blade, still glowing, on the anvil."""
    ir = polished('anvil', (.085, .092, .115), (.012, .013, .02), (.36, .38, .45), .40, .3, .10, .75)
    top = polished('anvil top', (.12, .125, .15), (.02, .02, .03), (.34, .36, .42), .75, .3, .10, .35)
    o = []
    # the anvil: face, horn, waist, feet
    o.append(rbox('face', (.24, 0, .26), (1.36, .70, .34), top, .045, 4))
    horn = []
    for i in range(25):
        t = i / 24
        horn.append((-.40 - .80 * t, 0, .26 + .13 * t ** 2, .19 * (1 - t) ** .55 + .012))
    o.append(tube('horn', horn, ir, seg=28))
    prof = [(-.40, .11), (.76, .11), (.48, -.14), (.42, -.38), (.74, -.68), (.74, -.88), (-.50, -.88), (-.50, -.68), (-.18, -.38), (-.24, -.14)]
    o.append(plate('waist', prof, .52, ir, .04, loc=(0, -.26, 0)))
    o.append(rbox('feet', (.12, 0, -.86), (1.42, .80, .20), ir, .045, 4))
    # the blade
    hot = fire('hot', .16, .10, 1.12)
    L, w = 1.58, .42 if small else .36
    b = blade('blade', L, w, .13, .62, hot, .92)
    sub = b.modifiers.new('sub', 'SUBSURF')
    sub.subdivision_type, sub.levels, sub.render_levels = 'SIMPLE', 4, 4
    solid(b)
    def hotness(x, y, z):
        t = z / L
        k = np.interp(t, (0, .10, .40, .75, 1), (.22, .42, .84, .80, .58))
        return float(k) - .25 * abs(x / (w / 2)) ** 1.5 + (.05 if x < 0 else -.05)
    heat(b, hotness)
    gd, lt = richgold(), dull(paint('grip', (.10, .028, .014), (.03, .008, .004), (.24, .08, .04), .5, .2), .3)
    tang = [rbox('guard', (0, 0, -.03), (.62, .17, .13), gd, .05, 4), cyl('grip', (0, 0, -.25), .075, .34, lt, bevel=.01), ball('pommel', (0, 0, -.45), .105, gd)]
    e = group('blade', [b, *tang])
    e.rotation_mode = 'QUATERNION'
    e.rotation_quaternion = (Matrix.Rotation(math.radians(-20), 3, 'Z') @ Matrix.Rotation(math.radians(-24), 3, 'X') @ Matrix.Rotation(math.radians(80), 3, 'Y')).to_quaternion()
    e.location = (-.52, .16, .60)
    turn(o + [e], (6, 0, 12), (0, 0, 0))
    for x, z, p in ((-.1, .62, 7), (.5, .70, 7)):
        point((x, -.55, z), p, (1.0, .30, .04), .2)


def portal_sign(n=11, out=None):
    """The tiny "teleport" sign: only the swirl, two bright arms on blue, a white heart, no dark edge."""
    S = n * 48
    y, x = np.mgrid[0:S, 0:S].astype(np.float32) / S * 2 - 1
    r = np.hypot(x, y) + 1e-4
    a = np.arctan2(y, x)
    w = .5 + .5 * np.sin(2 * a - 4.6 * r + .9)                      # two arms, a bit less than one turn
    w = np.clip((w - .5) * 2.4 + .5, 0, 1)
    c = np.stack([np.interp(w, (0, 1), v) for v in ((34, 132), (92, 214), (226, 255))], -1)
    core = np.clip(1.25 - r / .36, 0, 1)[..., None]
    c = c * (1 - core) + np.array((255, 255, 255), np.float32) * core
    edge = np.clip((r - .80) / .10, 0, 1)[..., None] * .55
    c = c * (1 - edge) + np.array((120, 190, 255), np.float32) * edge
    al = np.clip((1.05 - r) * S / 2 / 24, 0, 1)
    im = Image.fromarray(np.concatenate([np.clip(c, 0, 255), al[..., None] * 255], -1).astype(np.uint8))
    im = shrink(im, n, 40)
    im.save(out or f'{FINAL}/portal{n}.png')
    return im


ICONS = {
    'interface': (interface, {'small': True}),
    'screen': (screen, {'small': True}),
    'vip': (vip, {}),
    'portal': (portal, {'glow': .35, 'after': portal_sign}),
    'forge': (forge, {'small': True, 'glow': .4}),
}
