"""Held things and helmets that somebody painted over the doll: four standing pictures that take the place of the engine's.

<look>.png is what paperdoll_painted_held.py reads from a painted sheet, 256 x 128: above the thing going south, east, north
and west, in the doll's own pixels and where it is on the doll; below, in magenta, where the mannequin stood in front of it, so
that nobody knows what is there. <look>m.png shows the same on a mount, for things that are held another way there (bows). dyed.txt lends the pictures of one look to another whose icon is the same drawing in other
colours.

The engines (paperdoll_forge, paperdoll_atelier) still say how the thing moves. Their pictures of a held thing are a few
pictures moved by whole pixels, so for every pose it can be found out which of the standing ones it is and how far it has gone,
and the painted one goes the same way. From the engine's pictures also come the fingers over a grip, the shadow on the body and
what the mannequin hid. A helmet goes with the head.
"""

import functools
import glob
import os

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, label

import paperdoll_wardrobe_kit as kit
from paperdoll_atelier.mould import mould, shift
from paperdoll_atelier.painted import dyed
from paperdoll_forge import books, bows, hands, loose, wands, weapons
from paperdoll_forge.books import SKIN as BOOK_SKIN
from paperdoll_forge.weapons.weapon import Weapon
from paperdoll_wardrobe_kit import spread

HERE = os.path.dirname(os.path.abspath(__file__))
SHEET = (2, 1, 0, 3)  # the order of the ways in a file
HIDDEN = (255, 0, 255)
SKIN = {*hands.SKIN.values(), *BOOK_SKIN.values()}
INK = (8, 6, 6)
DARK = 40  # luma: below it a pixel is ink
ELSEWHERE = 0.35  # agreement: below it a painted picture is not where the engine has the thing


def _dyed():
    """dyed.txt: {look: the look whose pictures it takes}"""
    out = {}
    for line in open(HERE + "/dyed.txt", encoding="ascii"):
        if line.strip() and not line.startswith("#"):
            look, other = (int(part) for part in line.split("#")[0].split(":"))
            out[look] = other
    return out


DYED = _dyed()
_NAMES = {os.path.basename(path)[:-4] for path in glob.glob(HERE + "/[0-9]*.png")}
PAINTED = {int(name) for name in _NAMES if name.isdigit()}
MOUNTED = {int(name[:-1]) for name in _NAMES if name.endswith("m")}  # painted on a mount too
LOOKS = PAINTED | {look for look, other in DYED.items() if other in PAINTED}


def path_of(look, mounted=False):
    return f"{HERE}/{look}{'m' if mounted else ''}.png"


@functools.lru_cache(None)
def sheet(look, mounted=False):
    """{way: (the painted picture, the mask of what the mannequin hid)}"""
    data = np.asarray(Image.open(path_of(look, mounted)).convert("RGBA"))
    return {
        way: (data[:64, 64 * i : 64 * i + 64], data[64:, 64 * i : 64 * i + 64, 3] > 0) for i, way in enumerate(SHEET)
    }


# ------------------------------------------------------------------ the engine's pictures
def tones(picture, colours):
    """the pixels that have exactly one of these colours"""
    out = np.zeros((64, 64), bool)
    for colour in colours:
        out |= (picture[..., :3] == colour).all(-1)
    return out & (picture[..., 3] > 0)


def thing(picture):
    """the thing without fingers and shadow"""
    return (picture[..., 3] > 0) & ~tones(picture, SKIN) & ~tones(picture, [hands.SHADOW])


def moved(a, by):
    """a frame moved by whole pixels (x, y); what leaves it is lost"""
    dx, dy = (int(v) for v in by)
    out = np.zeros_like(a)
    out[max(dy, 0) : 64 + min(dy, 0), max(dx, 0) : 64 + min(dx, 0)] = a[
        max(-dy, 0) : 64 + min(-dy, 0), max(-dx, 0) : 64 + min(-dx, 0)
    ]
    return out


def mirrored(a):
    """seen in the body's diagonal, as east is south and west is north"""
    return a.swapaxes(0, 1)


def corners(mask):
    ys, xs = np.nonzero(mask)
    return np.array(((xs.min(), ys.min()), (xs.max(), ys.max())))


def distance(here, there, by_hand=False):
    """how far the picture `here` is from `there`, (x, y), and how much of it is found there, 0 to 1. Colours count too.
    by_hand: they are two holds of one thing, and only the fist is in the same place of both"""
    on, other = thing(here), thing(there)
    if not on.any() or not other.any():
        return (0, 0), 0.0
    a, b = corners(on), corners(other)
    best = (-1.0, 0, (0, 0))
    seen = set()
    bases = [[a[i, 0] - b[i, 0], a[j, 1] - b[j, 1]] for i in (0, 1) for j in (0, 1)]  # one corner at least is not cut off
    if by_hand:
        fists = [tones(picture, SKIN) for picture in (here, there)]
        if all(fist.any() for fist in fists):
            y, x = np.argwhere(fists[0]).mean(0) - np.argwhere(fists[1]).mean(0)
            bases = [[int(round(x)), int(round(y))]]
    for base in bases:
        for dx in range(base[0] - 1, base[0] + 2):
            for dy in range(base[1] - 1, base[1] + 2):
                if (dx, dy) in seen:
                    continue
                seen.add((dx, dy))
                gone, picture = moved(other, (dx, dy)), moved(there, (dx, dy))
                both = on & gone
                like = (np.abs(here[..., :3].astype(int) - picture[..., :3]).max(-1) < 6) & both
                found = (0.5 * both.sum() + 0.5 * like.sum()) / max(on.sum(), gone.sum())
                best = max(best, (round(float(found), 4), -abs(dx) - abs(dy), (dx, dy)))
    return best[2], best[0]


