"""Pictures as linear light with premultiplied alpha (h, w, 4), and back."""
import io
import os
import cv2
import imagequant
import numpy as np
import oxipng
from PIL import Image


def blur(a, r):
    return cv2.GaussianBlur(a, (0, 0), r) if r > 0 else a


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= .0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - .055)


def linear(x):
    return np.where(x <= .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4)


def read(path):
    a = np.asarray(Image.open(path).convert('RGBA')).astype(np.float32) / 255
    return np.concatenate([linear(a[..., :3]) * a[..., 3:], a[..., 3:]], -1).astype(np.float32)


def shrink(a, w, h):
    return cv2.resize(a, (w, h), interpolation=cv2.INTER_AREA)


def over(top, under):
    return top + under * (1 - top[..., 3:])


def tone(rgb, a=.72):
    """Bends what is too bright towards white and keeps its hue: no burnt patches."""
    m = np.maximum(rgb.max(-1, keepdims=True), 1e-5)
    s = np.where(m < a, m, a + (1 - a) * (1 - np.exp(-(np.maximum(m, a) - a) / (1 - a))))
    c = rgb * (s / m)
    return c + (1 - c) * .35 * step(1.0, 3.0, m)


def light_over(pre, halo):
    """Adds light where there may be nothing under it: it brings its own alpha."""
    m = halo.max(-1, keepdims=True)
    k = 1 - np.exp(-m)
    c, a = pre[..., :3], pre[..., 3:]
    return np.concatenate([c + (1 - c) * (halo / np.maximum(m, 1e-4)) * k, a + (1 - a) * k], -1)


def shown(pre, sharp=0, sat=1, contrast=1):
    """To an RGBA picture; `sharp` works inside the object only."""
    a = np.clip(pre[..., 3:], 0, 1)
    c = srgb(np.clip(pre[..., :3] / np.maximum(a, 1e-3), 0, 1)).astype(np.float32)
    if sharp:
        w = blur(a[..., 0], .7)[..., None] + 1e-4
        c = np.clip(c + (c - blur(c * a, .7) / w) * sharp * step(.35, .95, a), 0, 1)
    if sat != 1 or contrast != 1:
        g = (c * np.float32([.30, .59, .11])).sum(-1, keepdims=True)
        c = np.clip((np.clip(g + (c - g) * sat, 0, 1) - .46) * contrast + .46, 0, 1)
    return Image.fromarray((np.concatenate([c, a], -1) * 255 + .5).astype(np.uint8))


def save(path, im, colors=256, dither=.75):
    """A PNG as small as it gets; with `colors`, of its own palette."""
    a = np.asarray(im.convert('RGBA')).copy()
    a[a[..., 3] < 2] = 0
    im = Image.fromarray(a)
    if colors:
        im = imagequant.quantize_pil_image(im, dithering_level=dither, max_colors=colors, min_quality=0, max_quality=96)
    b = io.BytesIO()
    im.save(b, 'PNG')
    data = oxipng.optimize_from_memory(b.getvalue(), level=5, strip=oxipng.StripChunks.all())
    open(path, 'wb').write(data)
    print(os.path.basename(path), im.size, len(data), flush=True)
    return len(data)
