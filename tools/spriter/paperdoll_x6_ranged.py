# Paper doll x6 "inhand": bows and crossbows, on paperdoll_x6_card.
#
# A crossbow is held with the forearm bent forward at the elbow (the fist from the elbow in the body's space, not
# the bare body's hanging wrist, which hangs at the knee going west and at the frame's edge going south).
#
# A CROSSBOW is carried in the right hand as the official Arbalester's (outfit 1449): level, pointing ahead, its
# limbs flat across, the fist at the hip. Tibia's view looks down on it: going south the stock points down the
# screen with the limbs from side to side; going east it points right with the limbs up and down; going north it
# points up, past the body; going west the body is in front of it and it is not drawn (PEEK).
#
# A BOW is the official Armoured Archer's own (outfit 1618, its second addon; the owner, 2026-12-02, after showing
# the game to friends: "Only the BOW is still not in the correct hand, not the correct way ... maybe the bow can be
# made a bit different, according to this outfit I sent you", translated): the archer's bow in each of the 72
# frames, its shape, place and pose, painted in the item's colours (paperdoll_x6_mould), so that an icicle bow is
# still icy and a composite hornbow brown and green. A card of the icon (the way before) was a chunky 32 x 32
# picture beside the hanging fist, moved up to 12 pixels to where the archer holds his: it floated. The archer's
# bow is a thin long arc, a dark outline round one or two pixels of wood, its string straight, longer than the
# figure is tall, and our hanging right fist is at its grip going east and north, two pixels above it going south
# (`SHIFT`). Layering as the archer's: going south the bow is behind the body (the upper limb behind the head, the
# lower one below the right hand) and going west behind the body (its ends past the head and the back); going east
# it lies in front of the legs and going north it stands at the right; in both the fist is drawn over the grip
# (`FIST`: what the bow covers of the bare body's fist is not drawn, so the hand holds it).
#
# The crossbow is a card with TWO axes in the body's space (the stock and the limbs): one pose seen from four
# sides. (The bow was a card too, of one axis, turned per way: `bow_icon` and the "bow" pose are kept to compare.)
#
#   make_ranged(sprites, entry, family) -> Ranged or Bow (.frame(f), .on_top, .archetype)
import numpy as np

from paperdoll_x6_card import Held, draw_card, fitted, outlined, project

# axis: the icon's long line in the body's space (right, forward, up): the stock from butt to limbs, the bow from
# tip to tip; cross: the icon's other line: the limbs, the belly (string -> grip); scale: icon -> screen pixels;
# hand: whose fist holds it; forearm: that forearm, bent at the elbow, in the body's space (the fist from the
# elbow, FOREARM long): held forward, as the Arbalester holds his crossbow
RANGED_POSE = {
    # level, pointing ahead and a little out to the right and up, the fist low ahead of the hip (the forearm down
    # at 40 degrees: level, the limbs peek past the face going west); as small as the Arbalester's (its limbs
    # about 13 pixels across): bigger, it covers the legs going south and the head going north
    "crossbow": dict(axis=(0.15, 1.0, 0.2), cross=(1.0, 0.0, 0.0), scale=0.5, hand="r", forearm=(0.0, 1.0, -0.8),
                     # the frame's edge is close: right of the fist going north, under it going east and south
                     nudge={0: (-4.0, 0.0), 1: (0.0, -3.0), 2: (0.0, -2.0), 3: (0.0, 0.0)}),
    # (no longer drawn: the bow is the archer's own now, `Bow` below; kept to compare, `Ranged(..., "bow")`)
    # the Armoured Archer's: level, across the lean; `axes`: the way's own axis; the fist raised from the hanging
    # arm's to where the archer holds it (`nudge`: going west the far arm is stretched ahead and up, behind the
    # head); `on_top`: the right hand's, but going north the bow's near half is in front of the legs;
    # `cross`: the curve out to the figure's right, away from the body, the string against it;
    # `tucked`: the ways its far half (behind the grip) is hidden by the body though the layer is drawn over it
    "bow": dict(axis=(0.45, 0.9, 0.0), axes={1: (-0.45, 0.9, 0.0), 3: (-0.45, 0.9, 0.0)}, cross=(1.0, 0.0, 0.0),
                scale=0.8, hand="r", flat=True, on_top={0: True, 1: True, 2: True, 3: False}, tucked=(2,),
                nudge={0: (-6.0, -3.0), 1: (-4.0, -5.0), 2: (-1.0, -4.0), 3: (-12.0, -12.0)}),
}

