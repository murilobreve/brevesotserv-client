# Paper doll x6 "inhand": weapons, shields and crossbows HELD, each drawn from ONE pose in the body's space
# (paperdoll_x6_card: why, and Tibia's view). The owner (2026-12-02): "usando essa perspectiva, na frente, com os
# bonecos andando com a arminha ... tinha que ser coerente com a perspectiva. Esse é o principal aspecto."
#
#   make_x6(sprites, entry) -> a layer (.frame(f) -> 64x64x4 uint8, .on_top {way: bool}, .archetype) or None
#   family_of(entry)        -> "shield", "quiver", "bow", "crossbow", a one-hand family (paperdoll_x6_weapon.WEAPON_POSE),
#                              "fist" (the Monk's weapons: paperdoll_x6_fist) or None


def family_of(entry):
    """only what a hand holds (the v4 families name every other item a "sword")"""
    if entry.get("slot") not in ("weapon", "shield"):
        return None
    if entry.get("slot") == "shield" and "quiver" in entry.get("name", ""):
        return "quiver"
    if entry.get("weapon") == "fist" or entry.get("held"):
        return "fist"  # on the fists, a staff, a nunchaku, a book, a thing thrown: paperdoll_x6_fist.fist_family
    from paperdoll_v4_retrieval_carried import family_of as v4_family
    return v4_family(entry)


def make_x6(sprites, entry, body_json=None):
    family = family_of(entry)
    if family is None:
        return None
    if family == "fist":
        from paperdoll_x6_fist import make_fist
        return make_fist(sprites, entry, body_json)
    if family == "quiver":
        from paperdoll_x6_quiver import make_quiver
        return make_quiver(sprites, entry, body_json)
    if family == "shield":
        from paperdoll_x6_shield import make_shield
        return make_shield(sprites, entry, body_json)
    if family in ("bow", "crossbow"):
        try:
            from paperdoll_x6_ranged import make_ranged
        except ImportError:
            return None
        return make_ranged(sprites, entry, family, body_json)
    from paperdoll_x6_weapon import make_weapon
    return make_weapon(sprites, entry, family, body_json)
