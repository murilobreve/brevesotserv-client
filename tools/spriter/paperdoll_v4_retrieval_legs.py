# Legs and boots drawn from the OFFICIAL outfits by retrieval (paper doll v4 exploration, "retrieval_legs").
#
# Every male outfit of the game (and its addons) is drawn on the Citizen's skeleton, so its lower body moves in all
# 72 frames exactly as the paper doll body does. The library (build_library, tibia-legs-library.npz) keeps, for
# every donor variant (an outfit with addon 0, 1, 2 or both), the donor's pixels in the Citizen's legs zone and feet
# zone (fit_body.target spread to every pixel: what is nearest the Citizen's trousers, shoes), its mask label per
# pixel (the official shading under the player's colours is grey) and its boots (the feet zone, and the pixels of
# the same mask colour climbing up the shin from it: a tall boot's shaft).
#
# An item picks the donor whose lower body is most like its icon (trousers or skirt, how long, its colour groups,
# how tall its boots are) and the donor's pixels are recoloured with the item's own colours: each of the donor's
# colour groups (a mask colour, or a baked colour) takes one of the icon's colour groups (paperdoll_kit.clusters),
# the larger to the larger, and every pixel the tone of the same brightness rank in that group's ramp, so official
# folds, plates and volume are kept. Lines stay dark, the outline black, the donor's bare skin is left to the body.
#
# Evaluated against the live engine (paperdoll_legs.py) on every legs and feet item: it wins only on plain cloth
# trousers (a one-colour icon without a pattern: blue legs, leather legs, leaf legs, trousers of the ancients), clean
# official folds against live's noisy texture. Metal legs (PLATE_TOO) came out flatter, patterned icons
# (PATTERNED_TOO) lose their scales/studs/leaves, fusing live's texture with the donor's folds (FUSE) blurs both,
# skirts and shorts found no fitting donor, and the official boots (FEET_TOO) are a few pixels each and lose to the
# live boots. make_v4 returns None for all of those, so the live engine keeps them.
#
#   make_v4(sprites, entry) -> an object with .frame(f) (64x64x4 uint8) and .on_top, or None (the live engine keeps it)
#   python paperdoll_v4_retrieval_legs.py <things> <pb2> [out npz]   rebuilds the library
import json
import os
import sys

import numpy as np
from scipy import ndimage

from outfit_parts import FEET, FRAMES, LEGS, frame_of, luma, mask_labels

HERE = os.path.dirname(os.path.abspath(__file__))
LIBRARY = os.path.join(HERE, "tibia-legs-library.npz")
CITIZEN = 128
Y0, X0 = 20, 12  # the library keeps the crop [Y0:64, X0:64] of each frame (the lower body is always in it)
H, W = 64 - Y0, 64 - X0
SKIN = 7  # the label of a donor's bare skin (baked skin colours): left to the body


def male_outfits():
    data = json.load(open(os.path.join(HERE, "tibia-outfits.json")))["outfits"]
    return [(int(k), v["name"]) for k, v in data.items() if v["sex"] == "male" and v.get("fits")]


_zones = {}


def citizen_zones(sprites, frame):
    """the Citizen's parts in one frame spread to every pixel: 1 head, 2 shirt, 3 trousers, 4 shoes, 5 hands"""
    if frame not in _zones:
        from fit_body import target
        t = target(sprites, CITIZEN, frame)
        if (t > 0).any():
            _, (iy, ix) = ndimage.distance_transform_edt(t == 0, return_indices=True)
            t = t[iy, ix]
        _zones[frame] = t.astype(np.uint8)
    return _zones[frame]


def is_skin(rgb):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    return (r > 120) & (r > g + 18) & (g > b + 8) & (r - b < 140) & (g > 70)


def donor_frame(sprites, look, addons, frame):
    """a donor variant's whole picture and mask labels in one frame (its addons drawn over it)"""
    pic = np.array(frame_of(sprites, look, frame)).astype(np.uint8)
    lab = mask_labels(frame_of(sprites, look, frame, layer=1))
    for addon in addons:
        extra = np.array(frame_of(sprites, look, frame, addon=addon))
        on = extra[..., 3] > 0
        pic[on] = extra[on]
        lab[on] = mask_labels(frame_of(sprites, look, frame, addon=addon, layer=1))[on]
    return pic, lab


