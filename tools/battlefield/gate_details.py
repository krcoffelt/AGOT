"""Replacement for gate_gallery.sprop over the unchanged siege_town.gate.
Y up, towers at x=+/-8, enemy on +Z. Run gate_details.py OUTPUT_DIR.
"""
import sys
import struct
import zlib
from pathlib import Path

import numpy as np
from pieces import A, Piece, IRON, WOOD, PLASTER, STONE, heading, turn, unit

X,Y,Z=np.eye(3)
OAK=A(.42,.388,.345)
SLATE=A(.19,.272,.37)
LIME=A(1.16,1.145,1.055)
LEAD=A(.37,.405,.46)


def beam(s,a,b,width,depth=None,tone=OAK,slot=WOOD):
    v=unit(A(*b)-A(*a))
    up=Z if abs(v[2])<.9 else Y
    s.bar([a,b],width,depth or width,slot,up=up,sides=8,seg=.39,
          rough=min(.006,width*.049),tone=np.multiply(tone,s.r.uniform(.86,1.11)))


def course(s,origin,up,run,half,offset):
    """Staggered courses of split slate with a projecting lower lip."""
    rng=s.r
    n=max(1,int(round(half*2/.335)))
    edge=np.linspace(-half,half,n+1)
    edge[1:-1]+=(.135*offset+rng.uniform(-.034,.034,n-1))
    w=(np.diff(edge)*.5-.004)[:,None]
    p=origin+X*((edge[:-1]+edge[1:])*.5)[:,None]
    normal=unit(np.cross(up,X))
    if normal[1]<0:normal=-normal
    p+=normal*rng.uniform(.023,.052,(n,1))
    d=up*rng.uniform(run*1.19,run*1.4,(n,1))-normal*.022
    top=np.stack([p-X*w,p+X*w,p+X*w+d,p-X*w+d],1)
    q=np.concatenate([top,top-normal*.042],1)
    f=np.array([[0,1,2],[2,3,0],[4,5,1],[4,1,0],
                [0,3,7],[0,7,4],[1,5,6],[1,6,2]])
    if np.dot(np.cross(X,up),normal)<0:f=f[:,::-1]
    pts=q[:,f].reshape(-1,3)
    uv=np.c_[pts[:,0],pts@up]
    c=SLATE*rng.uniform(.67,1.38,(n,1))*rng.uniform(.92,1.08,(n,3))
    s.add(pts,uv,np.arange(len(pts)).reshape(-1,3),STONE,np.repeat(c,24,0))


def tower_bay(seed):
    s=Piece(seed)
    a=np.tan(np.pi/8)
    r=5.1
    h=r*a
    # The outer fascia clears the existing stone merlons at y=14.57.
    for y,w in [(13.08,.27),(14.69,.18),(15.98,.23)]:
        beam(s,(-h,y,r),(h,y,r),w)
    for x in (-h,0):
        beam(s,(x,12.94,5.12),(x,16.05,5.12),.22)
        beam(s,(x*.79,12.32,4.45),(x,13.05,5.26),.24)
        beam(s,(x*.82,12.99,4.35),(x,12.99,5.37),.24)
        for k in range(2):
            s.block((x*(.91+.028*k),12.24+.35*k,4.76+.096*k),
                    (.253,.183,.236+.081*k),tone=.76,wear=.022,fine=4)
    # Narrow upper shutters leave a sightline in the centre of each bay.
    for j,x in enumerate(np.linspace(-h+h/22,h-h/22,22)):
        tone=A(.513,.461,.42)*s.r.uniform(.67,1.18)
        top=14.69 if j in (4,5,6,15,16,17) else 15.98
        beam(s,(x,13.15,5.055),(x,top,5.055),h/11-.007,.107,tone)
    for side in (-1,1):
        for x in (-h/2,h/2):
            beam(s,(x+side*.982,15.12,r),(x+side*.48,15.96,r),.135)
            beam(s,(x+side*.36,14.7,r),(x+side*.36,15.96,r),.111)
    eave=5.68
    end=eave*a
    beam(s,(-end,16.05,eave),(end,16.05,eave),.178)
    for x in np.linspace(-end,end,7,endpoint=False):
        beam(s,(x*.826,15.89,4.69),(x,16.04,eave),.14)
    # Low hipped crown with a gentler pitch at the drip edge.
    for k in range(23):
        def point(t):
            return A(0,16.17+3.24*(.63*t+.37*t*t),eave*(1-t))
        p=point(k/23)
        d=point((k+1)/23)-p
        course(s,p,unit(d),np.linalg.norm(d),p[2]*a,k%2)
        if k%2==0:
            start=p-X*p[2]*a+Y*.085
            end=point(min(1,(k+2)/23))
            beam(s,start,end-X*end[2]*a+Y*.085,.154,.103,LEAD,IRON)
    return s


