# Paper doll layers from an example picture: an image model (or an artist) draws the bare body 3200 wearing a set in
# its four standing frames; this turns that picture into the set's layers, every one of its 72 frames.
#
#   python paperdoll_example.py <things dir> <pb2 dir> <example.png> <out dir> --pack ../../data/things/custom \
#       --items "golden armor=body,golden legs=legs,golden boots=feet" [--area x0,y0,x1,y1] [--write]
#
# The example: four figures side by side in the order south, east, north, west, on a #FF00FF ground (`--area`: the
# magenta rectangle, when the picture is a screenshot with a frame around it), each the body 3200 as the references
# of the paper doll pack show it (64x64 frames, any zoom; a screenshot may resample it).
#
#   1. register: each figure is matched to the body's standing frame of its way: the scale and offset under which
#      the body's head (hair and face, which the set does not cover) has the figure's colours and the figure's
#      silhouette best covers the body's (an image model rarely keeps the reference's size: each way is fitted
#      on its own);
#   2. sample: every game pixel is the mode of its cell (the middle of it, not a blend), magenta is empty;
#   3. clean: what differs from the body is the set: the example's metal (anything but the hair, the face, the skin
#      and the white of the hair) and the dark pixels around it; pale feet are the boots (an image model draws them
#      skin coloured at times); holes filled, specks dropped; the colours quantized to a palette of the example's
#      own metal (k-means, PALETTE tones) and Tibia's black outline: black on the piece's edge where it meets the
#      ground, the darkest metal tone for the lines inside;
#   4. split: each pixel goes to the item of the body part under it, by the official Citizen's colour mask (red
#      torso and arms: the body slot, green legs, blue feet; the body 3200 is the Citizen turned to skin, frame by
#      frame), a pixel off the body to the nearest part;
#   5. carry: the 4 standing frames to all 72 (paperdoll_x5_flow's learnt motion: each pixel rides its bone of the
#      puppet fitted in tibia-body.json, corrected by what official outfits do); the tears the motion leaves are
#      closed with the item's current layer in the pack (a fitted mould, right in every pose, mounted too) within
#      2 pixels of the carried picture, specks and one pixel spikes dropped, the outline drawn again; the mounted
#      walk is carried from the mounted rest frame (each part along its bone), so the rider does not flicker.
#
# Writes in <out dir>: registration.json, the four sampled frames (with the body's outline over them, and cleaned), the set and each item on the body
# (4 ways at 4x on magenta, beside the example), the 72 frames (contact sheet), the walk (gif) and layers.npz (each
# item's 72 frames, FRAMES order). With --write:
# the layers in paperdoll_drawn.npz (here: paperdoll_all.py draws these items from it from then on) and in the pack,
# in place of the items' current looks (pack_outfits.replace_outfits: new sheets, nothing else touched); the looks
# are the client table's (modules/game_paperdolls/equipment_layers.lua), so neither table changes.
import argparse
import colorsys
import json
import os
import re
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

from body_puppet import render
from outfit_parts import BODY as L_BODY, FEET as L_FEET, FRAMES, LEGS as L_LEGS, mask_labels
from tibia_sprites import TibiaSprites

HERE = os.path.dirname(os.path.abspath(__file__))
CLIENT = os.path.abspath(os.path.join(HERE, "..", ".."))
DRAWN = os.path.join(HERE, "paperdoll_drawn.npz")
BODY_LOOK = 3200
CITIZEN = 128
ORDER = [2, 1, 0, 3]  # the example's order: south, east, north, west
INK = np.array([6, 2, 1])  # the body's own outline colour
PALETTE = 9  # tones of the example's metal
REACH = 2  # how far (pixels) from the carried picture the current layer closes its tears
SLOT_PART = {"body": L_BODY, "legs": L_LEGS, "feet": L_FEET}
SLOT_FLOW = {"body": "body", "legs": "legs", "feet": "feet"}
PRIORITY = {"legs": 1, "feet": 2, "body": 3}  # paperdoll_kit.PRIORITY: the order the client draws them in


def zoom(a, k):
    return np.repeat(np.repeat(a, k, 0), k, 1)


