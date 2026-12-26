"""B01 corvid and B02 pigeon. Run python town_birds.py OUTPUT_DIR.
Metres, Y up, +Z flight, origin at chest. All poses share vertex order.
"""
from pathlib import Path
import sys
import struct
import zlib
import numpy as np
from pieces import A, GRASS, Piece, normals, unit

UP = A(0,1,0)
FRONT = A(0,0,1)
INK = A(.021,.024,.035)
ANGLES = {'glide':(5,1), 'up':(51,26), 'down':(-39,-23)}


def loft(s, p, c):
    """Close both ends of a stack of elliptical sections. No pole duplicates."""
    n,m = p.shape[:2]
    col = np.broadcast_to(c,p.shape)
    vertices = np.vstack([p.reshape(-1,3),p[0].mean(0),p[-1].mean(0)])
    colours = np.vstack([col.reshape(-1,3),col[0].mean(0),col[-1].mean(0)])
    j = np.arange(m)
    a = j+np.arange(n-1)[:,None]*m
    b = (j+1)%m+np.arange(n-1)[:,None]*m
    faces = np.vstack([np.stack([a,b,b+m],-1).reshape(-1,3),
                       np.stack([a,b+m,a+m],-1).reshape(-1,3),
                       np.c_[j*0+n*m,(j+1)%m,j],
                       np.c_[j*0+n*m+1,j+(n-1)*m,(j+1)%m+(n-1)*m]])
    x,y,z = vertices[faces].transpose(1,0,2)
    if (np.cross(y-x,z-x)*(x-vertices.mean(0))).sum()<0:
        faces = faces[:,::-1]
    s.add(vertices,vertices[:,[0,2]],faces,GRASS,colours)


def oval(s, center, radii, colour):
    t = np.linspace(-1.42,1.42,7)[:,None]
    a = np.arange(10)*np.pi/5
    d = np.stack([np.cos(t)*np.cos(a),np.cos(t)*np.sin(a),
                  np.broadcast_to(np.sin(t),(7,10))],2)
    loft(s,center+d*radii,colour)


def claw(s, points, radius, shade):
    p = np.array(points)
    d = unit(np.gradient(p,axis=0))
    v = unit(np.cross(d,A(1,.15,.09)))
    w = np.cross(v,d)
    a = np.arange(6)[:,None]*np.pi/3
    q = v[:,None]*np.cos(a)+w[:,None]*np.sin(a)
    loft(s,p[:,None]+q*np.array(radius)[:,None,None],shade)


def feather(s, root, tip, half, tint, bow=.008, bars=False, primary=False):
    """A cambered vane tapering around a lighter central rachis."""
    t = A(0,.22,.48,.68,.83,.94,.99)[:,None]
    axis = tip-root
    side = unit(np.cross(UP,axis))
    center = root+t*axis+4*t*(1-t)*(UP*bow+side*.024)
    width = half*(A(.26,.95,1.,.82,.61,.37,.105) if primary
                  else A(.29,.78,.99,1.,.92,.67,.21))
    profile = A(-1,-.56,0,.49,1,.45,0,-.49)
    ridge = A(0,.56,1,.58,0,-.6,-.74,-.61)
    p = center[:,None]+width[:,None,None]*(side*profile[:,None]+UP*.176*ridge[:,None])
    tone = tint*s.r.uniform(.85,1.12)*A(.54,.85,1.37,.87,.63,.75,.92,.74)[:,None]
    c = tone[None]*np.linspace(.59,1.15,len(t))[:,None,None]
    if bars:
        c[3:5] *= .32
    loft(s,p,c)


