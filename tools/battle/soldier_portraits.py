"""Near-field heads. Sculpt coordinates are millimetres relative to eye height.
UV layout: upper left face, upper right detail strips and eyes, lower locks.
"""
from pathlib import Path
import numpy as np
from scipy.interpolate import PchipInterpolator
from PIL import Image
if __package__:
    from . import soldier_groom
else:
    import soldier_groom

PI = np.pi
def unit(v):
    return v / np.maximum(1e-10,np.linalg.norm(v,axis=-1,keepdims=True))


def gauss(q):
    return np.exp(-q*q)


def xyz(x,y,z):
    return np.stack(np.broadcast_arrays(x,y,z),axis=-1)


# Elevation, half breadth, front and back depth of cranium, chin and jaw.
profile = np.array([
    [-111,2,69,65],[-108,17,86,42],[-102,31,95,15],[-96,41,97,-6],
    [-90,48,96,-22],[-85,52,94,-32],[-79,55,95,-43],
    [-69,58,98,-57],[-59,61,98,-67],[-48,63,96,-76],
    [-35,65,95,-83],[-24,68,94,-87],[-10,71,93,-89],
    [0,72,91,-91],[12,73,94,-92],[23,74,96,-92],
    [40,75,94,-90],[60,73,88,-84],[80,65,75,-73],
    [97,47,52,-54],[108,25,29,-27],[111,1,2,-1]])
section = PchipInterpolator(profile[:,0],profile[:,1:])


def face(t,h,m):
    w,front,back = np.moveaxis(section(h),-1,0)
    a = np.abs(t)
    x = w*np.sin(t)*(1+m[0]*gauss((h+72)/40))
    q = np.abs(x)
    z = back+(front-back)*(.5+.5*np.cos(t))
    # Broad planes of the muzzle, malar pads and temples.
    z += gauss(a/.88)*(8.2*gauss((q-40)/20)*gauss((h+21)/18)
        +5*gauss((q-34)/21)*gauss((h-14)/8)
        -6.7*gauss((q-31)/18)*gauss((h-1)/9)
        -4*gauss((q-51)/13)*gauss((h+47)/17)
        +3*gauss((q-16)/16)*gauss((h+53)/20)
        -2.4*gauss((q-21+.32*(h+49))/2.7)*gauss((h+53)/18)
        +4*gauss((q-28)/18)*gauss((h+75)/19)
        +m[1]*gauss(q/23)*gauss((h+95)/13))
    # Bridge, nasal tip, alae and philtrum. One continuous surface.
    z += gauss(a/.43)*(
        (19+m[2])*gauss((x-m[3]*gauss((h+27)/24))/(8+4*gauss((h+26)/12)))*gauss((h+19)/25)
        +10*gauss(q/11)*gauss((h+28)/8)
        +10.5*gauss((q-11.7)/5.2)*gauss((h+31)/5.9)
        +5*gauss(q/3)*gauss((h+34)/6)
        -1.9*gauss((q-18)/2.1)*gauss((h+32)/7)
        +1.5*gauss((q-3.4)/2)*gauss((h+44)/6))
    # The malar ridge breaks into a hollow as the cheek meets the
    # masseter. The lip tubercle turns back into a shallow mental crease.
    z += gauss(a/1.17)*(
        1.8*gauss((q-48)/14)*gauss((h+21+.47*(q-39))/8)
        -2.2*gauss((q-42)/12)*gauss((h+46+.49*(q-40))/13)
        +1.5*gauss((q-53)/13)*gauss((h+60)/16)
        +1.45*gauss((q-5)/5)*gauss((h-13)/10)
        -.9*gauss((q-14)/3.4)*gauss((h+9)/11))
    z += gauss(a/.45)*(2.2*gauss((h+55)/7)-3*gauss((h+70)/4.5)
        +1.9*gauss((h+61)/5)*gauss(x/17)
        +1.3*gauss((h+52)/4)*gauss((q-6)/6)
        -1.8*gauss((h+59)/4)*gauss((q-25)/4))
    # Recess the oral cavity beneath the inner lip even when the jaw
    # opens fully. Rigid cheek vertices must not cross the dental arch.
    z-=8.8*gauss((x/18)**2)*gauss(((h+58)/8)**2)*gauss(a/.63)
    return xyz(x,h,z)


def strip(k):
    return (.73,.019+.041*k,.983,.05+.041*k)


def hair(k):
    return (.25*k+.008,.693,.25*k+.241,.985)


