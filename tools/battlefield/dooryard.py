"""Street gardens, laid out against Z=0 with the street to +Z, metres Y up.
python dooryard.py OUTPUT_DIR
"""
import os
import sys
import numpy as np
from pieces import A, GRASS, IRON, STONE, WOOD, Piece, heading, unit

UP = A(0,1,0)
OUT = A(0,0,1)
OAK = A(.62,.51,.39)
ROSE = A(1.72,.068,.102)
SAGE = A(.31,.46,.206)
GREEN = A(.163,.313,.064)


def foliage(s, roots, size, tint, lean):
    """Pointed foliage with a folded midrib and curled tips."""
    r = s.r
    n = len(roots)
    direction = unit(lean + r.normal(0,.69,roots.shape))
    side = unit(np.cross(direction,UP+r.normal(0,.26,roots.shape)))
    lift = unit(np.cross(side,direction))
    length = size*r.uniform(.59,1.24,(n,1))
    middle = roots+length*direction*.48
    vertices = np.stack([roots,middle-side*length*.285,middle+lift*length*.105,
                         middle+side*length*.285,roots+length*(direction-.165*UP)],1)
    vertices[:,:,1] = np.maximum(vertices[:,:,1],-.012 + vertices[:,:,1]*.06)
    faces = np.array([[0,2,1],[2,4,1],[0,3,2],[2,3,4]])+np.arange(n)[:,None,None]*5
    light = np.clip(.79+.27*direction[:,1]+.20*direction[:,2],.46,1.2)
    c = tint*(light*r.uniform(.74,1.44,n))[:,None]
    colours = c[:,None]*A(.54,.91,1.18,.83,1.11)[None,:,None]
    s.add(vertices.reshape(-1,3),np.zeros((5*n,2)),faces.reshape(-1,3),GRASS,
          colours.reshape(-1,3),N=np.repeat(unit(lift+.42*UP+.18*OUT),5,0))


