"""The moulds: what lies under the drawings in all 36 unique poses (south and north; east and west are their diagonal
mirrors). Every pixel of the body gets a part (shirt, arm, leg, foot, hair, skin), a place along its limb and CipSoft's
own light, in 5 tones. The body is read from the official Citizen (outfit 128), its joints from tibia-body.json.
"""

import functools
import os

import numpy as np

import paperdoll_wardrobe_kit as kit
from paperdoll_wardrobe_kit import spread

HERE = os.path.dirname(os.path.abspath(__file__))
Y, X = np.mgrid[:64, :64]
STANDING = {2: (2, False, 0, False), 0: (0, False, 0, False)}
# MEASURES.md, section 1: the trunk's whole-pixel moves along the diagonal, by way and step; then from standing on foot
# to sitting on a mount (x, y), and the mount's sway in x
STEPS = {2: [0, -1, 0, 1] * 2, 0: [1, 0, -1, 0] * 2}
RIDING = {2: (-6, -17, [-1, 0, 1, 0] * 2), 0: (-10, -8, [1, 2, 1, 0] * 2)}


def shift(pose):
    """how far the head and the trunk have moved from where they stand"""
    way, moving, phase, mounted = pose
    if mounted:
        x, y, sway = RIDING[way]
        return x + (sway[phase] if moving else 0), y
    step = STEPS[way][phase] if moving else 0
    return step, step


def pose_name(pose):
    """the pose's name in boots.txt: S or N, the step's number, M before it when mounted"""
    way, moving, phase, mounted = pose
    return ("M" if mounted else "") + ("S" if way == 2 else "N") + (str(phase) if moving else "")


def slid(a, k, axis=0):
    """np.roll without the wrap: what leaves the picture at one edge never comes in at the other"""
    if not k:
        return a
    out = np.full_like(a, "." if a.dtype.kind == "U" else 0)
    to, source = [slice(None)] * a.ndim, [slice(None)] * a.ndim
    to[axis], source[axis] = (slice(k, None), slice(-k)) if k > 0 else (slice(k), slice(-k, None))
    out[tuple(to)] = a[tuple(source)]
    return out


def beside(mask):
    """how many of a pixel's four neighbours are in the mask"""
    return sum(slid(mask, k, axis).astype(int) for axis in (0, 1) for k in (1, -1))


def patches(mask):
    """the mask's connected pieces, one after the other"""
    left = mask.copy()
    while left.any():
        piece = np.zeros((64, 64), bool)
        piece[tuple(np.argwhere(left)[0])] = True
        piece = flood(piece, left)
        left &= ~piece
        yield piece


def crumbs(mask, least):
    """its connected pieces of fewer pixels than `least`"""
    out = np.zeros((64, 64), bool)
    for piece in patches(mask):
        if piece.sum() < least:
            out |= piece
    return out


def flood(seed, mask):
    """the seed grown inside the mask as far as it goes"""
    while (more := spread(seed) & mask).sum() > seed.sum():
        seed = more
    return seed


def along(joints):
    """for every pixel: distance to the chain of joints and place along it (0..n)"""
    best = np.full((64, 64), 99.0)
    place = np.zeros((64, 64))
    for i, (a, b) in enumerate(zip(joints, joints[1:])):
        d = b - a
        t = np.clip(((X - a[0]) * d[0] + (Y - a[1]) * d[1]) / (d @ d + 1e-6), 0, 1)
        distance = np.hypot(X - a[0] - t * d[0], Y - a[1] - t * d[1])
        nearer = distance < best
        best[nearer] = distance[nearer]
        place[nearer] = i + t[nearer]
    return best, place


