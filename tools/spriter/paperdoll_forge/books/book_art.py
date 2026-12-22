"""The drawings of all things of the class book, by look. Colours are the icons' own; book.py makes them a little
darker (MEASURES.md: officials are dark). Every picture is drawn as it lies going west; covers.py tells what a and b are.
"""

from paperdoll_forge.books.covers import (
    back_of,
    closed,
    closed_plane,
    corners,
    fan,
    flat,
    H,
    open_plane,
    opened,
    pages,
    painted,
    R,
    ring,
    stamp,
    strokes,
    thick,
    under,
    W,
)

OPEN = open_plane(5, 5, 8)
ART = {}


def art(*looks):
    """keeps a drawing under its looks; one that serves several takes the look. A drawing gives 'front' (what the
    bystander sees going west) and 'back' (the owner's side, going east), and, when it wants them: 'saddle', another front
    for the rider going south, whose hand lies before the chest; 'fist': True, when (0, 0) is the fist itself and not the
    middle of a cover; 'move': {(way, mounted): (dx, dy)}"""

    def keep(f):
        for l in looks:
            ART[l] = (lambda l=l: f(l)) if len(looks) > 1 else f
        return f

    return keep


# ------------------------------------------------------------------ shut books
@art(4384)
def spellbook():
    r = "1e1816 2c2522 453d36 5c524a 766a5e"
    f = closed(r, field="6c0064 8c0080 9c1090")
    return {
        "front": stamp(
            f,
            -4,
            -4,
            """
.....CC..
......cc.
.y....cc.
yyy...cc.
.y...cc..
...ccc...""",
            "c:14a8e8 C:7ad0f8 y:ffe838",
        ),
        "back": back_of(r),
    }


@art(3687)
def good_night_songs():
    r = "04142c 062848 0a3c64 125888 1c6c98"
    l = ("d0bc90", "8a6a44")
    f = corners(closed(r, l, spine=("2a8494", "04142c")), "ffe020", "e09a10", "tr br", 3)
    f = stamp(
        f,
        -4,
        -4,
        """
.....yyy..
...yyccoo.
.yyccggo..
..ogggoo..
...ooo....""",
        "y:ffe838 o:e09a10 c:20a0e0 g:0a7038",
    )
    return {
        "front": stamp(f, -7, -2, "yy\n.\n.\n.\n.\n.....yy", "y:f0a818"),
        "back": corners(back_of(r, l), "e09a10", "a06a10", "tr br", 3, high=H - 1),
    }


@art(3721)
def notepad():
    r = "20120c 382018 503024 74584a 94806a"
    l = ("6a4836", "2a1812")
    f = closed(r, l, spine=("74584a", "20120c"), field="7c6e50 988a68 b0a27e")
    f = painted(f, ring("3a2a4c", 2.5, 1.0, 0, (5, 4.6)))
    return {
        "front": stamp(
            f,
            -4,
            -8,
            """
....oO
..oOOo
.OOod.
.od...""",
            "O:e8bc7c o:b88444 d:6a4420",
        ),
        "back": back_of(r, l),
    }


@art(4388)
def lost_souls():
    r = "1a080c 34101a 501c26 743238 8c4442"
    l = ("e0c098", "986848")
    f = corners(closed(r, l), "e8e0d8", "a8a0a0", "tr br bl tl", 2)
    return {
        "front": stamp(
            f,
            -3,
            -4,
            """
...www..
.wwwwww.
.wkwwkw.
..wwkww.
...wwww.
...k.w..""",
            "w:c8b4a8 k:1a080c",
        ),
        "back": corners(back_of(r, l), "a8a0a0", "6c6468", "tr br", 2, high=H - 1),
    }


@art(4397)
def eerie_song():
    r = "16141a 34323a 5a5860 86848c b0aeb4"
    l = ("c0b8a4", "6c665c")
    f = closed(r, l, field="1a1028 241838 302048")
    f = painted(f, strokes([[(3, 2.2), (4.9, 6), (6.9, 2.2)], [(4.9, 1.6), (4.9, 3)]], "c4bcd4", 0.55))
    return {
        "front": stamp(
            f,
            4,
            4,
            """
r..
rR.
.R.
.R.""",
            "r:7a1014 R:b81c20",
        ),
        "back": back_of(r, l),
    }


