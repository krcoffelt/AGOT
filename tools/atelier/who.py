"""Who wears what. Every soldier is a set of baked parts, some left off, some dyed for the other army."""
WARD='head eyes hair helm coif coat arms mail legs cloth arm2'.split(); LEVY='l_head l_eyes l_hair l_hat l_hood l_coat l_tab l_limbs l_shield'.split()
SWORD=('blade','guard','grip','pommel','ferr'); SHIELD=('board','rim','boss','rv_boss','grbar')
class W:
    def __init__(s,groups,drop=(),dye=None,moves='sword'): s.groups=groups; s.drop=tuple(drop); s.dye=dye or {}; s.moves=moves
PEOPLE=dict(WardenSword=W(WARD),WardenSpear=W(WARD,SWORD,moves='spear'),
 WardenBow=W(['head','eyes','hair','helm','coif','w_coat','w_tab','l_limbs'],('furrow','purse'),moves='bow'),
 LevySword=W(LEVY+['arm2'],SHIELD),LevySpear=W(LEVY,moves='spear'),LevyBow=W(['l_head','l_eyes','l_hair','l_hood','l_coat','l_tab','l_limbs'],moves='bow'))
# dyed copies: source part, then (from hue centre, width, to hue, saturation x, value x) applied to the base colour only
DYED=dict(w_coat=('l_coat',[(.10,.09,.105,.45,1.25)]),w_tab=('l_tab',[(.02,.055,.50,.85,.80)]))
def source(g): return DYED[g][0] if g in DYED else g
def dye(g):
    import numpy as np; from PIL import Image
    src,rules=DYED[g]; p='/tmp/w/at/game/T_%s_%s.png'; im=np.asarray(Image.open(p%(src,'BC')).convert('HSV'),float)/255; h,s,v=im[...,0],im[...,1],im[...,2]; H,S_,V=h.copy(),s.copy(),v.copy()
    for c,w,t,a,b in rules:
        d=np.abs((h-c+.5)%1-.5); m=np.clip((w-d)/(w*.35),0,1)*np.clip((s-.42)/.12,0,1)        # leather and dirt are duller, and keep their colour
        H=np.where(m>.05,(t+(h-c+.5)%1-.5)%1,H); S_=S_*(1-m)+np.clip(s*a,0,1)*m; V=V*(1-m)+np.clip(v*b,0,1)*m
    Image.fromarray((np.stack([H,S_,V],-1)*255).astype(np.uint8),'HSV').convert('RGB').save(p%(g,'BC'))
    import shutil; [shutil.copy(p%(src,k),p%(g,k)) for k in('N','AO','R','M')]
