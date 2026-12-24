"""The four big rows of the menu: bot, hunts, tasks, home."""
from base import *


def bot(small):
    """The head of a small steel and brass automaton."""
    st, br = steel(.30), brass()
    dk = paint('enamel', (.010, .014, .022), (.004, .005, .008), (.03, .04, .06), .25, .03)
    eye = fire('eye', .0, .0, 1.15, CYAN)
    o = []
    skull = rbox('skull', (0, 0, .17), (1.52, 1.24, .90), st, .25, 10)
    hole = rbox('hole', (0, -.62, .09), (1.16, .34, .50), None, .09, 5)
    o += [cut(skull, hole), hole]
    o.append(rbox('jaw', (0, .02, -.45), (1.36, 1.14, .34), st, .12, 8))
    o.append(rbox('neck', (0, .02, -.24), (1.30, 1.08, .30), dk, .10, 4))
    o.append(rbox('visor', (0, -.44, .09), (1.20, .12, .54), dk, .02, 3))
    # the brass frame of the visor
    fr = rbox('frame', (0, -.60, .09), (1.30, .12, .64), br, .05, 5)
    fh = rbox('fh', (0, -.60, .09), (1.12, .34, .46), None, .10, 5)
    o += [cut(fr, fh), fh]
    for s in (-1, 1):
        re = .20 if small else .172
        e = heat(ball('eye', (0, 0, 0), re, eye, (1, .5, 1)), lambda x, y, z: 1.12 - .62 * (math.hypot(x, z) / re) ** 1.7)
        e.location = (s * (.29 if small else .27), -.53, .09)
        o.append(e)
        if not small:
            o.append(ring('lens', .188, .028, st, (s * .27, -.52, .09)))
        o.append(cyl('ear', (s * .79, 0, .10), .30, .16, br, bevel=.04, rot=(0, math.pi / 2, 0)))
        o.append(cyl('ear2', (s * .89, 0, .10), .17, .14, st, bevel=.04, rot=(0, math.pi / 2, 0)))
    o.append(rbox('mouth', (0, -.55, -.45), (.78, .06, .20), dk, .025, 4))
    for x in (-.20, 0, .20) if small else (-.24, -.08, .08, .24):
        o.append(rbox('tooth', (x, -.575, -.45), (.10 if small else .07, .06, .20), br, .02, 3))
    o.append(cyl('base', (0, 0, .64), .22, .12, br, bevel=.04))
    o.append(cyl('rod', (0, 0, .75), .06, .24, st, bevel=.01))
    o.append(ball('bulb', (0, 0, .91), .19 if small else .15, br))
    turn(o, (0, 0, 3))
    for s in (-1, 1):
        point((s * .27 - .06, -.84, .06), .7, (.1, .75, 1.0), .05)


def _sword(y, spin, st, gd, lt, fat=1.0):
    o = [blade('blade', 2.14, .40 * fat, .15 * fat, .46, st, .84)]
    g = .40 * (1 + (fat - 1) * .3)
    arm = [(-g + 2 * g * i / 24) for i in range(25)]
    o.append(tube('guard', [(x, 0, -.02 + .07 * (abs(x) / g) ** 2, (.075 + .024 * (abs(x) / g) ** 3) * (1 + (fat - 1) * .8)) for x in arm], gd))
    for s in (-1, 1):
        o.append(ball('tip', (s * g, 0, .055), .110 * (1 + (fat - 1) * .9), gd))
    o.append(rbox('boss', (0, 0, -.02), (.26, .24, .24), gd, .07, 5))
    o.append(cyl('grip', (0, 0, -.31), .095 * fat, .46, lt, bevel=.01))
    for i in range(4):
        o.append(cyl('wrap', (0, 0, -.16 - i * .10), .112 * fat, .055, lt, bevel=.022))
    o.append(ball('pommel', (0, 0, -.60), .14 * (1 + (fat - 1) * .5), gd))
    for p in o:
        p.location.z -= .76
    e = group('sword', o)
    e.rotation_euler = (0, math.radians(spin), 0)
    e.location = (0, y, 0)
    return e


def hunts(small):
    """Two crossed swords."""
    st, gd = polished('blade', (.82, .86, .92), (.40, .44, .54), (1, 1, 1), .25, .16, .05), goldy()
    lt = dull(paint('red leather', (.36, .012, .010), (.10, .003, .003), (.60, .04, .03), .42, .2), .3)
    fat = 1.32 if small else 1.0
    a = _sword(.13, 45, st, gd, lt, fat)
    b = _sword(-.13, -45, st, gd, lt, fat)
    face([a, b], 1)


