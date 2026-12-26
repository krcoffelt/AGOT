"""Four market workers. Run python -B village_folk.py OUT with NumPy and Pillow.
Metres, Y up, +Z front, floor at zero. Static environment set dressing.
Uses the same head meshes and face atlases as the game, without headgear cards.
"""
from pathlib import Path
import sys
import numpy as np
from PIL import Image
from pieces import Piece, A, CLOTH, WOOD, IRON, heading, turn, unit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'faces'))
from smesh import read

GAME=Path(__file__).resolve().parents[2]/'unreal'/'Strand'
X,Y,Z=np.eye(3)
TAU=np.pi*2
LINEN=A(.86,.718,.501)
HIDE=A(.139,.061,.028)
DARK=A(.048,.023,.014)
BUCKLE=A(1.09,.69,.281)
BOTH=(-1,1)


def cord(s,points,d,tone,slot=CLOTH,tip=1.,sides=7):
    p=np.asarray(points)
    up=np.eye(3)[np.argmin(np.ptp(p,axis=0))]
    s.bar(p,d,d,slot,up=up,tone=tone,rough=d*.014,seg=max(.009,d*.61),
          square=2,sides=sides,taper=(1.,tip))


def grid(s,p,tone,reverse=False):
    rows,n=p.shape[:2]
    i=(np.arange(rows-1)[:,None]*n+np.arange(n-1)).ravel()
    f=np.r_[np.c_[i,i+1,i+n],np.c_[i+n,i+1,i+n+1]]
    if reverse: f=f[:,::-1]
    u=np.cumsum(np.linalg.norm(np.diff(p,axis=1,prepend=p[:,:1]),axis=2),axis=1)
    v=np.cumsum(np.linalg.norm(np.diff(p,axis=0,prepend=p[:1]),axis=2),axis=0)
    s.add(p.reshape(-1,3),np.stack([u,v],2).reshape(-1,2),f,CLOTH,
          np.broadcast_to(tone,p.shape).reshape(-1,3))


def ball(s,at,size,tone,R=np.eye(3),n=12):
    a,b,c=size
    t=np.linspace(-1.562,1.562,9)[:,None]
    u=np.linspace(0,TAU,n+1)
    p=np.stack([a*np.cos(t)*np.sin(u),b*np.sin(t)+0*u,c*np.cos(t)*np.cos(u)],2)
    grid(s,p@R.T+at,tone)


def garment(s,rows,tone,fold=.005,flutes=11,n=48):
    # Station tuples contain height, lateral and sagittal radii, and centre X,Z.
    y,w,d,x,z=np.array(rows).T[:,:,None]
    a=np.linspace(-np.pi,np.pi,n+1)
    m=np.sin(a*flutes+y*3.7+np.sin(a*3+y*6))+.34*np.sin(a*flutes*2-y*2)
    r=m*fold
    p=np.stack([x+(w+r)*np.sin(a),y+.0018*np.sin(a*6+y*8),z+(d+r)*np.cos(a)],2)
    grid(s,p,tone*(.916+.091*m[...,None]))
    return p


def limb(s,a,b,profile,tone,wrinkles=0,n=18):
    axis=unit(b-a)
    u=unit(np.cross(np.eye(3)[np.argmin(abs(axis))],axis))
    v=np.cross(axis,u)
    t,r=np.array(profile).T
    angle=np.linspace(0,TAU,n+1)
    q=r[:,None]*(1+wrinkles*np.sin(angle*6+t[:,None]*7))
    ring=(np.outer(np.cos(angle),u)+np.outer(np.sin(angle),v))
    grid(s,a+(b-a)*t[:,None,None]+q[...,None]*ring,tone)


