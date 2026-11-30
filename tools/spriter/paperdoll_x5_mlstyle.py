# A learned "Tibia-ize" pass (x5 / mlstyle): a small convolutional net, trained on the official human outfits
# (every outfit and addon of tibia-outfits.json, 12 frames each, painted in random palette colours, cut by the
# Citizen's zones as the moulds cut them), that maps a degraded piece (colours flattened to a few levels, blurred,
# noisy, its dark outline lost, its shading squashed) back to the official piece. Applied to a paper doll layer it
# repaints the pixels inside the layer's silhouette; the silhouette (alpha) is never changed.
#
#   process(frames, entry, body) -> frames            the post-process interface (every frame given)
#   tibiaize(rgba, strength=1.0, lock="luma")         one 64x64x4 frame
#       lock "luma": keep each pixel's hue and saturation, take only the net's brightness (item colours kept)
#       lock None:   the net's RGB as it is
#
# Inference is plain numpy (the weights are in paperdoll_x5_mlstyle.npz); training used torch on CPU, see
# $S/pd/x5/mlstyle/train.py. Deterministic and per pixel neighbourhood (receptive field ~ 19 px), so walk phases stay
# as stable as the input layer is.
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
WEIGHTS = os.path.join(HERE, "paperdoll_x5_mlstyle.npz")
LUMA = np.array([0.299, 0.587, 0.114], np.float32)
_w = {}
# which slots the pass is applied to by process(); see the report: the moulds are official pixels already
SLOTS = ("head", "body", "legs", "feet", "shield", "weapon")
STRENGTH = {"head": 1.0, "body": 1.0, "legs": 1.0, "feet": 1.0, "shield": 1.0, "weapon": 1.0}


def _weights(path=WEIGHTS):
    if path not in _w:
        with np.load(path) as f:
            _w[path] = {k: f[k].astype(np.float32) for k in f.files}
    return _w[path]


def _conv(x, w, b, stride=1):
    """x (C, H, W), w (O, C, 3, 3), padding 1"""
    c, h, wd = x.shape
    p = np.pad(x, ((0, 0), (1, 1), (1, 1)))
    ho, wo = (h + 2 - 3) // stride + 1, (wd + 2 - 3) // stride + 1
    cols = np.empty((c, 3, 3, ho, wo), np.float32)
    for dy in range(3):
        for dx in range(3):
            cols[:, dy, dx] = p[:, dy:dy + stride * (ho - 1) + 1:stride, dx:dx + stride * (wo - 1) + 1:stride]
    out = w.reshape(w.shape[0], -1) @ cols.reshape(-1, ho * wo)
    return (out + b[:, None]).reshape(w.shape[0], ho, wo)


def _lrelu(x):
    return np.where(x > 0, x, 0.1 * x)


def _up(x):
    return x.repeat(2, 1).repeat(2, 2)


def _net(x, m, W):
    """the U-Net of train.py, forward: x (3, H, W) in 0..1, m (1, H, W) -> RGB (3, H, W)"""
    def seq(h, name, convs):
        for k, stride in convs:
            h = _lrelu(_conv(h, W["%s.%d.weight" % (name, k)], W["%s.%d.bias" % (name, k)], stride))
        return h
    h = np.concatenate([x * 2 - 1, m], 0)
    a = seq(h, "e1", [(0, 1), (2, 1)])
    b = seq(a, "e2", [(0, 2), (2, 1)])
    c = seq(b, "e3", [(0, 2), (2, 1)])
    b2 = seq(np.concatenate([b, _up(c)], 0), "u2", [(0, 1)])
    a2 = seq(np.concatenate([a, _up(b2)], 0), "u1", [(0, 1), (2, 1)])
    return np.clip(x + _conv(a2, W["out.weight"], W["out.bias"]), 0, 1) * m


