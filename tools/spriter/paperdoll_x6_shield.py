# Paper doll x6 "inhand": a shield on the left forearm, on paperdoll_x6_card.
#
# The owner (2026-12-02), of the adamant shield going south when it was drawn upright on the screen: "Tem certeza
# que o ângulo desse escudo está correto? Ele está a 90 graus da minha visão, mas o boneco está na DIAGONAL. Não
# deveria estar rente ao boneco?" And after: "mas eu achei boa a sprite!, só a perspectiva". So the look stays (the
# icon's own pixels by vote, its size against the figure, a one pixel darker band for its thickness, the back()
# look) and only the geometry is the body's: the shield is a flat plate in the body's space (right, forward, up),
# projected by project() each way like everything else held, never a card facing the camera.
#
# The plate: its height is the body's up (drawn up and left, along the figure's diagonal, so it lies flush with
# the body, as a wall of a Tibia house); its width is a level direction of the body's space; its face looks out
# of the left arm and a little ahead (TURN, 75 degrees from ahead toward the left). That one answer gives the
# four ways the official shields have (the Champion 633, the Royal Costume 1457, the Dragon Knight 1444):
#   south  the face to the viewer at three quarters, narrow and tall on the left flank, leaning with the body
#          (633's tall red one, 1444's upright oval at the right); turned a little ahead of plain sideways so
#          that the face keeps more of the sprite (90 degrees, the strict "out of the arm", reads narrower)
#   west   the face to the viewer, lying flat and wide in front of the belly (1457's and 1444's slab at the bottom)
#   north  its back, sticking out at the left of the body from the waist down (633, 1457)
#   east   its back, sticking out above the far shoulder (633)
# Going north and east the viewer is behind it: the body is drawn over it and what sticks out shows its back, the
# shield's own rim around a dark inside (the Champion's dark red, the Nightmare 268's gold rim on black), never a
# face. The same plate has the same outline from either side, so the back is the face's map recoloured.
# Going west the plate is seen at a low angle (its width along the body's lean is short): readable, but thinner
# than going south; 45 degrees would make it a line there, which is why the face is not turned further ahead.
#
#   make_shield(sprites, entry) -> Shield (.frame(f), .on_top, .archetype)
import numpy as np

from paperdoll_x6_card import Held, draw_card, fitted, opaque_box, outlined, project

ON_TOP = {0: False, 1: False, 2: True, 3: True}
# the shield is a flat plate in the body's space, strapped to the left forearm, projected by project() each way.
# TURN: how far its face is turned from ahead toward the body's left (degrees); TILT: its top leaned back toward
# the body per unit of height (0: upright in the world, as the donors; leaning it back only made it stand taller
# on the screen, past the head); SIZE: body units (screen pixels of the ground) per icon pixel: a little less area
# than the upright card had (the owner liked its size), as the plate now stands taller on the screen
TURN = 75.0
TILT = 0.0
SIZE = 0.62
# its middle (the strap) from the left forearm's middle, in the body's space (right, forward, up): a little out
# and ahead of the arm, so that it lies on the arm and the flank
OFFSET = (-1.0, 1.0, 0.0)
# a few pixels per way: south and west so that the frame's edge does not have to push it (fitted() moves a card
# that leaves it); north and east because the far forearm's joints are a guess inside the body's outline (the
# Citizen hides that arm, its wrist going east is up at the head), so the middle goes where 633 and 1457 put the
# part that sticks out: left of the body from the waist down going north, over the far shoulder going east
NUDGE = {0: (-5.0, -3.0), 1: (3.0, 5.0), 2: (-1.0, -1.0), 3: (5.0, 0.0)}

# STYLE "plate" (above, one plate seen from four sides) or "wall": the same flush lean, but a shape per way as the
# official outfits draw theirs (the per-way choice of shape the shields are allowed): every way a wall of Tibia
# facing south, its width along the screen's x at the width the upright card had (the owner liked that face),
# its height along the body's up (project(up), leaning 45 degrees with the figure). The face going south and
# west, the back going north and east. The owner picks one; until then "plate".
STYLE = "wall"
WALL_WIDTH = 0.52    # screen pixels per icon pixel across (the upright card's 0.72 x 0.72)
WALL_HEIGHT = 0.70   # body units of height per icon pixel (drawn 0.62 up and 0.62 left per unit)
# per way: the face shows, the side where its thickness band goes (toward the body, as the upright card had it),
# and the few pixels from the forearm's middle (north and east: see NUDGE)
WALL = {
    2: dict(face=True, edge=(-1, 0), nudge=(-3.0, 0.0), width=0.36),
    3: dict(face=True, edge=(1, 0), nudge=(3.0, 0.0)),
    0: dict(face=False, edge=None, nudge=(-5.0, -3.0)),
    1: dict(face=False, edge=None, nudge=(3.0, 5.0)),
}