def cap(s,job):
    # Fit the coif over the skull and the ears but leave the orbital region open.
    fabric=[LINEN,LINEN*.81,A(.246,.106,.06),DARK*1.85][job]
    hair=[A(.115,.047,.019),A(.22,.114,.042),DARK,A(.084,.049,.026)][job]
    for side in BOTH:
        for k in range(6):
            x=side*(.072+k*.002)
            z=.074-.009*k
            cord(s,[(x,1.726,z),(x*1.06,1.675,z+.014),
                    (x*1.11,1.637,z),(x*1.025,1.622-.002*k,z-.005)],
                 .019,hair*(.78+k*.06),tip=.24)
    # Hood curtain running around the nape, cut away at the face.
    a=np.linspace(.895,TAU-.895,43)
    y,r,d,z=np.array([(1.472,.135,.118,-.01),(1.53,.107,.107,-.002),
                      (1.58,.111,.125,-.002),(1.645,.113,.132,0),
                      (1.70,.099,.13,0),(1.74,.089,.128,.002)]).T[:,:,None]
    if job in (0,2):
        p=np.stack([(r+.005*np.cos(10*a))*np.sin(a), y+.018*np.cos(a),
                    z+d*np.cos(a)],2)
        grid(s,p,fabric*.84)
        for k in (0,-1):
            cord(s,p[:,k],.012,fabric)
            cord(s,[p[2,k],(.054*np.sign(p[2,k,0]),1.539,.079),
                    (0,1.519,.083)],.009,fabric)
        cord(s,[(0,1.526,.079),(.008,1.49,.108),(.012,1.448,.133)],.012,fabric,tip=.53)
    else:
        p=np.stack([r[1:]*.975*np.sin(a),y[1:]+.015*np.cos(a),z[1:]+d[1:]*np.cos(a)],2)
        grid(s,p,hair)
        for theta in np.linspace(1.06,5.22,16):
            d=A(np.sin(theta),0,np.cos(theta))
            cord(s,[Y*1.687+d*.1,Y*1.61+d*.125,Y*1.555+d*.11,
                    Y*(1.514+s.r.uniform(-.02,.026))+d*.103],.031,hair*s.r.uniform(.7,1.17),tip=.36)
    lean=[.009,-.025,.012,.017][job]
    extra=[.0,.019,.015,-.004][job]
    garment(s,[(1.706,.098,.131,0,-.004),(1.722,.107,.134,0,-.004),
               (1.741,.112,.137,0,-.006),(1.764,.113,.125,lean*.5,-.012),
               (1.796,.088,.1,lean,-.023),(1.81+extra,.051,.067,lean,-.032),
               (1.818+extra,.002,.002,lean,-.032)],fabric,.003,15)
    garment(s,[(1.697,.098,.13,0,-.003),(1.702,.107,.138,0,-.003),
               (1.718,.109,.14,0,-.003),(1.727,.105,.137,0,-.003)],fabric*.87,.001)
    if job==0: ball(s,A(0,1.693,-.127),(.082,.068,.068),fabric*.91)
    if job==3:
        # Short forked beard and moustache with individual tapered locks.
        for x in np.linspace(-.074,.074,31):
            z=.105-.062*(x/.074)**2
            y=1.596+.034*(x/.074)**2
            cord(s,[(x,y,z),(x,1.568,z+.022),
                    (x*.75,1.529,z+.018),(x*.73,1.486+s.r.uniform(-.008,.013),z-.002)],
                 .023,hair*s.r.uniform(.65,1.32),tip=.21)
        for side in BOTH:
            for i in range(6):
                cord(s,[(0,1.611+i*.001,.114),(.026*side,1.606,.131),
                        (.05*side,1.581+i*.002,.11)],.011,hair*(.76+.087*i),tip=.22)


def portrait(s,job,neck):
    name,tag=[('hero_2_head','Hero2'),('head_09','09'),
              ('hero_4_head','Hero4'),('head_13','13')][job]
    v,f=read(name)
    solid=(v[:,6]<.625)|(v[:,7]<.3125)
    f=f[solid[f].all(1)]
    use,remap=np.unique(f,return_inverse=True)
    v=v[use]
    image=np.asarray(Image.open(GAME/'Art'/'Textures'/f'T_Face{tag}_BaseColor.jpg'))
    uv=v[:,6:8].astype(float)
    u,t=(uv*image.shape[1::-1]).astype(int).T
    c=np.clip(image[t,u,:3]/255,.028,.94)**2.2*2.11
    c=np.clip(c,.012,1.46)
    # The bare skin under the hair atlas already carries stubble and brows.
    skin=np.median(c[(v[:,2]>.084)&(v[:,1]>1.603)],axis=0)
    head=Piece(250+job)
    head.add(v[:,:3],v[:,:2],remap.reshape(-1,3),CLOTH,c,N=v[:,3:6])
    cap(head,job)
    yaw=[.28,-.215,.19,-.32][job]
    pitch=[.087,.233,.376,.138][job]
    R=heading(yaw)@turn(X,pitch)
    s.join(head,R,neck-R@A(0,1.515,0))
    return skin

