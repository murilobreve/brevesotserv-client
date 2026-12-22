# The shape of a helmet

An official helmet is a ball: about as wide as high (`helmets.png`: 268 with addon 1, 145, 1210, 131 and 1331 with addon 2, 152
with addon 1). A helmet that is 13 wide and 17 high in south, or a slanted egg 15 high in north with a thin crown, looks
deformed on the doll. The body's own hair starts at y 32, so nothing forces extra rows.

Official outlines, black line INCLUDED (first and last x per row; the grids hold the inside, one pixel less all round):

- south, 15 rows: 31:34-40 32:33-41 33:32-42 34..39:32-43 40:33-43 41:33-43 42:34-43 43:35-42 44:36-42 45:37-41
- north, 13 rows: 31:35-41 32:33-43 33:32-43 34..38:32-44 39:32-43 40:33-43 41:34-42 42:35-41 43:36-39

The crown is broad at once (7, 9, 11, 12), the left side is straight, the taper is at the LOWER RIGHT (the chin), never at the
top. North is a ball that closes to the nape: no box, no bucket, no diagonal cut at the top left.

1. Every helmet that encloses the head takes this outline, give or take 1 px. What the item has on top (horns, comb, spike,
   plume, the points of a crown) stands ON the ball, it does not stretch it. Cheek plates, neck guards and hoods may hang lower
   than the ball, but the ball must still be seen.
2. Face: brow at y 37-38, eyes 39-40; the eye slit 4-6 px. One calm light patch at the upper left (34-37, 33-35), one middle
   plane, one dark plane at the lower right.
3. Hats: the crown of the hat sits on the ball at y 34-35; the brim is an ellipse that rises to the right, the hat is not higher
   than 1.5 heads.
4. `lint` measures the crown and what hangs below the ball.
5. Then the test of the eye: the helmet beside 268 and 145 at 3x (`show`). If it looks like a bullet, a bucket, a box, a
   trapezoid or an egg, it is not finished.