# ------------------------------------------------------------------ the four pictures, whole
def settled(picture, hidden, engine):
    """the painted picture where the engine has the thing: a sheet may have been drawn from an older one"""
    on, there = picture[..., 3] > 0, thing(engine)
    if not on.any() or not there.any():
        return (0, 0)
    reach, best = range(-4, 5), None
    for dy in reach:
        for dx in reach:
            seen = there & ~moved(hidden, (dx, dy))
            gone = moved(on, (dx, dy))
            score = 2 * (seen & gone).sum() - (gone & ~there).sum() - (seen & ~gone).sum() - 0.5 * (abs(dx) + abs(dy))
            best = max(best or (score, 0, 0), (score, dx, dy))
    return best[1:]


def agreement(picture, hidden, engine):
    """how much of the painted thing and the engine's lie on each other where both can be seen, 0 to 1"""
    by = settled(picture, hidden, engine)
    on, there = moved(picture, by)[..., 3] > 0, thing(engine) & ~moved(hidden, by)
    return (on & there).sum() / max((on | there).sum(), 1)


def closed(picture, look=None):
    """a black line where a painted pixel would end in the air; the string of a bow has none"""
    if look in bows.LOOKS:
        return picture
    out = picture.copy()
    on = out[..., 3] > 0
    light = on & (out[..., :3] @ kit.LUMA >= DARK)
    out[spread(light) & ~on] = (*INK, 255)
    return out


def whole(look, engine, mounted=False):
    """the four standing pictures without a hole: what the mannequin hid comes from the way that shows the same side in
    the mirror, or else from the engine's own picture"""
    stand = {way: engine[way, False, 0, mounted] for way in range(4)}
    out, hidden = {}, {}
    for way, (picture, hid) in sheet(look, mounted).items():
        by = settled(picture, hid, stand[way])
        out[way], hidden[way] = moved(picture, by), moved(hid, by)
    full = {}
    for way in range(4):
        there = thing(stand[way])
        if agreement(*sheet(look, mounted)[way], stand[way]) < ELSEWHERE:  # the sheet was drawn when it was held another way
            full[way] = np.where(there[..., None], stand[way], 0).astype(np.uint8)
            continue
        hole = hidden[way] & there & (out[way][..., 3] == 0)
        # the thing ends where the engine's does under the mannequin; one pixel round it a painted edge may go on
        picture = out[way].copy()
        for other in (3 - way, *(v for v in range(4) if v % 2 != way % 2 and v != 3 - way)):
            by, found = distance(stand[way], mirrored(stand[other]))
            if found > 0.6 and hole.any():
                lent = moved(mirrored(out[other]), by)
                mine = hole & (lent[..., 3] > 0)
                picture[mine] = lent[mine]
                hole &= ~mine
        picture[hole] = stand[way][hole]
        full[way] = closed(picture, look)
    return full


# ------------------------------------------------------------------ in a pose
def fingers(picture, engine, body, way, mounted):
    """the engine's fingers over the painted grip, as hands.fist lays them"""
    skin = tones(engine, SKIN)
    if not skin.any():
        return picture
    pieces, count = label(skin, np.ones((3, 3)))
    size = np.bincount(pieces.ravel())
    skin &= size[pieces] >= 4
    if not skin.any():
        return picture
    out, ink = picture.copy(), (engine[..., 3] > 0) & (engine[..., :3].max(-1) <= 24)
    beside = spread(skin) & ~skin
    on = out[..., 3] > 0
    paint = on & (out[..., :3] @ kit.LUMA >= DARK)
    out[beside & paint, :3] = (out[beside & paint][:, :3] * hands.UNDER_FINGERS).astype(np.uint8)
    out[beside & on & ~paint & (engine[..., 3] == 0)] = 0
    out[beside & ~on & ink] = (0, 0, 0, 255)
    out[skin] = engine[skin]
    if tones(engine, [hands.SHADOW]).any():
        ys, xs = np.nonzero(skin)
        at = round(xs.mean()), round(ys.mean())
        out = hands.shaded(out, body, at, hands.SHADOW_REACH.get((way, mounted), 0))
    return out


