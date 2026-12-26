"""Curtain towers for the live survey. Y up, deck at 11 metres, +/-X meets the wall."""
from pathlib import Path
import numpy as np
from pieces import A, Piece, STONE, WOOD, IRON, heading, noise3, unit

TAU = 2*np.pi
UP = A(0,1,0)


def polar(a, radius, y):
    return A(np.sin(a)*radius, y, np.cos(a)*radius)


def dressed(s,a,r,y,w,h,d=.32,tone=1):
    s.block(polar(a,r-d/2,y),(w/2,h/2,d/2),heading(a),.022,4,
            tone=A(1,.965,.89)*tone*s.r.uniform(.83,1.12))


def rubble(s,rows):
    """Lay chipped, non-rectangular faces around a battered core in one batch.
    Two receding octagons behind each face give broken arrises and deep returns."""
    rng=s.r
    a,y,r,w,h,batter=np.array(rows).T[...,None]
    n=len(a)
    x=A(-.76,.79,1,1,.78,-.78,-1,-1)
    v=A(-1,-1,-.67,.69,1,1,.62,-.68)
    x=(x+rng.normal(0,.058,(n,8)))*w/2
    v=(v+rng.normal(0,.066,(n,8)))*h/2+x*rng.uniform(-.069,.069,(n,1))
    x=np.c_[x*.91,x,x*.98,np.zeros(n)]
    v=np.c_[v*.85,v,v*.97,np.zeros(n)]
    t=a+x/r
    shade=rng.normal(0,.019,(n,1))
    radius=r+shade-v*batter+np.repeat([0,-.041,-.34,.012],[8,8,8,1])+rng.normal(0,.011,t.shape)
    p=np.stack([radius*np.sin(t),y+v,radius*np.cos(t)],2)
    uv=np.stack([x,y+v],2)+rng.random((n,1,2))*4
    i=np.arange(8)
    j=(i+1)%8
    edge=np.r_[np.c_[i,i+8,j],np.c_[j,i+8,j+8]]
    f=np.r_[np.c_[i,j,i*0+24],edge,edge+8]
    f=(f[None]+25*np.arange(n)[:,None,None]).reshape(-1,3)
    warm=rng.uniform(-1,1,(n,1))
    tint=A(1,.966,.915)+warm*A(.035,.005,-.056)
    tint*=rng.uniform(.68,1.14,(n,1))
    rain=noise3(p*A(1.52,.15,1.52),13)
    mottling=noise3(p*.68,19)
    value=(1+.19*rain+.19*mottling)*np.repeat([1,.78,.37,1],[8,8,8,1])
    value*=1-.32*np.clip((2-y)/2,0,1)
    s.add(p.reshape(-1,3),uv.reshape(-1,2),f,STONE,(tint[:,None]*value[:,:,None]).reshape(-1,3))


