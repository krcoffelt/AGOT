"""Two small kitchen gardens for the inhabited side of the wall.
python -B tools/battlefield/crofts.py
Centred on ground level, metres Y up. No tree, wall or solid gameplay obstacle.
"""
from pathlib import Path
import struct
import zlib
import numpy as np
from pieces import Piece, A, STONE, WOOD, GRASS, unit, heading, noise3

X,Y,Z=np.eye(3)
TAU=2*np.pi
RIND=A(.827,.372,.047)
GREEN=A(.136,.302,.047)
SAGE=A(.25,.408,.171)
WILLOW=A(.573,.356,.196)
DIRT=A(.285,.173,.095)
ROOT=Path(__file__).resolve().parents[2]
DEST=ROOT/'unreal/Strand/Saved/Scenery/CroftDelivery'


def surface(s,p,c,slot=GRASS,flip=False):
    n,m=p.shape[:2]
    i=(np.arange(n-1)[:,None]*m+np.arange(m-1)).ravel()
    f=np.r_[np.c_[i,i+1,i+m],np.c_[i+1,i+m+1,i+m]]
    p=p.reshape(-1,3)
    uv=p[:,[0,2]]+p[:,1:2]*.5
    s.add(p,uv,f[:,::-1] if flip else f,slot,np.broadcast_to(c,(n,m,3)).reshape(-1,3))


def bed(s,at,along,width,length):
    """A broad mound with two planted ridges, a watering furrow and buried edges."""
    across=np.cross(Y,along)
    u,v=np.meshgrid(np.array([-1,-.874,-.661,-.401,0,.401,.661,.874,1]),
                    np.r_[-1,np.linspace(-.925,.925,16),1])
    mound=.117-.084*u*u+.047*np.sin(2*np.pi*u)**2
    height=mound-.209*(v**22+u**20)+.019*s.r.normal(size=u.shape)
    p=at+width*.5*u[...,None]*across+length*.5*v[...,None]*along+height[...,None]*Y
    p+=s.r.uniform(-.036,.036,p.shape)*A(1,0,1)
    soil=DIRT*(.91+.17*noise3(p*7)+.26*np.sin(2*np.pi*u)**2)[...,None]
    surface(s,p,soil,STONE,True)
    for _ in range(23):
        a=s.r.uniform(-.87,.87)
        b=s.r.uniform(-.88,.88)
        y=.11-.084*a*a+.047*np.sin(2*np.pi*a)**2
        q=at+width*.5*a*across+length*.5*b*along+Y*y
        # A scattering of clods and pale stones caught between the rows.
        theta=s.r.uniform(0,TAU)
        d=heading(theta)*s.r.uniform(.026,.061)
        pts=np.array([q-d[0],q+d[2],q+d[0],q-d[2],q+d[1]*.85])
        s.add(pts,pts[:,[0,2]],np.array([[0,1,4],[1,2,4],[2,3,4],[3,0,4]]),
              STONE,DIRT*s.r.uniform(.74,2.31))


def twig(s,path,d,tone=WILLOW,seg=.75,up=X):
    s.bar(path,d,d,WOOD,up=up,tone=tone,rough=d*.04,square=2,sides=5,
          seg=seg,taper=(1.07,.86))


def wattle(s,a,b,count):
    direction=unit(b-a)
    normal=np.cross(Y,direction)
    for i in range(count+1):
        q=a+(b-a)*i/count
        twig(s,[q-.125*Y,q+s.r.uniform(.381,.516)*Y+s.r.uniform(-.039,.039)*normal],
             s.r.uniform(.055,.077),WILLOW*s.r.uniform(.72,1.07))
    # Continuous alternating rods around the uprights, with cut ends.
    for j in range(6):
        t=np.linspace(-.045,count+.045,3*count+1)[:,None]
        q=a+(b-a)*t/count+(.035+j*.054+.015*np.sin(2*t))*Y
        q+=.055*np.cos(t*np.pi+j*np.pi)*normal
        a1=np.linspace(0,TAU,5)
        ring=np.cos(a1[:,None])*Y*.031+np.sin(a1[:,None])*normal*.025
        p=q[:,None]+ring[None]
        surface(s,p,WILLOW*s.r.uniform(.66,1.26),WOOD,True)


def blades(s,roots,angle,span,rise,width,tint,fold=.19):
    """One instanced batch of pointed leaves, folded into four faces each."""
    n=len(roots)
    radial=np.cos(angle)[:,None]*X+np.sin(angle)[:,None]*Z
    side=np.cross(Y,radial)*np.broadcast_to(width,(n,))[:,None]
    d=radial*np.broadcast_to(span,(n,))[:,None]+Y*np.broadcast_to(rise,(n,))[:,None]
    mid=roots+.53*d+Y*np.linalg.norm(d,axis=1)[:,None]*fold
    p=np.stack([roots,mid+side,mid+.36*np.linalg.norm(side,axis=1)[:,None]*Y,
                mid-side,roots+d],1)
    f=np.array([[0,1,2],[1,4,2],[0,2,3],[2,4,3]])+np.arange(n)[:,None,None]*5
    c=A(.47,.84,1.24,.76,1.06)[None,:,None]*np.broadcast_to(tint,(n,3))[:,None]
    c*=s.r.uniform(.72,1.33,(n,1,1))
    normal=unit(Y*1.1+radial*.75)
    s.add(p.reshape(-1,3),np.zeros((5*n,2)),f.reshape(-1,3)[:,::-1],GRASS,c.reshape(-1,3),
          N=np.repeat(normal,5,0))


