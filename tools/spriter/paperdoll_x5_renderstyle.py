# Paper doll v5, "renderstyle": turns a high resolution 3D render (colour, depth, normals, material ids) into a
# 64 x 64 Tibia-style pixel-art frame. A library for the 3D engines (armour3d, helmet3d, legs3d, weapon3d, body3d).
#
# ------------------------------------------------------------------------------------------------ API (stable)
#
#   from paperdoll_x5_renderstyle import to_tibia, Material, ramp, LIGHT
#
#   out = to_tibia(rgba_hi, depth, normals, materials, palette=None, *, out_size=None, ...)  -> (h, w, 4) uint8
#   out, info = to_tibia(..., return_info=True)          # info: bands, mat, part, depth, normal, line, spec masks
#
#   Inputs, all at the same high resolution H x W = s * out (render at 2x or 4x: s = 2 or 4; 128 or 256 for 64):
#     rgba_hi   (H, W, 4) uint8/float or None. Alpha (> 0.5 of 255 or of 1.0) = covered. RGB only used when
#               `materials` is None (then the colours are clustered into materials automatically) or for
#               Material(kind="texture") (its RGB is kept, quantised to the nearest of the material's ramp).
#     depth     (H, W) float or None: distance from the viewer, SMALLER = NEARER, in hi-res pixel units
#               (np.inf / nan where empty). Pass depth_sign=-1 if your buffer is "larger = nearer" (a z-up height).
#     normals   (H, W, 3) float or None: unit normals in SCREEN space, x right, y DOWN, z toward the viewer.
#               None: derived from depth (if given) else the render is shaded from the RGB's brightness.
#     materials (H, W) int or None: material id per pixel, 0 = empty; ids index `palette`.
#     palette   {id: Material} (or list); missing ids default to Material("template", grey).
#     parts     (H, W) int, optional: object ids (helmet shell, visor, rim...). Inner contour lines are drawn
#               between different parts (on the farther one) and at depth / normal breaks inside a part.
#               Default: parts = materials.
#   Output: (H/s, W/s, 4) uint8, Tibia-like: hard alpha, every material on a short official-like ramp (toon bands,
#   light from the top-left), a 1 px black outline, dark inner contour lines, specular pixels on metal, no
#   isolated pixels. Compose it over the body yourself (outline="outside" grows the silhouette by 1 px).
#
#   Material(kind, colour=None, n=None, ramp=None, specular=None, line=None, keep_small=False)
#     kind: "template"/"cloth" (official grey outfit template x colour, the client's way), "steel"/"metal"/"iron"/
#           "silver", "gold"/"brass"/"bronze", "leather"/"wood"/"fur", "skin", "gem", "texture", "other"
#     colour: the item's colour (e.g. its icon's main colour); the measured ramp of `kind` is re-hued to it.
#     n: number of tones (default per kind: 4-5); ramp: explicit (n, 3) colours dark -> light (overrides).
#   ramp(kind, colour=None, n=None) -> (n, 3) uint8: the official-like ramp (measured on the outfits, see MEASURED)
#
#   Useful options of to_tibia (defaults in brackets):
#     out_size [64 or H/s]; scale [inferred H // out_size]; light [LIGHT, screen space, top-left];
#     outline ["outside"] | "inside" | "none"; outline_rgb [(0, 0, 0)];
#     lines [("part", "depth", "normal")] (+ "material" for lines between materials of one part);
#     depth_step [2.0 * scale] (depth jump, depth units, that makes a contour); crease_deg [55];
#     line_factor [0.45] (line = darkest tone * factor; official inner lines are ~0.23 of their bright neighbour);
#     ao [0.35] (crease darkening from depth); spec_thr [0.93]; cover [0.5] (block coverage to fill a pixel);
#     clean [True] (no isolated pixels); prev [None]: the `info` of the previous frame (temporal hysteresis);
#     pillow [0.0]: with no depth and no normals, > 0 (try 2.0) puffs every part up from its outline (2D inputs);
#     detail [None]: (H, W) float added to the shade before banding (object-anchored grain, hammer marks).
#
#   Temporal stability: everything is a deterministic function of the passes, the bands come from normals (they
#   move with the object), and `prev` keeps a pixel's band when its shade is within `hyst` of a band threshold.
#   For a walk, render each frame with the model's screen origin snapped to WHOLE output pixels (multiples of s
#   hi-res pixels) and move parts by whole pixels where you can: a sub-pixel shift re-samples every edge.
#
#   Helpers: sdf_render(scene, size) a tiny numpy SDF ray-marcher (orthographic, screen space) returning the passes
#   (rgba, depth, normals, materials, parts) for test primitives (sphere, ellipsoid, capsule, cylinder, box, cone
#   with folds); see demo(). stats(rgba) the style numbers used to compare with official art.
#   python paperdoll_x5_renderstyle.py <out dir>   -> demo sheet official-vs-ours + stats + walk stability test.
#
# ------------------------------------------------------------------------------------------------ measured
# MEASURED: the ramps of the official outfits (125 male outfits x addons 0..2 x 4 ways, standing; script
# $S/pd/x5/renderstyle/measure2.py): inner pixels (no outline, no line) by material, 1D k-means on luma, 6 tones,
# each the nearest frequent real colour; frac = share of pixels per tone (the value key, used to set the toon
# thresholds: a sphere lit by LIGHT gets these shares); hue/sat per tone (gold and leather turn yellower and paler
# in the light, shadows keep their hue and saturation). Other official numbers: silhouette outline luma median 18
# (0,0,0 dominant); inner line luma / brightest neighbour = 0.23; tones per region (median): template 6, steel 4,
# leather 4, gold 2.5, skin 6; light: luma vs (x + y) correlation inside a region -0.14 (top-left lighter).
import math
import sys

import numpy as np
from scipy import ndimage

