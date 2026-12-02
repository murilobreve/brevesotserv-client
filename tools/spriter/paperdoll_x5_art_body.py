# Paper doll x5 "art_body": body armours RETOUCHED BY HAND, the four standing frames only (S, E, N, W).
#
# No official mould gives these items their identity (the demon armor's spikes, the paladin armor's red cape, the
# dark lord's skull clasp, the native armor's feather collar, the lavos armor's glowing orbs; and the integrator's
# gaps: fur armor, leopard armor, coat, earthsoul tabard). Each starts from the INTEGRATOR'S layer
# (paperdoll_x5_final: make_final, or one of its candidates when the gate's pick is the wrong object), drawn on the
# x5 base body (paperdoll_x5_basebody.BaseBodyX5), and is then retouched as a pixel artist would, with explicit
# pixel operations: ASCII patches, pixel lists, ramp recolours of a selection, erasing what does not belong (a held
# stick, a hat-like pauldron over the head), then the 1 px outline closed. Palette: ramps from the item's icon, at
# most 3 materials, a 1 px black outline where the layer meets the background, light from the top-left; the
# official shading stays wherever the retouch does not touch.
#
#   standing(item_id, sprites=None) -> {"S": 64x64x4 uint8, "E": .., "N": .., "W": ..}   (the layer only)
#   ITEMS                            -> the retouched item ids
#   make_x5(sprites, entry)          -> engine: 72 frames by paperdoll_x5_flow.animate(standing, "body", sprites)
#                                       when that module exists, else each way's standing frame held still
#   python paperdoll_x5_art_body.py save [ids]      writes <scratch>/pd/x5/art/<item id>.npz (arrays S, E, N, W)
#
# The figure leans along the up-left diagonal (Tibia's projection): the head is up-left, the feet down-right.
# Facing S and E the front shows (collar, clasp, orbs, buttons), facing N and W the back (cape, back plate).
import os

import numpy as np

import paperdoll_molds as M
from outfit_parts import FRAMES, HEAD, luma

HERE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = "/tmp/claude-0/-home-user/982a56b6-c70a-5d10-ad60-91d56c2c99f2/scratchpad"
THINGS = os.path.join(HERE, "..", "..", "data", "things", "1525")
ITEMS_XML = "/home/user/brevesotserv/data/items/items.xml"
WAYS = {"S": 2, "E": 1, "N": 0, "W": 3}
K = (0, 0, 0)
_state = {}


def _sprites():
    if "sprites" not in _state:
        import paperdoll_all as A
        if "sprites" not in A._state:
            A._init(os.path.abspath(THINGS), SCRATCH + "/mapper", os.path.join(HERE, "tibia-body.json"))
        _state["sprites"] = A._state["sprites"]
    return _state["sprites"]


def _body(sprites):
    import paperdoll_x5_final as FIN
    return FIN.body_of(sprites)


def _entry(sprites, item_id):
    if "catalog" not in _state:
        from paperdoll_kit import catalog
        _state["catalog"] = {e["id"]: e for e in catalog(sprites, ITEMS_XML)}
    return _state["catalog"][int(item_id)]


def frame(way):
    return (WAYS[way], False, 0, False)


def hexes(text):
    """'380000 7a0000 ...' -> [(r, g, b), ...]"""
    return [tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) for h in text.split()]


# ------------------------------------------------------------------ the canvas of one way

