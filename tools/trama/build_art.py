"""The Trama window's art (modules/game_trama/images), drawn here: there is no
artist for it, and a board of 127 cells needs a system of pieces, not 127
paintings (study A, 4.2). Run from the repository root (needs Pillow):

    python3 tools/trama/build_art.py

The board's pieces are drawn once per zoom step at their final size, in
images/z1, z2, z3, 8x larger and reduced with a box filter. The board
(board.lua STEPS) puts the lattice on whole pixels: a lattice unit is sx px
across and sy down (z1 10x17, z2 16x28, z3 24x42), so a knot centre, a
thread's ends and a cell's ring land on the same pixel in every picture and
nothing is scaled or rotated at run time. What the window tints by sector
(lit, ring, glow, petals, emblems) is white here: setImageColor colours it.

Per zoom (images/z<n>):
  edge_<dir>_<state>  one thread knot centre to knot centre, h (east-west),
                      d1 (down to the right), d2 (up to the right); states
                      free (iron), half (one end tied: faint gold), tied
                      (both: bright gold), plan (dashed, pale), path (the way
                      offered: dashed, warm)
  knot_<state>        a stud: free, reach (a gold ring), plan, tied, start,
                      drop (the plan unties it), hover
  plate_<kind>        a cell's stone inset an even margin inside its ring
  lit_<kind>          the light inside an awake cell (white, tinted)
  ring                the cell's ring as one hexagon on the lattice, a fine
                      line and a soft glow (an awake cell; the cell offered)
  petal_0..5          a Grande Mito's petal mark, side i (white, tinted)
Flat (images/):
  glow          the halo behind an awake cell (white, tinted)
  name_shade    the soft dark ground under a cell's name
  tag_<tag>     the tag icons (in their own colours)
  emblem_<sec>  the sectors' marks, at the corners of the board
  trophy_*      a deed done and to do
"""
import math
import os

from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, '..', '..', 'modules', 'game_trama', 'images'))
SS = 4  # supersampling

# a cell image: circumradius 64 px, flat top as the server's board (a vertex
# at the east and the west: 128 wide, 64*sqrt(3) high)
R = 64
W = 2 * R  # 128
H = int(round(R * math.sqrt(3)))  # 111

THREAD = (196, 176, 132)  # the untied lattice: a warm, faint thread


def hex_points(cx, cy, r, start=0):
    return [(cx + r * math.cos(math.radians(start + 60 * i)), cy + r * math.sin(math.radians(start + 60 * i))) for i in range(6)]


def canvas(w, h):
    return Image.new('RGBA', (w * SS, h * SS), (0, 0, 0, 0))


def done(img, w, h, name, blur=0):
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(blur * SS))
    img = img.resize((w, h), Image.LANCZOS)
    img.save(os.path.join(OUT, name + '.png'))


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(len(a)))


def radial_fill(img, cx, cy, r, inner, outer, mask_poly=None, power=1.0):
    """a radial gradient from inner (centre) to outer (radius r), clipped to a polygon"""
    w, h = img.size
    layer = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    px = layer.load()
    for y in range(max(0, int(cy - r)), min(h, int(cy + r) + 1)):
        for x in range(max(0, int(cx - r)), min(w, int(cx + r) + 1)):
            d = math.hypot(x - cx, y - cy) / r
            if d <= 1:
                px[x, y] = lerp(inner, outer, d ** power)
    if mask_poly is not None:
        mask = Image.new('L', (w, h), 0)
        ImageDraw.Draw(mask).polygon(mask_poly, fill=255)
        empty = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        layer = Image.composite(layer, empty, mask)
    img.alpha_composite(layer)


def glow():
    size = 128
    img = canvas(size, size)
    c = size * SS / 2
    radial_fill(img, c, c, c, (255, 255, 255, 190), (255, 255, 255, 0), None, 1.6)
    done(img, size, size, 'glow')


def name_shade():
    # the soft dark ground under a cell's name at the near zoom (stretched
    # to the name: soft all round, so it reads as smoke, not as a box)
    w, h = 96, 48
    img = canvas(w, h)
    ImageDraw.Draw(img).rounded_rectangle((7 * SS, 7 * SS, (w - 7) * SS, (h - 7) * SS), radius=12 * SS, fill=(8, 6, 4, 190))
    done(img, w, h, 'name_shade', blur=3)



# ---------------------------------------------------------------- the lattice, per zoom
#
# The board is drawn on the server's integer lattice (a knot at (x, y), a
# cell's centre at (3q, 2r + q)), scaled per zoom step by whole pixels:
# sx px per lattice x, sy px per lattice y (sy = round(sx * sqrt(3)), less
# than 1% off a true hexagon). So every knot sits on an exact pixel, every
# edge of one direction is the same picture, and each piece below is drawn
# once per zoom, supersampled, at its final size: the window places it at
# whole pixels and never scales or turns it (board.lua's ZOOMS must match).
#   z<n>/edge_<dir>_<state>   an edge from knot centre to knot centre;
#                             dir h (x+2), d1 (x+1, y+1), d2 (x+1, y-1);
#                             state free | half | tied | plan | path
#   z<n>/knot_<state>         a stud: free | reach | plan | tied | start | drop
#   z<n>/plate_<kind>         the cell's stone, an even margin inside its ring
#   z<n>/lit_<kind>           its light when awake (white, tinted)
#   z<n>/ring                 the ring of a cell as one hexagon (white, tinted):
#                             the glow of an awake cell, the hover, the target
#   z<n>/petal_<i>            a Grande Mito's petal mark on side i
ZOOMS = ((1, 10), (2, 16), (3, 24))  # (step, sx)
LSS = 8  # supersampling of these small pieces

