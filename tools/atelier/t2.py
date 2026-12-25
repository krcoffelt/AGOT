from body import *; from head import FACE
import time; t=time.time(); pose(); b=Body(FACE); print('body',time.time()-t); hp=b.p[(b.p[:,1]>1.62)&(np.abs(b.p[:,0])<.1)]
for y in (1.80,1.77,1.74,1.71,1.68,1.65,1.60,1.55,1.50,1.46): q=b.p[(np.abs(b.p[:,1]-y)<.008)&(np.abs(b.p[:,0])<.25)]; print(y,'x',np.round(np.abs(q[:,0]).max(),3),'z',np.round([q[:,2].min(),q[:,2].max()],3)) if len(q) else 0
ys,th,R=b.ring(b.torso_t,.80,1.46,34,72); print('ring',time.time()-t); print(np.round(R[::4,::9],3)); 
for S in 'L': J=arm_frame(S); l=Limb(b,b.arm_t[S],J[:3],A(1.,.15,0)); print(np.round(l.R[::9,::8],3),l.len,[np.round(j,3) for j in J])
