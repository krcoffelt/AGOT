"""E21 courtyard house. Run python -B tools/battlefield/hill_lodging.py.
NumPy only. Same local axes as home0b. The loggia is scenic, not a through road.
"""
from pathlib import Path
import struct
import zlib
import numpy as np
from pieces import A, STONE, WOOD, IRON, CLOTH, PLASTER, GRASS, heading, turn, noise3, step
from keep_details import Ward

OUT=Path(__file__).resolve().parents[2]/'unreal/Strand/Saved/Scenery/LodgeDelivery'
X,Y,Z=np.eye(3)
I=np.eye(3)
LIME=A(1.14,1.04,.89)
CUT=A(1.36,1.24,1.05)
RED=A(.55,.082,.055)
CLAY=A(.821,.69,.564)
DARK=A(.065,.054,.052)


def grid(m,n):
    i=(np.arange(m-1)[:,None]*n+np.arange(n-1)).ravel()
    return np.r_[np.c_[i,i+n,i+1],np.c_[i+1,i+n,i+n+1]]


def surface(s,p,slot,tone,back=False):
    m,n,_=p.shape
    f=grid(m,n)
    p=p.reshape(-1,3)
    uv=p[:,[0,1]]+p[:,2,None]*A(.13,.94)
    s.add(p,uv,f,slot,tone)
    if back:
        s.add(p,uv,f[:,::-1],slot,tone*.69)


def render(s,x0,x1,y0,y1,z,tone=LIME):
    x,y=np.meshgrid(np.linspace(x0,x1,max(3,round((x1-x0)/.173))),
                    np.linspace(y0,y1,max(3,round((y1-y0)/.173))),indexing='ij')
    p=np.stack([x,y,x*0+z],2)
    p[:,:,2]+=.026*noise3(p*1.47,3)+.009*noise3(p*4.28,7)
    surface(s,p,PLASTER,tone)


def beam(s,a,b,w,d,tone=.65,slot=WOOD):
    s.bar([a,b],w,d,slot,up=Y if abs(b[2]-a[2])>max(abs(b[0]-a[0]),abs(b[1]-a[1])) else Z,sides=8,seg=.35,rough=min(.006,w*.057),tone=tone)


def stonewall(s,left,right,y0,y1,z,depth=.35):
    count=max(1,round((y1-y0)/.292))
    h=(y1-y0)/count
    for i in range(count):
        x=left
        while x<right-.01:
            end=x+s.r.uniform(.396,.793)
            if end>right-.231:end=right
            s.stone(I,((x+end)/2,y0+h*(i+.5),z-depth/2+s.r.normal(0,.009)),
                    ((end-x)/2-.005,h/2-.004,depth/2),A(1.08,1.014,.905))
            x=end


def plant(s,x,y,z,seed):
    r=np.random.default_rng(seed)
    s.lathe([(.078,0),(.103,.025),(.148,.216),(.16,.23),(.16,.26),
             (.14,.262),(.135,.228),(.002,.222)],STONE,A(1.24,.557,.318),13,(x,y,z))
    for i in range(20):
        a=r.random()*6.283
        ray=A(np.cos(a),0,np.sin(a))
        side=np.cross(Y,ray)*r.uniform(.024,.042)
        base=A(x,y+.22,z)+ray*r.uniform(.014,.091)
        mid=base+Y*r.uniform(.092,.19)+ray*.047
        tip=mid+ray*r.uniform(.05,.112)+Y*r.uniform(-.136,.079)
        p=np.array([base,mid-side,mid+Y*.023,mid+side,tip])
        f=np.array([[0,1,2],[2,1,4],[0,2,3],[3,2,4]])
        s.add(p,p[:,[0,1]],np.r_[f,f[:,::-1]],GRASS,r.uniform(.64,1.28)*A(.326,.484,.135),
              N=np.tile(Y,(5,1)))
        if i%7==0:
            s.lathe([(.005,-.025),(.041,.006),(.033,.04),(.004,.047)],CLOTH,
                    A(1.29,.173,.126),6,mid+Y*.064)


