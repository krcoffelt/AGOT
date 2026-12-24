"""Beard, brows and lashes as cards cut from the full-quality strands: hair.py <group> (hair | l_hair)"""
from armor2 import *
import head as HD
from PIL import Image,ImageDraw,ImageFilter
CAP={}
def grab(name,p,q,*a,**k): CAP.setdefault(name.split('.')[0],[]).append(G(np.asarray(q,float).reshape(-1,3)).reshape(np.shape(q)))
def atlas(path,seed=1):
    """eight tapering clumps: alpha in one map, light and dark hairs in the other"""
    S=4; W,H=1024,512; al=Image.new('L',(W*S//2,H*S//2),0); co=Image.new('L',al.size,120); da,dc=ImageDraw.Draw(al),ImageDraw.Draw(co); rng=np.random.default_rng(seed); w=al.width//8; h=al.height
    for c in range(8):
        lash=c==7; n=9 if lash else 46-3*(c%3)
        for i in range(n):
            r0=(i+.5)/n*.78+.11+rng.normal(0,.012); conv=.35 if lash else rng.uniform(.25,.75); tip=.5+(r0-.5)*conv+rng.normal(0,.05); ln=rng.uniform(.72,.98) if not lash else rng.uniform(.8,.98); bow=rng.normal(0,.05); t=np.linspace(0,1,26); x=(c+r0+(tip-r0)*t**1.4+bow*np.sin(t*np.pi))*w; y=h-1-t*ln*(h-4); v=int(np.clip(rng.normal(130,42),35,245)); base=(3.6 if not lash else 6.)*S/4
            for a in range(25):
                wd=max(1,int(round(base*(1-.80*t[a])))); s=[(x[a],y[a]),(x[a+1],y[a+1])]; da.line(s,fill=int(255*(1-.35*t[a])),width=wd); dc.line(s,fill=int(v*(.62+.38*t[a])),width=wd+2)
    al=al.resize((W,H),Image.LANCZOS); co=co.filter(ImageFilter.GaussianBlur(1)).resize((W,H),Image.LANCZOS); return al,co
def cards(q,n,width,nor,kinds,seg=4,rng=None,lift=0.):
    """n strands spread evenly, each widened into a strip"""
    rng=rng or np.random.default_rng(0); from scipy.spatial import cKDTree; r=q[:,0]; pick=[int(rng.integers(len(r)))]; d=np.linalg.norm(r-r[pick[0]],axis=1)
    while len(pick)<min(n,len(r)): i=int(np.argmax(d*(1+0*d))); pick.append(i); d=np.minimum(d,np.linalg.norm(r-r[i],axis=1))
    V,F,U=[],[],[]; T=cKDTree(r); s=np.linspace(0,q.shape[1]-1,seg)
    for i in pick:
        near=T.query(r[i],k=min(14,len(r)))[1]; Q=q[near].mean(0)*.35+q[i]*.65; Q=np.stack([np.interp(s,np.arange(q.shape[1]),Q[:,k]) for k in range(3)],1); N=nor(Q[0]); t=nrm(np.gradient(Q,axis=0)); sd=nrm(np.cross(t,N)); a=rng.normal(0,.35); sd=nrm(sd*math.cos(a)+np.cross(t,sd)*math.sin(a)); wd=width*rng.uniform(.8,1.25)*np.linspace(1.,.72,seg)[:,None]; k=len(V)*seg*2; c=kinds[int(rng.integers(len(kinds)))]; fl=rng.random()<.5; Q=Q+N*lift
        V.append(np.stack([Q-sd*wd/2,Q+sd*wd/2],1).reshape(-1,3)); u0,u1=(c+.04)/8,(c+.96)/8; u0,u1=(u1,u0) if fl else (u0,u1)
        for j in range(seg-1): F.append([k+2*j,k+2*j+1,k+2*j+3,k+2*j+2]); va,vb=j/(seg-1)*.97+.01,(j+1)/(seg-1)*.97+.01; U+=[(u0,va),(u1,va),(u1,vb),(u0,vb)]
    return np.concatenate(V),F,U
def fur(g='n_furhair'):
    """tufts standing off the wolf skin"""
    from wolf import Wolf,OLD; reset(); pose(); k=Wolf(OLD); k.ribbons=True; k.pelt(); q,m=k.PILE; from scipy.spatial import cKDTree; P,n=k.PP; T=cKDTree(P.reshape(-1,3)); nn=n.reshape(-1,3); rng=np.random.default_rng(6); V,F,U=cards(q[::4],2300,.0135,lambda p:nn[T.query(p)[1]],list(range(7)),3,rng,-.001); HN=nn[T.query(V)[1]]
    for d in('low','game'): np.savez_compressed(f'/tmp/w/at/{d}/{g}.npz',v=B(V),hn=B(HN),f=np.array(F).ravel(),n=np.full(len(F),4),uv=np.array(U),part=np.zeros(len(V),int),names=np.array(['fur']))
    al,co=atlas(None,9); x=np.array(co,float)[...,None]/128; rng=np.random.default_rng(2); tone=np.repeat(np.interp(np.arange(1024),np.arange(0,1024,9),rng.uniform(0,1,114))[None],512,0)[...,None]; lin=np.clip((np.array((.055,.038,.026))*(1-tone)+np.array((.25,.225,.19))*tone)*x**1.3,0,1); sr=np.where(lin<=.0031308,lin*12.92,1.055*lin**(1/2.4)-.055); im=Image.fromarray((sr*255).astype(np.uint8)); im.putalpha(al); im.save(f'/tmp/w/at/game/T_{g}_BCA.png'); print(g,len(F)*2)
def build(g):
    if g=='n_furhair': return fur()
    lv=g.startswith('l_'); rec=__import__('levy').FARMER if lv else __import__('wolf').OLD if g=='n_hair' else HD.FACE; reset(); pose(); HD.curves=grab; P,v,f,C=HD.build(2,.35,recipe=rec,collar=1.50); from scipy.spatial import cKDTree; n=smooth_normals(v,f); T=cKDTree(v); nor=lambda p:n[T.query(p)[1]]; rng=np.random.default_rng(4); parts=[]
    for nm,ct,wd,kd,lift in(('beard',1500 if not lv else 800,.0052,range(7),-.0005),('moust',260,.0040,range(7),-.0004),('brow',90,.0042,range(7),.0002),('lash',52,.0045,[7],0.)):
        if nm in CAP: q=np.concatenate(CAP[nm]); parts.append((nm,cards(q,ct,wd,nor,list(kd),3,rng,lift))); print(nm,len(q),'strands ->',len(parts[-1][1][1])*2,'tris')
    V,F,U,PT=[],[],[],[]; k=0
    for i,(nm,(a,b,c)) in enumerate(parts): V.append(a); F+=[[x+k for x in y] for y in b]; U+=c; PT+= [i]*len(a); k+=len(a)
    VV=np.concatenate(V); HN=nor(VV)                                                      # light the cards as the skin beneath, not as flat strips
    for d in('low','game'): np.savez_compressed(f'/tmp/w/at/{d}/{g}.npz',v=B(VV),hn=B(HN),f=np.array(F).ravel(),n=np.full(len(F),4),uv=np.array(U),part=np.array(PT),names=np.array([p[0] for p in parts]))
    al,co=atlas(None,3 if lv else 1); base=np.array((.060,.033,.017) if g=='hair' else (.36,.335,.30) if g=='n_hair' else (.040,.027,.018)); x=np.array(co,float)[...,None]/128; lin=np.clip(base*x**1.5,0,1); sr=np.where(lin<=.0031308,lin*12.92,1.055*lin**(1/2.4)-.055); im=Image.fromarray((sr*255).astype(np.uint8)); im.putalpha(al); im.save(f'/tmp/w/at/game/T_{g}_BCA.png')
if __name__=='__main__': [build(x) for x in sys.argv[1:]]
