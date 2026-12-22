"""Crossbows drawn by hand, after the one CipSoft's Arbalester carries: seen from above, level, a stock of three
pixels, thin limbs and a drawn string that close a lozenge with dark holes. A drawing is the right half of the crossbow
aimed south: every word is a row, its first letter lies on the axis; the rows are the butt under the arm, the hand
(hidden by the fist), the string, the limbs, the nose. The left half is its mirror, a little lighter. East is south with
x and y swapped, north is south upside down; both leave out one column of the limbs, for there the frame is near, and
south has it twice. West is north with x and y swapped, drawn under the body: nose, limbs and string stand out before the
head, the stock ends behind it, as the Arbalester's does (1449).
"""

import numpy as np

import paperdoll_wardrobe_kit as kit
from paperdoll_forge import hands

SIZE = 81  # the canvas; its middle is the hand
TOP = -3  # how far the first row lies from the hand
SPARE = 4  # the column that is left out or doubled
# how far the axis lies from the hand (x, y), by (way, mounted): the fist closes on the near side of the stock
ASIDE = {(2, 0): (0, 0), (1, 0): (0, -3), (0, 0): (-3, 0), (2, 1): (0, 0), (1, 1): (0, -2), (0, 1): (1, 0)}
# going west the hand is behind the head: where the picture's middle goes, on foot and mounted; it moves with the head
WEST = {False: (33, 35), True: (25, 25)}
# how far the fist lies from the hand
FIST_OFF = {(1, 0): (0, -1), (0, 0): (-1, 0)}


