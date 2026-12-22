# How to draw a weapon (sword, axe, club, dagger, spear)

One text file per look: `drawings/<look>_<name>.txt`. You draw the weapon ONCE, upright, tip at the top. The engine turns it into
every way, step and the saddle, adds the black outline and the fist. `show` it to see it on the doll; `lint` says when the frame
cuts something off: then make it shorter or narrower.

## The file

    // royal axe: two grey crescents, a gold bracket at the haft
    w = ececec            a colour: one character, a hex value
    o = f08010 !          "!" = never lose a pixel of it (a gem, a stud, an ember: small things only)
    grid:
    ......^^              ^ under the middle of the haft or blade: one ^ for odd widths, two for even
    .wLm..hH..mLl         "." is empty; "#" is black ink; left = back (it is the lit side), RIGHT = the side that leads: edge, belly
    ......bB x4           this row four times
    ......bB <            the middle of the fist; it hides this row and one or two on each side
    ......hH

Options, one a line, above `grid:`

- `pole: yes`       held along the body, like the lances of the officials 268 and 335 (halberd, trident, lance, naginata, scythe on
  a long shaft)
- `like: 4073`      the grid and colours of another look; give only the colours that differ. With a `grid:` of its own it borrows the
  colours
- `flip: yes`       swaps back and edge (use it with `like`; when you draw, draw it right)
- `north: north2`   more lean going north (`north`, `north3`, `north2`); chosen by itself, only if you dislike the choice

## Sizes, in squares

A square is .9 px; the fist is row 0, rows count upward. Kind and hands are in `weapons.txt`.

| | fist row to tip | width | notes |
|---|---|---|---|
| dagger, knife | 12-15 | blade 2-3 | guard 5-7 |
| sword, one hand | 21-25 | blade 3, rapier 2, broad 4 | guard 7-9, 3 rows above the fist row |
| sword, two hands | 29-30 | blade 5-6 | guard 9-11, joined to the blade; grip and pommel 4 rows |
| axe, club, one hand | 16-18 | HEAD 9-10, 8-9 high | 4-5 rows of bare haft between fist and head |
| axe, club, two hands | 22-27 | head 12-14, 9-13 high | 8-12 rows of bare haft (15 at most), 4 rows under the fist |
| pole | 50-54 in all, fist 32-38 below the tip | head 7-10, 10-14 high | shaft 2, repeat it with xN |

Two-handed axes and clubs are held steeper (south nearly level, east nearly upright), so their head stands free of the thighs.
Going south nothing is drawn behind the fist, for a pommel there would hang under the chin like a tongue; the other ways it shows, or
nothing of it if only a crumb would. Going south the fist stands lower and more to the left than the bare hand, so that it is not under the chin; a weapon that the frame
would cut there goes back towards the hand by itself (`SOUTH` in `weapon.py`). Going west the weapon lies behind the head and only the far end shows (nothing
to draw; daggers and swords under 15 squares, clubs under 14 and axes under 12 are not seen there on foot); a two-handed haft runs through the raised fist when mounted. A haft is L 45 or lighter and never the colour of its head;
the leading side of a brown or grey head has a pale edge, or it is lost on the armour.

## Do

- Look at the icon first: which three things make it that item? Draw those, 2 squares wide, and leave the rest away.
- Guard and blade share 2 squares or more without a black line between them; bands, vines and sparks run ALONG a blade, never across.
- A blade is upright stripes: light, middle, dark from left to right, the same in every row. That stays perfect in all ways.
- The tip: rows of 1, 2, 3 squares; the last one in the middle tone.
- Curves: move the stripes by one square every 3-5 rows. The tip of a sabre bends LEFT (back), the belly goes right.
- An axe: pale edge 1-2 squares, then a quiet field of two tones, then the haft (2 squares: light, dark). One ornament of 2 x 2 or
  more.
- Keep 2 empty squares between blade and haft if the gap must be seen; 1 empty square becomes a black line (often just right).
- Spikes: 1-2 squares, at least 2 apart, on a head they stick out from; give their colour "!".
- 3-6 tones a material, about 10 L apart. Darks are brown for gold, violet for blue. White only on the lit side: left half, edges.
- Dark items: field L 22-38 with a lighter rim, or they drown in the outline.
- Families (plain, valuable, ornate; mayhem, remedy, carving; fiery, icy, earth, energy; inferniarch) = one drawing and `like:`, each
  with ONE mark of its own (a flame lick, a frost edge, a vine, a spark).
- After every change look at the small row of `show` beside the officials. Can you name the item without its icon?

## Don't

- No outline: the engine draws it. No chessboards, no dithering, no single odd squares: one in five squares falls away in the turn.
- No colour in a run of fewer than 3 squares, except one gem.
- No pure white or full colours over large fields; the weapon must not shout louder than the armour.
- No head on the fist, no head wider than its class, no guard hidden in the fist rows.
- No second drawing for a way: if a way looks wrong, simplify the drawing.

## How it turns (why it stays crisp)

South and east: one across for two along; north: one for four; in the saddle north the other way round; poles: exactly diagonal. The
steps are whole pixels, so upright stripes and level bars come out even. Slanting contours are smoothed and voted: check them in
`show`, move a square if one breaks. `turn.py` has the numbers.

## Examples to copy from

3866 bone sword and 4192 cobra sword (curved blade, guard, pommel), 4281 inferniarch slayer (single edge with a hook), 4073 mayhem
slayer (broad blade, claws, gem), 3931 royal axe and 4079 mayhem chopper (two blades), 4275 inferniarch greataxe (horned blades), 4076
mayhem axe (one blade), 3811 war hammer (block), 4085 mayhem hammer (spiked ball), 4082 mayhem mace, 3801 halberd and 3831 dragon lance
(poles).