class Plate:
    """one way's layer under retouch: .a the 64x64x4 picture, .head where the body's head is, .figure where the
    naked body is, .face the body's face"""

    def __init__(self, sprites, way, picture):
        self.way, self.a = way, np.array(picture, np.uint8)
        b = _body(sprites).base(frame(way))
        self.figure = b["alpha"] > 0
        self.face = np.asarray(b["face"], bool)
        self.head = M.zones(sprites, frame(way)) == HEAD
        self.skin = b["picture"]

    # selections ----------------------------------------------------
    def box(self, x0, y0, x1, y1):
        m = np.zeros((64, 64), bool)
        m[y0:y1 + 1, x0:x1 + 1] = True
        return m

    def there(self):
        return self.a[..., 3] > 0

    def lum(self):
        return luma(self.a[..., :3].astype(float))

    def grey(self, tolerance=30):
        rgb = self.a[..., :3].astype(int)
        return self.there() & (rgb.max(-1) - rgb.min(-1) < tolerance)

    def near(self, colour, tolerance=40):
        d = np.abs(self.a[..., :3].astype(int) - np.array(colour)).sum(-1)
        return self.there() & (d <= tolerance)

    def hue(self, lo, hi, sat=0.25):
        """layer pixels whose hue (degrees) is in [lo, hi) and saturation >= sat"""
        rgb = self.a[..., :3].astype(float) / 255
        mx, mn = rgb.max(-1), rgb.min(-1)
        d = np.where(mx - mn == 0, 1, mx - mn)
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
        s = np.where(mx == 0, 0, (mx - mn) / np.where(mx == 0, 1, mx))
        return self.there() & (s >= sat) & (mx - mn > 0) & (h >= lo) & (h < hi)

    # operations ----------------------------------------------------
    def recolour(self, sel, ramp, steps):
        """the selected pixels onto a ramp by their brightness: steps = the luma under which each ramp colour
        but the last applies (len(ramp) - 1 thresholds); the artist's shading stays, in the new material"""
        L = self.lum()
        index = np.searchsorted(np.asarray(steps, float), L, side="right")
        ramp = np.asarray(ramp, np.uint8)
        sel = sel & self.there()
        self.a[sel, :3] = ramp[index[sel]]

    def erase(self, sel):
        self.a[sel] = 0

    def px(self, colour, *points):
        for x, y in points:
            self.a[y, x] = tuple(colour) + (255,)

    def patch(self, x0, y0, rows, key):
        """an ASCII patch with its top-left at (x0, y0): '.' or ' ' leaves the pixel, '_' erases it, any other
        character is a colour of key"""
        for j, row in enumerate(rows):
            for i, c in enumerate(row):
                if c in ". ":
                    continue
                x, y = x0 + i, y0 + j
                if c == "_":
                    self.a[y, x] = 0
                else:
                    self.a[y, x] = tuple(key[c]) + (255,)

    def line(self, colour, x0, y0, x1, y1):
        n = max(abs(x1 - x0), abs(y1 - y0))
        for i in range(n + 1):
            t = i / n if n else 0
            self.px(colour, (int(round(x0 + (x1 - x0) * t)), int(round(y0 + (y1 - y0) * t))))

    def drop_specks(self, size=3):
        """components of the layer smaller than size pixels that touch only the background: noise"""
        from scipy import ndimage
        a = self.there()
        parts, n = ndimage.label(a, structure=np.ones((3, 3)))
        near = ndimage.binary_dilation(self.figure, structure=np.ones((3, 3)))
        for i in range(1, n + 1):
            comp = parts == i
            if comp.sum() < size and not (comp & near).any():
                self.a[comp] = 0

    def outline(self, colour=K, dark=60):
        """the 1 px outline: a pixel of the layer that touches the background (outside the body and the layer)
        and is not dark already turns black. Used after the shapes are set, never to make a shape."""
        solid = self.there() | self.figure
        out = ~solid
        touch = np.zeros_like(out)
        touch[1:, :] |= out[:-1, :]
        touch[:-1, :] |= out[1:, :]
        touch[:, 1:] |= out[:, :-1]
        touch[:, :-1] |= out[:, 1:]
        sel = self.there() & touch & (self.lum() > dark)
        self.a[sel, :3] = colour
        return int(sel.sum())

    def close(self, box=None, colour=K, dark=60):
        """the outline a shape lost: the background pixels that touch a bright pixel of the layer turn black"""
        solid = self.there() | self.figure
        bright = self.there() & (self.lum() > dark)
        if box is not None:
            bright &= self.box(*box)
        grow = np.zeros_like(bright)
        grow[1:, :] |= bright[:-1, :]
        grow[:-1, :] |= bright[1:, :]
        grow[:, 1:] |= bright[:, :-1]
        grow[:, :-1] |= bright[:, 1:]
        sel = grow & ~solid
        self.a[sel] = tuple(colour) + (255,)
        return int(sel.sum())


# ------------------------------------------------------------------ the integrator's layer, the start

# The retouch is drawn on the integrator's standing frames as they were when it was painted: FROZEN keeps them
# (paperdoll_x5_art_body.npz, "<id>_<candidate>_<way>"), so the pixel coordinates of the patches stay true even when
# the integrator changes (and paperdoll_x5_final, which now takes this module's layer as its "art" candidate, is
# not called back into). Without the file the start is recomputed: make_final's gate on its candidates, "art" left out.
FROZEN = os.path.join(HERE, "paperdoll_x5_art_body.npz")


def _frozen():
    if "frozen" not in _state:
        _state["frozen"] = dict(np.load(FROZEN)) if os.path.exists(FROZEN) else {}
    return _state["frozen"]


