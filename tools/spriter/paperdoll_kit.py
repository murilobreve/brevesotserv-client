# Every item a character wears, as a paper doll layer (see paperdoll.py): the
# catalog of the wearable items of the client's appearances, the colours of
# each read from its own sprite, and the archetype that draws it.
#
#   catalog(sprites, items_xml=None) -> [entry]   every helmet, armour, legs,
#       boots, shield and weapon (an entry: id, name, slot, kind, icon)
#   palette(sprites, item) -> {"main", "accent", "material", ...}
#   make(sprites, entry) -> an Item for draw_item, or a Carried for the back
#
# The archetypes live in one module per slot (paperdoll_head.py,
# paperdoll_body.py, paperdoll_legs.py, paperdoll_carried.py); each has
# choose(sprites, entry, pal) returning the item drawn for an entry. A few
# items keep the classes drawn by hand in paperdoll.py (HAND_MADE).
import colorsys
import re
import sys

import numpy as np

from outfit_parts import luma

# the clothes slot of an appearance: the paper doll slot it is drawn in
SLOTS = {1: "head", 4: "body", 7: "legs", 8: "feet", 5: "shield", 0: "weapon", 6: "weapon"}
# drawn first to last: the legs, the boots over them, the armour, the helmet, a shield and a weapon on the back
PRIORITY = {"legs": 1, "feet": 2, "body": 3, "head": 4, "shield": 5, "weapon": 6}


# ------------------------------------------------------------------ the catalog

def items_xml_table(path):
    """id -> (name, weaponType or "", ids in its entry) of the server's items.xml. An entry of a range (fromid,
    toid) gives each of its ids the range's name; the owner (2026-12-06) wanted those items too (the Mayhem and
    Carving weapons are one range each under one name, 210 ids). A weaponType written "weapontype" is read when
    there is no "weaponType" (transcendent bo)"""
    text = open(path, encoding="utf-8", errors="replace").read()
    table = {}
    for match in re.finditer(r'<item\s+([^>]*?)(/?)>', text):
        attrs = match.group(1)
        found = re.search(r'\bid="(\d+)"', attrs)
        first, last = re.search(r'\bfromid="(\d+)"', attrs), re.search(r'\btoid="(\d+)"', attrs)
        name = re.search(r'\bname="([^"]*)"', attrs)
        if found:
            ids = [int(found.group(1))]
        elif first and last:
            ids = list(range(int(first.group(1)), int(last.group(1)) + 1))
        else:
            continue
        weapon = ""
        if not match.group(2):
            end = text.find("</item>", match.end())
            body = text[match.end():end if end > 0 else match.end()]
            kind = (re.search(r'key="weaponType"\s+value="([^"]+)"', body)
                    or re.search(r'key="weapontype"\s+value="([^"]+)"', body, re.IGNORECASE))
            weapon = kind.group(1) if kind else ""
        for item_id in ids:
            if found or item_id not in table:  # an item of its own is not overridden by a range around it
                table[item_id] = (name.group(1) if name else "", weapon, len(ids))
    return table


SKIP_NAMES = re.compile(r"\b(spellbook|book|throwing|star|stone|snowball|arrow|bolt|quiver|torch|lamp)\b")
# held things the in-hand engines draw (`held`; the owner, 2026-12-06): a book in the shield's slot (a spellbook,
# a tome, a folio, a grimoire, the shields that are books) and a thing thrown (weaponType "missile", or a star,
# a stone, a snowball, anything "throwing" that is not a club: the morning star and the northern star are clubs)
BOOK = re.compile(r"\b(spellbook|spellscroll|book|tome|folio|grimoire)\b")
THROWN = re.compile(r"\b(throwing|star|stone|snowball)\b")
# what the name filter leaves out when the held things are drawn: only what is no weapon on the figure (a light)
SKIP_HELD = re.compile(r"\b(torch|lamp)\b")


