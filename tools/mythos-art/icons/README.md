# Menu and window icons

Small objects modelled and rendered in Blender (Cycles, on the processor, no
window). `../kit.py` gives all of them the same camera, light and materials,
and that is what makes them one family. The PNGs in the client come from here:
to change an icon, change its function and render it again. Do not retouch the
PNG.

## Render an icon again

Python 3.13, once: `pip install bpy==5.3.1 pillow`. Then, in this folder:

    python fazer.py points        # one or more names; with no name, all 27
    python folha.py               # folha.png: every icon at every size, on both window colours

`final/` receives `points16.png`, `points24.png`, `points32.png` and
`points40.png`, transparent, ready to copy into the client. An icon takes 15
to 80 seconds on three threads.

To look at a change before delivering it (under 30 seconds, and `final/` stays
as it is):

    python fazer.py --rapido points
    python ver.py olhar.png rapido points

## What each file draws

| File | Icons |
| --- | --- |
| `grupo1.py` | `bot`, `autocast` (fireball), `hunts` (crossed swords), `tasks` (sealed parchment), `home` |
| `grupo2.py` | `bosses` (horned skull), `quests` (treasure map), `events` (war banner), `roulette`, `bonuses` (violet crystals) |
| `grupo3.py` | `market` (stall), `opus` (open book under a golden star), `maestria` (star in laurels), `outfit` (plumed helmet), `points` (sack of Hunt Points tokens) |
| `grupo4.py` | `ranking` (cup), `today` (calendar), `season` (hourglass), `feats` (medal), `wiki` (blue book). Its `compass` is a spare that nothing uses |
| `grupo5.py` | `interface` (gear), `screen`, `vip` (crown), `portal`, `forge` (glowing sword on the anvil). `portal` also writes `portal11.png`, the small teleport sign |
| `grupo6.py` | the two currencies, also at 64 px: `hp` (Hunt Points token) and `rxp` (Rarity XP gem) |

| File | Job |
| --- | --- |
| `base.py` | what the icons share: sheets, tubes, blades and stars, clean metals, fire, parchment |
| `fazer.py` | renders and delivers |
| `folha.py` | the sheet of what was delivered |
| `ver.py` | a look at a render at its real sizes, before delivering |
| `grande.py` | the big renders side by side, to find faults: `python grande.py out.png points hp` |

`big/` (renders), `tex/` (pictures laid on cloth and paper), `rapido/` and
`final/` are written by the scripts.

## Options

`ICONS`, at the foot of each `grupo` file, names the function of each icon and
its options:

- `small`: a second render with thicker and fewer parts, used at 16 and 24 px
- `glow`: how much light spills around what shines, from 0 to 1
- `sizes`: sizes besides 16, 24, 32 and 40
- `studio`: how strongly metal mirrors the soft box over the camera (1 is normal)
- `camera`: arguments for `start()` in `kit.py`
- `after`: a function to call once the icon is delivered

A new icon fits in a cube of about 2 units with its front towards -y. Judge it
at 24 px on `#2f2e2c` and `#1c1d20`: if nobody can name it in a second, it has
too many parts.
