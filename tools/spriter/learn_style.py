# Measures how the official mounts are drawn and writes it as a style file
# the sprite maker draws by and is checked against:
#   python learn_style.py <things dir> <pb2 dir> <server>/data/XML/mounts.xml <out.json>
# Nothing here is an opinion: it is counted on the mounts' own frames.
#   - where a mount stands in its 64 x 64 frame, each way it faces, and how big it is;
#   - how many colours a frame has, how dark its outline is and how much of
#     the silhouette's edge is outline;
#   - where the light comes from (brighter toward the top left or not);
#   - how much of a frame changes from one walking phase to the next;
#   - colour ramps of its materials (wood, brass, leather, steel, cloth),
#     made of colours the mounts really use, darkest to lightest.
import colorsys
import json
import re
import sys
from collections import Counter

from tibia_sprites import TibiaSprites

OFFICIAL_BELOW = 2900  # the server's own cars are not the reference


def luma(colour):
    return 0.299 * colour[0] + 0.587 * colour[1] + 0.114 * colour[2]


def frame_stats(image):
    pixels = image.load()
    width, height = image.size
    solid = [(x, y) for y in range(height) for x in range(width) if pixels[x, y][3] > 128]
    if len(solid) < 40:
        return None
    solid_set = set(solid)
    xs, ys = [p[0] for p in solid], [p[1] for p in solid]
    edge = [p for p in solid if any((p[0] + dx, p[1] + dy) not in solid_set for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
    inner = [p for p in solid if p not in set(edge)]
    edge_luma = sorted(luma(pixels[p]) for p in edge)
    inner_luma = sorted(luma(pixels[p]) for p in inner) or [0]
    dark_edge = sum(1 for value in edge_luma if value < 60) / len(edge)
    # the light: is the top left half brighter than the bottom right half
    cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
    top_left = [luma(pixels[p]) for p in inner if (p[0] - cx) + (p[1] - cy) < 0]
    bottom_right = [luma(pixels[p]) for p in inner if (p[0] - cx) + (p[1] - cy) >= 0]
    colours = Counter(pixels[p][:3] for p in solid)
    return {
        "box": (min(xs), min(ys), max(xs), max(ys)),
        "pixels": len(solid),
        "colours": len(colours),
        "edge_share": len(edge) / len(solid),
        "dark_edge": dark_edge,
        "edge_luma": edge_luma[len(edge_luma) // 2],
        "inner_luma": inner_luma[len(inner_luma) // 2],
        "light": (sum(top_left) / max(1, len(top_left))) - (sum(bottom_right) / max(1, len(bottom_right))),
        "palette": colours,
    }


def median(values):
    values = sorted(values)
    return values[len(values) // 2] if values else 0


MATERIALS = {
    # hue range in degrees, saturation range, what it is
    "wood": ((18, 40), (0.30, 0.75)),
    "brass": ((36, 56), (0.55, 1.0)),
    "leather": ((0, 16), (0.45, 0.95)),
    "steel": ((0, 360), (0.0, 0.14)),
    "cloth_blue": ((200, 240), (0.4, 1.0)),
    "cloth_green": ((90, 150), (0.35, 1.0)),
}


def main():
    things_dir, pb2_dir, mounts_xml, out_path = sys.argv[1:5]
    sprites = TibiaSprites(things_dir, pb2_dir)
    looktypes = [int(value) for value in re.findall(r'<mount id="\d+" clientid="(\d+)"', open(mounts_xml, encoding="utf-8").read())]
    looktypes = [looktype for looktype in looktypes if looktype < OFFICIAL_BELOW and looktype in sprites.outfits]
    per_direction = [[] for _ in range(4)]
    changes, phases_seen = [], Counter()
    palette = Counter()
    used = 0
    for looktype in looktypes:
        frames = sprites.outfit_frames(looktype)
        if not frames or len(frames["directions"]) < 4 or any(frame is None or frame.size != (64, 64) for frame in [d[0] for d in frames["directions"]]):
            continue
        used += 1
        phases_seen[frames["phases"]] += 1
        for direction in range(4):
            stats = frame_stats(frames["directions"][direction][0])
            if stats:
                per_direction[direction].append(stats)
                palette.update(stats["palette"])
        east = frames["directions"][1]
        for a, b in zip(east, east[1:]):
            if a is None or b is None:
                continue
            pa, pb = a.load(), b.load()
            different = sum(1 for y in range(64) for x in range(64) if pa[x, y] != pb[x, y])
            solid = sum(1 for y in range(64) for x in range(64) if pa[x, y][3] > 128)
            if solid:
                changes.append(different / solid)

    style = {"mounts": used, "phases": phases_seen.most_common(1)[0][0], "directions": {}}
    for index, name in enumerate(("north", "east", "south", "west")):
        rows = per_direction[index]
        style["directions"][name] = {
            "box": [median([row["box"][i] for row in rows]) for i in range(4)],
            "pixels": median([row["pixels"] for row in rows]),
            "colours": median([row["colours"] for row in rows]),
            "edge_share": round(median([row["edge_share"] for row in rows]), 3),
            "dark_edge": round(median([row["dark_edge"] for row in rows]), 3),
            "edge_luma": round(median([row["edge_luma"] for row in rows]), 1),
            "inner_luma": round(median([row["inner_luma"] for row in rows]), 1),
            "light": round(median([row["light"] for row in rows]), 1),
        }
    style["phase_change"] = round(median(changes), 3)

    # the materials' ramps: five of the mounts' own colours each, dark to light
    ramps = {}
    for name, ((hue_low, hue_high), (sat_low, sat_high)) in MATERIALS.items():
        family = Counter()
        for colour, count in palette.items():
            hue, sat, value = colorsys.rgb_to_hsv(colour[0] / 255, colour[1] / 255, colour[2] / 255)
            if hue_low <= hue * 360 <= hue_high and sat_low <= sat <= sat_high and value > 0.12:
                family[colour] += count
        ordered = sorted(family, key=luma)
        if len(ordered) < 20:
            continue
        ramp = []
        for share in (0.08, 0.28, 0.5, 0.72, 0.93):
            # the most used colour near that brightness
            target = luma(ordered[int(share * (len(ordered) - 1))])
            near = [colour for colour in ordered if abs(luma(colour) - target) < 9]
            ramp.append(list(max(near, key=lambda colour: family[colour])))
        ramps[name] = ramp
    # the outline: the dark colours the edges are drawn with
    dark = Counter({colour: count for colour, count in palette.items() if luma(colour) < 45})
    style["outline"] = [list(colour) for colour, _ in dark.most_common(3)]
    style["ramps"] = ramps
    json.dump(style, open(out_path, "w"), indent=1)
    print("mounts measured:", used, "phases:", style["phases"], "a phase changes %.0f%% of the frame" % (style["phase_change"] * 100))
    for name, row in style["directions"].items():
        print(name, row)
    print("outline", style["outline"])
    for name, ramp in ramps.items():
        print(name, ramp)


if __name__ == "__main__":
    main()
