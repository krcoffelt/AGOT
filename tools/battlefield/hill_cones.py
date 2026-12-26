"""An E21 courtyard house on a 5.8 x 8.8 m home2a plot. Y up, street at +Z."""
from pathlib import Path
import numpy as np
from pieces import A, BACK, IRON, PLASTER, STONE, WOOD, Piece, heading, leaf, noise3, turn

Y=A(0,1,0)
Z=A(0,0,1)
X=A(1,0,0)
LIME=A(1.03,.932,.78)
SAND=A(1.12,1.044,.93)
TAU=2*np.pi


def cone(s,x,z,bottom,radius,height,light):
    """Independent, randomly staggered courses of tapered limestone flags."""
    at=A(x,bottom,z)
    steps=round(height/.126)
    slope=np.linspace(0,1,steps+1)
    radii=radius*(1-slope)**.89+.057
    s.lathe(list(zip(radii-.052,height*slope)),STONE,.49,64,at)
    for i in range(steps):
        r,r2=radii[i:i+2]
        count=max(6,round(TAU*r/s.r.uniform(.28,.365)))
        cuts=(np.arange(count)+s.r.uniform(-.135,.135,count)+s.r.random())*TAU/count
        a=cuts+.002
        b=np.r_[cuts[1:],cuts[0]+TAU]-.002
        angles=np.stack([a,(a+b)*.5,b],1)
        base=at+i*height/steps*Y
        out=np.stack([np.sin(angles),angles*0,np.cos(angles)],2)
        foot=base+out*(r+s.r.normal(0,.014,(count,3,1)))
        foot+=Y*s.r.normal(0,.013,(count,3,1))
        head=base+out*max(.029,r2-.05)+Y*(height/steps+.043)
        p=np.concatenate([foot,head,foot-.072*Y-out*.02,head-.071*Y],1)
        # Tangent goes left to right on the front elevation.
        faces=[]
        for j in (0,1):
            faces.extend([[j,j+1,j+3],[j+1,j+4,j+3],
                          [j+6,j+7,j],[j+7,j+1,j],[j+9,j+10,j+6],[j+10,j+7,j+6]])
        faces.extend([[0,3,6],[6,3,9],[2,8,5],[8,11,5]])
        faces=(np.array(faces)[None]+12*np.arange(count)[:,None,None]).reshape(-1,3)
        uv=np.stack([np.tile(angles*r,(1,4)),p[:,:,1]],2)+s.r.random((count,1,2))*2
        tint=A(.907,.852,.74)*light*s.r.uniform(.7,1.19,(count,1))*s.r.uniform(.954,1.05,(count,3))
        color=tint[:,None]*np.repeat([1,.72,.62,.54],3)[None,:,None]
        s.add(p.reshape(-1,3),uv.reshape(-1,2),faces,STONE,color.reshape(-1,3))
    s.lathe([(.29,-.24),(.222,-.062),(.16,.035),(.094,.117),(.128,.15),
             (.085,.196),(.077,.287),(.004,.431)],PLASTER,SAND*1.22,16,
            at+Y*height,dent=.036)


def plaster(s,x1,x2,y1,y2,depth,tint):
    """Uneven lime render with run-off below the eaves and worn patches."""
    m,n=max(3,round((x2-x1)*7)),max(3,round((y2-y1)*7))
    u,v=np.meshgrid(np.linspace(x1,x2,m),np.linspace(y1,y2,n),indexing='ij')
    uv=np.c_[u.ravel(),v.ravel()]
    p=np.c_[uv,np.full(len(uv),depth)]
    q=noise3(p*1.13,11)+.42*noise3(p*4.5,3)
    p[:,2]+=.023*q
    stain=noise3(p*A(3,.34,1),7)
    tone=tint*(1+.14*q+.1*stain)[:,None]
    k=(np.arange(m-1)[:,None]*n+np.arange(n-1)).ravel()
    f=np.r_[np.c_[k,k+n,k+1],np.c_[k+1,k+n,k+n+1]]
    s.add(p,uv,f,PLASTER,tone)


