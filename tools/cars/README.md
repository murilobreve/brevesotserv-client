# The cars

Mounts the player paints (the server's workshop, `modules/game_cars`,
`src/client/carskins.cpp`). A car is one picture, `data/cars/<car>.png`,
with its parts apart: 8 columns (roof on, then open, facing N E S W) of
96 x 96, the rider's 64 x 64 frame at (16, 16). `bake.py` says what each
row is.

The paintings and `fleet.py` are at full size; `SIZE` in `layers.py` is how big
the cars come out beside their rider (after a change, `python3 bake.py` for all).
The boot of a rider hangs outside of a car seen from the front or from behind: the client
hides it (`CarSkins::seat`), and `python3 legs.py` tells if one still shows, in every car.

To add one:

1. Its shape in `fleet.py` (sizes in pixels of the game, x from the tail to
   the nose). `python3 guide.py car car+` draws the block-out in the game's
   angle.
2. An image model paints over the block-out (`prompts.py`: what it was told),
   first with the roof on, then the open car with the first picture beside it.
   Both go to `painted/`.
3. `python3 bake.py car` makes `data/cars/car.png`.
4. A mount for it: its line in `stills.py`, which makes the four stills of
   `tools/custom-assets/art/<car>/`, and in `build_mounts.py`, the server's `mounts.xml` and
   `scripts/lib/car_workshop.lua` (the price), and `modules/game_cars/cars.lua`.

A new sticker is a black and white picture of the top and one of the side
(`stickers/`, `stickers.txt`) and a place in `STICK` of `bake.py`; there is
room for 12. New paints, wheels and neons are only lines in `cars.lua` and the
server's list, then `python3 chips.py` for the window's little pictures.