def cloth(s,x,y,z):
    # Woven madder shade, draped from the lintel to a bowed rail.
    u,v=np.meshgrid(np.linspace(-1,1,29),np.linspace(0,1,13),indexing='ij')
    ripple=np.cos(27*u)
    p=np.stack([x+.588*u,y-.412*v-.06*np.sin(np.pi*v)-.035*(1-u*u)+.013*ripple,
                z+.188*v+.01*ripple],2)
    surface(s,p,CLOTH,RED,True)
    fringe=p[:,[-1,-1]].copy()
    fringe[:,1,1]-=.108+.014*np.sin(15*u[:,0])
    fringe[:,1,2]+=.009
    surface(s,fringe,CLOTH,RED*.89,True)
    beam(s,(x-.61,y-.436,z+.189),(x+.61,y-.436,z+.189),.031,.042,.54)
    for dx in (-.557,.557):
        beam(s,(x+dx,y-.706,z),(x+dx,y-.423,z+.19),.031,.031,.439,IRON)


def window(s,x,y,z,mode):
    for sign in [-1,1]:
        s.stone(I,(x,y+.613+sign*.695,z-.058),(.627,.098,.195),CUT)
        for j in range(3):
            s.stone(I,(x+sign*.51,y+.204+j*.41,z-.089),(.087,.204,.147),LIME)
    for i in (-.35,0,.35):
        beam(s,(x+i,y,z-.119),(x+i,y+1.25,z-.119),.048,.079,.416)
    beam(s,(x-.43,y+.705,z-.118),(x+.43,y+.705,z-.118),.046,.065,.46)
    for sign in [-1,1]:
        if mode==3 or mode==1 and sign<0:continue
        closed=mode==0 or (mode==2 and sign==1)
        xx=x+sign*(.211 if closed else .676)
        dye=A(.849,.31,.22) if mode!=4 else A(.455,.564,.42)
        for j in range(4):
            a=xx+(j-1.5)*.102
            beam(s,(a,y+.014,z+.09),(a,y+1.211,z+.09),.1,.061,dye*s.r.uniform(.8,1.21))
        for h in (.182,1.05):
            beam(s,(xx-.2,y+h,z+.13),(xx+.2,y+h,z+.13),.047,.018,.38,IRON)
    if mode==3:cloth(s,x,y+1.362,z+.028)


def facade(seed,half,base,top,centres,modes,up=True):
    s=Ward(seed)
    # Through reveals over a continuous dark backing, including open shutters.
    y=4.172 if up else 1.164
    render(s,-half,half,base,top,-.249,DARK)
    cursor=-half
    for x,mode in zip(centres,modes):
        for start,end,a,b in [(cursor,x-.435,base,top),(x-.435,x+.435,base,y),
                              (x-.435,x+.435,y+1.227,top)]:
            if up:render(s,start,end,a,b,0.)
            else:stonewall(s,start,end,a,b,0.)
        window(s,x,y,0.,mode)
        cursor=x+.435
    if up:render(s,cursor,half,base,top,0.)
    else:stonewall(s,cursor,half,base,top,0.)
    if up:
        for side in (-1,1):
            for i in range(8):
                if i in (2,5,6):continue
                w=.165+.081*(i%2)
                s.stone(I,(side*(half-w),base+.188+i*.376,-.094),(w,.178,.128),LIME)
    return s


