# Paper doll x5 FINAL: the winners of the v5 exploration combined into one layer per item.
#
#   make_final(sprites, entry, gate=True) -> FinalLayer (.frame(f) -> 64x64x4 uint8 for all 72 frames, .on_top
#       {way: bool}, .archetype, .choice) for every catalog entry (head, body, legs, feet, shield, weapon)
#   body_of(sprites) -> the base body every layer is drawn on (paperdoll_x5_basebody.BaseBodyX5)
#   candidates(sprites, entry) -> [(name, builder)] the alternatives of an item, best first (builder() -> layer)
#
# The layers are FINAL: worn layers already went through paperdoll_x5_seams, shields through the stylepass where
# the live engine draws them; paperdoll_all.render must not stylise them again (FinalLayer.final is True).
#
# Worn slots (head, body, legs, feet): a MOULD (a piece of an official outfit, paperdoll_molds) chosen by eye
#   A. head: paperdoll_x5_curatehead.json, 11 ids from the grown library paperdoll_x5_libhead.json;
#      body: paperdoll_x5_curatebody.json, MATCHBODY ids from paperdoll_x5_matchbody.json;
#      legs/feet: paperdoll_x5_curatelegs.json, MATCHLEGS ids from paperdoll_x5_matchlegs.json; the mounted frames
#      of legs and feet keep only what lies within 2 px of the Citizen's figure (curatelegs: a spear tip, a bag).
#      A mould the critic found broken (BANNED, OPEN_FACE_BANNED) is never used: the item takes REPLACE's mould.
#   B. painted in the item's colours (Painter): rows whose colours were set by eye keep them (palette x template);
#      the others: the icon's colour groups on the mould's channels as main maps them (icon_colours, which keeps
#      small trims: the gold of demon and crown armor), each channel painted with its group's own colour RAMP
#      (freergb: no 133-colour palette, so reds stay red, golds gold) = mode "rgbm"; or palettefit's mapping with
#      the same ramps ("rgb", per id: COLOUR_MODE, paperdoll_x5_final.json "colour"); then the donor's BAKED colours
#      that clash with the item recoloured (bakedrecolour: the white Nightmare chest, the Dragon Slayer's greens).
#      The magic plate armor keeps its live painting (palette).
#   C. per-id MODS that move or scale official pixels (warp, lift3d pauldrons / skirt) or add small icon parts
#      (protrude, emblem); a synthesised 3D drawing (helmet3d) only where the mould is the wrong object (24397).
#   D. paperdoll_x5_seams.process as the last step (not on live fallbacks).
#   E. every layer is drawn for, and gated on, the x5 base body (paperdoll_x5_basebody.BaseBodyX5).
# Carried: crossbows by paperdoll_x5_weaponmould (in the hand), every other weapon live (paperdoll_carried, on the
#   back): one convention per family. Shields live + stylepass (SHIELD_ENGINE empty: see there).
# G. the GATE: paperdoll_x5_critic.broken on the final frames; a broken layer falls back to the next candidate
#   that is not (the live layer last); when every one is broken, the one the critic scores best.
#
#   python paperdoll_x5_final.py catalog <out dir>   every catalog item: choices, critic, timing (one process)
import json
import os
import time

import numpy as np

import paperdoll_molds as M
from outfit_parts import FRAMES, luma

HERE = os.path.dirname(os.path.abspath(__file__))
WORN = ("head", "body", "legs", "feet")
ALL_TRUE = {0: True, 1: True, 2: True, 3: True}
_cache = {}

# ------------------------------------------------------------------ A. the mould of an item

# body ids where the matchbody table's mould + colours read better than curatebody (looked at side by side:
# 3567 8063 3402 read better curated; 8049 8037 have a banned mould in matchbody)
MATCHBODY = set()
# legs / feet ids where matchlegs reads better than curatelegs (of 3557 3371 812 821 3558 7464 8095 19366 40595 10201:
# knight legs as black chain, magma legs dark red, chain legs light chain, icy culottes as ice)
MATCHLEGS = {3371, 821, 3558, 19366}
# the grown head library's moulds for these ids (paperdoll_x5_libhead.json)
LIBHEAD = {3406, 5917, 9013, 37336, 9653, 11674, 20184, 32630, 36670, 26187, 3395}
# moulds the critic found broken: (look, addons or None = any, region)
BANNED = [(1292, (1, 2), "robe"), (289, (1, 2), "robe"), (633, None, "body"), (1161, None, "body"),
          (130, None, "feet")]
