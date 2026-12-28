from mold import *
def front(X,L,d=2.2): return X>L-d
def skyline(open=False):
    c=Car(L=48,zmid=6,edge=5,waist=.62,tuck=.93,
      plan=[(0,10.2),(2,11.2),(8,11.7),(14,11.2),(30,11.0),(38,11.7),(44,11.3),(47,10.2),(48,9.6)],
      deck=[(0,10.2),(3,11.2),(12,11.4),(30,10.8),(38,9.8),(45,8.2),(48,6.6)],
      sill=[(0,2.6),(5,2.0),(42,1.9),(48,1.7)])
    c.wheels(R=4.7,xs=[9.0,38.2])
    def mk(s,X,Y,Z,I):
        L=s.L; ay=np.abs(Y)
        fr=X>L-4.4; I=np.where(fr&(Z>4.9)&(Z<9.4)&(ay>5.0)&(ay<10.8),LAMP,I)
        I=np.where((X>L-1.0)&(Z>5.4)&(Z<6.9)&(ay<4.8),BLACK,I); I=np.where((X>L-1.0)&(Z>1.9)&(Z<4.7)&(ay<6.8),BLACK,I)
        I=np.where((X>L-1.4)&(Z>3.2)&(Z<4.4)&(ay>7.3)&(ay<9.6),AMBER,I)
        re=X<.8
        for y,r in ((8.2,1.95),(4.2,1.7)): I=np.where(re&(np.hypot(ay-y,Z-7.6)<r),TAIL,I)
        I=np.where(re&(ay<2.6)&(Z>4.2)&(Z<5.6),PLATE,I); I=np.where(re&(Z<3.2),BLACK,I)
        return I
    c.body(mk)
    c.cab=dict(x=(7,14.5,25,33),h=20,wb=10.0,wt=7.9,wr=9.6,wf=9.9,pil=[21.0],sx0=11,sx1=29.5,tub=(12,28.2),seat=15.5)
    c.cabin(open)
    for y in (1,): c.box(2.2,4.2,5.6,6.7,10,16.5,PAINT,both=True)
    c.box(.2,4.8,-11.2,11.2,16.4,17.3,PAINT); c.box(-.2,5.4,11.0,11.8,14.8,18.4,PAINT,both=True)
    c.box(28.4,30.4,10.4,13.0,11.6,13.4,PAINT,both=True)
    return c
def p911(open=False):
    c=Car(L=46,zmid=6,edge=3.2,waist=.5,tuck=.9,
      plan=[(0,8.6),(2,10.6),(8,12.2),(14,11.6),(26,10.6),(36,11.0),(42,10.0),(45,8.4),(46,7.2)],
      deck=[(0,7.6),(3,9.6),(10,11.4),(26,10.6),(34,9.4),(41,7.6),(46,5.4)],
      sill=[(0,2.8),(5,2.0),(42,1.9),(46,2.0)])
    c.wheels(R=4.7,xs=[9.4,36.4])
    def mk(s,X,Y,Z,I):
        L=s.L; ay=np.abs(Y); re=X<1.6
        I=np.where(re&(Z>6.0)&(Z<7.9)&(ay<9.4),TAIL,I); I=np.where(re&(Z>6.0)&(Z<7.9)&(ay>7.0)&(ay<9.4),AMBER,I)
        I=np.where(re&(ay<2.6)&(Z>3.6)&(Z<5.0),PLATE,I)
        I=np.where((X>L-2.6)&(Z>3.4)&(Z<4.7)&(ay>5.4)&(ay<8.8),AMBER,I)
        I=np.where((X>L-.8)&(Z>2.2)&(Z<3.2)&(ay<5),BLACK,I)
        return I
    c.body(mk)
    # the front fenders with round lamps, the hood low between them; the rear hips
    c.ball((36.0,8.4,7.8),(8.2,2.9,3.6),PAINT,both=True); c.ball((42.3,8.3,8.3),(1.7,2.1,2.3),LAMP,both=True)
    c.ball((9.4,9.6,7.4),(8.0,3.0,4.2),PAINT,both=True)
    c.cab=dict(x=(3,17,24,32.5),h=19.8,wb=9.6,wt=7.2,wr=7.6,wf=9.2,pil=[19.6],sx0=11,sx1=29.5,soft=True,prof=[(3,.0),(10,.62),(17,.96),(21,1.0),(24.5,.97),(28.5,.5),(32.5,0)],edge=3.5,tub=(12.5,28),seat=15.5)
    c.cabin(open)
    c.box(-1.4,6.0,-8.8,8.8,11.4,12.6,PAINT); c.box(-.4,4.6,-6.6,6.6,12.6,12.8,BLACK); c.box(1.5,5,-6.6,6.6,9,11.4,PAINT)
    c.box(28.0,30.0,10.0,12.4,11.6,13.2,PAINT,both=True)
    return c
