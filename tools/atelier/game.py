"""Bake the film-quality soldier down to a game model: one group per run.  game.py <group> <size>"""
from armor2 import *
GS=G
import time
G=dict(head=('',['head'],16000),helm=('coif,helm',['leaf','band','bead','brow','finial','nasal','lining','rv_h','rv_brow','rv_nas'],9000),
 coif=('coif',['coif','cap','face_edge'],7000), eyes=('',['eye_in'],900), coat=('cuirass,belt,cowl',['coat','bind','hoop','side','should','belt','buckle','bar','prong','loop','rv_coat','rv_hp','rv_belt','stitch'],22000),
 arms=('spaulders,bracers,gloves',['cop','lame','lrim','spst','brac','bre','spl','brs','buckle','bar','prong','loop','glove','rv_','stitch'],26000), mail=('gambeson,hauberk',['hauberk','sleeve','gamb'],10000), gamb=('gambeson',['gamb','cuff','stitch'],10000),
 legs=('legs,boots',['hose','greave','grim','gst','knee','krim','boot','sole','bst','buckle','bar','prong','loop','stitch'],16000), cloth=('cuirass,cowl,cloak',['cowl','cloak','badge','lan'],14000), arm2=('sword,shield',['blade','guard','grip','pommel','ferr','grbar','board','rim','boss','rv_boss','stitch'],9000))
# the Harrow Levy: same names with an l_ in front
G.update(l_eyes=('',['eye_in'],900),l_head=('',['head'],16000),l_hat=('hood,hat',['hat','rv_','chin'],6500),l_hood=('hood,mantle',['hood','mantle','stitch'],9000),l_coat=('coat',['coat','gamb_sl','cuff','stitch'],19000),l_tab=('tabard,girdle',['tab','furrow','belt','buckle','bar','prong','loop','purse','knife','stitch'],14000),l_limbs=('gloves,wraps,boots',['glove','hose','band','garter','boot','sole','bst','buckle','bar','prong','loop','stitch'],18000))
G.update(l_cap=('cap',['lcap','stitch'],2600),t_helm=('coif,tallhelm',['tallhelm','hrim','hband','hflame','rv_'],8000),t_coat=('surcoat,sbelt',['surcoat','sbind','belt','buckle','bar','prong','loop','rv_belt','stitch'],15000),t_arms=G['arms'],t_legs=G['legs'],
 r_helm=(G['helm'][0],G['helm'][1]+['patch'],9500),r_arms=G['arms'],r_legs=G['legs'],n_head=('',['head'],16000),n_pelt=('pelt,ragbelt',['pelt','knot','pile','belt','buckle','bar','prong','loop','purse','rv_belt','stitch'],9000))
def kit(g):
    from head import FACE
    if g.startswith('l_'): import levy; return levy.Levy(levy.FARMER)
    if g.startswith('t_'): from hightower import Tower; return Tower(FACE)
    if g.startswith('n_'): from wolf import Wolf,OLD; k=Wolf(OLD); k.ribbons=True; return k
    if g.startswith('r_'): from riverman import River; return River(FACE)
    return Full(FACE)
def keep(lo,g,names,d):
    me=lo.data; pt=np.empty(len(me.vertices),np.int32); me.attributes['part'].data.foreach_get('value',pt)
    np.savez_compressed(f'/tmp/w/at/{d}/{g}.npz',v=np.array([v.co[:] for v in me.vertices]),f=np.array([l.vertex_index for l in me.loops]),n=np.array([p.loop_total for p in me.polygons]),uv=np.array([u.uv[:] for u in me.uv_layers[0].data]),part=pt,names=np.array(names))
def turn(me,go=True):
    """the detailed piece must face outward as well: a ray that meets its back bakes black"""
    if not go or not len(me.polygons): return
    n=len(me.polygons); c=np.empty(n*3,np.float32); me.polygons.foreach_get('center',c); c=c.reshape(-1,3); m=np.empty(n*3,np.float32); me.polygons.foreach_get('normal',m); a=np.empty(n,np.float32); me.polygons.foreach_get('area',a)
    if (a*((c-c.mean(0))*m.reshape(-1,3)).sum(1)).sum()<0: me.flip_normals()
