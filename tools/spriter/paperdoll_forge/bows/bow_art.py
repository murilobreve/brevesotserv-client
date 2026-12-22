"""The bows, by name. Letters of a ramp: L light, M middle, D dark; the others are ornaments. Look at the
icon, then at the drawing."""

from paperdoll_forge.bows.bow import Bow

ART = {}
ARC = "0:7.4 4:7.1 8:5.9 12:3.6 14:1.9 16:0"
RECURVE = "0:6.5 5:6.3 9:4.4 12:1.8 14:.6 16:.8"


def bow(name, path, string, colours, *rows, **more):
    ART[name] = Bow(path, string, colours, rows, **more)


#    0123456789abcdefg
bow(
    "bow",
    ARC,
    "c89468",
    "L=c89a62 M=976a37 D=7a4e22 Y=ffe410 y=c88a08",
    "MYYLLLLLLLLLLLLLL",
    "DyyDDDDDDDDDDDDDD",
    lean=4,
)
bow(
    "elvish bow",
    RECURVE,
    "dfcc9d",
    "L=e8b880 D=8c6018 Y=ffec7d G=e0a010",
    "LYYLLLLLLYYLLLLYY",
    "DGGDDDDDDGGDDDDGG",
    "..GG.....G.......",
    lean=4,
)
bow(
    "warsinger bow",
    ARC,
    "b08058",
    "R=9c1810 D=560806 r=f02818 Y=fdd420 O=c87808",
    "RRRYYYORRRrRRRrRR",
    "DDDOOOODDDDDDDDDr",
    "...O.............",
)
bow(
    "composite hornbow",
    "0:3.6 3:3.6 5:6.4 7:6.4 11:3.6 13.5:1.4 16:2",
    "9a6038",
    "B=8c420e L=b8681e D=552606 r=e01408 d=7a0602 G=7ed048 g=3e8420",
    "rrrrBLLLLGLLLLL..",
    "ddddBBBBBGBBBBBB.",
    "...GBDDDDgDDDDBBB",
    "...GB..........DB",
    "...G..........GG.",
    soft=0.7,
    nock=13,
    drop=(8, 12, 10, 6, 7, 11, 1),
)
bow(
    "yol's bow",
    ARC,
    "8a5434",
    "L=d0ce50 D=767822 E=18c060 e=08703a H=a8e000",
    "EEEEHLLLLLLLLLLLL",
    "eeeeHDDDDDDDDDDDD",
    "....H............",
)
bow(
    "silkweaver bow",
    "0:4.5 4:4.5 5.5:7 7:6.8 16:0",
    "8a5434",
    "L=b0cc10 D=4a640c B=6b850b b=40510e R=ff1408 F=e8e4b8 f=989870",
    ".BBB.............",
    "BBRRB............",
    "BBRRBLLLLLLLLLLLL",
    "BBBBbBBBBBBDDDDDD",
    "bbbbbDDDDD.......",
    "..F.F............",
    "..f.f............",
    top=-2,
    soft=0.5,
)
bow(
    "elethriel's elemental bow",
    "0:6.6 5:6 8:4.4 11:3.4 16:0",
    "20dcec",
    "L=18c4fa M=0a7cc0 D=06407c P=eafcff p=74c4e0",
    "PPPPLLLLLLLLLLLLP",
    "pppMDDDDMMMDDDDMM",
    ".........D.......",
)
bow(
    "shimmer bow",
    "0:5.6 6:4.8 9:3.6 12:2 16:0",
    None,
    "W=d4f2f0 w=97bfbb o=e06a28 T=4a9ea4 B=6880cc b=3a4c88 P=d8a8d0 v=6d547f",
    "WWWWWWWwTBBBBBBBP",
    "WWoWWWWwTBBBBBBbb",
    "WWWWoWWwTBBBBbbb.",
    "wWWWWWwTTbbbbb...",
    ".wwwwwwT.........",
    "...P.............",
    "...v.............",
)
bow(
    "hive bow",
    ARC,
    "a08c5c",
    "L=e4ac50 M=a8701e D=5a3410 t=ffdc80 T=c8902c G=6cb414 H=b8e438 g=2e6008 F=74a458",
    "LLLLLLLLLLLLLLLLL",
    "MMMMMMMMMMMMMMMMF",
    "DDTDDDDDDTDDDT.FF",
    "..t......t...t..F",
    "..t......t.......",
    stamps=[(6, -1, (".HG.", "HGHG", "GHGg", "HGgg", ".gg."), "both")],
)
bow(
    "mycological bow",
    ARC,
    "c89468",
    "L=a4745a D=54301e W=f0e0c4 w=a8947c R=d82c2c r=8d1d1d",
    "LLLLLLLWWLLLLLLRR",
    "DDDDDDDwwDDDDDDRr",
    "...Rr...W........",
    "...R....W........",
    stamps=[(15, -1, (".RR", "RWR", "rRr"), "both")],
)
bow(
    "icicle bow",
    "0:4.6 4:4.6 5:6.8 7:6.6 16:.8",
    "8c96b0",
    "L=8cd0f4 W=eefaff M=3c94c4 s=a8b0b8 d=56687c Y=ecc43c y=9a7410",
    ".YYy.............",
    "sssLWWLLLLLWWLLYW",
    "dddMMMMMMMMMMMMyY",
    "....M............",
    top=-1,
    soft=0.4,
)
_u = "0:6.5 3:6.5 8:5.4 12:3 14:1.4 16:1"
bow(
    "crude umbral bow",
    _u,
    "a07c68",
    "L=9a8676 D=4e4238 G=ffbc4c g=c07820",
    "LLLLGGLLLLLLLLLGG",
    "DDDDggDDDDDDDDDgG",
    "....G....g......G",
    "....G............",
)
bow(
    "umbral bow",
    _u,
    "a07c68",
    "L=9a8676 D=54463a G=f8b040 Y=ffdc8c g=94561c",
    "LLLGYGGGYGGLLGGGY",
    "DDDgggggggGDDgggG",
    "...G...G........G",
    "...G...G.........",
)
bow(
    "umbral master bow",
    _u,
    "a07c68",
    "L=e8dccc D=a08c78 G=f8b040 Y=ffdc8c g=94561c R=e02818 r=8a1410",
    "LLGGYGGGYGGGYGGGY",
    "DDgggggggggggggGG",
    "..G......G......G",
    "..G......G......Y",
    stamps=[(6, -1, (".YG.", "YRRG", "Grrg", ".gg."), "both")],
)
bow(
    "rift bow",
    "0:5.4 3:5.4 8:4.2 16:0",
    "a8a4dc",
    "T=8cb0a8 t=4e7270 D=2a4850 P=c4d4f0 p=7a88b0 R=f03c34 Y=f0e060",
    "..TTTTTT.........",
    "PPPttYRttTTTTTTTT",
    "pppDtRRttttttttt.",
    "..TtDDDDDDDD.....",
    ".TTttDD..........",
    ".TTt.............",
    ".T...............",
    top=-1,
)
# mayhem, remedy, carving: a brown bow with a gem in a silver ring beside the grip; its back is edged with
# steel (common), with the gem's colour (plain),
# with that colour made pale on greyer wood (valuable); the ornate one is all of that colour, with knobs of
# light and white thorns
_f = "0:5.4 4:5.8 6:5.8 9:4.4 12:2.2 14:1.2 16:1"
_rows = (".................", "DLLLLLLLLLLLLLLTT", "DMMMMMMMMMMMMMMTA", "AAAAAAAAAAAAAAAAA", ".....sS.........A")
_gem = [(4, -1, (".rr.", "rGHr", "rgGr", ".rr."), "gem")]
for _n, (_g, _h, _d, _edge, _pale, _o) in {
    "mayhem": ("18d0d0", "b0ffff", "0a8c90", "08c8cc", "8cdcd8", "L=3a90a4 M=1f5a6c D=123c48"),
    "remedy": ("f01010", "ffa090", "901010", "e01c18", "ec8c84", "L=c43828 M=7c1c14 D=4c0c0a"),
    "carving": ("a828ff", "e8b8ff", "6410a0", "a020e8", "c890ec", "L=9838c0 M=5c1a80 D=3c0c54"),
}.items():
    _k = f"G={_g} H={_h} g={_d} "
    bow(
        "bow of " + _n,
        _f,
        "9c9c9c",
        _k + "L=98603c M=5c2a1a D=3c1a10 A=b0b0b4 T=e4e4e8 r=c4c4c8 s=88888c S=f0f0f0",
        *_rows,
        top=-1,
        stamps=_gem,
    )
    bow(
        f"plain {_n} bow",
        _f,
        "9c9c9c",
        _k + f"L=98603c M=5c2a1a D=3c1a10 A={_edge} T={_edge} r=c8d0d0 s={_edge} S={_edge}",
        *_rows,
        top=-1,
        stamps=_gem,
    )
    bow(
        f"valuable {_n} bow",
        _f,
        "9c9c9c",
        _k + f"L=8a7468 M=4e3c36 D=342622 A={_pale} T={_pale} r=e4e4e4 s={_pale} S={_edge}",
        *_rows,
        top=-1,
        stamps=_gem,
    )
    bow(
        f"ornate {_n} bow",
        _f,
        "9c9c9c",
        _k + _o + f" A={_edge} T={_g} r={_pale} s={_edge} S=ffffff",
        *(
            "..............TTT",
            "DLLLLLLLLLLLLTTHT",
            "DMMMMMMMMMMMMTHTT",
            "AAAAAAAAAAAAAATTT",
            ".....SS........TT",
            ".....S...........",
        ),
        top=-1,
        stamps=_gem,
    )
