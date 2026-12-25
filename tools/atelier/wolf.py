"""A Winter Wolf of the North: an old man in his grandfather's mail, a wolf skin over the shoulders, hide wraps, no two pieces matching."""
from armor2 import *
import head as HD
OLD={**HD.FACE,'old':.93,'muscle':.68,'weight':.55,'girth':1.02,'face':{'head/head-rectangular':.55,'nose/nose-hump-incr':.55,'nose/nose-width2-incr':.25,'cheek/cheek-bones-incr':.55,'cheek/cheek-inner-decr':.8,'eyes/eye-bag-incr':.75,'chin/chin-width-incr':.35,'mouth/mouth-angles-down':.45}}
class Wolf(Full):
    def __init__(s,recipe,fast=False):
        super().__init__(recipe,fast); s.steel=M.metal('steel',(.24,.23,.215),.48,.95,1.4,1.2,1.2); s.brass=M.metal('oldiron',(.16,.145,.13),.52,.9,1.,.8,1.2); s.rb=dome('riv_iron',.0042,.0030,s.brass); s.linen=M.cloth('linen',(.17,.135,.095),900,dirty=.95,wear=.5,wearc=(.30,.26,.19)); s.fur=M.leather('hide',(.075,.055,.038),(.17,.13,.09),.5,.75); s.lea=M.leather('leather',(.040,.022,.013),(.14,.085,.045),.95,.58)
    def pelt(s):
        """a wolf skin worn over the shoulders and down the back, fur outward, forelegs knotted on the chest"""
        nu,nv=130,60; u=np.linspace(-1,1,nu); v=np.linspace(0,1,nv); U,V_=np.meshgrid(u,v); a=np.pi+U*2.62; r=.100+.225*np.clip(V_/.36,0,1)**.8; rag=noise(np.stack([U*4,0*U,0*U+3],-1).reshape(-1,3),2.2,3).reshape(U.shape); back=np.exp(-(U/.42)**4); L=.17+.50*back+.10*np.exp(-((np.abs(U)-.93)/.10)**2)+.045*rag; y=1.585-.060*np.clip(V_/.36,0,1)-L*np.clip((V_-.30)/.70,0,1)
        P=np.stack([np.sin(a)*r*1.10,y,-.018+np.cos(a)*r*(.88+.12*back)-.05*back*V_],-1); s.collider(.050,False); idx=np.arange(nu); P=s.drape('pelt',P,False,(np.r_[idx,idx+nu*3],np.r_[np.ones(nu),np.full(nu,.5)]),36,mass=.7,bend=2.2,stretch=22,selfc=False); n=sheet_n(P); n=n*np.sign((n*np.stack([np.sin(a),0*a+.6,np.cos(a)],-1)).sum(-1).mean()); s.PP=(P,n); np.savez('/tmp/w/at/sim_pelt.npz',P=P); gridmesh('pelt',P,s.fur,even=False,thick=.006,offset=0,sub=1)
        s.pile(P,n,52000,(.022,.050)); 
        c=[P[int(nv*.42),0],P[int(nv*.42),-1]]; f=A(0,0,1.); k=(c[0]+c[1])/2+A(0,-.02,.012); s.strap('knot0',[c[0],c[0]*.45+k*.55+f*.012,k],[f,f,f],.034,.010,s.fur,sew=False); s.strap('knot1',[c[1],c[1]*.45+k*.55+f*.016,k+f*.006],[f,f,f],.034,.010,s.fur,sew=False)
        for d in(-1,1): s.strap(f'knot_t{d}',[k+f*.008,k+A(.022*d,-.05,.010),k+A(.038*d,-.135,.006)],[f,f,f],.026,.007,s.fur,sew=False)
    def pile(s,P,n,count,L,seed=1,down=A(0,-1.,0)):
        """guard hairs in clumps, lying down the back, grey over brown"""
        from head import curves
        rng=np.random.default_rng(seed); nv,nu=P.shape[:2]; tuft=max(1,count//26); ti=rng.integers(0,nv-1,tuft); tj=rng.integers(0,nu-1,tuft); w=rng.integers(0,tuft,count); i=np.clip(ti[w]+rng.integers(-1,2,count),0,nv-2); j=np.clip(tj[w]+rng.integers(-1,2,count),0,nu-2); a,b=rng.uniform(0,1,(2,count,1)); p=(P[i,j]*(1-a)+P[i,j+1]*a)*(1-b)+(P[i+1,j]*(1-a)+P[i+1,j+1]*a)*b; m=n[i,j]; lay=rng.normal(0,.35,(tuft,3))[w]; g=nrm(P[i+1,j]-P[i,j]); d=nrm(m*.95+g*.75+lay+rng.normal(0,.13,(count,3))); LL=rng.uniform(*L,count)*np.exp(rng.normal(0,.18,tuft))[w]; q=np.zeros((count,6,3)); q[:,0]=p
        for k in range(1,6): d=nrm(d+g*.24+down*.16-m*.10); q[:,k]=q[:,k-1]+d*(LL/5)[:,None]
        s.PILE=(q,m); old=rng.uniform(0,1,count); sel=[old<.45,(old>=.45)&(old<.8),old>=.8]
        for z,(nm,c) in enumerate((('fur_b',(.050,.034,.022)),('fur_g',(.20,.175,.145)),('fur_w',(.46,.43,.38)))): s.hair(nm,p[sel[z]],q[sel[z]],m[sel[z]],M.thread(nm,c),curves)
    def hair(s,nm,p,q,m,mat,curves):
        if not getattr(s,'ribbons',False): curves('pile_'+nm,p,B(q),.00042,.00010,mat); return
        k,l=q.shape[:2]; t=nrm(np.gradient(q,axis=1)); sd=nrm(np.cross(t,np.repeat(m[:,None],l,1))); w=np.linspace(.0010,.0002,l)[None,:,None]; V_=np.stack([q-sd*w,q+sd*w],2).reshape(-1,3); a=(np.arange(k)[:,None]*l+np.arange(l-1)).ravel()*2; f=np.stack([a,a+1,a+3,a+2],1); o=mesh('pile_'+nm,B(V_),f,None,mat)      # flat strands the bake can hit
        nn=np.cross(V_[f[0,1]]-V_[f[0,0]],V_[f[0,2]]-V_[f[0,0]]); 
        if nn@m[0]<0: o.data.flip_normals()
    def ragbelt(s):
        s.belt()
        c=s.tor(np.array([1.15]),np.array([.985]),.085)[0]; o=nrm(c*[1,0,1]); a=np.linspace(0,2*np.pi,48,endpoint=False); x=np.cross(A(0,1.,0),o); P=np.array([[c+A(0,-.045*q,0)+(x*math.cos(b)*.046+o*math.sin(b)*.024)*(1-abs(q)**3.)**.45*(1+.2*q) for b in a] for q in np.linspace(-.996,.996,30)]); gridmesh('purse',P,s.lea,wrap=True)
WOLF='gambeson,hauberk,coif,helm,ragbelt,pelt,gloves,legs,boots'
if __name__=='__main__':
    import time
    a=sys.argv[1:]; sc=reset(); pose(); k=Wolf(OLD)
    for p in (WOLF if a[2]=='all' else a[2]).split(','): t=time.time(); getattr(k,p)(); print(p,round(time.time()-t,1),flush=True)
    k.flush()
    if 'head' in a: HD.build(2,.15,recipe=OLD,collar=1.50)
    h,st,rt,L=LOOK['day']; world(h,st,rt); [area(*q) for q in L]; W,H=[int(x) for x in os.environ.get('RES','440x600').split('x')]
    for v in a[1].split(','): c=V[v]; camera(c[0],c[1],c[2]); shoot(f'{a[0]}_{v}.jpg',W,H,int(os.environ.get('SPP',8)))
