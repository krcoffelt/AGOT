"""Far-away soldiers, one material: crowd.py <who> <outdir>   levels 6000, 2000, 600, 150 sharing one 2K atlas"""
from mesh_out import *
from scipy.spatial import cKDTree
from PIL import Image
def plan(who):
    """big cloth gets big tiles; one 512 tile each for the rest"""
    p=PEOPLE[who]; c={}; ones=[(i,2) for i in range(4)]+[(i,3) for i in range(4)]
    for g in p.groups:
        if g.endswith(('eyes','hair')): continue
        c[g]=(0,0,2,2) if g.endswith('coat') else (2,0,1,1) if g=='mail' else (3,0,1,1) if g=='gamb' else (2,0,2,1) if g.endswith('_tab') else (*ones.pop(0),1,1)
    return dict(cells=c,flap=('cloth','cloak') if 'cloth' in c else None,arms=[g for g in c if g=='arm2' or g in ARMG],drop=p.drop)
CELL={6000:(0,1,3,3),2000:(3,3,1,1),600:(3,2.5,.5,.5),150:(3.5,2.5,.5,.5)}; SZ=1024; AT=4096; FN=2048           # tiles are a working atlas; the finished sheet is baked from it
def tile(uv,c): m=.004; return np.stack([(c[0]+m+uv[:,0]*(c[2]-2*m))/4,(c[1]+m+uv[:,1]*(c[3]-2*m))/4],1)
def atlas(w):
    """every part's maps on one working sheet, gaps between islands filled so that nothing black bleeds in"""
    from scipy.ndimage import distance_transform_edt as edt
    A_={k:Image.new(m,(AT,AT),(128,128,255) if k=='N' else 0) for k,m in(('BC','RGB'),('N','RGB'),('AO','L'),('R','L'),('M','L'))}
    for g,c in w['cells'].items():
        p=lambda k:f'/tmp/w/at/game/T_{g}_{k}.png'; sz=(int(c[2]*SZ),int(c[3]*SZ)); full=np.asarray(Image.open(p('N')).convert('RGB')); n=min(1024,full.shape[0]); hole=np.asarray(Image.open(p('N')).convert('RGB').resize((n,n),Image.NEAREST)).max(-1)<8; ix=edt(hole,return_distances=False,return_indices=True) if hole.any() else None
        for k in A_:
            t=np.asarray(Image.open(p(k)).convert(A_[k].mode).resize((n,n),Image.NEAREST if n==full.shape[0] else Image.BOX)); t=t[tuple(np.asarray(Image.open(p(k)).size)*0+0)] if 0 else t
            A_[k].paste(Image.fromarray(t[tuple(ix)] if ix is not None else t).resize(sz,Image.LANCZOS),(int(c[0]*SZ),int(AT-(c[1]+c[3])*SZ)))
    return A_
def raw(w,keep=None,drop=(),only=None):
    """groups merged as plain arrays: verts, faces, uv in the atlas, weights"""
    V,F,U,W=[],[],[],[]; k=0
    for g in w['cells']:
        if only and g not in only: continue
        d=dict(np.load(f'/tmp/w/at/low/{source(g)}.npz')); drop=tuple(drop)+w['drop']; v=G(d['v']); pt=d['names'][d['part']]; wt=weights(source(g),v,pt); st=np.r_[0,np.cumsum(d['n'])]; uv=tile(d['uv'],w['cells'][g])
        for i in range(len(d['n'])):
            f=d['f'][st[i]:st[i+1]]; nm=str(pt[f[0]])
            if drop and nm.startswith(drop) or keep and not nm.startswith(keep): continue
            F.append((f+k).tolist()); U.append(uv[st[i]:st[i+1]])
        V.append(d['v']); W.append(wt); k+=len(v)
    return np.concatenate(V),F,np.concatenate(U),np.concatenate(W)
def skinobj(name,V,F,U,W,mat,tris=None):
    import bmesh; o=mesh(name,V*100,F,U,mat); js=np.where(W.any(0))[0]; [o.vertex_groups.new(name=NAME[j]) for j in js]; bm=bmesh.new(); bm.from_mesh(o.data); dl=bm.verts.layers.deform.verify()
    for x,row in zip(bm.verts,W[:,js].tolist()):
        for z,a in enumerate(row):
            if a>0: x[dl][z]=a
    bmesh.ops.delete(bm,geom=[x for x in bm.verts if not x.link_faces],context='VERTS'); bm.to_mesh(o.data); bm.free()
    if tris: dec(o,tris)
    return o