IRON = (112, 104, 90)
GOLD = (236, 206, 138)
PALE = (255, 246, 222)


def zoom_dims(sx):
    return sx, int(round(sx * math.sqrt(3)))


def lcanvas(w, h):
    return Image.new('RGBA', (w * LSS, h * LSS), (0, 0, 0, 0))


def lsave(img, w, h, z, name, blur=0):
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(blur * LSS))
    img = img.resize((w, h), Image.BOX)
    path = os.path.join(OUT, 'z%d' % z)
    os.makedirs(path, exist_ok=True)
    img.save(os.path.join(path, name + '.png'))


def C(v):
    """the centre of pixel v in the supersampled canvas"""
    return (v + 0.5) * LSS


def edge_style(z, state):
    """(width px, colour rgba, glow px, glow alpha, dash)"""
    thin = {1: 1.0, 2: 1.2, 3: 1.5}[z]
    bold = {1: 1.5, 2: 2.0, 3: 2.6}[z]
    return {
        'free': (thin, IRON + (150,), 0, 0, None),
        'half': (thin, GOLD + (120,), 0, 0, None),
        'tied': (bold, GOLD + (255,), bold * 1.6, 70, None),
        'plan': (bold, PALE + (235,), bold * 1.2, 50, (3 + z, 2 + z)),
        'path': (bold, PALE + (255,), bold * 1.8, 90, (3 + z, 2 + z)),
    }[state]


def draw_line(img, a, b, width, colour, dash=None):
    d = ImageDraw.Draw(img)
    (ax, ay), (bx, by) = a, b
    if not dash:
        d.line([(C(ax), C(ay)), (C(bx), C(by))], fill=colour, width=max(1, int(round(width * LSS))))
        return
    length = math.hypot(bx - ax, by - ay)
    on, off = dash
    t = off / 2
    while t < length:
        t2 = min(length, t + on)
        p1 = (ax + (bx - ax) * t / length, ay + (by - ay) * t / length)
        p2 = (ax + (bx - ax) * t2 / length, ay + (by - ay) * t2 / length)
        d.line([(C(p1[0]), C(p1[1])), (C(p2[0]), C(p2[1]))], fill=colour, width=max(1, int(round(width * LSS))))
        t = t2 + off


EDGE_PAD = {1: 2, 2: 3, 3: 4}


def lattice_edges(z, sx, sy):
    pad = EDGE_PAD[z]
    dirs = {
        'h': ((0, 0), (2 * sx, 0)),
        'd1': ((0, 0), (sx, sy)),
        'd2': ((0, sy), (sx, 0)),
    }
    for name, (a, b) in dirs.items():
        w = max(a[0], b[0]) + 1 + 2 * pad
        h = max(a[1], b[1]) + 1 + 2 * pad
        a2, b2 = (a[0] + pad, a[1] + pad), (b[0] + pad, b[1] + pad)
        for state in ('free', 'half', 'tied', 'plan', 'path'):
            width, colour, gw, ga, dash = edge_style(z, state)
            img = lcanvas(w, h)
            if gw:
                glow = lcanvas(w, h)
                draw_line(glow, a2, b2, width + gw * 2, colour[:3] + (ga,), None)
                glow = glow.filter(ImageFilter.GaussianBlur(gw * LSS * 0.6))
                img.alpha_composite(glow)
            draw_line(img, a2, b2, width, colour, dash)
            lsave(img, w, h, z, 'edge_%s_%s' % (name, state))


KNOT_R = {1: 2.4, 2: 3.3, 3: 4.6}


def stud(img, k, r, top, bottom, rim):
    """a round stud (a rivet) centred on pixel (k, k), lit from the top left"""
    cx = cy = C(k)
    rr = r * LSS
    radial_fill(img, cx - rr * 0.35, cy - rr * 0.4, rr * 1.45, top, bottom, None, 1.1)
    mask = Image.new('L', img.size, 0)
    ImageDraw.Draw(mask).ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=255)
    keep = Image.composite(img, Image.new('RGBA', img.size, (0, 0, 0, 0)), mask)
    d = ImageDraw.Draw(keep)
    d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=rim, width=max(1, int(0.9 * LSS)))
    return keep


def ring_round(img, k, r, colour, width):
    d = ImageDraw.Draw(img)
    cx = cy = C(k)
    rr = r * LSS
    d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=colour, width=max(1, int(round(width * LSS))))


