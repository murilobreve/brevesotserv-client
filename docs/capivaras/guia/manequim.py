"""The capybara as a blockman, seen by the camera of Tibia: what every frame has to agree with.

    python3 manequim.py OUT_DIR      needs numpy and Pillow

The camera: a point of the ground is drawn where it is, and what is h pixels high is drawn K * h pixels up AND
K * h pixels to the left. So one sees the top, the south side and the east side of everything, never the north side
nor the west side. Turning the picture on its diagonal (x and y swapped) is then the same camera again: south is east
turned on its diagonal and north is west turned on its diagonal, pixel by pixel, as in the official mounts.
"""
import math
import os
import sys

import numpy as np
from PIL import Image

K = .62
# where the ground point under the middle of the animal is, in the 64 x 64 frame (east, west)
GROUND = {'leste': (43, 55), 'oeste': (50.7, 55)}
# the body (and the saddle, and the rider) per phase of the walk, measured in six official mounts
BOB = {'leste': (0, 1, 2, 1, 0, 1, 2, 1), 'oeste': (0, 1, 0, -1, 0, 1, 0, -1)}
COAT, HEAD, EAR, LEG, FOOT, NOSE, EYE, SADDLE = ((176, 110, 62), (206, 140, 84), (120, 66, 44), (150, 92, 54), (60, 44, 40),
                                                 (70, 44, 34), (20, 16, 16), (64, 92, 160))


def parts(phase):
    """(shape, middle (along, across, up), half sizes, colour, moves with the body)"""
    out = [('ball', (-8, 0, 12), (11, 8.5, 8.5), COAT, 1), ('ball', (4, 0, 12), (10, 7.5, 8), COAT, 1),
           ('box', (16.5, 0, 14.5), (7.5, 4.8, 5), HEAD, 1), ('box', (24.3, 0, 13.5), (1, 4.4, 3.6), NOSE, 1),
           ('box', (10.5, -4.6, 20.5), (1.5, 1.4, 1.8), EAR, 1), ('box', (10.5, 4.6, 20.5), (1.5, 1.4, 1.8), EAR, 1),
           ('box', (16, 5, 16.8), (1, .5, 1), EYE, 1), ('box', (16, -5, 16.8), (1, .5, 1), EYE, 1),
           ('box', (-4, 0, 19.4), (6.5, 6, 1.2), SADDLE, 1)]
    for hip, front in ((-12, False), (7, True)):
        for across in (-4.8, 4.8):
            swing, lift = 0, 0
            if phase is not None:
                # the near front leg is gathered at 0 and stretched at 4; the near hind leg and the far legs do the opposite
                same = front == (across > 0)
                turn = 2 * math.pi * phase / 8 + (0 if same else math.pi)
                swing = -4.5 * math.cos(turn)
                lift = max(0, math.sin(turn)) * 2.2  # it is off the ground only while it comes forward
            for step in range(7):  # from the hip to the foot
                part = step / 6
                out.append(('box', (hip + swing * part, across, 9 - 7.4 * part + lift * part), (2.2 - .4 * part, 1.9 - .2 * part, 1.2), LEG, 0))
            out.append(('box', (hip + swing + 1.1, across, .9 + lift), (3, 2, .9), FOOT, 0))
    return out


def side(way, phase=None, scale=8):
    """east or west, `scale` times larger than the game, without smoothing"""
    n = 64 * scale
    gx, gy = GROUND[way]
    X, Y = np.meshgrid((np.arange(n) + .5) / scale - gx, (np.arange(n) + .5) / scale - gy)
    near, who, out = np.full((n, n), -1e9), np.full((n, n), -1), np.zeros((n, n, 4), np.uint8)
    for i, (shape, (a, b, h), half, colour, body) in enumerate(parts(phase)):
        x = X - (a if way == 'leste' else -a)
        y = Y - b - (BOB[way][phase] if body and phase is not None else 0)
        rx, ry, rh = half
        if shape == 'ball':
            A = K * K / rx ** 2 + K * K / ry ** 2 + 1 / rh ** 2
            B = 2 * (x * K / rx ** 2 + y * K / ry ** 2 - h / rh ** 2)
            C = x ** 2 / rx ** 2 + y ** 2 / ry ** 2 + h ** 2 / rh ** 2 - 1
            D = B * B - 4 * A * C
            there, up = D > 0, (-B + np.sqrt(np.maximum(D, 0))) / (2 * A)
            normal = (x + K * up) / rx ** 2, (y + K * up) / ry ** 2, (up - h) / rh ** 2
        else:
            leaves = np.stack([(rx - x) / K, (ry - y) / K, np.full_like(x, h + rh)])
            enters = np.stack([(-rx - x) / K, (-ry - y) / K, np.full_like(x, h - rh)])
            up, face = leaves.min(0), leaves.argmin(0)
            there, normal = up > enters.max(0), [(face == f) * 1. for f in range(3)]
        length = np.sqrt(sum(v * v for v in normal)) + 1e-9
        light = .45 + .6 * np.maximum(0, (normal[2] + .2 * normal[0] + .2 * normal[1]) / length)
        seen = there & (up > near)
        near[seen], who[seen] = up[seen], i
        for c in range(3):
            out[..., c][seen] = np.clip(colour[c] * light, 0, 255)[seen]
        out[..., 3][seen] = 255
    return Image.fromarray(out)


def frame(way, phase=None, scale=8):
    if way in ('leste', 'oeste'):
        return side(way, phase, scale)
    return side({'sul': 'leste', 'norte': 'oeste'}[way], phase, scale).transpose(Image.Transpose.TRANSPOSE)


if __name__ == '__main__':
    os.makedirs(sys.argv[1], exist_ok=True)
    for way in ('norte', 'leste', 'sul', 'oeste'):
        for phase in [None, *range(8)]:
            name = way + ('' if phase is None else '_%d' % phase) + '.png'
            frame(way, phase, 1).save(os.path.join(sys.argv[1], name))
