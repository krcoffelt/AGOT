"""C01 ridge canvas, C02 round pavilion. Army standards are placed by the map. Metres, Y up, street +Z.
python camp_details.py OUTPUT_DIR
"""
from pathlib import Path
import struct
import sys
import zlib
import numpy as np

from pieces import A, CLOTH, IRON, Piece, step, unit
from pieces import fbm3, noise3, normals

UP = A(0,1,0)

X = A(1,0,0)
Z = A(0,0,1)
HEMP = A(.59,.41,.24)
LINEN = A(.846,.744,.598)
DYED = A(.078,.171,.135)
BRAID = A(.539,.359,.198)


def rope(s,path,diameter=.013,tone=HEMP,up=(0,1,0)):
    s.bar(path,diameter,diameter,CLOTH,up=up,rough=.0008,tone=tone,
          sides=5,square=2,seg=.041)


def lash(s,center,rx,rz):
    t = np.linspace(0,8*np.pi,101)
    p = np.stack([rx*np.cos(t),.015*(t/(2*np.pi)-2),rz*np.sin(t)],1)
    rope(s,p+center,.016)


def _canvas(s,p,u,v,tone,reverse=False):
    """Flax with stained ground hems, faded ridges and shaded inner lining."""
    rows,cols = u.shape
    i = (np.arange(rows-1)[:,None]*cols+np.arange(cols-1)).ravel()
    f = np.vstack([np.c_[i,i+1,i+cols],np.c_[i+1,i+1+cols,i+cols]])
    if reverse:
        f = f[:,::-1]
    p = p.reshape(-1,3)
    n = normals(p,f)
    uv = np.stack([u,v],-1).reshape(-1,2)
    stain = fbm3(p*A(3.8,1.2,3.8),3)
    mud = step(.43+.31*stain+.075*noise3(p*24),.01,p[:,1])
    c = np.broadcast_to(tone,(*u.shape,3)).reshape(-1,3)
    # Uneven rain streaks and grey-brown tide marks where the skirt touches earth.
    streak = fbm3(p*A(14.,1.7,14.),3)
    rim = step(.73,.11,p[:,1]+.142*stain)
    c = c*(1+.41*stain+.16*streak-.18*rim)[:,None]*(1-mud[:,None]*A(.53,.624,.704))
    s.add(p,uv,f,CLOTH,c,N=n)
    s.add(p-n*.003,uv,f[:,::-1],CLOTH,c*.36,N=-n)


def _guy(s,start,offset):
    """Leaning wooden peg and a doubled return through a hardwood tensioner."""
    knot = start*A(1,0,1)+offset+.123*UP
    lean = unit(offset)*.074
    s.bar([knot-lean-.224*UP,knot+lean*.56+.106*UP],.056,.055,up=Z+X,
          sides=7,square=2,rough=.004,tone=.658,taper=(.53,1))
    mid = .5*(knot+start)-A(0,.023,0)
    rope(s,[start,mid,knot],.021,HEMP*.74)
    # Binding at the sewn tab and stop knot against the peg.
    side = unit(np.cross(offset,UP))
    rope(s,[start-.045*side,start+.045*UP+.016*side,start+.045*side,start-.05*UP,
            start-.045*side],.019,HEMP*.73,up=unit(offset))
    a = np.linspace(0,5*np.pi,30)
    rope(s,knot+np.stack([.031*np.cos(a),.003*a,.031*np.sin(a)],1),.013)
    if np.linalg.norm(offset)>1.:
        p = .41*mid+.59*knot
        cross = unit(np.cross(offset,UP))
        rope(s,[knot+.01*UP,p+cross*.055],.012)
        s.bar([p-.026*cross,p+.084*cross],.037,.031,up=UP,tone=.88,sides=7,rough=.002)
        rope(s,[p+.055*cross,p+.04*cross-.087*UP],.013,up=X+Z)