def lattice_knots(z):
    r = KNOT_R[z]
    k = int(math.ceil(r * 2.2)) + 1
    size = 2 * k + 1
    ringw = {1: 1.0, 2: 1.2, 3: 1.5}[z]
    out = {}
    # free: a dark iron rivet
    img = stud(lcanvas(size, size), k, r * 0.85, (96, 90, 78, 255), (40, 37, 32, 255), (18, 16, 14, 255))
    out['free'] = img
    # reachable now: the rivet with a thin gold ring around it
    img = lcanvas(size, size)
    ring_round(img, k, r * 1.75, GOLD + (190,), ringw)
    img.alpha_composite(stud(lcanvas(size, size), k, r * 0.85, (120, 112, 96, 255), (48, 44, 38, 255), (18, 16, 14, 255)))
    out['reach'] = img
    # tied: a gold stud
    img = lcanvas(size, size)
    radial_fill(img, C(k), C(k), r * 2.1 * LSS, (255, 226, 150, 70), (255, 226, 150, 0), None, 1.4)
    img.alpha_composite(stud(lcanvas(size, size), k, r, (255, 244, 204, 255), (190, 146, 70, 255), (70, 50, 20, 255)))
    out['tied'] = img
    # the first knot: a larger gold stud in a ring
    img = lcanvas(size, size)
    ring_round(img, k, r * 1.9, GOLD + (230,), ringw)
    img.alpha_composite(stud(lcanvas(size, size), k, r * 1.1, (255, 244, 204, 255), (190, 146, 70, 255), (70, 50, 20, 255)))
    out['start'] = img
    # planned: a pale stud in a pale ring (it breathes in the window)
    img = lcanvas(size, size)
    ring_round(img, k, r * 1.75, PALE + (240,), ringw)
    img.alpha_composite(stud(lcanvas(size, size), k, r * 0.9, (255, 255, 250, 255), (200, 196, 180, 255), (60, 56, 48, 255)))
    out['plan'] = img
    # to be untied by the plan: the gold stud in a red ring
    img = lcanvas(size, size)
    ring_round(img, k, r * 1.75, (247, 95, 95, 235), ringw)
    img.alpha_composite(stud(lcanvas(size, size), k, r * 0.9, (190, 170, 130, 255), (110, 90, 60, 255), (40, 30, 20, 255)))
    out['drop'] = img
    # under the mouse: a white ring to lay over any of them
    img = lcanvas(size, size)
    ring_round(img, k, r * 2.05, (255, 255, 255, 255), ringw)
    out['hover'] = img
    for name, img in out.items():
        lsave(img, size, size, z, 'knot_' + name)
    return k


def hex_lattice(sx, sy, ox, oy):
    """the six knots of a cell centred at (ox, oy) in px: E SE SW W NW NE"""
    return [(ox + 2 * sx, oy), (ox + sx, oy + sy), (ox - sx, oy + sy), (ox - 2 * sx, oy), (ox - sx, oy - sy), (ox + sx, oy - sy)]


def inset(points, m):
    """the polygon moved inward by m px on every side (an even margin)"""
    n = len(points)
    cx = sum(p[0] for p in points) / n
    cy = sum(p[1] for p in points) / n
    lines = []
    for i in range(n):
        a, b = points[i], points[(i + 1) % n]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        nx, ny = -dy / L, dx / L
        # point the normal inward
        if (cx - a[0]) * nx + (cy - a[1]) * ny < 0:
            nx, ny = -nx, -ny
        lines.append(((a[0] + nx * m, a[1] + ny * m), (dx, dy)))
    out = []
    for i in range(n):
        (p1, d1), (p2, d2) = lines[i - 1], lines[i]
        den = d1[0] * d2[1] - d1[1] * d2[0]
        t = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / den
        out.append((p1[0] + d1[0] * t, p1[1] + d1[1] * t))
    return out


PLATE_M = {1: 3, 2: 4, 3: 6}
RING_PAD = {1: 4, 2: 6, 3: 8}


def lattice_cells(z, sx, sy):
    P = RING_PAD[z]
    w, h = 4 * sx + 1 + 2 * P, 2 * sy + 1 + 2 * P
    ox, oy = 2 * sx + P, sy + P
    ring = hex_lattice(sx, sy, ox, oy)
    m = PLATE_M[z]
    plate = inset(ring, m)
    S = [(C(x), C(y)) for x, y in plate]
    for kind in ('campo', 'mito', 'grande', 'jurado'):
        img = lcanvas(w, h)
        mask = Image.new('L', img.size, 0)
        ImageDraw.Draw(mask).polygon(S, fill=255)
        stone = lcanvas(w, h)
        radial_fill(stone, C(ox), C(oy - sy * 0.4), sx * 3.2 * LSS, (54, 50, 44, 255), (24, 22, 19, 255), None, 1.2)
        img = Image.composite(stone, img, mask)
        d = ImageDraw.Draw(img)
        # a bevel: light on the sides facing the top left, dark on the others
        for i in range(6):
            a, b = S[i], S[(i + 1) % 6]
            mx, my = (a[0] + b[0]) / 2 - C(ox), (a[1] + b[1]) / 2 - C(oy)
            light = (-mx - my) / math.hypot(mx, my)
            col = (92, 84, 70, 255) if light > 0.3 else (10, 9, 8, 255) if light < -0.3 else (40, 37, 32, 255)
            d.line([a, b], fill=col, width=max(1, int(1.0 * LSS)))
        if kind in ('mito', 'jurado', 'grande'):
            inner = [(C(x), C(y)) for x, y in inset(ring, m + {1: 2, 2: 3, 3: 4}[z])]
            col = {'mito': (84, 76, 62, 255), 'jurado': (132, 70, 52, 255), 'grande': (168, 140, 86, 255)}[kind]
            d.line(inner + [inner[0]], fill=col, width=max(1, int({1: 0.8, 2: 1.0, 3: 1.2}[z] * LSS)), joint='curve')
        lsave(img, w, h, z, 'plate_' + kind)
        # the light of an awake cell: the same plate, white, brighter at the heart
        lit = lcanvas(w, h)
        radial_fill(lit, C(ox), C(oy), sx * 2.4 * LSS, (255, 255, 255, 84), (255, 255, 255, 14), S, 1.1)
        d = ImageDraw.Draw(lit)
        d.line(S + [S[0]], fill=(255, 255, 255, 120), width=max(1, int(1.0 * LSS)))
        lsave(lit, w, h, z, 'lit_' + kind)
    # the ring as one hexagon on the lattice: soft glow and a fine line
    R = [(C(x), C(y)) for x, y in ring]
    img = lcanvas(w, h)
    glow = lcanvas(w, h)
    ImageDraw.Draw(glow).line(R + [R[0]], fill=(255, 255, 255, 120), width=int({1: 4, 2: 6, 3: 8}[z] * LSS), joint='curve')
    glow = glow.filter(ImageFilter.GaussianBlur({1: 1.6, 2: 2.4, 3: 3.2}[z] * LSS))
    img.alpha_composite(glow)
    ImageDraw.Draw(img).line(R + [R[0]], fill=(255, 255, 255, 230), width=max(1, int({1: 1.2, 2: 1.5, 3: 2.0}[z] * LSS)), joint='curve')
    lsave(img, w, h, z, 'ring')
    # a Grande Mito's petals: a short bar inside the plate on each side
    # (side i faces the neighbour at 30 + 60 i degrees: E-SE is side 0)
    inner = inset(ring, m + {1: 2, 2: 3, 3: 4}[z])
    for i in range(6):
        a, b = inner[i], inner[(i + 1) % 6]
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        t = 0.28
        p1 = (mid[0] + (a[0] - mid[0]) * t * 2, mid[1] + (a[1] - mid[1]) * t * 2)
        p2 = (mid[0] + (b[0] - mid[0]) * t * 2, mid[1] + (b[1] - mid[1]) * t * 2)
        img = lcanvas(w, h)
        draw_line(img, p1, p2, {1: 1.5, 2: 2.0, 3: 2.6}[z], (255, 255, 255, 255))
        lsave(img, w, h, z, 'petal_%d' % i)
    return P