def drum(s,roofed):
    # Leave through-wall sectors at +/- pi/2 free of decorative openings.
    rng=s.r
    holes=[]
    for side in [0,np.pi]:
        for a in [-.79,.79]:
            holes.append((side+a+rng.uniform(-.09,.09),3.15,1.83,.205))
        holes.append((side+(.13 if roofed else -.14),6.84,1.51,.152))
    if not roofed:
        holes.extend((a,8.32,1.15,.125) for a in [np.pi/2,3*np.pi/2])
    # Mortar backing under the stones, set back further at the arrow loops.
    s.lathe([(4.13,-8.02),(4.13,.2),(3.72,2.84),(3.72,10.99)],STONE,.37,72)
    rows=[]
    for low,high,count in [(-8,.2,13),(.2,2.84,5),(2.84,8.86,24),(8.86,10.98,8)]:
        heights=np.r_[0,rng.uniform(.67,1.28,count)].cumsum()
        heights=low+(high-low)*heights/heights[-1]
        for bottom,top in zip(heights,heights[1:]):
            y=(bottom+top)/2
            slope=.14 if .2<y<2.84 else 0
            r=3.95+np.clip((2.84-y)*.14,0,.37)
            width=1.22 if y<.2 else .84 if y<2.84 else rng.uniform(.43,.71)
            widths=np.r_[0,rng.uniform(.57,1.45,round(TAU*r/width))].cumsum()
            angles=widths*TAU/widths[-1]+rng.uniform(0,TAU)
            for left,right in zip(angles,angles[1:]):
                for center,sill,height,half in holes:
                    if bottom>=sill+height or top<=sill: continue
                    c=center+TAU*round(((left+right)/2-center)/TAU)
                    if left<c-(half+.13)/r: right=min(right,c-(half+.13)/r)
                    else: left=max(left,c+(half+.13)/r)
                if (right-left)*r>.12:
                    rows.append(((left+right)/2,y,r,(right-left)*r,top-bottom,slope))
    rubble(s,rows)
    for a,y,h,w in holes:
        s.block(polar(a,3.79,y+h/2),(w+.04,h/2+.05,.035),heading(a),.005,4,
                tone=.055,slot=IRON)
        for side in [-1,1]:
            for j in range(5):
                wide=rng.uniform(.27,.45)
                dressed(s,a+side*(w+wide/2)/4,4.064,y+h*(j+.5)/5,wide,h/5,.42,.86)
        dressed(s,a,4.15,y-.08,w*2+.82,.175,.52,1.11)
        dressed(s,a,4.08,y+h+.105,w*2+.69,.225,.48,.95)
        dressed(s,a,4.103,y+h+.32,.27,.22,.39,.72)
    for i in range(38):
        dressed(s,i*TAU/38,4.101,8.9,.67,.205,.35,1.08)


def beam(s,p,q,w,h=None,tone=.51):
    s.bar([p,q],w,h or w,up=(0,0,1) if np.linalg.norm((q-p)[::2])<.01 else UP,
          sides=8,rough=.006,seg=.57,square=7,tone=tone*s.r.uniform(.87,1.14))


def gallery(s):
    # Radial through-beams, knees bearing on the drip course, close-boarded rails.
    n=16
    s.lathe([(3.65,10.82),(4.31,10.82),(4.31,11),(.01,11)],WOOD,.43,64)
    s.lathe([(3.23,10.95),(3.23,13.59)],STONE,.44,40)
    rows=[]
    for k in range(8):
        for j in range(33):
            rows.append(((j+.5*(k%2))*TAU/33,11.16+.32*k,3.38,.64,.32,0))
    rubble(s,rows)
    for j in range(n):
        a=j*TAU/n
        b=a+TAU/n
        out=polar(a,1,0)
        dressed(s,a,4.13,8.692,.32,.244,.4,.87)
        beam(s,polar(a,3.78,10.725),polar(a,4.56,10.725),.225,.217)
        beam(s,polar(a,3.925,9.016),polar(a,4.406,10.705),.17,.172,.39)
        beam(s,polar(a,4.307,10.87),polar(a,4.307,13.43),.154,.161,.43)
        beam(s,polar(a,3.23,13.37),polar(a,4.69,13.48),.133,.18,.54)
        beam(s,polar((a+b)/2,3.21,13.37),polar((a+b)/2,4.67,13.48),.107,.15)
        for y,d in [(10.981,.148),(12.117,.105),(13.27,.197)]:
            beam(s,polar(a,4.30,y),polar(b,4.30,y),.167,d,.418)
        start,end=polar(a,4.293,0),polar(b,4.293,0)
        along=end-start
        # Join the boards between posts, each carrying its own grain direction.
        for k in range(9):
            base=start+(k+.5)/9*along+out*s.r.uniform(-.012,.012)
            s.bar([base+11.01*UP,base+12.109*UP],np.linalg.norm(along)/9-.004,.068,
                  up=polar((a+b)/2,1,0),sides=8,rough=.004,square=9,seg=.57,
                  tone=s.r.uniform(.45,.70))
        if j%3!=1:
            beam(s,start+12.78*UP,start+.27*along+13.27*UP,.086,.10,.38)
        for y in (11,12.12,13.26):
            s.bar([polar(a,4.36,y),polar(a,4.413,y)],.061,.061,IRON,rough=.001,
                  tone=.45,sides=6,square=2)


