"""The small pictures of the Opus card's lines (modules/game_trama/images/
pic_<name>.png, 32x32, shown at 16): what makes a bonus happen (a hit, a
monster beside you, standing still) and what it gives. In the tags' own style
(build_art.py); a line that means a tag uses the tag's picture. Run from the
repository root (needs Pillow):

    python3 tools/trama/build_pics.py

And what the card's stage (scene.lua) needs: scene_bubble (a
shield round somebody), scene_die (its six faces in a row).
"""
import math
import os

from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, '..', '..', 'modules', 'game_trama', 'images'))
SS = 8
N = 32

WHITE = (236, 232, 222, 255)
STEEL = (150, 175, 210, 255)
RED = (226, 74, 74, 255)
GREEN = (120, 214, 120, 255)
GOLD = (255, 204, 84, 255)
BLUE = (110, 168, 246, 255)
DARK = (34, 30, 28, 255)
DIM = (112, 106, 98, 255)
BROWN = (176, 124, 74, 255)
VIOLET = (184, 140, 255, 255)
ORANGE = (246, 150, 72, 255)

pics = {}


def pic(fn):
    pics[fn.__name__.strip('_')] = fn
    return fn


class Pen:
    def __init__(self):
        self.img = Image.new('RGBA', (N * SS, N * SS), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    def pts(self, p):
        return [(x * SS, y * SS) for x, y in p]

    def poly(self, p, c):
        self.d.polygon(self.pts(p), fill=c)

    def line(self, p, c, w=2.4):
        self.d.line(self.pts(p), fill=c, width=int(w * SS), joint='curve')
        for x, y in p:
            self.dot(x, y, w / 2, c)

    def dot(self, x, y, r, c):
        self.d.ellipse([(x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS], fill=c)

    def ring(self, x, y, r, c, w=2.4):
        self.d.ellipse([(x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS], outline=c, width=int(w * SS))

    def box(self, x, y, x2, y2, c, r=0, line=None, w=2):
        self.d.rounded_rectangle([x * SS, y * SS, x2 * SS, y2 * SS], radius=r * SS, fill=c, outline=line, width=int(w * SS))

    def arc(self, x, y, r, a, b, c, w=2.4):
        self.d.arc([(x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS], a, b, fill=c, width=int(w * SS))


def heart(p, c, k=1.0, cx=16, cy=16):
    p.dot(cx - 5.6 * k, cy - 4 * k, 6.4 * k, c)
    p.dot(cx + 5.6 * k, cy - 4 * k, 6.4 * k, c)
    p.poly([(cx - 11.4 * k, cy - 1.2 * k), (cx + 11.4 * k, cy - 1.2 * k), (cx, cy + 12 * k)], c)
    p.poly([(cx - 6 * k, cy - 4 * k), (cx + 6 * k, cy - 4 * k), (cx, cy + 6 * k)], c)


def shield(p, c, light=True):
    p.poly([(16, 3), (27, 7), (26, 18), (16, 29), (6, 18), (5, 7)], c)
    if light:
        p.poly([(16, 7), (23, 10), (22, 17), (16, 24)], (255, 255, 255, 70))


def slash(p):
    p.line([(5, 27), (27, 5)], DARK, 6)
    p.line([(5, 27), (27, 5)], RED, 3.2)


def hexa(p, cx, cy, r, c=None, line=None, w=1.8):
    q = [(cx + r * math.cos(math.radians(60 * i)), cy + r * math.sin(math.radians(60 * i))) for i in range(6)]
    if c:
        p.poly(q, c)
    if line:
        p.line(q + [q[0]], line, w)


@pic
def crit(p):
    q = []
    for i in range(16):
        r = 14.5 if i % 2 == 0 else 6.5
        a = math.radians(-90 + i * 22.5)
        q.append((16 + r * math.cos(a), 16 + r * math.sin(a)))
    p.poly(q, (255, 150, 60, 255))
    p.dot(16, 16, 5, (255, 240, 180, 255))


@pic
def slow(p):  # a snail
    p.line([(4, 26), (22, 26), (27, 22), (27, 13)], (200, 214, 170, 255), 4.2)
    p.line([(27, 13), (30, 8)], (200, 214, 170, 255), 1.8)
    p.line([(26, 13), (24, 8)], (200, 214, 170, 255), 1.8)
    p.dot(13, 16, 9.5, (96, 150, 220, 255))
    p.arc(13, 16, 6, 40, 330, (30, 50, 90, 255), 2)
    p.dot(13, 16, 2, (30, 50, 90, 255))


@pic
def root(p):  # held: a padlock
    p.arc(16, 12, 7, 180, 360, WHITE, 3.4)
    p.line([(10.8, 12), (10.8, 16)], WHITE, 3.4)
    p.line([(21.2, 12), (21.2, 16)], WHITE, 3.4)
    p.box(6, 14, 26, 29, (130, 176, 84, 255), 3)
    p.dot(16, 20, 2.4, DARK)
    p.line([(16, 20), (16, 25)], DARK, 2)


@pic
def poison(p):
    for x, y, r in ((12, 20, 8), (24, 13, 4.6), (22, 25.5, 3)):
        p.dot(x, y, r, (104, 206, 74, 255))
    p.poly([(12, 4), (18.4, 16), (5.6, 16)], (104, 206, 74, 255))
    p.dot(9.5, 19, 2.2, (220, 255, 200, 230))


@pic
def execute(p):
    c = (232, 84, 76, 255)
    p.dot(16, 13, 9.6, c)
    p.box(11, 18, 21, 28, c, 1)
    p.dot(12.4, 13, 2.8, DARK)
    p.dot(19.6, 13, 2.8, DARK)
    for x in (13.5, 16, 18.5):
        p.line([(x, 23), (x, 27.5)], DARK, 1)


@pic
def boss(p):
    p.poly([(4, 25), (3, 9), (10, 16), (16, 5), (22, 16), (29, 9), (28, 25)], GOLD)
    p.box(4, 24, 28, 28, (226, 160, 50, 255), 1)
    p.dot(16, 20, 2.2, RED)


@pic
def life(p):
    heart(p, RED)
    p.dot(10.5, 11, 2, (255, 210, 210, 220))


@pic
def lowlife(p):  # nearly empty
    heart(p, (84, 50, 48, 255))
    full = Pen()
    heart(full, RED)
    cut = full.img.crop((0, int(19.5 * SS), N * SS, N * SS))
    p.img.alpha_composite(cut, (0, int(19.5 * SS)))
    p.d = ImageDraw.Draw(p.img)


def bar(p, part, c):
    p.box(2, 10, 30, 22, DARK, 2, DIM, 1.6)
    p.box(4.4, 12.4, 4.4 + 23.2 * part, 19.6, c, 1)


@pic
def foelow(p):
    bar(p, 0.3, RED)


@pic
def foefull(p):
    bar(p, 1, GREEN)


@pic
def still(p):  # a pause
    p.ring(16, 16, 13, WHITE, 2.6)
    p.box(10.6, 10, 14, 22, WHITE, 1)
    p.box(18, 10, 21.4, 22, WHITE, 1)


def grid(p, red):
    for j in range(3):
        for i in range(3):
            x, y = 2.5 + i * 9.4, 2.5 + j * 9.4
            c = (74, 70, 64, 255)
            if (i, j) == (1, 1):
                c = WHITE
            elif (i, j) in red:
                c = RED
            p.box(x, y, x + 8, y + 8, c, 1)


@pic
def beside(p):
    grid(p, ((0, 1), (2, 0), (1, 2)))


@pic
def beside2(p):
    grid(p, ((0, 1), (2, 1)))


@pic
def beside8(p):
    grid(p, [(x, y) for x in range(3) for y in range(3) if (x, y) != (1, 1)])


@pic
def beside4(p):
    grid(p, ((1, 0), (0, 1), (2, 1), (1, 2)))


@pic
def within2(p):  # eight of them, up to two squares away
    red = {(1, 0), (3, 0), (0, 1), (4, 2), (1, 2), (3, 3), (0, 4), (2, 4)}
    for j in range(5):
        for i in range(5):
            x, y = 1.6 + i * 5.9, 1.6 + j * 5.9
            c = WHITE if (i, j) == (2, 2) else RED if (i, j) in red else (74, 70, 64, 255)
            p.box(x, y, x + 5, y + 5, c, 0.6)


@pic
def beside1(p):
    grid(p, ((2, 1),))


@pic
def beside0(p):
    grid(p, ())


@pic
def alone(p):  # lit by itself: nothing on round it
    hexa(p, 16, 16, 13.4, None, (150, 146, 138, 255), 1.8)
    hexa(p, 16, 16, 7, GOLD)


@pic
def kin(p):
    for i in range(6):
        a = math.radians(30 + 60 * i)
        hexa(p, 16 + 10.6 * math.cos(a), 16 + 10.6 * math.sin(a), 5, GOLD if i % 2 == 0 else (84, 80, 74, 255))
    hexa(p, 16, 16, 5.2, WHITE)


@pic
def clock(p):
    p.dot(16, 16, 13, (58, 56, 54, 255))
    p.ring(16, 16, 13, WHITE, 2.6)
    p.line([(16, 16), (16, 8.6)], WHITE, 2.4)
    p.line([(16, 16), (21, 19)], WHITE, 2.4)


@pic
def dmg(p):  # damage: one red blade
    p.poly([(27.5, 2.5), (29.5, 4.5), (28, 9), (13.4, 23.6), (8.4, 18.6), (23, 4)], (232, 92, 82, 255))
    p.poly([(28, 3.4), (28.8, 4.4), (13.4, 20.4), (11.6, 18.6), (24, 6)], (255, 168, 152, 255))
    p.line([(5.6, 16.6), (15.4, 26.4)], GOLD, 3)
    p.line([(9, 23), (4.4, 27.6)], BROWN, 3.4)
    p.dot(3.8, 28.2, 2.2, GOLD)


@pic
def stun(p):  # stars round a head
    p.arc(16, 17, 11, 20, 340, (150, 140, 120, 255), 1.6)
    for x, y, r in ((7, 11, 6), (23.6, 8.6, 7), (17, 24, 6)):
        q = []
        for i in range(10):
            a, k = math.radians(-90 + i * 36), r if i % 2 == 0 else r * 0.45
            q.append((x + k * math.cos(a), y + k * math.sin(a)))
        p.poly(q, (255, 226, 96, 255))


@pic
def basic(p):  # two blades crossed
    for s in (1, -1):
        def X(x):
            return 16 + s * (x - 16)
        p.poly([(X(26), 3), (X(29), 3), (X(29), 6), (X(11), 24), (X(8), 21)], (206, 200, 190, 255))
        p.line([(X(6), 19), (X(13), 26)], BROWN, 2.6)
        p.line([(X(8.4), 23.6), (X(4), 28)], BROWN, 2.8)


@pic
def mana(p):
    p.dot(16, 20, 8.6, BLUE)
    p.poly([(16, 3), (23.6, 16.6), (8.4, 16.6)], BLUE)
    p.dot(12.6, 20, 2.2, (220, 236, 255, 220))


@pic
def armor(p):  # less damage taken
    shield(p, STEEL, False)
    p.line([(10.6, 14), (21.4, 14)], DARK, 3.4)


@pic
def hurt(p):  # more damage taken
    shield(p, (214, 104, 86, 255), False)
    p.line([(18, 4), (13, 12), (19, 16), (14, 27)], DARK, 2.2)


@pic
def dodge(p):
    p.line([(3, 12), (18, 12)], (200, 230, 240, 255), 2.8)
    p.arc(18, 8, 5.4, -130, 90, (200, 230, 240, 255), 2.8)
    p.line([(3, 18), (24, 18)], (200, 230, 240, 255), 2.8)
    p.arc(24, 22.4, 5.6, -90, 130, (200, 230, 240, 255), 2.8)
    p.line([(6, 24), (15, 24)], (200, 230, 240, 255), 2.8)


@pic
def party(p):
    for x, y, r, c in ((7.6, 13, 4, STEEL), (24.4, 13, 4, STEEL)):
        p.dot(x, y, r, c)
        p.d.pieslice([(x - 6.6) * SS, 18 * SS, (x + 6.6) * SS, 36 * SS], 180, 360, fill=c)
    p.d.pieslice([6.4 * SS, 14.6 * SS, 25.6 * SS, 41 * SS], 180, 360, fill=DARK)
    p.dot(16, 9, 5.8, DARK)
    p.dot(16, 9, 4.8, WHITE)
    p.d.pieslice([7.8 * SS, 16 * SS, 24.2 * SS, 40 * SS], 180, 360, fill=WHITE)


@pic
def spell(p):  # an open book
    p.poly([(2, 7), (14.6, 10), (14.6, 27), (2, 24)], VIOLET)
    p.poly([(30, 7), (17.4, 10), (17.4, 27), (30, 24)], VIOLET)
    for y in (13, 17, 21):
        p.line([(5, y - 1.6), (12, y)], (70, 46, 120, 255), 1.4)
        p.line([(27, y - 1.6), (20, y)], (70, 46, 120, 255), 1.4)
    p.line([(16, 10), (16, 28)], WHITE, 1.6)


@pic
def nopotion(p):
    p.box(12.6, 3, 19.4, 7, BROWN, 1)
    p.box(13.4, 6, 18.6, 13, (210, 220, 230, 255), 0)
    p.dot(16, 20, 9, (210, 220, 230, 255))
    p.d.pieslice([8.8 * SS, 12.8 * SS, 23.2 * SS, 27.2 * SS], 0, 180, fill=RED)
    p.d.rectangle([9 * SS, 18.5 * SS, 23 * SS, 20.2 * SS], fill=RED)
    slash(p)


@pic
def noshield(p):
    shield(p, STEEL)
    slash(p)


@pic
def rune(p):
    p.poly([(8, 4), (24, 3), (28, 14), (25, 28), (8, 29), (4, 16)], (156, 150, 140, 255))
    p.line([(12, 9), (12, 23)], (40, 90, 150, 255), 2.4)
    p.line([(12, 9), (20, 13), (12, 17), (20, 23)], (40, 90, 150, 255), 2.4)


@pic
def again(p):  # the blow lands twice: a turn
    p.arc(16, 16, 10.6, -50, 200, GOLD, 3.4)
    p.poly([(17, 1), (28, 6.6), (18.4, 13)], GOLD)


@pic
def pull(p):
    for i in range(4):
        a = math.radians(45 + 90 * i)
        ux, uy = math.cos(a), math.sin(a)
        tx, ty = 16 + 5.6 * ux, 16 + 5.6 * uy
        bx, by = 16 + 13 * ux, 16 + 13 * uy
        p.poly([(tx, ty), (bx - uy * 5, by + ux * 5), (bx + uy * 5, by - ux * 5)], ORANGE)
    p.dot(16, 16, 3.2, WHITE)


@pic
def tree(p):
    p.box(14, 19, 18, 30, BROWN, 1)
    p.dot(16, 11, 8.4, (88, 170, 76, 255))
    p.dot(9.6, 16, 5.6, (88, 170, 76, 255))
    p.dot(22.4, 16, 5.6, (108, 190, 92, 255))


@pic
def teleport(p):
    p.d.ellipse([6 * SS, 2 * SS, 26 * SS, 30 * SS], fill=(94, 60, 160, 255), outline=VIOLET, width=int(2.6 * SS))
    p.d.ellipse([11.4 * SS, 8 * SS, 20.6 * SS, 24 * SS], fill=(196, 168, 255, 255))


@pic
def bubble(p):  # magic shield
    p.dot(16, 16, 13.4, (54, 92, 168, 255))
    p.ring(16, 16, 13.4, BLUE, 2.6)
    p.arc(16, 16, 9, 190, 260, WHITE, 2.4)


@pic
def fervor(p):  # a charge filling up: a gauge round a flame (the fire type is a flame alone)
    p.arc(16, 17, 14, 130, 410, (70, 62, 54, 255), 4)
    p.arc(16, 17, 14, 130, 330, (255, 176, 46, 255), 4)
    p.poly([(16, 7.5), (20, 13.5), (21.8, 18.5), (19.6, 23), (16, 24.6), (12.4, 23), (10.2, 18.5), (12, 14.5), (14, 17), (14.6, 12)], (255, 176, 46, 255))
    p.poly([(16, 15.5), (18.6, 19.6), (17, 23), (14.4, 22.6), (13.5, 19.6)], (255, 246, 206, 255))


@pic
def pencil(p):  # rename
    p.poly([(5, 27), (7, 20), (21, 6), (26, 11), (12, 25)], WHITE)
    p.poly([(5, 27), (7, 20), (12, 25)], (196, 158, 104, 255))
    p.poly([(5, 27), (6, 23.6), (8.4, 26)], DARK)
    p.poly([(22.4, 4.6), (24.6, 3.4), (28.6, 7.4), (27.4, 9.6)], (232, 92, 82, 255))


@pic
def resist(p):
    for c, box in (((240, 120, 60, 255), (0, 0)), ((130, 200, 245, 255), (1, 0)), ((130, 190, 90, 255), (0, 1)), (VIOLET, (1, 1))):
        q = Pen()
        shield(q, c, False)
        x, y = box
        part = q.img.crop((x * 16 * SS, y * 15 * SS, (x + 1) * 16 * SS, (15 if y == 0 else 32) * SS))
        p.img.alpha_composite(part, (x * 16 * SS, y * 15 * SS))
    p.d = ImageDraw.Draw(p.img)


@pic
def skill(p):
    for i, h in enumerate((8, 14, 20, 26)):
        p.box(3 + i * 7, 29 - h, 8 + i * 7, 29, (206, 200, 190, 255) if i < 3 else GOLD, 1)


@pic
def coin(p):
    p.dot(16, 16, 13.4, (206, 146, 40, 255))
    p.dot(16, 16, 11, GOLD)
    p.ring(16, 16, 7.4, (206, 146, 40, 255), 2)
    p.line([(16, 12.6), (16, 19.4)], (206, 146, 40, 255), 2.4)


@pic
def allyheal(p):
    p.dot(11, 10, 5, WHITE)
    p.d.pieslice([2 * SS, 16 * SS, 20 * SS, 44 * SS], 180, 360, fill=WHITE)
    p.box(20.6, 7, 25, 21, GREEN, 1)
    p.box(16, 11.8, 29.6, 16.2, GREEN, 1)


@pic
def free(p):  # no cost, ready again: a tick
    p.line([(5, 17), (12.6, 25), (27, 7)], GREEN, 4.6)


@pic
def coinback(p):  # tails: a skull on dark silver
    p.dot(16, 16, 13.4, (74, 70, 78, 255))
    p.dot(16, 16, 11, (128, 122, 132, 255))
    p.dot(16, 14.4, 6, DARK)
    p.box(12.6, 17, 19.4, 22.6, DARK, 1)
    p.dot(13.6, 14.4, 1.8, (200, 194, 206, 255))
    p.dot(18.4, 14.4, 1.8, (200, 194, 206, 255))


@pic
def on(p):  # turned on
    hexa(p, 16, 16, 14, (40, 92, 44, 255), GREEN, 2.4)
    p.line([(9.6, 16.4), (14.4, 21), (22.6, 11.4)], WHITE, 3.2)


@pic
def point(p):  # a point: the gold stud of the board
    p.dot(16, 16, 11.4, (150, 98, 30, 255))
    p.dot(16, 16, 9, GOLD)
    p.dot(13.2, 13, 2.8, (255, 246, 206, 255))


@pic
def blocked(p):
    p.ring(16, 16, 12, RED, 3.4)
    p.line([(8, 8), (24, 24)], RED, 3.4)


def save(p, name):
    alpha = p.img.split()[3]
    edge = alpha.filter(ImageFilter.MaxFilter(int(1.6 * SS) // 2 * 2 + 1))
    back = Image.new('RGBA', p.img.size, (10, 8, 6, 0))
    back.putalpha(edge.point(lambda v: min(220, v)))
    back.alpha_composite(p.img)
    back.resize((N, N), Image.LANCZOS).save(os.path.join(OUT, 'pic_' + name + '.png'))


def bubble_scene():
    """the shield round an actor on the stage: a clear blue bubble, 44x44"""
    n = 44
    img = Image.new('RGBA', (n * SS, n * SS), (0, 0, 0, 0))
    px = img.load()
    c = n * SS / 2
    r = c - 2 * SS
    for y in range(n * SS):
        for x in range(n * SS):
            d = math.hypot(x - c, y - c) / r
            if d <= 1:
                px[x, y] = (120, 180, 255, int(24 + 190 * d ** 7))
    d = ImageDraw.Draw(img)
    d.arc([9 * SS, 8 * SS, 35 * SS, 34 * SS], 200, 255, fill=(255, 255, 255, 200), width=int(2.4 * SS))
    img.resize((n, n), Image.LANCZOS).save(os.path.join(OUT, 'scene_bubble.png'))


def die_scene():
    """the die's six faces in a row, 26x26 each"""
    n = 26
    spots = {1: ((13, 13),), 2: ((8, 8), (18, 18)), 3: ((7.6, 7.6), (13, 13), (18.4, 18.4)),
             4: ((8, 8), (18, 8), (8, 18), (18, 18)), 5: ((7.6, 7.6), (18.4, 7.6), (13, 13), (7.6, 18.4), (18.4, 18.4)),
             6: ((8, 7), (18, 7), (8, 13), (18, 13), (8, 19), (18, 19))}
    out = Image.new('RGBA', (n * 6, n), (0, 0, 0, 0))
    for face, dots in spots.items():
        p = Image.new('RGBA', (n * SS, n * SS), (0, 0, 0, 0))
        d = ImageDraw.Draw(p)
        d.rounded_rectangle([1 * SS, 1 * SS, 25 * SS, 25 * SS], radius=5 * SS, fill=(20, 16, 14, 255))
        d.rounded_rectangle([2.2 * SS, 2.2 * SS, 23.8 * SS, 23.8 * SS], radius=4 * SS, fill=(196, 180, 150, 255))
        d.rounded_rectangle([2.2 * SS, 2.2 * SS, 23.8 * SS, 21.4 * SS], radius=4 * SS, fill=(244, 234, 212, 255))
        for x, y in dots:
            r = 3 if face == 1 else 2.3
            d.ellipse([(x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS], fill=(200, 40, 40, 255) if face == 1 else (40, 32, 28, 255))
        out.paste(p.resize((n, n), Image.LANCZOS), ((face - 1) * n, 0))
    out.save(os.path.join(OUT, 'scene_die.png'))


def small_dice():
    """pic_die1 to pic_die6: a face each, 32x32"""
    spots = {1: ((16, 16),), 2: ((10, 10), (22, 22)), 3: ((9, 9), (16, 16), (23, 23)),
             4: ((10, 10), (22, 10), (10, 22), (22, 22)), 5: ((9, 9), (23, 9), (16, 16), (9, 23), (23, 23)),
             6: ((10, 8), (22, 8), (10, 16), (22, 16), (10, 24), (22, 24))}
    for face, dots in spots.items():
        p = Pen()
        p.box(2, 2, 30, 30, (196, 180, 150, 255), 6)
        p.box(2, 2, 30, 27, (244, 234, 212, 255), 6)
        for x, y in dots:
            p.dot(x, y, 5 if face == 1 else 3.4, (200, 40, 40, 255) if face == 1 else (40, 32, 28, 255))
        save(p, 'die%d' % face)




@pic
def always(p):  # nothing to do for it: it holds all the time
    for cx in (9.4, 22.6):
        p.ring(cx, 16, 7.4, GREEN, 3.4)


def disc():
    """scene_shade: the stage darker towards its edges, 140x140 (stretched)"""
    import math
    shade = Image.new('RGBA', (140, 140), (0, 0, 0, 0))
    for y in range(140):
        for x in range(140):
            far = math.hypot((x - 69.5) / 70, (y - 74) / 70)
            shade.putpixel((x, y), (8, 7, 10, int(max(0, min(1, (far - 0.45) / 0.75)) ** 1.4 * 200)))
    shade.save(os.path.join(OUT, 'scene_shade.png'))
    """scene_disc: what a type's picture stands on over a hexagon, 40x40"""
    size = 40 * SS
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(img).ellipse([SS, SS, size - SS, size - SS], fill=(18, 16, 15, 255), outline=(150, 146, 138, 255), width=2 * SS)
    img.resize((40, 40), Image.LANCZOS).save(os.path.join(OUT, 'scene_disc.png'))


def wolf(p, cx, cy, k, fur=(158, 164, 176, 255), dark=(96, 102, 116, 255)):
    """a wolf's head from the front, `k` times 16 px half wide"""
    def at(points):
        return [(cx + x * k, cy + y * k) for x, y in points]
    p.poly(at([(-11, -13), (-3.4, -7), (3.4, -7), (11, -13), (12.6, 0), (6.4, 8), (2.6, 13), (-2.6, 13), (-6.4, 8), (-12.6, 0)]), fur)
    p.poly(at([(-9.6, -9.4), (-5.2, -5.6), (-9.6, -2.6)]), dark)
    p.poly(at([(9.6, -9.4), (5.2, -5.6), (9.6, -2.6)]), dark)
    p.poly(at([(-12.6, 0), (-6.6, 2.6), (-4, 9.4), (-6.4, 8)]), (226, 228, 232, 255))
    p.poly(at([(12.6, 0), (6.6, 2.6), (4, 9.4), (6.4, 8)]), (226, 228, 232, 255))
    p.poly(at([(-2.6, 13), (-3.4, 5), (0, 1), (3.4, 5), (2.6, 13)]), (212, 214, 220, 255))
    p.poly(at([(0, -7), (3, -1), (0, 2.6), (-3, -1)]), dark)
    p.poly(at([(-7.6, -1.6), (-2.6, 1.2), (-6.2, 2)]), GOLD)
    p.poly(at([(7.6, -1.6), (2.6, 1.2), (6.2, 2)]), GOLD)
    p.poly(at([(-2.4, 8.6), (2.4, 8.6), (0, 11.6)]), DARK)


@pic
def omen2(p):  # the wolf
    wolf(p, 16, 16, 1.12)


@pic
def omen3(p):  # the pack
    wolf(p, 8.6, 11.4, 0.62, (112, 118, 132, 255), (70, 76, 90, 255))
    wolf(p, 23.4, 11.4, 0.62, (112, 118, 132, 255), (70, 76, 90, 255))
    wolf(p, 16, 19.6, 0.8)


@pic
def omen4(p):  # the shell
    p.dot(27.2, 21, 3, (134, 168, 92, 255))
    p.box(6, 22, 10.4, 27, (134, 168, 92, 255), 1.6)
    p.box(19.6, 22, 24, 27, (134, 168, 92, 255), 1.6)
    p.d.pieslice([3 * SS, 5 * SS, 27 * SS, 41 * SS], 180, 360, fill=(150, 96, 50, 255))
    p.box(2, 21, 28, 24.4, (108, 66, 34, 255), 1.6)
    for points in (((11, 9.4), (19, 9.4), (21, 15), (15, 19.6), (9, 15)), ((8.6, 11), (7.4, 15.6), (12.4, 20), (4.6, 20)), ((21.4, 11), (22.6, 15.6), (17.6, 20), (25.4, 20))):
        p.poly(points, (206, 146, 84, 255))


@pic
def omen5(p):  # the spring
    p.dot(16, 19, 9.4, (74, 146, 240, 255))
    p.poly([(16, 1.6), (24.4, 15), (7.6, 15)], (74, 146, 240, 255))
    p.arc(16, 18.6, 6, 100, 190, (196, 226, 255, 255), 2.4)
    p.dot(19.4, 14.6, 1.6, (196, 226, 255, 255))


@pic
def omen6(p):  # the sun
    for i in range(8):
        a = math.radians(45 * i)
        x, y = math.cos(a), math.sin(a)
        p.poly([(16 + 15 * x, 16 + 15 * y), (16 + 9 * x - 3 * y, 16 + 9 * y + 3 * x), (16 + 9 * x + 3 * y, 16 + 9 * y - 3 * x)], ORANGE)
    p.dot(16, 16, 8.4, GOLD)
    p.dot(14.2, 14, 4.2, (255, 232, 160, 255))


@pic
def omen1(p):  # the crow
    body, wing = (74, 68, 96, 255), (46, 42, 62, 255)
    p.poly([(20.6, 6.6), (29.6, 9.6), (21, 11.6)], GOLD)
    p.dot(18, 9.4, 6, body)
    p.poly([(12.4, 8), (23.6, 11), (22, 20), (15, 25), (2, 29), (7, 20)], body)
    p.poly([(12, 13), (19, 15), (15.6, 21.6), (3.4, 26.6)], wing)
    p.line([(17, 23.4), (17, 28.6)], GOLD, 1.6)
    p.line([(12.8, 25), (12.8, 29.6)], GOLD, 1.6)
    p.dot(19.8, 8.4, 1.5, (255, 96, 84, 255))


def hex_scene():
    """a bonus on the stage's small board: scene_hex (its stone) and
    scene_hex_lit (the light in it, tinted by the client), 47x43"""
    w, h = 47, 43
    for name in ('scene_hex', 'scene_hex_lit'):
        img = Image.new('RGBA', (w * SS, h * SS), (0, 0, 0, 0))
        p = Pen()
        p.img, p.d = img, ImageDraw.Draw(img)
        if name == 'scene_hex':
            hexa(p, w / 2, h / 2, 23, (12, 10, 9, 255))
            hexa(p, w / 2, h / 2, 21.4, (74, 69, 64, 255))
            hexa(p, w / 2, h / 2, 19.8, (38, 35, 32, 255))
        else:
            hexa(p, w / 2, h / 2, 20, (255, 255, 255, 70))
            hexa(p, w / 2, h / 2, 21, None, (255, 255, 255, 255), 2)
        img.resize((w, h), Image.LANCZOS).save(os.path.join(OUT, name + '.png'))


def plate_scene():
    """the card's stone behind a small bonus's icon, 53x47 as a framed face
    (build_faces.py); a thin light rim the client tints"""
    for name, w, h, r in (('scene_plate', 53, 47, 25.6), ('scene_plate1', 35, 31, 16.6)):
        plate(name, w, h, r)


def plate(name, w, h, r):
    p = Pen()
    p.img = Image.new('RGBA', (w * SS, h * SS), (0, 0, 0, 0))
    p.d = ImageDraw.Draw(p.img)
    hexa(p, w / 2, h / 2, r, (14, 11, 9, 255))
    hexa(p, w / 2, h / 2, r - 1.0, (168, 164, 158, 255))
    hexa(p, w / 2, h / 2, r - 2.8, (14, 11, 9, 255))
    hexa(p, w / 2, h / 2, r - 3.8, (46, 42, 39, 255))
    p.img.resize((w, h), Image.LANCZOS).save(os.path.join(OUT, name + '.png'))


def key_scene():
    """the Alt key of the card's foot, 30x18 (the word is the client's)"""
    w, h = 30, 18
    img = Image.new('RGBA', (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w * SS - 1, h * SS - 1], radius=4 * SS, fill=(16, 14, 13, 255))
    d.rounded_rectangle([1 * SS, 1 * SS, (w - 1) * SS, (h - 1) * SS], radius=3 * SS, fill=(112, 107, 100, 255))
    d.rounded_rectangle([1 * SS, 1 * SS, (w - 1) * SS, (h - 3) * SS], radius=3 * SS, fill=(176, 170, 160, 255))
    d.rounded_rectangle([2 * SS, 2 * SS, (w - 2) * SS, (h - 4) * SS], radius=2.4 * SS, fill=(74, 70, 66, 255))
    img.resize((w, h), Image.LANCZOS).save(os.path.join(OUT, 'scene_key.png'))


def main():
    bubble_scene()
    die_scene()
    small_dice()
    disc()
    hex_scene()
    key_scene()
    plate_scene()
    for name, fn in pics.items():
        p = Pen()
        fn(p)
        save(p, name)
    print('wrote', len(pics), 'pictures')


if __name__ == '__main__':
    main()