def lattice_all():
    for z, sx in ZOOMS:
        sx, sy = zoom_dims(sx)
        lattice_edges(z, sx, sy)
        lattice_knots(z)
        lattice_cells(z, sx, sy)


# ---------------------------------------------------------------- tags

# the content authors' closed list of eighteen tags (the lead, 2026-12-07),
# by their ASCII file names (aço -> aco, área -> area; board.lua maps them)
TAG_COLORS = {
    'aco': (210, 200, 190), 'sangue': (215, 60, 70), 'guarda': (150, 175, 210), 'mira': (240, 110, 100),
    'sagrado': (250, 226, 130), 'fogo': (240, 120, 60), 'gelo': (130, 200, 245), 'terra': (130, 190, 90),
    'energia': (176, 132, 255), 'morte': (170, 150, 190), 'cura': (110, 220, 140), 'harmonia': (240, 170, 90),
    'passo': (200, 230, 240), 'area': (240, 180, 90), 'marca': (255, 200, 80), 'sorte': (90, 210, 170),
    'risco': (230, 90, 110), 'voto': (220, 190, 140), 'dot': (180, 172, 160),
}


def tag_icon(name):
    size = 32
    img = canvas(size, size)
    d = ImageDraw.Draw(img)
    col = TAG_COLORS[name] + (255,)
    k = SS
    c = 16 * k

    def P(x, y):
        return (x * k, y * k)

    lw = int(2.2 * k)
    if name == 'fogo':
        d.polygon([P(16, 3), P(23, 13), P(25, 21), P(21, 28), P(16, 30), P(11, 28), P(7, 21), P(10, 14), P(13, 18), P(14, 10)], fill=col)
        d.polygon([P(16, 15), P(20, 22), P(17, 28), P(13, 27), P(12, 22)], fill=(255, 220, 150, 255))
    elif name == 'gelo':
        for a in range(0, 180, 60):
            dx, dy = math.cos(math.radians(a)) * 13, math.sin(math.radians(a)) * 13
            d.line([P(16 - dx, 16 - dy), P(16 + dx, 16 + dy)], fill=col, width=lw)
            for s in (1, -1):
                bx, by = 16 + s * dx * 0.6, 16 + s * dy * 0.6
                for t in (40, -40):
                    ang = math.radians(a + (0 if s > 0 else 180) + 180 + t)
                    d.line([P(bx, by), P(bx + 4.5 * math.cos(ang), by + 4.5 * math.sin(ang))], fill=col, width=int(1.6 * k))
    elif name == 'terra':
        d.polygon([P(6, 26), P(9, 12), P(18, 5), P(27, 6), P(26, 16), P(19, 25)], fill=col)
        d.line([P(6, 26), P(22, 10)], fill=(40, 60, 30, 255), width=int(1.6 * k))
    elif name == 'energia':
        d.polygon([P(18, 2), P(7, 18), P(15, 18), P(12, 30), P(25, 12), P(17, 12), P(21, 2)], fill=col)
    elif name == 'sagrado':
        d.ellipse([P(10, 10), P(22, 22)], fill=col)
        for a in range(0, 360, 45):
            ang = math.radians(a)
            d.line([P(16 + 9 * math.cos(ang), 16 + 9 * math.sin(ang)), P(16 + 14 * math.cos(ang), 16 + 14 * math.sin(ang))], fill=col, width=lw)
    elif name == 'morte':
        d.ellipse([P(7, 4), P(25, 22)], fill=col)
        d.rectangle([P(11, 18), P(21, 27)], fill=col)
        d.ellipse([P(10, 10), P(15, 15)], fill=(30, 20, 40, 255))
        d.ellipse([P(17, 10), P(22, 15)], fill=(30, 20, 40, 255))
        for x in (13, 16, 19):
            d.line([P(x, 22), P(x, 27)], fill=(30, 20, 40, 255), width=int(1.2 * k))
    elif name == 'aco':
        d.polygon([P(24, 3), P(29, 3), P(29, 8), P(12, 25), P(7, 20)], fill=col)
        d.line([P(5, 17), P(15, 27)], fill=col, width=int(3 * k))
        d.line([P(9, 23), P(3, 29)], fill=col, width=int(3 * k))
    elif name == 'area':
        for rr, a in ((13, 120), (9, 190), (4.5, 255)):
            d.ellipse([P(16 - rr, 16 - rr), P(16 + rr, 16 + rr)], outline=col[:3] + (a,), width=lw)
    elif name == 'mira':
        d.ellipse([P(5, 5), P(27, 27)], outline=col, width=lw)
        d.ellipse([P(13, 13), P(19, 19)], fill=col)
        for a, b in ((P(16, 1), P(16, 8)), (P(16, 24), P(16, 31)), (P(1, 16), P(8, 16)), (P(24, 16), P(31, 16))):
            d.line([a, b], fill=col, width=lw)
    elif name == 'cura':
        d.rectangle([P(12, 4), P(20, 28)], fill=col)
        d.rectangle([P(4, 12), P(28, 20)], fill=col)
    elif name == 'guarda':
        d.polygon([P(16, 3), P(27, 7), P(26, 18), P(16, 29), P(6, 18), P(5, 7)], fill=col)
        d.polygon([P(16, 7), P(23, 10), P(22, 17), P(16, 24)], fill=(255, 255, 255, 90))
    elif name == 'marca_old':
        pts = []
        for i in range(16):
            rr = 14 if i % 2 == 0 else 5.5
            ang = math.radians(-90 + i * 22.5)
            pts.append(P(16 + rr * math.cos(ang), 16 + rr * math.sin(ang)))
        d.polygon(pts, fill=col)
    elif name == 'sorte':
        for a in (0, 90, 180, 270):
            ang = math.radians(a - 45)
            x, y = 16 + 6.5 * math.cos(ang), 15 + 6.5 * math.sin(ang)
            d.ellipse([P(x - 6, y - 6), P(x + 6, y + 6)], fill=col)
        d.line([P(16, 16), P(20, 30)], fill=col, width=lw)
    elif name == 'risco':
        d.rounded_rectangle([P(5, 5), P(27, 27)], radius=5 * k, fill=col)
        for x, y in ((11, 11), (21, 21), (16, 16), (21, 11), (11, 21)):
            d.ellipse([P(x - 2.2, y - 2.2), P(x + 2.2, y + 2.2)], fill=(60, 20, 30, 255))
    elif name == 'grupo_old':
        for x, y, s in ((9, 12, 4), (23, 12, 4), (16, 9, 5)):
            d.ellipse([P(x - s, y - s), P(x + s, y + s)], fill=col)
        d.pieslice([P(3, 18), P(15, 34)], 180, 360, fill=col)
        d.pieslice([P(17, 18), P(29, 34)], 180, 360, fill=col)
        d.pieslice([P(8, 15), P(24, 37)], 180, 360, fill=col)
    elif name == 'passo':
        for off in (0, 8):
            d.polygon([P(5 + off, 7), P(15 + off, 16), P(5 + off, 25), P(9 + off, 16)], fill=col)
    elif name == 'sangue':  # a drop
        d.ellipse([P(8, 13), P(24, 29)], fill=col)
        d.polygon([P(16, 2), P(23.5, 17), P(8.5, 17)], fill=col)
        d.ellipse([P(11, 18), P(15, 22)], fill=(255, 200, 200, 200))
    elif name == 'harmonia':  # two halves turning round each other
        d.ellipse([P(4, 4), P(28, 28)], outline=col, width=lw)
        d.pieslice([P(4, 4), P(28, 28)], 90, 270, fill=col)
        d.ellipse([P(10, 4), P(22, 16)], fill=col)
        d.ellipse([P(10, 16), P(22, 28)], fill=(0, 0, 0, 0))
        d.ellipse([P(14, 8), P(18, 12)], fill=(0, 0, 0, 0))
        d.ellipse([P(14, 20), P(18, 24)], fill=col)
    elif name == 'marca':  # a brand: a diamond in a ring
        d.ellipse([P(4, 4), P(28, 28)], outline=col, width=lw)
        d.polygon([P(16, 8), P(24, 16), P(16, 24), P(8, 16)], fill=col)
    elif name == 'voto':  # a wax seal
        pts = []
        for i in range(24):
            rr = 13 if i % 2 == 0 else 11
            ang = math.radians(i * 15)
            pts.append(P(16 + rr * math.cos(ang), 16 + rr * math.sin(ang)))
        d.polygon(pts, fill=col)
        d.ellipse([P(10, 10), P(22, 22)], outline=(90, 60, 30, 255), width=int(1.6 * k))
        d.line([P(13, 16), P(19, 16)], fill=(90, 60, 30, 255), width=int(1.6 * k))
    elif name == 'dot':  # an unknown tag: a neutral dot
        d.ellipse([P(10, 10), P(22, 22)], fill=col)
    # a dark outline so it reads on the stone and on the card
    alpha = img.split()[3]
    edge = alpha.filter(ImageFilter.MaxFilter(int(2 * k) + 1))
    back = Image.new('RGBA', img.size, (10, 8, 6, 0))
    back.putalpha(edge.point(lambda v: min(220, v)))
    back.alpha_composite(img)
    done(back, size, size, 'tag_' + name)


