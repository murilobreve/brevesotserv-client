# Paper doll x5 "curatelegs": every legs and feet item given, BY EYE, the mould that reads best for it.
#
# For each of the 134 legs/feet items a candidate sheet was drawn (the icon, the live mould, and 11 to 13 moulds of
# the legs library (paperdoll_v4_retrieval_legs variants) painted in the item's colours, facing S, E, N) and one was
# picked by looking. Where the icon's colours come out wrong on the body (tan/brown boots that vanish against the
# skin, a white-and-gold tabard read as brown, lightning boots read as pure white) the row also sets "colours"
# (outfit palette indices). The fish tails have no mould (left to the live engine).
#
#   paperdoll_x5_curatelegs.json   {item id: {"look", "addons", "region": "legs|feet", "colours"?}}
#                                  the format of paperdoll_molds.json: usable by paperdoll_molds.make_mould
#   make_x5(sprites, entry)        the item's layer from that table, or None (not in the table); in the mounted
#                                  frames it also drops what lies over 2 px off the Citizen's figure (a few donors
#                                  carry a spear tip or a saddle bag into their mounted lower body: Crystal Warlord,
#                                  Doom Knight)
import json
import os

import paperdoll_molds as M

TABLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "paperdoll_x5_curatelegs.json")
_table = {}


def table():
    if not _table:
        _table.update(json.load(open(TABLE)))
    return _table


class Cleaned:
    """a mould layer whose mounted frames keep only what lies on (or 2 px around) the Citizen's figure"""
    REACH = 2

    def __init__(self, sprites, layer):
        self.sprites, self.layer = sprites, layer
        self.on_top, self.archetype = layer.on_top, layer.archetype
        self._frames = {}

    def frame(self, f):
        if f not in self._frames:
            picture = self.layer.frame(f)
            if f[3]:
                import numpy as np
                from outfit_parts import frame_of, grown
                figure = np.array(frame_of(self.sprites, 128, f).convert("RGBA"))[..., 3] > 0
                picture = picture.copy()
                picture[~grown(figure, self.REACH)] = 0
            self._frames[f] = picture
        return self._frames[f]


def make_x5(sprites, entry):
    if str(entry["id"]) not in table():
        return None
    layer = M.make_mould(sprites, entry, table())
    return Cleaned(sprites, layer) if layer is not None else None