def build_library(sprites, out=LIBRARY):
    variants, pics, labs = [], [], []
    signatures = {}
    for look, name in male_outfits():
        for addons in ((), (1,), (2,), (1, 2)):
            if addons and sprites.outfits[look].frame_group[0].sprite_info.pattern_height <= max(addons):
                continue
            stack_p = np.zeros((len(FRAMES), H, W, 4), np.uint8)
            stack_l = np.zeros((len(FRAMES), H, W), np.uint8)
            stack_s = np.zeros((len(FRAMES), H, W, 4), np.uint8)
            for i, frame in enumerate(FRAMES):
                pic, lab = donor_frame(sprites, look, addons, frame)
                zone = citizen_zones(sprites, frame)
                rgb = pic[..., :3].astype(float)
                skin = (pic[..., 3] > 0) & (lab == 0) & is_skin(rgb)
                lab[skin] = SKIN
                stack_p[i] = pic[Y0:, X0:]
                stack_l[i] = lab[Y0:, X0:]
                low = (zone == 4) | lower_body(sprites, frame)
                stack_s[i] = np.where(low[..., None], pic, 0)[Y0:, X0:]
            # an addon that does not touch the lower body is the same variant as the outfit
            sig = stack_s[[0, 9, 18, 27, 20, 47]].tobytes()
            if sig in signatures:
                continue
            signatures[sig] = len(variants)
            variants.append((look, name, "+".join(str(a) for a in addons) or "0"))
            pics.append(stack_p)
            labs.append(stack_l)
        print(look, name, len(variants), flush=True)
    np.savez_compressed(out, pics=np.stack(pics), labs=np.stack(labs),
                        variants=np.array(["%d|%s|%s" % v for v in variants]))
    return out


_library = {}


def library():
    if not _library:
        with np.load(LIBRARY) as f:
            _library.update({k: f[k] for k in f.files})
        _library["variants"] = [tuple(v.split("|")) for v in _library["variants"]]
    return _library


_joints = {}


def joints():
    if not _joints:
        from fit_body import load
        _joints.update(load(os.path.join(HERE, "tibia-body.json"))[1])
    return _joints


def full(crop, fill=0):
    """a library crop back in its 64x64 frame"""
    out = np.full((64, 64) + crop.shape[2:], fill, crop.dtype)
    out[Y0:, X0:] = crop
    return out


def shin_t(frame):
    """for every pixel, how far down the shin of the nearer leg it is: 0 at the knee, 1 at the ankle"""
    j = joints()[frame]
    gy, gx = np.mgrid[0:64, 0:64] + 0.5
    best_d, best_t = np.full((64, 64), 1e9), np.zeros((64, 64))
    for side in "lr":
        k, a = np.array(j[side + "_knee"]), np.array(j[side + "_ankle"])
        v = a - k
        t = ((gx - k[0]) * v[0] + (gy - k[1]) * v[1]) / max(1e-6, v @ v)
        tc = np.clip(t, -0.6, 1.0)
        d = (gx - k[0] - tc * v[0]) ** 2 + (gy - k[1] - tc * v[1]) ** 2
        closer = d < best_d
        best_d, best_t = np.where(closer, d, best_d), np.where(closer, t, best_t)
    return best_t


WAIST = 1.5  # legs begin this many pixels above the pelvis joint, as the live legs items do
_bodies, _lower = {}, {}


def body(sprites):
    if "body" not in _bodies:
        import paperdoll
        _bodies["body"] = paperdoll.Body(sprites, os.path.join(HERE, "tibia-body.json"))
    return _bodies["body"]


def lower_body(sprites, frame):
    """the pixels a legs item may cover in one frame: the Citizen's trousers, and of his shirt what the puppet's hips
    and thighs are nearest, or the torso below the waist (not his arms and hands)"""
    if frame not in _lower:
        zone = citizen_zones(sprites, frame)
        base = body(sprites).base(frame)
        names = base["names"]
        nearest = base["nearest"]
        j = joints()[frame]
        neck, pelvis = np.array(j["neck"]), np.array(j["pelvis"])
        length = max(1e-6, float(np.linalg.norm(pelvis - neck)))
        axis = (pelvis - neck) / length
        gy, gx = np.mgrid[0:64, 0:64] + 0.5
        along = (gx - neck[0]) * axis[0] + (gy - neck[1]) * axis[1]
        legs_shape = np.zeros((64, 64), bool)
        for i, name in enumerate(names):
            if name == "hips" or name.endswith("_thigh") or name.endswith("_shin"):
                legs_shape |= nearest == i
            elif name == "torso":
                legs_shape |= (nearest == i) & (along >= length - WAIST)
        _lower[frame] = (zone == 3) | ((zone == 2) & legs_shape)
    return _lower[frame]


