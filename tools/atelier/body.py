from scene import *
from scipy.ndimage import gaussian_filter1d, gaussian_filter
from scipy.spatial import ConvexHull
sol=pe.sol; RZ=lambda t:np.array([[math.cos(t),-math.sin(t),0],[math.sin(t),math.cos(t),0],[0,0,1]])
def pose(spread=.10,bend=.085):
    """stand easy: arms hanging, elbows a little bent. set before anything reads the skeleton"""
    f=lambda p:sol.SH+RZ(spread)@(RZ(-sol.SPREAD)@(p-sol.SH)); el,wr,ha=f(sol.EL),f(sol.WR),f(sol.HA); wr=wr+A(0,.012,bend); ha=ha+A(0,.03,bend*1.45); sol.EL,sol.WR,sol.HA=el,wr,ha
class Body:
    def __init__(s,recipe):
        from mathutils.bvhtree import BVHTree
        s.P=P=pe.person(recipe); keep=pe.skin_faces(); s.f=P['fv'][keep]; s.p=P['p']; rn=[j[0] for j in sol.JOINTS]; s.dom=np.array(rn)[P['w'].argmax(1)]; s.T=lambda sel:BVHTree.FromPolygons(s.p.tolist(),[q.tolist() for q in s.f if sel[q].all()])
        arm=np.array([d[:3]=='arm' or d[:3]=='han' for d in s.dom]); hd=s.dom=='head'; s.torso_t=s.T(~arm&~hd); s.head_t=s.T(~arm&(s.p[:,1]>1.40)); s.arm_t={k:s.T(np.array([(d[:3] in('arm','han') and d[-1]==k) or d=='chest' for d in s.dom])&(s.p[:,0]*(1 if k=='L' else -1)>.12)) for k in 'LR'}; s.leg_t={k:s.T(np.array([(d[:3] in('leg','foo') and d[-1]==k) for d in s.dom])) for k in 'LR'}
    def cast(s,tree,org,d,far=.6):
        """outermost hit along each ray, distance from org; nan when it misses"""
        from mathutils import Vector
        o=np.broadcast_to(org,d.shape).reshape(-1,3); D=d.reshape(-1,3); r=np.full(len(D),np.nan)
        for i,(a,b) in enumerate(zip(o,D)): h=tree.ray_cast(Vector(a+b*far),Vector(-b),far); r[i]=far-h[3] if h[0] is not None else np.nan
        return r.reshape(d.shape[:-1])
    def ring(s,tree,y0,y1,ny,nt,axis=lambda y:(0,0),hull=True,sm=(2,2)):
        ys=np.linspace(y0,y1,ny); th=np.arange(nt)/nt*2*np.pi; R=np.zeros((ny,nt)); d=np.stack([np.sin(th),0*th,np.cos(th)],-1)
        for i,y in enumerate(ys):
            ax=axis(y); r=s.cast(tree,A(ax[0],y,ax[1]),d); ok=~np.isnan(r); r=np.interp(th,th[ok],r[ok],period=2*np.pi) if ok.any() else R[i-1]
            if hull:
                pt=np.stack([np.sin(th)*r,np.cos(th)*r],1); h=pt[ConvexHull(pt).vertices]; a=np.arctan2(h[:,0],h[:,1])%(2*np.pi); o=np.argsort(a); h=h[o]; j=np.roll(h,-1,0); out=np.zeros(nt)
                for k,t in enumerate(th): dv=A(np.sin(t),np.cos(t)); e=j-h; cr=dv[0]*e[:,1]-dv[1]*e[:,0]; q=(h[:,0]*e[:,1]-h[:,1]*e[:,0])/np.where(abs(cr)<1e-12,1e-12,cr); u=(h[:,0]*dv[1]-h[:,1]*dv[0])/np.where(abs(cr)<1e-12,1e-12,cr); g=q[(q>0)&(u>=-1e-6)&(u<=1+1e-6)]; out[k]=g.max() if len(g) else r[k]
                r=out
            R[i]=r
        R=gaussian_filter(R,sm,mode=('nearest','wrap')); return ys,th,R
def bil(ys,R,y,t):
    """sample a ring table at heights y and angles t"""
    ny,nt=R.shape; a=np.clip((y-ys[0])/(ys[-1]-ys[0])*(ny-1),0,ny-1.001); i=a.astype(int); fa=a-i; b=(t/(2*np.pi)*nt)%nt; j=b.astype(int)%nt; fb=b-np.floor(b); k=(j+1)%nt; return (R[i,j]*(1-fb)+R[i,k]*fb)*(1-fa)+(R[i+1,j]*(1-fb)+R[i+1,k]*fb)*fa
