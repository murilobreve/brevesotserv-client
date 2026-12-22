"""Skirts, kilts and robes. A skirt is drawn standing. In a step it keeps its bell and moves with the body; a long robe
takes the outline of CipSoft's own robe in that step; in the saddle it is a lap over the leg, with the standing panel along
it and the standing hem at its end."""

import functools

import numpy as np

import paperdoll_wardrobe_kit as kit
from paperdoll_atelier import stamps
from paperdoll_atelier.item import LETTERS, coloured, commonest, lay, letter, moved
from paperdoll_atelier.mould import RIDING, STANDING, X, Y, crumbs, flood, mould, shift, slid
from paperdoll_wardrobe_kit import spread

ROBE, OTHER_ROBE = 138, 140  # official outfits
ROBE_LUMA = 24  # what is darker is ink


def whole(g, least=5):
    """drops the crumbs: patches of fewer pixels than `least`"""
    return np.where(crumbs(g != ".", least), ".", g)


def material(art, base=""):
    """what a skirt is made of: the material most used below the belt; None when nothing is drawn there"""
    below = art[52:58, 44:].ravel()
    seen = [name for name in map(letter, below[coloured(below)]) if name in LETTERS]
    if base[:1] in seen and seen.count(base[:1]) >= 0.3 * len(seen):
        return base[:1]  # bones or a badge down the middle are not the cloth
    return commonest(seen) if seen else None


def last_row(art, default):
    """the lowest row drawn below the belt"""
    rows = np.nonzero((art[48:] != ".").any(1))[0]
    return 48 + int(rows.max()) if len(rows) else default


def hemline(m, kind):
    """the row where a skirt ends, for every column: just above the feet (long), or at the knees"""
    points = []
    for side in (0, 1):
        limb = m["foot"] if kind == "long" else m["leg"] & (abs(m["u"] - 1.05) < 0.15)
        limb = limb & (m["side"] == side)
        if limb.sum() >= 3:
            ys, xs = np.nonzero(limb)
            points.append((xs.mean(), ys.min() - 1 if kind == "long" else ys.max()))
    if not points:
        return np.full(64, 63)
    return np.round(np.interp(np.arange(64), *map(list, zip(*sorted(points))))).astype(int)


def cover(out, pose, cloth, last, kind):
    """the legs under a skirt never show beside it: at its right the bell widens over them, at its left they are ink"""
    m, tones = mould(pose), LETTERS[cloth]
    bare = m["leg"] & (out == ".") & (Y <= last) & ((m["u"] < 0.95) | (kind == "long"))
    out, folds = out.copy(), {}
    for y in range(47, 63):
        xs = np.nonzero(coloured(out[y]) & (X[0] > 36) & ~m["arm"][y])[0]
        legs = np.nonzero(bare[y])[0]
        for x in legs:
            above, fold = out[y - 1, x - 1], folds.get((y - 1, x - 1))
            if fold is None and letter(above) == cloth:  # the fold above runs on along the lean, in the shade
                fold = tones[min(max(tones.index(above), 1), 2)]
            fold = fold or tones[1]
            if len(xs) and x < xs[0]:
                out[y, x] = "#"
            else:
                out[y, x] = fold if x < legs[-1] or len(legs) < 3 else tones[0]
            folds[y, x] = fold
        drawn = np.nonzero(out[y] != ".")[0]
        if len(xs) and len(legs):  # no slit between the bell and the leg it covers
            slit = (X[0] > xs[-1]) & (X[0] < drawn[-1]) & np.isin(out[y], [".", "#"])
            out[y, slit & m["on"][y] & ~m["hand"][y] & ~m["arm"][y]] = tones[0]
    return out


