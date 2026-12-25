"""Market landmarks. Metres, Y up, origin at floor centre, street at +Z.

python market.py OUTPUT_DIR [market_inn market_forge market_sept]
"""
import os
import sys
import numpy as np

from pieces import A, GLOW, IRON, STONE, WOOD, Piece, core, heading, leaf, turn
from siege_town import CHEAP, glazed, ledge, quoins, weather
from town_homes import canopy, lime_wall, pantiles
from tumbleton import panel, shingles_at

OAK = A(.49, .39, .32)
CREAM = A(1.17, 1.04, .84)
BRASS = A(1.65, 1.05, .34)
CLAY = A(1.23, .57, .33)


def door(s, x, r, height):
    """Oak leaves with arched heads and a pair of ring handles."""
    for i in range(16):
        dx = (i - 7.5) * r / 8
        top = height - r + np.sqrt(r*r - dx*dx)
        s.bar([(x + dx, -.1, -.15), (x + dx, top, -.15)], r/8 - .004, .092,
              up=(0, 0, 1), tone=OAK * s.r.uniform(.75, 1.15), sides=8)
    for sign in (-1, 1):
        for y in (.38, height-r-.23):
            s.bar([(x + sign*r, y, -.1), (x + sign*.12, y, -.1)],
                  .092, .04, IRON, up=(0, 0, 1), tone=.63)
        angle = np.linspace(0, 2*np.pi, 16)
        ring = np.stack([x + sign*.16 + .085*np.cos(angle), 1.1 + .085*np.sin(angle),
                         -.074 + angle*0], 1)
        s.bar(ring, .023, .023, IRON, up=(0, 0, 1), rough=.001, seg=.023, tone=BRASS)
    s.block((x, .01, .12), (r+.16, .09, .31), tone=CREAM)


def trade_sign(s, x, smith):
    """A double-sided painted tankard or hammer in a timber frame."""
    s.bar([(x, 3.39, -.16), (x, 3.39, 1.6)], .11, .13, tone=OAK)
    s.bar([(x, 3.08, 0), (x, 3.39, .53)], .09, .09, tone=OAK)
    for z in (.72, 1.35):
        s.bar([(x, 3.09, z), (x, 3.4, z)], .032, .032, IRON, up=(1, 0, 0))
    s.block((x, 2.69, 1.03), (.052, .44, .52), slot=WOOD, wear=.006,
            tone=A(.16, .21, .2) if smith else A(.68, .12, .06))
    for y in (2.29, 3.09):
        s.block((x, y, 1.03), (.066, .043, .53), slot=WOOD, tone=OAK)
    for sign in (-1, 1):
        p = A(x + sign*.064, 2.68, 1.03)
        if smith:
            rot = turn((1, 0, 0), .66)
            for dy, h, w in ((.16, .07, .235), (-.075, .19, .033)):
                s.block(p + rot @ A(0, dy, 0), (.018, h, w), rot, wear=.002, tone=BRASS, slot=IRON)
        else:
            s.block(p, (.021, .19, .144), tone=BRASS, slot=IRON)
            s.block(p + A(0, .18, 0), (.028, .043, .17), tone=CREAM)
            s.bar([p + A(0, y, z) for y,z in ((.11,.12),(.11,.28),(-.1,.28),(-.1,.12))],
                  .037, .037, IRON, up=(1, 0, 0), tone=BRASS, seg=.034)


def hearth(s, x):
    """A recessed brick firebox, clinker bed and iron grate."""
    panel(s, (x-.93, .54, -.43), (1.86, 0, 0), (0, 1.84, 0), .064, STONE)
    s.block((x, .51, -.04), (1.05, .12, .42), tone=.57)
    for i in range(36):
        s.block((x+s.r.uniform(-.72,.72), s.r.uniform(.63,.74), s.r.uniform(-.31,.04)),
                (.11,.078,.084), heading(i), fine=4, slot=GLOW if i%3 == 0 else STONE,
                tone=A(1.8,.35,.06) if i%3 == 0 else A(.17,.12,.105))
    for dx in np.arange(-.72, .76, .18):
        s.bar([(x+dx,.6,.15), (x+dx,.9,.17)], .043, .043, IRON, up=(1,0,0))
    s.bar([(x-.85,.79,.16), (x+.85,.79,.16)], .063,.055,IRON)


def chapel_star(s):
    center = A(0, 4.35, .09)
    rot = turn((1,0,0), np.pi/2)
    s.lathe([(.78, -.09), (.76, .025), (.642, .072), (.63,.002), (.001,.002)],
            STONE, CREAM, 42, center, rot)
    s.lathe([(.625,.009), (.001,.009)], IRON, .18, 42, center, rot)
    for a in np.arange(7) * 2*np.pi/7:
        p = center + A(.59*np.sin(a), .59*np.cos(a), .057)
        s.bar([center + A(0,0,.057), p], .146, .052, IRON, up=(0,0,1),
              tone=BRASS, taper=(1,.06), rough=.002)


