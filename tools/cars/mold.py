# A car as parametric surfaces, seen in Tibia's oblique view (ground flat, height up and left).
# units: final pixels. x forward 0..L, y to the car's right (+), z up.
import numpy as np
from PIL import Image
K=0.55
PAINT,GLASS,RIM,TYRE,BLACK,LAMP,TAIL,AMBER,CHROME,SEAT,DARK,PLATE,PAINT2,STEER,WOOD=range(1,16)
COL={PAINT:(60,185,60),GLASS:(52,72,98),RIM:(60,205,215),TYRE:(34,34,38),BLACK:(44,45,50),LAMP:(250,248,225),TAIL:(215,30,25),AMBER:(250,150,30),CHROME:(190,195,202),SEAT:(92,60,38),DARK:(20,21,25),PLATE:(225,225,220),PAINT2:(236,236,230),STEER:(30,30,32),WOOD:(240,130,20)}
def sq(e,n=240):
    # samples of a superellipse quarter, dense along both axes: fractions (y from 1 to 0, z from 0 to 1)
    y=np.linspace(1,0,n); z=np.linspace(0,1,n); y2=(1-z**e)**(1/e)
    ys=np.sort(np.concatenate([y,y2]))[::-1]; return ys,(1-np.clip(ys,0,1)**e)**(1/e)
def P(pts,x,smooth=True):
    xs,ys=zip(*pts); x=np.asarray(x,float)
    if not smooth or len(pts)<3: return np.interp(x,xs,ys)
    from scipy.interpolate import PchipInterpolator
    return PchipInterpolator(xs,ys,extrapolate=False)(np.clip(x,xs[0],xs[-1]))
