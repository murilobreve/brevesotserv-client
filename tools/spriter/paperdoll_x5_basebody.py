# The naked base body (looktype 3200) made of official Tibia art, a drop-in for paperdoll.Body.
#
# Every mould and every layer is a piece of an official outfit on the Citizen's skeleton, so the base keeps the
# Citizen's figure pixel for pixel (his outline, his head, his hands, the artist's shading of his shirt and
# trousers, which is the shading of the body under them) and only changes what his clothes are made of:
#
#   - skin: the shirt, the bare legs and the feet take the Monk's own skin palette (outfit 1824, the official bare
#     torso: his 9 skin tones and, as the darkest, his two brown drawing lines), rank for rank: in each frame and
#     zone (torso and arms, legs, feet) a pixel's rank (35% the Citizen's own shading of his clothes, 65% the
#     puppet's round limbs lit from the upper left, as the old base) takes the Monk's skin tone of the same rank
#     among his pixels of that zone over all 72 frames: the body is as dark, as contrasted and as warm as the Monk,
#     in his exact colours, the same in every frame. The lines where limbs cross (an arm over the chest, one leg
#     over the other) become the Monk's dark brown line; the lines of the clothes (the grey collar, cuffs, the
#     shoe's sole) go; where the collar met the face, the Monk's soft line draws the chin.
#     (shading="citizen": the Citizen's greys alone, a freckled cloth look; monk_detail=True pastes the Monk's
#     own torso pixels where his figure lies on the Citizen's: blotchy. Both kept for comparison, off.)
#   - shorts: the Citizen's own trousers, the 3 pixels below his shirt (to mid thigh), his grey template and his
#     green (legs) mask, so the client paints them in the player's legs colour, with a hem drawn where they meet the thigh;
#   - head: the Citizen's own head untouched (face, ear, his yellow hair mask: the player's head colour);
#   - feet: bare (default, the Monk's foot skin) or "shoes" (the Citizen's own shoes in the feet colour).
#
#   body = BaseBodyX5(sprites, "tibia-body.json")          # a paperdoll.Body: .base(frame) -> dict
#   b = body.base((2, False, 0, False)); b["picture"], b["mask"]   # 64x64x4 each, the mask in Tibia's 4 colours
#   frames = base_frames(sprites)                          # {frame: (picture, mask)} of all 72 frames
#   python paperdoll_x5_basebody.py <out dir>              # demo sheet
import os
import sys

import numpy as np
from scipy import ndimage

import paperdoll
from body_puppet import rasterize
from fit_body import target as citizen_target
from outfit_parts import BODY, FEET, FRAMES, HEAD, LEGS, frame_of, luma, mask_labels

HERE = os.path.dirname(os.path.abspath(__file__))
CITIZEN = 128
MONK = 1824
DARK = paperdoll.DARK
SHORTS_DEPTH = 3  # how far down from the waist the shorts reach, in pixels along the trousers
SMOOTH = 0.5  # how much of a skin pixel's tone is its 3x3 neighbourhood's
_cache = {}


def _skin_mask(sprites, picture, labels):
    from paperdoll_v4_retrieval_head import is_skin
    sel = (picture[..., 3] > 0) & (labels == 0)
    out = np.zeros(labels.shape, bool)
    if sel.any():
        out[sel] = is_skin(sprites, picture[sel][:, :3])
    return out


def _zones(sprites, frame):
    import paperdoll_molds
    return paperdoll_molds.zones(sprites, frame)


