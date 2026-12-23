"""The football event's kits: an outfit each, the paper doll's body (3200) in a team's shirt, shorts, socks and boots.

    python3 tools/spriter/football_kits.py --pb2 <dir> read <folder of sheets>
        <kit>.png of each (painted as sheet_prompts/football_kit.txt says) -> paperdoll_atelier/painted/k_<kit>.plate.png
    python3 tools/spriter/football_kits.py --pb2 <dir> show <out.png>
        every kit in its ways and steps
    python3 tools/spriter/football_kits.py --pb2 <dir> build <server>/data/items/appearances.dat
        the outfits into data/things/custom and the server's appearances

The hair and the skin stay the body's own, colour mask and all, so a player keeps his in every kit. Colours and patterns
only: no crest and no sponsor, which are somebody's. The kits' names and looktypes are also in the server's
scripts/minigames/21_football_kits.lua.
"""

import argparse
import os

import numpy as np
from PIL import Image

import paperdoll_wardrobe_kit as kit
from paperdoll_atelier import painted
from paperdoll_atelier.mould import mould

FIRST = 4700
KITS = (
    "brasil",
    "alemanha",
    "argentina",
    "portugal",
    "verdao",
    "timao",
    "mengao",
    "tricolor",
    "vascao",
    "gremio",
    "colorado",
    "galo",
    "goleiro",
)
# their knees are bare: the legs' layer is the shorts alone
painted.BARE_LEGS = (*painted.BARE_LEGS, *("k_" + name for name in KITS))
SLOTS = ("legs", "feet", "body")  # the later one lies before the others


def piece(name, slot, pose):
    way, *step = pose
    if way in (1, 3):  # east is south and west is north, seen in the diagonal mirror
        return painted.layer(name, slot, (3 - way, *step)).transpose(1, 0, 2).copy()
    return painted.layer(name, slot, pose)


def frame(name, pose):
    """(picture, colour mask) of a kit in a pose"""
    picture = kit._frame("custom", kit.BODY, pose, 0, 0).copy()
    mask = kit._frame("custom", kit.BODY, pose, 0, 1).copy()
    south = (3 - pose[0], *pose[1:]) if pose[0] in (1, 3) else pose
    parts = {key: part.T if pose[0] in (1, 3) else part for key, part in mould(south).items() if getattr(part, "shape", None) == (64, 64)}
    body = picture[..., 3] > 0
    head = parts["hair"] | parts["face"]
    # the far shoulder looks out behind the hair: a light sleeve there reads as a headband, so it stays skin
    ys, xs = np.nonzero(parts["hair"])
    lines = np.mgrid[:64, :64]
    beyond = (lines[0] < ys.mean()) if pose[0] in (1, 3) else (lines[1] < xs.mean())
    beyond = beyond & kit.spread(parts["hair"], 4)
    for slot in SLOTS:
        cloth = piece("k_" + name, slot, pose)
        on = cloth[..., 3] > 0
        light = on & (cloth[..., :3] @ kit.LUMA >= 60)
        # off the body: no ink that borders no cloth, no far sleeve round the head like a hood
        on &= body | kit.spread(light, 1)
        on &= body | ~kit.spread(head, 4) | kit.spread(body & ~kit.spread(head, 4), 1)
        on &= ~(parts["hair"] | beyond)
        picture[on], mask[on] = cloth[on], 0
    # a black line round what stands free of the body now
    full = picture[..., 3] > 0
    edge = kit.spread(full & ~body, 1) & ~full
    picture[edge] = (9, 7, 7, 255)
    return Image.fromarray(picture), Image.fromarray(mask)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pb2", required=True)
    parser.add_argument("command", choices=("read", "show", "build"))
    parser.add_argument("path")
    args = parser.parse_args()
    os.environ["PAPERDOLL_PB2"] = args.pb2
    if args.command == "read":
        import paperdoll_sheets

        for name in KITS:
            print(paperdoll_sheets.read(os.path.join(args.path, name + ".png"), "k_" + name, "plate"))
        return
    if args.command == "show":
        poses = [(way, False, 0, False) for way in (2, 1, 0, 3)] + [(2, True, p, False) for p in range(0, 8, 2)] + [(1, True, p, False) for p in range(0, 8, 2)]
        out = Image.new("RGB", (len(poses) * 64, len(KITS) * 64), (96, 132, 80))
        for row, name in enumerate(KITS):
            for column, pose in enumerate(poses):
                picture, mask = (np.asarray(p).astype(float) for p in frame(name, pose))
                for key, colour in (((255, 255, 0), (110, 70, 40)), ((255, 0, 0), (222, 170, 130)), ((0, 255, 0), (222, 170, 130)), ((0, 0, 255), (222, 170, 130))):
                    part = (mask[..., :3] == key).all(-1) & (mask[..., 3] > 0)
                    picture[part, :3] *= np.array(colour) / 255
                picture = Image.fromarray(picture.clip(0, 255).astype(np.uint8))
                out.paste(picture, (column * 64, row * 64), picture)
        out.save(args.path)
        return
    from pack_outfits import register_on_server, replace_outfits

    pack = os.path.join(kit.CLIENT, "data", "things", "custom")
    outfits = [
        {"id": FIRST + index, "name": "Football kit " + name, "frames": {pose: frame(name, pose) for pose in kit.POSES}}
        for index, name in enumerate(KITS)
    ]
    print("new sprites:", replace_outfits(pack, args.pb2, outfits))
    register_on_server(args.path, args.pb2, pack, [outfit["id"] for outfit in outfits])


if __name__ == "__main__":
    main()