def final_without_art(sprites, entry):
    """make_final's choice for an item with its "art" candidate (this module) left out: (name, 72 frames)"""
    import paperdoll_x5_critic as C
    import paperdoll_x5_final as FIN
    body = FIN.body_of(sprites)
    rendered = []
    for name, build in FIN.candidates(sprites, entry):
        if name == "art":
            continue
        try:
            got = FIN.render(sprites, entry, name, build)
        except Exception:
            continue
        if got is None:
            continue
        frames = got[0]
        problems = C.broken(frames, dict(entry, behind=FIN.behind_of(type("L", (), {"on_top": got[1]})(),
                                                                    entry["slot"])), body)
        if not problems:
            return name, frames
        rendered.append((name, frames))
    return rendered[0] if rendered else (None, None)


def integrated(sprites, item_id, candidate=None):
    """the integrator's 72 frames of an item (art left out): its gate's pick, or the named candidate of
    paperdoll_x5_final.candidates when the pick is the wrong object"""
    import paperdoll_x5_final as FIN
    key = ("final", int(item_id), candidate)
    if key not in _state:
        entry = _entry(sprites, item_id)
        if candidate is None:
            frames = final_without_art(sprites, entry)[1]
        else:
            build = dict(FIN.candidates(sprites, entry))[candidate]
            frames = FIN.render(sprites, entry, candidate, build)[0]
        _state[key] = frames
    return _state[key]


def start(sprites, item_id, candidate=None):
    """{way: 64x64x4} the standing frames the retouch starts from: frozen, else the integrator's now"""
    frozen = _frozen()
    name = "%d_%s_" % (item_id, candidate or "pick")
    if all(name + way in frozen for way in WAYS):
        return {way: frozen[name + way] for way in WAYS}
    frames = integrated(sprites, item_id, candidate)
    return {way: frames[frame(way)] for way in WAYS}


def freeze(sprites, starts=None, path=FROZEN):
    """writes FROZEN from {(item id, candidate): {way: picture}} (default: every item's start now)"""
    if starts is None:
        starts = {(i, CANDIDATE.get(i)): start(sprites, i, CANDIDATE.get(i)) for i in ITEMS}
    out = {}
    for (item_id, candidate), ways in starts.items():
        for way, picture in ways.items():
            out["%d_%s_%s" % (item_id, candidate or "pick", way)] = np.asarray(picture, np.uint8)
    np.savez_compressed(path, **out)
    _state.pop("frozen", None)
    return path


def base(item_id, sprites, candidate=None):
    """{way: Plate} on the start's standing frames"""
    pictures = start(sprites, item_id, candidate)
    return {way: Plate(sprites, way, pictures[way]) for way in WAYS}


def grow(mask, n=1):
    from scipy import ndimage
    return ndimage.binary_dilation(mask, structure=np.ones((3, 3)), iterations=n) if n else mask


def official_channel(sprites, look, addons, way, label):
    """an official outfit's standing frame: (picture 64x64x4, the pixels of one mask channel: 1 head 2 body 3 legs
    4 feet), on the Citizen's skeleton like the body"""
    picture, channel = M.compose(sprites, look, tuple(addons), frame(way))
    return picture, (channel == label) & (picture[..., 3] > 0)


def held(plate, sprites):
    """the critic's 'held object' of a worn layer (a stick in the hand the mould's outfit carried)"""
    import paperdoll_x5_critic as C
    return C.held_object(plate.a, C.ctx(_body(sprites), frame(plate.way)))


# ------------------------------------------------------------------ 3388 demon armor
# icon: all red plate, spiked pauldrons with black tips, a gold V collar. The integrator's layer (the Nightmare
# knight 268, lifted pauldrons, red ramps, gold rims) has the plate; the retouch: black-tipped spikes on the
# pauldrons (they lean up and out), the far pauldron that stood over the head facing E like a hat goes, and the
# gold rim piece that sat on the face facing E turns to red plate.

DEMON_RED = hexes("300000 5c0000 8e0404 b90c0a e01c16 f4544a ff9c8c")
DEMON_GOLD = hexes("7a4a00 c88a10 f5b521 ffe27a")
SPIKE_UP = ["k..",
            "k..",
            "4k.",
            "53k"]
SPIKE_UR = ["...k",
            "..k.",
            ".4k.",
            "53k."]
SPIKE_UL = ["k...",
            ".k..",
            ".k4.",
            ".k35"]


