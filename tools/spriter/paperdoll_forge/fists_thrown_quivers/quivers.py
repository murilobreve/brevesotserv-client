"""Quivers, worn along the spine as the official Hunter, Ranger and Armoured Archer wear theirs. A quiver is drawn
upright, 11 letters wide: its axis lies on the diagonal of the screen, see drawn.leaning. '|' in the margin marks the rim.
"""

from paperdoll_forge.fists_thrown_quivers.drawn import Grid, leaning, palette

QUIVERS = dict()


def add(looks, drawing, mouth):
    """from behind the whole quiver is seen, leaning along the spine; from the front only the arrows, the mouth and what
    is under it look over the shoulder: 'mouth' is that part, upright on the screen as the officials' (683, 684), its
    first row the rim"""
    lines = lambda text: text.strip("\n").split("\n")
    arrows, cup = lines(ARROWS), [".." + row for row in lines(mouth)]
    rows, rim = arrows + cup + cup[-1:] * 2, len(arrows)
    front = {(x - 6, y - rim - 2): ch for y, row in enumerate(rows) for x, ch in enumerate(row) if ch != "."}
    for look, pal in looks.items():
        QUIVERS[look] = dict(pal=palette(pal), back=leaning(drawing), front=Grid(front))


# three arrows of three heights, so that they are not the fingers of a hand: two pixels of feather, a thin shaft, and at the
# foot of each its shade in the black mouth. The tall one stands on the right, clear of horns and wings. The grid is two
# letters wider on the left than the mouth
ARROWS = """
........Ff.
........Ff.
...Ff...Ff.
...Ff...Ff.
...Ff.FfAa.
...Aa.FfA..
....A.FfA..
....A.A.A..
..##a#a#a##
"""
FEATHERS = """
....FF.....
FF..FF..FF.
FF..FF..FF.
ff..ff..ff.
Ff..Ff..Ff.
AA..AA..AA.
Aa..Aa..Aa.
.#########.
"""
# ------------------------------------------------------------------ the plain leather ones: a wider cup, two straps
add(
    {
        3712: "F e8dcc0 f a83020 A 9c6c3c a 5c3a20 R c89470 r 7c4c34 L b07c5c M 7c4a34 D 4c2618 B 38180e b 200c06",
        3713: "F e0ecf4 f 3c7cb0 A 9c6c3c a 5c3a20 R 84c0e8 r 1e5478 L 5c9ccc M 28648c D 143e5c B 5c3020 b 341810",
        3714: "F ecdccc f b83028 A 9c6c3c a 5c3a20 R ec8080 r 7c1c20 L c84c50 M 8c1c22 D 560c12 B 4c281c b 2c140e",
    },
    FEATHERS + """
.RRRRRRRrr.|
.LLMMMMMDD.
.LLMMMMMDD.
.LLLMMMDDD.
.LLLMMMDDD.
.BBBBBBbbb.
..BBBBBbb..
..LLMMMDD..
..LLMMMDD..
..LLLMMDD..
..LLMMMDD..
..BBBBbbb..
..BBBBbbb..
..LLMMMDD..
...LMMDD...
....MDD....
""",
    """
RRRRRRRrr
LLLMMMMDD
LLMMMMMDD
LMMMMMMDD
BBBBBBbbb
""",
)
# -------- bark with a mask on it, a green scarf round the mouth
add(
    {
        3711: "F e4d8ac f 5c8820 A 9c6c3c a 5c3a20 S 80b028 s 507818 k 2c4808 R b08060 L a87048 M 744828 D 402414 E f0a870 e c87848 H 180c04 Y f0b040"
    },
    FEATHERS + """
.RRRRRRRRR.|
.SSSSssskk.
.SSSSsskkkS
..SSSsskkSs
..EEEEEeeSs
..EHEEHeess
..EEEEEee.k
..EHHHHee.k
..MEEEeeD..
..LLMMMDD..
..LLYMMDD..
..LMMYMDD..
..LLMMYDD..
..LLMMMDD..
...LMMDD...
....MDD....
""",
    """
RRRRRRRRR
SSSSSsskk
SSSSssskk
EEEEEEeeS
EHEEHeeSs
""",
)
# -------- a horn: a wide tan mouth, a dark body that narrows, one pale scratch, a tan tip
add(
    {3719: "F e8dcc0 f a87038 A 9c6c3c a 5c3a20 T c8a07c t 8c6844 u 5c4028 L 78726a M 524c46 D 302c28 W ece4d8"},
    FEATHERS + """
.TTTttttuu.|
.TTttttuuu.
.TTttttuuu.
.TTTtttuuu.
.uuuuuuuuu.
.LLMMMMDDD.
.LLLMMMMDD.
..LMWWMDD..
..LMWWMDD..
..LMWWMDD..
..LLMMMDD..
...LMMDD...
...LMMDD...
...LMMD....
...TTtt....
....Tt.....
""",
    """
TTTTttttu
TTttttuuu
TTTtttuuu
uuuuuuuuu
LLMMMMDDD
""",
)
# -------- a flower of teal leaves with a pink heart, a slate tube below
add(
    {
        3716: "F d4ece8 f 2c8c88 A 8c6cac a 48305c T 5cd0c4 t 2c948c u 14504c P ffb0c0 p c06080 L 7c9094 M 48585c D 283438 V 7c5c9c"
    },
    FEATHERS + """
TT.TTTt.uu.|
TTTTTttuuu.
.TTTtttuu..
.TTtPPtuu..
..TtPptu...
..TTtttu...
..VVVVVVV..
.TTTttttuu.
..LLMMMDD..
..LLMMMDD..
..LLMMMDD..
..LLLMMDD..
..LLMMMDD..
..TTtttuu..
..TTtttuu..
....ttu....
""",
    """
TT.TTt.uu
TTTTTttuu
.TTtPPtuu
.TtPPptu.
..TTttu..
""",
)
# ------------------------------------------------------------------ a dark pot held by pale snakes, blue feathers
add(
    {
        3720: "F d0d8f4 f 505ca0 A 9c6c5c a 54342c S d8f0b8 s 8cbc8c k 4c6c54 L 4c5048 M 343830 D 20241c G 90e080 V 846c84"
    },
    FEATHERS + """
SSSSSSsssss|
SSsssssskkk
.kkkkkkkkk.
.sLLMMMMDk.
.SsMGMGMsk.
.SSMMGMMss.
.SsMGMGMsk.
.sLLMMMMDk.
.VsMMMMDkk.
.SSSsssskk.
.SSsssssk..
..kSSsskV..
...VSskV...
....SsV....
.....k.....
""",
    """
SSSSSSsss
SSsssskkk
kkkkkkkkk
SLMMMMMDs
SSMMMMMss
""",
)
# -------- red and white candy, a chocolate cup with icing and sprinkles, a green ring
add(
    {
        3723: "F ece4d4 f c02828 A 9c6c3c a 5c3a20 W ffffff w dcd0c8 C a86040 c 743820 k 48200c G 70c840 g 306818 R e02028 r 900810 q e8c8dc P e040d0 T 30b0b8 Y ffd030"
    },
    FEATHERS + """
.WWWWWwwww.|
.WTTWPPwYY.
.WTTWPPwYY.
.CCWWccwkk.
.CCCccckkk.
.GGGGGgggg.
..GGGGggg..
..WWWRRrr..
..WWRRRrr..
..RRRRrqq..
..RRRWWqq..
..WWWWqrr..
..WWWRRrr..
..RRRRrrr..
...RRrqq...
....Wqq....
""",
    """
WWWWWwwww
WTTWPPwYY
WTTWPPwYY
CCWWCcwkk
GGGGGgggg
""",
)
