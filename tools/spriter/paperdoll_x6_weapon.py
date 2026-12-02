# Paper doll x6 "inhand": what ONE HAND holds (swords, sabres, daggers, axes, hammers, clubs, staves, spears,
# scythes, wands and rods), on paperdoll_x6_card.
#
# The weapon is held in the right hand, forward and raised (WEAPON_POSE: its axis from the grip to the head in the
# body's space). Tibia's view then draws it, as the official outfits that hold one do (the Champion 633, the Royal
# Costume 1457, the Dragon Knight 1444): going south it points down and left, in front of the body; going east it
# lies along the hip, pointing ahead and a little down; going north it stands up at the right of the body; going
# west the body is in front of it and hides it, unless a clear piece (a long point, a broad head) shows past it.
# Along its axis the view shortens it; across, it keeps its width (the flat of a blade is turned to the viewer).
# The icon gives the grip and the axis (weapon_icon, handle_line): the thin straight run of a handle or a blade, at
# any angle, its lower end held.
#
#   make_weapon(sprites, entry, family) -> Weapon (.frame(f), .on_top, .archetype)
import math

import numpy as np

from paperdoll_x6_card import Held, draw_card, fitted, outlined, project

# ------------------------------------------------------------------ the poses (the body's space)
# axis: grip -> head (right, forward, up); scale: icon pixels -> screen pixels across the weapon;
# hand: whose wrist holds it. One axis for all: forward, out to the right and raised. Tibia's view puts it
#   south (-(right + 0.62 up), forward - 0.62 up): left and 25 degrees down (the owner's references: 15 to 35,
#        the Royal Costume 1457's mace about 20);
#   east  (forward - 0.62 up, right - 0.62 up): ahead and 23 degrees down, from the hip (not to the foot);
#   north (right - 0.62 up, -(forward + 0.62 up)): upright, leaning a little out to the right (the Champion 633);
#   west  up and left behind the body, which hides it (633, 1457).
# The view cannot show a raised weapon long going east: its length there is its drop going south (a weapon that
# points ahead going east points down going south, as the Champion's does; the owner wants it left).
AXIS = (0.6, 0.87, 0.65)
# the least part of its length the view may leave a weapon on the screen: one pose shortens it to 0.41 going east
# (0.89 south, 1.04 north, 1.31 west), a stub at the hip there (the owner, 2026-12-02, of a serpent sword going
# east: "aumenta apenas um pouco"); the other ways are longer than this and do not change
SHORTEST = 0.55
WEAPON_POSE = {
    "sword": dict(axis=AXIS, scale=0.60, hand="r"),
    "sabre": dict(axis=AXIS, scale=0.60, hand="r"),
    "dagger": dict(axis=AXIS, scale=0.55, hand="r"),
    "axe": dict(axis=AXIS, scale=0.60, hand="r"),
    "hammer": dict(axis=AXIS, scale=0.60, hand="r"),
    "club": dict(axis=AXIS, scale=0.60, hand="r"),
    "scythe": dict(axis=AXIS, scale=0.62, hand="r"),
    "staff": dict(axis=AXIS, scale=0.62, hand="r"),
    "spear": dict(axis=AXIS, scale=0.62, hand="r"),
    "wand": dict(axis=AXIS, scale=0.58, hand="r"),
}
# where a weapon's EDGE faces in the body's space (an axe's blade, a scythe's, a sabre's curve): ahead and down,
# as the knuckles of the fist that holds it; the icon is mirrored about its handle when that puts its heavy
# side there (the owner, 2026-12-02, of an axe held with its blade up: "tbm ta invertido")
EDGE = (0.0, 1.0, -1.0)
LOPSIDED = 1.0  # icon pixels the head's weight is off the handle's line for a weapon to have a side at all
# a blade (BLADES) has its side from its curve: its edge is the outer side of the bow, as a sabre's; a curve of
# CURVED icon pixels or more counts (a straight sword's is under one)
BLADES = ("sword", "sabre", "dagger")
CURVED = 1.5
REACH = 2.0  # pixels from the wrist to the middle of the fist
# the arm that holds is bent, not hanging as the bare body's: the fist's place from there, on the screen, each way
# (going south off the chin, going east up from the knee to the hip)
NUDGE = {0: (0.0, 0.0), 1: (-1.0, -6.0), 2: (-1.0, 1.0), 3: (0.0, 0.0)}
# which ways a thing in each hand is drawn over the body: the right hand is the near one going south and east,
# the left going south and west; the other ways the body is in front of it
ON_TOP = {"r": {0: False, 1: True, 2: True, 3: False}, "l": {0: False, 1: False, 2: True, 3: True}}
# where the body is in front of the weapon (going north and west), what shows past the body's shape (the
# Citizen's, which every outfit roughly keeps) must be a clear piece or nothing: a piece with fewer than MIN_PIECE
# pixels clear of the body's edge (a sliver of a pommel above the head, a line of a blade hugging the back) is
# noise and is cut away, and a weapon left with fewer than MIN_PEEK pixels in view is not drawn at all, as the official outfits (the Champion
# 633, the Royal Costume 1457) hide theirs going west
MIN_PIECE = 8
MIN_PEEK = 12
CITIZEN = 128


