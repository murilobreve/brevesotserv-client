#   python3 bake.py [car ...]    (all of them: half a minute; needs numpy, scipy, Pillow)
# painting + block-out -> data/cars/<car>.png, the sheet the client dresses. One 768 x 864 picture per car:
# 8 columns of 96 x 96 (closed N E S W, open N E S W), the rider's 64 x 64 frame at (16,16) of the cell.
# row 0: fixed colour + alpha | 1: paint weight, paint shade, rim weight | 2: rim shade still, turned, turned more
# row 3: over the rider, neon, outline | 4 to 7: stickers 1 to 12 | 8: tyre wall
from layers import *
import os
from masks import mask
HERE=os.path.dirname(os.path.abspath(__file__)); OUT=os.path.join(HERE,"..","..","data","cars"); NAME=dict(p911="911")
W,X0=96,16; SEAT={'E':(31,45),'W':(41,45),'S':(39,39),'N':(38,46)}
STICK=['faixa','lateral','saia','xadrez','numero','chamas','tribal','raio','camuflado','rachaduras','estrela','respingo']
def wheel(L,c,d,ang):
    """the painted rim turned by ang inside its own ellipse; the whole disc counts as rim"""
    g=L['g']; N=CELL*S; lum=L['lum']; out=lum.copy(); disc=np.zeros_like(L['m']); wall=np.zeros_like(L['m']); yy,xx=np.mgrid[0:N,0:N].astype(np.float32); sg={'E':1,'W':-1,'S':-1,'N':1}[d]
    ex=np.array(turn(1,0,d),float); A=np.stack([ex,[-K,-K]],1); Ai=np.linalg.inv(A)
    for x in c.xw:
        hw=float(P(c.plan,x)); X,Y=turn(x-c.L/2,sg*(hw+c.out),d); cz=c.R-.3
        ctr=np.array([C0[d][0]+(X-K*cz)*SIZE,C0[d][1]+(Y-K*cz)*SIZE])*S; q=np.stack([xx-ctr[0],yy-ctr[1]],-1)@Ai.T/S/SIZE; r=np.hypot(q[...,0],q[...,1])
        vis=(g['id']==RIM)|(g['id']==TYRE); vis=nd.binary_dilation(vis|(L['rim']&c.hidden),iterations=9 if c.hidden else 6)&L['m']&~L['paint']
        ds=(r<c.R*.70)&vis; disc|=ds; wall|=(r>c.R*.72)&(r<c.R*.88)&vis
        ca,sa=np.cos(ang),np.sin(ang); q2=np.stack([q[...,0]*ca-q[...,1]*sa,q[...,0]*sa+q[...,1]*ca],-1)@A.T*S*SIZE+ctr
        src=nd.map_coordinates(lum,[q2[...,1],q2[...,0]],order=1,mode='nearest'); out=np.where(ds,src,out)
    return out,disc,wall
def extra(n,g,c):
    u=g['u']/c.L; v=g['v']; top=g['nz']>.42; z=g['z']; ht=float(np.max([p for _,p in c.deck])); c0=getattr(c,'cab')['x']
    if n=='saia': return (z<ht*.62)&~top|((z<ht*.55))
    if n=='xadrez':
        q=((np.floor(g['u']/2.6)+np.floor((v+100*2.6)/2.6))%2==0); return q&top&(np.abs(v)<11)&((z>ht+1.5)|(u>c0[3]/c.L+.02))
    hx=(c0[3]+c.L)/2; doors=(c0[1]+c0[2])/2+1; hood=top&(z<=ht+1.5)&(u>.5); side=(~top)&(np.abs(g['nz'])<.42)
    if n=='numero': # a disc with a 7 cut out, on the hood and on the doors
        def disc(a,b,r):
            q=np.hypot(a,b)<r; a,b=a/r,b/r; return q&~((np.abs(a)<.42)&(b>.30)&(b<.60))&~((b<=.32)&(b>-.62)&(np.abs(a-(.24+.42*(b-.3)))<.17))
        return (hood&disc(-v,-(g['u']-hx),5.2))|(side&disc((g['u']-doors)*g['sg'],z-ht*.55,4.2))
    if n=='estrela':
        def star(a,b,r):
            t=(np.arctan2(a,b)+2*np.pi)%(2*np.pi/5); t=np.minimum(t,2*np.pi/5-t); h=np.hypot(a,b); R0,R1=r,r*.42
            # the edge from the point (angle 0) to the notch (angle 36)
            x0,y0=R0,0.; x1,y1=R1*np.cos(np.pi/5),R1*np.sin(np.pi/5); x,y=h*np.cos(t),h*np.sin(t); return (x1-x0)*(y-y0)-(y1-y0)*(x-x0)<0 if False else ((x1-x0)*(y-y0)-(y1-y0)*(x-x0))>0
        return (hood&star(-v,-(g['u']-hx),6.8))|(side&star((g['u']-doors)*g['sg'],z-ht*.5,5.4))
