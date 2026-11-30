# Automatic defects of the paper doll layers: renders every catalog item (as paperdoll_all.py does) in all 72
# frames and scores what usually goes wrong, so that the worst items can be looked at first.
#
#   python paperdoll_check.py <things dir> <pb2 dir> <body json> <out dir>
#       [--items <server items.xml>] [--slots head,body,...] [--workers N] [--worst 30]
# writes in <out dir>: report_<slot>.csv (every item, worst first), report.json, worst_<slot>.png (the worst items:
# icon, the four ways standing, and the frame where their main defect is worst, defect pixels marked in magenta).
#
# The metrics (per item; frames: 4 ways x standing and 8 walking phases x on foot and mounted):
#   flicker  the largest jump of the layer's pixel count between two consecutive walking phases, beyond the
#            body's own jump there, as a share of the layer's mean count (0.25 = a quarter of the layer)
#   wander   the largest jump of the layer's centre between consecutive phases beyond the body's own (pixels)
#   specks   isolated pixels (no 4-neighbour of the layer), per frame, worst frame
#   pinholes transparent holes of 1-2 pixels enclosed by the layer, worst frame
#   outline  share of the layer's border pixels that face the background (not the body) and are not dark
#   spill    share of the layer's pixels outside the body grown by 3 pixels (worn slots only), worst frame;
#            and for a helmet the share on the legs or feet, for legs the share on the head, for boots the share
#            on the head or torso
#   noise    colour changes between neighbouring layer pixels per layer pixel (graininess), mean over frames
#   colours  distinct colours of the layer, max over frames
#   empty    the smallest layer of the four standing ways against the largest (1 = none is empty); layers with
#            fewer than 6 pixels in some standing way are counted
# An item is flagged on a metric past its threshold (THRESHOLDS); the score adds how far past each threshold it is.
import argparse
import csv
import json
import multiprocessing
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

import paperdoll_all
from outfit_parts import FRAMES, colourize, luma
from paperdoll_kit import catalog, icon

THRESHOLDS = {"flicker": 0.25, "wander": 1.6, "specks": 3, "pinholes": 2, "outline": 0.25, "spill": 0.08,
              "noise": 0.75, "colours": 40, "empty": 0.15}
# a metric that is better when small is flagged above its threshold; "empty" is flagged below it
LOWER_IS_WORSE = {"empty"}
WORN = ("head", "body", "legs", "feet")
FOUR = [[0, 1, 0], [1, 1, 1], [0, 1, 0]]
INDEX = {f: i for i, f in enumerate(FRAMES)}

_body_cache = {}


def body_frame(body, frame):
    """the body's silhouette, its zones, its pixel count and centre in one frame (cached per worker)"""
    if frame not in _body_cache:
        base = body.base(frame)
        alpha = base["alpha"]
        ys, xs = np.nonzero(alpha)
        _body_cache[frame] = (alpha, base["zones"], int(alpha.sum()), np.array([xs.mean(), ys.mean()]),
                              ndimage.binary_dilation(alpha, iterations=3))
    return _body_cache[frame]