MEASURED = {
    "template": {"ramp": [[56, 56, 56], [94, 94, 94], [127, 127, 127], [159, 159, 159], [195, 195, 195], [235, 235, 235]],
                 "frac": [0.124, 0.182, 0.202, 0.185, 0.169, 0.137], "hue": [0.0] * 6, "sat": [0.0] * 6},
    "steel": {"ramp": [[51, 49, 49], [93, 92, 92], [134, 133, 133], [168, 168, 168], [204, 203, 201], [240, 239, 237]],
              "frac": [0.169, 0.165, 0.158, 0.164, 0.183, 0.16], "hue": [0.0] * 6,
              "sat": [0.039, 0.057, 0.053, 0.054, 0.042, 0.025]},
    "gold": {"ramp": [[138, 111, 45], [167, 130, 43], [197, 157, 62], [228, 177, 82], [244, 203, 87], [255, 238, 122]],
             "frac": [0.195, 0.155, 0.103, 0.232, 0.162, 0.152], "hue": [0.118, 0.12, 0.113, 0.114, 0.127, 0.145],
             "sat": [0.641, 0.68, 0.675, 0.667, 0.644, 0.531]},
    "leather": {"ramp": [[47, 29, 22], [79, 49, 30], [103, 65, 39], [119, 81, 50], [133, 95, 62], [145, 113, 84]],
                "frac": [0.139, 0.172, 0.224, 0.182, 0.134, 0.149], "hue": [0.06, 0.064, 0.065, 0.073, 0.074, 0.082],
                "sat": [0.538, 0.59, 0.576, 0.558, 0.509, 0.423]},
    "skin": {"ramp": [[168, 119, 78], [181, 138, 96], [197, 153, 108], [211, 166, 119], [229, 182, 131], [242, 206, 163]],
             "frac": [0.158, 0.132, 0.19, 0.126, 0.292, 0.103], "hue": [0.079, 0.082, 0.083, 0.085, 0.087, 0.091],
             "sat": [0.544, 0.465, 0.452, 0.432, 0.422, 0.332]},
}
# a gem: deep, saturated, a white glint (hand-set from the gems of the outfits, not measured)
MEASURED["gem"] = {"ramp": [[40, 20, 70], [80, 40, 140], [130, 80, 200], [190, 150, 240], [240, 230, 255], [255, 255, 255]],
                   "frac": [0.25, 0.25, 0.2, 0.15, 0.1, 0.05], "hue": [0.0] * 6, "sat": [1.0, 0.95, 0.85, 0.6, 0.3, 0.1]}
ALIASES = {"cloth": "template", "fabric": "template", "plate": "template", "metal": "steel", "iron": "steel",
           "silver": "steel", "brass": "gold", "bronze": "gold", "copper": "gold", "wood": "leather", "fur": "leather",
           "texture": "template", "other": "template", "bone": "template"}
TONES = {"template": 5, "steel": 5, "gold": 4, "leather": 4, "skin": 5, "gem": 4}
SPECULAR = {"steel", "gold", "gem"}
# toward the light, screen space (x right, y down, z to the viewer): from the top-left, in front
LIGHT = np.array([-0.32, -0.40, 0.86])
LIGHT = LIGHT / np.linalg.norm(LIGHT)
OUTLINE_RGB = (0, 0, 0)
N4 = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], bool)
N8 = np.ones((3, 3), bool)


# ------------------------------------------------------------------------------------------------ colour

def luma(rgb):
    rgb = np.asarray(rgb, np.float64)
    return 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]


def _hsv(rgb):
    a = np.asarray(rgb, np.float64) / 255.0
    mx, mn = a.max(-1), a.min(-1)
    d = mx - mn
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    dd = np.where(d > 1e-9, d, 1)
    h = np.where(mx == r, ((g - b) / dd) % 6, np.where(mx == g, (b - r) / dd + 2, (r - g) / dd + 4)) / 6.0
    h = np.where(d > 1e-9, h, 0.0)
    s = np.where(mx > 0, d / np.where(mx > 0, mx, 1), 0.0)
    return h, s, mx


def _rgb1(h, s):
    """the colour of hue h, saturation s at value 1 (0..1 floats)"""
    k = lambda n: (n + h * 6) % 6
    f = lambda n: 1 - s * np.clip(np.minimum(k(n), 4 - k(n)), 0, 1)
    return np.array([f(5), f(3), f(1)])


def with_luma(h, s, target):
    """the colour of hue h and saturation s whose luma is `target` (0..255); paler when it must be brighter"""
    c = _rgb1(h, s) * 255.0
    l1 = luma(c)
    if target <= l1:
        return c * target / max(l1, 1e-6)
    t = (target - l1) / max(255.0 - l1, 1e-6)
    return c + (255.0 - c) * min(t, 1.0)


def _interp(values, n):
    values = np.asarray(values, np.float64)
    pos = np.linspace(0, len(values) - 1, n)
    return np.array([np.interp(pos, np.arange(len(values)), values[:, j]) for j in range(values.shape[1])]).T \
        if values.ndim == 2 else np.interp(pos, np.arange(len(values)), values)


def ramp(kind="template", colour=None, n=None):
    """an official-like ramp (n, 3) uint8, dark -> light. Without a colour: the measured official tones of `kind`.
    With one: the same lumas (scaled so the tone nearest the colour's luma IS the colour's luma), the colour's hue
    and saturation, and the kind's measured hue shift / desaturation toward the light."""
    kind = ALIASES.get(kind, kind)
    m = MEASURED[kind]
    n = n or TONES.get(kind, 5)
    base = _interp(m["ramp"], n)
    if colour is None:
        return np.clip(np.round(base), 0, 255).astype(np.uint8)
    colour = np.asarray(colour, np.float64)[:3]
    lum = luma(base)
    hues = np.unwrap(np.asarray(m["hue"]) * 2 * np.pi) / (2 * np.pi)
    hues = _interp(hues, n)
    sats = _interp(m["sat"], n)
    ch, cs, cv = (float(x) for x in _hsv(colour))
    cl = float(luma(colour))
    anchor = int(np.clip(np.argmin(np.abs(lum - cl)), 1, n - 2))
    scale = cl / max(lum[anchor], 1e-6)
    if kind == "template":  # the client's way: the template's grey times the colour (hue and saturation kept)
        out = colour[None] * (lum / max(lum[anchor], 1e-6))[:, None]
        top = out.max()
        if top > 255:  # a palette colour can not be brighter than white: the whole ramp comes down, hue kept
            out = out * 255.0 / top
        return np.clip(np.round(out), 0, 255).astype(np.uint8)
    out = []
    for i in range(n):
        if kind in ("gold", "leather", "skin"):
            h = ch + (hues[i] - hues[anchor])
            s = cs * sats[i] / max(sats[anchor], 1e-6)
        else:  # neutral templates: the colour's hue, a little paler in the light, a little richer in the shade
            h = ch
            s = cs * (1.12 - 0.3 * i / max(n - 1, 1)) if i != anchor else cs
        out.append(with_luma(h % 1.0, float(np.clip(s, 0, 1)), lum[i] * scale))
    out = np.array(out)
    out[anchor] = colour if kind != "gem" else out[anchor]
    return np.clip(np.round(out), 0, 255).astype(np.uint8)