def facade(seed, kind, face, half, floor, eaves):
    s = Piece(seed)
    front = face == 0
    sept = kind == 'sept'
    smith = kind == 'forge'
    shop = smith and face in (0, 2)
    windows = (-half*.66, half*.66) if front else (-half*.58, 0., half*.58)
    if shop:
        windows = (-3.47,)
    openings = []
    if front or shop:
        entrance = (-1.1, .84, 2.85) if shop else (0., 1.04, 3.18 if sept else 2.84)
        x, r, h = entrance
        openings.append((half+x, -.08, r, h+.08))
        door(s, x, r, h)
    for x in windows:
        sill, r, h = (1.31, .32, 2.68) if sept else (1.04, .51, 1.44)
        openings.append((half+x, sill, r, h))
        glazed(s, (x,sill,0), (1,0,0), (0,0,1), r, h, front and x<0 and not sept)
        s.block((x,sill,.025), (r+.18,.075,.205), tone=CREAM)
    if shop:
        hearth(s, 2.11)
        openings.append((half+2.11,.57,.84,1.81))
    leaf(s, (-half,0), (half,0), -.86, floor, .48, (0,1), holes=openings, **CHEAP)
    ledge(s, (-half,0), (half,0), floor-.13, (0,1), .12, .2)
    if sept:
        if front:
            chapel_star(s)
        for x in (-half+.19, half-.19):
            s.block((x,2.05,.06), (.21,2.31,.2), tone=CREAM)
            s.block((x,4.4,.06), (.28,.12,.25), tone=CREAM)
    else:
        lime_wall(s, (-half,0), (half,0), floor, eaves-floor, (0,1), front,
                  A(.91,.785,.61) if smith else CREAM, .48, False,
                  A(.31,.52,.47) if smith else A(.92,.32,.17))
        if front or shop:
            trade_sign(s, .52 if smith else 1.86, smith)
            canopy(s, A(2.19 if smith else 0, 3.21, 0), 2.86 if smith else 3.14,
                   A(.69,.565,.36) if smith else A(.72,.125,.068))
        if front and not smith:
            for x in windows:
                canopy(s, A(x, 3.11, 0), 2.42, A(.94,.75,.49))
    return s


def sept_roof(s, y):
    """Lapped slate hips beneath an open lantern of patinated copper."""
    slate, copper = A(.385,.405,.455), A(.31,.52,.435)
    for k in range(4):
        face = Piece(748+k)
        face.block((0,y,4), (4.19,.153,.24), tone=CREAM)
        for row in range(16):
            t = row/16
            span = 4.16 - 3.52*t
            count = round(span*2/.29)
            dx = span*2/count
            x = np.linspace(-span+dx/2,span-dx/2,count)
            starts = np.stack([x, x*0+y+.1+t*2.62, x*0+span],1)
            ups = np.stack([-3.52*x/span, x*0+2.62, x*0-3.52],1)
            shingles_at(face, starts, np.tile(A(1,0,0),(count,1)), ups,
                        dx*1.13,.49,slate,0.,STONE,.042)
        face.bar([(4.17,y+.16,4.17),(.63,y+2.83,.63)],
                 .154,.155,STONE,tone=slate*1.32,sides=8,square=2)
        s.join(face,heading(k*np.pi/2))
    s.lathe([(5.88,y+.085),(.9,y+2.71)],STONE,slate*.76,4,R=heading(np.pi/4))
    s.block((0,y-.12,0),(4.02,.13,4.02),tone=.65)
    base = y+2.65
    s.lathe([(.95,base-.15),(.86,base+.1),(.86,base+.4),(.91,base+.44),
             (.9,base+.49),(.001,base+.49)],IRON,copper,8)
    for angle in np.arange(8)*np.pi/4:
        p = A(.76*np.sin(angle),base+.45,.76*np.cos(angle))
        s.bar([p,p+A(0,.91,0)],.126,.126,IRON,up=(1,0,0),tone=copper)
        s.block(p+A(0,.84,0),(.112,.106,.11),heading(angle),tone=BRASS*.47,slot=IRON)
        s.bar([p+A(0,.99,0),A(0,base+2.45,0)],.048,.048,IRON,tone=BRASS*.67)
    s.lathe([(.001,1.29),(.96,1.29),(.98,1.39),(.08,2.47)],IRON,copper,8,(0,base,0))
    s.lathe([(.075,2.43),(.17,2.61),(.072,2.76),(.006,3.17)],IRON,BRASS,12,(0,base,0))


def landmark(kind):
    # Half-width, half-depth, string course, eaves. The three footprints
    # are solid cover in StrandSiege.cpp. The open shelter sits separately.
    seed, w, d, floor, eaves = {
        'inn': (721, 5, 5, 3.57, 6.48),
        'forge': (731, 5, 6, 3.47, 5.83),
        'sept': (741, 4, 4, 5.4, 5.4),
    }[kind]
    s = Piece(seed)
    core(s, (0,(floor-.88)/2,0), (w-.49,(floor+.86)/2,d-.49))
    for face, depth in enumerate((d,w,d,w)):
        rot = heading(face*np.pi/2)
        wall = facade(seed+face+1, kind, face, d if face%2 else w, floor, eaves)
        s.join(wall, rot, rot @ A(0,0,depth))
    for x in (-1,1):
        for z in (-1,1):
            quoins(s, x*w, z*d, -.72, floor, (x,z), .44, .47, .24)
    if kind == 'sept':
        sept_roof(s, eaves)
    elif kind == 'inn':
        roof = Piece(seed+9)
        pantiles(roof, 2*w, d, eaves, .36, CLAY, CREAM, .48)
        s.join(roof, heading(np.pi/2))
    else:
        pantiles(s, 2*d, w, eaves, .32, CLAY*.74, CREAM*.78, .42)
        for side in (-1,1):
            for i in range(10):
                y = 5.96 + .24*i
                s.block((side*2.11, y, side*(d-.78)), (.63-.023*i,.126,.57-.02*i),
                        tone=CREAM*(1-.047*i), wear=.021)
            for y in (7.99,8.24):
                s.block((side*2.11,y,side*(d-.78)), (.5,.072,.46), tone=.61)
    return weather(s, 0, 1.64)


if __name__ == '__main__':
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for name in sys.argv[2:] or ('market_inn','market_forge','market_sept'):
        landmark(name.removeprefix('market_')).save(out, name)

