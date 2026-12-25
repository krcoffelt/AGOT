"""A roadside broadleaf bent by a prevailing wind towards local +X.
python wind_tree.py OUTPUT_DIR. The root flare is at the origin, metres Y up.
"""
import os
import sys
import numpy as np
from scipy.interpolate import PchipInterpolator

from clutter import grid
from pieces import A, WOOD, GRASS, Piece, fbm3, noise3, normals, unit
from valley_trees import UP, SMALL, radial, bough
from dooryard import foliage

WIND = A(1,0,0)
BARK = A(.65,.572,.467)
GREEN = A(.173,.294,.055)


def limb(s, path, radii):
    """Sweep a fluted, slowly turning bark profile along a crooked centreline."""
    path = np.asarray(path)
    dist = np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
    thick = radii[0] > .21
    count = int(dist[-1]/(.038 if thick else .063))+3
    v = np.linspace(0,dist[-1],count)
    p = PchipInterpolator(dist,path)(v)
    radius = PchipInterpolator(dist,radii)(v)
    tangent = unit(np.gradient(p,axis=0))
    side = np.empty_like(p)
    side[0] = unit(np.cross(tangent[0],A(.17,.3,1)))
    for i in range(1,count):
        side[i] = unit(side[i-1]-tangent[i]*np.dot(side[i-1],tangent[i]))
    up = np.cross(tangent,side)
    a = np.linspace(0,2*np.pi,65 if thick else 25)
    phase = a[None,:]+.175*v[:,None]+s.r.uniform(0,5)
    out = side[:,None]*np.cos(phase)[...,None]+up[:,None]*np.sin(phase)[...,None]
    q = np.stack(np.broadcast_arrays(np.cos(a)*6,np.sin(a)*6,v[:,None]*1.72),2)
    q += s.r.random(3)*45
    groove = fbm3(q,3,128)
    ridges = .077*np.cos(5*phase)+.036*np.cos(9*phase+.5)
    relief = 1+groove*.24+ridges
    xyz = p[:,None]+out*(radius[:,None]*relief)[...,None]
    colour = BARK*(.89+.48*groove+.21*noise3(q*3.7,64))[...,None]
    moss = np.clip(.15+fbm3(xyz*2.3,3,12)-xyz[...,1]*.093,0,.85)
    colour *= 1-moss[...,None]*A(.42,.075,.57)
    uv = np.stack(np.broadcast_arrays(v[:,None],a*radii[0]),2)
    s.add(xyz.reshape(-1,3),uv.reshape(-1,2),grid(count,len(a)),WOOD,colour.reshape(-1,3))
    # Close the cut at a snapped limb or pruned twig.
    rim = xyz[-1]
    j = np.arange(len(a)-1)
    s.add(np.vstack([rim,p[-1]]),np.vstack([np.stack([np.sin(a),np.cos(a)],1)*radius[-1],[0,0]]),
          np.c_[j,j+1,np.full(len(j),len(a))],WOOD,BARK*1.36)


def spray(s, at, size):
    """Flat interlocking lobes under overlapping sprays of individual leaves."""
    r = s.r
    d,f = SMALL
    grain = fbm3(d*2.6+r.uniform(0,100,3),3,52)
    puff = d*(.83+.54*grain[:,None])
    puff[:,0] += .34*d[:,1]
    puff[:,1] -= .21*d[:,0]**2
    p = at + puff*size
    tint = GREEN*r.uniform(.8,1.21)
    light = np.clip(.43+.27*d[:,1]+.4*grain,.15,.98)
    s.add(p,p[:,[0,1]],f,GRASS,tint*light[:,None])
    count = int(425*size[0]**1.6+88)
    triangles = p[f[r.integers(len(f),size=count)]]
    roots = (triangles*r.dirichlet([1,1,1],count)[:,:,None]).sum(1)
    outward = unit((roots-at)/(size*size))
    shade = .77+.24*outward[:,1:2]+.095*outward[:,0:1]
    foliage(s,roots,.166,tint*shade,.69*outward+.75*WIND+.18*UP)


def fan(s, path, radius, scale):
    """One main branch, splitting repeatedly into open wind-combed twigs."""
    r = s.r
    path = np.asarray(path,float)
    limb(s,path,np.linspace(radius,.024,len(path)))
    tip = path[-1]
    spray(s,tip,A(.99,.57,.74)*scale)
    for j in range(6):
        phi = j*2.399+r.uniform(-.25,.25)
        direction = radial(phi)
        joint = path[-2-j%2]
        point = tip+(direction*r.uniform(.57,1.03)+UP*r.uniform(-.39,.57))*scale
        mid = (joint+point)*.5+UP*r.uniform(-.06,.31)-WIND*.15
        bend = point-.27*WIND-.09*UP
        bough(s,[joint,mid,bend,point],r.uniform(.046,.085),.135)
        spray(s,point,A(.655,.382,.53)*scale*r.uniform(.71,1.18))
        for sign in (-1,1):
            end = point+scale*(direction*.44+UP*r.uniform(.09,.53)+WIND*.41+radial(phi+sign)*.23)
            elbow = .58*point+.42*end+UP*.12-WIND*.13
            bough(s,[bend,point,elbow,end],.022,.18)
            u = r.uniform(.17,1,(58,1))
            nodes = elbow+(end-elbow)*u
            foliage(s,nodes,.137,GREEN*r.uniform(.83,1.25),WIND+.24*UP)


