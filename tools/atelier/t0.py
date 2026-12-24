from base import *
from cast import CAST
import time; t=time.time()
r=dict(CAST['oster']); P=pe.person(r); print('person',time.time()-t, P['p'].shape,P['fv'].shape)
p=P['p']; print(p.min(0),p.max(0)); print({k:np.round(v,3).tolist() for k,v in vars(pe.sol).items() if k in('SH','EL','WR','HA','HI','KN','AN')})
keep=pe.skin_faces(); used,q=np.unique(P['fv'][keep],return_inverse=True); q=q.reshape(-1,4)
print('body verts',len(used)); 
for n in ('eyes_high-poly','eyelashes_eyelashes01','eyebrows_eyebrow012'):
    v,f,uv,ref=pe.proxy(P,n); print(n,len(v),v.min(0),v.max(0))