def regions(sprites, variant, frame, shaft_top=-0.1):
    """a donor variant's lower body in one frame: (rgba, labels, legs region, boot region)"""
    lib = library()
    i = FRAMES.index(frame)
    pic, lab = full(lib["pics"][variant, i]), full(lib["labs"][variant, i])
    zone = citizen_zones(sprites, frame)
    alpha = pic[..., 3] > 0
    lum = luma(pic[..., :3].astype(float))
    legs = alpha & lower_body(sprites, frame)
    feet = alpha & (zone == 4)
    # the boot: the feet zone, and the pixels of the feet's own colour climbing the shin from it (a tall boot)
    body = feet & (lab != SKIN) & ~((lab == 0) & (lum < 60))
    boot = feet.copy()
    if body.any():
        kinds = lab[body]
        main = np.bincount(kinds, minlength=8).argmax()
        same = legs & (lab == main)
        if main == 0:  # a baked boot: its colours, not the trousers'
            ref = pic[body & (lab == 0), :3].astype(float).mean(0)
            same &= np.abs(pic[..., :3].astype(float) - ref).sum(-1) < 120
        same &= shin_t(frame) > shaft_top
        grown = ndimage.binary_propagation(feet, mask=same | feet)
        shaft = grown & ~feet
        # its outline: the dark pixels touching the shaft
        dark = legs & (lab == 0) & (lum < 60) & ndimage.binary_dilation(shaft)
        boot = feet | shaft | (dark & (shin_t(frame) > shaft_top))
    return pic, lab, legs, boot


STANDING = [(w, False, 0, False) for w in range(4)]
WALKING = [(w, True, p, False) for w in range(4) for p in (2, 6)]


def citizen_alpha(sprites, frame):
    return np.array(frame_of(sprites, CITIZEN, frame))[..., 3] > 0


def features(sprites, variant):
    """what a donor's lower body is like, from its standing and walking frames: cover (of the Citizen's legs by
    cloth), spill (cloth outside his figure: a skirt, a robe, a cape), gap (the space between his legs filled: a
    skirt), busy (dither and small details), lines (drawn lines inside), groups (colour groups and their shares),
    boot (how far up the shin the boot goes, 0 a shoe, 1 to the knee), boot_cover, baked share"""
    cover, spill, gap, busy, lines, boot_h, boot_cover, baked = [], [], [], [], [], [], [], []
    shin, thigh, front, shine, hem, bare_feet = [], [], [], [], [], []
    sizes = {}
    for frame in STANDING + WALKING:
        pic, lab, legs, boot = regions(sprites, variant, frame)
        cit = citizen_alpha(sprites, frame)
        low = lower_body(sprites, frame) & cit
        cloth = legs & (lab != SKIN)
        cover.append((cloth & low).sum() / max(1, low.sum()))
        out = cloth & ~ndimage.binary_dilation(cit)
        spill.append(out.sum() / max(1, low.sum()))
        if frame[0] in (1, 2):
            front.append(out.sum() / max(1, low.sum()))
        t = shin_t(frame)
        shin_px = low & (t > 0.2) & (t < 0.85)
        thigh_px = low & (t < -0.15)
        shin.append((cloth & shin_px).sum() / max(1, shin_px.sum()))
        thigh.append((cloth & thigh_px).sum() / max(1, thigh_px.sum()))
        if out.sum() >= 4:
            hem.append(float(np.percentile(t[out], 90)))
        # the background between the Citizen's legs (holes of his figure in the lower body), filled by the donor
        hull = ndimage.binary_closing(cit | ~ndimage.binary_dilation(low, iterations=3), iterations=3)
        hole = ~cit & ndimage.binary_dilation(low, iterations=2) & hull
        gap.append((cloth & hole).sum() / max(1, hole.sum()))
        lum = luma(pic[..., :3].astype(float))
        g = donor_groups(pic, lab, legs)
        inside = (g > 0) & ndimage.binary_erosion(g >= 0)
        if inside.any():
            diff = np.abs(lum - ndimage.median_filter(lum, size=3))
            busy.append(float((diff[inside] > 28).mean()))
        lines.append(((g == 0) & ndimage.binary_erosion(g >= 0)).sum() / max(1, (g >= 0).sum()))
        baked.append(((g >= 5)).sum() / max(1, (g > 0).sum()))
        masked = (g >= 1) & (g <= 4)
        shine.append(float((lum[masked] > 225).mean()) if masked.any() else 0.0)
        for key in np.unique(g[g > 0]):
            sizes[int(key)] = sizes.get(int(key), 0) + int((g == key).sum())
        if frame in STANDING:
            feet = boot & ~legs
            shaft = boot & legs
            t = shin_t(frame)
            lum_b = luma(pic[..., :3].astype(float))
            solid = shaft & (lum_b >= LINE)
            # how tall the boot is: the share of its pixels above the ankle (the Hunter's boots to the middle of
            # the shin 0.54, the Knight's short boots 0.33, the Citizen's shoes 0.04), 0.55 counted as 1
            boot_h.append(float(np.clip(shaft.sum() / max(1, boot.sum()) / 0.55, 0, 1)))
            fz = citizen_zones(sprites, frame) == 4
            boot_cover.append((boot & fz & cit).sum() / max(1, (fz & cit).sum()))
            bare_feet.append(((lab == SKIN) & fz).sum() / max(1, (fz & cit).sum()))
    total = max(1, sum(sizes.values()))
    shares = sorted((v / total for v in sizes.values()), reverse=True)
    return {"cover": float(np.mean(cover)), "spill": float(np.mean(spill)), "gap": float(np.mean(gap)),
            "busy": float(np.mean(busy)) if busy else 1.0, "lines": float(np.mean(lines)),
            "groups": [round(x, 2) for x in shares if x > 0.04], "boot": float(np.mean(boot_h)),
            "boot_cover": float(np.mean(boot_cover)), "baked": float(np.mean(baked)),
            "shin": float(np.mean(shin)), "thigh": float(np.mean(thigh)), "front": float(np.mean(front)),
            "shine": float(np.mean(shine)), "hem": float(np.mean(hem)) if hem else -1.0,
            "bare_feet": float(np.mean(bare_feet))}


