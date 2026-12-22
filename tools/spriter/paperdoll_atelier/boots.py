"""Boots and shoes. A drawn pair is taken apart into its left and its right boot, and each of them is carried whole into
every step and the saddle; without a drawing the hand-drawn stamps of boots.txt give the shape."""

import numpy as np

import paperdoll_wardrobe_kit as kit
from paperdoll_atelier import stamps
from paperdoll_atelier.item import coloured, darker, empty, lay, moved
from paperdoll_atelier.mould import STANDING, X, Y, crumbs, mould, pose_name, slid
from paperdoll_wardrobe_kit import spread

# what stands out from a boot, by stamp. The outer side of the ankle (x, y) and the side it looks to (0: from behind)
ANKLE = {
    **{"L": (49, 59, -1), "P": (49, 59, -1), "L4": (48, 57, -1), "L5": (47, 56, -1), "L6": (47, 58, -1)},
    **{"L7": (47, 59, -1), "R": (62, 55, 0), "R1": (61, 53, 1), "R2": (61, 54, 1), "R3": (61, 55, 1)},
    **{"A": (48, 60, -1), "B": (49, 60, -1), "B1": (48, 60, -1), "B2": (48, 59, -1), "B3": (47, 57, -1)},
    **{"B6": (46, 57, -1), "C": (62, 55, 0), "C5": (60, 55, 1), "C6": (60, 53, 1), "C7": (62, 50, 0)},
    **{"M": (56, 38, 1), "W": (54, 44, 1), "W2": (55, 45, 1)},
}
# the left end of the toe's light row, where the toes can be seen
TOE = {
    **{"L": (51, 61), "P": (51, 61), "L3": (52, 58), "L4": (52, 58), "L5": (51, 58), "L6": (49, 59), "L7": (49, 60)},
    **{"R": (59, 61), "R1": (58, 55), "R2": (57, 56), "R3": (58, 60), "M": (51, 41)},
}


def boots(item, pose):
    m, (way, _, _, mounted) = mould(pose), pose
    g, name = empty(), pose_name(pose)
    left_right = pair(item, way)
    for stamp, dx, dy in stamps.book()[1][name]:
        side, x, y = stamps.MOVES[stamp]
        if side == "R" and name in stamps.KICKED:
            boot = strip(left_right[side], *stamps.KICKED[name])
        elif stamp in stamps.RIDERS:
            right, top, width = stamps.RIDERS[stamp]
            boot = strip(left_right[side], right + dx, top + dy, width)
        else:
            boot = left_right[side]
            boot = moved(without_bump(boot) if name in stamps.KICKED else boot, x + dx, y + dy)
        for ex, ey, ch in extras(item, stamp):
            if ch and 0 <= ex + dx < 63 and 0 <= ey + dy < 63:
                boot[ey + dy, ex + dx] = ch
        free = ~m["hand"] & ~(m["shirt"] & (not mounted))
        rim = spread(boot != ".") & (boot == ".") & free & (g != ".")
        g = lay(g, boot, free)
        g[rim] = "#"
    return g if item.opt.get("height") == "sandal" else covered(m, g, pose)


