"""Armours, coats and robes. Standing, the drawing lies over cloth and sleeves from the mould. In a step and in the saddle
the chest picture is carried whole, without its forearms, and the arms are the mould's own."""

import numpy as np

import paperdoll_wardrobe_kit as kit
from paperdoll_atelier import skirts, stamps
from paperdoll_atelier.item import LETTERS, coat, coloured, empty, lay, moved
from paperdoll_atelier.legs import saddle
from paperdoll_atelier.mould import (
    RIDING,
    STANDING,
    X,
    Y,
    beside,
    flood,
    mould,
    patches,
    pose_name,
    shift,
    slid,
    underwear,
)
from paperdoll_wardrobe_kit import spread

ELBOW = {"bare": 0.95, "short": 1.25, "full": 9}  # where a sleeve ends along the arm


def body(item, pose):
    way, moving, _, mounted = pose
    art = item.grid.get("south" if way == 2 else "north", empty())
    if mounted:
        return riding(item, pose, art)
    if moving:
        return walking(item, pose, art)
    skirt = item.skirt(way)
    out = forearm(item, pose, lay(arms(item, pose, cloth_under(item, pose, art)), art), art)
    if skirt != "none":
        last = skirts.last_row(art, 50) - 1
        out = skirts.cover(out, pose, skirts.material(art, item.opt.get("base", "")) or "A", last, skirt)
    return finished(item, pose, art, out, skirts.last_row(art, 50))


def bare_arms(item):
    """bare arms are the body's own skin, unless the item gives them a material"""
    return item.opt.get("sleeve") == "bare" and not item.opt.get("arms", "-")[0].isalpha()


# ------------------------------------------------------------------ what lies under the drawing
def cloth_under(item, pose, art):
    """cloth under the plates, so that no skin shows"""
    m, (way, _, _, mounted) = mould(pose), pose
    sleeve = ELBOW[item.opt.get("sleeve", "full")]
    tone = m["tone"]
    if mounted and way == 2:
        on = m["shirt"] | m["hair"]
        edge = lambda k: ~slid(on, k, 1) | ~slid(on, k, 0)
        tone = np.select([edge(1), edge(-1)], [5, 3], 4)
    elif item.skirt(way) == "none":
        tone = np.where(tone == 2, 3, tone)
    where = m["shirt"] & (kit.body(pose)[..., 3] > 0) & ~(m["arm"] & (m["arm_u"] > sleeve))
    out = coat(item, empty(), where, tone, "base", add=-1)
    if bare_arms(item):  # skin up to the edge of the drawing
        shoulder = (m["arm_d"] < 4.6) & (m["arm_u"] > 0.25) & (X > 49 - 6 * mounted)
        out[((m["arm_d"] < 3.4) | shoulder) & (moved(art, *shift(pose)) == ".")] = "."
    return out


def arms(item, pose, out):
    """the sleeves, their cuffs, and gloves"""
    m, sleeve = mould(pose), item.opt.get("sleeve", "full")
    place, base = m["arm_u"], item.opt.get("base", "A")
    arm = m["arm"] & (place > 0.85) & (place <= (0 if bare_arms(item) else ELBOW[sleeve]))
    tone = arm_tones(m) if pose[3] else m["tone"]
    cloth = item.cloth(coat(item, empty(), arm, tone, "arms", base), True)
    out = lay(out, cloth)
    if item.has("cuff") and sleeve != "bare":
        end = spread(m["hand"] | (m["ink"] & spread(m["hand"]))) if sleeve == "full" else place > 1.0
        coat(item, out, arm & end, np.clip(tone, 3, 5), "cuff")
    if item.has("gloves"):
        edge = ~slid(m["hand"], 1, 1) | ~slid(m["hand"], 1, 0)
        coat(item, out, m["hand"], np.where(edge, 4, 3), "gloves")
    return out


def arm_tones(m):
    """in the saddle a sleeve is a tube: light along its upper left edge, dark at the lower right and in the elbow"""
    limb = m["arm"] | m["hand"]
    edge = lambda k: ~slid(limb, k, 0) | ~slid(limb, k, 1)
    return np.where(edge(-1), 2, np.where(edge(1), 5, 4 - (abs(m["arm_u"] - 1) < 0.1)))


def forearm(item, pose, out, art):
    """walking away, a bare forearm is one bar from the sleeve to the hand, three pixels high, in the same three tones in
    every step"""
    sleeve = item.opt.get("sleeve", "full")
    if pose[0] or sleeve == "full" or item.opt.get("cuff") or item.opt.get("gloves"):
        return out
    m, home = mould(pose), mould(STANDING[0])
    drawn = art[home["arm"] & (home["arm_u"] > 1.25)]
    if (drawn != ".").mean() > 0.6 and coloured(drawn).mean() >= 0.6:
        return out  # it is drawn
    arm = m["arm"] & (m["arm_u"] > (0.98 if sleeve == "bare" else 1.3))
    xs, (hand_y, hand_x) = np.nonzero(arm.any(0))[0], np.nonzero(m["hand"] & (X > 50))
    if len(xs) < 2 or not len(hand_x):
        return out
    out, first, last = out.copy(), xs[0], hand_x.min() - 1
    top, end = int(np.nonzero(arm[:, first] | arm[:, min(first + 1, 63)])[0].min()), hand_y.min()
    out[arm] = "#"
    for x in range(first, last + 1):
        y = int(round(top + (end - top) * (x - first) / max(last - first, 1)))
        out[y : y + 3, x] = list("①②③")
        if out[y + 3, x] == "." and m["on"][y + 3, x]:
            out[y + 3, x] = "#"
    return out


