# Sprite tools

## pixel.py: the pixel editor (start here for a small sprite)

A 32x32 item drawn by code from a picture (scaled down, recoloured, or a
voxel model) came out wrong more than once: the angle, the blur (the owner,
2026-11-30: "ta fora a perspectiva", "ficou muito ruim"). `pixel.py` is an
editor for the agent instead: a sprite is a text file, a palette of letters
and a grid of them, so every pixel has an address, and each command keeps
the version before it. Work as a pixel artist works, in small steps:

1. start from the official item nearest in shape (`new x.pix --from-item
   <id> --colors 10`): its angle and outline are already right;
2. change a few things at a time (`replace` by role, `set`, `line`,
   `stamp` a symbol, `outline`), then `preview x.pix out.png --ref <id>
   --scene table` and look at it: the sprite large with its coordinates,
   its real size, in a room of the game beside official things, the
   official one in the same room, the version before (changed pixels
   ringed in cyan);
3. `lint` (outline gaps, noise, too many colours, light from the wrong
   side) before calling it done; `undo` freely.

A finished item goes into the game with `tools/custom-assets/build_props.py`,
which reads `art/props/<name>.pix`.


Drawing sprites the way the official ones are drawn, starting from what the
official ones measure instead of from taste. A prototype.

The idea, in three steps:

1. **Learn** (`learn_style.py`): counts, on the 236 official mounts of the
   server's `mounts.xml`, where a mount stands in its 64 x 64 frame, how many
   pixels and colours a frame has, that the whole edge is a black line, that
   the light comes from the top left, how many walking phases there are. The
   result is `tibia-mounts.json`.
