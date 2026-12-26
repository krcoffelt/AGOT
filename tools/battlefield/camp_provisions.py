"""Small camp equipment, metres, Y up, ground at zero, face +Z.
Run with Blender's Python or Python 3 + NumPy. No editor dependency.
"""
import os, sys
import numpy as np
from pieces import A, Piece, WOOD, CLOTH, IRON, turn, step

CORD = A(.45,.215,.092)
LINEN = A(1.32,1.14,.87)
BRASS = A(1.15,.73,.29)

def patch(s,p,slot,color,flip=False,uvscale=1):
    # Rows follow the article, columns wrap the perimeter.
    n,m=p.shape[:2]
    i=(np.arange(n-1)[:,None]*m+np.arange(m-1)).ravel()
    f=np.r_[np.c_[i,i+1,i+m],np.c_[i+1,i+m+1,i+m]]
    uv=np.stack(np.meshgrid(np.linspace(0,1,m),np.linspace(0,1,n)),2)
    s.add(p.reshape(-1,3),uv.reshape(-1,2)*uvscale,f[:,::-1] if flip else f,
          slot,np.broadcast_to(color,p.shape).reshape(-1,3))


def bandage():
    s=Piece(1591)
    # Flattened rolled linen with a tied waist and exposed spiral selvedges.
    a,x=np.meshgrid(np.linspace(0,2*np.pi,61),np.linspace(-.126,.126,57))
    r=.053-.004*np.exp(-((x-.014)/.011)**2)+.0008*np.sin(4*a+x*60)
    p=np.stack([x,.052+r*.94*np.cos(a),r*np.sin(a)],2)
    patch(s,p,CLOTH,LINEN*(.79+.044*np.cos(8*a+22*x))[...,None],uvscale=.28)
    for end in (-1,1):
        a=np.linspace(0,14*np.pi,360)
        r=np.linspace(.009,.052,len(a))
        path=np.stack([end*(.126+.0006*np.sin(a*3)),.052+.94*r*np.cos(a),
                       r*np.sin(a)*(1-.44*np.exp(-r*80))],1)
        s.bar(path,.0069,.006,CLOTH,up=(1,0,0),sides=8,seg=.003,rough=.0003,tone=LINEN*.69)
        s.lathe([(.0002,-.001),(.052,-.001),(.052,.001),(.0002,.001)],CLOTH,
                LINEN*.28,56,(end*.123,.052,0),turn((0,0,1),np.pi/2))
    # One continuous loose sheet, rolled edges and frayed cut end.
    u,t=np.meshgrid(np.linspace(-1,1,57),np.linspace(0,1,60))
    x=.126*u+.014*t*t+.002*np.sin(14*t+u)
    z=t*(.301+.006*np.sin(u*5)+.005*u)
    y=.006+.003*np.cos(5*u+11*t)**2+.005*np.sin(13*t+3*u)**8
    y+=.018*t**12*(.5+.5*np.sin(u*8))+.003*u**8
    sheet=np.stack([x,y,z],2)
    patch(s,sheet,CLOTH,LINEN*(.79+.065*np.sin(21*t+6*u))[...,None],True,.32)
    patch(s,sheet-A(0,.003,0),CLOTH,LINEN*.54,False,.32)
    for edge in (sheet[:,0],sheet[:,-1],sheet[-1]):
        s.bar(edge,.004,.004,CLOTH,seg=.003,sides=6,rough=.0004,tone=LINEN*.6)
    for p in sheet[-1]:
        s.bar([p,p+A(s.r.uniform(-.003,.003),.001,s.r.uniform(.004,.009))],
              .0013,.001,CLOTH,sides=4,rough=.0002,tone=LINEN*.9)
    a=np.linspace(0,4*np.pi,120)
    s.bar(np.stack([.009+.0008*a,.052+.049*np.cos(a),.052*np.sin(a)],1),
          .003,.009,CLOTH,up=(1,0,0),seg=.004,tone=LINEN*.44,rough=.0003)
    for side in (-1,1):
        s.bar([(.014,.101,0),(.025,.112,.035*side),(.017,.101,.051*side),
               (.008,.102,.025*side),(.014,.103,0),(.003,.09,-.047*side),
               (-.008,.041,-.069*side)],.003,.007,CLOTH,up=(1,0,0),seg=.003,
               tone=LINEN*.56,rough=.0002)
    return s


