"""What is drawn by hand, pixel by pixel: fist weapons, thrown things and quivers.

A drawing is a text grid. '+' is the middle of the fist (or, for a quiver, the rim) and is the dark line between the
fingers; A a b c are the skin's tones, light to dark (a palette with a '+' of its own covers the hand: a glove), '#' is
ink, '.' is nothing, every other letter is a colour of the look's palette. The black outline is added here and never
written into a grid.

Only south and north are drawn. The body going east is the body going south with x and y swapped, and west is north
swapped, so a picture of the left hand going south, swapped, is the picture of the right hand going east (MEASURES.md,
section 1).
"""

from collections import namedtuple

from paperdoll_forge import hands
from paperdoll_wardrobe_kit import rgb

# the tones of every fist (hands.py), with one light pixel only: more of them shine under every chin
SKIN = {letter: hands.SKIN[tone] for letter, tone in zip("Aa+bc", "abdcc")}
Grid = namedtuple("Grid", "cells")  # {(x, y): letter}, measured from the fist


def grid(text):
    """reads a text grid; the '+' says where the origin is"""
    rows = [r.strip() for r in text.strip("\n").split("\n")]
    rows = [r for r in rows if r]
    ox, oy = next((r.index("+"), j) for j, r in enumerate(rows) if "+" in r)
    return Grid({(i - ox, j - oy): ch for j, r in enumerate(rows) for i, ch in enumerate(r) if ch != "."})


def leaning(text):
    """what stands upright leans to the upper left on the screen: an upright drawing laid on the diagonal. Its letters
    are a staggered lattice: the row says how far down the axis, the column how far across it, and every second letter of
    a row becomes a pixel, so a line of the drawing must be two letters thick to stay whole. The '|' at the end of a row
    marks the origin's row; the origin's column is the middle one"""
    rows = [r for r in text.strip("\n").split("\n") if r]
    at = next(j for j, r in enumerate(rows) if r.endswith("|"))
    rows = [r.rstrip("|") for r in rows]
    out = {}
    for j, r in enumerate(rows):
        for i, ch in enumerate(r):
            u, v = j - at, i - len(rows[at]) // 2
            if ch != "." and (u + v) % 2 == 0:
                out[(u + v) // 2, (u - v) // 2] = ch
    return Grid(out)


def palette(text):
    """'L d8dee4 D 505a64' -> {'L': (216, 222, 228), ...}"""
    w = text.split()
    return {k: rgb(v) for k, v in zip(w[::2], w[1::2])}


def swapped(g):
    """x and y change places: south becomes east, north becomes west"""
    return Grid({(y, x): ch for (x, y), ch in g.cells.items()})


def turned(g, pairs=""):
    """the right hand's drawing for the left hand: mirrored about the other diagonal, so that (-2, 1) becomes
    (-1, 2). The light must stay at the upper left: pairs 'LD Gg' say which tones change places"""
    change = {a: b for p in pairs.split() for a, b in (p, p[::-1])}
    hand = {(x, y): ch for (x, y), ch in g.cells.items() if max(abs(x), abs(y)) <= 1 and ch in SKIN}
    out = {(-y, -x): change.get(ch, ch) for (x, y), ch in g.cells.items() if ch not in SKIN}
    return Grid({**out, **hand})


def stamp(out, g, at, pal, body):
    """one drawing on the frame: outline round the thing, and round the fingers only where they leave the body
    or lie on the thing"""
    skin = lambda ch: ch in SKIN and ch not in pal
    H, W = out.shape[:2]
    ok = lambda x, y: 0 <= x < W and 0 <= y < H
    cells = {(x + at[0], y + at[1]): ch for (x, y), ch in g.cells.items()}
    for (x, y), ch in cells.items():
        for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if q not in cells and ok(*q) and (not skin(ch) or not body[q[1], q[0]] or out[q[1], q[0], 3]):
                out[q[1], q[0]] = (0, 0, 0, 255)
    for (x, y), ch in cells.items():
        if ok(x, y):
            c = (0, 0, 0) if ch == "#" else SKIN[ch] if skin(ch) else pal[ch]
            out[y, x] = (*c, 255)
    return out
