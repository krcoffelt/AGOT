"""One skeleton for every person, Unreal bone names. Game space: metres, Y up, facing +Z, the soldier's left is +X."""
from body import *
pose()
def _m(p): return np.array(p,float)*[-1,1,1]
hd_=nrm(sol.HA-sol.WR); ax_=nrm(A(0,0,1.)-hd_*hd_[2]); AXR=nrm(ax_-hd_*.10-A(.16,0,0)); GRIP=sol.HA-hd_*.026          # sword line and grip centre, right hand (mirrored x)
B_=[('root',None,(0,0,0)),('pelvis','root',(0,.985,-.005)),('spine_01','pelvis',(0,1.06,-.012)),('spine_02','spine_01',(0,1.14,-.015)),('spine_03','spine_02',(0,1.22,-.018)),('spine_04','spine_03',(0,1.31,-.022)),('spine_05','spine_04',(0,1.40,-.025)),('neck_01','spine_05',(0,1.50,-.024)),('neck_02','neck_01',(0,1.55,-.012)),('head','neck_02',(0,1.60,.004))]
for s,k in((1,'l'),(-1,'r')):
    m=lambda p:np.array(p,float)*[s,1,1]
    B_+=[('clavicle_'+k,'spine_05',m((.030,1.445,-.004))),('upperarm_'+k,'clavicle_'+k,m(sol.SH)),('lowerarm_'+k,'upperarm_'+k,m(sol.EL)),('hand_'+k,'lowerarm_'+k,m(sol.WR)),('thigh_'+k,'pelvis',m(sol.HI)),('calf_'+k,'thigh_'+k,m(sol.KN)),('foot_'+k,'calf_'+k,m(sol.AN)),('ball_'+k,'foot_'+k,m((.128,.02,.095)))]
B_+=[('weapon_r','hand_r',_m(GRIP)),('shield_l','hand_l',GRIP)]
for k,x in(('l',.15),('m',0.),('r',-.15)):
    for i,y in enumerate((1.50,1.20,.88,.55)): B_.append((f'cape_{k}_0{i+1}','spine_05' if i==0 else f'cape_{k}_0{i}',(x*(1+.12*i),y,-.20-.035*i)))
NAME=[b[0] for b in B_]; IX={n:i for i,n in enumerate(NAME)}; PAR=np.array([-1 if b[1] is None else IX[b[1]] for b in B_]); POS=np.array([np.asarray(b[2],float) for b in B_]); LOC=np.array([POS[i]-(POS[PAR[i]] if PAR[i]>=0 else 0) for i in range(len(B_))])
def fk(R,root=None):
    """R (n,3,3) global rotations (bind = identity) and pelvis position -> joint positions"""
    P=np.zeros((len(B_),3))
    for i in range(len(B_)):
        p=PAR[i]; P[i]=LOC[i] if p<0 else P[p]+R[p]@LOC[i]
        if NAME[i]=='pelvis' and root is not None: P[i]=root
    return P
def soft(y,ks):
    """blend along a chain of (height, bone): partition of unity"""
    W=np.zeros((len(y),len(B_))); hs=[k[0] for k in ks]; ns=[IX[k[1]] for k in ks]; t=np.interp(y,hs,np.arange(len(hs))); i=np.minimum(t.astype(int),len(hs)-2); f=t-i; f=f*f*(3-2*f); np.add.at(W,(np.arange(len(y)),np.array(ns)[i]),1-f); np.add.at(W,(np.arange(len(y)),np.array(ns)[i+1]),f); return W
