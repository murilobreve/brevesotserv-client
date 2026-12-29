"""The founders' capybara: art/capivara in gold, with a purple cloth, a dark saddle and a crown.
  python3 draw_founder_capybara.py art/capivara art/capivara_fundador
then build_mounts.py ... --late-mounts 2939 (needs numpy, scipy, pillow).
"""
import colorsys, glob, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as nd
from scipy.spatial import Delaunay
src, dst = sys.argv[1], sys.argv[2]
os.makedirs(dst, exist_ok=True)
hexa = lambda s: np.array([int(s[i:i+2], 16) for i in (0, 2, 4)], float)
def ramp(stops):
    pos = [p for p, _ in stops]; cor = np.array([hexa(c) for _, c in stops])
    return lambda v: np.stack([np.interp(v, pos, cor[:, k]) for k in range(3)], -1)
PELO = ramp([(.10, '2a1604'), (.24, '6b3a08'), (.36, 'a5640c'), (.50, 'cf8412'), (.64, 'efae22'), (.78, 'ffd24a'), (.92, 'ffeb9a')])
MANTA = ramp([(.10, '170a2c'), (.22, '341560'), (.32, '55249a'), (.45, '7c42cf'), (.65, 'b184f2')])
SELA = ramp([(.10, '14101c'), (.25, '2c2238'), (.40, '473856'), (.60, '6d5a80')])
FRISO = ramp([(.15, '4d4a63'), (.55, 'a9a8c4'), (.80, 'e8e8f8'), (1., 'ffffff')])
def tipo(a):
    rgb = a[..., :3] / 255.; v = rgb.max(-1); mn = rgb.min(-1); s = np.where(v > 0, (v - mn) / np.maximum(v, 1e-6), 0)
    h = np.array([[colorsys.rgb_to_hsv(*p)[0] * 360 for p in l] for l in rgb]); al = a[..., 3] > 0
    linha = al & (v < .16); manta = al & ~linha & (h > 70) & (h < 180) & (s > .2); friso = al & ~linha & (h >= 32) & (h < 60) & (v > .55)
    # a sela: o que o friso cerca (o maior anel) e a cinta entre os verdes
    grupos, n = nd.label(friso, np.ones((3, 3)))
    maior = 1 + np.argmax([(grupos == i + 1).sum() for i in range(n)]); fundo = np.nonzero(grupos == maior)[0].max()
    aro = np.isin(grupos, [i + 1 for i in range(n) if np.nonzero(grupos == i + 1)[0].mean() <= fundo])
    ys, xs = np.nonzero(aro); tri = Delaunay(np.stack([ys, xs], 1)); g = np.stack(np.mgrid[0:64, 0:64], -1)
    marrom = al & ~linha & ~manta & ~friso
    dentro = (tri.find_simplex(g.reshape(-1, 2)) >= 0).reshape(64, 64) & marrom & (v < .56)
    for y in range(64):  # a cinta: marrom com a manta dos dois lados
        m = np.where(manta[y])[0]
        for x in np.where(marrom[y])[0]:
            if ((m < x) & (m > x - 8)).any() and ((m > x) & (m < x + 8)).any(): dentro[y, x] = True
    return v, s, linha, manta, friso, dentro, al
def pinta(a):
    v, s, linha, manta, friso, sela, al = tipo(a); o = a.copy().astype(float)
    pata = al & ~linha & ~manta & ~friso & ~sela & (s < .36)
    pelo = al & ~linha & ~manta & ~friso & ~sela & ~pata
    o[pelo, :3] = PELO(v[pelo]); o[manta, :3] = MANTA(v[manta] * 1.15); o[sela, :3] = SELA(v[sela]); o[friso, :3] = FRISO(v[friso])
    o[pata, :3] = PELO(np.clip(v[pata] * .85, 0, 1)) * .55 + a[pata, :3] * .45
    return np.clip(np.round(o), 0, 255).astype(np.uint8)
# coroa: k contorno, o ouro escuro, O ouro, Y brilho, r rubi
COR = {'k': '1a0d02', 'o': 'b86f0a', 'O': 'ffc62e', 'Y': 'fff3a6', 'r': 'e0203c', 'R': 'ff7d8a'}
C = {'sul': ["k..kk..k", "Yk.OO.kO", "OOkYYkOO", "oOOYOOOo", "oOrOOROo", "kkkkkkkk"],
     'leste': ["k..kk..k", "Yk.OO.kO", "OOkYYkOO", "oOOYOOOo", "oOOrOOOo", "kkkkkkkk"]}
C['norte'] = C['sul']; C['oeste'] = C['leste']
# canto de cima da coroa no quadro parado, por direcao
POS = {'sul': (38, 37), 'leste': (48, 32), 'norte': (43, 10), 'oeste': (19, 32)}
if len(sys.argv) > 3: POS.update(eval(sys.argv[3]))
CAB = {'sul': (34, 42, 50, 62), 'leste': (47, 35, 64, 51), 'norte': (44, 14, 56, 25), 'oeste': (12, 35, 29, 51)}
def desvio(base, q, d):
    x0, y0, x1, y1 = CAB[d]; p = base[y0:y1, x0:x1].astype(int); m = p[..., 3] > 0; best = None
    for dy in range(-3, 4):
        for dx in range(-3, 4):
            w = np.zeros_like(p); ys, xs = max(0, y0 + dy), max(0, x0 + dx); r = q[ys:y1 + dy, xs:x1 + dx]; w[ys - y0 - dy:ys - y0 - dy + r.shape[0], xs - x0 - dx:xs - x0 - dx + r.shape[1]] = r
            e = np.abs(w - p)[m].mean() + .01 * (abs(dx) + abs(dy))
            if best is None or e < best[0]: best = (e, dx, dy)
    return best
for d in ('sul', 'leste', 'norte', 'oeste'):
    base = np.array(Image.open(f'{src}/{d}.png').convert('RGBA'))
    for t in [''] + [f'_{i}' for i in range(8)]:
        a = np.array(Image.open(f'{src}/{d}{t}.png').convert('RGBA')); e, dx, dy = desvio(base, a, d); o = pinta(a)
        x, y = POS[d][0] + dx, POS[d][1] + dy
        for j, l in enumerate(C[d]):
            for i, c in enumerate(l):
                if c in COR and 0 <= y + j < 64 and 0 <= x + i < 64: o[y + j, x + i] = [*hexa(COR[c]), 255]
        Image.fromarray(o).save(f'{dst}/{d}{t}.png')
        if t in ('', '_2', '_6'): print(d, t, 'desvio', dx, dy, round(e, 1))
