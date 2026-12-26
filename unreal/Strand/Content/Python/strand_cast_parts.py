"""Import the exported hero surfaces with the game's existing combat skinning."""
import os
import unreal

def wardrobe(m,tex,smooth,extra,mount):
    node,custom,out,P=game.node,game.custom,game.out,game.P
    S=unreal.MaterialSamplerType
    m.set_editor_property('two_sided',True)
    m.set_editor_property('blend_mode',unreal.BlendMode.BLEND_MASKED)
    base=game.texture(m,'BaseColor',tex['T_Wardens_BaseColor'],S.SAMPLERTYPE_COLOR,0)
    dye=node(m,unreal.MaterialExpressionVertexColor,-800,-210)
    # Vertex colours on the exported garments are linear multipliers.
    fabric=m.get_name()=='M_CastFabric'
    tint='Dye' if fabric else 'Dye*.64'
    out(node(m,unreal.MaterialExpressionConstant,-400,720,r=.23 if fabric else .33),P.MP_SPECULAR)
    out(custom(m,'return Albedo * '+tint+' * lerp(float3(1,1,1),float3(1.42,.59,.45),saturate(Hit.z));',
               {'Albedo':(base,'RGB'),'Dye':dye,'Hit':extra}),P.MP_BASE_COLOR)
    out(base,P.MP_OPACITY_MASK,'A')
    # Several mirrored sections and the inner turn of the coat share
    # two-sided geometry. Orient the world normal before adding fine relief.
    sight=node(m,unreal.MaterialExpressionCameraVectorWS,-1100,390)
    smooth=custom(m,'return normalize(SurfaceN) * (dot(SurfaceN,ToEye)<0 ? -1.0 : 1.0);',
                  {'SurfaceN':smooth,'ToEye':sight},y=400)
    if m.get_name()=='M_CastFabric':
        bump=game.texture(m,'Normal',tex['T_Wardens_Normal'],S.SAMPLERTYPE_NORMAL,300)
        pack=game.texture(m,'ORM',tex['T_Wardens_ORM'],S.SAMPLERTYPE_MASKS,900)
        where=node(m,unreal.MaterialExpressionWorldPosition,-900,520)
        out(custom(m,game.BUMP,{'Smooth':smooth,'WorldPos':where,'UV':game.uv(m,0,620),'Map':(bump,'RGB')},y=300),P.MP_NORMAL)
        out(pack,P.MP_AMBIENT_OCCLUSION,'R')
        out(pack,P.MP_ROUGHNESS,'G')
        out(custom(m,'return Packed.b * .93;',{'Packed':(pack,'RGB')},game.FLOAT1,y=870),P.MP_METALLIC)
    else:
        out(smooth,P.MP_NORMAL)
        out(node(m,unreal.MaterialExpressionScalarParameter,-700,850,parameter_name='Rough',default_value=.65),P.MP_ROUGHNESS)

def build(refresh=False):
    global game
    import init_unreal as game
    root=unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
    jobs=[]
    path=os.path.join(root,'Art','Cast')
    for f in sorted(os.listdir(path)):
        if not f.startswith('T_Cast') or not f.lower().endswith(('.jpg','.png','.jpeg')): continue
        dest=os.path.join(root,'Content','Strand','Textures',os.path.splitext(f)[0]+'.uasset')
        if os.path.isfile(dest) and os.path.getmtime(dest)>os.path.getmtime(os.path.join(path,f)): continue
        t=unreal.AssetImportTask()
        t.filename=os.path.join(path,f)
        t.destination_path=game.ROOT+'/Textures'
        t.automated=True
        t.replace_existing=True
        t.save=False
        jobs.append(t)
    if jobs: unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(jobs)
    for job in jobs:
        name=os.path.splitext(os.path.basename(job.filename))[0]
        t=unreal.load_asset(game.ROOT+'/Textures/'+name)
        if t is None: raise RuntimeError(name)
        if name.endswith('_Normal'):
            t.set_editor_property('srgb',False)
            t.set_editor_property('compression_settings',unreal.TextureCompressionSettings.TC_NORMALMAP)
            t.set_editor_property('flip_green_channel',True)
        elif name.endswith('_ORM'):
            t.set_editor_property('srgb',False)
            t.set_editor_property('compression_settings',unreal.TextureCompressionSettings.TC_MASKS)
        game.ASSETS.save_loaded_asset(t)
    tex={'T_Wardens_'+suffix:unreal.load_asset(game.ROOT+'/Textures/T_Wardens_'+suffix) for suffix in ['BaseColor','Normal','ORM']}
    old=game.close_surface
    create=game.material
    def reuse(name,**props):
        if not game.ASSETS.does_asset_exist(game.ROOT+'/'+name):
            return create(name,**props)
        m=unreal.load_asset(game.ROOT+'/'+name)
        game.LIB.delete_all_material_expressions(m)
        for k,v in props.items(): m.set_editor_property(k,v)
        return m
    try:
        game.close_surface=wardrobe
        game.material=reuse
        for name in ['M_CastFabric','M_CastPortrait']:
            if refresh or not game.ASSETS.does_asset_exist(game.ROOT+'/'+name):
                game.skinned(name,tex,False,close=True)
    finally:
        game.close_surface=old
        game.material=create
    unreal.log('CAST IMPORT COMPLETE %d textures'%len(jobs))