def frame(sprites, look, f, addon=0, layer=0):
    d, moving, phase, mounted = f
    p = sprites.outfit_frame(look, d, phase, addon, mounted, layer, moving)
    return np.array(p if p is not None else Image.new("RGBA", (64, 64), (0, 0, 0, 0)))


def looks_by_name(lua):
    out = {}
    for m in re.finditer(r'\{ look = (\d+), name = "([^"]+)"', open(lua, encoding="latin-1").read()):
        out.setdefault(m.group(2), int(m.group(1)))
    return out


# ------------------------------------------------------------------ 1. register, 2. sample

class Example:
    def __init__(self, path, area):
        self.shot = np.array(Image.open(path).convert("RGB")).astype(np.float32)
        h, w = self.shot.shape[:2]
        self.area = area or (0, 0, w, h)
        r, g, b = self.shot[..., 0], self.shot[..., 1], self.shot[..., 2]
        self.magenta = (r > 150) & (g < 110) & (b > 150) & (r - g > 90) & (b - g > 90)
        self.valid = np.zeros((h, w), bool)
        x0, y0, x1, y1 = self.area
        self.valid[y0:y1, x0:x1] = True

    def sample_at(self, img, X, Y):
        """bilinear; points outside the picture are not ok"""
        h, w = img.shape[:2]
        ok = (X >= 0) & (X <= w - 1.001) & (Y >= 0) & (Y <= h - 1.001)
        X, Y = np.clip(X, 0, w - 1.001), np.clip(Y, 0, h - 1.001)
        x0, y0 = np.floor(X).astype(int), np.floor(Y).astype(int)
        fx, fy = X - x0, Y - y0
        if img.ndim == 3:
            fx, fy = fx[..., None], fy[..., None]
        v = (img[y0, x0] * (1 - fx) * (1 - fy) + img[y0, x0 + 1] * fx * (1 - fy)
             + img[y0 + 1, x0] * (1 - fx) * fy + img[y0 + 1, x0 + 1] * fx * fy)
        return v, ok

    def register(self, k, body, head):
        """scale s and offset o (screen = o + s * game) of the k-th figure on the body's frame"""
        alpha = body[..., 3] > 0
        ring = ndimage.binary_dilation(head, iterations=2) & ~alpha
        hy, hx = np.nonzero(head)
        ry, rx = np.nonzero(ring)
        colour = body[hy, hx, :3].astype(np.float32)
        gy, gx = [a.ravel() for a in np.mgrid[0:64, 0:64]]
        silhouette = ndimage.binary_dilation(alpha, iterations=1).ravel()
        filled = (~self.magenta).astype(np.float32)
        magenta = self.magenta.astype(np.float32)
        x0, y0, x1, y1 = self.area

        def cost(s, ox, oy):
            v, ok = self.sample_at(self.shot, ox + s * (hx + 0.5), oy + s * (hy + 0.5))
            if ok.mean() < 0.9:
                return 1e9
            c = np.abs(v - colour).sum(1)[ok].mean()
            m, ok = self.sample_at(magenta, ox + s * (rx + 0.5), oy + s * (ry + 0.5))
            c += 120 * (1 - m[ok]).mean()
            X, Y = ox + s * (gx + 0.5), oy + s * (gy + 0.5)
            seen = (X >= x0 + 1) & (X <= x1 - 2) & (Y >= y0 + 1) & (Y <= y1 - 1.5)
            f, _ = self.sample_at(filled, X, Y)
            fig = (f > 0.5) & seen
            sil = silhouette & seen
            iou = (fig & sil).sum() / max(1, (fig | sil).sum())
            return c + 500 * (1 - iou)

        nominal = (x1 - x0) / 256.0
        guess = x0 + k * (x1 - x0) / 4.0
        best = (1e18, 0, 0, 0)
        for s in np.arange(nominal * 0.96, nominal * 1.2, nominal * 0.01):
            for ox in np.arange(guess - 12 * nominal, guess + 6 * nominal, 2.0):
                for oy in np.arange(y1 - 64 * s - 12 * nominal, y1 - 64 * s + 4 * nominal, 2.0):
                    c = cost(s, ox, oy)
                    if c < best[0]:
                        best = (c, s, ox, oy)
        _, s0, ox0, oy0 = best
        for s in np.arange(s0 - 0.05, s0 + 0.051, 0.01):
            for ox in np.arange(ox0 - 2.5, ox0 + 2.51, 0.5):
                for oy in np.arange(oy0 - 2.5, oy0 + 2.51, 0.5):
                    c = cost(s, ox, oy)
                    if c < best[0]:
                        best = (c, s, ox, oy)
        c, s, ox, oy = best
        v, ok = self.sample_at(self.shot, ox + s * (hx + 0.5), oy + s * (hy + 0.5))
        return {"s": float(s), "ox": float(ox), "oy": float(oy), "cost": float(c),
                "head_error": float(np.abs(v - colour).sum(1)[ok].mean() / 3)}

    def sample(self, reg):
        """the figure on the game grid: each pixel the mode of the middle of its cell, magenta empty; and the
        pixels whose cell is outside the picture or the area (unknown)"""
        s, ox, oy = reg["s"], reg["ox"], reg["oy"]
        shot = self.shot.astype(np.int32)
        h, w = shot.shape[:2]
        out = np.zeros((64, 64, 4), np.uint8)
        unknown = np.zeros((64, 64), bool)
        inset = 0.18 * s
        for y in range(64):
            for x in range(64):
                xs = np.arange(int(np.ceil(ox + s * x + inset)), int(np.floor(ox + s * (x + 1) - inset - 1)) + 1)
                ys = np.arange(int(np.ceil(oy + s * y + inset)), int(np.floor(oy + s * (y + 1) - inset - 1)) + 1)
                xs, ys = xs[(xs >= 0) & (xs < w)], ys[(ys >= 0) & (ys < h)]
                if not len(xs) or not len(ys) or self.valid[ys][:, xs].mean() < 0.5:
                    unknown[y, x] = True
                    continue
                ok = self.valid[ys][:, xs].ravel()
                block = shot[ys][:, xs].reshape(-1, 3)[ok]
                mag = self.magenta[ys][:, xs].ravel()[ok]
                if mag.mean() >= 0.5:
                    continue
                block = block[~mag]
                keys = block // 24
                keys = keys[:, 0] * 10000 + keys[:, 1] * 100 + keys[:, 2]
                values, counts = np.unique(keys, return_counts=True)
                c = np.median(block[keys == values[np.argmax(counts)]], 0)
                out[y, x] = (int(c[0]), int(c[1]), int(c[2]), 255)
        return out, unknown