def battered_foot(s,x):
    """A splayed apron below the lower loops. Stay out of the central road."""
    for row in range(5):
        n=11+row%2
        edges=np.linspace(-0.819,0.819,n+1)
        edges[1:-1]+=s.r.uniform(-.026,.026,n-1)
        for left,right in zip(edges[:-1],edges[1:]):
            a=(left+right)/2
            y=-.71+.52*row
            r=5.385-.176*max(0,y+.16)
            # Tilt each block inward toward the narrower drum.
            s.block((x+r*np.sin(a),y,r*np.cos(a)),
                    (r*(right-left)*.498,.268,.242),heading(a)@turn(X,.182),
                    .032,5,tone=A(.812,.78,.727)*s.r.uniform(.72,1.13))
    # A pair of shallow stepped buttresses between the radial loops.
    for a in (-.43,.43):
        q=heading(a)
        for k in range(10):
            h=.462
            d=.59-.019*k
            s.block(A(x,0,0)+q@A(0,-.33+h*k,4.558+d),
                    (.412,h*.493,d),q,.03,5,tone=A(.82,.79,.747)*s.r.uniform(.79,1.11))
        s.block(A(x,0,0)+q@A(0,4.337,4.988),(.443,.184,.632),
                q@turn(X,.695),.025,5,tone=.735)
    # Dressed stone jambs and lintels. No fill within the .26 m embrasures.
    for a in (-.75,0,.75):
        q=heading(a)
        for y in (3.2,8.2):
            for side in (-1,1):
                for k in range(3):
                    s.block(A(x,0,0)+q@A(side*.326,y+.25+.5*k,4.705),
                            (.146,.248,.136),q,.018,5,tone=.686)
            for h in (y-.176,y+1.676):
                s.block(A(x,0,0)+q@A(0,h,4.718),(.506,.149,.159),q,.021,5,tone=.754)


def tower(s,x,seed):
    for k in range(8):
        s.join(tower_bay(seed+k),heading(k*np.pi/4),(x,0,0))
    r=5.68/np.cos(np.pi/8)
    shape=[(r,16.008)]+[(r*(1-t),16.15+3.24*(.63*t+.37*t*t))
                      for t in np.linspace(0,.999,12)]+[(.006,19.22),(r,16.008)]
    s.lathe(shape,WOOD,.292,8,(x,0,0),heading(np.pi/8))
    s.lathe([(.38,19.28),(.2,19.48),(.108,19.57),(.012,19.64)],IRON,LEAD,12,(x,0,0))
    battered_foot(s,x)


def face(s):
    """Lime panels over the stone headhouse. Keep x=+/-3.20 firing ports open."""
    def plaster(l,r,b,t):
        s.block(((l+r)*.5,(b+t)*.5,4.084),((r-l)*.5,(t-b)*.5,.13),
                slot=PLASTER,wear=.025,fine=7,tone=LIME*s.r.uniform(.9,1.04))
    for y,width in ((8.36,.235),(10.104,.18),(12.27,.24)):
        span=3.505 if y<9 else 5.77
        beam(s,(-span,y,4.246),(span,y,4.246),width)
    for x in [-5.38,-4.78,-3.52,-2.78,-2.038,-.71,.71,2.038,2.78,3.52,4.78,5.38]:
        beam(s,(x,8.31,4.247),(x,12.35,4.247),.185)
    for sign in (-1,1):
        # Return each end into the curved drum to close the oblique sightline.
        bay=sorted((5.38*sign,6.34*sign))
        plaster(*bay,8.385,12.29)
        for y in (8.36,10.104,12.27):
            beam(s,(sign*5.54,y,4.246),(sign*6.47,y,4.246),.202)
        for left,right in ((.71,2.038),(2.038,2.78),(4.78,5.38)):
            l,r=sorted((left*sign,right*sign))
            plaster(l,r,8.402,10.11)
        for left,right in ((2.038,2.78),(2.78,3.52),(3.52,4.78),(4.78,5.38)):
            l,r=sorted((left*sign,right*sign))
            plaster(l,r,10.105,12.27)
        for a,b in ((.74,2.01),(5.28,4.81)):
            beam(s,(sign*a,8.45,4.236),(sign*b,10.05,4.236),.165)
        for y in (8.389,10.105):
            beam(s,(sign*3.52,y,3.51),(sign*3.6,y,4.276),.163)
        for x in (2.81,3.52):
            s.block((sign*x,9.245,3.813),(.086,.846,.388),slot=WOOD,tone=.4,wear=.01)
        # Deep casements, rebated sill and individually pinned glazing bars.
        x=sign*1.374
        s.block((x,11.17,4.087),(.642,1.043,.035),slot=WOOD,wear=.008,tone=.105)
        for y in (10.37,11.932):
            beam(s,(x-.63,y,4.299),(x+.63,y,4.299),.142,.244)
        for dx in (-.49,.49):
            beam(s,(x+dx,10.41,4.3),(x+dx,11.9,4.3),.135)
        for dx in (-.147,.147):
            beam(s,(x+dx,10.414,4.232),(x+dx,11.876,4.232),.039,tone=.64)
        for y in (10.76,11.15,11.54):
            beam(s,(x-.47,y,4.242),(x+.47,y,4.242),.04,tone=.62)
    plaster(-.715,.715,10.104,12.28)
    for x in np.linspace(-.6,.6,7):
        beam(s,(x,8.38,4.145),(x,10.128,4.145),.194,.122,tone=.625)
    for y in (8.61,9.856):
        beam(s,(-.65,y,4.27),(.49,y,4.27),.074,.039,LEAD,IRON)
    for x in np.linspace(-5.19,5.19,13):
        if abs(x)>3.5: continue
        beam(s,(x,8.297,3.254),(x,8.297,4.451),.187)
        beam(s,(x,12.256,3.713),(x,12.528,4.821),.141)
    # Weatherboard soffit under the projection. No vertex below the archivolt.
    s.block((0,8.285,3.767),(3.49,.063,.561),slot=WOOD,tone=.42,wear=.007)