def rosette(s,p,n,size,tint,kind):
    r=s.r
    t=np.linspace(0,1,n)
    a=r.uniform(0,TAU)+np.arange(n)*2.399963
    if kind=='leek':
        span=size*(.19+.42*t)*r.uniform(.7,1.16,n)
        rise=size*(1.49-.77*t)*r.uniform(.83,1.17,n)
        wide=size*.078
    elif kind=='vine':
        span=size*r.uniform(.61,1.1,n)
        rise=size*r.uniform(-.14,.427,n)
        wide=size*.262
    else:
        span=size*(.37+.63*t)
        rise=size*(1-.88*t)
        wide=size*(.182+.143*t)
    blades(s,np.tile(p,(n,1)),a,span,rise,wide,tint)


def crop(s,p,radius,tone,ribbed=False):
    a,v=np.meshgrid(np.linspace(0,TAU,17 if ribbed else 9),[-1.41,-.66,.07,.78,1.4])
    r=radius*np.cos(v)*(1+(.1 if ribbed else .046)*np.cos(8*a))
    y=radius*np.sin(v)*(.774 if ribbed else 1)
    q=p+np.stack([r*np.sin(a),y,r*np.cos(a)],2)
    surface(s,q,tone*(.86+.27*np.sin(v)+.102*np.cos(8*a))[...,None])
    if ribbed:
        twig(s,[p+Y*radius*.69,p+Y*radius*1.064+X*.037],.035,A(.251,.29,.071))


def beans(s,at,along,length,count):
    cross=np.cross(Y,along)
    for k in range(count):
        q=at+along*length*(k/(count-1)-.5)
        for sign in (-1,1):
            start=q+sign*cross*.386
            end=q+Y*s.r.uniform(1.545,1.647)-sign*cross*.082+along*sign*.023
            twig(s,[start-Y*.12,end],.039,WILLOW*s.r.uniform(.75,1.12),.62,along)
            # Paired leaves alternate along a spiral around the cane.
            t=np.linspace(.07,s.r.uniform(.72,.89),15)[:,None]
            a=t*TAU*3.6+k
            roots=start+t*(end-start)+.023*(np.cos(a)*cross+np.sin(a)*along)
            blades(s,roots,a[:,0],s.r.uniform(.157,.274,len(t)),
                   s.r.uniform(.015,.124,len(t)),.074,GREEN*s.r.uniform(.78,1.27))
            for h in [5,10]:
                cluster=roots[h]+sign*.027*cross
                twig(s,[cluster,cluster+.031*cross-.138*Y],.02,A(.396,.53,.081),up=along)
                crop(s,cluster,.034,A(1.2,.25,.095))
            rosette(s,start+.116*Y,9,.203,GREEN,'vine')
        # Lash the ridge joint with three hemp turns.
        a=np.linspace(0,TAU*3,27)
        path=q+np.cos(a[:,None])*X*.061+np.sin(a[:,None])*Z*.061+(1.304+a[:,None]*.004)*Y
        twig(s,path,.02,A(.839,.644,.376),.054,Y)
    twig(s,[at+Y*1.342-along*(length*.5+.18),
            at+Y*1.352+along*(length*.5+.18)],.049,seg=.65,up=cross)


def greens(s,q,along,length,count,leeks=False):
    cross=np.cross(Y,along)
    for side in (-1,1):
        for j in range(count):
            p=q+along*((j/(count-1)-.5)*length+.034*side)+cross*side*.273
            p+=Y*.124+s.r.uniform(-.031,.031,3)*A(1,0,1)
            if leeks:
                rosette(s,p,10,s.r.uniform(.24,.39),SAGE,'leek')
                crop(s,p,.063,A(.788,.729,.5))
            else:
                scale=s.r.uniform(.87,1.08)
                tint=SAGE*s.r.uniform(.73,1.08)
                rosette(s,p,12,.276*scale,tint,'cabbage')
                crop(s,p+.145*scale*Y,.122*scale,tint*A(1.55,1.32,1.21))


def squash(s,q,along,length,count):
    cross=np.cross(Y,along)
    for j in range(count):
        root=q+along*length*(j/(count-1)-.5)+Y*.135
        side=1 if j%2 else -1
        for off in [-.38,0,.38]:
            p=root+off*cross+s.r.uniform(-.13,.13)*along
            rosette(s,p,10,s.r.uniform(.273,.378),GREEN*s.r.uniform(.74,1.27),'vine')
        fruit=root+side*.204*cross+.125*Y
        crop(s,fruit,s.r.uniform(.163,.204),RIND*s.r.uniform(.72,1.24),True)
        if j%2:
            crop(s,root-side*.36*cross+.084*Y,.131,A(.647,.535,.136),True)


