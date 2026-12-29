"""The blast of the Bomb Arena, an effect a tile: the middle, the two straight
pieces and the four ends of the cross, that meet without a seam and last as
long as the server's fire burns (config.flameTime: the last frames only fade and burn nobody); the splinters
of a crate, the marks on the floor before the fire and the lava, and the winner's fireworks. See draw_arena.py."""
import numpy as np

from solid import image, noise, rgb

KINDS = ('middle', 'across', 'down', 'east', 'west', 'south', 'north')
FRAMES = 8
MS = 62  # 8 x 62 = 496
# how thick the cross is, frame by frame, and how white
THICK = (.44, .84, 1.0, .97, .92, .80, .56, .26)
WHITE = (1.0, .92, .74, .62, .50, .34, .12, .0)
STEPS = ((.0, '7a1410'), (.10, 'c42d0e'), (.24, 'ee6614'), (.42, 'ffa62a'), (.60, 'ffd85a'), (.78, 'fff3b4'), (.93, 'ffffff'))


def flame(kind, frame):
    n = 32
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) + .5
    x, y = xx - 16, yy - 16
    half = 13.2 * THICK[frame]
    end = {'east': x, 'west': -x, 'south': y, 'north': -y}.get(kind)
    across = np.abs(y) if kind in ('across', 'east', 'west') else np.abs(x)
    if kind == 'middle':
        # both ways at once, and a round heart
        d = np.minimum(np.minimum(np.abs(x), np.abs(y)) / half, np.hypot(x, y) / (half * 1.28))
    elif end is None:
        d = across / half
    else:
        # it narrows to a rounded tip
        tip = np.clip((end + 3) / (15.5 * (.55 + .45 * THICK[frame])), 0, None)
        d = np.sqrt((across / half) ** 2 + tip ** 2.4)
    # licks along the edge, the same at every seam: they go round the tile
    t = frame * 1.7
    s = (x if kind in ('across', 'east', 'west') else y) * 2 * np.pi / 32
    if kind == 'middle':
        lick = .05 * np.sin(4 * np.arctan2(y, x) + t)
    else:
        lick = (.085 * np.sin(2 * s + t) + .06 * np.sin(3 * s - t * 1.6)) * (1 + .4 * np.sign(y if kind in ('across', 'east', 'west') else x))
    grain = noise(np.stack([xx * .9, yy * .9, np.full_like(xx, frame * 5.)], -1), 4., 3, 2) - .5
    v = 1 - d + lick * (d > .3) + grain * .30 * np.clip(d, 0, 1)
    heart = v * (.52 + .60 * WHITE[frame])
    out = np.zeros((n, n, 4), np.float32)
    for level, colour in STEPS:
        m = (v > 0) & (heart > level)
        out[m, :3], out[m, 3] = rgb(colour), 1
    # at the last it breaks into tongues
    if frame >= FRAMES - 2:
        gone = noise(np.stack([xx, yy, np.full_like(xx, 40. + frame)], -1), 5., 9, 2) > (.62 if frame == FRAMES - 2 else .50)
        out[gone] = 0
    return image(out)


