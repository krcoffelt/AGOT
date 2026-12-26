"""E01 merchant house, home0a replacement. python -B merchant_house.py OUT_DIR.
The original front bay is x=0..1.55, facade at z=4.41. No frame overlay.
"""
from pathlib import Path
import sys
import numpy as np
from pieces import Piece, A, WOOD, STONE, IRON, PLASTER, unit, fbm3, heading, turn, step

X,Y,Z=np.eye(3)
OAK=A(.545,.422,.316)
LIME=A(.925,.829,.687)
RUST=A(.418,.352,.302)
TILE=A(1.18,.482,.235)
DARK=A(.043,.041,.038)
BOTH=(-1,1)


def oak(s,a,b,w=.145,d=.15,up=Z,tone=1.,fine=8):
    a,b=A(*a),A(*b)
    mid=(a+b)*.5
    bow=unit(np.cross(up,b-a))*.005*np.linalg.norm(a-b)*s.r.uniform(-1,1)
    s.bar([a,mid+bow,b],w,d,WOOD,up=up,rough=min(.011,w*.072),seg=.3,
          sides=fine,tone=OAK*tone*s.r.uniform(.84,1.11),square=6)


def tack(s,x,y,z,r=.017,tone=RUST*1.5):
    s.bar([(x,y,z-.012),(x,y,z+.011)],r*2,r*2,IRON,sides=7,
          taper=(1,.72),rough=.0006,square=2,tone=tone)


def lime(s,x0,x1,y0,y1,z=0,shade=1):
    # The reclaimed daub is darker by the framing, streaked beneath the jetty.
    a,b=np.meshgrid(np.linspace(0,1,max(4,round((x1-x0)/.118))),
                    np.linspace(0,1,max(4,round((y1-y0)/.118))))
    i=(np.arange(len(b)-1)[:,None]*a.shape[1]+np.arange(a.shape[1]-1)).ravel()
    m=a.shape[1]
    f=np.r_[np.c_[i,i+1,i+m],np.c_[i+1,i+m+1,i+m]]
    p=np.stack([x0+a*(x1-x0),y0+b*(y1-y0),z+a*0],2).reshape(-1,3)
    w=s.r.random(3)*21
    noise=fbm3(p*A(3.7,1.6,1)+w)
    grain=fbm3(p*11+w,3)
    p[:,2]+=.044*noise+.012*grain
    edge=np.minimum.reduce([a,1-a,b,1-b]).ravel()
    damp=step(.177,.008,edge+grain*.04)
    tint=(1+.208*noise+.119*grain-.201*damp)*shade
    s.add(p,p[:,:2]+w[:2],f,PLASTER,LIME*tint[:,None])


def hardware(s,x,y,z,sign,length):
    # Spear-ended strap, rosehead nails and the pintle.
    s.bar([(x,y,z),(x+sign*length,y,z)],.057,.022,IRON,up=Z,
          rough=.002,sides=7,taper=(1,.58),tone=RUST)
    for t in (.14,.54,.928):
        tack(s,x+sign*length*t,y,z+.011,.014)
    s.bar([(x,y-.064,z),(x,y+.057,z)],.047,.051,IRON,up=Z,square=2,tone=RUST*.84,rough=.001)


