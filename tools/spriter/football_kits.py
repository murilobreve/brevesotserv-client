"""The football event's players: an outfit each, a legend of a team in its shirt, painted whole by an image model.

    python3 tools/spriter/football_kits.py --pb2 <dir> read <folder of sheets>
        <player>.png of each (painted as sheet_prompts/football_kit.txt says) -> paperdoll_atelier/painted/k_<player>.plate.png
    python3 tools/spriter/football_kits.py --pb2 <dir> show <out.png> [<player> ...]
        players in their ways and steps
    python3 tools/spriter/football_kits.py --pb2 <dir> build <server>/data/items/appearances.dat
        the outfits into data/things/custom and the server's appearances

The figure is used as it was painted, head, hair, skin and all: laid over the paper doll's own body it lost its shape (the
owner, 2026-12-23: "os outfits não estão tão bonitos assim"). Its steps are the standing picture cut into pieces that move as
CipSoft's do (paperdoll_atelier/painted.py). Colours, patterns and faces of our own: no crest, no sponsor, nobody's portrait.
The looktypes are also in the server's scripts/minigames/21_football_kits.lua, in the same order: FIRST + team x 3 + legend.
"""

import argparse
import os

import numpy as np
from PIL import Image
from scipy.ndimage import label

import paperdoll_wardrobe_kit as kit
from paperdoll_atelier import painted

FIRST = 4700
TEAMS = "brasil alemanha argentina portugal verdao timao mengao tricolor vascao gremio colorado galo".split()
PLAYERS = [team + str(n) for team in TEAMS for n in (1, 2, 3)] + ["goleiro1", "goleiro2"]


def frame(name, pose):
    """a player in a pose, on foot (nobody rides here: the mounted places take the same picture)"""
    way, moving, phase, _ = pose
    if way in (1, 3):  # east is south and west is north, seen in the diagonal mirror
        picture = painted.figure("k_" + name, (3 - way, moving, phase, False))[0].transpose(1, 0, 2).copy()
    else:
        picture = painted.figure("k_" + name, (way, moving, phase, False))[0].copy()
    # the crumbs that a step leaves in the air
    pieces, count = label(picture[..., 3] > 0, np.ones((3, 3)))
    if count > 1:
        size = np.bincount(pieces.ravel())
        size[0] = 0
        picture[(pieces != size.argmax()) & (size[pieces] < 12)] = 0
    return Image.fromarray(picture)


def read(folder):
    import paperdoll_sheets

    # the heads are his own here, not a hole for the body: only true magenta is one
    for name in PLAYERS:
        path = os.path.join(folder, name + ".png")
        if os.path.exists(path):
            _, match = paperdoll_sheets.read(path, "k_" + name, "plate")
            print(name, " ".join("%.2f" % m for m in match))
        else:
            print(name, "has no sheet")


def show(path, names):
    poses = [(way, False, 0, False) for way in (2, 1, 0, 3)] + [(way, True, p, False) for way in (2, 1) for p in range(8)]
    out = Image.new("RGB", (len(poses) * 64, len(names) * 64), (96, 132, 80))
    for row, name in enumerate(names):
        for column, pose in enumerate(poses):
            picture = frame(name, pose)
            out.paste(picture, (column * 64, row * 64), picture)
    out.save(path)


def build(server_dat, pb2):
    from pack_outfits import register_on_server, replace_outfits

    pack = os.path.join(kit.CLIENT, "data", "things", "custom")
    blank = Image.new("RGBA", (64, 64))
    outfits = [
        {
            "id": FIRST + index,
            "name": "Football " + name,
            "frames": {pose: (frame(name, pose), blank) for pose in kit.POSES},
        }
        for index, name in enumerate(PLAYERS)
    ]
    print("new sprites:", replace_outfits(pack, pb2, outfits))
    register_on_server(server_dat, pb2, pack, [outfit["id"] for outfit in outfits])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pb2", required=True)
    parser.add_argument("command", choices=("read", "show", "build"))
    parser.add_argument("path")
    parser.add_argument("names", nargs="*")
    args = parser.parse_args()
    os.environ["PAPERDOLL_PB2"] = args.pb2
    if args.command == "read":
        read(args.path)
    elif args.command == "show":
        show(args.path, args.names or PLAYERS)
    else:
        build(args.path, args.pb2)


if __name__ == "__main__":
    main()
