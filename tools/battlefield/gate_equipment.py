"""P04 and P13. Run python -B tools/battlefield/gate_equipment.py OUTPUT_DIR.
The siege engine faces -Z. Keep the local origin on its swivel axis and the
loaded shaft at y=1.535, z=.70 to -1.82. The independent flying bolt is unchanged.
"""
from pathlib import Path
import sys
import numpy as np
from pieces import Piece, A, IRON, WOOD, CLOTH, normals, turn

TAU = np.pi*2
X,Y,Z = np.eye(3)
BLACK = A(.36,.32,.295)
STEEL = A(.74,.704,.66)
OAK = A(1.04,.835,.634)
HEMP = A(.75,.535,.317)
AXLE = turn(Z,-np.pi/2)


def metal(s,a,b,w,h=None,t=BLACK,up=Y,sides=10):
    s.bar([a,b],w,h or w,IRON,up=up,square=5 if h else 2,sides=sides,
          rough=.0007,tone=t,seg=.22)


def rivet(s,c,d,r=.017):
    d=A(*d)
    s.bar([c-.004*d,c+r*.74*d],r*2,r*2,IRON,up=Z if abs(d[1])>.8 else Y,
          taper=(1,.71),sides=7,square=2,rough=.0006,tone=STEEL)


def winding(s,c,r,turns,gauge):
    a=np.linspace(0,TAU*turns,turns*24+1)
    path=c+np.stack([(a/TAU-turns/2)*gauge,np.cos(a)*r,np.sin(a)*r],1)
    s.bar(path,gauge,gauge,CLOTH,up=X,sides=6,seg=r*.24,rough=.00045,
          tone=HEMP,square=2)


def beam():
    s=Piece(415)
    s.bar([(-3.68,.2,0),(3.68,.2,0)],.419,.392,WOOD,sides=32,seg=.048,
          rough=.017,tone=A(1.27,1.045,.802),square=9)
    # Knock out short splinters along the arrises. Fade towards weathered end grain.
    for k,(p,n,u,c,f,slot) in enumerate(s.parts):
        x,y,z=p.T.copy()
        for loc,side in [(-3.55,1),(-2.23,-1),(-.56,1),(1.41,-1),(3.49,1)]:
            hit=np.exp(-((x-loc)/.113)**2)*np.clip((side*(y-.20)-.129)*15,0,1)
            p[:,1]-=side*.032*hit
            p[:,2]*=1-.155*hit
        c=c*(1-.33*np.clip((abs(x)-3.15)*2,0,1))[:,None]
        s.parts[k]=(p,normals(p,f),u,c,f,slot)
    for x in (-2.49,0,2.49):
        metal(s,(x-.104,.20,0),(x+.104,.20,0),.457,.439)
        for dx in (-.087,.087):
            metal(s,(x+dx-.009,.20,0),(x+dx+.009,.20,0),.469,.447,STEEL)
        for sign in (-1,1):
            for y in (.087,.20,.313):
                rivet(s,A(x,y,sign*.228),Z*sign,.019)
        if not x: continue
        # A through-pin and ferrule seat the forged eye in the iron collar.
        metal(s,(x,.374,0),(x,.442,0),.079,up=Z)
        metal(s,(x,.414,0),(x,.431,0),.125,up=Z,t=STEEL)
        a=np.linspace(0,TAU,41)
        path=np.stack([x+.107*np.sin(a)*(1-.2*np.cos(a)),.509-.099*np.cos(a),
                       .019*np.sin(a)*np.sign(x)],1)
        s.bar(path,.034,.031,IRON,up=Z,sides=10,seg=.013,rough=.0012,
              tone=A(.65,.6,.54),square=2)
    return s