@art(4398)
def novice():
    r = "10200e 1e3a1c 2c5028 3c6838 4c7c46"
    l = ("e8dc9c", "b0985c")
    f = closed(r, l)
    f = stamp(
        f,
        -3,
        -3,
        """
......g
....gg.
..ggg..
...ggg.
..gg...
.g.....""",
        "g:8cc07c",
    )
    return {
        "front": under(
            f,
            -4,
            -10,
            """
...pp....
..pppq...
.........
.........
.........
............
.............
..............
.............p
.............pp
.............pq
...........ppq
.........ppq""",
            "p:f4ecb8 q:c8b478",
        ),
        "back": back_of(r, l),
    }


@art(4399)
def book_of_lies():
    r = "240404 4a0808 7a1010 a82424 b83434"
    l = ("b09070", "6a4a38")
    f = closed(r, l, spine=("a82424", "240404"))

    def bite(a, b):
        """an open mouth across the cover: a dark slit between two rows of three pointed teeth"""
        if not 2.6 <= a < W - 0.7 or not 2.7 <= b < 6.3:
            return None
        return "f0ece0" if (b < 3.9 and (a - 2.6) % 2 < 1.1) or (b >= 5.1 and (a - 1.6) % 2 < 1.1) else "100204"

    f = painted(f, bite)
    f = corners(f, "c0c8cc", "7c8084", "tl tr br bl", 2.2)
    return {
        "front": stamp(
            f,
            -9,
            -9,
            """
.TT.......
T.........
T..TT.....
.TTttt....
......tt..
.......tt.""",
            "t:e85854 T:f08078",
        ),
        "back": corners(back_of(r, l), "9ca4a8", "6c7074", "tr br", 2.2, high=H - 1),
    }


@art(4411)
def wooden():
    r = "2a1a08 54380e 86602c b08a54 d8b078"
    l = ("cca468", "7a5a24")
    f = closed(r, l, spine=("86602c", "2a1a08"))
    f = painted(
        f,
        lambda a, b: (
            ("b08a54", "5c3c14", "a07840", "7a5a28", "4a3010", "94703a")[int(a - 2.1)]
            if 2.1 <= a < W - 1 and 1 <= b < H - 1
            else None
        ),
    )
    f = corners(f, "f8e880", "c8982c", "tl tr br bl", 2.6)
    return {
        "front": stamp(
            f,
            -3,
            -4,
            """
..kkk.
.kCbbk
kCcbbk
kbbbdk
.kddk.""",
            "k:141008 C:b8f4ff c:58c8ff b:2c80e0 d:1c50a8",
        ),
        "back": corners(back_of(r, l), "c8982c", "8a6418", "tr br", 2.6, high=H - 1),
    }


@art(4412)
def lion():
    r = "181216 2c2428 40363c 5a4e54 6c6064"
    l = ("b8a67c", "6e5e40")
    f = corners(closed(r, l), "d8bc78", "9a8048", "tl tr br bl", 2.4)
    f = painted(f, ring("8a6430", 3.4, 3.4, 0, (5.2, 4.5)))
    f = painted(f, ring("b89458", 3.4, 0.9, 0, (5.2, 4.5)))
    f = painted(f, ring("d8ccc0", 1.9, 1.9, 0, (5.2, 4.7)))
    f = stamp(f, 0, -2, "k..\n..k\n.n.", "k:140c10 n:5a3a20")
    return {
        "front": stamp(
            f,
            7,
            -4,
            """
.cC
ccC
.cc""",
            "c:6a3818 C:9a5c2c",
        ),
        "back": corners(back_of(r, l), "9a8048", "6a5830", "tr br", 2.4, high=H - 1),
    }