def ntri(o): return sum(len(p.vertices)-2 for p in o.data.polygons)
def dec(o,t):
    bpy.context.view_layer.objects.active=o
    for _ in range(3):
        n=ntri(o)
        if n<=t: break
        m=o.modifiers.new('d','DECIMATE'); m.ratio=t/n; m.use_collapse_triangulate=True; bpy.ops.object.modifier_apply(modifier='d')
def bodyhull(w,tris,vox):
    """the whole figure melted into one skin, so no triangles are spent on hidden layers"""
    fl=w['flap']; gs=[g for g in w['cells'] if g not in w['arms']]; V,F,U,W=raw(w,only=gs,drop=(fl[1],)+SMALL if fl else SMALL); o=mesh('hull',V*100,F); n=smooth_normals(V,np.array([[f[0],f[i],f[i+1]] for f in F for i in range(1,len(f)-1)])); m=o.modifiers.new('s','SOLIDIFY'); m.thickness=vox*130; m.offset=-1; m.use_even_offset=False
    m=o.modifiers.new('r','REMESH'); m.mode='VOXEL'; m.voxel_size=vox*100; bpy.context.view_layer.objects.active=o; bpy.ops.object.modifier_apply(modifier='s'); bpy.ops.object.modifier_apply(modifier='r')
    import bmesh; bm=bmesh.new(); bm.from_mesh(o.data); seen=set(); isl=[]
    for v in bm.verts:                                                                       # drop sealed pockets
        if v in seen: continue
        q=[v]; seen.add(v); c=[]
        while q:
            x=q.pop(); c.append(x)
            for e in x.link_edges:
                y=e.other_vert(x)
                if y not in seen: seen.add(y); q.append(y)
        isl.append(c)
    big=max(isl,key=len); bmesh.ops.delete(bm,geom=[v for c in isl if c is not big for v in c],context='VERTS'); bm.to_mesh(o.data); bm.free(); dec(o,tris)
    p=np.array([v.co[:] for v in o.data.vertices])/100; f=[list(q.vertices) for q in o.data.polygons]; bpy.data.objects.remove(o); d,i=cKDTree(V).query(p,k=4); q=1/(d+.004); Wt=(W[i]*(q/q.sum(1)[:,None])[...,None]).sum(1); Wt=_c4(Wt); return p,f,Wt
def _c4(W): W=W.copy(); W[W<.03]=0; o=np.argsort(-W,1)[:,4:]; np.put_along_axis(W,o,0,1); return W/W.sum(1)[:,None]
def thin(w,t,vox,mt):
    """the melted body, plus cloak and weapons at their own far levels"""
    fl=w['flap']; want=[]
    for g in w['arms']:
        if g!='arm2': want.append((g,None,None)); continue
        if not 'blade' in w['drop']: want.append((g,('blade','guard','grip') if t>1000 else ('blade',),max(8,int(t*.03))))
        if not 'board' in w['drop']: want.append((g,('board','boss') if t>1000 else ('board',),max(10,int(t*.08))))
    A2=[]
    for g,kp,ta in want:
        if kp: V,F,U,Wa=raw(w,only=[g],keep=kp); A2.append(skinobj('a',V,F,None,Wa,mt,ta)); continue
        d=np.load(f'/tmp/w/at/low/{g}_L{2 if t>1000 else 3}.npz'); st=np.r_[0,np.cumsum(d['n'])]; F=[d['f'][st[i]:st[i+1]].tolist() for i in range(len(d['n']))]; A2.append(skinobj('a',d['v'],F,None,weights(g,G(d['v']),np.array([g]*len(d['v']))),mt,int(t*.14) if t<300 else None))
    c=int(t*.10) if fl else 0; p,f,W=bodyhull(w,t-sum(ntri(o) for o in A2)-c,vox); parts=[skinobj('b',p,f,None,W,mt)]+A2
    if fl: V,F,U,Wc=raw(w,only=[fl[0]],keep=(fl[1],)); parts.append(skinobj('c',V,F,None,Wc,mt,c))
    return parts
