"""Limewashed houses, pitched pan tiles and corbelled stone roofs for Tumbleton."""
import numpy as np

from clutter import grid
from pieces import A, CLOTH, IRON, PLASTER, STONE, WOOD, turn, unit
from tumbleton import chimney, panel, shingles_at, window

UP = A(0, 1, 0)


def canopy(s, c, wide, dye):
    """Canvas held by two outriggers above the street door."""
    u, v = np.meshgrid(np.linspace(-1, 1, 33), np.linspace(0, 1, 9), indexing='ij')
    x = wide * u * .5
    z = v * 1.06
    y = -.31*v - .09*np.sin(np.pi*v) - .07*(1-u*u) + .018*np.cos(6*np.pi*u)
    p = np.stack([x, y, z], -1).reshape(-1, 3) + c
    f = grid(*u.shape)
    uv = np.stack([x, z], -1).reshape(-1, 2)
    s.add(p, uv, f, CLOTH, dye)
    s.add(p, uv, f[:, ::-1], CLOTH, dye * .68)
    for side in (-1, 1):
        a = c + A(side * (wide/2 - .06), 0, 0)
        b = a + A(0, -.33, 1.07)
        s.bar([a, b], .07, .07, sides=6, tone=.54)
        s.bar([a - .54*UP, b], .055, .055, sides=6, tone=.45)
    s.bar(p[8::9], .05, .05, sides=6, tone=.55, seg=.1)


