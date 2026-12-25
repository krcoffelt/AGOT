"""Hand-authored fighting moves. Keys give weight, hips, chest, hands and feet; the solver turns them into bones."""
from rig import *
from scipy.interpolate import PchipInterpolator
D2=np.pi/180
def Ry(a): c,s=math.cos(a),math.sin(a); return np.array([[c,0,s],[0,1,0],[-s,0,c]])
def Rx(a): c,s=math.cos(a),math.sin(a); return np.array([[1,0,0],[0,c,-s],[0,s,c]])
def Rz(a): c,s=math.cos(a),math.sin(a); return np.array([[c,-s,0],[s,c,0],[0,0,1]])
def ypr(v): return Ry(v[0]*D2)@Rx(v[1]*D2)@Rz(v[2]*D2)       # yaw to the left, pitch forward, roll to the right side down
def slerpI(R,t):
    from scipy.spatial.transform import Rotation as Ro
    return Ro.from_rotvec(Ro.from_matrix(R).as_rotvec()*t).as_matrix()
def fr(a,b): a=nrm(a); b=nrm(b-a*(a@b)); return np.stack([a,b,np.cross(a,b)],1)
def rot_ab(a,b):
    from scipy.spatial.transform import Rotation as Ro
    a,b=nrm(a),nrm(b); c=np.cross(a,b); s=np.linalg.norm(c); return np.eye(3) if s<1e-9 else Ro.from_rotvec(c/s*math.atan2(s,a@b)).as_matrix()
# resting guard: shield up, sword cocked, left foot leading, weight low
READY=dict(pel=(-.01,-.085,-.02),hip=(-22,6,0),sp=(4,9,0),hr=(-.365,1.15,.12),sd=(.03,.80,.60),hl=(.17,1.22,.40),sn=(.24,.06,.97),el=(-.9,-.55,-.35),ell=(.95,-.6,-.1),fl=(.125,0,.20),fr=(-.150,0,-.235),yl=(8,0),yr=(-48,14),look=(0,1.50,2.4),lw=(1.,))
REST=dict(pel=(.025,-.012,0),hip=(-6,1,-2.5),sp=(3,2,3),hr=(-.40,.80,.10),sd=(.10,-.62,.78),hl=(.42,.90,.10),sn=(.88,.02,.47),el=(-.9,-.1,-.7),ell=(.9,-.1,-.7),fl=(.14,0,.07),fr=(-.125,0,-.05),yl=(14,0),yr=(-20,0),look=(.4,1.52,3.),lw=(.7,))
KEYS=list(READY)
def track(keys,loop=False):
    """keys: [(t, base pose or None, changes)] in 0..1 -> sampler"""
    T=[k[0] for k in keys]; full=[]; cur=dict(READY)
    for t,base,ch in keys: cur=dict(cur if base is None else base); cur.update(ch); cur.update({q:tuple(cur[q])+(0,)*(3-len(cur[q])) for q in('yl','yr')}); full.append(dict(cur))
    out={}
    for n in KEYS:
        tt=[t for t in T]; v=[np.array(f[n],float) for f in full]
        if loop: tt=[tt[-2]-1]+tt+[1+tt[1]]; v=[v[-2]]+v+[v[1]]
        out[n]=PchipInterpolator(tt,np.array(v),axis=0,extrapolate=True)
    return lambda n,t:out[n](np.clip(t,0,1) if not loop else t%1)