def monk_skin(sprites):
    """the Monk's skin: its palette (tones darkest first, the colours of at least 1% of his skin pixels), its two
    drawing lines (the brown lines next to skin: a soft one and a dark one) and, for each Citizen zone (torso and
    arms, legs, feet), the brightness of his skin pixels there over all 72 frames (sorted)"""
    if "monk" in _cache:
        return _cache["monk"]
    from collections import Counter
    counts, lines = Counter(), Counter()
    values = {BODY: [], LEGS: [], FEET: []}
    for f in FRAMES:
        p = np.array(frame_of(sprites, MONK, f))
        if p[..., 3].max() == 0:
            continue
        lab = mask_labels(frame_of(sprites, MONK, f, layer=1))
        skin = _skin_mask(sprites, p, lab)
        alpha = p[..., 3] > 0
        ring = alpha & ~ndimage.binary_erosion(alpha)
        z = _zones(sprites, f)
        for c in p[skin][:, :3]:
            counts[tuple(int(v) for v in c)] += 1
        near = ndimage.binary_dilation(skin) & alpha & ~skin & ~ring & (lab == 0)
        for c in p[near][:, :3]:
            lines[tuple(int(v) for v in c)] += 1
        rgb = p[..., :3].astype(int)
        brownline = near & (rgb[..., 0] > rgb[..., 1]) & (rgb[..., 1] > rgb[..., 2]) & (rgb[..., 0] - rgb[..., 2] > 40) \
            & (luma(rgb.astype(float)) > 40)
        for zone in values:
            sel = (skin | brownline) & (z == zone)  # his skin and the brown lines drawn on it
            values[zone].append(luma(p[sel][:, :3].astype(float)))
    total = sum(counts.values())
    def skin_hue(c):  # the skin ramp only (not the yellow of a wrap that passes for skin)
        r, g, b = c
        return 0.45 < (g - b) / max(1, r - b) < 0.58
    palette = sorted((c for c, n in counts.items() if n >= 0.01 * total and skin_hue(c)), key=lambda c: luma(np.array(c, float)))
    merged = []  # tones within 4 of brightness are one
    for c in palette:
        if not merged or luma(np.array(c, float)) - luma(np.array(merged[-1], float)) > 4:
            merged.append(c)
    palette = np.array(merged, float)
    brown = [c for c, n in lines.most_common(40)
             if c[0] > c[1] > c[2] and 40 < luma(np.array(c, float)) < 100 and c[0] - c[2] > 40]
    soft, deep = sorted(brown[:2], key=lambda c: -luma(np.array(c, float)))
    palette = np.concatenate([np.array([deep, soft], float), palette])  # his lines are the ramp's darkest tones
    out = {"palette": palette, "soft": np.array(soft, float), "deep": np.array(deep, float),
           "values": {z: np.sort(np.concatenate(v)) for z, v in values.items()}}
    out["values"][FEET] = out["values"][FEET] if len(out["values"][FEET]) > 50 else out["values"][LEGS]
    _cache["monk"] = out
    return out


def citizen_greys(sprites):
    """the brightness of the Citizen's clothes (shirt, trousers, shoes: their mask channel, not their lines) over
    all 72 frames, sorted, per channel"""
    if "greys" in _cache:
        return _cache["greys"]
    values = {BODY: [], LEGS: [], FEET: []}
    for f in FRAMES:
        p = np.array(frame_of(sprites, CITIZEN, f)).astype(float)
        lab = mask_labels(frame_of(sprites, CITIZEN, f, layer=1))
        lum = luma(p[..., :3])
        for c in values:
            sel = (lab == c) & (p[..., 3] > 0) & (lum >= DARK)
            values[c].append(lum[sel])
    _cache["greys"] = {c: np.sort(np.concatenate(v)) for c, v in values.items()}
    return _cache["greys"]


def tone_map(sprites, channel, lum):
    """Citizen grey brightness (an array) in a channel -> the Monk's skin colour of the same rank in that zone"""
    monk, greys = monk_skin(sprites), citizen_greys(sprites)
    src, tgt = greys[channel], monk["values"][channel]
    q = np.searchsorted(src, lum, side="left") / max(1, len(src) - 1)
    q = (q + np.searchsorted(src, lum, side="right") / max(1, len(src) - 1)) / 2  # ties: the middle of their rank
    wanted = np.quantile(tgt, np.clip(q, 0, 1))
    pal = monk["palette"]
    idx = np.argmin(np.abs(luma(pal)[None, :] - np.asarray(wanted)[:, None]), axis=1)
    return pal[idx], idx


def tone_at(sprites, channel, q):
    """a rank (0 darkest .. 1 lightest) -> the Monk's skin colour of that rank in that zone"""
    monk = monk_skin(sprites)
    wanted = np.quantile(monk["values"][channel], np.clip(q, 0, 1))
    pal = monk["palette"]
    idx = np.argmin(np.abs(luma(pal)[None, :] - np.asarray(wanted)[:, None]), axis=1)
    return pal[idx]


def monk_frame(sprites, frame):
    """the Monk in a frame, moved by the shift (within 2 pixels) that lays his figure best on the Citizen's:
    picture, his skin pixels, his brown drawing lines"""
    p = np.array(frame_of(sprites, MONK, frame))
    lab = mask_labels(frame_of(sprites, MONK, frame, layer=1))
    cit = np.array(frame_of(sprites, CITIZEN, frame))[..., 3] > 0
    alpha = p[..., 3] > 0
    best = None
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            a = np.roll(np.roll(alpha, dy, 0), dx, 1)
            score = (a & cit).sum() - 0.5 * (a ^ cit).sum()
            if best is None or score > best[0]:
                best = (score, dy, dx)
    _, dy, dx = best
    p = np.roll(np.roll(p, dy, 0), dx, 1)
    lab = np.roll(np.roll(lab, dy, 0), dx, 1)
    skin = _skin_mask(sprites, p, lab)
    rgb = p[..., :3].astype(int)
    l = luma(rgb.astype(float))
    line = (p[..., 3] > 0) & (lab == 0) & ~skin & (rgb[..., 0] > rgb[..., 1]) & (rgb[..., 1] > rgb[..., 2]) & (l > 40) & (l < 100) \
        & (rgb[..., 0] - rgb[..., 2] > 40)
    return p, skin, line


