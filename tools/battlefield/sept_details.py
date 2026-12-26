"""E05 market sept. Rebuild the masonry and slate around the original fittings.
Run with numpy and pieces.py. The first argument can be a different output folder.
"""
from pathlib import Path
import struct
import sys
import zlib

import numpy as np
from pieces import A, Piece, STONE, IRON, WOOD, TILE, heading, turn, unit

ROOT = Path(__file__).resolve().parents[2]/'unreal/Strand'
CREAM = A(1.18,1.124,1.018)
SLATE = A(.436,.477,.534)
BRONZE = A(.61,.525,.342)
PATINA = A(.33,.49,.423)
UP, OUT = A(0,1,0), A(0,0,1)
WALL, END = 3.92, 1.92
EAVES, PEAK = 5.43, 8.19
HIP = WALL+.29
SLOPE = (PEAK-EAVES)/(HIP-.78)


def fittings(s):
    """Preserve the actual registered door, step, furniture and lantern, including UVs."""
    backup = ROOT/'Saved/Scenery/BeforeDetail/market_sept.sprop'
    src = (backup if backup.is_file() else ROOT/'Art/Town/market_sept.sprop').read_bytes()
    count, nf, ng, size, packed, *bb = struct.unpack_from('<5I6f',src,4)
    assert src[:4]==b'SPRP' and len(src)==48+packed
    buf = zlib.decompress(src[48:])
    assert len(buf)==size
    def array(dtype, width, offset, length=count):
        return np.frombuffer(buf,dtype,width*length,offset).reshape(width,length).T
    q = array('<u2',3,0).cumsum(0)%65536
    v = bb[:3] + q/65535*(np.array(bb[3:])-bb[:3])
    n = array('i1',3,6*count)/127
    tex = array('<i4',2,9*count).cumsum(0)/2048
    rgb = array('u1',3,17*count)* (2/255)
    t = array('<i4',3,20*count,nf).cumsum(0)
    slots = np.frombuffer(buf,'<u4',2*ng,20*count+12*nf).reshape(-1,2)
    mat = np.repeat(slots[:,0],slots[:,1])
    p = v[t]
    at_door = (abs(p[:,:,0]).max(1)<1.26) & (p[:,:,2].min(1)>3.78)
    masks = [(WOOD,at_door & (p[:,:,1].max(1)<3.3)),
             (STONE,at_door & (abs(p[:,:,1]).max(1)<.165)),
             (IRON,at_door & (p[:,:,1].max(1)<2.1)),
             (IRON,p[:,:,1].min(1)>7.89)]
    # The replacement also writes the preserved fittings first in each
    # material slot. Exclude new studs or stonework when the live file
    # has already been replaced and the backup isn't available.
    for (k,mask),count_expected in zip(masks,(3648,192,1360,3496)):
        face = t[(mat==k)&mask][:count_expected]
        idx, remap = np.unique(face,return_inverse=True)
        assert len(face)==count_expected
        s.add(v[idx],tex[idx]*TILE[k],remap.reshape(-1,3),k,rgb[idx],N=n[idx])


def front(s, pts, tint, material=STONE):
    p = np.array(pts)
    tri = np.array([(0,i,i+1) for i in range(1,len(p)-1)])
    s.add(p,p[:,:2],tri,material,tint)


def edge(s,a,b,w,d,tint,up=OUT,slot=STONE):
    s.bar([a,b],w,d,slot,up=up,sides=8,rough=min(.004,w*.05),seg=.46,tone=tint)


def arch(s,w,start,spring,off,profile,tint):
    """Continuous stone moulding with two compass centres meeting at a cusp.
    Trace the reveal from the inner shadow to the projecting drip and back.
    """
    for sign in (-1,1):
        paths = []
        for dr,z in profile:
            # The innermost order follows the actual round door. Each outer
            # order rises higher until the drip meets at a Gothic point.
            centre = off+(.77*dr if w>.9 else 0)
            radius = w+dr+centre
            ang = np.linspace(0,np.arccos(centre/radius),15)
            x = sign*(radius*np.cos(ang)-centre)
            y = spring+radius*np.sin(ang)
            paths.append(np.vstack(([sign*(w+dr),start,z],
                                    np.column_stack((x,y,x*0+z)))))
        p = np.array(paths)
        m = p.shape[1]
        j = (np.arange(len(paths)-1)[:,None]*m+np.arange(m-1)).ravel()
        faces = np.r_[np.c_[j,j+m,j+1],np.c_[j+1,j+m,j+m+1]][:,::sign]
        lengths = np.r_[0,np.linalg.norm(np.diff(profile,axis=0),axis=1).cumsum()]
        uv = np.stack([np.broadcast_to(lengths[:,None],p.shape[:2]),
                       np.cumsum(np.linalg.norm(np.diff(p,axis=1,prepend=p[:,:1]),axis=2),axis=1)],2)
        s.add(p.reshape(-1,3),uv.reshape(-1,2),faces,STONE,tint)