class Model:
    def __init__(self,rng):
        self.v=[]
        self.f=[]
        self.base=0
        self.rng=rng

    def panel(self,p,tile=None,out=None,uv=None,shade=1.0,joint=4):
        a,b=p.shape[:2]
        d,e=np.gradient(p,axis=(0,1))
        n=unit(np.cross(e,d))
        i=np.arange(a*b).reshape(a,b)[:-1,:-1].reshape(-1)
        tri=np.stack([i,i+1,i+b,i+1,i+b+1,i+b],1).reshape(-1,3)
        if out is not None and np.sum(n*out)<0:
            n=-n
            tri=tri[:,::-1]
        if uv is None:
            u,v=np.meshgrid(np.linspace(tile[0],tile[2],b),np.linspace(tile[1],tile[3],a))
            uv=np.stack([u,v],-1)
        z=np.zeros((a,b,17),'<f4')
        z[:,:,:3]=p*.001+[0,1.666,0]
        z[:,:,3:6]=n
        z[:,:,6:8]=uv
        z[:,:,8]=joint
        z[:,:,12]=1
        z[:,:,16]=shade
        self.v.append(z.reshape(-1,17))
        self.f.append(tri+self.base)
        self.base+=a*b

    def ring(self,p,w,r,tile,n=6,up=(0,0,1),shade=1.):
        v=unit(np.gradient(p,axis=0))
        x=unit(np.cross(v,up))
        y=np.cross(x,v)
        ang=np.linspace(0,2*PI,n+1)[None,:,None]
        offset=(x*np.broadcast_to(w,(len(v),))[:,None])[:,None,:]*np.sin(ang)
        offset+=(y*np.broadcast_to(r,(len(v),))[:,None])[:,None,:]*np.cos(ang)
        # Offset and narrow fibre sampling to prevent a repeated dark
        # stripe running down every lock of hair and both eyebrows.
        if tile[1]>.68:
            phase=.5+.5*np.sin(self.base*.291)
            span=(tile[2]-tile[0])*(.19+.33*phase)
            u=tile[0]+(tile[2]-tile[0]-span)*(.5+.5*np.cos(self.base*1.61))
            tile=(u,tile[1],u+span,tile[3])
        self.panel(p[:,None,:]+offset,tile,offset,shade=shade)

    def done(self):
        v=np.vstack(self.v)
        f=np.vstack(self.f)
        # Hard seams at a strip edge use distinct UVs. Cull numerical
        # degeneracies at tiny hair tips before building Unreal tangents.
        p=v[f,:3]
        area=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)
        f=f[area>1e-11]
        return v,f.astype('<u4')


def smooth(a,b,x):
    t=np.clip((x-a)/(b-a),0,1)
    return t*t*(3-2*t)


def weights(v,*influences):
    """Use the strongest four skin influences, retaining a fixed skull base."""
    w=np.zeros((len(v),40))
    for joint,value in influences:
        w[np.arange(len(v)),joint]+=value
    w[:,4]+=np.maximum(0,1-w.sum(1))
    pick=np.argsort(-w,axis=1)[:,:4]
    selected=np.take_along_axis(w,pick,1)
    selected[selected<.005]=0
    v[:,8:12]=pick
    v[:,12:16]=selected/selected.sum(1,keepdims=True)


def muscles(v):
    x,y,z=((v[:,:3]-[0,1.666,0])*1000).T
    q,side=np.abs(x),(x>0).astype(int)
    def patch(a,b,c,d):
        return gauss((q-a)/b)*gauss((y-c)/d)*smooth(22,64,z)
    jaw=smooth(-48,-70,y)*smooth(-25,34,z)
    outer=smooth(20,46,q)
    brow=patch(27,24,14,11)
    weights(v,(19,jaw),(20,.73*patch(3,16,-47,8)),
            (22+side,.87*patch(24,11,-57,12)),
            (24+side,brow*(1-outer)),(38+side,brow*outer),
            (26+side,.79*patch(38,17,-20,14)),
            (36+side,.86*patch(30,15,-9,5)),
            (34+side,.95*patch(11,9,-30,10)))