def casement(s,x,y,width,height,shutters):
    c=A(x,y,0)
    w=width/2
    s.block(c+Y*height/2-Z*.093,(w+.035,height/2+.05,.027),tone=.065,slot=WOOD,fine=4)
    for sign in [-1,1]:
        at=c+X*sign*w
        s.bar([at,at+Y*height],.073,.19,up=Z,tone=.51,sides=8)
        if shutters:
            for j in range(3):
                post=at+sign*X*(.06+w*(j+.5)/3)+Z*(.082+.015*j)
                s.bar([post,post+Y*height],w/3-.008,.068,up=Z,
                      tone=A(.65,.285,.204)*s.r.uniform(.67,1.12),sides=8,rough=.005)
            for level in (.17,height-.17):
                post=at+sign*.043*X+Z*.126+Y*level
                s.bar([post,post+sign*w*X+.04*Z],.045,.066,tone=.42,sides=6)
    for u in [-.42,0,.42]:
        base=c+X*u*w-Z*.022
        s.bar([base,base+Y*height],.031,.039,IRON,up=Z,tone=.44,sides=6)
    s.block(c+.037*Z,(w+.166,.073,.156),wear=.018,tone=SAND)
    s.block(c+Y*height,(w+.12,.102,.107),wear=.022,tone=SAND*.91)


def door(s):
    c=A(.6,.11,0)
    spring=1.746
    for j in range(10):
        dx=(j-4.5)*.127
        h=spring+np.sqrt(.645**2-dx**2)
        base=c+X*dx-Z*.035
        s.bar([base,base+h*Y],.124,.082,up=Z,tone=s.r.uniform(.33,.56),
              sides=8,square=10,rough=.005)
    for side in [-1,1]:
        for j in range(5):
            s.block(c+X*side*.791+Y*spring*(j+.5)/5,
                    (.153,spring/10,.151),tone=SAND*s.r.uniform(.82,1.02),wear=.022)
        for y in (.42,1.46):
            p=c+side*X*.602+Y*y+.025*Z
            s.bar([p,p-X*side*.49],.034,.069,IRON,tone=.49,sides=8)
            for offset in (.08,.39):
                q=p-X*side*offset+Z*.018
                s.bar([q,q+.025*Z],.033,.033,IRON,tone=.64,sides=6)
    for j in range(13):
        a=np.pi*(j+.5)/13
        s.block(c+Y*spring+.8*(X*np.cos(a)+Y*np.sin(a))+Z*.024,
                (.101,.175 if j!=6 else .218,.155),turn(Z,a-np.pi/2),
                wear=.019,tone=SAND*s.r.uniform(.89,1.14))
    s.lathe([(.082,0),(.091,.019),(.068,.027),(.062,.006),(.082,0)],
            IRON,.91,16,c+X*.18+Y*.91+Z*.07,turn(X,np.pi/2))
    s.block(c+Z*.09-Y*.102,(.93,.113,.246),wear=.031,tone=SAND*.87)


def face(s,width,depth,height,angle,windows,entry=False):
    # Build on a local XY wall, with openings right through the render.
    wall=Piece(int(s.r.integers(100000)))
    h=width/2
    for left,right in ([(-h,-.03),(1.23,h)] if entry else [(-h,h)]):
        leaf(wall,(left,0),(right,0),-2.31,.78,.275,(0,1),wear=.031,fine=4,skip=BACK)
    if entry:
        leaf(wall,(-.03,0),(1.23,0),-2.31,.03,.275,(0,1),fine=4,skip=BACK)
    holes=[(x-w/2,x+w/2,y,y+t) for x,y,w,t,_ in windows]
    if entry:
        # Segment the arch's intrados so no square cuts remain outside its stones.
        for j in range(12):
            u=(j-6)*.108
            holes.append((.6+u,.6+u+.108,.7,1.856+np.sqrt(.654**2-(u+.054)**2)))
    cuts=sorted(set([-h,h]+[u for cut in holes for u in cut[:2]]))
    tint=LIME*wall.r.uniform(.89,1.07)
    for a,b in zip(cuts,cuts[1:]):
        if b-a<.001: continue
        last=.717
        for low,high in sorted((c,d) for l,r,c,d in holes if l<(a+b)/2<r):
            if low>last: plaster(wall,a,b,last,low,0,tint)
            last=high
        plaster(wall,a,b,last,height,0,tint)
    for win in windows: casement(wall,*win)
    if entry: door(wall)
    for j in range(round(width/.85)):
        w=width/round(width/.85)
        wall.block((-h+w*(j+.5),height-.136,.004),(w/2,.126,.135),
                   tone=SAND*wall.r.uniform(.82,1.13),wear=.022,fine=4)
    s.join(wall,heading(angle),heading(angle)@(depth*Z))


