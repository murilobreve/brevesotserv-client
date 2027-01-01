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
