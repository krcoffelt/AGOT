"""Three occupied timber bays for one side of a Tumbleton house.
Run village_porches.py [output_dir] [porch_weaver ...]. Origin on rear wall
centre at grade. +Z faces the lane, metres Y up. No independent terrain snap.
"""
from pathlib import Path
import sys

import numpy as np
from pieces import A, Piece, STONE, WOOD, CLOTH, IRON, barrel, wheel, turn, heading, noise3, unit

X, Y, Z = np.eye(3)
TAU = 2*np.pi
ACROSS, FORWARD = turn(Z,-np.pi/2), turn(X,np.pi/2)
OAK, PINE = A(.64,.539,.436), A(.991,.849,.597)
LIME = A(1.095,1.025,.91)
BLACK, BRASS = A(.395,.369,.334), A(1.21,.927,.417)
BLUE, TEAL, RUST = A(.074,.136,.242), A(.081,.223,.185), A(.493,.087,.045)
GOLD, FLAX = A(.71,.378,.092), A(.867,.745,.542)
BOTH = (-1,1)


def beam(s,a,b,w=.1,h=None,tone=OAK,up=Z,slot=WOOD):
    h = w if h is None else h
    a,b = A(*a),A(*b)
    if abs(up@unit(b-a))>.97:
        up = Y
    s.bar([a,b],w,h,slot,up=up,rough=min(.009,.046*min(w,h)),sides=8,
          tone=tone*s.r.uniform(.82,1.08),seg=.32)


def rod(s,pts,d=.021,tone=BLACK,slot=IRON,up=Z):
    if abs(unit(np.subtract(pts[-1],pts[0]))@up)>.97:
        up = X
    s.bar(pts,d,d,slot,up=up,tone=tone,square=2,sides=7,seg=.057,rough=.0012)


def nail(s,at,r=.016,metal=BLACK):
    s.lathe([(r,-.025),(r,.002),(r*.68,.008),(.001,.009)],IRON,metal,7,at,FORWARD)


def surface(s,p,tint,mat,back=False):
    m,n = p.shape[:2]
    a = (np.arange(m-1)[:,None]*n+np.arange(n-1)).ravel()
    tri = np.r_[np.c_[a,a+n,a+1],np.c_[a+1,a+n,a+n+1]]
    uv = np.stack(np.meshgrid(np.linspace(0,1,m),np.linspace(0,1,n),indexing='ij'),2)
    pts = p.reshape(-1,3)
    s.add(pts,uv.reshape(-1,2),tri,mat,tint)
    if back:
        s.add(pts,uv.reshape(-1,2),tri[:,::-1],mat,np.multiply(tint,.81))


def height(z,kind):
    return (2.81,2.761,2.864)[kind]-(.294,.241,.312)[kind]*z


def roofing(s,kind):
    """Backed by rough boards, three different overlapping coverings."""
    def h(z):
        return height(z,kind)
    for x in np.linspace(-1.39,1.39,7):
        beam(s,(x,h(.092)-.106,.092),(x,h(1.671)-.106,1.671),.091,.133,up=Y)
    for j in range(9):
        z = .113+.184*j
        beam(s,(-1.511,h(z)-.036,z),(1.511,h(z)-.036,z),.19,.052,OAK*.81,Y)
    if kind==0:
        # Curved pantiles in alternating terracotta shades. A return at each
        # lip gives the last course a real shadow on the underside.
        for j in range(6):
            z = 1.702-.265*j
            for i in range(16):
                x = (i-7.5)*.192
                u,t = np.meshgrid(np.linspace(-1,1,7),np.array([0.,.018,.173,.363]),indexing='ij')
                pz = z-t+s.r.uniform(-.006,.006)
                arch = .072*np.cos(u*np.pi/2)
                y = h(pz)+arch+.021-.051*t
                y[:,0] -= .035
                col = A(1.022,.516,.345)*s.r.uniform(.71,1.185)
                surface(s,np.stack([x+u*.098,y,pz],2),col,STONE,True)
    else:
        count,rows = (13,6) if kind==1 else (16,7)
        step = 1.625/rows
        for i in range(rows):
            z = 1.676-i*step
            edges = np.linspace(-1.546,1.546,count+1)
            if i%2:
                edges = np.r_[edges[0],(edges[1:]+edges[:-1])*.5,edges[-1]]
            for a,b in zip(edges,edges[1:]):
                deep = step+(.066 if i<rows-1 else .021)
                depth = z-deep/2+s.r.uniform(-.012,.012)
                tint = (A(.831,.72,.563) if kind==1 else A(.53,.551,.539))*s.r.uniform(.76,1.17)
                s.block(((a+b)/2,h(depth)+.022,depth),((b-a)*.499,.021,deep*.513),
                        turn(X,np.arctan((.241,.312)[kind-1])-.088),fine=4,wear=.004,
                        slot=WOOD if kind==1 else STONE,tone=tint,skip=((1,-1),))
    for sign in BOTH:
        x = sign*1.533
        beam(s,(x,h(.053),.053),(x,h(1.69),1.69),.087,.128,OAK*.89,Y)
    beam(s,(-1.566,h(1.644)-.072,1.646),(1.566,h(1.644)-.072,1.646),.133,.073)