# ------------------------------------------------------------------ a weapon's icon, grip and head
# icons no rule reads (a blade with no shaft, a flail, a head longer and thinner than its handle): (the grip in
# icon pixels, the head's direction)
GRIP_OVERRIDE = {
    8098: ((28.5, 21.0), (-1.0, -0.9)),  # demonwing axe: the thin handle beside a blade as long as the icon
    25952: ((17.5, 27.5), (0.0, -1.0)),  # earth heroic axe: an upright handle under a broad flat head
    786: ((17.5, 27.5), (0.0, -1.0)),  # earth heroic axe (the same icon; its vines read as a flat handle on top)
    3345: ((20.5, 10.5), (-0.6, 1.0)),  # templar scytheblade: the stub of a handle on top, the blade below it
    7428: ((9.5, 26.5), (0.1, -1.0)),  # bonebreaker (a flail): the ring of its handle at the bottom left
    21172: ((6.5, 26.5), (1.0, -1.0)),  # glooth whip: a short handle at the bottom left under a coiled lash
}
# sides no rule reads: the inferniarch slayers' serrated back bows out more than their hooked edge
SIDE_OVERRIDE = {49879: 0, 49880: 0, 49881: 0}
STEP = 0.25  # the sampling of handle_line, in icon pixels
THIN = 6.5  # a handle's (or a narrow blade's) width at most, in icon pixels
GAP = 8  # samples (2 pixels) of empty a run may jump


def _runs(on, axis):
    """for a boolean grid, at each cell the length of the run of True it is in, along the given axis"""
    on = np.moveaxis(on, axis, 0)
    fwd = np.zeros(on.shape, int)
    bwd = np.zeros(on.shape, int)
    for i in range(on.shape[0]):
        fwd[i] = (fwd[i - 1] + 1) * on[i] if i else on[i]
    for i in range(on.shape[0] - 1, -1, -1):
        bwd[i] = (bwd[i + 1] + 1) * on[i] if i < on.shape[0] - 1 else on[i]
    return np.moveaxis(np.where(on, fwd + bwd - 1, 0), 0, axis)


def _bridged(on):
    """a boolean grid with the gaps of GAP cells or fewer along its rows filled"""
    big = on.shape[1] + GAP + 2
    left = np.full(on.shape, big)
    right = np.full(on.shape, big)
    for j in range(on.shape[1]):
        left[:, j] = np.where(on[:, j], 0, (left[:, j - 1] + 1) if j else big)
    for j in range(on.shape[1] - 1, -1, -1):
        right[:, j] = np.where(on[:, j], 0, (right[:, j + 1] + 1) if j < on.shape[1] - 1 else big)
    return on | (left + right <= GAP + 1)


