"""Spear-and-shield and bow versions of the soldier's moves, on the same skeleton."""
from moves import *
import copy
def remap(lib,f):
    """rewrite every key of every keyed clip through f(name, i, full pose, changes) -> changes"""
    out={}
    for n,c in lib.items():
        c=dict(c); out[n]=c
        if not isinstance(c['keys'],list): continue
        K=[]; cur=dict(READY)
        for i,(t,base,ch) in enumerate(c['keys']): cur=dict(cur if base is None else base); cur.update(ch); K.append((t,dict(cur),f(n,i,cur)))
        c['keys']=K
    return out
unit=lambda v:tuple(nrm(np.array(v,float)))
# ------------------------------------------------------------------ spear, 2.2 to 2.5 m, one hand beside the shield
SR=dict(hr=(-.315,1.10,.06),sd=unit((.10,.13,.985)),el=(-.75,-.25,-.9))
def spear(n,i,p):
    y=p['pel'][1]; low=float(np.clip((-y-.35)/.35,0,1)); s=np.array(p['sd'],float); a=nrm(s*A(.45,.30,.45)+A(.06,.06,.80)); b=nrm(A(s[0]*.8,.03,max(s[2],.25))); d=nrm(a*(1-low)+b*low); h=np.array(p['hr'],float); base=np.array(READY['hr']); h=(np.array(SR['hr'])+(h-base)*.75)*(1-low)+(h+A(0,.02,0))*low
    return dict(sd=tuple(d),hr=tuple(h),el=SR['el'] if low<.5 else p['el'])
SPEAR=remap(LIB,spear); R2={**READY,**SR}
def put(lib,name,sec,keys,**k): lib[name]=dict(sec=sec,keys=keys,loop=k.pop('loop',False),**k)
STAND={**REST,**O(hr=(-.37,1.00,.16),sd=unit((.0,1.,.03)),el=(-.9,-.3,-.6))}
put(SPEAR,'Idle',3.2,[(0,STAND,{}),(.28,None,O(pel=(.032,-.018,.004),sp=(6,3,4),look=(.9,1.5,3),sd=unit((.02,1.,.05)))),(.55,None,O(pel=(.012,-.012,.0),hip=(-4,1,-1),sp=(-2,2,1),look=(-.7,1.55,3.))),(.8,None,O(pel=(.028,-.016,0),sp=(1,3,3),look=(-.2,1.5,3.))),(1,STAND,{})],loop=True)
put(SPEAR,'Ready',2.0,[(0,R2,{}),(.27,None,O(pel=(.012,-.105,.015),hip=(-19,7,1),hr=(-.305,1.09,.10),hl=(.165,1.20,.42))),(.55,None,O(pel=(-.022,-.080,-.035),hip=(-24,5,-1),hr=(-.325,1.12,.03),sd=unit((.12,.16,.98)),hl=(.175,1.235,.39),yr=(-48,18))),(.8,None,O(pel=(-.012,-.098,-.005),hr=(-.312,1.095,.075))),(1,R2,{})],loop=True)
def thrust(back,hit,drop,lunge,pitch):
    """draw back behind the shield, drive from the rear foot, snap home"""
    b,bd=back; h,hd=hit
    return [(0,R2,{}),(.17,None,O(pel=(-.03,-.11,-.08),hip=(-36,4,-2),sp=(-12,4,-3),hr=tuple(np.array(b)+A(0,0,.05)),sd=unit(bd),hl=(.13,1.26,.43),yr=(-52,4))),(.32,None,O(pel=(-.03,-.125,-.11),hip=(-44,3,-2),sp=(-18,3,-4),hr=b,sd=unit(bd),hl=(.11,1.27,.44),fl=(.125,.06,.27),yl=(5,-14))),(.43,None,O(pel=(0,-.14-drop*.6,.08),hip=(-12,8+pitch*.5,2),sp=(-2,9+pitch*.5,1),hr=tuple(np.array(b)*.38+np.array(h)*.62),sd=unit(np.array(bd)*.3+np.array(hd)*.7),hl=(.22,1.20,.28),sn=(.5,.05,.85),fl=(.13,.03,.20+lunge*.8),yr=(-44,28))),(.50,None,O(pel=(.02,-.16-drop,.12+lunge*.35),hip=(12,12+pitch,3),sp=(14,12+pitch,3),hr=h,sd=unit(hd),hl=(.33,1.13,.12),sn=(.80,.05,.55),fl=(.135,0,.20+lunge),yl=(4,0),yr=(-38,42))),(.58,None,O(pel=(.02,-.165-drop,.125+lunge*.35),hr=tuple(np.array(h)-A(0,.008,.01)))),(.74,None,O(pel=(-.01,-.13-drop*.4,.06),hip=(-14,9,0),sp=(0,10,0),hr=(-.29,1.12,.24),sd=unit((.08,.12,.99)),hl=(.21,1.2,.33),sn=(.36,.06,.93),fl=(.13,.04,.20+lunge*.4),yl=(6,-6),yr=(-46,20))),(1,R2,{})]
