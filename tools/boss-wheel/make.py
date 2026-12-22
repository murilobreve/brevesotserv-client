"""Pictures of the boss and quest roulette over the map (game_bosses, BossWheel).

usage: python3 tools/boss-wheel/make.py modules/game_bosses/images/wheel

Every picture is SIZE x SIZE around the same centre, so the client only turns
or tints them:
  base.png      the dark disc, its soft shadow and the two steel rims
  arc_N.png     N degrees of the ring from 12 o'clock, white (tinted per tier)
  gloss.png     the light and shade over the ring and the disc
  comet.png     the light that runs the ring: its head at 12 o'clock and a tail
  rays.png      the light behind a rare result, white (tinted)
  wave.png      the ring of light that opens when it stops, white (tinted)
"""
import os, sys
import numpy as np
from PIL import Image

out = sys.argv[1]
SIZE = 300
SS = 3
C = SIZE / 2
IN, OUT = 104.0, 122.0      # the coloured ring
ARCS = (1, 2, 4, 8, 16, 32, 64, 128)

n = SIZE * SS
yy, xx = np.mgrid[0:n, 0:n]
x = (xx + 0.5) / SS - C
y = (yy + 0.5) / SS - C
R = np.hypot(x, y)
A = np.degrees(np.arctan2(x, -y)) % 360   # clockwise from 12 o'clock


def ramp(v, a, b):
    return np.clip((v - a) / (b - a), 0, 1)


def smooth(v, a, b):
    t = ramp(v, a, b)
    return t * t * (3 - 2 * t)


def band(a, b):
    return ((R >= a) & (R < b)).astype(float)


def save(name, rgb, alpha):
    """rgb and alpha in 0..1, reduced with premultiplied colour"""
    a = np.clip(alpha, 0, 1)
    px = np.dstack([np.clip(c, 0, 1) * a for c in rgb] + [a])
    px = px.reshape(SIZE, SS, SIZE, SS, 4).mean(axis=(1, 3))
    al = px[..., 3:4]
    col = np.where(al > 1e-4, px[..., :3] / np.maximum(al, 1e-4), 1.0)
    Image.fromarray((np.concatenate([col, al], 2) * 255 + 0.5).astype('uint8'), 'RGBA').save(
        os.path.join(out, name), optimize=True)


white = [np.ones_like(R)] * 3
light = 0.5 - 0.5 * np.sin(np.arctan2(y, x) + np.radians(20))   # from above, a little left

# --- base: shadow, rims in the windows' greys, the dark disc
shadow = (1 - smooth(R, 126, 149)) * 0.62
disc = band(0, OUT + 6)
g = 0.085 + 0.075 * (1 - smooth(R, 0, IN))          # lighter in the middle
rgb = [g * 1.0, g * 1.0, g * 1.04]
for a, b in ((IN - 4, IN), (OUT, OUT + 4)):
    m = band(a, b)
    edge = 1 - np.abs((R - (a + b) / 2) / ((b - a) / 2))     # round, not flat
    steel = 0.20 + 0.34 * light * (0.45 + 0.55 * edge)
    for i in range(3):
        rgb[i] = rgb[i] * (1 - m) + steel * m
for a, b in ((IN - 5, IN - 4), (OUT + 4, OUT + 5)):
    m = band(a, b)
    rgb = [c * (1 - m) + 0.02 * m for c in rgb]
save('base.png', rgb, np.maximum(shadow, disc * 0.97))

# --- arcs, a hair longer than their angle so two of them meet
for deg in ARCS:
    m = band(IN, OUT) * (((A < deg + 0.35) | (A > 359.65)).astype(float))
    save('arc_%d.png' % deg, white, m)

# --- gloss: the ring reads as a tube, the disc as a lens
t = (R - IN) / (OUT - IN)
ring = band(IN, OUT)
dark = ring * (smooth(t, 0.45, 1.0) * 0.42 + (1 - smooth(t, 0.0, 0.22)) * 0.38)
lite = ring * np.exp(-((t - 0.34) / 0.13) ** 2) * 0.34 * (0.45 + 0.55 * light)
al = np.clip(dark + lite, 0, 1)
v = np.where(al > 0, lite / np.maximum(al, 1e-6), 0)
save('gloss.png', [v] * 3, al)

# --- comet: head at 12 o'clock, the tail behind it (it turns clockwise)
behind = (360 - A) % 360
mid = (IN + OUT) / 2
across = np.exp(-((R - mid) / 6.2) ** 2)
tail = np.clip(1 - behind / 78, 0, 1) ** 2.2 * across * 0.85
hd = np.hypot(x, y + mid)
head = np.exp(-(hd / 5.2) ** 2) + 0.55 * np.exp(-(hd / 13) ** 2)
save('comet.png', white, np.clip(tail + head, 0, 1))

# --- rays: soft beams of two widths, gone before the ring
a = np.radians(A)
beams = np.clip(np.cos(a * 9), 0, 1) ** 3 * 0.75 + np.clip(np.cos(a * 14 + 1.1), 0, 1) ** 5 * 0.45
fall = (1 - smooth(R, 18, IN - 6))
glow = np.exp(-(R / 44) ** 2) * 0.55
save('rays.png', white, np.clip(beams * fall * 0.42 + glow, 0, 1) * band(0, IN - 4))

# --- wave
save('wave.png', white, np.exp(-((R - 128) / 5.0) ** 2) * 0.9 + np.exp(-((R - 118) / 14.0) ** 2) * 0.25)
