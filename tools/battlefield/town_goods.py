"""Tumbleton E32–38. python town_goods.py OUT [name ...]. Metres, Y up, +Z front."""
from pathlib import Path
import sys
import numpy as np
from pieces import A, Piece, CLOTH, GRASS, IRON, STONE, WOOD, heading, turn, unit
from siege_town import basket
from tumbleton import leaves, flower

UP, X, Z = A(0,1,0), A(1,0,0), A(0,0,1)
IRON_DARK = A(.36,.32,.29)
OAK = A(.81,.72,.59)
BRASS = A(1.37,.85,.34)
RED = A(.42,.047,.025)
BLUE = A(.056,.118,.221)
CREAM = A(.85,.69,.46)
GOLD = A(.83,.4,.055)
BOTH = (-1,1)


def box(s, at, dims, tone=OAK, slot=WOOD, R=np.eye(3), wear=.005):
    s.block(at,A(*dims)/2,R,wear,4,tone=np.multiply(tone,s.r.uniform(.89,1.12)),slot=slot)


def rod(s, path, d, slot=IRON, tone=IRON_DARK, sides=8):
    # Choose the up vector perpendicular to the plane of a curved piece.
    p = np.asarray(path)
    up = np.eye(3)[np.argmin(np.ptp(p,axis=0))]
    s.bar(p,d,d,slot,up=up,seg=max(.014,min(.095,d*1.6)),square=2,sides=sides,
          rough=d*.017,tone=tone)


def arc(s, at, radius, d, a=0, b=2*np.pi, u=X, v=UP, slot=IRON, tone=IRON_DARK):
    t = np.linspace(a,b,33)
    rod(s,at+radius*(np.outer(np.cos(t),u)+np.outer(np.sin(t),v)),d,slot,tone)


def stud(s, p, r=.013):
    s.lathe([(.001,-.008),(r,-.003),(r,.005),(.001,.01)],IRON,.61,8,p,turn(X,np.pi/2))


def threshold_kit():
    """The bottom edge of the window is the origin. Fix it just above the sill."""
    s = Piece(932)
    box(s,(0,.88,.021),(1.07,1.67,.08),A(.04,.057,.063),GRASS)
    for y in (.074,1.694):
        box(s,(0,y,.094),(1.25,.139,.202))
    for x in (-.534,0,.534):
        box(s,(x,.87,.095),(.096 if x else .056,1.57,.15))
    for side in BOTH:
        # Trim diagonal leading to each light.
        for sign in BOTH:
            for k in np.arange(-.82,1.53,.212):
                x0,x1 = max(0,(.148-k)/1.83),min(.46,(1.626-k)/1.83)
                if x1-x0>.016:
                    rod(s,[(side*.264+sign*(q-.23),k+1.83*q,.083) for q in (x0,x1)],.012)
        leaf = Piece(856+side)
        for j in range(4):
            box(leaf,(side*(j+.5)*.124,.882,0),(.123,1.565,.05),A(.24,.62,1.22))
        for y in (.36,1.38):
            box(leaf,(side*.245,y,.034),(.475,.049,.018),IRON_DARK,IRON)
            for x in (.05,.22,.41):
                stud(leaf,(side*x,y,.044))
            rod(leaf,[(0,y-.079,.03),(0,y+.079,.03)],.039)
        arc(leaf,A(side*.441,.862,.051),.038,.009)
        s.join(leaf,heading(-side*.39),(side*.567,0,.159))
        box(s,(side*.513,.218,.296),(.046,.253,.303))
        box(s,(side*.38,.165,.444),(.038,.204,.028),.42,IRON)
        stud(s,(side*.38,.227,.462))
    box(s,(0,.221,.423),(1.014,.248,.04))
    box(s,(0,.112,.301),(1.,.05,.266))
    box(s,(0,.303,.292),(1.,.051,.237),.18,STONE)
    for x in np.linspace(-.418,.418,9):
        for _ in range(9):
            p = A(x,.311,.302)
            q = p + A(s.r.normal(0,.055),s.r.uniform(.126,.417),s.r.uniform(-.07,.112))
            rod(s,[p,q],.006,GRASS,A(.16,.23,.05),4)
            tips = np.linspace(p,q,25) + s.r.normal(0,.021,(25,3))
            leaves(s,tips,.077,((.1,.205,.048),(.216,.317,.077),(.273,.35,.12)))
            if s.r.random()<.35:
                flower(s,q,.028,6,(.51,.34,.64),(.84,.53,.11))
    return s