class Material:
    def __init__(self, kind="template", colour=None, n=None, ramp=None, specular=None, line=None, keep_small=False):
        self.kind = ALIASES.get(kind, kind)
        self.texture = kind == "texture"
        self.colour = colour
        r = globals()["ramp"](self.kind, colour, n) if ramp is None else np.asarray(ramp, np.uint8)
        self.ramp = r
        self.n = len(r)
        self.specular = (self.kind in SPECULAR) if specular is None else specular
        self.line = None if line is None else np.asarray(line, np.float64)
        self.keep_small = keep_small

    def line_rgb(self, factor):
        return self.line if self.line is not None else self.ramp[0].astype(np.float64) * factor

    def glint_rgb(self):
        top = self.ramp[-1].astype(np.float64)
        return top + (255 - top) * 0.65

    def __repr__(self):
        return "Material(%s, %s tones)" % (self.kind, self.n)


# ------------------------------------------------------------------------------------------------ toon thresholds

_THR = {}


def thresholds(kind, n, light=None):
    """band thresholds on the shade value (n . light - ao) such that a sphere gets the official tone shares"""
    light = LIGHT if light is None else light
    key = (kind, n, tuple(np.round(light, 4)))
    if key not in _THR:
        g = np.linspace(-1, 1, 161)
        x, y = np.meshgrid(g, g)
        r2 = x * x + y * y
        inside = r2 < 1
        nz = np.sqrt(np.clip(1 - r2, 0, 1))
        d = (x * light[0] + y * light[1] + nz * light[2])[inside]
        frac = _interp(MEASURED.get(kind, MEASURED["template"])["frac"], n)
        frac = frac / frac.sum()
        _THR[key] = np.quantile(d, np.cumsum(frac)[:-1])
    return _THR[key]


# ------------------------------------------------------------------------------------------------ the conversion

def _blocks(a, s):
    h, w = a.shape[0] // s, a.shape[1] // s
    a = a[:h * s, :w * s]
    rest = a.shape[2:]
    return a.reshape(h, s, w, s, *rest).swapaxes(1, 2).reshape(h, w, s * s, *rest)


def _normals_from_depth(depth, mask):
    d = np.where(mask, depth, np.nan)
    fill = ndimage.distance_transform_edt(~mask, return_distances=False, return_indices=True)
    d = d[fill[0], fill[1]] if (~mask).any() else d
    d = ndimage.gaussian_filter(d, 0.8)
    gy, gx = np.gradient(d)
    n = np.dstack([gx, gy, np.ones_like(gx)])
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


def _auto_materials(rgba, mask, k=5):
    """no material pass: the covered colours clustered (k-means in RGB) into materials of a guessed kind"""
    pix = rgba[mask][:, :3].astype(np.float64)
    if len(pix) == 0:
        return np.zeros(mask.shape, np.int32), {}
    k = min(k, len(np.unique(pix, axis=0)))
    cent = pix[np.linspace(0, len(pix) - 1, k).astype(int)][np.argsort(luma(pix[np.linspace(0, len(pix) - 1, k).astype(int)]))]
    for _ in range(15):
        lab = np.argmin(((pix[:, None] - cent[None]) ** 2).sum(-1), 1)
        cent = np.array([pix[lab == j].mean(0) if (lab == j).any() else cent[j] for j in range(k)])
    mats = np.zeros(mask.shape, np.int32)
    mats[mask] = lab + 1
    pal = {}
    for j in range(k):
        h, s, v = (float(x) for x in _hsv(cent[j]))
        kind = "steel" if s < 0.15 else "gold" if (0.09 < h < 0.18 and s > 0.4 and v > 0.5) else \
            "leather" if (0.0 < h < 0.12 and v < 0.6) else "template"
        pal[j + 1] = Material(kind, cent[j])
    return mats, pal