def pair(item, way):
    """the standing drawing taken apart into its two boots: every pixel belongs to the foot it is joined to"""
    cached = item.__dict__.setdefault("pairs", {})
    if way in cached:
        return cached[way]
    art = item.grid.get("south" if way == 2 else "north")
    art = moulded(item, STANDING[way]) if art is None else art
    art = np.where((art == "#") & mould(STANDING[way])["foot"] & (Y < 59), ".", art)  # no ink on the bare instep
    drawn = art != "."
    left, right = (stamps.standing_boot(way, side) != "." for side in "LR")
    own = np.where(drawn & left & ~right, 1, 0) + np.where(drawn & right & ~left, 2, 0)
    nearer = np.where(X < 56, 1, 2)
    for through in (art != "#", drawn):  # first through the colours, then the drawn black
        while True:
            votes = [sum(slid(own == v, k, axis).astype(int) for k in (1, -1) for axis in (0, 1)) for v in (1, 2)]
            new = drawn & through & (own == 0) & (votes[0] + votes[1] > 0)
            if not new.any():
                break
            own[new] = np.where(votes[0] == votes[1], nearer, np.where(votes[0] > votes[1], 1, 2))[new]
    own = np.where(drawn & (own == 0), nearer, own)
    for one, other in ((1, 2), (2, 1)):  # a pixel or two that hang on the other boot go with it
        boot = (own == one) & (art != "#")
        loose = crumbs(boot, 4)
        near = spread((own == other) & (art != "#"), 2) & ~spread(boot & ~loose)
        own[loose & near] = other
    cached[way] = {
        side: shorter(np.where(own == v, art, "."), item.opt.get("shorten")) for side, v in (("L", 1), ("R", 2))
    }
    return cached[way]


def shorter(boot, rows_less=None):
    """no boot hides the leg: a shaft that rises above y 57 loses two rows, a tall one three. The rows that say least go,
    the cuff slides down along the lean. rows_less: the option `shorten`, which says how many, or `keep`"""
    rows = np.nonzero(coloured(boot).sum(1) >= 3)[0]
    if rows_less:
        less = 0 if rows_less == "keep" else int(rows_less)
    else:
        less = 0 if not len(rows) or rows[0] > 56 else 2 if rows[0] > 54 else 3
    for _ in range(less):
        ys = np.nonzero((boot != ".").any(1))[0]
        first, last, costs = ys[0], ys[-1], []
        for r in range(first + 2, last - 3):
            for lean in (0, 1):
                above, row, below = slid(boot[r - 1], lean), slid(boot[r], lean), boot[r + 1]
                outline = ((above != ".") != (below != ".")).sum()
                change = ((row != above) & (boot[r] != ".")).sum() + (boot[r] != below).sum()
                costs.append((outline * 2 + change * 0.5 - lean * 0.6, r, lean))
        if not costs:
            break
        _, r, lean = min(costs)
        old, boot = boot, empty()
        boot[r + 1 :] = old[r + 1 :]
        boot[first + 1 : r + 1] = slid(old[first:r], lean, 1)
    # black only where it touches the boot: between the shins there is leg
    return np.where((boot == "#") & ~spread(coloured(boot)), ".", boot)


def without_bump(boot):
    """where the other foot is kicked back the planted boot stands alone: the pixel of its instep that reached for the
    other boot is no bump on its right side"""
    out = boot.copy()
    end = [max(np.nonzero(row)[0], default=0) for row in coloured(boot)]
    for y in range(58, 62):
        if end[y] > max(end[y - 1], end[y + 1]) > 0:
            out[y, end[y] :] = "."
    return out


def strip(boot, right, top, width):
    """a boot seen from its side edge: its rows squeezed to a few columns, seven high, the sole dark at the right"""
    out, last = empty(), width - 1
    rows = [row for row in ([ch for ch in line if ch not in ".#"] for line in boot) if len(row) > 1]
    for k in range(7 if rows else 0):
        row = rows[int(round(k * (len(rows) - 1) / 6))]
        for i in range(width):
            ch = row[int(round(i * (len(row) - 1) / last))]
            if (k, i) not in ((0, last), (6, 0)):  # two rounded corners
                out[top + k, right - last + i] = (i == last and darker(ch, 1)) or ch
    return out