TOR=[(.98,'pelvis'),(1.08,'spine_01'),(1.16,'spine_02'),(1.25,'spine_03'),(1.34,'spine_04'),(1.43,'spine_05')]
def limb_q(p,a,b): d=b-a; return ((p-a)@d)/(d@d)
def weights(g,p,part=None):
    n=len(p); W=np.zeros((n,len(B_))); y=p[:,1]; L=p[:,0]>0; one=lambda m,b:W.__setitem__((np.where(m)[0],IX[b]),1.)
    if g=='helm': one(np.ones(n,bool),'head')
    elif g in('head','coif'): W=soft(y,[(1.45,'spine_05'),(1.51,'neck_01'),(1.555,'neck_02'),(1.60,'head')])
    elif g=='coat': W=soft(y,TOR)
    elif g=='arm2': one(L,'shield_l'); one(~L,'weapon_r')
    elif g=='arms':
        for s,k in((1,'l'),(-1,'r')):
            m=np.where((p[:,0]*s)>0)[0]; q=p[m]*[s,1,1]; tu=limb_q(q,sol.SH,sol.EL); tl=limb_q(q,sol.EL,sol.WR); w=np.zeros((len(m),len(B_))); fore=sstep(.0,.10,tl); hand=sstep(.88,1.02,tl)*(fore>0); cl=(1-sstep(-.35,.30,tu))*.45*(1-fore); w[:,IX['hand_'+k]]=hand; w[:,IX['lowerarm_'+k]]=fore*(1-hand); w[:,IX['clavicle_'+k]]=cl; w[:,IX['upperarm_'+k]]=1-fore-cl; W[m]=w
    elif g=='mail':
        T=soft(y,TOR); W=T.copy()
        for s,k in((1,'l'),(-1,'r')):
            q=p*[s,1,1]; tu=limb_q(q,sol.SH,sol.EL); tl=limb_q(q,sol.EL,sol.WR); c=sol.SH+np.clip(tu,0,1)[:,None]*(sol.EL-sol.SH); d=np.linalg.norm(q-c,axis=1); c2=sol.EL+np.clip(tl,0,1)[:,None]*(sol.WR-sol.EL); d2=np.linalg.norm(q-c2,axis=1); arm=np.maximum(sstep(.165,.23,q[:,0])*(np.minimum(d,d2)<.13),(q[:,0]>.24)*(np.minimum(d,d2)<.12)); fore=sstep(-.12,.14,tl)*(d2<d+.03); hand=sstep(.95,1.05,tl)*0
            w=np.zeros((n,len(B_))); sh=(1-sstep(-.1,.35,tu))*.35; w[:,IX['spine_05']]=sh*(1-fore); w[:,IX['upperarm_'+k]]=(1-sh)*(1-fore); w[:,IX['lowerarm_'+k]]=fore; W=W*(1-arm[:,None])+w*arm[:,None]
            leg=sstep(1.0,.62,y)*sstep(-.09,.09,q[:,0])*.86*(1-arm); W=W*(1-leg[:,None]); W[:,IX['thigh_'+k]]+=leg
    elif g=='legs':
        for s,k in((1,'l'),(-1,'r')):
            m=np.where((p[:,0]*s)>0)[0]; W[m]=soft(y[m],[(.045,'foot_'+k),(.10,'foot_'+k),(.155,'calf_'+k),(.485,'calf_'+k),(.560,'thigh_'+k),(.84,'thigh_'+k),(.99,'pelvis')]); b=m[(p[m,1]<.10)]; f=sstep(.06,.13,p[b,2]); W[b]*=(1-f)[:,None]; W[b,IX['ball_'+k]]+=f
    elif g=='cloth':
        cape=p[:,2]<-.165; cape|=(y<1.40); W=soft(y,TOR); t=np.interp(p[:,0]/(.16*(1+.10*(1.5-y))),[-1,0,1],[0,1,2]); C=np.zeros((n,len(B_)))
        for i,k in enumerate('rml'): C+=soft(y,[(.55,f'cape_{k}_04'),(.88,f'cape_{k}_03'),(1.20,f'cape_{k}_02'),(1.46,f'cape_{k}_01'),(1.53,'spine_05')])*np.clip(1-np.abs(t-i),0,1)[:,None]
        c=np.where(cape)[0]; W[c]=C[c]
    W[W<.02]=0; o=np.argsort(-W,1)[:,4:]; np.put_along_axis(W,o,0,1); s=W.sum(1); assert (s>0).all(),(g,(s==0).sum()); return W/s[:,None]