def cellar_hatch():
    s = Piece(933)
    # Wedge of masonry around the cellar. Step each course under the door slope.
    for side in BOTH:
        for j in range(5):
            z = -.75+j*.3
            high = .837-.57*(z+.75)
            rows = max(1,round(high/.184))
            for i in range(rows):
                box(s,(side*.9,(i+.5)*high/rows,z+.15),(.184,high/rows-.003,.296),
                    A(.88,.82,.72),STONE,wear=.012)
                # Dress the upper course flush to the sloping cap.
                if i == rows-1:
                    p,n,uv,c,f,k = s.parts.pop()
                    p[:,1] -= .57*(p[:,2]-z-.15)*np.clip((p[:,1]-i*high/rows)/(high/rows),0,1)
                    s.parts.append((p,n,uv,c,f,k))
        box(s,(side*.443,.43,-.678),(.89,.91,.144),.64,STONE)
    ramp = Piece(9331)
    box(ramp,(0,-.095,0),(1.94,.123,1.562),.28)
    for side in BOTH:
        box(ramp,(side*.894,-.021,0),(.193,.192,1.662),.84,STONE,wear=.017)
        for j in range(5):
            box(ramp,(side*(.011+.156*(j+.5)),.015,0),(.151,.112,1.632))
        for z in (-.517,.517):
            box(ramp,(side*.541,.086,z),(.697,.028,.064),.47,IRON)
            for x in (.231,.477,.736,.859):
                rod(ramp,[(side*x,.082,z),(side*x,.113,z)],.024)
            rod(ramp,[(side*.793,.101,z-.084),(side*.793,.101,z+.084)],.048)
        box(ramp,(side*.178,.084,-.12),(.109,.027,.107),.48,IRON)
        arc(ramp,A(side*.178,.116,-.031),.084,.017,u=X,v=Z)
        rod(ramp,[(side*.178,.066,-.12),(side*.178,.147,-.12)],.028)
    box(ramp,(0,.1,.238),(.373,.049,.055),.37,IRON)
    for x in (-.09,.09):
        box(ramp,(x,.099,.238),(.025,.086,.094),.67,IRON)
    s.join(ramp,turn(X,.522),(0,.449,0))
    return s


def fire_buckets():
    s = Piece(934)
    for side in BOTH:
        x = side*1.018
        box(s,(x,.768,0),(.104,1.552,.118))
        box(s,(x,.058,0),(.135,.132,.895))
        for sign in BOTH:
            box(s,(x,.329,sign*.191),(.078,.653,.078),R=turn(X,-sign*.597))
        stud(s,(x,1.386,.127),.021)
    box(s,(0,1.39,.065),(2.397,.118,.111))
    box(s,(0,.231,0),(2.04,.09,.09))
    for x in (-.753,-.251,.251,.753):
        at = A(x,.638,.128)
        rod(s,[(x,1.394,.073),(x,1.181,.105),(x,1.191,.174),(x,1.253,.174)],.016)
        arc(s,at+UP*.344,.195,.012,0,np.pi)
        s.lathe([(.001,0),(.143,0),(.193,.389),(.173,.389),(.127,.035),(.001,.035)],
                WOOD,A(1.33,.235,.117)*s.r.uniform(.69,1.16),18,at,dent=.006)
        for y in (.034,.316,.385):
            r = .149+.126*y
            s.lathe([(r-.011,y-.012),(r,y-.012),(r,y+.012),(r-.011,y+.012)],IRON,.48,24,at)
        for a in np.arange(16)*np.pi/8:
            u = A(np.sin(a),0,np.cos(a))
            rod(s,[at+.143*u,at+.192*u+.38*UP],.004,WOOD,.245,4)
    # Long roof hook leaning against the end of the rack.
    rod(s,[(1.416,.009,.343),(.956,1.878,.119)],.034,WOOD,OAK)
    rod(s,[(.987,1.76,.135),(.929,2.002,.112)],.027)
    arc(s,A(.856,1.993,.112),.074,.02,0,3.91)
    return s


