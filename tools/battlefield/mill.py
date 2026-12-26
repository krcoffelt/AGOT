"""Shore mill. The bridge road is south (+Z), the pond west (-X).
Run python mill.py OUTPUT_DIR. All measurements in metres, Y up.
"""
import os
import sys
import numpy as np

from pieces import A, CLOTH, IRON, STONE, WOOD, Piece, barrel, heading, turn
from siege_town import stone_storey, weather
from tumbleton import frame
from town_homes import pantiles

X = A(1,0,0)
Y = A(0,1,0)
Z = A(0,0,1)
OAK = A(.54,.44,.35)
FLAX = A(.91,.76,.54)
LIME = A(1.15,1.03,.86)
AXIAL = turn(Z,-np.pi/2)


def wheel(s):
    """Two oak rims with scarf plates, twelve pairs of spokes and 36 floats."""
    hub = A(-6,1,0)
    s.bar([hub-1.88*X,hub+1.42*X],.46,.46,WOOD,tone=OAK*.7,sides=16,square=2)
    s.lathe([(.19,-.95),(.37,-.95),(.52,-.77),(.52,.77),(.37,.95),(.19,.95)],
            WOOD,OAK,24,hub,AXIAL,.008)
    for sign in (-1,1):
        centre = hub+.58*sign*X
        s.lathe([(.51,-.072),(.544,-.072),(.544,.072),(.51,.072)],
                IRON,.56,32,hub+.698*sign*X,AXIAL)
        for angle in np.arange(12)*np.pi/6:
            radial = Y*np.cos(angle)+Z*np.sin(angle)
            s.bar([centre+.28*radial,centre+2.84*radial],.21,.14,
                  up=X,tone=OAK*s.r.uniform(.78,1.17),sides=8)
            for radius in (.68,2.64):
                p = centre+radius*radial
                s.bar([p-.12*X,p+.12*X],.092,.092,IRON,sides=8,
                      rough=.002,tone=.55)
        for i in range(36):
            angle = i*np.pi/18
            rot = turn(X,angle)
            radial = rot @ Y
            # Stagger the joints of the inner and outer felloes.
            for layer in (0,1):
                r = rot @ turn(X,layer*np.pi/36)
                p = centre+(2.645+.187*layer)*(r @ Y)
                s.block(p,(.095,.096,.234+.016*layer),r,wear=.006,
                        tone=OAK*s.r.uniform(.82,1.24),slot=WOOD)
            if i%3==0:
                p = centre+2.75*radial+sign*.105*X
                s.block(p,(.019,.166,.095),rot,wear=.001,slot=IRON,tone=.56)
            if sign < 0:
                p = hub+2.96*radial
                s.block(p,(.79,.285,.047),rot,wear=.005,slot=WOOD,
                        tone=OAK*s.r.uniform(.75,1.2))
                s.bar([p-.734*X+.088*(rot@Z),p+.734*X+.088*(rot@Z)],
                      .092,.084,up=radial,tone=OAK*.78,sides=6)
    # Outboard journal supported by a pair of driven piles and diagonal knees.
    foot = A(-7.48,0,0)
    for sign in (-1,1):
        p = foot+sign*1.21*Z
        s.bar([p-3.3*Y,p+.8*Y],.34,.34,up=X,tone=OAK*.71,sides=10)
        s.bar([p-1.02*Y,foot+.52*Y+sign*.19*Z],.215,.22,up=X,tone=OAK*.92)
        s.bar([p+.18*Y,p+.295*Y],.37,.37,IRON,up=X,tone=.47)
    s.bar([foot+.57*Y-1.55*Z,foot+.57*Y+1.55*Z],.36,.34,tone=OAK)
    s.block(foot+.94*Y,(.235,.234,.34),slot=IRON,tone=.52)
    s.lathe([(.21,-.12),(.26,-.12),(.26,.105),(.21,.105)],IRON,.64,18,
            foot-.29*X+Y,AXIAL)


