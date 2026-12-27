# the client's dresser, the same sums (src/client/carskins.cpp): dresses a sheet here
import numpy as np
from PIL import Image
W=96
def hx(h): return tuple(int(h[i:i+2],16) for i in (0,2,4))
def lut(stops): # evenly spaced stops -> 256 x 3
    a=np.array([hx(x) for x in stops],float); x=np.linspace(0,1,len(a)); q=np.arange(256)/255; return np.stack([np.interp(q,x,a[:,k]) for k in range(3)],-1)
def tinta(h,brilho=None,piso=0.0): # a plain paint: black, the colour in the middle, its highlight at .9
    c=np.array(hx(h),float); o=[]; brilho=.38+.5*(c@[.3,.59,.11])/255 if brilho is None else brilho
    for i in range(11):
        s=i/10; v=c*(piso+(1-piso)*min(1,s/.5)) if s<=.5 else c+(255-c)*min(1,(s-.5)/.4)**1.25*brilho; o.append('%02x%02x%02x'%tuple(int(round(min(255,q))) for q in v))
    return o
def veste(sh,col,paint,rim,st=None,stc=None,wall=None,neon=None,spin=0):
    a=sh.astype(np.float32)/255; c=lambda r:a[r*W:(r+1)*W,col*W:(col+1)*W]
    f=c(0); m1=c(1); m2=c(2); m3=c(3); al=f[...,3]>.5; P,sp,R=m1[...,0:1],m1[...,1],m1[...,2:3]; O=np.clip(1-P-R,0,1); i=(sp*255).round().astype(int)
    pt=paint[i]
    if st: q=c(4+(st-1)//3)[...,(st-1)%3][...,None]; pt=pt*(1-q)+stc[i]*q
    sr=m2[...,spin]; rc=rim[(sr*255).round().astype(int)]; out=O*f[...,:3]*255+P*pt+R*rc
    if wall is not None: w=c(8)[...,0:1]*(1-m3[...,2:3]); out=out*(1-w)+np.array(wall,float)*w*.92
    out=out*(1-.75*m3[...,2:3]); o=np.zeros((W,W,4),np.uint8); o[...,:3]=np.clip(out,0,255).round(); o[...,3]=al*255; o[~al]=0
    fr=o.copy(); fr[m3[...,0]<.5]=0
    if neon is not None: g=m3[...,1]; o[~al,:3]=np.array(neon); o[...,3]=np.where(al,255,(g*255*.8).round()); o[o[...,3]==0]=0
    return o,fr