LINE = 60  # luma under which an unmasked donor pixel is a drawn line (its outline, a seam)


def icon_groups(sprites, item, k=3, tones=10):
    """the icon's colour groups, largest first: [(share, tones darkest first)], groups of a near colour merged"""
    from paperdoll_kit import clusters, hsv_of, icon
    a = np.array(icon(sprites, item)).astype(np.float32)
    alpha = a[..., 3] > 0
    edge = alpha & ~ndimage.binary_erosion(alpha)
    lum = luma(a[..., :3])
    pixels = a[alpha & ~(edge & (lum < 45)) & (lum > 22)][:, :3]
    if len(pixels) < 8:
        pixels = a[alpha][:, :3]
    labels, centres = clusters(pixels, min(k, len(pixels)))
    groups = []
    for j in range(len(centres)):
        g = pixels[labels == j]
        if len(g) >= max(4, 0.06 * len(pixels)):
            groups.append(g)
    # merge groups of one chroma (a dark and a light half of one colour)
    def chroma(g):
        h, s_, v = hsv_of(g)
        return np.array([np.cos(2 * np.pi * np.median(h)), np.sin(2 * np.pi * np.median(h))]) * np.median(s_)

    def alike(a, b):
        ha, sa, va = hsv_of(a)
        hb, sb, vb = hsv_of(b)
        ha, hb, sa, sb = np.median(ha), np.median(hb), np.median(sa), np.median(sb)
        dh = min(abs(ha - hb), 1 - abs(ha - hb))
        if dh < 0.06 and abs(sa - sb) < 0.3 and min(sa, sb) > 0.12:
            return True  # one hue, a dark and a light half (the gold of golden boots and its brown shading)
        if sa < 0.2 and sb < 0.2:
            return True  # two greys
        return np.linalg.norm(chroma(a) - chroma(b)) < 0.16
    # a small group of the brightest pixels is the gloss of the main colour, not a colour of its own
    total = sum(len(g) for g in groups)
    if len(groups) > 1:
        light = [i for i, g in enumerate(groups) if len(g) < 0.14 * total and np.median(luma(g)) > 200]
        for i in sorted(light, reverse=True):
            del groups[i]
    merged = True
    while merged and len(groups) > 1:
        merged = False
        for x in range(len(groups)):
            for y in range(x + 1, len(groups)):
                if alike(groups[x], groups[y]):
                    groups[x] = np.concatenate([groups[x], groups[y]])
                    del groups[y]
                    merged = True
                    break
            if merged:
                break
    groups.sort(key=len, reverse=True)
    total = float(sum(len(g) for g in groups))
    out = []
    for g in groups:
        g = g[np.argsort(luma(g))]
        ts = []
        for i in range(tones):
            lo, hi = int(len(g) * (0.02 + 0.96 * i / tones)), int(len(g) * (0.02 + 0.96 * (i + 1) / tones))
            ts.append(g[lo:max(hi, lo + 1)].mean(0))
        out.append((len(g) / total, np.array(ts)))
    return out