def handle_line(alpha):
    """the weapon's long axis in its icon, as a unit vector (sign not chosen), and a point on that run's line: the
    longest straight run of pixels (a handle, a blade, a shaft; the long axis of all pixels is fooled by a big head), as
    paperdoll_carried.handle_angle finds it, but at any angle (every 5 degrees, not only the four pixel ways: an
    orcish axe's handle climbs two pixels for one), and the part of a run that is THIN across counts three times
    (a handle, a narrow blade): a run along the edge of an axe's broad head is long but thick, and loses to the
    handle below the head. A run jumps a gap of two pixels (a hammer whose handle is drawn apart from its head).
    A pixel line (flat, upright, diagonal) is preferred by a tenth, as pixel art is drawn on them (a staircase
    sampled at 5 degrees off can score as long)"""
    h, w = alpha.shape
    ys, xs = np.nonzero(alpha)
    centre = np.array([xs.mean() + 0.5, ys.mean() + 0.5])
    reach = math.hypot(h, w) / 2 + 1
    grid = np.arange(-reach, reach, STEP)
    best, best_angle, best_point = -1e9, 0.0, centre
    for degrees in range(0, 180, 5):
        angle = math.radians(degrees)
        d = np.array([math.cos(angle), math.sin(angle)])
        n = np.array([-d[1], d[0]])
        # rows: lines along d, one every STEP across; columns: points along them
        px = centre[0] + n[0] * grid[:, None] + d[0] * grid[None, :]
        py = centre[1] + n[1] * grid[:, None] + d[1] * grid[None, :]
        ix, iy = np.floor(px).astype(int), np.floor(py).astype(int)
        ok = (ix >= 0) & (ix < w) & (iy >= 0) & (iy < h)
        on = np.zeros(ok.shape, bool)
        on[ok] = alpha[iy[ok], ix[ok]]
        # a gap of a pixel or two (a handle drawn apart from its head) does not end a run
        bridged = _bridged(on)
        length = _runs(bridged, 1) * STEP
        thin = on & (_runs(on, 0) * STEP <= THIN)
        # how much of each run is thin, from running sums along the rows
        count = np.zeros(on.shape)
        for j in range(on.shape[1]):
            count[:, j] = (count[:, j - 1] + thin[:, j]) * bridged[:, j] if j else thin[:, j]
        ends = bridged & ~np.concatenate([bridged[:, 1:], np.zeros((on.shape[0], 1), bool)], 1)
        scores = np.where(ends, length + 2 * count * STEP, -1e9)
        row = int(np.unravel_index(np.argmax(scores), scores.shape)[0])
        score = scores.max()
        if degrees % 45 == 0:
            score *= 1.1
        if score > best:
            best, best_angle, best_point = score, angle, centre + n * grid[row]
    return np.array([math.cos(best_angle), math.sin(best_angle)]), best_point


def weapon_icon(sprites, entry):
    """the item's own icon (untouched), its grip point and the unit vector from the grip to the head, in icon
    pixels. The axis is handle_line; the grip is at its lower end (a weapon's icon has its head up), the left end
    when it lies flat; GRIP_AT_TOP (paperdoll_carried) turns that, GRIP_OVERRIDE gives the ones no rule reads"""
    from paperdoll_carried import GRIP_AT_TOP
    from paperdoll_kit import icon
    rgba = np.array(icon(sprites, entry["id"]).convert("RGBA"))
    alpha = rgba[..., 3] > 0
    ys, xs = np.nonzero(alpha)
    points = np.stack([xs + 0.5, ys + 0.5], 1)
    if entry["id"] in GRIP_OVERRIDE:
        grip, head = GRIP_OVERRIDE[entry["id"]]
        axis = np.array(head, float) / np.linalg.norm(head)
        along = points @ axis
        return rgba, np.array(grip, float), axis, float(along.max() - along.min() + 1)
    axis, on_line = handle_line(alpha)
    # the head is up (or, lying flat, at the right)
    if axis[1] > 0.2 or (abs(axis[1]) <= 0.2 and axis[0] < 0):
        axis = -axis
    if entry["id"] in GRIP_AT_TOP:
        axis = -axis
    along = points @ axis
    low, high = along.min(), along.max()
    # the handle's own line: the middle of the pixels of the weapon's lower third that lie on the run handle_line
    # found (a butcher's axe's lower third is its handle AND the foot of a blade as long as the icon, beside it:
    # the middle of both was in the blade, and the fist held the blade's joint with the handle hanging loose)
    across = np.array([-axis[1], axis[0]])
    lower = points[along <= low + (high - low) * 0.3]
    handle = lower[np.abs((lower - on_line) @ across) <= THIN / 2]
    line = float(np.median((handle if len(handle) else lower) @ across))
    grip = axis * (low + (high - low) * 0.12) + across * line  # a hand's width from the pommel
    return rgba, grip, axis, float(high - low + 1)


def heavy_side(icon, grip, axis):
    """which side of the handle's line the weapon's head is on: +1 the side of (-axis.y, axis.x), -1 the other,
    0 for a weapon with no side (a sword, a mace, a spear)"""
    ys, xs = np.nonzero(icon[..., 3] > 0)
    rel = np.stack([xs + 0.5, ys + 0.5], 1) - np.array(grip)
    along = rel @ np.array(axis)
    off = rel @ np.array([-axis[1], axis[0]])
    head = along > along.max() * 0.45  # the handle's half says nothing
    if not head.any():
        return 0
    mean = float(off[head].mean())
    return 0 if abs(mean) < LOPSIDED else (1 if mean > 0 else -1)


