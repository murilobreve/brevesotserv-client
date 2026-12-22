"""Paper doll: pictures to judge the wardrobe's drawings by (the command show of paperdoll_wardrobe.py).

A row per look: its icon; the figure going south, east, north and west, in a step south, east and north, mounted south,
east and north; under it the same small, as a player sees it, with official outfits beside. With steps, all of them
instead: a line per way, standing, the eight steps, mounted, its first four steps.
"""

import numpy as np
from PIL import Image, ImageDraw

import paperdoll_wardrobe_kit as kit

COMPANY = ("steel helmet", "plate armor", "plate legs", "steel boots")
OFFICIALS = (268, 633, 1210, 131, 512)  # Nightmare, two knights, a golden and a warrior outfit
GROUND, ZOOM, SMALL, SIZE = (104, 112, 96), 5, 2, 46
RIDING = {2: (14, 4), 1: (4, 14), 0: (18, 14), 3: (14, 18)}  # the upper left corner of a mounted figure
VIEWS = [
    *((way, False, 0, False) for way in (2, 1, 0, 3)),
    *((2, True, 2, False), (1, True, 6, False), (0, True, 4, False)),
    *((way, False, 0, True) for way in (2, 1, 0)),
]


def figure(layers, pose, zoom):
    """the dressed body, cut to where it stands"""
    left, top = RIDING[pose[0]] if pose[3] else (18, 18)
    image = layers if isinstance(layers, Image.Image) else kit.dressed({k: f[pose] for k, f in layers.items()}, pose)
    return image.crop((left, top, left + SIZE, top + SIZE)).resize((SIZE * zoom,) * 2, Image.NEAREST)


def views(layers):
    """the ten views large, and small with the officials"""
    out = Image.new("RGB", (len(VIEWS) * SIZE * ZOOM, SIZE * (ZOOM + SMALL)), GROUND)
    large = [figure(layers, pose, ZOOM) for pose in VIEWS]
    small = [figure(layers, pose, SMALL) for pose in VIEWS]
    small += [figure(kit.coloured(o, VIEWS[k], (1, 2)), VIEWS[k], SMALL) for o in OFFICIALS for k in (0, 1)]
    for line, zoom, y in ((large, ZOOM, 0), (small, SMALL, SIZE * ZOOM)):
        for i, image in enumerate(line):
            out.paste(image, (i * SIZE * zoom, y), image)
    return out


def steps(layers):
    lines = [
        [
            (way, moving, phase, mounted)
            for mounted, last in ((False, 8), (True, 4))
            for moving, phase in kit.STANDING + kit.WALKING[:last]
        ]
        for way in (2, 1, 0, 3)
    ]
    zoom = 3
    out = Image.new("RGB", (len(lines[0]) * SIZE * zoom, len(lines) * SIZE * zoom), GROUND)
    for j, line in enumerate(lines):
        for i, pose in enumerate(line):
            image = figure(layers, pose, zoom)
            out.paste(image, (i * SIZE * zoom, j * SIZE * zoom), image)
    return out


def save(path, looks, company, frames, together=False, all_steps=False):
    """company: what the figure wears besides, but for the slot of the look itself"""
    slot = lambda look: kit.ITEMS[look][1]
    rows = []
    for shown in [looks] if together else [[look] for look in looks]:
        layers = {look: frames(look) for look in shown}
        layers |= {look: frames(look) for look in company if slot(look) not in map(slot, shown)}
        picture = (steps if all_steps else views)(layers)
        side = Image.new("RGB", (36 * ZOOM, picture.height), GROUND)
        write = ImageDraw.Draw(side)
        for k, look in enumerate(shown[:6]):
            zoom = ZOOM if len(shown) == 1 else 2
            icon = Image.fromarray(kit.icon(look)).resize((32 * zoom,) * 2, Image.NEAREST)
            x, y = 4 + k % 2 * 90, 4 + k // 2 * 90
            write.text((x, y), f"{look} {kit.ITEMS[look][2]}"[: 28 if len(shown) == 1 else 14], fill="white")
            side.paste(icon, (x, y + 14), icon)
        rows.append(np.hstack([np.asarray(side), np.asarray(picture)]))
    Image.fromarray(np.vstack(rows)).save(path)
    print(path)
