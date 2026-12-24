"""The case in space: the camera the pictures were drawn with, and its lid,
which is cut out of them and turned round its hinge.

Lengths are in widths of the case; x to the right along the front, y to the
back, z up. The camera and the sizes were fitted to the corners seen in the
pictures (source/), so what is thrown back through it lands where it was."""
import cv2
import numpy as np

PIC = (1024, 1400)                                    # the pictures' size
CENTRE = (512., 958.)
AZ, EL, ROLL = .48983, .32283, -.00524               # the camera: to the right of the front, above it
DIST, TX, TY, F = 9.3583, .00563, -.33125, 6980.3
SEAM = (1.033, .743, .644)                            # width, depth, height where the lid meets the body
LIP, TOP = .702, (.937, .766, .780)                   # the lip's upper edge; the flat top
HINGE = (-.091, .108, .839)                           # of the open lid: its axis' shift (back, up) and how deep it is drawn
GONE = 91
OPEN = 95.7                                           # how far it stands open, in degrees
RIM = [(296, 126), (986, 177), (957, 655), (279, 575)]   # the open lid's rim in its picture, from the front left corner on
SEAM_SEEN = [(30, 763), (727, 874), (989, 709)]         # where the shut lid really ends: front left, front right, back right
FOOT = [(59, 1226), (738, 1354), (962, 1185), (300, 1078)]
MOUTH = [(84, 748), (716, 858), (938, 703), (292, 627)]  # the open body's inner edge, same order

# the line where the shut lid ends (over the padlock's plate, which stays on the body)
CUT = [(20, 752), (31, 759), (40, 766), (60, 774), (80, 779), (100, 783), (140, 789), (150, 791), (222, 799), (240, 802), (300, 810),
       (400, 823), (480, 834), (503, 839), (578, 851), (600, 855), (660, 864), (723, 867), (740, 863), (755, 856), (770, 846), (800, 828),
       (860, 793), (900, 769), (940, 744), (975, 718), (986, 705), (1010, 690)]
SLITS = [(31, 148), (224, 500), (580, 658), (728, 986)]   # from where to where nothing stands before it
# the open lid with its strikes; the hinges stay on the body
LID = [(250, 60), (1010, 60), (1010, 560), (962, 612), (948, 640), (924, 661), (900, 664), (893, 657), (800, 644), (797, 656), (780, 653),
       (640, 638), (440, 617), (412, 613), (412, 599), (322, 588), (320, 602), (304, 597), (286, 582), (250, 560)]
HOOKS = [(250, 60), (1010, 60), (1010, 176), (940, 171), (800, 155), (480, 128), (330, 120), (250, 120)]   # its strikes, above its edge
PLATE = (664, 826, 727, 874)                          # the padlock's plate, over the lid's lip
LOCK = [(664, 828), (727, 836), (727, 905), (736, 918), (736, 1000), (662, 1000), (662, 915), (668, 890)]


def _view():
    c = np.array([np.sin(AZ) * np.cos(EL), -np.cos(AZ) * np.cos(EL), np.sin(EL)])
    right = np.array([np.cos(AZ), np.sin(AZ), 0])
    up = np.cross(c, right)
    up = up if up[2] > 0 else -up
    return c, right * np.cos(ROLL) + up * np.sin(ROLL), -right * np.sin(ROLL) + up * np.cos(ROLL)


def project(points):
    p = np.asarray(points, float)
    c, r, u = _view()
    k = F / (DIST - p @ c)
    return np.stack([CENTRE[0] + k * (p @ r + TX), CENTRE[1] - k * (p @ u + TY)], -1)


def _turn(points, angle, s):
    """The lid at `angle`; s (0 to 1) brings in how the open one is drawn."""
    dy, dz, k = HINGE[0] * s, HINGE[1] * s, 1 + (HINGE[2] - 1) * s
    a = np.radians(angle)
    p = np.asarray(points, float)
    y, z = (p[:, 1] - SEAM[1] / 2) * k, p[:, 2] - SEAM[2]
    return np.stack([p[:, 0], SEAM[1] / 2 + dy + y * np.cos(a) + z * np.sin(a), SEAM[2] + dz - y * np.sin(a) + z * np.cos(a)], -1)


def _rim(a, b):
    """A point of the rim's plane: a from left to right, b from front to back."""
    return np.array([[(x - .5) * SEAM[0], (y - .5) * SEAM[1], SEAM[2]] for x, y in zip(a, b)])