def donor_groups(pic, lab, region):
    """each region pixel's group: -1 nothing (skin, outside), 0 a line, 1..4 a mask colour, 5.. a baked colour"""
    lum = luma(pic[..., :3].astype(float))
    g = np.full((64, 64), -1, int)
    g[region & (lab >= 1) & (lab <= 4)] = lab[region & (lab >= 1) & (lab <= 4)]
    baked = region & (lab == 0)
    g[baked & (lum < LINE)] = 0
    rest = baked & (lum >= LINE)
    if rest.any():
        from paperdoll_kit import hsv_of
        h, s_, v = hsv_of(pic[..., :3].astype(float))
        # baked colours: grey-ish, warm (browns, gold), cool, by hue
        kind = np.where(s_ < 0.18, 5, np.where((h < 0.2) | (h > 0.9), 6, 7))
        g[rest] = kind[rest]
    return g


class Retrieved:
    """a legs item or a pair of boots: a donor variant's lower body in the item's colours.
    part: "legs" or "feet"; knee: for shorts, where the legs end (shin_t, 0 the knee); merge: the donor's groups
    all in the item's main colour (its boots, its trousers one cloth)"""

    def __init__(self, sprites, entry, variant, part, why="", knee=None, merge=False, item_groups=None, fuse=0.0):
        self.sprites, self.entry, self.variant, self.part, self.knee = sprites, entry, variant, part, knee
        self.fuse, self._live = fuse, None
        self.key = "item_%d" % entry["id"]
        self.item_id, self.name, self.slot = entry["id"], entry["name"], entry["slot"]
        look, name, addons = library()["variants"][variant]
        self.archetype = "retrieved %s %s a%s %s" % (look, name, addons, why)
        self.on_top = {0: True, 1: True, 2: True, 3: True}
        self.item = item_groups or icon_groups(sprites, entry["id"])
        from paperdoll_kit import palette
        from paperdoll_legs import metallic
        self.metal = metallic(self.name, palette(sprites, entry["id"]))
        found = {}
        self.cache = {}
        for frame in FRAMES:
            pic, lab, legs, boot = regions(sprites, variant, frame)
            region = boot if part == "feet" else legs
            if knee is not None:
                region = region & (shin_t(frame) < knee)
            g = donor_groups(pic, lab, region)
            self.cache[frame] = (pic, g)
            lum = luma(pic[..., :3].astype(float))
            for key in np.unique(g[g > 0]):
                found[int(key)] = found.get(int(key), 0) + int((g == key).sum())
        # the larger donor group takes the larger icon group; groups that share an icon group are ranked together
        order = sorted(found, key=lambda k: -found[k])
        self.target = {}
        for n, key in enumerate(order):
            share = found[key] / max(1, sum(found.values()))
            use = n if (n < len(self.item) and not merge and share > 0.08) else 0
            self.target[key] = use
        pools = {}
        for frame in FRAMES:
            pic, g = self.cache[frame]
            lum = luma(pic[..., :3].astype(float))
            for key, use in self.target.items():
                pools.setdefault(use, []).append(lum[g == key])
        self.ranks = {use: np.sort(np.concatenate(v)) for use, v in pools.items()}

    def zone(self, frame):
        if self.part == "feet":
            return citizen_zones(self.sprites, frame) == 4
        z = lower_body(self.sprites, frame)
        if self.knee is not None:
            z = z & (shin_t(frame) < self.knee)
        return z

    def frame(self, frame):
        pic, g = self.cache[frame]
        out = np.zeros((64, 64, 4), np.uint8)
        lum = luma(pic[..., :3].astype(float))
        tval = np.full((64, 64), np.nan)
        use_map = np.full((64, 64), -1)
        for key, use in self.target.items():
            sel = g == key
            if sel.any():
                ranks = self.ranks[use]
                tval[sel] = np.searchsorted(ranks, lum[sel], side="right") / len(ranks)
                use_map[sel] = use
        # the donor's dither (a checker of two tones) softened: half each pixel, half its group's median around it
        colour = np.zeros((64, 64, 3))
        for use in np.unique(use_map[use_map >= 0]):
            sel = use_map == use
            filled = np.where(sel, tval, np.nan)
            _, (iy, ix) = ndimage.distance_transform_edt(~sel, return_indices=True)
            med = ndimage.median_filter(filled[iy, ix], size=3)
            t = 0.55 * tval[sel] + 0.45 * med[sel]
            if self.metal:
                # metal shines: its darkest tones (the icon's shadow side) kept for the lines, the rest spread wider
                t = np.clip(0.14 + 0.86 * (0.5 + (t - 0.5) * 1.15), 0, 1)
            tones = self.item[use][1]
            idx = np.clip(np.round(t * (len(tones) - 1)), 0, len(tones) - 1).astype(int)
            colour[sel] = tones[idx]
        main = self.item[0][1]
        lines = g == 0
        alpha = pic[..., 3] > 0
        cross = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]])
        outer = lines & ndimage.binary_dilation(~alpha, structure=cross)
        colour[lines] = np.clip(main[0] * 0.7, 0, 255)
        colour[outer] = pic[outer, :3] * 0.6
        drawn = g >= 0
        # where the donor goes on but this layer stops (the waist, the ankle, a hand): a seam
        cut = drawn & ~lines & ndimage.binary_dilation(alpha & ~drawn, structure=cross)
        colour[cut] = colour[cut] * 0.62
        # what of the body's own legs (feet) the donor leaves bare, by a pixel or two where its figure is thinner:
        # the nearest colour of the layer, the body's outline kept
        cit = citizen_alpha(self.sprites, frame)
        inner = ndimage.binary_erosion(cit, structure=cross)
        bare = inner & self.zone(frame) & ~drawn & ~((g == -1) & (full(library()["labs"][self.variant, FRAMES.index(frame)]) == SKIN))
        bare &= ndimage.binary_dilation(drawn & ~lines, iterations=2)
        if bare.any() and (drawn & ~lines).any():
            _, (iy, ix) = ndimage.distance_transform_edt(~(drawn & ~lines), return_indices=True)
            colour[bare] = colour[iy[bare], ix[bare]]
            drawn = drawn | bare
        if self.fuse > 0:
            colour = self.fused(frame, colour, drawn & ~lines & ~cut)
        out[drawn, :3] = np.clip(colour[drawn], 0, 255).astype(np.uint8)
        out[drawn, 3] = 255
        return out

    def fused(self, frame, colour, where):
        """the icon's own pattern (scales, chain, studs, leaves: the live engine's layer, paperdoll_kit.IconTexture
        mapped on the puppet) inside the donor's silhouette, lit by the donor's official folds: the live layer's
        colour, its brightness `fuse` the donor's and the rest its own"""
        import paperdoll
        from paperdoll_kit import make
        if self._live is None:
            self._live = make(self.sprites, self.entry)
        live = paperdoll.draw_item(body(self.sprites), self._live, frame).astype(float)
        has = where & (live[..., 3] > 0) & (luma(live[..., :3]) > 45)
        if not has.any():
            return colour
        ld = luma(colour[has])
        ll = np.maximum(luma(live[has, :3]), 1.0)
        target = self.fuse * ld + (1 - self.fuse) * ll
        colour = colour.copy()
        colour[has] = np.clip(live[has, :3] * (target / ll)[:, None], 0, 255)
        return colour