def cell_of(nm,op,d):
    L=layers(os.path.join(HERE,'painted','%s%s.webp'%(NAME.get(nm,nm),'_open' if op else '')),nm,bool(op),d); c,_=guia(nm,bool(op)); g=L['g']
    st,disc,wall=wheel(L,c,d,0); L['rim']=(L['rim']&~disc)|disc; L['paint']&=~disc
    # the rim's middle tone to the same place in every car
    if disc.any(): md=np.percentile(st[disc],60); f=.52/max(md,.05); L['lum']=np.where(L['rim'],np.clip(st*f,0,1),L['lum'])
    n=native(L); al=n['al']; R=n['R']
    sr=[n['sr']]
    for a in (24,48):
        s2,_,_=wheel(L,c,d,np.radians(a)); q=L['rim'].astype(np.float32); x=box(q*s2)/np.maximum(box(q),1e-4); sr.append(sharpen(x,R+1e-3,.7))
    edge=al&~nd.binary_erosion(np.pad(al,1),structure=[[0,1,0],[1,1,1],[0,1,0]])[1:-1,1:-1]
    sx=c.cab['seat']+2.5; wx,wy=turn(g['u']-sx,g['v'],d); near=(box(((wx+wy>1.5)&g['m']).astype(np.float32))>.5)&al if op else np.zeros_like(al)
    g['sg']={'E':1,'W':-1,'S':-1,'N':1}[d]; pb=box(L['paint'].astype(np.float32)); sk=[]
    for nome in STICK:
        q=extra(nome,g,c) if nome in ('saia','xadrez','numero','estrela') else mask(nome,g,c)>.5
        sk.append(np.clip(box((q&L['paint']).astype(np.float32))/np.maximum(pb,1e-4),0,1)*(pb>.02))
    # neon: the car's footprint on the ground, blurred
    N=CELL*S; yy,xx=np.mgrid[0:CELL*2,0:CELL*2]/2.0; inv={'E':(xx,yy),'W':(-xx,-yy),'S':(yy,-xx),'N':(-yy,xx)}
    a,b=(xx-C0[d][0])/SIZE,(yy-C0[d][1])/SIZE; u,v={'E':(a,b),'W':(-a,-b),'S':(b,-a),'N':(-b,a)}[d]; u=u+c.L/2
    foot=((u>1)&(u<c.L-1)&(np.abs(v)<P(c.plan,np.clip(u,0,c.L))+.5)).astype(np.float32); ne=np.clip(1-(nd.distance_transform_edt(foot<=0)/2-1.5)/8.5,0,1)**1.7; ne=nd.gaussian_filter(ne,1.0)
    ne=ne.reshape(CELL,2,CELL,2).mean((1,3))
    X,Y=turn(sx-c.L/2,0,d); hip=7.5; ox=round(X0+SEAT[d][0]-(X-K*hip)*SIZE-C0[d][0]); oy=round(X0+SEAT[d][1]-(Y-K*hip)*SIZE-C0[d][1])
    if not op: ox,oy=round(X0+42-C0[d][0]),round(X0+49-C0[d][1]) # closed: it turns about its own middle
    ys,xs=np.nonzero(al); ox=min(max(ox,-xs.min()),W-1-xs.max()); oy=min(max(oy,-ys.min()),W-1-ys.max())
    q8=lambda a:(np.clip(a,0,1)*255).round().astype(np.uint8)
    rows=[np.dstack([q8(n['fx']),q8(al)])]
    tri=lambda *a: np.dstack([q8(x)*(1 if k==1 else 1) for x in a for k in (0,)]+[np.full(al.shape,255,np.uint8)])
    rows+=[tri(n['P'],n['sp'],R),tri(*sr),tri(near,ne,edge)]+[tri(*sk[i:i+3]) for i in range(0,12,3)]+[tri(box((wall&L['m']).astype(np.float32)),0*ne,0*ne)]
    out=[]
    for r in rows:
        cl=np.zeros((W,W,4),np.uint8); cl[...,3]=0 if r is rows[0] else 255
        y0,x0=max(0,oy),max(0,ox); y1,x1=min(W,oy+CELL),min(W,ox+CELL); cl[y0:y1,x0:x1]=r[y0-oy:y1-oy,x0-ox:x1-ox]; out.append(cl)
    # the glow ends before the cell does
    e=np.minimum(np.arange(W),np.arange(W)[::-1])/4.0; out[3][...,1]=(out[3][...,1]*np.clip(np.minimum(e[:,None],e[None,:]),0,1)).round().astype(np.uint8)
    lost=al.sum()-(out[0][...,3]>0).sum(); 
    if lost: print(nm,op,d,'lost',lost,ox,oy)
    out[0][out[0][...,3]==0]=0
    return np.concatenate(out,0)
def bake(nm):
    im=np.concatenate([cell_of(nm,op,d) for op in (0,1) for d in 'NESW'],1)
    Image.fromarray(im).save(os.path.join(OUT,'%s.png'%NAME.get(nm,nm)),optimize=True); return nm,im.shape
if __name__=='__main__':
    import sys,multiprocessing as mp
    os.environ['OMP_NUM_THREADS']='1'
    with mp.Pool(4) as p:
        for r in p.imap_unordered(bake,sys.argv[1:] or fleet.ALL): print(r,flush=True)