def rect(I,q,ay,Z,y0,y1,z0,z1,i): return np.where(q&(ay>y0)&(ay<y1)&(Z>z0)&(Z<z1),i,I)
def disc(I,q,ay,Z,y,z,r,i): return np.where(q&(np.hypot(ay-y,Z-z)<r),i,I)
def fusca(open=False):
    c=Car(L=42,hidden=True, # its fenders cover more of the wheels here than in the painting
      zmid=6,edge=2.6,waist=.42,tuck=.85,plan=[(0,5.0),(4,7.0),(10,8.4),(22,8.6),(29,7.6),(36,6.0),(42,3.6)],
      deck=[(0,5.0),(3,9.0),(8,11.4),(14,12.4),(26,11.8),(32,10.4),(38,7.8),(42,4.8)],sill=[(0,3),(6,2.4),(36,2.4),(42,3)])
    c.wheels(R=4.6,xs=[8.6,33.2],out=2.4,rim=.62)
    def mk(s,X,Y,Z,I): 
        ay=np.abs(Y); I=np.where((X<4.2)&(X>1.6)&(ay<3.2)&(Z>7)&((X*2).astype(int)%2==0),BLACK,I); return I
    c.body(mk)
    c.ball((8.6,8.2,6.3),(6.9,3.0,4.4),PAINT,both=True); c.ball((33.2,8.0,6.1),(6.7,3.0,4.3),PAINT,both=True)
    c.box(14,28,8.2,10.6,2.0,2.9,BLACK,both=True)
    c.ball((38.6,8.0,7.6),(1.9,2.0,2.2),LAMP,both=True); c.ball((2.3,8.2,7.2),(1.3,1.4,2.0),TAIL,both=True)
    c.box(-1.6,-.4,-9.6,9.6,3.6,5.0,CHROME); c.box(41.6,42.8,-9.6,9.6,3.6,5.0,CHROME)
    c.cab=dict(x=(5.5,15,23,28.6),h=21.6,wb=8.4,wt=6.2,wr=6.8,wf=7.8,pil=[19.4],sx0=11,sx1=26.8,soft=True,prof=[(5.5,0),(9,.55),(13,.88),(17,1),(22,.98),(25,.66),(28.6,0)],edge=3,tub=(11.5,25.6),seat=13.5,tubw=7.6)
    c.cabin(open); return c
def ladder(c,x0,x1,y0,y1,z):
    c.box(x0,x1,y0,y0+1.0,z,z+.9,WOOD); c.box(x0,x1,y1-1.0,y1,z,z+.9,WOOD)
    for x in np.arange(x0+1.6,x1-.8,3.2): c.box(x,x+1.0,y0+1,y1-1,z,z+.8,WOOD)