# head moulds that hide the face: never for an open-faced item (paperdoll_x5_critic.open_faced)
OPEN_FACE_BANNED = {(268, (1,)), (278, (2,)), (152, (1,))}
# the mould a banned choice is replaced by (looked at side by side): id -> table row
_PLATE = lambda look, colours=None: dict({"look": look, "addons": [], "region": "body"},  # noqa: E731
                                        **({"colours": colours} if colours else {}))
REPLACE = {3397: _PLATE(134), 8050: _PLATE(268), 32628: _PLATE(1713),  # dwarven, crystalline, ghost chestplate
           # the platemails of the heart sets (cuirass 1722, hauberk 134 as curated): 1489 in the curated colours
           22520: _PLATE(1489, [76, 0, 94]), 22523: _PLATE(1489, [76, 0, 82]), 22526: _PLATE(1489, [76, 0, 90]),
           22529: _PLATE(1489, [76, 0, 86]),
           7458: {"look": 251, "addons": [2], "region": "head", "colours": [95, 0]},  # fur cap: a fur hood
           50190: {"look": 151, "addons": [2], "region": "head"},  # dark vision bandana: a bandana
           # the dark wizard's crown, two ids of one picture (an items.xml range): the mould the first drew best;
           # by name alone the second came out as the Summoner's thin red ring
           22153: {"look": 138, "addons": [2], "region": "head"}, 22154: {"look": 138, "addons": [2], "region": "head"}}


def _load(name):
    if name not in _cache:
        _cache[name] = json.load(open(os.path.join(HERE, "paperdoll_x5_%s.json" % name)))
    return _cache[name]


def banned(mould, entry):
    look, addons, region = mould
    for b_look, b_addons, b_region in BANNED:
        if look == b_look and region == b_region and (b_addons is None or tuple(sorted(addons)) == b_addons):
            return True
    if region == "head" and (look, tuple(sorted(addons))) in OPEN_FACE_BANNED:
        from paperdoll_x5_critic import open_faced
        return open_faced(entry)
    return False


def _mould(row):
    return int(row["look"]), tuple(int(a) for a in row.get("addons", ())), row["region"]


# the old equipment the Ancient monsters drop (the custom pack's 7.4 sprites, tools/custom-assets/
# build_creatures74.py OLD_ITEMS: each a copy of today's item `ref` with the old picture) is today's item in shape:
# it takes that item's chosen mould and is painted in its own icon's colours. The owner (2026-12-06): "os itens OLD,
# que vêm dos ANCIENTS ... estão faltando esses paperdolls". Without its twin's row, a generic mould by name drew
# the silver old scale armor with green scales
LOOKS_LIKE = {60060: 3377, 60071: 3380, 60132: 3562, 60142: 3566, 60064: 3558, 60072: 3554,
              60062: 3367, 60068: 3384, 60133: 3353,
              # the official "old tibia item"s (items.xml ranges 24498-24540, 24545-24802; the owner asked for the
              # ranges' items on 2026-12-06): 7.4 pictures too, the twin read off the icon by eye. Without it a mould
              # by name drew the leather legs as a red kilt and the 7.4 scale armor dark
              24535: 3384, 24637: 3355, 24532: 3385,  # dark helmet, leather helmet, crown helmet
              24646: 3380, 24695: 3377, 24752: 3358, 24636: 3361, 24531: 3381,  # noble, scale, chain, leather, crown
              24638: 3559, 24871: 3362, 24533: 3382, 24514: 3372}  # leather, studded, crown, brass legs


def row_of(entry):
    """(row, source) the item's mould row ({look, addons, region, colours?, channels?}), or (None, None): no mould
    (the item keeps the live engine: glasses, fish tails, ...)"""
    iid, slot = LOOKS_LIKE.get(entry["id"], entry["id"]), entry["slot"]
    key = str(iid)
    row, source = None, None
    if iid in REPLACE:
        row, source = REPLACE[iid], "replace"
    elif slot == "head":
        if iid in LIBHEAD and key in _load("libhead"):
            row, source = _load("libhead")[key], "libhead"
        elif key in _load("curatehead"):
            row, source = _load("curatehead")[key], "curatehead"
    elif slot == "body":
        if iid in MATCHBODY and key in _load("matchbody"):
            row, source = _load("matchbody")[key], "matchbody"
        elif key in _load("curatebody"):
            row, source = _load("curatebody")[key], "curatebody"
    elif slot in ("legs", "feet"):
        if iid in MATCHLEGS and key in _load("matchlegs"):
            row, source = _load("matchlegs")[key], "matchlegs"
        elif key in _load("curatelegs"):
            row, source = _load("curatelegs")[key], "curatelegs"
    if row is None:
        return None, None
    if banned(_mould(row), entry):
        return None, "banned"
    if source == "libhead":
        import paperdoll_x5_libhead
        paperdoll_x5_libhead.install()
    return row, source


