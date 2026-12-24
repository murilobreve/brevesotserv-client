"""grande.py OUT.png NAME [NAME ...] : the big renders side by side on the window colour, to look for faults."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fazer import ICONS, BIG
from kit import finish, trim
from PIL import Image
out, names = sys.argv[1], sys.argv[2:]
S = 480
cols = min(4, len(names))
rows = -(-len(names) // cols)
o = Image.new('RGB', (S * cols, S * rows), (47, 46, 44))
for i, n in enumerate(names):
    im = finish(trim(Image.open(f'{BIG}/{n}.png')), ICONS.get(n.split('_')[0], (0, {}))[1].get('glow', 0)).resize((S - 20, S - 20), Image.LANCZOS)
    o.paste(im, (i % cols * S + 10, i // cols * S + 10), im)
o.save(out)
