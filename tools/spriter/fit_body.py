# Teaches body_puppet.py the Tibia body: places its joints, in every frame,
# where the official Citizen's pictures have them, and fits its sizes, so that
# the puppet covers the same pixels with the same parts (his mask says which
# pixel is head, shirt, trousers or shoes; his face and hands are the skin the
# mask leaves). The walk, the bob, the swing of the arms and how a rider sits
# are read from the official frames; nothing is drawn by hand.
#   python fit_body.py <things dir> <pb2 dir> <out.json> [look]
# The result (tibia-body.json): the sizes, the joints of the 72 frames (4 ways
# x standing and 8 walking phases x on foot and mounted) and how well each
# frame fits (the share of the figure's pixels that get the right part).
import json
import math
import sys
import time

import numpy as np
from scipy import ndimage

from body_puppet import JOINTS, NEAR, RADII, render
from outfit_parts import FRAMES, frame_of, mask_labels
from tibia_sprites import TibiaSprites

SKIN_MIN = 96
PERP = np.array([1.0, -1.0]) / math.sqrt(2)  # across the figure, toward its left when it faces south or east
AXIS = np.array([-1.0, -1.0]) / math.sqrt(2)  # from the feet toward the head


def target(sprites, look, frame):
    """the pixels of one official frame as parts: 0 nothing, 1 head (hair and face), 2 shirt, 3 trousers, 4 shoes, 5 hands"""
    picture = np.array(frame_of(sprites, look, frame)).astype(np.int32)
    labels = mask_labels(frame_of(sprites, look, frame, layer=1)).astype(np.int32)
    alpha = picture[..., 3] > 0
    rgb = picture[..., :3]
    luma = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    edge = alpha & ~ndimage.binary_erosion(alpha)
    inside = alpha & ~(edge & (luma < 60))  # the drawing without its black outline
    out = np.where(inside, labels, 0)
    rest = inside & (labels == 0)
    skin = rest & (rgb[..., 0] > SKIN_MIN) & (rgb[..., 0] > rgb[..., 1] + 12) & (rgb[..., 1] > rgb[..., 2])
    parts, count = ndimage.label(skin)
    head = ndimage.binary_dilation(labels == 1, iterations=1)
    for index in range(1, count + 1):
        region = parts == index
        out[region] = 1 if (region & head).any() else 5
    left = inside & (out == 0)
    if left.any() and (out > 0).any():
        _, (iy, ix) = ndimage.distance_transform_edt(out == 0, return_indices=True)
        out[left] = out[iy[left], ix[left]]
    return out


def blobs(mask):
    """centres of a region's pieces, largest first"""
    parts, count = ndimage.label(mask)
    found = []
    for index in range(1, count + 1):
        ys, xs = np.nonzero(parts == index)
        found.append((len(xs), np.array([xs.mean() + 0.5, ys.mean() + 0.5])))
    return [c for _, c in sorted(found, key=lambda f: -f[0])]


def two_sides(mask, side_axis):
    """a region split in two along an axis: (the + side's centre, the - side's centre)"""
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return None, None
    points = np.stack([xs + 0.5, ys + 0.5], axis=1)
    along = points @ side_axis
    cut = np.median(along)
    plus, minus = points[along >= cut], points[along < cut]
    if len(minus) == 0:
        minus = plus
    return plus.mean(axis=0), minus.mean(axis=0)


def first_guess(wanted, way):
    """joints from the parts' places: the head's middle, the feet, the hands, the body's axis between"""
    left_sign = 1.0 if way in (1, 2) else -1.0
    side = PERP * left_sign  # toward the figure's left
    head = blobs(wanted == 1)[0]
    feet_plus, feet_minus = two_sides(wanted == 4, side)
    if feet_plus is None:
        ys, xs = np.nonzero(wanted > 0)
        feet_plus = feet_minus = np.array([xs.max(), ys.max()], float)
    feet = (feet_plus + feet_minus) / 2
    axis = head - feet
    height = np.linalg.norm(axis)
    up = axis / max(height, 1e-6)
    across = np.array([-up[1], up[0]])
    if across @ side < 0:
        across = -across  # toward the left
    neck = head - up * height * 0.22
    pelvis = feet + up * height * 0.38
    hands = blobs(wanted == 5)
    shoulder_l, shoulder_r = neck + across * 4 - up * 1.5, neck - across * 4 - up * 1.5
    if len(hands) >= 2:
        a, b = hands[0], hands[1]
        wrist_l, wrist_r = (a, b) if (a - b) @ across > 0 else (b, a)
    else:
        wrist_l, wrist_r = shoulder_l - up * 8 + across * 1, shoulder_r - up * 8 - across * 1
    hip_l, hip_r = pelvis + across * 2, pelvis - across * 2
    ankle_l, ankle_r = feet_plus + up * 1.2, feet_minus + up * 1.2
    j = {
        "head": head, "neck": neck, "pelvis": pelvis,
        "l_shoulder": shoulder_l, "r_shoulder": shoulder_r,
        "l_elbow": (shoulder_l + wrist_l) / 2 + across * 1, "r_elbow": (shoulder_r + wrist_r) / 2 - across * 1,
        "l_wrist": wrist_l, "r_wrist": wrist_r, "l_hip": hip_l, "r_hip": hip_r,
        "l_knee": (hip_l + ankle_l) / 2, "r_knee": (hip_r + ankle_r) / 2,
        "l_ankle": ankle_l, "r_ankle": ankle_r,
        "l_toe": feet_plus - up * 1.0 + np.array([0.8, 0.8]), "r_toe": feet_minus - up * 1.0 + np.array([0.8, 0.8]),
    }
    return {name: np.array(j[name], float) for name in JOINTS}


