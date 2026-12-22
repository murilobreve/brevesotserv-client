"""Legs: trousers and plate legs painted on the mould, or a standing drawing whose materials are carried along the limbs;
kilts and long skirts (skirts.py)."""

import functools

import numpy as np

from paperdoll_atelier import skirts, stamps
from paperdoll_atelier.item import LETTERS, coat, coloured, commonest, darker, empty, lay, letter, moved
from paperdoll_atelier.mould import STANDING, X, Y, beside, crumbs, mould, pose_name, shift, slid, underwear
from paperdoll_wardrobe_kit import spread

SMALL = 3  # a patch of fewer pixels is a speck

# specks of hip (x, y) that look out under every armour
HIP = {
    **{"S0": ((55, 48),), "S4": ((55, 50),)},
    **{"N1": ((54, 50), (55, 50)), "N3": ((54, 50), (55, 50)), "N4": ((55, 50),)},
}


def legs(item, pose):
    way, moving, _, mounted = pose
    g, leg = drawn_legs(item, pose), mould(pose)["leg"]
    for x, y in HIP.get(pose_name(pose), ()):
        g[y, x] = "#" if g[y, x] != "." else "."
    if not mounted:
        no_specks(g, pose, leg)
    if mounted and way == 2:  # one pixel of leg under the far hand
        g[leg & (X - shift(pose)[0] < 40)] = "#"
    if mounted and way == 0:  # the far leg is only a dark edge under the back
        for y, x in zip(*np.nonzero(leg & (Y > 45) & (X < 50) & (g != ".") & (g != "#"))):
            g[y, x] = darker(g[y, x], 1) or item.mat("thigh", 1) or "#"
    return g


def no_specks(g, pose, leg):
    """a pixel or two of cloth alone between hem and boot is ink; a speck of bare skin at a hem takes the dark tone of the
    cloth beside it"""
    if pose[1]:
        hidden = ~coloured(g) | (stamps.mould_boots(pose) != ".") | mould(pose)["shirt"]
        g[crumbs(~hidden, 3)] = "#"
    for y, x in np.argwhere(crumbs(leg & (g == ".") & (Y > 50), 5)):
        near = next((g[q] for q in ((y - 1, x), (y, x - 1), (y, x + 1), (y + 1, x)) if g[q] not in ".#"), "#")
        g[y, x] = darker(near, 1) or "#"


def joined(g, where, keep=()):
    """patches of one or two pixels of a tone join the patch beside them whose tone is nearest. Diagonal neighbours count,
    folds and seams lean. keep: characters that may stand alone, a gem or an eye; so may every single colour"""
    g, tones_of = g.copy(), lambda ch: LETTERS.get(letter(ch))
    around = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
    inside = lambda y, x: 0 <= y < 64 and 0 <= x < 64 and where[y, x] and g[y, x] not in ".#"
    for size in range(1, SMALL):
        seen = set()
        for y, x in map(tuple, np.argwhere(where & coloured(g)).tolist()):
            if (y, x) in seen or not tones_of(g[y, x]) or g[y, x] in keep:
                continue
            patch, ch = [(y, x)], g[y, x]
            for py, px in patch:
                patch += [
                    (py + j, px + i)
                    for j, i in around
                    if (py + j, px + i) not in patch and inside(py + j, px + i) and g[py + j, px + i] == ch
                ]
            seen.update(patch)
            if len(patch) != size:
                continue
            beside = [
                g[py + j, px + i] for py, px in patch for j, i in around if abs(i) + abs(j) == 1 and inside(py + j, px + i)
            ]
            beside = [near for near in beside if near != ch and tones_of(near)]
            if not beside:
                continue
            far = lambda near: (
                (letter(near) != letter(ch)) * 10 + abs(tones_of(near).index(near) - tones_of(ch).index(ch)),
                -beside.count(near),
            )
            near = min(beside, key=far)
            for at in patch:
                g[at] = near
    return g


