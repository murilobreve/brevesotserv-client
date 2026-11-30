# Paper doll: a miner's helmet (see paperdoll_head.py). Its icon is drawn small and tall, its lamp's glow running up
# the dome to the flame, so the helmet read as a cone. Here it is what it is: a round dome over the top of the head,
# a brim round it (a flat ellipse, the same in every way: its rim in the icon's gold, its underside dark), and on the
# dome's front, over the brow, a small lamp (its casing, its bright lens) with its flame over it. The lamp faces where
# the face does: in the middle facing south, at the front edge of the profile facing east and west, hidden by the
# dome facing north. Colours from the icon: the dome's browns, the brim's gold, the lamp's brass, the flame's red and
# yellow.
import math

import numpy as np
from scipy import ndimage

from paperdoll_kit import icon, shade_like
from outfit_parts import luma


def _pick(rgb, q):
    """the colour at the q-th percentile of brightness"""
    order = np.argsort(luma(rgb))
    return rgb[order[int(np.clip(round(q / 100.0 * (len(order) - 1)), 0, len(order) - 1))]].astype(float)


class MinerHelmet:
    slot = "head"
    archetype = "miner's helmet"
    lift = 0.32  # the brim's middle: head_a times this above the head's centre (the brow, over the eyes)

    def __init__(self, sprites, entry):
        self.sprites, self.entry = sprites, entry
        self.key = "item_%d" % entry["id"]
        self.item_id, self.name = entry["id"], entry["name"]
        self.on_top = {0: True, 1: True, 2: True, 3: True}
        a = np.array(icon(sprites, entry["id"]).convert("RGBA")).astype(float)
        alpha = a[..., 3] > 0
        rgb = a[..., :3]
        lum = rgb.max(-1)
        ys, xs = np.nonzero(alpha)
        y0, y1 = ys.min(), ys.max() + 1
        H = y1 - y0
        widths = np.array([np.ptp(np.nonzero(alpha[y])[0]) + 1 if alpha[y].any() else 0 for y in range(alpha.shape[0])])
        rows = np.arange(alpha.shape[0])[:, None] + np.zeros_like(alpha, int)
        brim = int(np.argmax(np.where(np.arange(alpha.shape[0]) >= y0 + 0.4 * H, widths, -1)))
        sat = rgb.max(-1) - rgb.min(-1)
        lit = ndimage.binary_erosion(alpha) & (lum >= 40)  # not its outline (a dark red)
        # the dome: the browns between the lamp's glow and the brim (not its gold plate)
        dome = lit & (rows >= y0 + 0.45 * H) & (rows < brim - 1) & (luma(rgb) < 150)
        px = rgb[dome] if dome.sum() >= 6 else rgb[lit]
        self.dome = np.array([_pick(px, q) for q in (10, 35, 65, 92)])
        # the brim's rim: its brightest, most coloured pixels about the brim's row
        rim = lit & (np.abs(rows - brim) <= 2) & (sat >= 60)
        self.rim = _pick(rgb[rim], 85) if rim.any() else np.clip(self.dome[3] * 1.4, 0, 255)
        self.under = self.dome[0] * 0.55
        # the lamp's brass: the bright glow over the dome; the flame: the icon's top
        glow = lit & (rows >= y0 + 0.2 * H) & (rows < y0 + 0.5 * H)
        self.brass = _pick(rgb[glow], 75) if glow.any() else np.array([230.0, 200, 110])
        top = lit & (rows < y0 + 0.3 * H)
        if top.any():
            t = rgb[top]
            self.red = t[np.argmax(t[:, 0] - t[:, 1])]
            self.yellow = t[np.argmax(luma(t))]
        else:
            self.red, self.yellow = np.array([230.0, 20, 0]), np.array([255.0, 240, 140])

    def frame(self, frame):
        from paperdoll_head_hybrid import head_frame
        way = frame[0]
        head, _, up, side, a, b = head_frame(frame)
        out = np.zeros((64, 64, 4), np.uint8)
        gy, gx = np.mgrid[0:64, 0:64]
        rel = np.stack([gx + 0.5 - head[0], gy + 0.5 - head[1]], -1)
        c = head + up * (a * self.lift)
        X, Y = gx + 0.5 - c[0], gy + 0.5 - c[1]
        # the dome: higher than the head (it stands off the hair), above the brim's middle
        # (upright on the screen, as the brim: it is round, the same in every way)
        dome = ((X / (b + 0.6)) ** 2 + (Y / (a + 0.5)) ** 2 <= 1.0) & (Y < 0.0)
        # the brim: a flat ellipse round it, a little wider than the dome
        rx = b + 1.2
        ry = rx * 0.4
        disc = (X / rx) ** 2 + (Y / ry) ** 2 <= 1.0
        brim = disc & ~dome
        colour = np.zeros((64, 64, 3))
        # the dome lit from the upper left: four browns by the light, its foot (by the brim) the darkest
        if dome.any():
            ys, xs = np.nonzero(dome)
            dx = (xs + 0.5 - xs.mean()) / max(1.0, np.ptp(xs) / 2.0)
            dy = (ys + 0.5 - ys.min()) / max(1.0, np.ptp(ys))
            light = np.clip(0.55 - 0.45 * dx - 0.55 * dy + 0.25, 0, 0.999)
            colour[ys, xs] = self.dome[(light * 4).astype(int)]
        # the brim: its top the dome's brown, its rim the icon's gold band, its front edge and underside dark
        if brim.any():
            shade = 1.0 + 0.18 * np.clip(-X / rx, -1, 1)
            colour[brim] = shade_like(np.repeat(self.dome[1][None], brim.sum(), 0), shade[brim])
            band = brim & np.roll(dome, 1, 0)  # the brim's row right under the dome
            colour[band] = shade_like(np.repeat(self.rim[None], band.sum(), 0), shade[band])
            edge = brim & ~np.roll(disc, -1, 0)  # its lowest row: the underside seen at its front
            colour[edge] = self.under
        hat = dome | brim
        out[hat, :3] = np.clip(colour[hat], 0, 255).astype(np.uint8)
        out[hat, 3] = 255
        lamp = np.zeros((64, 64), bool)
        if way != 0 and dome.any():
            # the lamp on the dome's front, over the brow: its row just above the brim's middle
            row = int(math.floor(c[1] - 1.5))
            cols = np.nonzero(dome[row])[0] if 0 <= row < 64 else []
            if len(cols):
                if way == 2:
                    from paperdoll_head import FACE
                    fx = c + side * (FACE[2][0] * b)
                    x = int(np.clip(math.floor(fx[0]), cols.min() + 1, cols.max() - 1))
                    body = [(x - 1, row, 0.8), (x, row, 1.15), (x + 1, row, 0.7), (x - 1, row + 1, 0.8),
                            (x + 1, row + 1, 0.7)]
                    lens = [(x, row + 1)]
                    flame_x = x
                else:
                    front = 1 if way == 1 else -1
                    x = cols.max() if way == 1 else cols.min()
                    body = [(x - front, row, 1.0), (x, row, 1.1), (x - front, row + 1, 0.75)]
                    lens = [(x, row + 1), (x + front, row + 1)]
                    flame_x = x
                for px, py, k in body:
                    if 0 <= px < 64 and 0 <= py < 64:
                        out[py, px, :3] = np.clip(shade_like(self.brass[None], np.array([k * 0.95]))[0], 0, 255)
                        out[py, px, 3] = 255
                        lamp[py, px] = True
                for px, py in lens:
                    if 0 <= px < 64 and 0 <= py < 64:
                        out[py, px, :3] = np.clip(shade_like(self.yellow[None], np.array([1.2]))[0], 0, 255)
                        out[py, px, 3] = 255
                        lamp[py, px] = True
                # the flame over the lamp: its yellow heart, its red tip
                for py, rgb in ((row - 1, self.yellow), (row - 2, self.red)):
                    if 0 <= py < 64:
                        out[py, flame_x, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
                        out[py, flame_x, 3] = 255
                        lamp[py, flame_x] = True
        every = hat | lamp
        cross = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]])
        line = ndimage.binary_dilation(every, structure=cross) & ~every
        # the lamp's own outline over the dome (not over the brim under it)
        line |= ndimage.binary_dilation(lamp, structure=cross) & dome & ~lamp
        out[line, :3] = 0
        out[line, 3] = 255
        return out


def choose(sprites, entry):
    from paperdoll_kit import words
    if words(entry["name"], "mining", "miner", "miner's"):
        return MinerHelmet(sprites, entry)
    return None