def combined_table():
    """{id: row} of every worn item's chosen mould (for engines that read a table: accents)"""
    if "table" not in _cache:
        table = {}
        for name in ("curatelegs", "curatebody", "curatehead"):
            table.update(_load(name))
        table.update({k: v for k, v in _load("libhead").items() if int(k) in LIBHEAD})
        table.update({k: v for k, v in _load("matchbody").items() if int(k) in MATCHBODY})
        table.update({k: v for k, v in _load("matchlegs").items() if int(k) in MATCHLEGS})
        table.update({str(k): v for k, v in REPLACE.items()})
        _cache["table"] = table
    return _cache["table"]


# ------------------------------------------------------------------ B. the colours

# The default painting is "rgbm" (main's colour groups on main's channels, each painted with the group's icon
# ramp: freergb) + the baked recolouring: on the bench it keeps the trims (gold on demon and crown armor) that
# palettefit's mapping drops, and fixes the pink reds. COLOUR_MODE: per-id other modes, "palette" for the owner's
# magic plate armor (as now), "rgb" (palettefit's mapping, the same ramps) from paperdoll_x5_final.json "colour"
# where the critic scores it 12+ points over rgbm, and the bench by eye. One painting style: ramps everywhere.
COLOUR_MODE = {3366: "palette", 8063: "rgb", 10439: "rgb", 29418: "rgb"}
BAKED_OFF = set()  # ids whose baked recolouring is left out (looked worse)
EYE_KEEP = {3381, 10384}  # looked at: rgbm better than the critic's pick


def choices():
    """paperdoll_x5_final.json: per-id choices computed offline ({"colour": {id: mode}, "baked_off": [ids]})"""
    if "choices" not in _cache:
        path = os.path.join(HERE, "paperdoll_x5_final.json")
        _cache["choices"] = json.load(open(path)) if os.path.exists(path) else {}
    return _cache["choices"]


def colour_mode(item_id):
    if item_id in COLOUR_MODE:
        return COLOUR_MODE[item_id]
    if item_id in EYE_KEEP:
        return "rgbm"
    return choices().get("colour", {}).get(str(item_id), "rgbm")


def _material(sprites, group):
    """the icon's pixels of the group's material (its hue and saturation, any brightness), as freergb takes it"""
    import paperdoll_x5_freergb as F
    from paperdoll_kit import icon
    picture = np.array(icon(sprites, group[1])).astype(np.float32)
    every = picture[picture[..., 3] > 0][:, :3]
    tone = group[0]
    centre = np.median(F._chroma(tone), 0)
    near = np.sqrt(((F._chroma(every) - centre) ** 2).sum(1)) < F.MATERIAL
    return every[near] if near.sum() >= len(tone) else tone