def loggia(s):
    for x in (-2.844,-.948,.948,2.844):
        for i in range(7):
            s.stone(I,(x,.294+i*.26,4.361),(.211,.128,.223),CUT)
        for h,w,b in [(.176,.287,.102),(.317,.249,.054),(1.953,.231,.079),(2.059,.275,.066)]:
            s.stone(I,(x,h,4.361),(w,b,w),CUT)
    for x in (-1.896,0,1.896):
        for i in range(13):
            a=np.pi*(i+.5)/13
            r=.837 if i!=6 else .874
            rotation=turn(Z,np.pi/2-a)
            s.stone(rotation,rotation.T@A(x-r*np.cos(a),2.101+r*np.sin(a),4.36),
                    (.104,.126 if i!=6 else .184,.251 if i!=6 else .279),CUT)
        # Spandrels follow both the inner curve and the back of each arch.
        t=np.linspace(-.948,.948,37)
        h=2.1+np.sqrt(np.maximum(0,.829**2-t*t))
        for sign in (-1,1):
            a=np.stack([x+t,h,0*t+4.36+sign*.183],1)
            b=a.copy()
            b[:,1]=3.219
            surface(s,np.stack([a,b],1)[::sign],PLASTER,LIME)
        lower=np.stack([x+t,h,0*t+4.177],1)
        surface(s,np.stack([lower,lower+Z*.366],1),STONE,LIME*.722)
    # End returns carry the floor over the two exposed sides of the arcade.
    for sign in (-1,1):
        x=2.906*sign
        beam(s,(x,3.011,3.062),(x,3.011,4.371),.254,.264,.46)
        for z,offset in [(3.167,1),(4.252,-1)]:
            beam(s,(x,2.421,z),(x,2.984,z+offset*.474),.167,.152,.596)
        for i in range(3):
            s.stone(I,(x,2.229+.274*i,4.352),(.214,.135,.18),LIME)
    for i in range(10):
        x=-2.79+.62*i
        s.stone(I,(x,3.212,4.42),(.309,.114,.235),CUT)
        beam(s,(x,3.036,3.08),(x,3.036,4.117),.147,.157,.62)
    for i in range(6):
        z=3.124+i*.203
        beam(s,(-3.069,3.125,z),(3.069,3.125,z),.154,.204,.51)
    for i in range(12):
        for j in range(3):
            s.stone(I,((i-5.5)*.51,.076,3.337+j*.503),(.254,.071,.249),LIME*.806)
    # Recessed street door with iron ring, straps and studs.
    for sign in [-1,1]:
        stonewall(s,*sorted([sign*.685,sign*3.096]),.1,3.32,3.133)
        for i in range(7):
            s.stone(I,(sign*.713,.285+i*.314,3.125),(.097,.152,.126),CUT)
    stonewall(s,-.692,.692,2.347,3.32,3.133)
    s.stone(I,(0,2.414,3.146),(.876,.118,.163),CUT)
    for i in range(9):
        x=(i-4)*.139
        beam(s,(x,.13,3.075),(x,2.339,3.075),.138,.102,s.r.uniform(.48,.754))
    for h in (.487,1.782):
        beam(s,(-.631,h,3.145),(.438,h,3.145),.082,.034,.472,IRON)
        for x in (-.53,-.26,.03,.31):
            s.lathe([(.024,0),(.007,.022)],IRON,.81,7,(x,h,3.16),turn(X,1.571))
    a=np.linspace(0,2*np.pi,21)
    s.bar(np.stack([.428+.084*np.cos(a),1.158+.094*np.sin(a),3.192+a*0],1),
          .021,.021,IRON,up=Z,tone=.957,rough=.001,seg=.034,sides=6)
    beam(s,(.428,1.244,3.116),(.428,1.244,3.206),.047,.047,.77,IRON)
    for sign in (-1,1):
        x=sign*1.922
        beam(s,(x-.743,.621,3.379),(x+.743,.621,3.379),.113,.391,.796)
        for dx in (-.536,.536):
            beam(s,(x+dx,.14,3.397),(x+dx,.618,3.397),.137,.193,.639)
        for j in range(3):plant(s,x+(j-1)*.401,.672,3.387,44+j+int(sign))


def roof(s):
    # Cross ridge, broad shallow runoff toward the street and courtyard.
    for sign in [-1,1]:
        t,v=np.meshgrid(np.linspace(-4.6,4.6,49),np.linspace(0,1,9),indexing='ij')
        p=np.stack([sign*(3.1+t*0),6.274+v*(1.13-.243*np.abs(t)),t],2)
        surface(s,p[::-sign],PLASTER,LIME)
        for edge in (-1,1):
            beam(s,(3.115*sign,6.231,edge*4.608),(3.115*sign,7.36,0),.121,.119,.539)
        slope=A(0,.243,-sign)
        at=A(-3.312,6.226,4.819*sign)
        base=np.array([[at,at+slope*4.819],[at+6.624*X,at+6.624*X+slope*4.819]])
        surface(s,base,WOOD,.586,True)
        beam(s,at-Y*.035,at+X*6.624-Y*.035,.117,.083,.754)
        for x in np.linspace(-3.101,3.101,13):
            beam(s,(x,6.112,4.775*sign),(x,6.243,4.287*sign),.112,.12,.63)
        for x in [-3.221,3.221]:
            beam(s,(x,6.213,4.814*sign),(x,7.378,0),.118,.116,.69)
        u,v=np.meshgrid(np.linspace(0,1,7),[0.,.08,1.],indexing='ij')
        i,j=np.indices((14,31)).reshape(2,-1)
        origins=at+X*(j[:,None]*6.624/31)+slope*(i[:,None]*4.819/14)
        tile=X*u[...,None]*(6.624/31)+slope*v[...,None]*.375
        tile+=Y*(.012+.074*np.sin(np.pi*u)+.024*(1-v)-.026*(v==0))[...,None]
        p=(origins[:,None]+tile.reshape(1,-1,3)).reshape(-1,3)
        f=(grid(7,3)[:,::sign]+21*np.arange(len(i))[:,None,None]).reshape(-1,3)
        tint=CLAY*s.r.uniform(.712,1.164,(len(i),1))
        tint*=1-.216*noise3(origins*.94,19)[:,None]
        s.add(p,p[:,[0,2]],f,STONE,np.repeat(tint,21,axis=0))
    for x in np.linspace(-3.308,2.951,18):
        s.lathe([(.124,0),(.138,.357)],STONE,CLAY*s.r.uniform(.78,1.1),12,
                (x,7.458,0),turn(Z,-np.pi/2))
    for i in range(8):
        s.stone(I,(-1.996,6.977+i*.134,-1.865),(.271,.063,.318),LIME)
    for h in (7.916,8.251):
        s.stone(I,(-1.996,h,-1.865),(.351,.069,.382),CUT)
    for dx in (-.21,.21):
        for dz in (-.253,.253):
            s.stone(I,(-1.996+dx,8.086,-1.865+dz),(.065,.114,.063),CUT)