# ------------------------------------------------------------------ walking
@functools.lru_cache(None)
def bell(pose):
    """the outline of a long robe in a step, from CipSoft's own: where cloth may lie, its last row in every column, and
    the window where a boot looks out"""
    north = pose[0] == 0
    picture, mask = kit.official(ROBE, pose)
    on = (picture[..., 3] > 0) & (picture[..., :3] @ kit.LUMA >= ROBE_LUMA)
    boot = on & (mask[..., :3] == (0, 0, 255)).all(-1) & (mask[..., 3] > 0) & (Y > 50)
    cloth = np.zeros((64, 64), bool)
    for y in range(50, 63):
        runs = [[]]
        for x in np.nonzero((on & ~boot)[y])[0]:
            if runs[-1] and x - runs[-1][-1] > 2:
                runs.append([])
            runs[-1].append(x)
        run = max(runs, key=len)  # the longest is the bell; what lies beyond a gap wider than a fold is an arm
        if len(run) > 3:
            cloth[y, run[0] : run[-1] + 1] = True
    ours = stamps.boots_of(pose)  # where a boot of the wardrobe lies
    window = boot & ours
    cloth |= boot & ~ours & spread(cloth) & (north | (Y > 53))
    cloth |= ours & (Y < 51) & north
    cloth &= ~window
    while (ours & ~cloth).sum() < 16:  # the officials never show less than ten pixels of boot
        ys, xs = np.nonzero(ours & cloth & spread(~cloth | window))
        if not len(ys):
            break
        k = np.argmax(xs + 1.5 * ys)
        cloth[ys[k], xs[k]] = False
        window[ys[k], xs[k]] = True
    beyond = np.cumsum(window & (X > 57), 1) > 0  # nothing of the cloth right of the boot
    window |= beyond & ours & north & (Y > 50)
    cloth &= ~beyond & ~window
    return cloth, np.where(cloth.any(0), 63 - np.argmax(cloth[::-1], 0), 0), window


def walking_robe(art, pose, cloth):
    """a long robe in a step: the standing drawing in the outline of `bell`, its last rows carried to the hem, its folds
    run on where the bell is wider"""
    m, tones = mould(pose), LETTERS[cloth]
    out = moved(art, *shift(pose))
    inside, low, window = bell(pose)
    for x in range(50, 63):
        ys = np.nonzero(out[52:, x] != ".")[0]
        if len(ys) and low[x] > 54 and 52 + ys[-1] > low[x]:
            last, n = 52 + ys[-1], min(3, ys[-1] + 1)
            out[low[x] - n + 1 : low[x] + 1, x] = out[last - n + 1 : last + 1, x].copy()
            out[low[x] + 1 :, x] = "."
    outside = ((Y > 53) & ((X > 52) | (Y > low[X] + 1))) | ((Y > 50) & (X > 56))
    out[(outside & ~inside) | window] = "."
    if pose[0] == 0:  # the kicked-back boot begins below the hand
        out[inside & (Y < 51) & (X > 55) & (out == ".") & ~m["hand"] & ~m["arm"]] = tones[1]
    for y in range(51, 63):
        xs = np.nonzero(coloured(out[y]) & inside[y])[0]
        if not len(xs):
            continue
        for x in np.nonzero(inside[y] & (out[y] == "."))[0]:
            beside = out[y - 1, x - 1] if x > xs[0] else out[y, xs[0]]
            tone = tones.index(beside) if letter(beside) == cloth else 1
            if x > xs[0]:
                if not m["hand"][y, x]:
                    out[y, x] = tones[min(max(tone, 1), 2)]
            elif m["on"][y, x] or x >= xs[0] - 2:
                out[y, x] = tones[tone]
    bare = m["leg"] & (out == ".") & ~window & ~m["hand"]
    near = spread(coloured(out), 2)
    out[bare & near] = tones[1]
    out[bare & ~near] = "#"
    out[m["hand"]] = "."
    for y in range(47, 63):  # no beak at the hem's corner: a run of one or two pixels is not cloth
        xs = np.nonzero(out[y] != ".")[0]
        runs = np.split(xs, np.nonzero(np.diff(xs) > 1)[0] + 1)
        for run in runs if len(runs) > 1 else ():
            if len(run) < (3 if y < 55 else 2) and run[0] > 44:
                out[y, run] = "."
    return whole(out, 6)


def walking(item, art, pose, kind, under):
    """a skirt in a step keeps its standing bell: it moves with the body, one or two rows shorter only where the ground is
    nearer; below it a toe shows. under: what is there already"""
    m, (dx, dy) = mould(pose), shift(pose)
    low, art = last_row(art, 57), art.copy()
    cloth = material(art, item.opt.get("base", "")) or "A"
    if kind == "long" and low > 57 and item.slot == "body":
        robe = walking_robe(art, pose, cloth)
        return np.where(robe != ".", robe, np.where(bell(pose)[2], ".", under))
    shorter = 0
    if kind == "long":
        shorter = max(0, low + dy - (int(np.nonzero(m["foot"].any(1))[0].max()) - 1))
    if shorter:
        art[low - 3 - shorter : low + 1 - shorter] = art[low - 3 : low + 1].copy()
        art[low + 1 - shorter :] = "."
    out, last = lay(under, moved(art, dx, dy), ~m["hand"]), low + dy - shorter
    out[:, 63] = "."
    out = cover(out, pose, cloth, last - (kind == "long"), kind)
    if item.slot == "legs":  # boots are worn over a kilt: where one is lifted the hem ends above it
        near = m["foot"] & (X < 55)
        side = 0 if near.any() and m["side"][near].mean() < 0.5 else 1
        ys, xs = np.nonzero(m["foot"] & (m["side"] == side) & (X < 56))
        if len(ys) and ys.max() < last:
            out[(Y > ys.max() - 1) & (X <= xs.max() + 1)] = "."
            out = whole(out, 8)
    return out