def shell(s,kind):
    """A low boarded platform sits on worn masonry over short sunk feet."""
    for sign in BOTH:
        x = sign*1.39
        for z in (.181,1.46):
            s.block((x,-.067,z),(.166,.213,.16),tone=LIME*s.r.uniform(.79,.99),wear=.013)
            s.block((x,.147,z),(.143,.053,.134),tone=LIME,wear=.009)
            beam(s,(x,.16,z),(x,height(z,kind)-.12,z),.151,.157)
            beam(s,(x,.282,z),(x,.347,z),.165,.169,BLACK,Z,IRON)
        beam(s,(x,height(1.46,kind)-.708,1.456),
             (x-sign*.511,height(1.46,kind)-.225,1.46),.103,.108)
        beam(s,(x,1.647,1.46),(x,2.372,.811),.116,.118,up=X)
        for y in (.314,height(1.46,kind)-.627,height(1.46,kind)-.22):
            nail(s,(x,y,1.543),.021)
        beam(s,(x,.055,.122),(x,.055,1.512),.131,.123,up=Y)
    for z in (.181,1.46):
        y = height(z,kind)-.218
        beam(s,(-1.511,y,z),(1.511,y,z),.157,.147)
        for x in (-1.31,1.31):
            nail(s,(x,y,z+.074),.018,BRASS*.72)
    for z in (.177,.802,1.458):
        beam(s,(-1.36,.043,z),(1.36,.043,z),.134,.14)
    for j in range(8):
        z = .204+.184*j
        beam(s,(-1.306,.127,z),(1.306,.127,z),.183,.063,PINE*.79,Y)
        for x in (-1.225,1.222):
            s.lathe([(.012,.153),(.011,.164),(.001,.167)],IRON,BLACK,6,(x,0,z))
    # Place the working rails forward of the widest swept shutter leaf.
    for sign in BOTH:
        for y in (.414,.648):
            if kind!=1 or sign<0:
                beam(s,(sign*1.388,y,.171),(sign*1.388,y,1.456),.087,.114,up=X)
    roofing(s,kind)


def bench(s,x,z,w,h,depth):
    for sign in BOTH:
        a = x+sign*(w/2-.097)
        for q in BOTH:
            beam(s,(a,.147,z+q*depth*.405),(a,h-.05,z+q*depth*.339),.083)
        beam(s,(a,.351,z-depth*.43),(a,.351,z+depth*.43),.06)
        beam(s,(x-w*.47,h-.113,z+sign*depth*.342),(x+w*.47,h-.113,z+sign*depth*.342),.102,.057)
        nail(s,(a,h-.113,z+depth*.342+.03))
    for dz in (-1,0,1):
        beam(s,(x-w/2,h-.036,z+dz*depth/3),(x+w/2,h-.036,z+dz*depth/3),depth*.331,.073,PINE*.87,Y)


