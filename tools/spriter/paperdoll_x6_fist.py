# Paper doll x6 "inhand": the Monk's weapons (items.xml weaponType "fist"), on paperdoll_x6_card.
#
# The owner (2026-12-06): "o paperdoll ta muito bom. Mas tem uns itens que não tem paperdoll: por exemplo os itens
# do MONK, os itens de ataque do Monk ... estão faltando esses paperdolls."
#
# The official Monk (outfits 1824 and 1825, and the Martial Artist 1837 and 1838) fights with nothing in his hands:
# his fists and forearms are wrapped, both of them. So a fist weapon is drawn where his wraps are, ON BOTH FISTS,
# not held out as a sword is: claws, katars, sais, kamas and gloves (FIST_PIECES), each fist with its own piece,
# the left one the mirror of the right. One pose in the body's space for every piece (AXIS: down along the hanging
# forearm and a little ahead, as a punch's knuckles), seen from four sides by project(), as every held thing here.
# The hand the body hides is not drawn going east (the left) and west (the right), as the official outfits hide a
# far weapon there (the fitted far wrist is up at the shoulder blade, and a piece there stuck out of the back);
# going north both hands are beside the body and each is cut where the body is (the Citizen's shape, as
# paperdoll_x6_weapon.peeking), so one layer drawn over the body serves all four ways.
#
# Two kinds are not worn on the fists:
#   staves (a jo, a bo, a crescent moon spade) are poles held in the right hand: paperdoll_x6_weapon's "staff";
#   a nunchaku (and the kusarigama) hangs from the right fist by one stick, the other beside it (HANGING).
#
#   fist_family(entry) -> "staff", "hanging", "fists", "book", "small", "dagger", "axe" or None
#   make_fist(sprites, entry, body_json) -> a layer (.frame(f), .on_top, .archetype) or None
import numpy as np

from paperdoll_x6_card import Held, draw_card, fitted, outlined, project

