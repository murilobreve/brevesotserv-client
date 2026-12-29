"""A small sculptor for the Bomb Arena's pictures: solids by formula, seen from
the game's angle (a point at height z is drawn k*z up and k*z to the left; the
top, the south and the east faces show), lit from above and cut down to sprites.

All lengths are pixels of the sprite. A solid is a function of (x, y, z) that
gives the distance to its surface; a scene is a list of (solid, paint), a
paint a function of (point, normal) that gives a colour (0 to 1) and how much
it shines.
"""
import numpy as np

K = .5
LIGHT = np.float32([-.30, .28, .91])
LIGHT /= np.linalg.norm(LIGHT)
VIEW = np.float32([K, K, 1]) / np.sqrt(1 + 2 * K * K)
HALF = (LIGHT + VIEW) / np.linalg.norm(LIGHT + VIEW)


def rgb(text):
    return np.float32([int(text[i:i + 2], 16) for i in (0, 2, 4)]) / 255


# ------------------------------------------------------------------ solids
def box(cx, cy, z0, z1, w, d, r=1.):
    """w across, d deep, from z0 to z1, its edges rounded by r"""
    half = np.float32([w / 2 - r, d / 2 - r, (z1 - z0) / 2 - r])
    middle = np.float32([cx, cy, (z0 + z1) / 2])

    def f(p):
        q = np.abs(p - middle) - half
        return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - r
    return f


def ball(cx, cy, cz, r, squash=1.):
    c = np.float32([cx, cy, cz])

    def f(p):
        q = p - c
        return np.sqrt(q[..., 0] ** 2 + q[..., 1] ** 2 + (q[..., 2] / squash) ** 2) - r
    return f


def drum(cx, cy, z0, z1, r0, r1=None, round_=.6):
    """a cylinder, or a cone cut short: r0 at the foot, r1 at the top"""
    r1 = r0 if r1 is None else r1

    def f(p):
        t = np.clip((p[..., 2] - z0) / (z1 - z0), 0, 1)
        out = np.hypot(p[..., 0] - cx, p[..., 1] - cy) - (r0 + (r1 - r0) * t) + round_
        up = np.abs(p[..., 2] - (z0 + z1) / 2) - (z1 - z0) / 2 + round_
        return np.hypot(np.maximum(out, 0), np.maximum(up, 0)) + np.minimum(np.maximum(out, up), 0) - round_
    return f


def rod(a, b, r):
    a, b = np.float32(a), np.float32(b)

    def f(p):
        ab = b - a
        t = np.clip(((p - a) @ ab) / (ab @ ab), 0, 1)
        return np.linalg.norm(p - a - t[..., None] * ab, axis=-1) - r
    return f


def minus(f, g, r=0.):
    return lambda p: np.maximum(f(p), -g(p) + r)


def both(*fs):
    return lambda p: np.minimum.reduce([f(p) for f in fs])


# ------------------------------------------------------------------ noise
def _hash(i, seed):
    n = (i[..., 0].astype(np.int64) * 374761393 + i[..., 1].astype(np.int64) * 668265263 + i[..., 2].astype(np.int64) * 2147483647 + seed * 974634777) & 0xffffffff
    n = ((n ^ (n >> 13)) * 1274126177) & 0xffffffff
    return ((n ^ (n >> 16)) & 0xffff) / 65535.


def noise(p, scale, seed=0, octaves=3):
    """0 to 1, smooth, of points (.., 3)"""
    out, amp, total = 0, 1., 0
    q = p / scale
    for o in range(octaves):
        i = np.floor(q).astype(np.int64)
        f = q - i
        f = f * f * (3 - 2 * f)
        v = 0
        for dx in (0, 1):
            for dy in (0, 1):
                for dz in (0, 1):
                    w = np.abs(1 - dx - f[..., 0]) * np.abs(1 - dy - f[..., 1]) * np.abs(1 - dz - f[..., 2])
                    v = v + w * _hash(i + np.int64([dx, dy, dz]), seed + o)
        out, total = out + v * amp, total + amp
        q, amp = q * 2.03 + 7.1, amp * .5
    return out / total


# ------------------------------------------------------------------ paints
def paint(colour, shine=.1, rough=.18, scale=5., seed=1, edge=None, hard=24):
    """one colour, uneven; `edge`: a function of the point, 0 to 1, of worn light edges"""
    c = rgb(colour) if isinstance(colour, str) else np.float32(colour)

    def f(p, n):
        v = 1 + rough * (noise(p, scale, seed) - .5) * 2
        out = c * v[..., None]
        if edge is not None:
            e = edge(p)[..., None]
            out = out * (1 - e) + np.minimum(out * 1.5 + .06, 1) * e
        return out, np.full(p.shape[:-1], shine, np.float32), hard
    return f


