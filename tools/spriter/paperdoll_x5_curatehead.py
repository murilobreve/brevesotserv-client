# Head moulds chosen BY EYE (curatehead, paper doll v5): for every head item of the catalog a candidate sheet of
# the headgear library (tibia-headgear-v4.npz) painted in the item's colours was looked at and the best mould
# picked; paperdoll_x5_curatehead.json is the table (look, addons, region "head", colours where the icon's own
# colour groups painted the mould wrong). Items left out (glasses, monocle, earmuffs, the odd hat, the fruit
# helmet of nature) keep the live engine.
#   table:  paperdoll_molds.make_mould(sprites, entry, table=paperdoll_x5_curatehead.table())
#   engine: make_x5(sprites, entry) -> the moulded layer, or None (not a head item of the table)
import json
import os

TABLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "paperdoll_x5_curatehead.json")
_table = None


def table():
    global _table
    if _table is None:
        _table = json.load(open(TABLE))
    return _table


def make_x5(sprites, entry):
    if entry.get("slot") != "head" or str(entry["id"]) not in table():
        return None
    import paperdoll_molds
    return paperdoll_molds.make_mould(sprites, entry, table())
