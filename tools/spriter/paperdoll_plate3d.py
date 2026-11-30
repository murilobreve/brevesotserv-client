# Plate armour for the paper doll, modelled: rigid pieces of metal fixed to
# the fitted body (tibia-body.json) and drawn in every one of the 72 frames
# from its joints, as the voxel mounts are drawn from one model (see
# voxel_sprite.py): one armour, so the four ways, the walk and the rider all
# agree.
#
# The pieces are those of a real harness, each a rounded solid placed from
# the joints of the frame:
#   - the cuirass, over the chest and the belly: a breastplate with a raised
#     central ridge (the keel) and three lames across the belly, each lame's
#     lower edge a dark line and its upper face catching the light; seen from
#     behind, a back plate with a spine ridge and the same lames;
#   - the gorget, a collar at the neck, and the fauld, a band at the hips;
#   - the pauldrons, the big rounded shoulder pieces the official outfits
#     draw as discs seen face on (the Champion, outfit 633/632): a dome with
#     a raised rim, two lames under it, two rivets on the rim; as large as the
#     item's sprite is broad at the shoulders; spiked for dark or demonic
#     names;
#   - the arms: a rerebrace on the upper arm, a couter (a small dome) at the
#     elbow, a vambrace on the forearm with a cuff.
# Every pixel of a piece has the normal of its rounded surface, lit from the
# light the official sprites are lit from (paperdoll.Body.item_light) on the
# item's own colours (paperdoll_kit.palette: the main ramp; trims, rims and
# rivets in its accent when the sprite has a gold or coloured one), with a
# small glint where the metal faces the light. Pieces that lie over another
# darken the one behind along their edge (the plates' seams), the parts of the
# body in front of the armour (the head, a hand) are left out, and the black
# outline is Tibia's where the armour meets the ground.
#
#   choose_plate(sprites, entry, pal) -> a layer (frame(frame) -> 64x64 RGBA) for a plate armour, or None
#   python paperdoll_plate3d.py <things dir> <pb2 dir> <out dir> [item ids]   (showcase sheets)
import math
import os
import sys

import numpy as np
from scipy import ndimage

from body_puppet import HANDS, HEAD, LEGS, NEAR, TORSO, rasterize
from paperdoll_kit import hsv_of, icon, palette, words

HERE = os.path.dirname(os.path.abspath(__file__))
_bodies = {}


def body_of(sprites):
    """the fitted body (paperdoll.Body), once per process"""
    key = id(sprites)
    if key not in _bodies:
        import paperdoll
        _bodies[key] = paperdoll.Body(sprites, os.path.join(HERE, "tibia-body.json"))
    return _bodies[key]


def unit(v):
    v = np.asarray(v, float)
    return v / max(1e-6, float(np.linalg.norm(v)))


def lighter(ramp, amount):
    ramp = np.asarray(ramp, float)
    return np.clip(ramp + (255 - ramp) * amount, 0, 255)


def darker(ramp, amount):
    return np.clip(np.asarray(ramp, float) * (1 - amount), 0, 255)


def shoulder_breadth(sprites, item):
    """how much broader the item's sprite is at the shoulders than at the chest: big pauldrons stick out"""
    a = np.array(icon(sprites, item))[..., 3] > 0
    ys, xs = np.nonzero(a)
    if len(ys) < 10:
        return 1.3
    h = ys.max() - ys.min() + 1
    rows = [a[ys.min() + int(h * f)].sum() for f in (0.18, 0.25, 0.32)]
    middle = max(1, a[ys.min() + int(h * 0.55)].sum())
    return max(rows) / middle