def uno(open=False):
    c=Car(L=39,zmid=6,edge=7,waist=.72,tuck=.95,plan=[(0,9.8),(2,10.4),(35,10.4),(38,9.8),(39,9.4)],
      deck=[(0,11.6),(24,11.6),(28,11.0),(36,9.6),(39,8.4)],sill=[(0,2.6),(4,2.2),(36,2.2),(39,2.4)])
    c.wheels(R=4.4,xs=[7.4,31.6])
    def mk(s,X,Y,Z,I):
        ay=np.abs(Y); f=X>s.L-.8; r=X<.8
        I=rect(I,f,ay,Z,5.2,8.6,5.2,7.9,LAMP); I=rect(I,f,ay,Z,8.6,10.2,5.2,7.9,AMBER); I=rect(I,f,ay,Z,0,5.0,5.4,7.7,BLACK); I=np.where((f|r)&(Z<4.6),BLACK,I)
        I=rect(I,r,ay,Z,7.4,9.7,5.2,9.6,TAIL); I=rect(I,r,ay,Z,0,2.6,5.2,6.8,PLATE); return I
    c.body(mk)
    c.cab=dict(x=(.6,3.4,22.0,28.6),h=21.6,wb=9.9,wt=8.6,pil=[13.0],sx0=4.6,sx1=25.6,edge=7,tub=(9.5,25.8),seat=12)
    c.cabin(open)
    c.box(24.6,26.4,10.0,12.2,11.8,13.4,BLACK,both=True)
    if open: ladder(c,-7,9.0,-3.6,3.6,12.4)
    else:
        for x in (6,18): c.box(x,x+1,-8.4,8.4,21.7,22.6,BLACK)
        ladder(c,-4,27,-3.4,3.4,22.6)
    return c
def gol(open=False):
    c=Car(L=40,zmid=6,edge=3.9,waist=.58,tuck=.92,plan=[(0,9.0),(2,10.4),(8,10.9),(28,10.7),(36,10.3),(39,9.2),(40,8.4)],
      deck=[(0,9.6),(2,11.4),(24,11.4),(30,10.6),(36,9.2),(40,7.0)],sill=[(0,2.6),(4,2.1),(37,2.0),(40,2.2)])
    c.wheels(R=4.5,xs=[8.0,31.8])
    def mk(s,X,Y,Z,I):
        ay=np.abs(Y); f=X>s.L-3.2; r=X<1.6
        I=rect(I,X>s.L-4.4,ay,Z,4.4,10.4,5.0,8.6,LAMP); I=rect(I,f,ay,Z,8.8,11,5.0,8.6,AMBER); I=rect(I,X>s.L-.9,ay,Z,0,4.2,4.8,6.4,BLACK); I=np.where((X>s.L-1.2)&(np.hypot(Y,Z-5.8)<1.7),CHROME,I); I=rect(I,X>s.L-.9,ay,Z,0,5,2.4,3.8,BLACK)
        I=rect(I,X<3.2,ay,Z,6.0,11.2,5.4,8.8,TAIL); I=rect(I,X<3.2,ay,Z,6.0,11.2,8.8,10.2,AMBER); I=np.where((X<1.4)&(np.hypot(Y,Z-9.0)<1.5),CHROME,I); I=rect(I,r,ay,Z,0,2.6,4.4,6.0,PLATE); return I
    c.body(mk)
    c.cab=dict(x=(1.4,8.5,20.5,29.4),h=20.6,wb=9.8,wt=7.8,wr=8.8,wf=9.2,pil=[14.4],sx0=5.6,sx1=26.2,soft=True,prof=[(1.4,0),(4.5,.62),(8.5,.95),(14,1),(20.5,.97),(25,.55),(29.4,0)],edge=4,tub=(9,25.8),seat=11.8)
    c.cabin(open); c.box(25.6,27.4,9.8,12.2,11.6,13.2,PAINT,both=True); return c