# ---------------------------------------------------------------- emblems

def emblem(name):
    size = 64
    img = canvas(size, size)
    d = ImageDraw.Draw(img)
    k = SS
    w = (255, 255, 255, 255)

    def P(x, y):
        return (x * k, y * k)

    lw = int(3 * k)
    if name == 'knight':  # two crossed swords
        for s in (1, -1):
            a, b = P(32 - 20 * s, 10), P(32 + 16 * s, 50)
            d.line([a, b], fill=w, width=int(4 * k))
            cx, cy = 32 + 10 * s, 39
            d.line([P(cx - 7, cy - 6 * s * s + 6 * s), P(cx + 7, cy + 6 * s * s - 6 * s)], fill=w, width=lw)
        d.ellipse([P(28, 26), P(36, 34)], fill=w)
    elif name == 'paladin':  # a bow and its arrow
        d.arc([P(8, 6), P(44, 58)], -80, 80, fill=w, width=int(4 * k))
        d.line([P(30, 8), P(30, 56)], fill=w, width=int(1.5 * k))
        d.line([P(14, 32), P(56, 32)], fill=w, width=lw)
        d.polygon([P(58, 32), P(50, 27), P(50, 37)], fill=w)
    elif name == 'druid':  # a leaf on its stem, turned 45 degrees
        pts = []
        for i in range(41):
            t = i / 40
            pts.append((t, 0.34 * math.sin(math.pi * t) ** 0.9))
        for i in range(40, -1, -1):
            t = i / 40
            pts.append((t, -0.34 * math.sin(math.pi * t) ** 0.9))
        ang = math.radians(-45)

        def L(u, v):
            x, y = (u - 0.5) * 50, v * 50
            return P(32 + x * math.cos(ang) - y * math.sin(ang), 30 + x * math.sin(ang) + y * math.cos(ang))
        d.polygon([L(u, v) for u, v in pts], fill=w)
        d.line([L(-0.12, 0), L(0.85, 0)], fill=(0, 0, 0, 0), width=int(2 * k))
        d.line([L(-0.22, 0), L(0.0, 0)], fill=w, width=lw)
    elif name == 'sorcerer':  # a star of flame
        pts = []
        for i in range(10):
            rr = 26 if i % 2 == 0 else 10
            ang = math.radians(-90 + i * 36)
            pts.append(P(32 + rr * math.cos(ang), 33 + rr * math.sin(ang)))
        d.polygon(pts, fill=w)
    elif name == 'fortuna':  # a four-leaf clover
        for a in (0, 90, 180, 270):
            ang = math.radians(a - 45)
            x, y = 32 + 11 * math.cos(ang), 30 + 11 * math.sin(ang)
            d.ellipse([P(x - 10, y - 10), P(x + 10, y + 10)], fill=w)
        d.line([P(32, 32), P(38, 58)], fill=w, width=lw)
    elif name == 'monk':  # a closed fist seen from the front: four knuckles and a thumb
        for i in range(4):
            d.rounded_rectangle([P(14 + i * 9, 14), P(22 + i * 9, 34)], radius=4 * k, fill=w)
        d.rounded_rectangle([P(12, 30), P(50, 54)], radius=7 * k, fill=w)
        d.rounded_rectangle([P(8, 30), P(26, 40)], radius=5 * k, fill=(0, 0, 0, 0))
        d.line([P(12, 36), P(28, 36)], fill=(0, 0, 0, 0), width=int(2 * k))
    elif name == 'coracao':  # the heart of the weave: a knot of three rings
        for a in (-90, 30, 150):
            ang = math.radians(a)
            x, y = 32 + 8 * math.cos(ang), 33 + 8 * math.sin(ang)
            d.ellipse([P(x - 13, y - 13), P(x + 13, y + 13)], outline=w, width=lw)
    done(img, size, size, 'emblem_' + name, blur=0)