def finished(item, pose, art, out, last):
    """what would show of the bare body between the armour and the legs is ink"""
    m = mould(pose)
    out[m["leg"] & (out == ".") & (Y <= min(last, 51)) & spread(out != ".")] = "#"
    cloth = coloured(out)
    out[cloth & (beside(cloth) == 0) & (Y > 44) & (m["shirt"] | m["hair"]) & ~m["hand"]] = (
        "#"  # a lone pixel of cloth
    )
    if pose[0] == 0 and (art != ".").any():
        neck = m["face"] & (out == ".") & (Y > 38 + shift(pose)[1]) & (X > 40) & spread(out != ".")
        out[neck] = item.mat("base", 2)
    return out


# ------------------------------------------------------------------ carried into another pose
def chest(art, way):
    """the standing drawing without its forearms"""
    m = mould(STANDING[way])
    low = (m["arm"] & (m["arm_u"] > 0.95)) | m["hand"]
    out = art.copy()
    out[low | ((art == "#") & spread(low) & ~spread(m["shirt"] & ~m["arm"]))] = "."
    return skirts.whole(out)


def upper(dx, dy):
    """the part of the chest picture that may stand beyond the body: the shoulders and what rises from them"""
    row = Y - dy
    return (row < 43) | ((row < 46) & (X - dx < 34))


def walking(item, pose, art):
    m, way, (dx, dy) = mould(pose), pose[0], shift(pose)
    skirt, sleeve = item.skirt(way), item.opt.get("sleeve", "full")
    out, wear = arms(item, pose, cloth_under(item, pose, art)), moved(chest(art, way), dx, dy)
    row, free = Y - dy, upper(dx, dy)  # row: the one a pixel had when standing
    # walking away the far arm hangs in the shade beside the back, its hand is ink
    far = (way == 0) & m["skin"] & (X < 46) & (row > 44)
    if skirt == "none":
        where = free | (m["on"] & ~m["foot"] & ~m["hand"]) | ((row < 48) & spread(m["on"]))
        out = lay(out, wear, where & (~m["hand"] | far) & ~(far & (sleeve == "bare")))
    else:
        out = lay(out, wear, (free | spread(m["on"], 2)) & ~m["hand"] & (row < 48))
        robe = skirts.walking(item, art, pose, skirt, np.where(row < 50, out, "."))
        out = np.where(Y > 47 + dy, robe, out)
    if way == 0:
        far_arm(item, m, out, wear, far, row, dx)
    return finished(item, pose, art, forearm(item, pose, out, art), 51 if skirt == "none" else 50)


def far_arm(item, m, out, wear, far, row, dx):
    sleeve = item.opt.get("sleeve", "full")
    right = np.cumsum((m["ink"] & (X < 46))[:, ::-1], 1)[:, ::-1] > 0
    side = m["shirt"] & (X < 41 + dx) & (row > 45) & right & ~m["arm"]
    if sleeve != "bare":
        key, base = "arms" if sleeve == "full" else "base", item.opt.get("base", "A")
        inner = slid(side, 1, 1)
        out[side & (wear == ".") & ~inner] = item.mat(key, 2, base)
        out[side & (wear == ".") & inner] = item.mat(key, 1, base)
    if sleeve != "bare" or item.skirt(0) != "none" or (side & (out == ".")).sum() < 5:
        out[far] = "#"
    if far.any():  # the garment hangs over the far hand: no cut in the back
        hole = spread(far) & (m["ink"] | far) & (X < 46) & (wear != ".")
        out[hole] = wear[hole]