def engine():
    s=Piece(405)
    def wood(a,b,w,h,shade=.81,up=Y):
        s.bar([a,b],w,h,WOOD,up=up,tone=OAK*shade,rough=.006,sides=12,square=6)
    # Short carriage behind the stone parapet. Axle, wheels, iron shoes and
    # a rear magazine keep the lower parts clear of the forward masonry.
    for q in (-1,1):
        x=.58*q
        wood((x,.096,-.15),(x,.096,1.72),.205,.2)
        for z in (.02,1.53):
            metal(s,(x,.096,z-.052),(x,.096,z+.052),.224,.221)
            rivet(s,A(x,.205,z),Y)
        wood((x,.17,.17),(q*.095,1.025,0),.134,.155,.84,up=Z)
        wood((x,.172,1.25),(q*.085,.975,.079),.115,.143,.68,up=X)
        at=A(q*.83,.371,.31)
        s.lathe([(.305,-.055),(.355,-.055),(.355,.055),(.305,.055),(.305,-.055)],
                WOOD,OAK*.74,28,at,AXLE)
        s.lathe([(.35,-.061),(.372,-.056),(.372,.056),(.35,.061),(.35,-.061)],
                IRON,BLACK,36,at,AXLE)
        for a in np.arange(10)*TAU/10:
            radial=Y*np.cos(a)+Z*np.sin(a)
            wood(at,at+.325*radial,.046,.058,.82,up=X)
            rivet(s,at+.335*radial+q*X*.055,q*X,.013)
        metal(s,at-X*.11,at+X*.11,.182,t=BLACK,sides=14)
        metal(s,at+X*q*.106,at+X*q*.137,.111,t=STEEL,sides=8)
    for x in (-.583,.583):
        metal(s,(x,.13,.31),(x,.422,.31),.147,.132,up=X)
    metal(s,(-.83,.371,.31),(.83,.371,.31),.098)
    for z in (.05,1.45):
        wood((-.59,.101,z),(.59,.101,z),.179,.174)
    for j in range(6):
        x=(j-2.5)*.119
        s.bar([(x,.221,.435),(x,.221,1.70)],.058,.058,sides=8,rough=.002,tone=.74)
        s.bar([(x,.221,.51),(x,.221,.24)],.097,.053,IRON,sides=6,rough=.001,
              taper=(1,.04),tone=STEEL)
    for z in (.67,1.44):
        wood((-.594,.18,z),(.594,.18,z),.089,.069)
        for q in (-1,1):
            metal(s,(q*.372,.148,z),(q*.372,.304,z),.03,up=X)
        metal(s,(-.384,.284,z),(.384,.284,z),.072,.037)
    wood((0,.08,0),(0,1.15,0),.324,.35,.83,up=Z)
    for y,r,h in ((.22,.205,.08),(.862,.21,.078),(1.01,.235,.087),(1.102,.306,.136)):
        metal(s,(0,y,0),(0,y+h,0),r*2,up=Z,sides=20)
    for q in (-1,1):
        for y in (.26,.90):
            rivet(s,A(q*.205,y,0),q*X,.024)
    # Stock, guide groove and spring clamps.
    wood((0,1.36,-1.23),(0,1.36,1.755),.355,.245,1.06)
    for q in (-1,1):
        metal(s,(q*.062,1.488,-1.23),(q*.062,1.488,.78),.032,.037,STEEL)
    for z in (-1.145,-.805,-.01,.887,1.253,1.642):
        metal(s,(0,1.35,z-.046),(0,1.35,z+.046),.386,.276)
        for q in (-1,1):
            for y in (1.29,1.416):
                rivet(s,A(q*.193,y,z),q*X)
    # A laminated curved prod, tapered tips, reinforcing clips and twisted string.
    for q in (-1,1):
        t=np.linspace(0,1,21)
        def limb(u):
            return A(q*(.094+1.606*u),1.433+.047*u*u,-.99+.712*u**1.86)
        for lift,width,height,slot,tone in ((0,.189,.128,IRON,BLACK),
                                          (.069,.176,.022,WOOD,OAK*.73),
                                          (-.066,.18,.018,IRON,STEEL)):
            path=[limb(u)+Y*lift*(1-.52*u) for u in t]
            s.bar(path,width,height,slot,tone=tone,sides=10,seg=.055,
                  rough=.0016,taper=(1,.47),square=5)
        for u in (.134,.47,.79,.966):
            scale=1-.5*u
            metal(s,limb(u-.022),limb(u+.022),.225*scale,.211*scale,STEEL)
            rivet(s,limb(u)+Y*(.104*scale),Y,.015)
        a=limb(.982)
        b=A(0,1.534,.72)
        d=b-a
        side=np.cross(Y,d)/np.linalg.norm(np.cross(Y,d))
        for j in range(3):
            path=[a+d*u+.009*(Y*np.sin(TAU*(18*u+j/3))+side*np.cos(TAU*(18*u+j/3)))
                  for u in np.linspace(0,1,171)]
            s.bar(path,.014,.014,CLOTH,tone=HEMP*(.82+j*.16),square=2,
                  rough=.0004,seg=.015,sides=5)
        # Metal cheeks and diagonal stays below the bow.
        metal(s,(q*.15,1.274,-.05),(q*.53,1.36,-.933),.046,.068)
        metal(s,(q*.15,1.226,-.99),(q*.43,1.369,-.954),.09,.087)
    # Windlass, pawl and opposed removable cranks.
    metal(s,(-.37,1.49,1.433),(.37,1.49,1.433),.094)
    for q in (-1,1):
        x=q*.168
        metal(s,(x,1.327,1.432),(x,1.532,1.432),.118,.091,up=X)
        hub=A(.245*q,1.49,1.433)
        metal(s,hub-X*.024,hub+X*.024,.247,sides=20)
        for angle in TAU*np.arange(15)/15:
            d=Y*np.cos(angle)+Z*np.sin(angle)
            metal(s,hub+.11*d,hub+.142*d+.017*np.cross(X,d),.048,.034,STEEL,up=X,sides=6)
        metal(s,(q*.238,1.348,1.191),(q*.238,1.46,1.31),.036,.049)
        metal(s,(q*.16,1.348,1.191),(q*.272,1.348,1.191),.055)
        c=A(q*.345,1.49,1.433)
        end=c+q*A(0,.207,.162)
        metal(s,c,end,.057,.048,STEEL,up=X)
        wood(end,end+q*X*.178,.062,.062,1.12)
        metal(s,end+q*X*.166,end+q*X*.19,.077)
    winding(s,A(0,1.49,1.433),.076,10,.024)
    metal(s,(0,1.461,.729),(0,1.551,.729),.107,.065,up=X)
    for q in (-1,1):
        s.bar([(q*.064,1.551,.72),(q*.062,1.569,1.441)],.022,.022,CLOTH,
              tone=HEMP,sides=7,square=2,rough=.0006)
    s.bar([(0,1.535,.7),(0,1.535,-1.5)],.045,.045,square=2,sides=8,tone=1.1,rough=.001)
    s.bar([(0,1.535,-1.48),(0,1.535,-1.82)],.1,.035,IRON,sides=6,
          square=1.4,taper=(1.,.05),tone=.55,rough=.0007)
    return s


if __name__ == '__main__':
    out = Path(sys.argv[1])
    out.mkdir(parents=True,exist_ok=True)
    for name,make in [('siege_beam',beam),('siege_engine',engine)]:
        mesh=make()
        old=np.fromfile(Path(__file__).resolve().parents[2]/'unreal/Strand/Art/Town'/(name+'.sprop'),
                        dtype='<f',offset=24,count=6).reshape(2,3)
        pts=np.concatenate([part[0] for part in mesh.parts])
        print(name,pts.min(0),pts.max(0),flush=True)
        assert np.isfinite(pts).all() and (pts>=old[0]-.00001).all() and (pts<=old[1]+.00001).all()
        mesh.save(str(out),name)