SIMPLE = "bw wd wd wd wd wd sss Ww.ss Ww...ss Ww.....w Ww...wWw wd.wWWw wdWWw dWw wd d"
ARBALEST = "SG GS wd wd wd wd sss Ww.ss Ww...ss Ww.....S Ww.....G Ww.....G Ww....SG WwSSSG dGG d"
MODIFIED = "bw wd wd wd wd wd sss gw.ss gw...ss gw.....W gw....Ww gw..WWw gWWWWb gw..b gw.b gbb"
CHAIN = "cR Rc cR cR cc cc RRR GgD GgDss GgD..ss OOO....S mnm...SG mnm.SSG nmnSG mnm mm"
ROYAL = "oR RR rR rR rR rR sss kg.ss kg...ss kg.....Y kg....YG kg...YG kg.YYG kgYG .gY ..Y"
DEVILEYE = "ab ba ab ab ab ea sss Lk.ss Lk...ss Lk.....L Lk....LG Lk...LG Lk.LLG ekGG Lk .L"
IRON = "LG LG kG kG kG kG sss kG.ss LG...ss kG.....L LG....LG kG..LLG LG.LGG kGLG GL .L"
ORNATE = "gG yg Tt Tt Tt Tt sss Tt.ss Tt...ss Tt....yY Tt....By Tt...SS Tt.SSS TtgS Tgyy g.y"
THORN = "oM Mo mo mo mo mo sss mo.ss mo...sso mo....rr mo...Mr mo.MMMrr moMMmr moMm.r mo oo"
CRYSTAL = "Tt tT gt gt wg wg sss wg.ss Wg...ss wg.....p Wg....tr wg..TtT WgtTt wGt Gg G"
UMBRAL = "kK kL kK kL kK kL sss kK.ss LK...ss kK.....h LK....hh kK..hhi oOOhi OkO oOO Oo"
RIFT = "tT Tt tu tu tu tu sss tu.ss tu...ss tu.....T tu...TRT tu.TYTt tTTRt Ttt .P .pp"
FAMILY = "Xa WX dW dW dW dW sss dW.ss dW...ssA dW....AA dW...WWA dW.WWww ggWww cgdA cg.A gg"
DESTRUCTION = "fF Ff Bn Bn Bn Bn sss Bn.ss Bn...sso nv....oo nv...VVo nv.VVvv bbVvv rbvo rb.o bb"
COBRA = "Kk kK kK kK kK kK sss kK.ss Kk...ss kK....oG Kk....Oo kK..OOo KkOOo kKO Kk G"
SOUL = "cK Kk kL kL KL kL sss kL.ss KL...ss kL.....c KL...kLk kL.kLLk KL.LLk kLLk KL.L L..c"
NAGA = "dD Dd dD dD dD dD sss dD.ss dD...ssG dD....TT dD...Ttt MD.TTt MmTtt MMm mMm mG"
SANGUINE = "gb Gg nb nb nb nb rrr nb.rr nb...rr nb.....G nb..G.Gg nb.G.Gg nbbgGg nbGg rR r"
AMBER = "w.W wW wW wW ww aw sss Aw.ss aw...ss Aw.....A aw...aAw Aw.aAWw awAWw AAW aA A"
BONE = "Bd bb Bd bb bb Bb sss Bd.ss bb...ss Bd.....b bb....Bb Bd..bBb bbbBb BBb BeB BB"
FINNED = "Bd bb Bd bbxXXX BbxXx BB sss Bd.ss bb...ss Bd.....b bb....Bb Bd..bBb bbbBb BBb BeB BB"
TRIPLE = "nN Nn dg dg dg dg yyy dg.yy dG...yy dg....GY dG..GGGg dgGGGg GGGgd GggG Gg.Y Y"
UMBER = "k=463e3c K=6e6260 L=d2c4aa o=c87820 O=ffb048 s=8a6450 "
BONES = "B=c8c0c0 b=8a7478 d=5a3c40 e=ff8010 s=f07818 "
SANG = "n=3c5260 r=e62038 R=8c1028 "
WOOD = "w=7c4628 W=b47850 d=4c2414 s=7e7e80 "
CROSSBOWS = {
    "crossbow": (SIMPLE, "w=7a4816 W=a6682a d=54300e s=e8ac54 b=c48c46"),
    "arbalest": (ARBALEST, "S=9aa4cc G=5e6a92 w=7a4a32 W=b07c68 d=4c2c1e s=b87458"),
    "modified crossbow": (MODIFIED, "w=6e420e W=b0742a b=d29c46 d=4a2c08 g=8a8a80 s=f0b050"),
    "chain bolter": (
        CHAIN,
        "c=7a3828 R=c02c1c G=8c8e8c g=6a6c6a D=4c4e4e O=d84c10 m=6e4414 n=a87432 S=c4c8d4 s=9c6448",
    ),
    "royal crossbow": (ROYAL, "r=6a0404 R=941408 o=e08020 k=484848 g=a87818 Y=dcae2c G=b07818 s=c08464"),
    "devileye": (DEVILEYE, "a=ac6e20 b=6c3e16 k=505052 L=c0c0c0 G=7e7e80 e=e01818 s=94604a"),
    "ironworker": (IRON, "k=505054 G=808286 L=ccced0 s=94604a"),
    "ornate crossbow": (ORNATE, "g=a87c10 G=8c9094 y=ecbc44 Y=ffeca0 T=3e9a80 t=1e5c50 B=84b8dc S=b4b8bc s=a06c50"),
    "thorn spitter": (THORN, "m=5a2028 M=8c3640 r=d4322c o=f0a010 s=e08c38"),
    "crystal crossbow": (CRYSTAL, "w=5c3a10 W=8a5a1c g=c8900c G=ffd860 t=109a6a T=74f0c4 p=ffa0a4 r=d81420 s=c89470"),
    "crude umbral crossbow": (UMBRAL, UMBER + "h=a09490 i=78706c"),
    "umbral crossbow": (UMBRAL, UMBER + "h=a09490 i=f09c34"),
    "umbral master crossbow": (UMBRAL, UMBER + "h=f0a03c i=b06c20"),
    "rift crossbow": (RIFT, "t=34585a u=4a7272 T=84a8a2 R=e83430 Y=e8cc48 p=c0d0e2 P=8094b0 s=a49cd0"),
    "crossbow of destruction": (
        DESTRUCTION,
        "f=ffe4b0 F=e08838 B=a0d0ff n=4468a8 v=5a4864 V=8c7a96 o=ffa838 b=78a8e0 r=f00808 s=f0a840",
    ),
    "cobra crossbow": (COBRA, "k=4c4c48 K=747470 o=708418 O=ccc884 G=b0f818 s=8c5c3a"),
    "soulpiercer": (SOUL, "k=44445a K=68687e L=a6a6c0 c=e2d0b4 s=a4824c"),
    "naga crossbow": (NAGA, "d=48483a D=70694e t=4a7838 T=90b078 m=70a070 M=a4dc90 G=c0ff50 s=b89c64"),
    "sanguine crossbow": (SANGUINE, SANG + "g=7c6c5c G=b0b07c b=5a3040"),
    "grand sanguine crossbow": (SANGUINE, SANG + "g=d08c3c G=ffe078 b=8c4028"),
    "amber crossbow": (AMBER, "w=5c4e1e W=948038 a=f06008 A=ffa818 s=c89850"),
    "inferniarch arbalest": (BONE, BONES),
    "rending inferniarch arbalest": (FINNED, BONES + "x=70b4a8 X=c8f4ec"),
    "draining inferniarch arbalest": (FINNED, BONES + "x=c01428 X=ff5060"),
    "siphoning inferniarch arbalest": (FINNED, BONES + "x=b00c80 X=ff58c8"),
    "triple bolt crossbow": (TRIPLE, "n=324048 N=56686e d=36480e g=589018 G=a4dc34 y=f0e010 Y=fff050"),
}
# mayhem, remedy and carving are one crossbow: the common one has silver thorns, plain and valuable ones the
# colour of their gem, the ornate one is all of that colour
GEMS = {
    "mayhem": ("18d0d0", "0a8c90 88d8d4", "0c5660 1e8494 5cc4d8 083840 20d8ff"),
    "remedy": ("f00808", "c01818 d88080", "7c1c14 b83c28 f08468 4c0c0a ff5030"),
    "carving": ("9c18f0", "8418c8 b088d0", "640c74 9426b0 d468f0 3c0648 e830ff"),
}
for _name, (_gem, _tones, _ornate) in GEMS.items():
    _strong, _pale = _tones.split()
    _w, _l, _h, _d, _x = _ornate.split()
    _ring = f"g=9ca0a0 c={_gem} "
    CROSSBOWS[f"crossbow of {_name}"] = FAMILY, WOOD + _ring + "a=8c8c8e A=e8e8e8 X=a47050"
    CROSSBOWS[f"plain {_name} crossbow"] = FAMILY, WOOD + _ring + f"a={_strong} A={_gem} X={_strong}"
    CROSSBOWS[f"valuable {_name} crossbow"] = FAMILY, WOOD + _ring + f"a={_strong} A={_pale} X={_pale}"
    CROSSBOWS[f"ornate {_name} crossbow"] = (
        FAMILY,
        f"w={_w} W={_l} d={_d} s={_l} a={_l} A={_h} X={_x} g={_h} c={_gem}",
    )