def herbs(s,origin,direction,n,tone):
    """A hand-wide strip of flowering herbs between a hurdle and the path."""
    for j in range(n):
        p=origin+direction*(j*.292+s.r.uniform(-.038,.038))
        p+=np.cross(Y,direction)*s.r.uniform(-.066,.066)
        rosette(s,p,9,.192,SAGE*.82,'leek')
        for k in range(2):
            top=p+Y*s.r.uniform(.246,.407)+direction*(k-.5)*.159
            twig(s,[p-.094*Y,top],.01,A(.31,.474,.085),up=direction)
            a=np.linspace(0,TAU,11)
            r=np.tile([.037,.056],6)[:11]
            flower=top+(np.cos(a)[:,None]*X+np.sin(a)[:,None]*Z)*r[:,None]
            flower+=Y*(r-.021)[:,None]+Z*.006
            verts=np.vstack([top,flower])
            i=np.arange(10)
            colors=np.broadcast_to(tone,(len(verts),3)).copy()
            colors[0]=A(1.31,.584,.032)
            colors[1::2]*=.74
            s.add(verts,np.zeros((len(verts),2)),np.c_[0*i,i+2,i+1],GRASS,colors)


def garden_a():
    s=Piece(1656)
    for x in (-2.173,0,2.173):
        bed(s,x*X,Z,1.612,4.046)
    greens(s,-2.173*X,Z,3.153,7)
    beans(s,Z*0,Z,3.09,5)
    greens(s,2.173*X,Z,3.231,11,True)
    herbs(s,A(1.402,.012,-2.056),X,6,A(1.33,.899,.292))
    herbs(s,A(-2.929,.028,1.992),X,6,A(1.13,1.04,.852))
    wattle(s,A(-3.22,0,-2.18),A(.97,0,-2.18),9)
    wattle(s,A(-3.21,0,-2.18),A(-3.21,0,.73),7)
    wattle(s,A(1.37,0,2.183),A(3.219,0,2.183),4)
    return s


def garden_b():
    s=Piece(1657)
    bed(s,-1.839*X,Z,2.46,4.036)
    beans(s,-1.839*X,Z,2.937,4)
    for side in (-1,1):
        for k in range(10):
            p=-1.839*X+Z*(k-4.5)*.356+X*(.851*side)+Y*.104
            rosette(s,p,8,.204,A(.322,.419,.119),'cabbage')
            crop(s,p+Y*.048,.061,A(.495,.133,.103))
    for z in (-1.098,1.098):
        bed(s,1.466*X+z*Z,X,1.714,3.454)
    squash(s,1.466*X-1.098*Z,X,2.658,5)
    greens(s,1.466*X+1.098*Z,X,2.63,6)
    herbs(s,A(.311,.035,1.943),X,10,A(1.37,.647,.123))
    herbs(s,A(-3.01,.016,-2.123),X,6,A(.635,.366,.897))
    wattle(s,A(.15,0,-2.217),A(3.298,0,-2.217),7)
    wattle(s,A(3.286,0,-2.217),A(3.286,0,1.055),7)
    wattle(s,A(-3.277,0,.27),A(-3.277,0,2.181),4)
    return s


def export():
    DEST.mkdir(parents=True,exist_ok=True)
    for make in (garden_a,garden_b):
        mesh=make()
        name=make.__name__
        p,n,u,c,f,k=mesh.save(str(DEST),name)
        assert all(np.isfinite(a).all() for a in (p,n,u,c))
        print(name,p.min(0).round(4),p.max(0).round(4),len(f))
        data=(DEST/(name+'.sprop')).read_bytes()
        v,t,m,length,size=struct.unpack('<5I',data[4:24])
        assert data[:4]==b'SPRP' and len(data)==48+size and t==len(f)
        body=zlib.decompress(data[48:])
        assert len(body)==length==20*v+12*t+8*m
        indices=np.frombuffer(body,'<i4',3*t,20*v).reshape(3,t).cumsum(1).T
        assert np.array_equal(indices,f) and indices.min()>=0 and indices.max()<v
        lo,hi=np.array(struct.unpack('<6f',data[24:48])).reshape(2,3)
        pts=np.frombuffer(body,'<u2',3*v).reshape(3,v).cumsum(1).astype('u2').T
        a,b,d=(lo+pts*(hi-lo)/65535)[indices].transpose(1,0,2)
        assert np.all(np.linalg.norm(np.cross(b-a,d-a),axis=1)>1e-10)
        assert set(k)=={STONE,WOOD,GRASS}
        assert t<16000 and np.all(np.abs(p)<[3.5,1.7,2.5])
        assert p[:,1].min()<-.10 and np.linalg.norm(n,axis=1).min()>.7


if __name__=='__main__':
    export()
