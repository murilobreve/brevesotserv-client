"""Paper doll: takes the doll's sheets that nothing in the pack shows any more out of it.

paperdoll_pack_frames.py puts new pictures into new sheets and leaves the old ones, so that sprite ids never change their
meaning while one works. Run this at the end:

    python3 tools/spriter/paperdoll_prune.py <things dir> <dir with appearances_pb2.py> [--write]

Only sheets named sprites-dolls-* go, and only those of which no outfit, item, effect or missile of the pack uses a sprite.
Without --write it only counts them.
"""

import json
import os
import sys

from pack_outfits import PREFIX


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 2:
        sys.exit(__doc__)
    folder = args[0]
    sys.path.insert(0, args[1])
    import appearances_pb2

    path = os.path.join(folder, "catalog-content.json")
    catalog = json.load(open(path))
    used, things = set(), appearances_pb2.Appearances()
    for entry in catalog:
        if entry["type"] == "appearances":
            things.ParseFromString(open(os.path.join(folder, entry["file"]), "rb").read())
            for kind in (things.object, things.outfit, things.effect, things.missile):
                for thing in kind:
                    for group in thing.frame_group:
                        used.update(group.sprite_info.sprite_id)
    idle = [
        e
        for e in catalog
        if e["type"] == "sprite"
        and e["file"].startswith(PREFIX)
        and used.isdisjoint(range(e["firstspriteid"], e["lastspriteid"] + 1))
    ]
    kept = [e for e in catalog if e not in idle]
    # a new sheet with the same pictures as an old one is the same file: it stays
    files = {e["file"] for e in idle} - {e["file"] for e in kept}
    size = sum(os.path.getsize(os.path.join(folder, name)) for name in files)
    print("sheets nothing uses: %d, %.1f MB" % (len(idle), size / 1e6))
    if "--write" in sys.argv:
        with open(path, "w") as out:
            json.dump(kept, out, indent=2)
        for name in files:
            os.remove(os.path.join(folder, name))


if __name__ == "__main__":
    main()
