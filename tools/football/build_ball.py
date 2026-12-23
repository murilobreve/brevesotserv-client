"""The football event's ball, rolling: modules/game_minigame/images/ball.png, a
sheet of 8 rows (the way it rolls: east, south-east, south, ... clockwise) by
12 columns (a whole turn), 24 x 24 each, and its shadow, shadow.png.

    python3 tools/football/build_ball.py modules/game_minigame/images

A white ball with the twelve black spots of the classic one, turned as a
sphere turns and drawn small, with a hard outline as the game's sprites have.
"""
import math
import os
import sys

from PIL import Image, ImageDraw

OUT = sys.argv[1]
CELL, RADIUS, TURNS, WAYS = 24, 5.6, 12, 8

# the corners of an icosahedron: where the spots are
GOLD = (1 + 5 ** 0.5) / 2
SPOTS = []
for a in (-1, 1):
    for b in (-GOLD, GOLD):
        SPOTS += [(0, a, b), (a, b, 0), (b, 0, a)]
SPOTS = [tuple(c / math.sqrt(1 + GOLD * GOLD) for c in spot) for spot in SPOTS]


def turned(point, angle, way):
    """the point of the resting ball that is seen at `point` after rolling by `angle` toward `way`"""
    x, y, z = point
    along, across = x * math.cos(way) + y * math.sin(way), -x * math.sin(way) + y * math.cos(way)
    c, s = math.cos(-angle), math.sin(-angle)
    along, z = along * c + z * s, -along * s + z * c
    return along * math.cos(way) - across * math.sin(way), along * math.sin(way) + across * math.cos(way), z


def ball(angle, way):
    cell = Image.new("RGBA", (CELL, CELL))
    middle = CELL / 2
    for py in range(CELL):
        for px in range(CELL):
            x, y = (px + 0.5 - middle) / RADIUS, (py + 0.5 - middle) / RADIUS
            r = math.hypot(x, y)
            if r > 1.17:
                continue
            if r > 0.98:
                cell.putpixel((px, py), (18, 16, 18, 255))
                continue
            z = math.sqrt(max(0, 1 - r * r))
            light = max(0, -0.5 * x - 0.62 * y + 0.6 * z)
            spot = turned((x, y, z), angle, way)
            near = max(sum(a * b for a, b in zip(spot, other)) for other in SPOTS)
            if near > 0.925:
                tone = 34 + 30 * light
                color = (tone, tone, tone + 6)
            else:
                tone = 150 + 105 * min(1, light * 1.15)
                color = (tone, tone, min(255, tone + 4))
            cell.putpixel((px, py), tuple(int(c) for c in color) + (255,))
    return cell


sheet = Image.new("RGBA", (CELL * TURNS, CELL * WAYS))
for row in range(WAYS):
    for column in range(TURNS):
        sheet.paste(ball(column * 2 * math.pi / TURNS, row * math.pi / 4), (column * CELL, row * CELL))
os.makedirs(OUT, exist_ok=True)
sheet.save(os.path.join(OUT, "ball.png"), optimize=True)
big = Image.new("RGBA", (CELL * 4, CELL * 4))
ImageDraw.Draw(big).ellipse([28, 38, 68, 58], fill=(0, 0, 0, 110))
big.resize((CELL, CELL), Image.LANCZOS).save(os.path.join(OUT, "shadow.png"), optimize=True)
print("ball.png", sheet.size)