def to_tibia(rgba_hi=None, depth=None, normals=None, materials=None, palette=None, *, parts=None, out_size=None,
             scale=None, light=None, outline="outside", outline_rgb=OUTLINE_RGB, lines=("part", "depth", "normal"),
             depth_step=None, crease_deg=55.0, line_factor=0.75, relief=3.0, ao=0.35, spec_thr=0.93, cover=0.5, clean=True,
             depth_sign=1, pillow=0.0, detail=None, prev=None, hyst=0.035, return_info=False):
    """a high resolution render -> a Tibia pixel-art frame; see the top of the module"""
    light = LIGHT if light is None else np.asarray(light, np.float64) / np.linalg.norm(light)
    ref = next(a for a in (rgba_hi, depth, normals, materials) if a is not None)
    H, W = ref.shape[:2]
    if scale is None:
        scale = max(1, H // (out_size or 64)) if out_size or H >= 128 else 1
    s = int(scale)
    h, w = H // s, W // s
    # ---- passes, hi-res
    if rgba_hi is not None:
        rgba = np.asarray(rgba_hi, np.float64)
        if rgba.max() <= 1.0 + 1e-6:
            rgba = rgba * 255.0
        alpha = rgba[..., 3] > 127 if rgba.shape[-1] == 4 else np.ones((H, W), bool)
    else:
        rgba, alpha = None, None
    if materials is not None:
        mats = np.asarray(materials).astype(np.int32)
        mask = mats > 0 if alpha is None else (mats > 0) & alpha
        mats = np.where(mask, mats, 0)
    else:
        mask = alpha if alpha is not None else np.isfinite(depth)
        mats, auto = _auto_materials(rgba, mask)
        palette = {**auto, **(dict(palette) if isinstance(palette, dict) else {})}
    if palette is None:
        palette = {}
    elif not isinstance(palette, dict):
        palette = {i: m for i, m in enumerate(palette) if m is not None}
    ids = [int(i) for i in np.unique(mats) if i > 0]
    for i in ids:
        if i not in palette:
            palette[i] = Material("template", (200, 200, 200))
    if depth is not None:
        dep = np.asarray(depth, np.float64) * depth_sign
        dep = np.where(mask & np.isfinite(dep), dep, np.inf)
    else:
        dep = np.where(mask, 0.0, np.inf)
    if normals is not None:
        nor = np.asarray(normals, np.float64)
    elif depth is not None:
        nor = _normals_from_depth(np.where(np.isfinite(dep), dep, 0), mask)
    elif pillow:  # a flat input (an icon, a painted mask): each part puffed up like a cushion from its outline
        prt0 = mats if parts is None else np.where(mask, np.asarray(parts).astype(np.int32), 0)
        hgt = np.zeros((H, W))
        for i in np.unique(prt0[prt0 > 0]):
            dt = ndimage.distance_transform_edt(prt0 == i)
            hgt = np.maximum(hgt, np.sqrt(dt * pillow * s))
        nor = _normals_from_depth(-hgt, mask)
    else:
        nor = None
    prt = mats if parts is None else np.where(mask, np.asarray(parts).astype(np.int32), 0)
    # ---- shade value, hi-res: lambert against the light, darker in creases (ambient occlusion from depth)
    if nor is not None:
        shade = nor @ light
        if ao and depth is not None:
            dd = np.where(mask, dep, 0)
            wgt = ndimage.gaussian_filter(mask.astype(float), 2.0 * s)
            mean = ndimage.gaussian_filter(dd, 2.0 * s) / np.maximum(wgt, 1e-6)
            occl = np.clip((dd - mean) / (3.0 * s), 0, 1)
            shade = shade - ao * occl
        if detail is not None:  # an object-anchored shade offset (grain, hammer marks) from the caller
            shade = shade + np.asarray(detail, np.float64)
    else:
        shade = None
    # ---- downscale, pixel-art aware: majority material (ties to the nearest), coverage with thin features kept
    bm, bd = _blocks(mats, s), _blocks(dep, s)
    cov = (bm > 0).mean(-1)
    near = np.take_along_axis(bm, np.argmin(bd, -1)[..., None], -1)[..., 0]
    best = np.zeros((h, w), np.int32)
    bestc = np.zeros((h, w))
    for i in ids:
        c = (bm == i).sum(-1) + 0.5 * (near == i)
        better = c > bestc
        best[better], bestc[better] = i, c[better]
    if s > 1:
        opened = ndimage.binary_opening(mask, np.ones((s, s), bool))
        thin = mask & ~ndimage.binary_dilation(opened, N8, iterations=max(1, s // 2))
        thinb = _blocks(thin, s).sum(-1) >= s  # a line at least one output pixel long crosses the block
        filled = (cov >= cover - 1e-9) | (thinb & (cov >= 1.0 / s - 1e-9))
    else:
        filled = cov > 0
    best[~filled] = 0
    sel = bm == best[..., None]
    cnt = np.maximum(sel.sum(-1), 1)
    fin = np.isfinite(bd)
    dlo = np.where(sel & fin, bd, 0).sum(-1) / np.maximum((sel & fin).sum(-1), 1)
    dlo[best == 0] = np.inf
    plo = np.take_along_axis(_blocks(prt, s), np.argmin(np.where(sel, bd, np.inf), -1)[..., None], -1)[..., 0]
    plo[best == 0] = 0
    if shade is not None:
        slo = (np.where(sel, _blocks(shade, s), 0)).sum(-1) / cnt
        nlo = (np.where(sel[..., None], _blocks(nor, s), 0)).sum(-2)
        nlo = nlo / np.maximum(np.linalg.norm(nlo, axis=-1, keepdims=True), 1e-6)
    else:
        slo, nlo = None, np.dstack([np.zeros((h, w)), np.zeros((h, w)), np.ones((h, w))])
    rlo = None
    if rgba is not None:
        rlo = (np.where(sel[..., None], _blocks(rgba[..., :3], s), 0)).sum(-2) / cnt[..., None]
    # ---- bands: toon quantisation onto each material's ramp
    band = np.zeros((h, w), np.int32)
    for i in ids:
        m = palette[i]
        here = best == i
        if not here.any():
            continue
        if m.texture and rlo is not None:  # keep the painted colour: nearest tone by luma, shifted by the light
            tl = luma(m.ramp.astype(float))
            b = np.argmin(np.abs(luma(rlo[here])[:, None] - tl[None]), 1)
            if slo is not None:
                b = b + np.digitize(slo[here], [-0.2, 0.75]) - 1
            band[here] = np.clip(b, 0, m.n - 1)
        elif slo is not None:
            thr = thresholds(m.kind, m.n, light)
            v = slo[here]
            b = np.digitize(v, thr)
            if prev is not None and "band" in prev and prev["band"].shape == band.shape:
                pb, pm = prev["band"][here], prev["mat"][here]
                close = np.min(np.abs(v[:, None] - thr[None]), 1) < hyst
                keep = close & (pm == i) & (np.abs(pb - b) <= 1)
                b = np.where(keep, pb, b)
            band[here] = b
        else:  # no geometry: the RGB's brightness, onto the ramp
            src = rlo[here] if rlo is not None else np.full((here.sum(), 3), 160.0)
            tl = luma(m.ramp.astype(float))
            band[here] = np.argmin(np.abs(luma(src)[:, None] - tl[None]), 1)
    # ---- clean: no specks of material, alpha or tone
    if clean:
        best, band, dlo, plo = _clean(best, band, dlo, plo, palette)
    filled = best > 0
    # ---- contour lines (on the farther / darker side of a break)
    step = depth_step if depth_step is not None else 2.0 * s
    cosc = math.cos(math.radians(crease_deg))
    line = np.zeros((h, w), bool)
    np.seterr(invalid="ignore")
    sh = slo if slo is not None else band.astype(float)
    for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0), (1, 1), (-1, -1), (1, -1), (-1, 1)):
        diag = dy != 0 and dx != 0
        q = lambda a, fillv: _shift(a, dy, dx, fillv)
        qb, qd, qp, qn, qs = q(best, 0), q(dlo, np.inf), q(plo, 0), q(nlo, 0.0), q(sh, 0.0)
        both = filled & (qb > 0)
        brk = np.zeros((h, w), bool)
        # p is on the shadow side of q (lower right, away from the light): relief parts (a small depth gap) only
        # get their line there, as an artist's selective inner outline; real overlaps get it all around
        shadow_side = (-dx * light[0] - dy * light[1]) / math.hypot(dx, dy) / math.hypot(light[0], light[1]) < -0.3
        gap = dlo - qd
        if "part" in lines:
            brk |= (plo != qp) & (gap > 0.25 * s) & ((gap > relief * step) | shadow_side)
        if "material" in lines:
            brk |= (best != qb) & (dlo > qd - 0.25 * s) & ~diag
        if "depth" in lines and depth is not None:
            # a jump far larger than the surface's own slope predicts
            nz = np.maximum(np.abs(nlo[..., 2]), 0.25)
            slope = (np.abs(nlo[..., 0] * dx) + np.abs(nlo[..., 1] * dy)) / nz * s
            brk |= (dlo - qd) > (step + 1.5 * slope)
        line |= both & brk
    if "normal" in lines and nor is not None and shade is not None:
        # creases found at hi-res (a jump of the normal between two adjacent sub-pixels of one part, not the steady
        # turn of a small round thing), marked on the darker side, kept where a line crosses the output pixel
        ch = np.zeros((H, W), bool)
        for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            qn, qp, qs = _shift(nor, dy, dx, 0.0), _shift(prt, dy, dx, 0), _shift(shade, dy, dx, 9.0)
            ch |= mask & (qp == prt) & ((nor * qn).sum(-1) < cosc) & (shade < qs)
        cl = _blocks(ch, s).sum(-1) >= max(1, s // 2)
        line |= cl & filled
    if clean:  # a double line (two pixels thick across a run) keeps its shadow side; a lone line pixel goes
        for ax in ((0, 1), (1, 0)):
            dy, dx = ax
            on = lambda y, x: _shift(line, y, x, False)
            along = on(dx, dy) | on(-dx, -dy)
            dbl = line & on(dy, dx) & ~on(-dy, -dx) & along & (on(dy + dx, dx + dy) | on(dy - dx, dx - dy))
            line &= ~dbl
        nb = ndimage.convolve(line.astype(int), N8.astype(int), mode="constant") - line
        nb = ndimage.convolve(line.astype(int), N8.astype(int), mode="constant") - line
        line &= nb > 0
    # ---- colours
    out = np.zeros((h, w, 4), np.float64)
    for i in ids:
        m = palette[i]
        here = (best == i) & filled
        out[here, :3] = m.ramp[np.clip(band[here], 0, m.n - 1)]
        lh = here & line
        out[lh, :3] = m.line_rgb(line_factor)
    out[filled, 3] = 255
    # ---- specular: on metal, the pixels facing the light's mirror direction, a few per piece
    spec = np.zeros((h, w), bool)
    if nor is not None:
        half = light + np.array([0.0, 0.0, 1.0])
        half /= np.linalg.norm(half)
        sv = nlo @ half
        lab, nlab = ndimage.label(filled & ~line, N4)
        for i in ids:
            m = palette[i]
            if not m.specular:
                continue
            cand = (best == i) & ~line & (sv > spec_thr) & (band >= m.n - 2)
            if not cand.any():
                continue
            for comp in np.unique(lab[cand]):
                c = cand & (lab == comp)
                area = ((lab == comp) & (best == i)).sum()
                k = int(np.clip(area // 45 + 1, 1, 3))
                idx = np.argsort(-sv[c])[:k]
                ys, xs = np.nonzero(c)
                for j in idx:
                    spec[ys[j], xs[j]] = True
        for i in ids:
            here = spec & (best == i)
            out[here, :3] = palette[i].glint_rgb()
    # ---- outline
    if outline == "outside":
        ring = ndimage.binary_dilation(filled, N4) & ~filled
        out[ring, :3] = outline_rgb
        out[ring, 3] = 255
    elif outline == "inside":
        ring = filled & ~ndimage.binary_erosion(filled, N4, border_value=0)
        out[ring, :3] = outline_rgb
    res = np.clip(np.round(out), 0, 255).astype(np.uint8)
    if return_info:
        return res, {"band": band, "mat": best, "part": plo, "depth": dlo, "normal": nlo, "shade": slo,
                     "line": line, "spec": spec, "mask": filled}
    return res


def _shift(a, dy, dx, fill):
    """b[y, x] = a[y + dy, x + dx] (the neighbour at dy, dx), `fill` outside"""
    out = np.empty_like(a)
    out[...] = fill
    h, w = a.shape[:2]
    ys, yd = (slice(dy, h), slice(0, h - dy)) if dy >= 0 else (slice(0, h + dy), slice(-dy, h))
    xs, xd = (slice(dx, w), slice(0, w - dx)) if dx >= 0 else (slice(0, w + dx), slice(-dx, w))
    out[yd, xd] = a[ys, xs]
    return out


def _clean(best, band, dlo, plo, palette, rounds=2):
    """remove isolated pixels: specks of alpha (lone pixels, 1 px holes), of a material, of a tone"""
    best, band, dlo, plo = best.copy(), band.copy(), dlo.copy(), plo.copy()
    offs = [(0, 1), (1, 0), (0, -1), (-1, 0), (1, 1), (-1, -1), (1, -1), (-1, 1)]
    for _ in range(rounds):
        filled = best > 0
        n8 = ndimage.convolve(filled.astype(int), N8.astype(int), mode="constant") - filled
        n4 = ndimage.convolve(filled.astype(int), N4.astype(int), mode="constant") - filled
        lone = filled & (n8 <= 1)
        keep = np.zeros_like(lone)
        for i, m in palette.items():
            if getattr(m, "keep_small", False):
                keep |= best == i
        best[lone & ~keep] = 0
        hole = ~filled & (n4 >= 3)
        nb_m = np.stack([_shift(best, dy, dx, 0) for dy, dx in offs[:4]])
        nb_b = np.stack([_shift(band, dy, dx, 0) for dy, dx in offs[:4]])
        nb_d = np.stack([_shift(dlo, dy, dx, np.inf) for dy, dx in offs[:4]])
        nb_p = np.stack([_shift(plo, dy, dx, 0) for dy, dx in offs[:4]])
        # majority neighbour material (4-neighbours)
        maj = np.zeros_like(best)
        majc = np.zeros(best.shape, int)
        for i in palette:
            c = (nb_m == i).sum(0)
            better = c > majc
            maj[better], majc[better] = i, c[better]
        fillh = hole & (majc >= 2)
        # a pixel of a material none of its 4 neighbours has, all neighbours filled
        speck = filled & ~keep & (n4 == 4) & ((nb_m == best[None]).sum(0) == 0) & (majc >= 2)
        fix = fillh | speck
        if fix.any():
            k = np.argmax(nb_m == maj[None], 0)
            take = lambda a: np.take_along_axis(a, k[None], 0)[0]
            best[fix], band[fix], dlo[fix], plo[fix] = maj[fix], take(nb_b)[fix], take(nb_d)[fix], take(nb_p)[fix]
        # tone specks: a pixel whose tone none of its same-material 8-neighbours has -> the nearest of theirs
        nb_m8 = np.stack([_shift(best, dy, dx, 0) for dy, dx in offs])
        nb_b8 = np.stack([_shift(band, dy, dx, -99) for dy, dx in offs])
        same = nb_m8 == best[None]
        has = (same & (nb_b8 == band[None])).any(0)
        cnt_same = same.sum(0)
        lonely = (best > 0) & ~has & (cnt_same >= 3)
        if lonely.any():
            dist = np.where(same, np.abs(nb_b8 - band[None]), 99)
            # nearest tone; among equals the more common
            near = np.take_along_axis(nb_b8, np.argmin(dist, 0)[None], 0)[0]
            band[lonely] = near[lonely]
    return best, band, dlo, plo


# ------------------------------------------------------------------------------------------------ SDF test renderer

def sdf_sphere(c, r):
    c = np.asarray(c, float)
    return lambda p: np.linalg.norm(p - c, axis=-1) - r


def sdf_ellipsoid(c, radii, rot=None):
    c, radii = np.asarray(c, float), np.asarray(radii, float)
    R = np.eye(3) if rot is None else np.asarray(rot, float)

    def f(p):
        q = (p - c) @ R
        k0 = np.linalg.norm(q / radii, axis=-1)
        k1 = np.linalg.norm(q / radii ** 2, axis=-1)
        return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)
    return f


def sdf_capsule(a, b, r):
    a, b = np.asarray(a, float), np.asarray(b, float)
    ba = b - a

    def f(p):
        pa = p - a
        t = np.clip((pa @ ba) / (ba @ ba), 0, 1)
        return np.linalg.norm(pa - t[..., None] * ba, axis=-1) - r
    return f


def sdf_cylinder(a, b, r, rr=0.0):
    """a capped cylinder from a to b, radius r, edges rounded by rr"""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ax = (b - a) / np.linalg.norm(b - a)
    half = np.linalg.norm(b - a) / 2
    mid = (a + b) / 2

    def f(p):
        q = p - mid
        y = q @ ax
        x = np.linalg.norm(q - y[..., None] * ax, axis=-1)
        dx, dy = x - (r - rr), np.abs(y) - (half - rr)
        return np.minimum(np.maximum(dx, dy), 0) + np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) - rr
    return f


def sdf_box(c, half, rot=None, rr=0.0):
    c, half = np.asarray(c, float), np.asarray(half, float)
    R = np.eye(3) if rot is None else np.asarray(rot, float)

    def f(p):
        q = np.abs((p - c) @ R) - (half - rr)
        return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - rr
    return f


def sdf_cone_folds(top, bottom, r_top, r_bot, folds=0, depth=0.0):
    """a frustum (a skirt, a robe) from top to bottom with `folds` vertical folds of `depth` (hi-res px)"""
    top, bottom = np.asarray(top, float), np.asarray(bottom, float)
    ax = bottom - top
    L = np.linalg.norm(ax)
    ax = ax / L
    u = np.cross(ax, [0, 0, 1.0])
    u = u / np.linalg.norm(u) if np.linalg.norm(u) > 1e-6 else np.array([1.0, 0, 0])
    v = np.cross(ax, u)

    def f(p):
        q = p - top
        y = q @ ax
        t = np.clip(y / L, 0, 1)
        rad = r_top + (r_bot - r_top) * t
        ang = np.arctan2(q @ v, q @ u)
        rad = rad + depth * t * np.cos(folds * ang)
        x = np.linalg.norm(q - y[..., None] * ax, axis=-1)
        side = (x - rad) * 0.7
        return np.maximum(side, np.maximum(-y, y - L))
    return f


def rot_xyz(ax=0.0, ay=0.0, az=0.0):
    """a rotation matrix (degrees about x, then y, then z), for the box / ellipsoid helpers"""
    a, b, c = (math.radians(t) for t in (ax, ay, az))
    Rx = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    Ry = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    Rz = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


def sdf_render(scene, size, z0=200.0, steps=96, subtract=()):
    """ray-march `scene` [(sdf, material id, part id or None), ...] orthographically: screen x right, y down, the
    viewer at z = +z0 looking down -z (hi-res pixel units). `subtract`: [sdf, ...] carved out of everything.
    -> rgba (grey coverage), depth (z0 - z, smaller nearer, inf empty), normals (screen space), materials, parts"""
    H, W = (size, size) if np.isscalar(size) else size
    ys, xs = np.mgrid[0:H, 0:W] + 0.5
    p = np.dstack([xs, ys, np.full((H, W), z0)]).reshape(-1, 3)

    def field(q):
        ds = np.stack([f(q) for f, *_ in scene])
        d = ds.min(0)
        for g in subtract:
            d = np.maximum(d, -g(q))
        return d, ds

    t = np.zeros(len(p))
    alive = np.ones(len(p), bool)
    hit = np.zeros(len(p), bool)
    for _ in range(steps):
        idx = np.nonzero(alive)[0]
        if len(idx) == 0:
            break
        q = p[idx].copy()
        q[:, 2] -= t[idx]
        d, _ = field(q)
        t[idx] += np.maximum(d * 0.9, 0.05)
        h = d < 0.05
        hit[idx[h]] = True
        alive[idx[h]] = False
        alive[idx[t[idx] > 2 * z0]] = False
    q = p.copy()
    q[:, 2] -= t
    e = 0.35
    hi = np.nonzero(hit)[0]
    nrm = np.zeros((len(p), 3))
    nrm[:, 2] = 1
    if len(hi):
        g = []
        for k in range(3):
            o = np.zeros(3)
            o[k] = e
            g.append(field(q[hi] + o)[0] - field(q[hi] - o)[0])
        g = np.stack(g, 1)
        g[:, 1] = g[:, 1]  # screen y down is already the field's y
        nrm[hi] = g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)
    _, ds = field(q)
    which = np.argmin(ds, 0)
    mats = np.array([m for _, m, *rest in scene])[which]
    prts = np.array([(rest[0] if rest and rest[0] is not None else m) for _, m, *rest in scene])[which]
    # a carved surface takes the material of the nearest solid
    depth = np.where(hit, t, np.inf).reshape(H, W)
    mats = np.where(hit, mats, 0).reshape(H, W)
    prts = np.where(hit, prts, 0).reshape(H, W)
    rgba = np.zeros((H, W, 4), np.uint8)
    rgba[..., :3] = 200
    rgba[..., 3] = np.where(hit.reshape(H, W), 255, 0)
    return rgba, depth, nrm.reshape(H, W, 3), mats, prts


# ------------------------------------------------------------------------------------------------ style statistics

def stats(rgba):
    """style numbers of one sprite (or crop): colours, outline darkness, inner line share, tones per region,
    light direction (luma vs x + y correlation), isolated pixels (unlike all 8 neighbours), busyness"""
    a = np.asarray(rgba)
    al = a[..., 3] > 0
    if al.sum() < 10:
        return {}
    rgb = a[..., :3].astype(np.float64)
    L = luma(rgb)
    er = ndimage.binary_erosion(al, N4, border_value=0)
    edge = al & ~er
    key = (a[..., 0].astype(np.int64) << 16) | (a[..., 1].astype(np.int64) << 8) | a[..., 2]
    key = np.where(al, key, -1)
    iso = 0
    inner = er
    nb_same = np.zeros(al.shape, bool)
    diffs = []
    for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0), (1, 1), (-1, -1), (1, -1), (-1, 1)):
        k2 = _shift(key, dy, dx, -2)
        nb_same |= k2 == key
        if (dy, dx) in ((0, 1), (1, 0)):
            l2 = _shift(L, dy, dx, 0)
            v2 = _shift(al, dy, dx, False)
            both = inner & v2 & _shift(inner, dy, dx, False)
            diffs.append(np.abs(L - l2)[both])
    iso = (inner & ~nb_same).sum() / max(inner.sum(), 1)
    Lp = np.pad(np.where(al, L, 0), 1)
    nmax = np.max([Lp[:-2, 1:-1], Lp[2:, 1:-1], Lp[1:-1, :-2], Lp[1:-1, 2:]], 0)
    line = inner & (L < 0.45 * nmax) & (nmax > 40)
    body = inner & ~line & (L > 20)
    ys, xs = np.nonzero(body)
    corr = float(np.corrcoef(xs + ys, L[body])[0, 1]) if len(xs) > 5 and L[body].std() > 0 else 0.0
    d = np.concatenate(diffs) if diffs else np.zeros(1)
    return {"pixels": int(al.sum()), "colours": int(len(np.unique(key[al]))),
            "outline_luma": float(np.median(L[edge])), "outline_dark": float((L[edge] < 40).mean()),
            "line_frac": float(line.sum() / max(inner.sum(), 1)), "light_corr": corr, "isolated": float(iso),
            "busy": float(np.mean(d)), "flat_nb": float((d < 1).mean())}