def demon_armor(sprites):
    p = base(3388, sprites)
    R = DEMON_RED
    key = {"k": K, "1": R[1], "2": R[2], "3": R[3], "4": R[4], "5": R[5]}
    # S: two spikes on the near pauldron, one on the far
    q = p["S"]
    q.patch(46, 29, SPIKE_UP, key)
    q.patch(50, 31, SPIKE_UR, key)
    q.patch(26, 31, SPIKE_UL, key)
    # E: the far pauldron over the head goes; the gold on the cheek becomes plate; a spike on each pauldron
    q = p["E"]
    q.erase(q.box(30, 24, 42, 32) | q.box(30, 33, 40, 33))
    q.recolour(q.box(40, 36, 44, 41) & q.hue(35, 70, 0.4), R[2:6], (110, 150, 190))
    q.patch(43, 30, SPIKE_UP, key)
    q.patch(32, 40, SPIKE_UL, key)
    # N: the back, a spike on the near pauldron (the far one is the arm's small guard: a spike there floats);
    # W: the lifted pauldron already stands up like a spike
    p["N"].patch(46, 31, SPIKE_UR, key)
    for q in p.values():
        q.drop_specks()
        q.close()
    return p


# ------------------------------------------------------------------ 8063 paladin armor
# icon: black plate with gold trims and a long red cape behind. The integrator's layer (the 1722 plate, gold
# trims) is right on the front; the cape is the Knight's (131): its cape channel (legs mask, the cape and the
# skirt) taken with its official shading and painted with the icon's reds. Facing N and W it covers the back
# down to the ankles; facing S and E only what hangs out past the figure shows, behind.

PALADIN_RED = hexes("230502 3c0504 780403 990302 b00201 db0000 e60000")


def paladin_armor(sprites):
    p = base(8063, sprites)
    ramp = np.asarray(PALADIN_RED, np.uint8)
    for way in "NW":
        q = p[way]
        pic, sel = official_channel(sprites, 131, (), way, 3)
        # the cape's own dark lines (no mask channel) inside and around it come along
        L = luma(pic[..., :3].astype(float))
        sel |= grow(sel) & (pic[..., 3] > 0) & (L < 40)
        # the plate's pauldrons and the head stay on top
        keep = grow(q.head, 1) | (q.hue(35, 70, 0.4) & (q.lum() > 90))
        sel &= ~keep
        # the Knight's cape strip that runs along the far arm (x < 37 facing N, x < 41 facing W) is not cape here
        sel[:, :{"N": 37, "W": 41}[way]] = False
        cape = pic.copy()
        cape[..., :3] = ramp[np.searchsorted([45, 75, 105, 135, 170, 205], L, side="right")]
        q.a[sel] = cape[sel]
    # the steel gorget over the chin and the cheek (S, E) goes: the plate's collar stops at the neck
    for way in "SE":
        q = p[way]
        q.erase(q.grey(24) & (grow(q.face, 1) | q.head) & (q.lum() > 30))
    for q in p.values():
        q.drop_specks()
        q.close()
    return p


# ------------------------------------------------------------------ 8037 dark lord's cape
# icon: a long black cape, a high collar with silver ridges up the shoulders, a bone skull clasp. The integrator's
# layer (the Mage 133 + addon 2 mantle) has the collar and the front; the retouch: the mage hat's white brim over the
# head (S, E) goes, the cloth goes black (a ramp of the icon's blacks with grey sheen: never a flat blob), the
# red and gold bits become silver, a skull clasp at the throat (S, E), and facing N and W the cape is made long:
# the Knight's cape (131, its cape channel, official shading) in the black ramp, under the collar.

CAPE_BLACK = hexes("0a0a0a 1c1c1c 303030 4c4c4c 7a7a7a")
CAPE_SILVER = hexes("3e3e3e 6e6e6e 8d8d8d a7a7a7 d0d0c8")
BONE = hexes("2a2418 6d6650 a7a790 e8e8d8")
SKULL = [".kkk.",
         "kdddk",
         "kkdkk",
         ".kck.",
         "..k.."]


