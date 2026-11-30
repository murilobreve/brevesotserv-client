# Sprite tools

Drawing sprites the way the official ones are drawn, starting from what the
official ones measure instead of from taste. A prototype: one mount so far
(the steam buggy of `tools/custom-assets/art/carrinho`).

The idea, in three steps:

1. **Learn** (`learn_style.py`): counts, on the 236 official mounts of the
   server's `mounts.xml`, where a mount stands in its 64 x 64 frame, how many
   pixels and colours a frame has, that the whole edge is a black line, that
   the light comes from the top left, how many walking phases there are. The
   result is `tibia-mounts.json`.
2. **Draw** (`voxel_sprite.py`): a thing is built once as a small model of
   voxels (boxes, cylinders, a material per voxel) and drawn from the mounts'
   angle for the four ways it faces and for each walking phase. The frames
   agree with each other because they are the same object, which is what
   drawing frame by frame never gave. The colours come from ramps picked from
   the official sprites' own colours; the renderer adds the black outline,
   darker lines where a part ends in front of another, a lit pixel on the
   edges toward the light and a little grain on wood and leather. It also
   gives the layer drawn over the rider: what stands between him and the
   viewer.
3. **Check** (`check_style.py`): the same counts on the new frames, beside
   the official ones, and what falls out of their range.

`tibia_sprites.py` reads the client's sprites (an outfit's frames, its
mounted pose, its shift) and has `ride()`, which puts a rider on a mount the
way the client draws them: look at that picture before believing a frame.

    pip install pillow numpy protobuf grpcio-tools
    python -m grpc_tools.protoc -I ../../src/protobuf --python_out=<pb2 dir> appearances.proto
    python learn_style.py ../../data/things/1525 <pb2 dir> <server>/data/XML/mounts.xml tibia-mounts.json
    python carrinho.py tibia-mounts.json ../custom-assets/art/carrinho
    python check_style.py tibia-mounts.json ../custom-assets/art/carrinho

A new mount is a new file like `carrinho.py`: its model, where the rider
sits in it (`SEAT`), its ramps. `SEAT_AT` is where a rider's seat is in the
frame each way; it was measured on the client's riders and is the same for
every mount, because the client draws the rider at a fixed place and the
mount under him.

What it does not do: animals and anything organic (fur, muscles, cloth in
the wind) are not boxes and cylinders, and the result still looks cleaner
and more regular than a hand painted official sprite. The buggy is art in
`tools/custom-assets/art/`, not a mount of the game: `build_mounts.py` reads
its drawn walking phases, but it is not in its `MOUNTS` list.
