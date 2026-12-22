"""Bake the film-quality soldier down to a game model: one group per run.  game.py <group> <size>"""
from armor2 import *
import time
G=dict(head=('',['head'],16000),helm=('coif,helm',['leaf','band','bead','brow','finial','nasal','lining','rv_h','rv_brow','rv_nas'],9000),
 coif=('coif',['coif','cap','face_edge'],7000), coat=('cuirass,belt,cowl',['coat','bind','hoop','side','should','belt','buckle','bar','prong','loop','rv_coat','rv_hp','rv_belt','stitch'],22000),
 arms=('spaulders,bracers,gloves',['cop','lame','lrim','spst','brac','bre','spl','brs','buckle','bar','prong','loop','glove','rv_','stitch'],26000), mail=('gambeson,hauberk',['hauberk','sleeve','gamb','cuff','stitch'],16000),
 legs=('legs,boots',['hose','greave','grim','gst','knee','krim','boot','sole','bst','buckle','bar','prong','loop','stitch'],16000), cloth=('cuirass,cowl,cloak',['cowl','cloak','badge','lan'],14000), arm2=('sword,shield',['blade','guard','grip','pommel','ferr','grbar','board','rim','boss','rv_boss','stitch'],9000))
def baked(g,size):
    parts,pre,tris=G[g]; sc=reset(); pose(); from head import FACE; k=Full(FACE); [getattr(k,p)() for p in parts.split(',') if p]; k.flush(); __import__('head').build(3,.02,collar=1.50) if g=='head' else 0; C=bpy.context; dg=C.evaluated_depsgraph_get(); hi=[o for o in list(sc.collection.objects) if o.type=='MESH' and any(o.name.startswith(p) for p in pre) and not o.hide_render and not o.name.startswith('collider')]; t=time.time()
    # realise the copies so the bake can see rings, rivets and stitches
    H=[]; low=[]
    for o in hi:
        inst=[m for m in o.modifiers if m.type=='NODES']
        if inst:
            ng=inst[0].node_group; out=[n for n in ng.nodes if n.type=='GROUP_OUTPUT'][0]; src=out.inputs[0].links[0].from_socket; r=ng.nodes.new('GeometryNodeRealizeInstances'); ng.links.new(src,r.inputs[0]); ng.links.new(r.outputs[0],out.inputs[0])
    C.view_layer.update(); dg=C.evaluated_depsgraph_get()
    for o in hi:
        me=bpy.data.meshes.new_from_object(o.evaluated_get(dg)); h=bpy.data.objects.new('H_'+o.name,me); sc.collection.objects.link(h); H.append(h); inst=any(m.type=='NODES' for m in o.modifiers)
        if not inst and not o.name.startswith(('stitch','bead','loop','bar','prong')): low.append((o,h,len(me.polygons)))
        o.hide_render=True
    sheets=[]
    if g in('mail','coif'):
        U,V=np.meshgrid(np.linspace(0,1,120,endpoint=False),np.linspace(0,1,50)); 
        for nm,(fn,rows) in k.sheets.items():
            if (nm=='coif')!=(g=='coif'): continue
            P=fn(U,V*rows); l=gridmesh('L_'+nm,P,None,wrap=True); n=sheet_n(P,True); sheets.append(l)
    print('realised',len(H),round(time.time()-t,1),flush=True); tot=sum(n for *_,n in low); L=list(sheets); area_=lambda m:sum(p.area for p in m.polygons)
    A_=[max(area_(h.data),1e-5) for _,h,_ in low]; bud=np.array(A_)**.6; bud=bud/bud.sum()*(tris-sum(len(s.data.polygons)*2 for s in sheets)*0.6)
    for (o,h,n),b in zip(low,bud):
        me=h.data.copy(); l=bpy.data.objects.new('L_'+o.name,me); sc.collection.objects.link(l); tn=sum(len(p.vertices)-2 for p in me.polygons); m=l.modifiers.new('d','DECIMATE'); m.ratio=min(1,max(b,24)/tn); C.view_layer.update(); me2=bpy.data.meshes.new_from_object(l.evaluated_get(C.evaluated_depsgraph_get())); l.modifiers.clear(); l.data=me2; L.append(l)
    print('decimated',round(time.time()-t,1),flush=True)
    for l in L: [m for m in [l.data.materials.clear()]]; [l.data.uv_layers.remove(u) for u in list(l.data.uv_layers)]
    bpy.ops.object.select_all(action='DESELECT'); [l.select_set(True) for l in L]; C.view_layer.objects.active=L[0]; bpy.ops.object.join() if len(L)>1 else 0; lo=C.view_layer.objects.active; lo.name=lo.data.name='SK_'+g; lo.data.polygons.foreach_set('use_smooth',np.ones(len(lo.data.polygons),bool))
    print('joined',len(lo.data.polygons),round(time.time()-t,1),flush=True)
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(angle_limit=math.radians(60),island_margin=.002,area_weight=.6); bpy.ops.uv.pack_islands(margin=.0025); bpy.ops.object.mode_set(mode='OBJECT'); print(g,'low tris',sum(len(p.vertices)-2 for p in lo.data.polygons),'prep',round(time.time()-t,1),flush=True)
    mt=NT('bake'); im=mt.n('TexImage'); mt.put(mt.out.inputs[0],mt.n('BsdfPrincipled')); lo.data.materials.append(mt.m); mt.t.nodes.active=im; sc.cycles.use_denoising=False
    bpy.ops.object.select_all(action='DESELECT'); [h.select_set(True) for h in H]; lo.select_set(True); C.view_layer.objects.active=lo; ex=.006 if g in('mail','coif') else .004
    mats=[m for m in bpy.data.materials if m.use_nodes and m.name!='bake']
    def pas(name,kind,sp,cs):
        sz=size if name in('N','BC') else size//2; i=bpy.data.images.new(name,sz,sz,alpha=False); i.colorspace_settings.name=cs; im.image=i; sc.cycles.samples=sp; bpy.ops.object.bake(type=kind,use_selected_to_active=True,cage_extrusion=ex,max_ray_distance=ex*3,margin=16); i.filepath_raw=f'/tmp/w/at/game/T_{g}_{name}.png'; i.file_format='PNG'; i.save(); print(name,round(time.time()-t,1),flush=True)
    os.makedirs('/tmp/w/at/game',exist_ok=True); pas('N','NORMAL',4,'Non-Color'); pas('AO','AO',14,'Non-Color')
    for inp,nm,cs in(('Base Color','BC','sRGB'),('Roughness','R','Non-Color'),('Metallic','M','Non-Color')):
        un=[]
        for m in mats:
            nt=m.node_tree; ps=[n for n in nt.nodes if n.type=='BSDF_PRINCIPLED']; o=[n for n in nt.nodes if n.type=='OUTPUT_MATERIAL']
            if not ps or not o: continue
            s_=ps[0].inputs[inp]; e=nt.nodes.new('ShaderNodeEmission')
            if s_.is_linked: nt.links.new(s_.links[0].from_socket,e.inputs[0])
            else: v=s_.default_value; e.inputs[0].default_value=tuple(v) if hasattr(v,'__len__') else (v,v,v,1)
            nt.links.new(e.outputs[0],o[0].inputs[0]); un.append((nt,ps[0],o[0],e))
        pas(nm,'EMIT',4,cs)
        for nt,p,o,e in un: nt.links.new(p.outputs[0],o.inputs[0]); nt.nodes.remove(e)
    me=lo.data; np.savez_compressed(f'/tmp/w/at/game/{g}.npz',v=np.array([v.co[:] for v in me.vertices]),f=np.array([l.vertex_index for l in me.loops]),n=np.array([p.loop_total for p in me.polygons]),uv=np.array([u.uv[:] for u in me.uv_layers[0].data]))
if __name__=='__main__': baked(sys.argv[1],int(sys.argv[2]))
