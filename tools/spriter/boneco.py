# The prototype of equipment shown on the character: the male Citizen with a
# plate armor, plate legs, a steel helmet and a giant sword, every
# combination of the four, each a whole outfit made by outfit_parts.py out of
# the official outfits' own pixels (the Knight's torso and legs, the Retro
# Knight's closed helm, in the colours of the items' sprites; the giant
# sword's own sprite where the Warrior carries his sword).
#   python boneco.py <things dir> <pb2 dir> <out dir> [<pack dir>]
# writes <out dir>/passos.png (the pieces going on, the four ways),
# andando.gif (the full set walking) and, with a pack dir (a copy of
# data/things/custom, never the live one: this is a prototype), the outfits
# FIRST_LOOK + bits, bits = 1 armor + 2 legs + 4 helmet + 8 sword.
import os
import sys

from PIL import Image

from outfit_parts import FRAMES, Anatomy, OnTheBack, Piece, colourize, wear
from tibia_sprites import TibiaSprites, ride

WEARER = 128  # the male Citizen
FIRST_LOOK = 3100
PIECES = [  # bit, name, part, piece
    (1, "plate armor", "body", Piece(131, 3357)),
    (2, "plate legs", "legs", Piece(131, 3557)),
    (4, "steel helmet", "head", Piece(970, 3351)),
]
SWORD = (8, "giant sword", 3281, 24)  # the item, and how long on the back (the Warrior's is 20)
COLOURS = (78, 69, 58, 76)  # the previews' hair, shirt, trousers and shoes


def doll(sprites, anatomy, sword, bits):
    pieces = {part: piece for bit, _name, part, piece in PIECES if bits & bit}
    frames = {}
    for frame in FRAMES:
        base, mask = wear(sprites, anatomy, WEARER, pieces, frame)
        if bits & SWORD[0]:
            base, mask = sword.put(base, mask, frame)
        frames[frame] = (base, mask)
    return frames


def main():
    sprites = TibiaSprites(sys.argv[1], sys.argv[2])
    out = sys.argv[3]
    os.makedirs(out, exist_ok=True)
    anatomy = Anatomy(sprites, WEARER)
    sword = OnTheBack(sprites, SWORD[2], SWORD[3])
    dolls = {bits: doll(sprites, anatomy, sword, bits) for bits in range(16)}

    zoom, crop = 6, 44
    steps = [0, 1, 3, 7, 15]
    sheet = Image.new("RGBA", (len(steps) * crop * zoom, 4 * crop * zoom), (88, 120, 60, 255))
    for row, way in enumerate((2, 1, 0, 3)):
        for column, bits in enumerate(steps):
            base, mask = dolls[bits][(way, False, 0, False)]
            picture = colourize(base, mask, COLOURS).crop((64 - crop, 64 - crop, 64, 64))
            sheet.alpha_composite(picture.resize((crop * zoom, crop * zoom), Image.NEAREST), (column * crop * zoom, row * crop * zoom))
    sheet.convert("RGB").save(os.path.join(out, "passos.png"))

    horse = sprites.outfit_frames(392)  # the War Horse, to see the mounted pose on something
    shots = []
    for phase in range(8):
        shot = Image.new("RGBA", (4 * 80, 2 * 80), (88, 120, 60, 255))
        for column, way in enumerate((2, 1, 0, 3)):
            base, mask = dolls[15][(way, True, phase, False)]
            shot.alpha_composite(colourize(base, mask, COLOURS), (column * 80 + 8, 8))
            base, mask = dolls[15][(way, True, phase, True)]
            shot.alpha_composite(ride(horse["directions"][way][phase], colourize(base, mask, COLOURS)), (column * 80, 80))
        shots.append(shot.resize((shot.width * 4, shot.height * 4), Image.NEAREST).convert("RGB"))
    shots[0].save(os.path.join(out, "andando.gif"), save_all=True, append_images=shots[1:], duration=300, loop=0)
    shots[2].save(os.path.join(out, "andando.png"))

    if len(sys.argv) > 4:
        from pack_outfits import add_outfits
        names = [name for _bit, name, _part, _piece in PIECES] + [SWORD[1]]
        outfits = [{"id": FIRST_LOOK + bits, "name": "Citizen with " + ", ".join(n for i, n in enumerate(names) if bits & (1 << i)),
                    "frames": dolls[bits]} for bits in range(1, 16)]
        print(add_outfits(sys.argv[4], sys.argv[2], outfits), "sprites in", sys.argv[4])
    print("ok:", out)


if __name__ == "__main__":
    main()