NB_=nrm(A(.80,.02,.60)); BOW_HAND=False                                                              # True: the left fist closes round an upright bow instead of a shield bar
SOLE=A([.128,0,.215],[.165,0,.15],[.085,0,.15],[.150,0,-.055],[.095,0,-.055],[.12,.0,-.075])
LEAD=dict(pel=.045,hip=.045,sp=.022,look=.03)
def solve(g):
    """g(name)->value : full set of global bone rotations and pelvis place"""
    R=np.tile(np.eye(3),(len(B_),1,1)); P=np.zeros((len(B_),3)); root=POS[IX['pelvis']]+g('pel'); Hp=ypr(g('hip')); S=ypr(g('sp')); R[IX['pelvis']]=Hp; c=[.10,.30,.52,.76,1.]
    for i in range(5): R[IX[f'spine_0{i+1}']]=Hp@slerpI(S,c[i])
    ch=R[IX['spine_05']]
    def place(b): p=PAR[IX[b]]; P[IX[b]]=root if b=='pelvis' else P[p]+R[p]@LOC[IX[b]]; return P[IX[b]]
    for b in('pelvis','spine_01','spine_02','spine_03','spine_04','spine_05','neck_01'): place(b)
    # head: hold the eyes on the opponent as far as the neck allows
    want=nrm(g('look')-(P[IX['neck_01']]+A(0,.12,0))); l=ch.T@want; yaw=math.atan2(l[0],l[2]); pit=-math.asin(np.clip(l[1],-1,1)); lim=lambda a,m:m*math.tanh(a/m); Q=Ry(lim(yaw,1.15))@Rx(lim(pit,.75)); q=slerpI(Q,float(g('lw')[0])); R[IX['neck_01']]=ch@slerpI(q,.30); R[IX['neck_02']]=ch@slerpI(q,.60); R[IX['head']]=ch@q; place('neck_02'); place('head')
    def two(a,b,c_,tgt,hint):
        """two-bone reach; returns joint positions"""
        s=P[IX[a]]; l1=np.linalg.norm(LOC[IX[b]]); l2=np.linalg.norm(LOC[IX[c_]]); d=tgt-s; L=np.linalg.norm(d); L2=min(L,(l1+l2)*.992); d=d/max(L,1e-6); t=s+d*L2; x=(l1*l1-l2*l2+L2*L2)/(2*L2); h=math.sqrt(max(l1*l1-x*x,0)); hv=hint-d*(hint@d); hv=nrm(hv); e=s+d*x+hv*h; return e,t
    def limb(a,b,c_,e,t,hinge):
        """aim both bones, sharing the hinge axis so elbows and knees bend one way"""
        i,j,k=IX[a],IX[b],IX[c_]; d1,d2=nrm(LOC[j]),nrm(LOC[k]); n0=nrm(np.cross(d1,d2)); u1,u2=nrm(e-P[i]),nrm(t-e); n=np.cross(u1,u2); n=nrm(n) if np.linalg.norm(n)>.06 else hinge; R[i]=fr(u1,n)@fr(d1,n0).T; R[j]=fr(u2,n)@fr(d2,n0).T; P[j]=e; P[k]=t
    for k,s,tg,hint in(('r',-1,g('hr'),g('el')),('l',1,g('hl'),g('ell'))):
        cl=IX['clavicle_'+k]; place('clavicle_'+k); d=ch.T@(tg-P[cl]); up=np.clip(d[1]*.9,-.10,.42); fw=np.clip(d[2]*.55-.05,-.15,.35); R[cl]=ch@Rz(s*up)@Ry(-s*fw); place('upperarm_'+k)
        m=A(s,1,1); hb=hd_*m; ha=nrm(LOC[IX['hand_'+k]]); gv=(GRIP-sol.WR)*m; hint_w=ch@hint
        if k=='r': Dw=nrm(g('sd')); axb=AXR*m
        else: N=nrm(g('sn')); axb=None; hint_w=nrm(hint_w-N*(max(hint_w@N,0)+.55))   # the elbow stays on the inner side of the shield
        bh=k=='l' and BOW_HAND
        if bh: upv=nrm(A(0,1.,0)-N*N[1]); Dw=upv; axb=AXR*m; hint_w=ch@hint
        f=nrm(tg-P[IX['upperarm_r' if k=='r' else 'upperarm_l']]); 
        for it in range(6):
            if k=='r' or bh:
                # the wrist gives up to ~40 degrees; past that the hilt turns in the hand
                dot=f@Dw; a=math.asin(np.clip(dot,-1,1)); ah=np.clip(a,-.35,.75); pd=nrm(Dw-f*dot) if abs(dot)<.999 else nrm(np.cross(f,A(1,0,0))); wr=np.clip(ah*.62,-.4,.6); h=nrm(f*math.cos(wr)-pd*math.sin(wr)); Da=nrm(pd*math.cos(wr)+f*math.sin(wr)); Hr=fr(h,Da)@fr(hb,axb-hb*(axb@hb)).T
            else:
                up=nrm(A(0,1.,0)-N*N[1]); nb=nrm(A(.80,.02,.60)); ub=nrm(A(0,1.,0)-nb*nb[1]); Hr0=fr(N,up)@fr(nb,ub).T; h=Hr0@hb; an=math.acos(np.clip(h@f,-1,1)); Hr=rot_ab(h,f*1.)@Hr0; Hr=Hr0 if an<1.3 else rot_ab(h,nrm(h*math.sin(1.3)/max(math.sin(an),1e-3)+f*math.sin(an-1.3)/max(math.sin(an),1e-3)))@Hr0
            wrp=tg-Hr@gv; e,t=two('upperarm_'+k,'lowerarm_'+k,'hand_'+k,wrp,hint_w); f=nrm(t-e)
        limb('upperarm_'+k,'lowerarm_'+k,'hand_'+k,e,t,nrm(np.cross(f,hint_w))); hi=IX['hand_'+k]; R[hi]=Hr
        # let the forearm carry half of the hand's roll
        lo=IX['lowerarm_'+k]; rel=R[lo].T@Hr; from_=rel@ha; tw=rot_ab(from_,ha)@rel; R[lo]=R[lo]@slerpI(tw,.45)
        if k=='r': P[IX['weapon_r']]=t+Hr@gv; R[IX['weapon_r']]=rot_ab(Hr@axb,Dw)@Hr
        else:
            c=t+Hr@gv; P[IX['shield_l']]=c; R[IX['shield_l']]=fr(N,upv)@fr(NB_,nrm(A(0,1.,0)-NB_*NB_[1])).T if bh else Hr
            if not bh: n0=nrm(Hr@NB_); R[IX['shield_l']]=rot_ab(n0,clearshield(n0,c,e))@Hr
    for k,s,ft,yp in(('l',1,g('fl'),g('yl')),('r',-1,g('fr'),g('yr'))):
        place('thigh_'+k); Fy=Ry(yp[0]*D2); pt=yp[1]*D2; m=A(s,1,1); an=sol.AN*m; ba=A(.128,.02,.095)*m; ball=np.array(ft)+A(0,.02,0)+Fy@A(0,0,.115); Rf=Fy@Rx(pt)@Rz(yp[2]*D2); ank=ball-Rf@(ba-an); ank=ank+A(0,max(0.,-(ank+(SOLE*m-an)@Rf.T)[:,1].min()),0);          # no part of the sole goes under the ground
        kn=nrm(Hp@A(s*.10,0,1)*.45+Fy@A(0,0,1)); tilt=(root-A(0,.9,0)-ank)*0; e,t=two('thigh_'+k,'calf_'+k,'foot_'+k,ank,kn+tilt); limb('thigh_'+k,'calf_'+k,'foot_'+k,e,t,nrm(np.cross(nrm(t-P[IX['thigh_'+k]]),kn)*-1)); R[IX['foot_'+k]]=Rf; R[IX['ball_'+k]]=Rf if abs(yp[2])>20 or pt>1.1 else Fy@Rx(max(0,pt)*.15+min(pt,0)); place('ball_'+k)
    for k in'lmr':
        for i in range(4): b=f'cape_{k}_0{i+1}'; R[IX[b]]=ch; place(b)
    return R,P
SHIELD_R=.41; WEAPON=(0,.76)          # reach of the weapon below and above the fist, along the blade
def clearshield(N,c,e):
    """turn a shield as little as needed so that the elbow stays behind the board and the rim stays above the ground"""
    for _ in range(3):
        w=e-c; l=max(np.linalg.norm(w),1e-6); w=w/l; s=-min(.075/l,.9)
        if N@w>s: q=N-w*(N@w); q=nrm(q) if np.linalg.norm(q)>1e-3 else nrm(np.cross(w,A(1,0,0))); N=q*math.sqrt(1-s*s)+w*s
        h=np.clip((c[1]-.02)/SHIELD_R,0,1); m=math.sqrt(1-h*h)
        if abs(N[1])<m: H=nrm(N*A(1,0,1)); N=H*h+A(0,m if N[1]>=0 else -m,0)
    return N