def signal():
    s=Piece(1236)
    # Bent ox horn with section planes perpendicular to the arc.
    def ring(t,a,k=1):
        phi=(t-.45)*2.08
        radius=(.011+.049*t**1.38+.013*t**8)*k
        d=.302-radius*np.cos(a)
        return np.stack([-.02+d*np.sin(phi),.0328+.302-d*np.cos(phi),radius*np.sin(a)],-1)
    def shell(lo,hi,k,color,slot=IRON,inside=False,n=7):
        a,t=np.meshgrid(np.linspace(0,2*np.pi,53),np.linspace(lo,hi,n))
        p=ring(t,a,k)
        if color is None:
            v=step(.14,.35,t+.014*np.sin(9*a))
            color=A(.075,.041,.034)*(1-v[...,None])+v[...,None]*A(1.04,.774,.458)
            color*=((.93+.08*np.cos(13*a+t*5)+.047*np.sin(19*a+11*t))*(1-.36*step(.67,.93,t)))[...,None]
        patch(s,p,slot,color,inside,(.22,.61))
    shell(0,1,1,None,CLOTH,n=65)
    shell(.3,1,.88,A(.16,.083,.042),CLOTH,True,32)
    bronze=A(.86,.552,.24)
    leather=A(.355,.107,.055)
    for lo,hi,k,color,slot in [(0,.126,1.15,bronze,IRON),(.496,.518,1.08,bronze,IRON),
            (.64,.839,1.11,leather,CLOTH),(.928,1,1.057,bronze,IRON)]:
        shell(lo,hi,k,color,slot)
        for t in (lo,hi):
            a=np.linspace(0,2*np.pi,64)
            s.bar(ring(t,a,k),.005,.005,slot,sides=8,seg=.003,rough=.00016,
                  up=(1,0,0),square=2,tone=color*1.35)
    # Bell lip closes the wall. Rolled mouthpiece flares into a small cup.
    a,k=np.meshgrid(np.linspace(0,2*np.pi,53),[.88,1.055])
    patch(s,ring(1.,a,k),IRON,bronze*1.2,True)
    a,t=np.meshgrid(np.linspace(0,2*np.pi,53),np.linspace(0,.041,12))
    patch(s,ring(t,a,1.13+1.06*(1-t/.041)**3),IRON,bronze)
    patch(s,ring(t,a,.88+1.09*(1-t/.041)**3),IRON,bronze*.45,True)
    # Raised seams, studs and leather carry strap secured to the broad cuff.
    for t in (.663,.815):
        for a in np.arange(0,2*np.pi,.105):
            s.bar([ring(t,a,1.124),ring(t,a+.065,1.124)],.0018,.0018,CLOTH,
                  up=(1,0,0),sides=4,rough=.00008,tone=LINEN*.59)
    for side in (-1,1):
        a=side*np.pi/2
        foot=ring(.711,a,1.09)
        s.bar([foot,foot+A(-.013,.046,side*.005),(.032,.216,side*.068),
               (-.061,.24,side*.026),(-.106,.21,0)],.005,.028,CLOTH,
              up=(1,.08,.53),seg=.006,rough=.0004,tone=leather*.8)
        for h in (0,.018):
            s.lathe([(.006,0),(.006,.006),(.001,.009)],IRON,bronze,14,
                    foot+A(-h*.25,h,0),turn((1,0,0),side*np.pi/2))
    # A stitched hide pouch with rounded flap and fastening at the bell.
    s.block((.141,.06,.058),(.041,.037,.018),slot=CLOTH,wear=.001,
            R=turn((0,0,1),.36),tone=leather,fine=7)
    s.block((.138,.073,.076),(.042,.022,.005),slot=CLOTH,wear=.0006,
            R=turn((0,0,1),.36),tone=leather*1.21,fine=7)
    s.lathe([(.007,0),(.007,.005),(.002,.008)],IRON,bronze,16,
            (.138,.065,.079),turn((1,0,0),np.pi/2))
    return s


