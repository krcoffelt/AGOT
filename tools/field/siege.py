"""First Tumbleton: the horse, the townsfolk and the climbers of the siege. Run with the field tools' Python and NumPy.

The siege works, the houses round the market and the flags are Nanite pieces from tools/battlefield/siege_works.py.
"""
from math import cos, sin, tau
from town import Town, OAK, SLATE, DARK, WOOD, RED, GOLD, RUSSET, OCHRE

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
skin(OCHRE,[(0,0,.11,.34,.24),(0,0,.9,.21,.17),(0,0,1.34,.29,.22),(0,0,1.48,.12,.14)],9)
skin(RUSSET,[(0,0,1.37,.19,.19),(0,0,1.64,.164,.19),(0,0,1.73,.075,.08)],9)
for s in (-1,1): b(s*.11,0,0,.14,.26,.16,DARK)
save("civil")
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