# ------------------------------------------------------------------------------------------------ demo

def demo_scenes(S=4, steel=None, trim=None, cloth=None, leather=None):
    """the four test pieces at Tibia scale (a 64 x 64 frame rendered at S x), each (scene, palette, carve)"""
    c = 32 * S
    u = S
    steel = steel or Material("steel")
    trim = trim or Material("gold")
    cloth = cloth or Material("template", (60, 80, 200))
    leather = leather or Material("leather")
    out = {}
    # sphere helm (Knight helm size: 11 px): a dome, a brim band, a nasal, a visor slit carved
    out["sphere helm"] = (
        [(sdf_sphere((c, c, 0), 5.5 * u), 1, 1),
         (sdf_box((c, c + 2.6 * u, 0), (5.9 * u, 0.7 * u, 5.9 * u), rot_xyz(-25, 0, 0), 0.4 * u), 2, 2),
         (sdf_box((c, c + 0.8 * u, 5.3 * u), (0.6 * u, 3.0 * u, 0.7 * u), None, 0.3 * u), 1, 3)],
        {1: steel, 2: trim},
        [sdf_box((c, c + 4.2 * u, 6 * u), (4 * u, 0.7 * u, 3 * u))])
    # cylinder cuirass (12 x 13 px): a rounded cylinder, a keel ridge, two belly lames
    out["cylinder cuirass"] = (
        [(sdf_cylinder((c, c - 6.5 * u, 0), (c, c + 6.5 * u, 0), 6 * u, 2 * u), 1, 1),
         (sdf_capsule((c, c - 5 * u, 5.7 * u), (c, c + 1.5 * u, 5.7 * u), 0.7 * u), 1, 2),
         (sdf_cylinder((c, c + 2.2 * u, 0), (c, c + 4.2 * u, 0), 6.5 * u, 0.7 * u), 1, 3),
         (sdf_cylinder((c, c + 4.4 * u, 0), (c, c + 6.4 * u, 0), 6.3 * u, 0.7 * u), 1, 4)],
        {1: steel}, [])
    # plate: a pauldron (8 x 6 px dome) with a rim and two rivets
    out["plate"] = (
        [(sdf_ellipsoid((c, c, -2 * u), (5 * u, 4 * u, 4 * u)), 1, 1),
         (sdf_ellipsoid((c, c + 0.8 * u, -2.6 * u), (5.6 * u, 4.4 * u, 3.6 * u)), 1, 2),
         (sdf_sphere((c - 2 * u, c - 1 * u, 1.6 * u), 0.8 * u), 2, 3),
         (sdf_sphere((c + 2.4 * u, c - 0.6 * u, 1.6 * u), 0.8 * u), 2, 4)],
        {1: steel, 2: trim}, [sdf_box((c, c + 9 * u, 0), (20 * u, 5 * u, 20 * u))])
    # cloth: a robe skirt (16 px) with folds and a leather belt
    out["cloth"] = (
        [(sdf_cone_folds((c, c - 8 * u, 0), (c, c + 8 * u, 0), 4.5 * u, 8 * u, folds=6, depth=1.0 * u), 1, 1),
         (sdf_cylinder((c, c - 8 * u, 0), (c, c - 6.5 * u, 0), 5.0 * u, 0.5 * u), 2, 2)],
        {1: cloth, 2: leather}, [])
    return out