put(SPEAR,'Attack1',.75,thrust(((-.36,1.12,-.22),(.10,.06,.99)),((-.06,1.28,.72),(.0,.05,1.)),.0,.20,0),contact=.5)
put(SPEAR,'Attack2',.75,thrust(((-.38,1.36,-.18),(.10,.10,.99)),((-.08,1.44,.66),(.0,.16,.98)),-.04,.10,-4),contact=.5)
put(SPEAR,'Attack3',.75,thrust(((-.36,1.00,-.24),(.10,.02,.99)),((-.06,.98,.76),(.0,-.16,.98)),.09,.34,6),contact=.5)
put(SPEAR,'Attack4',.75,[(0,R2,{}),(.17,None,O(pel=(0,-.05,-.02),hip=(-24,-2,0),sp=(-6,-4,0),hr=(-.34,1.50,.10),sd=unit((.05,-.25,.95)),look=(0,.3,1.2))),(.33,None,O(pel=(0,-.03,-.01),hip=(-26,-3,0),sp=(-10,-8,0),hr=(-.32,1.66,.08),sd=unit((.06,-.50,.86)),hl=(.26,1.25,.30),sn=(.5,.1,.85))),(.50,None,O(pel=(0,-.20,.13),hip=(-2,20,0),sp=(6,26,0),hr=(-.10,1.22,.56),sd=unit((.03,-.72,.69)),fl=(.14,0,.34),yr=(-38,38),hl=(.36,1.06,.12),sn=(.8,.05,.5))),(.62,None,O(pel=(0,-.21,.13),hr=(-.10,1.19,.57))),(.82,None,O(pel=(0,-.13,.04),hip=(-14,10,0),sp=(3,13,0),hr=(-.28,1.16,.30),sd=unit((.08,-.05,.99)),hl=(.23,1.17,.31),sn=(.35,.06,.93))),(1,R2,O(look=(0,1.2,2.)))],contact=.5)
SM={**MARCH,**O(hr=(-.355,1.03,.18),sd=unit((-.02,.985,.16)),el=(-.9,-.4,-.5))}; SRUN={**RUN,**O(hr=(-.345,1.00,.06),sd=unit((.06,.22,.97)),el=(-.8,-.2,-.9))}; SG={**GUARD,**SR}
put(SPEAR,'Walk',1.,gait(1.,1.40,.60,0,.075,SM,.016),loop=True,vel=(0,0,1.2)); put(SPEAR,'Run',.7,gait(.7,2.6,.36,0,.16,SRUN,.034,True),loop=True,vel=(0,0,3.7)); put(SPEAR,'Back',.9,gait(.9,.95,.62,180,.07,SG,.012,width=.13),loop=True)
for n,d in(('StrafeL',90),('StrafeR',-90)): put(SPEAR,n,.9,gait(.9,.66,.60,d,.07,SG,.014,width=.20,stag=(.11,-.13)),loop=True)
# ------------------------------------------------------------------ bow in the left fist, arrow in the right
def aimed(hl,hr): return unit(np.array(hl)-np.array(hr))
_bl,_br=(.10,1.08,.40),(-.04,1.10,.21)
BR={**READY,**O(pel=(0,-.05,-.01),hip=(-46,3,0),sp=(-6,6,0),hl=_bl,sn=(-.38,-.22,.90),hr=_br,sd=aimed((.02,1.03,.42),_br),el=(-.95,-.45,-.2),ell=(.9,-.5,-.2),fl=(.10,0,.20),fr=(-.10,0,-.20),yl=(-28,0),yr=(-72,0),look=(0,1.5,5))}
def bow(n,i,p):
    y=p['pel'][1]; low=float(np.clip((-y-.30)/.35,0,1)); hl=np.array(p['hl'],float); hr=np.array(p['hr'],float); q=dict(hl=tuple((np.array(_bl)+(hl-np.array(READY['hl']))*.7)*(1-low)+(hl+A(0,.02,0))*low),hr=tuple((np.array(_br)+(hr-np.array(READY['hr']))*.7)*(1-low)+hr*low)); s=np.array(p['sn'],float); q['sn']=unit(nrm(np.array(BR['sn'])+(s-np.array(READY['sn']))*.5)*(1-low)+s*low); q['sd']=unit(nrm(np.array(BR['sd'])+(np.array(p['sd'])-np.array(READY['sd']))*.35)*(1-low)+np.array(p['sd'])*A(1,.2,1)*low)
    if y>-.12 and i==0: q.update({k:BR[k] for k in('pel','hip','sp','fl','fr','yl','yr','el','ell','look')})
    return q
BOW=remap({k:v for k,v in LIB.items() if not k.startswith(('Attack','Parry','Block'))},bow)
for n in BOW:                                                                # every clip that ends on his feet ends in the archer's stance
    K=BOW[n]['keys']
    if isinstance(K,list) and n not in('Idle','Ready') and not n.startswith(('Down','Death')): K[-1]=(1,dict(BR),{})