def extras(item, stamp):
    """what stands out from a boot, in the place where its stamp was drawn: [(x, y, character)]"""
    out = []
    add = lambda key, *places: out.extend((x + i, y + j, item.mat(key, tone)) for i, j, tone in places)
    if stamp in ANKLE and item.has("wings"):
        x, y, s = ANKLE[stamp]
        if s:
            add("wings", (0, 0, 5), (0, -1, 6), (s, 0, 4), (s, -1, 6), (s, -2, 6), (2 * s, -2, 6), (2 * s, -3, 6))
        else:
            add("wings", (0, 1, 4), (0, 0, 6), (0, -1, 6), (0, -2, 6), (-1, 0, 5), (-1, -1, 5))
    if stamp in TOE:
        x, y = TOE[stamp]
        if item.has("gem"):
            add("gem", (1, -1, 6), (2, -1, 4))
        if item.has("eyes"):
            add("eyes", (0, -1, 5), (2, -1, 5))
        if item.has("ears"):
            add("ears", (0, -2, 3), (0, -3, 5), (3, -2, 3), (3, -3, 5))
        if item.has("claws"):
            add("claws", (0, 1, 6), (2, 1, 6))
            add("foot", (1, 1, 1), (3, 1, 1))
        if item.opt.get("tip"):
            toe = "toe" if item.has("toe") else "foot"
            add(toe, (0, 1, 4), (3, 1, 1), (-1, 0, 5))
            if item.opt["tip"] == "up":
                add(toe, (-1, -1, 6))
    return out


def covered(m, g, pose):
    """a bare toe never looks out beside a boot: it takes the dark tones of the boot next to it, so that the black rim stays
    one pixel; and nothing of the bare foot above it"""
    for n in range(4):
        toes = m["foot"] & (g == ".") & spread(coloured(g))
        if not toes.any():
            break
        old, g = g, g.copy()
        for y, x in zip(*np.nonzero(toes)):
            near = next(old[q] for q in ((y - 1, x), (y, x - 1), (y, x + 1), (y + 1, x)) if old[q] not in ".#")
            g[y, x] = darker(near, 1 if n < 3 else 0) or "#"
    body = kit.body(pose)
    ankle = spread(m["foot"]) & m["ink"] & (body[..., 3] > 0) & (body[..., :3] @ kit.LUMA > 30)
    return np.where((m["foot"] | ankle) & ~m["hand"] & (g == "."), "#", g)


def moulded(item, pose):
    """a pair in the shapes of boots.txt, in the item's own materials"""
    m, g, height = mould(pose), empty(), item.opt.get("height", "mid")
    b = stamps.mould_boots(pose)
    foot, shaft, cuff = (np.isin(b, list(tones)) for tones in ("123456", "abcdef", "ghijkl"))
    number = lambda ch: int(ch) if ch in "123456" else ord(ch) - ord("a") + 1 if ch < "g" else ord(ch) - ord("g") + 1
    main = item.opt.get("foot", "A")

    def put(mask, key, default="A"):
        for y, x in zip(*np.nonzero(mask)):
            g[y, x] = item.mat(key, number(b[y, x]), default)

    for y, x in zip(*np.nonzero(m["foot"])):  # never a bare toe beside the boot
        g[y, x] = item.mat("foot", min(m["tone"][y, x], 3))
    if height == "sandal":
        g[:] = "."
        sole = foot & ~slid(foot, -1, 0)
        strap = foot & ~slid(foot, 1, 0) & ~sole
        g[sole] = item.mat("foot", 3)
        g[sole & slid(sole, 1, 1)] = item.mat("foot", 2)
        g[strap] = item.mat("strap", 4, main)
        return item.cloth(g, True)
    on = {"shoe": foot, "low": foot | spread(foot) & shaft, "ankle": foot | shaft, "mid": b != "."}[height]
    put(foot, "foot")
    put(on & (shaft | cuff), "shaft", main)
    g[(b == "#") & spread(on)] = "#"
    if height == "mid":
        put(cuff, "cuff", item.opt.get("shaft", main))
    if item.has("toe"):
        put(foot & np.isin(b, list("456")), "toe")
    if item.has("plates"):  # sabatons: engraved joints
        g[(shaft & np.isin(b, list("ab"))) | (foot & (b == "3") & slid(foot, 1, 0))] = item.mat("plates", 1)
        g[foot & (b == "6")] = item.mat("plates", 6)
    return item.cloth(g, True)