class Car:
    def __init__(s,**a): s.hidden=False; s.__dict__.update(a); s.pts=[]
    def add(s,x,y,z,i,flat=False):
        x,y,z=np.broadcast_arrays(np.asarray(x,float),np.asarray(y,float),np.asarray(z,float)); i=np.broadcast_to(np.asarray(i),x.shape)
        # normal from the grid
        def d(a): return np.gradient(a,axis=0),np.gradient(a,axis=1)
        (xu,xv),(yu,yv),(zu,zv)=d(x),d(y),d(z)
        n=np.stack([yu*zv-zu*yv,zu*xv-xu*zv,xu*yv-yu*xv],-1); l=np.linalg.norm(n,axis=-1,keepdims=True); n=n/np.maximum(l,1e-9)
        c=np.array([s.L/2,0,s.zmid]); out=((x-c[0])*n[...,0]*.3+(y)*n[...,1]+(z-c[2])*n[...,2])<0
        n=np.where(out[...,None],-n,n)
        s.pts.append((x.ravel(),y.ravel(),z.ravel(),n.reshape(-1,3),i.ravel()))
    def box(s,x0,x1,y0,y1,z0,z1,i,both=False):
        for sg in ((1,-1) if both else (1,)):
            a,b=(y0,y1) if sg==1 else (-y1,-y0)
            q=lambda p,r: np.linspace(p,r,max(2,int(abs(r-p)*10)+2))
            for zc in (z0,z1): X,Y=np.meshgrid(q(x0,x1),q(a,b),indexing='ij'); s.face(X,Y,np.full_like(X,zc),(0,0,1 if zc==z1 else -1),i)
            for yc in (a,b): X,Z=np.meshgrid(q(x0,x1),q(z0,z1),indexing='ij'); s.face(X,np.full_like(X,yc),Z,(0,1 if yc==b else -1,0),i)
            for xc in (x0,x1): Y,Z=np.meshgrid(q(a,b),q(z0,z1),indexing='ij'); s.face(np.full_like(Y,xc),Y,Z,(1 if xc==x1 else -1,0,0),i)
    def face(s,X,Y,Z,n,i): s.pts.append((X.ravel(),Y.ravel(),Z.ravel(),np.tile(np.array(n,float),(X.size,1)),np.broadcast_to(np.asarray(i),X.shape).ravel()))
    def ball(s,c,r,i,both=False,top=None):
        for sg in ((1,-1) if both else (1,)):
            u,v=np.meshgrid(np.linspace(0,np.pi,int(max(r)*40)+8),np.linspace(0,2*np.pi,int(max(r)*80)+8),indexing='ij')
            nx,ny,nz=np.sin(u)*np.cos(v),np.sin(u)*np.sin(v),np.cos(u)
            X,Y,Z=c[0]+r[0]*nx,sg*c[1]+r[1]*ny,c[2]+r[2]*nz
            n=np.stack([nx/r[0],ny/r[1],nz/r[2]],-1); n/=np.linalg.norm(n,axis=-1,keepdims=True)
            s.pts.append((X.ravel(),Y.ravel(),Z.ravel(),n.reshape(-1,3),np.full(X.size,i)))
    def wheels(s,R=4.6,xs=None,w=3.4,out=0.35,rim=0.64):
        s.R=R; s.xw=xs; s.out=out
        for x in xs:
            hw=float(P(s.plan,x))
            for sg in (1,-1):
                n0=len(s.pts)
                r,t=np.meshgrid(np.linspace(0,R,60),np.linspace(0,2*np.pi,260),indexing='ij')
                i=np.where(r<R*rim,RIM,TYRE)
                s.face(x+r*np.cos(t),np.full_like(r,sg*(hw+out)),R-.3+r*np.sin(t),(0,sg,0),i)
                yy,t=np.meshgrid(np.linspace(hw+out-w,hw+out,30),np.linspace(0,2*np.pi,260),indexing='ij')
                n=np.stack([np.cos(t),0*t,np.sin(t)],-1)
                s.pts.append(((x+R*np.cos(t)).ravel(),(sg*yy).ravel(),(R-.3+R*np.sin(t)).ravel(),n.reshape(-1,3),np.full(t.size,TYRE)))
                for j in range(n0,len(s.pts)): # no wheel higher than the fender over it
                    q=s.pts[j]; k=q[2]<P(s.deck,np.clip(q[0],0,s.L))-1.6; s.pts[j]=tuple(a[k] for a in q)
    def body(s,mark=None):
        # section: sill -> side -> shoulder -> deck centre. a superellipse corner between the side and the deck
        L=s.L; xs=np.linspace(0,L,int(L*11)); e=s.edge; qy,qz=sq(e); nl=130; t=np.arange(nl+len(qy))
        X,T=np.meshgrid(xs,t,indexing='ij')
        hw=P(s.plan,X); zd=P(s.deck,X); zs=P(s.sill,X); 
        e=s.edge # how square the shoulder is (2 round, 6 square)
        # lower half: from the sill straight up (with tuck), upper half: superellipse from side to centre
        zb=zs+(zd-zs)*s.waist
        lo=T<nl; u=np.clip(T-nl,0,None)
        Yu=hw*qy[u]; Zu=zb+(zd-zb)*qz[u]
        q=np.clip(T/(nl-1),0,1); Yl=hw*(s.tuck+(1-s.tuck)*np.sin(q*np.pi/2)); Zl=zs+(zb-zs)*q
        Y=np.where(lo,Yl,Yu); Z=np.where(lo,Zl,Zu)
        for sg in (1,-1):
            I=np.full(X.shape,PAINT)
            for x in s.xw:
                rr=np.hypot(X-x,Z-(s.R-.3)); I=np.where((rr<s.R+.75)&(Y>hw*.8),DARK,I)
            if mark: I=mark(s,X,sg*Y,Z,I)
            s.add(X,sg*Y,Z,I)
        # the ends
        for xe in (0,L):
            hwe,zde,zse=float(P(s.plan,xe)),float(P(s.deck,xe)),float(P(s.sill,xe)); zbe=zse+(zde-zse)*s.waist
            yy,qq=np.meshgrid(np.linspace(-1,1,320),np.linspace(0,1,160),indexing='ij')
            ztop=zbe+(zde-zbe)*(1-np.abs(yy)**e)**(1/e); zz=zse+(ztop-zse)*qq
            X=np.full_like(yy,float(xe)); I=np.full(X.shape,PAINT)
            if mark: I=mark(s,X,yy*hwe,zz,I)
            s.face(X,yy*hwe,zz,(1 if xe else -1,0,0),I)
    def cabin(s,open=False):
        # side profile roof(x) over [xa..xd]: windshield xb..xa(front), roof xc..xb, rear window xd..xc
        c=s.cab; x0,x1,x2,x3=c['x'] # rear base, roof rear, roof front, windshield base
        H=c['h']; wb,wt=c['wb'],c['wt']; pil=c.get('pil',[]); e=c.get('edge',5)
        belt=lambda x:P(s.deck,x)-c.get('sink',.6)
        if open: return s.opencabin(belt)
        qy,qz=sq(e); xs=np.linspace(x0,x3,int((x3-x0)*14)); t=np.arange(len(qy)); X,T=np.meshgrid(xs,t,indexing='ij')
        prof=c.get('prof') or [(x0,0),(x1,1),(x2,1),(x3,0)]
        # stations evenly spaced along the profile, not along x: a steep window has no holes
        xf=np.linspace(x0,x3,4000); zf=belt(xf)+(H-belt(xf))*P(prof,xf,c.get('soft',False)); al=np.concatenate([[0],np.cumsum(np.hypot(np.diff(xf),np.diff(zf)))])
        xs=np.interp(np.linspace(0,al[-1],int(al[-1]*16)),al,xf); X,T=np.meshgrid(xs,t,indexing='ij')
        zr=belt(X)+(H-belt(X))*P(prof,X,c.get('soft',False)); zb=belt(X)
        f=np.clip((zr-zb)/(H-zb),0,1); 
        we=np.interp(X,[x0,x1,x2,x3],[c.get('wr',wb),wb,wb,c.get('wf',wb)])
        wtop=we+(wt-we)*f
        Y=wtop*qy[T]; Z=zb+(zr-zb)*qz[T]
        yside=we+(wt-we)*np.clip((Z-zb)/np.maximum(H-zb,1e-3),0,1); side=qy[T]>.93
        Y=np.where(side,yside,Y)
        I=np.full(X.shape,PAINT)
        fr=c.get('frame',1.0)
        # windshield / rear window on the slopes
        ws=(~side)&(X>x2+.3)&(X<x3-.2)&(Y<wtop-fr); rw=(~side)&(X>x0+.6)&(X<x1-.3)&(Y<wtop-fr)
        I=np.where(ws|rw,GLASS,I)
        sw=side&(Z>zb+c.get('low',.9))&(Z<zr-fr)&(X>c.get('sx0',x0+2))&(X<c.get('sx1',x3-2))
        for p in pil: sw&=~((X>p)&(X<p+c.get('pw',1.0)))
        I=np.where(sw,GLASS,I)
        if 'mark' in c: I=c['mark'](s,X,Y,Z,I)
        for sg in (1,-1): s.add(X,sg*Y,Z,I)
    def opencabin(s,belt):
        c=s.cab; x0,x1,x2,x3=c['x']; H=c['h']; wb,wt=c['wb'],c['wt']
        a0,a1=c.get('tub',(x0+4,x2+1.5)); fl=c.get('floor',4.5)
        s.tub=(a0,a1,c.get('tubw',wb-1.0),fl)
        # the windshield: a frame of the body's paint around the glass
        xs=np.linspace(x2+.4,x3,260); T=np.linspace(-1,1,300); X,TT=np.meshgrid(xs,T,indexing='ij')
        f=(x3-X)/(x3-x2); zb=belt(X); Z=zb+(c.get('wsh',H*.93)-zb)*f; w=c.get('wf',wb)+(wt-c.get('wf',wb))*f
        I=np.where((np.abs(TT)*w>w-1.0)|(f>.86),PAINT,GLASS); s.add(X,TT*w,Z,I)
        # seats and wheel
        for y in (-wb*.46,wb*.46):
            sx=c.get('seat',a0+3.5); hw=wb*.36
            s.box(sx,sx+5,y-hw,y+hw,fl,fl+2.2,SEAT); s.box(sx-1.6,sx,y-hw,y+hw,fl,fl+8.0,SEAT); s.box(sx-1.4,sx-.2,y-hw*.55,y+hw*.55,fl+8,fl+10.4,SEAT)
        t=np.linspace(0,2*np.pi,200); r,t=np.meshgrid(np.linspace(1.9,2.7,12),t,indexing='ij')
        s.face(a1-1.2-.45*r*np.sin(t),-wb*.46+r*np.cos(t),fl+5.5+.9*r*np.sin(t),(-.9,0,.4),STEER)
    def points(s):
        P_=[np.concatenate([p[k] for p in s.pts]) for k in range(5)]
        if getattr(s,'tub',None): # carve the cabin's hole out of the body, and give it walls and a floor
            a0,a1,w,fl=s.tub; x,y,z,n,i=P_
            q=(np.abs((x-(a0+a1)/2)/((a1-a0)/2))**6+np.abs(y/w)**6)<1
            keep=~(q&((i==PAINT)|(i==PAINT2))&(n[:,2]>.35)&(z>fl+1)&(z<P(s.deck,np.clip(x,0,s.L))+.3))
            P_=[p[keep] for p in P_]
            t=np.linspace(0,2*np.pi,900); X0=(a0+a1)/2+(a1-a0)/2*np.sign(np.cos(t))*np.abs(np.cos(t))**(1/3); Y0=w*np.sign(np.sin(t))*np.abs(np.sin(t))**(1/3)
            q=np.linspace(0,1,90); Zt=P(s.deck,np.clip(X0,0,s.L))-.4
            X,Q=np.meshgrid(X0,q,indexing='ij'); Y=np.tile(Y0[:,None],(1,90)); Z=fl+(Zt[:,None]-fl)*Q
            wall=(X.ravel(),Y.ravel(),Z.ravel(),np.tile([0,0,.4],(X.size,1)),np.full(X.size,BLACK))
            gx,gy=np.meshgrid(np.linspace(a0,a1,400),np.linspace(-w,w,300),indexing='ij'); m=(np.abs((gx-(a0+a1)/2)/((a1-a0)/2))**6+np.abs(gy/w)**6)<1
            fl_=(gx[m],gy[m],np.full(m.sum(),fl),np.tile([0,0,1.],(m.sum(),1)),np.full(m.sum(),DARK))
            P_=[np.concatenate([a,b,c]) for a,b,c in zip(P_,wall,fl_)]
        return P_
