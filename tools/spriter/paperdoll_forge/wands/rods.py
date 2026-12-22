"""The single wands, rods and staves, drawn by hand, pixel by pixel.

A drawing (rods_art.py) is an upright text grid: the tip on top, the shaft running down to the fist. The three ways come
from it by whole-pixel moves only, so that no pixel is ever mixed:
  east   each row slides right, one pixel every two rows (the wand points ahead and up);
  south  the east picture with x and y swapped, as in CipSoft's own outfits;
  north  each row slides left, one pixel every four rows.
Rows that must not slant (an orb, a skull) end in ' =' and move as one block; ' ~' marks a second block beside the first.
A drawing has U, for both ways, or its own grid for east (E, south follows it) and for north (N).

Letters: 12345, abcde, vwxyz, pqrst, FGHIJ are the tones, dark to light, of the drawing's first to fifth ramp; k is ink,
. is nothing. The last line of a grid holds one ^ under the left one of the two pixels of the shaft.
A shaft is a list of rows from the fist upward: '42*5' is five rows of two pixels, '5432' one row of four.
"""

import re

import numpy as np

import paperdoll_wardrobe_kit as kit

# the canvas of a picture; its middle is the middle of the fist
SIZE, FIST_AT = 80, 40
LETTERS = ("12345", "abcde", "vwxyz", "pqrst", "FGHIJ")
# height of the first shaft row above the middle of the fist
FIRST = 2
# rows of the foot that show below the fist: east; north, a `long` staff only
FOOT = 2, 4
SLIDE = {1: lambda h: h // 2, 0: lambda h: -(h // 4)}  # how far a row at height h stands from the fist


def palette(ramps):
    """letter -> colour"""
    table = {"k": (0, 0, 0)}
    for letters, ramp in zip(LETTERS, ramps):
        for ch, tone in zip(letters, ramp.split()):
            table[ch] = kit.rgb(tone)
    return table


def rows_of(shaft):
    """'42*5 5432' -> ['42', '42', '42', '42', '42', '5432']"""
    out = []
    for word in shaft.split():
        m = re.fullmatch(r"\(?([^*()]+(?: [^*()]+)*)\)?(?:\*(\d+))?", word)
        out += m[1].split(",") * int(m[2] or 1)
    return out


def grid_of(text):
    """text -> (rows from the top: letters and the block they move with, column of the axis)"""
    rows = [re.fullmatch(r"(\S*)\s*([=~]?)", r.rstrip()).groups() for r in text.strip("\n").split("\n")]
    mark = rows.pop()[0].index("^")
    return rows, mark


def slides(rows, top, slide):
    """how far each row stands from the fist: a block goes where the shaft would be a third of the way up it"""
    heights = [top + len(rows) - 1 - i for i in range(len(rows))]
    out = []
    for i, (_, block) in enumerate(rows):
        first = last = i
        while block and first and rows[first - 1][1] == block:
            first -= 1
        while block and last + 1 < len(rows) and rows[last + 1][1] == block:
            last += 1
        out.append(slide(heights[last] + (last - first + 1) // 3))
    return zip(rows, heights, out)


class Canvas:
    def __init__(self, table):
        self.table, self.a = table, np.zeros((SIZE, SIZE, 4), np.uint8)

    def row(self, text, x, h):
        """one row of letters; x is the column of its first letter from the fist's middle, h its height"""
        for i, ch in enumerate(text):
            if ch not in ". ":
                self.a[FIST_AT - h, FIST_AT + x + i] = (*self.table[ch], 255)


def foot_rows(art, way):
    """going north the arm hides the foot of a short wand: a lone coloured pixel at the hip would be all that
    is left of it"""
    return rows_of(art.get("foot", ""))[: FOOT[0] if way == 1 else FOOT[1] if art.get("long") else 0]


def upright(art, way, foot=True):
    """the east or north picture of a drawing"""
    c = Canvas(palette(art["ramps"]))
    slide = SLIDE[way]
    shaft = rows_of(art.get("shaft", ""))
    top = FIRST + len(shaft)
    for i, text in enumerate(foot_rows(art, way) if foot else ()):
        c.row(text, slide(-FIRST - i) - len(text) // 2, -FIRST - i)
    for i, text in enumerate(shaft):
        c.row(text, slide(FIRST + i) - len(text) // 2, FIRST + i)
    own = art.get("E" if way == 1 else "N")
    if own:  # drawn for this way: nothing slides any more
        rows, mark = grid_of(own)
        rows = [(r, "=") for r, _ in rows]
    elif "U" in art:
        rows, mark = grid_of(art["U"])
    else:
        rows, mark = [], 0
    for (r, _), h, x in slides(rows, top, slide if not own else lambda h: slide(top)):
        c.row(r, x - 1 - mark, h)
    return kit.outlined(c.a)


def picture(art, way):
    """way 0 north, 1 east, 2 south (its foot would lie on the chin)"""
    return upright(art, 1, foot=False).transpose(1, 0, 2) if way == 2 else upright(art, way)
