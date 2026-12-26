"""Two market island stalls. +Z is the main counter, Y up, origin on the paving.
Run python market_bay.py unreal/Strand/Art/Town from the repository root.
"""
from pathlib import Path
import sys
import numpy as np

from clutter import grid
from pieces import A, CLOTH, GRASS, IRON, PLASTER, WOOD, Piece, barrel, fbm3, heading, normals, turn
from tumbleton import painted

IVORY = A(.82,.69,.47)
GOLD = A(.72,.43,.15)
RUSSET = A(.54,.095,.052)
ROPE = A(.53,.38,.19)
DYES = [A(.12,.24,.2), A(.46,.075,.046), A(.105,.13,.25), GOLD, IVORY, A(.29,.115,.17)]
FRUIT = [A(.69,.085,.036),A(.36,.47,.086),A(.84,.4,.042),A(.34,.115,.23),A(.71,.56,.31)]


def timber(s,a,b,width=.115,depth=None,up=(0,1,0)):
    s.bar([a,b],width,depth or width,up=up,sides=8,seg=.45,rough=.006,tone=s.r.uniform(.47,.83))


def frame(s):
    for x in (-3.35,0,3.35):
        timber(s,(x,2.47,-2.15),(x,2.47,2.15),.13,.14)
        timber(s,(x,2.44,0),(x,3.34,0),.12,up=(1,0,0))
        for q in (-1,1):
            z=q*1.65
            timber(s,(x,-.04,z),(x,2.52,z),.15,up=(1,0,0))
            timber(s,(x,1.85,z),(x,2.47,q*.94),.092)
            timber(s,(x,3.35,0),(x,2.47,q*2.17),.12,.095)
            for side in (-1,1):
                if abs(x+side*.68)<3.47:
                    timber(s,(x,1.83,z),(x+side*.68,2.5,z),.09)
            for y in (.15,2.36):
                s.bar([(x,y,z),(x,y+.065,z)],.17,.17,IRON,up=(0,0,1),sides=8,tone=.53,rough=.003)
    for z,y in ((-1.65,2.51),(1.65,2.51),(0,3.32)):
        timber(s,(-3.69,y,z),(3.69,y,z),.14)


def canvas(s,red):
    """Piecewise dyed linen, sagging between three trusses and rolled around two poles."""
    n=13
    for side in (-1,1):
        for j in range(n):
            x,v=np.meshgrid(np.linspace(-3.73+7.46*j/n,-3.73+7.46*(j+1)/n,10),
                            np.r_[np.linspace(0,1,20),1.08,1.16,1.24],indexing='ij')
            t=np.minimum(v,1.)
            drop=v-t
            z=side*(2.17*t+.25*drop)
            sag=np.sin(x*np.pi/3.35)**2
            fold=np.sin(11*x+1.4*t)+.32*np.cos(17*x-t*4)
            y=3.44-.9*t-.14*sag*np.sin(np.pi*t)-.05*sag-.017*fold*t-drop*1.12
            z+=side*drop*.135*fold
            p=np.stack([x,y,z],-1).reshape(-1,3)
            f=grid(*x.shape)[:,::side]
            N=normals(p,f)
            uv=np.stack([x,2.4*v],-1).reshape(-1,2)
            dye=(IVORY if j in (1,11) else RUSSET) if red else (IVORY if j%2 else GOLD)
            tone=dye*(.91+.24*fbm3(p*1.9,3,18)+.15*fbm3(p*7,2,11))[:,None]
            tone*=np.where((v.ravel()>.94)&(v.ravel()<1.04),.74,1.)[:,None]
            s.add(p,uv,f,CLOTH,tone,N=N)
            s.add(p-N*.007,uv,f[:,::-1],CLOTH,tone*.66,N=-N)
            if j%2==0:
                seam=p[::x.shape[1]]+N[::x.shape[1]]*.006
                s.bar(seam,.015,.017,CLOTH,sides=5,seg=.105,tone=dye*1.13,rough=.001)
        # Loose coils tied to the front and rear rails with pairs of hemp lashings.
        post=np.linspace(-3.78,3.78,43)
        hem=2.27-.05*np.sin(post*np.pi/3.35)**2
        s.bar(np.c_[post,hem,post*0+side*2.25],.17,.17,CLOTH,seg=.11,sides=12,
              square=2,tone=RUSSET if red else GOLD,rough=.004)
        for x in np.linspace(-3.35,3.35,7):
            y=2.27-.05*np.sin(x*np.pi/3.35)**2
            for shift in (-.018,.018):
                a=np.linspace(0,2*np.pi,18)
                s.bar(np.c_[a*0+x+shift,y+.1*np.sin(a),side*(2.25+.1*np.cos(a))],
                      .024,.024,CLOTH,sides=5,rough=.001,seg=.028,tone=ROPE)
            s.bar([(x,2.61,side*2.04),(x,2.54,side*2.22),(x,y,side*2.35),
                   (x+.055,y-.23,side*2.29)],.027,.027,CLOTH,sides=5,seg=.045,rough=.001,tone=ROPE)


