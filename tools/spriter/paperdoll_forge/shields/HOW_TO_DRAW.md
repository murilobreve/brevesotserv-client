# How to draw a shield

One text file per look, `drawings/<look>_<name>.txt`. You draw ONE small picture: the face as it is seen going south, at its final size,
pixel for pixel. The engine makes the other 71 pictures. Look first at the ten references, finished by hand: 3639 demon, 3628 steel, 3647
tower, 3633 mastermind, 3631 wooden, 3642 blessed, 3635 dragon, 3638 crown, 3655 medusa, 3660 bone. A file with `draft: yes`
is not finished: `lint` names it.

## The angle: the one rule that counts

Everything high leans to the upper left here: body, helmet, legs. So does the plate on the left arm. It is turned 26.6 degrees from "facing outwards" to the front.
- TOP to BOTTOM of the shield runs down the 45 degree diagonal: one pixel right, one down. 14 rows of the flat face are 10 pixels.
- LEFT to RIGHT of the shield rises steeply: two pixels up, one to the right.
- So: the shield's top edge is the upper LEFT side on the screen, its point is at the lower RIGHT. Its left side is the lower left edge, its right side the upper right edge.

      flat              on the screen                    where things go (heater)
      TTTTT                 TR                           TL  top left corner: far left, middle height
      L . R               T    R                         TR  top right corner: at the very top
      L . R             T    .   R                       P   the point: lower right corner
        P             TL   .   R
                        L       P
- A line from top to bottom is a clean 45 degree stair; one from side to side a 1 to 2 stair (2 pixels up, 1 right). A cross therefore looks like an X, an X like a cross: that is right.
- An upright emblem (crown, skull, eye) has its head at the upper left. Two eyes: the left one is LOWER on the screen, the right one HIGHER.
- For small emblems you may mirror about the pure diagonal (x and y swapped about its axis); the eye likes that better than the exact slant.
- Beware of accidents: turned emblems can read as other signs: political ones too. Look at 2x and ask what else it could be.

## Two ways to work, mix them

1. By hand: change letters in the `face:` grid. Best for the last 20 pixels of every shield. Do not change the outline of plain heaters,
   rounds and towers.
2. Flat first: draw the face upright (sizes below, 2 px strokes, few parts) and write `turned: flat`; the engine lays it on the plane. `lay
   <look>` prints the leaning grid it becomes: paste it, write `turned: drawn` and finish it by hand.

`show` puts it on the doll, `show --steps` in every pose, `lint shields` measures all of them against the rules below (`rules.py`).

## The file

    look: 3642
    name: blessed shield
    shape: heater                 a word for people; one that begins with heater keeps its point free of the plate's thickness
    draft: no
    turned: drawn                 drawn = the grid is final | flat = the grid is upright, the engine lays it down
    edge: 0a1034                  thickness of the plate, 1 px at the lower right, very dark; or none
    rim: 1a2470 4058d0            rim of the back: dark side, lit side
    inside: 14141c 30303c         tint of the back's wood
    strap: 3a2414 6a4626          two straps; none = no wood either, a hollow in the colours of 'inside' (slime, crystal, claws)
    move_s: 0 -1                  optional nudge x y; move_e, move_n, move_w; with m at the end when mounted (move_sm)
    palette:
    B 4058d0   # rim, lit side    one sign, one colour; not used as signs: the dot (nothing) and #
    face:
    ....BB........
Optional grids after the face: `outline:` (any sign: the plate seen from behind, going north), `back:` (going north, drawn by you; east is made from it), `back_e:`,
`face_w:` (letters that must not lie mirrored). Do not draw the black outline and not the thickness: both are added.

## What the engine does

- South is your grid, west is it transposed. North and east show the inside on the same plane: the same outline, rim, dark wood lit at the lower right, the handle through the man's fist and a strap for the forearm; the body is drawn over it.
- South and west the whole face lies before the man, with a dark line round it on the body.
- Centre on foot S 55,42  W 44,53  E 50,38  N 35,50; mounted S 45,34 (over the second fist)  W 34,45  E 38,31  N 26,42. Steps are whole-pixel moves; nothing is redrawn. A plate too large for the frame goes nearer to the body by itself, the same in all steps.
- A shield whose left and right differ (a drop, fringe, one horn) needs an `outline:` with them on the other side.

## Sizes, finished, with outline

| | flat grid | finished |
|---|---|---|
| small round | 9 x 13 | 13 x 17 |
| large round, oval | 10-11 x 15-16 | 15 x 18 |
| heater | 11 x 17, the point 1 wide | 16 x 19 |
| tower | 11 x 15 | 17 x 22 |
Never over 18 x 23. Belt, near thigh and both boots must stay in sight.

## Drawing

1. Silhouette first. At 1x it alone must say round, heater, tower, bones, heart, horns.
2. Then the rim, 1 px: light tone on the upper left side (the shield's top), middle tone on both long sides, dark tone at the lower right (its foot). Never 2 px.
3. Then the field: 3 flat tones in bands ACROSS the plate, light at the upper left, dark at the lower right. Not from left to right.
4. Then ONE emblem, 5-9 px, 1 or 2 px strokes in one strong colour that differs from the field in lightness AND hue. Ask what one word names the icon and draw that word.
5. Last at most 5 sparks: rivets, gems, one glint.
| do | do not |
|---|---|
| demon: a wide mouth with two fangs, two slanted eyes | rings, veins, gums and every tooth of the icon |
| tower: X, rim, seven rivets, a quiet lower half | the icon's second lattice |
| bone: three bones with knobs at both ends, nothing between them, one brown binding | rungs of the same brightness: a grate |
| medusa: calm bronze ground, one light face, short green snakes round it | light snakes everywhere: a chessboard |
| 5-6 tones per material, 5-11 L apart, darks full of colour | pure ff0000, 00ff00, 0000ff, white fields |
Calm light: `lint` wants a mean light of 116 or less, chroma 115 or less, at most 5 near-white pixels. Officials are darker than you think.
Horns, spikes and tusks may leave the plate by 2-3 px, 2 px thick at the root; on the shield's top corners they point left (left horn) and up (right horn), bending to the upper left.
Same family (3701 and 3702, 3642 and 3717, 3695 and 4391, 3646 and 4323, 3698 and 3699, 4322 and 4404, 3630 and 4401) = same grid, another palette.

## Before you set draft: no

[ ] `lint` has no remark  [ ] `show`, large: no broken line, no lone pixel that means nothing  [ ] `show`, small: emblem named at once by someone who has not seen the icon
[ ] W reads as the same shield  [ ] E and N: inside with rim and straps  [ ] the plate leans like the man  [ ] beside 268 and 633 it is neither louder nor bigger