def gridmesh(name,P,mat,uv=None,thick=0,sub=0,wrap=False,bevel=0,flip=False,offset=1,crease=False,seg=2,even=True):
    """P (nv,nu,3) game space sheet -> object with thickness"""
    nv,nu=P.shape[:2]; i=np.arange(nv-1)[:,None]; j=np.arange(nu if wrap else nu-1); k=(j+1)%nu; f=np.stack([i*nu+j,i*nu+k,(i+1)*nu+k,(i+1)*nu+j],-1).reshape(-1,4)
    if uv is None:
        du=np.linalg.norm(np.diff(P,axis=1),axis=2); dv=np.linalg.norm(np.diff(P,axis=0),axis=2); U=np.c_[np.zeros(nv),np.cumsum(du,1)]; U-=U[:,[nu//2]]; U=U.mean(0)[None]+0*U; V=np.r_[np.zeros((1,nu)),np.cumsum(dv,0)].mean(1)[:,None]+0*U
        if wrap: U=np.c_[U,U[:,-1:]+np.linalg.norm(P[:,-1]-P[:,0],axis=1).mean()]
        else: U=np.c_[U,U[:,-1:]]
        V=np.c_[V,V[:,-1:]]
        cu=np.stack([np.stack([U[i,j],V[i,j]],-1),np.stack([U[i,j+1],V[i,j+1]],-1),np.stack([U[i+1,j+1],V[i+1,j+1]],-1),np.stack([U[i+1,j],V[i+1,j]],-1)],-2).reshape(-1,4,2)
    if flip: f=f[:,::-1]; cu=cu[:,::-1]
    o=mesh(name,B(P.reshape(-1,3)),f,cu.reshape(-1,2),mat)
    if thick: m=o.modifiers.new('t','SOLIDIFY'); m.thickness=thick; m.offset=offset; m.use_even_offset=even
    if bevel: m=o.modifiers.new('b','BEVEL'); m.width=bevel; m.segments=seg; m.limit_method='ANGLE'; m.angle_limit=math.radians(50)
    if sub: m=o.modifiers.new('s','SUBSURF'); m.levels=m.render_levels=sub
    return o
def sheet_n(P,wrap=False):
    du=(np.roll(P,-1,1)-np.roll(P,1,1)) if wrap else np.gradient(P,axis=1); dv=np.gradient(P,axis=0); return nrm(np.cross(du,dv))
def sweep(name,pts,nors,prof,mat,closed=False,capz=True,sub=0,uvscale=1):
    """profile (k,2) in (side, out) swept along pts with outward normals"""
    pts=np.asarray(pts,float); nors=nrm(np.asarray(nors,float)); n=len(pts); t=nrm((np.roll(pts,-1,0)-np.roll(pts,1,0)) if closed else np.gradient(pts,axis=0)); s=nrm(np.cross(t,nors)); nn=np.cross(s,t); pr=np.asarray(prof,float); pr=pr if pr.ndim==3 else np.repeat(pr[None],n,0); k=pr.shape[1]
    P=pts[:,None]+s[:,None]*pr[...,:1]+nn[:,None]*pr[...,1:]; L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]; i=np.arange(n if closed else n-1)[:,None]; i2=(i+1)%n; j=np.arange(k); j2=(j+1)%k; f=np.stack([i*k+j,i*k+j2,i2*k+j2,i2*k+j],-1).reshape(-1,4); per=np.r_[0,np.cumsum(np.linalg.norm(np.roll(pr[0],-1,0)-pr[0],axis=1))]; Lc=np.r_[L,L[-1]+np.linalg.norm(pts[0]-pts[-1])]
    uv=np.stack([np.stack([per[j]+0*i,Lc[i]+0*j],-1),np.stack([per[j+1]+0*i,Lc[i]+0*j],-1),np.stack([per[j+1]+0*i,Lc[i+1]+0*j],-1),np.stack([per[j]+0*i,Lc[i+1]+0*j],-1)],-2).reshape(-1,2); fl=f.tolist()
    if capz and not closed: fl+= [list(range(k))[::-1],[(n-1)*k+q for q in range(k)]]; uv=np.r_[uv,pr[0][::-1],pr[-1]]
    o=mesh(name,B(P.reshape(-1,3)),fl,uv,mat)
    if sub: m=o.modifiers.new('s','SUBSURF'); m.levels=m.render_levels=sub
    return o
def rrect(w,h,r=None,seg=3,base=0.):
    """rounded bar profile, width w, height h, sitting on base"""
    r=min(r or h*.35,h*.49,w*.49); P=[]
    for cx,cy,a in((w/2-r,base+r,-90),(w/2-r,base+h-r,0),(-w/2+r,base+h-r,90),(-w/2+r,base+r,180)): P+=[(cx+r*math.cos(math.radians(a+q*90/seg)),cy+r*math.sin(math.radians(a+q*90/seg))) for q in range(seg+1)]
    return np.array(P)
def circ(r,k=10,flat=1.): a=np.arange(k)/k*2*np.pi; return np.c_[np.cos(a)*r,np.sin(a)*r*flat]
_ng={}
def instances(name,proto,pts,fr,scale=None):
    """copies of object proto at game-space points; fr (n,3,3) columns = game-space axes of the copy's x,y,z"""
    pts=B(pts); F=np.stack([B(fr[:,:,k]) for k in range(3)],-1); me=bpy.data.meshes.new(name); me.from_pydata(pts.tolist(),[],[]); o=bpy.data.objects.new(name,me); bpy.context.scene.collection.objects.link(o)
    from scipy.spatial.transform import Rotation as Ro
    q=Ro.from_matrix(F).as_euler('xyz').astype(np.float32); a=me.attributes.new('rot','FLOAT_VECTOR','POINT'); a.data.foreach_set('vector',q.ravel()); a=me.attributes.new('sc','FLOAT','POINT'); a.data.foreach_set('value',np.broadcast_to(np.asarray(1. if scale is None else scale,np.float32),(len(pts),)).copy())
    g=bpy.data.node_groups.new('i_'+name,'GeometryNodeTree'); g.interface.new_socket('g',in_out='INPUT',socket_type='NodeSocketGeometry'); g.interface.new_socket('g',in_out='OUTPUT',socket_type='NodeSocketGeometry'); N=g.nodes.new; L=g.links.new; gi=N('NodeGroupInput'); go=N('NodeGroupOutput'); ip=N('GeometryNodeInstanceOnPoints'); oi=N('GeometryNodeObjectInfo'); oi.inputs['Object'].default_value=proto; oi.inputs['As Instance'].default_value=True
    na=N('GeometryNodeInputNamedAttribute'); na.data_type='FLOAT_VECTOR'; na.inputs[0].default_value='rot'; ns=N('GeometryNodeInputNamedAttribute'); ns.data_type='FLOAT'; ns.inputs[0].default_value='sc'; er=N('FunctionNodeEulerToRotation'); mp=N('GeometryNodeMeshToPoints')
    L(gi.outputs[0],mp.inputs[0]); L(mp.outputs[0],ip.inputs['Points']); L(oi.outputs['Geometry'],ip.inputs['Instance']); L(na.outputs[0],er.inputs[0]); L(er.outputs[0],ip.inputs['Rotation']); L(ns.outputs[0],ip.inputs['Scale']); L(ip.outputs[0],go.inputs[0]); m=o.modifiers.new('g','NODES'); m.node_group=g; proto.hide_render=True; return o
def proto(name,v,f,mat): o=mesh(name,v,f,None,mat); return o
def torus(name,R,r,mat,nu=20,nv=7,flat=1.,rivet=True):
    a=np.arange(nu)/nu*2*np.pi; b=np.arange(nv)/nv*2*np.pi; rr=np.full(nu,r); 
    if rivet: rr=r*(1+.75*np.exp(-((np.angle(np.exp(1j*(a-1.2))))/.22)**2))
    P=np.stack([(R+rr[:,None]*np.cos(b))*np.cos(a)[:,None],(R+rr[:,None]*np.cos(b))*np.sin(a)[:,None],rr[:,None]*np.sin(b)*flat],-1).reshape(-1,3); i=np.arange(nu)[:,None]; j=np.arange(nv); f=np.stack([i*nv+j,((i+1)%nu)*nv+j,((i+1)%nu)*nv+(j+1)%nv,i*nv+(j+1)%nv],-1).reshape(-1,4); return proto(name,P,f,mat)
def dome(name,r,h,mat,k=14):
    """rivet head with a slight foot, sitting on z=0"""
    pr=[(r*1.0,-.0006),(r*1.02,.0),(r*.97,h*.35),(r*.78,h*.75),(r*.45,h*.96),(0.0001,h)]; a=np.arange(k)/k*2*np.pi; P=np.array([(R*np.cos(t),R*np.sin(t),z) for R,z in pr for t in a]); f=[[q*k+j,q*k+(j+1)%k,(q+1)*k+(j+1)%k,(q+1)*k+j] for q in range(len(pr)-1) for j in range(k)]; return proto(name,P,f,mat)
def mail(name,fn,rows,mat,px=.0070,py=.0041,R=.0045,r=.00068,wrap=True,keep=None,lean=.62,seed=0,circ_=None,proto_=None):
    """linked rings over a sheet: fn(u in 0..1, v metres down) -> game point. rows = length in metres"""
    rng=np.random.default_rng(seed); P,F=[],[]; k=0; v=0.; uu=np.linspace(0,1,200)
    while v<rows:
        L=np.linalg.norm(np.diff(fn(uu,0*uu+v),axis=0),axis=1).sum(); n=max(6,int(round(L/px))); u=((np.arange(n)+.5*(k%2))/n); u=u%1 if wrap else np.clip(u,.001,.999); e=.002; p=fn(u,0*u+v); a=nrm(fn(np.clip(u+e,0,1) if not wrap else u+e,0*u+v)-fn(np.clip(u-e,0,1) if not wrap else u-e,0*u+v)); b=nrm(fn(u,0*u+v+.002)-fn(u,0*u+max(v-.002,0))); nn=nrm(np.cross(b,a)); s=1 if k%2 else -1
        le=lean+rng.normal(0,.07,n); z=nrm(nn*np.cos(le)[:,None]+a*(np.sin(le)*s)[:,None]+b*rng.normal(.10,.07,n)[:,None]); x=nrm(a-z*(a*z).sum(1,keepdims=True)); y=np.cross(z,x); ph=rng.uniform(0,6.28,n); c,q=np.cos(ph)[:,None],np.sin(ph)[:,None]; P.append(p+nn*rng.normal(0,.00025,n)[:,None]); F.append(np.stack([x*c+y*q,-x*q+y*c,z],-1)); v+=py; k+=1
    P=np.concatenate(P); F=np.concatenate(F)
    if keep is not None: m=keep(P); P,F=P[m],F[m]
    print(name,'rings',len(P)); return instances(name,proto_ or torus(name+'_r',R,r,mat),P,F)
def arm_frame(S):
    m=A(1 if S=='L' else -1,1,1); return sol.SH*m,sol.EL*m,sol.WR*m,sol.HA*m
class Limb:
    """tube around a bent limb: pt(theta, s, r) with s in metres from the top joint; theta 0 faces outward from the body"""
    def __init__(s,B_,tree,joints,out,n=90,nt=64,hull=False,ease=.05):
        J=np.array(joints); c=catmull(J,24) if len(J)>2 else np.linspace(J[0],J[1],40)
        # soften the bend, resample evenly
        L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(J,axis=0),axis=1))]; t=np.linspace(0,L[-1],n); c=np.stack([np.interp(t,L,J[:,k]) for k in range(3)],1); c=np.stack([gaussian_filter1d(c[:,k],ease/L[-1]*n,mode='nearest') for k in range(3)],1); c[0]=J[0]; c[-1]=J[-1]
        s.L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(c,axis=0),axis=1))]; s.c=c; T=nrm(np.gradient(c,axis=0)); O=nrm(out-T*(T@out)[:,None]); s.T,s.O,s.W=T,O,np.cross(T,O); th=np.arange(nt)/nt*2*np.pi; R=np.zeros((n,nt))
        for i in range(n):
            d=O[i]*np.cos(th)[:,None]+s.W[i]*np.sin(th)[:,None]; r=B_.cast(tree,c[i],d,.16); ok=~np.isnan(r); R[i]=np.interp(th,th[ok],r[ok],period=2*np.pi) if ok.sum()>3 else (R[i-1] if i else .05)
        s.R=gaussian_filter(R,(1.5,1.5),mode=('nearest','wrap')); s.len=s.L[-1]
    def ax(s,q): return [np.stack([np.interp(q,s.L,a[:,k]) for k in range(3)],-1) for a in(s.c,s.O,s.W,s.T)]
    def rad(s,th,q): return bil(s.L,s.R,q,th)
    def pt(s,th,q,off=0.,r=None): c,O,W,_=s.ax(np.clip(q,0,s.len)); c=c+_*(q-np.clip(q,0,s.len))[...,None]; rr=(s.rad(th,q)+off) if r is None else r; return c+(O*np.cos(th)[...,None]+W*np.sin(th)[...,None])*np.asarray(rr)[...,None]
    def dirs(s,th,q): _,O,W,T=s.ax(q); return O*np.cos(th)[...,None]+W*np.sin(th)[...,None],T