def dark_lords_cape(sprites):
    p = base(8037, sprites)
    # the mage hat's brim (white, a red band) that stood over the head
    p["S"].erase(p["S"].box(26, 33, 32, 41))
    p["E"].erase(p["E"].box(33, 26, 46, 29) | p["E"].box(33, 30, 42, 32))
    black = np.asarray(CAPE_BLACK, np.uint8)
    for way, q in p.items():
        accent = q.hue(0, 20, 0.35) | q.hue(340, 360, 0.35) | q.hue(35, 70, 0.4)
        q.recolour(accent, CAPE_SILVER[1:], (90, 140, 190))
        cloth = q.there() & ~accent
        q.recolour(cloth, CAPE_BLACK, (35, 90, 140, 190))
        if way in "NW":
            from scipy import ndimage
            pic, sel = official_channel(sprites, 131, (), way, 3)
            L = luma(pic[..., :3].astype(float))
            sel |= grow(sel) & (pic[..., 3] > 0) & (L < 40)
            sel = ndimage.binary_fill_holes(sel) & (pic[..., 3] > 0)
            sel &= ~grow(q.head, 1) & ~q.there()
            sel[:, :{"N": 37, "W": 41}[way]] = False
            cape = pic.copy()
            cape[..., :3] = black[np.searchsorted([45, 90, 135, 180], L, side="right")]
            q.a[sel] = cape[sel]
    key = {"k": K, "c": BONE[1], "d": BONE[2], "W": BONE[3], "s": CAPE_SILVER[2], "t": CAPE_SILVER[3]}
    # S: the silver collar edges rise from the clasp to both shoulders (a V), the skull clasp where they meet
    q = p["S"]
    q.line(CAPE_SILVER[3], 43, 45, 48, 40)
    q.line(CAPE_SILVER[1], 43, 46, 49, 40)
    q.line(CAPE_SILVER[3], 38, 46, 33, 43)
    q.line(CAPE_SILVER[1], 38, 47, 33, 44)
    q.patch(38, 44, SKULL, key)
    # E: the near collar edge, the clasp at the throat
    q = p["E"]
    q.line(CAPE_SILVER[3], 45, 42, 47, 36)
    q.patch(43, 40, [".kk.", "kddk", "kkdk", ".kc.", "..k."], key)
    for q in p.values():
        q.drop_specks()
        q.close()
    return p


# ------------------------------------------------------------------ 3402 native armor
# icon: a blue chain tunic under a big collar of gold feathers over the shoulders, a gold hem. The integrator's
# layer (the Hunter 129 tunic, the skirt lifted) is a blue tunic with gold sleeves and belt. The retouch: every
# cloth pixel onto the icon's blue ramp (the chain's light rings dithered on the mid tones), the feather collar
# painted over the shoulders round the neck (rows of feathers: a dark gold line every other row, lit top-left),
# a gold hem along the tunic's lower edge.

NATIVE_BLUE = hexes("151a33 263052 35426b 4a5780 5f6c95 7582ab 939fc8")
NATIVE_GOLD = hexes("3d2e00 6b5000 a07a00 d0a000 e2bc08 f8dc50 fff0a0")


def feathers(q, sel, ramp, top_light=True):
    """a gold feather texture on the selection: the shading by luma, a dark scallop every other row"""
    L = q.lum()
    ys, xs = np.nonzero(sel)
    for x, y in zip(xs, ys):
        if L[y, x] < 35:
            continue
        step = 3 + (1 if L[y, x] > 150 else 0) + (1 if L[y, x] > 200 else 0)
        if y % 3 == 0 and (x + y) % 4 == 0:
            step = 2
        q.a[y, x, :3] = ramp[step]
        q.a[y, x, 3] = 255


def native_armor(sprites):
    p = base(3402, sprites)
    blue, gold = np.asarray(NATIVE_BLUE, np.uint8), np.asarray(NATIVE_GOLD, np.uint8)
    for way, q in p.items():
        L = q.lum()
        cloth = q.there() & (L >= 30)
        q.recolour(cloth, NATIVE_BLUE[1:], (70, 100, 130, 160, 195))
        yy, xx = np.mgrid[0:64, 0:64]
        # the hem: the tunic's lower edge (two pixels below is out of the layer)
        lit = q.there() & (q.lum() >= 40)
        below = np.zeros_like(lit)
        below[:-2] = q.there()[2:]
        hem = lit & ~below & (yy >= 47) & ~grow(q.head, 3)
        q.recolour(hem, NATIVE_GOLD[2:6], (100, 130, 160))
        # the feather collar round the neck, over the shoulders, its lower rim a dark gold line
        collar = q.there() & grow(q.head | q.face, {"S": 4, "E": 3, "N": 4, "W": 3}[way]) & ~q.head
        feathers(q, collar, gold)
        rim = collar & grow(q.there() & ~collar & ~q.head) & (q.lum() >= 35)
        q.a[rim, :3] = gold[1]
    for q in p.values():
        q.drop_specks()
        q.close()
    return p