def frame_metrics(layer, body, frame, slot):
    """the defects of one frame: (specks, pinholes, outline breaks, border pixels, spill share, noise, colours,
    count, centre, defect mask)"""
    alpha = layer[..., 3] > 0
    n = int(alpha.sum())
    if n == 0:
        return dict(specks=0, pinholes=0, breaks=0, border=0, spill=0.0, noise=0.0, colours=0, count=0,
                    centre=None, marks={})
    body_alpha, zones, _, _, grown = body_frame(body, frame)
    neighbours = ndimage.convolve(alpha.astype(int), np.array([[0, 1, 0], [1, 0, 1], [0, 1, 0]]), mode="constant")
    specks_mask = alpha & (neighbours == 0)
    filled = ndimage.binary_fill_holes(alpha)
    holes, count = ndimage.label(filled & ~alpha)
    sizes = ndimage.sum(np.ones_like(holes), holes, range(1, count + 1)) if count else []
    pin_mask = np.isin(holes, [i + 1 for i, s in enumerate(sizes) if s <= 2])
    # the layer's border that faces the background (not the body, which shows through as its edge)
    outside = ~alpha & ~body_alpha
    faces_out = alpha & ndimage.binary_dilation(outside, structure=FOUR)
    rgb = layer[..., :3].astype(np.float32)
    dark = luma(rgb) < 64
    break_mask = faces_out & ~dark
    spill_mask = np.zeros_like(alpha)
    if slot in WORN:
        spill_mask = alpha & ~grown
        if slot == "head":
            spill_mask |= alpha & np.isin(zones, (3, 4))
        elif slot == "legs":
            spill_mask |= alpha & (zones == 1)
        elif slot == "feet":
            spill_mask |= alpha & np.isin(zones, (1, 2))
    # graininess: colour changes between neighbours, both on the layer and not outline-dark
    lit = alpha & ~dark
    changes = 0
    noise_mask = np.zeros_like(alpha)
    for dy, dx in ((0, 1), (1, 0)):
        a = lit[: 64 - dy, : 64 - dx] & lit[dy:, dx:]
        diff = np.abs(rgb[: 64 - dy, : 64 - dx] - rgb[dy:, dx:]).sum(-1)
        changed = a & (diff > 36)
        changes += int(changed.sum())
        noise_mask[: 64 - dy, : 64 - dx] |= changed
    noise = changes / max(1, int(lit.sum()))
    colours = len(np.unique(layer[alpha][:, :3].astype(np.int32) @ np.array([65536, 256, 1])))
    ys, xs = np.nonzero(alpha)
    return dict(specks=int(specks_mask.sum()), pinholes=int(pin_mask.sum()), breaks=int(break_mask.sum()),
                border=int(faces_out.sum()), spill=float(spill_mask.sum()) / n, noise=noise, colours=colours,
                count=n, centre=np.array([xs.mean(), ys.mean()]),
                marks={"specks": specks_mask, "pinholes": pin_mask, "outline": break_mask, "spill": spill_mask,
                       "noise": noise_mask})


def check(entry):
    """an item's metrics, its four standing frames and the frame of its main defect (with the defect's mask)"""
    rendered, stack, archetype, _ = paperdoll_all.render(entry)
    if stack is None:
        return rendered, None, archetype, None
    body = paperdoll_all._state["body"]
    slot = entry["slot"]
    per = {f: frame_metrics(stack[INDEX[f]], body, f, slot) for f in FRAMES}
    worst = {}  # metric -> (value, frame)

    def keep(metric, value, frame):
        if metric not in worst or value > worst[metric][0]:
            worst[metric] = (value, frame)

    border = sum(m["border"] for m in per.values())
    breaks = sum(m["breaks"] for m in per.values())
    for f, m in per.items():
        keep("specks", m["specks"], f)
        keep("pinholes", m["pinholes"], f)
        keep("spill", m["spill"], f)
        keep("outline", m["breaks"] / max(1, m["border"]) if m["border"] >= 6 else 0.0, f)
        keep("colours", m["colours"], f)
        keep("noise", m["noise"], f)
    # flicker and wander along the walk, on foot and mounted, each way
    for mounted in (False, True):
        for way in range(4):
            seq = [(way, True, p, mounted) for p in range(8)]
            counts = [per[f]["count"] for f in seq]
            mean = max(1.0, float(np.mean(counts)))
            for a, b in zip(seq, seq[1:] + seq[:1]):
                body_jump = abs(body_frame(body, b)[2] - body_frame(body, a)[2])
                jump = abs(per[b]["count"] - per[a]["count"])
                keep("flicker", max(0.0, jump - body_jump) / mean if mean >= 10 else 0.0, b)
                if per[a]["centre"] is not None and per[b]["centre"] is not None:
                    moved = np.linalg.norm(per[b]["centre"] - per[a]["centre"])
                    body_moved = np.linalg.norm(body_frame(body, b)[3] - body_frame(body, a)[3])
                    keep("wander", max(0.0, moved - body_moved - 0.5), b)
    standing = [per[(w, False, 0, False)]["count"] for w in range(4)]
    empty = min(standing) / max(1, max(standing))
    small = [w for w in range(4) if standing[w] < 6]
    noise = float(np.mean([m["noise"] for m in per.values() if m["count"]]))
    metrics = {"flicker": worst["flicker"][0], "wander": worst["wander"][0], "specks": worst["specks"][0],
               "pinholes": worst["pinholes"][0], "outline": worst["outline"][0], "spill": worst["spill"][0],
               "noise": noise, "colours": worst["colours"][0], "empty": empty if max(standing) else 0.0}
    frames_of = {k: list(v[1]) for k, v in worst.items()}
    frames_of["empty"] = [int(np.argmin(standing)), False, 0, False]
    score, flags = 0.0, []
    for k, t in THRESHOLDS.items():
        v = metrics[k]
        past = (t - v) / t if k in LOWER_IS_WORSE else (v - t) / t
        if past > 0:
            flags.append(k)
            score += min(past, 4.0)
    if small and "empty" not in flags:
        flags.append("empty")
        score += 1.0
    shows = {}
    for k in flags:
        if k in frames_of:
            f = tuple(frames_of[k])
            mark = per[f]["marks"].get(k)
            shows[k] = (f, stack[INDEX[f]], mark if mark is not None else np.zeros((64, 64), bool))
    standing_frames = [stack[INDEX[(w, False, 0, False)]] for w in (2, 1, 0, 3)]
    row = {"id": entry["id"], "ids": entry.get("ids", [entry["id"]]), "name": entry["name"], "slot": slot,
           "archetype": archetype, "raw_score": round(score, 3), "raw_flags": flags,
           "behind": rendered.get("behind", []),
           "frames": {k: v for k, v in frames_of.items()},
           "small_ways": small, **{k: round(float(v), 3) for k, v in metrics.items()}}
    show = shows
    return rendered, row, archetype, (standing_frames, show)