def _sprites(things, pb2):
    sys.path.insert(0, pb2)
    from tibia_sprites import TibiaSprites
    return TibiaSprites(things, pb2)


def official_frame(sprites, look, way, addon=0, colours=None, phase=0, moving=False):
    """an official outfit picture (64 x 64 RGBA), colourised like the client when `colours` (head, body, legs, feet)"""
    from outfit_parts import colourize
    base = sprites.outfit_frame(look, way, phase, addon, False, 0, moving)
    if base is None:
        return np.zeros((64, 64, 4), np.uint8)
    if colours is not None:
        mask = sprites.outfit_frame(look, way, phase, addon, False, 1, moving)
        if mask is not None:
            base = colourize(base, mask, colours)
    return np.array(base.convert("RGBA"))


def official_baseline(sprites, looks=None):
    """stats() of every male outfit (standing, 4 ways, base colours = the grey templates): median per number"""
    import json
    import os
    if looks is None:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tibia-outfits.json")
        looks = [int(k) for k, v in json.load(open(path))["outfits"].items() if v["sex"] == "male"]
    rows = []
    for look in looks:
        for way in range(4):
            st = stats(official_frame(sprites, look, way))
            if st:
                rows.append(st)
    return {k: float(np.median([r[k] for r in rows])) for k in rows[0]}


