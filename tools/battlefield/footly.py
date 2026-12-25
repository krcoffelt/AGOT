"""Footly's square keep. Local metres, front +Z, floor Y=0.

python footly.py OUTPUT_DIR
"""
import os
import sys
import numpy as np

from pieces import A, IRON, STONE, Piece, core, heading, leaf, turn, unit
from siege_town import CHEAP, flag, glazed, ledge, merlons, quoins, weather

PALE = A(1.22, 1.14, .98)


class Masonry(Piece):
    """Reuse dressed stone shapes, varying their dimensions, rotation and tint."""
    def __init__(self, seed):
        super().__init__(seed)
        self.stock = {}

    def block(self, at, half, R=np.eye(3), wear=.02, fine=5, tone=None,
              slot=STONE, skip=(), sag=0.):
        if slot != STONE or fine > 5 or sag:
            return super().block(at, half, R, wear, fine, tone, slot, skip, sag)
        key = (fine, tuple(skip), self.r.integers(24))
        if key not in self.stock:
            cut = Piece(int(self.r.integers(100000)))
            cut.block((0,0,0), (.49,.23,.28), fine=fine, skip=skip, wear=wear, tone=1.)
            self.stock[key] = cut.parts[0]
        p, n, uv, c, f, _ = self.stock[key]
        scale = np.asarray(half) / A(.49,.23,.28)
        if tone is None:
            tone = A(1.08, 1., .89) * self.r.uniform(.78, 1.14)
        return self.add(p*scale, uv, f, STONE, c*tone, N=unit(n/scale), R=R, at=at)


def portal(s):
    """The closed entry on the south wall, above a low flight of steps."""
    for i in range(6):
        s.block((0, .09+.17*i, 1.92-.35*i), (2.23-i*.045,.095,.205), tone=PALE)
    for i in range(18):
        x = (i-8.5)*.18
        y = 4.08 + np.sqrt(1.63**2-x*x)
        s.bar([(x, .94, -.25), (x, y, -.25)], .177,.15, up=(0,0,1),
              sides=8, tone=s.r.uniform(.42,.63))
    for sign in (-1,1):
        for y in (1.44,2.79,3.83):
            s.bar([(sign*1.62,y,-.155), (sign*.17,y,-.155)], .15,.07,
                  IRON, up=(0,0,1), tone=.54)
        for i in range(7):
            s.block((sign*1.85,1.21+i*.44,.015), (.22,.213,.29), tone=PALE)
        s.block((sign*1.85,4.12,.03), (.34,.12,.4), tone=PALE)
        ang = np.linspace(0, 2*np.pi, 21)
        ring = np.stack([sign*.34+.14*np.sin(ang), 2.32+.14*np.cos(ang),
                         -.092+ang*0],1)
        s.bar(ring,.042,.042,IRON,up=(0,0,1),seg=.036,tone=A(1.3,.78,.32))


def parapet(s, half, top):
    """Overhanging parapet on a double course of stepped corbels."""
    count = max(3, round(half*2/2.32))
    pitch = 2*half/count
    for x in np.linspace(-half,half,2*count,endpoint=False)+pitch/4:
        for y, w, d in ((-.85,.17,.17),(-.58,.21,.29)):
            s.block((x,top+y,.06), (w,.153,d), fine=4, tone=PALE)
    ledge(s,(-half-.22,0),(half+.22,0),top-.44,(0,1),.47,.33)
    leaf(s,(-half-.23,.41),(half+.23,.41),top-.12,top+.55,.7,(0,1),
         size=(.77,1.48),fine=4)
    s.top = top+.55
    merlons(s,[(x,.075,0) for x in np.linspace(-half,half,count,endpoint=False)+pitch/2],
            1.24,(.30*pitch,.355))


def wall(seed, half, bottom, top, level, front):
    s = Masonry(seed)
    lights = []
    if level == 'hall':
        for x in (-5.,0.,5.):
            lights.append((x, 7.07, .34, 1.7))
        for x in (-5.,-2.5,0.,2.5,5.):
            lights.append((x, 11.75, .53, 3.2))
        if front:
            portal(s)
        for x in (-6.7,6.7):
            for i in range(32):
                d = .5-.11*(i//11)
                s.block((x,.24+i*.47,d-.12),(.46,.23,d),fine=4)
                if i in (10,21,31):
                    s.block((x,.48+i*.47,d-.08),(.54,.105,d+.12),
                            turn((1,0,0),.24), tone=PALE)
    elif level == 'gallery':
        lights = [(x,19.54,.42,2.43) for x in (-5.,-2.5,0.,2.5,5.)]
    else:
        for y in (3.6,8.05,12.4,16.6,21.5):
            if y+2.6 < top:
                lights.append((0.,y,.145,1.58))
        if level == 'watch':
            lights += [(x,24.25,.38,1.83) for x in (-2.,0.,2.)]
    holes = [(half+x,y,r,h) for x,y,r,h in lights]
    if front and level == 'hall':
        holes.append((half,.88,1.63,4.83))
    leaf(s,(-half,0),(half,0),bottom,top,.57,(0,1),holes=holes,
         size=(.74,1.53),wear=.029,**CHEAP)
    for x,y,r,h in lights:
        if r < .2:
            continue
        glazed(s,(x,y,0),(1,0,0),(0,0,1),r,h,front and x==0)
        s.block((x,y-.1,.015),(r+.25,.115,.285),tone=PALE)
        if h>3:
            s.bar([(x,y,-.22),(x,y+h-.1,-.22)],.112,.145,STONE,
                  up=(0,0,1),sides=6,tone=PALE)
    for y in (.48,6.24,10.85,15.38,20.58):
        if bottom < y < top-2 and level!='gallery':
            ledge(s,(-half,0),(half,0),y,(0,1),.14,.23)
    parapet(s,half,top)
    return s


def tier(seed, w, d, bottom, top, level):
    s = Masonry(seed)
    core(s,(0,(top+bottom)/2,0),(w-.52,(top-bottom)/2,d-.52))
    for i in range(4):
        rot = heading(i*np.pi/2)
        width, depth = (d,w) if i%2 else (w,d)
        side = wall(seed+i+1,width,bottom,top,level,i==0)
        s.join(side,rot,rot @ A(0,0,depth))
    for x in (-1,1):
        for z in (-1,1):
            quoins(s,x*w,z*d,bottom,top-.42,(x,z),.51,.55,.3)
    s.block((0,top-.14,0),(w,.17,d),fine=7,tone=A(.72,.66,.55))
    return s


def hall():
    s = tier(810,12.5,14.,-.85,17.1,'hall')
    s.join(tier(820,9.36,10.4,16.92,23.42,'gallery'))
    for sign in (-1,1):
        s.join(tier(840+sign*5,4.,4.06,-.91,21.94,'corner'), at=(sign*12,0,10))
        watch = sign==1
        s.join(tier(870+sign*5,4.62,4.62,-.94,27.96 if watch else 22.48,
                    'watch' if watch else 'corner'), at=(sign*12,0,-12))
    # Reuse the town's wind-weighted banner UVs. Set the short staff in the
    # centre of the watchtower so the finial stays below the 30 metre limit.
    pennant = flag(890,wide=3.6,tall=.87)
    s.join(pennant, heading(.52), (12,23.03,-12))
    return weather(s,0,2.45)


if __name__ == '__main__':
    out = sys.argv[1]
    os.makedirs(out,exist_ok=True)
    hall().save(out,'footly_hall')

