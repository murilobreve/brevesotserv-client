"""The rules a shield is measured by. The numbers are those of the finished south picture; light is the mean inside the
black outline."""

import numpy as np
from scipy import ndimage

import paperdoll_wardrobe_kit as kit
from paperdoll_forge.shields import shield

MOST = {"width": 18, "height": 23, "area": 270, "light": 116, "chroma": 115, "white": 5, "lone": 30, "tones": 14}


def numbers(d):
    """the south picture of a text, measured, and that picture"""
    a = shield.pictures(d)[2]
    s = a[..., 3] > 0
    c = a[..., :3].astype(int)
    luma = c @ kit.LUMA
    ink = c.max(-1) < 24
    m = s & ~ink
    ys, xs = np.nonzero(s)
    q = kit.lab(c)
    near = np.zeros(s.shape, int)
    for ax in (0, 1):
        for k in (1, -1):
            near += m & np.roll(m, k, ax) & (np.linalg.norm(q - np.roll(q, k, ax), axis=-1) < 9)
    return {
        "width": int(np.ptp(xs)) + 1,
        "height": int(np.ptp(ys)) + 1,
        "area": int(s.sum()),
        "light": round(float(luma[ndimage.binary_erosion(s)].mean())),
        "chroma": round(float((c.max(-1) - c.min(-1))[m].mean())),
        "white": int((luma[m] > 238).sum()),
        "lone": round(float((near[m] == 0).mean() * 100)),
        "tones": len(np.unique(c[m], axis=0)),
    }, a


def faults(look):
    """what breaks a rule, as sentences"""
    d = shield.read(look)
    n, a = numbers(d)
    out = [f"{k} {n[k]} > {v}" for k, v in MOST.items() if n[k] > v]
    s = a[..., 3] > 0
    if d["draft"]:
        out.append("still a draft")
    if n["width"] < 10 or n["height"] < 13:
        out.append("too small to be read")
    used = set("".join("".join(d.get(k, [])) for k in ("face", "back", "back_e", "face_w")))
    left = "".join(sorted(set(d["palette"]) - used))
    if left:
        out.append(f"signs never used: {left}")
    if ndimage.label(s, np.ones((3, 3)))[1] > 1:
        out.append("loose pieces")
    if (a[..., :3][s & ndimage.binary_erosion(s, iterations=2)].max(-1) < 14).mean() > 0.25:
        out.append("more than a quarter of the inside is black")
    ys, xs = np.nonzero(s)
    half = (ys - ys.mean()) + (xs - xs.mean())
    light = a[ys, xs, :3] @ kit.LUMA
    deep = ndimage.binary_erosion(s)[ys, xs]
    if light[deep & (half < 0)].mean() < light[deep & (half > 0)].mean() + 6:
        out.append("not lit from the upper left")
    if np.corrcoef(xs, ys)[0, 1] < 0.04:
        out.append("stands upright: the long axis must run from the upper left to the lower right")
    return out
