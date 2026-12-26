"""Castle Street's approach. Build in metres, Y up, +Z downhill.
The stone beds match Plan::Apron in StrandPlanGround.h.
"""
from pathlib import Path
import sys
import numpy as np
from pieces import A, Piece, STONE, rock, turn, noise3

X,Y,Z=np.eye(3)
RIDE, DROP, N=1.12,.13,15
TILT=turn(X,np.arctan(DROP/RIDE))
LIME=A(1.06,1.027,.963)
GREY=A(.79,.815,.811)

def apron():
    s=Piece(2604)
    # Alternating headers and wide sandstone flags. The pedestrian edges
    # have actual nosings on the steps. A carriage can use the middle.
    def course(lo,hi,y,z,d,sloped,tone):
        n=max(2,round((hi-lo)/s.r.uniform(.65,1.04)))
        seams=np.linspace(lo,hi,n+1)
        seams[1:-1]+=s.r.uniform(-.146,.146,n-1)
        for a,b in zip(seams,seams[1:]):
            tint=tone*s.r.uniform(.82,1.064)
            sag=s.r.uniform(.001,.007)
            s.block(((a+b)/2,y-.138+s.r.uniform(-.003,.003),z),
                    ((b-a)/2-.003,.139,d/2-.003),TILT if sloped else np.eye(3),
                    wear=.013,fine=5,tone=tint,sag=sag,skip=((1,-1),))
    for i in range(N):
        z=(i+.5)*RIDE
        for side in (-1,1):
            a,b=sorted([side*1.67,side*5.92])
            course(a,b,.032-i*DROP,z+.318,.486,False,LIME)
            course(a,b,.032-i*DROP,z-.241,.635,False,LIME*.96)
        for k in range(3):
            f=z+(k-1)*RIDE/3
            course(-1.67,1.67,.039-f*DROP/RIDE,f,RIDE/3+.003,True,LIME*.87)
    # Landing at the head of the steps. Keep clear of both door leaves.
    for i in range(13):
        width=5.88-max(0,i-5)*.41
        course(-width,width,.032,-(i+.5)*.74,.74,False,LIME*.98)
    for j,(p,n,uv,c,f,k) in enumerate(s.parts):
        across=np.abs(p[:,0])
        rut=np.exp(-((across-.86)/.21)**2)
        p[:,1]-=.013*rut
        patina=1+.109*noise3(p*2.6,43)+.055*noise3(p*13,75)-.12*rut
        patina-=np.clip(across-4.76,0,1)*.17
        s.parts[j]=p,n,uv,c*patina[:,None],f,k
    return s

def crag(seed):
    s=Piece(seed)
    # A weathered limestone ledge with irregular bedding and two scree fans.
    for j in range(3):
        for i in range(6):
            size=s.r.uniform(.75,1.34)
            x=(i-2.5)*1.21+s.r.uniform(-.23,.23)
            z=j*.79-1.19+s.r.uniform(-.31,.31)
            y=.54-.35*j+.16*np.cos(x*1.5)+s.r.uniform(-.21,.19)
            k=rock(seed+i+13*j,size,.84,18)
            s.join(k,turn(Y,s.r.uniform(-.56,.56)),(x,y,z))
    for i in range(33):
        size=s.r.uniform(.085,.39)
        s.join(rock(seed*10+i,size,.67,7),turn(Y,i), (s.r.uniform(-3.5,3.5),.075,s.r.uniform(.75,1.61)))
    for j,(p,n,uv,c,f,k) in enumerate(s.parts):
        fleck=noise3(p*1.56,17)
        patina=np.clip(.79+.22*p[:,1]+.113*fleck,.47,1.17)
        s.parts[j]=p,n,uv,c*GREY*patina[:,None],f,k
    return s

if __name__=='__main__':
    path=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[2]/'unreal/Strand/Saved/Scenery/AscentDelivery'
    path.mkdir(exist_ok=True,parents=True)
    for name,s in [('keep_apron',apron()),('keep_scarp_a',crag(61)),('keep_scarp_b',crag(98))]:
        p,n,u,c,f,m=s.save(path,name)
        assert f.min()>=0 and f.max()<len(p)
        assert all(np.isfinite(x).all() for x in (p,n,u,c))
        print(p.min(0).round(3),p.max(0).round(3))