def features(g,m,s,colour,age):
    # Corners stay recessed in the sockets. Eyelids rise above an almond
    # of exposed sclera. Glints and irides use the same planar coordinates.
    t,u=np.meshgrid(np.linspace(-.999,.999,23),np.linspace(-1,1,9))
    blink=1-t*t
    x=31+13.55*t
    # Peak of the upper lid sits nasal to the pupil. The deepest
    # part of the lower arch sits slightly lateral to it.
    y=(.81-age*1.42)*t+((3.83-age*.37)*u+.56-.94*t)*blink**.72
    z=85.6-8.1*t-6.2*t*t-1.16*u*u*blink+.44*gauss(t/.37)
    p=xyz(s*x,y,z)
    side=int(s>0)
    g.panel(p,out=[0,0,1],uv=np.stack([.856+.108*s*t,.587-y*.012],-1))
    weights(g.v[-1],(32+side,blink.ravel()))
    for i,edge in enumerate((p[0],p[-1])):
        joint=(28 if i else 30)+side
        # Skin folded over the exposed cornea. Keep both canthi pinned and
        # bring lid margins together over the iris rather than scaling the eye.
        depth=np.array([0,.11,.26,.43,.51,.60,.76,1.])[:,None]
        strength=blink[0]**.72
        lift=(1.42*np.sin(PI*depth)-1.85*gauss((depth-.51)/.089))*strength
        fold=xyz(edge[:,0]+s*t[0]*depth*2.3,
                 edge[:,1]+(1 if i else -1)*depth*(6.7+1.3*strength),
                 edge[:,2]+.72-4.2*depth**2+lift)
        g.panel(fold,strip(0),[0,0,1],shade=.84)
        weights(g.v[-1],(joint,((1-depth)**1.35*strength).ravel()),
                (24+side if i else 36+side,(.56*depth*strength).ravel()))
        g.ring(edge,.21+strength*[.48,.70][i],.7,strip(0),6,shade=.76)
        weights(g.v[-1],(joint,np.repeat(strength,7)))
        # Tight wet line above the lower lid and a tapered upper lash.
        g.ring(edge+[0,0,.68],.065+strength*(.11 if not i else .45),
               .23,strip(6 if i else 2),4)
        weights(g.v[-1],(joint,np.repeat(strength,5)))
        if i:
            for j in range(3,21):
                base=edge[j]+[0,.12,.59]
                lash=base+xyz(np.linspace(0,.69*s,3)*(1+t[0,j]),
                              [0,.025,1.04],[0,1.24,2.27])
                g.ring(lash,[.14,.119,.02],[.16,.1,.015],strip(6),3,up=[0,1,0])
                weights(g.v[-1],(joint,strength[j]))
    # Tear duct and a fine fold over the outer canthus. The fold climbs
    # toward the temple in younger faces and hangs below the lid with age.
    g.ring(p[4,:4]+[0,-.13,.47],[.28,.82,.52,.13],.36,strip(2),5)
    weights(g.v[-1],(30+side,.33))
    q=np.linspace(0,1,14)
    start=len(g.v)
    brow=xyz(s*(10+40*q),7.7+(5.8-7*age)*q+4.2*np.sin(q*PI)+s*m[4],92.7-1.6*q-20*q*q+1.45*np.sin(q*PI))
    brow[:,2]-=1.03+1.29*q*q
    g.ring(brow,.3+(2.36+1.48*age)*np.sin(q*PI)**.65,2.35,hair(colour),8)
    for i in range(16):
        j=g.rng.integers(0,10)
        path=brow[j:j+4]+[0,g.rng.uniform(-2.8,2.8),1.46]
        g.ring(path,[.25,.68,.55,.04],.55,hair(colour),4)
    for v in g.v[start:]:
        outer=smooth(.020,.046,abs(v[:,0]))
        weights(v,(24+side,1-outer),(38+side,outer))
    # Alar rim and recessed nostril.
    q=np.linspace(0,1,10)
    g.ring(xyz(s*(4.6+9.1*q),-35.2+2.3*q,110.8-9.1*q+2*np.sin(q*PI)),
           .33+1.5*np.sin(PI*q),1.15,strip(5))
    weights(g.v[-1],(34+side,1.))
    # Concha, helix, inner antihelix and lobe.
    a=np.linspace(-PI,PI,21)
    t=np.linspace(.02,1,6)[:,None]
    ear=xyz(s*(67+10*(1-t*t)+6*t*np.cos(a)), -9+31*t*np.sin(a),1-14*t*np.cos(a)+4*t*np.sin(a))
    g.panel(ear,strip(1),[s,0,.25])
    g.ring(ear[-1],4.4,4.8,strip(0),7,up=[s,0,0])
    g.ring(ear[3,3:16],2.6,2.3,strip(0),6,up=[s,0,0])


def mouth(g,m):
    q=np.linspace(-.999,.999,35)
    p=xyz(26*q,-56-1.44*q*q+q*m[5]+.39*np.cos(q*PI*2)-.76*q**4,104.7-4.7*q*q-6.7*q**4)
    swell=(1-q*q)**.8
    # The dark oral opening stretches between both lips. A thin band of
    # upper teeth appears only when the lower lip drops away.
    gap=xyz(0,.74*swell,0)
    g.panel(np.array([p-gap,p+gap]),strip(5),[0,0,1])
    corners=smooth(.30,.986,np.abs(q))
    weights(g.v[-1],(np.repeat([21,20],len(q)),np.tile(1-corners,2)),
            (22+np.tile((q>0).astype(int),2),np.tile(corners,2)))
    for j in range(6):
        a=np.linspace(-.63+j*.21+.003,-.63+(j+1)*.21-.006,5)
        lip=xyz(25*a,-56-1.9*a*a+a*m[5]+.48*np.cos(a*PI*2)-.7*a**4,
                104.60-4.7*a*a-6.7*a**4)
        lower=lip+xyz(0,-(1-a*a)*2.76+.4*np.linspace(-1,1,5)**2,.1)
        g.panel(np.array([lower,lip]),(.738,.569,.759,.583),[0,0,1],joint=20,shade=.77)
        edge=smooth(.26,.985,np.abs(a))
        weights(g.v[-1],(20,np.tile(1-edge,2)),
                (22+np.tile((a>0).astype(int),2),np.tile(edge,2)))
    for i in (-1,1):
        # Roll the lip into the cheek at the corners, and fit the cupid's
        # bow to the philtral columns. Avoid a tube around the oral seam.
        u=np.linspace(0,1,9)[:,None]
        bow=1.68*gauss((np.abs(q)-.24)/.16)-.64*gauss(q/.12)
        height=(5.48+bow if i>0 else 6.14+.29*np.cos(PI*q))*swell
        bulge=np.sin(u*PI)**.64*(2.6 if i>0 else 3.1)*swell
        lip=p+xyz(q*u*1.2,i*(u*height+.36*swell),bulge-5.2*u**2)
        g.panel(lip,strip(2),[0,0,1],shade=.87)
        weights(g.v[-1],(21 if i<0 else 20,np.tile(1-corners,9)),
                (22+np.tile((q>0).astype(int),9),np.tile(corners,9)))


