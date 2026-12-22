"""Skinned meshes for Unreal: mesh_out.py <outdir> <low|game>"""
from export import *
SMALL=('buckle','bar','prong','loop','rv_','hoop','side','lrim','krim','grim','spst','brs','gst','bst','face_edge','nasal_rim','browb','lan','badge','stitch','grbar','ferr','gamb_hem','cuff','breL','breR','coprim','lining','should')
from who import *
def objs(sc,ao,src,tris,merge=None,drop=(),who='WardenSword',hair=False):
    O=[]; T={}; D={}
    for g in PEOPLE[who].groups:
        if hair or not g.endswith('hair'): D[g]=dict(np.load(f'/tmp/w/at/{src}/{source(g)}.npz'))
    drop=tuple(drop)+PEOPLE[who].drop
    tot={g:int((d['n']-2).sum()) for g,d in D.items()}; HR=[g for g in D if g.endswith('hair')]; tris-=sum(tot[g] for g in HR); w={g:tot[g]*dict(eyes=3,head=1.35,helm=1.1,mail=1.,coif=.7).get((g[2:] if g[1]=='_' else g),1.) for g in D if g not in HR}; k=tris/sum(w.values()); w.update({g:1e9 for g in HR})
    for g,d in D.items():
        v=G(d['v']); pt=d['names'][d['part']]; W=weights(source(g),v,pt); st=np.r_[0,np.cumsum(d['n'])]; keepf=np.ones(len(d['n']),bool)
        if drop: bad=np.array([str(x).startswith(drop) for x in pt]); keepf=~bad[d['f'][st[:-1]]]
        F=[d['f'][st[i]:st[i+1]].tolist() for i in np.where(keepf)[0]]; L=np.concatenate([np.arange(st[i],st[i+1]) for i in np.where(keepf)[0]]) if keepf.any() else []
        if not F: continue
        mt=bpy.data.materials.get('MI_'+g) or bpy.data.materials.new('MI_'+g); o=mesh(g,d['v']*100,F,d['uv'][L],mt); me=o.data
        js=np.where(W.any(0))[0]; [o.vertex_groups.new(name=NAME[j]) for j in js]
        ft=int((d['n'][keepf]-2).sum()); r=min(1,k*w[g]/ft)
        import bmesh; bm=bmesh.new(); bm.from_mesh(me); dl=bm.verts.layers.deform.verify()
        for x,row in zip(bm.verts,W[:,js].tolist()):
            q=x[dl]
            for z,a in enumerate(row):
                if a>0: q[z]=a
        bmesh.ops.delete(bm,geom=[x for x in bm.verts if not x.link_faces],context='VERTS'); bm.to_mesh(me); bm.free()
        if r<.98: bpy.context.view_layer.objects.active=o; m=o.modifiers.new('d','DECIMATE'); m.ratio=r; m.use_collapse_triangulate=True; bpy.ops.object.modifier_apply(modifier='d')
        if g in HR: o.data.normals_split_custom_set_from_vertices(G(d['hn'])@M3G.T if 0 else d['hn'].tolist())
        else: o.data.set_sharp_from_angle(angle=math.radians(180 if (g[2:] if g[1]=='_' else g) in('head','eyes','coif') else 50))
        O.append(o)
    return O
def finish(sc,ao,O,name,path):
    bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in O]; bpy.context.view_layer.objects.active=O[0]; bpy.ops.object.join() if len(O)>1 else 0; o=O[0]; o.name=o.data.name=name
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.quads_convert_to_tris(); bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.vertex_group_limit_total(group_select_mode='ALL',limit=4); bpy.ops.object.vertex_group_normalize_all(group_select_mode='ALL',lock_active=False)
    o.parent=ao; m=o.modifiers.new('Armature','ARMATURE'); m.object=ao; n=len(o.data.polygons); print(name,'tris',n,'verts',len(o.data.vertices),'mats',len(o.data.materials),flush=True); fbx(path,{'ARMATURE','MESH'},False); return n
if __name__=='__main__':
    out,src,who=sys.argv[1:4]; os.makedirs(out,exist_ok=True); R={}
    only=int(sys.argv[4]) if len(sys.argv)>4 else None
    for i,(t,dr) in enumerate(((60000,()),(20000,('bar','prong','loop','lining')),(6000,SMALL))):
        if only not in(None,i): continue
        sc,ao=setup(); R[f'SK_{who}_LOD{i}']=finish(sc,ao,objs(sc,ao,src,t,drop=dr,who=who,hair=(i==0)),'SK_'+who,f'{out}/SK_{who}_LOD{i}.fbx')
    json.dump(R,open(f'{out}/meshes_{who}_{only}.json','w'),indent=1)