def trestle(s, half, low_shelf=False):
    for x in (-half+.181,half-.181):
        for z in (-.284,.284):
            box(s,(x,.414,z),(.097,.844,.095))
            stud(s,(x,.749,z+.054))
        box(s,(x,.126,0),(.086,.095,.71))
        box(s,(x,.763,0),(.115,.092,.755))
        for side in BOTH:
            box(s,(x-np.sign(x)*.153,.602,side*.284),(.068,.489,.065),
                R=turn(Z,np.sign(x)*.738))
    for j in range(6):
        z = .136*(j-2.5)
        box(s,(0,.844,z),(2*half+s.r.uniform(-.015,.015),.074,.131))
        for x in (-half+.181,half-.181):
            rod(s,[(x,.875,z),(x,.887,z)],.014)
        if low_shelf and 0<j<5:
            box(s,(0,.193,z),(2*half-.16,.049,.132))
    if not low_shelf:
        box(s,(0,.171,0),(2*half-.19,.106,.077))


def merchant_scales():
    s = Piece(935)
    trestle(s,1.018)
    s.lathe([(.003,.879),(.116,.879),(.126,.895),(.088,.929),(.048,.933),
             (.025,.989),(.018,1.486),(.034,1.507),(.007,1.561)],IRON,.51,24)
    rod(s,[(-.691,1.419,0),(0,1.492,0),(.691,1.565,0)],.026)
    rod(s,[(0,1.492,-.062),(0,1.492,.062)],.044,IRON,BRASS)
    for side in BOTH:
        x,y = side*.637,1.492+side*.067
        arc(s,A(x,y-.025,0),.032,.007)
        base = A(x,y-.424,0)
        s.lathe([(.001,0),(.071,.008),(.132,.034),(.161,.067),(.162,.078),
                 (.153,.078),(.128,.043),(.054,.015),(.001,.01)],IRON,BRASS,32,base)
        for a in np.arange(3)*2*np.pi/3:
            v = A(np.cos(a),0,np.sin(a))
            rod(s,[base+.154*v+.072*UP,(x,y-.051,0)],.005,IRON,.67,5)
            arc(s,base+.153*v+.076*UP,.012,.005,u=v)
    for j in range(6):
        h = .112 - .011*j
        s.lathe([(.001,0),(.057,0),(.056,.018),(.046,.063),(.023,.068),
                 (.021,.087),(.034,.092),(.032,.105),(.001,.11)],
                IRON,BRASS*.71,16,(.862-.128*j,.883,.266),R=np.eye(3)*h/.11)
    return s