class Painter:
    """paints a mould's (picture, channel): masked channels in the item's colours, clashing baked colours
    recoloured. mode: "rgb" (palettefit mapping, freergb ramps), "pfit" (palettefit palette colours), "palette"
    (paperdoll_molds.icon_colours); a row with colours set by eye is always painted with them"""

    def __init__(self, sprites, entry, mould, row, mode="rgb", baked=True):
        import paperdoll_x5_palettefit as P
        self.sprites, self.entry, self.mould = sprites, entry, mould
        self.ramps = {}
        if row.get("colours"):
            mode = "eye"
            order = row.get("channels") or M.channel_order(sprites, mould)
            given = row["colours"]
            self.colours = {c: int(given[min(i, len(given) - 1)]) for i, c in enumerate(order)}
        elif mode in ("palette", "rgbm"):
            order = row.get("channels") or M.channel_order(sprites, mould)
            given = M.icon_colours(sprites, entry["id"])
            self.colours = {c: int(given[min(i, len(given) - 1)]) for i, c in enumerate(order)}
            if mode == "rgbm":  # freergb as it is: main's groups on main's channels, painted with their ramps
                import paperdoll_x5_freergb as F
                greys, _ = P.channel_greys(sprites, mould)
                groups = F.icon_groups(sprites, entry["id"])
                for i, c in enumerate(order):
                    if c in greys and len(greys[c]):
                        self.ramps[c] = F.ToneMap(greys[c], F.Ramp(*groups[min(i, len(groups) - 1)]))
        else:
            greys, order = P.channel_greys(sprites, mould)
            self.colours = P.fit_colours(sprites, entry, mould) if order else {}
            if mode == "rgb" and order:
                import paperdoll_x5_freergb as F
                groups = P.icon_groups(sprites, entry["id"], 4)
                which = P.assign(greys, order, groups)
                ramps = {}
                for c in order:
                    k = which[c]
                    if k not in ramps:
                        ramps[k] = F.Ramp(groups[k], _material(sprites, (groups[k], entry["id"])))
                    self.ramps[c] = F.ToneMap(greys[c], ramps[k])
        self.mode = mode
        self.recolour = None
        if baked:
            import paperdoll_x5_bakedrecolour as B

            class _Pseudo:
                pass
            pseudo = _Pseudo()
            pseudo.mould, pseudo.colours, pseudo.on_top, pseudo.archetype = mould, dict(self.colours), ALL_TRUE, ""
            try:
                rec = B.Recoloured(sprites, entry, pseudo)
                if rec.maps:
                    self.recolour = rec
            except Exception:
                self.recolour = None

    def paint(self, picture, channel):
        out = M.paint(picture, channel, {c: i for c, i in self.colours.items() if c not in self.ramps})
        for c, tone_map in self.ramps.items():
            sel = channel == c
            if sel.any():
                t = luma(picture[sel][:, :3].astype(float))
                out[sel, :3] = np.clip(np.round(tone_map.ramp(tone_map(t))), 0, 255).astype(np.uint8)
        if self.recolour is not None:
            out = self._baked(picture, channel, out)
        return out

    def _baked(self, picture, channel, out):
        """bakedrecolour.Recoloured.frame's recolouring of the baked pixels, on our painting"""
        import paperdoll_x5_bakedrecolour as B
        rec = self.recolour
        baked = B.baked_of(picture, channel)
        if not baked.any():
            return out
        px = picture[baked][:, :3].astype(float)
        labels = B.nearest(px, rec.plan["centres"], rec.plan["family"])
        if rec.plan["skin_head"]:
            from paperdoll_v4_retrieval_head import is_skin
            labels[is_skin(self.sprites, px)] = -1
        new = px.copy()
        for label, (src, ramp) in rec.maps.items():
            sel = labels == label
            if not sel.any():
                continue
            t = np.searchsorted(src, luma(px[sel]), side="right") / len(src)
            x = np.clip(t * (len(ramp) - 1), 0, len(ramp) - 1)
            i0 = np.floor(x).astype(int)
            i1 = np.minimum(i0 + 1, len(ramp) - 1)
            w = (x - i0)[:, None]
            new[sel] = ramp[i0] * (1 - w) + ramp[i1] * w
        rgb = out[..., :3].astype(float)
        rgb[baked] = new
        out = out.copy()
        out[..., :3] = np.clip(np.round(rgb), 0, 255).astype(np.uint8)
        return out


class MouldLayer:
    """a mould painted by a Painter (.frame, .on_top, and .mould / .colours as paperdoll_molds.Moulded, so the
    modifier engines take it as their mould)"""
    on_top = ALL_TRUE

    def __init__(self, sprites, mould, painter, clean_mounted=False):
        self.sprites, self.mould, self.painter = sprites, mould, painter
        self.colours = dict(painter.colours)
        self.clean_mounted = clean_mounted
        self.archetype = "mould %d%s %s %s%s" % (mould[0], "+" + "".join(map(str, mould[1])) if mould[1] else "",
                                                mould[2], painter.mode, " baked" if painter.recolour else "")
        self._frames = {}

    def paint(self, picture, channel, f=None):
        out = self.painter.paint(picture, channel)
        if self.clean_mounted and f is not None and f[3]:
            from outfit_parts import frame_of, grown
            figure = np.array(frame_of(self.sprites, 128, f).convert("RGBA"))[..., 3] > 0
            out = out.copy()
            out[~grown(figure, 2)] = 0
        return out

    def frame(self, f):
        if f not in self._frames:
            picture, channel = M.piece(self.sprites, self.mould, f)
            self._frames[f] = self.paint(picture, channel, f)
        return self._frames[f]


def mould_layer(sprites, entry, mode=None, baked=None, row=None):
    """the item's mould in its final colours (A + B), or None (no mould)"""
    if row is None:
        row, _ = row_of(entry)
    if row is None:
        return None
    mould = _mould(row)
    mode = mode or colour_mode(entry["id"])
    if baked is None:
        baked = (entry["id"] not in BAKED_OFF and str(entry["id"]) not in choices().get("baked_off", ())
                 and COLOUR_MODE.get(entry["id"]) != "palette")
    painter = Painter(sprites, entry, mould, row, mode, baked)
    return MouldLayer(sprites, mould, painter, clean_mounted=mould[2] in ("legs", "feet"))


# ------------------------------------------------------------------ C. the modifiers

class _AsMould:
    """paperdoll_molds.make_mould returns `layer` while inside (the modifier engines take their mould from it)"""

    def __init__(self, layer):
        self.layer = layer

    def __enter__(self):
        self.saved = M.make_mould
        M.make_mould = lambda *a, **k: self.layer
        return self

    def __exit__(self, *exc):
        M.make_mould = self.saved