# ------------------------------------------------------------------ 3. clean, 4. split

def classes(raw):
    rgb = raw[..., :3].astype(float)
    hsv = np.array([colorsys.rgb_to_hsv(*p) for p in (rgb.reshape(-1, 3) / 255.0)]).reshape(rgb.shape)
    h, s, v = hsv[..., 0] * 360, hsv[..., 1], hsv[..., 2]
    lum = rgb @ [0.299, 0.587, 0.114]
    opaque = raw[..., 3] > 0
    ink = opaque & (lum < 46)
    grey = opaque & ~ink & (s < 0.22)
    skin = opaque & ~ink & ~grey & (h < 45) & (s < 0.5) & (v > 0.5)
    vivid = opaque & ~ink & ~grey & ~skin & (s >= 0.5)
    # resampling leaves the ground's colour on the edges: dark ones are outline, the others nothing
    pinkish = opaque & ~ink & ~grey & ~skin & ((h >= 285) | (h <= 12)) & (rgb[..., 2] > rgb[..., 1] + 8)
    ink |= pinkish & (lum < 110)
    rest = opaque & ~ink & ~grey & ~skin & ~pinkish
    white = opaque & (rgb.sum(-1) > 560)
    return {"ink": ink, "grey": grey & ~white, "skin": skin, "vivid": vivid & ~pinkish, "metal": rest, "white": white}