def _roll(R, r0, turns, zc, up, n=44):
    """The curl at one end of the scroll: points (y, z) from the sheet inwards."""
    p = []
    for i in range(n + 1):
        t = i / n
        a = 2 * math.pi * turns * t
        r = R + (r0 - R) * t
        p.append((-R + r * math.cos(a), zc + up * r * math.sin(a)))
    return p


def _wax():
    m = paint('wax', (.50, .006, .008), (.16, .002, .003), (.80, .05, .03), .24, .1, 4)
    m.node_tree.nodes['Principled BSDF'].inputs['Coat Weight'].default_value = .5
    return m


def tasks(small):
    """A parchment with a red wax seal."""
    paper = dull(printed('parchment', old_paper(), .62, .12, scale=5))
    ink = paint('ink', (.10, .045, .018), (.05, .02, .01), (.16, .08, .03), .8, 0)
    wax = _wax()
    silk = dull(paint('silk', (.42, .008, .010), (.12, .002, .003), (.62, .03, .02), .5, .05), .3)
    W, H, R = 1.56, .70, .21
    line = _roll(R, .07, 1.7, H, 1)[::-1] + [(0, H - 2 * H * i / 16) for i in range(1, 16)] + _roll(R, .07, 1.7, -H, -1)
    n = len(line) - 1
    o = [bent('sheet', lambda u, v: ((u - .5) * W, *line[round((1 - v) * n)]), 8, n, .045, paper)]
    for i, (z, w) in enumerate(((.34, 1.12), (.12, 1.12), (-.10, 1.12), (-.32, .42))):
        o.append(rbox('line', (-.56 + w / 2, -.03, z), (w, .02, .072), ink, .008, 2))
    pts = []
    for i in range(60):
        a = 2 * math.pi * i / 60
        r = .37 * (1 + .045 * math.sin(3 * a + .6) + .035 * math.sin(7 * a))
        pts.append((r * math.cos(a), r * math.sin(a)))
    s = [plate('seal', pts, .13, wax, .05)]
    s.append(ring('press', .245, .035, wax, (0, -.005, 0)))
    star = []
    for i in range(10):
        a = math.pi / 2 + math.pi * i / 5
        r = .18 if i % 2 == 0 else .08
        star.append((r * math.cos(a), r * math.sin(a)))
    s.append(plate('star', star, .06, wax, .015, loc=(0, -.035, 0)))
    for k, a in ((-1, 13), (1, -13)):
        tail = [(-.12, 0), (.12, 0), (.12, -.66), (0, -.54), (-.12, -.66)]
        s.append(plate('tail', tail, .03, silk, .008, loc=(k * .10, .12, -.05), rot=(0, math.radians(a), 0)))
    for p in s:
        p.location += Vector((.40, -.62, -.42))
    face(o + s, .55)


def home(small):
    """A stone house, red roof, somebody at home."""
    stone = masonry('stone', (.33, .30, .26), (.47, .43, .37), (.17, .15, .13), .40, .20, .018)
    stone2 = dull(paint('stone2', (.36, .33, .285), (.16, .14, .12), (.52, .48, .42), .8, .3, 6))
    tile = shades(dull(paint('tile', (.27, .014, .010), (.09, .005, .004), (.42, .036, .020), .5, .25, 6), .3), .86, 1.14)
    timber = wood()
    lamp = lamp_picture('lamp', glow_picture('lamp', 128, 128, (255, 206, 104), (226, 110, 22)), 1.35)
    o = []
    hw, wall, top, D = .66, .74, 1.36, 1.22
    o.append(plate('walls', [(-hw, 0), (hw, 0), (hw, wall), (0, top), (-hw, wall)], D, stone, .02, loc=(0, -D / 2, 0)))
    o.append(box('foot', (0, 0, .05), (2 * hw + .16, D + .16, .15), stone2, .03))
    slope = math.atan2(top - wall, hw)
    L = math.hypot(top - wall, hw) + .30
    for s in (-1, 1):
        rows = 4
        for i in range(rows):
            d = L * (i + .5) / rows                      # from the ridge down
            for k in range(6):
                y = -(D + .24) / 2 + (D + .24) * (k + .5) / 6
                x = s * math.cos(slope) * d
                z = top + .10 - math.sin(slope) * d
                o.append(rbox('tile', (x, y, z + .02), (L / rows + .07, (D + .24) / 6 - .012, .085), tile, .028, 3, rot=(0, s * (slope - .12), 0)))
        o.append(box('beam', (s * math.cos(slope) * L / 2, -D / 2 - .06, top + .015 - math.sin(slope) * L / 2), (L, .10, .14), timber, .02, rot=(0, s * slope, 0)))
    o.append(rbox('ridge', (0, 0, top + .17), (.18, D + .28, .13), tile, .05, 4))
    o.append(box('chimney', (.34, .22, 1.38), (.28, .28, .62), stone, .02))
    o.append(box('cap', (.34, .22, 1.71), (.37, .37, .10), stone2, .025))
    # the window
    r = .27
    pts = [(-r, 0), (r, 0), (r, .32)] + [(r * math.cos(a), .32 + r * math.sin(a)) for a in (math.radians(18 * i) for i in range(1, 10))] + [(-r, .32)]
    big = [(x * 1.28, (z - .28) * 1.24 + .28) for x, z in pts]
    o.append(plate('frame', big, .08, timber, .02, loc=(0, -D / 2 - .05, .22)))
    glass = plate('glass', pts, .02, lamp, 0, loc=(0, -D / 2 - .06, .22))
    lay(glass)
    o.append(glass)
    o.append(box('m1', (0, -D / 2 - .07, .50), (.06, .04, .62), timber, .008))
    o.append(box('m2', (0, -D / 2 - .07, .50), (.54, .04, .06), timber, .008))
    turn(o, (0, 0, 16), (0, 0, -.80))
    a = math.radians(16)
    point((.95 * math.sin(a), -.95 * math.cos(a), -.42), 5, (1.0, .5, .15), .1)


