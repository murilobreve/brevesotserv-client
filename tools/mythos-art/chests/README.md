# The chests of the Baús page

The wood, silver and gold chests of the Mythos window (`game_mythos`), modelled
and rendered in Blender (Cycles, on the processor, no window) with the camera
and the light of `../kit.py`, like the icons. The PNGs in the client come from
here: change the model or a number and draw them again, do not retouch them.

Python 3.13, once: `pip install bpy==5.3.1 pillow OpenEXR imagequant pyoxipng`.
Then, in this folder:

    python render.py gold closed open glint mini    # the passes: 10 to 20 minutes a chest
    python sheets.py gold                           # the pictures, straight into the client

`render.py` keeps the passes it finds in `passes/`; `AGAIN=1` draws them anew.
`sheets.py` takes seconds: light, glint and colours can be tuned there without
rendering. It writes into `data/images/mythos`:

| Picture | What it is |
| --- | --- |
| `chests/gold.png` | the closed chest of the card, 184x170 |
| `chests/gold_glow.png` | what the stone and the slit add as they breathe |
| `chests/gold_glint.png` | the glint, 15 frames, 8 a row |
| `chests/gold_open.png` | the lid going up, 14 frames of 208x236, 7 a row |
| `chests/gold_full.png` | the open chest at rest |
| `chests/gold_light.png` | three moments of its light |
| `atlas/gold16.png` to `gold128.png` | the icons; up to 40 px from a simpler model |

The sizes and the number of frames are also in `mythos.lua` (`GLINT`, `LID`).

| File | Job |
| --- | --- |
| `model.py` | the three chests: shapes, materials, lamps |
| `scene.py` | the canvas, and the lights switched on one by one |
| `render.py` | every pass, in linear light |
| `paint.py`, `light.py` | from passes to pictures; the light in the air over an open chest |
| `sheets.py` | the client's pictures |
