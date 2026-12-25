"""Covered market well with windlass, pail and common trough. Run market_well.py <out dir>."""
import os
import sys
import numpy as np
from pieces import A, Piece, GRASS, IRON, STONE, WOOD, heading, normals, turn, tuft
from siege_town import flags, weather
from tumbleton import drum, tiled

Z = -.47
AXLE = 1.94
OAK = A(.72,.65,.54)
ROPE = A(1.35,1.17,.78)
LIME = A(1.02,.99,.87)


def rod(s, path, d, slot=WOOD, tone=OAK, sides=10):
    s.bar(path,d,d,slot,up=(1,0,0) if path[0][0] == path[-1][0] else (0,1,0),
          tone=tone,sides=sides,rough=.013*d,square=2,seg=.055)


def stonework(s):
    flags(s,-2.13,2.13,-2.09,2.15,wide=(.39,.74),high=.096)
    drum(s,1.06,-.16,.19,(0,Z),.38,high=.36,wide=.51,wear=.019)
    drum(s,.965,.18,.829,(0,Z),.27,high=.237,wide=.434,wear=.022)
    # Cut each coping stone to its wedge, with a softened, projecting lip.
    for j in range(16):
        a = np.pi*j/8
        s.block((0,.911,0),(.164,.099,.204),wear=.019,fine=7,
                tone=LIME*s.r.uniform(.81,1.06))
        p,_,uv,c,f,k = s.parts.pop()
        p[:,0] *= (.854+p[:,2])/.854
        p[:] = (p+A(0,0,.854)) @ heading(a).T + A(0,0,Z)
        s.parts.append((p,normals(p,f),uv,c,f,k))
    # Keep the paving below the shaft hidden even on a slight grade.
    s.lathe([(.001,.083),(.74,.083),(.733,.806),(.681,.811),(.68,.095),(.001,.095)],
            STONE,.118,48,(0,0,Z))


def trough(s):
    s.block((0,.083,1.396),(1.47,.152,.554),wear=.036,fine=7,tone=.76)
    for side in (-1,1):
        s.block((side*1.31,.431,1.396),(.11,.271,.488),wear=.033,fine=7,tone=LIME*.94)
        for j in range(3):
            s.block(((j-1)*.803,.414,1.396+side*.399),(.401,.268,.094),
                    wear=.022,fine=7,tone=LIME*s.r.uniform(.76,.96))
    # A shallow dark green surface, slightly dimpled below the outfall.
    x,z = np.meshgrid(np.linspace(-1.237,1.237,56),np.linspace(1.065,1.723,19))
    dist = np.hypot(x,z-1.23)
    y = .548 + .004*np.sin(dist*55)*np.exp(-dist*3)
    p = np.stack((x,y,z),2).reshape(-1,3)
    i = (np.arange(18)[:,None]*56+np.arange(55)).ravel()
    f = np.r_[np.c_[i,i+56,i+1], np.c_[i+1,i+56,i+57]]
    s.add(p,p[:,::2],f,GRASS,A(.074,.133,.115)*(1+39*(p[:,1:2]-.548)))
    # A hollow oak runnel resting on the coping and a saddle on the rear wall.
    s.block((0,.821,.986),(.174,.145,.085),wear=.012,tone=.72)
    s.bar([(0,1.029,.245),(0,.944,1.239)],.266,.063,tone=.52)
    for x in (-.119,.119):
        s.bar([(x,1.08,.245),(x,.995,1.239)],.041,.139,tone=.68)


