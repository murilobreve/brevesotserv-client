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


def standing(thing, durations):
    """gives a look one standing picture per duration, all of them its present one until they are written"""
    group = next(g for g in thing.frame_group if g.fixed_frame_group == 0)
    info = group.sprite_info
    one = len(info.sprite_id) // max(1, len(info.animation.sprite_phase) if info.HasField("animation") else 1)
    ids = list(info.sprite_id)[:one]
    del info.sprite_id[:]
    info.sprite_id.extend(ids * len(durations))
    info.ClearField("animation")
    if len(durations) > 1:
        info.animation.synchronized = False
        info.animation.loop_type = 0  # for ever, as the walking group
        for ms in durations:
            step = info.animation.sprite_phase.add()
            step.duration_min = step.duration_max = int(ms)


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
            if "%d_ms" % look in pack.files:
                standing(outfits[look], pack["%d_ms" % look])
            for ids, at, pose in poses(outfits[look]):
                name = "%d_%d_%d_%d_%d" % (look, pose["direction"], pose["moving"], pose["phase"], pose["mounted"])
                if name not in pack.files:
                    missing += "--some" not in sys.argv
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