def material(sprites, item, pal):
    """the metal of an item read from its sprite: chrome (a dark plate whose edges shine white or cyan, as the magic
    plate armor's), gold (lifted: a shrunk gold reads brown) or plain; its ramps: main (the plates), hi (the
    edges that catch the light), trim (rims, rivets: the accent when it is a colour of its own), tasset (the
    lower plates: the accent when the sprite has one, a violet sheen on the magic plate armor)"""
    from outfit_parts import luma
    from paperdoll_kit import ramp_of
    a = np.array(icon(sprites, item)).astype(np.float32)
    px = a[a[..., 3] > 0][:, :3]
    L = luma(px)
    px, L = px[L > 25], L[L > 25]
    if len(px) < 12:
        main = np.asarray(pal["main"], float)
        return {"kind": "plain", "main": main, "hi": lighter(main[-1:], 0.55)[0], "trim": lighter(main, 0.25),
                "tasset": main}
    h, sat, v = hsv_of(px)
    bright = L > 200
    mid = (L > 30) & (L <= 200)
    kind = "plain"
    hue_mid = float(np.median(h[mid])) if mid.any() else 0.0
    sat_mid = float(np.median(sat[mid])) if mid.any() else 0.0
    if 0.07 < hue_mid < 0.18 and sat_mid > 0.42:
        kind = "gold"
    elif bright.mean() > 0.05 and mid.any() and float(np.median(L[mid])) < 120 and sat_mid < 0.5:
        kind = "chrome"
    if kind == "chrome":
        main = ramp_of(px[(L > 25) & (L < 160)])
        main = np.clip(main * np.array([0.92, 0.97, 1.08]), 0, 255)  # its blue
        hi = px[bright].mean(0) if bright.sum() >= 3 else lighter(main[-1:], 0.7)[0]
    elif kind == "gold":
        g = px[(h > 0.06) & (h < 0.2) & (sat > 0.35)]
        main = ramp_of(g if len(g) >= 6 else px)
        hh, ss, vv = hsv_of(main)
        import colorsys
        lifted = [colorsys.hsv_to_rgb(float(x), min(1.0, float(y) * 1.12), min(1.0, float(z) * 1.18 + 0.04))
                  for x, y, z in zip(hh, ss, vv)]
        main = np.array(lifted) * 255
        hi = np.array([255.0, 248.0, 200.0])
    else:
        main = ramp_of(px[mid]) if mid.sum() >= 6 else np.asarray(pal["main"], float)
        hi = px[bright].mean(0) if bright.sum() >= 3 else lighter(main[-1:], 0.6)[0]
    trim = None
    if pal.get("accent") is not None:
        accent = np.asarray(pal["accent"], float)
        ah, asat, av = hsv_of(accent)
        hm, sm, vm = hsv_of(main)
        if np.median(asat) > 0.35 and np.median(av) > 0.3 and (abs(float(np.median(ah) - np.median(hm))) > 0.05
                                                              or np.median(sm) < 0.2):
            trim = accent
    if trim is None:
        trim = lighter(main, 0.3) if kind != "chrome" else np.array([lighter(main[k:k + 1], 0.35 + 0.1 * k)[0] for k in range(6)])
    # the lower plates: violet where the sprite has violet (the magic plate armor's sheen), else the plates
    violet = (h > 0.68) & (h < 0.86) & (sat > 0.3) & (L > 30)
    tasset = ramp_of(px[violet]) * 0.5 + main * 0.5 if violet.sum() >= 4 else main
    return {"kind": kind, "main": np.asarray(main, float), "hi": np.asarray(hi, float), "trim": np.asarray(trim, float),
            "tasset": np.asarray(tasset, float)}


def colours(mat):
    """the ramps of the harness from its material"""
    main = mat["main"]
    hi = np.asarray(mat["hi"], float)
    return {"main": main, "trim": mat["trim"], "tasset": mat["tasset"], "dark": darker(main, 0.55),
            "ink": np.repeat(darker(main[:1], 0.62), 6, 0), "black": np.zeros((6, 3)) + 8,
            "hi": np.array([lighter(hi[None], 0.0)[0] * (0.82 + 0.036 * k) for k in range(6)]).clip(0, 255)}


def pauldron_style(name, mat):
    """curled (the magic plate armor's horn-like pauldrons), winged (a golden armour's fans of plates) or disc"""
    if "magic plate" in name:
        return "curled"
    if mat["kind"] == "gold" or words(name, "golden", "winged", "angel", "seraph"):
        return "winged"
    return "disc"


