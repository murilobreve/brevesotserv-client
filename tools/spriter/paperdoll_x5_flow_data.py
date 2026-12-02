# Paper doll x5 "flow": the training / validation set of the motion transfer (paperdoll_x5_flow.py).
# Every piece of an official outfit as paperdoll_molds.piece cuts it, in all 72 frames, picture + mask channel:
#   body   the torso and arms of each male outfit that fits the Citizen's skeleton (bare, and with both addons)
#   head   the curated headgear library (tibia-headgear-v4.npz)
#   legs / feet   the legs library's variants of the male outfits
#   python paperdoll_x5_flow_data.py <things> <pb2> <out.npz> [slots]
# out.npz: <slot>_frames (n, 72, 64, 64, 5) uint8 (r, g, b, a, channel), <slot>_keys (n, 2) look and addon bits.
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def build(sprites, slots=("head", "body", "legs", "feet"), log=print):
    import paperdoll_molds as M
    import paperdoll_v4_retrieval_legs as L
    from outfit_parts import FRAMES
    outfits = json.load(open(os.path.join(HERE, "tibia-outfits.json")))["outfits"]
    males = sorted(int(k) for k, v in outfits.items() if v["sex"] == "male" and v["fits"])
    out = {}
    for slot in slots:
        moulds = []
        if slot == "head":
            index, _, _ = M.head_library()
            for look, bits in index:
                moulds.append((look, tuple(a for a in (0, 1, 2) if bits >> a & 1), "head"))
        elif slot == "body":
            for look in males:
                moulds.append((look, (), "body"))
            for look in males:
                moulds.append((look, (1, 2), "body"))
        else:
            for look, _, name in L.library()["variants"]:
                if int(look) in males:
                    moulds.append((int(look), tuple(int(a) for a in name.split("+") if a != "0"), slot))
        frames, keys = [], []
        for k, mould in enumerate(moulds):
            try:
                stack = np.zeros((72, 64, 64, 5), np.uint8)
                for i, f in enumerate(FRAMES):
                    picture, channel = M.piece(sprites, mould, f)
                    stack[i, ..., :4], stack[i, ..., 4] = picture, channel
            except Exception as error:
                log("skip", mould, error)
                continue
            if (stack[::9, ..., 3] > 0).reshape(8, -1).sum(1).min() < 6:
                continue  # a piece with (almost) nothing in a standing frame
            frames.append(stack)
            keys.append((mould[0], sum(1 << a for a in mould[1])))
            if k % 20 == 0:
                log(slot, k, len(moulds))
        out[slot + "_frames"] = np.stack(frames)
        out[slot + "_keys"] = np.array(keys, np.int32)
    return out


if __name__ == "__main__":
    sys.path.insert(0, sys.argv[2])
    from tibia_sprites import TibiaSprites
    slots = sys.argv[4].split(",") if len(sys.argv) > 4 else ("head", "body", "legs", "feet")
    data = build(TibiaSprites(sys.argv[1], sys.argv[2]), slots)
    np.savez_compressed(sys.argv[3], **data)
    print("ok", {k: v.shape for k, v in data.items()})