def lime_wall(s, a, b, y, high, out, front, tone, oak, door, dye):
    a, b = A(a[0], y, a[1]), A(b[0], y, b[1])
    length = np.linalg.norm(b-a)
    e, out = unit(b-a), A(out[0], 0, out[1])

    def render(start, end, bottom, top):
        if end > start:
            panel(s, a + e*start + UP*bottom, e*(end-start), UP*(top-bottom), tone, bulge=.026)

    # A dark inner skin behind the door and the panes: the daub is laid in separate pieces, and daylight showed through the joints.
    panel(s, a - out*.12, e*length, UP*high, A(.2,.17,.14), bulge=0., cell=1.2)

    # Retain the old timber bay spacing for the door and doorstep.
    bays = max(2, round(length / 1.45))
    bay = length / bays
    left = (bays // 2) * bay
    centres = np.linspace(1.23, length-1.23, 3 if length >= 7.4 else 2)
    holes = [(x-.42, x+.42, False) for x in centres if not door or abs(x-left-bay/2) > 1.75]
    if door:
        holes.append((left, left+bay, True))
    cursor = 0.
    for lo, hi, entrance in sorted(holes):
        render(cursor, lo, 0, high)
        cursor = hi
        p = a + e*lo
        if entrance:
            render(lo, hi, 2.05, high)
            for i in range(6):
                foot = p + e*(.1+(i+.5)*(bay-.2)/6) - out*.05
                s.bar([foot, foot+UP*2.05], (bay-.2)/6-.005, .05, up=out, sides=6, tone=s.r.uniform(.5,.75))
            for level in (.4, 1.6):
                q = p + UP*level
                s.bar([q+e*.12, q+e*(bay-.12)], .065, .02, IRON, up=out, tone=.42, sides=6)
            for q in (p, p+e*bay):
                s.bar([q, q+UP*2.06], .22, .25, STONE, up=out, tone=1.15)
            s.bar([p-e*.17+UP*2.06, p+e*(bay+.17)+UP*2.06], .22, .3, STONE, up=out, tone=1.22)
            s.block(p+e*bay/2+out*.35-UP*.1, (bay*.55,.1,.3), wear=.04)
            continue
        sill = s.r.uniform(.72,.88)
        render(lo, hi, 0, sill)
        render(lo, hi, sill+1., high)
        c = p + e*.42 + UP*sill + out*.04
        start = len(s.parts)
        window(s, c, e, out, .84, 1.)
        # The shutter leaves are the last twelve bars (body plus two end caps).
        if s.r.random() < (.72 if front else .35):
            for k in range(max(start, len(s.parts)-36), len(s.parts)):
                P, N, U, C, F, slot = s.parts[k]
                s.parts[k] = P, N, U, C*dye, F, slot
        s.bar([c-e*.57, c+e*.57], .13, .3, STONE, up=out, tone=1.25, sides=8)
        s.bar([c-e*.54+UP*1.05, c+e*.54+UP*1.05], .13, .18, up=out, tone=oak, sides=8)
    render(cursor, length, 0, high)
    s.bar([a-UP*.045, b-UP*.045], .18, .21, STONE, up=out, tone=1.04, sides=8)


def trullo(s, h, d, y, pitch, clay):
    """A square terrace under a circular roof of overlapping limestone courses."""
    s.block((0,y,0), (h+.12,.15,d+.12), tone=1.2, wear=.018)
    for sign in (-1, 1):
        s.block((0,y+.2,sign*d), (h+.07,.18,.15), tone=1.14)
        s.block((sign*h,y+.2,0), (.15,.18,d), tone=1.14)
    radius = min(h,d)-.26
    height = radius*pitch
    y += .12
    s.lathe([(radius,y),(.08,y+height)], STONE, .45, 56)
    rows = round(height/.16)
    for i in range(rows):
        t = i/rows
        r = radius*(1-t) + .08
        count = max(6, round(2*np.pi*r/.35))
        theta = 2*np.pi*(np.arange(count)+s.r.random())/count
        radial = np.stack([np.sin(theta), theta*0, np.cos(theta)], 1)
        lower = radial*r + UP*(y+t*height+s.r.normal(0,.014,(count,1)))
        shingles_at(s, lower, np.cross(UP, radial), UP*height-radial*radius,
                    2*np.pi*r/count*1.08, .35, clay, 0., STONE, .066)
    s.lathe([(.34,-.2),(.25,.01),(.1,.14),(.11,.24),(.01,.32)],
            STONE, 1.38, 12, (0,y+height,0), dent=.04)


def pantiles(s, length, half, y, pitch, clay, tone, oak):
    """Shallow gable roof with continuous convex pan tile ribs and lapped joints."""
    rise = half*pitch
    width = length+.64
    n = round(width/.21)
    for sign in (-1,1):
        z = sign*length/2
        p = np.array([[-half,y-.08,z],[half,y-.08,z],[0,y+rise,z]])
        s.add(p, p[:,:2], np.array([[0,1,2]])[:,::sign], PLASTER, tone)
        for q in (-1,1):
            s.bar([(q*(half+.31),y-.31*pitch,z+sign*.23),(0,y+rise,z+sign*.23)],
                  .17,.16,up=(0,0,1),tone=oak,sides=8,seg=.45)
        slope = A(-sign,pitch,0)
        base = A(sign*(half+.32), y-.32*pitch, -width/2)
        panel(s, base, (0,0,width), slope*(half+.32), oak, WOOD, 0, .8)
        s.bar([base,base+A(0,0,width)], .16,.12,tone=oak,sides=8,seg=.55)
        rows = round(np.linalg.norm(slope)*(half+.32)/.34)
        i, j = np.indices((rows,n)).reshape(2,-1)
        normal = unit(A(sign*pitch,1,0))
        origin = base + slope*(i[:,None]*(half+.32)/rows) + A(0,0,1)*(j[:,None]*width/n)
        u, v = np.meshgrid(np.linspace(0,1,5), [0.,1.], indexing='ij')
        lift = .015 + .066*np.sin(np.pi*u) + .026*(1-v)
        tile = slope*(v[...,None]*((half+.32)/rows+.044)) + A(0,0,1)*(u[...,None]*width/n) + normal*lift[...,None]
        P = (origin[:,None,:]+tile.reshape(1,-1,3)).reshape(-1,3)
        F = (grid(5,2)[:,::sign] + 10*np.arange(len(i))[:,None,None]).reshape(-1,3)
        C = np.repeat(clay*s.r.uniform(.74,1.2,(len(i),1)),10,axis=0)
        s.add(P,np.stack([P[:,2], P@unit(slope)],1),F,STONE,C)
    for z in np.arange(-width/2,width/2,.36):
        s.lathe([(.14,0),(.155,.395)],STONE,clay*s.r.uniform(.9,1.2),10,
                (0,y+rise+.035,z),turn((1,0,0),np.pi/2))
    chimney(s, half*.45, -length*.24, y+rise*.28, y+rise+.52)
