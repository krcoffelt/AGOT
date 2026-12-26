"""E08 slate and dressed stone, E21 timber galleries for PlanKeep.
Run python -B tools/battlefield/keep_details.py with numpy. Local metres, up Y.
"""
from pathlib import Path
import struct
import zlib
import numpy as np
from pieces import Piece, A, STONE, WOOD, IRON, heading, unit, noise3, step

OUT = Path(__file__).resolve().parents[2]/'unreal/Strand/Saved/Scenery/KeepDelivery'
TAU = np.pi*2
CREAM = A(1.32,1.21,1.04)
SHALE = A(.38,.425,.49)
Y = A(0,1,0)


def circle(n, ofs=0):
    for i in range(n):
        yield heading(TAU*(i+ofs)/n)


class Ward(Piece):
    def __init__(self, seed):
        super().__init__(seed)
        self.cuts = []
        for i in range(24):
            p = Piece(seed*100+i)
            p.block((0,0,0),(.52,.23,.3),wear=.026,fine=4,tone=1.)
            self.cuts.append(p.parts[0])

    def stone(self, rot, pos, size, tone=CREAM, curved=False):
        p,n,u,c,f,_ = self.cuts[self.r.integers(len(self.cuts))]
        scale = A(*size)/A(.52,.23,.3)
        p, n = p*scale, unit(n/scale)
        if curved:
            # Radial mortar joints instead of overlapping rectangular blocks.
            a = p[:,0]/pos[2]
            sn,cs = np.sin(a), np.cos(a)
            p[:,0],p[:,2] = sn*(p[:,2]+pos[2]),cs*(p[:,2]+pos[2])-pos[2]
            n[:,0],n[:,2] = cs*n[:,0]+sn*n[:,2],cs*n[:,2]-sn*n[:,0]
        self.add(p,u*4+self.r.random(2)*4,f,STONE,c*tone*self.r.uniform(.81,1.1),
                 N=n,R=rot,at=rot@pos)

    def band(self, y0, y1, radius, count, phase, thick=.55, gaps=0, tone=CREAM):
        r = radius-thick/2
        for k in range(count):
            a = TAU*(k+phase)/count
            half = np.pi*r/count-.006
            if gaps and k%(count//gaps)==0:
                for sign in (-1,1):
                    self.stone(heading(a), (sign*(half+.13)/2,(y0+y1)/2,r),
                               ((half-.13)/2,(y1-y0)/2-.005,thick/2),CREAM)
                continue
            self.stone(heading(a),(0,(y0+y1)/2,r+self.r.normal(0,.011)),
                       (half,(y1-y0)/2-.005,thick/2),tone,True)

    def timber(self, rot, start, end, width, depth, tone=.77, up=(0,0,1)):
        self.bar([rot@start,rot@end],width,depth,WOOD,up=rot@up,rough=.008,
                 tone=tone,sides=8,seg=.52,square=7)


def shaft(s, top):
    # Backing, retaining foot, three levels with deeply recessed arrow loops.
    s.bar([(0,-6,0),(0,top-.17,0)],9.13,9.13,STONE,up=(0,0,1),square=2,
          sides=56,seg=2,tone=A(.29,.26,.23))
    for i in range(9):
        s.band(-6+i*.6,-5.4+i*.6,5.345,23,i*.5,.87,tone=A(.94,.91,.83))
    for i in range(3):
        s.band(-.6+i*.44,-.16+i*.44,5.32-.108*i,29,i*.5,.79)
    base=.72
    for floor, sill in enumerate([4.,8.6,13.2][:3 if top>15 else 2]):
        n=round((sill-base)/.45)
        for i in range(n):
            s.band(base+(sill-base)*i/n,base+(sill-base)*(i+1)/n,5,
                   int(s.r.integers(29,38)),s.r.random(),tone=A(1.095,1.055,.98))
        for j in range(4):
            s.band(sill+j*.375,sill+(j+1)*.375,5,30 if j%2 else 24,
                   (.4*(floor%2)-3.)*(30 if j%2 else 24)/TAU, gaps=6,
                   tone=A(1.08,1.045,.975))
        for rot in circle(6,(.4*(floor%2)-3.)*6/TAU):
            s.stone(rot,(0,sill-.105,4.94),(.55,.125,.24))
            s.stone(rot,(0,sill+1.61,4.925),(.51,.14,.18))
            s.timber(rot,(0,sill-.02,4.62),(0,sill+1.55,4.62),.49,.09,.145)
        base=sill+1.5
    n=round((top-.55-base)/.46)
    for i in range(n):
        s.band(base+(top-.55-base)*i/n,base+(top-.55-base)*(i+1)/n,
               5,31+i%4,s.r.random(),tone=A(1.07,1.04,.98))
    for level in [6.54,11.42]:
        s.band(level,level+.23,5.135,25,.35,.42)
    for rot in circle(28):
        for dy,z,width,d in [(-1.1,4.965,.135,.176),(-.835,5,.168,.256),(-.61,5.045,.207,.333)]:
            s.stone(rot,(0,top+dy,z),(width,.151,d))
    s.band(top-.55,top-.21,5.34,28,.5,.92)
    s.band(top-.21,top,5.39,35,.33,.92)


def deck(s):
    s.bar([(0,14.76,0),(0,15,0)],9.52,9.52,WOOD,up=(0,0,1),square=2,sides=40,tone=.69)
    s.band(15,15.43,5.29,30,.5,.7)
    for rot in circle(14):
        for j in range(3):
            s.stone(rot,(0,15.61+.347*j,4.946),(.633,.17,.318),curved=True)
        s.stone(rot,(0,16.552,4.946),(.694,.093,.395),curved=True)
    # Timber hatch held down with two straps.
    for i in range(7):
        s.timber(np.eye(3),(-1.1+.19*i,15.036,-.84),(-1.1+.19*i,15.036,.84),
                 .19,.12,.78,(0,1,0))
    for z in (-.58,.58):
        s.bar([(-1.13,15.103,z),(.08,15.103,z)],.092,.037,IRON,rough=.002,tone=.43)


def gallery(s):
    # Octagonal timber hoarding, supported by diagonal oak knees.
    for rot in circle(8):
        for y,d in [(18.12,4.965),(19.11,4.992),(20.19,5.035)]:
            w=d*np.tan(np.pi/8)
            s.timber(rot,(-w,y,d),(w,y,d),.199,.29,.62)
        for x in (-1.965,-.678,.678,1.965):
            s.timber(rot,(x,18,4.94),(x,20.3,4.94),.175,.22,.87)
            for sign in (-1,1):
                if abs(x+sign*.423)<2:
                    s.timber(rot,(x,19.71,4.93),(x+sign*.45,20.16,4.93),.113,.135,.69)
        for x in np.linspace(-1.87,1.87,17):
            s.timber(rot,(x,18.17,4.896),(x,19.109,4.896),.218,.106,s.r.uniform(.74,1.21))
        for x in (-1.32,0,1.32):
            s.timber(rot,(x,19.2,4.885),(x,20.25,5.316),.145,.17,.83)
    s.lathe([(4.89,20.135),(5.83,20.135),(5.83,20.33),(.012,20.38)],
            WOOD,.46,8,R=heading(np.pi/8))
    s.lathe([(4.5,17.98),(5.36,17.98),(5.36,18.11),(.025,18.11)],
            WOOD,.55,8,R=heading(np.pi/8))


def slates(s):
    # A shallow bell-cast hipped roof. Split courses with staggered vertical
    # joints, overhanging chipped butts, mottled ochre lichen and lead hips.
    k=np.tan(np.pi/8)
    def height(r):
        return 20.34+.674*(5.4-r)+.215*max(0,r-4.19)**2
    def xyz(r,t):
        return A(r*k*t,height(r),r)
    for rot in circle(8):
        for row,r in enumerate(np.linspace(5.4,.27,20)):
            n=max(1,round(2*r*k/.363))
            joints=np.linspace(-1,1,n+1)
            joints[1:-1]+=s.r.uniform(-.39,.39,n-1)/n
            for left,right in zip(joints[:-1],joints[1:]):
                lo=r+s.r.uniform(-.013,.027)
                hi=max(.025,r-.327)
                a,b=xyz(lo,left),xyz(lo,right)
                c,d=xyz(hi,right),xyz(hi,left)
                lift=s.r.uniform(.022,.048)
                a+=Y*lift
                b+=Y*(lift+s.r.uniform(-.016,.016))
                c-=Y*.039
                d-=Y*.039
                chip=a*.874+b*.126+Y*.002-A(0,0,.032)
                upper=np.array([chip,b,c,d,a*.88+d*.12])
                lower=upper-Y*.067
                clr=s.r.choice([SHALE,A(.46,.45,.419),A(.34,.37,.455),A(.54,.487,.37)],
                               p=[.64,.19,.115,.055])*s.r.uniform(.69,1.25)
                faces=np.array([[0,1,2],[2,3,4],[0,2,4],
                                [5,6,0],[0,6,1],[9,5,0],[9,0,4],[9,4,3],[3,8,9],
                                [1,6,7],[1,7,2],[7,8,2],[2,8,3]])
                points=np.vstack([upper,lower])
                s.add(points,points[:,[0,2]]+s.r.random(2)*4,faces,STONE,
                      np.repeat([clr,clr*.52],5,axis=0),R=rot)
        path=[rot@(xyz(r,1)+Y*.043) for r in np.linspace(5.39,.04,15)]
        s.bar(path,.146,.136,STONE,tone=A(.54,.535,.51),square=2,seg=.25,rough=.01)
    s.lathe([(5.82,20.32),(5.82,20.538),(4.54,21.054),(.02,23.923)],
            STONE,SHALE*.57,8,R=heading(np.pi/8))
    s.lathe([(.32,23.74),(.24,23.92),(.155,24.015),(.095,24.04),
             (.091,24.23),(.144,24.255),(.123,24.34),(.058,24.42),(.009,24.93)],
            IRON,A(.81,.68,.51),16)


def stain(s):
    # Rain collects under string courses, along joints, and on the north face.
    stones=[p for p in s.parts if p[-1]==STONE]
    pos=np.vstack([p[0] for p in stones])
    x,y,z=pos.T
    wash=noise3(pos*A(1.45,.103,1.45),35)
    cloud=noise3(pos*.37,9)
    wet=step(2.9,-.2,y+cloud+wash)
    moss=step(.16,.68,wash*.47+cloud*.76-.038*z)
    shadow=sum(np.exp(-((y-h)/.29)**2) for h in [6.35,11.29,14.28 if y.max()<18 else 17.29])
    mult=(1+.165*wash+.23*cloud-.19*shadow)[:,None]
    mult*=1-.39*wet[:,None]
    patina=mult*(1-moss[:,None]*A(.285,.218,.38))
    start=0
    for i,p in enumerate(s.parts):
        if p[-1]!=STONE: continue
        s.parts[i]=(*p[:3],p[3]*patina[start:start+len(p[0])],*p[4:])
        start+=len(p[0])


def main():
    OUT.mkdir(exist_ok=True,parents=True)
    for name,seed,top in [('castle_tower_roof',722,18),('castle_tower_deck',744,15)]:
        s=Ward(seed)
        shaft(s,top)
        if top==18:
            gallery(s)
            slates(s)
        else:
            deck(s)
        stain(s)
        p,n,u,c,f,m=s.save(OUT,name)
        assert all(np.isfinite(a).all() for a in (p,n,u,c))
        assert f.min()>=0 and f.max()<len(p) and set(m)=={STONE,WOOD,IRON}
        print(p.min(0),p.max(0),np.linalg.norm(p[:,[0,2]],axis=1).max())
        raw=(OUT/(name+'.sprop')).read_bytes()
        nv,nf,slots,size,packed=struct.unpack_from('<5I',raw,4)
        assert raw[:4]==b'SPRP' and (nv,nf,slots)==(len(p),len(f),3)
        data=zlib.decompress(raw[48:])
        assert packed==len(raw)-48 and len(data)==size==20*nv+nf*12+slots*8
        idx=np.frombuffer(data,'<i4',nf*3,nv*20).reshape(3,nf).T.cumsum(0)
        assert np.array_equal(idx,f)


if __name__=='__main__':
    main()