def ashlar(s,half,entrance):
    """An irregular bond, with the depth of the joints backed by lime mortar."""
    w,spring,off = (1.,2.14,.05) if entrance else (.249,3.57,.22)
    y = -.88
    while y<5.15:
        high = min(s.r.uniform(.295,.436),5.15-y)
        if 5.15-y-high<.17:
            high = 5.15-y
        # Fit the face to the arch at the bottom of each course. The backing
        # under the moulding follows its curved profile more finely below.
        rise = max(y-spring,0)
        opening = max(0,np.sqrt(max(0,(w+.131+off)**2-rise**2))-off)
        spans = [(-half,-opening),(opening,half)] if opening>.06 else [(-half,half)]
        for left,right in spans:
            cuts = max(1,round((right-left)/s.r.uniform(.57,.87)))
            xs = np.linspace(left,right,cuts+1)
            xs[1:-1] += s.r.uniform(-.118,.118,len(xs)-2)
            for a,b in zip(xs,xs[1:]):
                damp = 1-.15*np.exp(-max(y,0))
                tint = CREAM*s.r.uniform(.78,.97)*damp
                s.block(((a+b)*.5,y+high*.5,s.r.uniform(-.159,-.148)),
                        ((b-a)*.5-.004,high*.5-.004,.159),tone=tint,
                        fine=4,wear=.013,skip=((2,-1),))
        y += high
    for sign in (-1,1):
        top = np.sqrt((w+off+.044)**2-off**2)
        ys = np.r_[-.91,spring+np.linspace(0,top,19),5.28]
        xs = np.maximum(0,np.sqrt(np.maximum(0,(w+off+.044)**2-np.maximum(0,ys-spring)**2))-off)
        for i in range(len(ys)-1):
            a,b = ys[i:i+2]
            pts = [(xs[i]*sign,a,-.057),(half*sign,a,-.057),
                   (half*sign,b,-.057),(xs[i+1]*sign,b,-.057)]
            front(s,pts[::sign],CREAM*.57)


def entrance(s):
    # Oak doors are at world z 3.85, just behind the inner order.
    front(s,[(-1.15,-.3,-.155),(1.15,-.3,-.155),(1.15,3.4,-.155),(-1.15,3.4,-.155)],.095,WOOD)
    arch(s,.994,.095,2.14,.067,[(0,-.12),(0,.113),(.045,.16),(.081,.15),
         (.104,.091),(.138,.097),(.149,.186),(.192,.236),(.232,.231),
         (.262,.189),(.322,.193),(.365,.32),(.405,.337),(.457,.297),(.46,-.1)],CREAM*.95)
    for sign in (-1,1):
        for x,z,rad in ((1.117,.154,.048),(1.286,.243,.055)):
            s.lathe([(rad*1.65,.095),(rad*1.65,.24),(rad,.31),(rad,2.),
                     (rad*1.48,2.07),(rad*1.56,2.15)],STONE,CREAM,10,(sign*x,0,z))
        for y in (.38,1.91):
            for x in (.215,.52,.88):
                s.lathe([(.028,0),(.026,.012),(.003,.026)],IRON,BRONZE,7,
                        (sign*x,y,.006),turn((1,0,0),np.pi/2))
        s.block((sign*1.28,2.145,.156),(.232,.064,.184),tone=CREAM,wear=.009)
    # The small seven-rayed badge remains above the portal, clear of the drip.
    centre = A(0,4.475,.042)
    s.lathe([(.38,-.069),(.38,.053),(.35,.087),(.306,.081),(.294,.038),(.001,.038)],
            STONE,CREAM,35,centre,turn((1,0,0),np.pi/2))
    s.lathe([(.293,.046),(.001,.046)],IRON,.24,35,centre,turn((1,0,0),np.pi/2))
    for a in np.arange(7)*np.pi*2/7:
        p = centre+OUT*.073
        s.bar([p,p+A(.281*np.sin(a),.281*np.cos(a),0)],.089,.041,IRON,up=OUT,
              tone=BRONZE*1.73,taper=(1,.055),sides=7,rough=.001)