def drape(s, path, width, tone, stripe):
    # The selvedges and narrow woven stripes follow the folds down to the hem.
    n,m = 61,len(path)
    a = np.linspace(-.5,.5,n)
    p = np.zeros((m,n,3))
    t = np.linspace(0,1,m)
    for i,(y,z) in enumerate(path):
        fold = np.sin(a*31+t[i])+.47*np.sin(a*59-.8*t[i])
        p[i,:,0] = a*width
        p[i,:,1] = y + .005*fold + .011*np.sin(17*a)*t[i]**4
        p[i,:,2] = z + .017*fold*t[i]
    uv = np.stack(np.meshgrid(a*width,t),2)
    color = np.tile(tone,(m,n,1))
    color[:,[1,3,15,29,31,45,57,59]] = stripe
    color[-2] *= .71
    j = (np.arange(m-1)[:,None]*n+np.arange(n-1)).ravel()
    f = np.r_[np.c_[j,j+n,j+1],np.c_[j+1,j+n,j+n+1]]
    for face in (f,f[:,::-1]):
        s.add(p.reshape(-1,3),uv.reshape(-1,2),face,CLOTH,color.reshape(-1,3))


def cloth_rack():
    s = Piece(936)
    for side in BOTH:
        x = side*.753
        for sign in BOTH:
            box(s,(x,.896,sign*.283),(.103,1.873,.109),R=turn(X,-sign*.282))
        box(s,(x,.227,0),(.107,.097,1.056))
        rod(s,[(x,1.711,-.114),(x,1.711,.126)],.04)
    box(s,(0,.198,-.411),(1.736,.109,.097))
    for j,tone in enumerate((CREAM,GOLD,BLUE,RED)):
        y = .474 + .364*j
        z = .682-.297*y
        rod(s,[(-.955,y,z),(.955,y,z)],.058,WOOD,OAK,12)
        radius = .156-.009*j
        prof = [(.03,-.655),(radius,-.655),(radius,.655),(.03,.655)]
        s.lathe(prof,CLOTH,tone,38,(0,y,z),turn(Z,-np.pi/2),dent=.004)
        for side in BOTH:
            box(s,(side*.744,y-.058,z-.042),(.089,.066,.314))
            t = np.linspace(0,8*np.pi,132)
            r = np.linspace(.034,radius,len(t))
            path = np.stack((np.full(len(t),side*.658),y+r*np.sin(t),z+r*np.cos(t)),1)
            rod(s,path,.007,CLOTH,tone*.55,5)
    path = [(.969,.401),(.963,.492),(.914,.578),(.814,.613),(.69,.653),
            (.565,.711),(.465,.72),(.244,.736),(.059,.761)]
    drape(s,path,.563,BLUE,CREAM*.67)
    return s


def loaf(s, p, size, angle, pale):
    # Ellipsoidal bloomers scored across the flour-dusted top.
    r = heading(angle)
    a,b,c = size
    t = np.linspace(-1.32,np.pi/2-.01,17)
    q = np.linspace(0,2*np.pi,25)
    u,v = np.meshgrid(q,t)
    d = np.stack((np.cos(u)*np.cos(v),np.sin(v),np.sin(u)*np.cos(v)),2)
    verts = ((d*size).reshape(-1,3) @ r.T) + p
    k = (np.arange(len(t)-1)[:,None]*len(q)+np.arange(len(q)-1)).ravel()
    f = np.r_[np.c_[k,k+25,k+1],np.c_[k+1,k+25,k+26]]
    tone = A(.85,.59,.31) if pale else A(.77,.355,.095)
    shade = (.77+.29*np.sin(v)+s.r.uniform(-.064,.064,v.shape)).reshape(-1,1)
    s.add(verts,np.stack((u*.1,v*.1),2).reshape(-1,2),f,CLOTH,tone*shade)
    for x in (-.423,0,.423):
        z = np.linspace(-.57,.57,13)
        xx = x+.122*z
        path = np.stack((a*xx,b*np.sqrt(1-xx*xx-z*z),z*c),1)
        rod(s,path@r.T+p,.009,CLOTH,A(.38,.147,.035),5)