def held_kind(name, weapon, slot):
    """"book", "thrown" or None: an item the in-hand engines hold that the name filter used to leave out"""
    if slot == "shield" and (weapon == "spellbook" or BOOK.search(name)):
        return "book"
    if slot == "weapon" and (weapon == "missile" or "throwing" in name
                             or (THROWN.search(name) and weapon in ("", "distance"))):
        return "thrown"
    return None


QUIVER = re.compile(r"\bquiver\b")
# a range of more ids than this under one name is a generic name: each id takes its appearance's own
GENERIC_RANGE = 4


def catalog(sprites, items_xml=None, quivers=False, fists=False, held=False):
    """every item worn in a paper doll slot. With the server's items.xml, only the items it has, named as it names
    them, its fist weapons and ammunition left out. `quivers`: the quivers too (worn in the shield's slot;
    paperdoll_x6_quiver draws them on the back), which SKIP_NAMES leaves out. `fists`: the Monk's fist weapons
    too, those paperdoll_x6_fist knows how to draw (the owner, 2026-12-06: "os itens de ataque do Monk ... estão
    faltando esses paperdolls"). `held`: books and things thrown too (held_kind; drawn by paperdoll_x6_fist), and
    the name filter then leaves out only lights (SKIP_HELD), so a morning star or a triple bolt crossbow is a weapon
    again. The objects are the sprites' own: with_custom() adds the custom pack's"""
    table = items_xml_table(items_xml) if items_xml else None
    entries = []
    for item_id, thing in sorted(sprites.objects.items()):
        flags = thing.flags
        if not flags.HasField("clothes") or flags.clothes.slot not in SLOTS:
            continue
        name, weapon = thing.name.lower(), ""
        if table is not None:
            if item_id not in table:
                continue
            name, weapon = table[item_id][0].lower() or name, table[item_id][1]
            if table[item_id][2] > GENERIC_RANGE and thing.name:
                name = thing.name.lower()  # "weapon of carving": its own name ("axe of mayhem")
            if weapon in ("ammunition", "ammo") or (weapon in ("missile", "spellbook") and not held):
                continue
            if weapon == "fist":
                from paperdoll_x6_fist import fist_family
                if not (fists and fist_family({"id": item_id, "name": name, "weapon": weapon})):
                    continue
        slot = SLOTS[flags.clothes.slot]
        kind = held_kind(name, weapon, slot) if held else None
        skip = SKIP_HELD if held else SKIP_NAMES
        if not name or (kind is None and skip.search(name) and not (quivers and QUIVER.search(name))):
            continue
        info = thing.frame_group[0].sprite_info
        entry = {"id": item_id, "name": name, "slot": slot, "weapon": weapon,
                 "two_handed": flags.clothes.slot == 0, "icon": int(info.sprite_id[0])}
        if kind:
            entry["held"] = kind
        entries.append(entry)
    return entries


def with_custom(sprites, pack_dir):
    """the sprites with the custom pack's own items as well (data/things/custom): the objects the official
    appearances do not have and the sheets their pictures are in. The owner (2026-12-06): "os itens OLD, que vêm dos
    ANCIENTS ... estão faltando esses paperdolls": the old equipment the Ancient monsters drop (60060-60072,
    60130-60142, tools/custom-assets/build_creatures74.py) is in that pack only, so the catalog never saw it.
    An official item the pack draws anew keeps its official picture here (the layers made from it stay as they
    are), and the paper doll sheets themselves (pack_outfits.PREFIX) are left out: a run writes them anew."""
    import json
    import os
    from pack_outfits import PREFIX
    from tibia_sprites import TibiaSprites
    if not pack_dir or not os.path.exists(os.path.join(pack_dir, "catalog-content.json")):
        return sprites
    pack = TibiaSprites(pack_dir, os.path.dirname(sys.modules["appearances_pb2"].__file__))
    for item_id, thing in pack.objects.items():
        if item_id not in sprites.objects:
            sprites.objects[item_id] = thing
    folder = os.path.abspath(pack_dir)
    sheets = [(first, last, kind, os.path.join(folder, name)) for first, last, kind, name in pack.sheets
              if not name.startswith(PREFIX)]
    sprites.sheets = sorted(sprites.sheets + sheets)
    return sprites