def kmeans(x, k, iters=50):
    lum = x @ [0.299, 0.587, 0.114]
    order = np.argsort(lum)
    c = np.array([x[order[int((i + 0.5) / k * len(x))]] for i in range(k)], float)
    for _ in range(iters):
        lab = ((x[:, None, :] - c[None]) ** 2).sum(-1).argmin(1)
        for i in range(k):
            if (lab == i).any():
                c[i] = x[lab == i].mean(0)
    return np.rint(c[np.argsort(c @ [0.299, 0.587, 0.114])]).astype(int)


def clean(raw, cls, body, head, labels, tones):
    """the set's pixels of one standing frame, in the palette, with its outline"""
    balpha = body[..., 3] > 0
    metal = cls["metal"] & ~(head & ~cls["vivid"])
    metal |= cls["grey"] & ~ndimage.binary_dilation(head, iterations=1)
    metal |= cls["skin"] & ndimage.binary_dilation(labels == L_FEET, iterations=1)  # pale boots
    core = ndimage.binary_opening(metal, structure=np.ones((2, 2)))
    metal = core | (metal & ndimage.binary_dilation(core, iterations=1))
    lab, _ = ndimage.label(metal, structure=np.ones((3, 3)))
    metal &= np.bincount(lab.ravel())[lab] >= 6
    ink = cls["ink"]
    near_head = ndimage.binary_dilation(head & ~ink & ~metal, structure=np.ones((3, 3)))
    around = ndimage.convolve(metal.astype(int), np.ones((3, 3), int), mode="constant")
    outline = ink & (around > 0) & (~near_head | (around >= 4))
    out = np.zeros((64, 64, 4), np.uint8)
    d = ((raw[metal][:, None, :3].astype(float) - tones[None]) ** 2).sum(-1)
    out[metal, :3] = tones[d.argmin(-1)]
    out[outline, :3] = INK
    out[metal | outline, 3] = 255
    piece = out[..., 3] > 0
    for y, x in zip(*np.nonzero(ndimage.binary_fill_holes(piece) & ~piece)):
        nb = [tuple(out[yy, xx, :3]) for yy in range(y - 1, y + 2) for xx in range(x - 1, x + 2)
              if 0 <= yy < 64 and 0 <= xx < 64 and metal[yy, xx]]
        out[y, x, :3] = max(set(nb), key=nb.count) if nb else INK
        metal[y, x] = bool(nb)
        out[y, x, 3] = 255
    piece = out[..., 3] > 0
    grow = _touch(metal & ~ink) & ~piece & ~balpha  # a light edge on the ground gets its outline
    out[grow, :3] = INK
    out[grow, 3] = 255
    return inner_lines(out, tones)


def _touch(mask):
    pad = np.pad(mask, 1)
    return pad[:-2, 1:-1] | pad[2:, 1:-1] | pad[1:-1, :-2] | pad[1:-1, 2:]


def inner_lines(out, tones):
    """black only on the edge: dark pixels inside the piece take the darkest tone"""
    piece = out[..., 3] > 0
    pad = np.pad(piece, 1)
    inner = pad[:-2, 1:-1] & pad[2:, 1:-1] & pad[1:-1, :-2] & pad[1:-1, 2:]
    deep = inner & (out[..., :3].astype(int).sum(-1) < 40)
    out = out.copy()
    out[deep, :3] = tones[0]
    return out


def part_map(labels, slots):
    """for every pixel, the slot of the nearest body part among the items' (Citizen's mask)"""
    code = np.zeros((64, 64), int)
    for i, slot in enumerate(slots, 1):
        code[labels == SLOT_PART[slot]] = i
    _, (iy, ix) = ndimage.distance_transform_edt(code == 0, return_indices=True)
    return code[iy, ix]


# ------------------------------------------------------------------ 5. carry

