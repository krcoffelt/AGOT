"""E01 timber framing. Run with Python + numpy, optionally supplying an output directory.
Each layer uses the matching baked home as a survey, in metres, Y up, +Z street.
"""
import struct
import sys
import zlib
from pathlib import Path

import numpy as np
from pieces import A, Piece, WOOD, STONE, IRON, GLOW, heading, turn

STRAND = Path(__file__).resolve().parents[2] / 'unreal/Strand'
# siege_town.home full width, depth and individual storeys, roof gradient, ridge and masonry.
SHAPES = [(6.2,9.2), (7.8,8.2), (5.8,8.8), (8.6,8.4), (6.6,9.6), (7.2,7.6)]
LEVELS = [2,2,1,1,3,3,2,3,2,2,1,2]
PITCH = [.89,.44,0,.38,.44,.44,.48,.40,.50,.44,0,.44]
CROSS = {'1b','3a','3b','5b'}
MASONRY = {'0b','1b','2b','3a','4b','5a'}
UP, OUT = A(0,1,0), A(0,0,1)
IRONWORK = A(.31,.29,.26)
OAK = A(.53,.46,.395)


def survey(name):
    """Read dark panes, glowing panes and iron straps, before any new joinery is fitted."""
    src = STRAND / 'Art/Town' / ('home' + name + '.sprop')
    data = src.read_bytes()
    assert data[:4] == b'SPRP'
    n, f, groups, size, packed, *bounds = struct.unpack_from('<5I6f', data, 4)
    raw = zlib.decompress(data[48:])
    assert len(raw) == size and len(data) == packed + 48
    q = np.frombuffer(raw, '<u2', 3*n).reshape(3,n).T.cumsum(0) % 65536
    v = bounds[:3] + q / 65535 * (np.array(bounds[3:])-bounds[:3])
    rgb = np.frombuffer(raw, 'u1', 3*n, 17*n).reshape(3,n).T
    t = np.frombuffer(raw, '<i4', 3*f, 20*n).reshape(3,f).T.cumsum(0)
    g = np.frombuffer(raw, '<u4', groups*2, 20*n+12*f).reshape(-1,2)
    slots = np.repeat(g[:,0], g[:,1])
    glass = ((slots==WOOD) & (rgb[t].max((1,2))<9)) | (slots==GLOW)
    return v[np.unique(t[glass])], v[np.unique(t[slots==IRON])]


def oak(s, a, b, w=.14, depth=.14, tone=1., out=OUT):
    """Hewn, slightly bowed staves. Out is the visible face of the timber."""
    a, b = A(*a), A(*b)
    mid = (a+b)*.5 + out*s.r.uniform(-.014,.014)
    s.bar([a,mid,b], w, depth, up=out, sides=8, seg=.48, rough=min(.008,w*.043),
          tone=OAK*tone*s.r.uniform(.8,1.15), taper=(1,s.r.uniform(.93,1.035)))


def peg(s, x, y, z, metal=False):
    r = .017 if metal else .024
    s.lathe([(r,-.026),(r,.003),(.71*r,.011),(.001,.013)], IRON if metal else WOOD,
            IRONWORK*1.6 if metal else A(.79,.69,.53), 6, (x,y,z), turn((1,0,0),np.pi/2))


def hood(s, x, y, z, reach, clay):
    """A pair of battens, corbels and two staggered courses of small fired tiles."""
    for side in (-1,1):
        u = x + side*.44
        oak(s,(u,y-.054,z-.04),(u,y-.054-reach*.28,z+reach),.073,.074,out=A(1,0,0))
        oak(s,(u,y-.13,z),(u,y-.08-reach*.15,z+reach*.51),.047,.046,out=A(1,0,0))
    oak(s,(x-.63,y-reach*.28-.038,z+reach-.035),
        (x+.63,y-reach*.28-.038,z+reach-.035),.067,.074)
    for j in range(2):
        count = 7+j
        width = 1.34/count
        for k in range(count):
            t = (.76-j*.49)*reach
            s.block((x+(k-(count-1)*.5)*width,y+.018*j-.28*t,z+t),
                    (width*.502,.023,reach*.32),turn((1,0,0),.27+s.r.normal(0,.013)),
                    wear=.004,fine=4,tone=clay*s.r.uniform(.75,1.2),slot=STONE,
                    skip=((1,-1),))