def opening(s,x,base,w,h,z,mode):
    door=mode=='door'
    a,b=x-w/2,x+w/2
    # A real reveal with inner casing and a deep sill.
    s.block((x,base+h/2,z-.115),(w/2+.018,h/2+.018,.034),wear=.002,fine=4,slot=WOOD,tone=DARK)
    for sign in BOTH:
        u=x+sign*(w/2+.038)
        oak(s,(u,base-.024,z),(u,base+h+.04,z),.112,.223,tone=1.08)
        oak(s,(u-sign*.037,base,z+.092),(u-sign*.037,base+h,z+.092),.034,.05,tone=1.34)
    oak(s,(a-.136,base+h+.038,z),(b+.136,base+h+.038,z),.136,.225)
    if not door:
        oak(s,(a-.137,base-.037,z+.039),(b+.137,base-.037,z+.039),.117,.319,tone=1.27)
    if mode=='pane':
        for u in (x-w/6,x+w/6):
            oak(s,(u,base,z),(u,base+h,z),.042,.071,tone=1.38,fine=6)
        for v in (base+.34*h,base+.67*h):
            oak(s,(a,v,z-.015),(b,v,z-.015),.034,.057,tone=1.48,fine=6)
        return
    count=8 if door else 6
    for i in range(count):
        u=a+(i+.5)*w/count
        oak(s,(u,base,z-.023),(u,base+h,z-.023),w/count-.006,.063,
            tone=s.r.uniform(1.13,1.58) if not door else s.r.uniform(.75,1.21))
    for v in (base+h*.167,base+h*.817):
        hardware(s,a+.033,v,z+.027,1,w*(.65 if door else .382))
        if not door: hardware(s,b-.033,v,z+.027,-1,w*.382)
    u=x+w*.316 if door else x
    y=base+(.944 if door else .45*h)
    s.block((u,y,z+.037),(.059,.106,.014),wear=.004,slot=IRON,tone=RUST)
    tack(s,u,y+.074,z+.057,.022)
    theta=np.linspace(0,2*np.pi,18)
    r=.061 if door else .037
    s.bar(np.c_[u+r*np.sin(theta),y+.051-r+r*np.cos(theta),z+.075+theta*0],
          .015,.015,IRON,sides=6,up=Z,tone=RUST*1.88,square=2,seg=.022,rough=.001)
    if not door:
        oak(s,(u-.153,y-.035,z+.024),(u+.176,y-.025,z+.024),.036,.026,tone=1.3)


def plinth(s,half):
    # A deeply buried skirt for the uphill plots with finer courses at street level.
    s.block((0,-1.315,-.131),(half,1.687,.101),wear=.017,fine=5,tone=A(.53,.495,.45))
    for j in range(8):
        y=-1.013+j*.188
        n=round(half*2/.537)
        w=s.r.uniform(.37,.68,n)
        w=w*((2*half-.49)/w.sum())
        x=-half+.245
        for d in w:
            s.block((x+d/2,y+.094,-.072),(d/2-.004,.094,.147),
                    wear=.019,fine=4,tone=A(.95,.907,.809)*s.r.uniform(.73,1.1))
            x+=d


def elevation(s,k):
    # Each elevation faces local +Z. Wider first-floor panels project over the posts.
    side=k%2
    w=4.41 if side else 3.1
    plinth(s,w)
    for upper in (False,True):
        z=(.11 if side else (.38 if k==0 else 0)) if upper else 0
        start=-w-(.38 if k==1 else .11 if not side else 0)*upper
        end=w+(.38 if k==3 else .11 if not side else 0)*upper
        n=6 if side else 4
        edges=np.linspace(start,end,n+1)
        low,high=(3.07,5.57) if upper else (.5,2.95)
        for h in (low,high):
            oak(s,(start-.038,h,z),(end+.038,h,z),.206,.207,tone=.97)
        for x in edges:
            oak(s,(x,low,z),(x,high,z),.157,.168)
            for h in (low,high): tack(s,x,h,z+.106,.021,OAK)
        for i,(a,b) in enumerate(zip(edges,edges[1:])):
            x=(a+b)*.5
            if k==0 and i==2 and not upper:
                lime(s,a,b,2.57,high)
                opening(s,.775,.5,1.34,2.05,0,'door')
                continue
            pane=i in ((1,4) if side else ((1,2) if upper else (1,)))
            if pane:
                sill=low+(.644 if upper else .844)
                width=.91 if upper else .865
                height=1.22 if upper else 1.12
                lime(s,a,b,low,sill,z,.9)
                lime(s,a,b,sill+height,high,z)
                lime(s,a,x-width*.5,sill,sill+height,z)
                lime(s,x+width*.5,b,sill,sill+height,z)
                opening(s,x,sill,width,height,z,'closed' if upper or k==2 else 'pane')
            else:
                lime(s,a,b,low,high,z,s.r.uniform(.85,1.06))
            if upper and (i==0 or i==n-1):
                left,right=(a,b) if i==0 else (b,a)
                oak(s,(left,high-.099,z+.016),(right,low+.081,z+.016),.15,.127)
            if not upper:
                oak(s,(a,1.278,.016),(b,1.278,.016),.116,.13)
                if not pane:
                    oak(s,(x,.531,.013),(x,1.297,.013),.095,.098,tone=.93)
    if k!=2:
        depth=.38 if not side else .11
        for x in np.linspace(-w+.093,w-.093,7 if side else 5):
            oak(s,(x,2.946,-.18),(x,2.946,depth+.181),.162,.198,Y,1.21)
            oak(s,(x,2.432,.03),(x,2.878,depth+.074),.143,.124,X)
    if k==0:
        for j in range(3):
            front=.522-.159*j
            s.block((.775,.163*j+.078,front/2-.048),(.8-j*.034,.088,front/2+.048),
                    wear=.018,fine=7,tone=A(.94,.88,.8)*s.r.uniform(.82,1.12))

