"""A weapon as a drawing on squares: rows from the tip to the butt, columns from its back (left) to its leading edge
(right). Each comes from a text file, drawings/<look>_<name>.txt; HOW_TO_DRAW.md tells its format.
"""

import glob
import os
import re

import numpy as np

from paperdoll_wardrobe_kit import rgb

HERE = os.path.dirname(os.path.abspath(__file__))
INK, EMPTY = "#", ". "


class Grid:
    """squares: colour numbers (-1 empty), colours: what they are, heavy: numbers that never lose a pixel, fist: a
    row, axis: a column (.5 between two)"""

    def __init__(self, squares, colours, fist, axis, options, heavy):
        self.squares, self.colours = squares, np.asarray(colours, np.uint8)
        self.fist, self.axis, self.options, self.heavy = fist, axis, options, heavy
        self.pole = options.get("pole") == "yes"


def path_of(look):
    """the drawing of a look"""
    found = glob.glob(f"{HERE}/drawings/{look}_*.txt")
    if len(found) != 1:
        raise ValueError(f"{len(found)} drawings of look {look} in weapons/drawings")
    return found[0]


def parse(path):
    """a file -> (options, colours, rows, fist, axis); rows is empty when the file borrows another one's"""
    options, colours, rows, fist, axis, inside = {}, {}, [], None, None, False
    for n, line in enumerate(open(path, encoding="utf-8"), 1):
        s = line.rstrip()
        if not inside:
            s = s.strip()
            if not s or s.startswith("//"):
                continue
            colour = re.fullmatch(r"(\S) = ([0-9a-fA-F]{6})( *!)?( .*)?", s)
            option = re.fullmatch(r"(\w+): *(.*)", s)
            if colour:
                colours[colour[1]] = rgb(colour[2]), bool(colour[3])
            elif not option:
                raise ValueError(
                    f"{os.path.basename(path)} line {n}: neither a colour (a = ffcc33) nor an option"
                    f" (pole: yes): {s!r}"
                )
            elif option[1] == "grid":
                inside = True
            else:
                options[option[1]] = option[2]
        elif "^" in s and set(s) <= set(" .^"):
            marks = [i for i, c in enumerate(s) if c == "^"]
            axis = sum(marks) / len(marks)
        elif s:
            row = re.fullmatch(r"(.*?)(?: +x(\d+))?( +<)?", s)
            if row[3]:
                fist = len(rows)
            rows += [row[1]] * int(row[2] or 1)
    if rows and (fist is None or axis is None):
        raise ValueError(
            f'{os.path.basename(path)}: the grid needs one row that ends in " <" (the fist) and one line with ^'
            " under the middle of the haft"
        )
    return options, colours, rows, fist, axis


def read(look):
    """the drawing of a look as a Grid"""
    path = path_of(look)
    options, colours, rows, fist, axis = parse(path)
    if "like" in options:
        base = parse(path_of(int(options["like"])))
        options, colours = {**base[0], **options}, {**base[1], **colours}
        if not rows:
            rows, fist, axis = base[2:]
    if not rows:
        raise ValueError(f"{os.path.basename(path)}: no grid, and no other look it is like")
    colours.setdefault(INK, ((0, 0, 0), False))
    signs = list(colours)
    squares = np.full((len(rows), max(map(len, rows))), -1)
    for i, row in enumerate(rows):
        for j, sign in enumerate(row):
            if sign in EMPTY:
                continue
            if sign not in colours:
                raise ValueError(
                    f'{os.path.basename(path)}: the colour "{sign}" (grid row {i + 1}) is not in the list'
                )
            squares[i, j] = signs.index(sign)
    if options.get("flip") == "yes":
        squares, axis = squares[:, ::-1], squares.shape[1] - 1 - axis
    heavy = [i for i, sign in enumerate(signs) if colours[sign][1]]
    return Grid(squares, [colours[sign][0] for sign in signs], fist, axis, options, heavy)
