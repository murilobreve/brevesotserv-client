"""Swords, axes, clubs, daggers and spears in their 72 poses. One drawing on squares (grid.py) is turned into one
picture for each hold (turn.py) and pasted to the hand in every pose: so a weapon has one size on foot and in the
saddle, never slides through the fist and never boils. HOW_TO_DRAW.md tells the format of the drawings.
"""

import os

import numpy as np

import paperdoll_wardrobe_kit as kit
from paperdoll_forge import hands, loose
from paperdoll_forge.weapons import grid
from paperdoll_forge.weapons.turn import CANVAS, HOLDS, MIDDLE, turn

# weapons.txt: {look: (kind, how many hands hold it)}
WEAPONS = {}
for _line in open(os.path.join(grid.HERE, "weapons.txt"), encoding="utf-8"):
    if not _line.startswith("#"):
        _look, _kind, _hands, _ = (part.strip() for part in _line.split("|"))
        WEAPONS[int(_look)] = _kind, int(_hands)
LOOKS = sorted(WEAPONS)

# going west the far hand swings against the near one, half a walk apart (the official outfits 335 and 1331)
STEPS = {**hands.RIGHT_STEPS, 3: hands.RIGHT_STEPS[3][4:] + hands.RIGHT_STEPS[3][:4]}
# going west the far hand is hidden and the weapon lies behind the head. Here is its fist, on foot and mounted, and
# the left edge of the helmet
WEST = {False: ((40, 36), 30), True: ((33, 31), 23)}
# squares from fist to tip: on foot a shorter one does not show beyond the helmet
SHORTEST = {"axe": 12, "club": 14}
# mounted, a two-handed haft runs through the other fist, which is in view at (26, 36)
WEST_BOTH = (34, 38)
# riding west a pole runs through the raised fist, under the face
POLE_WEST = (28, 38)