def mod_protrude(sprites, entry, base):
    import paperdoll_x5_protrude as X
    with _AsMould(base):
        return X.make_x5(sprites, entry)


def mod_warp(sprites, entry, base):
    import paperdoll_x5_warp as W
    from scipy import ndimage
    with _AsMould(base):
        moulded, ops, why = W.plan(sprites, entry)
    if moulded is None or not ops:
        return None

    class Warped(W.Warped):
        def frame(self, f):
            if f not in self._frames:
                (b_pic, b_ch), picture, channel, (sy, sx, inside, moved) = self.warp(f)
                before = base.paint(b_pic, b_ch, f)
                out = base.paint(picture, channel, f)
                out, edge_now, ink, b_edge = W.cleanup(before, out, moved)
                alpha = out[..., 3] > 0
                edge = alpha & ~ndimage.binary_erosion(alpha)
                newly = edge & moved & ~(b_edge[sy, sx] & inside)
                fix = newly & (luma(out[..., :3].astype(float)) > 70)
                out[fix, :3] = ink
                self._frames[f] = out
            return self._frames[f]
    return Warped(sprites, base, ops, why)


def mod_lift3d(sprites, entry, base, only=None):
    import paperdoll_x5_lift3d as L
    mods = L.plan(sprites, entry, base)
    if only:
        mods = {k: v for k, v in mods.items() if k in only}
        if "horns" in only and "horns" not in mods and entry["slot"] == "head":
            mods["horns"] = "up" if any(w in entry["name"] for w in ("zaoan", "ancients")) else "curved"
    if not mods:
        return None
    colour, kind = L._horn_colour(sprites, entry["id"]) if "horns" in mods else (None, "template")
    return L.Lifted(sprites, base, mods, colour, kind)


def mod_accents(sprites, entry, base):
    import paperdoll_x5_accents as X
    X._cache["table"] = combined_table()
    return X.make_x5(sprites, entry)


def eng_partmix(sprites, entry, base):
    import paperdoll_x5_partmix as X
    return X.make_x5(sprites, entry)


def eng_armour3d(sprites, entry, base):
    import paperdoll_x5_armour3d as X
    return X.make_x5_all(sprites, entry)


def eng_legs3d(sprites, entry, base):
    import paperdoll_x5_legs3d as X
    return X.make_x5(sprites, entry)


def eng_helmet3d(sprites, entry, base):
    import paperdoll_x5_helmet3d as X
    return X.make_x5(sprites, entry)


class Posted:
    """a layer with a post-process (frames, entry, body) -> frames applied frame by frame"""

    def __init__(self, layer, post, entry, body, name):
        self.layer, self.post, self.entry, self.body = layer, post, entry, body
        self.on_top = getattr(layer, "on_top", None) or ALL_TRUE
        self.archetype = getattr(layer, "archetype", "?") + " + " + name
        self._frames = {}

    def frame(self, f):
        if f not in self._frames:
            self._frames[f] = self.post({f: self.layer.frame(f)}, self.entry, self.body)[f]
        return self._frames[f]


def mod_emblem(sprites, entry, base):
    import paperdoll_x5_emblem as X
    if X.emblem_of(sprites, entry) is None:
        return None
    return Posted(base, X.process, entry, body_of(sprites), "emblem")


MODIFIERS = {"protrude": mod_protrude, "warp": mod_warp, "emblem": mod_emblem, "accents": mod_accents,
             "lift3d": mod_lift3d, "pauldrons": lambda s, e, b: mod_lift3d(s, e, b, ("pauldrons",)),
             "skirt": lambda s, e, b: mod_lift3d(s, e, b, ("skirt",)),
             "horns": lambda s, e, b: mod_lift3d(s, e, b, ("horns",)),
             "partmix": eng_partmix, "armour3d": eng_armour3d, "legs3d": eng_legs3d, "helmet3d": eng_helmet3d}

# the candidate modifiers of the exploration, per id (the lead's list): every one is rendered beside the plain
# mould on the comparison sheets, MODS keeps the ones that won
TRY = {}
for _name, _ids in (("protrude", "139 3229 3230 3373 3384 3405 3408 10385 16109 17852 37164 40532 44636 44637"),
                    ("warp", "3573 7992 24397 39149 875 139 3405 31577 10201 4033 34098 22086"),
                    ("emblem", "3391 13993 28475 27648 50276 22531 3386 8061 3367"),
                    ("pauldrons", "3388 3397 3357 3360 3366"), ("skirt", "10384 3402"), ("horns", "3229 10385"),
                    ("partmix", "8063 3394 8060 3388 22085"),
                    ("armour3d", "3567 8039 10439 826 3562 8041 8064 9400"), ("legs3d", "3555 823 3559"),
                    ("helmet3d", "3573 7992 9653 5903 24397 50193 11700 3354 3011 26188 9013 3229 34156 3408 7461"),
                    ("accents", "3381 3387 3388 3392 3385 5741 3575 8059 8052 37608 29418 14087 820 9018 9019 9221")):
    for _i in _ids.split():
        TRY.setdefault(int(_i), []).append(_name)

