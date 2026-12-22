# The worn things of the paper doll

Helmets, armours, legs and boots (451 looks), each drawn by hand as one text file and carried by the engine into all 72
poses. It rests on two facts about CipSoft's own outfits: east is south with x and y swapped and west is north swapped;
the head and the chest are one picture that is moved, not redrawn, in every step (MEASURES.md). So a person draws two small pictures, standing south and north; arms, legs and feet in the steps and in the saddle come
from the moulds, in the item's own colours. Or he paints a whole set as one figure on a model, and the parts of that
picture become the items: see "A painted set".

| | |
|---|---|
| `items/` | a text file per item: options, colours, grids |
| `templates/` | grids and options to begin from; an item may name one |
| `boots.txt` | the feet of every pose as stamps, and where the knee caps lie |
| `mould.py` | what lies under a drawing: the parts of the body, places along the limbs, tones, read from the Citizen (128) |
| `item.py` | reads a text file |
| `heads.py`, `bodies.py`, `skirts.py`, `legs.py`, `boots.py`, `stamps.py` | how each kind is carried into the poses |
| `__init__.py` | the outline, the mirror, the front door: `LOOKS`, `frames(look)`, `faults(look)` |
| `painted/`, `painted.py` | sets painted as one picture: their parts, carried by CipSoft's own animation |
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

## A painted set

The best pictures so far were made this way, with an image generator (Nano Banana). `../paperdoll_painted.py` tells the
commands in full.

1. `paperdoll_painted.py models /tmp/m` writes the two models, 1344 x 768: `plate.png` (the official Nightmare: plates,
   short coats, cloaks) and `robe.png` (the Retro Mage: robes to the ground). Each is one man four times, all in grey:
   standing from the front and from behind, riding from the front and from behind.
2. Paint over it. Pose, size and place must stay, that is what makes him walk; crests, horns and cloaks may stand out. What
   worked: give the generator the model as picture 1 and the enlarged icons of a helmet, an armour, legs and boots as picture
   2, 16:9, and say:

   > This is an image EDIT of image 1. Image 1 is the camera and pose template: the same game character four times. Top left:
   > standing, front view. Top right: standing, back view. Bottom left: riding, front view. Bottom right: riding, back view.
   > Repaint the four gray figures so that all four wear the same helmet, armor, legs and boots from image 2. KEEP EXACTLY FROM
   > IMAGE 1: the camera, the pose, the lean, the position, the size and the outline of each figure, the pixel art look and the
   > flat gray background. Do NOT draw a horse or any mount. Do NOT straighten them. TAKE FROM IMAGE 2: the shapes, colors,
   > trims and ornaments of each item. Crests, horns, spikes and wings may stick out of the outline. Same colors and ornaments
   > in all four figures. Thick black outline, light from the upper left, no text, no shadow, no weapon, no shield.

3. `paperdoll_painted.py read <picture> <set> [--model robe]` makes `painted/<set>.<model>.png` of it: the four figures in the
   doll's pixels and, below them, their parts in flat colours.
4. `paperdoll_painted.py parts /tmp/p.png <set>` shows the borders of the parts. Where a horn went to the shoulder or the hem of
   a robe to the boots, put a mark and read again: `--mark "S head 27-31,28-35"`. The marks stay in `painted/marks.txt`.
5. The text file of an item is then two lines, `name:` and `painted: <set>`. `painted: a/b` takes the south from one set and the
   north from another, when only one of them shows it well.
