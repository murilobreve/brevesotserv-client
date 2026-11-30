# Sprite tools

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

What it does not do: animals and anything organic (fur, muscles, cloth in
the wind) are not boxes and cylinders, and the result still looks cleaner
and more regular than a hand painted official sprite. The buggy and the
sports car are art in `tools/custom-assets/art/`, not mounts of the game:
`build_mounts.py` reads their drawn walking phases, but they are not in its
`MOUNTS` list.