class BaseBodyX5(paperdoll.Body):
    """paperdoll.Body whose base is made of official skin (see the top of the file). feet: "bare" or "shoes" """

    def __init__(self, sprites, body_json=os.path.join(HERE, "tibia-body.json"), feet="bare", monk_detail=False, smooth=SMOOTH, shorts=SHORTS_DEPTH,
                 shading="form", citizen_weight=0.35):
        super().__init__(sprites, body_json)
        self.shading, self.citizen_weight = shading, float(citizen_weight)
        self.feet, self.monk_detail = feet, monk_detail
        self.smooth, self.shorts_depth = float(smooth), int(shorts)
        self.cache_x5 = {}

    def old_base(self, frame):
        return super().base(frame)

    def base(self, frame):
        if frame in self.cache_x5:
            return self.cache_x5[frame]
        sprites = self.sprites
        old = super().base(frame)  # the puppet's maps (nearest shape, t) and the zones, shared with the layers
        monk = monk_skin(sprites)
        picture = np.array(frame_of(sprites, CITIZEN, frame)).astype(np.float32)
        mask = np.array(frame_of(sprites, CITIZEN, frame, layer=1))
        labels = mask_labels(frame_of(sprites, CITIZEN, frame, layer=1))
        alpha = picture[..., 3] > 0
        lum = luma(picture[..., :3])
        dark = lum < DARK
        ring = alpha & ~ndimage.binary_erosion(alpha)
        zones = old["zones"]
        nearest, names = old["nearest"], old["names"]
        t = old["nearest_t"]
        out, out_mask = picture.copy(), np.zeros_like(mask)
        out_mask[labels == HEAD] = mask[labels == HEAD]  # the hair: the player's head colour

        # where two shapes of the puppet meet (an arm over the chest, one leg over the other): Tibia draws a line
        head_shape = np.array([n == "head" for n in names] + [False])
        seam = np.zeros((64, 64), bool)
        for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            other = np.roll(np.roll(nearest, dy, 0), dx, 1)
            seam |= (other != nearest) & ~head_shape[other] & ~head_shape[nearest]
        seam &= alpha

        # the shorts: the Citizen's trousers from his waist down to SHORTS_DEPTH pixels (walked along the trousers)
        trousers = alpha & ~ring & ((labels == LEGS) | (dark & (zones == LEGS) & (labels == 0)))
        reach = (labels == BODY) & alpha
        shorts = np.zeros((64, 64), bool)
        front = reach.copy()
        for _ in range(self.shorts_depth):
            front = ndimage.binary_dilation(front, structure=np.ones((3, 3))) & trousers & ~shorts
            shorts |= front
        clothes = alpha & (np.isin(labels, (BODY, LEGS, FEET)) | (dark & np.isin(zones, (BODY, LEGS, FEET)) & (labels == 0)))
        # the collar: the shirt's grey line around the neck (baked, not brown like the face's lines)
        r, g, b = picture[..., 0], picture[..., 1], picture[..., 2]
        grey = (np.abs(r - b) < 18) & (lum < 90)
        collar = alpha & (labels == 0) & grey & ~ring & ndimage.binary_dilation(labels == BODY)
        clothes |= collar
        clothes &= ~(ring & dark)  # the outline stays
        keep_shoes = self.feet == "shoes"
        if keep_shoes:
            clothes &= ~((zones == FEET) | (labels == FEET))
        skin = clothes & ~shorts

        # skin: tone for tone from the Monk, by zone, on the Citizen's shading a little smoothed (skin is smoother
        # than cloth: his shirt's weave would be freckles)
        lit = skin & ~dark & ~collar
        w = lit.astype(float)
        mean = ndimage.uniform_filter(lum * w, 3) / np.maximum(ndimage.uniform_filter(w, 3), 1e-6)
        value = self.smooth * mean + (1 - self.smooth) * lum
        if self.shading == "form":
            # the puppet's round limbs lit from the upper left, with some of the Citizen's own shading: a pixel's
            # rank in its frame and zone is the rank of the Monk's tone it takes
            det = rasterize(self.puppet(frame), detail=True)
            _, (jy, jx) = ndimage.distance_transform_edt(det["index"] < 0, return_indices=True)
            light = (det["normal"] @ self.item_light)[jy, jx]
        for channel in (BODY, LEGS, FEET):
            sel = lit & ((labels == channel) | ((labels == 0) & (zones == channel)))
            if not sel.any():
                continue
            if self.shading == "form":
                v = np.zeros((64, 64))
                v[sel] = self.citizen_weight * paperdoll.ranked(value[sel]) + (1 - self.citizen_weight) * paperdoll.ranked(light[sel])
                smooth = ndimage.median_filter(np.where(sel, v, np.nan), size=3, mode="nearest")
                v[sel] = np.where(np.isnan(smooth[sel]), v[sel], smooth[sel])
                out[sel, :3] = tone_at(sprites, channel, paperdoll.ranked(v[sel]))
            else:
                out[sel, :3], _ = tone_map(sprites, channel, value[sel])
        # lines: between limbs the Monk's dark line, the clothes' own lines (collar, cuffs, soles) become skin;
        # the collar where it meets the face stays a soft line (the chin)
        lines = skin & (dark | collar)
        limb = lines & seam & ~collar
        out[limb, :3] = monk["deep"]
        flat = lines & ~limb
        if flat.any() and lit.any():
            _, (ky, kx) = ndimage.distance_transform_edt(~lit, return_indices=True)
            out[flat, :3] = out[ky[flat], kx[flat], :3]
        if self.monk_detail:
            # the Monk's own torso where it lies on the Citizen's (same skeleton): his pixels, his muscles' lines
            mp, mskin, mline = monk_frame(sprites, frame)
            inner = ndimage.binary_erosion(lit | lines, structure=np.ones((3, 3)))
            take = inner & (zones == BODY) & (mskin | (mline & ndimage.binary_dilation(mskin, iterations=1)))
            take &= ndimage.binary_erosion(mskin | mline)
            out[take, :3] = mp[take, :3]
        chin = collar & ndimage.binary_dilation((zones == HEAD) & (labels == 0) & ~collar & alpha & ~dark)
        out[chin, :3] = monk["soft"]

        # the shorts: the Citizen's trousers, his grey and his legs mask, a hem where they meet the skin
        if shorts.any():
            out_mask[shorts & (labels == LEGS)] = mask[shorts & (labels == LEGS)]
            bare = np.zeros((64, 64), bool)
            for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
                bare |= np.roll(np.roll(lit & (zones == LEGS), dy, 0), dx, 1)
            hem = shorts & bare & ~dark
            out[hem, :3] = picture[hem, :3] * 0.55
            out_mask[hem] = mask[hem]
        if keep_shoes:
            sel = labels == FEET
            out_mask[sel] = mask[sel]

        picture8 = np.clip(out, 0, 255).astype(np.uint8)
        result = dict(old)
        result.update(picture=picture8, mask=out_mask, dark=(luma(out[..., :3]) < DARK) & alpha)
        self.cache_x5[frame] = result
        return result


