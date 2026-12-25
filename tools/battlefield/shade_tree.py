"""Upright shade tree for Tumbleton's streets. The origin is the root collar, Y up."""
from pathlib import Path
import sys

import numpy as np

from pieces import A, GRASS, WOOD, Piece, noise3, unit
from olive import bark, radial, UP


def woody(s, start, knots, radius, end, sides, divisions=4):
    """Interpolate an uneven branch between the specified forks, retaining each attachment."""
    pts=np.vstack([start,*knots])
    slopes=np.gradient(pts,axis=0)
    t=np.linspace(0,1,divisions,endpoint=False)[:,None]
    parts=[]
    for a,b,da,db in zip(pts,pts[1:],slopes,slopes[1:]):
        u=t*t*(3-2*t)
        jitter=s.r.normal(0,.012,(len(t),3))*np.sin(np.pi*t)
        parts.append((1-u)*a+u*b+t*(1-t)*((1-t)*da-t*db)+jitter)
    path=np.vstack([*parts,pts[-1]])
    r=np.linspace(radius,end,len(path))*(1+.055*np.sin(np.arange(len(path))*1.9))
    bark(s,path,r,sides,.57)
    return pts


def twigs(s, origins, ends):
    """Fine shoots carrying loose fans of broad, pointed leaflets in paired ranks."""
    r=s.r
    p=np.array(origins)
    d=np.array(ends)-p
    count=len(p)
    along=unit(d)
    across=unit(np.cross(along,UP))
    up=unit(np.cross(across,along))
    axis=np.stack([p,p+d*.53+up*.084,p+d],1)
    section=np.stack([across,-.5*across-.866*up,-.5*across+.866*up],1)
    tube=axis[:,:,None,:]+section[:,None,:,:]*np.array([.017,.009,.002])[None,:,None,None]
    a=np.arange(6)
    b=(a//3)*3+(a+1)%3
    faces=np.r_[np.c_[a,b,a+3],np.c_[b,b+3,a+3]]
    f=(faces+9*np.arange(count)[:,None,None]).reshape(-1,3)
    s.add(tube.reshape(-1,3),tube.reshape(-1,3)[:,:2],f,WOOD,A(.55,.44,.29))

    # Each pair emerges from the same node, rotated a little around the branch.
    pairs=7
    k=np.repeat(np.arange(count),2*pairs)
    n=len(k)
    t=np.tile(np.repeat(np.linspace(.16,.99,pairs),2),count)[:,None]
    t+=r.normal(0,.013,(n,1))
    joint=p[k]+d[k]*t+up[k]*.084*np.minimum(t/.53,(1-t)/.47)
    phase=np.repeat(r.uniform(-1.3,1.3,(count*pairs,1)),2,0)+np.pi*(np.arange(n)%2)[:,None]
    fan=across[k]*np.cos(phase)+up[k]*np.sin(phase)
    direction=unit(.86*fan+(.18+.62*t)*along[k]+r.normal(0,.13,(n,3)))
    side=unit(np.cross(direction,UP+r.normal(0,.44,(n,3))))
    length=r.uniform(.158,.265,(n,1))
    w=side*length*r.uniform(.18,.28,(n,1))
    axis=direction*length
    mid=joint+.48*axis+UP*.017
    v=np.stack([joint,mid-w,mid+.31*axis-.77*w,joint+axis-UP*.017,
                mid+.31*axis+.77*w,mid+w],1).reshape(-1,3)
    f=(np.array([[0,1,5],[1,2,5],[2,4,5],[2,3,4]])+6*np.arange(n)[:,None,None]).reshape(-1,3)
    # Keep normals in the upper hemisphere for the two-sided foliage material.
    norm=unit(.48*fan+.31*along[k]+UP+.28*np.cross(direction,side))
    exposed=np.clip(.39+joint[:,1:2]*.047+.24*along[k,1:2]+.14*t,.3,1.3)
    yellow=np.clip(.5+.53*noise3(joint*1.35,4)[:,None]+r.normal(0,.18,(n,1)),0,1)
    shade=A(.064,.134,.035)*(1-yellow)+A(.315,.365,.088)*yellow
    color=shade*exposed*r.uniform(.61,1.14,(n,1))
    c=(color[:,None,:]*np.array([.55,.84,1,1.18,1,.84])[None,:,None]).reshape(-1,3)
    s.add(v,np.tile([[0,.5],[.48,0],[.79,.1],[1,.5],[.79,.9],[.48,1]],(n,1)),
          f,GRASS,c,N=np.repeat(norm,6,axis=0))


def shade_tree():
    s=Piece(48988)
    r=s.r
    trunk=woody(s,(0,-.48,0),[(0,0,0),(-.09,.64,.05),(-.21,1.32,.025),
                              (-.16,2.14,-.045),(-.12,2.78,.06),(-.08,3.28,.1)],
                .31,.176,44,6)
    for i in range(7):
        d=radial(i*2.4)
        bark(s,[trunk[2],d*.2+UP*.16,d*.49+UP*.035,d*.85-UP*.12],[.12,.155,.08,.012],12)
    west=woody(s,trunk[-2],[(-.24,3.85,.17),(-.55,4.88,.21),(-.66,5.97,.32),
                             (-.86,7.09,.46),(-.57,8.04,.57),(-.16,9.35,.42)],.173,.049,21)
    east=woody(s,trunk[-2],[(.27,3.69,-.06),(.48,4.59,-.13),(.68,5.31,-.31),
                             (.77,6.4,-.43),(.64,7.28,-.6),(1.26,8.32,-.53)],.16,.052,21)
    # Lower lateral tiers leave open sky between the broad boughs and the high canopy.
    branches=[
        (west[1],[(-1.07,4.16,.07),(-1.71,4.76,.24),(-2.5,5.31,.35),(-3.75,5.58,.3)]),
        (east[1],[(1.15,4.48,.15),(2.17,4.98,.3),(3.37,5.45,.22),(4.24,6.05,.43)]),
        (west[2],[(-.94,5.21,1.04),(-1.33,5.35,2.02),(-1.8,5.96,3.11)]),
        (east[2],[(.71,4.97,-1.25),(.84,5.72,-2.1),(1.62,6.18,-3.1)]),
        (west[3],[(-1.61,6.37,.26),(-2.52,7.14,.09),(-2.89,8.05,-.23)]),
        (west[3],[(-.12,6.54,1.43),(.65,7.09,2.29),(.83,7.77,3.15)]),
        (east[3],[(1.48,6.39,-.18),(2.37,7.17,.28),(2.94,7.65,.54)]),
        (east[4],[(.12,7.17,-1.23),(-.85,7.99,-1.83),(-1.62,8.33,-2.01)]),
        (west[4],[(-1.46,7.76,1.05),(-1.64,8.48,1.5),(-1.43,9.08,1.9)]),
        (east[4],[(1.41,7.25,.47),(1.84,8.21,1.17),(1.62,8.82,1.69)]),
        (west[5],[(-.79,8.88,-.33),(-.56,9.38,-.99),(-.32,9.86,-1.06)]),
        (east[5],[(1.54,8.25,-1.04),(2.09,8.73,-1.65),(2.52,8.95,-1.82)]),
        (west[5],[(.06,8.62,1.14),(.43,9.48,1.29),(.41,10.02,.86)]),
        (east[5],[(.35,8.23,-.85),(.31,8.96,-.71),(.95,9.55,-.47)])]
    origins,ends=[],[]
    for index,(start,nodes) in enumerate(branches):
        branch=woody(s,start,nodes,.109 if index<4 else .078,.026,11,3)
        for i in range(6):
            base=branch[-1-i//(3 if index<8 else 2)]
            d=radial(i*2.4+index)*r.uniform(.51,1.07)+UP*r.uniform(.22,.78)
            if index<4: d+=unit(nodes[-1]-start)*.24
            fork=base+d*.45+radial(r.random()*6)*.135
            tip=base+d
            bark(s,[base,fork,tip],[.039,.024,.008],6)
            for j in range(13):
                t=r.uniform(.02,1.)
                p=fork*(1-t)+tip*t
                reach=radial(j*2.4+i)*r.uniform(.38,.85)+UP*r.uniform(-.26,.64)
                origins.append(p)
                ends.append(p+reach)
    twigs(s,origins,ends)
    return s


if __name__=='__main__':
    out=Path(sys.argv[1])
    out.mkdir(exist_ok=True,parents=True)
    shade_tree().save(out,'shade_tree')