def rescore(rows):
    """the slot's own level of each metric (its median) is taken as normal for it: an item is flagged where it is
    past both the threshold and 1.25 times that median, and scored by how far past; a median past the threshold
    is a defect of the whole slot (systemic) and is reported as such"""
    medians = {k: float(np.median([r[k] for r in rows])) for k in THRESHOLDS}
    systemic = {k: medians[k] for k, t in THRESHOLDS.items()
                if (medians[k] < t if k in LOWER_IS_WORSE else medians[k] > t)}
    for r in rows:
        r["flags"], r["score"], excess = [], 0.0, {}
        for k, t in THRESHOLDS.items():
            if k in LOWER_IS_WORSE:
                limit = min(t, medians[k] / 1.25)
                past = (limit - r[k]) / t
            else:
                limit = max(t, medians[k] * 1.25)
                past = (r[k] - limit) / t
            if past > 0:
                r["flags"].append(k)
                excess[k] = past
                r["score"] += min(past, 4.0)
        if r["small_ways"] and "empty" not in r["flags"]:
            r["flags"].append("empty")
            excess["empty"] = 1.0
            r["score"] += 1.0
        r["score"] = round(r["score"], 3)
        r["main"] = max(excess, key=excess.get) if excess else None
    return medians, systemic


def composite(body, layer, frame, behind, mark=None):
    out = paperdoll_all.wearing(body, layer, frame, behind)
    if mark is not None and mark.any():
        out = out.copy()
        out[mark] = (255, 0, 255, 255)
    return Image.fromarray(out)