def cape(Rs,Ps,dt,loop=False,vel=(0,0,0),passes=1):
    """hang each cape chain as a damped rope with drag, colliding with the back and legs"""
    n=len(Rs); st={}
    for ps in range(3 if loop else 2):
        for f in(range(n) if loop or ps else [0]*30):
            for k in'lmr':
                ids=[IX[f'cape_{k}_0{i+1}'] for i in range(4)]; c5=IX['spine_05']; a=Ps[f][c5]+Rs[f][c5]@LOC[ids[0]]; ln=[np.linalg.norm(LOC[i]) for i in ids[1:]]+[.36]; back=Rs[f][c5]@A(0,0,-1.); back=nrm(back*[1,0,1]+A(0,0,-1e-3))
                if k not in st: u0=Rs[f][c5]@A(0,-1.,-.08); x=np.array([a+u0*sum(ln[:i+1]) for i in range(4)]); st[k]=[x,x.copy()]
                x,xo=st[k]; v=(x-xo)*.86; sp_=np.linalg.norm(v,axis=1)[:,None]; v=v*np.minimum(1,.075/np.maximum(sp_,1e-6)); xn=x+v+A(0,-9.8,0)*dt*dt-np.array(vel)*dt*.05; 
                xp=xn.copy()
                lie=min(1.,max(0.,1.4-2*abs(Rs[f][IX['spine_03']][1,1])))
                for it in range(8):
                    pr=a
                    for i in range(4):
                        d=xn[i]-pr; L=np.linalg.norm(d); xn[i]=pr+d*(ln[i]/max(L,1e-6)); 
                        for bone,r in(('pelvis',.20),('spine_03',.19),('calf_l',.115),('calf_r',.115),('thigh_l',.13),('thigh_r',.13)):
                            c=Ps[f][IX[bone]]; w=xn[i]-c; w[1]*=.35; q=np.linalg.norm(w)
                            if q<r: xn[i]+=w/max(q,1e-6)*(r-q)*np.array([1,.3,1])
                        for bone,th in(('spine_03',.238+.035*i),('pelvis',.225+.03*i)):      # never through the body: stay behind the back
                            j=IX[bone]; q=Rs[f][j].T@(xn[i]-Ps[f][j]); th=th if lie<=0 else th+((.165 if bone=='spine_03' else .15)+.004*i-th)*lie          # on a man lying down it settles onto his back
                            if abs(q[1])<.36 and abs(q[0])<.42 and q[2]>-th: q[2]=-th; xn[i]=Ps[f][j]+Rs[f][j]@q
                        xn[i][1]=max(xn[i][1],.02); pr=xn[i]
                st[k]=[xn,xn-(xn-x)*np.clip(1.-12*np.maximum(np.linalg.norm(xn-xp,axis=1)-.01,0),.1,1)[:,None]]
                if ps==(2 if loop else 1):
                    pr=a
                    for i,b in enumerate(ids): dr=nrm(LOC[ids[i+1]]) if i<3 else nrm(A(0,-1,-.1)); u=nrm(xn[i]-pr); R0=Rs[f][c5]; Rs[f][b]=rot_ab(R0@dr,u)@R0; Ps[f][b]=pr; pr=pr+u*(np.linalg.norm(LOC[ids[i+1]]) if i<3 else 0)
    return Rs,Ps
def keepclear(Rs,Ps,span):
    """how far the shield hand has to move in each frame for the fist and the weapon to pass the board instead of going through it"""
    T=len(Rs); out=np.zeros((T,3)); opt=[None]*T
    for f in range(T):
        R,P=Rs[f],Ps[f]; c=P[IX['shield_l']]; N=nrm(R[IX['shield_l']]@NB_); h=P[IX['weapon_r']]; d=R[IX['weapon_r']]@nrm(AXR*A(-1,1,1)); hd=(h-c)@N; hp=(h-c)-N*hd
        a,b=h+d*span[0]-c,h+d*span[1]-c; da,db=a@N,b@N; x=None
        if da*db<0: q=a+(b-a)*(da/(da-db)); x=q-N*(q@N)
        hit=abs(hd)<.08 and np.linalg.norm(hp)<SHIELD_R+.06; cut=x is not None and np.linalg.norm(x)<SHIELD_R+.015
        if not(hit or cut): continue
        fwd=max(hd+.10,da+.02 if cut else -9,db+.02 if cut else -9); bk=max(.10-hd,.02-da if cut else -9,.02-db if cut else -9); w=hp if hit else x; l=np.linalg.norm(w); lat=SHIELD_R+(.08 if hit else .03)-l; away=-w/max(l,1e-6)
        if hit and cut: lat=max(lat,SHIELD_R+.03-np.linalg.norm(x))
        opt[f]=(N*fwd,-N*bk*1.6,away*lat)
    f=0
    while f<T:
        if opt[f] is None: f+=1; continue
        e=f
        while e<T and opt[e] is not None: e+=1
        k=min(range(3),key=lambda k:max(np.linalg.norm(o[k]) for o in opt[f:e]))
        for i in range(f,e): out[i]=opt[i][k]/(1.6 if k==1 else 1)
        f=e
    return out
def clip(keys,sec,loop=False,life=.6,fps=30,seed=0,lead=1.,contact=None,vel=(0,0,0)):
    tr=track(keys,loop) if isinstance(keys,list) else keys; n=int(round(sec*fps)); N=n+1; rng=np.random.default_rng(seed); ph=rng.uniform(0,6.28,8); off=np.zeros((N,3))
    def frame(f):
        t=f/n
        def g(m):
            u=t+LEAD.get(m,0)*lead*(.75/sec if not loop else 0); v=np.array(tr(m,u),float); w=2*np.pi*(round(sec/2.4+.5) if loop else sec/2.4)*t
            if m=='pel': v=v+life*A(.006*math.sin(w+ph[0]),.004*math.sin(2*w+ph[1]) if loop else 0,.004*math.cos(w+ph[2]))
            if m=='sp': v=v+life*A(.8*math.sin(w+ph[3]),1.0*math.sin(w+ph[4]),.7*math.cos(w+ph[5]))
            if m=='hl': v=v+off[f]
            if m in('hr','hl'): v=v+life*A(.004*math.sin(w+ph[6]),.006*math.sin(w+ph[4]+.5),.004*math.cos(w+ph[7]))
            return v
        return solve(g)
    RP=[frame(f) for f in range(N)]
    if WEAPON and not loop and not BOW_HAND:
        for _ in range(4):
            need=keepclear([r for r,_ in RP],[p for _,p in RP],WEAPON)
            if not np.abs(need).max()>1e-4: break
            mag=np.linalg.norm(need,axis=1); wide=np.zeros_like(need); k=np.array([1,2,3,4,3,2,1.])/4                 # the shield starts to move early and comes back late, never in one frame
            for f in range(N):
                w=[(need[j]*k[j-f+3],mag[j]*k[j-f+3]) for j in range(max(0,f-3),min(N,f+4))]; wide[f]=max(w,key=lambda q:q[1])[0]
            off=off+wide; touched=set(np.nonzero(np.abs(wide).max(1)>0)[0]); RP=[frame(f) if f in touched else RP[f] for f in range(N)]
    Rs,Ps=[r for r,_ in RP],[p for _,p in RP]
    Rs,Ps=cape(Rs,Ps,1/fps,loop,vel=vel); 
    if loop: Rs[-1]=Rs[0].copy(); Ps[-1]=Ps[0].copy()
    return np.array(Rs),np.array(Ps)
