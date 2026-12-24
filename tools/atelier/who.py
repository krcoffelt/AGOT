"""Who wears what at First Tumbleton. Every soldier is a set of baked parts, some left off, some dyed. New house: add a dye, or bake the surcoat with another emblem."""
SWORD=('blade','guard','grip','pommel','ferr'); SHIELD=('board','rim','boss','rv_boss','grbar'); BADGE=('lan','badge')
class W:
    def __init__(s,groups,drop=(),moves='sword'): s.groups=groups.split() if isinstance(groups,str) else groups; s.drop=tuple(drop); s.moves=moves
RIV='head eyes hair r_helm coif r_coat r_arms mail gamb r_legs r_cloth '; TOW='head eyes hair t_helm coif t_coat arms mail gamb legs t_cloth '
PEOPLE=dict(RiverSword=W(RIV+'l_shield arm2',SHIELD+BADGE),RiverSpear=W(RIV+'l_shield a_spear',BADGE,moves='spear'),RiverBow=W('l_head l_eyes l_hair l_cap rb_hood rb_coat rb_tab l_limbs a_bow a_quiver',('furrow','purse'),moves='bow'),
 TowerSword=W(TOW+'t_shield arm2',SHIELD+BADGE+('cowl',)),TowerSpear=W(TOW+'t_shield a_spear1',BADGE+('cowl',),moves='spear'),TowerBow=W('l_head l_eyes l_hair l_hat tb_hood tb_coat tb_tab l_limbs a_bow a_quiver',('furrow','purse'),moves='bow'),
 WolfAxe=W('n_head eyes n_hair n_helm coif n_mail n_gamb n_pelt n_furhair l_limbs l_shield a_axe',('patch',)),WolfBlade=W('n_head eyes n_hair coif n_mail n_gamb n_pelt n_furhair l_limbs l_shield a_blade'))
# dyed copies: source, then rules (part names, colour as seen, depth of the old light and dark kept, only this hue or None)
TEAL=(.50,.12); RED=(.33,.050,.042); BLACK=(.105,.095,.095); GREY=(.40,.415,.43); GREEN=(.10,.24,.13)
DYED=dict(n_helm=('r_helm',[(('',),(.27,.235,.205),None,3.)]),n_mail=('mail',[(('',),(.36,.31,.265),None,3.)]),n_gamb=('gamb',[(('gamb','cuff'),(.28,.225,.17),None)]),
 r_coat=('coat',[(('',),BLACK,TEAL)]),r_cloth=('cloth',[(('cloak',),RED,None),(('cowl',),(.24,.05,.045),None)]),t_cloth=('cloth',[(('cloak',),GREEN,None)]),
 rb_hood=('l_hood',[(('hood','mantle'),(.30,.06,.05),None)]),rb_coat=('l_coat',[(('coat','gamb','cuff'),(.23,.19,.16),None)]),rb_tab=('l_tab',[(('tab','furrow'),RED,None,1.12)]),
 tb_hood=('l_hood',[(('hood','mantle'),(.13,.27,.16),None)]),tb_coat=('l_coat',[(('coat','gamb','cuff'),(.55,.53,.48),None)]),tb_tab=('l_tab',[(('tab','furrow'),GREY,None,1.12)]))
def source(g): return DYED[g][0] if g in DYED else g
def dye(g):
    import numpy as np,shutil; from PIL import Image,ImageDraw
    src,rules=DYED[g]; p='/tmp/w/at/game/T_%s_%s.png'; rgb=np.asarray(Image.open(p%(src,'BC')).convert('RGB'),np.float32)/255; hs=np.asarray(Image.open(p%(src,'BC')).convert('HSV'),np.float32)/255; N=rgb.shape[0]; d=dict(np.load(f'/tmp/w/at/game/{src}.npz')); nm=d['names'][d['part']]; st=np.r_[0,np.cumsum(d['n'])]; out=rgb.copy()
    from scipy.ndimage import distance_transform_edt as edt
    im=Image.new('I',(N,N)); dr=ImageDraw.Draw(im); uv=d['uv']*[N,-N]+[0,N]; pid=d['part'][d['f'][st[:-1]]]+1
    for i in range(len(pid)): dr.polygon([tuple(x) for x in uv[st[i]:st[i+1]]],fill=int(pid[i]))
    lab=np.asarray(im); lab=lab[tuple(edt(lab==0,return_distances=False,return_indices=True))]          # the bleed round each island belongs to it
    lum=rgb@np.array([.30,.59,.11],np.float32)
    for parts,col,hue,*top in rules:
        ok=np.r_[False,[str(x).startswith(parts) for x in d['names']]]; m=ok[lab].astype(np.float32)
        if hue: h=np.abs((hs[...,0]-hue[0]+.5)%1-.5); m=m*np.clip((hue[1]-h)/(hue[1]*.35),0,1)*np.clip((hs[...,1]-.30)/.12,0,1)
        mid=np.median(lum[m>.9]); rel=np.clip(lum/mid,.25,top[0] if top else 2.2)[...,None]; new=np.clip(np.array(col,np.float32)*rel**.85,0,1); new=new*.93+lum[...,None]*.07; out=out*(1-m[...,None])+new*m[...,None]
    Image.fromarray((out*255).astype(np.uint8)).save(p%(g,'BC')); [shutil.copy(p%(src,k),p%(g,k)) for k in('N','AO','R','M')]
if __name__=='__main__':
    import sys; [dye(g) for g in (sys.argv[1:] or DYED)]
