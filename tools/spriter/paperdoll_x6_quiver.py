# Paper doll x6: a QUIVER, worn on the back (the shield's slot holds it when the weapon is a bow or a crossbow),
# on paperdoll_x6_card. The owner, 2026-12-02: "tbm bote o quiver".
#
# The owner again (2026-12-02, after showing the game to friends): "look at the QUIVER too. It is on the right track
# but still not in the correct hand, the correct way" (translated). So it is now the official Armoured Archer's own
# (outfit 1618, its second addon, which draws the bow and the quiver together; paperdoll_x6_mould parts them), in
# all 72 frames, its leather painted in the item's colours and its arrows' feathers kept: strapped high on the back,
# going south only the feathers showing over the left shoulder, going east only the feathers over the far
# shoulder, going north the tube across the small of the back with the feathers out to the left, going west down
# the near side of the back, feathers at the hip. (A card of the icon, the way before, was a tube about 12 pixels
# long with three drawn arrows: the archer's is longer going north and west and its feathers are a bunch.)
#
# Layering as the archer's: the body is in front of it going south and east, it is over the back going north and
# west (`ON_TOP`).
#
#   make_quiver(sprites, entry) -> Quiver (.frame(f), .on_top, .archetype)
from paperdoll_x6_card import Held

# the back faces the viewer going north, the left side going west; the other ways the body is in front of it
ON_TOP = {0: True, 1: False, 2: False, 3: True}


class Quiver(Held):
    archetype = "inhand quiver"

    def __init__(self, sprites, entry, body_json=None):
        super().__init__(sprites, entry, body_json)
        from paperdoll_x6_mould import archer, item_ramps
        self.archer = archer(sprites)
        self.ramp = item_ramps(sprites, entry)["main"]
        self.on_top = dict(ON_TOP)

    def draw(self, frame):
        from paperdoll_x6_mould import painted
        return painted(self.archer.quiver[frame], {"leather": self.archer.parts[frame]["leather"]}, {"leather": self.ramp})


def make_quiver(sprites, entry, body_json=None):
    return Quiver(sprites, entry, body_json)
