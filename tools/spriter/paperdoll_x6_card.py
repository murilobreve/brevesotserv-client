# Paper doll x6 "inhand", the core: things HELD, drawn from ONE pose in the body's space (paperdoll_x6_card).
#
# The owner (2026-12-02), of the layers so far (a sword on the back was a thin line, a pose of its own each way):
# "usando essa perspectiva, na frente, com os bonecos andando com a arminha ... tinha que ser coerente com a
# perspectiva. Esse é o principal aspecto." His references: a figure going south, the weapon in its right hand
# pointing down and to the left of the screen, the shield on its left arm, face to the viewer.
#
# So nothing here is a pose per way. A thing is a flat CARD (the item's icon) with a place and two axes in the
# BODY's space (right, forward, up), and Tibia's view puts it on the screen: the ground is flat on the screen
# (east = right, south = down) and what is high is drawn up and to the left (UP). Turning the figure turns the
# card with it, and the four ways come out as the official outfits draw theirs (the Champion 633, the Royal
# Costume 1457, the Dragon Knight 1444): a weapon held forward and raised points down-left going south, lies
# along the hip going east, stands up at the right going north, and going west is behind the body with its
# point past the head; the shield shows its face going south and west and its back going north and east.
#
# The families are in their own files, all on this core: paperdoll_x6_weapon (what one hand holds),
# paperdoll_x6_shield, paperdoll_x6_ranged (bows and crossbows); paperdoll_x6_inhand.make_x6 picks one.
#
#   project(vector, way)        a vector of the body's space (right, forward, up) on the screen
#   joints_of()                 the body's joints in each of the 72 frames (tibia-body.json, the Citizen's)
#   draw_card(icon, origin, across, along, anchor)   the icon on the screen by one affine map, by vote
#   fitted(anchor, icon, origin, across, along)      the anchor moved so that the card stays in the frame
#   outlined(picture)           Tibia's black outline around it
#   Held                        the base of a held thing: joints, the damped walk, frames kept
#
# The card is drawn by vote: each screen pixel asks 4 x 4 points of the icon (the turn and the shrink are one
# affine map) and takes the colour most of them see, the icon's own outline left out of the vote; then Tibia's
# black outline goes around the shape. An icon pixel is never blended, so the colours stay the icon's.
import json
import math
import os

import numpy as np
from PIL import Image

from outfit_parts import FRAMES

HERE = os.path.dirname(os.path.abspath(__file__))

# ------------------------------------------------------------------ Tibia's view
# the body's axes on the screen, by the way it faces (0 N, 1 E, 2 S, 3 W); the screen's y grows downward
RIGHT = {0: (1.0, 0.0), 1: (0.0, 1.0), 2: (-1.0, 0.0), 3: (0.0, -1.0)}
FORWARD = {0: (0.0, -1.0), 1: (1.0, 0.0), 2: (0.0, 1.0), 3: (-1.0, 0.0)}
SLANT = 0.62  # a unit of height is drawn this far up and this far left (the figure's own lean: head to pelvis)
UP = (-SLANT, -SLANT)


def project(vector, way):
    """a vector of the body's space (right, forward, up) on the screen"""
    r, f, u = vector
    return np.array([r * RIGHT[way][0] + f * FORWARD[way][0] + u * UP[0],
                     r * RIGHT[way][1] + f * FORWARD[way][1] + u * UP[1]])


OUTLINE = (0, 0, 0, 255)
_cache = {}


def joints_of(body_json=None):
    path = body_json or os.path.join(HERE, "tibia-body.json")
    if path not in _cache:
        data = json.load(open(path))
        _cache[path] = {tuple(f["frame"]): {k: np.array(v) for k, v in f["joints"].items()} for f in data["frames"]}
    return _cache[path]


# ------------------------------------------------------------------ the card
def is_dark(rgb):
    return int(rgb[0]) + int(rgb[1]) + int(rgb[2]) < 90


def strip_outline(rgba):
    """the icon without its own black outline: the dark pixels on its edge are marked (alpha 128), so the vote
    takes them only where nothing else is"""
    a = rgba.copy()
    opaque = a[..., 3] > 0
    h, w = opaque.shape
    pad = np.pad(opaque, 1)
    edge = opaque & ~(pad[:-2, 1:-1] & pad[2:, 1:-1] & pad[1:-1, :-2] & pad[1:-1, 2:])
    dark = (a[..., :3].astype(int).sum(-1) < 90)
    a[..., 3] = np.where(opaque, np.where(edge & dark, 128, 255), 0)
    return a