def counter(s,x,z,half):
    for u in (-half+.17,half-.17):
        for v in (-.35,.35):
            timber(s,(x+u,-.03,z+v),(x+u,.93,z+v),.104,up=(0,0,1))
        timber(s,(x+u,.82,z-.52),(x+u,.82,z+.52),.105)
    for i in range(5):
        v=z+(i-2)*.21
        timber(s,(x-half,.91,v),(x+half,.91,v),.202,.07)
    for q in (-1,1):
        for y in (.23,.785):
            timber(s,(x-half,y,z+q*.43),(x+half,y,z+q*.43),.07,.155)
        for u in (-half+.17,half-.17):
            timber(s,(x+u,.31,z+q*.36),(x+u-np.sign(u)*.5,.8,z+q*.36),.079)


def hamper(s,x,y,z,dye,radius=.35):
    """Withy hoops, pale vertical stakes and concentric mounds of fruit."""
    h=radius*.81
    s.lathe([(.001,0),(.74*radius,0),(radius,h),(.001,h-.02)],WOOD,.75,20,(x,y,z))
    for i in range(7):
        t=(i+1)/7
        rr=radius*(.74+.26*t)
        s.lathe([(rr-.006,-.016),(rr+.013,0),(rr-.006,.016)],WOOD,A(1.28,1.05,.68),
                22,(x,y+h*t,z))
    for a in np.arange(12)*np.pi/6:
        d=A(np.cos(a),0,np.sin(a))*radius
        s.bar([A(x,y,z)+d*.78,A(x,y+h,z)+d*1.037],.024,.021,up=(1,0,0),sides=4,
              tone=A(1.1,.82,.55),rough=.001)
    for m,count in ((.78,13),(.43,7),(.1,2)):
        for i in range(count):
            a=2*np.pi*i/count+m
            k=radius*s.r.uniform(.176,.23)
            pos=(x+radius*m*np.cos(a),y+h+radius*(.41-.4*m)+s.r.uniform(-.018,.018),z+radius*m*np.sin(a))
            s.lathe([(.002,-.87*k),(.9*k,-.43*k),(k,.3*k),(.56*k,.8*k),(.005,.71*k)],
                    GRASS,dye*s.r.uniform(.63,1.25),7,pos,turn((1,.2,.2),s.r.uniform(-1,1)))


def jug(s,x,y,z,k):
    tone=A(.73,.32,.15)*s.r.uniform(.64,1.21)
    profile=[(.002,0),(.12,0),(.195,.19),(.173,.29),(.084,.39),(.083,.46),
             (.1,.47),(.098,.5),(.073,.5),(.068,.4),(.001,.24)]
    s.lathe(np.array(profile)*k,PLASTER,tone,16,(x,y,z))
    handle=np.array([[.08,.43,0],[.23,.45,0],[.27,.32,0],[.16,.19,0]])
    s.bar(handle*k+A(x,y,z),.038*k,.038*k,PLASTER,up=(0,0,1),sides=6,seg=.04,tone=tone,rough=.002)


