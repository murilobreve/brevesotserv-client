"""Tailored surfaces for the paper doll. Coordinates follow the shoulders and belt."""
import numpy as np
from scipy.ndimage import binary_erosion

from forged_armor import FIRE, FROST, JADE, MOLTEN, SUN, VOLT, WINE
from heraldry import AMETHYST, AZURE, BRASS, COPPER, ONYX, PEARL, RUBY, STEEL, TURQUOISE
from leg_plates import HIDE, MOSS
from starter_attire import FOREST, LATON

# A cut controls the outline of the seams. Keep the dyes sampled from the
# equipped layer, including old versions which share the same item name.
CUTS = {
    'plate': 'plate armor|brass armor|golden armor|knight armor|dark armor|dwarven armor|paladin armor|albino plate|lion plate|glooth cape|gnomish cuirass',
    'scale': 'scale armor|old scale armor|dragon scale mail|elven mail|royal draken mail|royal scale robe|gill coat|merudri scale mail|unerring dragon scale armor|dauntless dragon scale armor|mystical dragon robe',
    'mail': 'chain armor|heavy metal t-shirt|elite draken mail|merudri battle mail',
    'lamellar': 'zaoan armor|zaoan robe|zaoan monk robe|death oyoroi|merudri nanbando|naga tanko|ghazbaran oyoroi|stoic iks cuirass|stoic iks chestplate|broken iks cuirass|stoic iks robe',
    'fur': 'leopard armor|mammoth fur cape|fur armor|bear skin|mutated skin armor|norcferatu bloodhide',
    'leather': "leather armor|studded armor|leather harness|belted cape|pirate shirt|master archer's armor|native armor|buckle|pair of old bracers|ranger's cloak|jacket|witchhunter's coat",
    'petal': 'terra mantle|greenwood coat|swamplair armor|earthborn titan armor|living armor|embrace of nature|spiritthorn armor|leaf robe|calopteryx cape|goo shell',
    'silk': "simple dress|white dress|ball gown|hibiscus dress|summer dress|girl's dress|flower dress|swan feather cloak|dream shroud|traditional shirt",
    'royal': 'noble armor|old noble armor|crown armor|amazon armor|ornate chestplate|yalahari armor|divine plate|falcon plate|magic plate armor|prismatic armor|depth lorica|gnome armor|eldritch cuirass|ghost chestplate',
    'ember': 'magma coat|demon armor|dragon robe|lavos armor|fireborn giant armor|molten plate|robe of the underworld|heat core|green demon armor|dawnfire sherwani|arcane dragon robe|magma robe',
    'crystal': 'glacier robe|lightning robe|robe of the ice queen|crystalline armor|voltage armor|windborn colossus armor|oceanborn leviathan armor|frozen plate|energy robe|ice robe',
    'bone': "skullcracker armor|mooh'tah plate|soulshell|norcferatu tuskplate|norcferatu bonecloak|spirit bind",
    'wrap': 'plain monk robe|monk robe|robe of enlightenment|ethno coat|toga mortis|burial shroud|soulgarb|sherwani',
}
CUT = {n: cut for cut, names in CUTS.items() for n in names.split('|')}
LEGACY = {24531: 'royal', 24636: 'leather', 24646: 'royal', 24695: 'scale', 24752: 'leather'}
ELEMENTS = {'fire': MOLTEN, 'earth': JADE, 'thunder': VOLT, 'frost': FROST}
ACCENTS = {
    'terra mantle': MOSS, 'magician\'s robe': AMETHYST, 'glacier robe': FROST,
    'royal draken mail': RUBY, 'elite draken mail': AMETHYST, 'dragon scale mail': JADE,
    'magic plate armor': TURQUOISE, 'yalahari armor': TURQUOISE, 'prismatic armor': AZURE,
    'crown armor': RUBY, 'green demon armor': JADE, 'golden armor': RUBY,
    'knight armor': STEEL, 'dwarven armor': COPPER, 'leather armor': COPPER,
    'lightning robe': VOLT, 'voltage armor': VOLT, 'energy robe': VOLT,
    'frozen plate': FROST, 'falcon plate': AZURE, 'spiritthorn armor': TURQUOISE,
    'gnome armor': RUBY, 'monk robe': WINE, 'plain monk robe': HIDE,
    'jacket': COPPER, 'blue robe': AZURE, 'red robe': RUBY, 'old red robe': RUBY,
    'belted cape': COPPER, 'pirate shirt': RUBY, 'brass armor': LATON,
    'dark armor': ONYX, 'paladin armor': RUBY, 'zaoan armor': RUBY,
}
DEFAULT = dict(plate=STEEL, scale=FOREST, mail=STEEL, lamellar=COPPER, fur=HIDE,
               leather=BRASS, petal=JADE, silk=PEARL, royal=SUN, ember=FIRE,
               crystal=FROST, bone=PEARL, wrap=BRASS, cloth=BRASS)