def torso(s, pigeon):
    # Each section is Z, vertical centre, half breadth and half height.
    sections = np.array([[-.248,.003,.022,.021],[-.182,.003,.065,.048],
        [-.12,0,.092,.077],[-.036,-.006,.112,.094],[.048,-.009,.114,.104],
        [.106,.002,.097,.097],[.14,.029,.072,.078],[.165,.054,.059,.062],
        [.19,.072,.068,.067],[.22,.076,.067,.065],[.253,.072,.051,.048],
        [.268,.066,.025,.026]])
    if pigeon:
        sections[:7,2:] *= 1.29
        sections[6:,1] *= 1.26
        sections[6:,0] += .018
        sections[7:,2:] *= 1.115
    a = np.arange(24)*np.pi/12
    z,y,w,h = sections.T
    p = np.stack([w[:,None]*np.cos(a),y[:,None]+h[:,None]*np.sin(a),
                  np.broadcast_to(z[:,None],(len(z),len(a)))],2)
    if pigeon:
        colours = np.array([[.28,.33,.37],[.38,.43,.51],[.35,.41,.48],[.41,.465,.54],
            [.43,.44,.5],[.485,.32,.39],[.174,.362,.31],[.16,.255,.29],
            [.253,.324,.39],[.33,.41,.51],[.368,.413,.47],[.39,.42,.45]])
    else:
        colours = np.array([[.054,.067,.094],[.052,.061,.083],[.038,.05,.076],
            [.047,.055,.079],[.043,.052,.082],[.045,.06,.097],[.023,.032,.058],
            [.043,.062,.114],[.047,.06,.098],[.05,.061,.091],[.033,.037,.049],[.028,.03,.042]])
    loft(s,p,colours[:,None]*(.85+.25*np.sin(a))[None,:,None])
    eye = A(.066 if pigeon else .059,.108 if pigeon else .085,.243 if pigeon else .226)
    for side in (-1,1):
        base = eye*A(side,1,1)
        oval(s,base,A(.009,.015,.015),A(.58,.39,.167) if pigeon else INK*1.78)
        oval(s,base+A(side*.006,0,.002),A(.006,.011,.011),INK*.43)
        oval(s,base+A(side*.011,.004,.004),A(.0014,.002,.002),A(1.2,1.27,1.36))
    # Curved upper mandible, distinct lower jaw and the pale cere of the pigeon.
    base = A(0,.082,.264) if pigeon else A(0,.062,.242)
    length = .079 if pigeon else .134
    for upper in (True,False):
        t = A(0,.31,.68,.9,1.)
        width = A(.032,.028,.019,.011,.003)
        height = A(.022,.022,.015,.009,.003)
        y = A(.007,.01,.008,.002,-.015) if upper else A(-.014,-.016,-.018,-.018,-.015)
        colour = A(.83,.29,.24) if pigeon else INK
        if pigeon:
            width *= .79
            height *= .76
        if not upper:
            height *= .49
            colour *= .58
        p = np.stack([width[:,None]*np.cos(a),y[:,None]+height[:,None]*np.sin(a),
                     np.broadcast_to(t[:,None]*length*(1 if upper else .93),(5,len(a)))],2)
        loft(s,p+base,colour*(.79+.24*np.sin(a))[None,:,None])
    if pigeon:
        oval(s,base+A(0,.022,.023),A(.025,.018,.025),A(.94,.886,.79))
    for j in range(-5,6):
        end = A(.155*j/5,-.046-.015*abs(j/5),-.472+.048*(j/5)**2)
        if pigeon:
            end[2] += .019
        feather(s,A(.007*j,.004,-.132),end,.033,A(.27,.32,.37) if pigeon else INK*2.3,
                .009,pigeon)
    for sign in (-1,1):
        ankle = A(sign*.055,-.135 if pigeon else -.107,-.12)
        skin = A(.71,.241,.212) if pigeon else INK*1.86
        claw(s,[A(sign*.047,-.043,-.029),ankle+.04*FRONT,ankle],[.018,.014,.011],skin)
        for i in (-1,0,1):
            tip = ankle+A(i*.026,-.016,-.064)
            claw(s,[ankle,ankle+A(i*.016,-.019,-.029),tip,tip+.012*UP],
                 [.006,.005,.0038,.0017],skin)


def wing(s, pigeon):
    # Wrist and shoulder sit inside the torso. The leading edge bends
    # forward at the wrist and recedes towards the splayed outer fingers.
    sections = np.array([[.039,.024,.021,.102,.043],[.122,.03,.024,.127,.046],
        [.24,.034,.021,.116,.041],[.366,.042,.037,.11,.035],
        [.48,.038,.066,.095,.031],[.568,.036,.086,.078,.024],
        [.667,.027,.098,.051,.016],[.753,.014,.096,.013,.005]])
    x,y,z,w,h = sections.T
    a = np.arange(16)*np.pi/8
    q = np.stack([np.broadcast_to(x[:,None],(len(x),len(a))),
                  y[:,None]+h[:,None]*np.cos(a),z[:,None]+w[:,None]*np.sin(a)],2)
    tint = A(.454,.512,.586) if pigeon else A(.052,.063,.094)
    loft(s,q,tint*(.83+.23*np.cos(a))[None,:,None])
    # Primaries form long narrow fingers on the black bird and a more
    # closely overlapped, pointed outer hand on the pigeon.
    for i,(tx,tz) in enumerate(((.91,.195),(.988,.135),(1.,.067),(.974,-.009),
                                (.922,-.079),(.858,-.145),(.793,-.183),(.728,-.207),
                                (.672,-.215),(.617,-.217))):
        u = i/9
        start = A(.596-.186*u,.037+.004*u,.124-.106*u)
        if pigeon:
            tx -= .102*np.sin(np.pi*u)+.047*u
            tz -= .092*(1-u)
        else:
            tx += .026*np.sin(i*1.22)
            tz += .052*(1-u)**3
        end = A(tx,-.018+.017*u,tz)
        feather(s,start,end,.049 if pigeon else .039,
                A(.219,.253,.31) if pigeon else A(.071,.071,.091),.012,False,True)
    for i in range(12):
        t = i/11
        end = A(.583-.498*t,-.018,-.216+.065*t**2)
        feather(s,A(.454-.401*t,.035,.054-.029*t),end,.045,
                tint*.72,.011,pigeon)
    for row in range(2):
        for j in range(16):
            t = j/15
            start = A(.082+.545*t,.051,.071+.065*t)
            end = A(.085+.705*t,.026,-.116+.109*t**3)
            if row:
                end = end*.65+start*.35+.02*UP
                start += .012*UP
            feather(s,start,end,.041,tint*(.85+row*.15),.012,pigeon)