def build():
    s=Piece(821)
    # Concealed continuous core and high rear room behind the lower twin bays.
    s.block((0,1.26,0),(2.691,3.56,4.01),wear=.01,tone=.38,fine=7)
    face(s,5.72,4.18,5.07,0,[(-1.62,1.06,.72,1.09,False),(-1.45,3.21,.83,1.11,True),
                               (1.26,3.31,.72,1.02,True)],True)
    face(s,5.72,4.18,5.07,np.pi,[(-1.13,3.34,.65,.95,False),(1.24,3.27,.77,1.01,True)])
    for sign in [-1,1]:
        face(s,8.36,2.855,5.07,sign*np.pi/2,
             [(-2.57,3.22,.82,1.03,False),(.25,3.09,.72,1.17,True),
              (2.6,3.35,.62,.9,False),(-1.54,1.18,.61,.96,False),(1.89,1.15,.58,1,False)])
        for z in [-4.054,4.054]:
            for j in range(12):
                s.block((sign*2.716,.862+j*.34,z),(s.r.uniform(.18,.24),.172,.206),
                        tone=SAND*s.r.uniform(.79,.94),wear=.027,fine=4)
    # A low parapet catches the rain between the three stacks of roof flags.
    s.block((0,5.002,0),(2.878,.104,4.196),tone=SAND,fine=7)
    s.block((0,5.333,-1.22),(2.803,.35,2.909),tone=LIME,fine=7)
    for sign in [-1,1]:
        for j in range(12):
            s.block((sign*2.759,5.641,-3.935+j*.491),(.173,.116,.242),
                    tone=SAND*s.r.uniform(.91,1.12),fine=4)
            s.block((-2.713+j*.492,5.646,-1.22+sign*2.87),(.252,.113,.182),
                    tone=SAND*s.r.uniform(.94,1.09),fine=4)
        for j in range(6):
            s.block((sign*2.769,5.174,1.633+j*.468),(.146,.135,.233),tone=SAND,fine=4)
            s.block((sign*(j+.5)*.48,5.171,4.131),(.238,.137,.162),tone=SAND,fine=4)
    cone(s,0,-1.231,5.684,2.734,3.415,1.)
    cone(s,-1.398,2.836,5.086,1.342,1.875,.928)
    cone(s,1.405,2.84,5.086,1.331,1.609,1.056)
    # Narrow clay chimney emerging from the flat corner of the upper terrace.
    for j in range(7):
        s.block((-2.338,5.802+j*.241,-3.566),(.244,.126,.234),
                wear=.025,tone=LIME*s.r.uniform(.79,1.03),fine=4)
    s.block((-2.338,7.438,-3.566),(.325,.084,.296),tone=SAND)
    s.lathe([(.18,0),(.146,.32),(.181,.334),(.168,.388),(.108,.388),(.092,.04)],
            STONE,A(.81,.451,.306),16,(-2.338,7.47,-3.566))
    for i,(p,n,uv,c,f,slot) in enumerate(s.parts):
        if slot not in (PLASTER,STONE): continue
        streak=noise3(p*A(3.31,.16,3.31),8)
        cloud=noise3(p*.6,16)
        damp=np.clip((1.32-p[:,1]+cloud*.47)*.71,0,1)
        value=(1+.136*streak+.153*cloud)[:,None]*(1-damp[:,None]*A(.51,.444,.575))
        s.parts[i]=(p,n,uv,c*value,f,slot)
    return s


if __name__=='__main__':
    target=Path(__file__).resolve().parents[2]/'unreal/Strand/Saved/Scenery/HillDelivery'
    target.mkdir(parents=True,exist_ok=True)
    model=build()
    p,n,uv,c,f,m=model.save(target,'hill_cones')
    print(p.min(0),p.max(0))
    assert all(np.isfinite(q).all() for q in (p,n,uv,c))
    assert f.min()>=0 and f.max()<len(p)
    assert abs(p[:,0]).max()<3.17 and abs(p[:,2]).max()<4.67
    assert p[:,1].min()<-1.5 and 8.8<p[:,1].max()<10