def canopy(s):
    for sign in (-1,1):
        x = sign*1.203
        s.block((x,.185,Z),(.195,.244,.21),wear=.029,tone=.92)
        s.bar([(x,.347,Z),(x,3.348,Z)],.209,.221,up=(0,0,1),tone=OAK)
        for y in (.509,1.764,2.115):
            s.block((x,y,Z),(.113,.031,.119),wear=.004,fine=4,slot=IRON,tone=.45)
        s.bar([(x,2.58,Z-1.063),(x,2.58,Z+1.063)],.159,.151,tone=OAK)
        for side in (-1,1):
            s.bar([(x,2.151,Z),(x,2.58,Z+side*.629)],.109,.116,tone=.71)
            s.bar([(x,3.299,Z),(x,2.46,Z+side*1.129)],.136,.149,tone=.64)
            rod(s,[(x-.111,2.585,Z+side*.626),(x+.111,2.585,Z+side*.626)],.034,IRON,.51)
    for dz,y in ((0,3.249),(-.958,2.537),(.958,2.537)):
        s.bar([(-1.497,y,Z+dz),(1.497,y,Z+dz)],.135,.128,tone=.56)
    roof = Piece(811)
    tiled(roof,2.652,.983,2.696,.724,(.73,.375,.245),over=.216,lost=.009)
    s.join(roof,heading(np.pi/2),(0,0,Z))


def windlass(s):
    # Oak roller on through-pins with a forged crank and a turned grip.
    rod(s,[(-1.432,AXLE,Z),(1.506,AXLE,Z)],.098,IRON,.54,16)
    rod(s,[(-1.046,AXLE,Z),(1.046,AXLE,Z)],.216,WOOD,.82,24)
    for sign in (-1,1):
        for x,r in ((.979,.119),(.303,.16),(1.343,.089)):
            s.lathe([(.044,-.031),(r,-.031),(r,.031),(.044,.031)],IRON,.49,24,
                    (sign*x,AXLE,Z),turn((0,0,1),np.pi/2))
    rod(s,[(1.465,AXLE,Z),(1.465,1.636,Z+.285)],.076,IRON,.55)
    rod(s,[(1.431,1.636,Z+.285),(1.844,1.636,Z+.285)],.041,IRON,.53)
    rod(s,[(1.537,1.636,Z+.285),(1.814,1.636,Z+.285)],.072,WOOD,.94)
    a = np.linspace(2*np.pi*17,0,360)
    coil = np.stack((np.linspace(-.242,.242,len(a)),AXLE+.128*np.sin(a),Z+.128*np.cos(a)),1)
    s.bar(coil,.027,.027,up=(1,0,0),square=2,sides=7,seg=.012,rough=.001,tone=ROPE)
    x,z = .242,Z+.128
    rod(s,[(x,1.94,z),(x,1.445,z)],.026,WOOD,ROPE)
    s.lathe([(.017,1.454),(.037,1.474),(.036,1.519),(.013,1.534)],WOOD,ROPE,12,(x,0,z))
    for j in range(16):
        # Separate tapered staves with a darkened interior.
        s.lathe([(.136,.84),(.188,1.218),(.165,1.218),(.116,.84)],WOOD,
                s.r.uniform(.58,.94),4,(x,0,z),heading(j*np.pi/8),span=.384)
    s.lathe([(.001,.84),(.139,.84),(.139,.867),(.001,.867)],WOOD,.54,24,(x,0,z))
    for y,r in ((.91,.149),(1.156,.183)):
        s.lathe([(r-.01,y-.017),(r+.005,y-.017),(r+.005,y+.017),(r-.01,y+.017)],
                IRON,.53,24,(x,0,z))
    bail = [(x+.194*np.cos(t),1.158+.305*np.sin(t),z) for t in np.linspace(0,np.pi,20)]
    rod(s,bail,.016,IRON,.55)


def market_well():
    s = Piece(1517)
    stonework(s)
    trough(s)
    canopy(s)
    windlass(s)
    for i,(x,z) in enumerate(((-1.38,.86),(-1.06,.56),(-1.54,1.73),(.88,.679),
                              (1.26,.71),(1.63,1.17),(-1.41,-.83),(.43,-1.53),
                              (-.27,-1.53),(-.78,-1.22),(1.34,-.17),(-1.51,-.33))):
        s.join(tuft(940+i,29,s.r.uniform(.16,.37),.102,[A(.19,.248,.06),A(.27,.31,.064)],
                    wide=.011,droop=1.,heads=4),heading(i),(x,.039,z))
    return weather(s,-.21,.95)


if __name__ == '__main__':
    os.makedirs(sys.argv[1],exist_ok=True)
    market_well().save(sys.argv[1],'market_well')