def wall_axes(way):
    """the wall's two axes on the screen: an icon pixel right, an icon pixel down"""
    width = WALL[way].get("width", WALL_WIDTH)
    return np.array([width, 0.0]), -project((0.0, 0.0, 1.0), way) * WALL_HEIGHT


def axes(way, turn=None, tilt=None, size=None):
    """the plate's two axes on the screen (an icon pixel right, an icon pixel down) and its face's normal on the
    ground of the screen"""
    t = np.radians(TURN if turn is None else turn)
    k = TILT if tilt is None else tilt
    s = SIZE if size is None else size
    # the face looks ahead turned toward the left: normal = cos forward + sin left; the icon's right (as one
    # facing the shield sees it) is then cos left - sin forward
    width = (-np.cos(t), -np.sin(t), 0.0)
    height = (0.0, -k, 1.0)
    normal = (-np.sin(t), np.cos(t), 0.0)
    across = project(width, way) * s
    down = -project(height, way) * s
    return across, down, project(normal, way)


class Shield(Held):
    archetype = "inhand shield"

    def __init__(self, sprites, entry, body_json=None):
        super().__init__(sprites, entry, body_json)
        from paperdoll_kit import icon
        self.icon = np.array(icon(sprites, entry["id"]).convert("RGBA"))
        self.on_top = dict(ON_TOP)
        # the strap is at the middle of the shield's shape, not of the 32x32 icon (a small shield sits off-centre)
        x0, y0, x1, y1 = opaque_box(self.icon)
        self.origin = ((x0 + x1) / 2, (y0 + y1) / 2)

    def draw(self, frame):
        way = frame[0]
        middle = (self.joint(frame, "l_elbow") + self.joint(frame, "l_wrist")) / 2
        if STYLE == "wall":
            shape = WALL[way]
            across, down = wall_axes(way)
            anchor = np.round(middle + project(OFFSET, way) + np.array(shape["nudge"])) + 0.5
            anchor = fitted(anchor, self.icon, self.origin, across, down)
            card = draw_card(self.icon, self.origin, across, down, anchor)
            card = self.thickness(card, shape["edge"]) if shape["face"] else self.back(card)
            return outlined(card)
        across, down, normal = axes(way)
        # the viewer is at the south-east: the face shows when its normal looks that way
        face = normal[0] + normal[1] > 0
        anchor = np.round(middle + project(OFFSET, way) + np.array(NUDGE[way])) + 0.5
        # a flat plate has the same outline from both sides: the back is the same map, recoloured
        anchor = fitted(anchor, self.icon, self.origin, across, down)
        card = draw_card(self.icon, self.origin, across, down, anchor)
        if face:
            # its thickness shows behind the face, on the side away from the viewer
            back = -normal
            step = (int(np.sign(back[0])), 0) if abs(back[0]) >= abs(back[1]) else (0, int(np.sign(back[1])))
            card = self.thickness(card, step)
        else:
            card = self.back(card)
        return outlined(card)

    @staticmethod
    def thickness(card, edge):
        """the shield turned at three quarters shows its side: a one pixel band beside the face, in the face's
        own edge colour darkened"""
        if edge is None:
            return card
        dx, dy = edge
        opaque = card[..., 3] > 0
        shifted = np.zeros_like(card)
        h, w = opaque.shape
        ys, xs = np.nonzero(opaque)
        ty, tx = ys + dy, xs + dx
        ok = (ty >= 0) & (ty < h) & (tx >= 0) & (tx < w)
        shifted[ty[ok], tx[ok]] = card[ys[ok], xs[ok]]
        band = (shifted[..., 3] > 0) & ~opaque
        out = card.copy()
        out[band, :3] = np.clip(shifted[band, :3].astype(float) * 0.6, 0, 255).astype(np.uint8)
        out[band, 3] = 255
        return out

    @staticmethod
    def back(card):
        """the shield from behind: its own rim (the edge pixels keep the face's edge colours) around a dark
        inside, the shield's own colour much darkened, with a lighter ring just inside the rim (the rim's depth)"""
        opaque = card[..., 3] > 0
        if not opaque.any():
            return card

        def inner(mask):
            pad = np.pad(mask, 1)
            return mask & pad[:-2, 1:-1] & pad[2:, 1:-1] & pad[1:-1, :-2] & pad[1:-1, 2:]

        core = inner(opaque)
        rim = opaque & ~core
        deep = inner(core)
        rgb = card[..., :3].astype(float)
        mean = rgb[opaque].mean(0)
        dark = mean * 0.32
        out = card.copy()
        out[rim, :3] = np.clip(rgb[rim] * 0.9, 0, 255).astype(np.uint8)
        out[core & ~deep, :3] = np.clip(dark * 1.45, 0, 255).astype(np.uint8)
        out[deep, :3] = np.clip(dark, 0, 255).astype(np.uint8)
        out[~opaque] = 0
        return out


def make_shield(sprites, entry, body_json=None):
    return Shield(sprites, entry, body_json)