def locks(g,colour,style,age):
    # Tapered ribbons follow the skull and separate into waved clumps near
    # the collar. Alternate root positions so the silhouettes overlap.
    q=np.linspace(0,1,8)
    # Undercut and receding hairline meet at the temples.
    a,u=np.meshgrid(np.linspace(-PI,PI,37),np.linspace(0,1,12))
    h=110-u*(96-39*np.cos(a)-4*np.cos(4*a)+7*np.cos(a*3)
             +3*np.sin(a*13)+2*np.cos(a*8)+2.8*np.sin(a*6+style))
    p=face(a,h,[0]*6)
    # Bury the cap edge in the scalp to avoid a hard shelf under the brim.
    cap=1-smooth(.75,1.,u)
    p+=xyz((4.5*cap-.32)*np.sin(a),2.4*cap,(5*cap-.5)*np.cos(a))
    g.panel(p,hair(colour),xyz(np.sin(a),0,np.cos(a)),shade=.76)
    # Feather each temple and the forehead boundary with short locks.
    for a in np.linspace(-1.09,1.09,41):
        th=a+.034*np.sin(a*37.)+q*.044*np.cos(a*7.)
        base=(96-39*np.cos(a)-4*np.cos(4*a)+7*np.cos(a*3)
              +3*np.sin(a*13)+2*np.cos(a*8)+2.8*np.sin(a*6+style))
        height=110-base-4+q*(23+6*np.sin(a*21))
        edge=face(th,height,[0]*6)
        lift=(.85+3.5*q)*np.maximum(0,np.sin(PI*q*.94))**.57
        edge+=xyz(lift*np.sin(th),0,lift*np.cos(th))
        w=.07+(.75+.42*np.sin(a*91))*np.sin(PI*q)**.6
        g.ring(edge,w,w*.81,hair(colour),4,up=[np.sin(a),0,np.cos(a)])
    for layer in range(2):
        for a in np.linspace(1.04,2*PI-1.04,31):
            streak=3 if age>.52 and g.rng.random()<.58*age else colour
            start=g.rng.uniform(58,76)
            length=[106,136,162,180,141,117][style]+g.rng.uniform(-12,12)+layer*5
            l=length*(1-.15*np.cos(a))
            scale=.71+.29*np.sin(q*2.3)**.43
            spread=4*layer+g.rng.uniform(-2,2)
            bend=q*g.rng.uniform(-.11,.11)+np.sin(6*q+g.rng.uniform(0,6))*.051
            # Curl the tips in distinct directions while keeping a smooth
            # line around the brow. The outer locks catch grazing light.
            wave=np.sin(q*10.7+3.7*a+layer*.82)
            t=a+bend+q*[.14,.30,.27,.23,.26,.19][style]*np.sin(a)+[.1,.18,.06,.12,.21,.08][style]*q*wave
            # Sweep to the nape or across the cheek, varying the exposed ear.
            t+=q*q*[.02,.04,-.21,.22,-.07,-.16][style]
            h=start-q*l
            if style==4:
                h+=q*11*np.sin(3*a)
            d=gauss((h+59)/83)
            x=(80+spread+5*d)*np.sin(t)*scale
            z=(96+spread-18*d)*np.cos(t)*scale-6-13*q
            curl=(layer+1)*q**2*(3.1+3.7*wave)
            path=xyz(x+curl*np.sin(t),h,z+curl*np.cos(t))
            w=([13.,6.5][layer])*(1-q**3)*g.rng.uniform(.68,1.25)+.18
            g.ring(path,w,w*.46,hair(streak),5,up=[np.sin(a),0,np.cos(a)],
                   shade=g.rng.uniform(.68,1.04))
            if layer:
                # Fine edge wisps have the same eight rows as the parent
                # lock, so both stay fixed beneath the helmet brim.
                edge=path+xyz(np.cos(t)*w*.64+q*4*wave, q*q*6*np.cos(5*a),
                              -np.sin(t)*w*.64-q*2.8)
                width=.10+.97*(1-q**2)
                g.ring(edge,width,width*.71,hair(streak),4,
                       up=[np.sin(a),0,np.cos(a)],shade=1.08)


