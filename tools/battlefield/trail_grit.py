"""Two trail scatters in metres. Run trail_grit.py <out dir> [grit_a|grit_b]."""
import os
import sys
import numpy as np
from pieces import A, GRASS, STONE, WOOD, Piece, heading, unit


def chip(s, at, radius):
    # Two staggered rims give a broken shoulder and a tilted top. Leave the
    # underside open below grade. Split normals at the larger fracture lines.
    r = s.r
    n = 7 if radius > .046 else 5 if radius > .022 else 4
    a = (np.arange(n) + r.uniform(-.24,.24,n)) * (2*np.pi/n)
    width = r.uniform(.57,.94)
    u = np.stack((np.cos(a), a*0, np.sin(a)*width),1)*r.uniform(.76,1.12,(n,1))
    bottom = u + A(0,-.29,0)
    h = r.uniform(.39,.88)
    shoulder = u*r.uniform(.55,.96,(n,1)) + np.outer(h*r.uniform(.38,.93,n), A(0,1,0))
    top = A(r.uniform(-.27,.27),h,r.uniform(-.18,.18))
    p = np.vstack((bottom, shoulder, top)) * radius + at
    i = np.arange(n)
    j = (i+1)%n
    faces = np.vstack((np.c_[i,n+i,j],np.c_[j,n+i,n+j],np.c_[n+i,np.full(n,2*n),n+j]))
    tri = p[faces]
    normal = unit(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]))
    normal = unit(normal[:,None] + .47*unit(tri-at))
    tone = r.choice([[.69,.55,.41],[.91,.82,.64],[.54,.51,.48],[.79,.67,.53],[.54,.43,.34]])
    color = tone*r.uniform(.78,1.17)*(1+.42*np.minimum((p[:,1]/radius)[:,None],.4))
    color[:n] *= .57
    verts = tri.reshape(-1,3)
    s.add(verts,verts[:,::2],np.arange(len(verts)).reshape(-1,3),STONE,
          color[faces].reshape(-1,3),N=normal.reshape(-1,3))


def litter(s, x, z, twig):
    r = s.r
    rot = heading(r.uniform(0,2*np.pi))
    at = A(x,.006,z)
    if twig:
        path = np.array([[-.109,-.002,.016],[-.026,.003,0],[.039,.001,.006],[.123,-.003,-.022]])
        path = path @ rot.T + at
        s.bar(path,.012,.011,WOOD,square=2,sides=4,seg=.071,rough=.00075,
              taper=(1,.53),tone=A(.64,.53,.4))
        s.bar([path[1],path[1]+rot@A(.063,-.006,.057)],.007,.007,WOOD,
              square=2,sides=3,rough=.00045,taper=(1,.3),tone=.49)
    else:
        p = np.array([[-.048,.007,0],[-.014,0,.022],[.022,.004,.016],[.051,.011,0],
                      [.019,.001,-.014],[-.017,.002,-.02],[0,.006,0]])
        p = p*r.uniform(.53,1.04) @ rot.T + at
        f = np.array([[i,(i+1)%6,6] for i in range(6)])
        s.add(p,p[:,::2],f,GRASS,A(.36,.17,.048)*r.uniform(.56,1.19))


def patch(sparse):
    s = Piece(947 if sparse else 946)
    r = s.r
    bounds = A(.523,.34) if sparse else A(.8,.5)
    centers = [(-.31,.14),(.21,-.09)] if sparse else [
        (-.62,-.22),(-.35,.19),(.032,.05),(.44,-.27),(.62,.32)]
    occupied = []
    for i, (x,z) in enumerate(centers):
        count = 9 if sparse else 14
        for j in range(count):
            radius = (.074 if i%2==0 else .049) if j==0 else r.uniform(.024,.041) if j<4 else r.uniform(.007,.021)
            for _ in range(30):
                pos = A(x,z) + (r.normal(size=2)*A(.146,.092) if j else 0)
                if np.any(abs(pos)+1.13*radius>bounds):
                    continue
                if any(np.linalg.norm(pos-q)<.94*(radius+w) for q,w in occupied):
                    continue
                chip(s,A(pos[0],0,pos[1]),radius)
                occupied.append((pos,radius))
                break
    for i in range(5 if sparse else 12):
        for _ in range(20):
            p = r.uniform(-1,1,2)*(bounds-.135)
            if all(np.linalg.norm(p-q)>w+.052 for q,w in occupied):
                litter(s,*p,i%4==0)
                break
    if not sparse:
        chip(s,A(-.17,0,-.477),.019)
        chip(s,A(.29,0,.475),.021)
    assert s.n < 1300
    return s


if __name__ == '__main__':
    os.makedirs(sys.argv[1],exist_ok=True)
    for name in sys.argv[2:] or ('grit_a','grit_b'):
        if name not in ('grit_a','grit_b'):
            raise ValueError(name)
        patch(name=='grit_b').save(sys.argv[1],name)