def bone_map(src_f, dst_f, slot):
    """paperdoll_x5_flow.prior between any two frames: for each pixel of dst_f, the offset to the pixel of src_f
    it shows, each pixel riding its bone"""
    import paperdoll_x5_flow as flow
    from body_puppet import rasterize
    dst, src = flow._shapes(dst_f, slot), flow._shapes(src_f, slot)
    index = rasterize(dst, detail=True)["index"]
    _, (jy, jx) = ndimage.distance_transform_edt(index < 0, return_indices=True)
    own = index[jy, jx]
    gy, gx = np.mgrid[0:64, 0:64].astype(float) + 0.5
    sy, sx = gy.copy(), gx.copy()
    for i, shape in enumerate(dst):
        sel = own == i
        if sel.any():
            qy, qx = flow._bone_map(src[i], shape, gy, gx)
            sy[sel], sx[sel] = qy[sel], qx[sel]
    return np.stack([np.floor(sy) - (gy - 0.5), np.floor(sx) - (gx - 0.5)], -1).astype(np.int16)


def carry(src, current, body, off, tones):
    """one frame: src the picture it comes from, current the item's current layer in this frame (its fitted
    silhouette), body the body in this frame, off the map from this frame to src"""
    import paperdoll_x5_flow as flow
    s_alpha = src[..., 3] > 0
    s_ink = s_alpha & (src[..., :3].astype(float) @ [0.299, 0.587, 0.114] < 30)
    m_alpha = flow.warp(src, off)[..., 3] > 0
    c_alpha = current[..., 3] > 0
    b_alpha = body[..., 3] > 0
    shape = m_alpha | (c_alpha & ndimage.binary_dilation(m_alpha, iterations=REACH)
                       & ndimage.binary_dilation(b_alpha, iterations=1))
    shape &= ndimage.binary_dilation(b_alpha | c_alpha, iterations=2)  # nothing torn off the body
    shape = ndimage.binary_fill_holes(shape)
    shape &= ndimage.binary_opening(shape, structure=np.ones((2, 2))) | b_alpha  # no 1 pixel spikes off it
    for _ in range(2):  # nor whiskers
        nb = ndimage.convolve(shape.astype(int), np.ones((3, 3), int), mode="constant") - shape
        shape &= nb > 1
    lab, n = ndimage.label(shape, structure=np.ones((3, 3)))
    if n:
        shape &= np.bincount(lab.ravel())[lab] >= 6
    gy, gx = np.mgrid[0:64, 0:64]
    yy, xx = np.clip(gy + off[..., 0], 0, 63), np.clip(gx + off[..., 1], 0, 63)
    paint = s_alpha & ~s_ink if (s_alpha & ~s_ink).any() else s_alpha
    _, (ny, nx) = ndimage.distance_transform_edt(~paint, return_indices=True)
    ty = np.where(s_alpha[yy, xx], yy, ny[yy, xx])
    tx = np.where(s_alpha[yy, xx], xx, nx[yy, xx])
    out = np.zeros_like(src)
    out[shape] = src[ty[shape], tx[shape]]
    out[shape, 3] = 255
    out = inner_lines(out, tones)
    pad = np.pad(~shape & ~b_alpha, 1, constant_values=True)
    edge = shape & (pad[:-2, 1:-1] | pad[2:, 1:-1] | pad[1:-1, :-2] | pad[1:-1, 2:])
    out[edge, :3] = INK
    return out


def carry_all(standing, current, body_frames, slot, tones):
    """{way: standing picture} -> 72 frames (FRAMES order)"""
    import paperdoll_x5_flow as flow
    maps = flow.tables()[SLOT_FLOW[slot] + "_map"]
    frames = [None] * len(FRAMES)
    cache = {}
    # PackWriter's order (phase, mounted, way): standing and mounted rest come first
    for i in sorted(range(len(FRAMES)), key=lambda i: (FRAMES[i][1], FRAMES[i][2], FRAMES[i][3], FRAMES[i][0])):
        d, moving, phase, mounted = f = FRAMES[i]
        if not moving and not mounted:
            frames[i] = standing[d].copy()
            continue
        src, off = standing[d], maps[i]
        if mounted and moving:  # the mounted walk from the mounted rest: the rider does not flicker
            rest = (d, False, 0, True)
            src, off = frames[FRAMES.index(rest)], bone_map(rest, f, SLOT_FLOW[slot])
        key = (d, mounted, current[i].tobytes(), body_frames[i].tobytes())
        if key not in cache:
            cache[key] = carry(src, current[i], body_frames[i], off, tones)
        frames[i] = cache[key]
    return np.stack(frames)


