import sys,time
T0=time.time()
exec(open('/home/user/work/cy.py').read())
for n in ('Plaster','Thatch'): MATS.append(mat(n,n))
sys.path.insert(0,'/home/user/work'); from ground import *
from mathutils import Vector, Matrix
V=sys.argv[1]; W,H,SPP=int(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]); EXP=float(sys.argv[5])
# eye (x, up, z), look (x,y,z), fov
SP=dict(town=((-196,2.0,34),(-330,8.5,-14),64),rise=((-20,3.2,-196),(-330,6,60),70),ford=((62,2.2,276),(-60,3,330),66),camp=((250,4,60),(420,3,-20),66),plan=((-300,150,330),(-440,0,-20),60),farm=((92,2.0,-150),(118,4,-196),66),main=((-128,5.5,64),(-420,9,-60),62),street=((-360,2.0,0),(-440,5,4),70))
SP['main']=((-214,2.6,66),(-420,11,-60),60); SP['rise']=((-62,3.0,-196),(-420,2,-60),58); SP['over']=((-150,46,120),(-470,0,-60),58)
e,l,fov=SP[V]
exec(open('/home/user/work/scene.py').read())
render(f'/home/user/work/h_{V}.jpg',W,H,SPP,EXP)
print('all',time.time()-T0)