def kombi(open=False): # one window and the back seat shorter than the real one (the owner, 2026-12-28): the driver in the middle
    c=Car(L=38.25,zmid=8,edge=8,waist=.8,tuck=.95,plan=[(0,9.6),(2,11.0),(34.25,11.0),(37.25,10.0),(38.25,8.8)],
      deck=[(0,13.6),(2,14.2),(35.25,14.2),(38.25,13.6)],sill=[(0,3),(3,2.5),(35.25,2.5),(38.25,3)])
    c.wheels(R=4.7,xs=[9.2,28.85])
    def mk(s,X,Y,Z,I):
        ay=np.abs(Y); f=X>s.L-2.6; r=X<1.2
        I=np.where((Z>12.6)&(I==PAINT),PAINT2,I); I=np.where((X>s.L-3.4)&(Z>5.4+ay*.95)&(I!=DARK),PAINT2,I)
        I=disc(I,X>s.L-1.6,ay,Z,7.0,8.4,1.9,LAMP); I=rect(I,X>s.L-1.6,ay,Z,8.4,9.8,10.4,11.6,AMBER); I=np.where(np.hypot(Y,Z-10.6)<1.7*(X>s.L-.5),CHROME,I)
        I=rect(I,r,ay,Z,7.6,9.4,6.4,9.8,TAIL); I=rect(I,r,ay,Z,0,2.4,5.2,6.6,PLATE); return I
    c.body(mk)
    c.box(-1.2,0,-10.2,10.2,3.2,4.8,CHROME); c.box(38.05,39.25,-10.2,10.2,3.2,4.8,CHROME)
    c.cab=dict(x=(.5,2.0,35.25,37.85),h=26.6,wb=10.6,wt=9.6,wf=9.4,pil=[8.0,15.0,22.0,28.25],pw=1.3,sx0=2.6,sx1=35.65,edge=4.5,tub=(9,34.65),seat=19.75,low=.5,wsh=19.0)
    c.cab['mark']=lambda s,X,Y,Z,I: np.where(I==PAINT,PAINT2,I)
    c.cabin(open)
    return c
def opala(open=False):
    c=Car(L=48,bare_roof=True,zmid=6,edge=4.6,waist=.58,tuck=.92,plan=[(0,9.6),(3,10.8),(10,11.5),(28,11.1),(38,11.4),(46,10.6),(48,10.0)],
      deck=[(0,9.6),(3,10.9),(12,11.5),(30,10.9),(40,10.4),(46,9.2),(48,7.8)],sill=[(0,3),(5,2.4),(43,2.4),(48,3)])
    c.wheels(R=4.6,xs=[9.4,37.8])
    def mk(s,X,Y,Z,I):
        ay=np.abs(Y); f=X>s.L-1; r=X<1
        I=rect(I,X>s.L-1.6,ay,Z,0,10.4,4.8,8.6,BLACK); I=disc(I,X>s.L-1.8,ay,Z,7.6,6.7,2.15,LAMP); I=np.where(f&(np.abs(Y)<1.9)&(np.abs(Z-6.7)<.75),AMBER,I)
        I=rect(I,r,ay,Z,0,10.6,5.2,9.4,BLACK)
        for y in (8.1,3.9): I=disc(I,r,ay,Z,y,7.3,1.95,TAIL)
        I=rect(I,r,ay,Z,0,2.2,3.0,4.6,PLATE); return I
    c.body(mk)
    c.box(-1.4,-.2,-10.6,10.6,3.4,4.8,CHROME); c.box(47.8,49.2,-10.6,10.6,3.4,4.8,CHROME)
    c.cab=dict(x=(7,16.5,23.5,30.2),h=19.2,wb=9.8,wt=7.6,wr=8.6,wf=9.6,pil=[],sx0=12.6,sx1=26.6,edge=4.5,tub=(12.4,27.2),seat=15)
    c.cabin(open); c.box(26.2,27.8,10.6,12.6,11.6,13.0,CHROME,both=True); return c
def brasilia(open=False):
    c=Car(L=41,zmid=6,edge=6,waist=.68,tuck=.94,plan=[(0,9.6),(2,10.5),(36,10.5),(40,10.0),(41,9.6)],
      deck=[(0,11.2),(2,11.8),(28,11.5),(33,10.2),(38,8.8),(41,7.8)],sill=[(0,2.8),(4,2.3),(38,2.3),(41,2.6)])
    c.wheels(R=4.5,xs=[7.8,32.6])
    def mk(s,X,Y,Z,I):
        ay=np.abs(Y); f=X>s.L-.9; r=X<.9
        for y in (8.1,4.5): I=disc(I,X>s.L-1.4,ay,Z,y,6.0,1.8,LAMP)
        I=rect(I,X<1.4,ay,Z,5.4,10.4,5.2,8.6,TAIL); I=rect(I,X<1.4,ay,Z,8.6,10.4,5.2,8.6,AMBER); I=rect(I,r,ay,Z,0,2.5,5.2,6.8,PLATE)
        I=np.where((X>2.6)&(X<6.4)&(ay>9)&(Z>8.4)&(Z<10.4)&((X*2.2).astype(int)%2==0),BLACK,I); return I
    c.body(mk)
    c.box(-1.2,0,-10.0,10.0,3.2,4.7,BLACK); c.box(41,42.2,-10.0,10.0,3.2,4.7,BLACK)
    c.cab=dict(x=(1.0,7.6,23.8,30.2),h=20.6,wb=9.9,wt=8.2,pil=[15.0],sx0=5.4,sx1=26.8,edge=5.5,tub=(9,27.0),seat=12.4)
    c.cabin(open); c.box(26.2,27.8,10.0,12.0,11.8,13.2,BLACK,both=True); return c
