# The sounds of the Mythos windows and events

Copies of files of Tibia's own catalog (`data/sounds/1525`), with a name of
their own so that `MythosSound` (`modules/gamelib/mythossound.lua`) plays them
and the browser package brings them (it leaves the catalog's 99 MB out). The
number is the effect's in the catalog and in the server
(`SoundEffect_t`, `src/creatures/creatures_definitions.hpp`).

| File | Effect | Plays when |
|---|---|---|
| `tick.ogg` | 2774, click on | a roulette passes a prize |
| `plain.ogg` | 2785, select object | a roulette stops on a common prize |
| `win.ogg` | 2772, level achievement | a rare tier or grade, a trophy, a box |
| `bell.ogg` | 2685, bell | a Lord of Death; the best tier of a roulette |
| `laugh.ogg` | 2690, laugh (11 dB louder) | after the Lord of Death's bell |
| `drums.ogg` | 2733, dark drums | a Mythos boss comes into its arena |
| `roar.ogg` | 2717, low roar | after the drums |
| `lion.ogg` | 2698, lion | a Heroico boss |
| `rise.ogg` | 2711, dark echo | a Pale, Ashen or Obsidian monster or boss |

Made by `tools/minigames/make_sounds.py` (no file of the catalog in them), played when the server's minigames say so (a line `~x<name>` on
opcode 151): `boom`, `drop`, `power`, `curse`, `out`, `go`, `alarm` in the Bomb Arena, `pass`, `shot`, `tackle`, `post`, `whistle`,
`whistle-end`, `goal` in football.