def pans(s,origin,along,up,width,length,rows,cols):
    # Each pan has a bent lip, shallow channel and a lifted overlapping side.
    # The bedding keeps the loft closed even below a broken corner.
    normal=unit(np.cross(along,up))
    i,j=np.indices((rows,cols))
    i,j=i.ravel(),j.ravel()
    n=len(i)
    step_x=width/cols
    step_y=length/rows
    seed=s.r.uniform(-1,1,(n,1))
    u,v=np.meshgrid([0,.116,.393,.724,.928,1.014],[0,.044,.28,1.12])
    u,v=u.ravel(),v.ravel()
    off=s.r.uniform(-.01,.01,(n,1))
    x=(j[:,None]+u)*step_x+off*v
    y=(i[:,None]+v)*step_y+.021*seed*(1-v)
    z=.027+.044*(1-v)+.049*np.exp(-((u-.11)/.149)**2)+.012*seed
    z-=.038*(v==0)
    z-=.043*np.sin(x/width*np.pi)*np.sin(y/length*np.pi)
    p=origin+x[...,None]*along+y[...,None]*up+z[...,None]*normal
    c=TILE*s.r.uniform(.757,1.19,(n,1))*np.stack([np.ones(n),s.r.uniform(.85,1.16,n),s.r.uniform(.8,1.16,n)],1)
    c=c[:,None,:]*(1-.31*(v==0)[None,:,None])
    q=(np.arange(3)[:,None]*6+np.arange(5)).ravel()
    f=np.r_[np.c_[q,q+1,q+6],np.c_[q+1,q+7,q+6]]
    faces=(f[None]+24*np.arange(n)[:,None,None]).reshape(-1,3)
    s.add(p.reshape(-1,3),np.stack([x,y],2).reshape(-1,2),faces,STONE,c.reshape(-1,3))
    p=np.array([origin,origin+along*width,origin+along*width+up*length,origin+up*length])
    p-=.043*normal
    for flip in (1,-1):
        s.add(p,np.c_[p@along,p@up],np.array([[0,1,2],[0,2,3]])[:,::flip],WOOD,OAK*.52)


