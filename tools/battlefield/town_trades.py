"""E24–31 from Tumbleton Town-Models. Run python town_trades.py <output directory>.
Metres, Y up, frontage +Z, zero at ground except the skiff (waterline).
"""
from pathlib import Path
import sys
import numpy as np
from clutter import grid
from pieces import A, CLOTH, GRASS, IRON, PLASTER, STONE, WOOD, Piece, barrel, fbm3, heading, normals, turn, unit
from tumbleton import drum, panel, shingles_at, tiled
from siege_town import weather

TAU = np.pi*2
X,Y,Z = np.eye(3)
OAK = A(.67,.59,.5)
LIME = A(1.14,1.08,.95)
CLAY = A(.87,.45,.28)
ROPE = A(.48,.344,.193)
BRONZE = A(1.34,1.12,.62)
IRONWORK = A(.47,.46,.43)
SLATE = A(.44,.46,.48)
ACROSS = turn(Z,-np.pi/2)
FORWARD = turn(X,np.pi/2)


def beam(s,a,b,w,h=None,tone=OAK,slot=WOOD,up=None):
    if up is None:
        up = Z if abs(unit(A(*b)-A(*a))[1])>.88 else Y
    s.bar([a,b],w,h or w,slot,up=up,tone=tone*s.r.uniform(.85,1.15),
          rough=w*.045,seg=.23,sides=8)


def cord(s,path,d=.022,slot=CLOTH,tone=ROPE,up=X,seg=.066,sides=6):
    s.bar(path,d,d,slot,up=up,square=2,tone=tone,rough=d*.03,seg=seg,sides=sides)


def relief(s,points,hub,depth,slot,tone):
    """A wrought silhouette cut from a sheet in the XY plane, with both faces and edges."""
    q=np.asarray(points)
    n=len(q)
    i=np.arange(n)
    j=(i+1)%n
    center=np.asarray(hub)
    p=np.vstack([center,q])
    f=np.c_[0*i,i+1,j+1]
    if np.sum(q[i,0]*q[j,1]-q[j,0]*q[i,1])<0:
        f=f[:,::-1]
        i,j=j,i
    for side in (-1,1):
        s.add(np.c_[p,np.full(n+1,depth*side)],p,f[:,::side],slot,tone)
    v=np.vstack([np.c_[q,np.full(n,-depth)],np.c_[q,np.full(n,depth)]])
    s.add(v,v[:,:2],np.r_[np.c_[i,j,i+n],np.c_[i+n,j,j+n]],slot,tone*.72)


def pointed_roof(s,radius,base,rise,cap,dye):
    """Tile courses on a truncated cone, with a solid backing under the laps."""
    s.lathe([(radius-.04,base-.04),(cap-.025,base+rise)],WOOD,.47,48)
    rows=round(np.hypot(radius-cap,rise)/.19)
    for i in range(rows):
        t=i/rows
        radius_i=radius+(cap-radius)*t
        n=max(9,round(TAU*radius_i/.185))
        a=(np.arange(n)+.5*(i%2))*TAU/n
        d=np.c_[np.sin(a),a*0,np.cos(a)]
        shingles_at(s,d*radius_i+Y*(base+rise*t),np.cross(Y,d),Y*rise-(radius-cap)*d,
                    TAU*radius_i/n*1.06,.29,dye,0,STONE,.028)