def riding(item, pose, art):
    m, way, (dx, dy) = mould(pose), pose[0], shift(pose)
    skirt, on, place = item.skirt(way), m["on"], m["arm_u"]
    out, wear = cloth_under(item, pose, art), moved(chest(art, way), dx, dy)
    row, column, free = Y - dy, X - dx + RIDING[way][0], upper(dx, dy)
    if way == 2:  # the standing elbow is not there any more; no spur on the far shoulder, no beak at the near one
        edge = np.array([np.nonzero(r)[0].max() if r.any() else 0 for r in on & (X < 50)])[:, None]
        wear[(row > 39) & ~spread(on)] = "."
        wear[(Y > 24) & (column < 27) & ~on] = "."
        wear[(Y > 20) & (Y < 30) & (X > edge + np.clip(25 - Y, 1, 4))] = "."
    soft = skirt != "none" or "weave" in item.opt
    over = m["arm"] & ((place > 0.9) if soft else (wear == "."))  # where the raised arm lies over the garment
    front = m["arm"] & (place > 1.0) if way == 2 else over
    # the chest picture ends at the saddle
    knee = min(x for x, _ in stamps.book()[2][pose_name(pose)])
    seat = (spread(m["shirt"]) & on & ~m["leg"] & ~m["foot"]) | (m["leg"] & (way == 0) & (X < knee - 2))
    big = (row < 45) if way == 2 else (row < 47) & (X - dx >= 44) & (not soft)
    out = lay(out, wear, ~m["hand"] & ~front & ~(m["face"] & (way == 2)) & (free | big | seat))
    if skirt != "none":
        lap_over(item, pose, art, out, skirt)
    plate = (wear != ".") & m["arm"] & ~over & ~m["hand"] & (way == 0)  # riding away, a pauldron hides the raised arm
    out = np.where(plate, wear, arms(item, pose, out))
    out[m["ink"] & spread(front) & spread(m["shirt"] & ~m["arm"]) & ~free & ~plate] = "#"
    if way == 2:
        far_sleeve(item, m, out, column)
    for piece in patches(out != "."):  # what hangs loose beside the head goes
        if piece.sum() < 9 and not (spread(piece) & on).any():
            out[piece] = "."
    return out


def lap_over(item, pose, art, out, skirt):
    """the skirt over the leg, where nothing else lies"""
    m, south = mould(pose), pose[0] == 2
    cloth = skirts.material(art, item.opt.get("base", "")) or item.opt.get("base", "A")
    tones = LETTERS[cloth[0]]
    g, leg = empty(), m["leg"] & ((saddle(pose) <= 2.1) | underwear(pose))
    for t in range(1, 6):
        g[leg & (np.clip(m["plate"], 1, 5) == t)] = tones[t - 1]
    if skirt == "long" and (art[58:] != ".").any():
        inside, light = skirts.lap(pose)
        g[m["leg"] & ~inside] = "."
        for t in range(1, 6):
            g[inside & (light == t)] = tones[t - 1]
        out[inside & (X > (46 if south else 44)) & (Y > (32 if south else 38))] = "."
    g = skirts.seated(item, art, pose, g)
    free = out == "."
    out[free] = g[free]


def far_sleeve(item, m, out, column):
    """riding south the far arm is one sleeve in three tones with one black line against the chest; hands are skin only"""
    sleeve, base = item.opt.get("sleeve", "full"), item.opt.get("base", "A")
    for y in range(28, 36):
        xs = np.nonzero(m["shirt"][y] & (column[y] < 36))[0]
        if not len(xs):
            continue
        run = np.split(xs, np.nonzero(np.diff(xs) > 1)[0] + 1)[0]
        if len(run) > 5 or column[y, run[0]] > 32:
            continue
        if sleeve == "full" or (sleeve == "short" and y < 31):
            tones = [4] + [3] * (len(run) - 2) + [2] * (len(run) > 1)
            out[y, run] = [item.mat("arms", tone, base) for tone in tones]
        elif sleeve != "bare" or bare_arms(item):
            out[y, run] = "."
        if m["ink"][y, min(run[-1] + 1, 63)]:
            out[y, run[-1] + 1] = "#"
    line = (out == "#") & m["shirt"] & ~m["arm"] & (Y > 26) & (Y < 33) & (column > 34) & (column < 42)
    out[line] = item.mat("base", 1)
    out[m["leg"] & (column < 34)] = "#"
    out[(Y > 34) & (column < 30) & ~m["hand"] & coloured(out)] = "#"


# ------------------------------------------------------------------ after the colours are on
def mended(picture, pose):
    """one to three pixels of the body or of the trousers that look through a piece take the colour beside them; pinholes
    of ground between arm and hip are ink"""
    m, body_, on = mould(pose), kit.body(pose), picture[..., 3] > 0
    seen = (body_[..., 3] > 0) & ~on & ~m["hand"] & ~m["foot"] & ~m["hair"] & (body_[..., :3] @ kit.LUMA > 24)
    seen &= ~(m["face"] & (Y < 45 + shift(pose)[1]))
    for piece in patches(seen):
        rim = spread(piece) & ~piece
        if piece.sum() < 4 and (on & rim).sum() >= 0.6 * rim.sum():
            near = picture[rim & on]
            lit = near[:, :3].sum(1) > 0
            near = near[lit] if lit.sum() > 1 else near
            picture[piece] = near[np.argsort(near[:, :3] @ kit.LUMA)[len(near) // 4]]
    ground = ~((picture[..., 3] > 0) | (body_[..., 3] > 0))
    corner = np.zeros((64, 64), bool)
    corner[0, 0] = True
    if not pose[3]:
        for hole in patches(ground & ~flood(corner, ground)):
            if hole.sum() < 5:
                picture[hole] = (0, 0, 0, 255)
    return picture