bow(
    "bow of destruction",
    "0:5 3:5 5:6.2 7:4.8 9:5 12:2.6 16:.6",
    "ffb040",
    "L=94809c D=4e3a56 O=ffb040 o=c06018 F=ff9030 W=fff4d0 f=b05014 b=84b8f0 R=ff1010 r=a00808",
    ".............FF..",
    "LLLLLLLLLLLLFFWFF",
    "DDDDDDDDDDDDfFFWF",
    ".....Oo..Oo..fFFF",
    ".....O...O.....fF",
    top=-1,
    stamps=[(4, -1, (".bb.", "bRRb", "bRrb", ".bb."), "gem")],
)
bow(
    "falcon bow",
    "0:4.8 3:5 5:6.8 7:6.3 12:3 14:1 16:.8",
    "cca67c",
    "L=948474 D=463c36 T=ecc48c t=a07c44",
    "LLLTTLLLLLLLLLLTT",
    "DDDttDDDDDDDDDDtt",
    "...tD............",
    soft=0.6,
)
bow(
    "living vine bow",
    "0:7.6 4:7.2 8:5.8 12:3.4 16:0",
    "8c6040",
    "L=a86e4a D=5a3020 G=84c038 g=427420",
    "LLLLLLLLLLLLLLLLL",
    "DDDDDDDDDDDDDDDDD",
    "..Gg....Gg...Gg..",
    "..G.....G....G...",
)
bow(
    "bow of cataclysm",
    "0:4.6 3:4.6 5:6 9:5 16:.8",
    "8a98a4",
    "L=ccced0 M=94969a D=5c5e62 b=70b0c8",
    "................L",
    "LLLLLLbbLLLLLLLLM",
    "DDDDDDbbDDDDDDDDM",
    "................L",
    top=-1,
    stamps=[(4, -1, (".LL.", "LLLM", "LMMM", ".MD."), "both"), (10, 0, ("LLL", "LMM", ".MD"), "both")],
)
bow(
    "soulbleeder",
    "0:5.4 4:4.8 10:3 16:0",
    "fff09f",
    "L=bcbccc M=80849a D=505468 Y=ffe878 y=b08c30",
    "YYYLLLLLLLLLLLLYY",
    "yyyMMMMMMMMMDDDDy",
    "...DDDDDDDD......",
    "...L.L.L.L.......",
    "...L.L...........",
)
bow(
    "lion longbow",
    "0:6.4 4:6 8:4.4 12:2 14:1.2 16:1",
    "e8dcb8",
    "T=d8a848 t=8a5c20 Y=ffe08a W=d8d4c4",
    "YTTTTTTTTTTTTTWWY",
    "ttttttttttttttttt",
    "..ttt............",
)
bow(
    "jungle bow",
    ARC,
    "b08850",
    "R=c82420 r=701010 B=a86c40 b=5b2d14 S=a4a4a4 s=5c5c5c T=d0a058 t=84602c",
    "RRRRRBSSSSSBBBBTT",
    "rrrrrbsssssbbbbtt",
    "......S...S.....t",
)
_e = "0:5.4 2:5.4 5:6.8 8:5.4 13:1.4 16:1"
bow(
    "eldritch bow",
    _e,
    "60acac",
    "C=40d4d4 c=147880 L=7ab0a6 D=36544e",
    "CCCcLLLLLLLLLCLLL",
    "cccDDDDDDDDDDcDDL",
    "....cC..........L",
    "....c............",
    soft=0.7,
)
bow(
    "gilded eldritch bow",
    _e,
    "9c8448",
    "L=6c80d0 D=363a78 G=f0c440 g=a87420 W=f0ffff C=70d8f8",
    "GGGLLLLLLLLLLLLLL",
    "gggDDDDDDDDDDDDDL",
    "gggGGGGGGGGGGGGGG",
    "....G............",
    soft=0.7,
    stamps=[(7, 0, ("WC", "CC"), "both")],
)
bow(
    "sanguine bow",
    "0:5 3:5 5:6 8:5.2 12:3 14:1.4 16:1",
    "a82020",
    "L=b8b680 M=8c8458 D=5a4430 b=4890a8 c=1f4c60",
    "bbbbLLLLLLLLLLLLL",
    "ccccMMMMMMMMMMMMM",
    ".....DDDD.......M",
    "......M.........M",
)
bow(
    "grand sanguine bow",
    "0:5 3:5 5:6 8:5.2 12:3 14:1.4 16:1",
    "f02c2c",
    "L=ffe07c D=b0642c M=dca048 b=4890a8 c=1f4c60",
    "bbbbLLLLLLLLLLLLL",
    "ccccDDDDDDDDDDDDM",
    ".....LD.........M",
    ".....L........L.M",
    ".....LL.......LLM",
)
bow(
    "amber bow",
    ARC,
    "dca848",
    "L=a4964c D=54481c O=ffc030 o=f06810 T=c4944a",
    "LLLOoLLLOoLLLLOoL",
    "DDDooDDDooDDDDooD",
    "..T....T....T....",
    "..T....T.........",
)
for _kind, _bar in (("", None), ("rending ", "b4f0e4"), ("draining ", "f42840"), ("siphoning ", "f440c0")):
    bow(
        _kind + "inferniarch bow",
        "0:7.4 2:6.6 8:4.4 16:0",
        "ff8a10",
        "L=b09c9c D=5a3a3a W=dcd8d8 w=94888a",
        "LLLLLLLLLLLLLLLLL",
        "DDDDDDDDDDDDDDDDD",
        "..W..W..wwWWWWw..",
        ".......WWWw......",
        soft=0.8,
        bar=_bar and (_bar, 3.2, 6),
    )
