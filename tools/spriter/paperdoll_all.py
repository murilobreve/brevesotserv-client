# Every wearable item as a paper doll layer (see paperdoll.py and paperdoll_kit.py).
#
#   python paperdoll_all.py <things dir> <pb2 dir> <body json> <out dir>
#       [--items <server items.xml>]     only the items the server has, named as it names them
#       [--slots head,body,...]          only these slots (to look at the drawings; nothing is packed)
#       [--without shield,weapon]        every slot but these: they get no layer at all (the pack is written)
#       [--inhand]                       weapons and shields HELD (paperdoll_x6_inhand: one pose seen from four
#                                        sides, the owner's test of 2026-12-02), not carried on the back
#       [--pack <pack dir>]              write the body and every layer as outfits there
#       [--client-lua <file>]            the client's table of layers (modules/game_paperdolls/equipment_layers.lua)
#       [--server-lua <file>]            the server's table of items (scripts/paperdoll/layers.lua)
#       [--workers N]
# writes in <out dir>: layers.json and contact sheets (sheet_<slot>_<n>.png: each item's sprite, then the body
# wearing it facing south and east).
import argparse
import json
import multiprocessing
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from outfit_parts import FRAMES, colourize
from paperdoll_kit import PRIORITY, catalog, icon, make

BASE_LOOK = 3200
FIRST_LAYER = 3201
SLOT_ORDER = ["head", "body", "legs", "feet", "shield", "weapon"]
COLOURS = (78, 69, 58, 76)

_state = {}


def _init(things, pb2, body_json, inhand=False):
    sys.path.insert(0, pb2)
    _state["inhand"] = inhand
    from tibia_sprites import TibiaSprites
    import paperdoll
    sprites = TibiaSprites(things, pb2)
    _state["sprites"] = sprites
    # the base body of official skin and shorts (paperdoll_x5_basebody): same silhouette as paperdoll.Body
    from paperdoll_x5_basebody import BaseBodyX5
    _state["body"] = BaseBodyX5(sprites, body_json)
    _state["body_json"] = body_json


def is_carried(item):
    return hasattr(item, "frame")


def render(entry):
    """an entry's 72 frames, its archetype and its preview (south and east, standing, on the body)"""
    import paperdoll
    sprites, body = _state["sprites"], _state["body"]
    try:
        # every layer as the v5 integration draws it (paperdoll_x5_final: official moulds, the item's colours,
        # seams, the gate of paperdoll_x5_critic); it falls back to the engines of paperdoll_kit.make
        item = None
        if _state.get("inhand") and entry["slot"] in ("weapon", "shield"):
            from paperdoll_x6_inhand import make_x6
            item = make_x6(sprites, entry, _state["body_json"])
        if item is None:
            from paperdoll_x5_final import make_final
            item = make_final(sprites, entry)
        if is_carried(item):
            frames = {f: item.frame(f) for f in FRAMES}
        else:
            frames = {f: paperdoll.draw_item(body, item, f) for f in FRAMES}
        archetype = getattr(item, "archetype", "hand made")
        if entry["slot"] == "shield" and not getattr(item, "final", False) and not archetype.startswith("inhand"):
            # Tibia-ized (paperdoll_v4_stylepass): a shield is an icon resampled, the pass takes its noise out
            from paperdoll_v4_stylepass import stylise
            frames = stylise(frames, "shield", {f: body.base(f)["picture"] for f in FRAMES})
            archetype += " + stylepass"
        entry = dict(entry, behind=behind_ways(item, entry["slot"]))
    except Exception as error:  # one item that fails is reported, the others go on
        return entry, None, "error: %s" % error, None
    preview = [wearing(body, frames[(way, False, 0, False)], (way, False, 0, False), entry["behind"]) for way in (2, 1)]
    stack = np.stack([frames[f] for f in FRAMES])
    return entry, stack, archetype, preview