def tones(luma, mask, cuts):
    """CipSoft's light inside the mask, as tones 1..5; single pixels that agree with nobody join their neighbours"""
    out = np.where(mask, 1 + np.digitize(luma, cuts), 0)
    for _ in range(3):
        old, out = out, out.copy()
        for y, x in zip(*np.nonzero(mask)):
            near = [
                old[j, i]
                for j, i in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1))
                if 0 <= j < 64 and 0 <= i < 64 and old[j, i]
            ]
            if len(near) >= 2 and min(abs(n - old[y, x]) for n in near) > 0:
                out[y, x] = sorted(near)[len(near) // 2]
    return out


def across(leg):
    """the place across a leg, from its lower left edge (0) to its upper right edge (1), a little smoothed; -1 beside it"""
    place = np.full((64, 64), -1.0)
    for y, x in zip(*np.nonzero(leg)):
        a = b = 0
        while leg[min(y - a - 1, 63), min(x + a + 1, 63)] and y - a > 1 and x + a < 62:
            a += 1
        while leg[min(y + b + 1, 63), max(x - b - 1, 0)] and y + b < 62 and x - b > 1:
            b += 1
        place[y, x] = (b + 0.5) / (a + b + 1)
    smooth = lambda q: sum(
        np.roll(np.roll(q, i, 0), j, 1) * (2 - abs(i)) * (2 - abs(j)) for i in (-1, 0, 1) for j in (-1, 0, 1)
    )
    return np.where(leg, smooth(np.where(leg, place, 0)) / np.maximum(smooth(leg.astype(float)), 1), -1)


@functools.lru_cache(None)
def mould(pose):
    """{name: 64 x 64}. Masks: on, ink (its black lines), skin (hand and face), shirt (with arm), leg, foot, hair.
    Places: arm_u along the arm (0 shoulder, 1 elbow, 2 wrist) and arm_d off its middle; u along the leg (0 hip, 1 knee,
    2 ankle), across it, and side, which leg (0 left, 1 right). Tones 1 to 5: tone, CipSoft's own light, and plate, one
    calm plane along the leg"""
    way, moving, phase, mounted = pose
    picture, mask = kit.official(128, pose)
    luma = picture[..., :3] @ kit.LUMA
    on = picture[..., 3] > 0
    ink = on & ((luma < 24) | ((luma < 60) & spread(~on)))
    part = lambda colour: (mask[..., :3] == colour).all(-1) & (mask[..., 3] > 0) & ~ink
    shirt, leg, foot, hair = map(part, ((255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)))
    hole = ink & (beside(foot) >= 3) & ~spread(~on)  # a black pixel inside a foot belongs to it
    foot, ink, luma = foot | hole, ink & ~hole, np.where(hole, 110, luma)
    skin = on & ~ink & ~shirt & ~leg & ~foot & ~hair

    joint = kit.joints()[pose]
    off = lambda name: np.hypot(X - joint[name][0], Y - joint[name][1])
    hand = skin & (np.minimum(off("l_wrist"), off("r_wrist")) < 4.5) & (off("head") > 5.5)
    chains = [along([joint[f"{side}_{name}"] for name in ("shoulder", "elbow", "wrist")]) for side in "lr"]
    if way == 2:
        near_right = chains[0][0] >= chains[1][0]
        arm_d, arm_u = (np.where(near_right, chains[1][i], chains[0][i]) for i in (0, 1))
    elif mounted:  # riding away the near arm is raised beside the head
        sway = {0: 1, 1: 2, 2: 1, 3: 0}[phase % 4] if moving else 0
        arm_d, arm_u = along(list(np.array([[43, 36], [41.5, 31], [37.5, 27]], float) + [sway, 0]))
        hand = hand | (skin & (arm_d < 3) & (arm_u > 1))
    else:  # from behind only the near arm shows: the one whose hand is seen
        arm_d, arm_u = max(chains, key=lambda chain: (hand & (chain[0] < 3)).sum())

    chains = [along([joint[f"{side}_{name}"] for name in ("hip", "knee", "ankle")]) for side in "lr"]
    side = np.where(chains[0][0] < chains[1][0], 0, 1)
    place = across(leg)
    feet = np.maximum(tones(luma, foot, (60, 108, 146, 178)), 2)
    tone = tones(luma, shirt, (70, 118, 160, 190)) + tones(luma, leg, (72, 130, 172, 206)) + np.where(foot, feet, 0)
    # one light streak along the leg, the far edge dark
    plate = np.where(leg, np.select([place < 0.3, place < 0.58, place < 0.72], [4, 5, 4], 2), tone)
    if (
        mounted
    ):  # the leg is one big form seen from above: lit along its upper edge, dark below (CipSoft's is flat there)
        depth = np.zeros((64, 64), int)
        for y in range(1, 64):
            depth[y] = np.where(leg[y], depth[y - 1] + 1, 0)
        light = np.select([depth <= 1, depth <= 3, depth <= 5, depth <= 7], [4, 5, 4, 3], 2)
        tone = plate = np.where(leg, light - (X > np.nonzero(leg)[1].max() - 1), tone)
    return {
        **dict(on=on, ink=ink, skin=skin, hand=hand, face=skin & ~hand, shirt=shirt, leg=leg, foot=foot, hair=hair),
        **dict(arm=shirt & (arm_d < 2.9) & (arm_u > 0.75), arm_u=arm_u, arm_d=arm_d),
        **dict(u=np.where(side == 0, chains[0][1], chains[1][1]), side=side, across=place, tone=tone, plate=plate),
    }


def underwear(pose):
    """the body's white underwear, which never shows under a piece for the legs"""
    b = kit.body(pose)[..., :3].astype(int)
    return mould(pose)["leg"] & (b.max(-1) - b.min(-1) < 22) & (b @ kit.LUMA > 60)