def icon(sprites, item):
    thing = sprites.objects[item]
    return sprites.sprite(thing.frame_group[0].sprite_info.sprite_id[0]).convert("RGBA")


# ------------------------------------------------------------------ colours

def hsv_of(rgb):
    a = np.asarray(rgb, float) / 255.0
    mx, mn = a.max(-1), a.min(-1)
    s = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    d = np.maximum(mx - mn, 1e-6)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) / 6.0
    return h, s, mx


def ramp_of(pixels, tones=6):
    """a ramp of `tones` colours, darkest first, evenly spaced in brightness from the pixels' dark to light end,
    each the hue of the pixels of about that brightness (as paperdoll.ramp_from)"""
    pixels = np.asarray(pixels, float)
    values = luma(pixels)
    low, high = np.percentile(values, 3), np.percentile(values, 97)
    if high - low < 40:  # a flat colour: give it a ramp anyway
        middle = (low + high) / 2
        low, high = max(20.0, middle - 55), min(245.0, middle + 55)
    out = []
    for i in range(tones):
        wanted = low + (high - low) * i / (tones - 1)
        nearest = np.argsort(np.abs(values - wanted))[:max(3, len(pixels) // 8)]
        colour = pixels[nearest].mean(axis=0)
        out.append(np.clip(colour * wanted / max(1.0, luma(colour[None])[0]), 0, 255))
    return np.array(out)


def clusters(pixels, k=3, rounds=12):
    """the pixels in k groups of colour (hue weighted by saturation, and brightness): labels, centres"""
    h, s, v = hsv_of(pixels)
    weight = np.clip(s * 1.6, 0, 1)
    points = np.stack([np.cos(2 * np.pi * h) * weight, np.sin(2 * np.pi * h) * weight, v * 0.7], 1)
    k = min(k, len(points))
    centres = [points[np.argmax(weight)]]
    while len(centres) < k:  # the farthest point from those chosen: groups apart from the start
        d = np.min([((points - c) ** 2).sum(1) for c in centres], axis=0)
        centres.append(points[int(np.argmax(d))])
    centres = np.array(centres)
    for _ in range(rounds):
        labels = np.argmin(((points[:, None, :] - centres[None]) ** 2).sum(-1), 1)
        for j in range(k):
            if (labels == j).any():
                centres[j] = points[labels == j].mean(0)
    return labels, centres


def palette(sprites, item):
    """the item's colours: main (its largest group), accent (a second group of another hue, gold trims,
    gems), material ("metal", "leather", "cloth") and how much the icon shines"""
    picture = np.array(icon(sprites, item)).astype(np.float32)
    pixels = picture[picture[..., 3] > 0][:, :3]
    pixels = pixels[luma(pixels) > 38]  # the outline is not a colour of the item
    if len(pixels) < 12:
        pixels = picture[picture[..., 3] > 0][:, :3]
    labels, centres = clusters(pixels, 3)
    sizes = np.bincount(labels, minlength=len(centres))
    order = np.argsort(-sizes)
    main = pixels[labels == order[0]]
    h, s, v = hsv_of(main)
    chroma_main = np.array([np.cos(2 * np.pi * np.median(h)), np.sin(2 * np.pi * np.median(h))]) * np.median(s)
    accent = None
    for j in order[1:]:
        group = pixels[labels == j]
        if len(group) < max(6, 0.07 * len(pixels)):
            continue
        gh, gs, gv = hsv_of(group)
        chroma = np.array([np.cos(2 * np.pi * np.median(gh)), np.sin(2 * np.pi * np.median(gh))]) * np.median(gs)
        if np.linalg.norm(chroma - chroma_main) > 0.18:
            accent = group
            break
    mean_s, mean_h, mean_v = float(np.median(s)), float(np.median(h)), float(np.median(v))
    if mean_s < 0.2:
        material = "metal"
    elif 0.02 < mean_h < 0.14 and mean_v < 0.72 and mean_s < 0.75:
        material = "leather"
    else:
        material = "cloth"
    out = {"main": ramp_of(main), "material": material, "hue": mean_h, "saturation": mean_s, "value": mean_v,
           "accent": ramp_of(accent) if accent is not None else None,
           "all": ramp_of(pixels)}
    out["dark"] = np.clip(out["main"] * 0.55, 0, 255)
    return out


# ------------------------------------------------------------------ the archetypes

def words(name, *keys):
    return any(re.search(r"\b" + key, name) for key in keys)


# v4: the items drawn from an official outfit's own art, recoloured, because side by side with the engines
# above it looked better (the comparison sheets of the v4 exploration). Only these ids: on the others the
# official donor reads as that outfit's part, not as the item.
#   paperdoll_v4_retrieval_head: hats and helmets an official outfit wears (santa hat, pirate hat, the
#       Dragon Slayer's helm for the elite draken, the Lupine Warden's wolf head)
#   paperdoll_v4_retrieval_body: robes and dresses with the folds and sleeves of the official robes
#   paperdoll_v4_retrieval_legs: plain cloth trousers with the Citizen's folds
V4_ENGINES = {
    "head": ("paperdoll_v4_retrieval_head", {6531, 6096, 11689, 22062}),
    "body": ("paperdoll_v4_retrieval_body", {3566, 3568, 3570, 7991, 8038, 8045, 10438, 32585, 44623, 44624,
                                             50255}),
    "legs": ("paperdoll_v4_retrieval_legs", {645, 3559, 9383}),
}


def v4_item(sprites, entry):
    """the v4 engine's drawing of an entry it is chosen for (V4_ENGINES), or None"""
    name, ids = V4_ENGINES.get(entry["slot"], (None, ()))
    if entry["id"] not in ids:
        return None
    import importlib
    try:
        return importlib.import_module(name).make_v4(sprites, entry)
    except Exception:  # the v4 engine failing keeps the item on the live engines
        return None


def make(sprites, entry, pal=None):
    """the drawing of one catalog entry: an Item (worn) or a Carried (a weapon, a shield on the back)"""
    import paperdoll
    if entry["slot"] == "head":
        import paperdoll_head as module
    elif entry["slot"] == "body":
        import paperdoll_body as module
    elif entry["slot"] in ("legs", "feet"):
        import paperdoll_legs as module
    else:
        import paperdoll_carried as module
    # what is worn is a mould: a piece of an official outfit painted in the item's colours (paperdoll_molds.py)
    if entry["slot"] in ("head", "body", "legs", "feet"):
        import paperdoll_molds
        moulded = paperdoll_molds.make_mould(sprites, entry)
        if moulded is not None:
            return moulded
    # the items an official outfit already draws best (v4 engines, by item: see V4_ENGINES)
    official = v4_item(sprites, entry)
    if official is not None:
        return official
    # an item drawn by hand in paperdoll.py keeps its drawing, unless its slot's module takes it over
    # (TAKES_HAND_MADE: the ids it draws itself)
    hand = paperdoll.HAND_MADE.get(entry["id"])
    if hand is not None and entry["id"] not in getattr(module, "TAKES_HAND_MADE", ()):
        return hand(sprites)
    pal = pal or palette(sprites, entry["id"])
    return module.choose(sprites, entry, pal)


class Generic:
    """a mixin for the archetypes: an item of the catalog, drawn in its own sprite's colours (self.pal)"""
    archetype = "?"

    def __init__(self, sprites, entry, pal):
        from paperdoll import Item
        self.entry, self.pal = entry, pal
        self.key = "item_%d" % entry["id"]
        self.item_id, self.name = entry["id"], entry["name"]
        if pal["material"] == "metal":
            self.contrast, self.shine = 0.9, 0.8
        elif pal["material"] == "leather":
            self.contrast, self.shine = 0.85, 0.0
        else:
            self.contrast, self.shine = 0.8, 0.0
        Item.__init__(self, sprites)

    def accent(self, fallback="main", factor=1.0):
        """the accent ramp, or a lighter or darker main where the icon has none"""
        ramp = self.pal["accent"] if self.pal["accent"] is not None else self.pal[fallback]
        return np.clip(np.asarray(ramp) * factor, 0, 255)


# ------------------------------------------------------------------ the item's own pixels on the body

class IconTexture:
    """an item's sprite used as the texture of its layer, so that the layer shows the item's own details (a skull,
    an emblem, gems, the pattern of its scales) instead of a pattern drawn by rule.

    The icon is cropped to its pixels and its black outline peeled off (the layer gets Tibia's outline anew);
    sample(u, v) gives the colour at u (0 left to 1 right) and v (0 top to 1 bottom) of what is left, nearest
    pixel, and whether that point lies on the item (outside it, the nearest pixel of the item is given).
    half(side) is the left or right half, mirrored to read from the middle outward (a pair of boots, the two legs
    of trousers: icon(…).half("left")). Shades: luma(u, v) of the icon, mean_luma; shade_like(rgb, factor) keeps
    the hue and scales the brightness."""

    def __init__(self, picture, peel=True):
        from scipy import ndimage
        a = np.array(picture.convert("RGBA")).astype(np.float32)
        alpha = a[..., 3] > 0
        if peel and alpha.sum() > 30:
            dark = luma(a[..., :3]) < 40
            edge = alpha & ~ndimage.binary_erosion(alpha)
            alpha = alpha & ~(edge & dark)
        if not alpha.any():
            alpha = a[..., 3] > 0
        ys, xs = np.nonzero(alpha)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        self.rgb = a[y0:y1, x0:x1, :3]
        self.alpha = alpha[y0:y1, x0:x1]
        _, (iy, ix) = ndimage.distance_transform_edt(~self.alpha, return_indices=True)
        self.filled = self.rgb[iy, ix]  # every point coloured by the item's nearest pixel
        self.h, self.w = self.alpha.shape
        self.mean_luma = float(luma(self.rgb[self.alpha]).mean())

    @classmethod
    def of(cls, sprites, item, peel=True):
        return cls(icon(sprites, item), peel)

    def sample(self, u, v):
        u, v = np.asarray(u, float), np.asarray(v, float)
        x = np.clip((u * self.w).astype(int), 0, self.w - 1)
        y = np.clip((v * self.h).astype(int), 0, self.h - 1)
        return self.filled[y, x], self.alpha[y, x]

    def luma(self, u, v):
        rgb, _ = self.sample(u, v)
        return luma(rgb)

    def half(self, side):
        """the left or right half (of a pair of boots, of trousers) as its own texture"""
        from PIL import Image
        mid = self.w // 2
        part = self.filled[:, :mid] if side == "left" else self.filled[:, self.w - mid:]
        mask = self.alpha[:, :mid] if side == "left" else self.alpha[:, self.w - mid:]
        out = np.zeros(part.shape[:2] + (4,), np.uint8)
        out[..., :3] = np.clip(part, 0, 255)
        out[..., 3] = mask * 255
        return IconTexture(Image.fromarray(out), peel=False)


def shade_like(rgb, factor):
    """colours made lighter or darker (factor per pixel, 1 = as they are), hue kept"""
    rgb = np.asarray(rgb, float)
    factor = np.asarray(factor, float)[..., None]
    lighter = rgb + (255 - rgb) * np.clip(factor - 1, 0, 1)
    darker = rgb * np.clip(factor, 0, 1)
    return np.clip(np.where(factor > 1, lighter, darker), 0, 255)
