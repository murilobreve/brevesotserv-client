# Paper doll x5 "seams": full sets as the client draws them, and a post-process per slot for what breaks
# between layers (see process()).
#
#   python paperdoll_x5_seams.py <out dir> [set,set,...]   the 10 classic sets dressed, every way, walking and
#       mounted: before (live), after process(), after process() with the per-way order proposal (WAY_PRIORITY)
#
# The client (src/client/creature.cpp, paperdoll.cpp): the layers are kept in priority order (legs 1 < feet 2 <
# body 3 < head 4 < shield 5 < weapon 6); first the layers whose way says "behind" (onTop false) in that order,
# then the body (look 3200), then every other layer in that order.
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
S = "/tmp/claude-0/-home-user/982a56b6-c70a-5d10-ad60-91d56c2c99f2/scratchpad"
THINGS = "/home/user/brevesotserv-client/data/things/1525"
ITEMS_XML = "/home/user/brevesotserv/data/items/items.xml"

# the 10 classic sets of pd/molds/blind.py, with a weapon and a shield each (0: none)
SETS = [("Placas", (3351, 3357, 3557, 3554, 3264, 3409)), ("Couro", (3355, 3361, 3559, 3552, 3277, 3412)),
        ("Demonio", (3387, 3388, 3389, 3079, 7407, 3420)), ("Dragao", (3400, 3386, 3363, 10201, 3302, 3416)),
        ("Dourado", (3365, 3360, 3364, 3555, 3286, 3428)), ("Mago", (3573, 7991, 645, 3549, 3074, 0)),
        ("Coroa", (3385, 3381, 3382, 10323, 3266, 3409)), ("Cavaleiro", (3369, 3370, 3371, 3554, 3264, 3428)),
        ("Anao", (3396, 3397, 3398, 7457, 3266, 3412)), ("Zaoan", (10385, 10384, 10387, 10386, 3350, 0))]
PRIORITY = {"legs": 1, "feet": 2, "body": 3, "head": 4, "shield": 5, "weapon": 6}
COLOURS = (78, 69, 58, 76)


# ------------------------------------------------------------------ the full set renderer

def live_layer(sprites, body, entry):
    """an entry's 72 frames as the pack has them (paperdoll_all.render) and the ways it is drawn behind"""
    import paperdoll
    import paperdoll_all as A
    from outfit_parts import FRAMES
    from paperdoll_kit import make
    item = make(sprites, entry)
    if A.is_carried(item):
        frames = {f: item.frame(f) for f in FRAMES}
    else:
        frames = {f: paperdoll.draw_item(body, item, f) for f in FRAMES}
    if entry["slot"] == "shield":
        from paperdoll_v4_stylepass import stylise
        frames = stylise(frames, "shield", {f: body.base(f)["picture"] for f in FRAMES})
    return frames, A.behind_ways(item, entry["slot"])


def naked(body, frame):
    from outfit_parts import colourize
    base = body.base(frame)
    return np.array(colourize(Image.fromarray(base["picture"]), Image.fromarray(base["mask"]), COLOURS))


# the compositing proposal: facing west the shield is on the near arm (the left arm faces the viewer) and the weapon on
# the back, which the client draws over the body facing west (BEHIND of paperdoll_carried): the shield goes over it
WAY_PRIORITY = {3: {"shield": 7}}


def dressed(body, layers, frame, per_way=None):
    """the body wearing every layer, as the client draws them: layers = [(slot, frames, behind ways)];
    per_way = {way: {slot: priority}} overrides the priority in some ways (WAY_PRIORITY: the proposal)"""
    over = (per_way or {}).get(frame[0], {})
    order = sorted(layers, key=lambda layer: over.get(layer[0], PRIORITY[layer[0]]))
    out = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    for slot, frames, behind in order:
        if frame[0] in behind:
            out.alpha_composite(Image.fromarray(frames[frame]))
    out.alpha_composite(Image.fromarray(naked(body, frame)))
    for slot, frames, behind in order:
        if frame[0] not in behind:
            out.alpha_composite(Image.fromarray(frames[frame]))
    return np.array(out)