@art(4415)
def arcanomancer():
    r = "1c0e06 3a2010 5a3418 7c4c26 8c5a30"
    l = ("ecb848", "9a5c1c")
    f = corners(closed(r, l), "a8c4f4", "5878b8", "tl tr br bl", 2.9)
    f = painted(f, ring("24140a", 2.9, 2.9))
    f = painted(f, strokes([[(3.5, 2.6), (6.3, 2.6), (4, 4.6), (6.4, 6.2)]], "38b0f0", 0.5))
    return {"front": f, "back": corners(back_of(r, l), "7090d0", "3c5490", "tr br", 2.9, high=H - 1)}


@art(4416)
def arboreal():
    r = "1a0e06 3a2210 58361c 7a5230 8c6640"
    l = ("d8a848", "8a5418")
    f = closed(r, l, spine=("7a7060", "2a2018"))
    f = stamp(
        f,
        -4,
        -4,
        """
.....nn..
...nnyyn.
..nyykyn.
.nyykyyn.
..nyyn...
...nn....""",
        "n:948878 y:f8b010 k:1a0e06",
    )
    f = stamp(f, 5, -2, "pp", "p:d868d8")
    f = stamp(f, -6, -3, "pp\n.p", "p:d868d8")
    f = stamp(
        f,
        -10,
        -6,
        """
..gG
.gGg
GGgd
.dg.""",
        "G:68d048 g:389830 d:1c5418",
    )
    f = stamp(
        f,
        1,
        -9,
        """
.gG..
gGGg.
.dgg.""",
        "G:68d048 g:389830 d:1c5418",
    )
    return {
        "front": stamp(
            f,
            6,
            2,
            """
..gG.
.gGGg
dggd.
.d...""",
            "G:68d048 g:389830 d:1c5418",
        ),
        "back": stamp(back_of(r, l), 1, -9, ".gG..\ngGGg.\n.dgg.", "G:58b83c g:307c28 d:1c5418"),
    }


@art(4417, 4418)
def grimoire(look):
    r, sign = (
        ("240408 40141a 5a2024 78302c 8c4034", "dcb48c")
        if look == 4417
        else ("5a3420 9a7258 c8a48c dcbc9c e8ccac", "7c2828")
    )
    l = ("e84c38", "3c78a8")
    f = closed(r, l, spine=(r.split()[3], r.split()[1]))
    f = painted(f, ring(sign, 2.7, 1.05, 0.8, (5, 4.5)))
    return {"front": f, "back": back_of(r, l)}


# ------------------------------------------------------------------ open books
def handle(px, light, dark):
    """the grip under the spine: it goes on below the fist"""
    return under(px, 2, 4, "dd..\nddl.\n.ddl\n..dl", f"l:{light} d:{dark}")


def tips(px, light, dark, left=True):
    """metal on the outer corners of an open book"""
    px = stamp(stamp(px, -2, -7, "ll\nlll", f"l:{light}"), 5, -2, ".d\ndd\nd.", f"d:{dark}")
    return stamp(stamp(px, -11, -3, "lll\n.l", f"l:{light}"), -5, 3, "d\ndd", f"d:{dark}") if left else px


@art(4387)
def mind_control():
    r = "380004 6c0408 a01018 dc2028 ff5050"
    f = opened(r, ("e8c0a0", "b88c70"))
    f = stamp(
        f,
        -1,
        -4,
        """
.dd...
d..d..
.d..d.
..d..d
...dd.""",
        "d:6c0408",
    )
    return {"front": handle(f, "c89088", "7a2020"), "back": pages(r)}


@art(4385)
def enlightenment():
    r = "3a1404 5a2408 7a3410 d86410 ffb428"
    f = opened(r, ("f0d0b0", "b88860"), ("ffd040", "e88818"))
    f = stamp(
        f,
        -1,
        -4,
        """
.yy...
y..y..
..yy..
.y..y.
...yy.""",
        "y:e8c030",
    )
    return {"front": handle(f, "ffb428", "8a3c0c"), "back": pages(r)}