def kwid(open=False):
    c=Car(L=38,zmid=7,edge=5,waist=.66,tuck=.95,plan=[(0,9.4),(2,10.5),(34,10.6),(37,9.8),(38,9.0)],
      deck=[(0,12.8),(2,13.4),(24,13.4),(30,12.8),(35,11.6),(38,9.0)],sill=[(0,3.6),(4,3.2),(35,3.2),(38,3.6)])
    c.wheels(R=5.0,xs=[7.2,30.6])
    def mk(s,X,Y,Z,I):
        ay=np.abs(Y); f=X>s.L-1.6; r=X<1.2; low=Z<5.6
        for x in s.xw: low|=np.hypot(X-x,Z-4.7)<6.9
        I=np.where(low&(I==PAINT)&((ay>8)|f|r),BLACK,I)
        I=rect(I,X>s.L-3.0,ay,Z,0,10.8,7.0,10.4,BLACK); I=rect(I,X>s.L-3.0,ay,Z,4.6,10.8,9.0,10.8,LAMP); I=disc(I,X>s.L-3.0,ay,Z,8.0,5.2,1.75,LAMP); I=np.where((X>s.L-1.2)&(ay/2.2+np.abs(Z-8.4)/2.6<1),CHROME,I)
        I=rect(I,X<2.6,ay,Z,6.2,11.4,7.6,12.4,TAIL); I=rect(I,r,ay,Z,5.0,8.4,9.2,10.8,PAINT); I=np.where((X<1.0)&(ay/1.7+np.abs(Z-10.4)/2.0<1),CHROME,I); I=rect(I,r,ay,Z,0,2.5,5.8,7.4,PLATE); return I
    c.body(mk)
    c.cab=dict(x=(.8,4.4,21.0,29.0),h=23.8,wb=9.9,wt=8.2,wf=9.4,pil=[7.4,15.0],sx0=3.6,sx1=26.2,edge=4.6,tub=(8.6,25.4),seat=11.4)
    c.cabin(open); c.box(25.0,27.0,10.2,12.6,13.6,15.4,PAINT,both=True)
    if not open: c.box(5,20,7.4,8.2,23.2,24.6,BLACK,both=True)
    return c
