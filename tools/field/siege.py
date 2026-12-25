"""First Tumbleton modular siege kit. Run with the field tools' Python and NumPy."""
from math import cos, sin, tau
from random import Random
from town import Town, STONE, LIME, OAK, TILE, SLATE, DARK, WOOD, RED, TEAL, GOLD, RUSSET, OCHRE

r = Random(395)
m = Town(0)
b = m.box


def save(name):
    global m, b
    print(name, m.save("siege_" + name))
    m = Town(0)
    b = m.box


def skin(style, levels, n=12):
    prev = None
    for x, y, z, w, d in levels:
        row = [(x + w*cos(i*tau/n), y + d*sin(i*tau/n), z) for i in range(n)]
        if prev:
            for i in range(n):
                m.face(style, prev[i-1], prev[i], row[i], row[i-1], tone=.88+.1*cos(i*tau/n))
        prev = row
    for i in range(1,n-1):
        m.face(style, row[0], row[i], row[i+1])


for s in (-1,1):
    b(s*.51,-4.96,0,.127,10.4,.14,WOOD)
    for i in range(8):
        b(s*.51,-i*1.28,-.013,.15,.13,.17,DARK)
for i in range(28):
    b(0,-.36*i,.02,1.18,.093,.10,OAK)
save("ladder")
for i in range(40):
    b(0,17*(i+.5)/40,-.2,4,.43,.4+.2*i,STONE if i<9 else OAK)
    b(0,17*(i+.5)/40,.15+.2*i,4.1,.45,.05,WOOD,.84+r.random()*.16)
    if i%4==0:
        for s in (-1,1):
            b(2*s,17*(i+.5)/40,.2*i,.16,.2,1.25,WOOD)
save("steps")
for x in range(-71,71):
    near = 4 if -14<=x<14 or -21<=x<-16 else 0
    b(x+.5,-near/2,-.38,1,8-near,.38,OAK)
    for i in range(2):
        b(x+.25+i*.5,-near/2,-.047,.482,8-near,.046,WOOD,.67+r.random()*.28)
    if x%3==0 and abs(x)>4 and abs(x+18)>2:
        for z in (0,-3.7):
            if z==0 and near: continue
            b(x,z,-8,.32,.32,7.9,OAK)
            b(x,z,-.75,2.85,.39,.4,WOOD)
        if abs(abs(x)-27)>2: b(x,-3.92,0,2.83,.16,.69,OAK)
save("walk")
for s in (-1,1):
    b(s*1.32,0,.54,.28,7,.35,WOOD)
    for y in (-2.5,0,2.5):
        b(s*1.29,y,.7,.27,.3,2,OAK)
        b(s*1.52,y,0,.24,1.1,1.16,DARK)
m.roof(3,6.8,2.55,.91,WOOD,OAK)
b(0,-1,1.24,.52,10,.52,OAK)
b(0,-5.65,1.2,.61,.96,.61,DARK)
for i in (-2,2):
    b(0,i,1.5,.08,.11,1.7,DARK)
save("ram")
# Horse barrel, breast, poll, muzzle, mane, leather harness and saddle cloth.
skin(OAK,[(0,0,.76,.18,.56),(0,0,.92,.37,.94),(0,0,1.28,.41,1),(0,0,1.55,.32,.87),(0,0,1.61,.14,.78)])
skin(WOOD,[(0,-.62,1,.32,.35),(0,-.78,1.45,.28,.43),(0,-1,1.88,.2,.31),(0,-1.17,2.09,.15,.18)])
skin(OAK,[(0,-1.51,1.53,.081,.11),(0,-1.5,1.64,.135,.16),(0,-1.3,1.97,.19,.25),(0,-1.19,2.09,.14,.15)])
skin(DARK,[(0,-.42,1.49,.11,.1),(0,-.77,2,.064,.19),(0,-1.14,2.15,.07,.19)])
skin(DARK,[(0,1.21,.17,.1,.08),(0,1.1,.72,.14,.12),(0,.87,1.48,.1,.12)])
for s in (-1,1):
    skin(OAK,[(s*.11,-1.16,2,.07,.08),(s*.14,-1.13,2.25,.014,.01)],6)
    b(s*.401,0,.91,.055,1.03,.55,RED)
    b(s*.43,0,.93,.02,1.05,.055,GOLD)
    b(s*.17,-1.3,1.88,.048,.05,.052,DARK)
    b(s*.182,-1.19,1.73,.037,.056,.32,DARK)
b(0,0,1.55,.57,.73,.11,DARK)
save("horse")
skin(OAK,[(0,0,-1,.065,.07),(0,.06,-.65,.073,.07),(0,.03,-.45,.1,.11),(0,0,.21,.161,.19)],8)
skin(DARK,[(0,-.06,-1.05,.097,.145),(0,0,-.92,.083,.095)],8)
save("leg")
for s in (-1,1):
    b(s*6,0,-1,.7,12,6.5,STONE)
    b(s*4,6,-1,4,.7,6.5,STONE)
    b(s*2.1,6,0,.41,1,4.2,LIME)
    for j in range(4): b(s*(2.1+j),6.42,4.25,.91,.3,.69,LIME,.72)
b(0,-6,-1,12,.7,6.5,STONE)
b(0,6,4,4,.76,1.5,STONE)
b(0,0,5.1,12,12,.4,STONE)
m.face(OAK,(-6,6,5.1),(6,6,5.1),(6,-6,5.1),(-6,-6,5.1))
m.roof(12,12,5.5,2.1,SLATE,LIME)
save("shelter")
b(0,0,0,.61,.7,1.32,OAK)
b(0,0,1.32,.44,3,.25,WOOD)
b(0,.83,1.33,4,.23,.22,OAK)
for s in (-1,1):
    b(s*1.89,.81,1,.32,.46,1,DARK)
    b(s*.21,0,1.55,.084,3,.12,DARK)
