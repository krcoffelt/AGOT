"""E21 potter's shop. python -B market_loggia.py OUTPUT_DIR. Y up, +Z street.
Same doorway centre as home2b. No separate framing or frontage overlay.
"""
from pathlib import Path
import sys
import numpy as np
from pieces import Piece, A, WOOD, STONE, PLASTER, CLOTH, IRON, heading, turn, unit, fbm3
from merchant_house import X,Y,Z,oak,tack,opening,hardware,lime

BOTH=(-1,1)
CHALK=A(1.09,.935,.747)
TERRA=A(.892,.583,.378)
OCHRE=A(.742,.398,.081)
WARM=A(1.24,.956,.584)
OXIDE=A(.36,.054,.029)
BLUE=A(.067,.154,.215)
SAGE=A(.084,.249,.197)
FAWN=A(.55,.326,.193)
STONE_TONE=A(.951,.838,.698)
DOOR=-.812
SHOP=1.197


def block(s,c,d,t=STONE_TONE,slot=STONE,rough=.015,fine=4):
    s.block(c,A(*d)*.5,wear=rough,fine=fine,tone=t,slot=slot)


def panel(s,p,c,back=False,slot=CLOTH):
    n,m=p.shape[:2]
    i=(np.arange(n-1)[:,None]*m+np.arange(m-1)).ravel()
    f=np.r_[np.c_[i,i+1,i+m],np.c_[i+1,i+m+1,i+m]]
    if back: f=f[:,::-1]
    uv=np.stack([np.cumsum(np.linalg.norm(np.diff(p,axis=1,prepend=p[:,:1]),axis=2),1),
                 np.cumsum(np.linalg.norm(np.diff(p,axis=0,prepend=p[:1]),axis=2),0)],2)
    s.add(p.reshape(-1,3),uv.reshape(-1,2),f,slot,np.broadcast_to(c,p.shape).reshape(-1,3))


def rod(s,path,width,tone,slot=CLOTH,up=Y):
    s.bar(path,width,width,slot,tone=tone,up=up,sides=7,square=2,
          rough=width*.017,seg=max(.019,width*1.5))


def wall(s,l,r,b,t,z=0,tint=1):
    if r-l<.01 or t-b<.01:return
    lime(s,l,r,b,t,z,tint)
    p,n,u,c,f,k=s.parts[-1]
    erosion=fbm3(p*A(3.82,1.2,1)+22,3)
    water=np.exp(-np.maximum(0,p[:,1]-.24)*1.2)
    c=c*CHALK*(1-.24*water+.162*erosion)[:,None]
    s.parts[-1]=p,n,u,c,f,k