O=lambda **k:k
LIB={}
def add(name,sec,keys,loop=False,**k): LIB[name]=dict(sec=sec,keys=keys,loop=loop,**k)
add('Idle',3.2,[(0,REST,{}),(.28,None,O(pel=(.032,-.018,.004),sp=(6,3,4),look=(.9,1.5,3))),(.55,None,O(pel=(.012,-.012,.0),hip=(-4,1,-1),sp=(-2,2,1),look=(-.7,1.55,3.))),(.8,None,O(pel=(.028,-.016,0),sp=(1,3,3),look=(-.2,1.5,3.))),(1,REST,{})],True)
add('Ready',2.0,[(0,READY,{}),(.27,None,O(pel=(.012,-.105,.015),hip=(-19,7,1),hr=(-.33,1.15,.16),sd=(.16,.70,.68),hl=(.165,1.20,.42))),(.55,None,O(pel=(-.022,-.080,-.035),hip=(-24,5,-1),hr=(-.36,1.195,.11),sd=(.24,.78,.56),hl=(.175,1.235,.39),yr=(-48,18))),(.8,None,O(pel=(-.012,-.098,-.005),hr=(-.345,1.17,.14))),(1,READY,{})],True)
# 1: a diagonal cut, high right to low left, the whole body turning behind it
add('Attack1',.75,[(0,READY,{}),(.13,None,O(pel=(-.03,-.105,-.07),hip=(-34,3,-3),sp=(-10,2,-5),hr=(-.40,1.46,-.04),sd=(-.18,.88,-.25),hl=(.13,1.24,.40),yr=(-50,6))),(.27,None,O(pel=(-.035,-.10,-.085),hip=(-42,0,-4),sp=(-20,-3,-7),hr=(-.36,1.66,-.12),sd=(-.10,.42,-.90),hl=(.10,1.26,.41),fl=(.125,.05,.25),yl=(6,-10))),(.40,None,O(pel=(0,-.12,.05),hip=(-10,8,2),sp=(0,9,2),hr=(-.27,1.63,.26),sd=(-.22,.93,.18),fl=(.13,.0,.36),yl=(4,0),hl=(.22,1.18,.30),sn=(.55,.05,.85),yr=(-40,26))),(.50,None,O(pel=(.02,-.145,.115),hip=(12,12,4),sp=(14,16,6),hr=(-.04,1.36,.585),sd=(.02,.22,.97),hl=(.31,1.14,.17),sn=(.80,.05,.6),yr=(-34,36))),(.59,None,O(pel=(.03,-.165,.13),hip=(22,14,5),sp=(22,20,8),hr=(.20,1.02,.50),sd=(.62,-.42,.66),hl=(.36,1.12,.08),yr=(-30,40))),(.70,None,O(hip=(20,13,4),sp=(18,17,6),hr=(.23,.95,.40),sd=(.80,-.42,.38),hl=(.33,1.14,.14))),(.86,None,O(pel=(0,-.10,.03),hip=(-8,8,0),sp=(6,11,2),hr=(-.18,1.06,.34),sd=(.34,.45,.82),hl=(.22,1.20,.34),sn=(.35,.06,.93),fl=(.127,.03,.27),yr=(-44,20))),(1,READY,{})],contact=.5)
# 2: a flat backhand out from under the shield, left to right
add('Attack2',.75,[(0,READY,{}),(.14,None,O(pel=(.02,-.115,-.03),hip=(-2,8,2),sp=(16,12,3),hr=(-.02,1.26,.34),sd=(.74,.55,.35),hl=(.24,1.27,.34),el=(-.8,.05,.3))),(.28,None,O(pel=(.035,-.125,-.04),hip=(8,9,3),sp=(26,12,4),hr=(.20,1.33,.30),sd=(.80,.18,-.57),hl=(.32,1.28,.27),el=(-.6,.1,.75),yr=(-40,22))),(.41,None,O(pel=(.0,-.125,.05),hip=(-8,9,0),sp=(12,11,0),hr=(.06,1.34,.52),sd=(.93,.10,.36),hl=(.34,1.16,.16),sn=(.75,.05,.66),el=(-.8,.2,.5),fl=(.14,.03,.28))),(.50,None,O(pel=(-.02,-.13,.085),hip=(-22,9,-2),sp=(-4,11,-3),hr=(-.14,1.33,.60),sd=(.06,.05,1.),hl=(.33,1.12,.08),sn=(.85,.05,.5),el=(-1,-.1,.1),fl=(.14,0,.32))),(.60,None,O(pel=(-.035,-.12,.07),hip=(-38,7,-4),sp=(-18,8,-5),hr=(-.55,1.30,.36),sd=(-.90,.06,.42),hl=(.34,1.10,.06),el=(-.8,-.5,-.3),yr=(-54,8))),(.72,None,O(hip=(-40,6,-4),sp=(-20,6,-5),hr=(-.60,1.30,.20),sd=(-.93,.28,.05),hl=(.31,1.14,.14))),(.87,None,O(pel=(-.02,-.095,.01),hip=(-28,6,-1),sp=(-4,8,-1),hr=(-.44,1.22,.14),sd=(-.12,.85,.45),hl=(.21,1.20,.34),sn=(.32,.06,.95),fl=(.128,.02,.24))),(1,READY,{})],contact=.5)
# 3: a lunging thrust past the rim of the shield
add('Attack3',.75,[(0,READY,{}),(.16,None,O(pel=(-.03,-.115,-.10),hip=(-40,3,-2),sp=(-14,4,-3),hr=(-.36,1.28,-.10),sd=(.10,.10,.99),hl=(.12,1.27,.44),el=(-.8,-.2,-.9),yr=(-52,4))),(.31,None,O(pel=(-.03,-.125,-.115),hip=(-46,3,-2),sp=(-20,3,-4),hr=(-.36,1.31,-.17),sd=(.13,.04,.99),hl=(.10,1.28,.45),fl=(.125,.07,.28),yl=(5,-16))),(.42,None,O(pel=(0,-.155,.09),hip=(-10,9,2),sp=(0,10,1),hr=(-.20,1.34,.34),sd=(.06,.03,1.),hl=(.24,1.20,.26),sn=(.6,.05,.8),fl=(.13,.03,.46),yr=(-44,28),el=(-.8,-.5,-.2))),(.50,None,O(pel=(.02,-.195,.21),hip=(14,14,3),sp=(16,16,3),hr=(-.04,1.33,.775),sd=(.02,.0,1.),hl=(.36,1.12,.06),sn=(.88,.05,.4),fl=(.135,0,.52),yl=(4,0),yr=(-38,44))),(.60,None,O(pel=(.02,-.20,.215),hr=(-.05,1.32,.76),sd=(.02,-.03,1.))),(.76,None,O(pel=(-.01,-.14,.08),hip=(-14,9,0),sp=(0,11,0),hr=(-.26,1.20,.36),sd=(.12,.30,.94),hl=(.22,1.2,.32),sn=(.4,.06,.9),fl=(.13,.05,.36),yl=(6,-8),yr=(-46,22))),(1,READY,{})],contact=.5)
add('Attack4',.75,[(0,READY,{}),(.16,None,O(pel=(0,-.05,-.02),hip=(-20,-2,0),sp=(-4,-6,0),hr=(-.28,1.62,.04),sd=(-.08,.75,-.62),look=(0,.3,1.1))),(.32,None,O(pel=(0,-.03,-.01),hip=(-16,-4,0),sp=(-6,-12,0),hr=(-.17,1.80,.02),sd=(0,.10,-.99),hl=(.26,1.25,.30),sn=(.5,.1,.85))),(.43,None,O(pel=(0,-.14,.10),hip=(-4,14,0),sp=(4,18,0),hr=(-.12,1.55,.46),sd=(0,.62,.78),fl=(.14,.02,.33))),(.50,None,O(pel=(0,-.27,.14),hip=(2,26,0),sp=(6,34,0),hr=(-.05,.92,.62),sd=(.02,-.52,.85),fl=(.14,0,.36),yr=(-36,40),hl=(.36,1.02,.10),sn=(.8,.05,.5))),(.62,None,O(pel=(0,-.29,.14),hr=(-.05,.84,.60),sd=(.02,-.62,.78))),(.82,None,O(pel=(0,-.15,.04),hip=(-14,12,0),sp=(4,16,0),hr=(-.26,1.02,.34),sd=(.12,.35,.92),hl=(.24,1.16,.30),sn=(.35,.06,.93),yr=(-46,20))),(1,READY,O(look=(0,1.2,2.)))],contact=.5)
# parries: shield flung up to meet a falling blow; sword swept across to turn a side cut
add('Parry1',.75,[(0,READY,{}),(.20,None,O(pel=(-.01,-.12,-.01),sp=(2,8,-2),hl=(.17,1.36,.38),sn=(.18,.25,.94))),(.40,None,O(pel=(0,-.075,.035),hip=(-26,2,-2),sp=(-4,0,-4),hl=(.12,1.62,.42),sn=(.10,.55,.82),hr=(-.43,1.12,.0),sd=(-.42,.70,.58),ell=(.95,-.35,.1))),(.50,None,O(pel=(0,-.10,.02),hip=(-27,1,-2),sp=(-5,-2,-4),hl=(.11,1.635,.40),sn=(.10,.58,.80))),(.57,None,O(pel=(-.01,-.175,-.055),hip=(-26,5,-1),sp=(-2,6,-3),hl=(.115,1.545,.33),sn=(.10,.52,.84),yr=(-48,2))),(.72,None,O(pel=(-.01,-.15,-.04),hl=(.14,1.46,.37),sn=(.16,.32,.93),hr=(-.40,1.14,.06),sd=(-.20,.76,.60))),(1,READY,{})],contact=.5)
add('Parry2',.75,[(0,READY,{}),(.22,None,O(pel=(-.02,-.10,-.03),hip=(-14,6,0),sp=(10,8,0),hr=(-.22,1.24,.26),sd=(.45,.85,.25),el=(-.8,-.6,0))),(.42,None,O(pel=(-.035,-.115,-.01),hip=(-36,5,-3),sp=(-12,7,-4),hr=(-.44,1.24,.40),sd=(-.10,.96,.26))),(.50,None,O(hr=(-.48,1.23,.39),sd=(-.16,.96,.22),hip=(-39,5,-3),sp=(-16,6,-5))),(.58,None,O(pel=(.01,-.14,-.05),hr=(-.42,1.18,.28),sd=(.06,.96,.27),sp=(-10,7,-3))),(.76,None,O(hr=(-.38,1.17,.20),sd=(.18,.80,.57))),(1,READY,{})],contact=.5)
CR=O(pel=(-.005,-.155,-.02),hip=(-26,10,0),sp=(2,16,0),hl=(.10,1.33,.37),sn=(.10,.14,.98),hr=(-.37,1.10,.04),sd=(.10,.62,.78),fl=(.14,0,.23),fr=(-.17,0,-.27),yr=(-50,18))
add('Block',1.6,[(0,READY,CR),(.3,None,O(pel=(.005,-.168,-.01),hl=(.105,1.315,.375))),(.62,None,O(pel=(-.012,-.148,-.03),hl=(.095,1.345,.365))),(1,READY,CR)],True)
add('Dodge',.55,[(0,READY,{}),(.18,None,O(pel=(0,-.19,.03),hip=(-22,12,0),sp=(4,18,0))),(.38,None,O(pel=(0,-.02,-.06),hip=(-24,-2,0),sp=(2,4,0),fl=(.12,.13,.12),fr=(-.14,.10,-.26),yl=(8,24),yr=(-46,30),hl=(.15,1.30,.42),hr=(-.40,1.26,.10))),(.55,None,O(pel=(0,-.05,-.07),fl=(.12,.09,.18),fr=(-.15,.02,-.28),yl=(8,8),yr=(-48,20))),(.70,None,O(pel=(0,-.20,-.03),hip=(-22,13,0),sp=(4,17,0),fl=(.125,0,.21),fr=(-.15,0,-.25),yl=(8,0),yr=(-48,8),hl=(.17,1.16,.40),hr=(-.36,1.08,.12))),(1,READY,{})])
# knocked about: the chest goes first, the feet catch up
add('StaggerB',.55,[(0,READY,{}),(.16,None,O(pel=(-.01,-.06,-.10),hip=(-18,-8,-3),sp=(-6,-20,-5),hl=(.36,1.36,.30),sn=(.5,.35,.8),hr=(-.50,1.30,.18),sd=(-.25,.80,.52),look=(0,1.7,2.),yl=(8,-18))),(.38,None,O(pel=(-.01,-.105,-.225),hip=(-14,-10,-2),sp=(-4,-16,-4),hl=(.42,1.24,.12),sn=(.75,.25,.6),hr=(-.55,1.18,.04),fr=(-.17,.05,-.42),fl=(.13,.02,.10),yr=(-46,24),yl=(8,-10))),(.55,None,O(pel=(0,-.165,-.20),hip=(-18,2,0),sp=(0,8,2),fr=(-.17,0,-.50),fl=(.13,0,.08),yr=(-48,10),yl=(8,0),hl=(.32,1.12,.22),hr=(-.46,1.05,.06),sd=(-.05,.6,.8))),(.80,None,O(pel=(0,-.12,-.09),hip=(-21,6,0),sp=(4,12,0),fr=(-.155,.03,-.32),fl=(.125,0,.17),hl=(.22,1.17,.35),sn=(.34,.08,.93),hr=(-.37,1.12,.11))),(1,READY,{})],life=.2)
add('StaggerF',.55,[(0,READY,{}),(.16,None,O(pel=(0,-.08,.09),hip=(-14,18,0),sp=(4,28,0),hl=(.30,1.10,.42),hr=(-.42,1.10,.28),sd=(-.1,.2,.97),look=(0,.8,1.6))),(.40,None,O(pel=(0,-.16,.20),hip=(4,24,2),sp=(6,30,2),fr=(-.14,.06,.22),yr=(-20,20),hl=(.34,1.02,.36),hr=(-.42,1.0,.34),yl=(8,24))),(.56,None,O(pel=(0,-.18,.20),hip=(4,18,2),sp=(6,24,2),fr=(-.14,0,.36),yr=(-16,0))),(.80,None,O(pel=(0,-.12,.08),hip=(-12,10,0),sp=(4,14,0),fr=(-.15,.05,.02),yr=(-34,16),hl=(.22,1.16,.38),hr=(-.37,1.12,.18),yl=(8,4))),(1,READY,{})],life=.2)
def side(s): return [(0,READY,{}),(.16,None,O(pel=(.10*s,-.07,-.01),hip=(-20+8*s,4,-10*s),sp=(10*s,4,-22*s),hl=(.24+.12*s,1.26,.32),hr=(-.42+.10*s,1.20,.14),sd=(.1-.4*s,.8,.45))),(.40,None,O(pel=(.21*s,-.13,0),hip=(-18,5,-6*s),sp=(6*s,8,-14*s),fl=(.125+(.26 if s>0 else .02),.05 if s>0 else 0,.20),fr=(-.15-(.26 if s<0 else -.02),.05 if s<0 else 0,-.235))),(.56,None,O(pel=(.19*s,-.165,0),sp=(2*s,12,4*s),fl=(.125+(.30 if s>0 else .02),0,.20),fr=(-.15-(.30 if s<0 else -.02),0,-.235))),(.80,None,O(pel=(.07*s,-.115,-.01),sp=(4,10,1*s),hip=(-22,6,0),fl=(.125+(.10 if s>0 else 0),.03 if s>0 else 0,.20),fr=(-.15-(.10 if s<0 else 0),.03 if s<0 else 0,-.235))),(1,READY,{})]
add('StaggerL',.55,side(1),life=.2); add('StaggerR',.55,side(-1),life=.2)
LB=O(pel=(0,-.80,-.52),hip=(-8,-88,4),sp=(4,3,2),hl=(.55,.20,-.80),sn=(.25,.95,.1),hr=(-.62,.12,-.72),sd=(-.75,.02,.66),fl=(.20,.03,.22),fr=(-.22,.05,.06),yl=(20,-62),yr=(-32,-35),look=(.6,1.8,.2),lw=(.55,),el=(-.8,.0,-.6),ell=(.9,.0,-.5))
add('DownB',.9,[(0,READY,{}),(.10,None,O(pel=(0,-.05,-.12),hip=(-14,-14,0),sp=(0,-22,0),hl=(.42,1.42,.26),sn=(.4,.5,.75),hr=(-.55,1.38,.18),sd=(-.3,.85,.4),look=(0,1.9,2.))),(.28,None,O(pel=(0,-.34,-.38),hip=(-10,-42,2),sp=(2,-8,0),hl=(.60,1.10,.0),sn=(.55,.7,.4),hr=(-.66,1.02,-.10),sd=(-.6,.6,.5),fl=(.15,.16,.24),fr=(-.17,.02,-.05),yl=(10,-30),yr=(-40,-14))),(.46,None,O(pel=(0,-.80,-.50),hip=(-9,-72,3),sp=(4,14,1),hl=(.62,.55,-.52),sn=(.4,.9,.2),hr=(-.70,.42,-.55),sd=(-.7,.35,.6),fl=(.18,.30,.34),fr=(-.20,.20,.16),yl=(14,-50),yr=(-34,-40),lw=(.8,))),(.60,None,{**LB,**O(sp=(4,8,2),fl=(.20,.16,.28))}),(.70,None,LB),(1,None,LB)],life=.1,lead=.4)
add('RiseB',1.0,[(0,READY,LB),(.20,None,O(pel=(.04,-.80,-.44),hip=(10,-62,14),sp=(14,34,8),hr=(-.40,.13,-.62),sd=(-.8,.05,.5),hl=(.48,.62,-.12),sn=(.5,.4,.75),fl=(.17,0,.12),fr=(-.20,0,-.10),yl=(10,-6),yr=(-35,0),look=(0,1.2,2.4),lw=(.9,))),(.42,None,O(pel=(.05,-.58,-.26),hip=(6,-6,8),sp=(8,44,4),hr=(-.40,.34,-.18),sd=(-.45,.1,.88),hl=(.34,.88,.22),fl=(.15,0,.18),fr=(-.17,0,-.30),yr=(-44,42))),(.64,None,O(pel=(.02,-.36,-.08),hip=(-12,22,2),sp=(2,32,2),hr=(-.42,.80,.10),sd=(-.05,.35,.93),hl=(.23,1.06,.34),sn=(.34,.12,.93),fr=(-.155,0,-.25),yr=(-48,34))),(.84,None,O(pel=(-.01,-.15,-.01),hip=(-21,11,0),sp=(4,16,0),hr=(-.36,1.08,.13),sd=(.14,.66,.73),hl=(.18,1.18,.39))),(1,READY,{})],life=.2,lead=.4)
DB={**LB,**O(hip=(-14,-90,9),sp=(12,-2,7),hl=(.66,.13,-.62),sn=(.12,.99,.05),hr=(-.72,.08,-.44),sd=(-.9,.0,.42),fl=(.26,.03,.30),fr=(-.18,.02,.02),yl=(44,-66),yr=(-58,-30),look=(1.6,.5,-.8),lw=(.6,))}
add('DeathB',1.5,[(0,READY,{}),(.07,None,O(pel=(0,-.07,-.09),hip=(-18,-4,-2),sp=(-8,-16,-6),hl=(.34,1.30,.30),sn=(.45,.3,.85),hr=(-.50,1.26,.14),sd=(-.3,.75,.5),look=(0,1.8,2.))),(.22,None,O(pel=(-.02,-.16,-.13),hip=(-22,6,-5),sp=(-2,26,-7),hl=(.24,1.02,.26),sn=(.6,-.1,.8),hr=(-.44,.92,.16),sd=(-.2,-.35,.9),fr=(-.17,0,-.40),yr=(-46,16),look=(0,.7,1.4),lw=(.5,))),(.38,None,O(pel=(-.01,-.36,-.22),hip=(-18,-6,-6),sp=(4,18,-6),hl=(.34,.86,.18),hr=(-.50,.70,.02),sd=(-.45,-.45,.75),fl=(.14,0,.18),yl=(10,0),lw=(.3,))),(.52,None,O(pel=(0,-.66,-.42),hip=(-12,-46,0),sp=(8,-6,0),hl=(.56,.74,-.22),sn=(.4,.8,.4),hr=(-.66,.50,-.22),sd=(-.75,.1,.6),fl=(.18,.02,.26),yl=(22,-20),yr=(-46,-6),look=(.4,1.9,.8))),(.62,None,{**DB,**O(pel=(0,-.83,-.52),hip=(-14,-84,8),hl=(.64,.34,-.58),hr=(-.72,.24,-.46),sp=(10,8,5))}),(.70,None,{**DB,**O(hl=(.66,.17,-.62))}),(.80,None,DB),(1,None,DB)],life=0.,lead=.25)

