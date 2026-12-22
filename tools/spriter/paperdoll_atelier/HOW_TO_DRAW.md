# How to draw a worn item (helmet, armour, legs, boots)

One text file per item, `items/<name with _>.txt`. You draw SOUTH and NORTH, standing. The engine makes all 72 poses (east
is south mirrored on the diagonal, west is north mirrored; in the steps and in the saddle your picture is moved as
CipSoft's are, the limbs come from moulds in your tones). MEASURES.md has the measurements behind this page.

## The loop

1. `start "royal helmet" --template open_helmet` writes the file: a template and the colours of the icon.
2. Ask: what makes this item itself at 1x? Main colour, second colour, ONE shape (horns, plume, crest, collar), ONE place
   of trim. Draw that; drop the rest.
3. Edit the file: palette first, then a few rows (`south+:`, an overlay) or a whole own grid.
4. `show`, name the worst thing, fix it, twice at least. `show ... --together` puts several items on one figure, `--steps`
   shows every pose.
5. `lint` tells what breaks a law that can be measured. A remark is a reason to look again, not always a fault.

## The file

```
name: bronze helmet          ; exactly as in paperdoll_wardrobe_items.txt
look: 3460                   ; needed only when several items share the name
template: horned_helmet      ; optional: takes its grids and options; anything written below replaces them
face: open                   ; an option
palette:                     ; dark -> light, 5 or 6 tones per material. A = 123456  B = abcdef  C = ghijkl  D = mnopqr  E = stuvwx
A 1e1008 4a2a14 7a4a20 a87034 cc9850 f0d490
B 1c1a16 46423a 7c7668 aaa494 d0cabc f4f0e6
* 40c8f0                     ; single colours: * + @ $ % &   ('#' is black, '.' is nothing)
south: 33                    ; a full grid; 33 = x of the first character; each line = y, one space, pixels
32 ..4543
33 .4664432
...
north+: 27                   ; '+' = drawn over the template's (or the earlier) grid; '_' rubs a pixel out
29 .f..................e
```

The black outline, holes, hair under the helmet and skin at the joins are automatic: never draw the outer outline. Inside,
`#` or tone 1 separates parts. x is at most 62. `east:` and `west:` are extra grids for one-sided pieces of the head, drawn
in east's and west's own coordinates.

## Options (value = a material's letter, `B-1` = one tone darker, `A+1` lighter; `-` or left out = off)

- helmet: `face: open|closed`; `hair: hide` (default), `show` (a crown, a mask), `under` (a brim: hair only below it).
- armour: `sleeve: full|short|bare`, `arms: A`, `cuff: B`, `gloves: C`, `base: A` (the cloth where nothing is drawn),
  `skirt: none|knee|long` (or south/north: `none/long` for a cape). Forearms and hands are the mould's; a drawing on them
  exists only while standing. A bare forearm from behind is painted by the engine, the same in every step. Riding south the
  far arm is one sleeve in three tones: no mark at x 31-36, y 44-50 is seen there. With a skirt, draw it in the grid down to
  its last row (y 56 knee, y 60 long).
- legs, drawn whole in `south:` and `north:`: every place of the limb keeps its material in all poses. An accent (a material
  on less than a fifth of the leg) never grows: each of its pixels is used once. `hang: C` (or a single colour, `hang: B*`)
  = what is drawn with that material hangs from the belt and is not cut in two by the legs: a tabard, a sash, a loincloth
  with its ragged end; `thigh: -` leaves bare legs under it.
- legs without a grid: `thigh: A`, `shin: B`, `knee: B` (an angular cap of the thigh's colour, a flat plate in another
  one), `belt: B`, `cuff: B`, `length: ankle|calf|knee`, `kilt: A` (with `length: ankle` a long skirt).
- boots, drawn whole in `south:` and `north:`: the engine takes the picture apart into the left and the right boot and carries
  each of them, whole, into every step and the saddle, so a face, a buckle or a flame stays. A boot is 6 or 7 rows (lit top
  y 57, tall ones y 56, spikes and collars y 53 at most): the leg must be seen above it. Of a higher drawing, shafts above
  y 57 lose 2 rows, above y 55 three; the rows that say least go, cuff and toe stay (`shorten: keep` leaves the drawing as it
  is, `shorten: 1` says how many rows). The boot's ink never lies on the leg above its cuff: leather touches cloth. In N steps 0, 1, 7 and riding north the
  right boot is squeezed to an upright strip with a dark sole: keep its sign in the rows, not in one column. `#` counts only
  where it touches a boot's pixel. A pixel belongs to the boot it touches; keep one empty or black column between them.
- boots without a grid take the shapes of `boots.txt`: `height: sandal|shoe|low|ankle|mid`, `foot: A`, `shaft: B`,
  `cuff: B`, `toe: C`, `strap: B` (sandals), `plates: A` (engraved joints of iron boots).
- what stands out from boots, drawn or not: `wings: B` feather or fin at the outer ankle; `tip: point|up`; `claws: B` (teeth
  too); `gem: C`; `eyes: *`, `ears: A` for animal slippers.
- any body or legs: `weave: A/B` (a chessboard of two materials, `A/B-1` the second one darker), `weave: A` (chain mail: a
  quiet chessboard on that material) or `scales: A` (a light pixel over a dark gap). Draw flat patches, the option adds the
  texture.

How a skirt moves: a long robe (last row below y 57) takes the outline of CipSoft's robe 138 in every step: the hem lifts
where a foot is raised, its last three rows go with it, the folds run on, and 10 px of boot or more look out. A knee skirt is
carried whole. Draw the bell well once. Mounted, a long robe is one rounded lap over the knee; the lower part of the standing
drawing (below y 52) lies on it in its own tones: panel, garland and border are seen there. A panel of 2 to 6 px of another
material in every row of y 52-56 also lies on the leg when riding. The lap ends in the commonest sign of the standing hem;
when several are equal, the one furthest to the right.

## Where things are, south (north the same head; the body slightly lower right)

- A helmet is a BALL, about as wide as high (HELMETS.md). First and last x per row, outline INCLUDED; the grid holds the
  inside, one pixel less all round:
  S 15 rows: 31:34-40 32:33-41 33:32-42 34..39:32-43 40:33-43 41:33-43 42:34-43 43:35-42 44:36-42 45:37-41
  N 13 rows: 31:35-41 32:33-43 33:32-43 34..38:32-44 39:32-43 40:33-43 41:34-42 42:35-41 43:36-39 (nothing is filled below
  y 42 of the grid, what is left of the body's hair turns to outline)
  Broad at once, left side straight, the taper is at the lower right. Horns, combs, plumes and crowns stand ON the ball, they
  do not stretch it. Brow y 37-38, eyes (36, 41) and (40, 41): an open helmet leaves x 36-41, y 40-43 free. Neck and cheek
  beyond the cheek plate (x 42-44) are inked by the engine; never draw `#` for them.
  Closed: slit on y 39, nasal at x 38. The head piece ends at y 44-45. Horns, plumes, combs 5-8 px beyond, 2 px at the root, 1
  at the tip; horns grow from the temples, one on each side, never one bar across the crown.
  Height goes up AND left, also for the right horn: one pixel left for every two rows up, so its tip stands over its root (x
  43-46) and the left horn lies longer and flatter. A mirrored pair is a frontal picture on a leaning head.
  North: the collar sags in the middle (y 41-42), its right end one row higher, corners cut.
- Hat brim: an ellipse from the lower left (28, 38) to the upper right (46, 33), never a level bar; the right third 2 rows up,
  the left third 1 row down. From behind it lies 1 row lower in the middle and leaves at most 2 rows of hair.
- One-sided pieces (one horn, a bell, a tassel): north shows them on the OTHER side, and east and west need grids of their own.
- Big pauldron (metal) x 44-51, y 36-42, beside the head: ONE framed plate in three planes, first row 4 px, corners cut, one
  lame that falls to the right, then the arm shows. Never a stack of level bands (a beehive). A spike on it leans to the upper
  LEFT, one pixel per row. Copy it from `plate_armor.txt`. Cloth: a tube, not a ball: a light streak along the arm from (46, 38)
  to (53, 43), dark lower edge, no line across the arm.
- Far shoulder: x 31-34, y 39-43, solid, one tone darker, nothing more. Bigger, it reads as the handle of a mug.
- Chest y 44-48, light at its upper left, a seam in tone 1-2 on y 48, a waist plate y 49-50, then the belt. A belt, a seam or a
  hem is a RING seen from above, never a ruler: y 51 at x 43-47, y 50 at x 48-50, y 49 at x 51-52, y 47-48 at x 53, dark cloth
  under its right end; seams bend the same way. The armour ends there and sits on any legs. It runs from x 40-50 at y 44 to x
  43-54 at y 51, one pixel right per row.
- North: the same pauldron 2 rows lower (y 38-46), far shoulder x 32-36, y 41-44, back x 36-51 from y 44, seam y 49, belt y 51,
  both climbing at the right like the front.
- Long hem: y 60 only at x 51-57, y 59 at x 58-59, y 58 at x 60, y 55-57 at x 61: the corner is round and the right boot stands
  in it. Knee hem the same, 4 rows higher. Borders follow the curve. Two or three folds that fan out, never even stripes. Leave
  gaps only in the last two rows. A back is ONE plate with a dark spine (tone 2) that walks one pixel right per row, light at
  its left, tones 3-2 at the right. No other seam between shoulder and belt.

## The laws

1. Read at 2x first: head, pauldron, dark waist, boots. A few calm patches of 4 pixels or more beat detail. At most 3
   materials. A plain item is a template, a palette and 3 to 10 own marks. Two items must never differ only by hue if their
   icons differ in shape.
2. HARD PLANES, no eggs. A dome or a pauldron has a lit facet at the upper left (tones 5-4), a middle plane (3) and a dark one
   at the lower right (2-1), with straight borders, and a 1 px ridge or an engraved line that follows the lean. The lightest
   tone is a cluster of 3 to 5 pixels, never 3 x 3, never in the middle of rings.
3. Plates: a light row on top, then a seam in tone 1 of ITS OWN colour, across the leaning body. `#` (black) only where parts
   meet: head over body, arm over chest. One back plate, one belt: never stripes.
4. The head's axis leans: a ridge, a plume or a cross goes from the crown (x 35) down-right to the chin (x 39); brow and eye
   slit stay horizontal in south.
5. Officials are dark: mean light 45-90, saturation .24-.56 (vivid icons up to .75). Use the icon's hue, not its brightness.
   Whites: a grey body, white only on the light side.
6. Officials are dense: on a big calm plate put one or two small hard marks (an engraved line of 3-5 px, a cluster of 2-3
   lights), never dither, never single pixels. Trim is 1 px. Gems and buckles 2-3 px in one block, 3 or 4 per item.
7. Cloth: folds follow the lean, uneven widths, right side darker, hem 1 px. Fur: tufts at the edge only.
8. Hands bare without gloves, face free in open helmets, hair free under crowns and masks.
9. The same hand for a set: ramps and the shape of the pauldron go from its helmet to its boots.

## Common mistakes

Single light pixels everywhere (dust); two neighbours more than 2 tones apart inside one form; an egg, a bullet or a bucket
instead of a ball; a dome wider than 12; an upright symmetric helmet; mirrored horns; level belts, hems and brims; front
details (buckle, lapel, badge) copied on the back; a comb of equal spikes on a shoulder; a face slit that reads as a cross or a
skull (steel helmet: eye slits that meet a dark open mouth under a short nasal, never a light nasal over a dark mouth line);
stripes instead of plates in north; both shoulders the same size; gold without brown seams; a full icon squeezed into 10 px;
forgetting north; colours so dark that the item is no longer its icon.

## A full example

```
name: iron helmet
template: open_helmet
palette:
A 14141a 34343c 54545c 78787f 9c9ca4 d0d0d6
B 1e0406 4a0c12 7c1a20 aa2c2e cc5650 ecaaa2
* 48b0e0
south+: 32
31 ...5ed
32 ..56dc32
33 .456dc322
34 .5554dc332
35 .4544dc3321
36 .44434dc3221
37 .34443dc3221
38 .deeedd*dccb
39 .3321111*222
north+: 32
31 ...5ed
32 ..56dc32
33 .456dc322
34 .5554dc332
35 .5554dc3321
36 .45554dc3221
37 .44445dc3221
38 .44444dc3221
39 .34444dc3221
40 .33444dc3221
41 .deeeeddcccb
42 .11111111111
```

A dome in three planes, its own steel, the icon's red ridge leaning with the head, its red brow band with a dark row under it
and the blue gem in the middle; the same ridge and band behind.

## The bar

`reference.png`: an item must stand beside these six sets without looking weaker, and beside the CipSoft row without looking
foreign. Files to copy from: `plate_armor.txt` (plates and seams), `knight_armor.txt` (mail, trim), `golden_armor.txt` (lames),
`demon_helmet.txt` (horns from the temples, gold face), `dragon_scale_mail.txt` (winged rimmed pauldron, scales, chest plate),
`blue_robe.txt` (mantle, folds), `mystic_turban.txt` (wraps), `steel_helmet.txt` (visor), `golden_helmet.txt` (face plate).
