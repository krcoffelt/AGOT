"""Retaining walls for the castle road. Bake with python terrace.py OUT_DIR.

Each module runs from X=-3 to X=3, with the road on +Z and the
walking surface at Y=0. Extend the buried courses into the bank.
"""
import os
import sys
import numpy as np

from pieces import A, Piece, STONE, fbm3, noise3, normals, step, turn
from siege_town import weather
from tumbleton import leaves

LIME = A(1.14, 1.055, .914)
CHALK = A(1.27, 1.20, 1.08)
MORTAR = A(.45, .43, .375)
MOSS = ((.15,.19,.053), (.265,.294,.082), (.215,.244,.07))
BEDS = (-2.5, -2.07, -1.68, -1.24, -.83, -.48, -.14, .146, .396, .638)


def joints(r, right, count, stagger):
    """Alternate a short and a long starter. Keep joints clear of the end cuts."""
    pitch = (right+3)/count
    offsets = r.uniform(-.125, .125, count-1)
    return np.r_[-3., -3 + pitch*(np.arange(1,count)+stagger+offsets), right]


def backing(s, hi):
    # A continuous recessed core shows through worn joints. Use flat end faces
    # to close the seam between instances, even when the pieces are stretched.
    for axis in range(3):
        a, b = (axis+1)%3, (axis+2)%3
        for sign in (-1,1):
            p = np.zeros((4,3))
            p[:,axis] = sign
            p[:,a] = (-1,1,1,-1)
            p[:,b] = (-1,-1,1,1)
            p = p*A(3,(hi+2.5)/2,.267) + A(0,(hi-2.5)/2,0)
            f = np.array([[0,1,2],[0,2,3]])[:,::sign]
            s.add(p,p[:,[a,b]],f,STONE,MORTAR)


def course(s, low, high, cuts, coping=False):
    for i,(a,b) in enumerate(zip(cuts,cuts[1:])):
        depth = (.392 if coping else .334) + s.r.uniform(-.014,.014)
        colour = (CHALK if coping else LIME) * s.r.uniform(.83,1.12)
        # Vary the front and back relief independently of the bedding.
        rot = turn((0,1,0),s.r.uniform(-.021,.021))
        s.block(((a+b)/2, (low+high)/2, s.r.uniform(-.01,.01)),
                ((b-a)/2-.004, (high-low)/2-.005, depth), rot,
                wear=.017 if coping else .028, fine=11 if low>-.8 else 7,
                sag=.009, tone=colour)
        if coping:
            # A slight crown sheds water towards both edges of the cap.
            p,n,uv,c,f,slot = s.parts[-1]
            p[:,1] += .021*step(low+.09,high,p[:,1])*(1-(p[:,2]/depth)**2)
            s.parts[-1] = p,normals(p,f),uv,c,f,slot


def support(s, end):
    # On the end module these stones replace the last 80 cm of the wall.
    x = 2.6 if end else 0.
    for i,(a,b) in enumerate(zip(BEDS,BEDS[1:])):
        lip = .754 if i<5 else (.68 if i<7 else .563)
        back = -.418 if end else .218
        half = (.362 if end else .413) + (.023 if i%2 else 0.)
        s.block((x,(a+b)/2,(back+lip)/2),(half,(b-a)/2-.005,(lip-back)/2),
                wear=.022,fine=11 if i>4 else 7,tone=CHALK*s.r.uniform(.77,1))
    if end:
        s.block((x,.655,.071),(.39,.071,.514),tone=LIME,fine=11,wear=.013)
        s.block((x,.805,.071),(.4,.095,.547),tone=CHALK,fine=11,wear=.012)
    else:
        # Canted shoulder, then a shallow oversailing drip stone.
        s.block((x,.599,.586),(.447,.073,.165),turn((1,0,0),.41),
                tone=LIME,fine=11,wear=.013)
        s.block((x,.745,.476),(.465,.109,.201),tone=CHALK,fine=11,wear=.016)


def patina(s):
    """Collect moss on damp upward-facing arrises, under drips and at the toe."""
    sprouts = []
    for k,(p,n,uv,c,f,slot) in enumerate(s.parts):
        y = p[:,1]
        damp = step(.87,-.24,y) + .35*step(.3,.96,n[:,1])
        colony = fbm3(p*A(2.82,4.2,3.7),3,95)
        specks = noise3(p*21.4,34)
        growth = step(.01,.46,colony+.11*specks+.235*damp-.115)
        c = c * (1-growth[:,None]*A(.48,.27,.67))
        eligible = (abs(p[:,0])<2.83) & (y>-.58) & (y<.59) & (n[:,1]>.23)
        eligible &= (growth>.55) & (abs(n[:,2])>.34)
        sprouts.extend(p[eligible])
        # Constrain the sculpted edge stones to the installation dimensions.
        # Affine adjustments keep the bevels and avoid collapsed triangles.
        for axis,lo,hi in ((0,-3,3),(1,-2.5,.9)):
            v = p[:,axis]
            a,b = v.min(),v.max()
            if (a<lo or b>hi) and b>a:
                v[:] = max(lo,a)+(v-a)*((min(b,hi)-max(lo,a))/(b-a))
        s.parts[k] = p,normals(p,f),uv,c,f,slot
    if sprouts:
        roots = np.repeat(np.asarray(sprouts),7,axis=0)
        roots += s.r.normal(0,(.014,.003,.005),roots.shape)
        leaves(s,roots,.029,MOSS,out=np.sign(roots[:,2:])*A(0,.36,1))


def terrace(end):
    s = Piece(928 if end else 927)
    backing(s,.786)
    right = 2.23 if end else 3.
    for i,(a,b) in enumerate(zip(BEDS,BEDS[1:])):
        count = round((right+3)/(.865 if i<5 else .718))
        course(s,a,b,joints(s.r,right,count,(-1)**i*.224))
    course(s,.638,.88,joints(s.r,2.2 if end else 3.,5 if end else 6,0.),True)
    support(s,end)
    weather(s,-.54,1.04)
    patina(s)
    return s


if __name__ == '__main__':
    out = sys.argv[1]
    os.makedirs(out,exist_ok=True)
    for end,name in enumerate(('terrace','terrace_end')):
        s = terrace(end)
        p,n,uv,c,f,slots = s.save(out,name)
        assert all(np.isfinite(a).all() for a in (p,n,uv,c))
        assert np.allclose(p.min(0)[:2],[-3.,-2.5])
        assert np.allclose(p.max(0)[:2],[3.,.9],atol=.008)
        print('bounds',p.min(0),p.max(0))