def roadside():
    s = Piece(1369)
    r = s.r
    limb(s,[(0,-.42,0),(0,0,0),(-.17,.52,.1),(-.45,1.2,.06),(-.87,2.03,-.11),
            (-.82,2.72,-.03),(-.76,3.31,.12),(-.96,4.23,.06),(-.72,4.89,-.1),
            (-.43,5.45,-.17),(.12,6.08,-.25),(.37,6.56,-.22),(1.16,7.19,-.3)],
         [.44,.404,.328,.277,.267,.285,.188,.162,.158,.144,.113,.089,.042])
    for i in range(9):
        direction = radial(i*.698+r.uniform(-.2,.2))
        offset = radial(i*.698+1.57)*r.uniform(-.34,.34)
        elbow = direction*r.uniform(.48,.83)+UP*.108+offset*.51
        end = direction*r.uniform(1.09,1.79)+offset-UP*.124
        limb(s,[-.19*WIND+UP*r.uniform(.43,.82),direction*.33+.214*UP,
                elbow,.56*elbow+.44*end,end],[.171,.196,.118,.074,.025])
        bough(s,[elbow,elbow+direction*.21-offset*.4,end-offset*1.46],.112,.22)

    # The lowest fork sweeps down into clear space beneath the upper crown.
    limb(s,[(-.83,2.61,0),(-.44,3.08,.097),(.07,3.64,.09),(.37,4.16,.24),
            (.96,4.28,.36),(1.63,4.53,.31),(2.41,4.43,.21)],
         [.211,.186,.147,.113,.087,.055,.027])
    fans = [
        ([(.96,4.28,.36),(1.46,4.16,.5),(1.73,3.78,.77),(2.36,3.59,.86)],.071,.81),
        ([(1.63,4.53,.31),(2.12,4.73,.24),(2.61,4.77,0),(2.99,4.52,-.05)],.064,.67),
        ([(-.95,4.2,.06),(-1.38,4.74,.22),(-1.88,4.88,.29),(-2.54,5.16,.42)],.111,.67),
        ([(-.75,4.85,-.1),(-.15,4.92,.38),(.47,5.32,.75),(1.46,5.65,1.04),
          (2.17,5.54,1.39),(2.95,5.38,1.45)],.141,.97),
        ([(-.74,4.87,-.1),(-.49,5.18,-.96),(.24,5.31,-1.6),(1.26,5.56,-2.27)],.116,1.04),
        ([(-.48,5.44,-.17),(-.68,5.87,.02),(-.66,6.53,.42),(-1.25,6.78,.79),
          (-1.51,7.17,1.03)],.119,.86),
        ([(.12,6.08,-.25),(.67,6.38,-.26),(1.59,6.59,-.09),(2.44,6.8,.37),
          (3.18,6.92,.28)],.107,1.02),
        ([(.37,6.56,-.22),(.75,6.84,-1.25),(1.53,7.19,-1.68),(2.18,7.45,-2.)],.111,1.13),
        ([(-.42,5.43,-.14),(-1.06,5.96,-.94),(-1.33,6.54,-1.31),(-1.,6.97,-1.88)],.099,.99),
        ([(.14,6.12,-.23),(.22,6.51,.55),(.45,7.35,1.14),(1.05,7.72,1.82)],.105,1.14),
        ([(.37,6.56,-.22),(.22,7.06,-.17),(.52,7.84,-.06),(1.37,8.41,.16)],.132,1.02),
        ([(1.16,7.19,-.3),(1.73,7.18,-.26),(2.27,7.62,-.11),(2.91,7.7,-.21)],.087,.88)]
    for path,radius,scale in fans:
        fan(s,path,radius,scale)
    # Scars and old stubs interrupt the long clear bole.
    for start,d in [((-.86,2.1,-.07),(-.77,.53,.22)),((-.76,3.23,.1),(.58,.23,.25)),
                    ((-.92,4.01,.07),(-.07,.26,.45)),((.36,4.14,.24),(.63,.01,-.41))]:
        p,off = A(*start),A(*d)
        limb(s,[p,p+off*.45,p+off*.72-UP*.059,p+off],[.09,.069,.044,.025])
    return s


if __name__=='__main__':
    os.makedirs(sys.argv[1],exist_ok=True)
    s = roadside()
    p,n,u,c,f,k = s.save(sys.argv[1],'wind_tree')
    assert all(np.isfinite(a).all() for a in (p,n,u,c))
    print(p.min(0),p.max(0))