# ------------------------------------------------------------------ choosing a donor for an item

FEATURES = os.path.join(HERE, "tibia-legs-library.json")
_features = {}


def all_features(sprites):
    """every donor variant's features (features()), computed once and kept next to the library"""
    if not _features:
        if os.path.exists(FEATURES):
            _features.update({int(k): v for k, v in json.load(open(FEATURES)).items()})
        else:
            _features.update({v: features(sprites, v) for v in range(len(library()["variants"]))})
            json.dump({str(k): v for k, v in _features.items()}, open(FEATURES, "w"))
    return _features


def variant_of(look, addons="0"):
    for i, (l, _, a) in enumerate(library()["variants"]):
        if int(l) == look and a == addons:
            return i
    return None


# the donors, classified by looking at every one of them in an item's colours (tools: the atlas sheets of the
# exploration): (looktype, addons)
POOLS = {
    # smooth cloth trousers to the ankle
    "cloth": [(128, "0"), (152, "0"), (132, "0"), (966, "0"), (964, "0"), (129, "0"), (974, "0")],
    # metal legs: greaves, knee cops, plated thighs
    "plate": [(131, "0"), (131, "1"), (512, "0"), (962, "0"), (970, "0"), (134, "0"), (1809, "0"), (1282, "0"),
              (610, "0"), (1489, "0"), (516, "0")],
    # skirts and kilts (a hem over bare or booted shins)
    "skirt": [(251, "0"), (1023, "1"), (1243, "0"), (1386, "0"), (133, "0"), (873, "0")],
    "ragged skirt": [(154, "0"), (1270, "0"), (153, "0")],
    # shorts and breeches: bare shins
    "shorts": [(574, "0"), (1568, "0"), (1824, "0"), (957, "0"), (750, "1")],
    "baggy": [(146, "0")],
    # boots and shoes
    # (the bulky boots of the Crystal Warlord and the Ghost Blade, the curled shoes of the Jester, the Wizard's and
    # the Lupine Warden's slippers were tried and read as blobs or vanish: the live engine keeps those items)
    "boots": [(128, "0"), (129, "0"), (131, "0"), (132, "0"), (134, "0"), (152, "0"), (962, "0"), (966, "0"),
              (972, "0")],
    "metal boots": [(131, "0"), (134, "0"), (962, "0"), (966, "0")],
    "sandals": [(1210, "0"), (430, "0"), (154, "0"), (1386, "0")],
    "curly": [(273, "0")],
}