def shoe(s,q,p):
    t=heading(q*.18)
    for y,h,r,tone in [(.018,.018,.065,DARK),(.052,.045,.062,HIDE)]:
        ball(s,p+A(0,y,.036),(r,h,.148),tone,t,18)
    ball(s,p+A(0,.092,-.017),(.062,.08,.093),HIDE*.79)
    for j in range(3):
        y=.088+j*.012
        z=.079-j*.014
        cord(s,[p+A(-.038,y,z-.008),p+A(0,y+.005,z+.019),
                p+A(.038,y,z-.008)],.006,HIDE*2.1)


def body(s,job):
    dyes=[A(.115,.235,.197),A(.398,.245,.126),A(.16,.188,.264),A(.321,.116,.052)]
    dye=dyes[job]
    broad=[.94,1.08,.964,1.17][job]
    long=job in (0,2)
    dz=[.003,.039,.134,.042][job]
    dx=[-.022,.016,-.046,.037][job]
    ylow=.147 if long else .695
    half=[.122,.156,.167,.194][job]
    stride=[.107,-.059,-.144,.112][job]
    for q in BOTH:
        foot=A(q*half,0,q*stride)
        shoe(s,q,foot)
        ankle=foot+Y*.086
        knee=A(q*(half*.71+.036),.487,q*stride*.65+.045)
        hip=A(q*.091,.93,0)
        for a,b,r in [(ankle,knee,.079),(knee,hip,.109)]:
            limb(s,a,b,[(-.046,.65*r),(.06,.71*r),(.24,.74*r),(.46,1.01*r),(.62,r),
                        (.83,.94*r),(1.021,.85*r)],A(.139,.123,.097),.043)
        limb(s,ankle,knee,[(0,.066),(.27,.068),(.34,.074),(.395,.07),(.4,.057)],HIDE,.051)
        for t in (.28,.34):
            limb(s,ankle,knee,[(t,.074),(t+.026,.074)],DARK,.02)
    hem=.093 if long else .048
    rows=[]
    for h in np.linspace(ylow,.968,16):
        u=(.968-h)/(.968-ylow)
        rows.append((h,.189*broad+.008+u*hem,.152+u*hem*.75,0,.018+.018*u))
    skirt=garment(s,rows,dye,.011,16,64)
    cord(s,skirt[0],.012,dye*.55)
    cord(s,skirt[1],.007,dye*1.48)
    garment(s,[(.903,.205*broad,.164,0,.019),(.958,.182*broad,.149,0,.012),
               (1.008,.151*broad,.129,0,.012),(1.04,.166*broad,.134,0,.015),
               (1.063,.18*broad,.143,0,.012),(1.093,.175*broad,.136,dx*.22,.014),
               (1.164,.168*broad,.13,dx*.35,dz*.32),
               (1.247,.181*broad,.143,dx*.53,dz*.57),
               (1.322,.203*broad,.147,dx*.68,dz*.71),
               (1.379,.219*broad,.126,dx*.83,dz*.86),
               (1.423,.214*broad,.113,dx*.9,dz*.91),
               (1.458,.176*broad,.098,dx,dz),(1.493,.081,.086,dx,dz),
               (1.502,.054,.061,dx,dz)],dye,.006,13)
    leather=job==3
    apron=HIDE if leather else [A(.535,.379,.216),LINEN,A(.42,.327,.222)][job]
    # Cross-grain gathers at the waist, a splayed bottom hem and fine binding.
    aa=[]
    for y in np.linspace((.31 if long else .61),1.001,18):
        w=np.interp(y,[ylow,.90,.96,1.001],[.200,.154,.139,.129])
        x=np.linspace(-w,w,30)
        r=np.interp(y,[ylow,.90,.958,1.001],[.196*broad+hem,.205*broad,.182*broad,.151*broad])
        z=np.interp(y,[ylow,.90,.958,1.001],[.152+hem*.75,.165,.151,.13])
        zz=z*np.sqrt(np.clip(1-(x/r)**2,0,1))+.051+.007*np.sin(x*84+y*4)+.015*(1-y)
        aa.append(np.stack([x,y+.004*np.cos(x*33+y*4),zz],1))
    aa=np.array(aa)
    grid(s,aa,apron)
    for edge in (aa[0],aa[:,0],aa[:,-1]): cord(s,edge,.008,apron*.57)
    if job in (1,3):
        y=np.linspace(1.,1.39,17)[:,None]
        x=np.linspace(-.133,.133,23)*(1-.21*(y-1)*2.4)
        z=np.interp(y,[1,1.075,1.17,1.31,1.39],[.177,.177,.154,.161,.141])+dz*(y-1)*2.1
        z=z-.95*x*x+.003*np.sin(x*58+y*9)
        bib=np.stack([x+dx*(y-1)*2,y+0*x,z],2)
        grid(s,bib,apron)
        for q in BOTH:
            k=0 if q<0 else -1
            cord(s,bib[:,k],.008,apron*.69)
            cord(s,[bib[-1,k],A(dx+.104*q,1.496,dz+.094),
                    A(dx+.094*q,1.501,dz-.025),A(dx+.104*q,1.398,dz-.093)],.029,apron*.75)
            ball(s,bib[-1,k]+Z*.003,(.009,.009,.007),BUCKLE)
    garment(s,[(.982,.177*broad,.165,0,.026),(.99,.182*broad,.17,0,.026),
               (1.028,.179*broad,.168,0,.026),(1.03,.169*broad,.149,0,.026)],HIDE,.0007)
    cord(s,[(-.037,.983,.198),(.039,.983,.198),(.039,1.031,.198),
            (-.037,1.031,.198),(-.037,.983,.198)],.009,BUCKLE,IRON)
    cord(s,[(0,.981,.2),(0,1.019,.2)],.007,BUCKLE,IRON)
    hx=-.155*broad
    ball(s,A(hx,.897,.139),(.073,.078,.05),HIDE*.75)
    cord(s,[(hx,.89,.154),(hx,.959,.133),(hx,1.018,.105)],.028,HIDE)
    cord(s,[(hx-.05,.938,.153),(hx,.92,.213),(hx+.05,.938,.153)],.012,HIDE*1.6)
    garment(s,[(1.443,.174,.119,dx,dz),(1.476,.14,.124,dx,dz),
               (1.491,.128,.108,dx,dz),(1.508,.096,.095,dx,dz),
               (1.522,.08,.088,dx,dz),(1.538,.085,.079,dx,dz)],
             (LINEN*.85 if job==1 else dye*.74),.004,10)
    skin=portrait(s,job,A(dx,1.515,dz))
    return A(dx*.87,1.398,dz*.88),broad,dye,skin


