"""Open warehouse at the market. Run python refuge.py <out dir>.

Metres, Y up. Floor at zero, main gate towards -Z. The wall axes, clear
opening and beam soffits follow the CoverBoxes in Core/StrandSiege.cpp.
"""
from pathlib import Path
import sys
import numpy as np

from pieces import A, BACK, GLOW, IRON, STONE, WOOD, Piece, barrel, heading, leaf, turn
from siege_town import quoins, weather
from town_homes import pantiles
from tumbleton import panel

UP = A(0,1,0)
FRONT = A(0,0,-1)


def masonry(s, a, b, normal, low=-1.25):
    """Mortar backing and exposed rubble courses, with a dressed interior face."""
    a, b, normal = A(*a), A(*b), A(*normal)
    width = np.linalg.norm(b-a)
    along = (b-a)/width
    angle = np.arctan2(normal[0],normal[1])
    p = (a+b)/2
    s.block((p[0],(low+6.8)/2,p[1]),(width/2,(6.8-low)/2,.32),
            heading(angle), fine=7, wear=.006, tone=A(.66,.62,.53))
    leaf(s,a+normal*.35,b+normal*.35,low,6.8,.38,normal,
         size=(.52,1.12),wear=.028,fine=4,skip=BACK)
    e = A(along[0],0,along[1])
    o = A(normal[0],0,normal[1])
    panel(s,A(b[0],low,b[1])-.35*o,-e*width,UP*(6.8-low),
          A(.74,.68,.56),STONE,.018,.26)
    for level in (.28,5.55,6.64):
        if level < low: continue
        mid = A(p[0],level,p[1]) + o*.36
        s.bar([mid-e*width/2,mid+e*width/2],.18,.21,STONE,up=o,
              tone=A(1.16,1.08,.97),sides=8,seg=.45)


def grilled(s, center, out):
    """Deep black vent, iron grille, projecting sill and cap."""
    e = np.cross(UP,out)
    c = center + out*.42
    panel(s,c-e*.39-UP*.64,e*.78,UP*1.28,A(.038,.04,.038),IRON,0,.5)
    for q in (-1,1):
        edge = c+q*e*.46
        s.bar([edge-UP*.63,edge+UP*.63],.16,.24,STONE,up=out,tone=1.04,sides=8)
        level = c+UP*q*.68
        s.bar([level-e*.66,level+e*.66],.19,.33,STONE,up=out,tone=1.22,sides=8)
        s.bar([c+UP*.32*q-e*.4+out*.05,c+UP*.32*q+e*.4+out*.05],
              .05,.055,IRON,up=out,sides=6,tone=.44)
    for i in range(-2,3):
        p = c+e*i*.145 + out*.035
        s.bar([p-UP*.6,p+UP*.6],.036,.045,IRON,up=out,sides=5,tone=.56)


def entrance(s):
    """Two iron-bound doors folded back flat against the street facade."""
    for q in (-1,1):
        for k in range(14):
            s.block((q*2.24,-.3+k*.397,-6),(.235,.195,.5),fine=4,
                    wear=.016,tone=s.r.uniform(1.,1.3))
        for i in range(10):
            x = q*(2.22+.192*i)
            s.bar([(x,.09,-6.61),(x,4.97,-6.61)],.19,.115,up=FRONT,
                  sides=8,tone=s.r.uniform(.44,.73),rough=.007,seg=.4)
        s.bar([(q*2.22,.42,-6.69),(q*3.93,4.65,-6.69)],.15,.1,
              up=FRONT,sides=8,tone=.76)
        for y in (.42,2.45,4.65):
            s.bar([(q*2.1,y,-6.77),(q*4.06,y,-6.77)],.125,.055,IRON,
                  up=FRONT,tone=.48,sides=8,taper=(1.45,.6))
            for x in (2.23,2.72,3.36,3.91):
                s.lathe([(.042,0),(.036,.032),(.003,.052)],IRON,.65,8,
                        (q*x,y,-6.79),turn((1,0,0),-np.pi/2))
        grilled(s,A(q*4.97,3.72,-6),FRONT)
        # Oil lanterns under the springing stones.
        x = q*4.65
        s.bar([(x,2.97,-6.3),(x,2.97,-7.04)],.07,.07,IRON,sides=6,tone=.5)
        s.lathe([(.075,0),(.18,.15),(.15,.49),(.04,.63)],IRON,.55,8,(x,2.33,-6.9))
        s.lathe([(.183,.15),(.155,.47)],GLOW,A(1.45,.87,.36),8,(x,2.33,-6.9))
        for i in range(4):
            a = i*np.pi/2
            p = A(x+.164*np.cos(a),2.47,-6.9+.164*np.sin(a))
            s.bar([p,p+UP*.35],.022,.022,IRON,up=FRONT,sides=5,tone=.4)
    # A shallow relieving arch above a 4 m clear lintel.
    s.block((0,5.29,-6.03),(2.54,.17,.53),tone=1.18,wear=.012)
    for i in range(-7,8):
        angle = i*.096
        radius = 3.36
        s.block((radius*np.sin(angle),2.96+radius*np.cos(angle),-6.46),
                (.154,.31 if i else .42,.17 if i else .24),
                turn((0,0,1),-angle),wear=.018,tone=s.r.uniform(1.04,1.35))