def textile(s,x,width,y0,drop,z,tone,other,length=0):
    """An embroidered fringe and double border following each irregular fold."""
    u,v = np.meshgrid(np.linspace(-.5,.5,41),np.linspace(0,1,28),indexing='ij')
    wave = .021*np.sin(27*u+1.43*v)+.011*np.sin(55*u-.42*v)
    y = y0-drop*v+.012*np.sin(16*u)*v**4
    dz = z+wave*(.47+.53*v)+.034*np.sin(v*3.14)+length*v
    pts = np.stack([x+width*u,y,dz],2)
    motif = abs(abs(u*6-np.round(u*6))+abs((v-.69)*5)-.38)<.092
    stripe = (abs(u)>.442)|(abs(v-.896)<.019)|(abs(v-.807)<.019)|(abs(v-.152)<.019)
    col = np.where((motif|stripe)[...,None],other,tone)
    col *= (.9+wave*3)[...,None]
    surface(s,pts[::-1],col[::-1].reshape(-1,3),CLOTH,True)
    for a in pts[::2,-1]:
        rod(s,[a,a-Y*s.r.uniform(.04,.063)+Z*.008],.007,other,CLOTH)


def roll(s,at,length,radius,tone):
    r = radius
    s.lathe([(.006,-length/2),(r*.952,-length/2),(r,-length/2+.011),
             (r,length/2-.008),(r*.956,length/2),(.006,length/2)],CLOTH,tone,21,at,ACROSS,.009)
    for q in (-.375,.375):
        s.lathe([(r,q*length-.009),(r+.005,q*length-.009),(r+.005,q*length+.009),
                 (r,q*length+.009)],CLOTH,FLAX,21,at,ACROSS)


def porch_weaver():
    s = Piece(1691)
    shell(s,0)
    # Wide upright drawloom with a partially woven hanging, shuttle and heddles.
    for a in (-1.162,-.034):
        beam(s,(a,.153,.863),(a,1.978,.623),.078,.081,PINE)
        beam(s,(a,.221,.511),(a,.221,1.141),.106,.119)
        beam(s,(a,.203,1.08),(a,.707,.802),.055,.063)
    for y,z in ((.576,.805),(1.88,.645)):
        rod(s,[(-1.25,y,z),(.061,y,z)],.087,OAK,WOOD)
    for i,x in enumerate(np.linspace(-1.073,-.119,43)):
        rod(s,[(x,1.875,.662),(x,1.326,.789+(i%2)*.018),(x,1.132,.827)],
            .008,FLAX if i%7 else GOLD,CLOTH)
    beam(s,(-1.153,1.341,.815),(-.036,1.341,.815),.035,.056,PINE)
    textile(s,-.595,.978,1.151,.623,.836,TEAL,GOLD,.024)
    beam(s,(-1.075,1.129,.866),(-.102,1.129,.866),.024,.026,PINE)
    bench(s,.703,1.158,1.142,.865,.578)
    for i,tone in enumerate((RUST,TEAL,BLUE,GOLD)):
        roll(s,(.669,.946+i*.119,1.117+(i%2)*.069),.687+i*.021,.071,tone)
    for i,tone in enumerate((FLAX,GOLD,RUST)):
        x = .287+i*.177
        s.lathe([(.036,0),(.058,.022),(.063,.107),(.032,.161),(.009,.175)],CLOTH,tone,14,
                (x,.865,1.379))
    # Draped sample over the lintel and a smaller piece on the rail.
    rod(s,[(.353,1.967,1.504),(1.421,1.967,1.504)],.044,OAK,WOOD)
    for x in (.393,1.31):
        rod(s,[(x,2.145,1.46),(x,1.964,1.51)],.016,FLAX,CLOTH)
    textile(s,.919,.743,1.98,.551,1.533,BLUE,FLAX)
    textile(s,.947,.455,.893,.511,1.466,RUST,GOLD)
    for x in (-1.218,-.042):
        for y in (.58,1.88):
            nail(s,(x,y,.866 if y<1 else .7),.018)
    return s