# one pose for a piece on the fist: from the grip to its tip, in the body's space (right, forward, up): down the
# hanging forearm and a little ahead
AXIS = (0.0, 0.5, -1.0)
# a pose that points away from the viewer (going north and west) is short on the screen: no shorter than this
SHORTEST = 0.6
# the piece's whole length on the screen along its line, in pixels, by kind (the bare fist is some 4 pixels: a
# glove covers it and a little of the wrist, a claw reaches two fists past it, a blade a little more). The whole
# piece, not grip to tip: a glove's grip is its middle, and a big glove came out three fists long
LENGTH = {"glove": 6.0, "claw": 9.0, "blade": 10.0, "hanging": 11.0, "book": 10.0, "small": 5.0}
REACH = {"glove": 0.5, "claw": 1.5, "blade": 1.5, "hanging": 1.5, "book": 1.0, "small": 1.0}  # wrist to grip, px
# the piece of each item: its grip and its tip in its icon's pixels (read off the icons at 8x; no rule reads a
# claw, a katar and a glove alike), its kind, and for an icon of TWO pieces (a pair of sais crossed, a pair of
# gloves) which one: "line" keeps the pixels within LINE of the grip-tip line, a box keeps those inside it
FIST_PIECES = {
    10389: dict(grip=(4.0, 25.0), tip=(24.0, 4.0), kind="blade", keep="line"),  # traditional sai (two, crossed)
    17828: dict(grip=(9.0, 20.0), tip=(14.0, 29.0), kind="glove", keep=(0, 8, 20, 32)),  # pair of iron fists
    50157: dict(grip=(21.0, 9.0), tip=(4.0, 28.0), kind="claw"),  # sanguine claws
    50158: dict(grip=(21.0, 9.0), tip=(4.0, 28.0), kind="claw"),  # grand sanguine claws
    50159: dict(grip=(27.0, 26.0), tip=(7.0, 5.0), kind="blade"),  # soulkamas
    50160: dict(grip=(24.0, 7.0), tip=(2.0, 30.0), kind="blade"),  # naga katar
    50161: dict(grip=(6.0, 26.0), tip=(30.0, 2.0), kind="blade"),  # falcon sai
    50162: dict(grip=(17.0, 9.0), tip=(17.0, 31.0), kind="claw"),  # lion claws
    50163: dict(grip=(22.0, 8.0), tip=(3.0, 29.0), kind="blade"),  # crude umbral katar
    50164: dict(grip=(22.0, 8.0), tip=(3.0, 29.0), kind="blade"),  # umbral katar
    50165: dict(grip=(22.0, 8.0), tip=(3.0, 29.0), kind="blade"),  # umbral master katar
    50176: dict(grip=(17.0, 10.0), tip=(17.0, 31.0), kind="claw"),  # depth claws
    50181: dict(grip=(17.0, 16.0), tip=(8.0, 26.0), kind="glove"),  # pair of monk fists
    50183: dict(grip=(5.0, 27.0), tip=(29.0, 3.0), kind="blade"),  # sais
    50250: dict(grip=(23.0, 13.0), tip=(2.0, 24.0), kind="claw"),  # inferniarch claws
    50251: dict(grip=(23.0, 13.0), tip=(2.0, 24.0), kind="claw"),  # rending inferniarch claws
    50252: dict(grip=(23.0, 13.0), tip=(2.0, 24.0), kind="claw"),  # draining inferniarch claws
    50253: dict(grip=(23.0, 13.0), tip=(2.0, 24.0), kind="claw"),  # siphoning inferniarch claws
    50271: dict(grip=(16.0, 14.0), tip=(4.0, 22.0), kind="glove"),  # fists of enlightenment
    50272: dict(grip=(5.0, 26.0), tip=(30.0, 1.0), kind="blade"),  # sai of enlightenment
}
# the nunchakus: held by the chain end of one stick, that stick hanging down, the other beside it
HANGING = {
    10391: dict(grip=(3.0, 3.0), tip=(30.0, 4.0)),  # drachaku (its sticks drawn apart, one along the top)
    50168: dict(grip=(10.0, 6.0), tip=(2.0, 28.0)),  # nunchaku of destruction
    50182: dict(grip=(14.0, 7.0), tip=(4.0, 29.0)),  # nunchaku
    50273: dict(grip=(13.0, 5.0), tip=(3.0, 25.0)),  # nunchaku of enlightenment
    50239: dict(grip=(12.0, 4.0), tip=(4.0, 26.0)),  # amber kusarigama: the sickle's haft held, the blade down
}
LINE = 4.5  # icon pixels either side of a piece's line that are its own ("keep": "line")
STAVES = ("staff", "jo", "bo", "spade")
FOLLOW = 0.85  # how much of the walk's swing a piece on the fist follows (a sword's is 0.6: it is three arms long)
CITIZEN = 128
# which hand the body hides, each way (0 N, 1 E, 2 S, 3 W): paperdoll_x6_weapon.ON_TOP's other side
HIDDEN = {"r": {0: True, 1: False, 2: False, 3: True}, "l": {0: True, 1: True, 2: False, 3: False}}
AWAY = {"r": 3, "l": 1}  # the way each hand is wholly behind the body
SETTLED = ("book", "small")  # kinds whose hidden piece shows or not as the standing frame says (shown())
MIN_SHOWN = 12  # pixels a hidden piece must show standing to be drawn (paperdoll_x6_weapon.MIN_PEEK)