class Weapon:
    def __init__(self, look):
        self.look = look
        self.kind, self.hands = WEAPONS[look]
        self.grid = grid.read(look)
        self.pictures = {}

    @property
    def heavy(self):
        return self.hands == 2 and self.kind in ("axe", "club") and not self.grid.pole

    def west(self, mounted):
        """where the fist would be going west; None for daggers and the like on foot, which are too short to be
        seen beyond the helmet"""
        reach = int(self.grid.fist * 0.97)
        (x, y), helmet = WEST[mounted]
        if mounted and self.hands == 2:
            return WEST_BOTH
        if not mounted and self.grid.fist < SHORTEST.get(self.kind, 15):
            return None
        # nine pixels of it at least look out beside the helmet: more than half of any head
        return min(x, helmet - 9 + reach), y

    def hold(self, way, mounted):
        """the name in turn.HOLDS; None when nothing is seen"""
        if self.grid.pole:
            if mounted and way == 1:
                return "lean"  # riding east a pole stands up beside the face
            return "pole" if way in (0, 1) else "pole_s"
        if way == 3:
            return "north" if self.west(mounted) else None
        if way:
            return "steep" if self.heavy and not mounted else "lean"
        if mounted:
            return "saddle" if self.grid.fist <= 26 else "lean"
        return self.grid.options.get("north") or self.north()

    def north(self):
        """the steepest hold in which the leading side stays inside the frame"""
        most = hands.RIGHT[0][0] + max(x for x, _ in STEPS[0])
        for hold in ("north", "north3"):
            if np.nonzero(self.picture(hold, 0)[..., 3])[1].max() - MIDDLE + most <= 62:
                return hold
        return "north2"

    def picture(self, hold, way):
        """one hold as a picture; going south it is the east one, going west the north one, with x and y swapped"""
        way = 0 if way == 1 or self.grid.pole else way  # a pole's picture is the same in all ways
        if (hold, way) not in self.pictures:
            g = self.grid
            squares, colours = g.squares, g.colours
            if way == 3:  # grip and guard would only leave crumbs above the helmet
                squares = squares.copy()
                squares[max(0, g.fist - (7 if self.kind == "sword" else 3)) :] = -1
            ids = turn(squares, g.fist, g.axis, hold, heavy=g.heavy)
            if way != 3:
                ids = self.no_crumb(ids, hold)
            if way == 2 and self.kind in ("sword", "dagger"):
                ids, colours = self.dark_pommel(ids, hold)
            if way:
                ids = ids.T
            canvas = np.zeros((CANVAS, CANVAS, 4), np.uint8)
            on = ids >= 0
            canvas[on, :3] = colours[ids[on]]
            canvas[on, 3] = 255
            self.pictures[hold, way] = kit.outlined(canvas)
        return self.pictures[hold, way]

    def butt(self, ids, hold):
        """the pixels that look out behind the fist, and how far behind each one is"""
        y, x = np.mgrid[0:CANVAS, 0:CANVAS] - MIDDLE
        near = (np.abs(x) <= 1) & (np.abs(y) <= 2) | (np.abs(x) <= 2) & (np.abs(y) <= 1)
        (ax, ay), _ = HOLDS[hold]
        along = x * ax + y * ay
        return (ids >= 0) & ~near & (along < 0), -along

    def no_crumb(self, ids, hold):
        """a pommel of which only one or two pixels look out from under the fist is left away"""
        rest, _ = self.butt(ids, hold)
        return np.where(rest, -1, ids) if 0 < rest.sum() < 3 else ids

    def dark_pommel(self, ids, hold):
        """going south the pommel lies under the chin: two pixels of it stay, beside the fist, in its darkest tone"""
        rest, far = self.butt(ids, hold)
        colours = self.grid.colours
        if not rest.any():
            return ids, colours
        used = np.unique(ids[rest])
        light = kit.lab(colours[used])[:, 0]
        used = used[light > 14] if (light > 14).any() else used
        dark = colours[used[np.argmin(kit.lab(colours[used])[:, 0])]]
        places = np.argwhere(rest)
        places = places[np.argsort(far[rest], kind="stable")]
        colours = np.vstack([colours, (np.minimum(1, 60 / max(1, dark.max())) * dark).astype(np.uint8)])
        ids = np.where(rest, -1, ids)
        for y, x in places[:2]:
            ids[y, x] = len(colours) - 1
        return ids, colours

    def hand(self, pose):
        """where the middle of the fist is, in whole pixels"""
        way, moving, phase, mounted = pose
        if way == 3 and not self.grid.pole:
            at = self.west(mounted)
        elif way == 3 and mounted:
            at = POLE_WEST
        else:
            at = (hands.RIGHT_RIDING if mounted else hands.RIGHT)[way]
        return np.array(at) + ((hands.SWAY if mounted else STEPS)[way][phase] if moving else (0, 0))

    def slide(self, picture, way, mounted):
        """a pole passes through the fist until both ends are inside the frame, the same for the whole walk"""
        run = np.array((hands.SWAY if mounted else STEPS)[way] + [(0, 0)])
        run = run + self.hand((way, False, 0, mounted)) - MIDDLE
        ys, xs = np.nonzero(picture[..., 3])
        return max(0, max(xs.max() + run[:, 0].max(), ys.max() + run[:, 1].max()) - 62)

    def places(self, pose, picture, hold):
        """the middle of the fist, and where the picture's own fist goes"""
        hand = self.hand(pose)
        if self.grid.pole:
            return hand, hand - self.slide(picture, pose[0], pose[3])
        if hold == "saddle":  # a very long blade is held a little lower on the raised arm
            top = np.nonzero(picture[..., 3])[0].min() - MIDDLE + hands.RIGHT_RIDING[0][1]
            hand = hand + (0, min(3, max(0, 1 - top)))
        return hand, hand

    def frame(self, pose):
        way, _, _, mounted = pose
        hold = self.hold(way, mounted)
        if hold is None:
            return np.zeros((64, 64, 4), np.uint8)
        picture = self.picture(hold, way)
        hand, at = self.places(pose, picture, hold)
        out = hands.paste(picture, at)
        if way != 3:
            out = hands.fist(out, hand, way, kit.body(pose)[..., 3] > 0)
        return hands.closed(out)

    def lost(self):
        """how many coloured pixels the frame cuts off in the worst pose"""
        worst = 0
        for pose in kit.POSES:
            hold = self.hold(pose[0], pose[3])
            if hold is None:
                continue
            picture = self.picture(hold, pose[0])
            kept = hands.paste(picture, self.places(pose, picture, hold)[1])[1:-1, 1:-1]
            worst = max(worst, (picture[..., :3].max(-1) > 24).sum() - (kept[..., :3].max(-1) > 24).sum())
        return int(worst)


def frames(look):
    weapon = Weapon(look)
    out = {pose: weapon.frame(pose) for pose in kit.POSES}
    for mounted in (False, True):
        hold = weapon.hold(3, mounted)
        if hold and not weapon.grid.pole:  # going west the man is drawn over it: without the crumbs he would leave
            uncut = weapon.picture(hold, 0).transpose(1, 0, 2)
            uncut = hands.paste(uncut, weapon.hand((3, False, 0, mounted)))
            out |= loose.whole_walk(out.get, weapon.hand, uncut, mounted)
    return out


def faults(look):
    """what is wrong with a drawing, as sentences"""
    lost = Weapon(look).lost()
    return [f"the frame cuts {lost} px of it: make it shorter or narrower"] if lost else []
