"""Makes icons: fazer.py [--rapido] [NAME ...]   (no name: all of them)

big/NAME.png is the render (NAME_p.png: the thicker variant for 16 and 24 px), final/NAME{16,24,32,40}.png the icons.
--rapido: a quick look (320 px, few samples) in rapido/, or in the folder $SAIDA; big/ and final/ stay as they are.
"""
import sys, time, importlib, os, fcntl
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import base
from base import *

ICONS = {}
for g in ('grupo1', 'grupo2', 'grupo3', 'grupo4', 'grupo5', 'grupo6'):
    if os.path.exists(f'{HERE}/{g}.py'):
        m = importlib.import_module(g)
        ICONS.update(m.ICONS)

if __name__ == '__main__':
    args = sys.argv[1:]
    quick = '--rapido' in args
    out = (os.environ.get('SAIDA') or HERE + '/rapido') if quick else BIG
    os.makedirs(out, exist_ok=True)
    names = [a for a in args if not a.startswith('--')] or list(ICONS)
    turn_ = open(HERE + '/.vez', 'w')               # one render at a time, whoever asks: the machine is shared
    for nm in names:
        fcntl.flock(turn_, fcntl.LOCK_EX)
        fn, opt = ICONS[nm]
        t = time.time()
        for small in (False, True) if opt.get('small') else (False,):
            size, samples = (320, 40) if quick else (288, 64) if small else (420, 96)
            start(size, samples, **opt.get('camera', {}))
            studio(opt.get('studio', 1.0))
            fn(small)
            p = f"{out}/{nm}{'_p' if small else ''}.png"
            shoot(p)
        if not quick:
            deliver(nm, small=f'{BIG}/{nm}_p.png' if opt.get('small') else None, glow=opt.get('glow', 0), margin=opt.get('margin', .03), more=opt.get('sizes', ()))
            if opt.get('after'):
                opt['after']()
        print('feito', nm, round(time.time() - t, 1), 's', flush=True)
        fcntl.flock(turn_, fcntl.LOCK_UN)
        time.sleep(.3)