def supra(open=False):
    c=Car(L=47,zmid=5.5,edge=2.9,waist=.5,tuck=.9,plan=[(0,9.0),(3,10.8),(9,12.0),(17,11.2),(29,11.0),(38,11.8),(44,10.2),(46.4,7.6),(47,6.2)],
      deck=[(0,9.4),(3,11.0),(12,11.6),(28,10.4),(36,9.3),(43,7.2),(47,4.4)],sill=[(0,2.6),(5,2.0),(43,1.9),(47,2.0)])
    c.wheels(R=4.8,xs=[9.2,37.4])
    def mk(s,X,Y,Z,I):
        ay=np.abs(Y); r=X<1.5; f=X>s.L-1.2
        I=np.where((X>38.8+(ay-5)*.0)&(X<44.6-(ay-5.4)*.25)&(ay>5.2)&(ay<9.8)&(Z>5.6),LAMP,I)
        I=rect(I,f,ay,Z,0,4.6,2.2,4.0,BLACK)
        for y in (9.0,6.4): I=disc(I,r,ay,Z,y,7.0,1.35,TAIL)
        I=rect(I,r,ay,Z,0,2.6,4.6,6.2,PLATE); return I
    c.body(mk)
    c.cab=dict(x=(4.5,16,23.5,33.0),h=18.9,wb=9.8,wt=7.2,wr=8.0,wf=9.4,pil=[20.4],sx0=11.5,sx1=29.8,soft=True,prof=[(4.5,0),(10,.55),(16,.94),(20,1),(23.5,.97),(28,.55),(33,0)],edge=3.2,tub=(13,28.4),seat=16)
    c.cabin(open)
    t=np.linspace(0,np.pi,220); w=np.linspace(0,1,30); T_,W_=np.meshgrid(t,w,indexing='ij')
    for dz,i in ((0,PAINT),(1.0,PAINT)): c.add(1.2+3.6*W_+1.2*np.sin(T_),10.8*np.sign(np.cos(T_))*np.abs(np.cos(T_))**.35,10.0+dz+6.6*np.abs(np.sin(T_))**.5,i)
    c.box(28.4,30.4,10.4,12.8,11.2,12.8,PAINT,both=True); return c
def m3(open=False):
    c=Car(L=46,zmid=6,edge=4,waist=.56,tuck=.92,plan=[(0,9.6),(2,10.9),(8,12.0),(15,11.0),(29,10.9),(37,12.0),(43,11.0),(45,9.6),(46,8.6)],
      deck=[(0,10.0),(3,11.3),(12,11.6),(28,11.0),(37,10.1),(43,8.6),(46,6.6)],sill=[(0,2.6),(5,2.0),(42,1.9),(46,1.8)])
    c.wheels(R=4.8,xs=[8.6,36.8])
    def mk(s,X,Y,Z,I):
        ay=np.abs(Y); f=X>s.L-2.6; r=X<1.2
        I=rect(I,f,ay,Z,4.8,10.4,5.6,8.0,LAMP); I=rect(I,X>s.L-1.6,ay,Z,.5,3.4,5.4,8.0,CHROME); I=rect(I,X>s.L-1.6,ay,Z,1.0,2.9,5.8,7.6,BLACK); I=rect(I,X>s.L-.9,ay,Z,0,7,2.2,4.2,BLACK)
        I=rect(I,r,ay,Z,6.0,11,6.2,8.6,TAIL); I=rect(I,r,ay,Z,0,2.6,5.6,7.2,PLATE); I=np.where(r&(Z<3.2),BLACK,I)
        I=np.where((X>33)&(X<36)&(ay>3)&(ay<5.6)&(Z>8),BLACK,I); return I
    c.body(mk)
    c.cab=dict(x=(6.2,13.6,23.6,31.6),h=19.7,wb=9.9,wt=7.7,wr=8.8,wf=9.7,pil=[19.6],sx0=10.2,sx1=28.4,edge=4,tub=(12.4,27.6),seat=15.4)
    c.cabin(open)
    c.box(2.4,3.8,5.0,6.0,10,17,BLACK,both=True); c.box(.2,4.6,-11.0,11.0,17,17.9,PAINT); c.box(-.2,5.2,10.8,11.6,15.4,19,PAINT,both=True)
    c.box(27.2,29.2,10.4,12.8,11.6,13.2,PAINT,both=True); return c