def fabric(s,x,z):
    for row in range(3):
        for i in range(5-row):
            u=x+.275*(i-2+row*.5)
            center=(u,1.08+.231*row,z)
            tone=DYES[(i+row*3)%6]
            s.lathe([(.001,-.408),(.114,-.408),(.135,-.386),(.131,.386),(.114,.411),(.001,.411)],
                    CLOTH,tone,16,center,turn((1,0,0),np.pi/2),dent=.017)
            for q in (-1,1):
                s.lathe([(.134,-.017),(.138,.017)],CLOTH,IVORY*.83,14,
                        A(*center)+A(0,0,q*.29),turn((1,0,0),np.pi/2))


def stall(red):
    s=Piece(864 if red else 863)
    frame(s)
    canvas(s,red)
    for x in (-1.68,1.68):
        counter(s,x,1.29,1.49)
    counter(s,-1.68,-1.33,1.49)
    # Rear stock remains visible from the side lanes. A gap on the right gives access.
    for i in range(3):
        barrel(s,(2.83,.54,-1.54+i*.79),np.eye(3),1.22)
    for i in range(3):
        hamper(s,-2.65+.95*i,.95,-1.39,FRUIT[(3+i)%5],.39)
    for i in range(2):
        hamper(s,-3.4,0,-.76+i*.92,FRUIT[2-i],.4)
    for i in range(6):
        jug(s,.51+i%3*.5,.95,1.06+i//3*.45,s.r.uniform(.77,1.06))
    if red:
        fabric(s,-2.27,1.34)
        fabric(s,-.87,1.34)
        fabric(s,2.49,1.34)
    else:
        for i in range(4):
            hamper(s,-2.79+.74*i,.95,1.35,FRUIT[i],.338)
        hamper(s,2.63,.95,1.31,FRUIT[4],.42)
    for i in range(4):
        x=.59+i*.71
        tone=DYES[(i+2*int(red))%6]
        def border(u,v):
            stripe=(np.abs(v-.86)<.032)|(np.abs(v-.09)<.017)|(np.abs(v-.93)<.013)
            return np.where(stripe[...,None],IVORY,tone)
        painted(s,(x,2.52,-1.65),.665,1.31+.17*(i%3),border,(0,-1),seed=7*i,tear=.036,dense=18)
    for x in (-2.73,-2.15,-1.55,-.8):
        y=s.r.uniform(1.83,2.1)
        s.bar([(x,2.5,-1.67),(x,y,-1.67)],.02,.02,CLOTH,up=(0,0,1),sides=5,tone=ROPE)
        for j in range(9):
            a=j*2.4
            pos=(x+.077*np.sin(a),y-j*.041,-1.67+.077*np.cos(a))
            s.lathe([(.002,-.075),(.061,-.025),(.064,.023),(.019,.064),(.005,.101)],
                    GRASS,(IVORY if red else FRUIT[0])*s.r.uniform(.7,1.05),7,pos)
    return s


if __name__=='__main__':
    out=Path(sys.argv[1])
    out.mkdir(exist_ok=True,parents=True)
    for name in sys.argv[2:] or ('market_bay','market_cloth'):
        if name not in ('market_bay','market_cloth'):
            raise ValueError(name)
        mesh=stall(name=='market_cloth')
        for p,n,uv,c,f,slot in mesh.parts:
            assert all(np.isfinite(a).all() for a in (p,n,uv,c))
            assert np.max(np.abs(p[:,0]))<=3.9 and np.max(np.abs(p[:,2]))<=2.45
            assert p[:,1].min()>=-.06 and p[:,1].max()<=3.51
            assert f.min()>=0 and f.max()<len(p)
        mesh.save(out,name)
