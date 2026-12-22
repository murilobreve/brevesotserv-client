"""The hand-drawn wands, rods and staves, by look (the letters are explained in rods.py).

The mayhem, remedy and carving wands and rods are not here: all 24 are one drawing in wands_b.txt, read by wandart.py.
"""

STEEL = "2e2e34 50505a 7c7c86 aeaeb8 ececf2"
BONE = "4a4036 857a6a bdb4a2 e2dccc fffdf4"
GOLD = "4c2d07 8a5a10 c98a18 f2b83b fff0a0"
OAK = "2e1a0a 5a3816 80561f a87a3c d0a86a"
FERUMBRAS = "7a4408 b86c10 e09828 ffd052 fff4c0"
GEMS = "063c06 068c06 10d010 80ff70 e0ffe0"
GRIP = "5a0404 8a0808 b42020 d84840 f09888"
KNOTS = "4a4a4a 747470 9c9c98 c8c8c8 f4f4f4"
ART = {}

ART[3785] = dict(  # terra rod
    ramps=["0a3a0a 0c6410 12941a 3fd02a d8ffc0", "1c3a10 34601e 54863a 84aa58 b8d684"],
    shaft="cb*2 dc cb*2 dc cb*2",
    foot="4332 cb",
    U="""
..344... =
.35543.. =
.355432. =
.344332. =
..3322.. =
...32...
.4.43.3. ~
.4343332 ~
..33222. ~
...^
""",
)
ART[3786] = dict(  # snakebite rod
    ramps=[
        "3a2204 6a4008 8c5a14 b07a28 d8a850",
        "0c2406 1c5016 389030 70bc50 c4f0a0",
        "7a5c00 b39a00 dcc824 ffff60 fffbc0",
        "700808 a01010 d81c20 ff4040 ff9090",
    ],
    foot="43 43 32 32",
    U="""
...zyx..
..eedd..
.eddccc.
eddk.cc.
dtkkkdc.
.s.43dck
...43cc.
.kkdcck.
.edcck..
edcck...
dck32...
ddckk...
.eddcck.
..kedcck
...kkdcc
...43dc.
...4dcck
...43kk.
...43...
...^
""",
)
ART[3787] = dict(  # hailstorm rod
    ramps=["06306c 1068b4 2aa4e4 86dcfa f0fdff"],
    shaft="32*3 4432 32 32",
    foot="4332 4332 32",
    U="""
....5..... =
...554..5. =
.5.554.554 =
554k43k543 =
5543k35543 =
.5543k5432 =
.k443k432. =
..k433322. =
...33222.. =
....322...
....^
""",
)
ART[3788] = dict(  # necrotic rod
    ramps=[
        "3a3a3a 6c6c6c a4a4a4 d8d8d8 fbfbfb",
        "3b1e1e 684646 8c6262 b09a9a dccccc",
        "",
        "600000 a00000 f01010 ff5040 ff9080",
    ],
    shaft="dc*2 cb 5443 cb dc dc cb",
    foot="4332 cb cb",
    E="""
..4554dcb..
.455543ddc.
.5ss4ss.dcb
.4sr3sr..dc
.344k43..dc
..3434...cb
..k4k3...cb
.........cb
........^
""",
    N="""
...4554dcb.
..455543ddc
..5ss4ss.dc
..4sr3sr.dc
..344k43.dc
...3434..cb
...k4k3..cb
.........cb
.........^
""",
)
ART[3789] = dict(  # moonlight rod
    ramps=["5c9ca6 8ccad4 b8e4ea daf4f6 ffffff", "2b3f42 4a7a7c 6aa6aa 98d2d4 dcf8f8"],
    shaft="cb*2 dc cb ddcb cb dc",
    foot="4332 cb cb",
    U="""
..4555.. =
.455554. =
45555544 =
45555543 =
34555433 =
.334332. =
eddddccb =
..dccb..
...^
""",
)
ART[3790] = dict(  # wand of inferno
    ramps=[
        "b02400 dc4c0c f08416 fcb824 fff48c",
        "6e2410 94381a b4581c d88428 f0b050",
        "6a6a6c 98989a c0c0c2 e2e2e4 ffffff",
        "7a0808 b01010 e02018 ff5838 ffb0a0",
    ],
    shaft="cb cb dc cb",
    foot="srrq sr",
    U="""
......4..
..4...43.
..43.344.
.344.3553
.2345543.
.34455443
.23454432
..345433.
..234322.
...3433..
s..243..r
.d.zyx.c.
.cdzyyxb.
...yxw...
....^
""",
)
ART[3791] = dict(  # wand of decay
    ramps=[
        "1e1840 342c66 4c4288 7468a8 c090cc",
        "1a3038 28464e 3c5e68 5a7e88 88a8b0",
        "",
        "5a0a0a 8a0e10 b41a1c e03838 ff8070",
    ],
    shaft="sr rq sr sr dc",
    foot="sr rq",
    U="""
..34454..
.34445544
234333344
233....34
.32.....4
.32.....5
.32......
.cb......
.dc......
..^
""",
)
ART[3792] = dict(  # wand of cosmic energy
    ramps=[
        "5a6210 848e10 a8b414 d0da38 ffffd0",
        "4a3a10 8a6414 c99a20 ffe23a fffbb0",
        "301c66 4a2a94 6a48b8 9478d8 c4b0f0",
        "5a0505 8c0a0a b42020 d85040 f09080",
    ],
    shaft="sr sr cb cb dc",
    foot="yx yx xw",
    U="""
...444.. =
..45543. =
..45443. =
d.44433.d =
d.33332.c =
cd.322.dc
.cd.dc.cb
..cdccb..
...ddcb..
....cb...
....^
""",
)
ART[3793] = dict(  # wand of vortex
    ramps=[
        "061a78 0a38c0 1070f0 20b8f8 a0f4ff",
        "34343a 585860 80808a b0b0b8 e8e8f0",
        "700070 a000a0 d81cc0 ff60e0 ffc0f8",
        "8a6a40 b89060 e0b480 fcd8a8 fff0d8",
    ],
    shaft="dc dc dc 5rqb dc dc",
    foot="4332 cb cb",
    U="""
5555444 =
5444333 =
5443332 =
4433322 =
4333221 =
4332211 =
3322111 =
...32..
5.4yx3.4
.43zy32.
...yx...
...^
""",
)
ART[3794] = dict(  # wand of dragonbreath, its head looks ahead
    ramps=[
        "4a0608 780c0e a81814 d42c1c ff7040",
        "5a2408 7e3a0c a0581c c88034 f0b860",
        "",
        "901010 c81818 f83020 ff8030 ffe860",
    ],
    shaft="cb sr dc cb sr cb",
    foot="sr sr",
    E="""
5..........
.43..5.....
..43.43....
..3344444..
.3334tk4443
.233334444.
..2333kkk..
..2233k....
.3.22333443
..3.22222..
....322....
....43.....
....^
""",
    N="""
.........4.
....5..43..
...54.43...
..454443...
4444tk333..
.44443333..
..kkk3332..
....k332...
3443332.2..
.33332.2...
.....32....
.....43....
.....^
""",
)
ART[3819] = dict(
    long=True,  # staff
    ramps=["5a0608 8a0c0e b41618 d83430 f07060", OAK],
    shaft="43*3 54 43 dc*4 ed dc*4 43 54 43*5 32",
    foot="43 43 32 32",
)
ART[3849] = dict(
    long=True,  # enchanted staff
    ramps=["5a0608 8a0c0e b41618 d83430 f07060", OAK, "1c48a8 2c70d0 58a4ee 98d8fa ecfbff"],
    shaft="43*3 54 dc*3",
    foot="43 43 32 32",
    U="""
..43..
..32.x
.y43y.
.xy4x.
..43..
..32..
y.43..
.xyz..
..dyx.
..dc.y
..dc..
..dc..
..^
""",
)
ART[3852] = dict(  # skull staff
    ramps=[BONE, "4a1c08 82471a b06020 d88430 f0b060", "", "a02000 fd3d00 ff8020 ffc040 fff0a0"],
    shaft="cb dc cb dc cb dc",
    foot="4543 43 32",
    U="""
..4554.. =
.455553. =
45555543 =
4rkk5rkk =
4sqk4sqk =
.444k433 =
..45453. =
..kkkk.. 
..4343..
.qcbs...
...cb...
...^
""",
)
ART[3869] = dict(  # arcane staff
    ramps=["14148c 2828c4 4a4af0 8c8cff f0f0ff", "3a2410 6a4a28 8f6a40 b48c5a dcb888"],
    shaft="dc*3 cb dc dcb dc cb dc",
    foot="dc cb cb",
    U="""
..eedd..
.ed..dc.
ed.34.cb
d.3543.c
d.4432.c
dc.32.cb
.dc..cb.
..dccb..
...dc...
...^
""",
)
ART[3871] = dict(  # lich staff
    ramps=[
        "303030 5c5c5c 8c8c8c bcbcbc ececec",
        "03341a 046a34 14963c 58c02c a8f060",
        "3a1c18 5c2c24 8a5a3c b48c50 dcc080",
        "700808 a01010 e02828 ff5050 ffa0a0",
    ],
    shaft="yx yx dc cb yx dcb cb yx",
    foot="4543 43 32",
    U="""
.......54....
.....54.43...
.....54.43.42
.edd.54.43.42
ed.cc54443332
d.s.c.443322.
cd..cb.332...
.....cb......
.....dc......
......^
""",
)
ART[3876] = dict(  # banana staff
    ramps=[
        "2c2824 58544e 8c8a88 bcbcbc f0f0f0",
        "6f5400 a88804 dcb810 fae028 ffffa0",
        "491700 7c2c06 a83c10 dc5a20 ff9858",
        "006000 00a000 00e800 80ff60 d0ffc0",
    ],
    shaft="yx*2 zy yx*3 zy yx",
    foot="yx xw xw",
    U="""
.edd......
..eedc....
...edcb...
...edcb43.
.45edcbr43
.344dcb.43
..3dccb..3
...dcb....
...yx.....
....^
""",
)
ART[3886] = dict(  # brutetamer's staff
    ramps=[
        "3c3c3c 6a6a6a a4a4a4 d8d8d8 ffffff",
        "3c1600 6a2c08 98501a c07430 e8a860",
        "",
        "700808 a01414 d82c24 ff6048 ffb0a0",
    ],
    shaft="cb dc cb sr cb dc cb",
    foot="5.43.5 .5443. .43. 4",
    U="""
.45554.. =
4555543. =
45555443 =
4kk5kk43 =
4kk5kk42 =
.45k443. =
..5454.. =
..4k3k.. =
...cb...
...^
""",
)
ART[3894] = dict(  # diamond sceptre
    ramps=[
        "5858a0 7c7cbc a4a4dc d0d0f8 ffffff",
        "3c3c48 60606e 8a8a9a b4b4c6 e4e4f0",
        "6a4008 a87414 e0ac30 ffe070 fff8c8",
        "",
        "4f3e27 7c6240 a68352 ccaa70 f8d898",
    ],
    shaft="IH JI IH IH dc ed",
    foot="4332 HG HG",
    U="""
.454354. =
45342432 =
43524322 =
.435432. =
..4322.. =
..zyyx..
...dc...
...^
""",
)
ART[3907] = dict(  # queen's sceptre
    ramps=["5c4c0c 94801c d0b020 ffe050 fffbc8", "606060 909090 c0c0c0 e8e8e8 ffffff"],
    shaft="43 ed ed ec ed ed dc",
    foot="4332 32",
    U="""
..5544.. =
.54..43. =
.4....3. =
54....43 =
.4....3. =
.54..43. =
45433332
.334332.
..4332..
...^
""",
)
ART[3921] = dict(  # lunar staff
    ramps=[
        "44445a 6a6a84 9696b2 c8c8e4 f4f4ff",
        "2a1307 5a2e12 7c4622 a4683c cc9868",
        "2c2460 443d75 6a60a8 9a92d0 d0ccf4",
    ],
    shaft="cb dc cb cb dc cb cb",
    foot="zy yx",
    U="""
....55443 =
..55543.. =
.4543.... =
.4543.... =
.4543.... =
.4543.... =
..44432.. =
...443322 =
...zyx...
...yx....
...^
""",
)
ART[3923] = dict(  # amber staff
    ramps=["4a2200 8a4600 c06c08 f09018 ffd850"],
    shaft="32 43 32 43 43 32",
    foot="32 32 21",
    U="""
..55....... =
...54...... =
...4544433. =
....443..32 =
...454....2 =
...543...2. =
...43......
..54.......
..43.......
...^
""",
)
ART[3926] = dict(  # blessed sceptre
    ramps=["7a5208 b88321 dcae3c f4dc8c fffbd8", "", "", "5c0001 980404 cc1810 f04838 ffc0b8"],
    shaft="rq*4 sr 43*2 4332",
    foot="4433 srrq",
    U="""
5......3 =
.544433. =
.4rrqq3. =
.4stqq3. =
.4rqqp3. =
.333332. =
3..43..2 =
...43...
...^
""",
)
ART[3927] = dict(  # dragonbone staff
    ramps=[
        "6a5a40 a08c68 cdc49c ece6cc ffffff",
        "4a2c12 74502a 9c7440 c49c60 e8cc98",
        "",
        "d02c08 ff5a08 ff9c20 ffe05c ffffb0",
    ],
    shaft="cb dc cb cb dc",
    foot="4543 43 32",
    U="""
.......q.. =
.......rq. =
.q....rsq. =
rq4554.sr. =
rs55554.r. =
.s444543.. =
..334543.. =
...4543...
...443....
...43.....
...43.....
...^
""",
)
ART[3938] = dict(  # shadow sceptre
    ramps=["26385c 42587e 6c80aa a0b4d4 dcecfc", "1c4ca4 3070d0 60a4f4 b0dcff ffffff"],
    shaft="43 32 43 32 43 32",
    foot="4332 32",
    U="""
....55... =
..54....4 =
.54.dd..3 =
.43dedc.3 =
.43cdcb32 =
.43.cb.3. =
..43..32. =
...43322..
....43....
....43....
....^
""",
)
ART[3956] = dict(  # underworld rod
    ramps=["302c38 5c5864 8c8692 bab4be ecE8ee", "4a3c4c 6a5a6c 8c7c90 b0a2b4 d8d0dc"],
    shaft="dc cb dc cb dc",
    foot="dc cb cb",
    U="""
..45554.... =
.45555443.. =
4555554433. =
45kkk54.3.3 =
.5kkk543.3. =
.4kk5543.32 =
..55543.3.2 =
..4k4k3.32. =
..5454..2.. =
....dcb.
....cb..
....^
""",
)
ART[3957] = dict(  # northwind rod, a heron's head with an open beak, its beak ahead
    ramps=[
        "024058 0474a0 10a4d0 28dcf4 c8faff",
        "02486c 0c78a8 38a8dc 80d8ff e0f8ff",
        "",
        "600000 d00000 ff2020 ff7070 ffc0c0",
    ],
    shaft="cb dc eddc dc cb",
    foot="4332 cb cb",
    E="""
....3443.....
...455443....
..45544rk43..
55443444433332
.5..3443...22
...344.3332..
.554.33......
..5.cb.......
....dc.......
....^
""",
    N="""
.....3443...
....455443..
..34kr444543
233333444345
22...3443..5
..2333.443..
.......3345.
.......cb.5.
.......dc...
.......^
""",
)
ART[3958] = dict(  # springsprout rod
    ramps=[
        "4b0703 80240e a8401c cc7040 f0a878",
        "10480c 187a14 28ac1c 5cdc30 c8f880",
        "",
        "6a3c3c b86070 e898a0 ffc8d0 ffe8e0",
    ],
    shaft="32 4332 5432 5443",
    foot="4332 43 4332",
    U="""
....edc.... =
...dc.cc.ts =
...dc..ccsr =
...dc...... =
....dc.....
.edd.cbedd.
ed.cdcbdc.c
c...ccbb..b
.....^
""",
)
ART[3959] = dict(  # wand of starstorm
    ramps=[
        "7a6828 a8923e ccb45c f0dc90 fffff0",
        "0a4a4c 147476 24a4a4 50d8d8 b8ffff",
        "",
        "6c2046 9c4270 c8709c ec9cc4 ffffff",
    ],
    shaft="cb*2 dc cb sr sr",
    foot="dc cb cb",
    U="""
..5544.. =
.54..43. =
54.ts.32 =
4.tsrq.2 =
...rq.32 =
.4...32. =
..3332..
..tssr..
..t..r..
..srrq..
...sr...
...^
""",
)
ART[3960] = dict(  # wand of draconia, its head looks ahead
    ramps=[
        "5a0a10 8c1014 c01414 ec2c14 ff9040",
        "1b131c 44303a 6a4850 8c6870 b89098",
        "",
        "",
        "906000 c89000 ffff40 ffffa0 ffffe0",
    ],
    shaft="cb dc cb 3322",
    foot="dc cb cb",
    E="""
...5..5.....
...54.54....
.5..44344...
.4443444455.
..3343Hk4445
5.3333kk4k3.
443223kkkkk.
.33222444443
...22333333.
...332......
..4332......
...332......
...^
""",
    N="""
....5..5....
...54.54....
..44344..5..
.55444433.4.
555kH43333..
.4k4k3333..4
..kkkk322343
344444322233
.3333332222.
......332...
......3322..
......332...
.......^
""",
)
ART[3961] = dict(  # wand of voodoo
    ramps=[
        "7f434d a86c74 d09a98 f0d0cc fff4ee",
        "3c1238 5c2852 7c4874 a4709c d0a8c8",
        "4b0a12 8a0e18 c01c24 e83028 ff7060",
    ],
    shaft="cb cb dc",
    foot="4332 cb",
    U="""
..4543.. =
.455543. =
4zk5zk43 =
44kk4k33 =
y.4443.y =
yz.33.yx =
z.dccb.x
.xdccbx.
y.dyyb.x
..dcyb..
.xdcyb..
..dcy...
...cb...
...^
""",
)
ART[3966] = dict(  # obsidian truncheon
    ramps=["232124 443f46 645f68 8c8890 ccc8d0"],
    shaft="43 43 4332 43 32 4332",
    foot="4543 43 32",
    U="""
..444..
.45443.
454343.
4543433
4434332
4543432
4434332
.443332
.43432.
..4332.
...32..
...^
""",
)
ART[3985] = dict(  # snake god's sceptre
    ramps=[
        "6a4204 a86c08 dca020 ffd24a fff8c8",
        "0c420a 187818 2ea928 70e060 d8ffd0",
        "",
        "64110d 94221d c83a30 e8685c ffb0a0",
    ],
    shaft="43 srrq 43 43 srrq",
    foot="5432 43 srrq",
    U="""
5..54..3 =
44.43.32 =
.4eddc3. =
43deddb3 =
43ddccb2 =
.4dccb3. =
45444332 =
.343332. =
..4332..
...43...
...^
""",
)
ART[3987] = dict(  # wand of dimensions
    ramps=["4c4038 888075 beb09e e0d7cc fffaf0", "4a0c0c 741618 a03030 cc5050 f09080"],
    shaft="cb dc cb cb",
    foot="dc cb cb",
    U="""
....4554.... =
....5k5k.... =
....4544.... =
.eed.43.dcc. =
d..dk43kc..b =
d...ddcb...b =
c....cb....b =
4....dc....4 =
5....cb....3 =
.....dcb...
.....cb....
.....^
""",
)
ART[3991] = dict(  # shimmer rod
    ramps=[
        "4a8890 6cb4ba 9cd0ce c8ece8 fafffe",
        "30406c 40589c 3d8f97 54bbc5 a0e8ec",
        "6d547f 946c98 b98ba9 e6c2d9 fff0fa",
        "a04010 c85818 f07828 ffa060 ffd0b0",
        "2c5c48 4c8468 78bc98 a0dcb8 d0f8e0",
    ],
    shaft="IH IH cb cb",
    foot="IH IH HG",
    U="""
..554..
.55443.
.5r443.
.544r3.
55k443.
.5443r.
z5r433y
zy4433yx
zydccbyx
.yddcbx.
..dcbx..
..dcb...
..cb....
..^
""",
)
ART[3993] = dict(  # shimmer wand
    ramps=[
        "4a8890 6cb4ba 9cd0ce c8ece8 fafffe",
        "30406c 40589c 3d8f97 54bbc5 a0e8ec",
        "6d547f 946c98 b98ba9 e6c2d9 fff0fa",
        "a04010 c85818 f07828 ffa060 ffd0b0",
        "2c5c48 4c8468 78bc98 a0dcb8 d0f8e0",
    ],
    shaft="IHw IHw cbw bbw cbx",
    foot="IHw IH HG",
    U="""
..544...
.55443..
.5r443..
.544r3..
.5k443..
.54433y.
.5r433yx
z54433yx
zydccbyx
zyddcbx.
.yxdccx.
...ccbx.
...cbx..
...^
""",
)
ART[3994] = dict(  # deepling staff
    ramps=[
        "5a3c04 8a5c00 bc8a10 eabc48 fff4c0",
        "4a5866 758797 99a6b1 d2d9df ffffff",
        "3c3018 62512d 8c7644 b09a60 d4c088",
    ],
    shaft="yx yx yx 4332 yx yx yx yx",
    foot="yx yx xw",
    U="""
....54.... =
....43.... =
54..43..53 =
5543dc5432 =
.543dcb432 =
..4ddcb32. =
...3cb2...
....yx....
....^
""",
)
ART[4004] = dict(  # wand of defiance
    ramps=[
        "3a241a 5a3a28 7c583c a08060 c8a684",
        "",
        "663200 a86a08 dc9a18 ffc840 ffe7b1",
        "8c003c c80058 f41478 ff78b4 ffe0f0",
    ],
    shaft="32 43 5432 32 zy",
    foot="zyyx yx",
    U="""
.ts......
.sr......
.43...ts.
.43...sr.
.43...43.
.443..43.
..443443.
...43332.
.z..43..x
.yz.43.xw
.yyzyxxw.
...yyxw..
....yx...
....^
""",
)
ART[4005] = dict(  # wand of everblazing
    ramps=[
        "8c1c00 d45c08 f28a1a fab444 fff4d8",
        "",
        "663200 a86a08 dc9a18 ffc840 ffe7b1",
        "600010 980018 cc3048 f07880 ffc8c8",
    ],
    shaft="yx zy yx",
    foot="zyyx srrq",
    U="""
.........12 =
.......232. =
..2...233.. =
...2.2343.2 =
..2345433.. =
.34554443.. =
3455444332. =
345srq443.. =
344rqp433.. =
.3444433... =
..33332.... =
....yx....
.zy.yx.zx.
..zyyyxx..
..zxsrxx..
....yx....
....^
""",
)
ART[4006] = dict(  # muck rod
    ramps=[
        "0a3a10 0c6c14 18a020 3cd83c b8ffb0",
        "663200 a86a08 dc9a18 ffc840 ffe7b1",
        "341a0d 5c3420 8b5a41 b07c5c d0a488",
    ],
    shaft="yx yx cb yx yx",
    foot="4332 dc dccb",
    U="""
....5.... =
.4..4..4. =
.54.43.43 =
4.4k43k3.3 =
54.443k.32 =
.4433332. =
e.33222.c =
.edd2ccb. =
..dccbb..
...dcb...
....cb...
....^
""",
)
ART[4007] = dict(  # glacial rod
    ramps=[
        "1c5878 3888b0 58a4d2 88c6ec f8feff",
        "663200 a86a08 dc9a18 ffc840 ffe7b1",
        "341a0d 5c3420 8b5a41 b07c5c d0a488",
    ],
    shaft="yx yx dccb 43 43",
    foot="dccb cb",
    U="""
.5....... =
.54...... =
.54..4... =
.54..54.. =
.54..54432 =
.543.543.. =
.5434543.. =
.k54443... =
..k443....
...dcb....
...43.....
...^
""",
)
ART[4054] = dict(  # scorcher
    ramps=[
        "7a1410 a82820 d84430 f87850 ffc8a8",
        "3c4246 60666a 8a9296 b0b8bc e0e8ec",
        "4a2414 6e4332 94604a b88468 dcb090",
    ],
    shaft="yx yx zy yx yx zy",
    foot="yx yx",
    U="""
.445.. =
44543. =
45433. =
34332. =
.232.. =
..dc..
..^
""",
)
ART[4055] = dict(  # chiller
    ramps=[
        "34607c 5890b4 8ec0e0 c4e8f8 ffffff",
        "3c4246 60666a 8a9296 b0b8bc e0e8ec",
        "4a2414 6e4332 94604a b88468 dcb090",
    ],
    shaft="yx dccb yx yx dc",
    foot="dccb yx",
    U="""
..5..
..54.
.554.
.543.
.543.
.543.
.433.
dcccbb
.dcb..
.^
""",
)
ART[4058] = dict(  # ogre scepta
    ramps=[
        "0a6a1a 00a028 20d850 78ffc0 d0ffe8",
        "30242a 4e3a38 6c5048 8c6c5e b08e7c",
        "5a1c10 863525 ac5238 cc7850 e8a880",
        "4a5860 79868b a7b5b3 d0dcd8 f8ffff",
    ],
    shaft="zy zyyx zyyx yxxw",
    foot="zyyx yxxw",
    U="""
.44...44....
.4dc..4dc.44
..dcb.4dc.4d
..4dcb.dcbdc
...4dccdcbc.
....4dccb.sr
....4ddcb.rq
.....dcb.q..
.....cb......
.....^
""",
)
ART[4063] = dict(  # ferumbras' staff
    ramps=[FERUMBRAS, KNOTS, "3a1200 6c3018 945030 b87850 d8a888", GRIP, GEMS],
    shaft="sr sr edcb cb cb edcb yx yx",
    foot="sr rq HG",
    U="""
.5....4. =
.54..43. =
..54543. =
...443.. =
54.543.. =
.54443.. =
...443.4 =
...54432 =
...443..
...43...
...^
""",
)
ART[4064] = dict(  # ferumbras' staff
    ramps=[FERUMBRAS, KNOTS, "3a1200 6c3018 945030 b87850 d8a888", GRIP, GEMS],
    shaft="sr sr edcb dc dccb dc edcbHG yx",
    foot="sr rq HG",
    U=ART[4063]["U"],
)
ART[4065] = dict(  # ferumbras' staff
    ramps=[FERUMBRAS, KNOTS, "3a1200 6c3018 945030 b87850 d8a888", GRIP, GEMS],
    shaft="sr sr e.HG.b .edcb. e.dc.b dc HG.dc.HG IH.dc.IH .edcb. yx",
    foot="sr rq HG",
    U=ART[4063]["U"],
)
ART[4068] = dict(  # dream blossom staff
    ramps=[
        "201a88 2c28bc 4a46e8 7480f4 b8ccfc",
        "4a143f 6a2660 8c3f96 b45cd2 dc9cf4",
        "32241a 5e4632 82644a a88868 d0b490",
    ],
    shaft="zy yx yx",
    foot="yx yx xw",
    U="""
....ed..... =
....ddb.ed. =
ed.c443cdcb =
ddc455432cb =
.dc4554322. =
..c4443322. =
..db33222b. =
.eddc22ccb. =
.ddcadcadcb =
.dc..dcb..b =
.....yx....
....zyx....
...zyx.....
...yx......
...^
""",
)
ART[4069] = dict(  # wand of darkness
    ramps=[
        "34407c 5a68b4 8a98dc b8c4f0 eef4ff",
        "1a1870 2c34a0 4c5cd0 8494ec c8d4ff",
        "2c1460 4c289c 7044c8 9c84e8 d0c8ff",
    ],
    shaft="dc cb",
    foot="4332 cb",
    U="""
..zzy... =
.zyyyx.. =
zyykkxw. =
yyykkxw. =
.yxxxw.. =
..xxw... =
...dc...
...dc...
44.dc.33
.44dc32.
...cb...
...cb...
44.dc.33
.44dc32.
...cb...
...cb...
...^
""",
)
