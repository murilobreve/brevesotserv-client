"""Paper doll: sets that an image generator painted in the doll's own pixels.

    python3 tools/spriter/paperdoll_sheets.py [--pb2 <dir>] read <picture> <set> [--model robe]
        -> paperdoll_atelier/painted/<set>.<model>.png, as paperdoll_painted.py makes it

The sheet is 1344 x 768. Its lower half shows a figure four times, walking south and north, riding south and north, in
squares of 7 x 7, in the pose and size of the model (an official outfit) that stands in the upper half. Nothing is brought
down here: every square is one pixel. Flat magenta is the body itself, hair or skin: there the layer has a hole.
"""

import argparse
import os

import numpy as np
from PIL import Image
from scipy.ndimage import binary_dilation, binary_fill_holes, label

import paperdoll_painted as painted_
import paperdoll_wardrobe_kit as kit
from paperdoll_atelier import painted
from paperdoll_atelier.mould import mould
from paperdoll_wardrobe_kit import spread

SQUARE, TOP, LEFT = 7, 418, 153  # of a pixel; where the lower half and the figures begin
SIZE = (1344, 768)


def magenta(a):
    r, g, b = (a[..., i].astype(int) for i in range(3))
    return (r > 170) & (b > 150) & (g < 95) & (abs(r - b) < 75)


def figures(a):
    """the four figures: (left, top, right, bottom, mask), and the colour of the ground"""
    ground = np.median(a[TOP + 2 : -8, LEFT + 7 : -4].reshape(-1, 3), 0)
    on = np.abs(a - ground).max(-1) > 30
    on[:TOP], on[:, :LEFT] = False, False
    pieces, count = label(binary_dilation(on, iterations=2))
    out = []
    for i in range(1, count + 1):
        mask = (pieces == i) & on
        if mask.sum() > 6000:
            ys, xs = np.nonzero(mask)
            out.append((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1, mask))
    return sorted(out, key=lambda one: one[0]), ground


def begin(a, mask, axis):
    """where the squares begin along an axis: their edges are where the picture changes"""
    steps = np.abs(np.diff(np.where(mask[..., None], a, 128), axis=axis)).sum(2).sum(1 - axis)
    return max(range(SQUARE), key=lambda at: steps[(at - 1) % SQUARE :: SQUARE].sum())


def pixels(a, figure, ground):
    """a figure in its own pixels, RGBA"""
    left, top, right, bottom, mask = figure
    at = []
    for low, high, axis in ((left, right, 1), (top, bottom, 0)):
        first = low - (low - begin(a, mask, axis)) % SQUARE
        first += SQUARE if low - first > 4 else 0
        at.append((first, int(np.ceil((high - first - 2) / SQUARE))))
    (x, w), (y, h) = at
    out = np.zeros((h, w, 4))
    middle = lambda j, i: np.s_[y + j * SQUARE + 1 : y + (j + 1) * SQUARE - 1, x + i * SQUARE + 1 : x + (i + 1) * SQUARE - 1]
    for j in range(h):
        for i in range(w):
            if mask[middle(j, i)].mean() >= 0.5:
                out[j, i, 3] = 255
    out[..., 3] = np.where(binary_fill_holes(out[..., 3] > 0), 255, 0)
    for j, i in np.argwhere(out[..., 3] > 0):
        out[j, i, :3] = np.median(a[middle(j, i)].reshape(-1, 3), 0)
    for _ in range(2):  # an edge half ground is not of the drawing
        on = np.pad(out[..., 3] > 0, 1)
        rim = on[1:-1, 1:-1] & ~(on[:-2, 1:-1] & on[2:, 1:-1] & on[1:-1, :-2] & on[1:-1, 2:])
        colour = out[..., :3]
        grey = (np.abs(colour - ground).max(-1) < 62) & (np.ptp(colour, axis=-1) < 22) & (colour.max(-1) > 58)
        out[rim & grey] = 0
    return out


