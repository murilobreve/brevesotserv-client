"""The Trama window's art (modules/game_trama/images), drawn here: there is no
artist for it, and a board of 127 cells needs a system of pieces, not 127
paintings (study A, 4.2). Run from the repository root (needs Pillow):

    python3 tools/trama/build_art.py

Everything is drawn 4x larger and reduced (smooth edges). What the window
tints by sector (the lit tile, the glow, the arcs, the petals, the emblems) is
drawn white here: the client colours it with setImageColor, so one image
serves the six sectors.

The pieces:
  tile_<kind>   a cell's stone, with its share of the lattice: the faint
                thread along the cell's six sides (neighbours draw the same
                line over each other: it is the net the knots sit on)
  lit_<kind>    the light inside an awake cell (white, tinted)
  glow          the halo behind an awake cell (white, tinted)
  arc_1..6      how much of a ring is tied, a thin arc of n sixths (6: a
                Grande Mito whose ring is closed, waiting for its petals)
  petals        a Grande Mito's six petal marks, faint; petal_0..5 one lit
  pulse         the hex line the awakening sends outward
  hover         the outline of the cell under the mouse
  knot_*        a knot's states; thread / thread_plan the tied line
  tag_<tag>     the sixteen tag icons (in their own colours)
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


def lattice(d, cx, cy):
    pts = hex_points(cx, cy, R * SS - 1.2 * SS)
    d.line(pts + [pts[0]], fill=THREAD + (92,), width=int(2.2 * SS), joint='curve')


def tile(kind):
    img = canvas(W, H)
    d = ImageDraw.Draw(img)
    cx, cy = W * SS / 2, H * SS / 2
    lattice(d, cx, cy)
    scale = {'campo': 0.70, 'mito': 0.80, 'grande': 0.86, 'jurado': 0.80}[kind]
    r = R * SS * scale
    pts = hex_points(cx, cy, r)
    # shadow under the stone
    shadow = canvas(W, H)
    ImageDraw.Draw(shadow).polygon(hex_points(cx + 2 * SS, cy + 3 * SS, r), fill=(0, 0, 0, 150))
    shadow = shadow.filter(ImageFilter.GaussianBlur(3 * SS))
    img.alpha_composite(shadow)
    # the stone: darker at the rim
    radial_fill(img, cx, cy - r * 0.25, r * 1.35, (52, 48, 42, 255), (22, 20, 18, 255), pts, 1.2)
    d = ImageDraw.Draw(img)
    # bevel: light on the top-left sides, dark on the bottom-right
    for i in range(6):
        a, b = pts[i], pts[(i + 1) % 6]
        mid = math.degrees(math.atan2((a[1] + b[1]) / 2 - cy, (a[0] + b[0]) / 2 - cx))
        light = math.cos(math.radians(mid + 135))  # top-left facing is lit
        col = (88, 80, 66, 255) if light > 0.3 else (12, 11, 10, 255) if light < -0.3 else (44, 40, 35, 255)
        d.line([a, b], fill=col, width=int(1.6 * SS))
    if kind in ('mito', 'jurado'):
        rr = r * 0.66
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=(70, 63, 52, 255), width=int(1.2 * SS))
    if kind == 'grande':
        # the double frame of a Grande Mito: an outer ring of old metal
        outer = hex_points(cx, cy, r)
        d.line(outer + [outer[0]], fill=(150, 128, 82, 255), width=int(2.4 * SS), joint='curve')
        inner = hex_points(cx, cy, r * 0.84)
        d.line(inner + [inner[0]], fill=(96, 84, 60, 255), width=int(1.2 * SS), joint='curve')
        for p in outer:  # studs at the corners
            s = 2.6 * SS
            d.ellipse([p[0] - s, p[1] - s, p[0] + s, p[1] + s], fill=(176, 152, 100, 255))
    if kind == 'jurado':
        # the oath's seal on top: a small knot
        s = 5 * SS
        top = (cx, cy - r * 0.80)
        d.polygon([(top[0], top[1] - s), (top[0] + s, top[1]), (top[0], top[1] + s), (top[0] - s, top[1])], fill=(150, 128, 82, 255))
    done(img, W, H, 'tile_' + kind)


def lit(kind):
    img = canvas(W, H)
    cx, cy = W * SS / 2, H * SS / 2
    scale = {'campo': 0.70, 'mito': 0.80, 'grande': 0.86, 'jurado': 0.80}[kind]
    r = R * SS * scale
    pts = hex_points(cx, cy, r - 1.5 * SS)
    radial_fill(img, cx, cy, r, (255, 255, 255, 118), (255, 255, 255, 30), pts, 0.8)
    d = ImageDraw.Draw(img)
    d.line(pts + [pts[0]], fill=(255, 255, 255, 230), width=int(1.8 * SS), joint='curve')
    done(img, W, H, 'lit_' + kind)


def glow():
    size = 128
    img = canvas(size, size)
    c = size * SS / 2
    radial_fill(img, c, c, c, (255, 255, 255, 190), (255, 255, 255, 0), None, 1.6)
    done(img, size, size, 'glow')


def arcs():
    for n in range(1, 7):
        img = canvas(W, H)
        d = ImageDraw.Draw(img)
        cx, cy = W * SS / 2, H * SS / 2
        rr = R * SS * 0.56
        box = [cx - rr, cy - rr, cx + rr, cy + rr]
        d.arc(box, 0, 360, fill=(255, 255, 255, 46), width=int(2 * SS))
        d.arc(box, -90, -90 + 60 * n, fill=(255, 255, 255, 255), width=int(3 * SS))
        # round caps
        for ang in (-90, -90 + 60 * n):
            p = (cx + rr * math.cos(math.radians(ang)), cy + rr * math.sin(math.radians(ang)))
            s = 1.5 * SS
            d.ellipse([p[0] - s, p[1] - s, p[0] + s, p[1] + s], fill=(255, 255, 255, 255))
        done(img, W, H, 'arc_%d' % n)


def petal(d, cx, cy, i, fill):
    # a petal toward the neighbour across side i (flat: sides face 30, 90, ...)
    ang = math.radians(30 + 60 * i)
    r0, r1 = R * SS * 0.58, R * SS * 0.74
    wid = math.radians(14)
    pts = [(cx + r0 * math.cos(ang - wid), cy + r0 * math.sin(ang - wid)),
           (cx + r1 * math.cos(ang), cy + r1 * math.sin(ang)),
           (cx + r0 * math.cos(ang + wid), cy + r0 * math.sin(ang + wid))]
    d.polygon(pts, fill=fill)


def petals():
    img = canvas(W, H)
    d = ImageDraw.Draw(img)
    for i in range(6):
        petal(d, W * SS / 2, H * SS / 2, i, (255, 255, 255, 60))
    done(img, W, H, 'petals')
    for i in range(6):
        img = canvas(W, H)
        d = ImageDraw.Draw(img)
        petal(d, W * SS / 2, H * SS / 2, i, (255, 255, 255, 255))
        done(img, W, H, 'petal_%d' % i)


def outline(name, width, alpha):
    img = canvas(W, H)
    d = ImageDraw.Draw(img)
    pts = hex_points(W * SS / 2, H * SS / 2, R * SS - width * SS)
    d.line(pts + [pts[0]], fill=(255, 255, 255, alpha), width=int(width * SS), joint='curve')
    done(img, W, H, name)


def knots():
    size = 32
    c = size * SS / 2

    def bead(img, r, inner, outer, edge, edge_w=1.4):
        radial_fill(img, c - r * 0.25, c - r * 0.3, r * 1.25, inner, outer, None, 1.0)
        mask = Image.new('L', img.size, 0)
        ImageDraw.Draw(mask).ellipse([c - r, c - r, c + r, c + r], fill=255)
        cut = Image.new('RGBA', img.size, (0, 0, 0, 0))
        img2 = Image.composite(img, cut, mask)
        d = ImageDraw.Draw(img2)
        d.ellipse([c - r, c - r, c + r, c + r], outline=edge, width=int(edge_w * SS))
        return img2

    r = 5.2 * SS
    # untied: a dark bead on the thread
    img = bead(canvas(size, size), r * 0.85, (64, 58, 50, 255), (30, 28, 25, 255), (120, 108, 86, 255))
    done(img, size, size, 'knot_untied')
    # tieable now: the same with a light ring around it
    img = canvas(size, size)
    d = ImageDraw.Draw(img)
    rr = r * 1.75
    d.ellipse([c - rr, c - rr, c + rr, c + rr], outline=(255, 244, 214, 170), width=int(1.4 * SS))
    img.alpha_composite(bead(canvas(size, size), r * 0.9, (96, 88, 74, 255), (40, 37, 33, 255), (220, 204, 168, 255)))
    done(img, size, size, 'knot_open')
    # tied: a bright bead with a soft halo
    img = canvas(size, size)
    radial_fill(img, c, c, r * 2.6, (255, 236, 180, 120), (255, 236, 180, 0), None, 1.4)
    img.alpha_composite(bead(canvas(size, size), r, (255, 250, 228, 255), (214, 178, 104, 255), (70, 52, 22, 255), 1.2))
    done(img, size, size, 'knot_tied')
    # the first knot: tied, larger, in a diamond
    img = canvas(size, size)
    d = ImageDraw.Draw(img)
    s = r * 2.2
    d.polygon([(c, c - s), (c + s, c), (c, c + s), (c - s, c)], outline=(255, 236, 180, 230), width=int(1.4 * SS))
    img.alpha_composite(bead(canvas(size, size), r * 1.1, (255, 250, 228, 255), (214, 178, 104, 255), (70, 52, 22, 255), 1.2))
    done(img, size, size, 'knot_start')
    # in my plan: white, with a white ring (pulses in the window)
    img = canvas(size, size)
    d = ImageDraw.Draw(img)
    rr = r * 1.9
    d.ellipse([c - rr, c - rr, c + rr, c + rr], outline=(255, 255, 255, 235), width=int(1.6 * SS))
    img.alpha_composite(bead(canvas(size, size), r, (255, 255, 255, 255), (186, 206, 214, 255), (40, 50, 56, 255), 1.2))
    done(img, size, size, 'knot_plan')
    # on the way the window offers (a path preview): a white bead in a
    # bright halo, to be seen from afar
    img = canvas(size, size)
    radial_fill(img, c, c, r * 2.7, (255, 255, 255, 150), (255, 255, 255, 0), None, 1.3)
    d = ImageDraw.Draw(img)
    rr = r * 1.6
    d.ellipse([c - rr, c - rr, c + rr, c + rr], outline=(255, 255, 255, 255), width=int(1.6 * SS))
    img.alpha_composite(bead(canvas(size, size), r * 0.8, (255, 255, 255, 255), (200, 220, 230, 255), (40, 50, 56, 255), 1.0))
    done(img, size, size, 'knot_path')
    # to be untied by the plan: tied, crossed by a red ring
    img = canvas(size, size)
    d = ImageDraw.Draw(img)
    img.alpha_composite(bead(canvas(size, size), r, (150, 140, 120, 255), (80, 72, 60, 255), (40, 30, 20, 255), 1.2))
    d = ImageDraw.Draw(img)
    rr = r * 1.7
    d.ellipse([c - rr, c - rr, c + rr, c + rr], outline=(247, 95, 95, 235), width=int(1.6 * SS))
    done(img, size, size, 'knot_drop')
    # under the mouse: a ring to lay over any of them
    img = canvas(size, size)
    d = ImageDraw.Draw(img)
    rr = r * 2.3
    d.ellipse([c - rr, c - rr, c + rr, c + rr], outline=(255, 255, 255, 255), width=int(1.6 * SS))
    done(img, size, size, 'knot_hover')


def threads():
    w, h = 64, 10
    img = canvas(w, h)
    cy = h * SS / 2
    d = ImageDraw.Draw(img)
    d.rectangle([0, cy - 3 * SS, w * SS, cy + 3 * SS], fill=(255, 226, 160, 70))
    img = img.filter(ImageFilter.GaussianBlur(1.6 * SS))
    d = ImageDraw.Draw(img)
    d.rectangle([0, cy - 1.1 * SS, w * SS, cy + 1.1 * SS], fill=(255, 240, 200, 255))
    done(img, w, h, 'thread')
    img = canvas(w, h)
    d = ImageDraw.Draw(img)
    d.rectangle([0, cy - 3 * SS, w * SS, cy + 3 * SS], fill=(255, 255, 255, 60))
    img = img.filter(ImageFilter.GaussianBlur(1.6 * SS))
    d = ImageDraw.Draw(img)
    for x in range(0, w, 8):
        d.rectangle([x * SS, cy - 1.3 * SS, (x + 5) * SS, cy + 1.3 * SS], fill=(255, 255, 255, 255))
    done(img, w, h, 'thread_plan')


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
    for kind in ('campo', 'mito', 'grande', 'jurado'):
        tile(kind)
        lit(kind)
    glow()
    arcs()
    petals()
    outline('pulse', 3, 255)
    outline('hover', 2.2, 200)
    knots()
    threads()
    for name in TAG_COLORS:
        tag_icon(name)
    for name in ('knight', 'paladin', 'druid', 'sorcerer', 'fortuna', 'monk', 'coracao'):
        emblem(name)
    trophies()
    sigils()
    print('wrote', len(os.listdir(OUT)), 'images to', OUT)


if __name__ == '__main__':
    main()
