"""Bake two old olive trees for the town. Run python olive.py <out dir> [olive_a olive_b]."""
import sys
from pathlib import Path

import numpy as np

from pieces import A, GRASS, WOOD, Piece, noise3, unit

UP = A(0, 1, 0)
TAU = np.pi*2
FOLIAGE = np.array([
    [.135, .16, .066], [.19, .215, .094], [.226, .249, .135],
    [.28, .286, .157], [.31, .328, .213], [.365, .372, .282],
])


def radial(angle):
    return A(np.cos(angle), 0, np.sin(angle))


def bark(s, path, radii, sides, twist=.7):
    """Sweep an irregular fluted section along the grain, carrying the frame around bends."""
    path = np.asarray(path)
    axis = unit(np.gradient(path, axis=0))
    distance = np.r_[0, np.linalg.norm(np.diff(path, axis=0), axis=1).cumsum()]
    u = np.eye(3)[np.argmin(abs(axis[0]))]
    angle = np.linspace(0, TAU, sides+1)
    phase = s.r.uniform(0, TAU, 3)
    rings, colors, uv = [], [], []
    for p, t, y, radius in zip(path, axis, distance, radii):
        u = unit(u-t*(t@u))
        v = np.cross(t, u)
        a = angle + twist*y/distance[-1]
        d = np.cos(a)[:,None]*u + np.sin(a)[:,None]*v
        ridge = (.12*np.sin(angle*3+phase[0]+y) + .09*np.sin(angle*5+phase[1]-y*.4)
                 + .06*np.sin(angle*11+phase[2]+y*.2))
        grain = noise3(p*2+d*4, 32)
        ring = p+d*radius*(1+ridge+.082*grain)[:,None]
        rings.append(ring)
        colors.append(A(.59,.55,.49)*np.clip(.9+ridge*1.5+grain*.24,.38,1.36)[:,None])
        uv.append(np.c_[np.full_like(angle,y),angle*radii[0]])
    width = sides+1
    i = (np.arange(len(path)-1)[:,None]*width + np.arange(sides)).ravel()
    j = np.arange(sides-2)+1
    cap = np.c_[j*0,j,j+1]
    faces = np.r_[np.c_[i,i+1,i+width], np.c_[i+1,i+width+1,i+width],
                  cap[:,::-1], cap+(len(path)-1)*width]
    s.add(np.concatenate(rings),np.concatenate(uv),faces,WOOD,np.concatenate(colors))