def seam_report(body, layers, frame, masks=False):
    """what breaks between layers in one dressed frame, in pixels:
    noline  a layer's pixel on the figure's silhouette that is not dark (Tibia outlines every figure)
    gap     the naked body showing (not its outline) between two worn layers (within 2 px of both)
    hair    the body's hair showing next to the helmet (worn: a closed helmet should hide it)"""
    from scipy import ndimage
    order = sorted(layers, key=lambda layer: PRIORITY[layer[0]])
    alpha = np.zeros((64, 64), bool)
    owner = np.full((64, 64), -1)
    seq = [(k, l) for k, l in enumerate(order) if frame[0] in l[2]] + [(-1, None)] + \
          [(k, l) for k, l in enumerate(order) if frame[0] not in l[2]]
    base = body.base(frame)
    for k, l in seq:
        a = base["alpha"] if l is None else l[1][frame][..., 3] > 0
        owner[a] = k
        alpha |= a
    pic = dressed(body, layers, frame)
    lum = 0.299 * pic[..., 0] + 0.587 * pic[..., 1] + 0.114 * pic[..., 2]
    bg = ~alpha
    rim = alpha & ndimage.binary_dilation(bg, np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], bool))
    noline_m = rim & (owner >= 0) & (lum > 64)
    noline = int(noline_m.sum())
    near = {}
    for k, l in enumerate(order):
        if l[0] in ("head", "body", "legs", "feet"):
            near[l[0]] = ndimage.binary_dilation(l[1][frame][..., 3] > 0, np.ones((5, 5), bool))
    body_vis = (owner == -1) & ~base["dark"] & (base["zones"] >= 2) & (base["zones"] <= 4)
    body_vis &= _shapes(base, "torso", "hips", "_thigh", "_shin", "_foot")  # bare arms are a design, not a gap
    hits = sum(near.values()) if near else np.zeros((64, 64))
    gap_m = body_vis & (np.asarray(hits) >= 2)
    gap = int(gap_m.sum())
    from outfit_parts import mask_labels
    hair_px = (owner == -1) & (mask_labels(Image.fromarray(base["mask"])) == 1) & ~base["dark"]
    hair_m = hair_px & near["head"] if "head" in near else np.zeros((64, 64), bool)
    hair = int(hair_m.sum())
    if masks:
        return {"noline": noline_m, "gap": gap_m, "hair": hair_m}
    return {"noline": noline, "gap": gap, "hair": hair}


# ------------------------------------------------------------------ the seams post-process

WORN = ("head", "body", "legs", "feet")
# the headgear kinds (paperdoll_molds.kind_of) that cover the whole top of the head: no hair shows under them
FULL_HELMETS = ("closed", "horned", "demon", "dragon", "golden", "winged", "skull", "animal", "pumpkin", "hood")
# the ones the hair may peek out of a little (a hat, a cap, an open helmet): only the hair touching them goes
RIM_HELMETS = ("open", "hat", "brim", "cap", "turban", "pirate", "jester", "santa", "mask")
LINE = 60  # luma under which a pixel is a drawn line (outline, crease)
FOUR = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], bool)


def _luma(a):
    a = np.asarray(a, np.float32)
    return 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]


def _shapes(base, *names):
    index = [i for i, n in enumerate(base["names"]) if n in names or any(n.endswith(x) for x in names)]
    return np.isin(base["nearest"], index)


def _outline_colour(base):
    from scipy import ndimage
    edge = base["alpha"] & ~ndimage.binary_erosion(base["alpha"])
    sel = edge & base["dark"]
    return np.median(base["picture"][sel][:, :3], axis=0) if sel.any() else np.array([0, 0, 0])