# the winners (looked at side by side with the plain mould on the x5 body: $S/pd/x5/final/try_*.png):
# id -> [modifier, ...] applied in order on the mould. One style first: modifiers that move or scale official
# pixels (warp, pauldrons, skirt) or add small icon parts (protrude, emblem); a synthesised 3D drawing only where
# the item is otherwise the wrong object. Left out: the 3D hats (blobby), armour3d coats (smooth, flat: 826 3562
# 9400 10439 keep their moulds; 10439 painted "rgb" instead of the salmon rgbm), legs3d golden boots, partmix
# (garish), accents (another painting; 29418 takes "rgb" instead).
MODS = {}
for _name, _ids in (("warp", "139 875 3405 3573 7992 31577 39149 22086"),      # crests / tips / boot shafts
                    ("protrude", "3384 3408 10385 40532 44636 44637"),        # horns, eyestalks, feelers
                    ("emblem", "3391 13993 27648 28475"),                    # cross, gems on the chest
                    ("pauldrons", "3357 3360 3388 3397"), ("skirt", "3402 10384"),
                    # synthesised 3D only where the official pipeline draws the wrong object: the candy hat
                    # (a plain grey hat as a mould)
                    ("helmet3d", "24397")):
    for _i in _ids.split():
        MODS[int(_i)] = [_name]


# ------------------------------------------------------------------ the base body, the live layers

def body_of(sprites):
    """the x5 base body (BaseBodyX5), shared with paperdoll_all when it already has one"""
    try:
        import paperdoll_all as A
        b = A._state.get("body")
        if b is not None and type(b).__name__ == "BaseBodyX5" and b.sprites is sprites:
            return b
    except Exception:
        pass
    key = ("body", id(sprites))
    if key not in _cache:
        from paperdoll_x5_basebody import BaseBodyX5
        _cache[key] = BaseBodyX5(sprites, os.path.join(HERE, "tibia-body.json"))
    return _cache[key]


class Drawn:
    """a paperdoll Item (drawn on the body by paperdoll.draw_item) as a layer"""

    def __init__(self, item, body):
        self.item, self.body = item, body
        self.on_top = getattr(item, "on_top", None) or ALL_TRUE
        self.archetype = getattr(item, "archetype", "hand made")

    def frame(self, f):
        import paperdoll
        return paperdoll.draw_item(self.body, self.item, f)


def live(sprites, entry):
    """the layer main draws now (paperdoll_kit.make), as a layer with .frame"""
    from paperdoll_kit import make
    item = make(sprites, entry)
    if item is None:
        return None
    return item if hasattr(item, "frame") else Drawn(item, body_of(sprites))


# ------------------------------------------------------------------ F. carried

# weapon families drawn by paperdoll_x5_weaponmould (paperdoll_v4_retrieval_carried.family_of)
# (swords, sabres, spears read odd in the donors' poses facing W and mounted; daggers, wands, bows, scythes no
# better than live: live)
# crossbows only: one convention per family (in the hand or on the back), and the gate turns down the held
# clubs (82 of 98), axes (58 of 121), hammers (19 of 33) and staffs (7 of 12) as "detached piece floating off the
# body" (the raised poses going W): those families stay on the back (live); every crossbow passes.
WEAPON_FAMILIES = {"crossbow"}
# shield ids and their engine
# shieldmould drew the kite / tower ids 3410 3413 3428 3440 13998 28887 in the Nightmare's kite, hidden going W
# by design: the gate turns every one down ("empty facing W"), so all shields stay live (+ stylepass); weapon3d
# for 3420 3416 looked no better than live and is a synthesised 3D drawing: left out. id -> engine
SHIELD_ENGINE = {}


class Styled:
    """a live shield with paperdoll_v4_stylepass on its 72 frames (as paperdoll_all.render does)"""

    def __init__(self, layer, body):
        self.layer, self.body = layer, body
        self.on_top = getattr(layer, "on_top", None)
        self.archetype = getattr(layer, "archetype", "?") + " + stylepass"
        self._frames = None

    def frame(self, f):
        if self._frames is None:
            from paperdoll_v4_stylepass import stylise
            frames = {g: self.layer.frame(g) for g in FRAMES}
            self._frames = stylise(frames, "shield", {g: self.body.base(g)["picture"] for g in FRAMES})
        return self._frames[f]


