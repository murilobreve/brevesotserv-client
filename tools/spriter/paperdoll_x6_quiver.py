# Paper doll x6: a QUIVER, worn on the back (the shield's slot holds it when the weapon is a bow or a crossbow),
# on paperdoll_x6_card. The owner, 2026-12-02: "tbm bote o quiver".
#
# As the official Armoured Archer's (outfit 1618): strapped behind the left shoulder, its mouth out to the left,
# back and a little up, the arrows' feathers out of it. ONE pose seen from four sides: going south it stands up
# and right past the left shoulder, the body in front of it; going east it shows up and left past the far
# shoulder; going north it lies across the back, pointing left; going west it hangs down the near side.
#
# The icon is the tube with its strap and no arrows: the strap (thin lines, noise at this size) is taken off and
# three arrows are put in its mouth.
#
#   make_quiver(sprites, entry) -> Quiver (.frame(f), .on_top, .archetype)
import numpy as np

from paperdoll_x6_card import Held, draw_card, fitted, outlined, project

AXIS = (-0.7, -0.6, 0.3)  # from the quiver's foot to its mouth, in the body's space (right, forward, up)
SCALE = 0.5  # the official one is about 12 pixels long and 4 thick
HOLD = 0.3  # the point of the tube at the shoulder, from its foot (0) to its mouth (1)
# its place from the left shoulder, on the screen, each way (the strap crosses the back: a little inward)
SHIFT = {0: (0.0, 1.0), 1: (3.0, 0.0), 2: (1.0, -1.0), 3: (2.0, 2.0)}
# the back faces the viewer going north, the left side going west; the other ways the body is in front of it
ON_TOP = {0: True, 1: False, 2: False, 3: True}
SHAFT, FEATHER, FEATHER_DARK = (112, 78, 44), (226, 222, 208), (150, 146, 136)
ARROWS = 6  # icon pixels the arrows stand out of the mouth


def tube_of(icon):
    """the icon without its strap (what a 3x3 opening keeps, its biggest piece), the foot and the mouth of the
    tube and its half width, in icon pixels"""
    from scipy import ndimage
    solid = ndimage.binary_opening(icon[..., 3] > 0, structure=np.ones((3, 3)))
    pieces, count = ndimage.label(solid)
    if count == 0:
        solid = icon[..., 3] > 0
    else:
        sizes = ndimage.sum(solid, pieces, range(1, count + 1))
        solid = ndimage.binary_dilation(pieces == 1 + int(np.argmax(sizes)), structure=np.ones((3, 3))) & (icon[..., 3] > 0)
        solid = ndimage.binary_opening(solid, structure=np.ones((2, 2))) | (pieces == 1 + int(np.argmax(sizes)))
    ys, xs = np.nonzero(solid)
    points = np.stack([xs + 0.5, ys + 0.5], 1)
    centre = points.mean(0)
    values, vectors = np.linalg.eigh(np.cov((points - centre).T))
    axis = vectors[:, 1]
    if axis[1] > 0:  # the mouth is the upper end on every quiver's icon
        axis = -axis
    along = (points - centre) @ axis
    off = np.abs((points - centre) @ np.array([-axis[1], axis[0]]))
    tube = icon.copy()
    tube[~solid] = 0
    return tube, centre + axis * along.min(), centre + axis * along.max(), axis, float(np.percentile(off, 90))


def with_arrows(tube, mouth, axis, half):
    """three arrows in the mouth: a shaft and its feathers, fanned a little"""
    out = tube.copy()
    normal = np.array([-axis[1], axis[0]])
    size = out.shape[0]
    for k, (side, lean) in enumerate(((-0.55, -0.18), (0.0, 0.0), (0.55, 0.18))):
        start = mouth - axis * 1.5 + normal * side * half
        way = axis + normal * lean
        way = way / np.linalg.norm(way)
        length = ARROWS + (1.5 if k == 1 else 0.0)
        for step in np.arange(0.0, length, 0.5):
            x, y = (start + way * step).astype(int)
            if not (0 <= x < size and 0 <= y < size):
                continue
            if out[y, x, 3] > 0 and step < 1.5:
                continue  # inside the tube
            out[y, x] = (*(SHAFT if step < length - 3.0 else (FEATHER if k != 1 else FEATHER_DARK)), 255)
        # the feather a pixel wide beside the shaft's end
        for step in np.arange(length - 3.0, length - 0.5, 0.5):
            for side2 in (-1.0, 1.0):
                x, y = (start + way * step + normal * side2).astype(int)
                if 0 <= x < size and 0 <= y < size and out[y, x, 3] == 0:
                    out[y, x] = (*(FEATHER if k != 1 else FEATHER_DARK), 255)
    return out


class Quiver(Held):
    archetype = "inhand quiver"

    def __init__(self, sprites, entry, body_json=None):
        super().__init__(sprites, entry, body_json)
        from paperdoll_kit import icon as icon_of
        icon = np.array(icon_of(sprites, entry["id"]).convert("RGBA"))
        tube, foot, mouth, self.axis, half = tube_of(icon)
        self.icon = with_arrows(tube, mouth, self.axis, half)
        self.hold = foot + (mouth - foot) * HOLD
        self.on_top = dict(ON_TOP)

    def draw(self, frame):
        way = frame[0]
        axis3 = np.array(AXIS, float)
        on_screen = project(axis3 / np.linalg.norm(axis3), way)
        length = float(np.linalg.norm(on_screen))
        direction = on_screen / max(length, 1e-6)
        # along the tube the view shortens it (not under two thirds: it is a tube, not a disc); across, its width
        u = direction * SCALE * max(length, 0.66)
        v = np.array([-direction[1], direction[0]]) * SCALE
        a = self.axis
        n = np.array([-a[1], a[0]])
        across = u * a[0] + v * n[0]
        along = u * a[1] + v * n[1]
        anchor = np.round(self.joint(frame, "l_shoulder") + np.array(SHIFT[way])) + 0.5
        anchor = fitted(anchor, self.icon, self.hold, across, along)
        return outlined(draw_card(self.icon, self.hold, across, along, anchor))


def make_quiver(sprites, entry, body_json=None):
    return Quiver(sprites, entry, body_json)