def turn(x,y,d): # car forward x, right y  ->  world X east, Y south
    return {'E':(x,y),'W':(-x,-y),'S':(-y,x),'N':(y,-x)}[d]
def render(car,d,S=8,cell=64,centre=None,size=1):
    """-> dict of arrays (cell*S)^2: id, z, u (x along the car), v (y), n; the car's middle on the ground at `centre`"""
    x,y,z,n,i=car._p if hasattr(car,'_p') else car.points(); car._p=(x,y,z,n,i)
    X,Y=turn(x-car.L/2,y,d); cx,cy=centre or (cell/2+5,cell/2+5)
    sx=((cx+(X-K*z)*size)*S).astype(int); sy=((cy+(Y-K*z)*size)*S).astype(int); N=cell*S
    ok=(sx>=0)&(sx<N)&(sy>=0)&(sy<N); idx=(sy*N+sx)[ok]
    zz=z[ok]; o=np.argsort(zz,kind='stable'); idx=idx[o]; src=np.nonzero(ok)[0][o]
    win=np.full(N*N,-1); win[idx]=src
    w=win.reshape(N,N)
    # close pin holes
    from scipy import ndimage as nd
    hole=(w<0)&nd.binary_closing(np.pad(w>=0,4),iterations=2)[4:-4,4:-4]
    if hole.any():
        ii=nd.distance_transform_edt(w<0,return_distances=False,return_indices=True); w=np.where(hole,w[ii[0],ii[1]],w)
    m=w>=0; g=lambda a: np.where(m,a[w],0)
    nx,ny=turn(n[:,0],n[:,1],d)
    return dict(m=m,id=g(i),z=g(z),u=g(x),v=g(y),nx=g(nx),ny=g(ny),nz=g(n[:,2]))
