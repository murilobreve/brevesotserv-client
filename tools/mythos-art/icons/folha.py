"""folha.py [OUT.png [NAME ...]] : the sheet of the delivered icons. In each cell: 40 and 32 px three times enlarged,
24 and 16 px three times enlarged, and the four sizes as they are on the screen. Upper half #2f2e2c, lower half #1c1d20."""
import sys, os
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
F = HERE + '/final'
ORDER = ['bot', 'autocast', 'hunts', 'tasks', 'home', 'bosses', 'quests', 'events', 'roulette', 'bonuses', 'market', 'opus', 'maestria', 'outfit',
         'points', 'ranking', 'today', 'season', 'feats', 'wiki', 'interface', 'screen', 'vip', 'portal', 'forge', 'hp', 'rxp']
out = sys.argv[1] if len(sys.argv) > 1 else HERE + '/folha.png'
names = sys.argv[2:] or ORDER
W, H, C = 236, 262, 9 if len(names) > 21 else min(len(names), 7)
R = -(-len(names) // C)
BG = ((47, 46, 44), (28, 29, 32))
o = Image.new('RGB', (W * C, H * R * 2))
for b, bg in enumerate(BG):
    o.paste(bg, (0, H * R * b, W * C, H * R * (b + 1)))
    for i, n in enumerate(names):
        x0, y0 = i % C * W + 10, H * R * b + i // C * H + 8
        def big(k, x, y):
            p = f'{F}/{n}{k}.png'
            if os.path.exists(p):
                im = Image.open(p).convert('RGBA')
                t = Image.new('RGB', (k, k), bg)
                t.paste(im, (0, 0), im)
                o.paste(t.resize((k * 3, k * 3), Image.NEAREST), (x, y))
        big(40, x0, y0)
        big(32, x0 + 124, y0 + 12)
        big(24, x0 + 124, y0 + 122)
        big(16, x0 + 68, y0 + 134)
        x, y = x0 + 2, y0 + 204
        for k in (40, 32, 24, 16):
            p = f'{F}/{n}{k}.png'
            if os.path.exists(p):
                im = Image.open(p).convert('RGBA')
                o.paste(im, (x, y + (40 - k) // 2), im)
            x += k + 14
o.save(out)
print(out, o.size)