def autocast(small):
    """A ball of fire in flight."""
    c = (-.42, -.42)
    r2 = math.sqrt(.5)
    t, q = (r2, r2), (-r2, r2)
    def tongue(mat, L, R, off, lean, wave, y, h0, h1, start=-.1):
        """From the ball outwards; h0: heat at the root, h1: at the tip."""
        pts, n = [], 44
        for i in range(n + 1):
            k = i / n
            d = start + (L - start) * k
            s = off + lean * k ** 1.6 + wave * math.sin(math.pi * 1.7 * k)
            r = R * max(.004, (1 - k) ** .78) * min(1, .35 + 3.2 * k)
            pts.append((c[0] + t[0] * d + q[0] * s, y, c[1] + t[1] * d + q[1] * s, r))
        def hot(x, _, z):
            along = (x - c[0]) * t[0] + (z - c[1]) * t[1]
            k = max(0, min(1, (along - start) / (L - start)))
            return h0 + (h1 - h0) * k ** .8
        return heat(tube('tongue', pts, mat, seg=28), hot)
    out, mid, inn = fire('out', .40, .30), fire('mid', .38, .30), fire('inn', .42, .26)
    o = [tongue(out, 1.98, .50, .0, .10, -.07, .30, .62, .26),
         tongue(out, 1.46, .33, .30, .20, .05, .26, .60, .24),
         tongue(out, 1.40, .33, -.30, -.18, -.05, .22, .60, .24),
         tongue(out, 1.00, .22, .47, .20, .03, .32, .55, .22),
         tongue(out, .94, .22, -.47, -.20, -.03, .32, .55, .22),
         tongue(mid, 1.62, .34, .02, .08, -.07, -.02, .86, .50),
         tongue(mid, 1.14, .24, .25, .16, .04, -.04, .84, .48),
         tongue(mid, 1.08, .24, -.25, -.14, -.04, -.06, .84, .48),
         tongue(inn, 1.20, .20, .03, .06, -.05, -.24, 1.06, .74),
         tongue(inn, .84, .14, .19, .10, .03, -.22, 1.02, .72),
         tongue(inn, .80, .14, -.19, -.09, -.03, -.22, 1.02, .72)]
    soft = fire('core', .12, .30)
    fi = fire('shell', .55, .30)
    shell = ball('shell', (0, 0, 0), .60, fi, (1, .8, 1))
    core = ball('core', (0, 0, 0), .50, soft, (1, .8, 1))
    for b_, y, f in ((shell, .06, lambda d: .94 - .34 * (d / .6) ** 2), (core, -.40, lambda d: 1.16 - .62 * (d / .5) ** 1.8)):
        heat(b_, lambda x, y_, z, f=f: f(math.hypot(x + .06, z + .06)))
        b_.location = (c[0], y, c[1])
        o.append(b_)
    face(o, 1)


ICONS = {
    'autocast': (autocast, {'glow': .4}),
    'bot': (bot, {'small': True, 'glow': .35, 'camera': {'target': (0, 0, .13)}}),
    'hunts': (hunts, {'small': True, 'studio': .72}),
    'tasks': (tasks, {}),
    'home': (home, {'glow': .3}),
}
