"""The first text of a worn item: a template and the colours of the item's own icon."""

import os
import re

import numpy as np

import paperdoll_wardrobe_kit as kit
from paperdoll_atelier.mould import HERE

# the quantiles of a material's lightness that its six tones are taken from, and where the officials have them
QUANTILES = [0.02, 0.2, 0.45, 0.7, 0.9, 0.985]
OFFICIAL = np.array([7, 18, 30, 43, 57, 77])
LOWEST, HIGHEST = [4, 13, 23, 34, 46, 62], [12, 26, 40, 56, 74, 93]
GREY = -1


def start(item, template):
    """writes items/<name>.txt, never over a file; -> its path and text"""
    look = int(item) if item.isdigit() else kit.NAMES[item]
    name = kit.ITEMS[look][2]
    if not os.path.isfile(f"{HERE}/templates/{template}.txt"):
        raise SystemExit(
            "no such template; there are: " + " ".join(sorted(name[:-4] for name in os.listdir(HERE + "/templates")))
        )
    path = f"{HERE}/items/{re.sub('[^a-z0-9]+', '_', name.lower().replace(chr(39), '')).strip('_')}.txt"
    if os.path.exists(path):
        raise SystemExit(f"{path} is there already")
    lines = [f"name: {name}", f"look: {look}", f"template: {template}", "palette:"]
    lines += [f"{letter} {' '.join(tones)}" for letter, tones in zip("ABCD", materials(kit.icon(look)))]
    with open(path, "w", encoding="utf-8") as file:
        file.write("\n".join(lines) + "\n")
    return "\n".join([path, *lines])


def materials(icon):
    """the icon's materials (at most four), the largest first, each as six tones of its own hue at official lightness"""
    colours = icon[icon[..., 3] > 0][:, :3].astype(float)
    colours = kit.lab(colours[colours @ kit.LUMA > 24])
    hue = np.degrees(np.arctan2(colours[:, 2], colours[:, 1])) % 360
    hue = np.where(np.hypot(colours[:, 1], colours[:, 2]) < 9, GREY, hue)
    left, out = np.ones(len(colours), bool), []
    like = lambda h: left & (hue == GREY if h == GREY else (hue != GREY) & (abs((hue - h + 180) % 360 - 180) < 22))
    while left.sum() > max(8, 0.05 * len(colours)) and len(out) < 4:
        part = like(max([GREY, *range(0, 360, 10)], key=lambda h: like(h).sum()))
        if part.sum() < 4:
            break
        left &= ~part
        out.append((int(part.sum()), ramp(colours[part])))
    return [tones for _, tones in sorted(out, key=lambda t: -t[0])]


def ramp(colours):
    """six tones, dark to light, of colours in CIELAB"""
    light = 0.45 * np.quantile(colours[:, 0], QUANTILES) + 0.55 * OFFICIAL
    light = np.maximum.accumulate(np.clip(light, LOWEST, HIGHEST) + np.arange(6) * 0.01)
    out = []
    for value in light:
        near = np.exp(-(((colours[:, 0] - value) / 14) ** 2)) + 1e-4
        a, b = (colours[:, 1:] * near[:, None]).sum(0) / near.sum() * (0.88 if value > 25 else 0.7)
        out.append("%02x%02x%02x" % kit.rgb_of_lab((value, a, b)))
    return out