def walk_stability(scene, pal, sub=(), S=4, phases=8):
    """a rigid piece bobbing and swaying through a walk: per phase, the share of its pixels that change colour
    once the whole-pixel motion is undone, (a) moved by whole output pixels, (b) by sub-pixel steps without
    snapping, (c) swaying (rotating) +-6 degrees with hysteresis on"""
    res = {}
    base = None
    outs = {"whole": [], "subpixel": [], "sway": [], "sway_nohyst": []}
    prev = None
    prev2 = None
    for ph in range(phases):
        bob = [0, 0, 1, 1, 0, 0, 1, 1][ph]
        for mode in outs:
            if mode == "whole":
                off = np.array([0.0, bob * S, 0.0])
                ang = 0
            elif mode == "subpixel":
                off = np.array([0.37 * ph, bob * S + 0.6 * math.sin(ph), 0.0])
                ang = 0
            else:
                off = np.zeros(3)
                ang = 6 * math.sin(2 * math.pi * ph / phases)
            R = rot_xyz(0, ang, 0)
            cen = np.array([32 * S, 32 * S, 0.0])
            moved = [((lambda f: (lambda p: f((p - cen - off) @ R + cen)))(f), m, *r) for f, m, *r in scene]
            subm = [(lambda g: (lambda p: g((p - cen - off) @ R + cen)))(g) for g in sub]
            rgba, dep, nor, mats, prts = sdf_render(moved, 64 * S, subtract=subm)
            if mode == "sway":
                o, prev = to_tibia(rgba, dep, nor, mats, pal, parts=prts, prev=prev, return_info=True)
            elif mode == "sway_nohyst":
                o = to_tibia(rgba, dep, nor, mats, pal, parts=prts)
            else:
                o = to_tibia(rgba, dep, nor, mats, pal, parts=prts)
            if mode == "whole":
                o = np.roll(o, -bob, axis=0)
            outs[mode].append(o)
    for mode, seq in outs.items():
        ch = []
        for a, b in zip(seq, seq[1:]):
            m = (a[..., 3] > 0) | (b[..., 3] > 0)
            ch.append(float((np.abs(a.astype(int) - b.astype(int)).sum(-1) > 0)[m].mean()))
        res[mode] = float(np.mean(ch))
    return res, outs