def whiskers(g,colour,style,m,age):
    q=np.linspace(0,1,6)
    # Moustache, cropped, full, goatee, forked and horseshoe cuts.
    for s in (-1,1):
        # Upper lip locks curve down from the philtrum following the lips.
        for k in range(19):
            start=(k+g.rng.uniform(-.35,.35))/18
            span=[.59,.39,.38,.26,.42,.31][style]
            t=start+(span-.07*start+g.rng.uniform(-.12,.13))*q
            drop=[-7,0,1,5,1,15][style]*q*q*start
            p=xyz(s*24*t,-42-7*start-10*q-6*t*t-drop+g.rng.uniform(-1.4,1.4),
                  103.5-9*t*t+3.5*np.sin(PI*q)+q*3.4+g.rng.uniform(-.65,.65))
            p[:,0]+=s*q*1.36*np.sin(1.8*k+q*2.3)
            p[:,1]+=q*2.48*np.sin(11.41*k+.763*s)
            p[:,2]+=.92*np.sin(k*17)*q
            w=.09+[2.25,1.92,2.63,2.07,2.65,2.23][style]*np.sin(q*2.9+.2)**.67
            g.ring(p,w,w*.79,hair(colour),5,shade=.82)
        if style in (0,5):
            continue
        for a in np.linspace(.026,1.36,16):
            if style==3 and a>.49:
                continue
            # Shorter underjaw locks keep the whiskers continuous around the chin.
            height=-86-4*np.sin(a*4)+47*(a/1.38)**3+g.rng.uniform(-5,5)
            extent=([0,22,43,37,53][style]+g.rng.uniform(-4,6))*(1-.44*(a/1.38)**2)
            start=face(s*a,height,m)
            path=xyz(start[0]*(1+.14*np.sin(q*PI)-.01*q),height-q*extent,
                     start[2]-6+np.sin(q*PI)*9-12*q)
            path[:,0]+=3.1*q*np.sin(76*a+3.6*q)
            path[:,2]+=q*(2.6*np.sin(a*57)+3.1*np.cos(7*q+21*a))
            w=.08+8.1*np.sin(.29+q*2.82)**.65
            g.ring(path,w,w*.87,hair(colour),4,up=[s*np.sin(a),0,np.cos(a)],shade=.64)
        for a in np.linspace(.008,1.40,19):
            if style==3 and a>.45:
                continue
            for tier in range(2):
                height=-71+54*(a/1.38)**2-tier*10+g.rng.uniform(-7,7)
                if a>.37:
                    height+=9*np.sin(a*2.15)
                if style==3:
                    height+=7*(a/.45)
                if style==1:
                    height+=7*np.sin(a)
                extent=([0,31,60,58,72][style]+g.rng.uniform(-6,6))*(1-.53*(a/1.38)**2)
                if style==4:
                    extent-=19*gauss(a/.14)
                start=face(s*a,height,m)
                h=height-q*extent
                retreat=(1-np.cos(a))*.24
                x=start[0]*(1+.11*np.sin(q*PI)-q*q*(.21-retreat))+q*g.rng.uniform(-4,4)
                z=start[2]-3+np.sin(q*PI)*8+q*(7*np.sin(a)-3)-6*tier*(1-np.sin(a))+q*g.rng.uniform(-6,3)
                drift=[0,0,2.8,-4,7.6][style]
                twirl=2.4*np.sin(8*q+45*a+s)
                path=xyz(x+s*(2.4*np.sin(6*q+a)+q*q*drift)+q*twirl,
                         h+q*4.1*np.cos(61*a+s),z+twirl*(q+.2))
                tip=3 if g.rng.random()<age**2*.42 else colour
                w=.08+(7+1.5*np.sin(a))*np.sin(.17+q*2.969)**.62*g.rng.uniform(.74,1.13)
                g.ring(path,w,w*.66,hair(tip),5,up=[s*np.sin(a),0,np.cos(a)],
                       shade=g.rng.uniform(.57,.82))
                if tier==0:
                    # A second, finer growth crosses the cheek boundary.
                    lift=g.rng.uniform(2,5)
                    t=a+g.rng.uniform(-.041,.041)
                    root=face(s*t,height+lift,m)
                    weight=np.maximum(0,q-.13)**.53
                    w=.055+1.4*np.sin(.115+3*q)
                    strand=(1-weight[:,None])*root+weight[:,None]*path
                    strand+=xyz(s*np.sin(a)*(.5+7*q),-4*q,np.cos(a)*(.5+7*q))
                    g.ring(strand,w,w*.66,hair(colour),4,up=[s*np.sin(a),0,np.cos(a)],shade=.74)
                    # Smaller adjacent locks break the angular contour
                    # and sweep over the exposed cut ends of the undercoat.
                    for fly in (-1,1):
                        drift=5.2*fly*q+1.7*np.sin(12*q+a*36*fly)
                        loose=strand+xyz(s*drift*np.cos(a),
                             q*(7*fly*np.sin(a*87+s)+2),-drift*np.sin(a)+q*.83)
                        width=.036+(.52+.14*fly)*np.sin(q*3.06+.07)**.67
                        g.ring(loose,width,width*.87,hair(tip),3,
                               up=[s*np.sin(a),0,np.cos(a)])


# Cranial width, jaw flare, chin drop and thrust, nasal projection,
# interocular offset, cheek fullness, age, hair pigment, haircut, beard.
# Distances are millimetres. None of these profiles alter the helmet seat.
profiles = (
    (1.02, .12,  4,  3,  3, -1,  2, .64, 2, 0, 2),
    ( .94,-.08, -6, -4, -3,  1,  1, .14, 3, 3,-1),
    ( .97, .04, -4,  3,  6, -2, -4, .86, 2, 2, 0),
    (1.01,-.12,  2,  0,  0,  2, -2, .49, 1, 4, 3),
    ( .96, .00,  6,  2, -2, -1, -4, .32, 0, 5,-1),
    (1.04, .12, -2, -3, -5,  1,  5, .39, 1, 1, 1),
    ( .92, .04,  0,  4,  4,  2, -2, .39, 2, 3, 5),
    (1.02,-.07, -8, -2, -4,  0,  4, .06, 0, 0,-1),
    ( .97, .05,  1,  3, -2, -2,  0, .46, 3, 1, 4),
    (1.01, .09,  6,  3,  5,  0, -3, .78, 1, 2, 1),
    ( .96,-.06, -1,  2,  1,  1, -4, .57, 0, 4, 0),
    (1.03, .02, -4, -2, -2, -1,  5, .19, 3, 5,-1),
    ( .92, .03,  4,  2,  5,  1, -3, .90, 2, 2, 4),
    (1.04, .12, -5,  0, -6,  2,  3, .30, 0, 5, 2),
    ( .98,-.09,  0, -2,  2, -2,  2, .17, 1, 3,-1),
    ( .95,-.12,  4,  1, -3, -1,  0, .26, 3, 1, 1),
    (1.04, .13,  2,  4,  1, -1,  2, .45, 0, 0, 3),
    ( .96,-.02, -5,  0,  5,  1, -4, .67, 1, 4, 5),
)