# ------------------------------------------------------------------ the picture
def render(scene, w, h, top, origin=(0, 0), bottom=0., over=4, ambient=.42, steps=70, crevice=2.2, shadow=False):
    """(h, w, 4) floats, `over` times finer is averaged. `origin`: the sprite's upper left corner in the scene"""
    u, v = np.meshgrid((np.arange(w * over) + .5) / over + origin[0], (np.arange(h * over) + .5) / over + origin[1])
    start = np.stack([u + K * top, v + K * top, np.full_like(u, top)], -1).astype(np.float32).reshape(-1, 3)
    away = -VIEW
    far = (top - bottom) / VIEW[2]
    t = np.zeros(len(start), np.float32)
    live = np.arange(len(start))
    hit = np.zeros(len(start), bool)
    field = lambda p: np.minimum.reduce([f(p) for f, _ in scene])
    for _ in range(steps):
        if not len(live):
            break
        d = field(start[live] + t[live, None] * away)
        near = d < .03
        hit[live[near]] = True
        t[live] += np.where(near, 0, np.maximum(d * .9, .02))
        live = live[~near & (t[live] < far)]
    out = np.zeros((len(start), 4), np.float32)
    if hit.any():
        p = start[hit] + t[hit, None] * away
        e = .12
        n = np.stack([field(p + np.float32(a) * e) - field(p - np.float32(a) * e) for a in np.eye(3)], -1)
        n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6)
        which = np.argmin(np.stack([f(p) for f, _ in scene]), 0)
        colour, shine, hard = np.zeros((len(p), 3), np.float32), np.zeros(len(p), np.float32), np.full(len(p), 20., np.float32)
        glow = np.zeros(len(p), np.float32)
        for index, (_, coat) in enumerate(scene):
            mine = which == index
            if mine.any():
                got = coat(p[mine], n[mine])
                colour[mine], shine[mine], hard[mine] = got[0], got[1], got[2]
                if len(got) > 3:
                    glow[mine] = got[3]
        light = np.clip(n @ LIGHT, 0, 1)
        # what stands close by keeps the light out
        dark = np.clip(field(p + n * crevice) / crevice, 0, 1)
        dark = .45 + .55 * dark
        if shadow:
            s, clear = np.full(len(p), 1.2, np.float32), np.ones(len(p), np.float32)
            for _ in range(14):
                d = field(p + n * .3 + LIGHT * s[:, None])
                clear = np.minimum(clear, np.clip(d * 5 / s + .15, 0, 1))
                s += np.clip(d, .5, 6)
            light = light * (.35 + .65 * clear)
        lit = (ambient + (1 - ambient) * 1.12 * light) * dark
        spark = np.clip(n @ HALF, 0, 1) ** hard * shine
        out[hit, :3] = np.clip(colour * np.maximum(lit, glow)[:, None] + spark[:, None], 0, 1)
        out[hit, 3] = 1
    out = out.reshape(h * over, w * over, 4)
    out[..., :3] *= out[..., 3:]
    out = out.reshape(h, over, w, over, 4).mean((1, 3))
    out[..., :3] /= np.maximum(out[..., 3:], 1e-6)
    return out


def sprite(a, outline=(.05, .045, .07), sharp=.55, alpha=.45, contrast=1.08):
    """hard edges, crisp inside, a dark line round it: the way the game's items are drawn"""
    solid = a[..., 3] >= alpha
    c = a[..., :3].copy()
    w = solid.astype(np.float32)
    total, weight = np.zeros_like(c), np.zeros_like(w)
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        s = np.roll(w, (dy, dx), (0, 1))
        total += np.roll(c * w[..., None], (dy, dx), (0, 1))
        weight += s
    around = total / np.maximum(weight, 1)[..., None]
    c = np.where((weight > 0)[..., None], c + sharp * (c - around), c)
    c = np.clip((c - .4) * contrast + .4, 0, 1)
    out = np.zeros(a.shape, np.float32)
    out[solid, :3], out[solid, 3] = c[solid], 1
    if outline is not None:
        near = np.zeros_like(solid)
        near[1:] |= solid[:-1]
        near[:-1] |= solid[1:]
        near[:, 1:] |= solid[:, :-1]
        near[:, :-1] |= solid[:, 1:]
        ring = near & ~solid
        out[ring, :3], out[ring, 3] = outline, 1
    return out


def image(a):
    from PIL import Image
    return Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8), 'RGBA')
