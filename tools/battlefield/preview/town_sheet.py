import sys
exec(open('/home/user/work/cy.py').read())
import os
for n in ('Plaster','Thatch'):
    MATS.append(mat(n,n) if os.path.exists(S+f'T_Ground_{n}_BaseColor.jpg') else mat(n,rough=.92))
if not os.path.exists(S+'T_Ground_Plaster_BaseColor.jpg'):
    MATS[5].node_tree.nodes
which=sys.argv[1]
g=300.; P=np.array([[-g,0,-g],[g,0,-g],[g,0,g],[-g,0,g]]); put(mesh('g',P,np.tile([0,1,0],(4,1)),P[:,[0,2]]/3,np.ones((4,3))*.8,np.array([[0,2,1],[0,3,2]]),[0,0],[mat('Meadow','Meadow')]),0,0,0)
H=np.pi/2
if which=='wall':
    for n,x,z,y in (('walltower_a',-26,0,-H),('townwall',-14,0,-H),('walltower_b',-2,0,-H),('gate',12,0,-H),('postern',34,0,-H)): put(load(n),x,0,z,y)
    c=((2,3.2,34),(3,7.5,0),68)
elif which=='houses':
    for i,n in enumerate(['house_a','house_b','house_c','house_d','house_e','house_f','house_burnt']): put(load(n),-27+i*9,0,0,0)
    c=((0,5,27),(0,4.6,0),82)
elif which=='country':
    for n,x,z,y in (('farm_burnt_a',-24,-4,.5),('farm_burnt_b',-13,-5,-.3),('barn_burnt',0,-6,.4),('barn',12,-7,-.5),('windmill',26,-8,-.9),('rick',-6,6,0),('fence',4,5,H)): put(load(n),x,0,z,y)
    c=((0,5,27),(0,4.6,0),82)
elif which=='big':
    for n,x,z,y in (('keep',-14,0,-H+.5),('sept',12,2,.2)): put(load(n),x,0,z,y)
    c=((0,4,42),(0,11,0),66)
elif which=='trees':
    for n,x,z,y in (('oak_a',-13,-2,0),('oak_b',-2,-3,0),('willow',8,-1,0),('hedge_a',17,3,.5),('tent_a',-8,8,0),('tent_b',-2,8,.5),('tent_c',3,8,-.4),('standard_hightower',-14,8,-H),('stall',8,9,0)): put(load(n),x,0,z,y)
    c=((0,3.6,24),(0,4,0),76)
else:
    for i,n in enumerate(['meadow_a','meadow_b','meadow_c','pasture','flowers_a','flowers_b','stubble','hay']): put(load(n),(i%4-1.5)*2.5,0,(i//4-.5)*2.7)
    c=((0,2.6,5.4),(0,.1,.1),62)
sky(24,130,.22); cam(*c); render(f'/home/user/work/t_{which}.jpg',1600,820,14,-.4)