def trophies():
    size = 24
    for name, col, fill in (('trophy_done', (240, 210, 120, 255), True), ('trophy_todo', (120, 112, 100, 255), False)):
        img = canvas(size, size)
        d = ImageDraw.Draw(img)
        k = SS

        def P(x, y):
            return (x * k, y * k)

        cup = [P(5, 3), P(19, 3), P(18, 10), P(14, 14), P(10, 14), P(6, 10)]
        if fill:
            d.polygon(cup, fill=col)
        else:
            d.polygon(cup, outline=col, width=int(1.4 * k))
        d.arc([P(1, 3), P(9, 11)], 90, 270, fill=col, width=int(1.4 * k))
        d.arc([P(15, 3), P(23, 11)], -90, 90, fill=col, width=int(1.4 * k))
        d.rectangle([P(11, 14), P(13, 18)], fill=col)
        d.rectangle([P(7, 18), P(17, 21)], fill=col)
        done(img, size, size, name)


# ---------------------------------------------------------------- sigils

SECTOR_RGB = {
    'knight': (224, 96, 79), 'paladin': (236, 200, 92), 'druid': (108, 196, 106), 'sorcerer': (167, 124, 242),
    'fortuna': (63, 201, 182), 'monk': (240, 154, 76), 'coracao': (242, 232, 210),
}
SIGIL_ORDER = ['G1', 'G2', 'G3', 'J1', 'H0']