def hoop(s,at,radius,rot=np.eye(3)):
    r = radius
    s.lathe([(r-.009,-.018),(r+.007,-.018),(r+.007,.019),(r-.009,.019),
             (r-.009,-.018)],IRON,BLACK*1.25,35,at,rot,.007)


def hammer(s,origin,angle):
    local = Piece(813)
    rod(local,[(0,0,0),(0,.375,0)],.034,PINE,WOOD)
    beam(local,(-.097,.328,0),(.113,.328,0),.081,.091,BLACK,Z,IRON)
    for sign in BOTH:
        beam(local,(sign*.084,.328,.002),(sign*.063,.328,.002),.091,.097,BLACK*1.65,Z,IRON)
    s.join(local,turn(Z,angle),origin)


def porch_cooper():
    s = Piece(1692)
    shell(s,1)
    # An open tun on the anvil block. The staves are sprung against two bands,
    # with a short section still missing and the next two waiting by the post.
    s.block((.642,.231,1.013),(.435,.081,.414),slot=WOOD,tone=OAK,wear=.019)
    for i in range(20):
        ang = i*TAU/22
        d = A(np.sin(ang),0,np.cos(ang))
        base = A(.642,.309,1.013)
        height = s.r.uniform(.883,.957)
        pts = [base+d*(.302+.082*np.sin(t*np.pi))+Y*t*height for t in np.linspace(0,1,9)]
        s.bar(pts,.103,.034,WOOD,up=d,sides=8,tone=PINE*s.r.uniform(.65,.997),seg=.093,
              taper=(.858,.871),rough=.002)
    for y,r in ((.463,.347),(.726,.392),(.969,.379)):
        hoop(s,(.642,y,1.013),r)
    for i in range(2):
        beam(s,(1.057+i*.104,.157,.849),(1.151+i*.116,1.414,.579),.099,.043,PINE)
    # The two courses of barrels sit in a timber cradle clear of ground damp.
    for z in (.564,1.011):
        beam(s,(-1.269,.211,z),(-.135,.211,z),.132,.118,OAK,Y)
        for x in (-1.195,-.717,-.235):
            s.block((x,.293,z),(.047,.048,.061),tone=PINE,slot=WOOD,wear=.006,fine=4)
    for y,x,z,k in ((.516,-.974,.79,.828),(.514,-.46,.787,.815),
                    (.913,-.727,.772,.758)):
        barrel(s,(x,y,z),FORWARD,k)
    bench(s,-.644,1.371,1.26,.726,.368)
    hammer(s,(-.742,.772,1.41),-np.pi/2)
    rod(s,[(-1.166,.788,1.322),(-.904,.76,1.322)],.049,PINE,WOOD)
    beam(s,(-.935,.76,1.322),(-.794,.76,1.322),.054,.018,BLACK,Y,IRON)
    for j in range(14):
        theta = np.linspace(0,TAU*s.r.uniform(.64,1.58),16)
        x,z = s.r.uniform(-1.09,-.704),s.r.uniform(1.254,1.466)
        radius = s.r.uniform(.013,.033)
        rod(s,np.c_[x+radius*np.sin(theta),.73+radius*(1-np.cos(theta)),z+.007*theta],
            .006,PINE*1.23,WOOD,up=Z)
    # Spare hoops hooked below the beam.
    for i in range(3):
        x = -.689-.047*i
        hook = 1.526+.044*i
        rod(s,[(x,2.145,1.467),(x,1.949,hook-.035),(x,1.93,hook+.023),
               (x,1.99,hook+.051)],.017)
        hoop(s,(x,1.948-.291+i*.023,hook),.291-i*.023,FORWARD)
    return s


