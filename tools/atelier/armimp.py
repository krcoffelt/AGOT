"""bring pieces from the weapons thread onto the skeleton as an ordinary part: armimp.py <group> <R|L>:<fbx> ... <texture prefix per piece>"""
from armor2 import *; from rig import *
from PIL import Image
AR='/tmp/w/at/armoury/unreal/Strand/Art/Arms/'
N_=nrm(A(.80,.02,.60)); U_=nrm(A(0,1.,0)-N_*N_[1])
def frame(hand):
    if hand=='L': Y,Z,c=U_,N_,POS[IX['shield_l']]
    elif hand=='Q': Y=nrm(A(.10,.92,-.38)); Z=nrm(A(-1.,0,-.35)); Z=nrm(Z-Y*(Z@Y)); c=A(-.215,.93,-.075)
    else: Y=nrm(AXR*[-1,1,1]); h=nrm((sol.HA-sol.WR)*[-1,1,1]); Z=nrm(h-Y*(h@Y)); c=POS[IX['weapon_r']]             # the edge leads, away from the wrist
    return np.stack([np.cross(Y,Z),Y,Z],1),c
def piece(fbx,tex,hand,size):
    q=set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=AR+fbx); o=[x for x in bpy.data.objects if x not in q and x.type=='MESH'][0]; me=o.data; M=np.array(o.matrix_world); v=np.array([x.co[:] for x in me.vertices])@M[:3,:3].T+M[:3,3]; v=G(v); R,c=frame(hand); print(fbx,'bounds',v.min(0).round(3),v.max(0).round(3)); v=v@R.T+c
    f=np.array([l.vertex_index for l in me.loops]); n=np.array([p.loop_total for p in me.polygons]); uv=np.array([u.uv[:] for u in me.uv_layers[0].data]); lo,hi=uv.min(0)-.002,uv.max(0)+.002; ims={}
    for k in('BaseColor','Normal','ORM'): im=Image.open(f'{AR}Textures/{tex}_{k}.jpg').convert('RGB'); w,h=im.size; ims[k]=im.crop((int(lo[0]*w),int((1-hi[1])*h),int(hi[0]*w),int((1-lo[1])*h))).resize((size,size),Image.LANCZOS)
    return v,f,n,(uv-lo)/(hi-lo),ims
def group(g,items,S=2048):
    """two pieces share one square: left half weapon, right half shield"""
    reset(); V,F,N,U,PT=[],[],[],[],[]; k=0; sheet={q:Image.new('RGB',(S,S)) for q in('BaseColor','Normal','ORM')}; m=len(items)
    for i,(nm,fbx,tex,hand) in enumerate(items):
        v,f,n,uv,ims=piece(fbx,tex,hand,S); x0,w=(0,1.) if m==1 else ((.25,.75) if hand=='L' else (0,.25)); V.append(v); F.append(f+k); N.append(n); U.append(np.stack([x0+uv[:,0]*w,uv[:,1]],1)); PT+=[i]*len(v); k+=len(v)
        for q in ims: sheet[q].paste(ims[q].resize((int(S*w),S),Image.LANCZOS),(int(x0*S),0))
    for L in(2,3):                                                                           # the weapons' own far levels, for the crowd
        o_=[]; reset()
        for i,(nm,fbx,tex,hand) in enumerate(items): v,f,n,_,_=piece(fbx.replace('_lod0',f'_lod{L}'),tex,hand,8); o_.append((v,f,n))
        assert len(o_)==1; v,f,n=o_[0]; np.savez_compressed(f'/tmp/w/at/low/{g}_L{L}.npz',v=B(v),f=f,n=n)
    for d in('low','game'): np.savez_compressed(f'/tmp/w/at/{d}/{g}.npz',v=B(np.concatenate(V)),f=np.concatenate(F),n=np.concatenate(N),uv=np.concatenate(U),part=np.array(PT),names=np.array([i[0] for i in items]))
    p=f'/tmp/w/at/game/T_{g}_'; sheet['BaseColor'].save(p+'BC.png'); nn=np.array(sheet['Normal']); nn[...,1]=255-nn[...,1]; Image.fromarray(nn).save(p+'N.png'); a,r,mm=sheet['ORM'].split(); a.save(p+'AO.png'); r.save(p+'R.png'); mm.save(p+'M.png'); print(g,'tris',int((np.concatenate(N)-2).sum()))
if __name__=='__main__': 
    T='T_LevyArms'; J=dict(l_shield=('lshield','levy_round_0','T_LevyShields','L',2048),a_spear=('spear','levy_spear_0',T,'R',1024),a_spear1=('spear','levy_spear_1',T,'R',1024),a_blade=('ablade','levy_blade_0',T,'R',1024),a_axe=('axe','levy_axe_0',T,'R',1024),a_bow=('bow','levy_bow_0',T,'L',1024),a_quiver=('quiver','levy_quiver_0',T,'Q',1024))
    for g in sys.argv[1:] or J: n,f,t,h,S=J[g]; group(g,[(n,f+'_lod0.fbx',t,h)],S)
