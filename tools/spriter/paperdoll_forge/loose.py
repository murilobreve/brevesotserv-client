"""Going west a weapon is drawn under the man. Where his head and body are drawn over it, a guard, a barb or the edge of a
broad blade may come out alone over the crown or under the chin: a crumb. Here such pieces are taken away.

The engine cannot know which helmet will be worn, so it asks all of them: hidden_west.xz holds what every head of the wardrobe,
over a bare and an armoured body, hides in each pose going west. A pixel that stands apart from the weapon's main visible
piece with more heads than it is part of it goes; one that is cut off only by the horns of some hat stays, because with
any other hat it is a part of the blade.

hidden_west.xz is kept and not made anew in every build, so that a changed helmet does not change the weapons unasked. The
command hidden of paperdoll_wardrobe.py writes it from the heads as they are now.
"""

import functools
import lzma
import os

import numpy as np
from scipy import ndimage

import paperdoll_wardrobe_kit as kit

HIDDEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hidden_west.xz")
SUIT = ("plate armor", "plate legs")
EIGHT = np.ones((3, 3), bool)
PART = 9  # so many coloured pixels together are no crumb: the second of twin hooks, a blade behind a horn
STEPS = kit.STANDING + kit.WALKING
POSES = [(3, *step, mounted) for mounted in (False, True) for step in STEPS]


@functools.lru_cache(None)
def hiding():
    """{pose: heads x 64 x 64}, what is hidden behind the man; the file holds one bit a pixel"""
    bits = np.frombuffer(lzma.decompress(open(HIDDEN, "rb").read()), np.uint8)
    return dict(zip(POSES, np.unpackbits(bits.reshape(len(POSES), -1, 64, 8), axis=-1).astype(bool)))


def measure(frames):
    """writes hidden_west.xz: every head and none, over the bare body and over one in plate. frames(look): its pictures"""
    drawn = lambda look: {pose: picture[..., 3] > 0 for pose, picture in frames(look).items() if pose in POSES}
    heads = [drawn(look) for look, (_, slot, _) in sorted(kit.ITEMS.items()) if slot == "head"]
    suit = [drawn(kit.NAMES[name]) for name in SUIT]
    out = []
    for pose in POSES:
        bare = kit.body(pose)[..., 3] > 0
        clad = bare | suit[0][pose] | suit[1][pose]
        out.append(
            [under | head for under in (bare, clad) for head in (np.zeros_like(bare), *(h[pose] for h in heads))]
        )
    packed = lzma.compress(np.packbits(out, axis=-1).tobytes(), preset=9 | lzma.PRESET_EXTREME)
    with open(HIDDEN, "wb") as file:
        file.write(packed)
    return f"{HIDDEN}: {len(heads)} heads, {len(packed)} bytes"


def coloured(picture):
    return (picture[..., 3] > 0) & (picture[..., :3].max(-1) > 24)


def main_piece(on, colours, islands, hidden):
    """on, colours: the weapon and its coloured pixels -> what is seen of its colours, and of that the main piece. A patch
    that hung together with the main piece by its colour and does so no more has come apart, even if the two black rims
    touch; an island must only touch with its rim. A piece of PART pixels or more counts as a part of the weapon wherever
    it stands"""
    seen = on & ~hidden
    tone = colours & seen
    pieces, n = ndimage.label(tone, EIGHT)
    if n < 2:
        return tone, tone
    size = np.bincount(pieces.ravel())[1:]
    main = pieces == 1 + int(np.argmax(size))
    own = set(islands[main].tolist())
    touching = ndimage.label(seen, EIGHT)[0]
    near, out = touching[main][0], main.copy()
    for i in range(1, n + 1):
        piece = pieces == i
        joined = touching[piece][0] == near and not own & set(islands[piece].tolist())
        if size[i - 1] >= PART or joined:
            out |= piece
    return tone, out


def votes(picture, islands, pose):
    """for each pixel: with how many heads it belongs to the main visible piece, and with how many it stands apart"""
    joined, apart = np.zeros((2, 64, 64), int)
    on, colours = picture[..., 3] > 0, coloured(picture)
    by_head = hiding()[pose][:, on]
    for hides, heads in zip(*np.unique(by_head, axis=0, return_counts=True)):  # many heads hide the same of it
        hidden = np.zeros((64, 64), bool)
        hidden[on] = hides
        tone, main = main_piece(on, colours, islands, hidden)
        joined += heads * main
        apart += heads * (tone & ~main)
    return joined, apart


def without(picture, gone):
    """the picture without these pixels, its black rim closed again"""
    keep = coloured(picture) & ~gone
    ink = (picture[..., 3] > 0) & ~coloured(picture) & ~gone & ndimage.binary_dilation(keep, EIGHT)
    out = np.zeros_like(picture)
    out[(kit.spread(keep) & ~keep) | ink] = (0, 0, 0, 255)
    out[keep] = picture[keep]
    return out


def shifted(a, by):
    return np.roll(a, (int(by[1]), int(by[0])), (0, 1))


def whole_walk(frame, hand, whole, mounted):
    """{(moving, phase): picture} of one weapon going west, without crumbs. frame(pose): a picture with them, hand(pose):
    where the fist is, whole: the standing picture with grip and guard, all that the man could hide. A patch of it that
    lies behind a black line, such as a stud, is an island of its own.

    First what is a crumb over the whole walk goes from every step, so that nothing flickers; then what is loose in one
    step only"""
    poses = [pose for pose in POSES if pose[3] == mounted]
    moves = {pose: hand(pose) - hand(poses[0]) for pose in poses}
    frames = {pose: frame(pose) for pose in poses}
    standing = ndimage.label(coloured(whole), EIGHT)[0]
    islands = {pose: shifted(standing, moves[pose]) for pose in poses}
    for _ in range(4):
        joined, apart = np.zeros((2, 64, 64), int)
        for pose, picture in frames.items():
            for total, part in zip((joined, apart), votes(picture, islands[pose], pose)):
                total += shifted(part, -moves[pose])
        gone = {pose: shifted(apart > joined, moves[pose]) for pose in poses}
        if not any((gone[pose] & coloured(picture)).any() for pose, picture in frames.items()):
            break
        frames = {pose: without(picture, gone[pose]) for pose, picture in frames.items()}
    for pose in poses:
        for _ in range(2):
            joined, apart = votes(frames[pose], islands[pose], pose)
            if not ((apart > joined) & coloured(frames[pose])).any():
                break
            frames[pose] = without(frames[pose], apart > joined)
    return frames
