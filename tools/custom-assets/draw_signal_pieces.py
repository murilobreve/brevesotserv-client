"""The three pieces of Doutor Elias' antenna (the quest A Segunda Mensagem), 32x32 with four phases of their light:
the iron (a broken length of the antenna, red), the glass (a shard of its lens, blue) and the voice (the recorder
Unidade 12 kept, green). Drawn here pixel by pixel, no picture is read: one dark steel for the three, a dark outline
all round and light from the top left, as the game's own items.

  python3 draw_signal_pieces.py out.png        a sheet to look at

build_signal_pieces.py puts them in the pack. The light pulses once and rests: how many times a piece beeps is drawn
for each character, so the picture may not seem to say it.
"""
import sys

import numpy as np
from PIL import Image, ImageDraw

INK = (10, 10, 14)
STEEL = [(26, 29, 37), (46, 51, 62), (72, 79, 92), (108, 117, 131), (156, 166, 179), (218, 225, 233)]
RUST = [(74, 42, 26), (112, 66, 38)]
RED = [(66, 10, 10), (140, 22, 16), (228, 50, 30), (255, 146, 92), (255, 232, 200)]
BLUE = [(8, 30, 74), (16, 72, 146), (36, 132, 206), (104, 204, 246), (222, 250, 255)]
GREEN = [(8, 40, 22), (14, 88, 40), (40, 170, 64), (118, 240, 110), (226, 255, 206)]
# how lit each phase is, and for how long (ms)
PHASES = [(0.0, 900), (0.5, 130), (1.0, 330), (0.5, 170)]


class Canvas:
    def __init__(self):
        self.a = np.zeros((32, 32, 4), np.uint8)

    def dot(self, x, y, colour):
        if 0 <= x < 32 and 0 <= y < 32:
            self.a[y, x] = (*colour, 255)

    def dots(self, colour, *spots):
        for x, y in spots:
            self.dot(x, y, colour)

    def shape(self, points, colour):
        mask = Image.new('1', (32, 32))
        ImageDraw.Draw(mask).polygon(points, fill=1)
        self.a[np.array(mask)] = (*colour, 255)

    def outline(self):
        solid = self.a[..., 3] > 0
        near = np.zeros_like(solid)
        near[1:] |= solid[:-1]
        near[:-1] |= solid[1:]
        near[:, 1:] |= solid[:, :-1]
        near[:, :-1] |= solid[:, 1:]
        self.a[near & ~solid] = (*INK, 255)

    def picture(self):
        return Image.fromarray(self.a)


def tone(ramp, t):
    """The colour of `ramp` (dark to bright) at t, 0 to 1, with no colour in between: pixel art has few."""
    return ramp[int(np.clip(round(t * (len(ramp) - 1)), 0, len(ramp) - 1))]


def lamp(c, x, y, ramp, lit):
    """A round lamp of 5 pixels in its steel ring."""
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            if abs(dx) + abs(dy) < 4:
                far = np.hypot(dx + .7, dy + .7)
                c.dot(x + dx, y + dy, tone(ramp, .30 + .62 * lit - far * (.17 - .05 * lit)))
    c.dot(x - 1, y - 1, tone(ramp, .62 + .38 * lit))


def iron(lit):
    c = Canvas()
    # the ribs, across the boom: the longest at the foot, the middle one snapped on a side, the last one bent
    for at, up, down in ((5, 6, 6), (10, 5, 2), (15, 4, 4)):
        x, y = 5 + at, 27 - at
        for side, reach in ((-1, up), (1, down)):
            for n in range(1, reach + 2):
                bright = 4 if side < 0 else 3
                c.dot(x + side * n, y + side * n, STEEL[bright if n < reach else bright - 1])
                c.dot(x + side * n + 1, y + side * n, STEEL[2 if side < 0 else 1])
    # the boom, three pixels thick, lit on its upper side
    for n in range(0, 19):
        x, y = 5 + n, 27 - n
        c.dot(x - 1, y, STEEL[4 if n % 5 else 5])
        c.dot(x, y, STEEL[3])
        c.dot(x, y + 1, STEEL[2])
        c.dot(x + 1, y + 1, STEEL[1])
    # what holds each rib
    for at in (5, 10, 15):
        x, y = 5 + at, 27 - at
        c.dots(STEEL[5], (x - 1, y), (x, y - 1))
        c.dots(STEEL[3], (x, y))
        c.dots(STEEL[1], (x + 1, y + 1), (x, y + 1))
    # where it was torn off, and the rust of a golem's belly
    c.dots(RUST[1], (4, 27), (5, 28), (7, 25), (12, 21), (17, 15))
    c.dots(RUST[0], (5, 27), (6, 27), (6, 28), (8, 26), (13, 21))
    c.dots(STEEL[4], (3, 28), (4, 29))
    lamp(c, 25, 6, RED, lit)
    c.outline()
    return c.picture()