LF=O(pel=(0,-.785,.40),hip=(-6,86,3),sp=(3,2,2),hl=(.55,.12,1.02),sn=(.15,-.97,.2),hr=(-.52,.09,1.10),sd=(-.45,-.03,.89),fl=(.17,.01,-.50),fr=(-.16,.01,-.47),yl=(14,76,0),yr=(-16,74,0),look=(-1.5,.3,1.6),lw=(.6,),el=(-.95,.1,.1),ell=(.95,.1,.1))
add('DownF',.9,[(0,READY,{}),(.10,None,O(pel=(0,-.09,.12),hip=(-14,22,0),sp=(4,28,0),hl=(.32,1.10,.46),hr=(-.42,1.12,.34),sd=(-.1,.3,.95),look=(0,.5,1.6),yr=(-46,30))),(.28,None,O(pel=(0,-.42,.26),hip=(-8,40,2),sp=(4,30,2),hl=(.42,.66,.82),sn=(.25,-.3,.92),hr=(-.46,.62,.80),sd=(-.2,-.1,.97),fr=(-.15,.02,-.24),yr=(-34,54),yl=(8,30))),(.44,None,O(pel=(0,-.70,.36),hip=(-6,72,3),sp=(3,10,2),hl=(.52,.22,1.02),sn=(.2,-.85,.5),hr=(-.52,.16,1.06),sd=(-.4,0,.92),fl=(.16,.04,-.22),fr=(-.16,.02,-.40),yl=(12,64,0),yr=(-20,66,0),look=(-.8,.3,1.8))),(.56,None,{**LF,**O(sp=(3,-6,2),fl=(.17,.10,-.50))}),(.68,None,LF),(1,None,LF)],life=.1,lead=.4)
add('RiseF',1.0,[(0,READY,LF),(.20,None,O(pel=(.02,-.72,.24),hip=(-6,70,4),sp=(2,-8,2),hr=(-.40,.10,.86),sd=(-.5,0,.86),hl=(.40,.40,.90),sn=(.2,-.2,.95),look=(0,.9,2.5),lw=(.9,),fl=(.16,.02,-.36),yl=(10,60,0))),(.44,None,O(pel=(.03,-.46,.06),hip=(-8,40,4),sp=(2,16,2),hr=(-.42,.34,.55),sd=(-.45,.1,.88),hl=(.26,.86,.52),sn=(.2,.06,.97),fl=(.14,0,.20),yl=(8,0),fr=(-.16,0,-.30),yr=(-36,52))),(.68,None,O(pel=(.02,-.28,-.01),hip=(-16,18,1),sp=(3,20,1),hr=(-.40,.84,.26),sd=(-.1,.45,.88),hl=(.20,1.10,.40),yr=(-46,28),fr=(-.152,0,-.25))),(.86,None,O(pel=(-.01,-.13,-.01),hip=(-21,9,0),sp=(4,13,0),hr=(-.37,1.08,.15),sd=(0,.7,.7))),(1,READY,{})],life=.2,lead=.4)
DF={**LF,**O(pel=(.02,-.81,.40),hip=(-14,88,-8),sp=(-6,0,-6),hl=(.30,.10,1.36),hr=(-.62,.06,.62),sd=(-.95,-.02,-.2),fl=(.24,.01,-.44),yl=(34,78,0),yr=(-8,76,0),look=(-1.6,.0,1.0))}
add('DeathF',1.5,[(0,READY,{}),(.07,None,O(pel=(0,-.08,.07),hip=(-16,12,-2),sp=(2,-14,-3),hl=(.34,1.24,.34),hr=(-.50,1.22,.20),sd=(-.3,.7,.6),look=(0,2.,2.))),(.24,None,O(pel=(-.01,-.36,.04),hip=(-16,8,-3),sp=(4,16,-4),hl=(.36,.92,.28),sn=(.6,0,.8),hr=(-.46,.80,.18),sd=(-.3,-.3,.9),fl=(.14,0,.14),fr=(-.16,0,-.32),yr=(-34,48),yl=(8,8),look=(0,.7,1.4),lw=(.35,))),(.40,None,O(pel=(-.01,-.50,.08),hip=(-12,20,-3),sp=(4,28,-5),hl=(.36,.66,.42),hr=(-.48,.56,.30),fl=(.14,0,-.10),yl=(8,48))),(.54,None,{**DF,**O(pel=(.02,-.70,.30),hip=(-13,68,-6),sp=(0,12,-6),hl=(.36,.30,1.10),hr=(-.60,.24,.66),fl=(.20,.01,-.34),yl=(26,70,0),fr=(-.16,.01,-.42))}),(.62,None,{**DF,**O(sp=(-5,-5,-6))}),(.70,None,DF),(1,None,DF)],life=0.,lead=.25)
def fallside(s):
    top,bot=('r','l') if s>0 else('l','r'); X=O(pel=(.42*s,-.80,.0),hip=(-14,8,-84*s),sp=(8*s,16,-4*s),look=(1.2*s,.3,1.4),lw=(.4,)); sx=lambda a,b,c:(a*s,b,c)
    X['f'+bot]=sx(-.46,.05,.10); X['f'+top]=sx(-.36,.10,.34); X['y'+bot]=(0,-10,-78*s); X['y'+top]=(0,-14,-74*s)
    if s>0: X.update(hl=(1.02,.10,.44),sn=(.1,.97,.2),hr=(.78,.12,.50),sd=(.25,-.03,.97),el=(-.2,.3,.9),ell=(.3,-.2,.9))
    else: X.update(hr=(-1.06,.07,.40),sd=(-.5,-.02,.86),hl=(-.55,.40,.52),sn=(.15,.75,.6),el=(-.3,-.2,.9),ell=(.9,.3,.5))
    Y={**X,**O(pel=(.36*s,-.60,-.0),hip=(-16,8,-58*s),sp=(6*s,14,-18*s))}; Y['f'+bot]=sx(-.20,.02,.06); Y['f'+top]=sx(-.24,.10,.20); Y['y'+bot]=(0,-4,-40*s); Y['y'+top]=(0,-10,-50*s)
    if s>0: Y.update(hl=(.92,.42,.36),sn=(.5,.7,.5),hr=(.42,.50,.50),sd=(.2,-.3,.93))
    else: Y.update(hr=(-.92,.36,.30),sd=(-.6,-.1,.8),hl=(-.30,.74,.44),sn=(.1,.5,.85))
    return [(0,READY,{}),(.07,None,O(pel=(.07*s,-.09,-.01),hip=(-20,6,-8*s),sp=(8*s,8,-20*s),hl=(.24+.08*s,1.24,.32),hr=(-.42+.08*s,1.14,.14),look=(.4*s,1.,2.))),(.24,None,O(pel=(.10*s,-.32,-.01),hip=(-18,12,-10*s),sp=(4*s,26,-18*s),hl=(.30+.06*s,.88,.28),sn=(.6,0,.8),hr=(-.42+.06*s,.80,.18),sd=(-.2,-.2,.95),yr=(-46,30),look=(.4*s,.4,1.3),lw=(.4,))),(.46,None,Y),(.58,None,{**X,**O(sp=(8*s,14,6*s))}),(.68,None,X),(1,None,X)]