def oriel(clay):
    """A shuttered loft opening in the tall, unfenestrated gable of home0a."""
    s = Piece(119)
    for side in (-1,1):
        x = .43*side
        oak(s,(x,-.24,0),(x,.015,.33),.112,.105,out=A(1,0,0))
        oak(s,(x,0,-.04),(x,0,.41),.13,.12,out=A(1,0,0))
        for i in range(3):
            z = .054+i*.111
            oak(s,(x,.05,z),(x,1.27,z),.113,.067,.8,out=A(side,0,0))
        oak(s,(side*.481,.045,.336),(side*.481,1.31,.336),.096,.113)
        for j in range(4):
            u = side*(.055+j*.105)
            oak(s,(u,.12,.336),(u,1.232,.336),.102,.048,1.22)
        for level in (.285,1.075):
            s.bar([(side*.48,level,.385),(side*.072,level,.385)],.057,.022,
                  IRON,up=OUT,sides=6,rough=.002,tone=IRONWORK,taper=(1.35,.7))
            for u in (.1,.285,.44):
                peg(s,u*side,level,.397,True)
            s.bar([(x,level-.062,.392),(x,level+.062,.392)],.035,.042,IRON,
                  up=OUT,square=2,sides=7,tone=IRONWORK,rough=.001)
    for level in (.075,1.27):
        oak(s,(-.565,level,.343),(.565,level,.343),.094,.18)
    hood(s,0,1.493,0,.55,clay)
    return s


def gable(s, span, pitch, bay, clay, stone_below):
    rise = span*pitch
    # All other verge plates belong to the storey below the roof.
    if stone_below:
        oak(s,(-span,0,.03),(span,0,.03),.162,.18)
    if bay:
        s.join(oriel(clay),at=(0,.35,0))
    for x in ([-1.55,-.68,.68,1.55] if bay else [-span*.46,0,span*.46]):
        oak(s,(x,-.042,.025),(x,rise-abs(x)*pitch,.025),.133,.13)
        peg(s,x,.145,.091)
    collar = rise*.69 if bay else rise*.5
    length = (rise-collar)/pitch
    oak(s,(-length,collar,.026),(length,collar,.026),.115,.136)
    if bay:
        oak(s,(0,collar,.025),(0,rise,.025),.14,.14)
    for sign in (-1,1):
        end = span*.46 if not bay else 1.55
        oak(s,(sign*(span-.24),0,.02),(sign*end,(span-end)*pitch*.75,.02),.105,.116)