def centre_roof(s):
    # Keep ridge and eaves embedded in each tower, covering the old merlons.
    for sign in (-1,1):
        p=A(0,12.672,4.892*sign)
        slope=A(0,2.933,-4.892*sign)
        angle=np.arctan2(2.933,4.892)*sign
        s.block(p+slope/2-.108*Y,(5.87,.088,np.linalg.norm(slope)/2),
                turn(X,angle),.004,7,slot=WOOD,tone=.33)
        beam(s,(-5.915,12.573,p[2]),(5.915,12.573,p[2]),.181)
        for k in range(21):
            course(s,p+slope*k/21,unit(slope),np.linalg.norm(slope)/21,5.894,k%2)
    for x in np.arange(-5.9,5.9,.484):
        s.lathe([(.134,0),(.155,.507),(.124,.532)],IRON,LEAD,12,
                (x,15.609,0),turn(Z,-np.pi/2))


def gate_gallery():
    s=Piece(202602)
    for x,seed in ((-8,621),(8,638)):
        tower(s,x,seed)
    face(s)
    centre_roof(s)
    return s


def export(folder):
    folder.mkdir(parents=True,exist_ok=True)
    p,n,uv,c,f,slots=gate_gallery().save(str(folder),'gate_gallery')
    assert all(np.isfinite(a).all() for a in (p,n,uv,c))
    assert np.linalg.norm(n,axis=1).min()>.5
    data=(folder/'gate_gallery.sprop').read_bytes()
    v,t,m,length,size=struct.unpack('<5I',data[4:24])
    assert data[:4]==b'SPRP' and len(data)==48+size and t==len(f)
    body=zlib.decompress(data[48:])
    assert len(body)==length==20*v+12*t+8*m
    decoded=np.frombuffer(body,'<i4',3*t,20*v).reshape(3,t).cumsum(1).T
    assert np.array_equal(decoded,f) and decoded.min()>=0 and decoded.max()<v
    low=p[f].min(1)
    high=p[f].max(1)
    def clear(a,b):
        assert not ((low<b)&(high>a)).all(1).any(),(a,b)
    clear((-3.8,-2,-8),(3.8,8,8))
    clear((-16,-1,-9),(16,10.3,-3.45))
    for x in (-3.2,3.2):
        clear((x-.13,8.5,3.43),(x+.13,9.9,5.))
    # Test tower slit volumes in the same local radial frame as the base gate.
    subset=f[(low[:,1]<10)&(high[:,1]>3)]
    for x in (-8,8):
        for a in (-.75,0,.75):
            pts=(p-A(x,0,0))@heading(a)
            lo,hi=pts[subset].min(1),pts[subset].max(1)
            for sill in (3.2,8.2):
                assert not ((lo<A(.13,sill+1.5,5.7))&
                            (hi>A(-.13,sill,4.24))).all(1).any(),(x,a,sill)
    print('XYZ bounds',p.min(0).round(3),p.max(0).round(3))


if __name__=='__main__':
    export(Path(sys.argv[1]))
