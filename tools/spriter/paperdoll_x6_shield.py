# Paper doll x6 "inhand": a shield on the left forearm, on paperdoll_x6_card.
#
# The official shields (the Champion 633, the Royal Costume 1457, the Dragon Knight 1444) are a wall facing
# south whatever the way: the width across the screen, the height along the figure's lean. Going south and west
# the face is to the viewer and the shield is in front of the body (the left arm is the near one); going north
# and east the viewer is behind it: the body is in front of it and only what sticks out past the body shows,
# its back: the shield's own rim around a dark inside (the Champion's dark red, the Nightmare 268's gold rim on
# black), never a face and never a filled hump of another colour.
#
#   make_shield(sprites, entry) -> Shield (.frame(f), .on_top, .archetype)
import numpy as np

from paperdoll_x6_card import Held, draw_card, fitted, opaque_box, outlined

ON_TOP = {0: False, 1: False, 2: True, 3: True}
# a shield, each way: an icon pixel to the right moves `across` on the screen and one down moves `down`
# (the height follows the figure's lean; the width is shortened: the shield is turned on the arm, seen at three
# quarters, as in the owner's references); `face`: its face is to the viewer (the others show its back);
# `shift`: its middle (the strap, the middle of the icon's shape) from the left forearm's middle, a few pixels so
# that the frame's edge does not have to push it (fitted() moves a card that leaves the frame);
# `edge`: where its thickness shows on the screen, beside the face (the owner's references draw that band on the
# side toward the body going south)
SCALE = 0.72
SHIELD = {
    # south: on the near forearm, covering the arm and the flank from the shoulder to the thigh; the forearm hangs
    # at the screen's right, so the shield sits a little inward of it (the frame ends at x=63)
    2: dict(across=(0.72, 0.09), down=(0.20, 0.92), face=True, shift=(-3.0, 0.0), edge=(-1, 0)),
    # west: on the near forearm, in front of the belly; the forearm hangs low, so the middle is a little up
    3: dict(across=(0.70, 0.0), down=(0.28, 0.88), face=True, shift=(-1.0, -2.0), edge=(1, 0)),
    # north and east: the far forearm's joints are a guess inside the body's outline (the Citizen hides that arm),
    # and a shield there would be hidden whole; the official ones stick out past the body, so the middle is moved
    # outward to where 633 and 1457 put theirs (more than the few pixels the near ways need)
    # north: behind the body, its back sticking out at the left, from the waist to the thigh (633, 1457)
    0: dict(across=(0.62, 0.0), down=(0.28, 0.88), face=False, shift=(-7.0, -3.0), edge=None),
    # east: behind the body, its back sticking out above the far shoulder (633); seen edge-wise, so narrow
    1: dict(across=(0.44, 0.0), down=(0.28, 0.88), face=False, shift=(6.0, 3.0), edge=None),
}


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
        shape = SHIELD[frame[0]]
        across = np.array(shape["across"]) * SCALE
        down = np.array(shape["down"]) * SCALE
        middle = (self.joint(frame, "l_elbow") + self.joint(frame, "l_wrist")) / 2
        anchor = np.round(middle + np.array(shape["shift"])) + 0.5
        origin = self.origin
        if not shape["face"]:
            # the back is the shape mirrored: the strap's middle mirrors with it
            origin = (self.icon.shape[1] - origin[0], origin[1])
        anchor = fitted(anchor, self.icon[:, ::-1] if not shape["face"] else self.icon, origin, across, down)
        card = draw_card(self.icon, origin, across, down, anchor, mirror=not shape["face"])
        if shape["face"]:
            card = self.thickness(card, shape["edge"])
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