@art(4390)
def dark_mysteries():
    r = "1e0c08 341410 4c1e16 b8884c f0dcb0"
    f = opened(r, ("f0dc9c", "a88848"), ("f8f0d8", "d06010"))
    f = painted(
        f, strokes([[(3.8, 2.2), (2.2, 1.9), (1.9, 3.4), (3.3, 4.5), (3.2, 6), (1.6, 6)]], "f8a820", 0.5), OPEN
    )
    f = stamp(f, -8, -1, ".y\ny.\n.yy\n...y\n..y", "y:b86414")
    f = stamp(f, -6, -3, "oo\n...\n..oo\n...\n....oo\n...\n......oo", "o:c85c10")
    return {"front": tips(f, "fff4e0", "c8a484"), "back": pages(r)}


@art(4392)
def ancient_arcana():
    r = "1c0a24 34143c 4c2050 8c4424 b86430"
    l = ("ecd0a0", "a07048")
    f = opened(r, l, ("946074", "5c3448"))
    f = fan(f, [(-12, -6), (-9, -9), (-5, -9), (-3, -9)], "ecd0a0", "a07048")
    f = painted(f, strokes([[(3.1, 2.6), (2.1, 4), (3.2, 4.2), (2.2, 5.6)]], "dce4f4", 0.45), OPEN)
    f = stamp(f, -5, -2, "y\n..\n..y\n...y\n....y", "y:ffc020")
    f = stamp(f, -9, -6, "gG\ngGG\n.gG", "G:44b050 g:287434")
    return {"front": tips(f, "c4c8bc", "7c8078"), "back": pages(r)}


@art(4393)
def vigilance():
    r = "0c1a20 1a3038 28464e 4c7880 6c98a0"
    f = opened(r, ("d8d0b8", "8c8470"), ("4c7880", "1a3038"))
    f = fan(f, [(-11, -7), (-8, -9), (-4, -9)], "e0d8c4", "8c8470")
    f = painted(
        f,
        strokes(
            [[(1.3, 2.4), (1.3, 2.9)], [(3.3, 2.4), (3.3, 2.9)], [(1.1, 5), (2.3, 5.6), (3.5, 5)]], "e8dcc0", 0.55
        ),
        OPEN,
    )
    return {"front": handle(tips(f, "ff3828", "b01410"), "e0a828", "6a3c08"), "back": pages(r)}


@art(4394, 4395, 4396)
def umbral(look):
    r = "1c1410 34261e 503a2e 74563e 94704e"
    plain = look == 4394
    f = opened(r, ("e4d8bc", "8c8068"), None if plain else ("ffc850", "c87c1c"))
    f = fan(f, [(-12, -5), (-11, -8), (-8, -9), (-5, -9), (-3, -9)], "d8caa8", "a29474")
    if plain:
        f = stamp(
            f,
            -2,
            -4,
            """
..ee...
.e..ee.
...kk..
.kk..k.
...kk..""",
            "e:a07c58 k:1c1410",
        )
    else:
        f = stamp(
            tips(f, "ffb838", "c87c1c"),
            -2,
            -4,
            """
..kkk..
.krRrk.
krRwkrk
.krkkRk
..krRrk
...kkk.""",
            "k:140a08 r:a01810 R:e83020 w:fff0e8",
        )
    if look == 4396:
        f = stamp(
            stamp(stamp(f, -2, -10, "w\nw\nww", "w:f0ece0"), 7, -2, "wwW\nw..", "w:c8c0b0 W:f0ece0"),
            -14,
            -3,
            "Www",
            "w:c8c0b0 W:f0ece0",
        )
    return {
        "front": (
            f if plain else handle(f, "c03020" if look == 4395 else "ffb838", "6a1410" if look == 4395 else "8a4c0c")
        ),
        "back": pages(r),
    }


@art(4413)
def eldritch_folio():
    r = "0c1214 1c2428 28343a 126a6c 2c9490"
    f = opened(r, ("d4e4d0", "8ca898"))
    f = fan(f, [(-12, -6), (-10, -9), (-6, -10), (-3, -9)], "d8e8d8", "84a090")
    f = stamp(f, 0, -3, "g...\n.g.g\n..g.", "g:a8a8c0")
    f = stamp(f, 5, -5, ".vV\nvv.\n....\n...vV", "v:5058a0 V:8890d8")
    return {
        "front": stamp(
            f,
            -13,
            -4,
            """
bB
b.
bb
.b
.bB
..b""",
            "b:4c70b0 B:88a8e0",
        ),
        "back": pages(r),
    }


