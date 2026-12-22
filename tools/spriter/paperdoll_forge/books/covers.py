"""The planes that books lie on, and the brushes that paint them (book_art.py uses both).

A drawing is a dict {(x, y): 'rrggbb'} round its middle (0, 0), always as the thing lies going west; swap() makes the
south's and the north's of it. On a plane, a runs along the cover from the spine and b from its top down.
"""

R = range(-22, 23)
PAPER = ("dccda8", "a08a64")  # the edges of the leaves, near and far
INSIDE = "4a3826 a8946e bcaa82 ccbd98 7a6446"  # a written page
W, H = 8.67, 9  # a shut cover


def closed_plane(wide=8.67, high=9):
    """a shut cover turned half to the side: {(x, y): (a, b)}, a from the spine to the fore edge, b from the
    top down"""
    out = {}
    for y in R:
        for x in R:
            a = (x - y) / 1.5 + wide / 2
            b = x + 0.25 - (x - y) / 1.5 + high / 2
            if 0 <= a < wide and 0 <= b < high:
                out[(x, y)] = (a, b)
    return out


def open_plane(left, right, high):
    """two covers seen from outside, the spine nearest: the left one runs level, the right one up the
    diagonal. a < 0 on the left one"""
    out = {}
    for y in R:
        for x in R:
            u, v = x + 2, y - 1
            b = v + 0.25 + high / 2
            a = u - v
            if -left <= a < 0 and 0 <= b < high:
                out[(x, y)] = (a - 0.01, b)
                continue
            a, b = (u - v) / 2, (u + v + 0.5 + high) / 2
            if 0 <= a < right and 0 <= b < high:
                out[(x, y)] = (a, b)
    return out


def inside_plane(left, right, high):
    """the same book from the reader's side, the gutter farthest: the left page comes down the diagonal, the
    right one runs level"""
    out = {}
    for y in R:
        for x in R:
            u, v = x + 1, y + 2
            b = v + 0.25 + high / 2
            a = u - v
            if 0 <= a < right and 0 <= b < high:
                out[(x, y)] = (a, b)
                continue
            a, b = (u - v) / 2, (u + v + 0.5 + high) / 2
            if -left <= a < 0 and 0 <= b < high:
                out[(x, y)] = (a - 0.01, b)
    return out


def thick(plane, colours):
    """what a plate shows of its thickness: the strip along its top and right side, nearest colour first"""
    px = {}
    for k in range(len(colours), 0, -1):
        for x, y in plane:
            px[(x, y - k)] = colours[k - 1]
    return px


def swap(px):
    """x and y change places: west becomes south, east becomes north"""
    return {(y, x): v for (x, y), v in px.items()}


# ------------------------------------------------------------------ the brushes
def stamp(px, x0, y0, rows, colours):
    """a text drawing laid over a picture, its upper left corner at (x0, y0); '.' leaves what is there, '-'
    takes it away"""
    px = dict(px)
    key = dict(c.split(":") for c in colours.split())
    for j, row in enumerate(rows.strip("\n").split("\n")):
        for i, ch in enumerate(row):
            if ch in key:
                px[(x0 + i, y0 + j)] = key[ch]
            elif ch == "-":
                px.pop((x0 + i, y0 + j), None)
    return px


def under(px, x0, y0, rows, colours):
    """a text drawing behind a picture"""
    return {**stamp({}, x0, y0, rows, colours), **px}


def flat(rows, colours, sides=(), extra=0):
    """a flat thing drawn upright in text, one letter a unit, laid on the plane of a shut cover"""
    rows = rows.strip("\n").split("\n")
    key = dict(c.split(":") for c in colours.split())
    plane = {
        q: key[rows[int(b)][int(a)]]
        for q, (a, b) in closed_plane(len(rows[0]) - extra, len(rows)).items()
        if rows[int(b)][int(a)] in key
    }
    return {**thick(plane, sides), **plane}


def closed(ramp, leaves=PAPER, spine=None, field=None, wide=W, high=H):
    """a shut book, front. ramp: five tones; spine: (its colour, the dark line beside it); field: three tones inside a
    frame of the ramp"""
    r = ramp.split()
    plane = closed_plane(wide, high)
    px = thick(plane, leaves)
    s = spine or (r[3], r[0])
    f = field.split() if field else None
    for q, (a, b) in plane.items():
        low = b >= high - 1 or a >= wide - 1
        t = r[4] if b < 1 else r[1] if low else r[3] if b < 3.2 else r[2]
        if f and 2.9 <= a < wide - 0.9 and 1 <= b < high - 1:
            t = f[2] if b < 3.2 else f[1] if b < high - 2 else f[0]
        if a < 1.1:
            t = r[4] if b < 1 else s[0]
        elif a < 2.1:
            t = s[1]
        px[q] = t
    return px