def sculpt(v,profile,rng):
    # Apply one deformation field to the face, lips, eyelids, hair and
    # other fitted details. Preserve depth and align normals to the new planes.
    breadth,_,drop,chin,nose,eyes,mass,age=profile[:8]
    tip,hook,mouth,tilt,crease=rng.uniform(-1,1,5)
    def shape(p):
        x,y,z=p.T
        q=abs(x)
        front=smooth(14,68,z)
        eye=gauss((q-31)/22)*gauss(y/16)*front
        chin_mask=gauss((y+90)/28)*front
        lower=gauss((y+57)/16)*gauss(x/33)*front
        bridge=gauss(x/17)*gauss((y+24)/19)*front
        cheek=gauss((q-44)/22)*gauss((y+40)/29)*front
        brow=gauss((q-25)/27)*gauss((y-12)/10)*front
        a=x*(1+(breadth-1)*gauss((y+29)/64)+.125*mouth*lower)
        a+=eyes*eye*np.tanh(x/10)+mass*cheek*x/61
        a+=bridge*(.22*tip*x+2.36*hook)
        b=y+eye*(.063*(q-31)*tilt+.68*x/32*crease)
        b+=tip*bridge*3.6-drop*chin_mask+1.48*tilt*lower*x/24
        c=z+nose*bridge+2.8*hook*gauss((y+8)/13)*gauss(x/9)*front
        c+=chin*chin_mask*gauss(x/36)+mass*cheek+(.85+2*age)*brow
        c+=age*front*(1.7*gauss((q-31)/15)*gauss((y+9)/3.6)
                  -1.3*gauss((q-29)/16)*gauss((y+14)/3.3))
        return xyz(a,b,c)

    p=(v[:,:3]-[0,1.666,0])*1000
    warped=shape(p)
    dx,dy,dz=[(shape(p+axis*.05)-warped)/.05 for axis in np.eye(3)]
    n=v[:,3:6]
    n[:]=unit(np.cross(dy,dz)*n[:,0,None]+np.cross(dz,dx)*n[:,1,None]+
              np.cross(dx,dy)*n[:,2,None])
    v[:,:3]=warped*.001+[0,1.666,0]


def stubble(g,m,colour,age,style):
    # A short growth follows the actual skin and jaw. Its roots remain
    # embedded while the fine tips extend out beyond the cheek texture.
    rng=g.rng
    bush=style in (1,2,4)
    t=rng.uniform(-1.34,1.34,1740 if bush else 1050)
    h=rng.uniform(-104,-19,len(t))
    ok=(h < -71+48*(abs(t)/1.34)**2) | ((h>-50) & (h< -40) & (abs(t)<.32))
    if bush:
        ok |= h < -67+52*(abs(t)/1.34)**1.2+4*np.cos(t*6.8)
    t,h=t[ok],h[ok]
    p=face(t,h,m)
    normal=unit(np.cross(face(t+.001,h,m)-p,face(t,h+.05,m)-p))
    tangent=unit(np.cross(xyz(0,1,0),normal))
    length=rng.uniform(.55,1.65+1.6*age,len(p))
    if bush:
        length*=3.2
    width=.47 if bush else .26
    tip=p+normal*(2.1 if bush else .78)+xyz(.29*np.sin(44*t),-length,-.21*length)
    left=p-width*tangent
    right=p+width*tangent
    v=np.stack([left,right,tip],axis=1)
    rows=np.zeros((len(v),3,17),'<f4')
    rows[:,:,:3]=v*.001+[0,1.666,0]
    rows[:,:,3:6]=normal[:,None,:]
    u,_,_,_=hair(colour)
    rows[:,:,6]=rng.uniform(u,u+.19,(len(v),1))+[0,.012,.006]
    rows[:,:,7]=[.76,.76,.91]
    rows[:,:,16]=.89
    # Winding faces the same way as the scalp underneath.
    rows=rows.reshape(-1,17)
    muscles(rows)
    g.v.append(rows)
    g.f.append(np.arange(len(rows)).reshape(-1,3)[:,[1,0,2]]+g.base)
    g.base+=len(rows)