ARMG=dict(l_shield='shield_l',t_shield='shield_l',a_spear='weapon_r',a_spear1='weapon_r',a_blade='weapon_r',a_axe='weapon_r',a_bow='shield_l',a_quiver='pelvis',l_cap='head')      # whole pieces from the weapons thread
def weights(g,p,part,_old=weights):
    if g=='gamb': g='mail'
    n=len(p); y=p[:,1]; W=np.zeros((n,len(B_))); st=lambda *a:np.array([str(x).startswith(a) for x in part])
    if g in ARMG: W[:,IX[ARMG[g]]]=1; return W
    if g.startswith('l_'):
        if g in('l_eyes','l_head','l_hat'): return weights(g[2:] if g!='l_hat' else 'eyes',p,part)
        if g=='l_limbs':
            h=st('glove'); W[h]=weights('arms',p,part)[h] if h.all() else _sub('arms',p,part,h); q=~h; W[q]=_sub('legs',p,part,q); return _cut(W)
        if g=='l_coat':
            sl=st('gamb_sl','cuff'); return _sub('mail',p,part,np.ones(n,bool))
        if g=='l_tab':
            W=skirt(soft(y,TOR),p,y)
            for u in np.unique(part):
                if str(u).startswith(('buckle','purse','knife')): m=part==u; W[m]=W[m].mean(0)
            return _cut(W)
        W=soft(y,[(1.44,'spine_05'),(1.51,'neck_01'),(1.555,'neck_02'),(1.60,'head')]); m=st('mantle'); T=soft(y,[(1.30,'spine_05'),(1.52,'spine_05'),(1.60,'neck_01')])
        for s,k in((1,'l'),(-1,'r')): c=sstep(.10,.24,p[:,0]*s); T*=(1-c*.75)[:,None]; T[:,IX['clavicle_'+k]]+=c*.45; T[:,IX['upperarm_'+k]]+=c*.30
        W[m]=T[m]; return _cut(W)
    if g=='t_coat': return weights('l_tab',p,part)
    if g in('n_pelt','n_furhair'):                                                            # a heavy skin: follows the back, slides over the shoulders
        W=soft(y,TOR); fur=st('pelt','pile','fur')
        for s,k in((1,'l'),(-1,'r')): c=sstep(.12,.26,p[:,0]*s)*sstep(1.18,1.34,y)*fur; W*=(1-c*.75)[:,None]; W[:,IX['clavicle_'+k]]+=c*.45; W[:,IX['upperarm_'+k]]+=c*.30
        for u in np.unique(part):
            if str(u).startswith(('buckle','purse')): m=part==u; W[m]=W[m].mean(0)
        return _cut(W)
    if g=='n_hair': g='hair'
    if g[:2] in("t_","r_","n_"): return weights(g[2:],p,part)
    if g in('eyes','hair','l_hair'): W[:,IX['head']]=1; return W
    if g in('helm','arm2','head','coif'):
        if g=='arm2':
            sh=st('board','rim','boss','grbar','rv_'); W[sh,IX['shield_l']]=1; W[~sh,IX['weapon_r']]=1; return W
        return _old(g,p)
    if g=='coat':                                                                            # plates bend only through the waist
        W=soft(y,[(1.0,'pelvis'),(1.09,'spine_01'),(1.17,'spine_02'),(1.25,'spine_03'),(1.35,'spine_04'),(1.43,'spine_05')])
        W=skirt(W,p,y)
        for u in np.unique(part):                                                            # straps, buckles move as solid pieces
            if str(u).startswith('buckle'): m=part==u; W[m]=W[m].mean(0)
        return _cut(W)
    for s,k in((1,'l'),(-1,'r')):
        q=p*[s,1,1]; on=q[:,0]>0; tu=limb_q(q,sol.SH,sol.EL); tl=limb_q(q,sol.EL,sol.WR); I=lambda b:IX[b+'_'+k]
        if g=='arms':
            cop=st('cop','spst')&on; W[cop,I('clavicle')]=.50; W[cop,I('upperarm')]=.50
            for i,u in enumerate((.62,.74,.86,.95)): m=st(f'lame{k.upper()}{i}',f'lrim{k.upper()}{i}'); W[m,I('upperarm')]=u; W[m,I('clavicle')]=1-u
            gl=st('glove')&on; h=sstep(-.02,.05,limb_q(q,sol.WR,sol.HA)*np.linalg.norm(sol.HA-sol.WR)); W[gl,I('hand')]=h[gl]; W[gl,I('lowerarm')]=1-h[gl]
            m=on&(W.sum(1)==0); up=m&(tl<-.05); W[m&~up,I('lowerarm')]=1; W[up,I('upperarm')]=1
        if g=='legs':
            hs=st('hose')&on; W[hs]=soft(y[hs],[(.40,'calf_'+k),(.47,'calf_'+k),(.575,'thigh_'+k),(.86,'thigh_'+k),(.99,'pelvis')])
            kn=st('knee','krim')&on; W[kn,I('calf')]=.55; W[kn,I('thigh')]=.45
            bo=st('boot','sole')&on; W[bo]=soft(y[bo],[(.02,'foot_'+k),(.085,'foot_'+k),(.165,'calf_'+k),(.3,'calf_'+k)]); f=sstep(.06,.135,q[:,2])*(y<.12); b=np.where(bo)[0]; W[b]*=(1-f[b])[:,None]; W[b,I('ball')]+=f[b]
            r=on&(W.sum(1)==0); lo=r&(y<.16); W[lo,I('foot')]=.5; W[lo,I('calf')]=.5; W[r&~lo,I('calf')]=1
        if g=='mail':
            sl=st('sleeve','cuff','gamb_sl')&on; fo=sstep(-.13,.15,tl); c=(1-sstep(-.15,.30,tu))*.5; w=np.zeros_like(W); w[:,I('lowerarm')]=fo; w[:,I('upperarm')]=(1-fo)*(1-c); w[:,I('clavicle')]=(1-fo)*c; W[sl]=w[sl]
    if g=='mail':
        b=W.sum(1)==0; T=soft(y,TOR); q=np.abs(p[:,0])
        for s,k in((1,'l'),(-1,'r')):
            x=p[:,0]*s; sh=sstep(.11,.20,x)*sstep(1.30,1.40,y); T*=(1-sh*.8)[:,None]; T[:,IX['clavicle_'+k]]+=sh*.5; T[:,IX['upperarm_'+k]]+=sh*.3
        T=skirt(T,p,y); W[b]=T[b]
    if g=='cloth':
        cl=st('cloak'); T=soft(y,[(1.30,'spine_05'),(1.50,'spine_05'),(1.58,'neck_01')]); T[:,IX['neck_01']]*=.6; T/=T.sum(1)[:,None]; W=T
        t=np.interp(p[:,0]/(.15*(1+.35*(1.5-y))),[-1,0,1],[0,1,2]); C=np.zeros_like(W)
        for i,k in enumerate('rml'): C+=soft(y,[(.45,f'cape_{k}_04'),(.70,f'cape_{k}_03'),(1.02,f'cape_{k}_02'),(1.36,f'cape_{k}_01'),(1.50,'spine_05')])*np.clip(1-np.abs(t-i),0,1)[:,None]
        W[cl]=C[cl]
    return _cut(W)
def _cut(W):
    W=W.copy(); W[W<.02]=0; o=np.argsort(-W,1)[:,4:]; np.put_along_axis(W,o,0,1); s=W.sum(1); assert (s>1e-6).all(),(s==0).sum(); return W/s[:,None]

def skirt(T,p,y):
    leg=sstep(1.03,.70,y)*.92; T=T*(1-leg)[:,None]; R_=sstep(-.13,.13,p[:,0]); T[:,IX['thigh_l']]+=leg*R_; T[:,IX['thigh_r']]+=leg*(1-R_); return T

def _sub(g,p,part,m): return weights(g,p[m],part[m])