def arm(s,job,q,shoulder,hand,axis,dye,skin):
    # Solve two-link arms. The wrist stops behind the grip and elbows flare
    # outward and back to clear the ribcage. Fingers close around each tool.
    axis=unit(axis)
    direction=unit(hand-shoulder)
    pole=A(q*.68,-.65,-1.)
    v=unit(pole-direction*np.dot(pole,direction))
    dist=np.linalg.norm(hand-shoulder)
    reach=(dist**2+.31**2-.358**2)/(2*dist)
    elbow=shoulder+direction*reach+v*np.sqrt(max(.0008,.31**2-reach**2))
    fore=unit(hand-elbow)
    wrist=hand-.083*fore
    shirt=LINEN*.84 if job in (1,3) else dye*1.12
    ball(s,shoulder,(.088,.091,.096),shirt)
    limb(s,shoulder,elbow,[(-.078,.081),(.068,.089),(.27,.084),(.57,.078),(.69,.068),
                          (.78,.079),(.839,.07),(.90,.073),(1.02,.064)],shirt,.056,24)
    ball(s,elbow,(.068,.069,.067),shirt)
    limb(s,elbow,wrist,[(0,.055),(.18,.061),(.334,.057),(.56,.045),(.83,.036),(1.061,.031)],skin*.91)
    stop=[.85,.28,.89,.187][job]
    limb(s,elbow,wrist,[(-.053,.057),(.06,.069),(.21*stop+.06,.071),
                        (.55*stop,.066),(.8*stop,.058),(stop,.048 if stop>.5 else .063)],
         shirt,.07,21)
    r=.053 if stop>.5 else .071
    limb(s,elbow,wrist,[(stop-.07,r-.006),(stop-.05,r),(stop+.03,r),
                        (stop+.054,r-.013)],shirt*.73,.026)
    # Curl four separate fingers over the shaft, thumb opposed.
    a=unit(fore-axis*np.dot(axis,fore))
    side=unit(np.cross(axis,a))
    if side[1]<0: side=-side
    palm=hand-.031*a
    ball(s,palm,(.047,.034,.054),skin,np.stack([axis,side,a],1)*np.array([1,1,np.sign(np.dot(np.cross(axis,side),a))]))
    ball(s,wrist,(.032,.034,.036),skin)
    for i in range(4):
        h=hand+axis*((i-1.5)*.018)
        cord(s,[h-.042*a+.011*side,h-.012*a+.035*side,h+.025*a+.033*side,
                h+.036*a-.001*side,h+.015*a-.025*side],.019-i*.001,skin*(1.05-.045*i),tip=.79)
    cord(s,[palm+axis*.028,hand+axis*.046-.033*side,
            hand+.022*axis-.025*side+.015*a],.024,skin*.94,tip=.74)
    print(' arm %.3f m upper, %.3f m forearm to grip' % (np.linalg.norm(elbow-shoulder),np.linalg.norm(hand-elbow)))