def arch(s,x,sill,r,spring,rise,top):
    # Each voussoir has its own front, underside and sides, over a deep soffit.
    count=15 if r>.82 else 11
    a=np.linspace(0,np.pi,count+1)
    for j in range(count):
        u=a[j]+.0012
        v=a[j+1]-.0012
        d=.201 if j==count//2 else s.r.uniform(.14,.177)
        depth=s.r.uniform(.065,.098)+(.038 if j==count//2 else 0)
        def point(t,k,z):
            return A(x+(r+k)*np.cos(t),spring+(rise+k)*np.sin(t),z)
        rim=[point(u,0,depth),point(u,d,depth),point(v,d,depth),point(v,0,depth)]
        p=np.array(rim+[p*A(1,1,0)-Z*.306 for p in rim])
        for face in ((0,1,2,3),(4,0,3,7),(1,5,6,2),(4,5,1,0),(3,2,6,7)):
            q=p[list(face)]
            uv=np.stack([(q-q[0])@unit(q[1]-q[0]),(q-q[0])@unit(q[3]-q[0])],1)
            s.add(q,uv+s.r.uniform(0,2,2),np.array([[0,1,2],[0,2,3]]),STONE,
                  STONE_TONE*s.r.uniform(.8,1.18))
    # Infill from the curved opening to the next course.
    t=np.linspace(0,1,10)[:,None]
    y=spring+rise*np.sin(a)
    p=np.stack([x+r*np.cos(a)+0*t,y+t*(top-y),0*t+0*a],2)
    weather=fbm3(p.reshape(-1,3)*A(3.1,1.82,1)+11,3).reshape(p.shape[:2])
    p[:,:,2]=.028*weather
    panel(s,p,CHALK*A(.925,.829,.687)*(1+.216*weather[:,:,None]),True,PLASTER)
    for q in BOTH:
        n=round((spring-sill)/.296)
        for k in range(n):
            h=(spring-sill)/n
            block(s,(x+q*(r+.077),sill+(k+.5)*h,-.099),(.17,h-.003,.38),
                  STONE_TONE*s.r.uniform(.82,1.09))
        block(s,(x+q*(r+.081),spring-.029,-.089),(.24,.11,.448),STONE_TONE*1.13)


def vessels(s,x,y,z,h,color,style=0):
    p=A(x,y,z)
    if style==1:
        shape=[(.001,0),(.168,0),(.217,.056),(.259,.36),(.266,.62),
               (.152,.795),(.122,.95),(.171,.976),(.168,1.),(.109,1.),(.085,.82),(.001,.76)]
    else:
        shape=[(.001,0),(.19,0),(.214,.078),(.37,.442),(.337,.677),(.201,.795),
               (.151,.86),(.161,.922),(.212,.967),(.207,1.),(.16,1.),(.11,.929),(.09,.821),(.001,.75)]
    s.lathe(np.array(shape)*h,CLOTH,color,19,p,dent=.013)
    for q in BOTH:
        path=[p+h*A(q*a,b,0) for a,b in ((.127,.906),(.318,.982),(.467,.857),(.403,.692),(.226,.619))]
        rod(s,path,.064*h,color*.83,up=Z)
    for v in (.956,.983):
        radius=(.155 if style else .207)*h
        s.lathe([(radius,v*h),((.17 if style else .213)*h,(v+.015)*h)],
                CLOTH,WARM*.65,18,p)


def hanging(s,x,y,z,w,h,tone):
    u=np.linspace(-.5,.5,30)[None,:]
    v=np.linspace(0,1,37)[:,None]
    fold=np.cos(21*u+v)*.012+np.sin(34*u-v*2.7)*.007
    p=np.stack([x+w*u+.024*v*v,y-h*v+.011*np.cos(16*u)*v,
                z+.53*fold+.022*np.sin(v*3)-.051*np.maximum(0,1-v*12)],2)
    c=tone*(.91+fold*5)[...,None]
    c=np.where(((abs(u)>.45)|(abs(v-.88)<.045)|(abs(v-.972)<.009))[...,None],WARM*.81,c)
    panel(s,p,c,True)
    panel(s,p-Z*.006,c*.72)
    for a in range(0,p.shape[1],2):
        m=p[-1,a]
        rod(s,[m,m-Y*s.r.uniform(.033,.069)],.009,WARM*.74,up=Z)


def storefront(s):
    # Counter is carved back into the front wall. No doors or shelves in the lane.
    wall(s,-2.72,DOOR-.619,.42,3.39)
    wall(s,DOOR+.619,SHOP-1.041,.42,3.39)
    wall(s,SHOP+1.041,2.72,.42,3.39)
    wall(s,SHOP-1.041,SHOP+1.041,.42,.928)
    arch(s,DOOR,.11,.619,1.997,.54,3.39)
    arch(s,SHOP,.926,1.041,2.201,.682,3.39)
    # Fitted radial-head oak door with a central latch and a stone threshold.
    for i in range(8):
        x=(i-3.5)*.1545
        top=2.006+.54*np.sqrt(max(0,1-(x/.625)**2))
        oak(s,(DOOR+x,.12,-.222),(DOOR+x,top,-.222),.152,.077,tone=1.15)
    block(s,(DOOR,1.29,-.307),(1.26,2.52,.05),A(.059,.037,.027),WOOD)
    for y in (.46,1.68):hardware(s,DOOR-.577,y,-.165,1,.77)
    block(s,(DOOR,.078,-.09),(1.395,.175,.44))
    for y in (.986,1.179): tack(s,DOOR+.39,y,-.129,.022)
    a=np.linspace(0,np.pi*2,24)
    rod(s,np.stack([DOOR+.393+.063*np.sin(a),1.102+.073*np.cos(a),a*0-.122],1),
        .016,A(.72,.555,.304),IRON,up=Z)
    block(s,(DOOR+.392,1.09,-.161),(.09,.228,.041),A(.4,.34,.3),IRON)
    # Shop interior, graduated from the sunlit edge into the shadow of the back wall.
    block(s,(SHOP,1.915,-1.13),(2.16,2.17,.104),A(.115,.083,.051),WOOD)
    for q in BOTH:
        block(s,(SHOP+q*1.095,1.89,-.638),(.113,2.01,.927),A(.4,.315,.237),PLASTER)
    block(s,(SHOP,2.901,-.664),(2.27,.105,.912),A(.237,.163,.084),WOOD)
    block(s,(SHOP,.898,-.51),(2.126,.104,1.178),A(.736,.505,.319),WOOD)
    for y in (.824,.931):
        block(s,(SHOP,y,-.028),(2.374,.104,.27),STONE_TONE*(y+.15))
    for q in BOTH:
        oak(s,(SHOP+q*.963,.961,-.91),(SHOP+q*.963,2.64,-.91),.092,.154)
    colors=[OXIDE,BLUE,FAWN,WARM*.7,SAGE]
    for j,y in enumerate((1.053,1.499,1.961)):
        block(s,(SHOP,y,-.833),(1.954,.063,.417),A(.58,.397,.221),WOOD,.005)
        for k in range(6):
            vessels(s,SHOP+(k-2.5)*.302,y+.03,-.834,s.r.uniform(.252,.348),
                    colors[(3*k+j)%5]*.69,(k+j)%2)
    for i in range(3):
        hanging(s,SHOP-.757+i*.367,.984,.139,.355,.602-.094*i,[BLUE,OXIDE,SAGE][i])
    for i in range(4):
        vessels(s,SHOP-.298+i*.359,.953,-.137,s.r.uniform(.279,.43),colors[(i*2+1)%5],i%2)
    oak(s,(-2.41,2.102,.066),(-1.737,2.102,.066),.063,.081)
    hanging(s,-2.076,2.14,.129,.494,1.254,OXIDE)

def shade(s):
    # Suspended from the string course. Folded scalloped valance, bound seams.
    a=np.linspace(-1,1,121)[None,:]
    t=np.linspace(0,1,17)[:,None]
    wave=np.sin(10*np.pi*a+t*.9)
    p=np.stack([SHOP+1.516*a+0*t,3.427-.674*t-.089*np.sin(np.pi*t)+.029*wave,
                -.05+1.254*t+.006*np.cos(8*np.pi*a)],2)
    c=OCHRE*(.981+.093*wave)[...,None]
    c=np.where((abs(np.sin(np.pi*5*a))<.075)[...,None],WARM*.8,c)
    panel(s,p,c,True)
    panel(s,p-Y*.009,c*.667)
    t=np.linspace(0,1,6)[:,None]
    val=p[-1]+np.stack([0*t+a*0,-t*(.124+.057*np.sin(5*a*np.pi)**2),
                        .025*np.sin(a*10*np.pi+t)],2)
    color=np.broadcast_to(c[-1],val.shape).copy()
    color[-2:]=WARM*.81
    panel(s,val,color,True)
    panel(s,val-.008*Z,color*.7)
    for q in BOTH:
        x=SHOP+q*1.444
        oak(s,(x,2.545,.072),(x,2.748,1.196),.069,.07,X)
        oak(s,(x,3.362,.065),(x,2.74,1.182),.071,.061,X)
        rod(s,[(x,3.614,.056),(x,2.754,1.199)],.021,FAWN,up=X)
        tack(s,x,3.611,.082,.047)
    oak(s,(SHOP-1.549,2.74,1.174),(SHOP+1.549,2.74,1.174),.063,.063)
    oak(s,(SHOP-1.532,3.43,.017),(SHOP+1.532,3.43,.017),.098,.105)


def inset(s,w,b,t,positions,sill,width,height):
    wall(s,-w,w,b,sill)
    wall(s,-w,w,sill+height,t)
    x=-w
    for window in positions:
        wall(s,x,window-width/2,sill,sill+height)
        x=window+width/2
    wall(s,x,w,sill,sill+height)


def face(s,index):
    side=index%2
    w=4.22 if side else 2.72
    if index==0:
        storefront(s)
    else:
        inset(s,w,.351,3.423,(-w*.52,w*.52),1.284,.763,1.089)
        for x in (-w*.52,w*.52):
            opening(s,x,1.284,.763,1.089,-.036,'closed' if x<0 else 'pane')
    inset(s,w,3.368,6.099,(-2.741,0,2.741) if side else (-1.299,1.299),4.119,.842,1.247)
    for x in ([-2.741,0,2.741] if side else [-1.299,1.299]):
        opening(s,x,4.119,.842,1.247,-.031,'pane' if x<0 or index==2 else 'closed')
        for y,length,depth in [(4.022,1.193,.236),(3.928,1.038,.161),(5.501,1.13,.173)]:
            block(s,(x,y,.041),(length,.098,depth),STONE_TONE*1.17)
        for q in BOTH:
            block(s,(x+q*.562,4.763,.003),(.099,1.368,.159))
        if x<0:
            for q in BOTH:
                for k in range(3):
                    xx=x+q*(.573+.121*k)
                    oak(s,(xx,4.138,.093),(xx,5.361,.093),.118,.043,
                        tone=1.48)
                for y in (4.295,5.205):
                    hardware(s,x+q*.536,y,.126,q,.329)
    for y in (3.279,5.971):
        n=int(2*w/.87)
        for i in range(n):
            block(s,(-w+(i+.5)*2*w/n,y,.04),(2*w/n-.003,.156,.192),STONE_TONE*1.048)
    for x in np.linspace(-w+.133,w-.133,12 if side else 8):
        oak(s,(x,5.882,-.083),(x,6.041,.344),.103,.115,X)
    for l,r in ([(-w,DOOR-.649),(DOOR+.649,w)] if index==0 else [(-w,w)]):
        for j in range(3):
            n=max(2,int((r-l)/.492))
            widths=s.r.uniform(.39,.68,n)
            a=l
            for b in widths*(r-l)/sum(widths):
                block(s,(a+.5*b,.203*j-.039,.009),(b-.006,.201,.211),
                      STONE_TONE*s.r.uniform(.72,1.05))
                a+=b
    if index==0: shade(s)


def roof(s):
    # Hipped courses. Each line ends on the diagonal hip with no unsupported ends.
    for k in range(4):
        rot=heading(k*np.pi/2)
        h,w=(3.086,4.584) if k%2 else (4.584,3.086)
        top=w-3.081
        corners=np.array([[-w,6.059,h],[w,6.059,h],[top,7.183,h-3.081],[-top,7.183,h-3.081]])
        for flip in (1,-1):
            s.add(corners@rot.T,corners[:,[0,2]],np.array([[0,1,2],[0,2,3]])[:,::flip],WOOD,A(.43,.33,.237))
        u,t=np.meshgrid([0,.185,.47,.805,1],[0,.048,1])
        u,t=u.ravel(),t.ravel()
        q=(np.arange(2)[:,None]*5+np.arange(4)).ravel()
        f=np.r_[np.c_[q,q+1,q+5],np.c_[q+1,q+6,q+5]]
        for j in range(12):
            span=w-j*3.081/12
            n=max(3,round(2*span/.191))
            a=(j+np.minimum(t*1.074,12-j))/12
            b=(w-a*3.081)
            xs=(2*(np.arange(n)[:,None]+u)/n-1)*b
            xs+=.015*np.sin(np.pi*(xs+w)/(2*w))*np.sin(j*5.47)
            bump=.047*np.sin(u*np.pi)+.042*(1-t)-.032*(t==0)+.008*s.r.normal(size=(n,1))
            ys=6.088+1.124*a+bump
            zs=h-3.081*a+.23*bump
            points=np.stack([xs,ys,zs],2).reshape(-1,3)
            faces=(f+15*np.arange(n)[:,None,None]).reshape(-1,3)
            color=TERRA*s.r.uniform(.758,1.094,(n,1))*np.stack([s.r.uniform(.8,1.08,n),np.ones(n),s.r.uniform(.9,1.24,n)],1)
            s.add(points@rot.T,points[:,[0,2]],faces,STONE,np.repeat(color,15,axis=0))
        # Lapped ridge caps.
        for a,b in [(corners[1],corners[2])]+([(corners[2],corners[3])] if k==1 else []):
            d=b-a
            count=round(np.linalg.norm(d)/.37)
            for i in range(count):
                p=rot@(a+Y*.067+d*i/count)
                s.bar([p,p+rot@d*1.079/count],.192,.169,STONE,sides=10,square=2,
                      tone=TERRA*s.r.uniform(.88,1.19),rough=.006)


def build():
    s=Piece(2109)
    block(s,(0,-.806,0),(5.63,1.573,8.551),STONE_TONE*.72,rough=.006)
    for x in BOTH:
        for z in BOTH:
            for j in range(20):
                w,d=(.339,.269) if j%2 else (.273,.359)
                block(s,(x*(2.863-w/2),.151+.298*j,z*(4.363-d/2)),
                      (w,.296,d),STONE_TONE*s.r.uniform(.91,1.158))
    for k in range(4):
        unitface=Piece(554+k)
        face(unitface,k)
        rot=heading(k*np.pi/2)
        s.join(unitface,rot,rot[:,2]*(2.72 if k%2 else 4.22))
    roof(s)
    return s


if __name__=='__main__':
    folder=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[2]/'unreal/Strand/Saved/Scenery/LoggiaDelivery'
    folder.mkdir(parents=True,exist_ok=True)
    s=build()
    p=np.concatenate([g[0] for g in s.parts])
    print('bounds',p.min(0),p.max(0),'clearance',p[p[:,2]>4.4,1].min())
    assert np.isfinite(p).all() and p[:,1].min()>=-1.61
    assert abs(p[:,0]).max()<=3.17 and p[:,2].max()<=5.5 and p[:,2].min()>=-4.67
    assert p[p[:,2]>4.4,1].min()>=2.46
    assert abs(p[p[:,1]<5.80,0]).max()<=2.90 and p[p[:,1]<5.8,2].min()>=-4.4
    s.save(str(folder),'market_loggia')
