# The chests of the Baús page

The wood, silver, gold and simple chests of the Mythos window (`game_mythos`):
hard cases with the shield of Mythos (the owner, 2026-12-24: "nesse estilo do
CS, sem ser muito medieval"). The PNGs in the client come from here: change a
picture or a number and draw them again, do not retouch them.

`source/` has three pictures of each case, painted by an image model: shut, open
(the two lie exactly over one another) and a plainer one for the small icons.
The simple case is the silver one in olive. The lid that goes up between the
two is the painted one, turned round its hinge in perspective: the first frame
of the opening is the shut picture and the last one the open picture.

Python 3.13, once: `pip install pillow numpy opencv-python-headless imagequant pyoxipng`.
Then, in this folder (about ten seconds a chest):

    python sheets.py gold              # all its pictures, straight into the client
    python sheets.py gold open         # only the opening (still, glint, open, icons)

It writes into `data/images/mythos`:

| Picture | What it is |
| --- | --- |
| `chests/gold.png` | the shut case of the card, 184x170 |
| `chests/gold_glow.png` | the light in the seam at its brightest (silver and gold) |
| `chests/gold_glint.png` | the glint, 15 frames, 8 a row |
| `chests/gold_open.png` | the lid going up, 14 frames of 208x236, 7 a row |
| `chests/gold_full.png` | the open case at rest |
| `chests/gold_light.png` | three moments of its light |
| `atlas/gold16.png` to `gold128.png` | the icons; up to 40 px from the plainer picture |

The ten cases monsters drop (`wand`, `weapon`, `distance`, `armor`, `helmet`,
`legs`, `boots`, `shield`, `mount`, `utility`; the owner, 2026-12-27) have no card
on that page: `python sheets.py wand` writes the icons and `chests/wand_scene.png`,
the opening shown over a player's head (`game_reveal`, `scene.lua`: 14 frames of
104x118, 7 a row). Their `source/` pictures are the gold case painted again by the
image model, with another enamel and emblem, over the same lines. `key-mini.webp` is
the Mythos Key. `python found.py` draws the light of a case that falls
(`modules/game_reveal/images/found_*.png`, white: the client gives the colour).

The chest of the week's task ranking (`champion`, item 60241; the owner,
2026-12-29) is made here, by `python champion.py`: the gold case with a black body,
its wings in gold and a trophy on the shield. Then `python sheets.py champion`.
The chest of the events' winners (`eventbox`, item 60242, the same day) likewise, by
`python eventbox.py`: a green body, a white lid and a ball that is a bomb.

`python blackhole.py` paints the Baú do Buraco Negro (`blackhole`, item 60290, the reward of the
quest A Segunda Mensagem) from the silver case; then `python sheets.py blackhole`, as for a case
that drops.

The simple case has no card, so no still picture, glow or glint. The sizes and
the number of frames are also in `mythos.lua` (`GLINT`, `LID`). The site's
simulator has the three cards in one picture (`atlas/chests.webp` of its theme).

| File | Job |
| --- | --- |
| `shape.py` | where the seam, the hinge, the padlock and the mouth are, and the camera that turns the lid |
| `case.py` | a case taken apart and put together at any angle of the lid |
| `paint.py`, `light.py` | from linear light to pictures; the light in the air over an open case |
| `sheets.py` | the client's pictures |
| `found.py` | the rays, the glow and the wave of a case that falls |