# ------------------------------------------------------------------ previews

def on_body(body, layers, f, order, bg=(0, 0, 0, 0)):
    out = Image.new("RGBA", (64, 64), bg)
    out.alpha_composite(Image.fromarray(body))
    for name in order:
        out.alpha_composite(Image.fromarray(layers[name][FRAMES.index(f)]))
    return np.array(out)


def previews(out_dir, example, layers, order, pack_sprites):
    magenta = (255, 0, 255, 255)

    def strip(names, body=True):
        pics = []
        for d in ORDER:
            f = (d, False, 0, False)
            b = frame(pack_sprites, BODY_LOOK, f) if body else np.zeros((64, 64, 4), np.uint8)
            pics.append(zoom(on_body(b, layers, f, names, magenta), 4))
        return np.concatenate(pics, 1)

    sets = strip(order)
    Image.fromarray(sets).save(os.path.join(out_dir, "set_4dirs.png"))
    for name in order:
        Image.fromarray(np.concatenate([strip([name], False), strip([name])], 0)).save(
            os.path.join(out_dir, "layer_%s_4dirs.png" % name.replace(" ", "_")))
    x0, y0, x1, y1 = example.area
    ex = Image.fromarray(example.shot.astype(np.uint8)).crop((x0, y0, x1, y1))
    ex = ex.resize((1024, round((y1 - y0) * 1024 / (x1 - x0))), Image.NEAREST).convert("RGBA")
    both = Image.new("RGBA", (1024, ex.height + 264), (40, 40, 40, 255))
    both.paste(ex, (0, 0))
    both.paste(Image.fromarray(sets), (0, ex.height + 8))
    both.save(os.path.join(out_dir, "beside_example.png"))
    z, w = 3, 46
    crops = {False: (18, 18), True: (12, 12)}
    sheet = Image.new("RGBA", (9 * (w * z + 4), 8 * (w * z + 4)), (70, 92, 64, 255))
    gif = []
    for f in FRAMES:
        d, moving, phase, mounted = f
        x, y = crops[mounted]
        pic = Image.fromarray(on_body(frame(pack_sprites, BODY_LOOK, f), layers, f, order)).crop((x, y, x + w, y + w))
        sheet.alpha_composite(pic.resize((w * z, w * z), Image.NEAREST),
                              (((phase + 1) if moving else 0) * (w * z + 4) + 2,
                               ((4 if mounted else 0) + ORDER.index(d)) * (w * z + 4) + 2))
    sheet.save(os.path.join(out_dir, "set_72.png"))
    for mounted in (False, True):
        for phase in range(8):
            canvas = Image.new("RGBA", (1024, 256), (70, 92, 64, 255))
            for k, d in enumerate(ORDER):
                f = (d, True, phase, mounted)
                pic = Image.fromarray(on_body(frame(pack_sprites, BODY_LOOK, f), layers, f, order))
                canvas.alpha_composite(pic.resize((256, 256), Image.NEAREST), (k * 256, 0))
            gif.append(canvas.convert("P", palette=Image.ADAPTIVE, colors=255))
    gif[0].save(os.path.join(out_dir, "walk.gif"), save_all=True, append_images=gif[1:], duration=150, loop=0)