def lancet(s):
    front(s,[(-.34,.77,-.286),(.34,.77,-.286),(.34,4.28,-.286),(-.34,4.28,-.286)],A(.059,.072,.078),IRON)
    arch(s,.24,.867,3.57,.22,[(0,-.30),(0,-.09),(.042,-.039),(.058,.053),
         (.086,.079),(.111,.05),(.121,-.006),(.164,.003),(.194,.037),(.218,-.06)],CREAM*.97)
    arch(s,.428,3.54,3.57,.22,[(0,-.042),(.002,.095),(.04,.124),(.086,.111),(.11,-.041)],CREAM)
    for x in (-.115,.115):
        edge(s,(x,.945,-.241),(x,3.81,-.241),.016,.018,.45,slot=IRON)
    for y in np.arange(1.02,3.8,.211):
        edge(s,(-.255,y,-.235),(.255,y,-.235),.014,.021,.495,slot=IRON)
    for sign in (-1,1):
        s.block((sign*.46,3.548,.023),(.099,.046,.12),tone=CREAM,fine=4,wear=.008)
    s.block((0,.878,-.047),(.477,.082,.26),turn((1,0,0),.099),tone=CREAM,wear=.014)


def pier(s):
    """Three receding orders with a splayed cap shedding rain to the outside."""
    for y0,y1,w,d in ((-.88,.07,.39,.38),(.07,.185,.424,.425),
                     (.185,.674,.344,.353),(.674,.82,.393,.398),
                     (.82,.963,.325,.32),(.963,3.935,.277,.272)):
        n = max(1,round((y1-y0)/.384))
        for y in np.linspace(y0,y1,n+1)[:-1]:
            h = (y1-y0)/n
            s.block((0,y+h/2,.066),(w,h/2-.002,d),tone=CREAM*s.r.uniform(.82,1.01),
                    wear=.016,fine=4)
    for j in range(3):
        y = 3.94+j*.36
        z = .071-j*.051
        s.block((0,y+.03,z),(.317-.014*j,.063,.307-.029*j),tone=CREAM,wear=.012)
        s.block((0,y+.194,z-.035),(.309-.011*j,.148,.237-.022*j),
                turn((1,0,0),-.32),tone=CREAM*s.r.uniform(.87,1),wear=.015)
    s.block((0,5.02,-.09),(.25,.163,.23),tone=CREAM,wear=.014)


def slate(s,low,high,count,tone):
    """Thin overlapping tapered courses on a plane, with a broken leading edge."""
    left,right = low
    a,b = high
    norm = unit(np.cross(right-left,a-left))
    if norm[1]<0:
        norm = -norm
    segments = np.linspace(0,1,count+1)
    segments[1:-1] += s.r.uniform(-.12,.12,count-1)/count
    blocks = []
    for x,y in zip(segments,segments[1:]):
        h = s.r.uniform(.026,.043)
        p = np.array([left+(right-left)*x,left+(right-left)*y,a+(b-a)*y,a+(b-a)*x])
        p[:2] += norm*h
        blocks.append(np.vstack((p,p+.021*norm)))
    f = np.array([[4,5,6],[4,6,7],[0,1,5],[0,5,4],[1,2,6],[1,6,5],[3,0,4],[3,4,7]])
    if np.dot(np.cross(right-left,a-left),norm)<0:
        f = f[:,::-1]
    tiles = np.array(blocks)[:,f].reshape(-1,3)
    indices = np.arange(len(tiles)).reshape(-1,3)
    u = unit(right-left)
    v = unit(np.cross(norm,u))
    tex = np.column_stack((tiles@u,tiles@v))
    colour = tone*s.r.uniform(.81,1.19,(count,1))*s.r.uniform(.968,1.035,(count,3))
    s.add(tiles,tex,indices,STONE,np.repeat(colour,24,axis=0))


