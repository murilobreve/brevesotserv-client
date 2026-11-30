# Checks drawn frames against what learn_style.py measured on the official
# mounts, with the same counts:
#   python check_style.py <style json> <frames dir>
# The frames are <way>.png and <way>_<phase>.png (norte, leste, sul, oeste),
# as carrinho.py writes them. Prints one line per way, the official number
# beside ours, and what is out of the mounts' range.
import json
import os
import sys

from PIL import Image

from learn_style import frame_stats

WAYS = {"north": "norte", "east": "leste", "south": "sul", "west": "oeste"}


def main():
    style = json.load(open(sys.argv[1]))
    folder = sys.argv[2]
    problems = []
    print("%-6s %-22s %-22s %s" % ("", "official (median)", "ours", ""))
    for way, name in WAYS.items():
        official = style["directions"][way]
        ours = frame_stats(Image.open(os.path.join(folder, name + ".png")).convert("RGBA"))
        box = ours["box"]
        rows = [
            ("box", "%d,%d-%d,%d" % tuple(official["box"]), "%d,%d-%d,%d" % box),
            ("pixels", official["pixels"], ours["pixels"]),
            ("colours", official["colours"], ours["colours"]),
            ("black edge", "%.0f%%" % (official["dark_edge"] * 100), "%.0f%%" % (ours["dark_edge"] * 100)),
            ("inner luma", official["inner_luma"], round(ours["inner_luma"], 1)),
            ("light top left", "+%.1f" % official["light"], "%+.1f" % ours["light"]),
        ]
        for label, theirs, mine in rows:
            print("%-6s %-12s %-18s %-18s" % (name, label, theirs, mine))
        if ours["dark_edge"] < 0.98:
            problems.append(name + ": the outline is not black all around")
        if ours["light"] <= 0:
            problems.append(name + ": the light does not come from the top left")
        if not 0.5 <= ours["colours"] / official["colours"] <= 1.6:
            problems.append(name + ": %d colours, the mounts have about %d" % (ours["colours"], official["colours"]))
        if not 0.6 <= ours["inner_luma"] / official["inner_luma"] <= 1.5:
            problems.append(name + ": luma %.0f, the mounts' is about %.0f" % (ours["inner_luma"], official["inner_luma"]))
        image = Image.open(os.path.join(folder, name + ".png")).convert("RGBA").load()
        border = [(x, y) for x in range(64) for y in range(64) if x in (0, 63) or y in (0, 63)]
        if any(image[p][3] and sum(image[p][:3]) > 30 for p in border):
            problems.append(name + ": cut by the edge of the frame")
        changes = []
        for phase in range(8):
            a = Image.open(os.path.join(folder, "%s_%d.png" % (name, phase))).convert("RGBA")
            b = Image.open(os.path.join(folder, "%s_%d.png" % (name, (phase + 1) % 8))).convert("RGBA")
            pa, pb = a.load(), b.load()
            solid = [(x, y) for y in range(64) for x in range(64) if pa[x, y][3] or pb[x, y][3]]
            changes.append(sum(1 for p in solid if pa[p] != pb[p]) / max(1, len(solid)))
        print("%-6s %-12s %-18s %-18s" % (name, "phase change", "%.0f%%" % (style["phase_change"] * 100), "%.0f%%" % (sum(changes) / len(changes) * 100)))
    print("\n".join(problems) if problems else "inside the mounts' range")


if __name__ == "__main__":
    main()