def shade(b,bg=(255,0,255),ids=COL):
    from scipy import ndimage as nd
    Lgt=np.array([-.45,.10,.89]); Lgt/=np.linalg.norm(Lgt)
    li=np.clip(b['nx']*Lgt[0]+b['ny']*Lgt[1]+b['nz']*Lgt[2],0,1); vis=.42+.62*li
    im=np.zeros(b['m'].shape+(3,)); im[:]=bg
    for k,c in ids.items(): q=b['m']&(b['id']==k); im[q]=np.clip(np.array(c)[None]*vis[q][:,None]*1.05,0,255)
    # lines where parts meet and where one stands before another
    z=np.where(b['m'],b['z'],-9); S=b['m'].shape[0]//64; e=np.zeros(b['m'].shape,bool)
    for ax in (0,1):
        dz=np.abs(np.diff(z,axis=ax))>1.6; di=np.diff(np.where(b['m'],b['id'],0),axis=ax)!=0
        sl=[slice(None)]*2; sl[ax]=slice(0,-1); e[tuple(sl)]|=dz|di
    e=nd.binary_dilation(e,iterations=max(1,S//5)); im[e&b['m']]*=.35
    out=nd.binary_dilation(b['m'],iterations=max(2,S*3//4))&~b['m']; im[out]=0
    return im.astype(np.uint8)
def sheet(car,S=8,cell=64,centre=None):
    N=cell*S; o=np.zeros((2*N,2*N,3),np.uint8)
    for k,d in enumerate('NESW'): o[(k//2)*N:(k//2+1)*N,(k%2)*N:(k%2+1)*N]=shade(render(car,d,S,cell,centre[d] if centre else None))
    return Image.fromarray(o)