def hoist(s):
    """Loft doors, projecting crane beam and a rope over a grooved sheave."""
    z = 5.21
    for i in range(10):
        x = (i-4.5)*.158
        s.bar([(x,5.92,z),(x,7.53,z)],.151,.072,up=Z,tone=OAK*s.r.uniform(.84,1.15))
    for sign in (-1,1):
        x = sign*.88
        s.bar([(x,5.89,z),(x,7.96,z)],.155,.172,up=Z,tone=OAK)
        for y in (6.18,7.26):
            s.bar([(x,y,z+.06),(.135*sign,y,z+.06)],.08,.036,IRON,up=Z,tone=.5)
        s.bar([(x,7.42,z),(0,7.86,6.59)],.116,.14,tone=OAK)
    s.bar([(-1,5.93,z),(1,5.93,z)],.21,.29,tone=OAK)
    s.bar([(0,7.87,4.81),(0,7.87,6.91)],.22,.22,tone=OAK)
    s.lathe([(.01,-.11),(.22,-.11),(.22,-.064),(.17,0),(.22,.064),(.22,.11),(.01,.11)],
            IRON,.54,18,(0,7.68,6.73),AXIAL)
    s.bar([(0,6.05,5.37),(0,7.85,6.62),(0,7.86,6.92),(0,4.38,6.92)],
          .041,.041,CLOTH,tone=FLAX,up=X,seg=.04,square=2,rough=.002)
    t = np.linspace(0,1.55*np.pi,17)
    hook = np.stack([.105*np.sin(t),4.27+.105*np.cos(t),0*t+6.92],1)
    s.bar(hook,.035,.035,IRON,tone=.53,up=Z,seg=.027,rough=.001)


def mill():
    s = Piece(911)
    s.glow = .08
    stone_storey(s,5.,5.,.25,3.14,.08)
    # Floor joists and the shaded underside of the projecting upper storey.
    s.block((0,3.12,0),(5.03,.11,5.19),slot=WOOD,tone=OAK*.68)
    for x in np.linspace(-4.78,4.78,15):
        s.bar([(x,3.07,-5.25),(x,3.07,5.33)],.175,.215,tone=OAK,sides=8,seg=.55)
    for i in range(4):
        rot = heading(i*np.pi/2)
        half, depth = (5.,5.13) if i%2==0 else (5.13,5.)
        a,b = (rot @ A(x,0,depth) for x in (-half,half))
        frame(s,a[[0,2]],b[[0,2]],3.22,2.67,(rot @ Z)[[0,2]],i==0,LIME,.515)
    pantiles(s,10.26,5.,5.89,.535,A(1.04,.51,.315),LIME,.52)
    for end in (-1,1):
        for x in (-3.7,-2.38,-1.24,1.24,2.38,3.7):
            s.bar([(x,5.87,end*5.17),(x,5.89+.535*(5-abs(x)),end*5.17)],
                  .144,.135,up=Z,tone=OAK)
        for side in (-1,1):
            s.bar([(side*3.67,5.89,end*5.19),(side*1.24,7.81,end*5.19)],
                  .118,.125,up=Z,tone=OAK)
    hoist(s)
    wheel(s)
    for x,z in ((2.17,5.5),(2.89,5.62),(3.61,5.47)):
        barrel(s,(x,.48,z),heading(x),1.12)
    # Tied grain sacks at the cart entrance.
    for x,z in ((-3.07,5.48),(-3.74,5.37),(-3.42,5.91),(-2.84,6.01)):
        at = A(x,.01,z)
        s.lathe([(.01,0),(.27,.035),(.32,.32),(.253,.68),(.08,.81),
                 (.121,.903),(.015,.92)],CLOTH,FLAX*s.r.uniform(.81,1.11),18,at,dent=.14)
        s.lathe([(.079,.783),(.102,.811),(.079,.84)],CLOTH,.51,16,at)
    return weather(s,0,1.8)


if __name__ == '__main__':
    out = sys.argv[1]
    os.makedirs(out,exist_ok=True)
    mesh = mill()
    assert all(np.isfinite(v).all() for p,n,u,c,f,k in mesh.parts for v in (p,n,u,c))
    mesh.save(out,'mill')