def laid(figure, pose, model):
    """the figure in its 64 x 64 frame, on the doll: where it covers the model best"""
    there = painted_.official(model, pose)[0][..., 3] > 0
    (_, left), (bottom, right) = np.argwhere(there).min(0), np.argwhere(there).max(0) + 1
    h, w = figure.shape[:2]
    best = (-1, 0, 0)
    for y in range(max(bottom - h - 4, 0), min(bottom - h + 5, 65 - h)):
        for x in range(max(min(right - w, left) - 4, 0), min(max(right - w, left) + 5, 65 - w)):
            here = np.zeros((64, 64), bool)
            here[y : y + h, x : x + w] = figure[..., 3] > 0
            best = max(best, ((here & there).sum() / (here | there).sum(), y, x))
    out = np.zeros((64, 64, 4))
    out[best[1] : best[1] + h, best[2] : best[2] + w] = figure
    dx, dy = painted_.PLACE[model][pose[0], pose[3]]
    return painted_.shifted(out.transpose(2, 0, 1), dy, dx).transpose(1, 2, 0), best[0]


def read(path, name, model):
    image = Image.open(path).convert("RGB")
    a = np.asarray(image if image.size == SIZE else image.resize(SIZE, Image.LANCZOS)).astype(float)
    found, ground = figures(a)
    if len(found) != 4:
        raise SystemExit(f"{path}: {len(found)} figures")
    out, match = np.zeros((128, 256, 4), np.uint8), []
    for i, (key, pose) in enumerate(painted_.FIGURES.items()):
        picture, how = laid(pixels(a, found[i], ground), pose, model)
        match.append(how)
        light, on = picture[..., :3] @ kit.LUMA, picture[..., 3] > 0
        ink = on & (light < 30)
        picture[ink, :3] = np.minimum(picture[ink][:, :3], 14)
        bare = on & magenta(picture)
        r, g, b = (picture[..., c] for c in range(3))
        # its shaded edge, but not a pink or purple item beside it
        low, high = np.minimum(r, b), np.maximum(r, b)
        rosy = on & ~bare & (low - g > 28) & (g < 0.62 * low) & (abs(r - b) < 0.42 * high)
        if rosy.sum() > 0.6 * bare.sum():  # there is such an item
            rosy &= (g < 0.34 * low) & (abs(r - b) < 0.24 * high)
        for _ in range(2):
            bare |= rosy & spread(bare, 1)
        # the black line round bare skin is the body's own
        paint, near = on & ~bare & ~ink, spread(bare, 1)
        bare |= ink & near & ~spread(paint, 1)
        picture = picture.round().astype(np.uint8)
        covered = np.where(bare[..., None], 0, picture).astype(np.uint8)
        part = painted_.cut(covered, pose, model, painted_.marks_of(name)[0].get(key, ()))
        m = mould(pose)
        head = np.argwhere(m["hair"] | m["face"])
        rows = np.mgrid[:64, :64][0]
        low = bare & (spread(m["arm"] | m["hand"], 2) & ~spread(m["hair"] | m["face"], 1) | (rows > head[:, 0].max() + 1))
        part[bare], part[low] = painted.BARE_HEAD, painted.BARE
        out[:64, 64 * i : 64 * i + 64] = picture
        flat = out[64:, 64 * i : 64 * i + 64]
        for number, colour in enumerate((*painted.PARTS.values(), painted.CLOAK_COLOUR, *painted.BARE_COLOURS)):
            flat[part == number] = (*colour, 255)
        out[:64, 64 * i : 64 * i + 64][part < 0] = 0
    target = f"{painted.FOLDER}/{name}.{model}.png"
    painted_.save(out, target)
    return target, match


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--pb2", help="the folder of appearances_pb2.py")
    command = parser.add_subparsers(dest="what", required=True).add_parser("read")
    command.add_argument("picture")
    command.add_argument("set")
    command.add_argument("--model", choices=("plate", "robe"), default="plate")
    args = parser.parse_args()
    if args.pb2:
        os.environ["PAPERDOLL_PB2"] = args.pb2
    target, match = read(args.picture, args.set, args.model)
    print(target, " ".join(f"{one:.2f}" for one in match))


if __name__ == "__main__":
    main()
