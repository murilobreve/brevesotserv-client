"""Families of wands, rods and staves: one drawing each, a palette for every look. The drawings live in wands.txt:

    design <name>
    look <number> a=<hex> b=<hex> ...   one look: a letter per tone ('_' = none); `look 2 = 1 a=...` starts from look 1
    way U shaft -3 17 sS                the drawing and its shaft: from row -3 to row 17, light tone s, dark tone S
    23|.....ab                          a row: its height over the fist, then the pixels ('.' see through, '_' cut away)

A drawing is upright; characters 8 and 9 of a row are the shaft. The ways come from it by whole-pixel moves of whole
rows, so no pixel is ever mixed: east the rows slide one pixel to the right every EAST rows, north one to the left every
NORTH; `rigid 14 23` moves those rows as one block going north, `heads 10-16 18-25` two blocks going east (`18-25/4`: a
block that itself leans one pixel in four) and `low 2` lets them sit two rows lower there, clear of the visor;
`foot 6 11`: see FOOT. South is east with x and y swapped (MEASURES.md, section 1), without the end behind the fist.
`way E` or `way N` instead of U: a drawing for that way only.
"""

import os
import re

import numpy as np

import paperdoll_wardrobe_kit as kit

HERE = os.path.dirname(os.path.abspath(__file__))
AXIS, MIDDLE, EAST, NORTH = 8, 40, 2, 4
WIDEST = 12  # east nothing may stand further right of the fist: the frame ends there in the widest step
# the shaft's light pixel lies one left of the fist's middle: it buys the heads a pixel of the frame
GRIP = -1
FOOT = 7, 10  # east the end under the fist keeps these columns: a wide one lies there like a shoe


def read(path):
    """-> {design: ({way: (options, rows)}, {look: palette})}"""
    out, now, way = {}, None, None
    for text in open(path, encoding="utf-8"):
        text = text.split("#")[0].rstrip()
        if not text:
            continue
        if "|" in text:
            n, row = text.split("|")
            now[0][way][1].append((int(n), row))
            continue
        w = text.split()
        after = lambda key, k: w[w.index(key) + 1 : w.index(key) + 1 + k]
        if w[0] == "design":
            now = out[w[1]] = ({}, {})
        elif w[0] == "look":
            base = dict(now[1][int(w[3])]) if w[2] == "=" else {}
            base.update(p.split("=") for p in w[2:] if "=" in p[1:])
            now[1][int(w[1])] = base
        elif w[0] == "way":
            o = {}
            way = w[1]
            now[0][way] = (o, [])
            if "shaft" in w:
                a, b, tones = after("shaft", 3)
                o["shaft"] = int(a), int(b), tones
            if "rigid" in w:
                o["rigid"] = tuple(map(int, after("rigid", 2)))
            if "low" in w:
                o["low"] = int(after("low", 1)[0])
            if "foot" in w:
                o["foot"] = tuple(map(int, after("foot", 2)))
            if "heads" in w:
                o["heads"] = [
                    tuple(map(int, re.split("[-/]", h)))
                    for h in w[w.index("heads") + 1 :]
                    if re.fullmatch(r"\d+-\d+(/\d+)?", h)
                ]
        else:
            raise ValueError(text)
    return out


def heads(view):
    """{row: how far it slides going east} for the heads: each moves as one block, as far as the shaft under
    it unless the frame ends before"""
    opts, rows = view
    out = {}
    for lo, hi, *lean in opts.get("heads", ()):
        over = lambda n: (n - lo) // lean[0] if lean else 0
        room = min(WIDEST - (len(r.rstrip(". ")) - 1 - AXIS) - over(n) for n, r in rows if lo <= n <= hi)
        base = min(room, GRIP + (lo if lean else lo + (hi - lo) // 4) // EAST)
        out.update({n: base + over(n) for n in range(lo, hi + 1)})
    return out


def cells(view, way):
    """{(x, height): letter} of a drawing going north ('N') or east ('E'), seen from the fist"""
    opts, rows = view
    out = {}
    lo, hi = opts.get("rigid", (1, 0))
    foot = opts.get("foot", FOOT)
    own = heads(view)
    low = opts.get("low", 0) if way == "E" else 0
    north = lambda n: GRIP - (lo + (hi - lo) // 3 if lo <= n <= hi else n) // NORTH
    slide = north if way == "N" else lambda n: own.get(n, GRIP + n // EAST)
    if "shaft" in opts:
        a, b, tones = opts["shaft"]
        out = {(slide(n) + i, n): ch for n in range(a, b + 1 - low) for i, ch in enumerate(tones)}
    for n, row in sorted(rows, key=lambda r: r[0]):
        for i, ch in enumerate(row):
            if way == "E" and n < 0 and not foot[0] <= i <= foot[1]:
                continue
            p = slide(n) - AXIS + i, n - (low if n in own else 0)
            if ch == "_":
                out.pop(p, None)
            elif ch not in ". ":
                out[p] = ch
    return out


def picture(view, palette, way):
    """one view on a canvas whose middle is the fist, with its outline"""
    a = np.zeros((2 * MIDDLE, 2 * MIDDLE, 4), np.uint8)
    for (x, n), ch in cells(view, way).items():
        h = palette[ch]
        if h != "_":
            a[MIDDLE - n, MIDDLE + x] = (*kit.rgb(h), 255)
    return kit.outlined(a)


def south(east):
    """x and y swapped; the end behind the fist would lie on the face and is left out"""
    a = east.transpose(1, 0, 2).copy()
    a[:, MIDDLE + 2 :] = 0
    e = a[:, MIDDLE + 1]
    e[e[:, 3] > 0, :3] = 0
    return a


DESIGNS = read(os.path.join(HERE, "wands.txt"))
OF = {look: name for name, (_, looks) in DESIGNS.items() for look in looks}


def drawn(look, way):
    """the item's picture going north (0), east (1) or south (2)"""
    views, looks = DESIGNS[OF[look]]
    w = "N" if way == 0 else "E"
    a = picture(views.get(w, views.get("U")), looks[look], w)
    return south(a) if way == 2 else a
