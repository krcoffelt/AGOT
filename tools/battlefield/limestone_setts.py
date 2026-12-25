"""Individual pale market paving stones. Run limestone_setts.py <out dir> [sett_a ...]."""
import os
import sys
import numpy as np
from pieces import A, Piece, STONE, unit


# The kit warms the limestone in its shader. Keep the cut faces cool here.
TONES = {
    'sett_a': (1.09, 1.09, 1.065),
    'sett_b': (1.18, 1.15, 1.08),
    'sett_c': (.96, .985, 1.02),
    'sett_d': (1.12, 1.085, .995),
    'sett_e': (1.04, 1.04, 1.02),
}


def sett(name):
    s = Piece(1509 + ord(name[-1]))
    r = s.r
    # Walk a rounded square in four quarter-turns, varying each corner radius.
    outline = []
    for side in range(4):
        radius = r.uniform(.13,.35)
        quarter = np.array([[1,0],[1,.36],[1,1-radius],
                            [1-.29*radius,1-.29*radius],[1-radius,1]])
        for _ in range(side):
            quarter = np.column_stack((-quarter[:,1],quarter[:,0]))
        outline.extend(quarter)
    rim = np.asarray(outline)
    n = len(rim)
    rim += r.uniform(-.021,.021,rim.shape)
    rim[:,0] += rim[:,1]*r.uniform(-.038,.038)
    rim[:,1] += rim[:,0]*r.uniform(-.035,.035)

    # Wear follows the same fractures from the sides onto the crown.
    damage = np.zeros(n)
    for side in r.choice(4,size=r.integers(1,4),replace=False):
        j = side*5+3
        damage[j-1:j+2] = r.uniform(.68,1.) * np.array([.29,1.,.36])
    tilt = rim @ r.uniform(-.002,.002,2)
    bands = []
    for scale,y,chip in ((.90,-.075,.02),(1.,-.017,.05),(.984,.002,.085),
                         (.898,.017,.14),(.565,.023,.05)):
        xz = rim*(scale-chip*damage[:,None]) + r.uniform(-.009,.009,rim.shape)
        h = np.full(n,y)
        if y > -.075:
            h += tilt + r.uniform(-.002,.002,n) - damage*(.013 if y < .02 else .003)
        bands.append(np.column_stack((xz[:,0],h,xz[:,1])))
    p = np.vstack((*bands,[0,-.075,0],[.05,.026,-.09]))
    p[:,1] = np.minimum(p[:,1],.026)
    for axis,extent in ((0,.30),(2,.26)):
        col = p[:,axis]
        col[:] = extent*((col-col.min())/np.ptp(col)-.5)

    i = np.arange(n)
    j = (i+1)%n
    faces = [np.c_[i,j,np.full(n,5*n)],np.c_[i+4*n,np.full(n,5*n+1),j+4*n]]
    for k in range(4):
        faces.extend([np.c_[i,i+n,j]+k*n,np.c_[j,i+n,j+n]+k*n])
    f = np.vstack(faces)

    # Stretch the UVs around the shoulder and darken the embedded faces.
    uv = p[:,::2].copy()
    uv += unit(uv) * np.maximum(.018-p[:,1:2],0)
    uv += r.random(2)*3
    exposure = np.interp(p[:,1],[-.075,-.017,.002,.017,.026],[.28,.5,.79,.97,1.])
    color = A(*TONES[name]) * (exposure*r.uniform(.93,1.07,len(p)))[:,None]
    s.add(p,uv,f,STONE,color)
    return s


if __name__ == '__main__':
    os.makedirs(sys.argv[1],exist_ok=True)
    for name in sys.argv[2:] or TONES:
        sett(name).save(sys.argv[1],name)
