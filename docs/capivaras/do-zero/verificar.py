"""Valida as duas variantes com Python 3 e Pillow."""
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent
BRASS = {(220,167,73), (163,106,39), (114,67,30)}
BOB = {'leste': (0,1,2,1,0,1,2,1), 'oeste': (0,1,0,-1,0,1,0,-1)}

def check(condition, context):
    if not condition:
        raise ValueError(context)

def load(folder, direction, phase):
    name = direction + ('' if phase < 0 else f'_{phase}') + '.png'
    f = folder / name
    im = Image.open(f)
    check(im.mode == 'RGBA' and im.size == (64,64), f)
    check(set(im.getchannel('A').tobytes()) == {0,255}, f)
    for i in range(64):
        for pt in [(i,63),(63,i),(0,i),(i,0)]:
            check(im.getpixel(pt)[:3] == (0,0,0), (f,'recorte',pt))
    return im

def moved(im, rect, dy):
    x,y,r,b = rect
    return im.crop((x,y+dy,r,b+dy)).tobytes()

for variant in ['normal','dourada']:
    folder = ROOT / variant
    check(len(list(folder.glob('*.png'))) == 36, folder)
    for side, vertical, rear in [('leste','sul',20),('oeste','norte',50)]:
        east = side == 'leste'
        fixed = load(folder,side,-1)
        head = (40,29,63,46) if east else (14,29,32,46)
        seat = (20,34,37,46) if east else (34,34,51,46)
        patches = [(39,48,45,51),(19,47,25,50)] if east else [(29,50,35,52),(51,49,58,52)]
        shadows = [set(),set()]
        for k in range(-1,8):
            p = load(folder,side,k)
            t = load(folder,vertical,k)
            dy = BOB[side][k] if k >= 0 else 0
            ctx = (variant,side,k)
            check(p.transpose(Image.Transpose.TRANSPOSE).tobytes() == t.tobytes(), (ctx,'transposição'))
            for y in range(36+dy,44+dy):
                xs = [x for x in range(64) if p.getpixel((x,y))[:3] in BRASS]
                check(len(xs)>=2 and (min(xs) if east else max(xs))==rear,(ctx,'sela',y))
            for rect in [seat,head]:
                check(moved(p,rect,dy)==moved(fixed,rect,0),(ctx,'balanço',rect))
            if k < 0:
                continue
            for i,rect in enumerate(patches):
                shadows[i].add(moved(p,rect,dy))
            for center,phase in [(49 if east else 37,k),(31 if east else 56,(k+4)%8)]:
                x = center + (1 if east else -1)*(-4,-2,0,2,4,2,0,-2)[phase]
                y = 62 - (0,1,2,1,0,0,0,0)[phase]
                check(all(p.getpixel((u,y)) == (57,32,27,255) for u in range(x-2,x+2)),(ctx,'pé',x,y))
                check(p.getpixel((x,y+1)) == (0,0,0,255),(ctx,'apoio',x,y))
        check(all(len(s)>=3 for s in shadows),(side,'sombra imóvel'))
        print(variant,side,vertical,'OK • 9 transposições exatas • borda',rear)
for ms in (80,50,30):
    with Image.open(ROOT/f'Andar-{ms}ms.gif') as gif:
        check(gif.n_frames == 8 and gif.info['loop'] == 0,ms)
        for k in range(8):
            gif.seek(k)
            check(gif.info['duration'] == ms,(ms,k))
        print(ms,'ms • 8 quadros OK')
def texture(im, west):
    values = {}
    for y in range(64):
        for x in range(64):
            r,g,b,a = im.getpixel((x,y))
            u = 50-x if west else x-20
            if (0 <= u <= 16 and 34 <= y <= 50) or (6 <= u <= 10 and 51 <= y <= 55):
                continue
            if a and (r or g or b):
                values[x,y] = .2126*r + .7152*g + .0722*b
    pairs = [abs(v-values[q]) for (x,y),v in values.items()
             for q in [(x+1,y),(x,y+1)] if q in values]
    return sum(d < 4 for d in pairs) / len(pairs)

for side in BOB:
    ratio = texture(load(ROOT/'normal',side,-1),side=='oeste')
    check(ratio <= .35,(side,'textura'))
    print(side, f'{ratio:.1%} dos vizinhos com diferença de luminância menor que 4')