def dovecote():
    s=Piece(724)
    # The darker core sits one course behind the true voids in the facing.
    holes=[]
    for row in range(2):
        y=2.69+row*.59
        for k in range(15):
            a=TAU*(k+row*.5)/15
            holes.append((a,y-.17,.135,.34))
            s.block(heading(a)@A(0,y-.155,2.57),(.197,.045,.206),heading(a),
                    fine=4,wear=.008,tone=LIME*s.r.uniform(.74,1.08))
    s.lathe([(2.16,-.42),(2.16,4.88)],STONE,.19,64)
    drum(s,2.5,-.42,4.87,thick=.38,high=.218,wide=.51,holes=holes,wear=.017,fine=4)
    for y,r,h in ((-.2,2.61,.44),(3.71,2.68,.145),(4.66,2.59,.18)):
        drum(s,r,y,y+h,thick=.4,high=h*1.3,wide=.63,wear=.013,fine=4)
    for k in range(12):
        x=(k-5.5)*.09
        top=1.27+np.sqrt(.56**2-x*x)
        beam(s,(x,-.08,2.535),(x,top,2.535),.089,.067,tone=OAK*.76)
    for side in (-1,1):
        for k in range(5):
            s.block((side*.674,.115+.26*k,2.464),(.127,.127,.216),wear=.019,tone=LIME)
    for a in np.linspace(.112,np.pi-.112,13):
        s.block((.676*np.cos(a),1.276+.676*np.sin(a),2.48),(.084,.132,.212),
                turn(Z,a-np.pi/2),wear=.015,tone=LIME)
    for y in (.32,1.14):
        beam(s,(-.53,y,2.582),(.49,y,2.582),.027,.068,IRONWORK,IRON)
    a=np.linspace(0,TAU,22)
    cord(s,np.c_[.32+.065*np.cos(a),.83+.065*np.sin(a),0*a+2.609],.016,IRON,IRONWORK,Z,.019)
    s.block((0,.008,2.72),(.73,.064,.285),wear=.016)
    pointed_roof(s,2.83,4.88,2.44,.43,CLAY)
    s.lathe([(.36,7.25),(.36,7.93)],WOOD,.19,20)
    for i in range(8):
        q=heading(i*TAU/8)@A(0,0,.414)
        beam(s,q+7.26*Y,q+7.95*Y,.073)
    for y in np.arange(7.39,7.89,.11):
        s.lathe([(.473,y),(.4,y+.065)],WOOD,.83,16)
    pointed_roof(s,.67,7.91,.53,.055,CLAY*.75)
    s.lathe([(.086,8.32),(.065,8.56),(.014,8.7)],IRON,BRONZE,10)
    return weather(s,0,1.3)


def market_bell():
    s=Piece(725)
    for q in (-1,1):
        for w in (-1,1):
            o=A(1.51*q,0,1.51*w)
            for h,r,t in ((.061,.285,.143),(.394,.221,.204),(.645,.264,.055)):
                s.block(o+h*Y,(r,t,r),tone=LIME,wear=.022)
            beam(s,o+.64*Y,o+3.55*Y,.232)
            for d in (-q*X,-w*Z):
                cord(s,[o+2.54*Y,o+d*.19+3.11*Y,o+d*.78+3.4*Y],.158,WOOD,OAK,
                     Z if d[0] else X,.071,9)
            beam(s,o+3.51*Y,5.06*Y,.143)
        for d,e in ((X,Z),(Z,X)):
            o=1.51*q*d+3.47*Y
            beam(s,o-e*1.78,o+e*1.78,.225,.218)
            # Pyramidal slate slopes meet under raised hip flashings.
            for i in range(12):
                r=1.99*(1-i/12)
                n=round(2*r/.192)
                pts=r*d*q + (3.44+i*.14)*Y + np.linspace(-r,r,n)[:,None]*e
                shingles_at(s,pts,np.tile(e,(n,1)),np.tile(-d*q*1.99+1.68*Y,(n,1)),
                            .221,.33,SLATE,0,STONE)
            v=np.stack([d*q*1.99-e*1.99+Y*3.41,d*q*1.99+e*1.99+Y*3.41,Y*5.09])
            s.add(v,v[:,::2],np.array([[0,1,2],[2,1,0]]),WOOD,.43,N=np.tile(-Y,(3,1)))
            beam(s,q*d*1.99+e*(1.99*q if d[0] else -1.99*q)+Y*3.44,Y*5.13,.113,.114,SLATE,STONE)
    # Yoke, chased bell lip, clapper and rope are authored separately and baked static.
    beam(s,(-1.67,3.44,0),(1.67,3.44,0),.27,.28)
    beam(s,(-.99,3.13,0),(.99,3.13,0),.246,.228)
    for q in (-1,1):
        beam(s,(q*.42,2.89,0),(q*.42,3.55,0),.09,.294,IRONWORK,IRON)
    profile=[(.77,1.84),(.776,1.91),(.68,1.985),(.66,2.03),(.632,2.04),
             (.525,2.28),(.464,2.55),(.428,2.79),(.37,2.872),(.157,2.966),
             (.11,3.06),(.004,3.06)]
    s.lathe(profile,IRON,BRONZE,48)
    s.lathe([(.004,2.82),(.36,2.69),(.44,2.3),(.674,1.84),(.77,1.84)],IRON,BRONZE*.54,48)
    for r,y in ((.683,2.),(.658,2.05),(.453,2.705)):
        s.lathe([(r,y), (r+.014,y+.017),(r-.012,y+.034)],IRON,BRONZE*1.35,48)
    s.lathe([(.001,1.56),(.128,1.65),(.105,1.79),(.055,1.84),(.047,2.82)],IRON,.53,18)
    cord(s,[(.92,3.23,0),(.96,2.27,.075),(.89,1.38,.11),(.95,.72,.1)],.04)
    s.lathe([(.002,.61),(.071,.7),(.049,.79),(.018,.8)],CLOTH,ROPE,12,(.95,0,.1))
    cord(s,[(0,4.95,0),(0,5.96,0)],.038,IRON,BRONZE)
    beam(s,(-.51,5.56,0),(.53,5.56,0),.033,.025,BRONZE,IRON)
    relief(s,[(-.29,5.94),(-.12,5.88),(.05,5.9),(.095,6.045),(.19,6.1),(.26,6.03),
              (.344,5.99),(.224,5.96),(.192,5.77),(.032,5.65),(-.112,5.706)],
           (.04,5.81),.019,IRON,BRONZE)
    return weather(s,0,.57)