def build(army,kind,variant):
    soldier=['swordsman','spearman','archer'].index(kind)
    idx=variant+3*soldier+9*int(army=='levy')
    profile=profiles[idx]
    age,colour,cut,style=profile[7:]
    rng=np.random.default_rng(123+4*soldier+variant+18*int(army=='levy'))
    g=Model(rng)
    m=[profile[1],rng.uniform(-2,2),rng.uniform(-1.5,1.5),
       rng.uniform(-1.8,1.8),rng.uniform(-1.6,1.6),rng.uniform(-1.9,1.9)]
    # More samples on the face than behind the ears.
    az=np.r_[np.linspace(-PI,-1.14,11,endpoint=False),np.linspace(-1.14,1.14,63),
             np.linspace(1.14,PI,12)[1:]]
    ht=np.r_[np.linspace(-111,-75,9,endpoint=False),np.linspace(-75,20,56),
             np.linspace(20,111,13)[1:]]
    t,h=np.meshgrid(az,ht)
    p=face(t,h,m)
    # Weathering around the outer eyes, cheeks and temples. Sculpt into
    # the face surface so that wrinkles travel with the expression rig.
    x,y,z=np.moveaxis(p,-1,0)
    q=abs(x)
    shade=smooth(37,65,z)
    lines=np.zeros_like(z)
    for slope in (-.43,-.05,.29):
        lines+=gauss((h+1.7-slope*(q-44))/1.26)*gauss((q-49)/7.4)
    lines+=1.5*gauss((h+10-.016*(q-32)**2)/1.45)*gauss((q-34)/13)
    lines+=gauss((q-7-.09*(h-15))/1.45)*gauss((h-14)/9)
    lines+=1.6*gauss((q-23+.34*(h+48))/2.3)*gauss((h+49)/17)
    p[:,:,2]-=(.32+age)*shade*lines
    # Vary the complexion using the sunburnt and paler areas on the
    # existing skin map. Keep pigmentation around the eyes registered.
    blush=.014*gauss((h+23)/21)*np.sin(idx*4.5)
    freckle=.012*np.sin(idx*3.7)*gauss((h+39)/34)
    uv=np.stack([.353+.335*t/PI+freckle,.34-h*.00285+blush],-1)
    g.panel(p,uv=uv,shade=.96+.10*np.cos(2.1*idx))
    muscles(g.v[-1])
    for s in [-1,1]:
        features(g,m,s,colour,age)
    mouth(g,m)
    stubble(g,m,colour,age,style)
    start=len(g.v)
    locks(g,colour,cut,age)
    beard=len(g.v)
    if style>=0:
        whiskers(g,colour,style,m,age)
    soldier_groom.bind(g.v[start:beard],g.v[beard:],cut)
    # Fit the neck between the jaw and gorget and blend toward the neck joint.
    a,h=np.meshgrid(np.linspace(-PI,PI,33),np.linspace(-220,-46,13))
    r=54+6*gauss((h+208)/25)+6*gauss((h+84)/33)
    p=xyz(r*np.sin(a),h,-4+(r+4)*np.cos(a))
    g.panel(p,strip(3),shade=.84)
    neck=g.v[-1]
    neck[:,9]=3
    neck[:,13]=np.clip((1.59-neck[:,1])/.1,0,1)
    neck[:,12]=1-neck[:,13]
    v,f=g.done()
    sculpt(v,profile,rng)
    return v,f


