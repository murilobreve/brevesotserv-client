"""From the passes (linear light) to the pictures of the game."""
import sys, os
import numpy as np
import OpenEXR
from PIL import Image, ImageFilter, ImageDraw

PASSES = os.environ.get('CHEST_PASSES') or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'passes')


def blur(a, r):
    """Gaussian blur of a float array (h, w[, c])."""
    if r <= 0:
        return a
    n = int(np.ceil(r * 3))
    k = np.exp(-.5 * (np.arange(-n, n + 1) / r) ** 2)
    k /= k.sum()
    out = a
    for axis in (0, 1):
        pad = [(0, 0)] * a.ndim
        pad[axis] = (n, n)
        q = np.pad(out, pad)
        out = np.apply_along_axis(lambda v: np.convolve(v, k, 'valid'), axis, q) if a.ndim == 2 else np.stack([np.apply_along_axis(lambda v: np.convolve(v, k, 'valid'), axis, q[..., c]) for c in range(a.shape[-1])], -1)
    return out.astype(np.float32)


def soft(x, a=.62, top=1.0):
    """Leaves the tones alone up to `a`, then bends towards white: no burnt patches."""
    return np.where(x < a, x, a + (top - a) * (1 - np.exp(-(np.maximum(x, a) - a) / (top - a) * .85)))


def tone(rgb, keep=.55):
    """The soft bend, keeping part of the hue: gold burns to a warm yellow, not to lemon."""
    m = np.maximum(rgb.max(-1, keepdims=True), 1e-5)
    return (rgb * (soft(m) / m)) * keep + soft(rgb) * (1 - keep)


def srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= .0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - .055)


def linear(x):
    return np.where(x <= .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4)


def grade(rgb, sat=1.10, contrast=1.08, lift=.0):
    """In display values: a little more colour and contrast."""
    g = (rgb * np.array([.30, .59, .11], np.float32)).sum(-1, keepdims=True)
    rgb = np.clip(g + (rgb - g) * sat, 0, 1)
    return np.clip((rgb - .46) * contrast + .46 + lift, 0, 1)


def resize(pre, w, h):
    """Premultiplied linear picture to w x h."""
    ch = [Image.fromarray(np.ascontiguousarray(pre[..., c])).resize((w, h), Image.LANCZOS) for c in range(pre.shape[-1])]
    return np.stack([np.asarray(c) for c in ch], -1)


def crisp(rgb, al, amount, r=.6):
    """Sharpens display values, only inside the object."""
    if not amount:
        return rgb
    w = blur(al, r) + 1e-4
    low = np.stack([blur(rgb[..., c] * al, r) / w for c in range(3)], -1)
    return np.clip(rgb + (rgb - low) * amount, 0, 1)


def shadow(size, ss, corners, wide=5.5, tight=1.6, dark=.62, drop=1.5):
    """What the chest leaves on the floor: its foot's outline, blurred twice."""
    w, h = size
    im = Image.new('L', (w * ss, h * ss))
    ImageDraw.Draw(im).polygon([(x * ss, (y + drop) * ss) for x, y in corners], fill=255)
    a = np.asarray(im).astype(np.float32) / 255
    s = np.maximum(blur(a, wide * ss) * .72, blur(a, tight * ss) * .95)
    return np.clip(s, 0, 1) * dark


def finish(light, al, w, h, sharp=.35, halo=None, sat=1.10, contrast=1.08, floor=None):
    """light: premultiplied linear colour (h, w, 3) of everything added up; al its alpha.
    halo: extra light around (premultiplied linear), floor: the shadow's alpha. Gives an RGBA picture."""
    rgb = light / np.maximum(al, 1e-4)[..., None]
    rgb = srgb(tone(rgb))
    rgb = grade(rgb, sat, contrast)
    pre = np.concatenate([linear(rgb) * al[..., None], al[..., None]], -1).astype(np.float32)
    o = resize(pre, w, h)
    a = np.clip(o[..., 3], 0, 1)
    c = np.clip(srgb(np.clip(o[..., :3] / np.maximum(a, 1e-3)[..., None], 0, 1)), 0, 1)
    c = crisp(c, a, sharp)
    lin = linear(c) * a[..., None]
    if floor is not None:
        f = np.clip(resize(floor[..., None], w, h)[..., 0], 0, 1)
        a = a + f * (1 - a)
    if halo is not None:
        lin, a = glow_over(lin, a, np.clip(resize(halo, w, h), 0, None))
    out = np.concatenate([srgb(lin / np.maximum(a, 1e-4)[..., None]), a[..., None]], -1)
    return Image.fromarray((np.clip(out, 0, 1) * 255 + .5).astype(np.uint8))


def glow_over(lin, a, halo):
    """Adds light where there may be nothing under it: it brings its own alpha."""
    k = 1 - np.exp(-halo.max(-1) * 1.0)
    c = halo / np.maximum(halo.max(-1, keepdims=True), 1e-4)
    lin = lin + (1 - lin) * (c * k[..., None])
    return lin, a + (1 - a) * k


def load(name):
    """A pass by its name, (h, w, 4) premultiplied linear."""
    with OpenEXR.File(f'{PASSES}/{name}.exr') as f:
        ch = f.channels()
        if 'RGBA' in ch:
            return np.array(ch['RGBA'].pixels, np.float32)
        return np.stack([np.array(ch[c].pixels, np.float32) for c in 'RGBA'], -1)