def carried_candidates(sprites, entry):
    body = body_of(sprites)
    out = []
    if entry["slot"] == "weapon":
        import paperdoll_x5_weaponmould as WM
        fam = WM.family_of(entry)
        if fam in WEAPON_FAMILIES:
            out.append(("weaponmould", lambda: WM.make_x5(sprites, entry)))
        out.append(("live", lambda: live(sprites, entry)))
    else:
        engine = SHIELD_ENGINE.get(entry["id"])
        if engine == "shieldmould":
            import paperdoll_x5_shieldmould as SM
            out.append(("shieldmould", lambda: SM.make_x5(sprites, entry)))
        elif engine == "weapon3d":
            import paperdoll_x5_weapon3d as W3
            out.append(("weapon3d", lambda: W3.make_x5(sprites, entry)))
        out.append(("live", lambda: (lambda l: Styled(l, body) if l is not None else None)(live(sprites, entry))))
    return out


# ------------------------------------------------------------------ the candidates of an item, the gate

# hand-drawn standing frames (artist_head / artist_body) animated to 72 frames by paperdoll_x5_flow: the top
# candidate for their ids once paperdoll_x5_flow exists (the gate still applies)
ART_ENGINES = ("paperdoll_x5_art_head", "paperdoll_x5_art_body")


def art_candidate(sprites, entry):
    """a builder for the item's hand-drawn layer, or None (no drawing, or no paperdoll_x5_flow yet)"""
    import importlib
    import importlib.util
    import os
    if importlib.util.find_spec("paperdoll_x5_flow") is None:
        return None
    # the drawings are only standing frames: without the learnt motion (paperdoll_x5_flow.npz, validated) they
    # would stand still on a walking body
    # (a helmet moves rigidly with the head: paperdoll_x5_art_head carries it by the fitted head, no flow needed)
    if entry["slot"] != "head" and not os.path.exists(
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "paperdoll_x5_flow.npz")):
        return None
    for name in ART_ENGINES:
        if importlib.util.find_spec(name) is None:
            continue
        module = importlib.import_module(name)
        items = getattr(module, "ITEMS", None)
        if items is not None and entry["id"] not in items:
            continue
        return lambda module=module: module.make_x5(sprites, entry)
    return None


def worn_candidates(sprites, entry, mods=None):
    """[(name, builder)] best first: the chosen modifiers on the mould, the plain mould, the live layer"""
    body = body_of(sprites)
    out = []
    mods = MODS.get(entry["id"], ()) if mods is None else mods
    cache = {}

    def base():
        if "base" not in cache:
            cache["base"] = mould_layer(sprites, entry)
        return cache["base"]

    def chain(names):
        def build():
            layer = base()
            if layer is None:
                return None
            for name in names:
                nxt = MODIFIERS[name](sprites, entry, layer)
                if nxt is None:
                    return None
                layer = nxt
            return layer
        return build

    art = art_candidate(sprites, entry)
    if art is not None:
        out.append(("art", art))
    if mods:
        out.append(("+".join(mods), chain(mods)))
    out.append(("mould", base))
    out.append(("live", lambda: live(sprites, entry)))
    return out


def candidates(sprites, entry, mods=None):
    if entry["slot"] in WORN:
        return worn_candidates(sprites, entry, mods)
    return carried_candidates(sprites, entry)


# the owner's magic plate armor: exactly as main draws it (its mould, its palette painting, no seams pass)
AS_NOW = {3366}


def finish(frames, entry, body, name):
    """D: the seams post-process on worn layers (not on the live engines' hand-drawn items, not on AS_NOW)"""
    if entry["slot"] in WORN and name != "live" and entry["id"] not in AS_NOW:
        import paperdoll_x5_seams as SE
        frames = SE.process(frames, entry, body)
    return frames


class FinalLayer:
    final = True
    rejected = ()  # [(candidate, problems)] the gate turned down before this one

    def __init__(self, frames, on_top, archetype, choice, problems=None, score=None):
        self.frames, self.on_top, self.archetype, self.choice = frames, on_top, archetype, choice
        self.problems, self.score = problems or [], score

    def frame(self, f):
        return self.frames[f]


def behind_of(layer, slot):
    on_top = getattr(layer, "on_top", None)
    if on_top is None:
        on_top = {0: True, 1: False, 2: False, 3: True} if slot in ("weapon", "shield") else {}
    return sorted(w for w, top in on_top.items() if not top)


