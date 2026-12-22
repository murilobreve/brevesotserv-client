"""The held things of the paper doll. Every class is a folder with the same front door: LOOKS, the looks it draws, and
frames(look), a look's pictures in all poses; weapons and shields also have faults(look), what is wrong with a drawing.
"""

from paperdoll_forge import bows, books, fists_thrown_quivers, shields, wands, weapons

CLASSES = {
    "weapons": weapons,
    "bows": bows,
    "books": books,
    "fists_thrown_quivers": fists_thrown_quivers,
    "wands": wands,
    "shields": shields,
}