# ------------------------------------------------------------------ 8049 lavos armor
# icon: a charred black plate in a frame of orange gold, two glowing lava orbs on the chest, orange tassets. The
# integrator's layer (1489, brown leather and gold straps, a baked pink cross) has the frame's lines. The retouch:
# the leather goes charred black (a warm dark ramp), the gold goes the icon's orange gold, the baked cross and the
# grey bits go, the piece over the head facing E goes, and two glowing orbs (white-hot core top-left, orange,
# dark red rim, black outline) on the chest facing S, the near one facing E.

LAVOS_DARK = hexes("0c0808 1f1717 2e2424 3e3030 524040")
LAVOS_GOLD = hexes("382208 7a4208 ae6208 c87a10 eb9b3d ffd27a")
ORB = [".kkk.",
       "kwork",
       "korrk",
       "krrdk",
       ".kkk."]


def lavos_armor(sprites):
    p = base(8049, sprites)
    p["E"].erase(p["E"].box(34, 28, 46, 33) | p["E"].box(40, 34, 44, 37))
    for way, q in p.items():
        # the baked cross (pinks and whites) and the cheek guard over the face go
        pink = (q.hue(300, 360, 0.15) | q.hue(0, 15, 0.15)) & (q.lum() > 120)
        white = q.grey(30) & (q.lum() > 170)
        q.erase(pink | white | (q.grey(30) & (q.head | grow(q.face, 1)) & (q.lum() > 40)))
        gold = q.hue(30, 65, 0.45) & (q.lum() > 70)
        q.recolour(gold, LAVOS_GOLD[1:], (90, 120, 150, 185))
        dark = q.there() & ~gold & (q.lum() >= 25)
        q.recolour(dark, LAVOS_DARK[1:], (60, 95, 130))
    key = {"k": K, "w": (255, 240, 160), "o": (250, 130, 20), "r": (200, 50, 10), "d": (110, 20, 5)}
    p["S"].patch(38, 45, ORB, key)
    p["S"].patch(44, 42, ORB, key)
    p["E"].patch(43, 44, ORB, key)
    for q in p.values():
        q.drop_specks()
        q.close()
    return p


# ------------------------------------------------------------------ 22085 fur armor, 3404 leopard armor
# The integrator's mould for both (251, a hunter's fur) carries a BOW: its limb by the far shoulder facing S, the
# hood and the bow's tip over the head facing E and W. The retouch cuts them (the critic's held-object pixels, the
# strip out past the far arm, the rows over the head), closes the outline, and paints the fur with the icon's
# ramp. Fur armor: shaggy brown fur, tufts on the shoulders' rims. Leopard armor: a light steel breastplate in
# the fur, spots on the fur.

FUR = hexes("29120b 3d2509 572d09 7c492e 946938 b87743 d5a37e")


def unbow(p, sprites):
    """the hunter's bow and hood out of mould 251"""
    for q in p.values():
        q.erase(grow(held(q, sprites), 1) & ~q.figure & q.there())
    p["S"].erase(p["S"].box(20, 30, 33, 50))
    p["E"].erase(p["E"].box(34, 24, 52, 32) | p["E"].box(52, 35, 57, 41))
    p["W"].erase(p["W"].box(36, 24, 54, 30) | p["W"].box(36, 31, 46, 34))


def tufts(q, rows, ramp):
    """fur tufts: every other pixel of the outline along the given rows' top edge pushed out by one, lit"""
    a = q.there()
    for y in rows:
        for x in range(1, 63):
            if a[y, x] and not a[y - 1, x] and not q.figure[y - 1, x] and x % 2 == 0:
                q.px(K, (x, y - 1))
                q.a[y, x, :3] = ramp[4]


def fur_armor(sprites):
    p = base(22085, sprites)
    unbow(p, sprites)
    for q in p.values():
        q.recolour(q.there() & (q.lum() >= 30), FUR[1:], (60, 90, 120, 150, 185))
    for q in p.values():
        q.drop_specks()
        q.close()
    return p


LEOPARD_SPOT = (40, 22, 8)
LEOPARD_STEEL = hexes("574b46 83746c 9f897c c8b4a8")


def leopard_armor(sprites):
    p = base(3404, sprites)
    unbow(p, sprites)
    for q in p.values():
        # spots on the fur (the warm browns), never on the steel: a dark pixel on a sparse lattice, its neighbour
        # down-right one step darker too (a rosette of 2)
        steel = q.grey(40) & (q.lum() >= 40)
        q.recolour(steel, LEOPARD_STEEL, (90, 130, 175))
        fur = q.hue(10, 45, 0.3) & (q.lum() >= 70)
        yy, xx = np.mgrid[0:64, 0:64]
        spot = fur & ((xx + 2 * yy) % 5 == 0) & (yy % 2 == 0)
        q.a[spot, :3] = LEOPARD_SPOT
        q.drop_specks()
        q.close()
    return p