def render(sprites, entry, name, build):
    """(frames of all 72, on_top, archetype) of a candidate, or None"""
    body = body_of(sprites)
    layer = build()
    if layer is None:
        return None
    frames = {f: np.asarray(layer.frame(f), np.uint8) for f in FRAMES}
    frames = finish(frames, entry, body, name)
    on_top = getattr(layer, "on_top", None)
    if on_top is None and entry["slot"] in ("weapon", "shield"):
        on_top = {0: True, 1: False, 2: False, 3: True}
    return frames, on_top or ALL_TRUE, getattr(layer, "archetype", name)


def make_final(sprites, entry, gate=True, mods=None):
    """the item's final layer (see the top of the file)"""
    import paperdoll_x5_critic as C
    body = body_of(sprites)
    tried = []
    for name, build in candidates(sprites, entry, mods):
        try:
            got = render(sprites, entry, name, build)
        except Exception as error:  # a candidate that fails is skipped
            tried.append((name, ["error: %s" % str(error)[:80]], None))
            continue
        if got is None:
            continue
        frames, on_top, archetype = got
        if not gate:
            return FinalLayer(frames, on_top, archetype, name)
        e2 = dict(entry, behind=behind_of(type("L", (), {"on_top": on_top})(), entry["slot"]))
        problems = C.broken(frames, e2, body)
        if not problems:
            out = FinalLayer(frames, on_top, archetype, name, [], None)
            out.rejected = [(t[0], t[1]) for t in tried]
            return out
        tried.append((name, problems, (frames, on_top, archetype)))
    rendered = [t for t in tried if t[2] is not None]
    if not rendered:
        return None
    # every candidate broken: the one the critic scores best
    best = max(rendered, key=lambda t: C.score(t[2][0], dict(entry, behind=behind_of(
        type("L", (), {"on_top": t[2][1]})(), entry["slot"])), body)["score"])
    frames, on_top, archetype = best[2]
    out = FinalLayer(frames, on_top, archetype, best[0] + " (broken)", best[1])
    out.rejected = [(t[0], t[1]) for t in tried]
    return out


# ------------------------------------------------------------------ the whole catalog

def catalog_run(out_dir, things, pb2, items_xml, score=True, limit=0):
    """every layer of the catalog (items alike share one, as paperdoll_all): out_dir/final.json (resumable) with
    each layer's choice, what the gate turned down, the critic's score, the time it took"""
    import sys
    import paperdoll_all as A
    import paperdoll_x5_critic as C
    from paperdoll_kit import catalog
    A._init(things, pb2, os.path.join(HERE, "tibia-body.json"))
    sprites = A._state["sprites"]
    A._state["body"] = body_of(sprites)
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "final.json")
    done = json.load(open(path)) if os.path.exists(path) else {}
    seen, unique = set(), []
    for e in catalog(sprites, items_xml):
        if (e["slot"], e["icon"]) not in seen:
            seen.add((e["slot"], e["icon"]))
            unique.append(e)
    if limit:
        unique = unique[:limit]
    for n, e in enumerate(unique):
        if str(e["id"]) in done:
            continue
        t0 = time.time()
        try:
            layer = make_final(sprites, e)
        except Exception as error:
            done[str(e["id"])] = {"id": e["id"], "name": e["name"], "slot": e["slot"], "error": str(error)[:200]}
            continue
        took = time.time() - t0
        row = {"id": e["id"], "name": e["name"], "slot": e["slot"], "choice": layer.choice,
               "archetype": layer.archetype, "problems": layer.problems,
               "rejected": [[a, b] for a, b in layer.rejected], "seconds": round(took, 2)}
        if score:
            s = C.score(layer.frames, dict(e, behind=behind_of(layer, e["slot"])), A._state["body"])
            row.update(score=round(float(s["score"]), 2), official=round(float(s["official"]), 3),
                       icon=None if s["icon"] is None else round(float(s["icon"]), 3), broken=s["broken"])
        done[str(e["id"])] = row
        if n % 20 == 0:
            json.dump(done, open(path, "w"))
            print("%d/%d %.1fs" % (n, len(unique), took), file=sys.stderr, flush=True)
    json.dump(done, open(path, "w"))
    return done


if __name__ == "__main__":
    import sys
    S = "/tmp/claude-0/-home-user/982a56b6-c70a-5d10-ad60-91d56c2c99f2/scratchpad"
    if len(sys.argv) > 2 and sys.argv[1] == "catalog":
        catalog_run(sys.argv[2], os.path.join(HERE, "..", "..", "data", "things", "1525"), S + "/mapper",
                    "/home/user/brevesotserv/data/items/items.xml", limit=int(os.environ.get("LIMIT", 0)))