add('DeathL',1.5,fallside(1),life=0.,lead=.25); add('DeathR',1.5,fallside(-1),life=0.,lead=.25)
# travelling: feet planted against a moving ground, hips carrying the weight over them
def gait(T,L,d,dirn,lift,base,bob,run=False,lean=0,width=.105,stag=(0,0)):
    dv=A(math.sin(dirn*D2),0,math.cos(dirn*D2)); fwd=dv[2]; bs=dict(READY); bs.update(base); tl=track([(0,bs,{}),(1,bs,{})])
    def foot(ph):
        ph%=1; tr_=L*d
        if ph<d: u=ph/d; off=tr_*(.5-u); h=0.; hp=max(0,(u-.55)/.45)**1.5*(38 if run else 32)*max(fwd,.35) if fwd>=-.1 else max(0,(.30-u)/.30)*22; hp-= max(0,(.16-u)/.16)*(6 if run else 14)*max(fwd,0); pt=hp
        else:
            u=(ph-d)/(1-d); e=u*u*(3-2*u); off=tr_*(-.5+e); h=lift*math.sin(math.pi*u**.85)**1.2; a,b=((38 if run else 32)*max(fwd,.35) if fwd>=-.1 else 0,-(6 if run else 14)*max(fwd,0) if fwd>=-.1 else 22); pt=a+(b-a)*e+math.sin(math.pi*u)*(26 if run else 6)*max(fwd,0)
        return off,h,pt
    def g(n,t):
        v=np.array(tl(n,0),float).copy(); w=2*np.pi*t; mid=d/2                             # left foot is mid-stance at t=mid, right half a loop later
        c1=math.cos(w-2*np.pi*mid); c2=math.cos(2*w-4*np.pi*mid); s1=math.sin(w-2*np.pi*mid)
        if n in('fl','fr'):
            o,h,p=foot(t+(0 if n=='fl' else .5)); sgn=1 if n=='fl' else -1; q=A(sgn*width,0,stag[0] if sgn>0 else stag[1])+dv*o; q[1]=h; return q
        if n in('yl','yr'): o,h,p=foot(t+(0 if n=='yl' else .5)); v[1]=p; return v
        if n=='pel': return v+A(.022*c1,bob*(-c2 if run else c2),0)+dv*0
        if n=='hip': return v+A((9 if run else 6)*s1*fwd,(1.5)*c2,3.2*-c1*(1 if not run else .8))
        if n=='sp': return v+A(-(13 if run else 8)*s1*fwd,2*-c2,3*c1)
        if n=='hr': return v+A(.015*s1,.02*c2,(.075 if run else .035)*s1*-fwd)+A(0,-.012*math.cos(2*w-4*np.pi*mid-.8),0)
        if n=='hl': return v+A(.012*c1,.016*math.cos(2*w-4*np.pi*mid-.9),(.04 if run else .02)*s1*fwd)
        return v
    return g