def tasset_count(sprites, item, name):
    """how many pointed plates hang below the belt: the points the sprite's lowest rows show (the magic plate
    armor's three), none for a plain cuirass"""
    a = np.array(icon(sprites, item))[..., 3] > 0
    ys, xs = np.nonzero(a)
    if len(ys) < 20:
        return 0
    bottom = ys.max()
    h = bottom - ys.min() + 1
    row = a[bottom - max(1, int(h * 0.08))]
    runs = np.diff(np.concatenate([[0], row.astype(int), [0]]))
    points = int((runs == 1).sum())
    width = (xs.max() - xs.min() + 1)
    narrow = row.sum() < width * 0.55
    if points >= 2 and narrow:
        return min(points, 3)
    return 0


class Plate3D:
    """a plate armour modelled as pieces on the body; frame(frame) -> 64 x 64 RGBA"""
    archetype = "plate (modelled)"
    slot = "body"

    def __init__(self, sprites, entry, pal=None):
        self.sprites, self.entry = sprites, entry
        self.key = "item_%d" % entry["id"]
        self.item_id, self.name = entry["id"], entry["name"]
        self.pal = pal or palette(sprites, entry["id"])
        self.mat = material(sprites, entry["id"], self.pal)
        self.ramps = colours(self.mat)
        self.style = pauldron_style(self.name, self.mat)
        self.tassets = tasset_count(sprites, entry["id"], self.name)
        self.body = body_of(sprites)
        breadth = shoulder_breadth(sprites, entry["id"])
        self.pauldron = float(np.clip(3.0 + (breadth - 1.15) * 1.6, 3.0, 4.2))
        self.spiked = words(self.name, "demon", "dark", "devil", "hell", "doom", "death", "fiend", "infern", "skull")
        self.on_top = {0: True, 1: True, 2: True, 3: True}
        # how light the item is on its own sprite: where the middle band of the cel shading sits on the ramp
        from outfit_parts import luma
        a = np.array(icon(sprites, entry["id"])).astype(np.float32)
        pixels = a[a[..., 3] > 0][:, :3]
        pixels = pixels[luma(pixels) > 38]
        ramp_luma = luma(self.ramps["main"])
        if len(pixels):
            tones = np.abs(luma(pixels)[:, None] - ramp_luma[None]).argmin(1)
            self.middle = float(np.clip(np.median(tones) + 0.4, 1.6, 4.0))
        else:
            self.middle = 2.6

    # -------------------------------------------------------------- the pieces of one frame

    def pieces(self, frame):
        """the harness back to front, with the body's own parts that hide it: (name, part, kind, data) and the
        owner of each (None: a part of the body)"""
        way = frame[0]
        j = {k: np.asarray(v, float) for k, v in self.body.joints[frame].items()}
        r = self.body.radii
        near = NEAR[way]
        far = "l" if near == "r" else "r"
        neck, pelvis, head = j["neck"], j["pelvis"], j["head"]
        down = unit(pelvis - neck)
        out = []

        def arm(side):
            sh, el, wr = j[side + "_shoulder"], j[side + "_elbow"], j[side + "_wrist"]
            ua, fa = r["upper_arm"], r["forearm"]
            items = [
                ((side + "_rerebrace"), TORSO, "stroke", (sh + (el - sh) * 0.25, el, ua + 0.75, ua + 0.6)),
                ((side + "_vambrace"), TORSO, "stroke", (el + (wr - el) * 0.15, wr - (wr - el) * 0.1, fa + 0.6, fa + 0.75)),
                ((side + "_couter"), TORSO, "ellipse", (el, 1.55, 1.45, math.atan2(*(wr - sh)[::-1]))),
            ]
            return items

        def pauldron(side):
            sh, el = j[side + "_shoulder"], j[side + "_elbow"]
            outward = unit(sh - neck)
            centre = sh + outward * 1.3 + unit(el - sh) * 0.4 - down * 0.7
            angle = math.atan2(*(el - sh)[::-1])
            items = [(side + "_pauldron", TORSO, "ellipse", (centre, self.pauldron + 0.5, self.pauldron * 0.92 + 0.5, angle))]
            up = unit(outward - down * 1.1)
            if self.style == "curled":
                # a horn of plate rising from the pauldron's top and curling outward, as the magic plate armor's
                root = centre + up * (self.pauldron * 0.6)
                mid = root + up * 2.6 + outward * 0.6
                tip = mid + outward * 2.0 + down * 0.6
                items.append((side + "_curl0", TORSO, "stroke", (root, mid, 1.45, 1.1)))
                items.append((side + "_curl1", TORSO, "stroke", (mid, tip, 1.1, 0.55)))
            elif self.style == "winged":
                # plates fanned out and down from the shoulder
                for k, turn in enumerate((-0.5, 0.0, 0.5)):
                    d = unit(outward * 1.0 + down * (0.55 + turn))
                    root = centre + d * (self.pauldron * 0.4)
                    items.append((side + "_fan%d" % k, TORSO, "stroke", (root, root + d * 3.4, 1.35, 0.45)))
            if self.spiked:
                up = unit(outward - down * 0.8)
                for k, lean in enumerate((-0.35, 0.35)):
                    root = centre + up * (self.pauldron * 0.55) + np.array([-up[1], up[0]]) * lean * self.pauldron
                    tip = root + up * 3.0 + outward * 0.8
                    items.append((side + "_spike%d" % k, TORSO, "stroke", (root, tip, 0.95, 0.3)))
            return items

        # behind the body: the far arm's plates and the far pauldron
        for item in arm(far):
            out.append((item, item[0]))
        for item in pauldron(far):
            out.append((item, item[0]))
        # the cuirass, the gorget and the fauld
        chest, waist = r["chest"], r["waist"]
        out.append((("fauld", LEGS, "stroke", (pelvis - down * 0.9, pelvis + down * 0.5, waist + 0.7, waist + 0.9)), "fauld"))
        # pointed plates hanging below the belt (tassets), over the thighs
        if self.tassets:
            across = np.array([-down[1], down[0]])
            offsets = (-1.0, 1.0) if self.tassets == 2 else (-1.2, 0.0, 1.2)
            for k, o in enumerate(offsets):
                side = "l" if o < 0 else ("r" if o > 0 else "")
                knee = j[side + "_knee"] if side else (j["l_knee"] + j["r_knee"]) / 2
                root = pelvis + down * 0.3 + across * o * r["hip"] * 0.9
                tip = root + unit(knee - root) * 4.2
                out.append((("tasset%d" % k, LEGS, "stroke", (root, tip, 1.7, 0.45)), "tasset%d" % k))
        out.append((("cuirass", TORSO, "stroke", (neck + down * 0.2, pelvis - down * 0.6, chest + 0.5, waist + 0.3)), "cuirass"))
        out.append((("gorget", TORSO, "stroke", (neck - down * 0.2, neck + down * 0.6, chest * 0.5, chest * 0.55)), "gorget"))
        # in front: the near arm's plates and its pauldron over them
        for item in arm(near):
            out.append((item, item[0]))
        for item in pauldron(near):
            out.append((item, item[0]))
        # the body's parts that stay in front of everything: the head and the near hand
        angle = math.atan2(*(head - neck)[::-1])
        out.append((("head", HEAD, "ellipse", (head, r["head_a"], r["head_b"], angle)), None))
        out.append((("hand", HANDS, "stroke", (j[near + "_wrist"], j[near + "_wrist"], r["hand"], r["hand"])), None))
        return out

    # -------------------------------------------------------------- painting

    def paint(self, name, px, way):
        """ramp and tone shift of each pixel of one piece"""
        t, s, edge, n = px["t"], px["s"], px["edge"], px["normal"]
        length, radius = px["length"], px["radius"]
        front = way in (1, 2)
        names = np.full(t.shape, "main", dtype=object)
        shift = np.zeros(t.shape)
        if name == "cuirass":
            down = t * length + 0.9 * (1 - s ** 2)  # rings around a round body
            lames = np.zeros(t.shape, bool)
            for at in (length - 1.0, length - 2.6, length - 4.2):  # in pixels from the bottom, two pixels apart
                if at < length * 0.45:
                    continue
                line = np.abs(down - at) < 0.5
                above = (down < at - 0.5) & (down > at - 1.5)
                lames |= line
                shift = np.where(above, shift + 0.8, shift)
            names = np.where(lames, "ink", names)
            ridge = np.abs(s * radius) < (0.7 if front else 0.55)
            flank = (np.abs(s * radius) >= 0.7) & (np.abs(s * radius) < 1.7)
            upper = t < 0.5
            shift = shift + np.where(ridge & upper, 1.4 if front else 0.6, 0.0) - np.where(flank & upper & front, 0.6, 0.0)
            shift = shift - 1.0 * (edge > 0.9)
        elif name == "gorget":
            rim = t > 0.62
            names = np.where(rim, "trim", "main")
            shift = np.where(rim, 0.2, 0.6) - 1.0 * (edge > 0.9)
        elif name == "fauld":
            names = np.where(t < 0.45, "trim", "main")
            shift = np.where(t < 0.45, -0.2, -0.8) - 0.9 * (np.abs(t * length - length * 0.45) < 0.5)
        elif name.endswith("pauldron"):
            # a disc seen face on, as the official outfits draw them: a dark ring, a rim of the trim, a dome
            ring = edge > 0.8
            rim = (edge > 0.6) & ~ring
            lower = (n[:, 1] + n[:, 0] * 0.4) > 0.1
            lame = (np.abs(edge - 0.36) < 0.09) & lower
            names = np.where(ring, "black", np.where(rim, "trim", "main"))
            shift = np.where(ring, -1.0, np.where(rim, 0.3, 0.8)) - np.where(lame, 2.0, 0.0)
            ang = np.arctan2(n[:, 1], n[:, 0])
            rivet = rim & ((np.abs(ang + 2.3) < 0.3) | (np.abs(ang + 0.8) < 0.3))
            names = np.where(rivet, "trim", names)
            shift = np.where(rivet, 2.5, shift)
        elif "_curl" in name or "_fan" in name:
            # a ridge along the plate catching the light, its lower edge dark
            names = np.full(t.shape, "main", dtype=object)
            shift = 0.6 - 1.2 * (edge > 0.85) + 0.8 * (np.abs(s) < 0.35)
        elif name.startswith("tasset"):
            names = np.full(t.shape, "tasset", dtype=object)
            shift = 0.4 * (np.abs(s) < 0.3) - 1.0 * (edge > 0.85)
        elif "spike" in name:
            names = np.full(t.shape, "trim", dtype=object)
            shift = 1.2 - 1.6 * t
        elif name.endswith("couter"):
            shift = 0.8 - 1.2 * (edge > 0.85)
        elif name.endswith("rerebrace"):
            shift = -2.0 * (np.abs(t * length - length * 0.55) < 0.5) - 0.8 * (edge > 0.9)
        elif name.endswith("vambrace"):
            cuff = t > 0.78
            names = np.where(cuff, "trim", "main")
            shift = np.where(cuff, 0.2, 0.0) - 0.8 * (edge > 0.9)
        return names, shift

    def frame(self, frame):
        way = frame[0]
        base = self.body.base(frame)
        listed = self.pieces(frame)
        scene = [item for item, _ in listed]
        owners = [owner for _, owner in listed]
        det = rasterize(scene, detail=True)
        index = det["index"]
        mine = np.array([o is not None for o in owners] + [False])
        layer = mine[index]
        layer &= base["zones"] != HEAD  # the head stays the body's
        layer &= base["zones"] != HANDS  # and so do the hands: no gauntlets here
        # the light: a rank over the armour's pixels, so its tones spread over the whole ramp as on a sprite
        light = det["normal"] @ self.body.item_light
        far = NEAR[way] == "l" and "r" or "l"
        light = light - 0.25 * np.isin(index, [k for k, o in enumerate(owners) if o and o.startswith(far + "_")])
        # stretched between its own darkest and lightest (a rank would order equal values at random: specks)
        rank = np.zeros((64, 64))
        if layer.any():
            low, high = np.percentile(light[layer], 4), np.percentile(light[layer], 97)
            rank = np.clip((light - low) / max(1e-3, high - low), 0, 1)
        colour = np.zeros((64, 64, 3))
        for k, owner in enumerate(owners):
            if owner is None:
                continue
            sel = layer & (index == k)
            if not sel.any():
                continue
            kind, data = scene[k][2], scene[k][3]
            if kind == "ellipse":
                length, radius = 2.0 * data[1], data[2]
            else:
                length = max(1.0, float(np.linalg.norm(np.asarray(data[1]) - np.asarray(data[0]))))
                radius = (data[2] + data[3]) / 2
            px = {"t": det["t"][sel], "s": det["s"][sel], "edge": det["edge"][sel], "normal": det["normal"][sel],
                  "length": length, "radius": radius}
            names, shift = self.paint(owner, px, way)
            shift = np.broadcast_to(np.asarray(shift, float), px["t"].shape)
            names = np.broadcast_to(np.asarray(names, dtype=object), px["t"].shape)
            ys, xs = np.nonzero(sel)
            shade = rank[sel]
            glint = shade > 0.965
            for ramp_name in set(names.tolist()):
                pick = names == ramp_name
                ramp = self.ramps[ramp_name]
                top = len(ramp) - 1
                # cel shading, as the official plates: a shadow, a body and a light tone per piece, the shifts of
                # the patterns on top
                m = self.middle if ramp_name == "main" else 2.6
                if self.mat["kind"] == "chrome" and ramp_name in ("main", "tasset"):
                    m = min(m, 2.2)
                band = np.where(shade[pick] < 0.3, m - 1.6, np.where(shade[pick] < 0.72, m, m + 1.2))
                level = np.clip(np.round(band * top / 5 + shift[pick]), 0, top)
                c = ramp[level.astype(int)]
                g = glint[pick] & (shift[pick] >= 0)
                c[g] = lighter(ramp[-1:], 0.55)[0]
                # the edges that face the light shine in the item's own highlight (the magic plate armor's
                # white-cyan rims); on chrome every lit edge, on other metals only the brightest
                if ramp_name in ("main", "tasset", "trim"):
                    nrm = px["normal"][pick]
                    facing = nrm[:, :2] @ unit(self.body.item_light[:2])
                    rim_at = 0.72 if self.mat["kind"] == "chrome" else 0.86
                    rim = (px["edge"][pick] > rim_at) & (facing > (0.15 if self.mat["kind"] == "chrome" else 0.45))
                    rim &= shift[pick] > -0.5
                    if rim.any():
                        hi = self.ramps["hi"]
                        c[rim] = hi[np.clip(np.round(shade[pick][rim] * 5), 0, 5).astype(int)]
                colour[ys[pick], xs[pick]] = c
        # the cuirass covers the chest the body shows: the skin of the shirt's place not reached gets the nearest plate
        shirt = (base["zones"] == 2) & base["alpha"] & ~base["dark"] & ~layer
        if shirt.any() and layer.any():
            _, (iy, ix) = ndimage.distance_transform_edt(~layer, return_indices=True)
            near_enough = ndimage.distance_transform_edt(~layer) <= 2.0
            fill = shirt & near_enough
            colour[fill] = colour[iy[fill], ix[fill]]
            index = np.where(fill, index[iy, ix], index)
            layer = layer | fill
        # pinholes: gaps of one or two pixels enclosed by the armour take the nearest plate's colour
        holes = ndimage.binary_fill_holes(layer) & ~layer
        if holes.any():
            lab, n = ndimage.label(holes)
            small = np.isin(lab, 1 + np.nonzero(ndimage.sum(holes, lab, range(1, n + 1)) <= 2)[0])
            if small.any():
                _, (iy, ix) = ndimage.distance_transform_edt(~layer, return_indices=True)
                colour[small] = colour[iy[small], ix[small]]
                index = np.where(small, index[iy, ix], index)
                layer = layer | small
        out = np.zeros((64, 64, 4), np.uint8)
        out[layer, :3] = np.clip(colour[layer], 0, 255)
        out[layer, 3] = 255
        # seams: a piece's pixel next to a piece in front of it darkens; the armour's edge on bare skin darkens
        ids = np.where(layer, index, -1)
        seam = np.zeros((64, 64), bool)
        skin = base["alpha"] & ~base["dark"]
        for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            other = np.roll(np.roll(ids, dy, 0), dx, 1)
            seam |= layer & (other > ids) & (other >= 0) & (owners_of(owners, other) != owners_of(owners, ids))
            seam |= layer & (other < 0) & np.roll(np.roll(skin, dy, 0), dx, 1)
        out[seam, :3] = (out[seam, :3].astype(np.float32) * 0.42).astype(np.uint8)
        # Tibia's outline where the armour meets the ground
        ring = ndimage.binary_dilation(layer, structure=np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]])) & ~layer
        outline = ring & ~skin
        out[outline] = (0, 0, 0, 255)
        return out