def draw_card(icon, origin, across, along, anchor, size=64, samples=4, keep=0.4, mirror=False):
    """the icon on the screen: icon point `origin` at `anchor`, an icon pixel to the right moves `across` on the
    screen and one down moves `along`. Returns size x size x 4 without an outline."""
    src = strip_outline(icon)
    sh, sw = src.shape[:2]
    m = np.array([[across[0], along[0]], [across[1], along[1]]], float)
    inv = np.linalg.inv(m)
    # only the screen box the card can reach
    corners = np.array([[0, 0], [sw, 0], [0, sh], [sw, sh]], float) - np.array(origin)
    reach = corners @ m.T + np.array(anchor)
    x0, y0 = np.floor(reach.min(0)).astype(int) - 1
    x1, y1 = np.ceil(reach.max(0)).astype(int) + 1
    out = np.zeros((size, size, 4), np.uint8)
    offsets = (np.arange(samples) + 0.5) / samples
    for y in range(max(0, y0), min(size, y1)):
        for x in range(max(0, x0), min(size, x1)):
            votes, seen, edge = {}, 0, None
            for oy in offsets:
                for ox in offsets:
                    q = inv @ (np.array([x + ox, y + oy]) - np.array(anchor)) + np.array(origin)
                    ix, iy = int(math.floor(q[0])), int(math.floor(q[1]))
                    if mirror:
                        ix = sw - 1 - ix
                    if 0 <= ix < sw and 0 <= iy < sh and src[iy, ix, 3] > 0:
                        seen += 1
                        colour = tuple(int(c) for c in src[iy, ix, :3])
                        if src[iy, ix, 3] == 128:
                            edge = colour
                        else:
                            votes[colour] = votes.get(colour, 0) + 1
            if seen >= keep * samples * samples:
                colour = max(votes.items(), key=lambda kv: kv[1])[0] if votes else edge
                out[y, x] = (*colour, 255)
    return out


def outlined(picture, colour=OUTLINE):
    """Tibia's outline: a black pixel on every empty pixel beside the shape (4 neighbours)"""
    opaque = picture[..., 3] > 0
    pad = np.pad(opaque, 1)
    near = pad[:-2, 1:-1] | pad[2:, 1:-1] | pad[1:-1, :-2] | pad[1:-1, 2:]
    out = picture.copy()
    out[near & ~opaque] = colour
    return out


def darker(rgb, factor):
    return tuple(int(max(0, min(255, c * factor))) for c in rgb)




def card_box(icon_shape, origin, across, along, anchor):
    """the screen box (x0, y0, x1, y1) an icon's opaque box reaches under the map"""
    h, w = icon_shape[:2]
    m = np.array([[across[0], along[0]], [across[1], along[1]]], float)
    corners = (np.array([[0, 0], [w, 0], [0, h], [w, h]], float) - np.array(origin)) @ m.T + np.array(anchor)
    return corners[:, 0].min(), corners[:, 1].min(), corners[:, 0].max(), corners[:, 1].max()


def opaque_box(icon):
    ys, xs = np.nonzero(icon[..., 3] > 0)
    return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1


def fitted(anchor, icon, origin, across, along, size=64, margin=1):
    """the anchor moved (whole pixels) so that the card's opaque pixels, and their outline, stay inside the frame
    (the pixels themselves, not their box: a diagonal icon's box has empty corners); a card bigger than the frame
    is left where it is on that axis"""
    ys, xs = np.nonzero(icon[..., 3] > 0)
    m = np.array([[across[0], along[0]], [across[1], along[1]]], float)
    points = (np.stack([xs + 0.5, ys + 0.5], 1) - np.array(origin)) @ m.T + np.array(anchor)
    low, high = points.min(0) - 0.5, points.max(0) + 0.5
    move = np.zeros(2)
    for k in range(2):
        if high[k] - low[k] > size - 2 * margin:
            continue
        if low[k] < margin:
            move[k] = math.ceil(margin - low[k])
        elif high[k] > size - margin:
            move[k] = -math.ceil(high[k] - (size - margin))
    return np.array(anchor) + move


class Held:
    """a held thing: its 72 frames drawn once each; `damp`: how much of the walk's swing its joint follows"""
    archetype = "inhand"
    on_top = None

    def __init__(self, sprites, entry, body_json=None):
        self.sprites, self.entry = sprites, entry
        self.joints = joints_of(body_json)
        self._frames = {}

    def joint(self, frame, name, follow=0.6):
        """a joint in a frame: its standing place plus part of the walk's swing (the fit of a walking wrist is a
        pixel or two off, and a weapon three times the arm's length makes that a jump)"""
        way, moving, phase, mounted = frame
        stand = self.joints[(way, False, 0, mounted)][name]
        return stand + (self.joints[frame][name] - stand) * follow

    def draw(self, frame):
        raise NotImplementedError

    def frame(self, frame):
        if frame not in self._frames:
            self._frames[frame] = self.draw(frame)
        return self._frames[frame]