# ------------------------------------------------------------------ in the saddle
@functools.lru_cache(None)
def lap(pose):
    """a long robe in the saddle is one rounded lap that hides the knee, with two folds towards the hem: its mask and its
    tones"""
    m, south, dx = mould(pose), pose[0] == 2, shift(pose)[0] - RIDING[pose[0]][0]
    cloth = m["leg"].copy()
    for robe in (ROBE, OTHER_ROBE):
        picture, mask = kit.official(robe, pose)
        boot = (mask[..., :3] == (0, 0, 255)).all(-1) & (mask[..., 3] > 0)
        cloth |= (picture[..., 3] > 0) & (picture[..., :3] @ kit.LUMA >= ROBE_LUMA) & ~boot
    cloth &= (X - dx > 44) & (Y > 30) if south else (X - dx > 41) & (Y > 35)
    cloth &= ~m["hand"] & ~spread(m["arm"]) & ~m["foot"]
    seed, middle = np.zeros((64, 64), bool), m["leg"] & slid(m["leg"], 2, 0) & slid(m["leg"], -2, 0)
    seed[np.unravel_index(np.argmax(cloth & middle), (64, 64))] = True
    cloth = flood(seed, cloth)
    edge = lambda k: ~slid(cloth, k, 0) | ~slid(cloth, k, 1)
    tones = np.where(edge(1), 4, np.where(edge(-1), 2, 3))
    folds = np.isin(X - dx - Y, (13, 18)) if south else np.isin(X - dx - Y + 1, (5, 10))
    return cloth, np.where(cloth, np.where((tones == 3) & folds, 2, tones), 0)


def standing_hem(art, way, kind):
    """its first and last column and, for each column, the row of its lowest cloth (ragged ends stay ragged); None when
    nothing is drawn there"""
    line = hemline(mould(STANDING[way]), kind)
    columns = {x: np.nonzero(art[50:, x] != ".")[0] for x in range(46 if kind == "knee" else 50, 63)}
    low = {x: 50 + int(ys[-1]) for x, ys in columns.items() if len(ys)}
    if not low:
        return None
    xs = [x for x in low if low[x] >= max(low.values()) - 3]
    off = int(np.median(sorted(low[x] - line[x] for x in xs)[len(xs) // 2 :]))
    return xs[0], xs[-1], line + int(np.clip(off, -3, 3))


def seated(item, art, pose, g):
    """g, the cloth over the leg, with the standing panel along it and the standing hem at its end"""
    m, way = mould(pose), pose[0]
    cloth = material(art, item.opt.get("base", ""))
    if cloth is None:
        return g
    on, low = g != ".", last_row(art, 57)
    # the lower part of the bell slides along the lean until its hem reaches the boot
    lower = np.where((Y > (52 if low > 57 else 48)) & (art != "#"), art, ".")
    toe_y, toe_x = np.nonzero(m["foot"])
    dx, dy = (57, low) if way == 2 else (58, low - 1)
    lower = moved(lower, toe_x.min() - dx, int(toe_y.mean()) - dy)
    light = np.where(m["leg"], m["plate"], lap(pose)[1])
    for y, x in zip(*np.nonzero(on & (lower != "."))):
        ch = lower[y, x]
        tones = LETTERS.get(letter(ch))
        g[y, x] = tones[max(tones.index(ch) - 1, 0)] if tones and light[y, x] < 3 else ch
    hem = standing_hem(art, way, "long" if (art[58:] != ".").any() else "knee")
    if hem:
        first, last, line = hem
        end = spread(m["foot"] | (m["ink"] & spread(m["foot"]))) & m["leg"]
        for up, where in ((0, end), (1, spread(end) & m["leg"] & ~end)):  # its last row, and the one above
            row = [art[min(line[x] - up, 63), x] for x in range(first, last + 1)]
            row = [ch for ch in row if ch not in ".#"]
            if row:
                ch = commonest(row[::-1])
                if up == 0 or letter(ch) != cloth:
                    g[on & where] = ch
    return g
