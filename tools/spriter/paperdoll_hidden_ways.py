"""Paper doll: a held item stays hidden the ways it was hidden.

A weapon or a shield is drawn behind the body the ways its hand is on the
far side (`behind` in modules/game_paperdolls/equipment_layers.lua: north and
west for a weapon, north and east for a shield). Most of them had no picture
at all those ways: the body covers the item. A new set of pictures that draws
one there shows its edges around the body, and a rarity item's shader then
outlines each of those edges in the grade's colour (the owner, 2026-12-21:
"artefatos no paper doll").

This puts back, for every layer and every way it is drawn behind the body,
the sprite ids it had before when all of them were empty and the new ones
are not; on foot and on a mount apart (a rider holds his weapon up, where it
is seen), standing and walking apart. Nothing else is touched: the ways an
item is seen keep the new art.

    python3 tools/spriter/paperdoll_hidden_ways.py <things dir> <things dir before> <dir with appearances_pb2.py> [--write]

<things dir before> is data/things/custom of the commit before the new
pictures (git archive <commit> data/things/custom). Without --write it only
reports. Needs Pillow and protobuf.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tibia_sprites import TibiaSprites  # noqa: E402

LAYERS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "modules", "game_paperdolls", "equipment_layers.lua")


def behind_ways():
    """layer -> the ways it is drawn behind the body"""
    ways = {}
    for line in open(LAYERS, encoding="utf-8", errors="replace"):
        match = re.search(r"look = (\d+),.*?behind = \{([^}]*)\}", line)
        if match:
            ways[int(match.group(1))] = [int(way) for way in re.findall(r"\d+", match.group(2))]
    return ways


def places(info):
    """(way, on a mount) -> the indexes of an outfit's sprite ids drawn so (every phase, addon and layer)"""
    width, height, depth, layers = (max(1, n) for n in (info.pattern_width, info.pattern_height, info.pattern_depth, info.layers))
    phases = max(1, len(info.animation.sprite_phase)) if info.HasField("animation") else 1
    out = {}
    for phase in range(phases):
        for z in range(depth):
            for addon in range(height):
                for way in range(width):
                    for layer in range(layers):
                        index = ((((phase * depth + z) * height + addon) * width + way) * layers) + layer
                        if index < len(info.sprite_id):
                            out.setdefault((way, z), []).append(index)
    return out


def main():
    args = [a for a in sys.argv[1:] if a != "--write"]
    if len(args) != 3:
        sys.exit(__doc__)
    things, before, pb2 = args
    new, old = TibiaSprites(things, pb2), TibiaSprites(before, pb2)
    empty = {}

    def blank(sprites, sprite_id):
        key = (id(sprites), sprite_id)
        if key not in empty:
            image = sprites.sprite(sprite_id)
            empty[key] = image is None or image.getbbox() is None
        return empty[key]

    restored, skipped = {}, 0
    for look, ways in sorted(behind_ways().items()):
        now, was = new.outfits.get(look), old.outfits.get(look)
        if now is None or was is None or len(now.frame_group) != len(was.frame_group):
            continue
        for group_now, group_was in zip(now.frame_group, was.frame_group):
            info_now, info_was = group_now.sprite_info, group_was.sprite_info
            if len(info_now.sprite_id) != len(info_was.sprite_id):
                skipped += 1
                continue
            where = places(info_now)
            for way, mounted in sorted(where):
                indexes = where[(way, mounted)]
                if way not in ways or not all(blank(old, info_was.sprite_id[i]) for i in indexes):
                    continue
                if all(blank(new, info_now.sprite_id[i]) for i in indexes):
                    continue
                for i in indexes:
                    if new.sprite(info_was.sprite_id[i]) is None and not blank(old, info_was.sprite_id[i]):
                        sys.exit("look %d: sprite %d of the old set is not in the new catalog" % (look, info_was.sprite_id[i]))
                    info_now.sprite_id[i] = info_was.sprite_id[i]
                restored.setdefault((way, mounted, group_now.fixed_frame_group), set()).add(look)
    names = {(0, 0): "standing", (0, 1): "walking", (1, 0): "standing on a mount", (1, 1): "walking on a mount"}
    for (way, mounted, moving), looks in sorted(restored.items()):
        print("hidden again facing %s, %s: %d layers" % ("NESW"[way], names[(mounted, 1 if moving else 0)], len(looks)))
    print("groups of another shape left alone:", skipped)
    if "--write" in sys.argv:
        catalog = json.load(open(os.path.join(things, "catalog-content.json")))
        dat = next(entry["file"] for entry in catalog if entry["type"] == "appearances")
        with open(os.path.join(things, dat), "wb") as out:
            out.write(new.appearances.SerializeToString())
        print("written:", dat)


if __name__ == "__main__":
    main()
