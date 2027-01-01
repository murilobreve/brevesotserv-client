"""Execute com Python 3 e Pillow. Coordenadas de 0 a 63."""
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent

def check(ok, message):
    if not ok:
        raise ValueError(message)

def read(name):
    im = Image.open(ROOT / (name + '.png'))
    check(im.mode == 'RGBA' and im.size == (64, 64), name + ': formato')
    check(set(im.getchannel('A').tobytes()) == {0, 255}, name + ': alfa')
    return im

sheet = Image.open(ROOT / 'Folha.png').convert('RGB')
check(sheet.size == (1344, 768), 'Dimensão da folha')
gold = {(220, 167, 73, 255), (163, 106, 39, 255), (114, 67, 30, 255)}
for side, other, rear, origin in [('leste', 'sul', 20, 91), ('oeste', 'norte', 50, 763)]:
    im, target = read(side), read(other)
    transpose = im.transpose(Image.Transpose.TRANSPOSE)
    same = sum(transpose.getpixel((x,y)) == target.getpixel((x,y)) for y in range(64) for x in range(64))
    check(same == 4096, f'{other}: {4096-same} pixels diferentes')
    # Localiza os dois arcos pela cor do metal nas oito linhas centrais.
    pick = min if side == 'leste' else max
    for y in range(36, 44):
        xs = [x for x in range(64) if im.getpixel((x, y)) in gold]
        check(len(xs) >= 2 and pick(xs) == rear, f'{side}: borda na linha {y}, {xs}')
    for y in range(64):
        for x in range(64):
            r, g, b, a = im.getpixel((x, y))
            if y < 20:
                check(a == 0, 'Fora da área pintada')
                continue
            u, v = origin + 7*x, 259 + 7*y
            color = (r, g, b) if a else (144, 144, 144)
            check(sheet.crop((u, v, u+7, v+7)).getcolors() == [(49, color)],
                  f'{side}: célula {x},{y}')
    print(f'{side} → {other}: 4096/4096 RGBA (100%). Borda x={rear}. Grade 7×7 OK.')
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

def contour(im):
    for x in range(1,63):
        for y in range(1,63):
            if im.getpixel((x,y)) == (0,0,0,255):
                check(any(im.getpixel(q)[3] == 0 for q in
                          ((x+1,y),(x-1,y),(x,y-1),(x,y+1))), f'Preto interno {x},{y}')

for name in ('leste','oeste','norte','sul'):
    contour(read(name))
    if name in ('leste','oeste'):
        ratio = texture(read(name), name == 'oeste')
        check(ratio <= .35, name + ': textura')
        print(f'{name}: {ratio:.1%} dos pares com diferença abaixo de 4')

pose = read('leste')
for k,dy in enumerate([0,1,2,1,0,1,2,1]):
    east, south = [read(f'andar/{n}_{k}') for n in ('leste','sul')]
    contour(east)
    check(east.transpose(Image.Transpose.TRANSPOSE).tobytes() == south.tobytes(), f'Sul {k}')
    for x,y,X,Y in [(20,34,37,49),(42,33,62,46)]:
        check(pose.crop((x,y,X,Y)).tobytes() == east.crop((x,y+dy,X,Y+dy)).tobytes(), f'Balanço {k}')
    for center,phase in [(49,k),(31,(k+4)%8)]:
        x = center + [-4,-2,0,2,4,2,0,-2][phase]
        y = 62 - [0,1,2,1,0,0,0,0][phase]
        check(all(east.getpixel((u,y)) == (23,20,24,255) for u in range(x-2,x+3)),f'Pé {center}, quadro {k}')
        check(east.getpixel((x,y+1)) == (0,0,0,255), f'Apoio {k}')
print('Andar: transposição, balanço e apoios próximos OK')
for ms in (80,50,30):
    with Image.open(ROOT / f'Andar-{ms}ms.gif') as gif:
        check(gif.n_frames == 8 and gif.info['loop'] == 0, 'Ciclo')
        for k in range(8):
            gif.seek(k)
            check(gif.info['duration'] == ms, 'Tempo do quadro')
        print(f'GIF {ms} ms: 8 quadros OK')