def behind_ways(item, slot):
    """the ways (0 N, 1 E, 2 S, 3 W) in which the client draws the layer behind the body: an item says so itself
    (on_top, a way -> bool); a weapon or shield on the back that does not is behind going east and south"""
    on_top = getattr(item, "on_top", None)
    if on_top is None:
        on_top = {0: True, 1: False, 2: False, 3: True} if slot in ("weapon", "shield") else {}
    return sorted(way for way, top in on_top.items() if not top)


def wearing(body, layer, frame, behind):
    """the body wearing one layer, as the client draws it (behind it in the ways `behind` lists)"""
    base = body.base(frame)
    figure = colourize(Image.fromarray(base["picture"]), Image.fromarray(base["mask"]), COLOURS)
    out = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    picture = Image.fromarray(layer)
    if frame[0] in behind:
        out.alpha_composite(picture)
        out.alpha_composite(figure)
    else:
        out.alpha_composite(figure)
        out.alpha_composite(picture)
    return np.array(out)


def contact_sheets(out_dir, slot, done, sprites, per_sheet=48):
    """the items of one slot: icon, south, east, the name and archetype under them"""
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 10)
    except OSError:
        font = ImageFont.load_default()
    crop, zoom, columns = 44, 2, 6
    cell_w, cell_h = (32 + 2 * crop) * zoom + 8, crop * zoom + 26
    for n, first in enumerate(range(0, len(done), per_sheet)):
        chunk = done[first:first + per_sheet]
        rows = (len(chunk) + columns - 1) // columns
        sheet = Image.new("RGB", (columns * cell_w, rows * cell_h), (88, 120, 60))
        draw = ImageDraw.Draw(sheet)
        for k, (entry, archetype, preview) in enumerate(chunk):
            x, y = (k % columns) * cell_w, (k // columns) * cell_h
            sheet.paste(icon(sprites, entry["id"]).resize((32 * zoom, 32 * zoom), Image.NEAREST), (x, y),
                        icon(sprites, entry["id"]).resize((32 * zoom, 32 * zoom), Image.NEAREST))
            for j, picture in enumerate(preview):
                p = Image.fromarray(picture).crop((64 - crop, 64 - crop, 64, 64)).resize((crop * zoom, crop * zoom), Image.NEAREST)
                sheet.paste(p, (x + 32 * zoom + j * crop * zoom, y), p)
            draw.text((x + 2, y + crop * zoom + 1), "%d %s" % (entry["id"], entry["name"][:26]), fill=(255, 255, 255), font=font)
            draw.text((x + 2, y + crop * zoom + 12), archetype[:40], fill=(255, 230, 140), font=font)
        sheet.save(os.path.join(out_dir, "sheet_%s_%02d.png" % (slot, n)))


def lua_string(text):
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("things"), parser.add_argument("pb2"), parser.add_argument("body"), parser.add_argument("out")
    parser.add_argument("--items"), parser.add_argument("--slots"), parser.add_argument("--pack")
    parser.add_argument("--client-lua"), parser.add_argument("--server-lua")
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2)))
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--without", default="")
    parser.add_argument("--inhand", action="store_true")
    args = parser.parse_args()
    os.makedirs(args.out, exist_ok=True)
    _init(args.things, args.pb2, args.body, args.inhand)
    sprites, body = _state["sprites"], _state["body"]

    entries = catalog(sprites, args.items, quivers=args.inhand)
    slots = args.slots.split(",") if args.slots else SLOT_ORDER
    slots = [s for s in slots if s not in args.without.split(",")]
    entries = [e for e in entries if e["slot"] in slots]
    entries.sort(key=lambda e: (SLOT_ORDER.index(e["slot"]), e["id"]))
    # items alike (the same sprite, the same slot) share one layer
    layer_of, unique = {}, []
    for entry in entries:
        key = (entry["slot"], entry["icon"])
        if key in layer_of:
            layer_of[key]["ids"].append(entry["id"])
        else:
            layer_of[key] = dict(entry, ids=[entry["id"]])
            unique.append(layer_of[key])
    if args.limit:
        unique = unique[:args.limit]
    print("%d items, %d layers" % (len(entries), len(unique)), flush=True)

    writer = None
    if args.pack and not args.slots:
        from pack_outfits import PackWriter
        last = FIRST_LAYER + len(unique)
        writer = PackWriter(args.pack, args.pb2, list(range(BASE_LOOK, max(last, 4800) + 1)))
        writer.add({"id": BASE_LOOK, "name": "Body (paper doll base)",
                    "frames": {f: (Image.fromarray(body.base(f)["picture"]), Image.fromarray(body.base(f)["mask"])) for f in FRAMES}})

    table, done, failed = [], {s: [] for s in slots}, []
    look = FIRST_LAYER
    with multiprocessing.Pool(args.workers, initializer=_init, initargs=(args.things, args.pb2, args.body, args.inhand)) as pool:
        for n, (entry, stack, archetype, preview) in enumerate(pool.imap(render, unique, chunksize=2)):
            if stack is None:
                failed.append((entry["id"], entry["name"], archetype))
                continue
            if writer:
                writer.add({"id": look, "name": entry["name"] + " (paper doll)", "layers": 1, "addon": True,
                            "frames": {f: (Image.fromarray(stack[i]),) for i, f in enumerate(FRAMES)}})
            table.append({"look": look, "ids": entry["ids"], "name": entry["name"], "slot": entry["slot"],
                          "priority": PRIORITY[entry["slot"]], "archetype": archetype,
                          "behind": entry["behind"]})
            done[entry["slot"]].append((entry, archetype, preview))
            look += 1
            if n % 100 == 0:
                print("  %d/%d" % (n, len(unique)), flush=True)
    if writer:
        print("%d sprites in %s" % (writer.close(), args.pack))
    for slot in slots:
        contact_sheets(args.out, slot, done[slot], sprites)
    json.dump({"base": BASE_LOOK, "layers": table, "failed": failed}, open(os.path.join(args.out, "layers.json"), "w"), indent=0)
    counts = {}
    for row in table:
        counts[row["archetype"]] = counts.get(row["archetype"], 0) + 1
    print("archetypes:", json.dumps(counts, indent=0))
    if failed:
        print("failed:", failed[:20])

    if args.client_lua:
        lines = ["-- Generated by tools/spriter/paperdoll_all.py: every paper doll layer, its outfit, the order it is",
                 "-- drawn in and the ways (0 N, 1 E, 2 S, 3 W) it is drawn behind the body. Do not edit; run the tool again.",
                 "EquipmentDolls = EquipmentDolls or {}", "EquipmentDolls.LAYERS = {"]
        for row in table:
            behind = ", behind = { %s }" % ", ".join(str(w) for w in row["behind"]) if row["behind"] else ""
            lines.append("    { look = %d, name = %s, priority = %d%s }," % (
                row["look"], lua_string(row["name"]), row["priority"], behind))
        lines.append("}")
        open(args.client_lua, "w", encoding="latin-1", errors="replace").write("\n".join(lines) + "\n")
    if args.server_lua:
        lines = ["-- Generated by tools/spriter/paperdoll_all.py in brevesotserv-client: the paper doll layer of every",
                 "-- item that has one, by item id (slot: head, body, legs, feet, shield, weapon). Do not edit.",
                 "PaperdollEquipment = PaperdollEquipment or {}", "PaperdollEquipment.LAYERS = {"]
        for row in table:
            for item_id in row["ids"]:
                lines.append('\t[%d] = { %d, "%s" }, -- %s' % (item_id, row["look"], row["slot"], row["name"].replace("\n", " ")))
        lines.append("}")
        open(args.server_lua, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("ok", len(table), "layers")


if __name__ == "__main__":
    main()