BI={**REST,**O(hl=(.40,.92,.12),sn=(.30,-.10,.95),hr=(-.40,.80,.10),sd=(.05,-.85,.5),ell=(.9,-.2,-.6))}
put(BOW,'Idle',3.2,[(0,BI,{}),(.3,None,O(pel=(.032,-.018,.004),sp=(6,3,4),look=(.9,1.5,3))),(.55,None,O(pel=(.012,-.012,.0),hip=(-4,1,-1),sp=(-2,2,1),look=(-.7,1.55,3.))),(.8,None,O(sp=(1,3,3),look=(-.2,1.5,3.))),(1,BI,{})],loop=True)
put(BOW,'Ready',2.4,[(0,BR,{}),(.3,None,O(pel=(.010,-.060,.005),sp=(-4,7,1),hl=(.105,1.07,.405))),(.6,None,O(pel=(-.012,-.048,-.02),sp=(-9,5,-1),hl=(.095,1.095,.39),hr=(-.045,1.115,.20))),(1,BR,{})],loop=True)
def shot(up):
    """raise, draw to the cheek, hold a breath, loose; then a new arrow from the hip"""
    c,s=math.cos(up*D2),math.sin(up*D2); C=A(-.02,1.50,-.02); al=lambda d,x=0.,y=0.:tuple(C+A(x,s*d+y,c*d)); dirv=unit((.0,s,c)); full=al(.64); nock=al(-.06,-.005); tw=O(hip=(-58,1,0),sp=(-14,-up*.75,-2),sn=dirv,sd=dirv,look=(0,1.5+5*s*.7,5.),el=(-1,.22+.004*up,-.07),ell=(.6,-.7,.35),fl=(.07,0,.24),fr=(-.09,0,-.24),yl=(-38,0),yr=(-82,0))
    return [(0,BR,{}),(.14,None,{**tw,**O(pel=(0,-.045,.01),hl=al(.56,.02,-.10),hr=al(.36,.01,-.10),sp=(-8,-up*.4,0),el=(-1,-.2,-.05))}),(.27,None,{**tw,**O(pel=(0,-.04,-.01),hl=al(.63),hr=al(.30))}),(.44,None,{**tw,**O(pel=(0,-.045,-.025),hl=full,hr=nock)}),(.595,None,{**tw,**O(pel=(0,-.045,-.028),hl=al(.645),hr=al(-.075,-.008))}),(.63,None,{**tw,**O(pel=(0,-.045,-.015),hl=al(.66,.015,-.015),hr=al(-.20,-.06,.0),sn=unit((.12,s-.10,c)))}),(.72,None,O(hr=(-.22,1.46,-.27),hl=(.05,1.40,.58),sn=unit((.05,s*.6-.1,c)))),(.82,None,O(pel=(0,-.055,-.01),hip=(-50,3,0),sp=(-12,8,3),hr=(-.33,1.02,-.06),sd=(.1,-.9,.35),hl=(.09,1.20,.46),el=(-.9,-.1,-.8),sn=(-.2,-.15,.96),look=(-.1,1.3,4.))),(.91,None,O(hr=(-.20,1.20,.12),sd=(.35,.25,.9),hl=(.10,1.12,.42),el=(-.95,-.4,-.3))),(1,BR,{})]
put(BOW,'Attack1',1.7,shot(4),contact=.6,lead=.5,life=.35); put(BOW,'Attack2',1.7,shot(34),contact=.6,lead=.5,life=.35)
BM={**MARCH,**O(hl=(.33,.98,.20),sn=(.05,-.20,.97),hr=(-.36,.94,.14),sd=(.1,.1,.99))}; BRN={**RUN,**O(hl=(.31,1.02,.22),sn=(.05,-.25,.96),hr=(-.36,1.02,.12),sd=(.1,.1,.99))}; BG={**BR,**O(pel=(0,-.08,0),yl=(-8,0),yr=(-46,0),hip=(-30,4,0))}
put(BOW,'Walk',1.,gait(1.,1.40,.60,0,.075,BM,.016),loop=True,vel=(0,0,1.2)); put(BOW,'Run',.7,gait(.7,2.6,.36,0,.16,BRN,.034,True),loop=True,vel=(0,0,3.7)); put(BOW,'Back',.9,gait(.9,.95,.62,180,.07,BG,.012,width=.13),loop=True)
for n,d in(('StrafeL',90),('StrafeR',-90)): put(BOW,n,.9,gait(.9,.66,.60,d,.07,BG,.014,width=.20,stag=(.11,-.13)),loop=True)
SETS=dict(sword=LIB,spear=SPEAR,bow=BOW)
def make2(lib,n):
    import moves; c=dict(lib[n]); moves.BOW_HAND=lib is BOW; moves.WEAPON=None if lib is BOW else (-.95,1.55) if lib is SPEAR else (0,.76)
    try: return clip(c.pop('keys'),c.pop('sec'),c.pop('loop'),**c)
    finally: moves.BOW_HAND=False; moves.WEAPON=(0,.76)