# ------------------------------------------------------------------ 3562 coat
# icon: a long navy coat, a turned-down collar, two rows of brass buttons. The gate's pick (live) is a short
# cyan-trimmed jacket with spikes; the integrator's mould candidate (a long dark robe-coat) is the right object
# but near black with orange trims. The retouch: the cloth onto the icon's navy ramp (lifted so it is no blob), the
# orange trims to the coat's light blue edge, a lighter collar round the neck, brass buttons down the front
# (two rows facing S, one facing E).

COAT_NAVY = hexes("0a0c1a 1a1f3a 252b4d 333a66 4a5282 6a74a4 8f98c4")
BRASS = hexes("4a3c10 8a6a18 e0b040")


def coat(sprites):
    p = base(3562, sprites, "mould")
    # the robe's high collar over the chin and the cheek goes: the coat's collar lies on the shoulders
    p["S"].erase(p["S"].box(28, 39, 38, 43) & p["S"].figure)
    p["E"].erase(p["E"].box(34, 28, 46, 34) | (p["E"].box(36, 35, 43, 41) & p["E"].figure))
    for way, q in p.items():
        q.erase((q.head | q.face) & q.there())
        trim = q.hue(10, 50, 0.4) & (q.lum() > 50)
        q.recolour(trim, COAT_NAVY[4:], (110, 150))
        cloth = q.there() & ~trim & (q.lum() >= 12)
        q.recolour(cloth, COAT_NAVY[1:5], (22, 40, 70))
        collar = q.there() & grow(q.head | q.face, 2) & ~q.head & (q.lum() >= 20)
        q.recolour(collar, COAT_NAVY[3:], (40, 60, 90))
    key = {"k": K, "b": BRASS[2], "d": BRASS[1]}
    # S: two rows of three buttons down the chest (the coat's front runs down-right along the body)
    for x, y in ((39, 46), (41, 48), (43, 50), (43, 44), (45, 46), (47, 48)):
        p["S"].patch(x, y, ["b"], key)
        p["S"].patch(x + 1, y + 1, ["d"], key)
    for x, y in ((44, 45), (45, 48), (46, 51)):
        p["E"].patch(x, y, ["b"], key)
        p["E"].patch(x, y + 1, ["d"], key)
    for q in p.values():
        q.drop_specks()
        q.close()
    return p


# ------------------------------------------------------------------ 22531 earthsoul tabard
# icon: a long brown tabard, dark steel spiked pauldrons, a bright green V down the chest. The gate's pick is a
# broken mould (it holds an object); the live layer (a grey mantle over a brown robe) is the right silhouette. The
# retouch: the mantle onto the icon's dark steel, the robe onto its browns, the green V on the chest (S, E) and a
# green rim on the pauldrons' edge.

EARTH_STEEL = hexes("16191d 232729 313435 464e53 586166 829095")
EARTH_BROWN = hexes("2f2303 3c2709 4b290f 563d1f 61502f 7a6652")
EARTH_GREEN = hexes("005a00 00a000 00e500 80ff80")


def earthsoul_tabard(sprites):
    p = base(22531, sprites, "live")
    # the live mantle's hood over the head (E) and its raised edge by the far cheek (S) go
    p["E"].erase(p["E"].box(33, 26, 47, 32))
    p["S"].erase(p["S"].box(24, 32, 29, 39))
    for way, q in p.items():
        steel = q.grey(30) & (q.lum() >= 30)
        warm = q.there() & ~steel & (q.lum() >= 30)
        q.recolour(steel, EARTH_STEEL[1:], (70, 105, 140, 180))
        q.recolour(warm, EARTH_BROWN[1:], (60, 90, 120, 155))
    G = EARTH_GREEN
    # the green V: two strokes from the shoulders meeting on the chest, a dark green line under each
    q = p["S"]
    q.line(G[1], 36, 45, 41, 50)
    q.line(G[2], 36, 44, 41, 49)
    q.line(G[1], 47, 43, 42, 49)
    q.line(G[2], 46, 43, 41, 48)
    q.px(G[3], (41, 48))
    q = p["E"]
    q.line(G[1], 44, 43, 47, 49)
    q.line(G[2], 43, 43, 46, 49)
    q.px(G[3], (43, 43))
    for q in p.values():
        q.drop_specks()
        q.close()
    return p