def storey(s, panes, straps, width, height, front, high, clay):
    """Local x spans the wall, y starts at the floor and z increases outwards."""
    half = width/2
    seen = panes[(abs(panes[:,2]+.05)<.002) & (panes[:,1]>.5) & (panes[:,1]<height)]
    bays = 3 if width>=7.4 else 2
    windows = []
    for x in np.linspace(1.23,width-1.23,bays)-half:
        pts = seen[abs(seen[:,0]-x)<.43]
        if len(pts):
            assert abs(np.ptp(pts[:,1])-1)<.002
            windows.append((x,pts[:,1].min()))
    door = len(straps[(abs(straps[:,2])<.03) & (abs(straps[:,1]-.4)<.06)])>0
    assert len(windows)==bays or door, (len(windows),width,door)
    # Stay away from splayed shutter leaves as well as the opening itself.
    gaps = [(x-.905,x+.905) for x,y in windows]
    if door:
        count = round(width/1.45)
        w = width/count
        left = count//2*w-half
        gaps.append((left-.18,left+w+.18))
    posts = [-half+.053,half-.053]
    for u,v in zip([-half]+[b for a,b in sorted(gaps)], [a for a,b in sorted(gaps)]+[half]):
        if v-u<.36 or u==-half or v==half:
            continue
        spacing = min(.49,(v-u)/2-.1)
        if v-u<1.42:
            posts.append((u+v)/2)
        else:
            a, b = (u+v)/2-spacing,(u+v)/2+spacing
            posts.extend([a,b])
            oak(s,(a+.035,.115,.012),(b-.045,height-.075,.012),.117,.122)
            peg(s,a+.116,.31,.079)
            peg(s,b-.116,height-.27,.079)
    # The original limestone floor course is exposed below the oak.
    if not door:
        oak(s,(-half,.119,.023),(half,.119,.023),.165,.155,.95)
    else:
        for a,b in ((-half,left-.09),(left+w+.09,half)):
            oak(s,(a,.119,.023),(b,.119,.023),.155,.15)
    for x in posts:
        oak(s,(x,.015,.015),(x,height-.052,.015),.151,.154)
        for yp in (.245,height-.19):
            peg(s,x,yp,.095)
    for x,sill in windows:
        # Small braces below the shutter line leave every casement free to swing.
        for sign in (-1,1):
            oak(s,(x+sign*.86,.18,.018),(x+sign*.37,sill-.065,.018),.096,.11)
        if front and high and height-sill>1.425 and x<0:
            hood(s,x,sill+1.335,.015,.385,clay)
        if front and high:
            for u in (x-.36,x+.36):
                oak(s,(u,sill-.28,.018),(u,sill-.08,.15),.078,.083,out=A(1,0,0))
    oak(s,(-half,height-.079,.018),(half,height-.079,.018),.131,.15)


def build(i):
    kind, look = divmod(i,2)
    key = str(kind)+'ab'[look]
    panes, straps = survey(key)
    w, d = SHAPES[kind]
    floors, pitch = LEVELS[i], PITCH[i]
    back = (d-.38*(floors-1))*.5
    front = back
    base = .5
    out = Piece(781+i)
    clay = A(.98,.51,.31) if key in ('0a','2b','3a') else A(.91,.683,.489)
    for floor,height in enumerate((2.45,2.3,2.15)[:floors]):
        if key!='0a' and (floor or key not in MASONRY):
            for side in range(4):
                rot = heading(side*np.pi/2)
                width = front+back if side%2 else w
                pos = A(0,base,(front-back)/2)+rot[:,2]*((w if side%2 else front+back)*.5)
                face = Piece(905+41*i+floor*4+side)
                storey(face,(panes-pos)@rot,(straps-pos)@rot,width,height,side==0,floor>0,clay)
                out.join(face,rot,pos)
        base += height
        if floor<floors-1:
            front += .38
            base += .12
    if pitch:
        radius = (d if key in CROSS else w)*.5
        for sign in (-1,1):
            rot = heading(sign*np.pi/2 if key in CROSS else (0 if sign==1 else np.pi))
            pos = A(0,base,(front-back)*.5)+rot[:,2]*((w if key in CROSS else d)*.5)
            end = Piece(189+i+sign)
            gable(end,radius,pitch,key=='0a' and sign==1,clay,key=='1b')
            out.join(end,rot,pos)
    # Check each new member's complete bounds, not just vertices. A long rail
    # should fail even if it has no vertices in the middle of the door.
    bays = round(w/1.45)
    centre = -.14*w if key in MASONRY else (bays//2+.5)*w/bays-w/2
    half = .62 if key in MASONRY else w/bays*.5
    for p,*_ in out.parts:
        lo, hi = p.min(0), p.max(0)
        assert (lo[1]>2.55 or hi[2]<back-.17 or hi[0]<centre-half or lo[0]>centre+half), key
    return key,out


if __name__ == '__main__':
    dest = Path(sys.argv[1]) if len(sys.argv)>1 else STRAND/'Saved/Scenery/HouseDelivery'
    dest.mkdir(parents=True,exist_ok=True)
    for idx in range(12):
        if idx==10:  # home5a is entirely masonry under a circular roof.
            continue
        suffix, mesh = build(idx)
        p,n,u,c,f,m = mesh.save(dest,'frame'+suffix)
        assert all(np.isfinite(a).all() for a in (p,n,u,c))
        assert p[:,1].min()>.35 and f.max()<len(p)
