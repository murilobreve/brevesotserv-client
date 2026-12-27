# the block-out of a car in the game's angle, four directions on one sheet: what the image model paints over
#   python3 guide.py fusca fusca+    -> fusca.png, fusca_open.png (the + opens the roof)
import sys; import fleet; from mold import *
CELL,S=72,8
def sheet_of(n):
    nm,op=(n[:-1],True) if n.endswith('+') else (n,False)
    c=getattr(fleet,nm)(op); c._p=c.points(); f='%s%s.png'%(nm,'_open' if op else '')
    sheet(c,S,CELL,{d:(CELL/2+5.5,CELL/2+4.5) for d in 'NESW'}).save(f); return f
if __name__=='__main__':
    for n in sys.argv[1:]: sheet_of(n)