2. **Draw** (`voxel_sprite.py`): a thing is built once as a small model of
   voxels (boxes, cylinders, a material per voxel) and drawn for the four
   ways it faces and for each walking phase. The frames agree with each other
   because they are the same object, which is what drawing frame by frame
   never gave. The view is the one the official vehicles are drawn in (Cony
   Cart 1181, Gloothomotive 1459, Rolling Barrel 1257): the ground flat on
   the screen, seen from above, and what is high drawn up and to the left, so
   a thing shows its top, its south side and its east side. A side view (a
   car seen from beside, as the first cars of this server were drawn) is not
   Tibia's angle. The colours come from ramps picked from the official
   sprites' own colours; the renderer adds the black outline, darker lines
   where a part ends in front of another, a lit pixel on the edges toward the
   light and a little grain on wood and leather. It also gives the layer
   drawn over the rider: what stands between him and the viewer. In this view
   the top of a thing is one voxel a pixel, so detail is painted there, voxel
   by voxel (a lid's line, a grille, gauges).
3. **Check** (`check_style.py`): the same counts on the new frames, beside
   the official ones, and what falls out of their range.

`tibia_sprites.py` reads the client's sprites (an outfit's frames, its
mounted pose, its shift) and has `ride()`, which puts a rider on a mount the
way the client draws them: look at that picture before believing a frame.
A rider's sprite is of someone astride, his legs hanging beside the mount:
on a car, going north or south, a foot showed two to five pixels past its
side (measured on the 252 outfits with a mounted pose). So the client seats
the rider of a mount with a front layer: from the top row of that layer
down it draws him only as far as the car's right side and its bottom
(`creature.cpp`), and `ride()` does the same. The layer the renderer gives
(`render()`'s second image) is what covers his legs over the car.

    pip install pillow numpy protobuf grpcio-tools
    python -m grpc_tools.protoc -I ../../src/protobuf --python_out=<pb2 dir> appearances.proto
    python learn_style.py ../../data/things/1525 <pb2 dir> <server>/data/XML/mounts.xml tibia-mounts.json
    python carrinho.py tibia-mounts.json ../custom-assets/art/carrinho
    python check_style.py tibia-mounts.json ../custom-assets/art/carrinho

The server's Fusca mount (outfit 2900) is drawn with it: `fusca.py
<style> ../custom-assets/art/fusca`, then `build_mounts.py
../../data/things/custom - --mounts-only` in `tools/custom-assets` puts it in
the client's pack, and the site's picture of it is the server's
`plugins/brevesot/images/outfits/2900-0-0-0-0-0.png` (`Renderer.outfit(2900)`
of the server's `tools/render_sprites.py` on `data/things/custom`).

Two more things are drawn, as art only: the sports car
(`esportivo.py <style> <outdir> [red|yellow|blue|silver]`, a round body made
from a side profile, a plan and a rounded cross section) and the steam buggy
(`carrinho.py`, boxes and cylinders; it is still in the tool's first view,
`view="pitched"`, a side view: redo it in the vehicles' view before using it).

The frame is small: a rider going north has about 16 pixels of frame below
his seat and one going south about 23, so a vehicle is at most some 35 pixels
long with its seat low and toward the back (the Gloothomotive is 40).

A new mount is a new file like those: its model, where the rider sits in it
(`SEAT`), its ramps. `SEAT_AT` (in `voxel_sprite.py`) is where a rider's seat is in the
frame each way; it was measured on the client's riders and is the same for
every mount, because the client draws the rider at a fixed place and the
mount under him.

## Equipment on the character (a prototype)

What a character wears, shown on him, made of the official outfits' own
pixels instead of new drawings (a designer's Dragon Scale set drawn over the
Citizen was tried and taken back on 2026-11-07: an item needs 144 sprites
that agree with the body in every frame).

1. **Learn** (`learn_outfits.py`, result in `tibia-outfits.json`): the
   outfits share one skeleton and one walk (238 of 252 move with the Citizen
   within a pixel, the rest within 1.3), so a part of one fits another; the
   Citizen's colour masks say where head, torso, legs and feet are in every
   frame.
2. **Make** (`outfit_parts.py`): a piece of equipment is a part of a donor
   outfit (plate armor and plate legs: the Knight's; steel helmet: the Retro
   Knight's closed helm), its grey pixels in the colours of the item's own
   sprite; a weapon is the item's sprite, smaller, where the Warrior carries
   his sword on his back, hidden by the body going east and south.
3. **See** (`boneco.py`): the male Citizen with every combination of plate
   armor, plate legs, steel helmet and giant sword, as whole outfits
   3101-3115 in a COPY of the pack (`pack_outfits.py`; the server refuses a
   looktype its `data/items/appearances.dat` does not have:
   `register_on_server`, on a local server only).

    cp -r ../../data/things/custom /tmp/pack
    python boneco.py ../../data/things/1525 <pb2 dir> /tmp/out /tmp/pack

It was seen in the game on a local server (the pieces going on one by one,
the four ways, walking, on a horse) and on other male outfits and the female
Citizen outside it. Not done: the female sword, a weapon in the hand,
shields, which outfit part stands for which item beyond these four (a table
someone has to write; the colours come by themselves), and the way to show
it on ANY outfit: these are whole outfits, one for each combination, and the
client's paperdolls draw over an outfit but cannot take its own torso away.
That needs the client to put the parts together itself, from the same map of
the body.

## Paper dolls: equipment drawn over a body (a prototype, branch)

The other way to show what is worn: a new outfit, a body with nothing on
(looktype 3200), and one layer for each item, which the client's paper
dolls draw over it in the same frame. A layer is drawn, not cut from a
donor, so every item can have one; the body underneath it is always the same.

1. **Learn the body** (`fit_body.py`, result in `tibia-body.json`): a flat
   puppet of round shapes (`body_puppet.py`: head, torso, hips, arms, legs,
   hands, feet) whose joints are fitted, in all 72 frames, to where the
   official Citizen's parts are (his colour masks say which pixel is which);
   0.80 of the figure's pixels get the right part. A 3D body projected on the
   screen was tried first and fitted worse (0.65): Tibia's figures are drawn,
   not projected.
2. **Draw** (`paperdoll.py`): the base is the Citizen with shirt, trousers and
   shoes turned to skin (short pants left on). An item is shells over the
   puppet's parts plus shapes of its own (pauldrons, knee guards, fins,
   spikes) and patterns measured in pixels (plate bands, lacing, scales, a
   T visor drawn on the face's rows), in a ramp of colours taken from the
   item's own sprite, evenly spaced from its darks to its lights; the light
   is learnt from the Citizen's shirt and tilted to the upper left, and the
   tones are spread over each item by rank, so a mostly light icon still gets
   its darks. Then Tibia's black outline and darker lines between the parts.
3. **Pack**: `python paperdoll.py ../../data/things/1525 <pb2 dir>
   tibia-body.json <out dir> ../../data/things/custom` writes previews
   (`sets.png`, `itens.png`, `andando.gif`), `layers.json` and the outfits:
   the body 3200 and the layers 3201-3213 (leather, plate, demon sets, dragon
   scale mail, giant sword on the back). A layer's pictures are in its first
   addon's place and its own place is empty (`pack_outfits.py`, "addon"):
   `modules/game_paperdolls/equipment.lua` registers it with onlyAddon and
   addon 1, so `Paperdoll::draw` draws it once, mounted too (from the
   outfit's own place it would be drawn twice, and mounted both standing and
   seated). Pictures alike are one sprite: 1015 sprites, 216 KB.

**Every item** (`paperdoll_all.py`): the catalog is every appearance with a
clothes slot that the server's items.xml has (helmets, armours, legs, boots,
shields, weapons: 1209 items, 1103 layers once items with the same sprite
share one). `paperdoll_kit.py` reads each item's colours from its sprite (a
main ramp, an accent, the material) and hands it to the archetypes of its
slot: `paperdoll_head.py` (closed and open helmets, hoods, caps, hats,
crowns, masks; horns, wings, plumes by name), `paperdoll_body.py` (plate,
chain, scale, leather, robes, coats, capes on the back), `paperdoll_legs.py`
(plate legs, trousers, kilts, boots, shoes, slippers) and
`paperdoll_carried.py` (a weapon's own sprite turned along the spine at the
Warrior's hilt, a shield on the upper back: some 24 sprites each, since the
hilt takes 24 places over the 72 frames). The 12 items drawn by hand above
stay as they are (`HAND_MADE`). One run writes the pack (`PackWriter`, sheet
by sheet: 45 000 sprites, 8 MB), the client's table
(`modules/game_paperdolls/equipment_layers.lua`) and the server's
(`scripts/paperdoll/layers.lua`), and contact sheets of every slot:

    python paperdoll_all.py ../../data/things/1525 <pb2 dir> tibia-body.json /tmp/out \
        --items <server>/data/items/items.xml --pack ../../data/things/custom \
        --client-lua ../../modules/game_paperdolls/equipment_layers.lua \
        --server-lua <server>/data-otservbr-global/scripts/paperdoll/layers.lua

Since the second round, a layer shows the item's own pixels (`IconTexture`
in `paperdoll_kit.py`): the sprite is shrunk to its size on the body, split
into colour groups that the body's light moves a tone up or down, and mapped
onto the shapes (a helmet's front on the face and a back without its
ornaments, an armour's core on the chest and its corners on the pauldrons,
each half of a legs item on one leg, one boot of the pair on each foot). What
is carried follows the official outfits: swords along the spine (the
Warrior), axes and clubs head up over the shoulder (the Barbarian), bows
across the back, wands and rods in the hand (the Mage), shields on the
forearm (outfit 268); an item says in which ways it is drawn behind the body
(`on_top`, the client table's `behind`).

`--slots head` draws one slot's sheets only (nothing packed), to work on its
archetypes. Then `register_on_server` (looktypes 3200-4800) for the server's
appearances.

The custom pack's own items are in the catalog too (`with_custom` in
`paperdoll_kit.py`, the pack given by `--custom`, else `--pack`): the old
equipment the Ancient monsters drop (60060-60072, 60130-60142, the 7.4
pictures of `tools/custom-assets/build_creatures74.py`), which the official
appearances do not have (the owner, 2026-12-06: "os itens OLD, que vêm dos
ANCIENTS ... estão faltando esses paperdolls"). A worn one takes the mould
chosen for today's item it copies (`LOOKS_LIKE` in `paperdoll_x5_final.py`),
painted in its own icon's colours. The items the server's items.xml lists
as ranges (`fromid`, `toid`: the Mayhem and Carving weapons, the "old tibia
item"s, epic wisdom...) are read too; a range of more than four ids under one
name (`GENERIC_RANGE`) is named by each item's own appearance.

**Look numbers are kept.** A layer's look used to be its place in the
catalog, so an item added in the middle moved every later look, and a client
and a server a version apart drew the wrong item (a wand shown as a
crossbow). `paperdoll_looks.json` (here) holds every look given, by slot and
icon sprite with its items; a run keeps each layer's look, gives a new layer
the next one after the highest ever given, and a layer gone leaves a hole (its
row stays, `retired`). Without the file the first run reads the looks off
`--server-lua`; `--renumber` numbers everything anew as before. Layers are
drawn and packed in look order, so the kept ones get the same sprites.

The server (`data-otservbr-global/scripts/paperdoll/equipment.lua` in
brevesotserv, opcode 153) tells everyone near a player in the body which
layers he wears, and the client asks about the players it starts to see. Not
done: a female body, a weapon in the hand (wands and rods would read better
there), the layers clipped in a car like the rider (they show outside it).

**From an example picture** (`paperdoll_example.py`): a set drawn by an
image model (or an artist) on the bare body in its four standing frames
(south, east, north, west on #FF00FF, as the reference pack shows the body)
becomes the set's layers. Each figure is registered to the body's frame of its
way (scale and offset under which the hair and face match and the figure's
silhouette covers the body's: a model seldom keeps the size), sampled one
cell a game pixel (the cell's mode, no blend), cut to what differs from the
body (not the hair, face or skin; pale feet are the boots), put in a palette
of its own metal with Tibia's outline, and split by the Citizen's colour mask
(torso and arms, legs, feet). The other 68 frames come from
`paperdoll_x5_flow`'s motion, the tears closed with the item's current layer
in that pose, the mounted walk carried from the mounted rest. `--write` keeps
the frames in `paperdoll_drawn.npz` (`paperdoll_all.py` draws those items
from it) and replaces only those looks in the pack
(`pack_outfits.replace_outfits`: new sheets, nothing else touched):

    python paperdoll_example.py ../../data/things/1525 <pb2 dir> example.png /tmp/out \
        --area 21,0,993,205 --items "golden armor=body,golden legs=legs,golden boots=feet" --write

The golden armor, legs and boots (2026-12-12) came this way; the model's
picture is a little larger than the body and its pixels are not on the game's
grid, so the result is grainier than a drawing made on the grid.

## In the hand (x6)

The owner's test of 2026-12-02 ("com os bonecos andando com a arminha ...
tinha que ser coerente com a perspectiva"): weapons, shields, bows, crossbows
and quivers HELD, not on the back. `paperdoll_all.py --inhand` draws the
weapon and shield slots with `paperdoll_x6_inhand.make_x6` (and takes the
quivers into the catalog); without it everything is as before.

- `paperdoll_x6_card.py`, the law: a held thing is ONE pose in the body's
  space (right, forward, up), projected each way (`project`: the ground flat,
  east +x, south +y, height up and left), so the four ways agree. `draw_card`
  maps the item's own icon by one affine map (4x4 samples, the colour most
  seen, the icon's dark edge left out, a black outline after), `fitted` keeps
  it inside the 64x64 frame (a card it has to move far is a wrong pose),
  `Held.joint` follows the hand through the walk, damped.
- `paperdoll_x6_weapon.py`: one hand. The handle is read off the icon at any
  angle (`handle_line`); the weapon points ahead, out and up (`AXIS`): left and
  25 degrees down going south (the owner's references), along the hip going
  east, upright past the body going north, hidden by the body going west as
  the official Champion's (a stray piece past the body is not drawn:
  `peeking`). An axe's edge is turned ahead and down (`EDGE`; "ta invertido").
- `paperdoll_x6_shield.py`: a flat plate in the body's space on the left
  forearm: its height the body's up, so it lies along the figure's diagonal
  (the owner: an upright card stood "em 90 graus" to the view while the figure
  is diagonal; "rente ao boneco"), its face straight out of the arm (`TURN`
  90, the one he chose of 45, 75 and 90). Face going south and west, the back
  (own rim, dark inside) past the body going north and east.
- `paperdoll_x6_ranged.py`: a crossbow in the right hand, level, seen from
  above (two axes: the stock and the limbs), as the Arbalester 1449. A BOW is
  the official Armoured Archer's own bow (outfit 1618, addon 2) in each of the
  72 frames, repainted in the item's colours (`paperdoll_x6_mould.py`): thin
  and long, where the archer holds it, the figure's fist drawn over the grip
  going east and north (the owner, of the bow as an icon card: "ainda não tá
  na mão correta ... de acordo com esse outfit"). Every bow has that shape;
  its colours tell it apart.
- `paperdoll_x6_quiver.py`: the same archer's quiver from that addon, its
  leather in the item's colours, its feathers kept.
- `paperdoll_x6_fist.py`: the Monk's weapons (weaponType "fist", in the
  catalog with `--inhand`; the owner, 2026-12-06). The official Monk (1824,
  1825) fights bare-handed, both fists and forearms wrapped, so claws, katars,
  sais, kamas and gloves are a piece ON EACH FIST (the left one mirrored), one
  pose down the hanging forearm and a little ahead; the hidden hand is left
  out going east and west and cut by the body going north. Staves (jo, bo,
  crescent moon spade) are `staff`s of `paperdoll_x6_weapon`; a nunchaku hangs
  from the right fist by one stick, the other beside the body. Each piece's
  grip and tip in its icon is in `FIST_PIECES` / `HANGING` (read off the icons
  at 8x); a fist weapon not listed there gets no layer. The same file holds
  a book (`held_kind` "book" in `paperdoll_kit.py`: spellbooks, tomes,
  folios, grimoires) closed in the left fist, and a thing thrown ("thrown":
  stars, stones, snowballs, the throwing cake) small in the right fist; a
  throwing knife is a dagger and a throwing axe an axe of
  `paperdoll_x6_weapon`. With `--inhand` the name filter then leaves out only
  lights, so the morning star, the northern star and the triple bolt
  crossbow are weapons again. Ammunition gets no layer: the server's
  `equipment.lua` never reads the ammo slot, and a quiver already shows
  arrows.

Known limits: going east a weapon is short (one pose: its length there is its
drop going south, 0.41 of it); `SHORTEST` lets the view shorten it to 0.55 at
most there (the owner: "aumenta apenas um pouco"), a third longer, the other
ways untouched; the bare body's arm hangs, so the fist does not wrap the
handle and a bow's grip is some pixels from the drawn hand.

## Stacked slices on the paper doll (an experiment, 2026-12-20)

The owner asked to try sprite stacking on worn equipment, on three sets.
`paperdoll_stack.py` is the pipeline: each rigid piece (helmet, cuirass,
pauldron, arm plates, tasset, cuisse, greave, boot; a hat's cone, a robe's
skirt) is sculpted ONCE as a volume of slices with the `VoxelVolume` of the
sprite-stacking skill (github.com/danielwh2/ply2d, MIT; not copied here, its
folder is given with `--skill`), rides the puppet's fitted joints
(`tibia-body.json`, knees, ankles and toes smoothed over the walk) and is
drawn for the 72 frames into one depth buffer, split by item layer and
outlined once per layer. A set is a module with `build(kit)` returning a
`StackSet` of `Part`s: `paperdoll_stack_golden.py`, `paperdoll_stack_demon.py`,
`paperdoll_stack_mage.py`.

    python paperdoll_stack.py --skill <ply2d>/skills/sprite-stacking \
        --set paperdoll_stack_mage --out /tmp/out

writes `frames.npz` (look -> 72 frames), `compare.png` and `zoom.png` (today's
pack above, stacked below), `single.png` (each item alone on the body),
`real.png` (1x, 2x, 4x beside an official outfit), the walking gifs, the
skill's `rig_check.png` and `metrics.txt` (`paperdoll_check`'s metrics before
and after). Nothing is packed: no layer in `data/things/custom` comes from it.

What it showed. The pieces come out clean and steady: noise falls to a third
or a half, an armour from 200-400 colours to under 20, no specks or pinholes,
the outline closed, a helmet with no flicker at all. But a piece is 10 to 15
pixels, and at that size a volume reads as a lump: the one-pixel dark lines
and small bright clusters that make an official outfit read have to be
painted on the voxels by hand, and only a change of HUE survives the shading
(a tan cord on a blue robe, a gold band on a red helmet), not a tone. By
piece: the blue robe beats today's layer (one lofted skirt in two halves that
sway with the thighs, a trim and a cord in all four ways); helmets are tidy
and faithful to the icon but plainer than today's; plate armour and legs are
about even; boots are worse (the fitted ankles wander some 4 px and the
frame's corner cuts the feet). Not done: a variant of a part per way and
bones of a set's own in the pipeline (the mage set patches them in), a pass
that adds inner lines and highlights after the render.

## The wardrobe, drawn by hand

What the client shows is not made by the generators above: every worn and held item has a small drawing of its own, and
`paperdoll_wardrobe.py` makes the 72 poses of all 1263 looks from them, always the same, byte for byte. The generators
still give an item its look and write the tables of the client and the server.

- `paperdoll_atelier/`: helmets, armours, legs and boots, a text file per
  item (its README.md; how official armour is drawn, in numbers, is in its
  MEASURES.md).
- `paperdoll_forge/`: weapons, bows, wands, shields, books, fist weapons,
  thrown things and quivers (its README.md).
- `paperdoll_wardrobe_items.txt`: look, item id, slot and name of each, taken
  from the server's table.
- `paperdoll_wardrobe_kit.py`: poses, the body, official outfits, icons;
  `paperdoll_wardrobe_show.py`: pictures to judge by.
- `paperdoll_shades.py` measures every layer for the rarity materials
  (`equipment_shades.lua`): run it with `--write` whenever pictures change; an
  open helmet goes in its SKIN list.
- `paperdoll_pack_frames.py` puts the result into the pack,
  `paperdoll_behind.py` says in the client's table which held things lie
  behind the body.

      python3 paperdoll_wardrobe.py --pb2 <pb2 dir> build /tmp/out
      python3 paperdoll_wardrobe.py --pb2 <pb2 dir> show /tmp/a.png "royal axe" "plate armor"
      python3 paperdoll_pack_frames.py ../../data/things/custom <pb2 dir> /tmp/out/wardrobe.npz --write

## Limits

What it does not do: animals and anything organic (fur, muscles, cloth in
the wind) are not boxes and cylinders, and the result still looks cleaner
and more regular than a hand painted official sprite. The buggy and the
sports car are art in `tools/custom-assets/art/`, not mounts of the game:
`build_mounts.py` reads their drawn walking phases, but they are not in its
`MOUNTS` list.