@art(4414)
def eldritch_tome():
    r = "08201e 124440 1c625a 60b8a8 a0e4d4"
    f = opened(r, ("e0d4c0", "8a7858"))
    f = stamp(
        f,
        -1,
        -4,
        """
.tt...
t..t..
.t..t.
..tt..
....t.""",
        "t:40c8b0",
    )
    f = stamp(f, -8, -1, "t\n.t\nt.t\n.t", "t:389c8c")
    return {"front": under(f, 3, 4, "vV.\n.vV\n..v\n..v", "v:4830b0 V:8870e0"), "back": pages(r)}


@art(3706)
def spirit_guide():
    r = "180c08 301a12 482a1c 6a3e28 8a5638"
    f = opened(r, ("b0a48c", "6e6450"), ("7a1818", "4a0c0c"))
    f = stamp(
        f,
        -2,
        -4,
        """
..wwww.
.wwwww.
.wkwkw.
..wwww.
..w.w..""",
        "w:b8ac90 k:180c08",
    )
    f = stamp(
        f,
        -9,
        -5,
        """
bB..
bB..
.bB.
.bb.
..b.
..bB
...b""",
        "b:2c74b0 B:70c4f4",
    )
    return {"front": under(f, -5, 3, ".b....\n.bB...\n..b...\n..b...\n.", "b:2c74b0 B:70c4f4"), "back": pages(r)}


# ------------------------------------------------------------------ things that are no books
@art(3686)
def mirror_piece():
    plane = {
        q: ab
        for q, ab in closed_plane(9, 10).items()
        if abs(ab[0] - 4.5) < 4.6 - max(0, 1.6 - ab[1]) * 1.1 - max(0, ab[1] - 5.2) * 0.85
    }

    def edge(q):
        return any((q[0] + i, q[1] + j) not in plane for i, j in ((1, 0), (0, 1), (-1, 0), (0, -1)))

    inner = {q: ab for q, ab in plane.items() if not edge(q)}
    f = {q: ("e0c468" if q[0] + q[1] < 1 else "a87c28") if edge(q) else "34609c" for q in plane}
    f = painted(
        f, strokes([[(2, 1.2), (2, 5.4)], [(5.2, 1.4), (5.2, 3.4)], [(4.6, 7.8), (7.2, 4.4)]], "7ca4dc", 1.05), inner
    )
    f = painted(
        f,
        strokes([[(1.6, 1.6), (1.6, 4.4)], [(4.9, 1.2), (4.9, 3)], [(4.4, 7.2), (6.8, 4.4)]], "f0f8ff", 0.42),
        inner,
    )
    f = painted(f, strokes([[(3.4, 0), (3.2, 9)], [(3.4, 5.4), (9, 1.6)]], "a8842c", 0.42), plane)
    b = {
        q: ("e0c468" if q[0] + q[1] < 0 else "7a5818") if edge(q) else "6e4c2c" if a + b < 6 else "583a20"
        for q, (a, b) in plane.items()
    }
    b = painted(b, strokes([[(3.4, 0), (3.2, 9)], [(3.4, 5.4), (9, 1.6)]], "1c1008", 0.45), inner)
    return {"front": {**thick(plane, ("6a4a10",)), **f}, "back": {**thick(plane, ("4a3408",)), **b}}


@art(3692)
def death_gaze():
    f = flat(
        """
....l....
R...l...r
RR.lgg.rr
Rrlllggrq
rrlklkgqq
rrllgggqq
.rrlggdq.
.rrgkdqq.
..rrgdq..
..rrgqq..
...rqq...""",
        "R:ff5068 r:c82440 q:7a1024 l:d0d8dc g:94989c d:5c6064 k:100810",
        ("5a0c1c",),
    )
    b = flat(
        """
....d....
r..dd...r
rq.dd..qr
rqqkkkqqr
qqkkkkkqq
qqkkkkkqq
.qkkkkkq.
.qqkkkqq.
..qkkkq..
..qqkqq..
...qqq...""",
        "r:9a1c34 q:6a1020 d:54585c k:2a1418",
        ("3a0812",),
    )
    return {"front": f, "back": b}