def main(who,out):
    w=plan(who); At=atlas(w); os.makedirs(out,exist_ok=True); res={}
    sc,ao=setup(); mt=bpy.data.materials.new('MI_Crowd_'+who); top=skinobj('c6000',*raw(w,drop=SMALL),mt,6000); FA={k:Image.new(v.mode,(FN,FN),(128,128,255) if k=='N' else 0) for k,v in At.items()}
    # source for baking: the 20,000 triangle figure wearing the atlas
    src=skinobj('src',*raw(w),None); k=NT('srcm'); im={}
    for n in('BC','R','M','AO','N'): At[n].save(f'/tmp/w/at/anim/_at_{n}.png'); im[n]=k.n('TexImage',image=bpy.data.images.load(f'/tmp/w/at/anim/_at_{n}.png')); im[n].image.colorspace_settings.name='sRGB' if n=='BC' else 'Non-Color'
    pb=k.n('BsdfPrincipled',i={'Normal':k.n('NormalMap',i={'Color':im['N'].outputs[0]})}); em=k.n('Emission'); k.put(k.out.inputs[0],em); src.data.materials.append(k.m)
    lows={}
    for t,vox in((6000,0),(2000,.018),(600,.026),(150,.026)):
        parts=[top] if t==6000 else thin(w,t,vox,mt)
        for q in parts: [q.data.uv_layers.remove(u) for u in list(q.data.uv_layers)]
        bpy.ops.object.select_all(action='DESELECT'); [q.select_set(True) for q in parts]; bpy.context.view_layer.objects.active=parts[0]; bpy.ops.object.join() if len(parts)>1 else 0; o=parts[0]; o.name=f'c{t}'
        bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(angle_limit=math.radians(66),island_margin=.01); bpy.ops.object.mode_set(mode='OBJECT'); lows[t]=o
        px=int(CELL[t][2]*FN/4); bm_=NT('bk'); ti=bm_.n('TexImage'); bm_.put(bm_.out.inputs[0],bm_.n('Emission')); bm_.t.nodes.active=ti; o.data.materials.clear(); o.data.materials.append(bm_.m); [setattr(x,'hide_render',x not in(o,src)) for x in sc.objects]; sc.cycles.samples=16; sc.cycles.use_denoising=False
        for n in('BC','R','M','AO','N'):
            if n=='N': [k.t.links.remove(l) for l in list(k.out.inputs[0].links)]; k.t.links.new(pb.outputs[0],k.out.inputs[0])
            [k.t.links.remove(l) for l in list(em.inputs[0].links)]; k.t.links.new(im[n].outputs[0],em.inputs[0]) if n!='N' else 0; I=bpy.data.images.new('b',px,px); I.colorspace_settings.name='sRGB' if n=='BC' else 'Non-Color'; ti.image=I; bpy.ops.object.select_all(action='DESELECT'); src.select_set(True); o.select_set(True); bpy.context.view_layer.objects.active=o
            ex=(1.2,3.) if t==6000 else (5.,14.); bpy.ops.object.bake(type='NORMAL' if n=='N' else 'EMIT',use_selected_to_active=True,cage_extrusion=ex[0],max_ray_distance=ex[1],margin=6); q='/tmp/w/at/anim/_b.png'; I.filepath_raw=q; I.file_format='PNG'; I.save(); c=CELL[t]; Z=FN//4; FA[n].paste(Image.open(q).convert(FA[n].mode),(int(c[0]*Z),int(FN-(c[1]+c[3])*Z)))
        k.t.links.new(em.outputs[0],k.out.inputs[0])
        uv=np.array([u.uv[:] for u in o.data.uv_layers[0].data]); c=CELL[t]; uv=np.stack([(c[0]+uv[:,0]*c[2])/4,(c[1]+uv[:,1]*c[3])/4],1); o.data.uv_layers[0].data.foreach_set('uv',uv.astype(np.float32).ravel()); o.data.uv_layers[0].name='UVMap'; o.data.materials.clear(); o.data.materials.append(mt); o.data.set_sharp_from_angle(angle=math.radians(180))
    At=FA; nm='T_Crowd_'+who; At['BC'].save(f'{out}/{nm}_BaseColor.png'); N=np.array(At['N']); N[...,1]=255-N[...,1]; Image.fromarray(N).save(f'{out}/{nm}_Normal.png'); Image.merge('RGB',[At[n] for n in('AO','R','M')]).save(f'{out}/{nm}_ORM.png')
    bpy.data.objects.remove(src); top.data.set_sharp_from_angle(angle=math.radians(60)); np.save(f'/tmp/w/at/anim/_ok.npy',np.zeros(1))
    for i,t in enumerate((6000,2000,600,150)):
        o=lows[t]; [sc.collection.objects.unlink(x) for x in lows.values() if x.name in sc.collection.objects]; sc.collection.objects.link(o); bpy.ops.object.select_all(action='DESELECT'); res[f'SK_Crowd_{who}_LOD{i}']=finish(sc,ao,[o],f'SK_Crowd_{who}',f'{out}/SK_Crowd_{who}_LOD{i}.fbx')
    return res
if __name__=='__main__': print(main(sys.argv[1],sys.argv[2]))
