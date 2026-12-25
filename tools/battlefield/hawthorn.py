"""Dense field boundaries and spreading bankside briars. Y up, hedge along Z.
python hawthorn.py OUT_DIR   (numpy, scipy, scikit-image)
"""
import os
import sys
import numpy as np
from skimage.measure import marching_cubes
from pieces import A, GRASS, Piece, fbm3, noise3, normals, sat, step, unit

UP = A(0,1,0)


def crowns(s, bush):
    """Merge leaning shoots and spreading side growth into one closed skin."""
    r = s.r
    spacing = .063 if bush else .091
    half = A(2.2,1.8,2.2) if bush else A(2,2.2,7.)
    axes = [np.arange(-h,h+spacing,spacing) for h in half]
    axes[1] += .76 if bush else 1.05
    coords = np.stack(np.meshgrid(*axes,indexing='ij'),-1)
    field = np.full(coords.shape[:-1],-5.)
    def lobe(center, radius):
        # Work only on the affected patch of the distance field.
        lo = np.maximum(0,np.floor((center-1.55*radius-coords[0,0,0])/spacing).astype(int))
        hi = np.ceil((center+1.55*radius-coords[0,0,0])/spacing).astype(int)
        box = tuple(slice(a,b) for a,b in zip(lo,hi))
        value = (1-np.linalg.norm((coords[box]-center)/radius,axis=-1))*min(radius)
        field[box] = np.maximum(field[box],value)

    if bush:
        stems = [A(0,0,0)] + [A(.86*np.cos(t),0,.68*np.sin(t))
                               for t in np.arange(8)*np.pi/4]
    else:
        stems = [A(r.uniform(-.14,.14),0,z) for z in np.linspace(-5.28,5.28,14)]
    for i,root in enumerate(stems):
        h = (1.39 if i==0 else r.uniform(.71,1.21)) if bush else r.uniform(1.58,2.36)
        w = r.uniform(.49,.65) if bush else r.uniform(.66,.86)
        p = root + A(r.uniform(-.07,.07),h*.49,r.uniform(-.09,.09))
        lobe(p,A(w,h*.48,w*.95))
        for j in range(6):
            angle = j*np.pi/3+r.normal(0,.22)
            direction = A(np.cos(angle),0,np.sin(angle))
            reach = r.uniform(.43,.8)*w
            tip = p+reach*direction+UP*h*r.uniform(-.22,.31)
            lobe(tip,A(w*.52,h*r.uniform(.19,.31),w*.49))
            if j%2==0:
                s.bar([root-.17*UP,root+.29*h*UP+direction*.13,tip],
                      .05,.046,up=(1,0,0),taper=(1.38,.24),rough=.005,sides=6,
                      square=2,tone=A(.48,.41,.31))
    active = np.abs(field)<.24
    field[active] += .197*fbm3(coords[active]*3.61,3,19)
    p,f,_,_ = marching_cubes(field,0,allow_degenerate=False)
    p = p.astype(float)*spacing+coords[0,0,0]
    a,b,c = p[f].transpose(1,0,2)
    if np.sum(np.cross(b-a,c-a)*a)<0:
        f = f[:,::-1]
    n = normals(p,f)
    # Dark undersides and golden-green new growth give the hedge mass at distance.
    light = .47+.38*step(.02,1.36 if bush else 2.,p[:,1])+.23*n[:,1]
    mottling = fbm3(p*2.2,4,73)
    leaf = A(.153,.226,.053) + mottling[:,None]*A(.135,.107,.038)
    colour = leaf * np.maximum(.24,light[:,None])
    s.add(p,p[:,[2,1]],f,GRASS,colour,N=n)
    return p,f,n


def bloom(s, bases, outward):
    """Five pale petals per flower, gathered in small uneven corymbs."""
    r = s.r
    center = np.repeat(bases+.109*outward,6,axis=0)
    count = len(center)
    center += r.normal(0,.028,center.shape)
    n = unit(np.repeat(outward,6,axis=0)+r.normal(0,.25,center.shape))
    a = unit(np.cross(n,r.normal(size=n.shape)))
    b = np.cross(n,a)
    angles = np.arange(10)*np.pi/5
    radii = np.tile([.021,.010],5)
    ring = (a[:,None]*np.cos(angles)[None,:,None]+b[:,None]*np.sin(angles)[None,:,None])
    p = np.concatenate([center[:,None],center[:,None]+ring*radii[None,:,None]+n[:,None]*.005],axis=1)
    j = np.arange(10)
    f = np.stack([j*0,j+1,(j+1)%10+1],1)+np.arange(count)[:,None,None]*11
    colour = np.tile(A(1.39,1.29,.93),(count,11,1))
    colour[:,0] = A(.97,.55,.11)
    s.add(p.reshape(-1,3),np.zeros((count*11,2)),f.reshape(-1,3),GRASS,
          colour.reshape(-1,3),N=np.repeat(n,11,axis=0))