def baked(g,size):
    parts,pre,tris=G[g]; sc=reset(); pose(); from head import FACE; LV=g.startswith('l_'); g0=g; k=kit(g); g=g[2:] if g in('l_eyes','l_head','n_head') else g; [getattr(k,p)() for p in parts.split(',') if p]; k.flush(); __import__('head').build(3 if g=='head' else 2,.02,recipe=__import__('levy').FARMER if LV else __import__('wolf').OLD if g0.startswith('n_') else FACE,collar=1.50) if g in('head','eyes') else 0; C=bpy.context; dg=C.evaluated_depsgraph_get(); hi=[o for o in list(sc.collection.objects) if o.type=='MESH' and any(o.name.startswith(p) for p in pre) and not o.hide_render and not o.name.startswith('collider')]; t=time.time()
    # realise the copies so the bake can see rings, rivets and stitches
    H=[]; low=[]
    for o in hi:
        inst=[m for m in o.modifiers if m.type=='NODES']
        if inst:
            ng=inst[0].node_group; out=[n for n in ng.nodes if n.type=='GROUP_OUTPUT'][0]; src=out.inputs[0].links[0].from_socket; r=ng.nodes.new('GeometryNodeRealizeInstances'); ng.links.new(src,r.inputs[0]); ng.links.new(r.outputs[0],out.inputs[0])
    C.view_layer.update(); dg=C.evaluated_depsgraph_get()
    for o in hi:
        me=bpy.data.meshes.new_from_object(o.evaluated_get(dg)); h=bpy.data.objects.new('H_'+o.name,me); sc.collection.objects.link(h); H.append(h); inst=any(m.type=='NODES' for m in o.modifiers); turn(me,not inst and not o.name.startswith('pile'))
        if not inst and g!='mail' and not o.name.startswith(('pile','stitch','bead','loop','bar','prong')): low.append((o,h,len(me.polygons)))
        o.hide_render=True
    if hasattr(k,'dent'): k.dent(g[2:],H)
    sheets=[]
    if g in('mail','coif'):
        U,V=np.meshgrid(np.linspace(0,1,120 if g=='coif' else 60,endpoint=False),np.linspace(0,1,50 if g=='coif' else 28)); 
        for nm,(fn,rows) in k.sheets.items():
            if (nm=='coif')!=(g=='coif'): continue
            P=fn(U,V*rows); l=gridmesh('L_'+nm,P,None,wrap=True); n=sheet_n(P,True); sheets.append(l)
            if g=='coif':                                                                    # open at the face, the cut tucked under the leather edging
                import bmesh; bm=bmesh.new(); bm.from_mesh(l.data); q=[(f,GS(np.array([f.calc_center_median()[:]]))[0]) for f in bm.faces]; bmesh.ops.delete(bm,geom=[f for f,c in q if c[2]>0 and (c[0]/.0700)**2+((c[1]-1.640)/(.0955 if c[1]>1.64 else .1055))**2<1],context='FACES'); bm.to_mesh(l.data); bm.free()
    print('realised',len(H),round(time.time()-t,1),flush=True); tot=sum(n for *_,n in low); L=list(sheets); area_=lambda m:sum(p.area for p in m.polygons)
    A_=[max(area_(h.data),1e-5) for _,h,_ in low]; bud=np.array(A_)**.6; bud=bud/bud.sum()*(tris-sum(len(s.data.polygons)*2 for s in sheets)*0.6)
    for (o,h,n),b in zip(low,bud):
        me=h.data.copy(); l=bpy.data.objects.new('L_'+o.name,me); sc.collection.objects.link(l); tn=sum(len(p.vertices)-2 for p in me.polygons); m=l.modifiers.new('d','DECIMATE'); m.ratio=min(1,max(b,24)/tn); C.view_layer.update(); me2=bpy.data.meshes.new_from_object(l.evaluated_get(C.evaluated_depsgraph_get())); l.modifiers.clear(); l.data=me2; L.append(l)
    if g=='eyes':
        for l in L[:]:
            na,nt=90,96; ri=np.r_[0:46:6,48,54,62,72,89]; ti=np.arange(0,nt,5); v=np.array([x.co[:] for x in next(h for o,h,n in low if 'L_'+o.name==l.name).data.vertices]).reshape(na,nt,3)          # eyeball low: cornea bulge from the outer shell
            out=[x for x in sc.collection.objects if x.name.startswith('eye_out') and np.linalg.norm(np.array(x.data.vertices[0].co)-v[0,0])<.01][0]; w=np.array([x.co[:] for x in out.data.vertices]).reshape(na,nt,3)[ri][:,ti]; m=len(ti); f=[[i*m+j,(i+1)*m+j,(i+1)*m+(j+1)%m,i*m+(j+1)%m] for i in range(len(ri)-1) for j in range(m)]
            a=np.r_[np.linspace(0,.55,46),np.linspace(.56,np.pi*.75,na-46)][ri]; rr=.235*(a/a[-1])**.62; cx=.25 if v[0,0,0]>0 else .75; th=ti/nt*2*np.pi; UV=np.stack([cx+rr[:,None]*np.cos(th),.5+rr[:,None]*np.sin(th)],-1).reshape(-1,2); me=bpy.data.meshes.new(l.name); me.from_pydata(w.reshape(-1,3).tolist(),[],f); me.uv_layers.new(name='UVMap').data.foreach_set('uv',UV[np.array(f).ravel()].astype(np.float32).ravel()); l.data=me
    print('decimated',round(time.time()-t,1),flush=True)
    for l in L: [m for m in [l.data.materials.clear()]]; [l.data.uv_layers.remove(u) for u in list(l.data.uv_layers) if g not in('head','eyes','mail')]; [l.data.attributes.remove(l.data.attributes[a]) for a in('sharp_edge','sharp_face','custom_normal') if a in l.data.attributes]
    names=[l.name[2:] for l in L]
    for i,l in enumerate(L): l.data.attributes.new('part','INT','POINT').data.foreach_set('value',np.full(len(l.data.vertices),i,np.int32))
    bpy.ops.object.select_all(action='DESELECT'); [l.select_set(True) for l in L]; C.view_layer.objects.active=L[0]; bpy.ops.object.join() if len(L)>1 else 0; lo=C.view_layer.objects.active; lo.name=lo.data.name='SK_'+g; lo.data.polygons.foreach_set('use_smooth',np.ones(len(lo.data.polygons),bool))
    import bmesh; bm=bmesh.new(); bm.from_mesh(lo.data); pl_=bm.verts.layers.int['part']; by={}          # swept pieces come inside out: turn them, or rays miss and Unreal culls them
    for f in bm.faces: by.setdefault(f.verts[0][pl_],[]).append(f)
    nf=0
    for q,fs in by.items():
        c=np.mean([f.calc_center_median()[:] for f in fs],0); vol=sum(f.calc_area()*float((np.array(f.calc_center_median())-c)@np.array(f.normal)) for f in fs)
        if vol<0: bmesh.ops.reverse_faces(bm,faces=fs); nf+=1
    bm.to_mesh(lo.data); bm.free(); print('turned',nf,'of',len(by),flush=True)
    print('joined',len(lo.data.polygons),round(time.time()-t,1),flush=True)
    if g=='head':
        u=np.empty(len(lo.data.loops)*2,np.float32); D=lo.data.uv_layers[0].data; D.foreach_get('uv',u); u=u.reshape(-1,2); q=u.copy(); a=u[:,0]>.60; f=a&(u[:,1]>.145); m=a&~f; e=(u[:,0]<.2); t_=~a&~e
        q[f]=(u[f]-[.642,.147])*1.47+[.004,.006]; q[m]=(u[m]-[.757,.012])*1.6+[.56,.01]; q[e]=(u[e]-[.011,.549])*2.4+[.56,.26]; q[t_]=(u[t_]-[.273,.914])*1.6+[.56,.50]; D.foreach_set('uv',q.ravel())
    lo.data.set_sharp_from_angle(angle=math.radians(180 if g in('head','eyes','coif') else 50)); lo.visible_shadow=lo.visible_diffuse=lo.visible_glossy=lo.visible_transmission=False
    if g not in('head','eyes'): bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.select_all(action='SELECT') if g=='mail' else 0; bpy.ops.uv.average_islands_scale() if g=='mail' else bpy.ops.uv.smart_project(angle_limit=math.radians(60),island_margin=.002,area_weight=.6); bpy.ops.uv.pack_islands(margin=.0025); bpy.ops.object.mode_set(mode='OBJECT')
    print(g,'low tris',sum(len(p.vertices)-2 for p in lo.data.polygons),'prep',round(time.time()-t,1),flush=True)
    if os.environ.get('LOWONLY'): keep(lo,g0,names,'low'); return
    mt=NT('bake'); im=mt.n('TexImage'); mt.put(mt.out.inputs[0],mt.n('BsdfPrincipled')); lo.data.materials.append(mt.m); mt.t.nodes.active=im; sc.cycles.use_denoising=False
    bpy.ops.object.select_all(action='DESELECT'); [h.select_set(True) for h in H]; lo.select_set(True); C.view_layer.objects.active=lo; ex=.006 if g in('mail','coif') else .022 if g=='n_pelt' else .004
    if g=='eyes': size=512
    mats=[m for m in bpy.data.materials if m.use_nodes and m.name!='bake']
    for m in mats:                                                                           # four texture samples each already average these
        for n in m.node_tree.nodes:
            if n.type in('AMBIENT_OCCLUSION','BEVEL'): n.samples=4
    def pas(name,kind,sp,cs):
        if name in os.environ.get('SKIP','').split(','): return
        sz=size if name in('N','BC') else size//2; i=bpy.data.images.new(name,sz,sz,alpha=False); i.colorspace_settings.name=cs; im.image=i; sc.cycles.samples=sp; bpy.ops.object.bake(type=kind,use_selected_to_active=True,cage_extrusion=ex,max_ray_distance=ex*3,margin=16); i.filepath_raw=f'/tmp/w/at/game/T_{g0}_{name}.png'; i.file_format='PNG'; i.save(); print(name,round(time.time()-t,1),flush=True)
    os.makedirs('/tmp/w/at/game',exist_ok=True); pas('N','NORMAL',6 if g=='mail' else 2,'Non-Color'); pas('AO','AO',8,'Non-Color')
    for inp,nm,cs in(('Base Color','BC','sRGB'),('Roughness','RM','Non-Color')):
        un=[]
        for m in mats:
            nt=m.node_tree; ps=[n for n in nt.nodes if n.type=='BSDF_PRINCIPLED']; o=[n for n in nt.nodes if n.type=='OUTPUT_MATERIAL']
            if not ps or not o: continue
            s_=ps[0].inputs[inp]; e=nt.nodes.new('ShaderNodeEmission'); cc=None
            if nm=='RM':                                                                     # roughness and metal in one pass
                cc=nt.nodes.new('ShaderNodeCombineColor')
                for q,z in enumerate(('Roughness','Metallic')):
                    y=ps[0].inputs[z]
                    if y.is_linked: nt.links.new(y.links[0].from_socket,cc.inputs[q])
                    else: cc.inputs[q].default_value=y.default_value
            if cc: nt.links.new(cc.outputs[0],e.inputs[0])
            elif s_.is_linked: nt.links.new(s_.links[0].from_socket,e.inputs[0])
            else: v=s_.default_value; e.inputs[0].default_value=tuple(v) if hasattr(v,'__len__') else (v,v,v,1)
            nt.links.new(e.outputs[0],o[0].inputs[0]); un.append((nt,ps[0],o[0],e)+((cc,) if cc else ()))
        pas(nm,'EMIT',2 if nm=='BC' else 3,cs)
        for nt,p,o,*e in un: nt.links.new(p.outputs[0],o.inputs[0]); [nt.nodes.remove(z) for z in e]
        if nm=='RM':
            from PIL import Image
            q=f'/tmp/w/at/game/T_{g0}_'; r,m_,_=Image.open(q+'RM.png').convert('RGB').split(); r.save(q+'R.png'); m_.save(q+'M.png'); os.remove(q+'RM.png')
    keep(lo,g0,names,'game')
if __name__=='__main__': baked(sys.argv[1],int(sys.argv[2]))