def extend(layer, base, region, reach, min_share, fallback=None):
    """the layer grown over the body's pixels of `region` it leaves bare (a gap between two pieces), when it already
    covers at least `min_share` of that region and only within `reach` pixels of it: the colour of its nearest own
    pixel, shaded by the body's own light; the body's drawn lines in it in a dark tone of that colour, its outline as
    it is (the layer then closes the region itself, whatever is under it)"""
    from scipy import ndimage
    alpha = layer[..., 3] > 0
    region = region & base["alpha"]
    if region.sum() < 4:
        return layer
    if (alpha & region).sum() < min_share * region.sum():
        if fallback is None:
            return layer
        layer = np.zeros_like(layer)  # (a sliver: drawn anew in the layer's colour)
        alpha = layer[..., 3] > 0
    lum = _luma(layer[..., :3])
    # its own colour: not its outline (the darkest pixels; a dark item's darker half is still colour)
    floor = min(LINE, max(24.0, np.percentile(lum[alpha], 30))) if alpha.any() else LINE
    source = alpha & (lum >= floor)
    if source.sum() < 3:
        if fallback is None:
            return layer
        source = None
    if source is None:
        dist = np.where(region, 0.0, 99.0)
        iy, ix = np.mgrid[0:64, 0:64]
    else:
        dist, (iy, ix) = ndimage.distance_transform_edt(~source, return_indices=True)
    want = region & ~alpha & (dist <= reach)
    # only what is connected to the layer through the region (not the other leg's foot across a gap)
    if alpha.any():
        want = ndimage.binary_propagation(alpha & region, mask=want | (alpha & region)) & want
    if not want.any():
        return layer
    out = layer.copy()
    pic = base["picture"].astype(np.float32)
    blum = _luma(pic[..., :3])
    edge = base["alpha"] & ~ndimage.binary_erosion(base["alpha"])
    ys, xs = np.nonzero(want)
    sy, sx = iy[ys, xs], ix[ys, xs]
    ratio = np.ones(len(ys), np.float32)
    if source is None:
        # no pixel of its own near: its colour (fallback, over all its frames) shaded as the body is lit there
        colour = np.tile(np.asarray(fallback, np.float32), (len(ys), 1))
        lit = blum[ys, xs] >= LINE
        if lit.any():
            ratio[lit] = np.clip(blum[ys, xs][lit] / np.median(blum[ys, xs][lit]), 0.75, 1.25)
    else:
        colour = layer[sy, sx, :3].astype(np.float32)
        ok = (blum[sy, sx] >= LINE) & (blum[ys, xs] >= LINE)
        ratio[ok] = np.clip(blum[ys, xs][ok] / blum[sy, sx][ok], 0.8, 1.2)
    colour = colour * ratio[:, None]
    line = base["dark"][ys, xs]
    colour[line] = colour[line] * 0.45
    rim = edge[ys, xs]
    colour[rim] = pic[ys, xs][rim][:, :3]
    out[ys, xs, :3] = np.clip(colour, 0, 255).astype(np.uint8)
    out[ys, xs, 3] = 255
    return out


def outline(layer, base, colour):
    """Tibia outlines every figure: where the layer's own colour meets the background (outside the body), a dark
    pixel outside it"""
    from scipy import ndimage
    alpha = layer[..., 3] > 0
    lit = alpha & (_luma(layer[..., :3]) > 64)
    want = ndimage.binary_dilation(lit, FOUR) & ~alpha & ~base["alpha"]
    if not want.any():
        return layer
    out = layer.copy()
    out[want, :3] = colour
    out[want, 3] = 255
    return out


def hair_cover(layer, base, kind):
    """the body's hair left showing around a helmet, covered by the helmet (its nearest colour): all of it for a
    helmet that covers the head, the hair touching it for a hat or an open helmet"""
    from scipy import ndimage
    from outfit_parts import mask_labels
    if kind not in FULL_HELMETS + RIM_HELMETS:
        return layer
    alpha = layer[..., 3] > 0
    if alpha.sum() < 12:
        return layer
    hair = (mask_labels(Image.fromarray(base["mask"])) == 1) & ~alpha
    hair &= ~base["dark"] & ~base["face"]
    if kind in RIM_HELMETS:
        hair &= ndimage.binary_dilation(alpha, np.ones((3, 3), bool))
    return extend(layer, base, hair | (alpha & ~hair), 6 if kind in FULL_HELMETS else 1, 0.0)


# where a worn layer's cut meets the next piece of the body: the Citizen's zones on the other side of its edge
HEM_ZONES = {"head": (2,), "body": (3,), "legs": (2, 4), "feet": (3,)}
HEM = 0.62  # the hem's shade of the layer's colour
HEMS = os.environ.get("SEAMS_HEMS", "1") == "1"


def hem(layer, base, zones):
    """a layer cut where the body goes on in another piece (an armour's waist, a boot's top, trousers at the
    waist and ankle, a helmet's neck) ends in a line of its own colour, darker, as Tibia's clothes end: the edge
    pixels facing that piece of the body, not already dark"""
    from scipy import ndimage
    alpha = layer[..., 3] > 0
    lum = _luma(layer[..., :3])
    other = ~alpha & base["alpha"] & np.isin(base["zones"], zones)
    edge = alpha & ndimage.binary_dilation(other, FOUR) & (lum >= LINE)
    # not the tips of thin parts (a strap, a horn): only an edge the layer is at least 2 px thick behind
    edge &= ndimage.binary_erosion(alpha, FOUR, border_value=1) | ndimage.binary_dilation(
        ndimage.binary_erosion(alpha, FOUR, border_value=1), FOUR)
    if not edge.any():
        return layer
    out = layer.copy()
    out[edge, :3] = (out[edge, :3].astype(np.float32) * HEM).astype(np.uint8)
    return out


