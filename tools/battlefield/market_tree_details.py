"""T03 shade trees. Numpy, metres Y up. Run market_tree_details.py [output folder].
The +X spread is intentional. Preserve the StreetLife and MarketTrees transforms.
"""
import sys
from pathlib import Path

import numpy as np

from pieces import Piece, A, WOOD, GRASS, fbm3, noise3, unit
from olive import radial, UP

# Original root depth, foliage floor and top, x/z limits and maximum canopy radius.
LIMITS = {
    'shade_tree': (-.48818,5.13468,11.13770,-4.999,6.0151,-4.4591,4.7767,6.0169),
    'forked_tree': (-.36,2.86866,9.34416,-3.7513,5.0865,-3.7948,3.1759,5.2684)
}
TAU = np.pi*2


def bark(s, joints, radius, sides, step):
    """Fit a swept bark surface through each exact fork and let the ridges split."""
    knots = np.array(joints,float)
    tangent = np.gradient(knots,axis=0)
    sections,thickness = [],[]
    for i,(a,b) in enumerate(zip(knots,knots[1:])):
        t = np.linspace(0,1,max(2,round(np.linalg.norm(b-a)/step)),endpoint=False)[:,None]
        d = t*t*(3-2*t)
        sections.append((1-d)*a+d*b+t*(1-t)*((1-t)*tangent[i]-t*tangent[i+1]))
        thickness.append(radius[i]*(1-t)+radius[i+1]*t)
    path = np.vstack([*sections,knots[-1]])
    width = np.vstack([*thickness,[radius[-1]]])
    u = unit(np.gradient(path,axis=0))
    along = np.r_[0,np.linalg.norm(np.diff(path,axis=0),axis=1).cumsum()][:,None]
    e = np.empty_like(path)
    e[0] = unit(np.cross(u[0],A(.54,.23,.88)))
    for i in range(1,len(u)):
        e[i] = unit(e[i-1]-u[i]*np.dot(e[i-1],u[i]))
    v = np.cross(u,e)
    angle = np.linspace(0,TAU,sides+1)[None,:]
    bend = angle + .098*along + .034*np.sin(along*3.6) + s.r.uniform(0,TAU)
    ray = np.cos(bend)[...,None]*e[:,None]+np.sin(bend)[...,None]*v[:,None]
    q = np.stack(np.broadcast_arrays(6.4*np.sin(angle),6.4*np.cos(angle),along*2.26),-1)
    q += s.r.uniform(0,70,3)
    furrow = fbm3(q,3,44)
    rough = noise3(q*3.7,28)
    # Wide trunk furrows dissolve into shorter, offset fissures along the wood.
    crease = np.maximum(0,np.cos(17*angle+.89*along+furrow*3.7)-.28)
    flute = .064*np.sin(5*angle+along*.8)+.054*np.sin(8*angle-.68*along)
    relief = 1+flute+.19*furrow+.047*rough-.087*crease
    p = path[:,None]+ray*(width*relief)[...,None]
    lichens = np.clip((noise3(p*4,61)+rough*.26-.17)*1.9,0,1)
    colour = A(.654,.58,.536)*np.clip(.93+.58*furrow+.27*rough-.48*crease,.33,1.28)[...,None]
    colour += lichens[...,None]*A(.128,.172,.088)
    colour *= 1-np.clip(.54-p[...,1:2],0,.58)*A(.56,.25,.68)
    # The first wood UV axis follows the grain. Vary the circumferential
    # sampling and bend short runs near knots to break up long repeated stripes.
    tex = np.stack(np.broadcast_arrays(along*1.79+.084*furrow,
                   angle*radius[0]*1.52+.076*furrow+.022*rough),2)
    tex += s.r.random(2)*2
    w = sides+1
    a = (np.arange(len(path)-1)[:,None]*w+np.arange(sides)).ravel()
    caps = np.arange(1,sides-1)
    fan = np.c_[caps*0,caps,caps+1]
    f = np.r_[np.c_[a,a+1,a+w],np.c_[a+1,a+w+1,a+w],
              fan[:,::-1],fan+(len(path)-1)*w]
    s.add(p.reshape(-1,3),tex.reshape(-1,2),f,WOOD,colour.reshape(-1,3))
    return knots