def paint(folder):
    """Author pigment, tangent normal and ORM atlases at two thousand pixels."""
    from scipy.ndimage import gaussian_filter
    n=2048
    rng=np.random.default_rng(421)
    colour=np.full((n,n,3),90,np.float32)
    bump=np.zeros((n,n),np.float32)
    rough=np.full((n,n),162,np.float32)
    def noise(shape,scale):
        f=gaussian_filter(rng.standard_normal(shape,dtype=np.float32),scale)
        return f/(f.std()+1.e-6)
    def tile(x,y,w,h):
        return np.s_[round(y*n):round((y+h)*n),round(x*n):round((x+w)*n)]
    r=tile(0,0,.71,.68)
    u,v=np.meshgrid(np.arange(colour[r].shape[1],dtype=np.float32)/n,
                    np.arange(colour[r].shape[0],dtype=np.float32)/n)
    h=(.34-v)/.00285
    t=(u-.353)*PI/.335
    x=section(np.clip(h,-111,111))[:,:,0].astype('f')*np.sin(t)
    q=abs(x)
    def spot(a,b,c,d):
        return gauss((q-a)/b)*gauss((h-c)/d)*gauss(t/1.14)
    base=colour[r]
    def mix(f,c):
        base[:]+=f[:,:,None]*(np.array(c,dtype='f')-base)
    base[:]=[185,128,98]
    mix(.58*spot(38,21,-21,15)+.5*spot(0,14,-28,12),[195,93,75])
    mix(.66*spot(33,19,-1,16),[98,62,50])
    mix(.51*spot(30,18,-9,5),[110,65,59])
    mix(.42*spot(42,18,-23,8),[208,142,113])
    mix(.47*spot(47,20,-49,17),[126,86,66])
    mix(.73*spot(0,20,-36,5),[80,39,29])
    mix(.54*spot(0,25,-56,12),[129,49,46])
    mix(.65*gauss((h+87)/24),[104,78,66])
    mix(.32*gauss((h-55)/27),[74,43,29])
    mix(.9*spot(29,20,15,4.6),[60,34,21])
    grain=noise(h.shape,.3)
    patina=noise(h.shape,5)
    blotch=noise(h.shape,19)
    stubble=gauss((h+84-.35*q)/18)
    mask=np.clip(.78*stubble*(grain>1.03)+.3*(patina>1.25)*(grain>.2),0,.8)
    mix(mask,[51,37,29])
    base[:]+=(grain*5+patina*5+blotch*6)[:,:,None]
    # Nasolabial fold, lower lids and forehead furrows follow sculpt planes.
    fold=spot(24,12,-51,18)*gauss((q-21+.32*(h+49))/.95)
    fold+=spot(32,21,-10,7)*gauss((h+11-.017*(q-31)**2)/1.1)
    for row in (26,34,42):
        fold+=.45*spot(0,57,row,4)*gauss((h-row-1.4*np.sin(x*.12))/.77)
    for slope in (-.43,-.05,.29):
        fold+=.7*spot(50,9,-1,9)*gauss((h+1.7-slope*(q-44))/.62)
    fold+=.65*spot(6,6,12,12)*gauss((q-7-.09*(h-15))/.91)
    base[:]-=fold[:,:,None]*37
    # Broken capillaries, individual follicles and a dusty, windburned
    # complexion. Couple relief to the local skin type rather than RGB.
    pits=noise(h.shape,.85)
    pores=smooth(1.02,2.04,pits)*(.4+.65*spot(25,35,-21,31))
    freckles=smooth(1.78,2.42,noise(h.shape,2.1)+.23*blotch)
    mix(.55*freckles*spot(32,41,-22,31),[97,47,31])
    mix(.35*pores,[108,64,47])
    mix(.14*spot(31,33,-25,13)*smooth(1.,2.,patina),[139,36,30])
    dust=smooth(.33,2.6,blotch+.35*patina)*spot(49,19,-25,38)
    mix(.42*dust,[92,70,47])
    bump[r]=grain*.087+patina*.108+mask*.32-fold*.65-.35*pores
    rough[r]=167+grain*9+patina*9-35*spot(6,18,-19,25)+19*dust-15*spot(41,22,-24,11)
    for k,c in enumerate([(170,107,81),(131,65,50),(151,68,60),(142,95,69),
                           (206,146,118),(39,17,13),(60,32,21)]):
        r=tile(.715,.013+.041*k,.285,.04)
        grain=noise(bump[r].shape,.51)
        colour[r]=np.array(c)+(grain*5)[:,:,None]
        bump[r]=grain*.16
        if k==2:
            # Moist inner vermilion softens to drier skin at the edge.
            h,w=grain.shape
            line=np.linspace(0,1,h)[:,None]
            radial=noise(grain.shape,(6.,1.35))
            colour[r]=np.array([142,78,67])+(line*23+radial*5+grain*2)[:,:,None]
            rough[r]=97+line*69
            bump[r]=grain*.07+radial*.24
        elif k==0:
            ridge=np.linspace(0,1,len(grain))[:,None]
            colour[r]-=gauss((ridge-.49)/.08)[:,:,None]*32
    r=tile(.715,.48,.285,.197)
    u,v=np.meshgrid(.715+np.arange(colour[r].shape[1])/n,
                    .48+np.arange(colour[r].shape[0])/n)
    x=(u-.856)*14/.108
    y=(v-.587)/.012
    d=np.hypot(x,y)
    # Radial iris fibres, a shaded limbus and the small reflection from
    # the sky remain registered to the iris when the pupil turns.
    angle=np.arctan2(x,y)
    fibre=11*np.sin(103*angle+.4*d)+7*np.cos(61*angle-.17*d)
    iris=np.array([105,86,55])+(fibre+13*noise(d.shape,1.2))[:,:,None]
    iris*=((.34+.66*gauss((d-4.25)/1.15))*(.94+.19*np.tanh(y/2)))[:,:,None]
    capillary=noise(d.shape,(.9,8.2))
    sclera=np.array([191,174,158])+(4*capillary-26*smooth(7,14,abs(x)))[:,:,None]
    sclera[:,:,1:]-=(12*smooth(1.44,2.36,capillary))[:,:,None]
    colour[r]=np.where((d<5.94)[:,:,None],iris,sclera)
    colour[r][d<2.66]=[16,12,10]
    colour[r]*=(.57+.43*smooth(-4,1.5,y))[:,:,None]
    colour[r]+=gauss(np.hypot(x-1.9,y+1.76)/.8)[:,:,None]*234
    colour[r]+=gauss(np.hypot(x+2.1,y-.62)/.49)[:,:,None]*117
    rough[r]=51+18*smooth(6,11,d)
    # Longitudinal fibres, streaks of grey and darker roots on all hair locks.
    for k,c in enumerate([(61,40,29),(108,63,39),(72,61,50),(112,87,61)]):
        r=tile(.25*k,.68,.25,.32)
        h,w=bump[r].shape
        u,v=np.meshgrid(np.arange(w),np.linspace(0,1,h))
        p=u+5*np.sin(6*v+u*.029)+3*np.cos(v*15+u*.018)
        fine=rng.standard_normal(w)
        strand=np.interp(p,np.arange(w),fine)
        wide=gaussian_filter(fine,5)
        grey=23*(strand>1.4)
        glow=1-.31*gauss((v-.02)/.19)-.16*gauss((v-1)/.21)
        colour[r]=glow[:,:,None]*np.array(c)+(strand*17+40*np.interp(p,np.arange(w),wide)+grey)[:,:,None]
        bump[r]=.19*strand+.12*np.sin(p*1.77)
        rough[r]=159-22*strand
    dy,dx=np.gradient(bump)
    normal=unit(xyz(-dx,dy,1))
    folder=Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    for name,arr in [('BaseColor',colour),('Normal',127.5*(1+normal)),('ORM',xyz(242,rough,0))]:
        Image.fromarray(np.clip(arr,0,255).astype('uint8')).save(folder/f'T_Portrait_{name}.png',compress_level=2)