# ------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("things"), parser.add_argument("pb2"), parser.add_argument("example"), parser.add_argument("out")
    parser.add_argument("--pack", default=os.path.join(CLIENT, "data", "things", "custom"))
    parser.add_argument("--items", required=True, help='"name=slot,..." with slot body, legs or feet')
    parser.add_argument("--area", help="x0,y0,x1,y1: the magenta rectangle of the picture (default: all of it)")
    parser.add_argument("--client-lua", default=os.path.join(CLIENT, "modules", "game_paperdolls", "equipment_layers.lua"))
    parser.add_argument("--write", action="store_true", help="put the layers in paperdoll_drawn.npz and in the pack")
    args = parser.parse_args()
    os.makedirs(args.out, exist_ok=True)
    sys.path.insert(0, args.pb2)
    items = [tuple(part.strip().split("=")) for part in args.items.split(",")]
    slots = [slot for _, slot in items]
    names = [name for name, _ in items]
    looks = looks_by_name(args.client_lua)
    missing = [name for name in names if name not in looks]
    if missing:
        sys.exit("not in the client table: %s" % missing)
    official = TibiaSprites(args.things, args.pb2)
    pack = TibiaSprites(args.pack, args.pb2)
    from fit_body import target
    example = Example(args.example, tuple(int(v) for v in args.area.split(",")) if args.area else None)

    raws, report = {}, {}
    for k, d in enumerate(ORDER):
        f = (d, False, 0, False)
        body = frame(pack, BODY_LOOK, f)
        head = (target(official, CITIZEN, f) == 1) & (body[..., 3] > 0)
        report[d] = example.register(k, body, head)
        raws[d], unknown = example.sample(report[d])
        report[d]["unknown_on_body"] = int((unknown & (body[..., 3] > 0)).sum())
        print("way %d: scale %.3f, offset %.2f %.2f, head colour error %.1f, %d body pixels outside the picture"
              % (d, report[d]["s"], report[d]["ox"], report[d]["oy"], report[d]["head_error"], report[d]["unknown_on_body"]))
    cls = {d: classes(raws[d]) for d in ORDER}
    pool = np.concatenate([raws[d][cls[d]["metal"]][:, :3] for d in ORDER]).astype(float)
    tones = kmeans(pool[(pool @ [0.299, 0.587, 0.114]) >= 46], PALETTE)
    report["palette"] = ["#%02x%02x%02x" % tuple(c) for c in np.vstack([INK, tones])]
    print("palette", " ".join(report["palette"]))
    json.dump(report, open(os.path.join(args.out, "registration.json"), "w"), indent=1)

    standing = {name: {} for name in names}
    for d in ORDER:
        f = (d, False, 0, False)
        body = frame(pack, BODY_LOOK, f)
        labels = mask_labels(Image.fromarray(frame(official, CITIZEN, f, layer=1)))
        head = (target(official, CITIZEN, f) == 1) & (body[..., 3] > 0)
        piece = clean(raws[d], cls[d], body, head, labels, tones)
        near = part_map(labels, slots)
        for i, name in enumerate(names, 1):
            layer = piece.copy()
            layer[near != i] = 0
            standing[name][d] = layer
        raw = raws[d].copy()
        raw[raw[..., 3] == 0] = (255, 0, 255, 255)
        shown = piece.copy()
        shown[shown[..., 3] == 0] = (255, 0, 255, 255)
        fit = raw.copy()
        edge = (body[..., 3] > 0) & ~ndimage.binary_erosion(body[..., 3] > 0)
        fit[edge] = (0, 255, 255, 255)
        Image.fromarray(np.concatenate([zoom(a[24:, 24:], 8) for a in (raw, fit, shown)], 1)).save(
            os.path.join(args.out, "sampled_%d.png" % d))

    order = sorted(names, key=lambda name: PRIORITY[dict(items)[name]])
    body_frames = [frame(pack, BODY_LOOK, f) for f in FRAMES]
    layers = {}
    for name, slot in items:
        current = [frame(pack, looks[name], f, addon=1) for f in FRAMES]
        layers[name] = carry_all(standing[name], current, body_frames, slot, tones)
        print(name, "look", looks[name], "drawings", len({l.tobytes() for l in layers[name]}))
    previews(args.out, example, layers, order, pack)
    np.savez_compressed(os.path.join(args.out, "layers.npz"), **layers)

    if args.write:
        drawn = dict(np.load(DRAWN)) if os.path.exists(DRAWN) else {}
        drawn.update(layers)
        np.savez_compressed(DRAWN, **drawn)
        from pack_outfits import replace_outfits
        outfits = []
        for name in names:
            thing = pack.outfits[looks[name]]
            outfits.append({"id": looks[name], "name": thing.name, "layers": 1, "addon": True,
                            "frames": {f: (Image.fromarray(layers[name][i]),) for i, f in enumerate(FRAMES)}})
        print(replace_outfits(args.pack, args.pb2, outfits), "new sprites in", args.pack)


if __name__ == "__main__":
    main()