def porch_mender():
    s = Piece(1693)
    shell(s,2)
    # Wheelwright's repair bay. One wheel is on the axle stand, the other
    # is missing a section of felloe and still needs two spokes.
    for x in (-.928,-.463):
        beam(s,(x,.165,.712),(x,.984,.816),.123)
        beam(s,(x,.193,1.329),(x,.812,.782),.073)
    beam(s,(-1.14,.899,.808),(-.26,.899,.808),.146,.145)
    rod(s,[(-.72,.927,.795),(-.72,.927,1.314)],.077,PINE,WOOD,X)
    wheel(s,.524,(-.72,.927,1.111),np.eye(3))
    wheel(s,.384,(.696,.631,.716),heading(.109),1)
    bench(s,.61,1.326,1.255,.859,.48)
    hammer(s,(.256,.908,1.386),-np.pi/2)
    for i in range(5):
        beam(s,(.702,.875+.031*i,1.281),(.98+.028*i,.882+.031*i,1.196),.033,.049,PINE)
    # Pegboard of different sized repair tools, leather ties and spare hooks.
    for x in (.117,1.223):
        beam(s,(x,1.381,.977),(x,2.329,.977),.061,.065)
    for y in (1.41,1.639,1.737):
        beam(s,(.022,y,.981),(1.305,y,.981),.093,.082,PINE*.77)
    for i in range(7):
        x = .155+.155*i
        rod(s,[(x,1.658,1.012),(x,1.681,1.109)],.025)
        if i in (0,4):
            hammer(s,(x,1.366,1.061),.07)
        elif i in (1,3,5):
            length = s.r.uniform(.24,.4)
            rod(s,[(x,1.74,1.06),(x,1.616,1.06)],.055,PINE,WOOD)
            beam(s,(x,1.635,1.063),(x,1.624-length,1.063),.026,.021,BLACK,Z,IRON)
            beam(s,(x,1.69-length,1.063),(x,1.603-length,1.063),.049,.021,BLACK*1.59,Z,IRON)
        else:
            for side in BOTH:
                rod(s,[(x+.044*side,1.22,1.063),(x,1.497,1.065),
                       (x-.067*side,1.622,1.064),(x,1.699,1.065)],.019)
            nail(s,(x,1.478,1.085),.014,BRASS)
    textile(s,.904,.43,.882,.365,1.602,A(.345,.143,.064),A(.466,.189,.069))
    # A swinging iron lantern with horn panes and a cap under the front eaves.
    at = A(-1.042,1.639,1.406)
    rod(s,[at+Y*.387,at+Y*.518],.015)
    s.lathe([(.002,.035),(.087,.072),(.088,.248),(.002,.26)],CLOTH,FLAX*.86,6,at)
    s.lathe([(.001,.013),(.113,.037),(.108,.082),(.089,.088)],IRON,BLACK,6,at)
    s.lathe([(.092,.242),(.129,.259),(.047,.343),(.027,.406),(.001,.409)],IRON,BLACK,6,at)
    for t in np.arange(6)*TAU/6:
        foot = at + A(np.cos(t),0,np.sin(t))*.093
        rod(s,[foot+.046*Y,foot+.268*Y],.014)
    return s


BUILD = {k.__name__: k for k in (porch_weaver,porch_cooper,porch_mender)}


def bake(dest,key):
    s = BUILD[key]()
    for i,(p,n,uv,c,f,slot) in enumerate(s.parts):
        # Soil and rain darken the upright feet, and the sky bleaches the roof.
        shade = 1+.113*noise3(p*A(2.69,1.16,2.75),27)
        shade -= .31*np.clip(1-p[:,1]/.85,0,1)
        if slot==WOOD:
            shade += noise3(p*7.44,39)*.076
        s.parts[i] = p,n,uv,c*shade[:,None],f,slot
    verts = np.concatenate([p for p,*_ in s.parts])
    lo,hi = verts.min(0),verts.max(0)
    print(key,lo.round(4),hi.round(4))
    assert (lo>=A(-1.60,-.30,0)).all() and (hi<=A(1.60,3.,1.74)).all()
    p,n,u,c,f,m = s.save(dest,key)
    assert all(np.isfinite(a).all() for a in (p,n,u,c))
    assert f.min()>=0 and f.max()<len(p)


if __name__=='__main__':
    out = Path(sys.argv[1]) if len(sys.argv)>1 else (
        Path(__file__).resolve().parents[2]/'unreal/Strand/Saved/Scenery/PorchDelivery')
    out.mkdir(exist_ok=True,parents=True)
    for name in sys.argv[2:] or BUILD:
        bake(out,name)