def stitches(s,path,across,normal):
    """Discrete running stitches on a bias, seated just above the cloth."""
    d = np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
    a = np.arange(.016,d[-1]-.01,.036)
    p = np.stack([np.interp(a,d,x) for x in path.T],1)+normal*.006
    up = unit(np.gradient(p,axis=0))*.009
    side = across*.0036
    pts = np.stack([p-up-side,p+up,p+up+side,p-up],1)
    f = np.array([[0,1,2],[2,3,0]])+np.arange(len(a))[:,None,None]*4
    if np.dot(np.cross(pts[0,1]-pts[0,0],pts[0,2]-pts[0,0]),normal)<0:
        f = f[:,:,::-1]
    s.add(pts.reshape(-1,3),np.zeros((len(p)*4,2)),f.reshape(-1,3),CLOTH,
          HEMP*.58,N=np.tile(normal,(len(p)*4,1)))


def groundsheet(s,w,d):
    # A dark, creased interior gives the entrance depth over bright grass.
    u,v=np.meshgrid(np.linspace(-1,1,24),np.linspace(-1,1,25))
    p=np.stack([w*u,.039+.014*np.sin(15*u+3*v)*np.cos(21*v),d*v],2)
    _canvas(s,p,w*u,d*v,A(.31,.21,.138),True)


def ridge():
    """The frame is a pair of crossed saplings at either end, no centre post."""
    s = Piece(3184)
    groundsheet(s,1.38,2.24)
    L,H,W = 2.3,1.95,1.5
    s.bar([(0,2.067,-2.56),(.018,2.058,-1.08),(-.013,2.048,.42),(0,2.08,2.56)],
          .089,.089,rough=.009,sides=10,square=2,tone=.82)
    for end in (-1,1):
        for side in (-1,1):
            z = end*(L+.058)+side*.037
            s.bar([(side*1.51,-.063,z),(side*.68,1.02,z+.018),(-side*.171,2.23,z)],
                  .077,.082,up=Z,rough=.006,taper=(1.16,.86),square=2,sides=9,tone=.76)
        lash(s,A(0,1.935,end*(L+.058)),.098,.092)
        for off in (-.24,.24):
            _guy(s,A(0,1.95,end*(L+.06)),A(off*4.25,0,end*1.075))
    for side in (-1,1):
        normal = unit(A(side*1.8,1.5,0))
        def skin(z,t):
            fan_angle = (z+1)*2+.137*(1-t)*np.sin(8*z+side)
            sag = np.sin(np.pi*fan_angle)**2
            ripple = .039*np.sin(6*np.pi*fan_angle+t)+.022*np.sin(10*np.pi*fan_angle-t)
            x = side*(W*t-.075*np.sin(t*np.pi)+(ripple-.063*sag)*t*(1-z**8))
            # The projecting crown spar is lashed at the panel seams.
            crown = H-.039*(1-z*z)-.138*abs(np.sin(4*np.pi*z))**.82
            y = crown*(1-t)
            pleat = np.sin(21*z+2.8*t+side)*np.sin(7*t+z)*t
            x += side*(.045*pleat+.034*t**7*np.sin(51*z+22*t))*(1-z**8)
            y += .052*pleat*(1-t)+.033*t**7*np.cos(49*z)
            y += -.041*t+.045*sag*t+.015*np.sin(37*z)*np.sin(4*t)
            return np.stack([x,y,L*z],-1)
        z,t = np.meshgrid(np.linspace(-1,1,97),np.linspace(0,1,37))
        roof = skin(z,t)
        panel = .97+.057*np.sin(4*np.pi*z)+.061*np.cos(11*z+side)
        _canvas(s,roof,z*L,t*2.48,LINEN*panel[...,None],side<0)
        rope(s,roof[-2],.025,LINEN*.56,up=X)
        for k in (0,96):
            # Diagonal stays run from the upper corner to a splayed peg.
            _guy(s,roof[15,k],X*side*1.23+Z*(.43 if k else -.43))
            toggle=roof[15,k]+normal*.025
            s.bar([toggle-Z*.069,toggle+Z*.069],.028,.027,rough=.002,tone=.61,square=2)
        for k in range(0,97,12):
            seam = roof[:,k]
            rope(s,seam,.022,LINEN*.63,Z)
            stitches(s,seam+Z*(.021 if k<96 else -.021),Z,normal)
            if k%24==0:
                _guy(s,seam[-3],X*side*.649)
            if side>0:
                rope(s,[seam[0],A(.057,2.04,seam[0,2]),A(0,2.117,seam[0,2]),
                        A(-.057,2.04,seam[0,2]),seam[0]],.018,up=Z)
        for center,level in ((-.58,.49),(.376,.69),(.82,.31),(-.142,.84),(.62,.52)):
            u,v = np.meshgrid(np.linspace(-.061,.061,9),np.linspace(-.049,.049,8))
            patch = skin(center+u,level+v)+normal*.009
            _canvas(s,patch,L*u,2.48*v,LINEN*s.r.uniform(.71,.91),side<0)
            for edge in (patch[0],patch[-1]):
                stitches(s,edge,unit(A(side,-1.2,0)),normal)
            for edge in (patch[:,0],patch[:,-1]):
                stitches(s,edge,Z,normal)
        u,v = np.meshgrid(np.linspace(0,1,25),np.linspace(.006,1,37))
        for end in (-1,1):
            edge = W*v-.075*np.sin(v*np.pi)
            gather = np.exp(-((v-.51)/.16)**2) if end>0 else 0
            gap = (.36+.114*side)*step(.02,.5,v)+(.43-.075*side)*gather if end>0 else 0
            x = side*edge*(gap+(1-gap)*u)
            y = H*(1-v)-.04*v+.015*np.sin(u*20)*v**6
            z = end*(L+(1-u)*v*(.032*np.sin(26*u+4*v)+.076*gather))
            if end>0:
                # One flap turned out, the other gathered under its tie.
                fall = np.sin(np.pi*v)*(1-u)**2
                z += fall*(.112*np.sin(18*u+7*v+side)+.163-.122*gather)
                y += .072*fall*np.cos(21*u+11*v)
                x += side*.084*(1-u)*v**5*np.cos(14*u+v*4)
            p = np.stack([x,y,z],2)
            _canvas(s,p,u*W,v*H,LINEN*.81,side==end)
            if end>0:
                rope(s,p[:,0],.027,LINEN*.74,Z)
                stitches(s,p[:,1],X,Z)
                mid = p[18,0]
                rope(s,[mid-Z*.032,mid+Z*.061,A(side*.83,.94,2.411),
                        A(side*.87,.96,2.25)],.046,LINEN*.56)
                rope(s,[mid+Z*.06,mid+Z*.09-.12*UP,mid+Z*.094-.28*UP],.019,up=X)
    return s