_quad = np.float32([(0, 0), (1, 0), (1, 1), (0, 1)])
_open = cv2.getPerspectiveTransform(_quad, np.float32(RIM))


def _seen(a, b):
    return cv2.perspectiveTransform(np.float32(np.stack([a, b], -1))[None], _open)[0]


def lid(angle, points):
    """Where the lid's points are seen at `angle`; the open one lands on its picture."""
    s = float(np.clip(angle / OPEN, 0, 1))
    s = s * s * (3 - 2 * s)
    p = np.asarray(points, float)
    a, b = p[:, 0] / SEAM[0] + .5, p[:, 1] / SEAM[1] + .5
    flat = _rim(a, b)
    return project(_turn(p, angle, s)) + s * (_seen(a, b) - project(_turn(flat, OPEN, 1)))


def _area(q):
    x, y = q[:, 0], q[:, 1]
    return .5 * float(np.sum(x * np.roll(y, -1) - y * np.roll(x, -1)))


def faces(angle):
    """The lid's faces to draw at `angle`, far ones first: (what, corners in the picture,
    corners seen, how clear it is, how much light falls on it against the picture's)."""
    out = []
    # (the open picture shows a thinner lid, its sides already in it: the drawn ones fold into it)
    fold = 1 - float(np.clip((angle - 25) / (GONE - 25), 0, 1)) ** 1.3
    clear = 1 - float(np.clip((angle - 70) / (GONE - 70), 0, 1))
    s = float(np.clip(angle / OPEN, 0, 1))
    w, d, z = SEAM
    e = .012
    lip, top = z + (LIP - z), TOP[2]
    def shell(q):
        rest = np.array([c[:3] for c in q], float)
        now = rest.copy()
        now[:, 2] = z + (rest[:, 2] - z) * fold
        src, dst = project(rest), lid(angle, now)
        for i, c in enumerate(q):
            if len(c) > 3:
                dst[i] += (SEAM_SEEN[c[3]] - src[i]) * (1 - s)
                src[i] = SEAM_SEEN[c[3]]
        return src, dst, rest
    W, Dp = w / 2 + e, d / 2 + e
    tw, td = TOP[0] / 2 + e, TOP[1] / 2 + e
    walls = {
        'top': [(-tw, -td, top), (tw, -td, top), (tw, td, top), (-tw, td, top)],
        'slope': [(-tw, -td, top), (tw, -td, top), (W, -Dp, lip), (-W, -Dp, lip)],
        'end': [(tw, -td, top), (tw, td, top), (W, Dp, lip), (W, -Dp, lip)],
        'lip': [(-W, -Dp, lip), (W, -Dp, lip), (w / 2, -d / 2, z, 1), (-w / 2, -d / 2, z, 0)],
        'lipend': [(W, -Dp, lip), (W, Dp, lip), (w / 2, d / 2, z, 2), (w / 2, -d / 2, z, 1)],
    }
    light = np.array([-.45, -.55, .70])
    light /= np.linalg.norm(light)
    for name, q in walls.items() if angle < GONE else ():
        src, dst, rest = shell(q)
        if _area(src) * _area(dst) <= 0 or abs(_area(dst)) < 40:
            continue
        n = np.cross(rest[1] - rest[0], rest[3] - rest[0])
        n = n / np.linalg.norm(n)
        n = n if n @ _view()[0] > 0 else -n
        a = np.radians(angle)
        m = np.array([n[0], n[1] * np.cos(a) + n[2] * np.sin(a), -n[1] * np.sin(a) + n[2] * np.cos(a)])
        out.append((name, src, dst, clear, float(np.clip((.55 + max(0, m @ light)) / (.55 + max(0, n @ light)), .62, 1.30))))
    a, b = np.float32([-.06, 1.06, 1.06, -.06]), np.float32([-.16, -.16, 1.05, 1.05])
    src, dst = _seen(a, b), lid(angle, _rim(a, b))
    if _area(src) * _area(dst) > 0 and abs(_area(dst)) > 40:
        out.append(('inside', src, dst, 1.0, 1.0))
    return out


def matte(points, soft=.8):
    """A polygon of the pictures as a mask with a soft edge."""
    m = np.zeros((PIC[1], PIC[0]), np.uint8)
    cv2.fillPoly(m, [np.round(np.float32(points) * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
    return cv2.GaussianBlur(m.astype(np.float32) / 255, (0, 0), soft)
