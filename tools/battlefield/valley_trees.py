"""Broadleaf trees for the Vale. Run valley_trees.py <out dir> [orchard_oak|valley_elm]."""
import os
import sys
import numpy as np
from scipy.spatial import ConvexHull
from pieces import Piece, A, GRASS, unit, fbm3, noise3
from tumbleton import leaves

UP = A(0, 1, 0)
BARK = A(.59, .52, .43)
OAK = ((.12,.24,.058), (.18,.305,.076), (.22,.32,.065), (.29,.39,.09))
ELM = ((.13,.255,.076), (.145,.27,.055), (.20,.36,.11), (.24,.375,.079))


def radial(a):
    return A(np.cos(a), 0, np.sin(a))


def shell(n):
    # An evenly sampled closed surface, reusable at different scales.
    i = np.arange(n)
    y = (2*i+1)/n - 1
    r = np.sqrt(1-y*y)
    v = np.column_stack((r*np.cos(i*2.39996), y, r*np.sin(i*2.39996)))
    f = ConvexHull(v).simplices.copy()
    a,b,c = v[f].transpose(1,0,2)
    flip = (np.cross(b-a,c-a)*a).sum(1) < 0
    f[flip] = f[flip,::-1]
    return v, f


LARGE, SMALL = shell(490), shell(242)


def foliage(s, center, radii, palette, small=False):
    # The shaded heart of each spray remains opaque after its finer leaves
    # disappear. Local lobes break up both the silhouette and the sunlit face.
    d, f = SMALL if small else LARGE
    q = d * 3.8 + s.r.uniform(0,100,3)
    irregular = fbm3(q,3,26)
    # Keep a dark structural interior under smaller sprays, so the silhouettes
    # have gaps between the upper branches when seen against the sky.
    fringe = .72 * irregular + .27 * noise3(q * 2.3, 7)
    p = center + d * radii * (.82 + fringe[:,None])
    sun = np.clip(.29 + .14*d[:,1] + .47*irregular + .27*noise3(q*3,88),.095,.69)
    tone = np.mean(palette,axis=0)*s.r.uniform(.76,1.)
    s.add(p, np.zeros((len(p),2)), f, GRASS, sun[:,None]*tone)

    # Anchor leaf clusters to actual triangles rather than the undeformed sphere.
    count = 560 if small else 1320
    tri = p[f[s.r.integers(len(f), size=count)]]
    b = s.r.dirichlet(np.ones(3), size=count)
    roots = (tri*b[:,:,None]).sum(1)
    direction = unit((roots-center) / (radii*radii))
    roots += direction*s.r.uniform(.015,.26,(count,1))
    leaves(s,roots,.19,palette,direction,.63+.16*direction[:,1])


def bough(s, path, diameter, end=.35):
    s.bar(path,diameter,diameter,up=(.14,.27,1),square=2,
          sides=14 if diameter>.32 else 8 if diameter>.105 else 5,
          rough=.07*diameter,seg=.25 if diameter>.1 else .39,
          taper=(1,end),tone=BARK*s.r.uniform(.82,1.12))


def tree(elm):
    s = Piece(4633 if elm else 7203)
    r = s.r
    palette = ELM if elm else OAK
    girth = .87 if elm else 1.12
    bend = A(.18,0,-.36) if elm else A(-.43,0,.17)
    foot = A(0,-.6,0)
    fork = bend + UP*(3.85 if elm else 2.75)
    bough(s,[foot,UP*.55,-bend*.35+UP*1.42,fork,fork+UP*.33],girth,.71)
    for i in range(8):
        u = radial(i*.785+r.uniform(-.19,.19))
        bough(s,[UP*1.25,u*girth*.49+UP*.31,u*girth*r.uniform(.93,1.48)-UP*.25],
              girth*r.uniform(.34,.59),.21)

    # The oak spreads from a low crooked fork. The elm rises in a vase with
    # arching lateral sprays and a narrower, taller upper crown.
    # Long and short limbs by turns, each with its own cloud of leaf, leave the
    # sky showing between them. An even spread closes into a ball from afar.
    for i in range(11):
        a = 2.39996*i + r.uniform(-.22,.22)
        u, v = radial(a), radial(a+np.pi/2)
        t = i/10
        reach = (3.9 if elm else 4.45)*np.sqrt(1-.86*t*t)*(1.22 if i%3==1 else .74)*r.uniform(.88,1.12)
        rise = (2.7+5.1*t if elm else 2.3+5*t) + r.uniform(-.8,.8)
        base = fork - UP*r.uniform(.06,.65)
        tip = fork + u*reach + UP*rise
        elbow = base + u*reach*(.28 if elm else .53) + UP*rise*.6 + v*r.uniform(-.53,.53)
        crook = elbow*.41+tip*.59 + UP*(.65 if elm else -.17)
        bough(s,[base, (base+elbow)*.5+u*.13,elbow,crook,tip],girth*r.uniform(.30,.45),.17)
        scale = r.uniform(.89,1.1)
        body = A(1.22,1.02,1.20) if elm else A(1.66,1.08,1.64)
        foliage(s,tip,body*scale,palette)
        for j in range(6):
            angle = j*2.4 + a
            spread = radial(angle)*r.uniform(1.25,2.5)
            dy = r.uniform(-1.3,1.15) if elm else r.uniform(-.75,.95)
            offshoot = tip + spread + UP*dy
            joint = crook if j%2 else elbow
            mid = (joint+offshoot)*.5 + UP*r.uniform(.04,.63)
            bough(s,[joint,mid,offshoot],r.uniform(.083,.155),.22)
            lobe = A(.90,.74,.92) if elm else A(1.12,.74,1.11)
            foliage(s,offshoot,lobe*r.uniform(.64,1.12),palette,True)
            for sign in (-1,1):
                twig = offshoot + radial(angle+sign)*.75 + UP*r.uniform(-.58,.71)
                bough(s,[mid,offshoot-.18*UP,twig],.049,.18)
        # Lower side shoots close the gap between the fork and the crown.
        if i in (0,3,5):
            end = elbow + v*r.choice([-1,1])*1.3 + u*.48 + UP*.53
            bough(s,[elbow,end-.41*UP,end],.14)
            foliage(s,end,A(1.22,.88,1.24),palette,True)
    return s


if __name__ == '__main__':
    out = sys.argv[1]
    os.makedirs(out,exist_ok=True)
    for name in sys.argv[2:] or ('orchard_oak','valley_elm'):
        if name not in ('orchard_oak','valley_elm'):
            raise ValueError(name)
        tree(name=='valley_elm').save(out,name)