def splinters(frame, frames=6):
    """a crate goes to pieces: first the crate itself, cracked through, then five boards of it that fly out, away from the
    middle, where its power comes to light"""
    from PIL import Image, ImageDraw
    import pieces
    n, over = 64, 4
    if frame == 0:
        im = Image.new('RGBA', (n, n))
        im.paste(image(pieces.crate(0)), (32, 32))
        pen = ImageDraw.Draw(im)
        for line in ([(46, 33), (44, 39), (49, 44), (45, 51), (48, 60)], [(49, 44), (55, 41), (61, 45)], [(45, 51), (38, 48), (34, 53)]):
            pen.line([(x + 1, y + 1) for x, y in line], fill=(255, 214, 130, 255), width=1)
            pen.line(line, fill=(38, 20, 10, 255), width=2)
        return im
    im = Image.new('RGBA', (n * over, n * over))
    pen = ImageDraw.Draw(im)
    rng = np.random.RandomState(11)
    t = frame / (frames - 1.)
    for i in range(5):
        a, v = (i + .5 * rng.rand()) * np.pi * 2 / 5 + .3, 8 + 2 * rng.rand()
        far = 3 + v * t ** .7
        x, y = 47 + np.cos(a) * far, 46 + np.sin(a) * far * .85 - 48 * t * (1 - t)
        turn = a + t * (2 + 1.6 * rng.rand()) * (1 if i % 2 else -1)
        long_, wide = 5.6, 2.4
        c, s = np.cos(turn), np.sin(turn)
        at = lambda u, w, dx=0, dy=0: ((x + dx + u * long_ * c - w * wide * s) * over, (y + dy + u * long_ * s + w * wide * c) * over)
        box = ((-1, -1), (1, -1), (1, 1), (-1, 1))
        pen.polygon([at(u, w, 1.1, 1.3) for u, w in box], fill=(60, 32, 14, 255))  # the board's edge
        pen.polygon([at(u, w) for u, w in box], fill=(196, 128, 58, 255) if i % 2 else (222, 160, 88, 255), outline=(74, 42, 20, 255), width=over)
        pen.line([at(-.75, -.3), at(.75, -.3)], fill=(243, 196, 124, 255), width=over)
        pen.line([at(-.75, .45), at(.3, .45)], fill=(150, 92, 40, 255), width=over)
    a = np.asarray(im.resize((n, n), Image.LANCZOS)).copy()
    a[..., 3] = np.where(a[..., 3] > 120, 255, 0)
    if frame == frames - 1:
        a[::2, ::2, 3] = 0
        a[1::2, 1::2, 3] = 0
    return Image.fromarray(a)


def warning(frame):
    """the floor a bomb is about to burn: a floor item, so under the bomb and the players"""
    n = 32
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) + .5
    edge = np.minimum(np.minimum(xx, n - xx), np.minimum(yy, n - yy))
    beat = (1., .88, .74, .88)[frame]
    out = np.zeros((n, n, 4), np.float32)
    out[..., :3] = rgb('ff4212')
    out[..., 3] = np.where(edge < 1, 0, np.where(edge < 3, .95, .50 + .14 * np.clip(1 - edge / 12, 0, 1))) * beat
    return image(out)


def falling(step):
    """the tile the lava takes in 3, 2 and 1: yellow, under a shadow that grows with what is coming down"""
    n = 32
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) + .5
    edge = np.minimum(np.minimum(xx, n - xx), np.minimum(yy, n - yy))
    out = np.zeros((n, n, 4), np.float32)
    out[..., :3] = rgb(('ffd23c', 'ffb51e', 'ff8a12')[step])
    out[..., 3] = np.where(edge < 1, 0, np.where(edge < 3, .96, .62))
    size = (.34, .66, 1.)[step]
    d = np.maximum(np.abs(xx - 16), np.abs(yy - 16)) + .28 * np.minimum(np.abs(xx - 16), np.abs(yy - 16))  # square, its corners off
    shadow = d < 12.5 * size
    out[shadow, :3], out[shadow, 3] = rgb('1a0f04'), .78
    return image(out)