def process(frames, entry, body):
    """the seams of one layer (post-process): it closes the gaps it leaves with the next pieces of the body
    (trousers to the boot, boots over the whole foot, armour over the whole trunk), hides the hair under a helmet and
    outlines what it puts outside the body"""
    import paperdoll_molds as M
    slot = entry["slot"]
    kind = M.kind_of(entry) if slot in WORN else None
    fallback = None
    if slot == "feet":
        px = np.concatenate([a[(a[..., 3] > 0)][:, :3] for a in frames.values()] + [np.zeros((0, 3), np.uint8)])
        px = px[_luma(px) >= 30] if len(px) else px
        if len(px) >= 12:
            # its tinted pixels (the item's colour) rather than baked greys, when it has some
            chroma = px.max(1).astype(int) - px.min(1)
            tinted = px[chroma >= 24]
            fallback = np.median(tinted if len(tinted) >= 12 else px, axis=0)
    out = {}
    for f, layer in frames.items():
        base = body.base(f)
        if layer[..., 3].max() == 0 and not (slot == "feet" and fallback is not None):
            out[f] = layer
            continue
        lay = layer
        zones = base["zones"]
        if slot == "legs" and kind != "skirt":
            lay = extend(lay, base, (zones == 3) & _shapes(base, "_thigh", "_shin", "hips"), 8, 0.35)
        elif slot == "feet":
            lay = extend(lay, base, zones == 4, 4, 0.1, fallback)
        elif slot == "body":
            lay = extend(lay, base, (zones == 2) & _shapes(base, "torso", "hips"), 4, 0.4)
        elif slot == "head":
            lay = hair_cover(lay, base, kind)
        if slot in HEM_ZONES and HEMS:
            lay = hem(lay, base, HEM_ZONES[slot])
        lay = outline(lay, base, _outline_colour(base))
        out[f] = lay
    return out


# ------------------------------------------------------------------ sheets

SHEET_FRAMES = [(2, False, 0, False), (1, False, 0, False), (0, False, 0, False), (3, False, 0, False),
                (2, True, 2, False), (1, True, 5, False), (0, True, 6, False), (3, True, 3, False),
                (1, False, 0, True), (2, False, 0, True)]


def main():
    out_dir = sys.argv[1]
    os.makedirs(out_dir, exist_ok=True)
    sys.path.insert(0, HERE)
    import paperdoll_all as A
    from paperdoll_kit import catalog
    A._init(THINGS, S + "/mapper", os.path.join(HERE, "tibia-body.json"))
    sprites, body = A._state["sprites"], A._state["body"]
    cat = {e["id"]: e for e in catalog(sprites, ITEMS_XML)}
    which = [s for s in SETS if len(sys.argv) < 3 or s[0] in sys.argv[2].split(",")]
    z, crop = 3, 46
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 14)
    rowh = crop * z
    per = 5
    for part in range(0, len(which), per):
        sets = which[part:part + per]
        sh = Image.new("RGB", (len(SHEET_FRAMES) * crop * z + 70, len(sets) * (3 * rowh + 26)), (88, 120, 60))
        d = ImageDraw.Draw(sh)
        for k, (name, ids) in enumerate(sets):
            before, after = [], []
            for i in ids:
                if not i:
                    continue
                e = cat[i]
                frames, behind = live_layer(sprites, body, e)
                before.append((e["slot"], frames, behind))
                after.append((e["slot"], process(dict(frames), e, body), behind))
            y0 = k * (3 * rowh + 26)
            d.text((6, y0 + 4), name + "  " + " ".join(str(i) for i in ids if i), fill=(255, 255, 255), font=font)
            for r, (label, layers, pw) in enumerate((("antes", before, None), ("depois", after, None),
                                                     ("+ordem", after, WAY_PRIORITY))):
                d.text((4, y0 + 24 + r * rowh + rowh // 2 - 8), label, fill=(255, 230, 120), font=font)
                for j, f in enumerate(SHEET_FRAMES):
                    ys, xs = np.nonzero(body.base(f)["alpha"])
                    cy, cx = int(ys.mean()) + 2, int(xs.mean()) + 2
                    box = (cx - crop // 2, cy - crop // 2, cx + crop - crop // 2, cy + crop - crop // 2)
                    pic = Image.fromarray(dressed(body, layers, f, pw)).crop(box)
                    pic = pic.resize((crop * z, crop * z), Image.NEAREST)
                    sh.paste(pic, (70 + j * crop * z, y0 + 22 + r * rowh), pic)
        path = os.path.join(out_dir, "sets_%d.png" % (part // per + 1))
        sh.save(path)
        print("ok", path)


if __name__ == "__main__":
    main()
