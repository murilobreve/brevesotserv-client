# painting + block-out -> native layers (72 x 72 cells): fixed colour, paint weight/shade, rim weight/shade
import numpy as np, fleet
from PIL import Image
from scipy import ndimage as nd
from mold import *
from guide import CELL,S
import os
SIZE=float(os.environ.get('CAR_SIZE','.86')) # the cars beside their rider (the owner, 2026-12-28: they were too big); the paintings are at 1
C0={d:(CELL/2+5.5,CELL/2+4.5) for d in 'NESW'}
_g={}
def guia(nm,op):
    if (nm,op) not in _g:
        c=getattr(fleet,nm)(op); c._p=c.points(); _g[nm,op]=(c,{d:render(c,d,S,CELL,C0[d],SIZE) for d in 'NESW'})
    return _g[nm,op]
def box(a):
    h,w=a.shape[:2]; return a.reshape(h//S,S,w//S,S,*a.shape[2:]).mean((1,3))
def cell(path,k):
    im=Image.open(path).convert('RGBA'); N=CELL*S
    if im.size!=(2*N,2*N): im=im.resize((2*N,2*N),Image.LANCZOS)
    a=np.asarray(im).astype(np.float32)[(k//2)*N:(k//2+1)*N,(k%2)*N:(k%2+1)*N].copy()
    r,g,b,al=a[...,0],a[...,1],a[...,2],a[...,3]
    bg=(al<128)|((r>135)&(b>135)&(g<105)&(np.abs(r-b)<70))
    lab,n=nd.label(~bg); s=nd.sum(~bg,lab,range(1,n+1)); m=np.isin(lab,1+np.nonzero(s>200)[0])
    # magenta fringe next to the background counts as outline
    ring=m&nd.binary_dilation(~m,iterations=5); fr=ring&(np.minimum(r,b)-g>18); a[fr,:3]=np.stack([g[fr]]*3,-1)*.6
    return a[...,:3]/255,m
def register(m,g):
    # scale and shift the painting so that its box is the block-out's (with its outline)
    gm=nd.binary_dilation(g['m'],iterations=6); f=lambda q:(np.nonzero(q.any(0))[0][[0,-1]],np.nonzero(q.any(1))[0][[0,-1]])
    (ax,ay),(bx,by)=f(m),f(gm)
    sx=(ax[1]-ax[0])/(bx[1]-bx[0]); sy=(ay[1]-ay[0])/(by[1]-by[0])
    return sx,sy,ax[0]-bx[0]*sx,ay[0]-by[0]*sy
def warp(a,t,order=1):
    sx,sy,ox,oy=t; h,w=a.shape[:2]; yy,xx=np.mgrid[0:h,0:w]; co=[yy*sy+oy,xx*sx+ox]
    if a.ndim==2: return nd.map_coordinates(a,co,order=order,mode='nearest')
    return np.stack([nd.map_coordinates(a[...,k],co,order=order,mode='nearest') for k in range(a.shape[2])],-1)
LUM=np.array([.2126,.7152,.0722])
def norm(lum,q,to=.5):
    # the sheet's middle tone of the paint goes to the same place in every car
    md=np.median(lum[q]); return np.clip(lum*to/md,0,1)
def layers(path,nm,op,d):
    k='NESW'.index(d); a,m=cell(path,k); c,G=guia(nm,op); g=G[d]
    t=register(m,g); a=warp(a,t); m=warp(m.astype(np.float32),t)>.5
    r,gg,b=a[...,0],a[...,1],a[...,2]; mx=a.max(-1); mn=a.min(-1); sat=(mx-mn)/np.maximum(mx,1e-3)
    with np.errstate(all='ignore'):
        hue=np.where(mx==mn,0,np.where(mx==r,((gg-b)/(mx-mn+1e-6))%6,np.where(mx==gg,(b-r)/(mx-mn+1e-6)+2,(r-gg)/(mx-mn+1e-6)+4)))*60
    paint=m&(hue>70)&(hue<158)&(sat>.22)
    rim=m&(hue>=158)&(hue<200)&(sat>.28)&(mx>.2)&nd.binary_dilation((g['id']==RIM)|(g['id']==TYRE) if c.hidden else g['id']==RIM,iterations=26 if c.hidden else 8)
    # what is left of the key colour round the wheels is only a grey
    left=m&~paint&~rim&(np.minimum(gg,b)-r>.04)&nd.binary_dilation((g['id']==RIM)|(g['id']==TYRE),iterations=14); a=np.where(left[...,None],r[...,None],a)
    lum=a@LUM; lum=np.where(paint,norm(lum,paint),lum)
    return dict(a=a,m=m,paint=paint,rim=rim,lum=lum,g=g)
def sharpen(x,w,amt):
    bl=nd.gaussian_filter(x*w,.8)/np.maximum(nd.gaussian_filter(w,.8),1e-3); return np.clip(x+amt*(x-bl),0,1)
def native(L,amt=.7):
    m=L['m'].astype(np.float32); al=box(m)
    P_=box(L['paint'].astype(np.float32)); R=box(L['rim'].astype(np.float32)); 
    sp=box(L['paint']*L['lum'])/np.maximum(P_,1e-4); sr=box(L['rim']*L['lum'])/np.maximum(R,1e-4)
    o=(L['m']&~L['paint']&~L['rim']).astype(np.float32); O=box(o); fx=box(L['a']*o[...,None])/np.maximum(O,1e-4)[...,None]
    tot=np.maximum(P_+R+O,1e-4); P_,R,O=P_/tot,R/tot,O/tot
    sp=sharpen(sp,P_+1e-3,amt); sr=sharpen(sr,R+1e-3,amt); fx=np.stack([sharpen(fx[...,k],O+1e-3,amt) for k in range(3)],-1)
    return dict(al=al>.5,P=P_,R=R,O=O,sp=sp,sr=sr,fx=fx)
MID=.5; TOP=.90
def ramp(s,c,hi=(1,1,1),gam=1.0,mid=MID):
    c=np.array(c,float)/255; hi=np.array(hi,float); s=np.asarray(s)[...,None]
    lo=c*np.clip(s/mid,0,1)**gam; q=np.clip((s-mid)/(TOP-mid),0,1)
    return np.where(s<mid,lo,c+(hi-c)*q**1.25*.8)
def compose(n,paint,rim,sticker=None):
    pt=paint(n['sp']) if callable(paint) else ramp(n['sp'],paint)
    if sticker is not None: q,cor=sticker; pt=pt*(1-q[...,None])+ramp(n['sp'],cor)*q[...,None]
    out=n['O'][...,None]*n['fx']+n['P'][...,None]*pt+n['R'][...,None]*(ramp(n['sr'],rim,mid=.5))
    # the outline: what touches the air goes black
    al=n['al']; edge=al&~nd.binary_erosion(np.pad(al,1),structure=np.ones((3,3))*[[0,1,0],[1,1,1],[0,1,0]])[1:-1,1:-1]
    out=np.where(edge[...,None],out*.25,out)
    o=np.zeros(al.shape+(4,),np.uint8); o[...,:3]=(np.clip(out,0,1)*255).round(); o[...,3]=al*255; o[~al]=0
    return o
