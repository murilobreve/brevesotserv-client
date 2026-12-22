"""An item's text file, read: its options, its materials and its grids of characters. HOW_TO_DRAW.md tells the format."""

import os
import re

import numpy as np

import paperdoll_wardrobe_kit as kit
from paperdoll_atelier.mould import HERE, X, Y

GRIDS = ("south", "north", "east", "west")
# a material's letter -> the characters of its six tones, dark to light
LETTERS = {"A": "123456", "B": "abcdef", "C": "ghijkl", "D": "mnopqr", "E": "stuvwx"}
OPTIONS = {
    *("template", "name", "look", "slot", "painted", "dyed", "base", "cuff", "weave", "scales"),
    *("face", "hair"),
    *("sleeve", "arms", "gloves", "skirt"),
    *("thigh", "shin", "knee", "belt", "length", "kilt", "hang"),
    *("height", "shorten", "foot", "shaft", "toe", "strap", "plates", "wings", "tip", "claws", "gem", "eyes", "ears"),
}
SKIN = {"①": (240, 196, 148), "②": (208, 156, 106), "③": (152, 100, 60)}  # the body's own, for a bare forearm


class Item:
    """opt: the options; pal: {character: colour}; ramps: {letter: its colours}; grid: {name: 64 x 64 characters};
    warn: what was not understood"""

    def __init__(self, path):
        self.opt, self.ramps, self.grid, self.warn = {}, {}, {}, []
        self.pal = {"#": (0, 0, 0), **SKIN}
        self.read(path)
        self.name = self.opt.get("name", os.path.basename(path)[:-4].replace("_", " "))
        self.look = int(self.opt.get("look", kit.NAMES.get(self.name, 0)))
        self.slot = self.opt.get("slot") or (kit.ITEMS[self.look][1] if self.look in kit.ITEMS else "body")
        for g in self.grid.values():  # rings or scales over the flat tones of one material
            self.cloth(g)

    def read(self, path):
        """a template is read first; what the file says itself replaces it, 'south+:' only draws over it ('_' rubs out)"""
        lines = [line.rstrip("\n") for line in open(path, encoding="utf-8")]
        for line in lines:
            if line.startswith("template:"):
                self.read(f"{HERE}/templates/{line.split(':')[1].strip()}.txt")
                self.opt.pop("look", 0)
                self.opt.pop("name", 0)
        section = None
        for n, line in enumerate(lines, 1):
            if not line.strip() or line[0] == ";":
                continue
            option = re.match(r"([a-z_]+)(\+?):\s*(.*)$", line)
            if option:
                word, over, value = option.groups()
                value, section = value.split(" ;")[0].strip(), None
                if word == "palette":
                    section = "palette"
                elif word in GRIDS:
                    section = (self.grid.get(word) if over else None, int(value or 0))
                    if section[0] is None:
                        self.grid[word] = np.full((64, 64), ".")
                        section = (self.grid[word], section[1])
                elif word in OPTIONS:
                    self.opt[word] = value
                else:
                    self.warn.append(f"line {n}: no such option: {word}")
            elif section == "palette":
                sign, *colours = line.split(" ;")[0].split()
                colours = [kit.rgb(c) for c in colours]
                if sign in LETTERS:
                    self.ramps[sign] = colours
                    for i, ch in enumerate(LETTERS[sign]):
                        self.pal[ch] = colours[min(i, len(colours) - 1)]
                else:
                    self.pal[sign] = colours[0]
            elif section and re.match(r"\d\d ", line):
                g, left = section
                for x, ch in enumerate(line[3:], left):
                    if ch in ". ":
                        continue
                    if x <= 62:
                        g[int(line[:2]), x] = "." if ch == "_" else ch
                    elif ch != "#":
                        self.warn.append(f"line {n}: x {x} is beyond 62")
            else:
                self.warn.append(f"line {n} not understood: {line[:40]}")
        for name, g in self.grid.items():
            unknown = set(np.unique(g).tolist()) - set(self.pal) - {"."}
            if unknown:
                self.warn.append(f'{name}: characters without a colour: {" ".join(sorted(unknown))}')

    def cloth(self, g, mould=False):
        """weave: A (chain) or A/B (a chessboard of two materials); scales: A. mould: g has a mould's flat tones, so the
        light ones are worked too"""
        checks = (X + Y) % 2 == 0
        if self.opt.get("weave"):
            first, _, second = self.opt["weave"].partition("/")
            tones = LETTERS[first[0]]
            if second:  # B-1: the second one a tone darker
                old, other, darker = g.copy(), LETTERS[second[0]], int(second[1:] or 0)
                for i, ch in enumerate(tones):
                    g[(old == ch) & checks] = other[int(np.clip(i + darker, 0, 5))]
            else:  # rings glint on the lit side only; the shade stays calm
                for t in (4, 5) if mould else (4,):
                    g[(g == tones[t - 1]) & checks] = tones[t - 2]
        if self.opt.get("scales"):
            tones = LETTERS[self.opt["scales"][0]]
            for t in (2, 3, 4, 5):
                m = g == tones[t - 1]
                g[m & (Y % 2 == 1) & ((X + Y // 2) % 2 == 0)] = tones[t - 2]
                if t in (3, 4):
                    g[m & (Y % 4 == 0) & ((X + Y // 2) % 4 == 0)] = tones[t]
        return g

    def mat(self, key, tone, default="A"):
        """option 'B-1' and tone 1..6 -> character; None when the option is off"""
        value = self.opt.get(key, default) or default
        if len(value) == 1 and value in self.pal and value not in LETTERS:
            return value  # a single colour (* + @ ...)
        material = re.match(r"([A-E])([+-]\d)?$", value)
        return LETTERS[material[1]][int(np.clip(tone + int(material[2] or 0), 1, 6)) - 1] if material else None

    def has(self, key):
        """is this option on"""
        return self.mat(key, 3, "-") is not None

    def skirt(self, way):
        """none, knee or long; 'none/long': another one from behind"""
        south, _, north = self.opt.get("skirt", "none").partition("/")
        return (north or south if way != 2 else south).strip()


# ------------------------------------------------------------------ grids of characters
def empty():
    return np.full((64, 64), ".")


def coloured(g):
    """the pixels that are neither empty nor ink"""
    return np.isin(g, [".", "#"], invert=True)


def letter(ch):
    """the material a character belongs to; a single colour is its own"""
    return next((name for name, tones in LETTERS.items() if ch in tones), ch)


def darker(ch, most):
    """the same material in a tone of at most `most` (0 the darkest); None for a single colour"""
    tones = LETTERS.get(letter(ch))
    return tones and tones[min(tones.index(ch), most)]


def commonest(signs):
    """the sign there is most of; when several are equal, the first of them"""
    return max(dict.fromkeys(signs), key=signs.count)


def coat(item, g, mask, tone, key, default="A", add=0):
    """colours the mask with a material, following the mould's tones"""
    for t in range(1, 6):
        ch = item.mat(key, t + add, default)
        if ch:
            g[mask & (tone == t)] = ch
    return g


def moved(g, dx, dy):
    out = empty()
    ys, xs = np.nonzero(g != ".")
    y, x = ys + dy, xs + dx
    k = (y >= 0) & (y < 64) & (x >= 0) & (x < 64)
    out[y[k], x[k]] = g[ys[k], xs[k]]
    return out


def lay(under, g, where=True):
    """g over what is there already"""
    return np.where((g != ".") & where, g, under)
