# Measures whether the official outfits share one body, so that a part of one
# can be worn by another (outfit_parts.py):
#   python learn_outfits.py <things dir> <pb2 dir> <server>/data/XML/outfits.xml <out.json>
# For every outfit of outfits.xml and every frame (4 ways, standing and the 8
# walking phases, on foot and mounted) it compares the outfit with the
# Citizen of its sex: where the middle of its whole figure is, and of its
# head (the mask's yellow), against the Citizen's, and how much that distance
# changes along the walk ("wobble"). A wobble under a pixel means the same
# skeleton and the same walk, whatever the clothes; "away" is how far the
# figure's middle is from the Citizen's (a cape or a big weapon pulls it).
# Nothing here is an opinion.
import json
import re
import sys

import numpy as np

from outfit_parts import FRAMES, HEAD, frame_of, mask_labels
from tibia_sprites import TibiaSprites

REFERENCE = {"male": 128, "female": 136}


def middle(labels, part):
    ys, xs = np.nonzero(labels == part)
    return (float(xs.mean()), float(ys.mean())) if len(xs) >= 6 else None


def main():
    sprites = TibiaSprites(sys.argv[1], sys.argv[2])
    text = open(sys.argv[3]).read()
    outfits = [(int(look), name, "female" if kind == "0" else "male")
               for kind, look, name in re.findall(r'<outfit type="(\d)" looktype="(\d+)" name="([^"]*)"', text)]
    reference = {sex: {frame: mask_labels(frame_of(sprites, look, frame, layer=1)) for frame in FRAMES} for sex, look in REFERENCE.items()}
    result = {"reference": REFERENCE, "outfits": {}}
    for look, name, sex in outfits:
        if look not in sprites.outfits:
            continue
        thing = sprites.outfits[look]
        info = thing.frame_group[-1].sprite_info
        if info.pattern_width < 4 or info.layers < 2 or len(info.animation.sprite_phase) != 8 or info.pattern_depth < 2:
            result["outfits"][str(look)] = {"name": name, "sex": sex, "fits": False, "why": "not the players' frame layout"}
            continue
        row = {"name": name, "sex": sex}
        worst = 0.0
        for key in ("figure", "head"):
            offsets = {}
            for frame in FRAMES:
                if key == "figure":
                    def whole(look_):
                        a = np.array(frame_of(sprites, look_, frame))[..., 3] > 0
                        ys, xs = np.nonzero(a)
                        return (float(xs.mean()), float(ys.mean())) if len(xs) else None
                    a, b = whole(REFERENCE[sex]), whole(look)
                else:
                    a, b = middle(reference[sex][frame], HEAD), middle(mask_labels(frame_of(sprites, look, frame, layer=1)), HEAD)
                if a and b:
                    offsets.setdefault((frame[0], frame[3]), []).append((b[0] - a[0], b[1] - a[1]))
            if not offsets:
                row[key] = None
                continue
            away = max(float(np.hypot(*np.mean(v, axis=0))) for v in offsets.values())
            wobble = max(float(max(np.std([p[0] for p in v]), np.std([p[1] for p in v]))) for v in offsets.values())
            row[key] = {"away": round(away, 1), "wobble": round(wobble, 2)}
            if key == "figure":
                worst = wobble
        row["fits"] = worst <= 1.0
        result["outfits"][str(look)] = row
    json.dump(result, open(sys.argv[4], "w"), indent=1)
    rows = [r for r in result["outfits"].values() if r.get("figure")]
    fits = [r for r in rows if r.get("fits")]
    print("%d outfits, %d measured, %d on the Citizen's skeleton (the figure's middle moves with his within a pixel)" % (len(result["outfits"]), len(rows), len(fits)))
    print("figure: median %.1f px from the Citizen's, wobble %.2f px along the walk (worst way and pose)" % (
        float(np.median([r["figure"]["away"] for r in rows])), float(np.median([r["figure"]["wobble"] for r in rows]))))
    heads = [r for r in rows if r.get("head")]
    print("head:   median %.1f px from the Citizen's, wobble %.2f px (%d outfits with a head colour)" % (
        float(np.median([r["head"]["away"] for r in heads])), float(np.median([r["head"]["wobble"] for r in heads])), len(heads)))
    odd = sorted(((r["figure"]["wobble"], r["name"] + " (" + r["sex"] + ")") for r in rows if not r.get("fits")), reverse=True)
    print("not fitting (%d):" % len(odd), ", ".join("%s %.1f" % (name, wobble) for wobble, name in odd[:24]) + (" ..." if len(odd) > 24 else ""))


if __name__ == "__main__":
    main()
