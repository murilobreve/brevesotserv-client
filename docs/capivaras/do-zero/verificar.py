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
gold = {(245, 206, 103, 255), (184, 121, 38, 255), (117, 67, 18, 255)}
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