def pack(joints):
    return np.concatenate([joints[name] for name in JOINTS])


def unpack(vector):
    return {name: vector[2 * i:2 * i + 2] for i, name in enumerate(JOINTS)}


BONES = [("neck", "head"), ("neck", "pelvis"), ("l_shoulder", "l_elbow"), ("r_shoulder", "r_elbow"), ("l_elbow", "l_wrist"),
         ("r_elbow", "r_wrist"), ("l_hip", "l_knee"), ("r_hip", "r_knee"), ("l_knee", "l_ankle"), ("r_knee", "r_ankle"),
         ("l_ankle", "l_toe"), ("r_ankle", "r_toe"), ("neck", "l_shoulder"), ("neck", "r_shoulder"), ("pelvis", "l_hip"), ("pelvis", "r_hip")]


def lengths(joints):
    return np.array([np.linalg.norm(joints[a] - joints[b]) for a, b in BONES])


def window_of(wanted, margin=6):
    ys, xs = np.nonzero(wanted)
    return (max(0, int(xs.min()) - margin), max(0, int(ys.min()) - margin), min(64, int(xs.max()) + 1 + margin), min(64, int(ys.max()) + 1 + margin))


def mismatch(got, want):
    outline = (got == 0) != (want == 0)
    return outline.sum() + 0.6 * ((got != want) & ~outline).sum()


def search(evaluate, x, scale, iterations, rng, low=None, high=None):
    """a (1+1) evolution strategy with the one-fifth rule: the pixels give no gradient"""
    best = evaluate(x)
    step, wins = 1.0, 0
    n = len(x)
    for i in range(1, iterations + 1):
        chosen = rng.random(n) < max(2.0 / n, 0.12)
        if not chosen.any():
            chosen[rng.integers(n)] = True
        candidate = x + chosen * rng.normal(0, 1, n) * scale * step
        if low is not None:
            candidate = np.clip(candidate, low, high)
        value = evaluate(candidate)
        if value <= best:
            x, best = candidate, value
            wins += 1
        if i % 25 == 0:
            step = min(max(step * (1.3 if wins > 5 else 0.8), 0.05), 3.0)
            wins = 0
    return x, best


def main():
    sprites = TibiaSprites(sys.argv[1], sys.argv[2])
    out_path = sys.argv[3]
    look = int(sys.argv[4]) if len(sys.argv) > 4 else 128
    rng = np.random.default_rng(11)
    targets = {frame: target(sprites, look, frame) for frame in FRAMES}
    windows = {frame: window_of(targets[frame]) for frame in FRAMES}
    radius_names = list(RADII)
    radii = {name: RADII[name][0] for name in radius_names}
    r_low = np.array([RADII[n][1] for n in radius_names]); r_high = np.array([RADII[n][2] for n in radius_names])
    started = time.time()

    def frame_loss(frame, joints, radii_, reference=None, weight=0.0):
        got = render(joints, radii_, frame[0], windows[frame])
        x0, y0, x1, y1 = windows[frame]
        value = mismatch(got, targets[frame][y0:y1, x0:x1])
        if reference is not None:
            value += weight * float(((lengths(joints) - reference) ** 2).sum())
        return value

    # 1. the standing frames (4 ways, on foot and mounted): joints of each, then the shared sizes, in turns
    standing = [frame for frame in FRAMES if not frame[1]]
    joints = {frame: first_guess(targets[frame], frame[0]) for frame in standing}
    for round_ in range(4):
        for frame in standing:
            vec, best = search(lambda v: frame_loss(frame, unpack(v), radii), pack(joints[frame]), 0.7, 1500, rng)
            joints[frame] = unpack(vec)
        vec = np.array([radii[n] for n in radius_names])
        vec, best = search(lambda v: sum(frame_loss(f, joints[f], dict(zip(radius_names, v))) for f in standing),
                           vec, 0.25, 500, rng, r_low, r_high)
        radii = dict(zip(radius_names, vec))
        print("standing round %d: loss %.0f (%.0fs)" % (round_, best, time.time() - started), flush=True)

    # 2. every walking frame: from the same way's standing joints, the bones kept near their standing lengths
    for frame in FRAMES:
        if not frame[1]:
            continue
        start_from = joints[(frame[0], False, 0, frame[3])]
        reference = lengths(start_from)
        vec, best = search(lambda v: frame_loss(frame, unpack(v), radii, reference, 0.8), pack(start_from), 0.7, 1800, rng)
        joints[frame] = unpack(vec)
    print("walking frames fitted (%.0fs)" % (time.time() - started), flush=True)

    report, scores = [], []
    for frame in FRAMES:
        got = render(joints[frame], radii, frame[0], windows[frame])
        x0, y0, x1, y1 = windows[frame]
        want = targets[frame][y0:y1, x0:x1]
        figure = (want > 0) | (got > 0)
        score = ((got == want) & figure).sum() / max(1, figure.sum())
        scores.append(score)
        report.append({"frame": list(frame), "right": round(float(score), 3)})
    print("parts right: mean %.3f, worst %.3f" % (float(np.mean(scores)), float(np.min(scores))))
    json.dump({
        "look": look, "radii": {k: round(float(v), 3) for k, v in radii.items()},
        "frames": [{"frame": list(frame), "joints": {k: [round(float(v[0]), 3), round(float(v[1]), 3)] for k, v in joints[frame].items()}}
                   for frame in FRAMES],
        "fit": report,
    }, open(out_path, "w"), indent=1)


def load(path):
    """the fitted body: sizes and {frame: joints}"""
    data = json.load(open(path))
    frames = {tuple(entry["frame"]): {k: np.array(v) for k, v in entry["joints"].items()} for entry in data["frames"]}
    return data["radii"], frames


if __name__ == "__main__":
    main()