def lambo(open=False):
    c=Car(L=47,zmid=5,edge=6,waist=.7,tuck=.92,plan=[(0,11.2),(3,12.4),(10,12.8),(18,12.0),(28,11.6),(37,12.2),(43,10.8),(46,8.2),(47,6.4)],
      deck=[(0,10.6),(4,11.8),(14,12.0),(24,11.0),(31,9.2),(37,7.8),(43,5.6),(47,3.8)],sill=[(0,2.4),(5,1.7),(43,1.6),(47,1.6)])
    c.wheels(R=4.8,xs=[9.0,38.0],w=4)
    def mk(s,X,Y,Z,I):
        ay=np.abs(Y); r=X<1; f=X>s.L-3
        I=np.where((X>38.4)&(X<43.6)&(ay>7.0+(43-X)*.18)&(ay<9.6)&(Z>4.6),LAMP,I)
        I=np.where((X>s.L-3.4)&(Z>1.8)&(Z<3.4)&(ay>2.6)&(ay<8.6),BLACK,I)
        I=rect(I,r,ay,Z,5.6,10.8,7.2,9.0,TAIL); I=rect(I,r,ay,Z,0,2.4,6.6,8.0,PLATE); I=np.where(r&(Z<5),BLACK,I)
        I=np.where((X>14)&(X<18.4)&(ay>9)&(Z>5.4)&(Z<9.6),BLACK,I); I=np.where((X>14.5)&(X<17.5)&(ay>8.4)&(ay<11)&(Z>10.5),BLACK,I); return I
    c.body(mk)
    c.cab=dict(x=(5,18,22.5,36.4),h=16.9,wb=9.4,wt=7.0,wr=6.6,wf=8.8,pil=[],sx0=16,sx1=31.4,edge=5,tub=(14.5,29.6),seat=17.4)
    def lou(s,X,Y,Z,I): return np.where((I==GLASS)&(X<17.6),np.where((X*.8).astype(int)%2==0,BLACK,PAINT),I)
    c.cab['mark']=lou; c.cabin(open)
    c.box(1.2,2.4,6.4,7.4,10,13.6,BLACK,both=True); c.box(-.6,3.6,-10.8,10.8,13.4,14.2,PAINT)
    c.box(29.6,31.6,10.8,13.4,10.2,11.8,PAINT,both=True); return c
def f40(open=False):
    c=Car(L=46,zmid=5,edge=5.5,waist=.66,tuck=.94,plan=[(0,11.8),(3,12.4),(10,12.6),(18,11.8),(28,11.4),(37,11.9),(43,10.8),(45.4,9.0),(46,8.0)],
      deck=[(0,10.8),(4,11.6),(14,11.6),(24,10.6),(31,9.2),(37,8.0),(43,5.8),(46,3.8)],sill=[(0,2.4),(5,1.7),(42,1.6),(46,1.6)])
    c.wheels(R=4.8,xs=[8.8,37.0],w=4)
    def mk(s,X,Y,Z,I):
        ay=np.abs(Y); r=X<1; f=X>s.L-2.2
        I=np.where((X>s.L-3.6)&(ay>4.6)&(ay<9.0)&(Z>3.8)&(Z<5.4),LAMP,I); I=np.where(f&(Z>1.8)&(Z<3.2)&(ay<8),BLACK,I)
        I=np.where((X>38.2)&(X<42.6)&(ay>4.6)&(ay<8.8)&(Z>5)&((X<38.6)|(X>42.2)|(ay<4.9)|(ay>8.5)),BLACK,I)
        I=rect(I,r,ay,Z,0,11,5.2,9.2,BLACK)
        for y in (9.2,6.2): I=disc(I,r,ay,Z,y,7.3,1.35,TAIL)
        I=np.where((X>15)&(X<18.6)&(ay>9)&(Z>6)&(Z<9.4),BLACK,I); I=np.where((X>32)&(X<34.6)&(ay>4)&(ay<6),BLACK,I); return I
    c.body(mk)
    c.cab=dict(x=(4.5,18.4,23.4,34.6),h=16.8,wb=9.4,wt=7.2,wr=7.4,wf=9.0,pil=[],sx0=16.6,sx1=30.6,edge=5,tub=(14.8,29.4),seat=17.6)
    c.cab['mark']=lambda s,X,Y,Z,I: np.where((I==GLASS)&(X<18)&((X*.75).astype(int)%2==0),BLACK,I)
    c.cabin(open)
    c.box(-1.0,4.2,10.6,12.2,9.5,16.0,PAINT,both=True); c.box(-1.4,3.2,-12.2,12.2,15.6,16.6,PAINT)
    c.box(29.0,31.0,10.4,13.0,10.4,12.0,PAINT,both=True); return c
ALL=['fusca','uno','gol','kombi','opala','brasilia','kwid','p911','skyline','supra','m3','lambo','f40']