save("engine")
for name,colour in (("green",SLATE),("black",RUSSET)):
    b(0,0,0,.082,.082,5.75,WOOD)
    skin(GOLD,[(0,0,5.7,.11,.11),(0,0,6.13,.006,.006)],6)
    for i in range(18):
        def point(k,z):
            return (k*.16,.19*sin(k*.55),z-.22*k/18+.07*cos(k*.35))
        for j in range(8):
            z=3.64+j*.235
            style=GOLD if j in (0,7) or abs(i-7)+abs(j-3.5)<3 else colour
            p=[point(i,z),point(i+1,z),point(i+1,z+.235),point(i,z+.235)]
            m.face(style,*p)
            m.face(style,*p[::-1])
    save(name)
b(0,0,0,7.3,.48,.42,OAK)
for x in (-3,-1,1,3): b(x,0,-.02,.21,.55,.47,DARK)
save("beam")
skin(OCHRE,[(0,0,.11,.34,.24),(0,0,.9,.21,.17),(0,0,1.34,.29,.22),(0,0,1.48,.12,.14)],9)
skin(RUSSET,[(0,0,1.37,.19,.19),(0,0,1.64,.164,.19),(0,0,1.73,.075,.08)],9)
for s in (-1,1): b(s*.11,0,0,.14,.26,.16,DARK)
save("civil")
b(0,0,-.16,14,3,.17,DARK,.47)
for i in range(22): b(r.uniform(-7,7),r.uniform(-1.2,1.2),0,.16,1.1,.09,OAK)
save("ditch")
skin(LIME,[(0,0,-.45,3.4,3.4),(0,0,2.14,2.67,2.67),(0,0,4.52,.08,.08)])
skin(RED,[(0,0,1.97,2.77,2.77),(0,0,2.19,2.65,2.65)])
b(0,0,4.5,.11,.11,.6,WOOD)
save("tent")
for i in range(28):
    x=-5.2+.38*i
    if abs(abs(x)-4)<1.45: continue
    b(x,0,0,.35,.2,r.uniform(1.16,1.85),WOOD,r.uniform(.74,1))
for s in (-1,1): b(1.3,s*.12,.63,8,.14,.2,OAK)
save("wall")
for i in range(5):
    b(0,r.uniform(-.45,.4),i*.27,r.uniform(4.8,6.1),.55,.28,WOOD)
for s in (-1,1): b(s*2,0,0,.35,1.1,1.85,OAK)
save("wreck")
b(0,0,0,.11,3.2,.11,OAK)
b(0,-1.67,0,.14,.42,.14,DARK)
save("bolt")
for name,w,d,z,style in (("inn",10,10,7,TILE),("forge",10,12,5,RUSSET),("sept",8,8,7,SLATE)):
    b(0,0,-.8,w,d,z+.8,LIME if name=="inn" else STONE)
    m.roof(w,d,z,3,style,LIME)
    for s in (-1,1):
        for i in (-2,-1,0,1,2):
            b(i*w*.246,s*d/2,0,.24,.26,z,OAK)
            if i!=2:
                for k in range(1 if z==5 else 2):
                    b((i+.5)*w*.246,s*d/2,1+k*3,1.18,.22,1.81,DARK)
                    b((i+.5)*w*.246,s*d/2,1+k*3,.1,.25,1.81,WOOD)
        b(0,s*d/2,3.34,w+.1,.35,.34,OAK)
    b(2,0,z-1,1.22,1.3,5,STONE)
    save(name)
for i in range(9):
    x=-3.76+.83*i
    h=r.uniform(1,4.5)
    b(x,0,-.2,.34,.34,h,WOOD)
    skin(OCHRE,[(x,0,h-.2,.19,.19),(x,0,h+.34,.01,.01)],5)
save("stakes")
for i in range(19): b(-2.85+i*.31,0,0,.3,.23,2.36,WOOD)
for s in (-1,1): b(0,0,1.15+s*.68,6,.4,.2,OAK)
save("cover")

# A mail coat, helm and slung heater shield. Limbs are instanced separately.
skin(DARK,[(0,0,.68,.28,.19),(0,0,.95,.205,.155),(0,0,1.31,.274,.18),(0,0,1.46,.2,.14)])
skin(OAK,[(0,0,.92,.233,.18),(0,0,1,.232,.173)])
skin(SLATE,[(0,0,1.41,.179,.15),(0,0,1.57,.154,.148),(0,0,1.73,.129,.129),(0,0,1.83,.023,.023)])
skin(DARK,[(0,0,1.55,.17,.167),(0,0,1.61,.16,.16)])
skin(GOLD,[(0,0,1.62,.162,.162),(0,0,1.64,.157,.157)])
skin(RED,[(0,.24,.73,.026,.022),(0,.24,1.12,.28,.065),(0,.24,1.47,.32,.085)])
b(0,.323,.93,.041,.021,.55,GOLD)
b(0,.327,1.27,.59,.026,.043,GOLD)
save("climber")
skin(DARK,[(0,0,0,.083,.083),(0,0,.9,.091,.091),(0,0,1,.077,.077)],8)
skin(SLATE,[(0,0,.06,.09,.09),(0,0,.24,.106,.106),(0,0,.62,.086,.086)],8)
skin(OAK,[(0,0,.88,.094,.094),(0,0,.96,.093,.093)],8)
save("limb")
