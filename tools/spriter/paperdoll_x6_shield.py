# Paper doll x6 "inhand": a shield on the left forearm, on paperdoll_x6_card.
#
# The official shields (the Champion 633, the Royal Costume 1457, the Dragon Knight 1444) are a wall facing
# south whatever the way: the width across the screen, the height along the figure's lean. Going south and west
# the face is to the viewer and the shield is in front of the body (the left arm is the near one); going north
# and east the viewer is behind it: its back shows, and the body is in front of it.
#
#   make_shield(sprites, entry) -> Shield (.frame(f), .on_top, .archetype)
import numpy as np

from paperdoll_x6_card import Held, draw_card, fitted, outlined

ON_TOP = {0: False, 1: False, 2: True, 3: True}
# a shield, each way: an icon pixel to the right moves `across` on the screen and one down moves `down`
# (the height follows the figure's lean; the width is shortened: the shield is turned on the arm, seen at three
# quarters, as in the owner's references); `face`: its face is to the viewer (the others show its back);
# `shift`: its middle from the left forearm's middle
SCALE = 0.72
SHIELD = {
    2: dict(across=(0.64, 0.08), down=(0.20, 0.92), face=True, shift=(0.0, 2.0)),
    3: dict(across=(0.70, 0.0), down=(0.28, 0.88), face=True, shift=(-2.0, 1.0)),
    0: dict(across=(0.62, 0.0), down=(0.28, 0.88), face=False, shift=(-4.0, -1.0)),
    1: dict(across=(0.44, 0.0), down=(0.28, 0.88), face=False, shift=(4.0, 5.0)),
}


class Shield(Held):
    archetype = "inhand shield"

    def __init__(self, sprites, entry, body_json=None):
        super().__init__(sprites, entry, body_json)
        from paperdoll_kit import icon
        self.icon = np.array(icon(sprites, entry["id"]).convert("RGBA"))
        self.on_top = dict(ON_TOP)

    def draw(self, frame):
        shape = SHIELD[frame[0]]
        across = np.array(shape["across"]) * SCALE
        down = np.array(shape["down"]) * SCALE
        h, w = self.icon.shape[:2]
        middle = (self.joint(frame, "l_elbow") + self.joint(frame, "l_wrist")) / 2
        anchor = np.round(middle + np.array(shape["shift"])) + 0.5
        anchor = fitted(anchor, self.icon, (w / 2, h / 2), across, down)
        card = draw_card(self.icon, (w / 2, h / 2), across, down, anchor, mirror=not shape["face"])
        if not shape["face"]:
            card = self.back(card)
        return outlined(card)

    def back(self, card):
        """the shield from behind: its own shape and rim, its inside dark (its own colour, dimmed, with wood)"""
        opaque = card[..., 3] > 0
        if not opaque.any():
            return card
        mean = card[opaque][:, :3].astype(float).mean(0)
        wood = mean * 0.35 + np.array([84.0, 56.0, 34.0]) * 0.65
        pad = np.pad(opaque, 1)
        inner = pad[:-2, 1:-1] & pad[2:, 1:-1] & pad[1:-1, :-2] & pad[1:-1, 2:]
        luma = (card[..., :3].astype(float) @ np.array([0.3, 0.59, 0.11])) / 255.0
        out = card.copy()
        rgb = card[..., :3].astype(float)
        out[..., :3] = np.where(inner[..., None], np.clip(wood * (0.75 + 0.4 * luma[..., None]), 0, 255),
                                np.clip(rgb * 0.75, 0, 255)).astype(np.uint8)
        out[~opaque] = 0
        return out


def make_shield(sprites, entry, body_json=None):
    return Shield(sprites, entry, body_json)