def gable(s,front):
    # The short projecting loft has inward-set shutters under a tiled eyebrow.
    n=35
    u,v=np.meshgrid(np.linspace(-1,1,2*n+1),np.linspace(0,.999,n+1))
    p=np.stack([3.25*u*(1-v),5.53+3.235*v,0*u],2).reshape(-1,3)
    w=fbm3(p*A(2.8,1.4,1)+9,3)
    p[:,2]=.025*w
    m=u.shape[1]
    q=(np.arange(n)[:,None]*m+np.arange(m-1)).ravel()
    s.add(p,p[:,:2],np.r_[np.c_[q,q+1,q+m],np.c_[q+1,q+m+1,q+m]],PLASTER,
          LIME*(.934+.294*w-.14*abs(u.ravel())**7)[:,None])
    for q in BOTH:
        oak(s,(q*3.291,5.687,.106),(0,8.749,.106),.208,.204)
        for u in (.76,1.578,2.301):
            oak(s,(q*u,5.54,.018),(q*u,8.72-.921*u,.018),.118,.13)
        for u in (.276,1.166,2.387,3.072):
            y=8.645-.921*u
            oak(s,(q*u,y,.019),(q*u,y,.299),.127,.136,Y,1.14)
    oak(s,(-1.252,7.466,.032),(1.252,7.466,.032),.137,.154)
    oak(s,(0,7.434,.021),(0,8.736,.021),.16,.137)
    if not front:
        oak(s,(0,5.56,.021),(0,7.46,.021),.16,.137)
        return
    for q in BOTH:
        oak(s,(q*.494,5.52,.039),(q*.494,5.858,.391),.119,.119,X)
        for x in (.606,.632):
            oak(s,(q*x,5.83,.015),(q*x,5.83,.386),.114,.125,Y)
        for i in range(3):
            oak(s,(q*.64,5.873,.068+.137*i),(q*.64,7.135,.068+.137*i),.142,.074,X)
    opening(s,0,5.89,1.107,1.171,.371,'closed')
    oak(s,(-.803,7.155,.574),(.803,7.155,.574),.089,.13)
    pans(s,A(-.846,7.143,.615),X,unit(A(0,.361,-1)),1.692,.677,3,8)


def build():
    s=Piece(3301)
    for k,z in enumerate((4.41,3.1,4.41,3.1)):
        rot=heading(k*np.pi/2)
        side=Piece(781+k)
        elevation(side,k)
        s.join(side,rot,rot[:,2]*z)
    # Alternating quoins close the corners of the plinth.
    for q in BOTH:
        for r in BOTH:
            s.block((q*2.978,-1.312,r*4.287),(.16,1.688,.165),wear=.017,fine=4,tone=.64)
            for j in range(7):
                a,b=(.235,.172) if j%2 else (.172,.235)
                s.block((q*(3.21-a),-.898+.212*j,r*(4.52-b)),(a,.106,b),
                        wear=.024,fine=5,tone=A(1.1,1.026,.91)*s.r.uniform(.85,1.08))
        g=Piece(422+q)
        gable(g,q>0)
        s.join(g,heading(0 if q>0 else np.pi),(0,0,4.79 if q>0 else -4.41))
    # Boarded soffit underneath the projecting first storey.
    s.block((0,3.01,.19),(3.22,.068,4.633),wear=.008,fine=5,slot=WOOD,tone=OAK*.69)
    for sign in BOTH:
        base=A(3.41*sign,5.624,.19+sign*4.989)
        slope=A(-sign*3.41,3.14,0)
        pans(s,base,-sign*Z,unit(slope),9.978,np.linalg.norm(slope),17,38)
        oak(s,base-Y*.04,base-sign*Z*9.978-Y*.04,.163,.126,Y)
        oak(s,(sign*3.168,5.706,-4.41),(sign*3.168,5.706,4.79),.15,.24,Y,.76)
        for z in np.linspace(-4.41,4.79,13):
            oak(s,(sign*3.049,5.844,z),(sign*3.401,5.507,z),.108,.128,Z,1.2)
    for z in np.linspace(-4.821,4.895,27):
        s.lathe([(.146,0),(.168,.366)],STONE,TILE*s.r.uniform(.79,1.05),14,
                (0,8.796,z),turn(X,np.pi/2))
    return s


if __name__=='__main__':
    dest=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[2]/'unreal/Strand/Saved/Scenery/HomeDelivery'
    dest.mkdir(exist_ok=True,parents=True)
    house=build()
    p=np.concatenate([part[0] for part in house.parts])
    print('bounds',p.min(0),p.max(0))
    print('step projection',p[(p[:,1]<.502)&(p[:,1]>-.03),2].max()-4.41)
    assert p[(p[:,1]<.502)&(p[:,1]>-.03),2].max()<=4.96
    assert np.isfinite(p).all() and p[:,1].max()<9.02
    house.save(str(dest),'home0a')
