#!/usr/bin/env python3
"""The art of the boxes over the map (data/styles/60-hud.otui), drawn pixel by
pixel: no art taken from elsewhere, nothing scaled.

Tibia's own window drawing at a third of its weight (the owner, 2026-12-07,
on the boxes over the map: "tenta achar de uma forma mais sofisticada de
mostrar eles, mais bonita, mais profissional. Nao precisa ser muito
glamuroso ... mas tem que ser um pouco mais sofisticado"; of the three
directions he picked this one: "pode seguir com a A").

    python3 -I tools/hud-art/make.py     # writes data/images/ui/hud/*.png
"""
import os
from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'data', 'images', 'ui', 'hud')


def rgba(h, a=255):
    h = h.lstrip('#')
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def save(im, name):
    im.save(os.path.join(OUT, name + '.png'))


def frame(size, rings, fill):
    """A square of `fill` with `rings` from the outside in, each ring a
    (top-left colour, bottom-right colour) pair; the two odd corners take the
    bottom-right colour, as Tibia's bevels do."""
    im = Image.new('RGBA', (size, size), fill)
    px = im.load()
    last = size - 1
    for i, (tl, br) in enumerate(rings):
        for k in range(i, size - i):
            px[k, i] = tl
            px[i, k] = tl
            px[k, last - i] = br
            px[last - i, k] = br
        px[last - i, i] = br
        px[i, last - i] = br
    return im


os.makedirs(OUT, exist_ok=True)

# the box: #2e2e2e at 93%, a black outline, a one-pixel bevel inside it
# (image-border: 3; the centre is stretched)
save(frame(12, [(rgba('#0c0c0c'), rgba('#0c0c0c')), (rgba('#5c5c5c'), rgba('#1e1e1e'))], rgba('#2e2e2e', 238)), 'panel')

# the button: Tibia's grey button at 20 px (image-border: 3)
def button(fill, hi, lo, name, pressed=False):
    rings = [(rgba('#0c0c0c'), rgba('#0c0c0c')), (lo, hi) if pressed else (hi, lo)]
    save(frame(10, rings, fill), name)

button(rgba('#4c4c4c'), rgba('#8a8a8a'), rgba('#262626'), 'button')
button(rgba('#585858'), rgba('#a0a0a0'), rgba('#2c2c2c'), 'button_hover')
button(rgba('#404040'), rgba('#8a8a8a'), rgba('#262626'), 'button_down', pressed=True)

# the meter: a sunken trough (dark top-left, light bottom-right) and its fill
# with a light top row and a dark bottom row (image-border: 1)
save(frame(6, [(rgba('#101010'), rgba('#5c5c5c'))], rgba('#1b1b1b')), 'track')
fill = Image.new('RGBA', (4, 4), rgba('#a8a8a8'))
for x in range(4):
    fill.putpixel((x, 0), rgba('#d0d0d0'))
    fill.putpixel((x, 3), rgba('#808080'))
save(fill, 'fill')
print('wrote', sorted(os.listdir(OUT)))