def pavilion():
    """Single pole, sixteen alternating roof gores, undyed walls and green fringe."""
    s = Piece(3185)
    groundsheet(s,1.48,1.92)
    radius,eave,peak = 2.51,2.19,4.02
    for i in range(16):
        def surface(u,v,layer):
            a = (i+u)*np.pi/8
            sag = np.maximum(0,np.sin(np.pi*u))**.81
            fold = np.sin(14*u+v+i)+.44*np.sin(32*u-3*v)
            if layer=='roof':
                r = .046+(radius-.046)*v-.069*sag*v
                y = eave+(peak-eave)*(1-v)**1.38-.061*v*sag
                y += .038*fold*sag*np.sin(np.pi*v)
            elif layer=='hem':
                r = radius+.03*v-.069*sag+.021*fold*v*sag
                y = eave-.061*sag-v*(.294-.074*abs(np.cos(3*np.pi*u))**22+.019*fold*sag)
            else:
                r = radius-.096+.26*v**1.65+sag*(.057*fold-.057)
                y = eave+.029-(eave+.078)*v-.061*sag*(1-v)
                # Relaxed skirt folds gather above the mud-stained hem.
                r += .073*np.sin(16*u+v*14)*v**7*sag
                r += (.066*np.sin(31*v+4*u+i)+.055*np.sin(44*v-4*u))*v**6*sag
                r += .079*v**7 + .027*np.sin(23*u+4*v+i)*sag
                y += .045*sag*v**6*np.sin(8*u+12*v)
            return np.stack([r*np.sin(a),y,r*np.cos(a)],2)
        u,v = np.meshgrid(np.linspace(0,1,29),np.linspace(0,1,37))
        roof = surface(u,v,'roof')
        dye = DYED if i%2 else LINEN
        _canvas(s,roof,u,v*3.14,dye*s.r.uniform(.92,1.07),True)
        rope(s,roof[:,0],.022,BRAID,X+Z)
        radial = unit(roof[-1,0]*A(1,0,1))
        tangent = np.cross(UP,radial)
        stitches(s,roof[:,1],tangent,unit(UP+radial))
        if i not in (0,15):
            wall = surface(u,v,'wall')
            _canvas(s,wall,u,v*eave,LINEN*(.51+.38*step(.08,.27,v))[...,None],True)
            rope(s,wall[:,0],.026,LINEN*.59,up=X)
            stitches(s,wall[:,0]+.019*tangent,tangent,radial)
            rope(s,wall[-2],.032,LINEN*.51,up=UP)
        else:
            side = int(i==0)
            tuck = .853-.473*step(.07,.49,v)+.168*step(.49,1.,v)
            w = side+(1-2*side)*u*tuck
            flap = surface(w,v,'wall')
            flap[...,2] += .086*np.sin(6*np.pi*u+2*v)*u*(1-.76*np.exp(-((v-.48)/.1)**2))
            _canvas(s,flap,u*.82,v*eave,LINEN*.87,not side)
            rope(s,flap[:,-1],.026,LINEN*.74,up=X)
            stitches(s,flap[:,-2],X,Z)
            p = flap[17,-1]
            rope(s,[p+.07*Z,p+.06*Z-.145*UP,p+.055*Z-.384*UP+.056*X],.025,LINEN*.52,up=X)
            rope(s,[p-.036*Z,p+.08*Z,p+.08*Z+X*(2*side-1)*.455,
                    p+X*(2*side-1)*.51-.205*Z],.052,HEMP)
        u,v = np.meshgrid(np.linspace(0,1,43),[0,.05,.14,.32,.49,.65,.77,.89,.96,1.])
        trim = surface(u,v,'hem')
        _canvas(s,trim,u,v*.27,np.where(((v==.05)|(v==.96))[...,None],BRAID,DYED),True)
        rope(s,trim[0],.032,BRAID)
        rope(s,trim[-1],.019,BRAID*.8)
        stitches(s,trim[1],UP,radial)
        stitches(s,trim[-2],UP,radial)
        if i%2==1:
            ray = unit(roof[-1,0]*A(1,0,1))
            _guy(s,roof[-1,0],ray*1.36)
            tip = roof[-1,0]
            s.bar([tip-.12*UP,tip+.098*UP],.042,.042,up=X,tone=.69,square=2)
    s.bar([(0,-.07,0),(0,4.55,0)],.113,.113,up=X,sides=12,square=2,tone=.67)
    s.lathe([(.21,-.172),(.14,-.087),(.046,.039)],IRON,HEMP,18,(0,peak,0))
    s.lathe([(.063,-.1),(.08,.009),(.05,.074),(.007,.135)],IRON,BRAID,14,(0,4.55,0))
    # Leave the mast neutral. The shared map supplies the attacking army's flag.
    for y in (4.18,4.41):
        lash(s,UP*y,.061,.061)
    return s