def without_pommel(picture, engine):
    """nothing hangs out behind the fist: going south it would do so under the chin"""
    skin, on = tones(engine, SKIN), thing(engine)
    if not skin.any() or not on.any():
        return picture
    fist = np.argwhere(skin).mean(0)
    along = np.argwhere(on).mean(0) - fist
    along /= max(np.hypot(*along), 1e-6)
    y, x = np.mgrid[:64, :64]
    behind = (y - fist[0]) * along[0] + (x - fist[1]) * along[1] < -1
    out = picture.copy()
    out[behind] = 0
    return out


def crumbs(picture, engine, least=5):
    """loose pieces of a few pixels go, but not a pommel under the fist"""
    fist = spread(tones(engine, SKIN), 3)
    pieces, count = label(picture[..., 3] > 0, np.ones((3, 3)))
    light = picture[..., :3] @ kit.LUMA >= DARK
    out = picture.copy()
    for i in range(1, count + 1):
        if ((pieces == i) & light).sum() < (2 if ((pieces == i) & light & fist).any() else least):
            out[pieces == i] = 0
    return out


def held(look, engine):
    """a held thing in its 72 poses"""
    stand, full = {way: engine[way, False, 0, False] for way in range(4)}, whole(look, engine)
    riding = {way: engine[way, False, 0, True] for way in range(4)}, whole(look, engine, True) if look in MOUNTED else None
    pole = look in weapons.LOOKS and Weapon(look).grid.pole
    west = (look in weapons.LOOKS and not pole) or look in wands.LOOKS
    out, gone = {}, {}
    for pose in kit.POSES:
        way, _, _, mounted = pose
        there = engine[pose]
        if not thing(there).any():
            out[pose], gone[pose] = there.copy(), np.zeros(2, int)
            continue
        if pole and way == 1 and mounted:  # here it stands up beside the face, as in no standing picture
            out[pose], gone[pose] = there.copy(), np.zeros(2, int)
            continue
        if mounted and riding[1]:
            (by, found), picture = distance(there, riding[0][way]), riding[1][way]
        else:
            (by, found), picture = distance(there, stand[way]), full[way]
        if found < 0.75 and not (mounted and riding[1]):  # another hold: in the saddle it may be the one that another way has on foot
            by, found = distance(there, stand[way], by_hand=True)
            others = [(v, turned) for v in range(4) for turned in (False, True) if (v, turned) != (way, False)]
            for v, turned in others:
                still = mirrored(stand[v]) if turned else stand[v]
                b, f = distance(there, still, by_hand=True)
                if f > found:
                    by, found, picture = b, f, mirrored(full[v]) if turned else full[v]
        body = kit.body(pose)[..., 3] > 0
        picture = moved(picture, by)
        if west and way == 2:
            picture = without_pommel(picture, there)
        elif way == 3 and west:  # guard and pommel are behind the head; over a low one they would peep out
            picture[~spread(thing(there), 1)] = 0
        if look in books.LOOKS and way in (0, 1):
            picture = books.cut(picture, body)
        picture = closed(crumbs(picture, there), look)
        if tones(there, SKIN).any():
            picture = fingers(picture, there, body, way, mounted)
        elif way in (2, 3) and tones(there, [hands.SHADOW]).any():
            picture = hands.contact(picture, body)
        out[pose], gone[pose] = hands.closed(picture), np.array(by)
    if west:  # going west the man is drawn over it: no crumbs beside him
        for mounted in (False, True):
            home = (3, False, 0, mounted)
            if thing(engine[home]).any() and not thing(engine[home])[30:, 30:].any():
                at = lambda pose: gone[pose]
                out |= loose.whole_walk(out.get, at, moved(full[3], gone[home]), mounted)
    return out


def worn(look, engine):
    """a helmet in its 72 poses: it goes with the head"""
    out = {}
    for pose in kit.POSES:
        way, *step = pose
        side = 2 if way in (1, 2) else 0
        by = np.subtract(shift((side, *step)), shift((side, False, 0, False)))
        by = by[::-1] if way in (1, 3) else by
        picture = moved(sheet(look)[way][0], by)
        m = mould((side, *step))
        hair = mirrored(m["hair"]) if way in (1, 3) else m["hair"]
        bare = hair & (picture[..., 3] == 0) & (engine[pose][..., 3] > 0)
        picture[bare] = (*INK, 255)
        out[pose] = hands.closed(closed(picture))
    return out


def frames(look, engine):
    """the painted pictures of a look in all poses. engine: the pictures its engine draws"""
    source = DYED.get(look, look) if look not in PAINTED else look
    out = (worn if kit.ITEMS[look][1] == "head" else held)(source, engine)
    if source == look:
        return out
    for pose, picture in out.items():
        skin = tones(picture, SKIN) | ((picture[..., 3] > 0) & (picture[..., :3] @ kit.LUMA < DARK / 2))  # and ink
        coloured = dyed(np.where(skin[..., None], 0, picture).astype(np.uint8), look, source)
        coloured[skin] = picture[skin]
        out[pose] = coloured
    return out