def sprays(s,p,f,n,bush):
    """Sample the exposed surface by area. Each spray has five folded leaves."""
    r = s.r
    a,b,c = p[f].transpose(1,0,2)
    area = np.linalg.norm(np.cross(b-a,c-a),axis=1)
    area *= step(.03,.32,a[:,1])*(.68+.3*n[f[:,0],1])
    count = 990 if bush else 4580
    indices = f[r.choice(len(f),count,p=area/area.sum())]
    weights = r.dirichlet((1.,1.,1.),count)
    bases = (p[indices]*weights[...,None]).sum(1)
    out = unit((n[indices]*weights[...,None]).sum(1))
    light = .59+.36*step(.12,1.46,bases[:,1])+.26*out[:,1]
    tint = r.uniform(.76,1.3,count)*light
    pal = np.array([[.19,.30,.067],[.23,.305,.061],[.315,.37,.088],
                    [.152,.24,.063],[.34,.345,.073]])
    colours = pal[r.integers(len(pal),size=count)]*tint[:,None]
    root = np.repeat(bases-.013*out,5,0)
    normal = np.repeat(out,5,0)
    length = r.uniform(.078,.181,(len(root),1))
    direction = unit(normal*.89+UP*.21+r.normal(size=root.shape)*.68)
    side = unit(np.cross(direction,UP+r.normal(0,.29,root.shape)))
    mid = root+direction*.51*length
    lift = unit(np.cross(side,direction))
    tip = root+direction*length-UP*.013
    verts = np.stack([root,mid-side*length*.295,mid+lift*length*.086,
                      mid+side*length*.295,tip],1)
    faces = np.array([[0,1,2],[2,1,4],[0,2,3],[2,4,3]])+np.arange(len(root))[:,None,None]*5
    colour = np.repeat(colours,5,0)*r.uniform(.81,1.21,(len(root),1))
    c = colour[:,None]*A(.54,.92,1.09,.97,1.21)[None,:,None]
    shade = unit(.57*normal+.53*UP+.49*lift)
    s.add(verts.reshape(-1,3),np.zeros((len(root)*5,2)),faces.reshape(-1,3)[:,::-1],
          GRASS,c.reshape(-1,3),N=np.repeat(shade,5,0))
    buds = (noise3(bases*2.8,91)>.26)&(out[:,1]>-.2)&(r.random(count)<.15)
    bloom(s,bases[buds],out[buds])


def grow(bush):
    s = Piece(979 if bush else 978)
    sprays(s,*crowns(s,bush),bush)
    # Register a centred footprint and preserve the root line at y=0.
    points = np.concatenate([part[0] for part in s.parts])
    lo,hi = points.min(0),points.max(0)
    extent = A(3.,1.5,2.58) if bush else A(2.24,2.6,12.)
    scale = extent/(hi-lo)
    scale[1] = extent[1]/hi[1]
    for i,(p,n,u,c,f,k) in enumerate(s.parts):
        p = (p-.5*(lo+hi)*A(1,0,1))*scale
        if not bush:
            # Two lower, wind-sheared saddles interrupt the skyline.
            z = p[:,2]
            p[:,1] *= 1-.28*np.exp(-((z+4.1)/.98)**2)-.31*np.exp(-((z-3.98)/.91)**2)
        s.parts[i] = p,unit(n/scale),u,c,f,k
    return s


if __name__=='__main__':
    os.makedirs(sys.argv[1],exist_ok=True)
    for name in ('hawthorn','briar'):
        s = grow(name=='briar')
        p,n,u,c,f,k = s.save(sys.argv[1],name)
        assert all(np.isfinite(data).all() for data in (p,n,u,c))
        print(p.min(0),p.max(0))

