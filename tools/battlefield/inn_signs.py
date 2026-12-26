"""The Bawdy Badger and Bloody Caltrops. Plant the post at Y=0, bracket towards +X."""
from pathlib import Path
import sys

import numpy as np

from pieces import A, CLOTH, GLOW, IRON, STONE, WOOD, Piece, fbm3, turn

GOLD=A(.82,.52,.17)
BONE=A(.91,.83,.62)
INK=A(.024,.019,.015)
RED=A(.59,.049,.025)
STEEL=A(.68,.68,.61)
FRONT=A(0,0,1)
CENTER=A(.979,2.47,0)


def disk(x,y,rx,ry,n=22):
    t=np.arange(n)*2*np.pi/n
    return np.c_[x+rx*np.cos(t),y+ry*np.sin(t)]


def face(s,side,badger):
    """Layer hand-cut painted shapes directly on the board, mirrored for the far approach."""
    def paint(outline,dye,layer,hub=None):
        q=np.asarray(outline)
        center=np.mean(q,axis=0) if hub is None else hub
        uv=np.vstack([center,q])
        p=np.c_[side*uv[:,0],uv[:,1],np.full(len(uv),side*(.058+layer*.0013))]+CENTER
        i=np.arange(len(q))
        f=np.c_[i*0,i+1,(i+1)%len(q)+1]
        cross=np.cross(p[f[:,1]]-p[0],p[f[:,2]]-p[0])[:,2]
        assert np.all(cross*cross[0]>0)
        if cross[0]*side<0: f=f[:,::-1]
        tone=dye*(.92+.22*fbm3(p*9,3,7)+.085*fbm3(p*46,2,14))[:,None]
        s.add(p,uv,f,CLOTH,tone)

    base=A(.14,.25,.175) if badger else A(.033,.037,.042)
    edge=np.array([[-.56,-.35],[-.4,-.5],[.4,-.5],[.56,-.35],
                   [.56,.35],[.4,.5],[-.4,.5],[-.56,.35]])
    paint(edge,GOLD,0)
    paint(edge*.945,base,1)
    paint(edge*.88,GOLD*.8,2)
    paint(edge*.856,base,3)
    if badger:
        # Black ears, broad ivory blaze and paired dark stripes tapering towards the muzzle.
        for sign in (-1,1):
            paint(disk(.236*sign,.236,.106,.104),BONE,4)
            paint(disk(.236*sign,.236,.084,.081),INK,5)
        paint([(-.32,.088),(-.24,.235),(-.095,.315),(.095,.315),(.24,.235),(.32,.088),
               (.365,-.059),(.213,-.194),(.09,-.308),(0,-.332),(-.09,-.308),
               (-.213,-.194),(-.365,-.059)],BONE,6)
        for sign in (-1,1):
            mask=np.array([[.07,.277],[.179,.244],[.253,.157],[.235,.023],[.119,-.161],
                           [.077,-.25],[.036,-.222],[.083,-.07],[.104,.07]])*A(sign,1)
            paint(mask,INK,7,(.147*sign,.059))
            paint(disk(sign*.167,.032,.048,.032),GOLD,8)
            paint(disk(sign*.17,.034,.023,.024),INK,9)
            paint(disk(sign*.161,.046,.009,.009,10),BONE,10)
        paint([(-.102,-.238),(-.082,-.195),(.082,-.195),(.102,-.238),
               (.034,-.307),(-.034,-.307)],INK,9)
        paint(disk(-.032,-.224,.034,.009),BONE*.69,10)
    else:
        # Three spiked irons with contrasting facets and a drop of red at each point.
        for x,y,r in ((0,.169,.225),(-.227,-.204,.176),(.227,-.204,.176)):
            hub=A(x,y)
            for j in range(3):
                a=np.pi/2+j*2*np.pi/3
                d=A(np.cos(a),np.sin(a))*r
                w=A(-d[1],d[0])*.32
                paint([hub-w,hub+d,hub+w],STEEL,4)
                paint([hub,hub+d,hub+w],STEEL*.54,5)
                paint([hub+d*.62-w*.39,hub+d*1.045,hub+d*.62+w*.39],RED,6)
            paint(disk(x,y,.32*r,.32*r,8),STEEL*.68,7)
            paint([hub+A(-.24*r,.11*r),hub+A(.11*r,.26*r),hub+A(.32*r,-.51*r)],BONE,8)
            paint(disk(x+.1*r,y-.49*r,.08*r,.10*r,10),RED,9)
    for q in (-1,1):
        for x,y in ((.42,.303),(.42,-.303)):
            paint(disk(q*x,y,.018,.018,10),GOLD,7)