def drawn_legs(item, pose):
    way, moving, _, mounted = pose
    m, art = dict(mould(pose)), item.grid.get("south" if way == 2 else "north")
    if pose == STANDING[way] and art is not None:
        return art.copy()
    if mounted:
        far = m["leg"] & (Y > 45) & (X < 50) & (way == 0)
        m.update(tone=np.where(far, 2, m["tone"]), plate=np.where(far, 2, m["plate"]), u=saddle(pose))
    if item.has("knee") and not item.opt.get("weave") and (way == 2 or mounted):
        # plate legs: one calm plane along the leg, the cap is the light
        m["tone"] = np.where(m["leg"], np.clip(m["plate"] - 1, 1, 5), m["tone"])
    if item.has("kilt"):
        return kilt(item, pose, m, art)
    reach = {"ankle": 2.1, "calf": 1.55, "knee": 1.08}[item.opt.get("length", "ankle")]
    g = trousers(item, m, reach)
    bare = item.opt.get("thigh") == "-"  # but for a loincloth, whose material hides the hips
    cloth = item.opt.get("hang", "A")[:1] if bare else item.opt.get("thigh", "A")
    coat(item, g, underwear(pose) & (g == "."), np.clip(m["tone"], 2, 4), None, cloth)
    if not mounted and not bare:  # no black pinholes between the legs, no crumb of hip under the arm
        cloth = g != "."
        near = beside(cloth)
        g[m["ink"] & (Y < 58) & ~cloth & (near >= 3)] = item.mat("thigh", 1)
        g[cloth & (Y < 51) & (near <= 1)] = "#"
    item.cloth(g, True)
    if art is not None:
        g = carried(item, art, pose, g)
    else:
        if item.has("knee") and reach > 1.1:
            knee_caps(item, g, m, pose)
        if item.has("cuff"):
            end = spread(m["foot"]) if reach > 1.6 else (m["u"] <= reach) & (m["u"] > reach - 0.18)
            coat(item, g, m["leg"] & end, np.clip(m["tone"], 3, 4), "cuff")
        belt(item, g, m)
    if not {"weave", "scales"} & set(item.opt):
        g = joined(g, m["leg"], hung(item))
    # a pixel or two of cloth alone under the arm is ink, not cloth
    g[crumbs(g != ".", 4)] = "#"
    return hanging(item, pose, art, g)


def saddle(pose):
    """riding, hip and knee fall on one spot of the picture: the place along the leg is read from the knee instead"""
    hip = np.nonzero(mould(pose)["leg"])[1].min()
    knee = stamps.book()[2][pose_name(pose)][0][0] + 2
    return np.where(X <= knee, 0.4 + 0.6 * (X - hip) / max(knee - hip, 1), 1 + (X - knee) / 5.5)


def trousers(item, m, reach):
    """the legs in their materials, down to `reach` (0 hip, 1 knee, 2 ankle)"""
    g, leg = empty(), m["leg"] & (m["u"] <= reach)
    coat(item, g, leg & (m["u"] <= 1.05), m["tone"], "thigh")
    return coat(item, g, leg & (m["u"] > 1.05), m["tone"], "shin", item.opt.get("thigh", "A"))


def belt(item, g, m):
    if item.has("belt"):
        top = m["leg"] & spread(m["shirt"] | (m["ink"] & spread(m["shirt"])))
        coat(item, g, top & ((beside(m["leg"]) > 1) | (Y > 50)), np.clip(m["tone"], 2, 4), "belt")


CAP = (".55.", "5643", "4332", ".11.")


def knee_caps(item, g, m, pose):
    """one angular plate in front of each knee, lit at its upper left, its dark row below"""
    way, mounted = pose[0], pose[3]
    where = m["leg"] | (m["ink"] & spread(m["leg"]) & ~spread(m["shirt"]))
    cap = CAP[:2] if mounted else CAP
    if item.opt["knee"][0] != item.opt.get("thigh", "A")[0]:
        # a knee of another colour is a flat plate, and a strap from behind: never a bead
        cap = ("....", "4332") if way == 0 else (".54.", "4432") if mounted else (".54.", "4432", "....", ".11.")
    for left, top in stamps.book()[2][pose_name(pose)]:
        for y, row in enumerate(cap, top):
            for x, ch in enumerate(row, left):
                if ch != "." and where[y, x]:
                    g[y, x] = item.mat("knee", int(ch)) if y < top + 3 else item.mat("thigh", 1)


def kilt(item, pose, m, art):
    """pleats over both thighs, closed between the legs; a drawn one is carried whole"""
    way, _, _, mounted = pose
    long = item.opt.get("length") == "ankle"
    if art is not None and not mounted:
        return skirts.walking(item, art, pose, "long" if long else "knee", empty())
    end = {"ankle": 9, "knee": 1.05}.get(item.opt.get("length"), 1.0)
    g = coat(item, empty(), (m["leg"] & (m["u"] <= end)) | underwear(pose), np.clip(m["tone"], 1, 4), "kilt")
    if not mounted:
        hem = skirts.hemline(m, "long" if long else "knee")
        g[Y > hem[X]] = "."
        for y in range(44, 64):
            xs = np.nonzero(g[y] != ".")[0]
            for x in range(xs[0], xs[-1] + 1) if len(xs) else ():
                if y <= hem[x] and (g[y, x] != "." or m["ink"][y, x]):
                    g[y, x] = item.mat("kilt", (4, 5, 4, 2, 3)[(x - y) % 5] if x < xs[-1] - 1 else 2)
    if art is not None:
        return skirts.seated(item, art, pose, g)
    if not mounted:
        edge = ~slid(g != ".", -1, 0)
    elif long:
        edge = spread(m["foot"] | (m["ink"] & spread(m["foot"])))
    else:
        edge = m["u"] > end - 0.22
    g[(g != ".") & edge] = item.mat("cuff", 4, item.opt["kilt"])
    belt(item, g, m)
    return g