REACH = 2.0  # pixels from the wrist to the middle of the fist (a hanging arm: no `forearm` in the pose)
FOREARM = 9.0  # pixels in the body's space from the elbow to the middle of the fist (the bare body's forearm, 7-8)
# which ways a thing in each hand is drawn over the body: the right hand is the near one going south and east,
# the left going south and west; the other ways the body is in front of it
ON_TOP = {"r": {0: False, 1: True, 2: True, 3: False}, "l": {0: False, 1: False, 2: True, 3: True}}
# behind the body, a card that shows fewer pixels than this past the bare body is not drawn: a few stray pixels
# at the edge of the body read as a smudge, not as the item (the official Arbalester hides it wholly going west;
# its limbs' tip under the chin is 1-24 pixels, a bow's end past the shoulder going north and east 27 or more)
PEEK = 26


def _shape(icon):
    ys, xs = np.nonzero(icon[..., 3] > 0)
    points = np.stack([xs + 0.5, ys + 0.5], 1)
    centre = points.mean(0)
    values, vectors = np.linalg.eigh(np.cov((points - centre).T))
    return points, centre, vectors[:, 1], vectors[:, 0]  # major, minor


def _symmetry(points, centre, axis):
    """how well the shape mirrors about the line through its centre along `axis` (1: wholly)"""
    normal = np.array([-axis[1], axis[0]])
    rel = points - centre
    mirrored = rel - 2 * np.outer(rel @ normal, normal) + centre
    have = {(int(p[0]), int(p[1])) for p in points}
    return sum((int(p[0]), int(p[1])) in have for p in mirrored) / len(points)


def crossbow_icon(sprites, entry):
    """the icon, the grip on it, the unit vector along the stock (butt -> limbs) and the one along the limbs"""
    from paperdoll_kit import icon as icon_of
    icon = np.array(icon_of(sprites, entry["id"]).convert("RGBA"))
    points, centre, major, minor = _shape(icon)
    # the icons lie on a diagonal (the arbalest's and the naga's mirrored): the stock is the diagonal the shape
    # mirrors about best (the long axis of all pixels is fooled by a big drum or a wide butt)
    diagonals = [np.array([1.0, 1.0]) / np.sqrt(2), np.array([1.0, -1.0]) / np.sqrt(2)]
    stock = max(diagonals, key=lambda a: _symmetry(points, centre, a))
    normal = np.array([-stock[1], stock[0]])
    across = (points - centre) @ normal
    line = float(np.median(across))  # the stock's own line (the limbs are not always even on both sides)
    across = across - line
    along = (points - centre) @ stock
    # the limbs' end: the limbs bow forward from their tips, so the pixels halfway out to the side (the limbs,
    # neither the stock nor the tips) lie on the limbs' side of the stock's middle. (The widest end is fooled by a
    # drum or a wide butt, the tips' place by limbs swept back to the middle: both tried on the 34 icons.)
    reach = float(np.abs(across).max())
    limbs = (np.abs(across) > 0.35 * reach) & (np.abs(across) < 0.8 * reach)
    if limbs.any() and along[limbs].mean() < (along.min() + along.max()) / 2:
        stock = -stock
        along = -along
    # the hand under the stock, a third of the way from the butt (along is now negative at the butt)
    low, high = along.min(), along.max()
    grip = centre + normal * line + stock * (low + (high - low) * 0.38)
    return icon, grip, stock, np.array([-stock[1], stock[0]])