def flowers(s, roots, normal, size, colour, double=False):
    """Cupped petals, pale centres and a second whorl on the climbing roses."""
    r = s.r
    n = len(roots)
    normal = unit(np.broadcast_to(normal,roots.shape)+r.normal(0,.27,roots.shape))
    u = unit(np.cross(normal,r.normal(size=roots.shape)))
    v = np.cross(normal,u)
    radius = r.uniform(.68,1.25,(n,1))*size
    tone = colour*r.uniform(.78,1.13,(n,1))
    for layer in range(2 if double else 1):
        count = 7 if double else 5
        phase = r.uniform(0,6.283,(n,1))
        a = np.arange(count*3)*2*np.pi/(3*count)+phase
        radial = u[:,None]*np.cos(a)[...,None]+v[:,None]*np.sin(a)[...,None]
        spread = np.tile([.51,1.,.98],count)[None,:]*radius*(1-.39*layer)
        height = np.tile([.18,.36,.31],count)[None,:]*radius*(1+.47*layer)
        pts = roots[:,None]+radial*spread[...,None]+normal[:,None]*height[...,None]
        center = roots+normal*radius*(.05+.09*layer)
        points = np.concatenate([center[:,None],pts],1)
        j = np.arange(3*count)
        f = np.stack([0*j,j+1,(j+1)%len(j)+1],1)+np.arange(n)[:,None,None]*(len(j)+1)
        c = np.repeat(tone[:,None],1+len(j),1)
        c[:,0] = A(1.82,1.06,.193) if not double or layer else colour*.46
        c[:,1::3] *= .65
        s.add(points.reshape(-1,3),np.zeros((points.size//3,2)),f.reshape(-1,3),
              GRASS,c.reshape(-1,3),N=np.repeat(normal,1+len(j),0))


def trellis():
    s = Piece(1231)
    r = s.r
    for x in (-1.,1.):
        s.bar([(x,-.15,.088),(x,2.99,.088)],.093,.083,up=OUT,rough=.005,tone=OAK)
        s.bar([(x,-.035,.43),(x,.67,.095)],.061,.064,up=(1,0,0),rough=.003,tone=OAK)
    for x in np.linspace(-.75,.75,7):
        s.bar([(x,.15,.108),(x,2.91,.108)],.04,.035,up=OUT,rough=.002,tone=OAK*.88)
    for y in np.arange(.197,3,.333):
        s.bar([(-1.071,y,.145),(.03,y-.032,.141),(1.071,y,.145)],.032,.052,
              up=OUT,tone=OAK*r.uniform(.82,1.21),rough=.003)
        for x in (-1.,1.):
            s.bar([(x,y,.158),(x,y,.173)],.029,.029,IRON,sides=6,rough=.001,tone=.5)
    blooms = []
    for i in range(8):
        t = np.linspace(0,1,36)
        base = -.67 if i<5 else .78
        tip = (-1.,-.56,-.11,.29,.93,.58,.93,.09)[i]
        high = (2.43,2.98,3.05,2.86,2.73,1.34,2.67,1.92)[i]
        x = base+(tip-base)*t+.118*np.sin(t*12+i)
        path = np.stack([x,high*t-.04,.239+.071*np.sin(t*14+i)],1)
        s.bar(path,.044,.04,up=OUT,square=2,sides=6,seg=.045,taper=(1,.3),rough=.002,tone=.39)
        for index in range(3,35,2):
            start = path[index]
            stop = start+A(r.uniform(-.186,.186),r.uniform(.032,.23),r.uniform(.059,.19))
            s.bar([start,stop],.013,.013,up=(1,0,0),square=2,sides=5,rough=.001,tone=.47)
            nodes = start+(stop-start)*r.random((39,1))
            foliage(s,nodes,.154,GREEN*r.uniform(.75,1.31),OUT*.36)
            if r.random()<.42 and index>6:
                cluster = stop+r.normal(0,.037,(r.integers(3,7),3))
                for head in cluster:
                    s.bar([stop,head],.005,.005,GRASS,tone=GREEN,sides=4,rough=.0004)
                blooms.extend(cluster)
    flowers(s,np.asarray(blooms),OUT+.25*UP,.055,ROSE,True)
    return s


def tub(s, foot, scale):
    """Repurposed cask with individually cut staves and iron hoops."""
    for angle in np.arange(22)*np.pi/11:
        rot = heading(angle)
        p = foot+scale*(rot @ A(0,.279,.282))
        s.block(p,scale*A(.039,.281+s.r.uniform(-.01,.01),.023),rot,
                slot=WOOD,wear=.003,tone=OAK*s.r.uniform(.78,1.22))
    for y in (.084,.421,.512):
        profile = [(.297,y-.017),(.318,y-.017),(.318,y+.017),(.297,y+.017)]
        s.lathe(np.asarray(profile)*scale,IRON,.48,32,foot)
    s.lathe(np.asarray([(.266,.01),(.271,.501),(.001,.508)])*scale,STONE,
            A(.206,.156,.105),32,foot)
    return foot+UP*.503*scale


def planter(s,foot,scale):
    profile = [(.145,0),(.144,.031),(.227,.249),(.219,.31),(.189,.35),
               (.221,.36),(.222,.401),(.19,.403),(.164,.351),(.001,.346)]
    s.lathe(np.asarray(profile)*scale,STONE,A(1.45,.565,.287),32,foot,dent=.018)
    for y in (.275,.311):
        rad = .228 if y<.3 else .22
        s.lathe(np.asarray([(rad-.006,y), (rad+.003,y+.011),(rad-.006,y+.022)])*scale,
                STONE,A(1.37,.936,.622),32,foot)
    return foot+UP*.352*scale


def herbs():
    s = Piece(1233)
    r = s.r
    beds = [
        (tub(s,A(-.87,0,.346),1.08),.78,SAGE,A(.68,.37,1.04)),
        (tub(s,A(.426,0,.308),.855),.58,GREEN,ROSE),
        (planter(s,A(-.29,0,.41),1.12),.34,GREEN,A(1.87,.81,.117)),
        (planter(s,A(.917,0,.462),.98),.65,SAGE,A(1.53,1.39,.92)),
        (planter(s,A(.025,0,.696),.63),.245,GREEN,ROSE)]
    for i,(base,h,leaf,petal) in enumerate(beds):
        heads = []
        for j in range(21):
            angle = 2.4*j
            ray = A(np.cos(angle),0,np.sin(angle))
            reach = r.uniform(.043,.265)*min(h*2,1.)
            start = base+.34*ray*reach
            end = base+ray*reach+UP*h*r.uniform(.56,1.1)
            s.bar([start,end],.011,.011,GRASS,up=OUT,sides=5,rough=.001,tone=leaf*.64)
            nodes = start+(end-start)*r.uniform(0,.78,(37,1))
            foliage(s,nodes,.123 if h>.45 else .094,leaf,ray*.45+UP*.45)
            if i==0:
                heads.extend(end-UP*np.linspace(0,.127,13)[:,None]+r.normal(0,.011,(13,3)))
            else:
                heads.extend(end+r.normal(0,.019,(3,3)))
        flowers(s,np.array(heads),UP+.66*OUT,.019 if i==0 else .033,petal)
    for x in np.linspace(-1.08,1.08,11):
        p = A(x,0,r.uniform(.679,.778))
        nodes = p+r.normal(0,(.061,.006,.048),(93,3))
        foliage(s,nodes,r.uniform(.115,.225),GREEN*r.uniform(.83,1.28),UP*.82)
    return s


def fit(s, high):
    p = np.concatenate([part[0] for part in s.parts])
    lo,hi = p.min(0),p.max(0)
    scale = A(2.49/(hi[0]-lo[0]),high/hi[1],min(1.,.943/(hi[2]-lo[2])))
    for i,(p,n,u,c,f,k) in enumerate(s.parts):
        p = (p-A((hi[0]+lo[0])/2,0,lo[2]))*scale
        s.parts[i] = p,unit(n/scale),u,c,f,k
    return s


if __name__=='__main__':
    os.makedirs(sys.argv[1],exist_ok=True)
    for name,make,height in [('door_vines',trellis,3.3),('door_herbs',herbs,1.36)]:
        s = fit(make(),height)
        p,n,u,c,f,k = s.save(sys.argv[1],name)
        assert all(np.isfinite(a).all() for a in (p,n,u,c))
        assert abs(p[:,0]).max()<=1.25 and p[:,2].min()>=0 and p[:,2].max()<.95
        print(p.min(0),p.max(0))