def bread_counter():
    s = Piece(937)
    trestle(s,1.123,True)
    drape(s,[(.892,-.411),(.896,-.12),(.894,.36),(.887,.428),(.809,.447),
             (.632,.452),(.493,.46)],1.21,RED,CREAM*.55)
    for j in range(3):
        x = (j-1)*.717
        basket(s,(x,.885,0),.324,.156)
        s.lathe([(.001,.938),(.277,.938),(.274,.967),(.001,.967)],WOOD,.53,24,(x,0,0))
        if j==0:
            for a in np.arange(3)*2*np.pi/3:
                loaf(s,A(x+.154*np.cos(a),1.055,.154*np.sin(a)),(.142,.098,.131),a,True)
            loaf(s,A(x,1.201,0),(.151,.111,.144),.34,True)
        elif j==1:
            for row in (0,1):
                for i in range(3-row):
                    loaf(s,A(x,1.04+row*.123,(i-1+.5*row)*.159),
                         (.236,.074,.082),s.r.uniform(-.11,.11),False)
        else:
            for i in range(7):
                a = i*np.pi/3
                v = .193 if i<6 else 0
                loaf(s,A(x+v*np.cos(a),1.042,v*np.sin(a)),(.102,.081,.093),a,False)
            for xoff in (-.115,.115):
                loaf(s,A(x+xoff,1.165,0),(.114,.077,.096),1.,True)
    return s


def jug(s,x,y,h,glaze):
    p = A(x,y,s.r.uniform(-.019,.039))
    outline = [(.002,0),(.202,0),(.215,.044),(.313,.251),(.346,.481),(.323,.633),
               (.251,.728),(.131,.811),(.138,.914),(.171,.96),(.168,1.),(.123,1.),
               (.112,.956),(.088,.811),(.208,.726),(.239,.628),(.002,.56)]
    s.lathe(np.array(outline)*h,CLOTH,glaze,34,p,dent=.011)
    for side in BOTH:
        path = [p+h*A(side*u,v,0) for u,v in ((.126,.941),(.294,.98),(.414,.877),(.394,.721),(.304,.59))]
        rod(s,path,.074*h,CLOTH,glaze)
    for level,radius in ((.625,.323),(.67,.298),(.915,.14)):
        arc(s,p+h*level*UP,h*radius,.011,slot=CLOTH,tone=glaze*1.41,v=Z)


def pottery_shelf():
    s = Piece(938)
    for x in (-.941,.941):
        for z in (-.23,.23):
            box(s,(x,.851,z),(.093,1.73,.094))
    for level in (.165,.816,1.392):
        for x in (-.941,.941):
            box(s,(x,level-.087,0),(.085,.072,.536))
        for z in (-.18,0,.18):
            box(s,(0,level-.029,z),(2.002,.058,.171))
        for z in (-.262,.262):
            box(s,(0,level+.009,z),(2.014,.108,.049))
            for x in (-.941,.941):
                stud(s,(x,level+.019,z+.026))
    for i in range(4):
        jug(s,(i-1.5)*.443,.165,.512,A(.561,.171,.083)*s.r.uniform(.73,1.09))
    for i in range(5):
        jug(s,(i-2)*.348,.816,.386,A(.199,.254,.074)*s.r.uniform(.65,1.08))
    for j in range(5):
        for k in range((3,2,5,4,2)[j]):
            s.lathe([(.001,0),(.074,0),(.078,.023),(.128,.059),(.153,.115),
                     (.138,.119),(.11,.065),(.062,.031),(.001,.031)],
                    WOOD,A(1.38,.899,.439)*s.r.uniform(.73,1.09),26,
                    ((j-2)*.354,1.392+k*.038,s.r.uniform(-.012,.012)))
    return s


MAKE = {fn.__name__:fn for fn in (threshold_kit,cellar_hatch,fire_buckets,merchant_scales,
                                    cloth_rack,bread_counter,pottery_shelf)}

if __name__ == '__main__':
    out = Path(sys.argv[1])
    out.mkdir(exist_ok=True,parents=True)
    for name in sys.argv[2:] or MAKE:
        MAKE[name]().save(out,name)