# Two more held things the catalog left out by name until the owner asked for them (2026-12-06):
#   a book (a spellbook, a tome, a folio, a grimoire: paperdoll_kit.held_kind "book") in the LEFT fist, the
#     shield's hand, closed and held by its upper edge, hanging down the forearm in the pose of the pieces on the
#     fists. No official outfit holds a book to copy (the Summoner, the Herbalist, the Sun Priest, the Battle Mage,
#     the Cave Explorer, the Dream Warden and the Flamefury Mage were looked at: orbs and staves);
#   a thing thrown (held_kind "thrown") in the RIGHT fist by the one-hand rules: a knife is a dagger and an axe an
#     axe of paperdoll_x6_weapon; a star, a stone, a snowball, a cake is small, in the fist ("small").
# Their grip and tip are read off the icon (auto_spec): the middle of its top edge and of its bottom for a book,
# the middle and the bottom for a small thing.


def auto_spec(sprites, entry, kind):
    from paperdoll_kit import icon
    alpha = np.array(icon(sprites, entry["id"]).convert("RGBA"))[..., 3] > 0
    ys, xs = np.nonzero(alpha)
    middle = float(np.median(xs)) + 0.5
    if kind == "book":
        return dict(grip=(middle, ys.min() + 1.5), tip=(middle, ys.max() + 0.5), kind=kind)
    return dict(grip=(middle, float(np.median(ys)) + 0.5), tip=(middle, ys.max() + 0.5), kind=kind)


def fist_family(entry):
    from paperdoll_kit import words
    if entry.get("held") == "book":
        return "book"
    if entry.get("held") == "thrown":
        if words(entry["name"], "knife", "dagger"):
            return "dagger"
        if words(entry["name"], "axe", "hatchet"):
            return "axe"
        return "small"
    if entry.get("weapon") != "fist":
        return None
    if entry["id"] in FIST_PIECES:
        return "fists"
    if entry["id"] in HANGING:
        return "hanging"
    if words(entry["name"], *STAVES):
        return "staff"
    return None  # a fist weapon nobody has looked at yet gets no layer rather than a wrong one


def piece_icon(sprites, entry, spec):
    """the item's icon with only its piece (spec "keep") and the piece's grip and unit axis grip -> tip"""
    from paperdoll_kit import icon
    rgba = np.array(icon(sprites, entry["id"]).convert("RGBA"))
    grip, tip = np.array(spec["grip"], float), np.array(spec["tip"], float)
    axis = (tip - grip) / max(float(np.linalg.norm(tip - grip)), 1e-6)
    keep = spec.get("keep")
    if keep is not None:
        ys, xs = np.mgrid[0:rgba.shape[0], 0:rgba.shape[1]]
        points = np.stack([xs + 0.5, ys + 0.5], -1) - grip
        if keep == "line":
            off = np.abs(points @ np.array([-axis[1], axis[0]]))
            along = points @ axis
            inside = (off <= LINE) & (along >= -3) & (along <= np.linalg.norm(tip - grip) + 2)
        else:
            x0, y0, x1, y1 = keep
            inside = (xs >= x0) & (xs < x1) & (ys >= y0) & (ys < y1)
        rgba = rgba.copy()
        rgba[~inside] = 0
    ys, xs = np.nonzero(rgba[..., 3] > 0)
    along = (np.stack([xs + 0.5, ys + 0.5], 1) - grip) @ axis
    return rgba, grip, axis, float(along.max() - along.min() + 1)


def mirrored(rgba, grip, axis):
    """the icon flipped left to right, its grip and axis with it (the left fist's piece)"""
    w = rgba.shape[1]
    return rgba[:, ::-1].copy(), np.array([w - grip[0], grip[1]]), np.array([-axis[0], axis[1]])