def carry(s):
    at=A(0,.939,.368)
    wick=A(1.31,1.06,.674)
    s.lathe([(.001,.004),(.179,.007),(.212,.167),(.209,.181),
             (.182,.163),(.15,.043),(.001,.043)],WOOD,wick*.56,32,at)
    a=np.linspace(0,TAU,73)
    for i in range(11):
        r=.178+.0036*i+.005*np.sin(18*a+np.pi*i)
        p=at+np.stack([r*np.sin(a),.011+.016*i+0*a,r*np.cos(a)],1)
        cord(s,p,.016,wick*s.r.uniform(.79,1.12),WOOD,sides=5)
    for t in np.arange(24)*TAU/24:
        d=A(np.sin(t),0,np.cos(t))
        cord(s,[at+d*.174,at+.172*Y+.218*d],.012,wick*.74,WOOD,sides=5)
    grips=[]
    for q in BOTH:
        centre=at+.222*q*X+.141*Y
        cord(s,[at+.191*q*X-.071*Z+.089*Y,centre-.087*Z,centre+.087*Z,
                at+.191*q*X+.071*Z+.089*Y],.025,wick,WOOD)
        grips.append((centre,Z))
    for i in range(22):
        t=i*2.4
        r=np.sqrt(i/22)*.173
        p=at+A(r*np.sin(t),.237-.35*r,r*np.cos(t))
        ball(s,p,(.04,.039,.041),[A(.39,.034,.013),A(.261,.272,.046),A(.69,.263,.026)][i%3],n=9)
        cord(s,[p+.029*Y,p+.047*Y+X*.008],.005,HIDE)
    return grips


