"""Paper doll: the whole wardrobe, drawn from its sources.

Every picture of a worn or held item is made from a small drawing: a text file or a grid in a Python file. The worn
things (helmets, armours, legs, boots) are in paperdoll_atelier/, the held ones (weapons, bows, wands, shields, books,
fist weapons, thrown things, quivers) in paperdoll_forge/; each folder has a README.md. This builds them:

    python3 tools/spriter/paperdoll_wardrobe.py [--pb2 <dir>] [--jobs 3] build <out dir> [<what> ...]
        <out dir>/wardrobe.npz, one uint8 64 x 64 x 4 array per picture, named
        <look>_<way>_<moving>_<phase>_<mounted>: what paperdoll_pack_frames.py puts into the client's pack
    python3 tools/spriter/paperdoll_wardrobe.py show <out.png> <what> ... [--with <what> ...] [--together] [--steps]
        a picture to judge a drawing by, on a dressed body beside official outfits (paperdoll_wardrobe_show.py)
    python3 tools/spriter/paperdoll_wardrobe.py lint [<what> ...]
        what breaks a rule of the HOW_TO_DRAW.md files
    python3 tools/spriter/paperdoll_wardrobe.py start <item> --template <name>
        begins the file of a worn item: a template and the colours of the item's own icon
    python3 tools/spriter/paperdoll_wardrobe.py lay <look>
        a shield drawn upright (turned: flat) as the leaning grid it becomes, to go on from by hand

    python3 tools/spriter/paperdoll_wardrobe.py hidden
        after helmets have changed: what heads hide of a weapon going west, measured anew (paperdoll_forge/loose.py)

<what> is a look, the name of an item or a class (worn, weapons, bows, books, fists_thrown_quivers, wands, shields);
without any it is everything. --jobs says how many processes work (3; all of it takes them some three minutes). The body
and the official outfits come from the client's data/things with appearances_pb2.py (see tibia_sprites.py), whose folder
is given by --pb2 or the variable PAPERDOLL_PB2. The same sources give the same pictures, byte for byte.
Needs Pillow, numpy, scipy and protobuf.
"""

import argparse
import multiprocessing
import os
import sys
import zipfile

import numpy as np
from scipy.ndimage import label

import paperdoll_atelier
import paperdoll_forge
import paperdoll_overpainted
import paperdoll_wardrobe_kit as kit
import paperdoll_wardrobe_show as show
from paperdoll_atelier.start import start
from paperdoll_forge import loose

CLASSES = {"worn": paperdoll_atelier, **paperdoll_forge.CLASSES}
CLASS_OF = {look: drawn for drawn in CLASSES.values() for look in drawn.LOOKS}


def wanted(words):
    """the looks meant by classes, looks and names; no word: all of them"""
    out = set() if words else set(CLASS_OF)
    for word in words:
        looks = CLASSES[word].LOOKS if word in CLASSES else [int(word) if word.isdigit() else kit.NAMES.get(word)]
        if not set(looks) <= set(CLASS_OF):
            sys.exit(f"{word}: neither a class, a look nor an item that is drawn here")
        out.update(looks)
    return sorted(out)


def whole(picture, pose):
    """a worn thing without the crumbs of a painting: a few pixels in the air, beside the body and the thing itself"""
    pieces, count = label((picture[..., 3] > 0) | (kit.body(pose)[..., 3] > 0), np.ones((3, 3)))
    if count == 1:
        return picture
    crumb = np.bincount(pieces.ravel()) < 9
    crumb[np.unique(pieces[kit.body(pose)[..., 3] > 0])] = False
    return np.where(crumb[pieces][..., None], 0, picture).astype(np.uint8)


def frames(look):
    """{pose: picture} of a look: its engine's, or the painted ones that take their place"""
    out = CLASS_OF[look].frames(look)
    out = paperdoll_overpainted.frames(look, out) if look in paperdoll_overpainted.LOOKS else out
    return {pose: whole(picture, pose) for pose, picture in out.items()} if look in paperdoll_atelier.LOOKS else out


def draw(look):
    """a look's 72 pictures in the order of kit.POSES, and what is wrong with them"""
    drawn = frames(look)
    pictures = np.stack([drawn[pose] for pose in kit.POSES])
    alpha, wrong = pictures[..., 3], []
    if ((alpha > 0) & (alpha < 255)).any():
        wrong.append("half transparent pixels")
    if alpha[:, 0].any() or alpha[:, :, 0].any():
        wrong.append("touches the top or left edge of the frame")
    if not pictures.any():
        wrong.append("empty")
    return look, pictures, wrong


def build(folder, looks, jobs):
    os.makedirs(folder, exist_ok=True)
    path, bad = os.path.join(folder, "wardrobe.npz"), 0
    with zipfile.ZipFile(path + ".part", "w") as out, multiprocessing.Pool(jobs) as pool:
        for look, pictures, wrong in pool.imap(draw, looks, 4):
            for pose, picture in zip(kit.POSES, pictures):  # an .npz file is a zip of .npy files
                entry = zipfile.ZipInfo(kit.key(look, pose) + ".npy")
                entry.compress_type = zipfile.ZIP_DEFLATED
                with out.open(entry, "w") as file:
                    np.lib.format.write_array(file, picture)
            for why in wrong:
                bad += 1
                print(f"{look} {kit.ITEMS[look][2]}: {why}")
    os.replace(path + ".part", path)
    print(f"{path}: {len(looks)} looks, {len(looks) * len(kit.POSES)} pictures, {bad} with something wrong")


def remarks(look):
    drawn = CLASS_OF[look]
    return look, draw(look)[2] + (drawn.faults(look) if hasattr(drawn, "faults") else [])


def lint(looks, jobs):
    found = 0
    with multiprocessing.Pool(jobs) as pool:
        for look, sentences in pool.imap(remarks, looks, 4):
            found += len(sentences)
            for sentence in sentences:
                print(f"{look} {kit.ITEMS[look][2]}: {sentence}")
    print(f"{len(looks)} looks, {found} remarks")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pb2", help="the folder of appearances_pb2.py")
    parser.add_argument("--jobs", type=int, default=3, help="how many processes build or lint")
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("build")
    command.add_argument("folder")
    command.add_argument("what", nargs="*")
    command = commands.add_parser("show")
    command.add_argument("picture")
    command.add_argument("what", nargs="+")
    command.add_argument("--with", dest="company", nargs="*", default=show.COMPANY, help="what else he wears")
    command.add_argument("--together", action="store_true", help="everything on one figure")
    command.add_argument("--steps", action="store_true", help="all the steps instead")
    commands.add_parser("lint").add_argument("what", nargs="*")
    command = commands.add_parser("start")
    command.add_argument("item")
    command.add_argument("--template", required=True)
    commands.add_parser("hidden")
    commands.add_parser("lay").add_argument("look", type=int)
    args = parser.parse_args()
    if args.pb2:
        os.environ["PAPERDOLL_PB2"] = os.path.abspath(args.pb2)
    if args.command == "build":
        build(args.folder, wanted(args.what), args.jobs)
    elif args.command == "lint":
        lint(wanted(args.what), args.jobs)
    elif args.command == "show":
        company = [look for word in args.company for look in wanted([word])]
        show.save(args.picture, wanted(args.what), company, frames, args.together, args.steps)
    elif args.command == "start":
        print(start(args.item, args.template))
    elif args.command == "hidden":
        print(loose.measure(frames))
    elif args.command == "lay":
        print("\n".join(paperdoll_forge.shields.laid(args.look)))


if __name__ == "__main__":
    main()
