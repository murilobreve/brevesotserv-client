"""The four gem cases of the Store's chests (the owner, 2026-12-27: "uns 4
baús ali no Mythos Coin ... as pessoas têm que ver qual baú que ele tá
abrindo"): the painted gold case in another enamel. Only its yellow paint
changes (hue, how strong, how dark); the latches, the shield and the dirt
stay the painter's.

    python3 gems.py             source/{emerald,sapphire,amethyst,ruby}-{shut,open,mini}.webp
    python3 sheets.py emerald sapphire amethyst ruby
"""
import os
import sys
import cv2
import numpy as np
from PIL import Image
from paint import blur, linear, srgb, step

HERE = os.path.dirname(os.path.abspath(__file__))
# hue in degrees (OKLCH), chroma and lightness of the paint against the gold's
GEMS = {
    'emerald': (158, .98, .80, 0),
    'sapphire': (256, 1.12, .70, .01),
    'amethyst': (304, 1.18, .69, .01),
    'ruby': (24, 1.28, .67, .0),
}
# the shield's gold rim stays: how wide it is round the navy, in each picture
RIM = {'shut': 11, 'open': 11, 'mini': 15}

M1 = np.float32([[.4122214708, .5363325363, .0514459929], [.2119034982, .6806995451, .1073969566], [.0883024619, .2817188376, .6299787005]])
M2 = np.float32([[.2104542553, .7936177850, -.0040720468], [1.9779984951, -2.4285922050, .4505937099], [.0259040371, .7827717662, -.8086757660]])


def shield(l, c, h, alpha, rim):
    """The shield, found by its navy, with its rim."""
    navy = ((np.abs((h - 290 + 180) % 360 - 180) < 32) & (c > .025) & (l < .42) & (alpha > .5)).astype(np.uint8)
    navy = cv2.morphologyEx(navy, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    n, tags, stats, _ = cv2.connectedComponentsWithStats(navy)
    big = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    lines, _ = cv2.findContours((tags == big).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    m = np.zeros(l.shape, np.uint8)
    cv2.fillConvexPoly(m, cv2.convexHull(np.concatenate(lines)), 1)
    return cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * rim + 1, 2 * rim + 1))).astype(np.float32)


def enamel(im, gem, what):
    hue, strong, dark, lift = GEMS[gem]
    a = np.asarray(im.convert('RGBA')).astype(np.float32) / 255
    lab = np.cbrt(np.maximum(linear(a[..., :3]) @ M1.T, 0)) @ M2.T
    l, c, h = lab[..., 0], np.hypot(lab[..., 1], lab[..., 2]), np.degrees(np.arctan2(lab[..., 2], lab[..., 1]))
    out = 1 - blur(shield(l, c, h, a[..., 3], RIM[what]), 1.2)
    paint = step(.025, .06, c) * step(28, 48, h) * step(128, 112, h) * out
    turn = np.radians(hue + (h - 82) * .45)
    # (the lights keep their light: only the body of the paint goes darker)
    l2 = l * (dark + (1 - dark) * step(.82, 1.0, l)) + lift
    c2 = c * strong
    new = np.stack([l2, c2 * np.cos(turn), c2 * np.sin(turn)], -1).astype(np.float32)
    lab = lab * (1 - paint[..., None]) + new * paint[..., None]
    rgb = srgb((lab @ np.linalg.inv(M2).T) ** 3 @ np.linalg.inv(M1).T)
    return Image.fromarray((np.concatenate([np.clip(rgb, 0, 1), a[..., 3:]], -1) * 255 + .5).astype(np.uint8))


if __name__ == '__main__':
    for gem in sys.argv[1:] or GEMS:
        for what in ('shut', 'open', 'mini'):
            enamel(Image.open(f'{HERE}/source/gold-{what}.webp'), gem, what).save(f'{HERE}/source/{gem}-{what}.webp', quality=88, alpha_quality=95, method=6)
        print(gem)