@art(3697)
def chimes():
    """a bar held in the middle, level across the holder; three rods hang from it, straight down, which on the
    screen is to the lower right"""

    def rack(light, mid, red, deep, tip, eye):
        px = {}
        for x in (-5, 0, 5):
            y = -x // 2
            for i in range(1, 9):
                px[(x + i, y + i)], px[(x + i + 1, y + i)] = (
                    (light, mid) if i < 3 else (tip, red) if i == 8 else (red, deep)
                )
        for x in range(-7, 8):
            px[(x, -x // 2 - 1)] = light
            px[(x, -x // 2)] = mid
        return stamp(px, -2, -3, ".BB\nBeb\nBbb", f"B:{light} b:{mid} e:{eye}")

    return {
        "front": rack("ecd4a8", "a47c54", "e02418", "8c0c08", "ff8068", "5a3820"),
        "back": rack("b4946c", "78583c", "a81810", "600804", "c85040", "3c2414"),
        "move": {
            (3, False): (-2, -4),
            (2, False): (-4, -2),
            (1, False): (-5, -1),
            (0, False): (-1, -5),
            (2, True): (-3, -1),
        },
    }


@art(3704)
def brain():
    f = stamp(
        {},
        -6,
        -7,
        """
....wwww....
..wwccccaw..
.wwcppPPcaw.
.wcpPPPqPca.
wcppPPqqPPca
wcpPPqqPPPca
wcPPPqPPqqca
wcPPPqPqqPca
.wcqPPqqPca.
.wccqqqqaaw.
..aacccaww..
....aaaa....""",
        "w:e4f8fc c:88bccc a:4488a0 p:f4b8e0 P:cc80b0 q:7c3c70",
    )
    return {"front": f, "back": f}


def leaning(rows, colours, middle):
    """what stands upright leans to the upper left on the screen: an upright drawing laid on the diagonal, its letter
    (column, row) middle at (0, 0). Every second letter becomes a pixel, so a line must be two letters thick to stay
    whole"""
    key = dict(c.split(":") for c in colours.split())
    out = {}
    for j, row in enumerate(rows.strip("\n").split("\n")):
        for i, ch in enumerate(row):
            u, v = j - middle[1], i - middle[0]
            if ch in key and (u + v) % 2 == 0:
                out[((u + v) // 2, (u - v) // 2)] = key[ch]
    return out


@art(3708)
def stein():
    f = leaning(
        """
..........gg....
.........gggg...
.......GGGGggd..
.....GGGGGggggdd
.....GGGGggggddd
.....kkkkkkkkkkk
..hhhWWwwwwwttss
.hhhhWWwwwwwttss
hhh..WWwwwwwttss
hh...bbbbbbbnnnn
hh...bbbbbbbnnnn
hhh..WWwwwwwttss
.hhhhWWwwwwwttss
..hhhWWwwwwwttss
.....WWwwwwwttss
.....kkkkkkkkkkk
......kkkkkkkkk.""",
        "g:8c98a4 G:c8d4dc d:4c545e W:f4f0e0 w:dcd6c4 t:a89c84 s:746a58 h:c8c0ac b:4c78a8 n:28486c k:5c5444",
        (9, 9),
    )
    return {"front": f, "back": f, "move": {(2, False): (-1, 0), (3, False): (0, -1)}}


@art(3689, 3690)
def gourd(look):
    """a dried fruit on a stick along any direction from the fist: dark handle, a ring with feathers, the
    ball, lit from the upper left; red with a white zigzag, or plain with two cuts and its stem"""
    red = look == 3689
    tones = ("8c1008", "d82418", "f86850") if red else ("8c5230", "d08c60", "f4c49c")

    def rattle(dx, dy):
        n = (dx * dx + dy * dy) ** 0.5
        dx, dy = dx / n, dy / n
        px = {}
        for x in R:
            for y in R:
                u, v = x * dx + y * dy, x * dy - y * dx
                d = ((u - 9.9) ** 2 + v * v) ** 0.5
                if -3.4 < u < 6.4 and abs(v) < 1.05:
                    px[(x, y)] = "7a4e2c" if x - y < 0 or u < -2 else "40240f"
                if d < 4.25:
                    light = -(x - 9.9 * dx + y - 9.9 * dy) / 4.25
                    t = tones[0 if light < -0.72 else 2 if light > 0.55 else 1]
                    if red and abs(u - 10.4 + v * v * 0.12) < 0.6:
                        t = "fff0dc" if light > -0.5 else "d0a890"
                    if not red and abs(abs(v) - 1.7) < 0.5 and abs(u - 9.6) < 1.7:
                        t = "74401f"
                    px[(x, y)] = t
                if not red and 13.6 < u < 15.2 and abs(v) < 0.8:
                    px[(x, y)] = "5a3418"
                if 4.6 < u < 6 and abs(v) < 2.2:
                    px[(x, y)] = ("f0d878" if red else "e8e0c8") if abs(v) > 1.1 else "241208"
        return px

    return {
        "front": rattle(-1, -0.15),
        "back": rattle(0.35, -1),
        "saddle": rattle(1, -0.35),
        "fist": True,
        "move": {(0, True): (-2, 1)},
    }


@art(4386)
def warding():
    plane = {
        q: ab
        for q, ab in closed_plane(9, 11).items()
        if (ab[0] < 2.6 and 0.4 + ab[0] * 0.4 < ab[1] < 8.6 + ab[0] * 0.6)
        or (ab[0] >= 2.6 and 1.2 + (ab[0] - 5) ** 2 * 0.17 < ab[1] < 10.9 - (ab[0] - 4.6) ** 2 * 0.2)
    }

    def edge(q):
        return any((q[0] + i, q[1] + j) not in plane for i, j in ((1, 0), (0, 1), (-1, 0), (0, -1)))

    def paint(q, a, b, page, dark, rim, red):
        return (page if a > 0.9 else dark) if a < 2.6 and b < 6 else rim if edge(q) else red

    f = {q: paint(q, *ab, "f4d4a8", "c89870", "f0cc20", "c02c14") for q, ab in plane.items()}
    f = painted(f, lambda a, b: "34c82c" if 2.6 <= a < 3.6 and 2.6 <= b < 6.4 else None, plane)
    f = painted(
        f,
        strokes([[(4.6, 3.6), (7, 3.6)], [(4.6, 5.6), (7.2, 5.6)], [(3.2, 7.6), (6.6, 7.6)]], "f0cc20", 0.45),
        plane,
    )
    leaves = pages("5a1c0c 7a2410 e0b820 e0b820 f0cc20", left=4, right=5)
    leaves = {q: c for q, c in leaves.items() if q in thick(closed_plane(9, 12), ("",)) or c != "e0b820"}
    return {"front": handle(f, "b06820", "5a2c0c"), "back": leaves}


@art(4389)
def spellscroll():
    f = flat(
        """
PPPPPPPPP
rpppppppr
.wrrwrrw.
.wwwwwww.
.wrwrrrw.
.wwwwwww.
.wrrrwrw.
.wwwwwww.
PPPPPPPPP
rpppppppr""",
        "P:f8e0b8 p:c89068 r:b02818 w:dcb088",
        ("8a4428",),
    )
    b = flat(
        """
PPPPPPPPP
rpppppppr
.wwwwwww.
.wwwwwww.
.wwwwwww.
.wwwwwww.
.wwwwwww.
.wwwwwww.
PPPPPPPPP
rpppppppr""",
        "P:d0b48c p:a07048 r:7a1c10 w:a87c5c",
        ("5a2c18",),
    )
    return {"front": handle(f, "c8c8c8", "7a2c10"), "back": b}