def slate(s):
    # Change slope continuously. The overhung eave flattens into a bell skirt.
    t=np.linspace(0,1,36)
    r=4.721-4.56*t
    y=13.555+3.74*(.474*t+.526*t**1.85)
    s.lathe(list(zip(r,y))+list(zip(r[::-1],y[::-1]-.103)),WOOD,.302,72)
    for k in range(len(t)-1):
        count=max(6,round(TAU*r[k]/.237))
        a=TAU*(np.arange(count)+s.r.random())/count
        outward=np.c_[np.sin(a),a*0,np.cos(a)]
        across=np.c_[np.cos(a),a*0,-np.sin(a)]
        rise=y[k+1]-y[k]
        run=r[k]-r[k+1]
        normal=unit(outward*rise+UP*run)
        center=outward*r[k]+UP*y[k]
        foot=center+normal*s.r.uniform(.02,.063,(count,1))
        head=center+1.26*(UP*rise-outward*run)
        w=TAU*r[k]/count*.488*across
        v=w*(r[k+1]/r[k])
        top=np.stack([foot-w,foot+w,head+v,head-v],1)
        p=np.concatenate([top,top-normal[:,None]*.036],1)
        faces=np.array([[0,1,2],[2,3,0],[4,5,1],[1,0,4],[4,0,3],[3,7,4],[1,5,6],[6,2,1]])
        f=(faces[None]+np.arange(count)[:,None,None]*8).reshape(-1,3)
        uv=np.stack([(p*across[:,None]).sum(2),p[:,:,1]],2)+s.r.random((count,1,2))
        tone=A(.298,.348,.43)*s.r.uniform(.77,1.27,(count,1))*s.r.uniform(.93,1.07,(count,3))
        s.add(p.reshape(-1,3),uv.reshape(-1,2),f,STONE,np.repeat(tone,8,0))
    s.lathe([(.81,16.55),(.81,16.59),(.695,16.65),(.156,17.35),
             (.105,17.39),(.128,17.42),(.012,18.12)],IRON,A(.38,.438,.52),32)


def open_deck(s):
    s.lathe([(3.59,10.69),(3.87,10.72),(3.87,11),(.001,11)],WOOD,.56,64)
    for i in range(24):
        a=TAU*i/24
        dressed(s,a,4.166,10.18,.333,.46,.41)
        dressed(s,a,4.297,10.46,.447,.211,.50)
        dressed(s,a,4.235,10.784,1.10,.45,.632)
        dressed(s,a,4.17,11.204,1.08,.425,.556)
    for i in range(12):
        a=TAU*i/12
        for j in range(3 if i!=7 else 1):
            dressed(s,a,4.16,11.595+.347*j,1.185,.354,.53)
        if i!=7:
            dressed(s,a,4.21,12.544,1.303,.169,.631,1.08)


def build(roofed,dest):
    s=Piece(307 if roofed else 308)
    drum(s,roofed)
    if roofed:
        gallery(s)
        slate(s)
    else:
        open_deck(s)
    p,n,uv,c,f,m=s.save(dest,'tower_a' if roofed else 'tower_b')
    print(p.min(0),p.max(0),flush=True)
    assert all(np.isfinite(q).all() for q in (p,n,uv,c))
    assert f.min()>=0 and f.max()<len(p)
    assert abs(p[:,1].max()-(18.12 if roofed else 12.65))<.05
    assert np.linalg.norm(p[:,::2],axis=1).max()<(4.83 if roofed else 4.48)


if __name__=='__main__':
    target=Path(__file__).resolve().parents[2]/'unreal/Strand/Saved/Scenery/WatchDelivery'
    target.mkdir(parents=True,exist_ok=True)
    for roofed in [True,False]:
        build(roofed,target)
