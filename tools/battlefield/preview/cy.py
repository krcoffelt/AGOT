import bpy, numpy as np, struct, zlib, sys
S='/home/user/work/s/'; PD='/home/user/work/p/'
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
def img(n,cs): i=bpy.data.images.load(S+n,check_existing=True); i.colorspace_settings.name=cs; return i
def mat(name,tex=None,rough=None,metal=0,bump=1.0,trans=0):
    m=bpy.data.materials.new(name); m.use_nodes=True; nt=m.node_tree; N=nt.nodes; L=nt.links; b=N['Principled BSDF'] if 'Principled BSDF' in N else [x for x in N if x.type=='BSDF_PRINCIPLED'][0]
    vc=N.new('ShaderNodeVertexColor'); vc.layer_name='Col'; mx=N.new('ShaderNodeVectorMath'); mx.operation='MULTIPLY'; L.new(vc.outputs[0],mx.inputs[0])
    if tex:
        t=N.new('ShaderNodeTexImage'); t.image=img(f'T_Ground_{tex}_BaseColor.jpg','sRGB'); uvn=N.new('ShaderNodeUVMap'); vs=N.new('ShaderNodeVectorMath'); vs.operation='SCALE'; vs.inputs['Scale'].default_value=2 if tex=='Stone' else 1; L.new(uvn.outputs[0],vs.inputs[0]); L.new(vs.outputs[0],t.inputs[0]); L.new(t.outputs[0],mx.inputs[1])
        o=N.new('ShaderNodeTexImage'); o.image=img(f'T_Ground_{tex}_ORH.jpg','Non-Color'); L.new(vs.outputs[0],o.inputs[0]); sp=N.new('ShaderNodeSeparateColor'); L.new(o.outputs[0],sp.inputs[0]); L.new(sp.outputs[1],b.inputs['Roughness'])
        bp=N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value=bump; bp.inputs['Distance'].default_value=.03; L.new(sp.outputs[2],bp.inputs['Height']); L.new(bp.outputs[0],b.inputs['Normal'])
    else: mx.inputs[1].default_value=(.5,.5,.5) if metal else (1,1,1); b.inputs['Roughness'].default_value=rough
    b.inputs['Metallic'].default_value=metal; L.new(mx.outputs[0],b.inputs['Base Color'])
    if trans: b.inputs['Transmission Weight'].default_value=0; b.inputs['Subsurface Weight'].default_value=.0
    return m
MATS=[mat('Stone','Stone'),mat('Wood','Wood'),mat('Iron',rough=.58,metal=.85),mat('Cloth',rough=.9),mat('Grass',rough=.6)]
def mesh(name,P,N,U,C,F,Sl,mats):
    P=np.stack([P[:,0],-P[:,2],P[:,1]],1); N=np.stack([N[:,0],-N[:,2],N[:,1]],1); me=bpy.data.meshes.new(name); me.vertices.add(len(P)); me.vertices.foreach_set('co',P.astype('f4').ravel()); me.loops.add(len(F)*3); me.loops.foreach_set('vertex_index',F.astype('i4').ravel()); me.polygons.add(len(F)); me.polygons.foreach_set('loop_start',np.arange(0,len(F)*3,3,dtype='i4')); 
    for m in mats: me.materials.append(m)
    me.polygons.foreach_set('material_index',np.asarray(Sl,dtype='i4')); me.polygons.foreach_set('use_smooth',np.ones(len(F),bool)); uv=me.uv_layers.new(name='UV'); u=U[F.ravel()].copy(); uv.uv.foreach_set('vector',u.astype('f4').ravel()); c=me.color_attributes.new('Col','FLOAT_COLOR','POINT'); c.data.foreach_set('color',np.c_[C,np.ones(len(C))].astype('f4').ravel()); me.update(); me.normals_split_custom_set_from_vertices(N.astype('f4')); return me
def load(n):
    b=open(PD+n+'.sprop','rb').read(); nv,nf,ns,lb,lz=struct.unpack('<5I',b[4:24]); lo=np.array(struct.unpack('<3f',b[24:36])); hi=np.array(struct.unpack('<3f',b[36:48])); z=zlib.decompress(b[48:]); o=0
    q=np.frombuffer(z,'<u2',nv*3,o).reshape(3,nv); o+=nv*6; q=np.cumsum(q,1,dtype='u2').T; P=lo+q/65535*(hi-lo); N=np.frombuffer(z,'i1',nv*3,o).reshape(3,nv).T/127; o+=nv*3; U=np.cumsum(np.frombuffer(z,'<i4',nv*2,o).reshape(2,nv),1).T/2048; o+=nv*8; C=np.frombuffer(z,'u1',nv*3,o).reshape(3,nv).T/255*2; o+=nv*3; F=np.cumsum(np.frombuffer(z,'<i4',nf*3,o).reshape(3,nf),1).T; o+=nf*12; S=np.concatenate([np.full(c,k) for k,c in (struct.unpack('<2I',z[o+i*8:o+i*8+8]) for i in range(ns))]); return mesh(n,P,N,U,C,F,S,MATS)
def put(me,x,y,z,yaw=0,s=1,tilt=(0,0)):
    o=bpy.data.objects.new(me.name,me); o.location=(x,-z,y); o.rotation_euler=(tilt[0],tilt[1],yaw); o.scale=(s,)*3 if np.ndim(s)==0 else s; sc.collection.objects.link(o); return o
def cam(eye,look,fov=55):
    import mathutils; c=bpy.data.cameras.new('c'); c.angle=np.radians(fov); o=bpy.data.objects.new('c',c); e=mathutils.Vector((eye[0],-eye[2],eye[1])); l=mathutils.Vector((look[0],-look[2],look[1])); o.location=e; o.rotation_euler=(l-e).to_track_quat('-Z','Y').to_euler(); sc.collection.objects.link(o); sc.camera=o; c.clip_end=9000; return o
def sky(elev=12,rot=0,strength=.25,sun=True):
    w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; nt=w.node_tree; bg=[n for n in nt.nodes if n.type=='BACKGROUND'][0]; t=nt.nodes.new('ShaderNodeTexSky'); t.sun_elevation=np.radians(elev); t.sun_rotation=np.radians(rot); t.sun_disc=sun; nt.links.new(t.outputs[0],bg.inputs[0]); bg.inputs[1].default_value=strength
def render(f,w,h,spp=32,exp=0):
    sc.render.engine='CYCLES'; sc.cycles.device='CPU'; sc.cycles.samples=spp; sc.cycles.use_denoising=True; sc.render.resolution_x=w; sc.render.resolution_y=h; sc.render.filepath=f; sc.render.image_settings.file_format='JPEG'; sc.view_settings.view_transform='AgX'; sc.view_settings.exposure=exp; sc.cycles.max_bounces=5; bpy.ops.render.render(write_still=True)