def bow_icon(sprites, entry):
    """the icon, the grip (the middle of the curve), the unit vector from tip to tip and the one from the string
    to the curve"""
    from paperdoll_kit import icon as icon_of
    icon = np.array(icon_of(sprites, entry["id"]).convert("RGBA"))
    points, centre, major, minor = _shape(icon)
    along = (points - centre) @ major
    tips = (points[along.argmin()] + points[along.argmax()]) / 2  # the middle of the string
    belly = minor if (centre - tips) @ minor >= 0 else -minor
    # the grip: the middle of the curve, where the length's middle crosses it: the pixels there that are more than
    # halfway out from the string (the wood, not the string; for a bow drawn as a filled shape, a creature or a
    # wing, its inner part, so the card does not hang off the hand by its edge)
    middle = np.abs((points - tips) @ major) < 2.5
    out = (points - tips) @ belly
    wood = middle & (out > 0.5 * float(out[middle].max())) if middle.any() else middle
    grip = points[wood].mean(0) if wood.any() else centre
    return icon, grip, major, belly


class Ranged(Held):
    def __init__(self, sprites, entry, family, body_json=None):
        super().__init__(sprites, entry, body_json)
        self.family = family
        self.pose = RANGED_POSE[family]
        self.archetype = "inhand " + family
        self.icon, self.grip, self.axis, self.cross = (crossbow_icon if family == "crossbow" else bow_icon)(sprites, entry)
        self.on_top = dict(self.pose.get("on_top") or ON_TOP[self.pose["hand"]])
        self._hidden = {}
        self.moved = {}  # how far fitted() had to move the card, each frame drawn (a check)

    def draw(self, frame):
        way = frame[0]
        pose = self.pose
        axis3 = np.array(pose.get("axes", {}).get(way, pose["axis"]), float)
        cross3 = np.array(pose["cross"], float)
        u = project(axis3 / np.linalg.norm(axis3), way) * pose["scale"]
        v = project(cross3 / np.linalg.norm(cross3), way) * pose["scale"]
        if pose.get("flat"):
            # the curve to the viewer: square to the length, on the side `cross` falls
            square = np.array([-u[1], u[0]]) / max(float(np.linalg.norm(u)), 1e-6)
            v = square * pose["scale"] * (1.0 if square @ v >= 0 else -1.0)
        a, n = self.axis, self.cross
        across = u * a[0] + v * n[0]
        along = u * a[1] + v * n[1]
        hand = pose["hand"]
        wrist, elbow = self.joint(frame, hand + "_wrist"), self.joint(frame, hand + "_elbow")
        if pose.get("forearm") is not None:
            # the forearm bent, in the body's space: the fist from the elbow
            fore = np.array(pose["forearm"], float)
            fist = elbow + project(fore / np.linalg.norm(fore), way) * FOREARM
        else:
            arm = wrist - elbow
            fist = wrist + arm / max(float(np.linalg.norm(arm)), 1e-6) * REACH
        if pose.get("nudge"):
            fist = fist + np.array(pose["nudge"][way])
        start = np.round(fist) + 0.5
        anchor = fitted(start, self.icon, self.grip, across, along)
        self.moved[frame] = tuple(anchor - start)
        card = draw_card(self.icon, self.grip, across, along, anchor)
        if not self.on_top[way] and self.hidden(frame, card):
            card[...] = 0
        if way in pose.get("tucked", ()):
            # the half behind the grip is behind the body: what the body (and a pixel around it, where a helmet
            # or an armour is drawn) covers of it is not drawn
            body = self.body(frame)
            if body is not None:
                ys, xs = np.mgrid[0:card.shape[0], 0:card.shape[1]]
                far = ((xs + 0.5 - anchor[0]) * u[0] + (ys + 0.5 - anchor[1]) * u[1]) < 0
                pad = np.pad(body, 1)
                near = pad[1:-1, 1:-1] | pad[:-2, 1:-1] | pad[2:, 1:-1] | pad[1:-1, :-2] | pad[1:-1, 2:]
                card[far & near] = 0
        return outlined(card)

    def hidden(self, frame, card):
        """behind the body, whether it is left out: decided once per way (standing), so that it does not blink
        in and out while walking"""
        way, moving, phase, mounted = frame
        key = (way, mounted)
        if key not in self._hidden:
            stand = (way, False, 0, mounted)
            if stand != frame:
                self.frame(stand)
            else:
                self._hidden[key] = self.peeking(card, frame) < PEEK
        return self._hidden[key]

    def body(self, frame):
        """the bare body's silhouette in a frame (with its outline), or None when there is none to ask"""
        try:
            from paperdoll_x5_final import body_of
            return body_of(self.sprites).base(frame)["picture"][..., 3] > 0
        except Exception:
            return None

    def peeking(self, card, frame):
        """how many of the card's pixels the bare body does not cover"""
        body = self.body(frame)
        if body is None:
            return PEEK  # no body to test against: draw it
        return int(((card[..., 3] > 0) & ~body).sum())