# ------------------------------------------------------------------ a drawn pair of legs
@functools.lru_cache(None)
def same_places(pose):
    """for every leg pixel of a pose: the leg pixels of the standing picture that lie nearest to the same place of the same
    leg, as (y, x, distance)"""
    here, home = mould(pose), mould(STANDING[pose[0]])
    place = lambda m, at: np.stack([m["u"][at] * 7, m["across"][at] * 5, m["side"][at] * 40], -1)
    ys, xs = np.nonzero(home["leg"])
    places, out = place(home, (ys, xs)), {}
    for y, x in zip(*np.nonzero(here["leg"])):
        d = ((places - place(here, (y, x))) ** 2).sum(1)
        out[y, x] = [(int(ys[i]), int(xs[i]), float(d[i])) for i in np.argsort(d)[:6]]
    return out


def hung(item):
    """the characters of `hang`: what is drawn with them hangs from the belt (a tabard, a sash), it follows no leg"""
    return [c for name in item.opt.get("hang", "") for c in LETTERS.get(name, name)]


def carried(item, art, pose, under):
    """the standing drawing carried into another pose: the material of every place of the limb, in the pose's own light"""
    home, tone, hangs = mould(STANDING[pose[0]]), mould(pose)["tone"], hung(item)
    free = lambda at: art[at[:2]] not in ".#" and art[at[:2]] not in hangs
    near = {at: [q for q in places if free(q)] for at, places in same_places(pose).items()}
    seen = [letter(ch) for ch in art[home["leg"]] if ch not in ".#" and ch not in hangs]
    big = {name for name in set(seen) if seen.count(name) >= 0.22 * len(seen)}
    # a stripe or a gem: every pixel of it is used once, by the place that lies nearest to it
    best = {}
    for at, places in near.items():
        if places and letter(art[places[0][:2]]) not in big:
            y, x, distance = places[0]
            if (y, x) not in best or distance < best[y, x][0]:
                best[y, x] = distance, at
    main, own = commonest(seen) if big else "A", {}
    for at, places in near.items():
        usable = (q[:2] for q in places if letter(art[q[:2]]) in big or best.get(q[:2], (0, 0))[1] == at)
        source = next(usable, None)
        if source is None:
            if places and main in LETTERS:
                own[at] = LETTERS[main][int(np.clip(tone[at], 1, 6)) - 1]
            continue
        tones = LETTERS.get(letter(art[source]))
        own[at] = art[source]
        if tones:
            darker_by = np.clip(tone[at] - home["tone"][source], -1, 0)
            own[at] = tones[max(tones.index(art[source]) + darker_by, 0)]
    out = under.copy()
    for (y, x), ch in own.items():
        out[y, x] = settled(ch, [own[q] for q in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)) if q in own], big)
    return out


def settled(ch, near, big):
    """a colour that agrees with no neighbour is dust, unless it is a gem of a single colour; a lone tone inside one cloth
    joins its neighbours"""
    tones, names = LETTERS.get(letter(ch)), [letter(n) for n in near]
    if not tones or not near:
        return ch
    if letter(ch) not in names and letter(ch) in big:
        return near[max(range(len(near)), key=lambda i: names.count(names[i]))]
    if len(near) > 2 and set(names) == {letter(ch)}:
        around = sorted(map(tones.index, near))
        if all(abs(tones.index(ch) - n) > 1 for n in around):
            return tones[around[len(around) // 2]]
    return ch


def hanging(item, pose, art, g):
    """what hangs from the belt: moved whole with the body, over both thighs"""
    hangs = hung(item)
    if art is None or not np.isin(art, hangs).any():
        return g
    m, (way, _, _, mounted), (dx, dy) = mould(pose), pose, shift(pose)
    if mounted:
        dx, dy = (dx + 3, dy + 1) if way == 2 else (dx + 6, dy - 4)
    flap = moved(np.where(np.isin(art, hangs), art, "."), dx, dy)
    free = ~m["hand"] & ~m["arm"] & ~m["foot"] & ~m["face"]
    if mounted:
        free &= (m["leg"] | (m["ink"] & spread(m["leg"])) | (~m["on"] & (way == 2))) & ~m["shirt"]
        free &= Y <= np.nonzero(m["leg"].any(1))[0].max() + 1
        free &= X <= np.nonzero(m["foot"].any(0))[0].min() + 1
    return lay(g, flap, free)
