"""A look at renders before they are delivered: ver.py OUT.png DIR NAME [NAME ...] : big, then 40/32/24/16 at 1x and 4x."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fazer import ICONS
from kit import finish, trim, shrink
from PIL import Image
out, d, names = sys.argv[1], sys.argv[2], sys.argv[3:]
bg = (47, 46, 44)
S = 330
o = Image.new('RGB', (S * len(names), S + 250), bg)
for i, n in enumerate(names):
    p = n if n.startswith('/') else f'{d}/{n}.png'
    im = finish(trim(Image.open(p)), ICONS.get(os.path.basename(p)[:-4].split('_')[0], (0, {}))[1].get('glow', 0))
    b = im.resize((S - 14, S - 14), Image.LANCZOS)
    o.paste(b, (i * S + 7, 7), b)
    x = i * S + 10
    for k in (40, 32, 24, 16):
        t = shrink(im, k)
        o.paste(t, (x, S + 8 + (40 - k) // 2), t)
        x += k + 16
    x = i * S + 6
    y = S + 60
    for k in (32, 24, 16):
        t = Image.new('RGB', (k, k), bg)
        s = shrink(im, k)
        t.paste(s, (0, 0), s)
        z = 4
        t = t.resize((k * z, k * z), Image.NEAREST)
        o.paste(t, (x, y + (128 - k * z) // 2))
        x += k * z + 8
o.save(out)