def pose(body, wing_mesh, pigeon, name):
    s = Piece(4703)
    scale = .34 if pigeon else .625
    for p,n,uv,c,f,k in body.parts:
        s.add(p*scale,uv,f,k,c,N=n)
    # Integrate the inclination along the wing to preserve the length of
    # the humerus and wrist. Clamp the roots so they never leave the body.
    x = np.linspace(0,1.2,601)
    shoulder, hand = ANGLES[name]
    angle = np.radians(np.interp(x,[0,.074,.188,.44,.63,1.2],[0,0,shoulder,shoulder,hand,hand]))
    def integrate(d):
        return np.r_[0,np.cumsum((d[1:]+d[:-1])*.001)]
    px,py = integrate(np.cos(angle)),integrate(np.sin(angle))
    for sign in (1,-1):
        for p,n,uv,c,f,k in wing_mesh.parts:
            u,v,z = p.T
            a = np.interp(u,x,angle)
            q = np.stack([sign*(np.interp(u,x,px)-v*np.sin(a)),
                          np.interp(u,x,py)+v*np.cos(a),z],1)*scale
            s.add(q,uv,f[:,::sign],k,c)
    return s

def verify(path):
    data = path.read_bytes()
    v,t,m,length,size,*bounds = struct.unpack('<5I6f',data[4:48])
    assert data[:4]==b'SPRP' and len(data)==size+48 and m==1
    raw = zlib.decompress(data[48:])
    assert len(raw)==length==20*v+12*t+8
    xyz = np.frombuffer(raw,'<u2',v*3).reshape(3,v)
    lo,hi = np.reshape(bounds,(2,3))
    p = lo+xyz.cumsum(1).astype('<u2').T*(hi-lo)/65535
    n = np.frombuffer(raw,'i1',3*v,6*v).reshape(3,v).T
    f = np.frombuffer(raw,'<i4',3*t,20*v).reshape(3,t).cumsum(1).T
    assert f.min()>=0 and f.max()<v
    assert struct.unpack('<2I',raw[-8:])==(GRASS,t)
    a,b,c = p[f].transpose(1,0,2)
    assert (np.linalg.norm(np.cross(b-a,c-a),axis=1)>1e-12).all()
    assert np.all(np.linalg.norm(n,axis=1)>120)
    return v,t,hi-lo


def deliver(folder):
    folder.mkdir(parents=True,exist_ok=True)
    spec = ['# Town birds', '', 'Local metres, +Z forward, +Y up. Mount at the body centre. '
            'StrandPieces maps forward to Unreal +Y and up to Unreal +Z, in centimetres. '
            'For an actor facing Unreal +X, apply a relative yaw of −90°. Use scale 1.',
            '', 'Cycle up → glide → down → glide. The bodies stay fixed and each pair of '
            'wings pivots at the shoulders. Mesh names gain the SM_ prefix on import. '
            'The two-sided M_KitGrass slot carries per-vertex plumage colours without wind.',
            '', '| Asset | Width × height × length (m) | Vertices | Triangles |',
            '|---|---:|---:|---:|']
    for pigeon,species in enumerate(('blackbird','pigeon')):
        body = Piece(4950+pigeon)
        torso(body,pigeon)
        wings = Piece(6039+pigeon)
        wing(wings,pigeon)
        reference = None
        for name in ANGLES:
            s = pose(body,wings,pigeon,name)
            asset = species+'_'+name
            p,n,u,c,f,k = s.save(str(folder),asset)
            assert all(np.isfinite(a).all() for a in (p,n,u,c))
            v,t,extent = verify(folder/(asset+'.sprop'))
            count = sum(len(a[0]) for a in body.parts)
            if reference is None:
                reference = p[:count],f
            assert np.array_equal(p[:count],reference[0]) and np.array_equal(f,reference[1])
            for sign in (-1,1):
                root = p[count:][p[count:,0]*sign>0]
                assert (np.linalg.norm(root,axis=1)<(.034 if pigeon else .057)).any()
            spec.append('| '+asset+' | '+' × '.join(f'{q:.3f}' for q in extent)+f' | {v:,} | {t:,} |')
    spec += ['', 'All six exports passed finite source data, archive size, decompression, '
             'material ID, index bounds, packed normal length, and nonzero packed triangle area checks. '
             'Both wing roots enter the torso envelope. Source body positions and face indices '
             'match across each species’ poses. Unreal import and motion remain untested.']
    (folder/'Birds.md').write_text('\n'.join(spec)+'\n',encoding='utf-8')


if __name__=='__main__':
    deliver(Path(sys.argv[1]))
