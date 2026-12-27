"""The football event's players: an outfit each, a legend of a team in its shirt, painted whole by an image model.

    python3 tools/spriter/football_kits.py --pb2 <dir> read <folder of sheets>
        <player>.png of each (painted as sheet_prompts/football_kit.txt says) -> paperdoll_atelier/painted/k_<player>.plate.png
    python3 tools/spriter/football_kits.py --pb2 <dir> show <out.png> [<player> ...]
        players in their ways and steps
    python3 tools/spriter/football_kits.py --pb2 <dir> build <server>/data/items/appearances.dat [<player> ...]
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
# who sits at the card tables with a player, and the poker's two dealers (the server's npc/truco_regulars.lua and
# npc/poker_people.lua): the same pipeline, painted as sheet_prompts/card_people.txt says. After the players: 4738 on
FOLK = ["dealer1", "dealer2", "poker1", "poker2", "poker3", "poker4", "poker5", "truco1", "truco2", "truco3"]
FOLK += ["elias"]  # 4748, the scientist of the temple (the server's npc/peter_nash.lua), sheet_prompts/scientist.txt
FOLK += ["mecanico"]  # 4749, the mechanic of the car workshop (the server's npc/biela.lua), sheet_prompts/mechanic.txt
PLAYERS += FOLK


def frame(name, pose):
    """a player in a pose, on foot (nobody rides here: the mounted places take the same picture)"""
    way, moving, phase, _ = pose
    if name in FOLK:
        # they sit or stand and never walk: the painting as it is, with no step cut from it
        sheet = Image.open(os.path.join(painted.FOLDER, "k_%s.plate.png" % name)).convert("RGBA")
        x = 0 if way in (1, 2) else 64
        picture = np.array(sheet.crop((x, 0, x + 64, 64)))
        return Image.fromarray(picture.transpose(1, 0, 2).copy() if way in (1, 3) else picture)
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


def build(server_dat, pb2, names):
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
        if name in names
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
        build(args.path, args.pb2, args.names or PLAYERS)


if __name__ == "__main__":
    main()
