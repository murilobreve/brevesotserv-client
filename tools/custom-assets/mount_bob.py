"""The bob of a mount that walks: its body goes up and down with the rider, its head a little more.

    python3 tools/custom-assets/mount_bob.py <folder of the steps> <folder to write them to>

Painted steps (tools/spriter/PAINTED_SHEETS.md) keep the body still and move the legs, and a mount that does not move
looks stiff under a rider who does. CipSoft's mounts carry him: Noble Lion, Midnight Panther and Mystic Jaguar move by
BODY, whole pixels, the feet stay on the ground, and the Mystic Jaguar's head goes one pixel further (HEAD). Going south
and north the picture moves along x, going east and west along y.
"""

import os
import sys

import numpy as np
from PIL import Image

BODY = {"sul": (-1, 0, 1, 0), "leste": (-1, 0, 1, 0), "norte": (1, 2, 1, 0), "oeste": (1, 2, 1, 0)}
HEAD = {"sul": (0, 0, 1, 1), "leste": (0, 0, 1, 1), "norte": (0, 1, 1, 0), "oeste": (0, 1, 1, 0)}
NO_HEAD = (0, 0, 0, 0)
# per art folder and way: where the legs begin (x or y; from there on nothing moves) and the head's box (x, y, x, y)
SHAPES = {
    "onca": {
        "sul": (54, (0, 40, 48, 56)),
        "leste": (53, (50, 0, 64, 52)),
        "norte": (54, (0, 0, 53, 28)),
        "oeste": (53, (0, 0, 28, 52)),
    },
    "caramelo": {
        "sul": (53, (0, 33, 48, 57)),
        "leste": (53, (46, 0, 64, 48)),
        "norte": (55, (0, 0, 64, 26)),
        "oeste": (53, (0, 0, 31, 49)),
    },
    "jacare": {
        "sul": (54, (30, 47, 52, 64)),
        "leste": (52, (43, 0, 64, 47)),
        "norte": (54, (0, 0, 64, 29)),
        "oeste": (54, (0, 0, 29, 49)),
    },
    # no box: the pigeon nods in its own steps, the mule has no head
    "pombo": {"sul": (60, NO_HEAD), "leste": (57, NO_HEAD), "norte": (60, NO_HEAD), "oeste": (56, NO_HEAD)},
    "mula": {"sul": (54, NO_HEAD), "leste": (50, NO_HEAD), "norte": (55, NO_HEAD), "oeste": (54, NO_HEAD)},
}


def moved(picture, standing, legs, box, body, head):
    """a step with its head and its body moved; the arrays lie so that the movement is along y"""
    out = picture.copy()
    x0, y0, x1, y1 = box
    mask = np.zeros(picture.shape[:2], bool)
    mask[y0:y1, x0:x1] = True
    mask &= (standing[..., 3] > 0) & (picture == standing).all(-1)  # the head is the standing one, a paw is not
    if head:
        out[mask] = 0
        ys, xs = np.nonzero(mask)
        out[ys + head, xs] = picture[ys, xs]
    still = out.copy()
    if body > 0:
        # where the body itself ends a little beyond that line (an ear, the rump) it moves as a whole
        whole = (still[legs : legs + body, :, 3] > 0).any(0) & ~(still[legs + 6 :, :, 3] > 0).any(0)
        out[body : legs + body] = still[:legs]
        out[:body] = 0
        out[body:, whole] = still[: len(still) - body, whole]
    elif body < 0:
        out[: legs + body] = still[-body:legs]
    return out


def main(source, target):
    name = os.path.basename(os.path.normpath(target))
    for way, (legs, box) in SHAPES[name].items():
        turned = way in ("sul", "norte")
        read = lambda file: np.asarray(Image.open(os.path.join(source, file + ".png")).convert("RGBA"))
        lay = (lambda a: a.transpose(1, 0, 2)) if turned else (lambda a: a)
        box = (box[1], box[0], box[3], box[2]) if turned else box
        standing = lay(read(way))
        for phase in range(8):
            step = moved(lay(read(f"{way}_{phase}")), standing, legs, box, BODY[way][phase % 4], HEAD[way][phase % 4])
            Image.fromarray(lay(step)).save(os.path.join(target, f"{way}_{phase}.png"))


if __name__ == "__main__":
    main(*sys.argv[1:3])
