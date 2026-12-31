"""Paper doll: pictures made outside the pack, put into it.

The engines that draw the worn and held pieces (paperdoll_atelier/, paperdoll_forge/)
save .npz files: one uint8 64x64x4 array per picture, named
<look>_<way>_<moving>_<phase>_<mounted>, for all 72 poses of a look. This writes them
in the first addon's place of those looks (where the client draws a paper doll
from), in new sheets after the pack's last one; every other look stays.

    python3 tools/spriter/paperdoll_pack_frames.py <things dir> <dir with appearances_pb2.py> <file.npz ...> [--write]

Without --write it only checks: poses missing, looks the pack lacks, half
transparent pixels, pictures that touch the frame's edge. Needs Pillow, numpy
and protobuf.
"""
import sys

import numpy as np
from PIL import Image

from paperdoll_held_east import Writer
from paperdoll_item_colours import poses


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) < 3:
        sys.exit(__doc__)
    things, pb2, files = args[0], args[1], args[2:]
    writer = Writer(things, pb2, keep_sheets=True)
    outfits = {o.id: o for o in writer.things.outfit}
    looks, missing, unknown, soft, edge = 0, 0, [], 0, []
    for path in files:
        pack = np.load(path)
        for look in sorted({int(name.split("_")[0]) for name in pack.files}):
            if look not in outfits:
                unknown.append(look)
                continue
            looks += 1
            for ids, at, pose in poses(outfits[look]):
                name = "%d_%d_%d_%d_%d" % (look, pose["direction"], pose["moving"], pose["phase"], pose["mounted"])
                if name not in pack.files:
                    missing += 1
                    continue
                picture = pack[name]
                alpha = picture[..., 3]
                soft += int(((alpha > 0) & (alpha < 255)).any())
                if alpha[0].any() or alpha[:, 0].any():
                    edge.append(look)
                if "--write" in sys.argv:
                    ids[at] = writer.sprite_id(Image.fromarray(picture))
    print("looks: %d | poses missing: %d | not in the pack: %s | half transparent: %d | touching the top or left edge: %s" % (
        looks, missing, unknown or "none", soft, sorted(set(edge)) or "none"))
    if missing or unknown or soft:
        sys.exit("nothing written")
    if "--write" in sys.argv:
        writer.finish()
        print("new sprites:", writer.close())


if __name__ == "__main__":
    main()
