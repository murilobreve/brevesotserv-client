# Paper doll x5 "curatebody": the body slot's moulds picked BY EYE, item by item, from candidate sheets of the
# official torsos / robes (paperdoll_v4_retrieval_body.DONORS, regions body/robe, with and without addons) painted
# in the item's colours (paperdoll_molds.Moulded). The table paperdoll_x5_curatebody.json has the same rows as
# paperdoll_molds.json ({id: {look, addons, region, colours?}}); "colours" is set only where icon_colours gave the
# wrong hue (element accents of the heart/soul sets, rain coats, dragon robe, ...).
#   make_x5(sprites, entry) -> Moulded or None  (only body items listed in the table)
import json
import os

import paperdoll_molds as M

TABLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "paperdoll_x5_curatebody.json")
_table = None


def table():
    global _table
    if _table is None:
        _table = json.load(open(TABLE))
    return _table


def make_x5(sprites, entry):
    if entry.get("slot") != "body" or str(entry["id"]) not in table():
        return None
    return M.make_mould(sprites, entry, table())
