# The worn things of the paper doll

Helmets, armours, legs and boots (451 looks), each drawn by hand as one text file and carried by the engine into all 72
poses. It rests on two facts about CipSoft's own outfits: east is south with x and y swapped and west is north swapped;
the head and the chest are one picture that is moved, not redrawn, in every step (MEASURES.md). So a person draws two small pictures, standing south and north; arms, legs and feet in the steps and in the saddle come
from the moulds, in the item's own colours.

| | |
|---|---|
| `items/` | a text file per item: options, colours, grids |
| `templates/` | grids and options to begin from; an item may name one |
| `boots.txt` | the feet of every pose as stamps, and where the knee caps lie |
| `mould.py` | what lies under a drawing: the parts of the body, places along the limbs, tones, read from the Citizen (128) |
| `item.py` | reads a text file |
| `heads.py`, `bodies.py`, `skirts.py`, `legs.py`, `boots.py`, `stamps.py` | how each kind is carried into the poses |
| `__init__.py` | the outline, the mirror, the front door: `LOOKS`, `frames(look)`, `faults(look)` |
| `rules.py`, `start.py` | the commands `lint` and `start` |
| HOW_TO_DRAW.md | the format, where things are, the laws of drawing |
| MEASURES.md, HELMETS.md | how official armour is drawn, in numbers; the shape of a helmet |

## Commands

All of them belong to `tools/spriter/paperdoll_wardrobe.py` (its head tells them in full) and need `--pb2 <dir>` or the
variable `PAPERDOLL_PB2`, the folder of `appearances_pb2.py`:

    paperdoll_wardrobe.py build /tmp/out worn                     every worn item into /tmp/out/wardrobe.npz (3 minutes of one core)
    paperdoll_wardrobe.py show /tmp/a.png "royal helmet"          a picture to judge it by
    paperdoll_wardrobe.py lint "royal helmet"
    paperdoll_pack_frames.py <things dir> <pb2 dir> /tmp/out/wardrobe.npz --write      into the client's pack

## To change an item

Edit its file in `items/`, `show`, `lint`, then build that look alone (`build /tmp/out 3227`) and put it into the pack.

## To add an item

It needs a look first: `paperdoll_all.py` gives it one in the client's and the server's tables. Add its line to
`../paperdoll_wardrobe_items.txt` (look, item id, slot, name), then

    paperdoll_wardrobe.py start "royal helmet" --template open_helmet

writes `items/royal_helmet.txt`: the template and the colours of the item's own icon. From there on it is drawn, see
HOW_TO_DRAW.md. The pictures of an item depend on nothing but its file, the templates and the engine; the same sources
always give the same pictures, byte for byte.