def bake(s):
    s.block((0,1.024,.418),(.34,.017,.187),wear=.005,fine=5,slot=WOOD,tone=1.14)
    for q in BOTH:
        cord(s,[(-.33,1.05,.418+q*.172),(.33,1.05,.418+q*.172)],.033,HIDE*6,WOOD)
    for j in range(3):
        at=A((j-1)*.19,1.097,.417)
        R=heading(s.r.uniform(-.14,.14))
        ball(s,at,(.089,.066,.149),A(.728,.314,.085)*(1-.11*j),R,22)
        for z in (-.065,0,.065):
            path=[]
            for t in np.linspace(-.63,.63,13):
                path.append(at+R@A(.089*t,.066*np.sqrt(1-t*t-((z+t*.029)/.149)**2),z+t*.029))
            cord(s,path,.008,LINEN*.94)
    return [(A(q*.319,1.037,.384),Z) for q in BOTH]


def sweep(s):
    heel=A(.367,.257,.733)
    top=A(-.31,1.46,.315)
    d=unit(heel-top)
    cord(s,[top,heel],.036,A(.88,.72,.55),WOOD)
    for i in range(52):
        a=i*2.4
        r=np.sqrt((i+.5)/52)
        start=heel-.119*d+r*.036*A(np.cos(a),0,np.sin(a))
        end=heel+A(.122+.155*r*np.cos(a),-.254,.087+.068*r*np.sin(a))
        cord(s,[start,heel+(start-heel+.119*d)*1.46,
                (end+heel)*.5+.015*Z,end],.015,
             A(1.26,.967,.511)*s.r.uniform(.47,1.08),WOOD,sides=5,tip=.53)
    for f in (.026,.067):
        a=np.linspace(0,TAU,18)
        cord(s,heel-f*d+np.stack([.052*np.cos(a),a*0,.054*np.sin(a)],1),.014,HIDE*2)
    return [(top+t*(heel-top),d) for t in (.209,.468)]


def smith(s):
    # Tongs and a short cross-peen hammer, held away from the apron.
    a=A(-.345,1.108,.347)
    d=unit(A(-.32,.81,.39))
    cord(s,[a-.153*d,a+.291*d],.039,A(.8,.56,.31),WOOD)
    R=turn(unit(np.cross(Y,d)),np.arccos(np.dot(Y,d)))
    p=a+d*.249
    s.block(p,(.137,.053,.049),R,wear=.008,fine=5,slot=IRON,tone=.65)
    for q in BOTH:
        s.block(p+q*.133*R[:,0],(.027,.057,.052 if q<0 else .022),R,
                wear=.007,fine=4,slot=IRON,tone=.91)
    b=A(.367,.931,.246)
    axis=unit(A(-.11,-.58,.84))
    c=b+.25*axis
    for q in BOTH:
        cord(s,[b-axis*.119+q*.026*X,b+q*.017*X,c+q*.005*X,
                c+.089*axis-q*.069*X,c+.181*axis-q*.016*X],.019,A(.49,.43,.37),IRON)
    cord(s,[c-Y*.027,c+Y*.027],.038,BUCKLE,IRON)
    return [(a,d),(b,axis)]


def make(job):
    s=Piece(483+job)
    center,width,dye,skin=body(s,job)
    grips=[carry,bake,sweep,smith][job](s)
    for q,(hand,axis) in zip(BOTH,grips):
        arm(s,job,q,center+q*X*width*.196,hand,axis,dye,skin)
    scale=[.928,.976,.917,1.016][job]
    for k,(p,n,uv,c,f,layer) in enumerate(s.parts):
        s.parts[k]=(p*scale,n,uv,c,f,layer)
        assert np.isfinite(p).all() and np.isfinite(n).all() and np.isfinite(uv).all()
    return s


if __name__=='__main__':
    dest=Path(sys.argv[1])
    dest.mkdir(exist_ok=True,parents=True)
    for i,name in enumerate(['folk_basket','folk_baker','folk_sweeper','folk_smith']):
        print(name)
        mesh=make(i)
        p=np.concatenate([part[0] for part in mesh.parts])
        print(' bounds',p.min(0),p.max(0))
        assert abs(p[:,1].min())<.002 and 1.52<p[:,1].max()<1.9
        mesh.save(str(dest),name)