def base_frames(sprites, body_json=os.path.join(HERE, "tibia-body.json"), feet="bare"):
    """the new base in all 72 frames: {frame: (picture 64x64x4 uint8, mask 64x64x4 uint8)}"""
    body = BaseBodyX5(sprites, body_json, feet)
    return {f: (body.base(f)["picture"], body.base(f)["mask"]) for f in FRAMES}


if __name__ == "__main__":
    S = "/tmp/claude-0/-home-user/982a56b6-c70a-5d10-ad60-91d56c2c99f2/scratchpad"
    sys.path.insert(0, S + "/mapper")
    from PIL import Image
    from tibia_sprites import TibiaSprites
    from outfit_parts import colourize
    sp = TibiaSprites("/home/user/brevesotserv-client/data/things/1525", S + "/mapper")
    body = BaseBodyX5(sp)
    out_dir = sys.argv[1] if len(sys.argv) > 1 else "."
    sheet = Image.new("RGB", (8 * 64 * 4, 2 * 64 * 4), (88, 120, 60))
    for r, mounted in enumerate((False, True)):
        for j, (way, moving, phase) in enumerate([(2, False, 0), (1, False, 0), (0, False, 0), (3, False, 0),
                                                  (2, True, 2), (1, True, 5), (0, True, 2), (3, True, 5)]):
            b = body.base((way, moving, phase, mounted))
            im = colourize(Image.fromarray(b["picture"]), Image.fromarray(b["mask"]), (78, 69, 58, 76))
            im = im.resize((256, 256), Image.NEAREST)
            sheet.paste(im, (j * 256, r * 256), im)
    sheet.save(os.path.join(out_dir, "basebody_demo.png"))
    print("ok", os.path.join(out_dir, "basebody_demo.png"))
