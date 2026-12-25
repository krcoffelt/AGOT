"""Repeat at (0, +.9, -6) for the castle path. Positive Z faces downhill."""
import sys
from pathlib import Path

import numpy as np
from pieces import A, STONE, Piece, fbm3, step

LIME = A(1.14,1.07,.92)
MOSS = A(.41,.56,.27)


def bed(s, left, right, low, high, back, front):
    """Continuous stone bedding beneath the joints. Square ends meet the next bed."""
    p = np.array([[x,y,z] for x in (left,right) for y in (low,high) for z in (back,front)])
    for axis in range(3):
        for sign in (0,1):
            face = p[((np.arange(8) >> (2-axis)) & 1)==sign]
            f = np.array([[0,1,3],[0,3,2]])
            if np.cross(face[1]-face[0],face[3]-face[0])[axis]*(2*sign-1)<0:
                f = f[:,::-1]
            s.add(face,np.delete(face,axis,1),f,STONE,A(.46,.435,.36))


def block(s,x0,x1,y0,y1,z0,z1,brightness,wear,fine):
    tone = LIME*brightness*s.r.uniform(.81,1.13)
    s.block(((x0+x1)/2,(y0+y1)/2,(z0+z1)/2),
            ((x1-x0)/2-.004,(y1-y0)/2,(z1-z0)/2-.004),
            wear=wear,fine=fine,tone=tone)
    p,n,uv,c,f,slot = s.parts[-1]
    # Retain crisp bearing planes and keep chips within the mating envelope.
    p[:] = np.clip(p,(x0,y0,z0),(x1,y1,z1))
    x,y,z = p.T
    edge = step(.63,1.13,np.abs(x))
    damp = step(.1,-1.,y-.15*(3-z))
    patch = fbm3(p*A(4.,3.,3.)+11,4,13)
    moss = step(-.15,.46,patch)*edge*(.52+.42*damp)
    tint = c * ((1-moss[:,None])+moss[:,None]*MOSS)*(1-.32*damp[:,None])
    s.parts[-1] = p,n,uv,tint,f,slot


def footway():
    s = Piece(692)
    # Split a full tread between consecutive strips, so the two ends are level
    # with their neighbours rather than introducing a seventh step at the seam.
    for i in range(7):
        front = min(3.,3.5-i)
        back = max(-3.,2.5-i)
        top = .15*i
        bed(s,-1.07,1.07,-1.4,top-.047,back,front)
        for side in (-1,1):
            x0,x1 = sorted([side*.89,side*1.15])
            bed(s,x0+.025,x1-.025,-1.4,top+.044,back,front)
            block(s,x0,x1,top-.245,top+.097,back,front,1.06,.032,7)
            # Staggered courses across each side of the retaining wall.
            levels = np.linspace(-1.4,top-.24,round((top+1.16)/.32)+1)
            for k,(bottom,cap) in enumerate(zip(levels,levels[1:])):
                edges = [back,front]
                if k%2 and front-back>.6:
                    edges.insert(1,back+s.r.uniform(.34,.66))
                for a,b in zip(edges,edges[1:]):
                    block(s,x0+.018,x1-.018,bottom,cap-.007,a,b,.75,.024,4)
        # Two rows of broad, dressed setts per tread. Larger stones at the nose.
        for row in range(round((front-back)*2)):
            z = front-.5*row
            count = 3+((i+row)%2)
            edges = np.linspace(-.89,.89,count+1)
            edges[1:-1] += s.r.uniform(-.085,.085,count-1)
            for left,right in zip(edges,edges[1:]):
                block(s,left,right,top-.218,top,z-.5,z,1.,.015,7)
    return s


if __name__ == '__main__':
    out = Path(sys.argv[1])
    out.mkdir(exist_ok=True,parents=True)
    footway().save(out,'footway')
