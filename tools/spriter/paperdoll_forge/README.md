# The held things of the paper doll

What a character has in his hands or on his back (812 looks), each drawn by hand for the doll instead of reduced from its
icon. Every class is a folder with the same front door, `LOOKS` and `frames(look)`, so `paperdoll_wardrobe.py` treats
them alike:

| folder | what | where the drawings are |
|---|---|---|
| `weapons/` | 450 swords, axes, clubs, daggers, spears | `drawings/`, a text per look; `weapons.txt` says what kind each is and how many hands hold it |
| `bows/` | 43 bows, 38 crossbows | `bow_art.py` (one limb, laid out straight), `crossbow.py` (the right half, aimed south); by the item's name |
| `wands/` | 112 wands, rods, staves | `rods_art.py` (single ones), `wands.txt` (families: one drawing, a palette per look) |
| `shields/` | 93 shields | `drawings/`, a text per look |
| `books/` | 33 books and other things in the left hand | `book_art.py`, painted with the brushes of `covers.py` |
| `fists_thrown_quivers/` | 25 fist weapons, 10 thrown things, 8 quivers | `fists.py`, `thrown.py`, `quivers.py` |

They share one law, `hands.py`: where the hands are, how a fist closes on a grip, what shadow a thing throws on the body. A thing is one picture for each way (south is east with x and y swapped, west is north
swapped), and the steps and the mount's sway only move it by whole pixels with the hand it lies in. Nothing is turned by a free
angle, nothing is redrawn, so nothing flickers. What would pass the border of the frame is moved in, for the whole walk at once.

The fist is part of the held thing's picture, in the tones of the body's own skin. It joins the arm without a line, the grip
darkens beside the fingers, and black is only where the hand ends in the air. Going south on foot it stands one pixel to the
left and two below the bare hand (`GRIP`), free of the chin.

A shield shows its whole face going south and west, with a dark line round it on the body. Going north and east the body is
drawn over it; there its inside is seen, with the handle in the fist.

Going west a weapon or a wand lies behind the man, and pieces of it could come out alone over a helmet. `loose.py` takes such
crumbs away; it asks every head of the wardrobe, whose outlines it has in `hidden_west.xz`. After helmets have changed, the
command `hidden` measures them anew; then `build` the weapons and wands again.

Which ways a thing lies behind the body is not decided here but in the client's table
(`../paperdoll_behind.txt`); the pictures are drawn for that order.

## Commands

All of them belong to `tools/spriter/paperdoll_wardrobe.py` (its head tells them in full) and need `--pb2 <dir>` or the
variable `PAPERDOLL_PB2`, the folder of `appearances_pb2.py`:

    paperdoll_wardrobe.py build /tmp/out weapons shields          one or more classes into /tmp/out/wardrobe.npz
    paperdoll_wardrobe.py show /tmp/a.png "royal axe" 3642        a picture to judge them by
    paperdoll_wardrobe.py lint shields                            weapons that the frame cuts, shields that break a rule
    paperdoll_wardrobe.py lay 3642                                a shield drawn upright as the leaning grid it becomes
    paperdoll_wardrobe.py hidden                                  what heads hide of a weapon going west, measured anew
    paperdoll_pack_frames.py <things dir> <pb2 dir> /tmp/out/wardrobe.npz --write      into the client's pack

## To change or add an item

To change one, edit its drawing, `show` it, `build` that look alone and put it into the pack.

A new one needs a look first: `paperdoll_all.py` gives it one in the client's and the server's tables. Add its line to
`../paperdoll_wardrobe_items.txt` (look, item id, slot, name), its ways to `../paperdoll_behind.txt`, and a drawing:

- a weapon: `weapons/drawings/<look>_<name>.txt` (weapons/HOW_TO_DRAW.md) and a line in `weapons/weapons.txt`. An item of a family
  takes another look's grid with `like:` and gives only the colours that differ;
- a shield: `shields/drawings/<look>_<name>.txt` (shields/HOW_TO_DRAW.md);
- the others: an entry in the file named above; the head of the module that reads it (`bow.py`, `crossbow.py`, `rods.py`,
  `families.py`, `covers.py`, `drawn.py`) tells the format.

How official things are drawn, in numbers: `../paperdoll_atelier/MEASURES.md`.

## Painted over

A weapon, a shield, a book, a quiver or a helmet can also be painted by somebody, or by an image generator, over a sheet of the
doll standing in its four ways. `../paperdoll_painted_held.py` reads such a picture into `../paperdoll_overpainted/<look>.png`;
from then on `paperdoll_wardrobe.py` builds that look from the painted pictures, moved the way the engine here moves its own,
with the engine's fingers and shadows. Its drawing here stays: it says where the thing is, and how it goes.

    paperdoll_painted_held.py read <painted picture> <sheet.png> <places.json>        every thing of the sheet
    paperdoll_painted_held.py show <out.png> <look or name> ... --before              beside what the engine draws
    paperdoll_wardrobe.py build /tmp/out <look or name> ...                           then into the pack as above

To go back to the drawing, delete the look's file. `../paperdoll_overpainted/dyed.txt` lends painted pictures to an item whose
icon is the same drawing in other colours. After helmets have changed, run `hidden` and build weapons and wands again.