def sigil(name):
    """the own picture of a Grande Mito or an oath (icons.lua: sigil:<sector>_<slot>):
    a frame (a ring for a Grande Mito, a sealed wax disc for an oath) round
    one of a family of glyphs, chosen by the sector and the slot so that no
    two are alike, in the sector's colour"""
    sector, slot = name.rsplit('_', 1)
    col = SECTOR_RGB.get(sector, (220, 210, 190))
    size = 64
    img = canvas(size, size)
    d = ImageDraw.Draw(img)
    k = SS
    c = 32 * k

    def P(x, y):
        return (x * k, y * k)

    dark = (24, 20, 16, 255)
    light = tuple(min(255, int(v * 1.25 + 30)) for v in col) + (255,)
    colA = col + (255,)
    sectors = list(SECTOR_RGB)
    seed = sectors.index(sector) * 5 + SIGIL_ORDER.index(slot) if slot in SIGIL_ORDER else hash(name) % 30
    if slot == 'J1':
        pts = []
        for i in range(28):
            rr = 29 if i % 2 == 0 else 26.5
            ang = math.radians(i * 360 / 28)
            pts.append(P(32 + rr * math.cos(ang), 32 + rr * math.sin(ang)))
        d.polygon(pts, fill=colA)
        d.ellipse([P(10, 10), P(54, 54)], outline=dark, width=int(2 * k))
        glyph_col = dark
    else:
        d.ellipse([P(4, 4), P(60, 60)], fill=(30, 26, 22, 235), outline=colA, width=int(3 * k))
        d.ellipse([P(10, 10), P(54, 54)], outline=col + (120,), width=int(1.2 * k))
        glyph_col = light
    g = seed % 10
    lw = int(3.2 * k)
    if g == 0:  # a star of five
        pts = [P(32 + (17 if i % 2 == 0 else 7) * math.cos(math.radians(-90 + i * 36)),
                 32 + (17 if i % 2 == 0 else 7) * math.sin(math.radians(-90 + i * 36))) for i in range(10)]
        d.polygon(pts, fill=glyph_col)
    elif g == 1:  # a crescent and a dot
        d.ellipse([P(15, 15), P(49, 49)], fill=glyph_col)
        d.ellipse([P(22, 11), P(54, 45)], fill=(0, 0, 0, 0) if slot != 'J1' else colA)
        d.ellipse([P(38, 24), P(44, 30)], fill=glyph_col)
    elif g == 2:  # an eye
        d.chord([P(12, 20), P(52, 52)], 200, 340, fill=glyph_col)
        d.chord([P(12, 12), P(52, 44)], 20, 160, fill=glyph_col)
        d.ellipse([P(26, 26), P(38, 38)], fill=dark if slot != 'J1' else colA)
    elif g == 3:  # crossed blades
        d.line([P(18, 18), P(46, 46)], fill=glyph_col, width=lw)
        d.line([P(46, 18), P(18, 46)], fill=glyph_col, width=lw)
        d.line([P(14, 26), P(26, 14)], fill=glyph_col, width=lw)
        d.line([P(38, 14), P(50, 26)], fill=glyph_col, width=lw)
    elif g == 4:  # three rising chevrons
        for i in range(3):
            y = 42 - i * 9
            d.line([P(18, y), P(32, y - 9), P(46, y)], fill=glyph_col, width=lw, joint='curve')
    elif g == 5:  # a tower (a shield-like keep)
        d.polygon([P(20, 46), P(20, 22), P(24, 22), P(24, 18), P(29, 18), P(29, 22), P(35, 22), P(35, 18), P(40, 18), P(40, 22), P(44, 22), P(44, 46)], fill=glyph_col)
        d.rectangle([P(29, 36), P(35, 46)], fill=dark if slot != 'J1' else colA)
    elif g == 6:  # a spiral of three arcs
        for i, r in enumerate((16, 11, 6)):
            d.arc([P(32 - r, 32 - r), P(32 + r, 32 + r)], 30 + i * 120, 300 + i * 120, fill=glyph_col, width=int(2.6 * k))
    elif g == 7:  # a flame over a bowl
        d.polygon([P(32, 12), P(41, 28), P(39, 38), P(32, 42), P(25, 38), P(23, 28)], fill=glyph_col)
        d.chord([P(18, 34), P(46, 54)], 0, 180, fill=glyph_col)
    elif g == 8:  # a knot of two loops
        d.ellipse([P(14, 22), P(34, 42)], outline=glyph_col, width=lw)
        d.ellipse([P(30, 22), P(50, 42)], outline=glyph_col, width=lw)
    else:  # a sun of eight rays round a ring
        d.ellipse([P(25, 25), P(39, 39)], outline=glyph_col, width=lw)
        for a in range(0, 360, 45):
            ang = math.radians(a + (seed % 3) * 15)
            d.line([P(32 + 10 * math.cos(ang), 32 + 10 * math.sin(ang)), P(32 + 18 * math.cos(ang), 32 + 18 * math.sin(ang))], fill=glyph_col, width=int(2.4 * k))
    # a small mark of the slot under it, so twin glyphs still differ
    marks = {'G1': 1, 'G2': 2, 'G3': 3, 'H0': 0, 'J1': 0}.get(slot, 0)
    for i in range(marks):
        x = 32 + (i - (marks - 1) / 2) * 6
        d.ellipse([P(x - 1.6, 50), P(x + 1.6, 53.2)], fill=glyph_col)
    done(img, size, size, 'sigil_' + name)


def sigils():
    names = []
    for sector in ('knight', 'paladin', 'druid', 'sorcerer', 'fortuna', 'monk'):
        for slot in ('G1', 'G2', 'G3', 'J1'):
            names.append(sector + '_' + slot)
    names.append('coracao_H0')
    for name in names:
        sigil(name)
    return names


# ---------------------------------------------------------------- outside the module

CLIENT = os.path.normpath(os.path.join(HERE, '..', '..'))


def pixels(rows, palette):
    h, w = len(rows), len(rows[0])
    img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in palette:
                img.putpixel((x, y), palette[ch])
    return img


def bar_icon():
    """the Mythos bar's row (game_brevespanel/images/trama.png, 16x16, pixel
    art as its neighbours): a cell of the weave, its knots tied, awake"""
    rows = [
        '................',
        '.......oo.......',
        '.....o.OO.o.....',
        '...o..t..t..o...',
        '..OO.t....t.OO..',
        '..O.t.gggg.t.O..',
        '..t..gGGGGg..t..',
        '..t.gGGWWGGg.t..',
        '..t.gGGWWGGg.t..',
        '..t..gGGGGg..t..',
        '..O.t.gggg.t.O..',
        '..OO.t....t.OO..',
        '...o..t..t..o...',
        '.....o.OO.o.....',
        '.......oo.......',
        '................',
    ]
    pal = {'o': (120, 96, 52, 255), 'O': (255, 236, 180, 255), 't': (200, 176, 120, 255),
           'g': (176, 132, 60, 200), 'G': (236, 196, 90, 255), 'W': (255, 250, 228, 255)}
    pixels(rows, pal).save(os.path.join(CLIENT, 'modules', 'game_brevespanel', 'images', 'trama.png'))