def spray(s, origin, reach, count):
    """Drooping sprays of lanceolate leaves. The grass shader already draws both sides."""
    r = s.r
    m = len(origin)
    middle = origin + reach*.5 + UP*.1
    end = origin + reach
    # Three-sided twigs, two segments apiece.
    d = unit(reach)
    u = unit(np.cross(d,UP))
    v = np.cross(d,u)
    section = np.stack([u,-.5*u+.866*v,-.5*u-.866*v],axis=1)
    axis = np.stack([origin,middle,end],axis=1)
    p = axis[:,:,None,:]+section[:,None,:,:]*np.array([.023,.014,.004])[None,:,None,None]
    i = np.arange(6)
    j = (i//3)*3 + (i+1)%3
    faces = np.r_[np.c_[i,j,i+3],np.c_[j,j+3,i+3]]
    f = (faces+9*np.arange(m)[:,None,None]).reshape(-1,3)
    s.add(p.reshape(-1,3),p.reshape(-1,3)[:,:2],f,WOOD,A(.49,.44,.33))

    n = m*count
    t = r.uniform(.06,1.,(n,1))
    stalk = np.repeat(d,count,axis=0)
    centers = np.repeat(origin,count,axis=0)+np.repeat(reach,count,axis=0)*t + UP*.2*np.minimum(t,1-t)
    out = unit(r.normal(size=(n,3))+.46*stalk)
    stem = centers + out*r.uniform(.0,.16,(n,1))
    direction = unit(out + .52*stalk + r.normal(0,.22,(n,3)) - .21*UP)
    span = unit(np.cross(direction,r.normal(size=(n,3))))
    length = r.uniform(.15,.29,(n,1))
    width = length*r.uniform(.12,.21,(n,1))
    mid = stem + direction*length*.46
    tip = stem + direction*length - UP*.024
    p = np.stack([stem,mid+width*span,tip,mid-width*span],axis=1).reshape(-1,3)
    i = np.arange(n)*4
    f = np.r_[np.c_[i,i+1,i+2],np.c_[i,i+2,i+3]]
    normals = unit(.58*out + .4*stalk + UP*.93 + .25*np.cross(span,direction))
    shade = (.68+.32*t+.17*stalk[:,1:2])*r.uniform(.77,1.14,(n,1))
    tone = FOLIAGE[r.choice(len(FOLIAGE),n,p=[.2,.26,.24,.15,.1,.05])]*shade
    c = (tone[:,None,:]*np.array([.68,1.,1.15,1.])[None,:,None]).reshape(-1,3)
    s.add(p,np.tile([[0,.5],[.5,1],[1,.5],[.5,0]],(n,1)),f,GRASS,c,N=np.repeat(normals,4,axis=0))


def olive(seed, tall):
    s = Piece(seed)
    r = s.r
    fork, girth, radius = (2.06,.34,1.28) if tall else (1.32,.46,1.7)
    lean = radial(r.uniform(0,TAU))
    side = np.cross(UP,lean)
    t = np.linspace(0,1,22)
    trunk = (UP*(-.42+t[:,None]*(fork+.42)) + lean*(.33*t**2)[:,None]
             + side*(.105*np.sin(7*t))[:,None])
    width = girth*np.interp(t,[0,.15,.32,.63,.86,1],[1.38,1.28,1.,.79,.92,.58])
    bark(s,trunk,width,36,1.36)
    for k in range(7):
        d = radial(TAU*k/7+r.uniform(-.25,.25))
        base = trunk[4]*A(1,0,1)
        bark(s,[base+UP*.56,base+d*.34+UP*.24,base+d*.66+UP*.06,base+d*r.uniform(.85,1.3)-UP*.13],
             [.21,.185,.097,.015],9)
    origins, reaches = [], []
    for k in range(6):
        angle = k*2.4+r.uniform(-.21,.21)
        d = radial(angle)
        across = np.cross(UP,d)
        base = trunk[15+k]
        extent = radius*r.uniform(.75,1.08) if k<5 else .24
        lift = r.uniform(1.18,1.88) if k<5 else 2.31
        t = np.linspace(0,1,9)
        arm = (base+d*(extent*t**.83)[:,None]+UP*(lift*t)[:,None]
               + across*(np.sin(t*6)*r.uniform(-.23,.23))[:,None])
        bark(s,arm,girth*np.interp(t,[0,.26,.72,1],[.56,.47,.29,.14]),13)
        for j in range(4):
            root = arm[5+j]
            branch = radial(angle + (j-1.5)*1.09 + r.uniform(-.28,.28))
            delta = branch*r.uniform(.54,.95)+UP*r.uniform(.24,.85)
            elbow = root+.46*delta+UP*.12
            end = root+delta
            bark(s,[root,elbow,end],[.082,.053,.014],6)
            # Keep each group rooted in its branch, spreading its tips into an uneven crown.
            for i in range(11):
                u = r.uniform(.05,1.)
                start = elbow*(1-u)+end*u
                fan = radial(i*2.4+angle)
                reach = fan*r.uniform(.34,.78)+.21*branch+UP*r.uniform(-.56,.66)
                origins.append(start)
                reaches.append(reach)
    spray(s,np.array(origins),np.array(reaches),52)
    return s


MAKE = {'olive_a': lambda: olive(614,False), 'olive_b': lambda: olive(615,True)}

if __name__ == '__main__':
    out = Path(sys.argv[1])
    out.mkdir(exist_ok=True,parents=True)
    for name in sys.argv[2:] or MAKE:
        MAKE[name]().save(out,name)
