# the four stills of a car as it leaves the factory, for the pack (tools/custom-assets/art/<car>, build_mounts.py)
#   python3 stills.py [car ...]     from anywhere
import os,re,sys
import numpy as np
from PIL import Image
from dress import *
ROOT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..')
t=open(os.path.join(ROOT,'modules','game_cars','cars.lua'),encoding='utf-8').read(); PAINTS=re.findall(r"^    \{ '[^']*', '[^']*', '([0-9a-f ,]+)'",t[t.index('Cars.paints'):t.index('Cars.stickers')],re.M)
# folder of the stills = (sheet, the factory's paint: its number in cars.lua)
K=dict(fusca=('fusca',14),uno=('uno',1),gol=('gol',5),brasilia=('brasilia',9),kwid=('kwid',12),kombi=('kombi',13),opala=('opala',6),m3=('m3',2),supra=('supra',8),skyline=('skyline',15),nove11=('911',4),touro=('lambo',11),f40=('f40',5))
ST=dict(opala=(1,'22232a'),m3=(7,'1f49c4')); S=dict(leste=1,norte=0,oeste=3,sul=2)
def make(n,d):
    f,p=K[n]; sh=np.asarray(Image.open(os.path.join(ROOT,'data','cars','%s.png'%f))); st=ST.get(n); b,_=veste(sh,S[d],lut(tinta(PAINTS[p-1])),lut(tinta('b9c0c9')),st and st[0],st and lut(tinta(st[1])))
    im=Image.new('RGBA',(64,64)); im.paste(Image.fromarray(b),(-18,-25)); return im
if __name__=='__main__':
    for n in sys.argv[1:] or K:
        for d in S: make(n,d).save(os.path.join(ROOT,'tools','custom-assets','art',n,d+'.png'),optimize=True)
