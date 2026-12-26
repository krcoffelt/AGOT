"""Kitchen gardens in the gaps behind Tumbleton's houses. Run yard.py <out dir> [yard_a|yard_b]."""
import os
import sys
import numpy as np
from pieces import A, Piece, GRASS, WOOD, barrel, heading, tuft, unit
from tumbleton import leaves, flower, grid

UP = A(0, 1, 0)
HERB = ((.14, .24, .065), (.24, .32, .09), (.13, .21, .05), (.24, .29, .075))
SAGE = ((.15, .25, .115), (.22, .29, .14), (.28, .34, .13))


def stick(s, a, b, d, tone=.78):
    s.bar([a, b], d, d, up=(0, 0, 1) if a[0] == b[0] else UP,
          rough=.004, square=2, sides=6, seg=.31, tone=tone, taper=(1., .85))


def fence(s, a, b, woven=True):
    a, b = A(*a), A(*b)
    perp = unit(np.cross(b - a, UP))
    count = int(np.ceil(np.linalg.norm(b - a) / (.43 if woven else 1.36)))
    posts = np.linspace(a, b, count + 1)
    for p in posts:
        stick(s, p - .16 * UP, p + UP * s.r.uniform(.78, 1.02), .082 if woven else .115)
    if woven:
        for j in range(10):
            path = [p + perp * .077 * (-1)**(i+j) + UP * (.083 + j*.067 + s.r.uniform(-.01,.01))
                    for i, p in enumerate(posts)]
            s.bar(path, .045, .057, rough=.003, square=2, sides=5, seg=.096,
                  tone=A(1,.91,.74)*s.r.uniform(.7,1.14))
    else:
        for y in (.26,.66):
            stick(s, a + y*UP, b + y*UP, .093)


def greens(s, p, leek):
    # Curved, folded leaves in a spiral. Short upright leaves close the cabbage heart.
    scale = s.r.uniform(.77,1.16)
    for i in range(10):
        a = 2.4*i + s.r.normal(0,.2)
        f, w = A(np.sin(a),0,np.cos(a)), A(np.cos(a),0,-np.sin(a))
        t = np.linspace(0,1,6)
        if leek:
            radius = .26 * t**2 * s.r.random()
            y = t * s.r.uniform(.43,.74) - .16*t**4
            width = .023 * (1 - .96*t**4)
            tone = A(.19,.31,.135)
        else:
            radius = (.29-.019*i)*t - .077*(i/9)*t**4
            y = (.45+.011*i)*t - (.36-.021*i)*t**3
            width = .117 * np.array([.1,.5,.91,1,.85,.15])
            tone = A(.14,.26,.12) + A(.16,.12,.015)*(i/9)
        c = np.outer(radius,f) + np.outer(y,UP)
        edge = np.outer(width,w)
        fold = np.outer(width*.23,UP)
        verts = np.stack((c-edge+fold,c,c+edge+fold),1).reshape(-1,3)
        colors = tone * np.repeat(.45 + .67*t,3)[:,None] * s.r.uniform(.8,1.2)
        s.add(verts*scale+p, np.zeros((18,2)), grid(6,3), GRASS, colors)


def bed(s, x, z, length, leek=False, across=False):
    # Low earthen beds sink into the ground so an uneven verge can meet the timber.
    patch = Piece(s.r.integers(2**31))
    patch.block((0,-.07,0), (length/2,.20,.58), wear=.041, fine=11, tone=A(.26,.177,.109))
    for sign in (-1,1):
        patch.bar([(-length/2,.061,sign*.58),(length/2,.061,sign*.58)],.048,.22,sides=8,tone=.73)
        patch.bar([(sign*length/2,.061,-.6),(sign*length/2,.061,.6)],.049,.22,sides=8,tone=.82)
    for u in np.linspace(-length/2+.29,length/2-.29,round(length/(.36 if leek else .52))):
        for v in (-.255,.255):
            greens(patch, A(u+s.r.normal(0,.022),.112,v+s.r.normal(0,.033)), leek)
    s.join(patch,heading(np.pi/2 if across else 0),(x,0,z))