def fervor_icon():
    """a Mito Jurado's Fervor in the state icons' sheet (game_ascensao/images/
    estados.png, 9x9 each, in status.lua's ORDER): a gold flame that grows
    with it, three sizes (Fervor 1-3, 4-7, 8-10; status.lua picks one by the
    server's `n`). Appended after the relics' 15 icons; run again, they are
    replaced in place."""
    small = [
        '.........',
        '.........',
        '.........',
        '....f....',
        '...fF....',
        '...fFf...',
        '..fFYFf..',
        '..fFWFf..',
        '...fff...',
    ]
    mid = [
        '.........',
        '.........',
        '....f....',
        '...ff....',
        '...fFf...',
        '..fFYFf..',
        '.fFYWYFf.',
        '.fFYWYFf.',
        '..fffff..',
    ]
    big = [
        '....f....',
        '...ff..f.',
        '...fFf.f.',
        '..fFFfff.',
        '.ffFYFFf.',
        'fFFYYYFf.',
        'fFYYWYYFf',
        'fFYWWWYFf',
        '.fffffff.',
    ]
    pal = {'f': (196, 120, 30, 255), 'F': (244, 176, 52, 255), 'Y': (255, 220, 110, 255), 'W': (255, 250, 220, 255)}
    path = os.path.join(CLIENT, 'modules', 'game_ascensao', 'images', 'estados.png')
    sheet = Image.open(path).convert('RGBA')
    count = 15  # the relics' icons before them
    icons = [pixels(rows, pal) for rows in (small, mid, big)] + omen_icons()
    out = Image.new('RGBA', ((count + len(icons)) * 9, 9), (0, 0, 0, 0))
    out.paste(sheet.crop((0, 0, count * 9, 9)), (0, 0))
    for i, icon in enumerate(icons):
        out.paste(icon, ((count + i) * 9, 0))
    out.save(path)


def rim(rows, body, edge):
    """`rows` with every empty pixel beside a `body` pixel (4 ways) set to `edge`."""
    h, w = len(rows), len(rows[0])
    out = [list(r) for r in rows]
    for y in range(h):
        for x in range(w):
            if rows[y][x] != '.':
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < w and 0 <= ny < h and rows[ny][nx] == body:
                    out[y][x] = edge
                    break
    return [''.join(r) for r in out]


def omen_icons():
    """Fortuna's G3 omens (status key 'presagio', n = the die's face, in
    the order of trama/cells/fortuna.lua G3): 1 Corvo, 2 Lobo, 3 Matilha,
    4 Casco, 5 Fonte, 6 Sol. 9x9 each, after the Fervor's three."""
    corvo = [
        '.........',
        '...kk....',
        '..kkkk.y.',
        '.kkkkkky.',
        'kkkkkk...',
        '.kkkkk...',
        '..kkkk...',
        '...k.k...',
        '..k...k..',
    ]
    lobo = [
        '.g.....g.',
        '.gg...gg.',
        '.ggggggg.',
        'gglgggglg',
        'ggggggggg',
        '.ggggggg.',
        '..gwwwg..',
        '...gkg...',
        '....g....',
    ]
    matilha = [
        '.........',
        '.g.g.....',
        'gggg.g.g.',
        'glgggggg.',
        'ggggglgg.',
        '.gggggggg',
        '..g.gggg.',
        '.....g.g.',
        '.........',
    ]
    casco = [
        '...bbb...',
        '..bBBBb..',
        '.bBbBbBb.',
        'bBbBBBbBb',
        'bBBbBbBBb',
        'bbBBbBBbb',
        '.bbbbbbb.',
        '.b.....b.',
        '.........',
    ]
    fonte = [
        '....c....',
        '...cc....',
        '...cCc...',
        '..cCCCc..',
        '.cCCWCCc.',
        '.cCWWCCc.',
        '.cCCCCCc.',
        '..cCCCc..',
        '...ccc...',
    ]
    sol = [
        '....y....',
        '.y..y..y.',
        '..yYYYy..',
        '..YWWWY..',
        'yyYWWWYyy',
        '..YWWWY..',
        '..yYYYy..',
        '.y..y..y.',
        '....y....',
    ]
    # the crow had no rim: a dark bird on the dark bar of states, unseen
    # (QA 2026-12-07); a pale rim round it and a lighter body
    corvo = rim(corvo, 'k', 'r')
    pal = {'k': (88, 80, 112, 255), 'r': (214, 210, 228, 255), 'y': (240, 200, 70, 255), 'g': (150, 150, 160, 255), 'l': (240, 200, 90, 255),
           'w': (235, 235, 235, 255), 'b': (110, 72, 40, 255), 'B': (176, 128, 70, 255), 'c': (60, 120, 210, 255),
           'C': (110, 180, 245, 255), 'W': (255, 250, 220, 255), 'Y': (255, 220, 110, 255)}
    return [pixels(rows, pal) for rows in (corvo, lobo, matilha, casco, fonte, sol)]


def main():
    os.makedirs(OUT, exist_ok=True)
    bar_icon()
    fervor_icon()
    glow()
    name_shade()
    lattice_all()
    for name in TAG_COLORS:
        tag_icon(name)
    for name in ('knight', 'paladin', 'druid', 'sorcerer', 'fortuna', 'monk', 'coracao'):
        emblem(name)
    trophies()
    sigils()
    print('wrote', len(os.listdir(OUT)), 'images to', OUT)


if __name__ == '__main__':
    main()
