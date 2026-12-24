"""One case: its two pictures taken apart (body, lid, padlock) and put together at any angle of the lid."""
import os
from paint import *
import shape

HERE = os.path.dirname(os.path.abspath(__file__))
SS = 4                               # drawn this much larger, then shrunk
_shut = _open = None


class Canvas:
    """Where the pictures land: `scale` pixels of the game a pixel of the picture."""
    def __init__(self, w, h, scale, x, floor):
        self.w, self.h, self.scale = w, h, scale
        self.m = np.array([[scale, 0, x - 509.5 * scale], [0, scale, floor - 1345 * scale], [0, 0, 1]], float)

    def at(self, points):
        p = np.asarray(points, float)
        return np.stack([p[:, 0] * self.scale + self.m[0, 2], p[:, 1] * self.scale + self.m[1, 2]], -1)


class Case:
    def __init__(self, tier):
        self.tier = tier
        shut, opened = (read(f'{HERE}/source/{tier}-{k}.webp') for k in ('shut', 'open'))
        lid = shape.matte([(-20, 400), (1044, 400), (1044, 690)] + shape.CUT[::-1] + [(-20, 752)])[..., None]
        lock = shape.matte(shape.LOCK)[..., None]
        self.shut = shut
        self.lock = shut * lock
        self.under = shut * (1 - lid) * (1 - lock)
        # (the lid's lip goes on under the padlock's plate)
        x0, y0, x1, y1 = shape.PLATE
        hole = np.zeros(shut.shape[:2], np.uint8)
        hole[y0:y1, x0:x1] = 255
        c = (srgb(shut[..., :3]) * 255).astype(np.uint8)
        filled = linear(cv2.inpaint(c, hole, 9, cv2.INPAINT_TELEA).astype(np.float32) / 255)
        w = blur(hole.astype(np.float32) / 255, 1.2)[..., None]
        whole = shut * (1 - w) + np.concatenate([filled, np.ones_like(w)], -1) * w
        self.lid = blur((whole * lid).astype(np.float32), .5)
        gone = shape.matte(shape.LID)[..., None]
        self.inside = blur((opened * gone).astype(np.float32), .5)
        hooks = shape.matte(shape.HOOKS)[..., None]
        self.hooks, self.inside = self.inside * hooks, self.inside * (1 - hooks)
        self.body = opened * (1 - gone)
        self.opened = opened
        lit = opened[..., :3].max(-1)
        self.lit = (blur(np.maximum(shape.matte(shape.MOUTH, 5), shape.matte([(316, 160), (942, 212), (918, 642), (310, 574)], 4)), 2) * np.clip(lit * 4, 0, 1))[..., None]

    def layer(self, a, view, dy=0):
        m = view.m.copy()
        m[1, 2] += dy
        m = np.diag([SS, SS, 1.]) @ m
        m[0, 2] += SS / 2 - .5
        m[1, 2] += SS / 2 - .5
        return cv2.warpPerspective(a, m, (view.w * SS, view.h * SS), flags=cv2.INTER_LINEAR)

    def draw(self, view, angle, power=1.0, change=1.0, fall=None):
        """change: from the shut body (0) to the open one (1); fall: (how far, how clear) of the padlock."""
        more = lambda a, m: np.concatenate([a[..., :3] * (1 + (power - 1) * m), a[..., 3:]], -1).astype(np.float32)
        out = self.layer(more(self.body, self.lit), view)
        if change < 1:
            out = over(self.layer(self.under, view) * (1 - change), out)
        for name, src, dst, clear, light in shape.faces(angle):
            q = view.at(dst) * SS
            a = more(self.inside, self.lit) + self.hooks * step(50, 84, angle) if name == 'inside' else self.lid
            m = cv2.getPerspectiveTransform(np.float32(src), np.float32(q))
            f = cv2.warpPerspective(a, m, (view.w * SS, view.h * SS), flags=cv2.INTER_LINEAR)
            mask = np.zeros(f.shape[:2], np.uint8)
            c = q.mean(0)
            grown = q + (q - c) / np.maximum(np.linalg.norm(q - c, axis=1, keepdims=True), 1) * 1.6
            cv2.fillConvexPoly(mask, np.round(grown * 16).astype(np.int32), 255, cv2.LINE_AA, 4)
            f = f * (mask.astype(np.float32) / 255 * clear)[..., None]
            f[..., :3] *= light
            out = over(f, out)
        if fall:
            out = over(self.layer(self.lock, view, fall[0]) * fall[1], out)
        return out
