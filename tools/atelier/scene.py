from base import *
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True); s=bpy.context.scene; s.render.engine='CYCLES'; c=s.cycles
    c.samples=64; c.use_denoising=True; c.denoiser='OPENIMAGEDENOISE'; c.use_adaptive_sampling=True; c.adaptive_threshold=.02; c.max_bounces=8; c.transparent_max_bounces=24; c.sample_clamp_indirect=6
    s.view_settings.view_transform='AgX'; s.view_settings.look='AgX - Medium High Contrast'; s.render.use_persistent_data=True; s.render.threads_mode='AUTO'; return s
def mesh(name,v,f,uv=None,mat=None,smooth=True):
    """v in blender space; uv per corner"""
    me=bpy.data.meshes.new(name); f=[list(map(int,q)) for q in f] if not isinstance(f,np.ndarray) else f.tolist(); me.from_pydata(np.asarray(v).tolist(),[],f); me.update()
    if uv is not None: me.uv_layers.new(name='UVMap').data.foreach_set('uv',np.asarray(uv,np.float32).ravel())
    if smooth: me.polygons.foreach_set('use_smooth',np.ones(len(me.polygons),bool))
    o=bpy.data.objects.new(name,me); bpy.context.scene.collection.objects.link(o)
    if mat: me.materials.append(mat)
    return o
def attr(o,name,a):
    a=np.asarray(a,np.float32); k='FLOAT' if a.ndim==1 else 'FLOAT_COLOR'; x=o.data.attributes.new(name,k,'POINT')
    if a.ndim==1: x.data.foreach_set('value',a)
    else: x.data.foreach_set('color',np.c_[a,np.ones(len(a))].astype(np.float32).ravel() if a.shape[1]==3 else a.ravel())
def world(hdr='sunset.exr',strength=1.,rot=0.):
    s=bpy.context.scene; w=bpy.data.worlds.new('w'); s.world=w; w.use_nodes=True; n=w.node_tree.nodes; l=w.node_tree.links; e=n.new('ShaderNodeTexEnvironment'); e.image=bpy.data.images.load('/tmp/w/at/'+hdr); mp=n.new('ShaderNodeMapping'); tc=n.new('ShaderNodeTexCoord'); mp.inputs['Rotation'].default_value[2]=rot
    bg=n.get('Background') or n.new('ShaderNodeBackground'); l.new(tc.outputs['Generated'],mp.inputs[0]); l.new(mp.outputs[0],e.inputs[0]); l.new(e.outputs[0],bg.inputs[0]); bg.inputs[1].default_value=strength
def area(loc,at,size,power,col=(1,1,1)):
    from mathutils import Vector
    d=bpy.data.lights.new('a','AREA'); d.size=size; d.energy=power; d.color=col; o=bpy.data.objects.new('a',d); o.location=loc; o.rotation_euler=(Vector(at)-Vector(loc)).to_track_quat('-Z','Y').to_euler(); bpy.context.scene.collection.objects.link(o); return o
def camera(loc,at,lens=85,fstop=None,roll=0):
    from mathutils import Vector
    s=bpy.context.scene; d=bpy.data.cameras.new('c'); d.lens=lens; d.clip_start=.01; o=bpy.data.objects.new('c',d); o.location=loc; o.rotation_euler=(Vector(at)-Vector(loc)).to_track_quat('-Z','Y').to_euler(); s.collection.objects.link(o); s.camera=o
    if fstop: d.dof.use_dof=True; d.dof.focus_distance=(Vector(at)-Vector(loc)).length; d.dof.aperture_fstop=fstop
    return o
def shoot(path,w=900,h=1100,samples=48):
    import time; t=time.time(); s=bpy.context.scene; s.render.resolution_x=w; s.render.resolution_y=h; s.cycles.samples=samples; s.render.image_settings.file_format='JPEG'; s.render.image_settings.quality=93; s.render.filepath=path; bpy.ops.render.render(write_still=True); print('shot',path,round(time.time()-t,1))
class NT:
    """tiny node graph helper"""
    def __init__(s,name):
        s.m=bpy.data.materials.new(name); s.m.use_nodes=True; s.t=s.m.node_tree; s.t.nodes.clear(); s.out=s.t.nodes.new('ShaderNodeOutputMaterial')
    def n(s,ty,*a,**k):
        x=s.t.nodes.new('ShaderNode'+ty); inp=k.pop('i',{})
        for q,v in k.items(): setattr(x,q,v)
        for i,v in enumerate(a): s.put(x.inputs[i],v)
        for q,v in inp.items(): s.put(x.inputs[q],v)
        return x
    def put(s,sock,v):
        if v is None: return
        if hasattr(v,'outputs'): v=v.outputs[0]
        if hasattr(v,'is_output'): s.t.links.new(v,sock)
        else:
            if isinstance(v,(tuple,list)) and len(v)==3 and sock.type=='RGBA': v=(*v,1)
            sock.default_value=v
    def math(s,op,a,b=None,c=None,clamp=False): return s.n('Math',a,b,c,operation=op,use_clamp=clamp).outputs[0]
    def mix(s,f,a,b,mode='MIX'):
        x=s.t.nodes.new('ShaderNodeMix'); x.data_type='RGBA'; x.blend_type=mode; s.put(x.inputs[0],f); s.put(x.inputs[6],a); s.put(x.inputs[7],b); return x.outputs[2]
    def ramp(s,f,stops,interp='LINEAR'):
        x=s.t.nodes.new('ShaderNodeValToRGB'); s.put(x.inputs[0],f); e=x.color_ramp.elements; x.color_ramp.interpolation=interp
        while len(e)<len(stops): e.new(.5)
        for q,(p,c) in zip(e,stops): q.position=p; q.color=(*c,1) if isinstance(c,(tuple,list)) else (c,c,c,1)
        return x.outputs[0]
    def noise(s,scale,detail=5,rough=.55,vec=None,dist=0): return s.n('TexNoise',i={'Vector':vec,'Scale':scale,'Detail':detail,'Roughness':rough,'Distortion':dist}).outputs[0]
    def step(s,a,b,x): return s.n('MapRange',i={'Value':x,'From Min':a,'From Max':b},interpolation_type='SMOOTHSTEP').outputs[0]
    def attr(s,n): x=s.n('Attribute',attribute_name=n); return x
    def bump(s,h,dist,strength=1,normal=None): return s.n('Bump',i={'Height':h,'Distance':dist,'Strength':strength,'Normal':normal}).outputs[0]