class OnFists(Held):
    """a piece on each fist (FIST_PIECES), or one nunchaku hanging from the right fist (HANGING)"""

    def __init__(self, sprites, entry, family, body_json=None):
        super().__init__(sprites, entry, body_json)
        if family == "fists":
            spec = FIST_PIECES[entry["id"]]
        elif family == "hanging":
            spec = dict(HANGING[entry["id"]], kind="hanging")
        else:
            spec = auto_spec(sprites, entry, family)
        self.kind = spec["kind"]
        self.archetype = "inhand fist " + self.kind
        rgba, grip, axis, length = piece_icon(sprites, entry, spec)
        self.scale = LENGTH[self.kind] / length
        # the side of its line the piece's outer side is on (+1: its normal's): a piece on the fist turns its
        # normal's side out; a nunchaku its free stick, so that it hangs beside the body, not across the belly
        self.side = 1
        if self.kind == "hanging":
            ys, xs = np.nonzero(rgba[..., 3] > 0)
            off = (np.stack([xs + 0.5, ys + 0.5], 1) - grip) @ np.array([-axis[1], axis[0]])
            self.side = 1 if off.mean() >= 0 else -1
        self.hands = {"r": (rgba, grip, axis)}
        if family == "fists":
            self.hands["l"] = mirrored(rgba, grip, axis)
        if family == "book":
            self.hands = {"l": (rgba, grip, axis)}
        # one layer over the body every way; the hidden hand is cut where the body is (piece())
        self.on_top = {0: True, 1: True, 2: True, 3: True}

    def piece(self, frame, hand, settle=True):
        """one hand's piece in a frame, not outlined"""
        way = frame[0]
        rgba, grip, a = self.hands[hand]
        axis3 = np.array(AXIS, float)
        axis3 = axis3 / np.linalg.norm(axis3)
        on_screen = project(axis3, way)
        length = float(np.linalg.norm(on_screen))
        direction = on_screen / max(length, 1e-6)
        length = max(length, SHORTEST)
        u = direction * self.scale * length  # along the piece the view shortens it; across, its flat keeps its width
        v = np.array([-direction[1], direction[0]]) * self.scale
        # the piece's outer side (across its line) faces out from the body: right for the right fist
        outward = project((1.0, 0.0, 0.0) if hand == "r" else (-1.0, 0.0, 0.0), way)
        n = np.array([-a[1], a[0]])
        if float(v @ outward) * self.side < 0:
            v = -v
        across = u * a[0] + v * n[0]
        along = u * a[1] + v * n[1]
        wrist = self.joint(frame, hand + "_wrist", FOLLOW)
        elbow = self.joint(frame, hand + "_elbow", FOLLOW)
        arm = wrist - elbow
        fist = wrist + arm / max(float(np.linalg.norm(arm)), 1e-6) * REACH[self.kind]
        anchor = fitted(np.round(fist) + 0.5, rgba, grip, across, along)
        card = draw_card(rgba, grip, across, along, anchor)
        if HIDDEN[hand][way]:
            from outfit_parts import frame_of
            body = np.array(frame_of(self.sprites, CITIZEN, frame))[..., 3] > 0
            card[body] = 0
            if settle and self.kind in SETTLED and not self.shown(frame, hand):
                card[...] = 0
        return card

    def shown(self, frame, hand):
        """whether a hidden hand's piece shows at all, as its standing frame says: a book or a small thing that peeks
        past the body only in some phases of the walk blinked (paperdoll_x6_weapon.peeking does the same)"""
        way, moving, phase, mounted = frame
        return np.count_nonzero(self.piece((way, False, 0, mounted), hand, settle=False)[..., 3]) >= MIN_SHOWN

    def draw(self, frame):
        out = np.zeros((64, 64, 4), np.uint8)
        # the hidden hand first, the near one over it
        for hand in sorted(self.hands, key=lambda h: not HIDDEN[h][frame[0]]):
            if AWAY[hand] == frame[0]:
                continue
            card = self.piece(frame, hand)
            out[card[..., 3] > 0] = card[card[..., 3] > 0]
        return outlined(out)


def make_fist(sprites, entry, body_json=None):
    family = fist_family(entry)
    if family is None:
        return None
    if family in ("staff", "dagger", "axe"):
        from paperdoll_x6_weapon import make_weapon
        return make_weapon(sprites, entry, family, body_json)
    return OnFists(sprites, entry, family, body_json)