def sheet(path, rows, sprites, body):
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 10)
    except OSError:
        font = ImageFont.load_default()
    crop, zoom = 46, 2
    cell = crop * zoom
    width = 32 * zoom + 5 * cell + 12
    height = cell + 24
    out = Image.new("RGB", (width * 2, height * ((len(rows) + 1) // 2)), (88, 120, 60))
    draw = ImageDraw.Draw(out)
    for k, (row, (standing, show)) in enumerate(rows):
        x, y = (k % 2) * width, (k // 2) * height
        ic = icon(sprites, row["id"]).resize((32 * zoom, 32 * zoom), Image.NEAREST)
        out.paste(ic, (x, y), ic)
        pictures = [composite(body, layer, (w, False, 0, False), row["behind"]) for layer, w in zip(standing, (2, 1, 0, 3))]
        if show:
            f, layer, mark = show
            pictures.append(composite(body, layer, tuple(f), row["behind"], mark))
        for j, p in enumerate(pictures):
            p = p.crop((64 - crop, 64 - crop, 64, 64)).resize((cell, cell), Image.NEAREST)
            out.paste(p, (x + 32 * zoom + j * cell, y), p)
        if show:
            draw.rectangle((x + 32 * zoom + 4 * cell, y, x + 32 * zoom + 5 * cell - 1, y + cell - 1), outline=(255, 0, 255))
        text = "%d %s  %s %s" % (row["id"], row["name"][:22], row["main"] or "", tuple(show[0]) if show else "")
        draw.text((x + 2, y + cell + 1), text, fill=(255, 255, 255), font=font)
        draw.text((x + 2, y + cell + 12), "score %.1f: %s" % (row["score"], ",".join(row["flags"])), fill=(255, 230, 140), font=font)
    out.save(path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("things"), parser.add_argument("pb2"), parser.add_argument("body"), parser.add_argument("out")
    parser.add_argument("--items"), parser.add_argument("--slots")
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--worst", type=int, default=30)
    args = parser.parse_args()
    os.makedirs(args.out, exist_ok=True)
    paperdoll_all._init(args.things, args.pb2, args.body)
    sprites, body = paperdoll_all._state["sprites"], paperdoll_all._state["body"]
    entries = catalog(sprites, args.items)
    slots = args.slots.split(",") if args.slots else paperdoll_all.SLOT_ORDER
    entries = [e for e in entries if e["slot"] in slots]
    unique, seen = [], {}
    for e in sorted(entries, key=lambda e: (paperdoll_all.SLOT_ORDER.index(e["slot"]), e["id"])):
        key = (e["slot"], e["icon"])
        if key in seen:
            seen[key]["ids"].append(e["id"])
        else:
            seen[key] = dict(e, ids=[e["id"]])
            unique.append(seen[key])
    print("%d layers to check" % len(unique), flush=True)
    results, failed = {s: [] for s in slots}, []
    with multiprocessing.Pool(args.workers, initializer=paperdoll_all._init, initargs=(args.things, args.pb2, args.body)) as pool:
        for n, (entry, row, archetype, pictures) in enumerate(pool.imap_unordered(check, unique, chunksize=2)):
            if row is None:
                failed.append((entry["id"], entry["name"], archetype))
                continue
            results[row["slot"]].append((row, pictures))
            if n % 100 == 0:
                print("  %d/%d" % (n, len(unique)), flush=True)
    report = {"thresholds": THRESHOLDS, "failed": failed, "slots": {}}
    fields = ["id", "name", "archetype", "score", "main", "flags"] + list(THRESHOLDS) + ["small_ways", "ids", "frames"]
    for slot in slots:
        if not results[slot]:
            continue
        medians, systemic = rescore([r for r, _ in results[slot]])
        rows = sorted(results[slot], key=lambda r: -r[0]["score"])
        report["slots"][slot] = {"medians": medians, "systemic": systemic, "items": [r[0] for r in rows]}
        with open(os.path.join(args.out, "report_%s.csv" % slot), "w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
            writer.writeheader()
            for r, _ in rows:
                writer.writerow({k: (";".join(map(str, r[k])) if isinstance(r[k], list) else r[k]) for k in fields if k != "frames"})
        worst = []
        for r, (standing, shows) in rows[:args.worst]:
            if r["score"] <= 0:
                break
            show = shows.get(r["main"])
            worst.append((r, (standing, show)))
        if worst:
            sheet(os.path.join(args.out, "worst_%s.png" % slot), worst, sprites, body)
        flagged = {k: sum(1 for r, _ in rows if k in r["flags"]) for k in THRESHOLDS}
        print("%s: %d layers, flagged %s; systemic %s" % (slot, len(rows), json.dumps(flagged),
                                                       json.dumps({k: round(v, 3) for k, v in systemic.items()})), flush=True)
    json.dump(report, open(os.path.join(args.out, "report.json"), "w"), indent=0, default=str)
    if failed:
        print("failed:", failed[:20])


if __name__ == "__main__":
    main()
