"""E31 carved gilded trout and E37 baker's stall. Python + NumPy, metres Y up.
Run python market_wares_detail.py OUTPUT_DIR. Ground pivots match StrandSiteProps.
"""
import sys
import struct
import zlib
from pathlib import Path
import numpy as np
from pieces import A, Piece, WOOD, CLOTH, IRON, heading, turn, unit, fbm3, noise3

X,Y,Z=np.eye(3)
TAU=np.pi*2
IRONWORK=A(.32,.307,.30)
OAK=A(.695,.565,.424)
GILT=A(1.58,.948,.289)
RED=A(.623,.054,.024)


def patch(s,p,color,slot=CLOTH,reverse=False):
    n,m=p.shape[:2]
    i=(np.arange(n-1)[:,None]*m+np.arange(m-1)).ravel()
    tri=np.r_[np.c_[i,i+1,i+m],np.c_[i+1,i+m+1,i+m]]
    if reverse: tri=tri[:,::-1]
    uv=np.stack(np.meshgrid(np.linspace(0,.6,m),np.linspace(0,.45,n)),2)
    s.add(p.reshape(-1,3),uv.reshape(-1,2),tri,slot,np.broadcast_to(color,p.shape).reshape(-1,3))


def line(s,path,w,tone=IRONWORK,slot=IRON,up=Z,seg=.013,sides=6):
    s.bar(path,w,w,slot,up=up,square=2,tone=tone,rough=w*.023,seg=seg,sides=sides)


def stud(s,at,r,axis,tone):
    s.lathe([(r,0),(r,r*.35),(.64*r,r*.74),(.0001,r*.83)],IRON,tone,
            14,at,turn(X,axis*np.pi/2))


def bracket(s):
    s.bar([(0,-.15,0),(.019,2.91,0)],.143,.124,up=Z,tone=OAK,sides=8,rough=.0064)
    s.block((.058,2.53,0),(.042,.382,.089),tone=OAK*.8,slot=WOOD,wear=.005)
    s.block((.098,2.55,0),(.011,.294,.06),tone=.37,slot=IRON,wear=.001)
    for h in (2.297,2.389,2.678,2.804):
        s.lathe([(.017,0),(.016,.007),(.002,.012)],IRON,.547,10,
                (.109,h,0),turn(Z,-np.pi/2))
    s.bar([(.08,2.802,0),(1.218,2.802,0)],.021,.027,IRON,up=Y,
          rough=.0009,seg=.063,tone=IRONWORK)
    # Opposed scrolls terminate at the forged mounting plate.
    for sign in (-1,1):
        a=np.linspace(-np.pi*.5,np.pi*1.91,62)
        r=np.linspace(.115,.021,len(a))
        path=np.c_[.189+r*np.cos(a),2.802+sign*(.115+r*np.sin(a)),a*0]
        path[:,1]=2.802+(path[:,1]-2.802)*(.67 if sign>0 else .99)
        line(s,path,.018,IRONWORK*.94)
    a=np.linspace(-np.pi/2,np.pi*1.787,67)
    r=np.linspace(.098,.036,len(a))
    scroll=np.c_[1.214+r*np.cos(a),2.899+.83*r*np.sin(a),a*0]
    line(s,scroll,.023,IRONWORK*1.3)
    line(s,[(.11,2.798,0),(.212,2.863,0),(.381,2.951,0),(.635,2.917,0),
            (.912,2.852,0),(1.2,2.802,0)],.019,IRONWORK)
    line(s,[(.203,2.58,0),(.288,2.603,0),(.423,2.794,0)],.023,IRONWORK)
    for x,stop in ((.49,2.186),(.943,2.214)):
        for k,y in enumerate(np.linspace(2.795,stop,14)):
            a=np.linspace(0,TAU,26)
            q=heading(k*np.pi/2+.24)
            p=A(x,y,0)+np.c_[.018*np.cos(a),.032*np.sin(a),a*0]@q.T
            line(s,p,.008,IRONWORK*s.r.uniform(.88,1.43),up=q@Z,seg=.006)
        line(s,[(x,stop-.058,0),(x,stop+.009,0)],.013,IRONWORK)
        stud(s,(x,stop-.016,0),.017,1,.61)


