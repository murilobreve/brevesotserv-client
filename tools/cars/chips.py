#!/usr/bin/env python3
"""The little pictures of the car workshop's window (modules/game_cars/images),
painted with the colours of modules/game_cars/cars.lua: a ball for each paint and
a wheel for each rim, one strip each (the first wheel is the factory's).

    python3 tools/cars/chips.py
"""
import json
import os
import subprocess

import numpy as np
from PIL import Image

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
MODULE = os.path.join(ROOT, "modules", "game_cars")
CELL, OVER = 40, 18  # drawn on 40 x 40, painted this many times larger, then brought down

LUA = """
dofile(arg[1])
local function list(looks)
    local out = {}
    for i, look in ipairs(looks) do
        out[i] = '["' .. table.concat(Cars.stops(look[3]), '","') .. '","' .. (look[4] or '') .. '"]'
    end
    return '[' .. table.concat(out, ',') .. ']'
end
print('{"paints":' .. list(Cars.paints) .. ',"wheels":' .. list(Cars.wheels) .. ',"silver":"' .. table.concat(Cars.stops('b9c0c9'), ' ') .. '"}')
"""


def looks():
    script = os.path.join("/tmp", "cars_chips_%d.lua" % os.getpid())
    with open(script, "w") as file:
        file.write(LUA)
    try:
        return json.loads(subprocess.check_output(["luajit", script, os.path.join(MODULE, "cars.lua")]))
    finally:
        os.remove(script)


def rgb(text):
    return [int(text[i:i + 2], 16) for i in (0, 2, 4)]


def ramp(stops, light):
    """the colour of each light (0 to 1) of a list of stops, as carskins.cpp reads it"""
    table = np.array([rgb(stop) for stop in stops], float)
    at = np.linspace(0, 1, len(table))
    return np.stack([np.interp(light, at, table[:, c]) for c in range(3)], -1)


def grid():
    size = CELL * OVER
    axis = (np.arange(size) + .5) / OVER - CELL / 2
    return np.meshgrid(axis, axis)


def small(colour, alpha, cell):
    over = CELL * OVER // cell
    picture = np.dstack([np.clip(colour, 0, 255), np.clip(alpha, 0, 1) * 255])
    solid = picture[..., 3:] / 255
    # (the average is of what is seen, so an edge keeps its colour)
    mix = (picture[..., :3] * solid).reshape(cell, over, cell, over, 3).mean((1, 3))
    cover = solid.reshape(cell, over, cell, over, 1).mean((1, 3))
    out = np.dstack([mix / np.maximum(cover, 1e-6), cover * 255])
    return Image.fromarray(out.round().astype(np.uint8), "RGBA")


def ball(stops):
    x, y = grid()
    radius = 16.5
    far = np.hypot(x, y)
    z = np.sqrt(np.clip(1 - (far / radius) ** 2, 0, 1))
    normal = np.stack([x / radius, y / radius, z], -1)
    lamp = np.array([-.5, -.62, .6])
    lamp /= np.linalg.norm(lamp)
    facing = normal @ lamp
    light = .17 + .5 * np.clip(facing, 0, 1) + .55 * np.clip(facing, 0, 1) ** 14
    # the ground, seen again in the lower side of a polished thing
    light += .13 * np.clip(-facing, 0, 1)
    colour = ramp(stops, np.clip(light, 0, 1))
    rim = far > radius
    colour[rim] = 8
    return small(colour, far <= radius + 1.4, 48)


def wheel(stops, wall):
    x, y = grid()
    far, angle = np.hypot(x, y), np.arctan2(y, x)
    lit = np.clip((-x - y) / (np.maximum(far, 1e-6) * 1.4142), -1, 1)
    colour = np.empty(x.shape + (3,))
    colour[:] = (30, 31, 34)
    colour += (lit * 14 * (far > 12))[..., None]
    if wall:
        band = (far > 12.6) & (far < 15.6)
        colour[band] = np.array(rgb(wall)) * .93
    hole = far < 11.4
    colour[hole] = (13, 13, 15)
    # five spokes, a lip and a hub
    turn = (angle + np.pi / 2) % (2 * np.pi / 5) - np.pi / 5
    turn = np.abs(np.abs(turn) - np.pi / 5)
    spoke = (np.sin(turn) * far < 2.0 + far * .045) & (far < 10.5)
    light = .5 + .2 * lit
    rim = spoke | ((far > 9.6) & (far < 11.6)) | (far < 3.4)
    light = np.where((far > 9.6), .55 + .32 * lit, light)
    light = np.where(far < 3.4, .62 - .2 * lit, light)
    light = np.where(far < 1.3, .2, light)
    painted = ramp(stops, np.clip(light, 0, 1))
    colour[rim] = painted[rim]
    colour[(far > 11.6) & (far < 12.1)] = (10, 10, 12)
    colour[far > 17.4] = 8
    return small(colour, far <= 18.6, 72)


def strip(cells, name):
    size = cells[0].width
    out = Image.new("RGBA", (size * len(cells), size))
    for index, cell in enumerate(cells):
        out.paste(cell, (index * size, 0))
    out.save(os.path.join(MODULE, "images", name + ".png"), optimize=True)


def main():
    all_looks = looks()
    silver = all_looks["silver"].split()
    strip([ball(paint[:-1]) for paint in all_looks["paints"]], "paints")
    strip([wheel(silver, "")] + [wheel(look[:-1], look[-1]) for look in all_looks["wheels"]], "wheels")


if __name__ == "__main__":
    main()
