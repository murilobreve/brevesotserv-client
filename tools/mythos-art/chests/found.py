"""The light of a case that a monster leaves (game_reveal, scene.lua, kind
"found"): white pictures the client paints in the case's colour.

    python3 found.py      modules/game_reveal/images/found_{rays,glow,ring}.png
"""
import os
import numpy as np
from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'modules', 'game_reveal', 'images')
SS = 4


def save(name, alpha, w, h):
    a = np.clip(alpha, 0, 1).reshape(h, SS, w, SS).mean((1, 3))
    im = np.full((h, w, 4), 255, np.uint8)
    im[..., 3] = (a * 255 + .5).astype(np.uint8)
    im[im[..., 3] == 0] = 0
    Image.fromarray(im).save(os.path.join(OUT, name + '.png'), optimize=True)


def grid(w, h):
    y, x = np.mgrid[0:h * SS, 0:w * SS].astype(np.float32)
    return (x + .5) / SS - w / 2, (y + .5) / SS - h / 2


def soft(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


x, y = grid(160, 160)
r, turn = np.hypot(x, y) / 80, np.arctan2(y, x) / (2 * np.pi) % 1
rays = np.zeros_like(r)
# (uneven on purpose: twelve blades of three lengths and widths)
for n, (width, reach, strong) in enumerate([(.024, 1, 1), (.012, .74, .7), (.017, .88, .85)] * 4):
    d = np.abs((turn - n / 12 - (.012 if n % 2 else 0) + .5) % 1 - .5)
    rays = np.maximum(rays, soft(width, width * .25, d) * soft(reach, reach * .25, r) * strong)
save('found_rays', rays * soft(.08, .22, r), 160, 160)
x, y = grid(96, 96)
save('found_glow', .8 * np.maximum(1 - np.hypot(x, y) / 48, 0) ** 1.7, 96, 96)
x, y = grid(128, 56)
r = np.hypot(x / 64, y / 28)
save('found_ring', soft(.72, .90, r) * soft(1, .93, r) + .25 * soft(.35, .9, r) * soft(1, .9, r), 128, 56)