def design(name, item_id):
    cut = CUT.get(name, LEGACY.get(item_id, 'cloth'))
    for prefix, ramp in ELEMENTS.items():
        if name.startswith(prefix + 'heart '):
            return {'cuirass': 'royal', 'hauberk': 'mail', 'platemail': 'plate'}[name.split()[-1]], ramp
        if name.startswith((prefix + 'soul ', prefix + 'mind ')):
            return ('wrap' if 'soul' in name else 'cloth'), ramp
    return cut, ACCENTS.get(name, DEFAULT[cut])


def draw(frame, pose, way, name, item_id):
    cut, accent = design(name, item_id)
    mask = frame[..., 3] > 0
    y, x = np.nonzero(mask)
    if not len(y):
        return frame
    src = frame[y, x, :3].astype(float)
    inner = binary_erosion(mask)[y, x] & (src.max(axis=1) > 7)
    points = np.column_stack((x, y)) + 0.5
    neck = pose['neck']
    axis = pose['pelvis'] - neck
    length = max(1., np.linalg.norm(axis))
    axis = axis / length
    t = (points - neck) @ axis
    u = (points - neck) @ [-axis[1], axis[0]]
    r = abs(u)
    front = way in (1, 2)
    top = (r < 6.5) & (t > -3) & (t < length + 1.3)
    shade = np.interp(src @ [0.3, 0.59, 0.11], [0, 30, 80, 145, 222], [0.5, 2, 3.7, 5.4, 7])
    light = 0.47 * shade + 3.1 - 0.32 * abs(u + 1.3)
    seam = t - length + 0.52 * r
    rim = BRASS if cut not in ('mail', 'bone', 'crystal', 'silk') else PEARL
    rgb = src.copy()

    def line(region, ramp, value, opacity=0.85):
        use = inner & region
        index = np.rint(np.broadcast_to(value, x.shape)[use]).astype(int)
        rgb[use] = src[use] * (1 - opacity) + ramp[np.clip(index, 0, 7)] * opacity

    def relief(region, delta):
        use = inner & region
        gain = np.broadcast_to(delta, x.shape)[use, None]
        rgb[use] = np.clip(src[use] * (1 + gain * 0.16) + gain * 9, 0, 255)

    relief(inner, 0.5 - 0.13 * u)
    rigid = cut in ('plate', 'royal', 'lamellar', 'bone', 'ember', 'crystal')
    if rigid:
        if cut == 'crystal':
            facet = (r + 0.59 * t) % 4.75
            relief(top, np.where(facet < 1, 2, 0.72 * facet - 1.7))
            line(top & (facet < 0.67), accent, light + 1.8)
        elif cut == 'ember':
            fissure = (t + 0.82 * r + np.floor(r / 2) % 2) % 4.6
            relief(top, -0.75)
            line(top & (fissure < 1.22), accent, light + 1.4)
            line(top & (fissure > 3.8), ONYX, 0.8)
        elif cut == 'bone':
            arc = (t + np.sqrt(r) * 1.2) % 3.65
            line(top & (arc < 1.28), PEARL, light + 0.45, 0.72)
            line(top & (arc > 2.95), ONYX, 0.8)
        elif cut == 'lamellar':
            strip = (seam + 0.25 * t) % 4.2
            relief(top, np.where(strip < 1, -2.4, 0.65))
            line(top & (strip > 3.25), accent, light + 0.75, 0.66)
            line(top & (strip < 1.6) & (abs(r - 3) < 0.6), BRASS, 5.3)
        else:
            relief(top, 1.45 - 0.41 * abs(u + 1.3))
            arc = seam + (1.1 if cut == 'royal' else 0.3)
            line(top & (abs(arc) < 0.74), ONYX, 1)
            line(top & (abs(arc + 1) < 0.58), rim, light + 0.9, 0.72)
            line(top & (r < 0.58), accent, light + 0.4, 0.7)
        for side in ('l_', 'r_'):
            dx, dy = (points - pose[side + 'shoulder']).T
            d = np.hypot(dx, dy)
            if cut == 'lamellar':
                d = np.maximum(abs(dx), abs(dy)) + 0.25 * np.minimum(abs(dx), abs(dy))
            glint = 5.65 - 0.53 * d - 0.69 * dx - 0.59 * dy
            relief(d < 3.8, 1.2 - 0.61 * dx - 0.41 * dy)
            line(abs(d - 4.35) < 0.54, ONYX, 1, 0.65)
            line(abs(d - 3.54) < 0.49, rim, glint + 0.65, 0.72)
            if cut == 'royal':
                line(abs(dx) + abs(dy) < 2.1, rim, glint)
                line(d < 1.3, accent, glint)
            else:
                line((abs(dy - 1.35) < 0.59) & (abs(dx) < 2.7), accent, glint + 0.5, 0.65)
    elif cut in ('mail', 'scale', 'fur', 'petal'):
        pitch = {'mail': 2.6, 'scale': 4.3, 'fur': 3.6, 'petal': 5.25}[cut]
        rank = np.floor(t / (pitch * 0.7))
        flank = abs((u / pitch + rank / 2) % 1 - 0.5)
        folds = (t / (pitch * 0.7) + flank) % 1
        relief(inner, np.where(folds < 0.3, -1.95, 1.16 - 0.12 * u))
        if cut in ('scale', 'petal'):
            line((folds > 0.76) & (flank < 0.31), accent, light + 1.3, 0.56)
        if cut == 'fur':
            line((flank < 0.11) & (t < 4), PEARL, shade + 1, 0.58)
        if cut == 'mail':
            line(abs(seam + 4) < 0.7, accent, light)
    else:
        fold = np.cos(u * 1.51 / (1 + 0.048 * np.maximum(0, t)))
        relief(inner, fold * 1.4 - 0.11 * u)
        if cut == 'leather' or cut == 'wrap':
            belt = u - 0.85 * t + 3.55
            line(top & (abs(belt) < 1.55), HIDE, 1)
            line(top & (abs(belt) < 0.83), accent if cut == 'wrap' else COPPER, light - 0.5)
            if cut == 'leather':
                line(top & (abs(belt) < 0.65) & (t % 4 < 1.05), BRASS, 6)
        elif cut == 'silk':
            line((abs(t - 1.55 - 0.45 * r) < 0.65) & (r < 8), PEARL, light + 1.5, 0.68)
            line((t > length + 2) & (abs(fold - 0.96) < 0.08), PEARL, shade + 1, 0.44)
        else:
            lapel = abs(r - 1.55 - (t * 0.12))
            line((lapel < 0.56) & (t > 1), accent, light + 0.5, 0.71)
            line((r < 0.67) & (t > 2), ONYX, 1, 0.6)
        hem = t - length - 6 + r * 0.27
        line((abs(hem) < 0.62) & (r < 9), rim, light + 0.3, 0.76)
    if not rigid:
        line((abs(t - length) < 1) & (r < 6), HIDE, 2.1)
        line((abs(t - length) < 0.68) & (r < 1.65), rim, light + 0.2)
    # Clasp centered at the collar, smaller on the back.
    collar = abs(t - 3.7) + r
    size = 2.45 if front else 1.8
    line(collar < size + 0.5, ONYX, 1)
    line(collar < size, rim, 5.1 - u - (t - 3.7))
    line(collar < size - 0.86, accent, 4.5 - u - (t - 3.7))
    # The owner's hand-drawn gold set and the starter outfits keep more
    # of their existing relief, including the original gold shoulder panels.
    mix = 0.43 if name == 'golden armor' else 0.69 if name in ('brass armor', "ranger's cloak", "magician's robe", 'magic plate armor') else 0.92
    out = frame.copy()
    out[y, x, :3] = np.rint(src + (rgb - src) * mix)
    return out


def tailor(frames, joints, entry):
    cache, result = {}, {}
    for f in sorted(frames, key=lambda f: (f[1], f[2], f[3], f[0])):
        key = frames[f].tobytes()
        if key not in cache:
            cache[key] = draw(frames[f], joints[f], f[0], entry['name'].lower(), entry['id'])
        result[f] = cache[key]
    return result