def icon_features(sprites, item):
    """the icon's lines (dark pixels inside it), busy (small details), shine, colour groups, and for a pair of boots
    how tall one boot is for its width"""
    from paperdoll_kit import icon
    a = np.array(icon(sprites, item)).astype(np.float32)
    alpha = a[..., 3] > 0
    lum = luma(a[..., :3])
    inside = ndimage.binary_erosion(alpha)
    body_lum = lum[inside & (lum > 40)]
    med = float(np.median(body_lum)) if len(body_lum) else 100.0
    lines = float(((lum < med * 0.45) & inside).sum() / max(1, inside.sum()))
    diff = np.abs(lum - ndimage.median_filter(lum, size=3))
    busy = float((diff[inside] > 28).mean()) if inside.any() else 0.0
    shine = float((lum[inside] > 225).mean()) if inside.any() else 0.0
    ys, xs = np.nonzero(alpha)
    x0, x1 = xs.min(), xs.max() + 1
    mid = (x0 + x1) // 2
    ratios = []
    for half in (alpha[:, x0:mid], alpha[:, mid:x1]):
        hy, hx = np.nonzero(half)
        if len(hx):
            ratios.append((hy.max() - hy.min() + 1) / max(1, hx.max() - hx.min() + 1))
    ratio = float(np.mean(ratios)) if ratios else 1.0
    # how tall the boot is (paperdoll_legs.shaft_height): Tibia draws every pair at one scale, shoes 17 to 20 pixels
    # high, boots to the middle of the shin 23 to 25, to the knee 27 and more; wings and flames make it taller
    from paperdoll_kit import IconTexture
    from paperdoll_legs import one_boot
    tex = IconTexture.of(sprites, item)
    boot = one_boot(tex) if tex.w >= 6 else None
    height = float(np.clip(((boot.h if boot is not None else tex.h) - 17) / 10.0, 0, 1))
    groups = icon_groups(sprites, item)
    return {"lines": lines, "busy": busy, "shine": shine, "height": height, "ratio": ratio,
            "groups": [g[0] for g in groups]}


SKIRT_WORDS = ("kilt", "skirt", "sarong", "loincloth", "tabard", "faulds", "culet")
SHORT_WORDS = ("shorts", "breeches", "culottes", "lederhosen", "knee")
BAGGY_WORDS = ("pantaloon",)
RAGGED_WORDS = ("bast", "leaf", "straw", "grass", "wereboar", "tatty", "fur ", "mammoth")
SANDAL_WORDS = ("sandal", "footwrap")
CURLY_WORDS = ("slipper", "bunny", "fish tail")
KEEP_FEET_WORDS = ("haste", "wing", "firewalker", "flame", "magma", "crystal", "prismatic", "void", "draken",
                   "bone", "treader", "dreamwalker")


def legs_category(name):
    from paperdoll_kit import words
    if any(w in name for w in SKIRT_WORDS):
        return "ragged skirt" if any(w in name + " " for w in RAGGED_WORDS) else "skirt"
    if any(w in name for w in BAGGY_WORDS):
        return "baggy"
    if any(w in name for w in SHORT_WORDS):
        return "shorts"
    return None


