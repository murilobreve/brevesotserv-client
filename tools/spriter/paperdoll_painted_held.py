"""Paper doll: held things and helmets that somebody painted over a sheet, read into the doll's pixels.

    python3 tools/spriter/paperdoll_painted_held.py [--pb2 <dir>] read <painted picture> <sheet.png> <places.json> [--key <name>]
                                                   [--pack <things dir>] [--row <n>]
        every thing of the sheet -> paperdoll_overpainted/<look>.png, from which paperdoll_wardrobe.py builds it
    python3 tools/spriter/paperdoll_painted_held.py [--pb2 <dir>] show <out.png> <look or name> ... [--scale 4]
        the things as they are now in the wardrobe: icon, painted pictures, standing, walking, riding, bare and dressed;
        --before draws what the engine draws without the painting in a second row

A sheet shows a pink mannequin in a few standing poses with grey things in his hands or on his head; places.json says for
every figure which way it looks (0 north, 1 east, 2 south, 3 west), at which x, y of the sheet the pixel x0, y0 of the doll's
frame lies, how many of the frame's pixels are shown (w, h), how large one is (step), and what he holds: "shield" and
"weapon", or "helmet", by name, or "look" by number; "mounted" when he sits. The key is the sheet's name in that file (its file name, if left out).

Who paints a sheet keeps its raster, so a pixel of the doll is the middle of one square of the picture. The picture may be a
part of the sheet and may have another size: it is found by the pink mannequin. Pink in front of a thing (the hand on a grip)
is left open there. --pack is where the sheet's grey things came from, if the layers have changed since;
--engine says that they are not in a pack yet.
"""

import argparse
import json
import os

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, label

import paperdoll_overpainted as over
import paperdoll_wardrobe_kit as kit
from paperdoll_wardrobe_kit import spread

EIGHT = np.ones((3, 3))
NAMES = ("north", "east", "south", "west")
FAR = 7  # so many pixels a painted ornament may stand out from its grey place


def pink(a):
    """the mannequin, his shaded side and his edges too"""
    r, g, b = (a[..., i].astype(int) for i in range(3))
    return (r - g > 38) & (b - g > 18) & (b > 0.42 * r)


def off_hue(colour, sure, mask):
    """the pixels of the mask whose hue is not the one most of `sure` have: purple things are no mannequin"""
    lab = kit.lab(colour)
    hue = np.arctan2(lab[..., 2], lab[..., 1])
    if not sure.any():
        return np.zeros(mask.shape, bool)
    return mask & (np.abs((hue - np.median(hue[sure]) + np.pi) % (2 * np.pi) - np.pi) > 0.3)


# ------------------------------------------------------------------ where the sheet is in the picture
def reduced(a, scale):
    h, w = (max(int(round(side * scale)), 1) for side in a.shape)
    return np.asarray(Image.fromarray(a.astype(np.uint8) * 255).resize((w, h), Image.BOX)).astype(float) / 255


def found(picture, sheet):
    """(scale, x, y): a point p of the sheet lies at p * scale + (x, y) in the picture"""
    mine, its = pink(picture), pink(sheet)
    whole = picture.shape[1] / sheet.shape[1]
    if abs(picture.shape[0] / sheet.shape[0] / whole - 1) < 0.02:
        return whole, 0.0, 0.0
    small, best = 0.25, None
    base = reduced(mine, small) - 0.5 * reduced(np.ones_like(mine), small)
    for scale in np.geomspace(0.4, 2.5, 185):
        there = reduced(its, small * scale)
        size = [a + b for a, b in zip(base.shape, there.shape)]
        match = np.fft.irfft2(np.fft.rfft2(base, size) * np.conj(np.fft.rfft2(there, size)), size)
        y, x = np.unravel_index(match.argmax(), match.shape)
        y, x = (int(v) - n if v >= b else int(v) for v, n, b in zip((y, x), size, base.shape))
        # what of the sheet's pink is outside the picture says nothing, what of the picture's is not in the sheet does
        score = match.max() / np.sqrt(max(there.sum(), 1) * max(reduced(mine, small).sum(), 1))
        best = max(best or (score,), (score, scale, x / small, y / small))
    _, scale, x, y = best
    return refined(mine, its, scale, x, y)