def demo(out_dir, things="/home/user/brevesotserv-client/data/things/1525",
         pb2="/tmp/claude-0/-home-user/982a56b6-c70a-5d10-ad60-91d56c2c99f2/scratchpad/mapper"):
    """the demo sheet: official pieces vs ours (and a naive downscale), style numbers, a walk stability test"""
    import os
    from PIL import Image, ImageDraw, ImageFont
    os.makedirs(out_dir, exist_ok=True)
    sprites = _sprites(things, pb2)
    blue = (60, 80, 200)
    refs = [("Knight helm 131 a2", official_frame(sprites, 131, 2, 2)),
            ("Retro Knight 970", official_frame(sprites, 970, 2, 0)),
            ("Champion 633 E", official_frame(sprites, 633, 1, 0)),
            ("Mage 130 (robe)", official_frame(sprites, 130, 2, 0, (88, 88, 88, 88)))]
    scenes = demo_scenes()
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 11)
    z, win = 7, 30
    cell = win * z
    cols = 4
    sheet = Image.new("RGB", (cols * (cell + 10) + 10, len(refs) * (cell + 44) + 10), (88, 120, 60))
    d = ImageDraw.Draw(sheet)
    report = []
    for r, ((title, off), (name, (scene, pal, sub))) in enumerate(zip(refs, scenes.items())):
        y0 = r * (cell + 44)
        rgba, dep, nor, mats, prts = sdf_render(scene, 256, subtract=sub)
        ours = to_tibia(rgba, dep, nor, mats, pal, parts=prts)
        ours_flat = to_tibia(rgba, dep, nor, mats, pal, parts=prts, lines=(), clean=False)
        naive = np.array(Image.fromarray(np.dstack([_naive_rgb(nor, mats, pal), rgba[..., 3]]).astype(np.uint8))
                         .resize((64, 64), Image.BILINEAR))
        naive[..., 3] = np.where(naive[..., 3] > 127, 255, 0)
        for j, (img, lab) in enumerate(((off, "official " + title), (ours, "ours: " + name),
                                        (ours_flat, "ours, no lines/clean"), (naive, "naive downscale"))):
            ys, xs = np.nonzero(img[..., 3])
            if len(xs) == 0:
                continue
            cx, cy = (xs.min() + xs.max()) // 2, (ys.min() + ys.max()) // 2
            cx0, cy0 = int(np.clip(cx - win // 2, 0, 64 - win)), int(np.clip(cy - win // 2, 0, 64 - win))
            pic = Image.fromarray(img[cy0:cy0 + win, cx0:cx0 + win]).resize((cell, cell), Image.NEAREST)
            x = 10 + j * (cell + 10)
            sheet.paste(pic, (x, y0 + 40), pic)
            st = stats(img)
            d.text((x, y0 + 6), lab, fill=(255, 255, 255), font=font)
            d.text((x, y0 + 20), "col %d line %.2f light %+.2f iso %.2f busy %.0f" % (
                st["colours"], st["line_frac"], st["light_corr"], st["isolated"], st["busy"]),
                fill=(255, 255, 200), font=font)
            report.append("%-30s %s" % (lab, {k: round(v, 3) for k, v in st.items()}))
    sheet.save(os.path.join(out_dir, "demo_official_vs_ours.png"))
    base = official_baseline(sprites)
    report.append("official outfits median (whole figures) %s" % {k: round(v, 3) for k, v in base.items()})
    # walk stability on the cuirass
    scene, pal, sub = scenes["cylinder cuirass"]
    res, outs = walk_stability(scene, pal, sub)
    report.append("walk: share of pixels changing per phase %s" % {k: round(v, 3) for k, v in res.items()})
    strip = Image.new("RGB", (8 * 30 * 5 + 20, 4 * 30 * 5 + 20), (88, 120, 60))
    for r, mode in enumerate(outs):
        for k, o in enumerate(outs[mode]):
            pic = Image.fromarray(o[17:47, 17:47]).resize((150, 150), Image.NEAREST)
            strip.paste(pic, (10 + k * 150, 10 + r * 150), pic)
    strip.save(os.path.join(out_dir, "demo_walk.png"))
    print("\n".join(report))
    open(os.path.join(out_dir, "demo_stats.txt"), "w").write("\n".join(report) + "\n")
    return report


def _naive_rgb(nor, mats, pal):
    """the plain way (for contrast): lambert x the material's mid colour, no toon, no lines"""
    out = np.zeros(mats.shape + (3,))
    sh = np.clip(nor @ LIGHT, 0, 1) * 0.8 + 0.25
    for i, m in pal.items():
        here = mats == i
        out[here] = np.clip(m.ramp[m.n // 2][None].astype(float) * sh[here][:, None] * 1.2, 0, 255)
    return out


if __name__ == "__main__":
    demo(sys.argv[1] if len(sys.argv) > 1 else ".")
