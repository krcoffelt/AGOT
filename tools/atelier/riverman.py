"""A riverman of the blacks: the first soldier after a hard year. Iron instead of brass, rust, dents, and plates riveted over the holes."""
from armor2 import *
class River(Full):
    DENTS=dict(helm=(('leaf','brow'),9,(.012,.026),(.0030,.0075)),arms=(('cop','lame','spl','bre'),26,(.010,.022),(.0025,.0060)),legs=(('greave','knee'),22,(.012,.026),(.0030,.0070)))
    def __init__(s,recipe,fast=False):
        super().__init__(recipe,fast); s.steel=M.metal('steel',(.31,.30,.285),.38,.78,1.6,1.5,1.0); s.dark=M.metal('dark',(.20,.195,.19),.44,.85,1.4,1.,1.,hammer=.6); s.brass=M.metal('ironwork',(.17,.155,.14),.46,.80,1.,.8,1.2); s.rb=dome('riv_iron',.0042,.0030,s.brass); s.rs=dome('riv_steel2',.0040,.0028,s.dark)
    def helm(s):
        super().helm(); D=s.D                                                                # two mends, cut from other men's armour
        for i,(t0,q0,a,b,rot) in enumerate(((.55,.42,.30,.17,.25),(4.35,.34,.26,.20,-.35))):
            u=np.linspace(-1,1,26); U,V_=np.meshgrid(u,u); x=np.sign(U)*np.abs(U)**.9*a; y=np.sign(V_)*np.abs(V_)**.9*b; c,z=math.cos(rot),math.sin(rot); T=t0+x*c-y*z*1.4; Q=np.clip(q0+x*z*.6+y*c,.02,.93); f=lambda T,Q:D(T,Q); du=f(T+1e-3,Q)-f(T-1e-3,Q); dv=f(T,Q+1e-3)-f(T,Q-1e-3); n=nrm(np.cross(du,dv)); rag=noise(np.stack([U,V_,0*U+i],-1).reshape(-1,3),2.5,2).reshape(U.shape); P=f(T,Q)+n*(.0052+.0008*rag)[...,None]; gridmesh(f'patch{i}',P,s.dark if i else s.steel,thick=.0018,offset=1,bevel=.0005)
            r=np.r_[[(2,j) for j in range(2,24,5)],[(23,j) for j in range(2,24,5)],[(j,2) for j in(8,13,18)],[(j,23) for j in(8,13,18)]]; s.rivets(P[r[:,0],r[:,1]]+n[r[:,0],r[:,1]]*.0016,n[r[:,0],r[:,1]],s.rs,.95,f'patch{i}')
    def dent(s,g,H,seed=11):
        """push the same hollows through every layer, rivets included"""
        if g not in s.DENTS: return
        pre,n,(r0,r1),(d0,d1)=s.DENTS[g]; rng=np.random.default_rng(seed); src=[h for h in H if h.name[2:].startswith(pre)]; C_,N_=[],[]
        for _ in range(n): m=src[rng.integers(len(src))].data; v=m.vertices[int(rng.integers(len(m.vertices)))]; C_.append(v.co[:]); N_.append(v.normal[:])
        C_,N_=np.array(C_),np.array(N_); mid=np.array([0,0,0]); R_=rng.uniform(r0,r1,n); D_=rng.uniform(d0,d1,n)
        ax=dict(helm=lambda c:nrm(c-np.array([0,-.002,1.72]))).get(g,lambda c:None)
        for i in range(n):                                                                  # always inward: towards the limb or head
            if g=='helm': N_[i]=ax(C_[i])
            else: o=min(src,key=lambda h:np.linalg.norm(np.array(h.data.vertices[len(h.data.vertices)//2].co)-C_[i])); k=np.array([w.co[:] for w in list(o.data.vertices)[::37]]).mean(0); N_[i]=N_[i]*np.sign((C_[i]-k)@N_[i]+1e-9)
        for h in H:
            k=len(h.data.vertices); a=np.empty(k*3,np.float32); h.data.vertices.foreach_get('co',a); p=a.reshape(-1,3).astype(float); o=0*p
            for c,nn,r,d in zip(C_,N_,R_,D_): q=((p-c)**2).sum(1)/r**2; m=q<9; o[m]-=nn*(d*(np.exp(-q[m]**1.4)-.16*np.exp(-(np.sqrt(q[m])-1.45)**2/.10)))[:,None]
            h.data.vertices.foreach_set('co',(p+o).astype(np.float32).ravel()); h.data.update()