def stores(s):
    for k in range(4):
        barrel(s,(-5.05+.84*(k%2),.54,5.06-.82*(k//2)),np.eye(3),1.22)
    for x,y,z in ((4.93,.51,4.88),(3.76,.51,4.78),(4.68,1.51,4.88)):
        s.block((x,y,z),(.52,.49,.48),slot=WOOD,tone=.64,wear=.01)
        for q in (-1,1):
            s.bar([(x-.55,y+q*.39,z-.51),(x+.55,y+q*.39,z-.51)],.13,.075,
                  up=FRONT,sides=6,tone=.83)
        s.bar([(x-.47,y-.34,z-.52),(x+.47,y+.34,z-.52)],.12,.07,
              up=FRONT,sides=6,tone=.76)


def market_refuge():
    s = Piece(762)
    masonry(s,(-6,6),(6,6),(0,1))
    for q in (-1,1):
        masonry(s,(6*q,6*q),(6*q,-6*q),(q,0))
        masonry(s,(4*q+2,-6),(4*q-2,-6),(0,-1))
        for z in (-6,6):
            quoins(s,6.35*q,6.35*np.sign(z),-.92,6.78,(q,np.sign(z)),.49,.55,.31,.054)
        for k in (-3.85,0,3.85):
            grilled(s,A(6*q,3.78,k),A(q,0,0))
        for z in (-4.78,-2.38,0,2.38,4.78):
            s.bar([(q*5.56,0,z),(q*5.56,5.28,z)],.26,.25,up=FRONT,tone=.54)
            s.bar([(q*5.56,4.04,z),(q*4.45,5.24,z)],.21,.21,up=FRONT,tone=.56)
    masonry(s,(2,-6),(-2,-6),(0,-1),5.15)
    entrance(s)
    for k in (-3.85,0,3.85):
        grilled(s,A(k,3.78,6),-FRONT)
    for z in (-4.78,-2.38,0,2.38,4.78):
        s.bar([(-5.84,5.29,z),(5.84,5.29,z)],.31,.34,up=FRONT,tone=.58,sides=8)
    for z in np.linspace(-5.65,5.65,33):
        s.bar([(-5.84,5.5,z),(5.84,5.5,z)],.36,.12,tone=s.r.uniform(.5,.78),sides=8,seg=.65)
    stores(s)
    roof = Piece(763)
    pantiles(roof,12.8,6.38,6.83,.39,A(.84,.67,.51),A(.86,.79,.68),.52)
    s.join(roof,heading(np.pi/2))
    # Weathered stone must stay outside the exact collision opening.
    for p,*_ in s.parts:
        if p[:,1].min() >= 5.1: continue
        edge = p[:,2]<-5.4
        p[edge,0] = np.sign(p[edge,0])*np.maximum(2.,np.abs(p[edge,0]))
    return weather(s,0,2.1)


if __name__ == '__main__':
    out = Path(sys.argv[1])
    out.mkdir(exist_ok=True, parents=True)
    market_refuge().save(out,'market_refuge')