def dormer(s):
    """Local origin at the bottom corner line of the roof light, front towards +Z."""
    for sign in (-1,1):
        side = [(.422*sign,-.09,-.03),(.422*sign,-.09,-.91),(.422*sign,.61,-.91),(.422*sign,.61,-.03)]
        front(s,side[::sign],SLATE*.63)
        edge(s,(sign*.419,-.075,.008),(sign*.419,.602,.008),.081,.135,SLATE*1.3)
        edge(s,(sign*.501,.475,.067),(0,1.087,.067),.106,.144,SLATE*1.52)
        for j in range(5):
            def strip(t):
                u = A(sign*.49*(1-t),.522+.565*t,.106)
                return u,u-A(0,0,1.52)
            slate(s,strip(j/5),strip((j+1.34)/5),8,SLATE*.95)
    front(s,[(-.421,-.05,-.019),(.421,-.05,-.019),(.421,.532,-.019),
             (0,1.014,-.019),(-.421,.532,-.019)],A(.098,.118,.13),WOOD)
    for y in np.arange(.128,.926,.086):
        w = min(.39,(1.019-y)*.85)
        edge(s,(-w,y,.009),(w,y,.009),.063,.048,PATINA*.71,slot=IRON)
    edge(s,(0,.08,.025),(0,.993,.025),.049,.049,PATINA*.93,slot=IRON)
    edge(s,(0,1.122,.135),(0,1.122,-1.37),.109,.103,SLATE*1.39,up=UP)
    s.block((0,1.15,.079),(.122,.041,.136),tone=SLATE*1.48,fine=4,wear=.006)
    s.block((0,.034,.023),(.493,.072,.124),tone=SLATE*1.64,wear=.012)


def roof(s,half,distance,window):
    # Roof contours are similar octagons. Shared hip lines cover the slate ends.
    ratio = HIP/WALL
    def section(t):
        y = EAVES+t*(PEAK-EAVES)
        size = ratio*(1-t)+(.78/WALL)*t
        return A(-half*size,y,distance*size), A(half*size,y,distance*size)
    a,b = section(0)
    c,d = section(1)
    front(s,[a,b,d,c],SLATE*.63)
    for j in range(21):
        low = section(j/21)
        n = max(3,round((low[1][0]-low[0][0])/.204))
        slate(s,low,section((j+1.46)/21),n,SLATE)
    edge(s,b+UP*.056,d+UP*.048,.117,.102,SLATE*1.27,up=UP)
    if window:
        detail = Piece(411)
        dormer(detail)
        s.join(detail,at=(0,EAVES+1.048*SLOPE+.055,HIP-1.048))


def build():
    s = Piece(7491)
    fittings(s)
    for k in range(8):
        rot = heading(k*np.pi/4)
        half,distance = ((END,WALL) if k%2==0 else
                         ((WALL-END)/np.sqrt(2),(WALL+END)/np.sqrt(2)))
        body = Piece(840+k)
        ashlar(body,half,k==0)
        # Continuous footing under the sill and threshold on sloping ground.
        body.block((0,-.477,-.186),(half,.459,.214),tone=CREAM*.71,fine=4,wear=.012)
        if k:
            lancet(body)
        else:
            entrance(body)
        for y,w,d,z in ((.022,.109,.27,.009),(.424,.31,.157,-.037),
                        (.738,.083,.211,-.011),(5.12,.094,.165,-.019),
                        (5.253,.085,.221,.017),(5.367,.075,.286,.031)):
            spans = [(-half,half)]
            if k==0 and y<1:
                spans = [(-half,-1.418),(1.418,half)]
            for u,v in spans:
                body.block(((u+v)/2,y,z),((v-u)*.5+.028,w,d),tone=CREAM*
                           (.78 if y<.65 else .94),fine=4,wear=.012)
        s.join(body,rot,rot@A(0,0,distance))
        buttress = Piece(988+k)
        pier(buttress)
        s.join(buttress,rot@heading(np.pi/8),rot@A(half-.087,0,distance-.104))
        plane = Piece(421+k)
        roof(plane,half,distance,k%2==0)
        s.join(plane,rot)
    # Shade the natural joints and damp the stone where the foundation meets earth.
    for i,(p,n,uv,c,f,slot) in enumerate(s.parts):
        if slot!=STONE:
            continue
        damp = np.clip((1.54-p[:,1])/1.65,0,1)
        patch = .54+.13*np.cos(p[:,0]*2.8)+.21*np.cos(p[:,2]*4.2+p[:,1])
        c = c*(1-damp*patch*.29)[:,None]
        s.parts[i] = p,n,uv,c,f,slot
    return s


if __name__=='__main__':
    out = Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'Saved/Scenery/SeptDelivery'
    out.mkdir(parents=True,exist_ok=True)
    p,n,u,c,f,m = build().save(out,'market_sept')
    assert all(np.isfinite(x).all() for x in (p,n,u,c))
    assert np.all(np.abs(p[:,::2])<4.55) and abs(p[:,1].max()-11.22)<.002
    assert f.min()>=0 and f.max()<len(p)
    print('Bounds',p.min(0).round(3),p.max(0).round(3))