# going south these three hung under the fist like an anchor: a shorter picture of their own, ends bent back to the hand,
# the string straight over the stock
SHORT = {
    "royal crossbow": "oR RR rR rR rR rR kg...Y sssssGY kg....Y kg...YG kg..YG kgYYG kgG oY",
    "naga crossbow": "dD Dd dD dD dD dD dD...G sssssTT dD....T dD...Tt MD.TTt MmTtt MMm mG",
    "inferniarch arbalest": "Bd bb Bd bb bb Bb Bd...b sssssBb Bd....B bb...Bb Bd.bBb BbBb BeB BB",
}


def aimed_south(name, narrow):
    """the whole crossbow; narrow: without the spare column, for the other ways"""
    rows, colours = CROSSBOWS[name]
    own = not narrow and name in SHORT
    rows = SHORT[name] if own else rows
    colours = {p[0]: kit.rgb(p[2:]) for p in colours.split()}
    middle = SIZE // 2
    out = np.zeros((SIZE, SIZE, 4), np.uint8)
    for j, row in enumerate(rows.split()):
        if not narrow and j == 0:
            continue  # going south the butt ends below the chin
        if len(row) > SPARE and not own:
            row = row[:SPARE] + (row[SPARE + 1 :] if narrow else row[SPARE] + row[SPARE:])
        shade = 0.72 if not narrow and j == 1 else 1
        for i, ch in enumerate(row):
            if ch == ".":
                continue
            for side, light in ((1, 0.86), (-1, 1.1)) if i else ((0, 1),):
                colour = np.clip(np.array(colours[ch]) * shade * light, 0, 255)
                out[middle + TOP + j, middle + side * i] = (*colour, 255)
    return kit.outlined(out)


def picture(name, way, mounted):
    """the crossbow in one way, on a canvas whose middle is the hand"""
    a, middle = aimed_south(name, narrow=way != 2), SIZE // 2
    if way == 3:  # the butt and its fins are behind the head; they would peep out over a low one as crumbs
        a = a[::-1].transpose(1, 0, 2).copy()
        a[:, middle + 1 :] = a[: middle - 2, middle - 2 :] = a[middle + 3 :, middle - 2 :] = 0
        return a
    a = a.transpose(1, 0, 2) if way == 1 else a[::-1] if way == 0 else a
    return np.roll(a, ASIDE[way, int(mounted)], (1, 0))


def frames(name):
    out, pictures = {}, {(w, m): picture(name, w, m) for w in range(4) for m in (False, True)}
    for pose in kit.POSES:
        way, moving, phase, mounted = pose
        if way == 3:
            head = (hands.SWAY if mounted else hands.TRUNK_STEPS)[3][phase] if moving else (0, 0)
            out[pose] = hands.paste(pictures[way, mounted], np.array(WEST[mounted]) + head)
            continue
        at = hands.right_hand(pose)
        on = kit.body(pose)[..., 3] > 0
        fist_at = at + FIST_OFF.get((way, int(mounted)), (0, 0))
        out[pose] = hands.fist(hands.paste(pictures[way, mounted], at), fist_at, way, on, hands.LIT_FIST)
        out[pose] = hands.closed(out[pose])
    return out