def fish(s):
    # The fork in the lip is cut through the timber, visible from either side.
    def profile(x):
        mid=np.interp(x,[.25,.415,.66,.88,1.047,1.218],[2.122,2.097,2.068,2.045,2.037,2.021])
        half=np.interp(x,[.25,.354,.465,.638,.815,.932,1.028,1.112,1.179,1.218],
                          [.043,.062,.099,.141,.161,.158,.143,.114,.085,.052])
        return mid,half

    def skin(x,y):
        mid,h=profile(x)
        return .013+(.017+.025*np.sin((x-.245)*3.049))*np.sqrt(np.maximum(0,1-((y-mid)/h)**2))

    # Red oxide pigment rubbed through to gold at the raised fin rays.
    def fin(base,tip,n,side=0):
        u,v=np.meshgrid(np.linspace(0,1,6*n+1),np.linspace(0,1,12))
        def curve(a):
            return np.stack([np.interp(u,np.linspace(0,1,len(a)),k) for k in np.array(a).T],2)
        xy=curve(base)*(1-v[...,None])+curve(tip)*v[...,None]
        ridge=(.5+.5*np.cos(n*TAU*u))**3
        z=.016+.003*ridge-.004*v
        if side:z=skin(xy[...,0],xy[...,1])+.002+.003*ridge
        c=RED*(.74+.42*v+.16*ridge)[...,None]+GILT*(.20*ridge)[...,None]
        p=np.dstack([xy,z])
        rev=np.cross(p[0,1]-p[0,0],p[1,0]-p[0,0])[2]<0
        for d in ((side,) if side else (-1,1)):
            q=p*A(1,1,d)
            patch(s,q,c,CLOTH,rev if d==1 else not rev)
            line(s,q[-1],.005,GILT*.61)
        if not side:
            for e in (p[:,0],p[:,-1],p[-1]):
                wall=np.stack([e,e*A(1,1,-1)])
                patch(s,wall,RED*.49)
                patch(s,wall,RED*.49,reverse=True)

    fin([(.342,2.062),(.322,2.153)],[(.166,1.96),(.173,2.045),(.196,2.109),
        (.184,2.195),(.169,2.266)],11)
    fin([(.566,2.146),(.775,2.164)],[(.594,2.162),(.653,2.269),(.682,2.28),(.798,2.173)],7)
    fin([(.399,2.141),(.494,2.161)],[(.408,2.174),(.438,2.202),(.483,2.178)],4)
    fin([(.441,2.02),(.607,1.988)],[(.469,1.917),(.495,1.913),(.597,1.961)],6)
    fin([(.626,1.958),(.772,1.942)],[(.627,1.827),(.658,1.834),(.765,1.914)],6)
    u,v=np.meshgrid(np.linspace(0,1,125),np.linspace(-1,1,49))
    x=.252+.966*u-u**6*(.134*np.maximum(0,1-np.abs(v+.06)/.46)+.021*v**6)
    mid,h=profile(x)
    y=mid+h*v
    z=skin(x,y)
    surface=np.stack([x,y,z],2)
    grain=fbm3(surface*A(23,47,6),4)
    dark=1-.38*v**2-.22*v-.2*np.sin(3.2*u)**4
    worn=np.clip(.49+grain*.68+dark*.32,.12,1.16)
    color=GILT*worn[...,None]*dark[...,None]
    color+=A(.056,.067,.047)*np.maximum(0,v)[...,None]
    # Freckles are mottled paint, flush with the surface.
    for _ in range(68):
        cx=s.r.uniform(.382,.986)
        cy,ch=profile(cx)
        d=((x-cx)/s.r.uniform(.005,.019))**2+((y-cy-ch*s.r.uniform(.1,.82))/.009)**2
        color*=1-.52*np.exp(-d)[...,None]
    for side in (-1,1):
        patch(s,surface*A(1,1,side),color,IRON,side<0)
        def engrave(path,width=.005,tone=A(.285,.111,.037)):
            points=np.array(path)
            d=np.linspace(0,1,len(points))
            t=np.linspace(0,1,36)
            xx,yy=(np.interp(t,d,k) for k in points.T)
            line(s,np.c_[xx,yy,side*(skin(xx,yy)+.001)],width,tone,seg=.004)
        engrave([(.305,2.108),(.526,2.053),(.776,2.035),(.943,2.027)])
        engrave([(.999,2.132),(.955,2.092),(.94,2.023),(.969,1.958),(1.03,1.911)],.008)
        engrave([(1.034,2.087),(1.007,2.049),(1.006,1.992),(1.04,1.935),(1.075,1.926)])
        engrave([(1.184,2.054),(1.127,2.036),(1.077,1.99),(1.089,1.976),(1.112,1.988)],.007)
        ex,ey=1.082,2.075
        for r,dh,c in [(.023,-.003,GILT*1.11),(.015,.007,A(.061,.045,.026)),(.004,.017,GILT)]:
            stud(s,(ex,ey,side*(skin(ex,ey)+dh)),r,side,c)
        fin([(.946,1.978),(.942,1.942)],[(.823,1.994),(.836,1.959),(.862,1.942)],5,side)
    for e in (surface[:,0],surface[:,-1],surface[0],surface[-1]):
        q=np.stack([e,e*A(1,1,-1)])
        for flip in (True,False):patch(s,q,GILT*.46,WOOD,flip)