def handaxe():
    s=Piece(1403)
    def shaft(z):
        return .056*np.sin(5.2*z+.93)-.005
    a,z=np.meshgrid(np.linspace(0,2*np.pi,33),np.linspace(0,.762,95))
    r=.024+.009*np.exp(-z/.042)+.003*np.cos(9*z)
    p=np.stack([shaft(z)+r*np.cos(a),.034+r*.84*np.sin(a),z],2)
    patch(s,p,WOOD,A(.84,.66,.51)*(.91+.13*np.sin(18*a+3*z))[...,None],uvscale=(.17,.74))
    for end in (0,-1):
        patch(s,np.stack([p[end],p[end]*A(.001,.001,1)+A(shaft(z[end,0]),.034,0)]),
              WOOD,.69,end==0)
    a,v=np.meshgrid(np.linspace(0,18*np.pi,380),[0,.05,.12,.91,1])
    z=.089+.022*(a/(2*np.pi)+v*1.12)
    r=.028+.003*np.cos(9*z)+.0015*np.sin(np.pi*v)
    grip=np.stack([shaft(z)+r*np.cos(a),.034+r*.86*np.sin(a),z],2)
    patch(s,grip,CLOTH,A(.39,.061,.041)*(.71+.32*np.sin(np.pi*v)+.075*np.sin(a*.4))[...,None],uvscale=(1.4,.028))
    # Shallow diagonal scars on the upper haft and exposed wood below the wrap.
    for z0 in (.058,.343,.462,.478,.604):
        a=np.linspace(.47,2.4,21)
        z=z0+.013*(a-1.5)
        r=.024+.009*np.exp(-z/.042)+.003*np.cos(9*z)
        s.bar(np.stack([shaft(z)+r*np.cos(a),.034+r*.84*np.sin(a),z],1),
              .0018,.001,WOOD,up=(0,0,1),seg=.002,sides=5,
              tone=.22,rough=.0001,taper=(.6,1.2))
    # One continuous bearded blade with a hardened cutting edge and an upturned rear spike.
    x=shaft(.69)
    s.block((x,.034,.693),(.045,.034,.045),slot=IRON,tone=.535,wear=.001,fine=11)
    for blade in (True,False):
        u,t=np.meshgrid(np.linspace(-1,1,34),np.linspace(0,1,48))
        if blade:
            xx=x-.03-.131*t-.014*t**3*(1-u*u)
            bottom=.658-.108*t**3-.019*t
            top=.725+.018*t+.012*t**3
            thick=.002+.025*(1-t)**.73
        else:
            xx=x+.033+.086*t
            bottom=.658+.102*t-.014*t*t
            top=.731+.044*t-.026*t*t
            thick=.001+.024*(1-t)
        zz=bottom+(top-bottom)*(.5+.5*u)
        metal=A(.72,.701,.694)*(.87+.75*step(.84,.91,t)+.05*np.sin(18*u+3*t))[...,None]
        faces=[]
        for side in (-1,1):
            p=np.stack([xx,.034+side*thick*(1-.13*u**8),zz],2)
            patch(s,p,IRON,metal,(side>0)==blade,(.19,.15))
            faces.append(p)
        for edge in (0,-1):
            patch(s,np.stack([v[:,edge] for v in faces],0),IRON,.78,(edge!=0)==blade)
        patch(s,np.stack([v[-1] for v in faces],0),IRON,1.41,blade)
    return s

def bench():
    s=Piece(341)
    for x in [-1.05,1.05]:
        for z in [-.39,.39]:
            s.block((x,.30,z),(.066,.49,.07),slot=WOOD,tone=.65,wear=.006)
        s.block((x,.748,0),(.088,.049,.53),slot=WOOD,tone=.73,wear=.005)
    for z in [-.31,.31]:
        s.block((0,.65,z),(1.2,.078,.037),slot=WOOD,tone=.79,wear=.005)
    for i in range(-2,3):
        s.block((0,.83,i*.21),(1.3+s.r.uniform(-.013,.015),.03,.104),slot=WOOD,tone=s.r.uniform(.75,1.07),wear=.005)
        for x in [-1.05,1.05]:
            s.lathe([(.01,-.01),(.01,0),(.007,.002),(.0001,.002)],IRON,.56,9,(x,.86,i*.21))
    return s

if __name__=="__main__":
    out=sys.argv[1]
    os.makedirs(out,exist_ok=True)
    for name,make in [('supply_bench',bench),('linen_roll',bandage),('signal_horn',signal),('hand_axe',handaxe)]:
        p,n,u,c,f,_=make().save(out,name)
        assert all(np.isfinite(a).all() for a in (p,n,u,c)) and f.min()>=0 and f.max()<len(p)
        print(name,p.min(0),p.max(0))
