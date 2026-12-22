"""Paper doll: what the rarity materials need to know about each layer.

On a figure a rare piece changes material (modules/game_shaders/shaders/fragment/rarity_doll.frag): its main
colour becomes obsidian, a galaxy, a diamond..., its trims keep their own or take a second one. A shader sees one
pixel at a time, so this measures each layer beforehand and writes modules/game_paperdolls/equipment_shades.lua:

    main   the hue classes that are the piece's main material, as bits (1 greys and tans, 2 red, 4 yellow,
           8 green, 16 blue, 32 purple: cls() of the shader), the fewest that cover COVER of its pixels
    low    where its light begins (a percentile of the main material's luminance)
    high   where it is at its brightest
    gain   what brings its lightest pixels near white
    skin   1 when a face or hands are drawn in the layer (they stay as they are)

Levels are rounded, so that the pieces share few variants of the shader.

    python3 tools/spriter/paperdoll_shades.py <things dir> <dir with appearances_pb2.py> [file.npz ...] [--write]

The .npz files (as paperdoll_pack_frames.py takes them) replace the pack's pictures of their looks. Without
--write it only reports. Run it again whenever layers change. Needs Pillow, numpy and protobuf.
"""
import collections
import os
import re
import sys

import numpy as np

from tibia_sprites import TibiaSprites

HERE = os.path.dirname(os.path.abspath(__file__))
MODULE = os.path.join(HERE, "..", "..", "modules", "game_paperdolls")
LUMA = np.array([.299, .587, .114])
COVER = .60
# a face or a hand is drawn in these (looked at: brown leather has the tones of skin too); a new open helmet goes here
SKIN = {3202, 3203, 3205, 3209, 3214, 3216, 3221, 3225, 3242, 3248, 3257, 3260, 3266,
        3385, 3387, 3403, 3405, 3427, 3469}
POSES = (2, 0, 0, 0), (1, 1, 3, 0)  # way, moving, phase, mounted: facing south, and walking east


def hsv(rgb):
    top, low = rgb.max(-1), rgb.min(-1)
    d = np.maximum(top - low, 1e-6)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    h = np.where(top == r, ((g - b) / d) % 6, np.where(top == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    return np.where(top - low > .001, h, 0), (top - low) / np.maximum(top, .001), top


def classes(rgb):
    """cls() of rarity_doll.frag"""
    h, s, v = hsv(rgb)
    out = np.select([h < 18, h < 68, h < 165, h < 250, h < 340], [1, 2, 3, 4, 5], 1)
    grey = (s < .30) | ((s < .52) & ((h < 50) | (h > 345)) & ~((h > 38) & (v > .85)))
    return np.where(grey, 0, out)


def skin_tone(rgb):
    """the tones rarity_doll.frag leaves alone when SKIN is 1"""
    h, s, v = hsv(rgb)
    return (h > 14) & (h < 40) & (s > .20) & (s < .60) & (v > .62)


def measure(pictures, skin):
    rgb = np.concatenate([p[p[..., 3] > 40][:, :3] / 255 for p in pictures])
    light = rgb @ LUMA
    keep = light >= .1
    if skin:
        keep &= ~skin_tone(rgb)
    rgb, light = rgb[keep], light[keep]
    if len(rgb) < 5:
        return 63, .3, .7, 1., skin
    kinds = classes(rgb)
    count = np.bincount(kinds, minlength=6)
    main, covered = 0, 0
    for kind in np.argsort(-count, kind="stable"):
        main |= 1 << int(kind)
        covered += count[kind]
        if covered >= COVER * len(rgb):
            break
    own = light[(main >> kinds) & 1 == 1]
    low, high = np.percentile(own, (42, 96))
    # no more than a tenth of it at full light: a pale piece is not to be all glare
    while ((own - low) / max(high - low, .05) > .88).mean() > .09 and high < 1.6:
        high = high * 1.05 + .005
    gain = np.clip(.78 / max(np.percentile(light, 92), .2), 1, 1.75)
    low = round(float(low) / .1) * .1
    high = max(low + .2, round(float(high) / .2) * .2 + (.1 if round(low * 10) % 2 else 0))
    return main, low, high, 1.5 if gain > 1.25 else 1., skin


def runs(looks):
    """3201, 3203-3206"""
    out = []
    for look in sorted(looks):
        if out and out[-1][1] == look - 1:
            out[-1][1] = look
        else:
            out.append([look, look])
    return ",".join(str(a) if a == b else "%d-%d" % (a, b) for a, b in out)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) < 2:
        sys.exit(__doc__)
    sprites = TibiaSprites(args[0], args[1])
    drawn = {}
    for path in args[2:]:
        pack = np.load(path)
        for name in pack.files:
            drawn[tuple(map(int, name.split("_")))] = pack[name]

    def frame(look, pose):
        if (look,) + pose in drawn:
            return drawn[(look,) + pose]
        way, moving, phase, mounted = pose
        return np.asarray(sprites.outfit_frame(look, addon=1, direction=way, moving=bool(moving),
                                               phase=phase, mounted=bool(mounted)))

    text = open(os.path.join(MODULE, "equipment_layers.lua"), encoding="latin-1").read()
    groups, missing = collections.defaultdict(list), []
    for look, name, slot in re.findall(r'look = (\d+), name = "([^"]*)", priority = (\d+)', text):
        look, slot = int(look), int(slot)
        if look not in sprites.outfits:
            missing.append(look)
            continue
        kind = measure([frame(look, pose) for pose in POSES], int(look in SKIN))
        groups[kind].append(look)
        if "--list" in sys.argv:
            print(look, name, slot, "main %d low %.2f high %.2f gain %.2f skin %d" % kind)
    lines = ["-- Generated by tools/spriter/paperdoll_shades.py: what rarity_doll.frag needs to know about each layer. Do not",
             "-- edit; run the tool again. { main colour classes as bits, low, high, gain (in hundredths), skin, looks }",
             "EquipmentDolls = EquipmentDolls or {}", "EquipmentDolls.SHADES = {"]
    for (kinds, low, high, gain, skin), looks in sorted(groups.items()):
        lines.append('    { %d, %d, %d, %d, %d, "%s" },' % (kinds, round(low * 100), round(high * 100), round(gain * 100), skin, runs(looks)))
    lines.append("}")
    print("layers: %d | kinds: %d | not in the pack: %s" % (sum(map(len, groups.values())), len(groups), missing or "none"))
    if "--write" in sys.argv:
        with open(os.path.join(MODULE, "equipment_shades.lua"), "w", encoding="latin-1", newline="\n") as f:
            f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