def refined(mine, its, scale, x, y):
    ys, xs = np.nonzero(its[::3, ::3])
    inside, outside = np.stack([xs, ys], -1) * 3.0, np.argwhere(spread(its, 6) & ~spread(its, 2))[::7, ::-1].astype(float)

    def score(s, a, b):
        total = 0
        for points, want in ((inside, True), (outside, False)):
            p = np.round(points * s + (a, b)).astype(int)
            ok = (p >= 0).all(1) & (p[:, 0] < mine.shape[1]) & (p[:, 1] < mine.shape[0])
            hit = mine[p[ok, 1], p[ok, 0]] == want
            total += (2 * hit.sum() - ok.sum()) / len(points)
        return total

    best = (score(scale, x, y), scale, x, y)
    for step in (4, 2, 1, 0.5, 0.25):
        better = True
        while better:
            _, s, a, b = best
            around = [
                (s * (1 + i * step / 900), a + j * step, b + k * step)
                for i in (-1, 0, 1)
                for j in (-1, 0, 1)
                for k in (-1, 0, 1)
            ]
            top = max((score(*q), *q) for q in around)
            better = top[0] > best[0] + 1e-9
            best = max(best, top)
    return best[1:]


# ------------------------------------------------------------------ one figure in the doll's pixels
def squares(picture, place, scale, x, y):
    """the figure's squares in the 64 x 64 frame, each the median of its middle; and which of them the picture shows"""
    step = place["step"] * scale
    out, seen = np.zeros((64, 64, 3)), np.zeros((64, 64), bool)
    for j in range(place["h"]):
        for i in range(place["w"]):
            left, top = (place["x"] + i * place["step"]) * scale + x, (place["y"] + j * place["step"]) * scale + y
            trim = max(0.17 * step, 0.8)
            a, b, c, d = (int(round(v)) for v in (left + trim, left + step - trim, top + trim, top + step - trim))
            b, d = max(b, a + 1), max(d, c + 1)
            if a < 0 or c < 0 or b > picture.shape[1] or d > picture.shape[0]:
                continue
            at = place["y0"] + j, place["x0"] + i
            out[at], seen[at] = np.median(picture[c:d, a:b].reshape(-1, 3), 0), True
    return out, seen


def drift(picture, sheet, place, scale, x, y):
    """how far this figure of the picture has slipped from its place, at most a square and a half"""
    s = place["step"]
    window = np.s_[place["y"] : place["y"] + place["h"] * s : 2, place["x"] : place["x"] + place["w"] * s : 2]
    want = pink(sheet[window])
    rows, columns = np.mgrid[window]
    mine, reach, best = pink(picture), int(1.5 * s * scale), None
    for dy in range(-reach, reach + 1):
        for dx in range(-reach, reach + 1):
            a, b = (np.round(columns * scale + x + dx).astype(int), np.round(rows * scale + y + dy).astype(int))
            ok = (a >= 0) & (b >= 0) & (a < mine.shape[1]) & (b < mine.shape[0])
            same = (mine[b[ok], a[ok]] == want[ok]).mean() if ok.any() else 0
            best = max(best or (0, 0, 0, 0), (round(same, 4), -abs(dx) - abs(dy), dx, dy))
    return best[2], best[3], best[0]


def things_of(place, grey, pack):
    """{look: the mask of its grey place on this figure}"""
    import paperdoll_wardrobe as wardrobe

    if "look" in place or "helmet" in place:
        return {place.get("look", kit.NAMES.get(place.get("helmet"))): grey}
    looks = [kit.NAMES.get(place[kind], place[kind]) for kind in ("shield", "weapon") if place.get(kind)]
    out, free = {}, grey.copy()
    for look in reversed(looks):  # the weapon lies over the shield
        if pack:
            layer = pack.outfit_frame(look, place["way"], phase=0, addon=1, layer=0, moving=False)
        else:
            layer = wardrobe.CLASS_OF[look].frames(look)[place["way"], False, 0, bool(place.get("mounted"))]
        out[look] = free & (np.asarray(layer)[..., 3] > 0) if layer is not None else np.zeros((64, 64), bool)
        free = free & ~out[look]
    return out