def build():
    s=Ward(828)
    for k in range(4):
        rot=heading(k*np.pi/2)
        w,d=(4.6,3.1) if k%2 else (3.1,4.6)
        centres=[[-1.918,0.,1.918],[-3.24,-1.178,1.052,3.209],[-1.826,1.017],[-2.943,.38,2.868]][k]
        modes=[[4,3,1],[2,0,1,4],[0,4],[1,3,2]][k]
        s.join(facade(962+k,w,3.215,6.31,centres,modes),rot,rot@(Z*d))
        a=Ward(407+k)
        stonewall(a,-w,w,-1.59,.119,0.)
        s.join(a,rot,rot@(Z*d))
        if k:
            end=.723 if k%2 else 0
            a=facade(908+k,w-end,.112,3.225,[-1.965,1.654],[0,2],False)
            s.join(a,rot,rot@(Z*d+X*end*(1 if k==1 else -1)))
            for i in range(12):
                x=(i-5.5)*w/6
                s.stone(rot,(x,3.198,d-.071),(w/12-.005,.088,.145),LIME)
    loggia(s)
    roof(s)
    # Rainwash at eaves, dark mortar below street and lime discoloration.
    for i,(p,n,u,c,f,slot) in enumerate(s.parts):
        if slot not in (STONE,PLASTER):continue
        x,y,z=p.T
        line=noise3(p*A(4.2,.227,4.2),4)
        stain=noise3(p*.82,53)
        damp=step(1.259,0,y+line*.427+stain*.454)
        shade=.975+.205*stain+.132*line-.19*step(5.862,6.342,y)*step(6.345,6.291,y)
        shade*=1-.31*step(4.479,3.097,z)*step(2.773,3.096,z)*step(3.264,3.105,y)
        s.parts[i]=(p,n,u,c*shade[:,None]*(1-damp[:,None]*A(.413,.361,.565)),f,slot)
    return s


if __name__=='__main__':
    OUT.mkdir(exist_ok=True,parents=True)
    s=build()
    p,n,u,c,f,m=s.save(OUT,'hill_lodging')
    print(p.min(0),p.max(0),np.unique(m))
    assert all(np.isfinite(q).all() for q in (p,n,u,c))
    assert np.abs(p[:,0]).max()<=3.37 and np.abs(p[:,2]).max()<=4.87
    assert f.min()>=0 and f.max()<len(p)
    raw=(OUT/'hill_lodging.sprop').read_bytes()
    nv,nf,slots,size,packed=struct.unpack_from('<5I',raw,4)
    data=zlib.decompress(raw[48:])
    assert raw[:4]==b'SPRP' and (nv,nf)==(len(p),len(f))
    assert size==len(data)==20*nv+12*nf+8*slots and packed==len(raw)-48
    idx=np.frombuffer(data,'<i4',nf*3,nv*20).reshape(3,nf).T.cumsum(0)
    assert np.array_equal(idx,f)
