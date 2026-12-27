# where each sticker goes on a car, as a mask over its block-out
import os
from layers import *
HERE=os.path.dirname(os.path.abspath(__file__))
_w={}
def tex(n,k):
    if (n,k) not in _w: _w[n,k]=(np.asarray(Image.open(os.path.join(HERE,'stickers','%s_%s.png')%(n,k)).convert('L'))<128).astype(np.float32)
    return _w[n,k]
def pic(t,x,y): # x,y in 0..1
    h,w=t.shape; return t[np.clip((y*h).astype(int),0,h-1),np.clip((x*w).astype(int),0,w-1)]
def mask(nome,g,c):
    u=g['u']/c.L; v=g['v']; W=11.6; top=g['nz']>.42; z=g['z']; ht=float(np.max([p for _,p in c.deck]))
    if nome=='faixa': q=(np.abs(v)>1.3)&(np.abs(v)<4.3)&(top|(np.abs(g['nx'])+np.abs(g['ny'])>0)&(np.abs(v)<4.3))&(z<(ht+1 if getattr(c,'bare_roof',0) else 99)) # the Opala SS: on the bonnet and the boot only
    elif nome=='lateral': q=(~top)&(((z>4.2)&(z<5.4))|((z>6.0)&(z<8.6)))
    else: q=np.where(top,pic(tex(nome,'top'),u,.5+v/(2*W)),pic(tex(nome,'side'),u,1-(z-1.6)/(ht-1.6)))>.5
    return (q&g['m']).astype(np.float32)
def stick(L,nome,c):
    q=mask(nome,L['g'],c)*L['paint']; return np.clip(box(q)/np.maximum(box(L['paint'].astype(np.float32)),1e-4),0,1)
