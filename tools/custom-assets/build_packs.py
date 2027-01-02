"""The pictures of the vocation packs in the Store: everything the pack gives
in one pile (the owner, 2027-01-02: "um pacote, uma coisa com um monte de coisas
junto"), out of the game's own sprites.

  python3 build_packs.py <pb2 dir>      (from tools/custom-assets; pb2 dir as in build_boxes.py)

Writes modules/game_store/images/packs/<name>.png (64 px, one pixel a pixel, for
the lists) and <name>_large.png (the same three times as large, for the page of
the offer, which draws it at 92). `pictureOfPack` in game_store.lua picks them.
"""
import os
import sys

from PIL import Image, ImageFilter

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
OUT = os.path.join(ROOT, 'modules', 'game_store', 'images', 'packs')
sys.path.insert(0, os.path.join(ROOT, 'tools', 'spriter'))

# the weapon and, for the mount of one's choice, one that is easy to know
WAR_HORSE, JAGUAR, MUTT = 426, 2904, 2905
PACKS = {
    'knight_sword': (35285, WAR_HORSE), 'knight_axe': (35286, WAR_HORSE), 'knight_club': (35287, WAR_HORSE),
    'paladin': (35288, MUTT), 'sorcerer': (35290, JAGUAR), 'druid': (35289, JAGUAR), 'monk': (50295, MUTT),
}
BACKPACK, XP_HEART, ASCENSION, RARUS, KEY = 2854, 9173, 19132, 28488, 60240


def main():
    from tibia_sprites import TibiaSprites

    things = [TibiaSprites(os.path.join(ROOT, 'data', 'things', name), sys.argv[1]) for name in ('custom', '1525')]

    def item(number):
        source = next(t for t in things if number in t.objects)
        return source.sprite(source.objects[number].frame_group[0].sprite_info.sprite_id[0])

    def mount(looktype):
        return next(t for t in things if looktype in t.outfits).outfit_frame(looktype, 1)

    os.makedirs(OUT, exist_ok=True)
    for name, (weapon, beast) in PACKS.items():
        pile = Image.new('RGBA', (64, 64))
        for picture, middle, bottom in ((mount(beast), 38, 38), (item(weapon), 15, 33), (item(XP_HEART), 52, 46),
                                        (item(BACKPACK), 32, 50), (item(ASCENSION), 14, 62), (item(RARUS), 48, 63), (item(KEY), 31, 64)):
            picture = picture.convert('RGBA')
            picture = picture.crop(picture.getbbox())
            x, y = max(0, int(middle - picture.width / 2)), max(0, bottom - picture.height)
            shade = Image.new('RGBA', pile.size)
            shade.paste((0, 0, 0, 150), (x + 2, y + 2), picture.getchannel('A'))
            pile.alpha_composite(shade.filter(ImageFilter.GaussianBlur(1.2)))
            pile.alpha_composite(picture, (x, y))
        pile.save(os.path.join(OUT, name + '.png'), optimize=True)
        pile.resize((192, 192), Image.NEAREST).save(os.path.join(OUT, name + '_large.png'), optimize=True)


main()