def cut_out(colour, seen, drawn, place, pack):
    """{look: (picture, hidden)} of one figure. colour: its squares, drawn: the sheet's own ones"""
    ground = np.median(colour[seen & (np.abs(drawn - 128).max(-1) < 3)].reshape(-1, 3), 0)
    man = pink(drawn)
    grey = seen & (np.abs(drawn - 128).max(-1) >= 3) & ~man
    if "shield" in place or "weapon" in place:
        grey &= drawn.max(-1) - drawn.min(-1) < 3
    else:  # the place of a helmet may show today's helmet in its colours; the mannequin's black line is not of it
        man &= ~off_hue(drawn, man, man)
        grey = seen & (np.abs(drawn - 128).max(-1) >= 3) & ~man
        solid = grey & (drawn.max(-1) > 46)
        grey &= solid | spread(solid)
    looks = things_of(place, grey, pack)
    grey = np.any(list(looks.values()), 0)
    skin = seen & pink(colour)
    skin &= ~(off_hue(colour, skin & man, skin) & grey)  # a purple helmet
    light = colour @ kit.LUMA
    # the ground is what is as flat and reaches the edge; a grey blade has a black line round it
    like = seen & (np.abs(colour - ground).max(-1) < 16)
    pieces, count = label(like | ~seen)
    outer = np.zeros((64, 64), bool)
    for i in range(1, count + 1):
        piece = pieces == i
        outer |= piece & bool((piece & ~grey).sum() > 0.3 * piece.sum())
    free = seen & ~skin & ~outer
    ink = free & (light < 46)
    # half ground, half black line: beside the line it is nothing, where there is no line it is one
    level = colour.max(-1) - colour.min(-1) < 34
    dull = free & ~ink & spread(outer | skin) & (light < 112) & level
    free &= ~(dull & spread(ink))
    ink |= dull & free
    paint = free & ~ink
    ink &= spread(paint) | ~spread(outer | skin | man)  # and not the mannequin's own black line
    mine = (paint | ink) & (distance_transform_edt(~grey) <= FAR)
    pieces, count = label(mine, EIGHT)
    for i in range(1, count + 1):
        if not (pieces == i)[grey].any() or ((pieces == i) & paint).sum() < 2:
            mine &= pieces != i
    out, far = {}, {look: distance_transform_edt(~mask) if mask.any() else np.full((64, 64), 99.0) for look, mask in looks.items()}
    nearest = np.minimum.reduce(list(far.values()))
    of = np.full((64, 64), -1)
    for number, look in enumerate(looks):
        of[mine & (far[look] == nearest) & (of < 0)] = number
    if len(looks) == 2:  # the weapon may be painted a little shorter than its place: what looks out behind it there
        weapon, shield = looks
        core = looks[weapon] & ~spread(~looks[weapon], 1)
        rows, columns = np.mgrid[:64, :64]
        apart = []
        for sure in (paint & core, paint & looks[shield]):
            tones, (y, x) = kit.lab(colour[sure]), np.nonzero(sure)
            one = np.sqrt(((kit.lab(colour)[:, :, None] - tones) ** 2).sum(-1))
            one[np.hypot(rows[..., None] - y, columns[..., None] - x) > 6] = 200
            apart.append(one.min(-1, initial=200))
        of[paint & (of == 0) & ~core & (far[shield] <= 5) & (apart[1] + 6 < apart[0])] = 1
    for number, look in enumerate(looks):
        own = of == number
        own &= paint | spread(own & paint) | (looks[look] & spread(own & paint, 2))
        picture = np.zeros((64, 64, 4), np.uint8)
        picture[own, :3] = np.where((light < 46)[own][:, None], np.minimum(colour[own], 40) * 0.5, colour[own]).round()
        picture[own, 3] = 255
        hidden = (skin | man | ~seen | (mine & ~own) | (~free & grey)) & ~own
        # a hand that somebody painted on the strap of a shield is strap
        if kit.ITEMS[look][1] == "shield" and own.any():
            rgb = colour.astype(int)
            rosy = (rgb[..., 2] > rgb[..., 1] + 2) & (rgb[..., 0] > rgb[..., 1] + 6) & spread(skin & ~man, 2)
            strap = (skin | (rosy & (place["way"] < 2))) & looks[look] & ~man
            own &= ~strap
            near = distance_transform_edt(~(own & (light >= 46)), return_distances=False, return_indices=True)
            picture[strap] = picture[near[0], near[1]][strap]
            hidden &= ~strap
        out[look] = picture, hidden
    return out


