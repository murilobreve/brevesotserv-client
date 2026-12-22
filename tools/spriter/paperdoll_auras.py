"""Paper doll: the seal on the floor under a figure in Mythicus or Legendarius pieces.

Pixel art, one still picture for each theme of the rarity materials (rarity_doll.frag; "gold" for Legendarius) and
each of two sizes, by how many of those pieces he wears: a ring broken by four sparks, and the same with a second
ring inside. Drawn at one picture pixel to a sprite pixel, its centre at CENTRE.

    python3 tools/spriter/paperdoll_auras.py [out dir]      (modules/game_paperdolls/images)

Needs Pillow and numpy.
"""
import math
import os
import sys

import numpy as np
from PIL import Image

SIDE = 44
CENTRE = (SIDE - 1) / 2
RADIUS = 18.5
# dark, middle, light, brightest
RAMPS = {
    1: ((104, 14, 84), (204, 40, 130), (255, 104, 172), (255, 226, 216)),
    2: ((32, 34, 130), (62, 84, 214), (124, 150, 255), (214, 234, 255)),
    3: ((128, 14, 14), (206, 48, 18), (250, 112, 32), (255, 216, 104)),
    4: ((120, 70, 44), (190, 138, 70), (240, 204, 130), (255, 248, 226)),
    5: ((48, 92, 142), (96, 160, 206), (166, 224, 242), (244, 255, 255)),
    6: ((8, 92, 98), (18, 160, 146), (66, 232, 188), (204, 255, 236)),
    7: ((92, 0, 20), (172, 10, 36), (232, 44, 62), (255, 150, 136)),
    8: ((6, 76, 38), (14, 140, 66), (56, 210, 102), (196, 252, 150)),
    9: ((58, 34, 142), (112, 76, 232), (174, 138, 255), (236, 224, 255)),
    "gold": ((120, 52, 8), (190, 98, 14), (238, 158, 34), (255, 230, 130)),
}
# a prism: a colour of its own for each quarter
PRISM = RAMPS[1], RAMPS[3], RAMPS[6], RAMPS[9]


def seal(theme, size):
    out = np.zeros((SIDE, SIDE, 4), np.uint8)

    def ramp(x, y):
        return PRISM[(x > CENTRE) + 2 * (y > CENTRE)] if theme == 0 else RAMPS[theme]

    def ring(radius, gaps, wide, alpha):
        for y in range(SIDE):
            for x in range(SIDE):
                dx, dy = x - CENTRE, y - CENTRE
                turn = math.degrees(math.atan2(dy, dx)) % 90
                if abs(math.hypot(dx, dy) - radius) <= .5 and abs((turn - gaps + 45) % 90 - 45) > wide:
                    light = -(dx + dy) / (radius * 1.414)  # lit from the top left, as everything
                    out[y, x] = ramp(x, y)[2 if light > .45 else 1 if light > -.55 else 0] + (alpha,)

    def spark(x, y, reach):
        for j in range(-reach, reach + 1):
            for i in range(-reach, reach + 1):
                far = abs(i) + abs(j)
                if (i == 0 or j == 0 or far < reach) and far <= reach:
                    out[int(y + j), int(x + i)] = ramp(x, y)[3 if far == 0 else 2 if far < reach else 1] + (255,)

    if size == 2:
        ring(RADIUS - 5, 0, 16, 170)
    ring(RADIUS, 45, 17 if size == 1 else 13, 235)
    # on the diagonals, in the ring's gaps
    near, far = round(CENTRE - .5 - RADIUS * .7071), round(CENTRE + .5 + RADIUS * .7071)
    for x in (near, far):
        for y in (near, far):
            spark(x, y, 2)
    return Image.fromarray(out)


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "..", "modules", "game_paperdolls", "images")
    for theme in [0] + list(RAMPS):
        for size in (1, 2):
            seal(theme, size).save(os.path.join(out, "seal_%s_%d.png" % (theme, size)), optimize=True)


if __name__ == "__main__":
    main()