def tubes(s, paths, radii, sides):
    """Batch the fine, tapering branches between nodes, including the terminal shoots."""
    p = np.array(paths)
    n,m,_ = p.shape
    axis = unit(p[:,-1]-p[:,0])
    x = unit(np.cross(axis,A(.14,.96,.24)))
    z = np.cross(axis,x)
    a = TAU*np.arange(sides)/sides
    section = np.cos(a)[None,:,None]*x[:,None]+np.sin(a)[None,:,None]*z[:,None]
    mesh = p[:,:,None]+section[:,None]*np.array(radii)[None,:,None,None]
    i = np.arange((m-1)*sides)
    j = (i+1)%sides+(i//sides)*sides
    f = np.r_[np.c_[i,j,i+sides],np.c_[j,j+sides,i+sides]]
    f = (f[None]+m*sides*np.arange(n)[:,None,None]).reshape(-1,3)
    coords = np.stack(np.broadcast_arrays(np.linspace(0,1,m)[:,None],a[None,:]*radii[0]),2)
    cols = A(.56,.462,.337)*s.r.uniform(.67,1.26,(n,1))
    s.add(mesh.reshape(-1,3),np.tile(coords.reshape(-1,2),(n,1)),f,WOOD,np.repeat(cols,m*sides,0))


def leaflets(s, shoots):
    """Cupped leaves in alternating pairs along each arched shoot. No filling shells."""
    r = s.r
    roots,elbows,tips = np.array(shoots).transpose(1,0,2)
    count = len(roots)
    axis = unit(tips-roots)
    side = unit(np.cross(axis,UP))
    vertical = unit(np.cross(side,axis))
    pairs = 6
    i = np.repeat(np.arange(count),pairs*2)
    n = len(i)
    t = np.tile(np.repeat(np.linspace(.095,.993,pairs),2),count)[:,None]
    t += r.uniform(-.012,.006,(n,1))
    p = roots[i]+(elbows[i]-roots[i])*np.minimum(2*t,1)+(tips[i]-elbows[i])*np.maximum(2*t-1,0)
    az = np.repeat(r.uniform(-1.25,1.25,(count*pairs,1)),2,0)+np.pi*(np.arange(n)%2)[:,None]
    radial_axis = side[i]*np.cos(az)+vertical[i]*np.sin(az)
    out = unit(radial_axis+axis[i]*(.24+t*.79)+r.normal(0,.176,(n,3)))
    cross = unit(np.cross(out,UP+r.normal(0,.34,(n,3))))
    length = r.uniform(.135,.235,(n,1))*(1.08-.18*t)
    d = length*out
    broad = length*r.uniform(.163,.251,(n,1))*cross
    # The visible tip has a shallow fold and a downward curl.
    mid = p+d*.48+UP*.011
    verts = np.stack([p,mid-broad,mid+.293*d-.675*broad,p+d-.024*UP,
                      mid+.293*d+.675*broad,mid+broad],1).reshape(-1,3)
    faces = (np.array([[0,5,1],[1,5,2],[2,5,4],[2,4,3]])+6*np.arange(n)[:,None,None]).reshape(-1,3)
    norm = unit(.38*radial_axis+.39*axis[i]+UP-.32*np.cross(out,cross))
    warmth = np.clip(.4+.45*noise3(p*1.8,31)[:,None]+r.normal(0,.149,(n,1)),0,1)
    light = np.clip(.41+.053*p[:,1:2]+.17*axis[i,1:2]+.18*t,.4,1.19)
    colour = (A(.069,.161,.037)*(1-warmth)+A(.32,.385,.094)*warmth)*light*r.uniform(.63,1.18,(n,1))
    col = colour[:,None]*np.array([.53,.86,1.045,1.19,.99,.89])[None,:,None]
    uv = np.tile([[0,.5],[.48,0],[.77,.12],[1,.5],[.77,.88],[.48,1]],(n,1))
    s.add(verts,uv,faces,GRASS,col.reshape(-1,3),N=np.repeat(norm,6,axis=0))


def branches(s,forked):
    r = s.r
    trunk = [(0,-.49,0),(0,0,0),(-.06,.51,.039),(-.16,1.17,.086),
             (-.203,1.79,-.029),(-.105,2.33,.011),(-.063,2.87,.068),(-.091,3.32,.098)]
    if forked:
        trunk = [(-.01,-.49,0),(0,0,0),(-.14,.51,.067),(-.37,1.17,.108),
                 (-.51,1.79,.026),(-.545,2.33,-.078),(-.41,2.84,.09),(-.35,3.27,.04)]
    girth = 1.15 if forked else 1.
    stem = bark(s,trunk,np.array([.357,.331,.251,.215,.207,.208,.227,.153])*girth,60,.05)
    for j in range(8):
        reach = radial(2.399*j)
        root = stem[2]*.8+reach*.064
        toe = radial(2.399*j+r.uniform(-.24,.24))*r.uniform(.74,1.08)
        bark(s,[root,reach*.204+.191*UP,reach*.387+.046*UP,toe*.75-.079*UP,toe-.181*UP],
             [.11,.158,.104,.048,.018],13,.13)
    west = bark(s,[stem[-2],(-.36,3.79,.13),(-.55,4.62,.21),(-.81,5.61,.29),
        (-.71,6.33,.24),(-.97,7.17,.41),(-.862,8.026,.39),(-.41,9.258,.26)],
        [.176,.151,.13,.114,.091,.077,.052,.022],22,.125)
    east = bark(s,[stem[-2],(.206,3.62,.05),(.429,4.36,-.16),(.492,5.22,-.14),
        (.836,6.13,-.36),(.829,6.99,-.475),(1.157,7.84,-.59),(1.64,8.76,-.48)],
        [.16,.147,.121,.109,.1,.079,.054,.021],22,.123)
    # Trailing shoots reach away from the main crown. Upright leaders fork
    # through the open middle rather than filling the lower sky gaps.
    main = [
        (west[1],(-1.16,4.29,.21),(-2.08,5.189,.32),(-3.63,5.47,.38)),
        (east[1],(1.06,4.22,.18),(2.84,5.15,.51),(4.18,5.69,.342)),
        (west[2],(-1.092,5.098,1.11),(-1.775,5.412,2.11),(-2.51,5.872,2.85)),
        (east[2],(1.051,4.946,-1.23),(1.477,5.81,-2.123),(2.15,6.216,-2.819)),
        (west[3],(-1.718,6.02,.231),(-2.597,6.557,-.28),(-3.253,7.55,-.495)),
        (west[4],(-.32,6.795,1.04),(.23,7.14,2.29),(.462,7.65,3.072)),
        (east[3],(1.451,6.15,-.05),(2.49,6.607,.241),(3.081,7.652,.688)),
        (east[4],(.165,6.834,-1.252),(-.615,7.73,-1.87),(-1.484,8.192,-2.408)),
        (west[4],(-1.513,7.164,1.038),(-1.568,8.348,1.544),(-1.728,8.864,1.989)),
        (east[4],(1.4,7.195,.46),(1.721,7.957,1.549),(1.76,8.522,1.82)),
        (west[5],(-.871,8.048,-.55),(-.689,8.974,-.749),(-.38,9.63,-1.086)),
        (east[5],(1.41,7.598,-1.28),(2.19,8.369,-1.633),(2.51,8.77,-1.773)),
        (west[6],(-.218,8.677,.823),(.103,9.31,.96),(.376,9.862,.773)),
        (east[5],(.398,7.859,-.307),(.553,8.789,-.391),(1.069,9.409,-.462)),
        (east[6],(1.78,8.216,-.439),(2.26,8.49,-.173),(2.594,8.934,.139)),
        (west[5],(-1.866,7.881,.133),(-2.217,8.307,-.373),(-2.584,8.684,-.813)),
        (west[2],(-.236,5.28,-.837),(-.889,6.011,-1.764),(-1.615,6.647,-2.848)),
        (east[3],(.55,5.804,.967),(1.395,6.469,1.646),(1.925,6.993,2.518))]
    forks,twigs,sprays = [],[],[]
    for j,(start,*nodes) in enumerate(main):
        if forked:
            nodes = [A(*node)+r.normal(0,.175,3)+A(.23,0,-.085) for node in nodes]
        path = [start]
        for v in nodes:
            path += [path[-1]*.56+np.array(v)*.44+r.normal(0,.102,3),np.array(v)]
        limb = bark(s,path,np.linspace(.108 if j<4 else .073,.018,len(path)),11,.238)
        for k in range(7 if forked else 6):
            theta = k*2.399+j*1.71+r.uniform(-.3,.3)
            a = limb[-1-k%4]
            d = radial(theta)*r.uniform(.56,1.19)+UP*r.uniform(.229,.857)
            if j<4:
                d += .281*unit(limb[-1]-start)
            b = a+d*.407+radial(theta+1.49)*r.uniform(-.17,.17)
            c = a+.71*d+UP*r.uniform(-.173,.139)
            top = a+d
            forks.append((a,b,c,top))
            for q in range(3):
                base = [top,c,b][q]
                bearing = theta+q*2.1
                end = base+radial(bearing)*r.uniform(.341,.766)+UP*r.uniform(.053,.457)
                middle = (base+end)*.5+radial(bearing+1.5)*r.uniform(-.09,.09)-UP*.046
                twigs.append((base,middle,end))
                for i in range(7):
                    t = (i+r.uniform(.12,1))/7
                    root = base+(middle-base)*min(1,2*t)+(end-middle)*max(0,2*t-1)
                    off = radial(bearing+i*2.399)*r.uniform(.284,.641)+UP*r.uniform(-.309,.44)
                    sprays.append((root,root+.49*off+UP*.075,root+off))
    tubes(s,forks,[.038,.030,.018,.009],6)
    tubes(s,twigs,[.017,.011,.005],4)
    tubes(s,sprays,[.009,.006,.001],3)
    leaflets(s,sprays)


def tree(name):
    forked = name=='forked_tree'
    s = Piece(489881 if forked else 489883)
    branches(s,forked)
    # Keep root centre and walk clearance. Apply the same continuous taper
    # to limbs, twigs and leaf attachments at every height.
    low,sill,high,left,right,back,front,radius = LIMITS[name]
    crown = s.parts[-1][0]
    x,y,z = crown.copy().T
    floor = min(part[0][:,1].min() for part in s.parts)
    for p,n,uv,c,f,slot in s.parts:
        p[:,1] = np.interp(p[:,1],[floor,0,y.min(),y.max()],[low,0,sill,high])
        strength = np.clip((p[:,1]-.32)/(sill-.32),0,1)
        strength = strength*strength*(3-2*strength)
        w = np.where(p[:,0]<0,left/x.min(),right/x.max())
        d = np.where(p[:,2]<0,back/z.min(),front/z.max())
        p[:,0] *= 1+strength*(w-1)
        p[:,2] *= 1+strength*(d-1)
        dist = np.linalg.norm(p[:,::2],axis=1)
        amount = np.maximum(0,dist-.91*radius)
        scale = 1-amount**2/np.maximum((amount+.09*radius)*dist,.0001)
        p[:,::2] *= scale[:,None]
        if slot==GRASS:
            # Keep all four triangles of each cupped leaf facing its lighting normal.
            a,b,d = p[f[::4]].transpose(1,0,2)
            flip = np.sum(np.cross(b-a,d-a)*n[f[::4,0]],axis=1)<0
            f[np.repeat(flip,4)] = f[np.repeat(flip,4),::-1]
    return s


if __name__=='__main__':
    out = Path(sys.argv[1]) if len(sys.argv)>1 else (
        Path(__file__).resolve().parents[2]/'unreal/Strand/Saved/Scenery/TreeDelivery')
    out.mkdir(parents=True,exist_ok=True)
    for name,bounds in LIMITS.items():
        p,n,uv,c,f,m = tree(name).save(out,name)
        leaves = p[f[m==GRASS].ravel()]
        assert f.min()>=0 and f.max()<len(p)
        assert all(np.isfinite(a).all() for a in (p,n,uv,c))
        assert leaves[:,1].min()>=bounds[1]-.0001 and abs(leaves[:,1].max()-bounds[2])<.0001
        assert np.linalg.norm(p[:,::2],axis=1).max()<=bounds[-1]
        print('Foliage',leaves.min(0).round(4),leaves.max(0).round(4))