def owners_of(owners, ids):
    """the piece name of every index (pieces of one name: one plate)"""
    names = np.array([(o or "")[:-1] if o and o[-1].isdigit() else (o or "") for o in owners] + [""], dtype=object)
    return names[np.where(ids >= 0, ids, len(owners))]


PLATE_WORDS = ("plate", "armor", "armour", "cuirass", "breastplate", "mail")
NOT_PLATE = ("robe", "dress", "coat", "cape", "cloak", "mantle", "shirt", "tunic", "leather", "studded", "chain",
             "scale", "fur", "hide", "jacket", "doublet", "apron", "gown", "kimono", "toga", "harness", "bracer")


def choose_plate(sprites, entry, pal=None):
    """the modelled harness for a plate armour (by its name), None for anything else"""
    if entry.get("slot") != "body":
        return None
    name = entry["name"]
    if words(name, *NOT_PLATE) or not words(name, *PLATE_WORDS):
        return None
    return Plate3D(sprites, entry, pal)


# ------------------------------------------------------------------ the showcase

def showcase(sprites, ids, out_path, compare=True):
    """for each item: icon, then S E N W standing, walking south phases 2 and 6, mounted south and north; under it
    the layer the slot module draws today"""
    from PIL import Image, ImageDraw, ImageFont
    from outfit_parts import colourize
    from paperdoll_kit import catalog, make
    body = body_of(sprites)
    entries = {e["id"]: e for e in catalog(sprites, "/home/user/brevesotserv/data/items/items.xml")}
    frames = [(2, False, 0, False), (1, False, 0, False), (0, False, 0, False), (3, False, 0, False),
              (2, True, 2, False), (2, True, 6, False), (2, False, 0, True), (0, False, 0, True)]
    z, crop = 5, 46
    cell = crop * z
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 16)
    except OSError:
        font = ImageFont.load_default()
    rows = []
    for item_id in ids:
        entry = entries.get(item_id)
        if entry is None:
            continue
        rows.append(("%d %s: modelled" % (item_id, entry["name"]), Plate3D(sprites, entry), entry))
        if compare:
            rows.append(("%d %s: today" % (item_id, entry["name"]), make(sprites, entry), entry))
    sheet = Image.new("RGB", (cell * (len(frames) + 1), len(rows) * (cell + 22)), (88, 120, 60))
    draw = ImageDraw.Draw(sheet)
    for r, (title, item, entry) in enumerate(rows):
        y = r * (cell + 22)
        draw.text((6, y + 2), title, fill=(255, 235, 150), font=font)
        ic = icon(sprites, entry["id"])
        ic = ic.resize((ic.width * 6, ic.height * 6), Image.NEAREST)
        sheet.paste(ic, (8, y + 30), ic)
        for c, f in enumerate(frames):
            import paperdoll
            layer = item.frame(f) if hasattr(item, "frame") else paperdoll.draw_item(body, item, f)
            b = body.base(f)
            fig = colourize(Image.fromarray(b["picture"]), Image.fromarray(b["mask"]), (78, 69, 58, 76))
            im = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
            im.alpha_composite(fig)
            im.alpha_composite(Image.fromarray(layer))
            im = im.crop((64 - crop, 64 - crop, 64, 64)).resize((cell, cell), Image.NEAREST)
            sheet.paste(im, ((c + 1) * cell, y + 22), im)
    sheet.save(out_path)
    return sheet.size


if __name__ == "__main__":
    sys.path.insert(0, sys.argv[2])
    from tibia_sprites import TibiaSprites
    sprites = TibiaSprites(sys.argv[1], sys.argv[2])
    ids = [int(x) for x in sys.argv[4].split(",")] if len(sys.argv) > 4 else [3366]
    os.makedirs(sys.argv[3], exist_ok=True)
    print(showcase(sprites, ids, os.path.join(sys.argv[3], "showcase.png")))
