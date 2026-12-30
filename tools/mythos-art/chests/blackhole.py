"""The Baú do Buraco Negro (item 60290, the reward of the quest A Segunda Mensagem): the silver case painted
black, with a black hole on its shield in place of the wings and the light of its disc inside.

    python blackhole.py        writes source/blackhole-shut.webp, -open.webp and -mini.webp

Then `python sheets.py blackhole` as for any case that is dropped."""
import os

import cv2
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
FRONT = np.float32([(30, 763), (727, 874), (738, 1354), (59, 1226)])  # shape.py's front of the case, in the picture
HOT, DISC, EMBER = (np.float32(c) / 255 for c in ((255, 246, 220), (255, 176, 58), (190, 72, 18)))


def hole(n=1024):
    """The hole, seen from a little over its disc: the light it bends goes round it, and the disc crosses in front."""
    y, x = np.mgrid[0:n, 0:n].astype(np.float32) / n * 2 - 1
    a = np.deg2rad(-18)
    u, v = x * np.cos(a) - y * np.sin(a), x * np.sin(a) + y * np.cos(a)
    r = np.hypot(u, v)
    near = lambda d, w: np.exp(-(d / w) ** 2)
    beam = 1 + .45 * -u / np.maximum(r, .05)  # (the side of the disc that comes this way is brighter)
    halo = near(r - .47, .040) * 1.25 + near(r - .50, .11) * .55
    s = np.hypot(u, v / .20)
    disc = np.clip((s - .50) / .06, 0, 1) * np.clip((.97 - s) / .22, 0, 1) * (.75 + .25 * np.cos(s * 42))
    front = v > 0
    light = halo * beam + np.where(front | (r > .47), disc * beam, 0)
    dark = (r < .44) & ~(front & (disc > .02))
    light = np.where(dark, 0, light)
    t = np.clip(light, 0, 1.6)[..., None]
    c = np.where(t < .6, EMBER + (DISC - EMBER) * t / .6, DISC + (HOT - DISC) * np.clip((t - .6) / .7, 0, 1))
    return c * np.clip(t * 1.1, 0, 1)


def paint(name, flat=False):
    im = np.asarray(Image.open(f'{HERE}/source/silver-{name}.webp').convert('RGBA')).astype(np.float32) / 255
    rgb, a = im[..., :3], im[..., 3]
    h, w = a.shape
    gray, spread = rgb.mean(-1), rgb.max(-1) - rgb.min(-1)
    # the shield: the coloured patch of the front, with what it holds
    near = np.zeros((h, w), np.uint8)
    k = h / 1400 if not flat else None
    box = (int(.24 * w), int(.60 * h), int(.52 * w), int(.93 * h)) if not flat else (int(.18 * w), int(.42 * h), int(.62 * w), int(.98 * h))
    near[box[1]:box[3], box[0]:box[2]] = 1
    mask = ((spread > .16) & (near > 0) & (a > .5)).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)))
    best = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    outline, _ = cv2.findContours((labels == best).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    shield = np.zeros((h, w), np.uint8)
    cv2.drawContours(shield, [cv2.convexHull(max(outline, key=cv2.contourArea))], -1, 255, -1, cv2.LINE_AA)
    shield = cv2.GaussianBlur(shield.astype(np.float32) / 255, (0, 0), 1)[..., None]
    # the enamel: black, its edges still catch the light
    lit = cv2.GaussianBlur(gray, (0, 0), 14)
    edge = np.clip(gray - lit, 0, 1)
    body = (.035 + .17 * gray ** 2.2 + .95 * edge)[..., None] * np.float32([.92, .95, 1.06])
    # what glows inside the open case stays, in the colour of the disc
    if name == 'open':
        glow = np.clip((rgb[..., 2] - rgb[..., 0]) * 3.2, 0, 1) * np.clip(gray * 2.0, 0, 1)
        region = np.zeros((h, w), np.float32)
        region[:int(.68 * h)] = 1
        glow = (cv2.GaussianBlur(glow, (0, 0), 3) * region)[..., None]
        warm = np.clip(gray * 1.35, 0, 1)[..., None]
        body = body * (1 - glow) + (EMBER * .4 + DISC * warm) * warm * glow
    ys, xs = np.where(shield[..., 0] > .5)
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    n = 1024
    if flat:
        cx, cy, rad = (x0 + x1) / 2, y0 + (y1 - y0) * .46, (x1 - x0) * .66
        m = cv2.getPerspectiveTransform(np.float32([(0, 0), (n, 0), (n, n), (0, n)]), np.float32([(cx - rad, cy - rad), (cx + rad, cy - rad * .78), (cx + rad, cy + rad * 1.1), (cx - rad, cy + rad * .9)]))
    else:
        # as it lies on the front: a square of the face round the shield's middle
        face = cv2.getPerspectiveTransform(FRONT, np.float32([(0, 0), (700, 0), (700, 485), (0, 485)]))
        c = cv2.perspectiveTransform(np.float32([[((x0 + x1) / 2, y0 + (y1 - y0) * .46)]]), face)[0, 0]
        r = 118
        q = cv2.perspectiveTransform(np.float32([[(c[0] - r, c[1] - r), (c[0] + r, c[1] - r), (c[0] + r, c[1] + r), (c[0] - r, c[1] + r)]]), np.linalg.inv(face))[0]
        m = cv2.getPerspectiveTransform(np.float32([(0, 0), (n, 0), (n, n), (0, n)]), np.float32(q))
    art = cv2.warpPerspective(hole(n), m, (w, h), flags=cv2.INTER_AREA)
    inner = cv2.erode(shield, np.ones((3, 3), np.uint8), iterations=max(2, int(.006 * w)))
    inner = cv2.GaussianBlur(inner, (0, 0), 1)[..., None] if inner.ndim == 2 else inner
    rim = np.float32([.80, .55, .20]) * (.55 + .6 * gray[..., None])
    plate = np.float32([.012, .012, .020]) + art
    out = body * (1 - shield) + (rim * (1 - inner) + plate * inner) * shield
    out = np.concatenate([np.clip(out, 0, 1), a[..., None]], -1)
    Image.fromarray((out * 255 + .5).astype(np.uint8)).save(f'{HERE}/source/blackhole-{name}.webp', quality=92, method=6)


for name in ('shut', 'open', 'mini'):
    paint(name, name == 'mini')
