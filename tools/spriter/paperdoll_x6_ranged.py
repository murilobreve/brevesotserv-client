# Paper doll x6 "inhand": bows and crossbows, on paperdoll_x6_card.
#
# A CROSSBOW is carried in the right hand as the official Arbalester's (outfit 1449): level, pointing ahead, its
# limbs flat across. Tibia's view looks down on it: going south the stock points down the screen with the limbs
# from side to side; going east it points right with the limbs up and down; going north it points up, past the
# body; going west the body is in front of it.
#
# A BOW is carried by its middle in the left hand, level, pointing ahead, its curve up and outward: going south
# it stands down the screen at the figure's left arm, going west it lies across in front of the hips, going east
# and north the body is in front of it and its ends show past it.
#
# The crossbow is a card with TWO axes in the body's space (the stock and the limbs): one pose seen from four
# sides. The bow has one (tip to tip) and turns its curve to the viewer, as the one-hand weapons their flat (a
# curve drawn through the view's slant is no longer a bow: tried, 2026-12-02); `cross` only says which side of
# the string the curve is on.
#
#   make_ranged(sprites, entry, family) -> Ranged (.frame(f), .on_top, .archetype)
import numpy as np

from paperdoll_x6_card import Held, draw_card, fitted, outlined, project
from paperdoll_x6_weapon import NUDGE, ON_TOP, REACH

# axis: the icon's long line in the body's space (right, forward, up): the stock from butt to limbs, the bow from
# tip to tip; cross: the icon's other line: the limbs, the belly (string -> grip); scale: icon -> screen pixels
RANGED_POSE = {
    "crossbow": dict(axis=(0.15, 1.0, 0.2), cross=(1.0, 0.0, 0.0), scale=0.62, hand="r"),
    "bow": dict(axis=(0.0, 1.0, 0.2), cross=(0.0, 0.0, 1.0), scale=0.62, hand="l", flat=True),
}


# the left fist's place from the hanging arm's, each way (going west up from the knee to the hip)
NUDGE_LEFT = {0: (0.0, -2.0), 1: (0.0, 0.0), 2: (0.0, 0.0), 3: (0.0, -5.0)}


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
    # the icons lie on a diagonal: the stock is the diagonal the shape mirrors about best
    candidates = [np.array([1.0, 1.0]) / np.sqrt(2), np.array([1.0, -1.0]) / np.sqrt(2), major, minor]
    stock = max(candidates, key=lambda a: _symmetry(points, centre, a))
    along = (points - centre) @ stock
    across = (points - centre) @ np.array([-stock[1], stock[0]])
    # the limbs' end is the wide one
    wide_high = np.ptp(across[along > 0]) if (along > 0).any() else 0
    wide_low = np.ptp(across[along < 0]) if (along < 0).any() else 0
    if wide_low > wide_high:
        stock, along = -stock, -along
    # the hand under the stock, a third of the way from the butt
    grip = centre + stock * (along.min() + (along.max() - along.min()) * 0.38)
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
    # the grip: the curve's outside at the middle of the length
    middle = np.abs((points - tips) @ major) < 2.5
    out = (points - tips) @ belly
    grip = tips + belly * max(float(out[middle].max()) - 1.5, 0.0) if middle.any() else centre
    return icon, grip, major, belly


class Ranged(Held):
    def __init__(self, sprites, entry, family, body_json=None):
        super().__init__(sprites, entry, body_json)
        self.family = family
        self.pose = RANGED_POSE[family]
        self.archetype = "inhand " + family
        self.icon, self.grip, self.axis, self.cross = (crossbow_icon if family == "crossbow" else bow_icon)(sprites, entry)
        self.on_top = dict(ON_TOP[self.pose["hand"]])

    def draw(self, frame):
        way = frame[0]
        pose = self.pose
        axis3 = np.array(pose["axis"], float)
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
        arm = wrist - elbow
        fist = wrist + arm / max(float(np.linalg.norm(arm)), 1e-6) * REACH
        fist = fist + np.array((NUDGE if hand == "r" else NUDGE_LEFT)[way])
        anchor = fitted(np.round(fist) + 0.5, self.icon, self.grip, across, along)
        return outlined(draw_card(self.icon, self.grip, across, along, anchor))


def make_ranged(sprites, entry, family, body_json=None):
    if family not in RANGED_POSE:
        return None
    return Ranged(sprites, entry, family, body_json)