def trout_sign():
    s=Piece(731)
    bracket(s)
    fish(s)
    return s


def trestle(s):
    def timber(a,b,w,h,up=Y):
        s.bar([a,b],w,h,WOOD,up=up,tone=OAK*s.r.uniform(.76,1.2),sides=12,
              rough=.003,square=6,seg=.086)
    for sign in (-1,1):
        x=sign*.942
        for z in [-.284,.284]:
            timber((x,0,z),(x,.817,z),.099,.094,Z)
            timber((x,.338,z),(x-sign*.388,.809,z),.074,.078,Z)
            for y in (.163,.349,.749):
                stud(s,(x,y,z+np.sign(z)*.046),.014,np.sign(z),IRONWORK)
        for y in (.117,.762):
            timber((x,y,-.382),(x,y,.382),.119,.089)
    for i in range(6):
        z=(i-2.5)*.135
        timber((-1.114,.844,z),(1.114,.844,z),.132,.074)
        if 0<i<5:timber((-1.035,.19,z),(1.035,.19,z),.132,.053)
        for x in (-.951,.951):
            for off in (-.022,.022):
                s.lathe([(.011,0),(.011,.006),(.003,.009)],IRON,.49,9,(x,.879,z+off))
    x,t=np.meshgrid(np.linspace(-.569,.569,153),np.linspace(0,1,32))
    y=np.interp(t,[0,.56,.61,.68,1],[.893,.894,.88,.823,.521])
    z=np.interp(t,[0,.56,.61,.68,1],[-.411,.378,.425,.439,.456])
    folds=np.sin(36*x+t)+.41*np.sin(57*x-3*t)
    y+=.004*folds+.014*np.sin(x*20)*t**6
    z+=.016*folds*t
    p=np.stack([x,y,z],2)
    stripes=(np.cos(10*np.pi*x)**26)[...,None]
    color=(RED*.63+stripes*A(.29,.233,.135))*(.89+.13*folds+.23*fbm3(p*13,3))[...,None]
    patch(s,p,color,reverse=True)
    patch(s,p-Z*.002-Y*.001,color*.71)
    for edge in (p[:,0],p[:,-1],p[-1]):
        line(s,edge,.006,RED*.64,CLOTH,X+Z)
    for c in p[-1,::2]:
        line(s,[c,c-Y*s.r.uniform(.009,.024)+X*s.r.uniform(-.006,.006)],.0028,RED*.66,CLOTH,Z)


def tray(s,x):
    # Rounded rectangular willow tray with alternating weft and vertical stakes.
    a=np.linspace(0,TAU,241)
    radial=np.stack([np.cos(a),np.zeros_like(a),np.sin(a)],1)
    square=radial/(np.abs(np.cos(a))**6+np.abs(np.sin(a))**6)[:,None]**(1/6)
    def ring(t,weave=0):
        base=A(x,.898+.145*t,0)
        shape=A(.263+.062*t,0,.263+.064*t)
        return base+square*shape+radial*weave
    brown=A(.49,.287,.16)*s.r.uniform(.79,1.12)
    s.block((x,.912,0),(.257,.017,.251),slot=WOOD,tone=brown,wear=.003)
    for i in range(10):
        path=ring(i/9,.008*np.cos(a*20+i*np.pi)[:,None])
        line(s,path,.014 if i in (0,9) else .0126,brown*s.r.uniform(.69,1.32),WOOD,Y,.009,6)
    for j in range(0,240,6):
        line(s,[ring(0)[j],ring(1)[j]],.012,brown*.75,WOOD,radial[j],.035,5)
    for side in (-1,1):
        a0=np.linspace(0,np.pi,30)
        p=np.c_[x+.085*np.cos(a0),1.013+.062*np.sin(a0),side*(.318+.019*np.sin(a0))]
        for phase in (0,np.pi):
            line(s,p+.004*np.c_[np.cos(14*a0+phase),np.sin(14*a0+phase),np.cos(14*a0+phase)],
                 .012,brown*1.16,WOOD,Z,.006,6)