def glass(lit):
    c = Canvas()
    glow = .16 * lit
    # the shard, facet by facet round its heart: long points where it broke, hollows between them
    heart = (15, 16)
    edge = [(10, 7), (13, 10), (19, 2), (20, 9), (27, 8), (23, 15), (25, 21), (18, 21), (14, 27), (7, 19), (8, 13)]
    light = [.74, .92, .62, .82, .44, .50, .22, .30, .24, .52, .66]
    for n, start in enumerate(edge):
        c.shape([start, edge[(n + 1) % len(edge)], heart], tone(BLUE, light[n] * .82 + glow))
    # the edges between them catch the light
    for n, start in enumerate(edge):
        steps = 12
        for s in range(3, steps):
            x = round(heart[0] + (start[0] - heart[0]) * s / steps)
            y = round(heart[1] + (start[1] - heart[1]) * s / steps)
            c.dot(x, y, tone(BLUE, light[n] * .8 + .2 + glow))
    # its heart is the light itself
    reach = 3 + 2.2 * lit
    for y in range(32):
        for x in range(32):
            far = np.hypot(x - heart[0], y - heart[1])
            if far < reach and c.a[y, x, 3]:
                c.dot(x, y, tone(BLUE, 1.12 - far / reach * (.62 - .2 * lit) - .18 * (1 - lit)))
    # a glint down its longest point, and one on the point beside it
    c.dots(BLUE[4], (18, 4), (18, 5), (17, 6), (17, 7), (16, 8), (24, 9), (23, 9), (10, 9), (10, 10))
    # the claw of steel that held the lens
    for x, y, s in ((5, 17, 4), (5, 18, 4), (6, 19, 4), (6, 20, 3), (7, 21, 4), (8, 22, 3), (9, 23, 4), (10, 24, 3), (11, 25, 3), (12, 26, 3), (13, 27, 2),
                    (6, 18, 3), (7, 19, 3), (7, 20, 2), (8, 21, 3), (9, 22, 2), (10, 23, 2), (11, 24, 2), (12, 25, 2), (13, 26, 1), (6, 17, 3), (14, 27, 1),
                    (5, 21, 2), (6, 22, 2), (7, 23, 2), (8, 24, 2), (9, 25, 1), (10, 26, 1), (11, 27, 1), (6, 21, 3), (7, 22, 3), (8, 23, 3), (9, 24, 3), (10, 25, 2), (11, 26, 2), (12, 27, 2)):
        c.dot(x, y, STEEL[s])
    c.dots(STEEL[5], (6, 19), (9, 23))
    c.dots(STEEL[0], (7, 21), (10, 25))
    c.outline()
    return c.picture()


# how tall each bar of the voice is on the little screen, by phase
WAVE = [(0, 0, 0, 0), (1, 2, 1, 0), (1, 3, 2, 3), (0, 2, 3, 1)]


def voice(lit, phase):
    c = Canvas()
    # the box: its front, its lid and its right side
    c.shape([(4, 13), (22, 13), (22, 26), (4, 26)], STEEL[2])
    c.shape([(4, 12), (8, 8), (26, 8), (22, 12)], STEEL[4])
    c.shape([(23, 12), (27, 8), (27, 21), (23, 25)], STEEL[1])
    for x in range(4, 23):
        c.dot(x, 13, STEEL[4])
        c.dot(x, 26, STEEL[1])
    for y in range(13, 27):
        c.dot(4, y, STEEL[3])
        c.dot(22, y, STEEL[3])
    for n in range(4):
        c.dot(5 + n, 11 - n, STEEL[5])
    for x in range(9, 26):
        c.dot(x, 8, STEEL[5])
    # the mouth: a round grille
    for y in range(32):
        for x in range(32):
            far = np.hypot(x - 9, y - 19.5)
            if far < 4.1:
                c.dot(x, y, STEEL[0] if (x + y) % 2 else STEEL[3])
            if 3.3 < far < 4.3 and x > 4:
                c.dot(x, y, STEEL[4 if x + y < 28 else 1])
    # the screen with the voice in it
    for y in range(15, 24):
        for x in range(13, 22):
            c.dot(x, y, INK if 15 < y < 23 and 13 < x < 21 else STEEL[1 if y == 15 or x == 13 else 3])
    for n, tall in enumerate(WAVE[phase]):
        for y in range(19 - tall, 20 + tall):
            c.dot(14 + 2 * n, y, tone(GREEN, .55 + .45 * lit - abs(y - 19) * .1))
    for x in (15, 17, 19):
        c.dot(x, 19, GREEN[1])
    # screws, rust, and the wire it was torn from
    c.dots(STEEL[5], (5, 25), (21, 25))
    c.dots(RUST[1], (12, 25), (13, 25), (25, 17), (24, 22))
    c.dots(RUST[0], (14, 25), (25, 18), (26, 12))
    c.dots(STEEL[3], (13, 7), (13, 6), (12, 5), (12, 4), (11, 3))
    c.dots(STEEL[1], (14, 7), (14, 6), (13, 5), (13, 4), (12, 3))
    lamp(c, 20, 8, GREEN, lit)
    c.outline()
    return c.picture()


def pictures():
    """{name: its four phases}, in the order of the reactor's sockets."""
    return {
        'iron': [iron(lit) for lit, _ in PHASES],
        'glass': [glass(lit) for lit, _ in PHASES],
        'voice': [voice(lit, n) for n, (lit, _) in enumerate(PHASES)],
    }


def sheet(out):
    pics = list(pictures().values())
    img = Image.new('RGBA', (4 * 264 + 8, 3 * 264 + 60), (62, 62, 62, 255))
    for row, frames in enumerate(pics):
        for col, pic in enumerate(frames):
            img.alpha_composite(pic.resize((256, 256), Image.NEAREST), (8 + col * 264, 8 + row * 264))
            img.alpha_composite(pic, (8 + (row * 4 + col) * 40, 3 * 264 + 14))
    img.save(out)


if __name__ == '__main__':
    sheet(sys.argv[1])