def link(s,x,y,z,r,angle=0):
    t=np.linspace(0,2*np.pi,28)
    p=np.c_[r*.73*np.cos(t),r*np.sin(t),t*0]@turn((0,1,0),angle).T+A(x,y,z)
    s.bar(p,.017,.017,IRON,up=(np.sin(angle),0,np.cos(angle)),sides=6,square=2,
          tone=.65,rough=.001,seg=.012)


def lantern(s):
    x=-.335
    s.bar([(.027,2.67,0),(-.12,2.9,0),(-.17,3.25,0),(x,3.256,0)],
          .045,.044,IRON,up=FRONT,sides=8,tone=.56,seg=.05)
    for j in range(4):
        link(s,x,3.21-j*.09,0,.061,j*np.pi/2)
    at=(x,2.33,0)
    s.lathe([(.001,0),(.075,.05),(.176,.096),(.174,.137),(.141,.145)],IRON,.68,8,at)
    s.lathe([(.131,.136),(.143,.433)],GLOW,A(1.39,.88,.35),8,at)
    s.lathe([(.145,.415),(.196,.443),(.192,.472),(.069,.555),(.047,.594),(.001,.61)],IRON,.68,8,at)
    for k in range(8):
        a=k*np.pi/4
        d=A(np.cos(a),0,np.sin(a))
        s.bar([A(*at)+A(0,.13,0)+d*.131,A(*at)+A(0,.44,0)+d*.146],
              .021,.021,IRON,up=FRONT,sides=5,rough=.001,tone=.62)
    s.lathe([(.142,.236),(.144,.252)],IRON,.57,8,at)


def sign(badger):
    s=Piece(957 if badger else 958)
    s.block((0,.104,0),(.194,.145,.19),wear=.027,fine=7,tone=1.12)
    s.bar([(0,.11,0),(.032,1.3,-.024),(.064,3.49,.008)],
          .197,.188,up=FRONT,sides=12,rough=.014,taper=(1,.82),tone=.65)
    s.bar([(-.448,3.26,0),(1.632,3.26,0)],.151,.154,up=FRONT,sides=12,tone=.64)
    s.bar([(.041,2.56,0),(.493,3.254,0)],.126,.138,up=FRONT,sides=8,tone=.49)
    for h in (.326,1.2,2.42,3.41):
        p=A(h*.019,h,-.009)
        s.bar([p,p+A(0,.065,0)],.209,.202,IRON,up=FRONT,sides=8,tone=.53,rough=.002)
    for x in (.51,1.45):
        s.bar([(x-.038,3.26,0),(x+.038,3.26,0)],.172,.173,IRON,up=FRONT,sides=8,tone=.56)
        for j in range(4):
            link(s,x,3.159-.081*j,0,.055,j*np.pi/2)
    # Clip the corners of the oak panel, then bind its perimeter with rounded iron.
    outline=np.array([[-.594,-.37],[-.414,-.539],[.414,-.539],[.594,-.37],
                      [.594,.37],[.414,.539],[-.414,.539],[-.594,.37]])
    for i,a in enumerate(outline):
        b=outline[(i+1)%8]
        p=np.array([[*a,-.05],[*b,-.05],[*b,.05],[*a,.05]])+CENTER
        s.add(p,np.array([[0,0],[.5,0],[.5,.1],[0,.1]]),np.array([[0,1,2],[0,2,3]]),WOOD,.62)
        s.bar([p[0]+.05*FRONT,p[1]+.05*FRONT],.038,.116,IRON,up=FRONT,
              sides=8,tone=.62,rough=.003)
    for side in (-1,1):
        p=np.c_[outline,np.full(8,.05*side)]+CENTER
        s.add(p,outline,np.array([[0,i,i+1] for i in range(1,7)])[:,::side],WOOD,.68)
        face(s,side,badger)
        for x in (.51,1.45):
            s.bar([(x,2.845,.074*side),(x,2.986,.074*side)],.045,.027,IRON,
                  up=FRONT,sides=6,rough=.001,tone=.61)
        for x,y,z in ((.062,3.26,.081),(.42,3.26,.081),(.055,2.74,.081),(.51,2.88,.08),(1.45,2.88,.08)):
            s.lathe([(.027,0),(.024,.024),(.001,.036)],IRON,.81,8,
                    (x,y,z*side),turn((1,0,0),side*np.pi/2))
    lantern(s)
    return s


if __name__=='__main__':
    out=Path(sys.argv[1])
    out.mkdir(exist_ok=True,parents=True)
    for name in ('inn_badger','inn_caltrop'):
        mesh=sign(name=='inn_badger')
        for p,n,uv,c,f,slot in mesh.parts:
            assert all(np.isfinite(q).all() for q in (p,n,uv,c))
            assert p[:,0].max()<=1.65 and p[:,1].max()<3.55
        mesh.save(out,name)
