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

import numpy as np

from outfit_parts import luma

# the clothes slot of an appearance: the paper doll slot it is drawn in
SLOTS = {1: "head", 4: "body", 7: "legs", 8: "feet", 5: "shield", 0: "weapon", 6: "weapon"}
# drawn first to last: the legs, the boots over them, the armour, the helmet, a shield and a weapon on the back
PRIORITY = {"legs": 1, "feet": 2, "body": 3, "head": 4, "shield": 5, "weapon": 6}


# ------------------------------------------------------------------ the catalog

def items_xml_table(path):
    """id -> (name, weaponType or "") of the server's items.xml"""
    text = open(path, encoding="utf-8", errors="replace").read()
    table = {}
    for match in re.finditer(r'<item\s+([^>]*?)(/?)>', text):
        attrs = match.group(1)
        found = re.search(r'\bid="(\d+)"', attrs)
        name = re.search(r'\bname="([^"]*)"', attrs)
        if not found:
            continue
        weapon = ""
        if not match.group(2):
            end = text.find("</item>", match.end())
            body = text[match.end():end if end > 0 else match.end()]
            kind = re.search(r'key="weaponType"\s+value="([^"]+)"', body)
            weapon = kind.group(1) if kind else ""
        table[int(found.group(1))] = (name.group(1) if name else "", weapon)
    return table


SKIP_NAMES = re.compile(r"\b(spellbook|book|throwing|star|stone|snowball|arrow|bolt|quiver|torch|lamp)\b")


def catalog(sprites, items_xml=None):
    """every item worn in a paper doll slot. With the server's items.xml, only the items it has, named as it names
    them, its fist weapons and ammunition left out"""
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
            if weapon in ("fist", "ammunition", "missile", "spellbook"):
                continue
        if not name or SKIP_NAMES.search(name):
            continue
        slot = SLOTS[flags.clothes.slot]
        info = thing.frame_group[0].sprite_info
        entries.append({"id": item_id, "name": name, "slot": slot, "weapon": weapon,
                        "two_handed": flags.clothes.slot == 0, "icon": int(info.sprite_id[0])})
    return entries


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


def make(sprites, entry, pal=None):
    """the drawing of one catalog entry: an Item (worn) or a Carried (a weapon, a shield on the back)"""
    import paperdoll
    hand = paperdoll.HAND_MADE.get(entry["id"])
    if hand is not None:
        return hand(sprites)
    pal = pal or palette(sprites, entry["id"])
    if entry["slot"] == "head":
        import paperdoll_head as module
    elif entry["slot"] == "body":
        import paperdoll_body as module
    elif entry["slot"] in ("legs", "feet"):
        import paperdoll_legs as module
    else:
        import paperdoll_carried as module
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
