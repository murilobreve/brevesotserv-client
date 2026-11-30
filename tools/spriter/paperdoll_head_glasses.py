# Paper doll: spectacles (see paperdoll_head.py). The icon (two lenses in their rims, the arms) laid upright over the
# face was a speck facing south and a tall lens beside the face facing east. Here they sit on the body's own eyes,
# found in each frame (the face's darkest pixels, its topmost row of them): facing south a lens over each eye in its
# rim, the rims joined at the nose, the arms out to the sides of the head; facing east and west one lens in front of
# the near eye, its arm back along the head to the ear; facing north nothing shows but the arms' ends at the ears.
# Colours from the icon: the lens (what its rims hold), the rim, the arm.
import numpy as np
from scipy import ndimage

from paperdoll_kit import icon, shade_like
from outfit_parts import luma


def _groups(px, k):
    from paperdoll_head import kmeans
    return kmeans(px, k) if len(px) >= k else px


class Spectacles:
    slot = "head"
    archetype = "spectacles"

    def __init__(self, sprites, entry):
        from paperdoll_head_icon import body_for
        self.sprites, self.entry = sprites, entry
        self.key = "item_%d" % entry["id"]
        self.item_id, self.name = entry["id"], entry["name"]
        self.on_top = {0: True, 1: True, 2: True, 3: True}
        self.body = body_for(sprites)
        a = np.array(icon(sprites, entry["id"]).convert("RGBA")).astype(float)
        alpha = a[..., 3] > 0
        rgb = a[..., :3]
        lit = alpha & (rgb.max(-1) >= 50)
        # the lenses: what the rims hold (the inside of the icon's closed loops), else the most coloured pixels
        filled = ndimage.binary_fill_holes(alpha)
        sat = rgb.max(-1) - rgb.min(-1)
        inner = ndimage.binary_erosion(filled, iterations=2) & lit
        lab, n = ndimage.label(inner)
        lens = np.zeros_like(alpha)
        if n:
            sizes = ndimage.sum(inner, lab, range(1, n + 1))
            for i in np.argsort(sizes)[::-1][:2]:
                if sizes[i] >= 4:
                    lens |= lab == i + 1
        if not lens.any():
            lens = lit & (sat >= np.percentile(sat[lit], 80))
        px = rgb[lens]
        px = px[luma(px) >= np.median(luma(px))]  # the glass, not its dark edge
        colours, counts = np.unique(px, axis=0, return_counts=True)
        self.lens = colours[np.argmax(counts)]  # the colour most of it has
        # the rim: round the lenses; the arms: the rest (what is far from the lenses)
        near = ndimage.binary_dilation(lens, iterations=2) & lit & ~lens
        far = lit & ~ndimage.binary_dilation(lens, iterations=3)
        self.rim = np.percentile(rgb[near], 65, axis=0) if near.any() else np.array([200.0, 160, 60])
        if far.any():
            g = _groups(rgb[far], 2)
            # the arm: the group least like the rim (a gold rim, brown arms)
            self.arm = g[np.argmax(np.linalg.norm(g - self.rim, axis=1))]
        else:
            self.arm = self.rim * 0.6

    # the eyes from the head's joint (floored), measured on the body: both facing south, the near one facing east
    # and west (facing west the face hardly shows, low at the front of the head)
    EYES = {2: [(-2, 3), (2, 3)], 1: [(3, 2)], 3: [(0, 5)]}

    def eyes(self, frame):
        """the eyes of the body in this frame (x, y), left to right: where they are on the body, a pixel off where
        the face's dark pixels say so (a pair on one row facing south, the darkest near the place from the side)"""
        from paperdoll_head_hybrid import head_frame
        way = frame[0]
        if way not in self.EYES:
            return []
        h = np.floor(head_frame(frame)[0]).astype(int)
        want = [(h[0] + dx, h[1] + dy) for dx, dy in self.EYES[way]]
        base = self.body.base(frame)
        dark = base["face"] & (base["picture"][..., :3].max(-1) < 60)
        ys, xs = np.nonzero(dark)
        found = set(zip(xs.tolist(), ys.tolist()))
        if way == 2:
            pairs = [((x, y), (x + 4, y)) for x, y in found if (x + 4, y) in found
                     and abs(x - want[0][0]) <= 1 and abs(y - want[0][1]) <= 1]
            return list(pairs[0]) if pairs else want
        near = [p for p in found if abs(p[0] - want[0][0]) <= 1 and abs(p[1] - want[0][1]) <= 1]
        return [min(near, key=lambda p: abs(p[0] - want[0][0]) + abs(p[1] - want[0][1]))] if near else want

    def frame(self, frame):
        way = frame[0]
        out = np.zeros((64, 64, 4), np.uint8)
        alpha = self.body.base(frame)["picture"][..., 3] > 0
        lens = np.zeros((64, 64), bool)
        rim = np.zeros((64, 64), bool)
        arm = np.zeros((64, 64), bool)
        eyes = self.eyes(frame) if way != 0 else []
        cross = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]])
        if way == 2 and len(eyes) >= 2:
            (lx, ly), (rx, ry) = eyes[0], eyes[-1]
            for ex, ey in ((lx, ly), (rx, ry)):
                lens[ey - 1:ey + 1, ex:ex + 2] = True  # over the eye and the pixel beside it
            rim = ndimage.binary_dilation(lens, structure=cross) & ~lens
            y = ly - 1
            # the arms: from the outer rims straight out to the sides of the head
            for x0, step in ((lx - 2, -1), (rx + 3, 1)):
                x = x0
                while 0 <= x < 64 and alpha[y, x] and abs(x - x0) < 4:
                    arm[y, x] = True
                    x += step
        elif way in (1, 3) and eyes:
            front = 1 if way == 1 else -1
            ex, ey = eyes[-1] if way == 1 else eyes[0]
            lx = ex + front
            lens[ey - 1:ey + 1, lx] = True
            rim = ndimage.binary_dilation(lens, structure=cross) & ~lens
            # the arm: back along the head from the rim to the ear
            y, x = ey - 1, lx - 2 * front
            for _ in range(5):
                if not (0 <= x < 64) or not alpha[y, x]:
                    break
                arm[y, x] = True
                x -= front
        elif way == 0:
            # from behind, the arms' ends over the ears: a pixel at each side of the head, at the eyes' height
            from paperdoll_head_hybrid import head_frame
            head, _, up, side, a, b = head_frame(frame)
            y = int(np.floor(head[1] + 1))
            cols = np.nonzero(alpha[y])[0] if 0 <= y < 64 else []
            cols = [x for x in cols if abs(x + 0.5 - head[0]) <= b + 1]
            if cols:
                arm[y, min(cols) + 1] = True
                arm[y, max(cols) - 1] = True
        arm &= ~rim & ~lens
        for mask, rgb in ((arm, self.arm), (rim, self.rim)):
            out[mask, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
            out[mask, 3] = 255
        if lens.any():
            ys, xs = np.nonzero(lens)
            # the glass lit at its upper left
            light = np.where((ys == ys.min()) & (xs == xs.min()), 1.35, 1.0)
            out[ys, xs, :3] = np.clip(shade_like(np.repeat(self.lens[None], len(ys), 0), light), 0, 255).astype(np.uint8)
            out[ys, xs, 3] = 255
        every = lens | rim | arm
        # Tibia's outline where the spectacles stand off the head (not over the face: they lie on it)
        line = ndimage.binary_dilation(every, structure=cross) & ~every & ~alpha
        out[line, :3] = 0
        out[line, 3] = 255
        return out


def choose(sprites, entry):
    from paperdoll_kit import words
    if words(entry["name"], "spectacles", "glasses", "goggles") and not words(entry["name"], "monocle"):
        return Spectacles(sprites, entry)
    return None