def read(args):
    import paperdoll_wardrobe as wardrobe
    from tibia_sprites import TibiaSprites

    pack = TibiaSprites(args.pack, os.environ["PAPERDOLL_PB2"]) if args.pack else kit.things("custom")
    pack = None if args.engine else pack
    picture = np.asarray(Image.open(args.picture).convert("RGB")).astype(float)
    sheet = np.asarray(Image.open(args.sheet).convert("RGB")).astype(float)
    places = json.load(open(args.places, encoding="utf-8"))
    places = places.get("folhas", places)[args.key or os.path.basename(args.sheet)]
    scale, x, y = found(picture, sheet)
    print(f"the sheet lies at {x:.1f}, {y:.1f}, {scale:.4f} times its size")
    got, mounted = {}, any(place.get("mounted") for place in places)
    for place in places:
        if args.row is not None and place.get("row") != args.row:
            continue
        dx, dy, same = drift(picture, sheet, place, scale, x, y)
        colour, seen = squares(picture, place, scale, x + dx, y + dy)
        drawn, _ = squares(sheet, place, 1, 0, 0)
        shown = seen[place["y0"] : place["y0"] + place["h"], place["x0"] : place["x0"] + place["w"]].mean()
        if shown < 0.6 or same < 0.9:
            print(f"way {place['way']}: only {shown:.0%} of it is in the picture, {same:.0%} of the mannequin is the same")
        for look, (own, hidden) in cut_out(colour, seen, drawn, place, pack).items():
            got.setdefault(look, {})[place["way"]] = own, hidden
    for look, ways in got.items():
        if len(ways) < 4 or not any(own.any() for own, _ in ways.values()):
            print(f"{look} {kit.ITEMS[look][2]}: {len(ways)} ways, nothing written")
            continue
        out = np.zeros((128, 256, 4), np.uint8)
        for i, way in enumerate(over.SHEET):
            own, hidden = ways[way]
            out[:64, 64 * i : 64 * i + 64] = own
            out[64:, 64 * i : 64 * i + 64][hidden] = (*over.HIDDEN, 255)
        Image.fromarray(out).save(over.path_of(look, mounted), optimize=True)
        print(f"{over.path_of(look, mounted)}: {kit.ITEMS[look][2]}")
        if kit.ITEMS[look][1] == "head":
            continue
        engine = wardrobe.CLASS_OF[look].frames(look)
        for way in over.SHEET:
            if over.agreement(*ways[way], engine[way, False, 0, mounted]) < over.ELSEWHERE:
                print(f"  going {NAMES[way]} the engine holds it another way today: that picture is not used")


# ------------------------------------------------------------------ to look at
COMPANY = ("warrior helmet", "chain armor", "studded legs", "leather boots")


def show(args):
    import paperdoll_wardrobe as wardrobe

    looks = [int(word) if word.isdigit() else kit.NAMES[word] for word in args.what]
    clothes = {look: wardrobe.frames(look) for look in map(kit.NAMES.get, COMPANY)}
    steps = [((w, False, 0, False), None) for w in over.SHEET]
    steps += [((w, True, p, False), None) for w in over.SHEET for p in (1, 3, 6)]
    steps += [((w, False, 0, True), None) for w in over.SHEET] + [((w, True, 2, True), None) for w in (2, 1)]
    z, side = args.scale, 46 * args.scale
    rows = [(look, new, dress) for look in looks for new in ((True, False) if args.before else (True,)) for dress in (False, True)]
    out = Image.new("RGB", (len(steps) * side + 40 * z, len(rows) * side), (120, 128, 112))
    draw = ImageDraw.Draw(out)
    drawn = {(look, new): (wardrobe.frames if new else lambda q: wardrobe.CLASS_OF[q].frames(q))(look) for look in looks for new in (True, False)}
    for j, (look, new, dress) in enumerate(rows):
        icon = Image.fromarray(kit.icon(look))
        out.paste(icon.resize((32 * z, 32 * z), 0), (2, j * side + 14), icon.resize((32 * z, 32 * z), 0))
        draw.text((2, j * side + 1), kit.ITEMS[look][2] + ("" if new else " (before)"), fill="white")
        for i, (pose, _) in enumerate(steps):
            layers = {q: frames[pose] for q, frames in clothes.items() if dress and kit.ITEMS[q][1] != kit.ITEMS[look][1]}
            figure = kit.dressed({**layers, look: drawn[look, new][pose]}, pose)
            box = (18, 18, 64, 64) if not pose[3] else (14, 6, 60, 52)
            figure = figure.crop(box).resize((side, side), 0)
            out.paste(figure, (40 * z + i * side, j * side), figure)
    out.save(args.picture)
    print(args.picture, out.size)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pb2", help="the folder of appearances_pb2.py")
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("read")
    for word in ("picture", "sheet", "places"):
        command.add_argument(word)
    command.add_argument("--key")
    command.add_argument("--pack")
    command.add_argument("--engine", action="store_true", help="the grey things are what the engine draws today")
    command.add_argument("--row", type=int, help="only this row of the sheet")
    command = commands.add_parser("show")
    command.add_argument("picture")
    command.add_argument("what", nargs="+")
    command.add_argument("--scale", type=int, default=4)
    command.add_argument("--before", action="store_true")
    args = parser.parse_args()
    if args.pb2:
        os.environ["PAPERDOLL_PB2"] = os.path.abspath(args.pb2)
    {"read": read, "show": show}[args.command](args)


if __name__ == "__main__":
    main()