def bakehouse():
    s=Piece(726)
    for q in (-1,1):
        x=q*1.92
        for w in (-1,1):
            z=1.52*w
            s.block((x,.137,z),(.177,.205,.17),tone=LIME)
            beam(s,(x,.265,z),(x,2.83,z),.18)
            beam(s,(x,2.164,z),(x-q*.62,2.752,z),.121)
            beam(s,(x,2.21,z),(x,2.72,z-w*.59),.117)
            beam(s,(x*1.12,2.63,z),(0,3.91,z),.141)
        beam(s,(x,2.766,-1.83),(x,2.766,1.83),.166)
        beam(s,(-2.06,2.729,q*1.52),(2.06,2.729,q*1.52),.16)
        beam(s,(0,2.735,q*1.52),(0,3.88,q*1.52),.149)
    beam(s,(0,3.88,-1.79),(0,3.88,1.79),.159)
    tiled(s,3.28,1.98,2.835,1.146,CLAY,.272,0.)
    for q in (-1,1):
        for i in range(4):
            s.block((q*1.072,.099+i*.249,-.35),(.193,.123,1.22),wear=.023)
    s.block((0,1.038,-.276),(1.357,.106,1.42),tone=LIME,wear=.02)
    s.lathe([(1.167,1.13),(1.178,1.34),(1.053,1.72),(.885,1.984),(.599,2.26),
             (.32,2.383),(.001,2.405)],PLASTER,A(.97,.84,.68),38,(0,0,-.328),dent=.014)
    for i in range(12):
        s.block((.334,2.073+.24*i,-.48),(.307,.119,.304),tone=LIME*.83,wear=.017)
    s.block((.334,4.936,-.48),(.374,.089,.365),wear=.022,tone=.65)
    s.block((.334,5.022,-.48),(.21,.05,.21),tone=.13,wear=.01)
    for i in range(19):
        a=np.pi*(i+.5)/19
        s.block((.622*np.cos(a),1.26+.622*np.sin(a),.802),(.055,.102,.33),
                turn(Z,a-np.pi/2),wear=.009,tone=CLAY*s.r.uniform(.38,.8))
    # Charcoal-dark oven throat and brick hearth, set back from the arch.
    fan=np.linspace(0,np.pi,27)
    relief(s,[(.55,1.121),*zip(.55*np.cos(fan),1.249+.55*np.sin(fan)),(-.55,1.121)],
           (0,1.31),.98,IRON,A(.029,.022,.019))
    for i in range(21):
        x=(i%7-3)*.228
        y=.112+.214*(i//7)
        cord(s,[(x,y,-1.11),(x,y,.77+s.r.uniform(-.19,.08))],.206,WOOD,OAK,Y,.23,9)
    # Flour-dusted peel leans against the right front post.
    beam(s,(1.5,.07,1.82),(1.91,2.445,1.59),.052,.054)
    s.block((1.556,.353,1.797),(.197,.291,.031),turn(Z,-.17),wear=.009,slot=WOOD,tone=A(1.27,1.15,.97))
    return weather(s,0,.84)


def dock_crane():
    s=Piece(727)
    for q in (-1,1):
        beam(s,(q*.756,.107,-1.18),(q*.756,.107,1.18),.255,.261)
        beam(s,(-1.18,.319,.73*q),(1.18,.319,.73*q),.244,.204)
        for w in (-1,1):
            beam(s,(q*.777,.35,w*.786),(q*.093,1.695,w*.06),.16)
            s.block((q*.752,.45,w*.732),(.067,.063,.067),wear=.006,slot=IRON,tone=.51)
    beam(s,(0,.16,0),(0,4.53,0),.384)
    for y in (.488,1.58,3.08,3.91,4.399):
        s.block((0,y,0),(.21,.058,.21),slot=IRON,tone=IRONWORK,wear=.006)
    for q in (-1,1):
        beam(s,(q*.17,3.35,-.62),(q*.17,4.572,4.128),.154,.204)
        beam(s,(q*.142,1.49,.1),(q*.142,4.13,2.763),.148,.155)
        beam(s,(q*.171,2.84,.03),(q*.171,3.756,.936),.115)
        beam(s,(q*.312,.388,-.776),(q*.312,1.539,-.776),.166)
    # Iron-strapped blocks fasten the pulley pins to the paired spars.
    for z,y in ((-.476,3.536),(3.962,4.67)):
        s.lathe([(.003,-.069),(.234,-.069),(.241,-.052),(.202,-.037),
                 (.202,.037),(.241,.052),(.234,.069),(.003,.069)],WOOD,.97,24,(0,y,z),ACROSS)
        cord(s,[(-.32,y,z),(.32,y,z)],.077,IRON,IRONWORK,Y,.09,10)
    s.lathe([(.002,-.28),(.264,-.28),(.264,-.239),(.155,-.23),(.155,.23),
             (.264,.239),(.264,.28),(.002,.28)],WOOD,.97,24,(0,1.353,-.776),ACROSS)
    cord(s,[(-.487,1.353,-.776),(.488,1.353,-.776)],.113,IRON,IRONWORK,Y,.13,10)
    beam(s,(.458,1.353,-.776),(.458,1.11,-.476),.048,.066,IRONWORK,IRON)
    cord(s,[(.455,1.11,-.476),(.772,1.11,-.476)],.067,WOOD,.9,Y)
    a=np.linspace(0,24*np.pi,230)
    cord(s,np.c_[np.linspace(-.212,.11,len(a)),1.353+.176*np.cos(a),-.776+.176*np.sin(a)],
         .034,seg=.036)
    cord(s,[(.1,1.529,-.776),(0,3.535,-.692),(0,3.759,-.62),(0,3.758,-.425),
            (0,4.897,3.972),(0,4.877,4.172),(0,4.69,4.171),(0,2.29,4.174)],.043)
    s.lathe([(.03,2.119),(.114,2.245),(.089,2.41),(.022,2.468)],IRON,.68,14,(0,0,4.174))
    cord(s,[(0,2.196,4.17),(0,2.04,4.17),(0,1.94,4.35),(0,1.794,4.335),
            (0,1.732,4.16),(0,1.787,4.012),(0,1.932,3.98)],.067,IRON,IRONWORK,X,.023,9)
    return s


def river_skiff():
    s=Piece(728)
    # Positive Z carries the high stem, negative Z a slightly fuller stern.
    def hull(z,h,side):
        t=z/2.4
        width=(.44+.334*h)*(1-abs(t)**2.3)**.71*(1-.104*t)
        return A(width*side,-.255+.648*h+(.19+.083*t)*abs(t)**3,z)
    zs=np.linspace(-2.4,2.4,41)
    for side in (-1,1):
        # Tarred seams behind the lapped strakes, down to the central keel.
        rows=np.array([[hull(z,h,side)-X*side*.019 for h in np.linspace(0,1,7)] for z in zs])
        keel=np.array([[hull(z,0,side)*A(0,1,1)-Y*.034] for z in zs])
        p=np.concatenate((keel,rows),axis=1).reshape(-1,3)
        f=grid(len(zs),8)[:,::side]
        for sign in (-1,1):
            s.add(p,p[:,[2,1]],f[:,::sign],WOOD,OAK*.53)
        for k in range(6):
            path=[hull(z,(k+.5)/6,side) for z in zs]
            # Overlap the strakes; blue paint is worn back along the gunwale.
            s.bar(path,.153,.079,up=(side,-.495,0),sides=8,seg=.088,rough=.004,
                  tone=OAK*s.r.uniform(.79,1.34) if k<5 else A(.27,.51,.82))
        cord(s,[hull(z,1,side) for z in zs],.093,WOOD,A(.22,.43,.72),Y,.086,10)
        for z in np.linspace(-2.04,2.04,13):
            beam(s,hull(z,.035,side)-side*X*.071,hull(z,.969,side)-side*X*.076,.055,.052)
        for z in np.linspace(-2.115,2.115,21):
            for h in (.44,.79):
                pt=hull(z,h,side)+side*.039*X
                s.lathe([(.019,0),(.017,.019),(.002,.026)],IRON,.72,6,pt,ACROSS if side>0 else ACROSS.T)
    # Bottom boards follow the narrowing keel. Deck caps close the stem and stern.
    for xi in np.linspace(-.36,.36,5):
        depth=2.4*(1-(abs(xi)/.46)**(1/.71))**(1/2.3)
        s.bar([A(xi,hull(z,0,1)[1],z) for z in np.linspace(-depth,depth,21)],.196,.077,
              tone=OAK*.84,seg=.12,sides=8)
    for side in (-1,1):
        z=2.356*side
        beam(s,(0,-.16,z),(0,.694+.075*side,z),.122,.126)
        for k in range(5):
            z=side*(1.81+.117*k)
            p=hull(z,.934,1)
            beam(s,(-p[0],p[1],z),p,.141,.065)
    for z in (-.82,.694):
        p=hull(z,.741,1)
        for dz in (-.086,.086):
            beam(s,(-p[0],p[1],z+dz),p+Z*dz,.17,.061,tone=OAK*1.42)
    cord(s,[(-.43,.302,-1.66),(.41,.312,1.678)],.049,WOOD,A(1.35,1.12,.76),Y)
    a=np.linspace(0,9*TAU,180)
    r=np.linspace(.068,.251,len(a))
    cord(s,np.c_[r*np.cos(a),a*0-.2,r*np.sin(a)],.024,up=Y,seg=.026,sides=5)
    return s


def net_rack():
    s=Piece(729)
    for q in (-1,1):
        x=q*1.215
        beam(s,(x,.06,-.48),(x,.06,.48),.147,.124)
        cord(s,[(x,.05,0),(x-.038*q,1.21,0),(q*1.308,2.07,-.09)],.102,WOOD,OAK,X,.18,9)
        cord(s,[(q*1.238,1.64,-.044),(q*1.282,2.126,.113)],.071,WOOD,OAK,X)
        for w in (-1,1):
            beam(s,(x,.09,w*.38),(x,.582,0),.063)
    def net(u,v):
        return np.stack([1.252*u*(1-.035*v),1.94-.218*(1-u*u)-v*(.89+.59*(1-u*u)),
                         .092*np.sin(u*10+v*3)*v+.111*v*v],-1)
    u=np.linspace(-1,1,53)
    for v in (0.,1.):
        cord(s,net(u,v),.024,up=Z,seg=.05)
    for q in (-1,1):
        cord(s,net(u*0+q,(u+1)/2),.017,up=Z)
        # Actual knotted diamond strands stay legible from both sides, without a cutout texture.
        for a in np.arange(-1.72,1.8,.077):
            v=np.linspace(0,1,31)
            x=a+.69*v*q
            ok=np.abs(x)<=1
            if ok.sum()>=2:
                cord(s,net(x[ok],v[ok]),.009,tone=ROPE*.6,up=Z,seg=.105,sides=4)
    for u in np.linspace(-.94,.94,12):
        s.lathe([(.001,-.066),(.05,-.061),(.056,.054),(.001,.068)],WOOD,A(1.58,1.28,.79),
                9,net(u,0.),ACROSS,dent=.07)
    for q in (-1,1):
        at=A(.74*q,.221,.398)
        for i in range(15):
            a=i*TAU/15
            d=X*np.cos(a)+Y*np.sin(a)
            cord(s,[at+d*.147-.364*Z,at+d*.212-.194*Z,at+d*.194+.19*Z,at+d*.063+.366*Z],
                 .016,WOOD,A(1.08,.87,.51),Y,.083,5)
        for z,r in ((-.34,.157),(-.203,.205),(-.115,.211),(0,.2),(.12,.194),(.23,.158),(.315,.102)):
            s.lathe([(r-.012,-.01),(r+.014,-.008),(r+.014,.008),(r-.012,.01)],WOOD,
                    A(1.4,1.05,.66),18,at+z*Z,FORWARD)
    return s


def wash_trough():
    s=Piece(730)
    for q in (-1,1):
        s.block((q*.58,.087,0),(.146,.158,.356),tone=LIME,wear=.027)
        s.block((q*.873,.519,0),(.077,.243,.421),tone=LIME,wear=.016,fine=7)
        s.block((0,.513,q*.351),(.821,.251,.076),tone=LIME,wear=.021,fine=11)
    s.block((0,.267,0),(.924,.091,.404),tone=LIME,wear=.017)
    panel(s,(-.83,.614,.324),1.66*X,-.648*Z,A(.069,.133,.127),GRASS,.005,.058)
    # Slatted scrub board rests against the rear rim.
    a=A(-.382,.41,.129)
    b=A(-.382,1.03,-.479)
    for q in (-1,1):
        beam(s,a+q*.194*X,b+q*.194*X,.051,.043)
    for t in np.linspace(0,1,15):
        c=a+(b-a)*t
        beam(s,c-.174*X,c+.174*X,.062,.041,up=unit(Y+Z))
    # Indigo linen curves over the near lip, with a damp hem.
    u,v=np.meshgrid(np.linspace(-1,1,31),np.linspace(0,1,40),indexing='ij')
    y=np.interp(v,[0,.18,.26,.43,.51,1],[.56,.731,.8,.8,.768,.21])
    z=np.interp(v,[0,.18,.26,.43,.51,1],[.108,.224,.274,.421,.48,.52])
    fold=.024*np.sin(10*u+v*1.4)+.012*np.sin(24*u-2*v)
    p=np.stack([.38+.251*u+.018*np.sin(5*v),y+fold*(1-v),z+fold*v],2).reshape(-1,3)
    f=grid(*u.shape)
    n=normals(p,f)
    uv=np.c_[u.ravel()*.25,v.ravel()]
    c=np.where((np.abs(v.ravel()-.903)<.026)[:,None],A(.65,.61,.49),A(.074,.154,.278))
    for q in (-1,1):
        s.add(p+q*.003*n,uv,f[:,::q],CLOTH,c,N=n*q)
    at=A(-.547,0,.719)
    s.lathe([(.002,0),(.145,0),(.191,.36),(.17,.365),(.13,.03),(.002,.031)],WOOD,.83,17,at)
    for y in (.06,.305):
        r=.15+.13*y
        s.lathe([(r,y-.02),(r+.009,y-.015),(r+.009,y+.015),(r,y+.019)],IRON,.53,17,at)
    a=np.linspace(0,np.pi,23)
    cord(s,at+np.c_[.194*np.cos(a),.316+.206*np.sin(a),a*0],.013,IRON,.51,Z,.024)
    return weather(s,0,.318)


def trout_sign():
    s=Piece(731)
    beam(s,(0,-.15,0),(.019,2.91,0),.143,.124)
    s.block((.058,2.53,0),(.042,.382,.089),tone=OAK*.8,slot=WOOD)
    beam(s,(.076,2.803,0),(1.282,2.803,0),.031,.044,IRONWORK,IRON)
    for x,y,r in ((.32,2.598,.2),(.682,2.68,.119),(1.234,2.887,.086)):
        a=np.linspace(-np.pi*.5,TAU*1.43,64)
        radius=r*np.linspace(.25,1,len(a))
        cord(s,np.c_[x+radius*np.cos(a),y+radius*np.sin(a),a*0],.021,IRON,.73,Z,.021)
    for x,stop in ((.41,2.154),(1.056,2.218)):
        for k,y in enumerate(np.linspace(2.787,stop,12)):
            a=np.linspace(0,TAU,18)
            p=np.c_[.021*np.cos(a),.038*np.sin(a),a*0]@heading(k*np.pi/2).T+A(x,y,0)
            cord(s,p,.009,IRON,.74,heading(k*np.pi/2)@Z,.013,5)
    # Carved, flattened ovoid with a scaled dark back, gold belly and vermilion fins.
    profile=[(.009,-.43),(.055,-.37),(.061,-.286),(.123,-.125),(.15,.046),
             (.154,.192),(.123,.323),(.066,.413),(.041,.474),(.002,.491)]
    s.lathe(profile,CLOTH,A(.84,.48,.082),30,(.69,2.056,0),ACROSS,dent=.02)
    p,n,uv,c,f,slot=s.parts.pop()
    p[:,2]*=.47
    fade=np.clip((p[:,1]-1.97)/.243,0,1)[:,None]
    s.parts.append((p,normals(p,f),uv,c*(1-.63*fade)+A(.11,.124,.066)*fade,f,slot))
    red=A(.72,.108,.04)
    relief(s,[(.37,2.1),(.177,2.208),(.201,2.054),(.163,1.911),(.37,2.016)],(.265,2.056),.026,CLOTH,red)
    relief(s,[(.45,2.115),(.443,2.255),(.586,2.28),(.785,2.157)],(.572,2.197),.024,CLOTH,red)
    for x in (.537,.814):
        relief(s,[(x,1.961),(x+.143,1.935),(x-.072,1.827)],(x+.024,1.906),.027,CLOTH,red)
    for q in (-1,1):
        for r,z,tone in ((.04,.054,A(1.26,.81,.225)),(.022,.061,A(.019,.014,.012))):
            s.lathe([(r,0),(r,.009),(.001,.012)],CLOTH,tone,14,(1.014,2.094,q*z),FORWARD if q>0 else FORWARD.T)
        for i in range(16):
            x=s.r.uniform(.566,.948)
            y=s.r.uniform(.012,.103)
            z=np.interp(x,[.566,.736,.882,.948],[.123,.15,.154,.139])
            depth=.47*np.sqrt(z*z-y*y)
            s.lathe([(.014,0),(.01,.004),(.001,.006)],CLOTH,A(.19,.117,.055),7,
                    (x,2.056+y,q*depth),FORWARD if q>0 else FORWARD.T)
    return s


MAKE=(dovecote,market_bell,bakehouse,dock_crane,river_skiff,net_rack,wash_trough,trout_sign)
if __name__=='__main__':
    out=Path(sys.argv[1])
    out.mkdir(exist_ok=True,parents=True)
    for build in MAKE:
        if sys.argv[2:] and build.__name__ not in sys.argv[2:]: continue
        s=build()
        for p,n,uv,c,f,slot in s.parts:
            assert all(np.isfinite(a).all() for a in (p,n,uv,c))
            assert f.min()>=0 and f.max()<len(p)
        s.save(out,build.__name__)
