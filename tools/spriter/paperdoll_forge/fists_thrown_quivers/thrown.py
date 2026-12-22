"""Thrown things and the musician's lyre: one drawing each, a place beside the fist for every way, and the
fingers that lie on it."""

from paperdoll_forge.fists_thrown_quivers.drawn import grid, palette

# where the thing's middle lies, measured from the middle of the fist, and the fingers over it: south, east
# (the right hand is the near one), north
PLACE = {2: (-3, 4), 1: (4, 0), 0: (0, -5)}
FINGERS = {
    2: grid("""
.+a
aab
ab."""),
    1: grid("""
.aa.
+aab
.bb."""),
    0: grid("""
.ab
.ab
.+."""),
}
THROWN = dict()


def add(looks, drawing, place=None):
    for look, pal in looks.items():
        THROWN[look] = dict(pal=palette(pal), at=grid(drawing), place={**PLACE, **(place or {})})


STAR = """
...L...
...L...
..LMD..
LLM+DDd
..DDd..
...D...
...d..."""
add(
    {
        4423: "L e8e8ec M a8a8ac D 80808a d 54545c + 141414",
        4425: "L 50e850 M 34b038 D 249030 d 145c20 + 0c200c",
        4426: "L f83038 M b01820 D 901018 d 5c0810 + 100808",
    },
    STAR,
)
add(
    {4461: "L a0dc90 G 4c9c30 g 28601c B 5c3818 + f0c860"},
    """
LG...GG
LGg.GGg
.gBBBg.
..B+B..
.GBBBg.
LGg.GGg
GG...gg""",
)
add(
    {4462: "O ff9818 o c85808 R e82818 r a01008 + 181010"},
    """
....O....
...OR....
...ORr...
.OORRRrr.
ORRR+RRro
.OrRRrrr.
...Rro...
...Rro...
....o....""",
    {1: (4, -1), 0: (-1, -5)},
)
add(
    {4429: "W fff878 Y ffc830 O f08010 o b84c08 + fff878"},
    """
......Y..
......O..
.YO..YO..
..YYYWYYO
...Y+YO..
.YYOYYO..
O...O.Yo.
...O...o.""",
    {0: (-1, -5)},
)
add(
    {4420: "W e0e0e0 L a8a8a8 + 7c7c7c D 505050 d 303030"},
    """
.LWLD..
LWL+Dd.
LL+DDd.
.DDdd..""",
    {2: (-2, 3), 1: (6, 0), 0: (0, -3)},
)
add(
    {4421: "W ffffff + f4f4fc L dcdcec D a8a8c4 d 787898"},
    """
..WWL..
.WWWLL.
WWW+LDd
WWLLLDd
.LLDDd.
..Ddd..""",
    {2: (-3, 3), 0: (0, -4)},
)
add(
    {4419: "W ffffff + f8f4d0 Y e4dc98 R e02820 r a01414 B 96603a b 5c3218"},
    """
..WWWWY...
.WRrWWWY..
WWWWWRrYB.
WWWW+WWYBb
WRrWWWWYBb
YWWWRrYBBb
.YYWWYBBb.
..YYBBBb..
...bbbb...""",
    {0: (-1, -5), 1: (5, -1)},
)
# the lyre keeps its horns up in every way: turned with the arm nobody knows it; they stand one pixel to the
# left of the foot, for all that stands leans so
add(
    {3974: "W fff0b8 G f0b040 g a86410 S b8b0a0 P d8d8d0 + 000000"},
    """
WG.G...G.Gg.
G..G...G..g.
.GGPPPPPgg..
..G#####g...
..GG#S#S#Gg.
..G##S+S##g.
..GG#S#S#Gg.
...GG###Gg..
....GGggg...""",
    {2: (-6, 4), 1: (6, -3), 0: (-2, -6)},
)