# ------------------------------------------------------------------ the bow: the archer's, in the item's colours
# the bow moved from the archer's place, on the screen, each way: going south our hanging fist is two pixels above
# and left of the archer's grip (his arm reaches the wood, ours hangs), so the bow comes up to it
SHIFT = {0: (0, 0), 1: (0, 0), 2: (-2, -2), 3: (0, 0)}
# drawn over the body going east and north (in front of the legs, at the body's right), under it going south and
# west (behind the head and the arm, behind the shoulders), as the archer's
BOW_ON_TOP = {0: True, 1: True, 2: False, 3: False}
FIST = 2.6  # pixels round the middle of the fist (a pixel past the wrist) where the body is drawn over the bow


def shifted(picture, dx, dy):
    """the picture moved by whole pixels, what leaves the frame dropped"""
    out = np.zeros_like(picture)
    h, w = picture.shape[:2]
    out[max(0, dy):h + min(0, dy), max(0, dx):w + min(0, dx)] = picture[max(0, -dy):h - max(0, dy), max(0, -dx):w - max(0, dx)]
    return out


class Bow(Held):
    archetype = "inhand bow"

    def __init__(self, sprites, entry, body_json=None):
        super().__init__(sprites, entry, body_json)
        from paperdoll_x6_mould import archer, item_ramps
        self.archer = archer(sprites)
        ramps = item_ramps(sprites, entry)
        self.ramps = {"wood": ramps["main"], "metal": ramps["accent"], "tips": ramps["accent"]}
        self.on_top = dict(BOW_ON_TOP)

    def draw(self, frame):
        from paperdoll_x6_mould import painted
        way = frame[0]
        parts = self.archer.parts[frame]
        mine = {name: parts[name] for name in ("wood", "metal", "tips")}  # the tips over the wood
        picture = painted(self.archer.bow[frame], mine, self.ramps)
        dx, dy = SHIFT[way]
        picture = shifted(picture, dx, dy)
        if self.on_top[way]:
            # the hand in front of the grip: the frame's own fist (the body drawn under it is this frame's)
            wrist, elbow = self.joints[frame]["r_wrist"], self.joints[frame]["r_elbow"]
            arm = wrist - elbow
            fist = wrist + arm / max(float(np.linalg.norm(arm)), 1e-6)
            body = Ranged.body(self, frame)  # the bare body's silhouette, as the crossbow asks it
            if body is not None:
                ys, xs = np.mgrid[0:64, 0:64]
                near = (xs + 0.5 - fist[0]) ** 2 + (ys + 0.5 - fist[1]) ** 2 <= FIST ** 2
                picture[near & body] = 0
        return picture


def make_ranged(sprites, entry, family, body_json=None):
    if family not in RANGED_POSE:
        return None
    if family == "bow":
        return Bow(sprites, entry, body_json)
    return Ranged(sprites, entry, family, body_json)