MARCH=O(pel=(0,-.045,0),hip=(-6,3,0),sp=(4,5,0),hr=(-.40,.98,.20),sd=(-.05,.45,.89),hl=(.27,1.14,.34),sn=(.42,.05,.9),yl=(6,0),yr=(-8,0))
GUARD=O(pel=(0,-.115,0),hip=(-14,7,0),sp=(4,11,0),yl=(8,0),yr=(-26,0))
RUN=O(pel=(0,-.10,.0),hip=(-6,14,0),sp=(4,12,0),hr=(-.41,1.02,.12),sd=(-.10,.55,.83),hl=(.25,1.18,.36),sn=(.40,.08,.91),yl=(4,0),yr=(-6,0))
add('Walk',1.,gait(1.,1.40,.60,0,.075,MARCH,.016),True); add('Run',.7,gait(.7,2.6,.36,0,.16,RUN,.034,True),True)
add('Back',.9,gait(.9,.95,.62,180,.07,GUARD,.012,width=.13),True)
add('StrafeL',.9,gait(.9,.66,.60,90,.07,GUARD,.014,width=.20,stag=(.11,-.13)),True); add('StrafeR',.9,gait(.9,.66,.60,-90,.07,GUARD,.014,width=.20,stag=(.11,-.13)),True)
METRES=dict(Walk=1.40,Run=2.6,Back=.95,StrafeL=.66,StrafeR=.66)
ORDER='Idle Ready Walk Run Back StrafeL StrafeR Attack1 Attack2 Attack3 Attack4 Parry1 Parry2 Block Dodge StaggerB StaggerF StaggerL StaggerR DownB RiseB DownF RiseF DeathB DeathF DeathL DeathR'.split(); assert set(ORDER)==set(LIB),set(ORDER)^set(LIB)

LIB['Run']['vel']=(0,0,3.7); LIB['Walk']['vel']=(0,0,1.2)
def make(n): c=dict(LIB[n]); return clip(c.pop('keys'),c.pop('sec'),c.pop('loop'),**c)