def export(folder):
    folder.mkdir(parents=True,exist_ok=True)
    report = ['# Camp and approach','',
              'Metres. +Y up, +Z tent entrances, no baked flags. '
              'The pivot is at ground level. Overall dimensions include stakes.',
              '', '| Name | Triangles | Minimum XYZ | Maximum XYZ |','|---|---:|---|---|']
    for name,generate in [('ridge_canvas',ridge),('striped_pavilion',pavilion)]:
        s = generate()
        p,n,u,c,f,k = s.save(str(folder),name)
        assert all(np.isfinite(a).all() for a in (p,n,u,c))
        data = (folder/(name+'.sprop')).read_bytes()
        v,t,m,length,size,*bounds = struct.unpack('<5I6f',data[4:48])
        assert data[:4]==b'SPRP' and len(data)==48+size and t==len(f)
        body = zlib.decompress(data[48:])
        assert len(body)==length==20*v+12*t+8*m
        indices = np.frombuffer(body,'<i4',3*t,20*v).reshape(3,t).cumsum(1).T
        assert np.array_equal(indices,f) and indices.min()>=0 and indices.max()<v
        lo,hi = np.array(bounds).reshape(2,3)
        print(name,lo,hi)
        report.append(f'| {name} | {t:,} | {lo.round(3)} | {hi.round(3)} |')
    report += ['', 'Finite data, unpacked indices, lengths and face counts verified. No Unreal test.']
    (folder/'Camp.md').write_text('\n'.join(report)+'\n',encoding='utf-8')


if __name__=='__main__':
    export(Path(sys.argv[1]))