def curve_side(icon, grip, axis):
    """which side of the handle's line a curved blade bows out to (its edge), as heavy_side counts sides, or 0 for a
    straight one: the middle of the blade measured off the chord from the grip to the tip. The weight of a curved
    blade says little (a djinn blade's tip bends back to its line, and it was drawn with its edge up)"""
    ys, xs = np.nonzero(icon[..., 3] > 0)
    rel = np.stack([xs + 0.5, ys + 0.5], 1) - np.array(grip)
    chord = rel[np.argmax(rel @ np.array(axis))]
    chord = chord / max(float(np.linalg.norm(chord)), 1e-6)
    along = rel @ chord
    off = rel @ np.array([-chord[1], chord[0]])
    blade = (along > along.max() * 0.35) & (along < along.max() * 0.9)
    if not blade.any():
        return 0
    bow = float(off[blade].mean())
    if abs(bow) < CURVED:
        return 0
    # the chord's own normal to the handle's
    turn = float(np.array([-chord[1], chord[0]]) @ np.array([-axis[1], axis[0]]))
    return 1 if bow * turn > 0 else -1


class Weapon(Held):
    def __init__(self, sprites, entry, family, body_json=None):
        super().__init__(sprites, entry, body_json)
        self.family = family
        self.pose = WEAPON_POSE[family]
        self.archetype = "inhand " + family
        self.icon, self.grip, self.axis, self.length = weapon_icon(sprites, entry)
        self.on_top = dict(ON_TOP[self.pose["hand"]])
        self.side = heavy_side(self.icon, self.grip, self.axis)
        if family in BLADES:
            self.side = curve_side(self.icon, self.grip, self.axis) or self.side
        self.side = SIDE_OVERRIDE.get(entry["id"], self.side)

    def draw(self, frame):
        card = self.card(frame)
        if not self.on_top[frame[0]]:
            # whether it shows at all is the standing frame's choice, so that a walk does not make it blink
            way, moving, phase, mounted = frame
            stand = (way, False, 0, mounted)
            card = self.peeking(card, frame, self.peeking(self.card(stand), stand).any())
        return outlined(card)

    def card(self, frame):
        """the weapon's card in a frame, not outlined"""
        way = frame[0]
        pose = self.pose
        axis3 = np.array(pose["axis"], float)
        axis3 = axis3 / np.linalg.norm(axis3)
        on_screen = project(axis3, way)  # a unit of the weapon's length on the screen
        length = float(np.linalg.norm(on_screen))
        direction = on_screen / max(length, 1e-6)
        length = max(length, SHORTEST)  # going east (0.41 of it) the stub reads as nothing; the others are past it
        scale = pose["scale"]
        # along the weapon the view shortens it; across it (its flat) it keeps its width
        u = direction * scale * length
        v = np.array([-direction[1], direction[0]]) * scale
        # the icon's own frame: its axis (grip -> head) and its normal; icon x and icon y on the screen
        a = self.axis
        n = np.array([-a[1], a[0]])
        if self.side:
            edge3 = np.array(EDGE, float)
            edge3 = edge3 - (edge3 @ axis3) * axis3  # square to the weapon
            if self.side * float(v @ project(edge3, way)) < 0:
                v = -v  # the icon mirrored about its handle: the edge to its place
        across = u * a[0] + v * n[0]
        along = u * a[1] + v * n[1]
        # the fist is past the wrist, along the forearm
        wrist, elbow = self.joint(frame, pose["hand"] + "_wrist"), self.joint(frame, pose["hand"] + "_elbow")
        arm = wrist - elbow
        fist = wrist + arm / max(float(np.linalg.norm(arm)), 1e-6) * REACH
        anchor = np.round(fist + np.array(NUDGE[way])) + 0.5
        anchor = fitted(anchor, self.icon, self.grip, across, along)
        return draw_card(self.icon, self.grip, across, along, anchor)

    def peeking(self, card, frame, shown=None):
        """the card behind the body, without the pieces too small to read past it (MIN_PIECE), or nothing when
        too little is left (MIN_PEEK); `shown` overrides that last choice"""
        from outfit_parts import frame_of
        from scipy import ndimage
        body = np.array(frame_of(self.sprites, CITIZEN, frame))[..., 3] > 0
        seen = (card[..., 3] > 0) & ~body
        if np.count_nonzero(seen) * 2 >= np.count_nonzero(card[..., 3] > 0):
            return card  # mostly in view (going north): every piece of it is the weapon, held behind the fist
        edge = ndimage.binary_dilation(body, structure=np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]]))
        pieces, count = ndimage.label(seen, structure=np.ones((3, 3)))
        clear = np.bincount(pieces[seen & ~edge], minlength=count + 1)
        small = np.isin(pieces, np.nonzero(clear < MIN_PIECE)[0]) & seen
        card = card.copy()
        card[small] = 0
        if not (np.count_nonzero(seen & ~small) >= MIN_PEEK if shown is None else shown):
            card[...] = 0
        return card


def make_weapon(sprites, entry, family, body_json=None):
    if family not in WEAPON_POSE:
        return None
    return Weapon(sprites, entry, family, body_json)
