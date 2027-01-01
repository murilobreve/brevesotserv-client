# Painted sheets: how the wardrobe of 2026-12-22 was made

Every worn and held picture of the paper doll starts from a sheet of 1344 x 768 that an image model painted over, in
squares of 7 x 7: one square is one pixel of the doll, nothing is scaled down. The prompts are in `sheet_prompts/`.

| What | The sheet shows | Prompt | Read by |
|---|---|---|---|
| a set (helmet, armour or robe, legs, boots) | above the official outfit 268 (plate) or 968 (robe) going south, north, riding south, riding north; below, empty, the item icons at the left | `set_plate.txt`, `set_robe.txt`, with `example_*.png` as second picture | `paperdoll_sheets.py read <picture> <set>` -> `paperdoll_atelier/painted/<set>.<model>.png`; an item takes its part with `painted: <set>` in `paperdoll_atelier/items/` |
| a helmet on its own | the sheet of a set | `helmet.txt` in `set_plate.txt` | `paperdoll_sheets.py read --helmet` -> `painted/h<number>`; what it takes wrongly is told in `painted/marks.txt` |
| shields and weapons | two pairs, each on a pink mannequin going south, east, north, west; the engine's pictures as grey places | `held.txt` | `paperdoll_painted_held.py read` -> `paperdoll_overpainted/<look>.png` |
| bows on a mount | the same with the mannequin sitting (`"mounted": true` in the places) | `held.txt` | `<look>m.png` |
| a mount | above an official mount in four ways, below empty | `mount.txt`, `car.txt` (above: a voxel model) | by hand; `tools/custom-assets/build_mounts.py` packs it |
| its walk | above three official steps, below the standing picture three times | `mount_walk.txt` | then `tools/custom-assets/mount_bob.py`: body and head go up and down with the rider |

What was learnt:

* East is south and west is north seen in the diagonal mirror, so a set needs four figures, not eight.
* "A clean round helmet" gives a ball with a small face. Ask for the brow, the face plate, hard planes and a ridge, and
  name every horn, wing and crest of the icon (`helmet.txt`).
* A mask or a tiara becomes a ball unless the prompt says that the hair stays magenta (`helmet.txt`, second text).
* The horns of a sheet's helmet stay on its armour when the parts are cut: `SHOULDERS` in `painted.py` takes them off.
* After a build look at every item beside its icon once: wrong colours and shapes show at a glance, a number hides them.
* A mount as grey as the sheet's ground (a pigeon) needs a finer cut of the figure.
* A shield keeps the oval of its grey place unless the prompt gives the outline of the icon in words.
* Say the camera in words (high above, to the lower right, 45 degrees, no vanishing point) and let the model study an
  official sprite. A drawn template of the angle, or a turned helmet, made it worse.
* Flat magenta #FF00FF is the body's own skin and hair: the layer has a hole there. A pink item beside it is told apart
  in `paperdoll_sheets.py`; on the pink mannequin of the held things ask for violet instead of pink.
* In a row with one icon the model likes to invent a shield: `held.txt` forbids it. Look at every sheet.
* Items of the same drawing in other colours borrow the pictures of one (`paperdoll_overpainted/dyed.txt`).
* Bows follow the officials: on foot as the Elf Scout (64), in the saddle as the Armoured Archer (1618). Riding north a
  weapon stands at the man's right (335, 633, 846), not over his head.

After a change: `paperdoll_wardrobe.py hidden`, `build`, `paperdoll_pack_frames.py ... --write`, `paperdoll_prune.py ... --write`, `paperdoll_shades.py ...
--write`, `paperdoll_behind.py ... --check`, then the site's `tools/gen_site_doll.py`.

## A mount that keeps to the game's camera (the capybaras, 2027-01-01)

Only the east and the west are drawn. The south is the east with x and y changed, the north is the west the same way:
the official mounts keep to it pixel by pixel in every phase, so do not paint those two.

1. The sheet is 1536 x 1024 in squares of 12 x 12: above, an official mount (War Bear, look 370) going east and west,
   below the mount to be painted in the same two ways, each in its 64 x 64 frame from row 24 down. Ground #B0B0B0.
2. Start from a draft that already has the camera and the seat right, however ugly. From an empty place, or from a
   drawing seen from the side, the model went back to the side view.
3. Paint in rounds (`mount_right_camera.txt`): first the shape, then a round that asks only for masses and contrast of
   the fur. Ask for several at once and choose beside the official one.
4. The saddle's rear rim stands at x 20 going east and x 50 going west, where the official riders sit.
5. The walk: put the legs by measure (near fore foot 8 pixels to and fro, the hind one against it, the far legs the other
   way round and darker, a foot up two pixels only on its way forward), then have only the legs painted
   (`mount_legs.txt`), four steps a sheet of 3072 x 1024 under the official steps.
6. Head, saddle and back come from the standing picture in all eight steps, moved as the official riders move (east 0 1
   2 1 0 1 2 1 down, west 0 1 0 -1 0 1 0 -1). Only what is below a seam under the saddle comes from the paintings. So the
   fur does not flicker.
7. Another colour (`mount_golden.txt`) is painted on the standing picture only; the steps take its colours from there.
8. The head is the part that gives the camera away. It must show its TOP with BOTH ears in all four ways, and its front
   with the nose only going east and south. A head painted from the side looks fine going east and is plainly wrong going
   south, where it lies there in profile with one ear. Every official mount was checked for this. Text alone did not get
   it: put a plain solid model of the head (skull, box muzzle, two ears), drawn in the game's projection (one pixel of
   height moves a point 0.62 up and 0.62 left), on the finished body and have it painted over (`mount_head.txt`).
   Judge the south and the north, not the east and the west.
9. Going east, what is a pair from left to right of the animal stands one ABOVE the other (nostrils, eyes: see the
   Rapid Boar, look 377), and the front of the muzzle slants down to the right. Nostrils side by side going east are
   the sign of a front view: going south they then stand one over the other and the head looks as if it lay on its side.
   The far eye is only a dark spot with a brow on the upper outline. The model got this wrong every time; it was set by
   hand, square by square, in `leste.png`, and the eight steps took the same squares.
10. `tools/custom-assets/stand_capybara.py` turns the east and west into the four ways and makes the standing animation.
11. The heads in the game are small ones, painted in `leste.png` and `oeste.png` over the bodies above. The golden one's
   crown is not in them: `stand_capybara.py --crown` puts it upright in each of the four ways, with a dark rim, because
   turned with the rest of the picture it would lie on its side.