def choose(sprites, entry, pal=None):
    """the donor variant for an item, and why: (variant, part, note, knee) or None"""
    from paperdoll_kit import palette
    name, slot = entry["name"], entry["slot"]
    pal = pal or palette(sprites, entry["id"])
    feats = all_features(sprites)
    icon_f = icon_features(sprites, entry["id"])
    n_icon = sum(1 for g in icon_f["groups"] if g >= 0.15)
    if slot == "legs":
        from paperdoll_legs import metallic
        category = legs_category(name)
        if category is None:
            category = "plate" if metallic(name, pal) else "cloth"
        pool = POOLS[category]
    else:
        from paperdoll_legs import metallic
        if any(w in name for w in SANDAL_WORDS):
            category = "sandals"
        elif any(w in name for w in CURLY_WORDS):
            category = "curly"
        elif metallic(name, pal):
            category = "metal boots"
        else:
            category = "boots"
        pool = POOLS[category]
    best = None
    for look, addons in pool:
        v = variant_of(look, addons)
        if v is None:
            continue
        f = feats[v]
        n_donor = sum(1 for g in f["groups"] if g >= 0.15)
        score = 2.0 * abs(f["lines"] - icon_f["lines"]) + 1.0 * abs(f["busy"] - icon_f["busy"])
        score += 0.12 * abs(min(n_donor, 3) - min(n_icon, 3))
        if slot == "legs":
            score += 0.15 * f["boot"]  # trousers to the ankle, not tucked into tall boots
            score += 0.1 * (1 - f["cover"])
        else:
            height = icon_f["height"]
            if any(w in name for w in ("haste", "wing", "firewalker", "flame", "magma")):
                height = min(height, 0.45)
            score += 1.5 * abs(min(1.0, f["boot"]) - height) + 0.5 * (1 - f["boot_cover"])
        score += 0.6 * abs(f["shine"] - icon_f["shine"])
        if best is None or score < best[0]:
            best = (score, v)
    if best is None:
        return None
    knee = None
    return best[1], ("feet" if slot == "feet" else "legs"), "%s %.2f" % (category, best[0]), knee


FEET_TOO = False  # True: boots by retrieval too (evaluated, worse than live)
PLATE_TOO = False  # True: metal legs too (evaluated: a tie at best, flatter than live)
PATTERNED_TOO = False  # True: patterned icons drawn plain from the donor too (evaluated: clean but anonymous)
FUSE = False  # True: a patterned icon's live texture lit by the donor's folds (evaluated: blurrier than either)
SKIP = {34093}  # the soulstrider's cloth hanging in front is the live engine's (apron_of)


def make_v4(sprites, entry):
    """the item drawn from an official donor, or None (not legs or feet)"""
    if entry["slot"] not in ("legs", "feet") or entry["id"] in SKIP:
        return None
    if entry["slot"] == "feet" and not FEET_TOO:
        return None  # the official boots are a few pixels each: they lose to the live boots (see the report)
    name = entry["name"]
    if entry["slot"] == "legs" and legs_category(name) is not None:
        return None  # skirts, kilts, loincloths, shorts, pantaloons: no donor beat the live drawing
    if entry["slot"] == "feet" and any(w in name for w in SANDAL_WORDS + CURLY_WORDS + KEEP_FEET_WORDS):
        return None  # sandals, slippers, wings and flames: the icon's detail is the item, the live engine draws it
    picked = choose(sprites, entry)
    if picked is None:
        return None
    variant, part, note, knee = picked
    if entry["slot"] == "legs" and note.startswith("plate") and not PLATE_TOO:
        return None  # metal legs: the official donors' plates came out flatter than the live drawing (see the report)
    # an icon with a pattern of its own (scales, chain, studs, leaves) or of several colours: the donor's plain
    # cloth loses what the item is (evaluated); fused (FUSE) was blurrier than either. The live engine keeps it
    f = icon_features(sprites, entry["id"])
    plain = f["busy"] <= 0.3 and sum(1 for g in f["groups"] if g >= 0.15) == 1
    if not plain and not FUSE and not PATTERNED_TOO:
        return None
    patterned = FUSE and (f["busy"] > 0.3 or sum(1 for g in f["groups"] if g >= 0.15) >= 2 or entry["slot"] == "feet")
    return Retrieved(sprites, entry, variant, part, why=note + (" fused" if patterned else ""), knee=knee,
                     fuse=0.5 if patterned else 0.0)


if __name__ == "__main__":
    sys.path.insert(0, sys.argv[2])
    from tibia_sprites import TibiaSprites
    sp = TibiaSprites(sys.argv[1], sys.argv[2])
    print(build_library(sp, sys.argv[3] if len(sys.argv) > 3 else LIBRARY))
