"""Bows and crossbows, by the name of the item."""

import paperdoll_wardrobe_kit as kit
from paperdoll_forge.bows import bow, crossbow
from paperdoll_forge.bows.bow_art import ART

_NAMED = {look: name for look, (_, _, name) in kit.ITEMS.items()}
LOOKS = [look for look, name in _NAMED.items() if name in ART or name in crossbow.CROSSBOWS]


def frames(look):
    name = _NAMED[look]
    return bow.frames(ART[name]) if name in ART else crossbow.frames(name)