def loaf(s,at,radii,yaw,tilt,kind):
    # Score the dough before baking. The exposed split is pale and its lip chars.
    a,b,c=radii
    u,t=np.meshgrid(np.linspace(0,TAU,65),np.linspace(-1.567,1.567,37))
    x=np.sin(t)
    fall=np.cos(t)**(.61 if kind=='long' else .94)
    z=np.sin(u)*fall
    y=np.cos(u)*fall
    rough=fbm3(np.stack([x*5,y*2,z*3],2)+s.r.random(3)*7,3)
    rise=np.maximum(0,y)
    if kind=='round':
        score=np.minimum(np.abs(x+.18*z),np.abs(z-.19*x))
        flour=(.36+.48*np.cos(48*np.sqrt(x*x+z*z)+rough*.96))*rise**.32
    elif kind=='roll':
        score=np.abs(x-.41*z)
        flour=.24*rise
    else:
        score=np.abs(((x+.164*z+.182)%.364)-.182)
        flour=np.clip(.38+.72*rough,0,.78)*rise
    split=np.exp(-(score/(.044 if kind=='long' else .086))**2)*rise**1.6
    char=np.exp(-((score-(.077 if kind=='long' else .13))/.036)**2)*rise
    y=np.maximum(-.724,y)+.037*rough-.153*split+.057*char
    p=np.stack([a*x,b*y,c*z],2)*(1+.031*rough[...,None])
    R=heading(yaw)@turn(Z,tilt)
    p=p@R.T+at
    crust=A(.681,.294,.072)*s.r.uniform(.67,1.09)
    color=crust*(.78+.31*rise+.39*rough-.59*char)[...,None]
    flour=np.clip(flour+.31*rough+.65*split,0,.92)[...,None]
    color=color*(1-flour)+A(1.14,.955,.73)*flour
    patch(s,p,color,CLOTH)


def bread_counter():
    s=Piece(937)
    trestle(s)
    for x in (-.714,0,.714):tray(s,x)
    for sign in (-1,1):
        for d in (-1,1):
            loaf(s,A(-.714+sign*.128,1.041,d*.128),(.136,.123,.131),
                 s.r.uniform(-1,1),.04,'round')
    loaf(s,A(-.708,1.195,-.023),(.153,.113,.147),.34,.039,'round')
    for j in range(3):
        for i in range(3):
            loaf(s,A((i-1)*.167,.999,(j-1)*.162),(.089,.076,.086),
                 s.r.uniform(-1,1),-.04,'roll')
    for x in (-.093,.094):
        loaf(s,A(x,1.114,.128),(.102,.077,.096),s.r.random(),.102,'roll')
    for j in range(2):
        loaf(s,A(-.02+j*.042,1.116+.085*j,-.096-j*.059),(.289,.059,.063),
             .096-j*.26,.17-j*.04,'long')
    for j in range(4):
        loaf(s,A(.716+.132*(j-1.5),1.071,.012),(.289,.066,.065),
             1.52+s.r.uniform(-.07,.07),.265+.026*j,'long')
    for j in range(3):
        loaf(s,A(.72+.129*(j-1),1.177,.005),(.287,.057,.058),
             1.53+s.r.uniform(-.065,.065),.251+.021*j,'long')
    return s


def export(folder):
    folder.mkdir(exist_ok=True,parents=True)
    # Freeze the surveyed extrema from the installed E31/E37 assets. Keep
    # placement matrices and the original ground pivot unchanged.
    bounds={
        'trout_sign':([-.07232817,-.15045734,-.08686292],[1.30914533,2.97256255,.09139138]),
        'bread_counter':([-1.11600709,-.00017121505516115576,-.411],[1.11543751,1.31499314,.48479885])
    }
    for make in (trout_sign,bread_counter):
        name=make.__name__
        mesh=make()
        original=np.concatenate([part[0] for part in mesh.parts])
        low,high=np.array(bounds[name])
        scale=(high-low)/np.ptp(original,axis=0)
        assert np.abs(scale-1).max()<.04
        shift=low-original.min(0)*scale
        for j,(p,n,u,c,f,k) in enumerate(mesh.parts):
            mesh.parts[j]=(p*scale+shift,unit(n/scale),u,c,f,k)
        p,n,u,c,f,k=mesh.save(str(folder),name)
        assert np.allclose(p.min(0),low) and np.allclose(p.max(0),high)
        assert (np.linalg.norm(n,axis=1)>.5).all()
        assert all(np.isfinite(a).all() for a in (p,n,u,c))
        data=(folder/(name+'.sprop')).read_bytes()
        v,t,m,length,size=struct.unpack('<5I',data[4:24])
        assert data[:4]==b'SPRP' and len(data)==48+size and t==len(f)
        body=zlib.decompress(data[48:])
        assert len(body)==length==20*v+12*t+8*m
        indices=np.frombuffer(body,'<i4',3*t,20*v).reshape(3,t).cumsum(1).T
        assert np.array_equal(indices,f) and indices.min()>=0 and indices.max()<v
        print(name,p.min(0),p.max(0),'zero normals',np.sum(np.linalg.norm(n,axis=1)<.5))


if __name__=='__main__':
    export(Path(sys.argv[1]))