def back_of(ramp, leaves=PAPER, wide=W, high=H - 1):
    """the same book from its plain back, held away and so a little lower: a lit spine, the fold beside it,
    the edges of the leaves, one blind line round a quiet cover"""
    r = ramp.split()
    plane = closed_plane(wide, high)
    px = thick(plane, leaves)
    for q, (a, b) in plane.items():
        t = r[3] if b < 1 else r[1] if b >= high - 1 or a >= wide - 1 else r[2]
        if 3.6 <= a < wide - 2 and 2.2 <= b < high - 2:
            t = r[3] if b < 3.6 else r[2]
        elif 2.4 <= a < wide - 1 and 1 <= b < high - 1:
            t = r[1]
        if a < 1.4:
            t = r[4] if b < high - 1 else r[2]
        elif a < 2.4:
            t = r[0]
        px[q] = t
    return px


def corners(px, colour, dark, which="tl tr bl br", size=2.3, wide=W, high=H, from_a=0.0):
    """metal on the corners of a shut cover: t(op) b(ottom), l(eft, the spine) r(ight, the fore edge)"""
    px = dict(px)
    for q, (a, b) in closed_plane(wide, high).items():
        for c in which.split():
            u, v = (a - from_a if c[1] == "l" else wide - a), (b if c[0] == "t" else high - b)
            if u >= 0 and u + v < size:
                px[q] = colour if c[0] == "t" else dark
    return px


def painted(px, paint, plane=None):
    """a cover painted over by a rule: paint(a, b) gives a colour or None"""
    return {**px, **{q: paint(*ab) for q, ab in (plane or closed_plane()).items() if paint(*ab)}}


def ring(colour, radius=2.6, width=1.0, dot=0.8, at=(4.9, 4.4)):
    """a round sign, lying with the cover"""

    def paint(a, b):
        d = ((a - at[0]) ** 2 + (b - at[1]) ** 2) ** 0.5
        return colour if d < dot or radius - width <= d < radius else None

    return paint


def strokes(points, colour, half=0.55):
    """a sign written with one or more broken lines on the cover: [(a, b), ...] each"""

    def paint(a, b):
        for line in points:
            for (a0, b0), (a1, b1) in zip(line, line[1:]):
                t = min(1, max(0, ((a - a0) * (a1 - a0) + (b - b0) * (b1 - b0)) / ((a1 - a0) ** 2 + (b1 - b0) ** 2)))
                if (a - a0 - t * (a1 - a0)) ** 2 + (b - b0 - t * (b1 - b0)) ** 2 < half**2:
                    return colour

    return paint


def fan(px, tips, light, dark, root=(-5, -3)):
    """loose leaves standing out of an open book: a pale line to every tip, shade between them"""
    out = {}
    for (x0, y0), (x1, y1) in zip(tips, tips[1:]):
        for i in range(25):
            for j in range(25):
                u, v = i / 24, j / 24 * 0.88
                out[
                    (
                        round(root[0] + v * ((1 - u) * x0 + u * x1 - root[0])),
                        round(root[1] + v * ((1 - u) * y0 + u * y1 - root[1])),
                    )
                ] = dark
    for x, y in tips:
        n = max(abs(x - root[0]), abs(y - root[1]))
        for i in range(n + 1):
            out[(round(root[0] + (x - root[0]) * i / n), round(root[1] + (y - root[1]) * i / n))] = light
    return {**out, **px}


def opened(ramp, leaves=PAPER, spine=None, left=5, right=5, high=8):
    """an open book from outside: the level cover in shade, a lit rim, the spine between them"""
    r = ramp.split()
    plane = open_plane(left, right, high)
    px = thick(plane, leaves)
    s = spine or (r[4], r[3])
    for q, (a, b) in plane.items():
        l = a < 0
        edge = a < 1 - left if l else a >= right - 1
        t = r[1 if l else 2]
        if b >= high - 1:
            t = r[0 if l else 1]
        if b < 1 or edge:
            t = r[3]
        if -1.1 <= a < 0:
            t = s[0]
        elif 0 <= a < 0.6:
            t = s[1]
        px[q] = t
    return px


def pages(ramp, left=5, right=5, high=8, paper=INSIDE):
    """the open book from the reader's side: two leaves with lines of writing, the cover's rim round them"""
    r = ramp.split()
    p = paper.split()
    plane = inside_plane(left, right, high)
    px = thick(plane, (r[2],))
    for q, (a, b) in plane.items():
        l = a < 0
        edge = b >= high - 1 or (a < 1 - left if l else a >= right - 1)
        t = p[2 if l else 1]
        if b < 1:
            t = p[3]
        elif int(b) % 2 == 0 and (-left + 1.6 < a < -1 if l else 1.2 < a < right - 2):
            t = p[4]
        if -0.6 <= a < 1:
            t = p[0]
        if edge:
            t = r[2]
        px[q] = t
    return px