def crown(s, p, size, n, blooming=False):
    d = unit(s.r.normal(size=(n,3)))
    q = s.r.uniform(.34,1,(n,1))**.62
    tips = p + d * size * q
    leaves(s,tips,.118,HERB if blooming else SAGE,d,.64+q[:,0]*.42)
    if blooming:
        for top in tips[(d[:,1]>.32)&(q[:,0]>.9)][:17]:
            flower(s,top,.049,6,(1.35,.84,.24),(.63,.27,.07))


def shrub(s,x,z,k):
    root = A(x,-.07,z)
    for a in np.arange(5)*1.257:
        tip = root + k*A(.27*np.sin(a),s.r.uniform(.48,.86),.26*np.cos(a))
        stick(s,root,tip,.036)
        crown(s,tip,k*A(.32,.43,.31),335,True)


def apple(s):
    root = A(-2.62,-.19,-1.43)
    fork = root + A(.12,1.47,.07)
    stick(s,root,fork,.175,.52)
    for i in range(8):
        a = i*2.4
        tip = fork + A(.79*np.sin(a),s.r.uniform(.41,1.28),.81*np.cos(a))
        s.bar([fork-.23*UP,tip-.41*UP,tip],.082,.082,sides=7,square=2,taper=(1,.37),tone=.56)
        crown(s,tip,A(.67,.68,.68),1320)
        for _ in range(6):
            b = tip + unit(s.r.normal(size=3)-UP)*.52
            s.lathe([(.002,-.047),(.047,-.029),(.055,.014),(.03,.052),(.002,.042)],
                    GRASS,A(.68,.139,.041)*s.r.uniform(.78,1.2),7,b)


def peas(s):
    for x in np.linspace(-3.48,-.84,6):
        for z in (-1.78,-1.04):
            end = A(x,1.78,-1.41)
            stick(s,A(x,-.11,z),end,.045)
            for t in (.22,.43,.68,.86):
                crown(s, A(x,0,z)*(1-t)+end*t,A(.23,.26,.2),136)
    stick(s,A(-3.69,1.69,-1.41),A(-.63,1.69,-1.41),.066)


def garden(second):
    s = Piece(623 if second else 622)
    fence(s,(-4.24,0,-3.13),(4.24,0,-3.13),not second)
    for side in (-1,1):
        fence(s,(side*4.24,0,-3.05),(side*4.24,0,2.99),second)
    if second:
        apple(s)
        for i,x in enumerate((-.46,1.18,2.82)):
            bed(s,x,.54,4.24,i==1,True)
        for x in (-3.48,-2.43,-1.48,.17,1.13):
            shrub(s,x,-2.43,s.r.uniform(.63,.91))
        for k in range(5):
            for j in range(8-k):
                z = .3 + .154*(j+k*.5)
                stick(s,A(-3.74,.065+.138*k,z),A(-2.62+s.r.uniform(-.1,.12),.065+.138*k,z),.158,s.r.uniform(.5,1.1))
        barrel(s,(-3.36,.476,2.15),heading(.6),1.12)
        barrel(s,(-2.64,.33,2.33),heading(.9),.80)
    else:
        for side in (-1,1):
            fence(s,(side*4.18,0,3.06),(side*.65,0,3.06))
            bed(s,side*2.14,1.15,3.06,side>0)
        bed(s,2.14,-1.18,3.06)
        peas(s)
        for x in (-3.33,-2.57,-1.67,-.75,.24,1.1,1.93):
            shrub(s,x,-2.43,s.r.uniform(.58,.89))
        for x,z,k in ((3.5,-2.47,1.03),(2.79,-2.49,.9)):
            barrel(s,(x,.42*k,z),heading(x),k)
    # Weeds at the foot of the fence, leaving the paths bare.
    for i in range(44):
        weed = tuft(830+i,19,.37,.092,[A(*t) for t in HERB],wide=.015,droop=.69,heads=2)
        s.join(weed,heading(i),((-1)**i*3.97,0,s.r.uniform(-2.83,2.86)))
    return s


if __name__ == '__main__':
    out = sys.argv[1]
    os.makedirs(out,exist_ok=True)
    for name in sys.argv[2:] or ('yard_a','yard_b'):
        if name not in ('yard_a','yard_b'):
            raise ValueError(name)
        garden(name=='yard_b').save(out,name)