def tibiaize(rgba, strength=1.0, lock="luma", path=WEIGHTS):
    a = np.asarray(rgba)
    inside = a[..., 3] > 0
    if not inside.any():
        return a.copy()
    rgb = a[..., :3].astype(np.float32) / 255.0
    rgb[~inside] = 0
    # the net only where the layer is (its box and 8 pixels around, a multiple of 4 wide and high)
    ys, xs = np.nonzero(inside)
    y0, x0 = max(0, ys.min() - 8), max(0, xs.min() - 8)
    y1, x1 = y0 + -(-(min(a.shape[0], ys.max() + 9) - y0) // 4) * 4, x0 + -(-(min(a.shape[1], xs.max() + 9) - x0) // 4) * 4
    box = np.zeros((y1 - y0, x1 - x0, 3), np.float32)
    sub = rgb[y0:y1, x0:x1]
    box[:sub.shape[0], :sub.shape[1]] = sub
    mb = np.zeros((1, y1 - y0, x1 - x0), np.float32)
    mb[0, :sub.shape[0], :sub.shape[1]] = inside[y0:y1, x0:x1]
    yb = _net(box.transpose(2, 0, 1), mb, _weights(path)).transpose(1, 2, 0)
    y = rgb.copy()
    y[y0:y1, x0:x1] = yb[:sub.shape[0], :sub.shape[1]]
    if lock == "luma":
        yin, yout = (rgb * LUMA).sum(-1), (y * LUMA).sum(-1)
        y = rgb * ((yout + 0.02) / (yin + 0.02))[..., None]
        # a colour pushed past white: clip it towards white, keeping the brightness the net asked for
        over = np.maximum(y.max(-1, keepdims=True), 1.0)
        c = y / over
        want = (yout + 0.0)[..., None]
        have = (c * LUMA).sum(-1, keepdims=True)
        t = np.clip((want - have) / np.maximum(1 - have, 1e-3), 0, 1)
        y = np.where(over > 1, c + t * (1 - c), y)
    out = rgb + strength * (y - rgb)
    res = a.copy()
    res[inside, :3] = np.clip(np.round(out[inside] * 255), 0, 255).astype(np.uint8)
    return res


def process(frames, entry, body=None, strength=None, lock="luma"):
    slot = entry.get("slot") if entry else None
    if slot not in SLOTS:
        return frames
    s = STRENGTH.get(slot, 1.0) if strength is None else strength
    return {f: tibiaize(p, s, lock) for f, p in frames.items()}


def process_free(frames, entry, body=None):
    """the variant with the net's own colours (no hue lock)"""
    return process(frames, entry, body, lock=None)


# ------------------------------------------------------------------ the patch variant (image analogies)
# A library of 139k official 5x5 neighbourhoods (paperdoll_x5_mlstyle_patches.npz): the blurred structure of a
# painted official piece -> the fine detail the official pixel has over that structure. A layer pixel takes the mean
# detail of its 6 nearest official neighbourhoods, added to its own blurred brightness (hue kept, as lock="luma").
PATCHES = os.path.join(HERE, "paperdoll_x5_mlstyle_patches.npz")


def _patch_tree():
    if "tree" not in _w:
        from scipy.spatial import cKDTree
        with np.load(PATCHES) as f:
            _w["tree"] = cKDTree(f["feats"].astype(np.float32)), f["detail"].astype(np.float32)
    return _w["tree"]


def patch_tibiaize(rgba, strength=1.0, k=6):
    from scipy.ndimage import gaussian_filter
    a = np.asarray(rgba)
    m = a[..., 3] > 0
    if not m.any():
        return a.copy()
    rgb = a[..., :3].astype(np.float32) / 255.0
    y = (rgb * LUMA).sum(-1) * m
    w = gaussian_filter(m.astype(np.float32), 1.0)
    b = gaussian_filter(y, 1.0) / np.maximum(w, 1e-3)
    bp, mp = np.pad(b * m, 2), np.pad(m.astype(np.float32), 2)
    ys, xs = np.nonzero(m)
    win = np.stack([bp[ys + dy, xs + dx] for dy in range(5) for dx in range(5)], 1)
    mw = np.stack([mp[ys + dy, xs + dx] for dy in range(5) for dx in range(5)], 1)
    centre = b[ys, xs]
    feats = np.concatenate([(win - centre[:, None]) * 4, centre[:, None], mw * 0.5], 1)
    tree, detail = _patch_tree()
    _, idx = tree.query(feats, k)
    target = centre + detail[idx].mean(1)
    yin = y[ys, xs]
    new = yin + strength * (target - yin)
    out = rgb[ys, xs] * ((new + 0.02) / (yin + 0.02))[:, None]
    res = a.copy()
    res[ys, xs, :3] = np.clip(np.round(out * 255), 0, 255).astype(np.uint8)
    return res


def process_patch(frames, entry, body=None):
    if (entry or {}).get("slot") not in SLOTS:
        return frames
    return {f: patch_tibiaize(p) for f, p in frames.items()}