def landing(frame, frames=7):
    """the lava's stone comes down on its tile: two frames in the air, then the blow: a flash, a ring of dust, embers; 64 x 64,
    its tile the lower right one"""
    import pieces
    n = 64
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) + .5
    out = np.zeros((n, n, 4), np.float32)
    stone = pieces.stone()
    if frame < 2:
        up = (26, 11)[frame]
        for tall, wide, colour in ((22, 13, 'b8330e'), (16, 11, 'ff7a1e'), (9, 8, 'ffd25a')):  # the fire it drags behind it
            h = (36 - up - yy) / tall
            lick = 2.6 * np.sin(xx * .9 + frame * 2.1) * np.clip(h, 0, 1)
            m = (h > -.6) & (h < 1) & (np.abs(xx - 48.5 + lick) < wide * np.sqrt(np.clip(1 - np.clip(h, 0, 1), 0, 1)))
            out[m, :3], out[m, 3] = rgb(colour), 1
        art = np.zeros_like(out)
        art[32 - up:64 - up, 32:64] = stone[:32, :32]
        m = art[..., 3] > .5
        out[m] = art[m]
        out[m, 3] = 1
        return image(out)
    t = (frame - 2) / (frames - 3.)
    cx, cy = 47.5, 49.
    d = np.hypot(xx - cx, (yy - cy) * 1.25)
    far = 7.5 + 5.6 * t ** .6
    wide = 4.2 * (1 - t) + 1.
    grain = noise(np.stack([xx, yy, np.full_like(xx, 20. + frame)], -1), 3.2, 4, 2) - .5
    ring = np.abs(d - far + 2.6 * grain) < wide
    out[ring, :3], out[ring, 3] = rgb('8a7468'), 1
    light = ring & (d + 2 * grain < far - wide * .15) & (yy < cy)
    out[light, :3] = rgb('c9b3a2')
    if frame == 2:
        m = d < 12
        out[m, :3], out[m, 3] = rgb('ffd25a'), 1
        m = d < 9
        out[m, :3] = rgb('fff6cf')
    rng = np.random.RandomState(7)
    for k in range(11):  # the embers, thrown up and falling back
        a, v = np.pi * (1.08 + .84 * (k + .7 * rng.rand()) / 11.), 13 + 17 * rng.rand()
        s = .25 + .75 * t
        x, y = cx + np.clip(np.cos(a) * v * s * .8, -40, 14), cy + np.sin(a) * v * s * 1.35 + 26 * s * s
        m = np.hypot(xx - x, yy - y) < 1.9 - .8 * t
        out[m, :3], out[m, 3] = rgb('ffe08a' if t < .3 else ('ff8a22' if t < .8 else 'c23a10')), 1
    if t > .45:
        gone = noise(np.stack([np.floor(xx / 2), np.floor(yy / 2), np.full_like(xx, 80. + frame)], -1), 1.2, 9, 1) > 1.02 - t * .5
        out[gone & (d < 40)] = 0
    return image(out)


def firework(hue, frame, frames=9):
    """the winner's: a rocket's flash, a ball of sparks that opens and falls, 64 x 64"""
    n = 64
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) + .5
    deep, full, pale = (rgb(c) for c in {'gold': ('c25a00', 'ffc21c', 'fff6b8'), 'blue': ('1546c8', '35b4ff', 'd6f6ff'), 'red': ('b01030', 'ff4a5a', 'ffd6d0')}[hue])
    out = np.zeros((n, n, 4), np.float32)
    t = (frame + 1.) / frames

    def dot(x, y, r, colour):
        m = np.hypot(xx - x, yy - y) < r
        out[m, :3], out[m, 3] = colour, 1
    cx, cy = 32., 30.
    if frame < 2:
        dot(cx, cy, (6, 10)[frame], full)
        dot(cx, cy, (4, 7)[frame], pale)
    open_ = 1 - (1 - t) ** 2.6
    for ring, (count, far) in enumerate(((12, 27.), (9, 17.), (5, 8.))):
        for k in range(count):
            a = 2 * np.pi * (k + .5 * (ring % 2)) / count + .13 * ring
            for tail in range(9, -1, -1):  # each spark and what it leaves behind
                s = max(0., open_ - tail * .055 * (1 - .35 * t))
                x, y = cx + np.cos(a) * far * s, cy + np.sin(a) * far * s + 9 * (max(0., t - tail * .02)) ** 2.4
                size = (1.9 if tail < 2 else 1.5 - tail * .08) * (1 if t < .62 else 1.5 - t * .8)
                dot(x, y, size, (pale if t < .5 else full) if tail == 0 else (full if tail < 6 else deep))
    if t > .6:  # it goes out spark by spark
        gone = noise(np.stack([np.floor(xx / 2), np.floor(yy / 2), np.full_like(xx, 60. + frame)], -1), 1.2, 9, 1) > 1.18 - t * .72
        out[gone] = 0
    return image(out)