# the integrator's candidate each retouch starts from, when not its gate's pick
CANDIDATE = {3562: "mould", 22531: "live"}
ITEMS = {3388: demon_armor, 8063: paladin_armor, 8037: dark_lords_cape, 3402: native_armor, 8049: lavos_armor,
         22085: fur_armor, 3404: leopard_armor, 3562: coat, 22531: earthsoul_tabard}


def standing(item_id, sprites=None):
    """the four standing frames of a retouched body armour: {"S", "E", "N", "W"} -> 64x64x4 uint8 (layer only)"""
    sprites = sprites or _sprites()
    plates = ITEMS[int(item_id)](sprites)
    return {way: plates[way].a.copy() for way in ("S", "E", "N", "W")}


def save(item_id, directory=SCRATCH + "/pd/x5/art"):
    os.makedirs(directory, exist_ok=True)
    frames = standing(item_id)
    path = os.path.join(directory, "%d.npz" % item_id)
    np.savez_compressed(path, **frames)
    return path


class Still:
    """each way's standing frame held in every frame (when there is no animator)"""
    on_top = {0: True, 1: True, 2: True, 3: True}

    def __init__(self, item_id, st):
        self.pictures = {WAYS[w]: st[w] for w in "SENW"}
        self.archetype = "art_body %d (still)" % item_id

    def frame(self, f):
        return self.pictures[f[0]]


class Animated:
    on_top = {0: True, 1: True, 2: True, 3: True}

    def __init__(self, item_id, frames):
        self.frames, self.archetype = frames, "art_body %d (flow)" % item_id

    def frame(self, f):
        return self.frames[f]


def make_x5(sprites, entry):
    item_id = entry["id"] if isinstance(entry, dict) else int(entry)
    if item_id not in ITEMS:
        return None
    st = standing(item_id, sprites)
    try:
        import paperdoll_x5_flow as flow
        frames = flow.animate(st, "body", sprites)
    except (ImportError, OSError):  # no animator, or its tables (paperdoll_x5_flow.npz) not learnt yet
        return Still(item_id, st)
    if isinstance(frames, (list, tuple)):
        frames = dict(zip(FRAMES, frames))
    # mounted, the rider is another drawing (sitting, arms forward): the learnt motion tears a torso there
    # (paperdoll_x5_flow's validation), so the mounted frames stay the integrator's (official mould) ones
    mounted = integrated(sprites, item_id, CANDIDATE.get(item_id))
    if mounted is not None:
        frames = {f: (mounted[f] if f[3] else frames[f]) for f in FRAMES}
    return Animated(item_id, drop_drift(sprites, frames))


def drop_drift(sprites, frames, most=16, reach=3):
    """walking, a thin tip can lag behind its piece (the demon armor's pauldron spike): a small piece that the
    motion tore off the figure (paperdoll_x5_critic.detached, at most `most` px) is moved back, by the shortest
    shift of at most `reach` px that makes it touch the layer again; erased if none does. Never a standing frame."""
    from scipy import ndimage
    import paperdoll_x5_critic as C
    import paperdoll_x5_final as FIN
    body = FIN.body_of(sprites)
    shifts = sorted(((dy, dx) for dy in range(-reach, reach + 1) for dx in range(-reach, reach + 1)
                     if (dy, dx) != (0, 0)), key=lambda s: (abs(s[0]) + abs(s[1]), s))
    out = dict(frames)
    for f, layer in frames.items():
        if not f[1] or f[3]:
            continue
        det = C.detached(np.asarray(layer), C.ctx(body, f))
        if not 0 < det.sum() <= most:
            continue
        layer = np.array(layer, copy=True)
        piece = layer.copy()
        piece[~det] = 0
        layer[det] = 0
        rest = layer[..., 3] > 0
        near = ndimage.binary_dilation(rest, structure=np.ones((3, 3), bool))
        ys, xs = np.nonzero(det)
        for dy, dx in shifts:
            ty, tx = ys + dy, xs + dx
            if ty.min() < 0 or tx.min() < 0 or ty.max() > 63 or tx.max() > 63:
                continue
            if near[ty, tx].any() and not rest[ty, tx].any():
                layer[ty, tx] = piece[ys, xs]
                break
        out[f] = layer
    return out


if __name__ == "__main__":
    import sys
    ids = [int(a) for a in sys.argv[2:]] or sorted(ITEMS)
    if sys.argv[1:2] == ["save"]:
        for item in ids:
            print(save(item))
