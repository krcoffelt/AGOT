"""Imports the weapons, shields, bows and banners (Art/Arms) and makes their materials. Run by init_unreal.py.

Each item becomes one static mesh, /Game/Strand/Arms/SM_<item>_<version>, with four detail levels. Everything in a group shares one
material and one texture set. In Unreal an item's blade, shaft or top points along +Z and its edge or shield face along +Y, with the
origin where the hand closes. Items are made again by themselves whenever a file in Art/Arms changes. To force it, in the Python console:
    import strand_arms; strand_arms.build(force=True)
"""
import glob
import hashlib
import json
import os
import unreal

ROOT = '/Game/Strand/Arms'
LIB, ASSETS, P = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, unreal.MaterialProperty
FLOAT3, FLOAT1 = unreal.CustomMaterialOutputType.CMOT_FLOAT3, unreal.CustomMaterialOutputType.CMOT_FLOAT1
SCREEN = [1.0, 0.22, 0.07, 0.02]      # how much of the picture's height an item fills when each detail level takes over
# Wind. Hang 1 is a banner fixed along its top edge, 0 a flag fixed along its pole. Centimetres, across the cloth
WAVE = '''
float Free = Hang > 0.5 ? UV.y : UV.x, Along = Hang > 0.5 ? UV.x : UV.y, Phase = dot(Where.xy, float2(0.013, 0.017)), T = Time * Gust;
float W = sin(Free * 6.0 - T * 3.9 + Along * 1.3 + Phase) + 0.42 * sin(Free * 11.0 - T * 6.7 - Along * 2.1 + Phase * 1.7) + 0.18 * sin(Free * 23.0 - T * 11.0 + Along * 5.0);
float3 Out = normalize(Side + 1e-5); return Out * W * (Hang > 0.5 ? 7.0 : 11.0) * smoothstep(0.0, 0.9, Free) + float3(0, 0, 1) * 2.0 * sin(T * 2.3 + Phase) * Free * (1 - Hang);
'''


def folder(): return os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), 'Art', 'Arms')
def stamp():
    h = hashlib.md5(open(os.path.abspath(__file__), 'rb').read())
    for f in sorted(glob.glob(folder() + '/**/*.*', recursive=True)): h.update(f'{os.path.basename(f)} {os.path.getsize(f)}'.encode())
    return h.hexdigest()
def node(m, kind, x, y, **props):
    e = LIB.create_material_expression(m, kind, x, y)
    for k, v in props.items(): e.set_editor_property(k, v)
    return e
def out(e, prop, pin=''):
    if not LIB.connect_material_property(e, pin, prop): raise RuntimeError(f'could not connect {prop}')
def picture(m, name, texture, kind, y): return node(m, unreal.MaterialExpressionTextureSampleParameter2D, -700, y, parameter_name=name, texture=texture, sampler_type=kind)
def material(name, **props):
    if ASSETS.does_asset_exist(f'{ROOT}/{name}'): ASSETS.delete_asset(f'{ROOT}/{name}')
    m = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, ROOT, unreal.Material, unreal.MaterialFactoryNew())
    for k, v in props.items(): m.set_editor_property(k, v)
    return m
def finish(m):
    for u in (unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, unreal.MaterialUsage.MATUSAGE_SKELETAL_MESH): LIB.set_material_usage(m, u)
    LIB.recompile_material(m); ASSETS.save_loaded_asset(m)


def import_textures():
    files = sorted(glob.glob(folder() + '/Textures/*.*')); jobs = []; found = {}
    for f in files: t = unreal.AssetImportTask(); t.filename = f; t.destination_path = ROOT + '/Textures'; t.automated = True; t.replace_existing = True; t.save = False; jobs.append(t)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(jobs)
    for f in files:
        name = os.path.splitext(os.path.basename(f))[0]; t = unreal.load_asset(f'{ROOT}/Textures/{name}')
        if t is None: raise RuntimeError(f'{name} did not import')
        if name.endswith('_Normal'): t.set_editor_property('srgb', False); t.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_NORMALMAP)
        elif name.endswith('_ORM'): t.set_editor_property('srgb', False); t.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_MASKS)
        ASSETS.save_loaded_asset(t); found[name] = t
    return found
def import_mesh(name, count):
    """the first level as a mesh, then the lighter ones into it"""
    ui = unreal.FbxImportUI(); ui.import_mesh = True; ui.import_as_skeletal = False; ui.import_materials = False; ui.import_textures = False; ui.import_animations = False; ui.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    d = ui.static_mesh_import_data; d.set_editor_property('combine_meshes', True); d.set_editor_property('auto_generate_collision', False); d.set_editor_property('generate_lightmap_u_vs', False); d.set_editor_property('normal_import_method', unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
    t = unreal.AssetImportTask(); t.filename = f'{folder()}/{name}_lod0.fbx'; t.destination_path = ROOT; t.destination_name = 'SM_' + name; t.automated = True; t.replace_existing = True; t.save = False; t.options = ui
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t]); mesh = unreal.load_asset(f'{ROOT}/SM_{name}')
    if mesh is None: raise RuntimeError(f'{name} did not import')
    edit = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    for level in range(1, count):
        if edit.import_lod(mesh, level, f'{folder()}/{name}_lod{level}.fbx') < 0: raise RuntimeError(f'{name}: level {level} did not import')
    edit.set_lod_screen_sizes(mesh, SCREEN[:count]); return mesh


def build(force=False):
    if not os.path.isdir(folder()): return
    mark = stamp(); last = f'{ROOT}/M_Arms'
    if not force and ASSETS.does_asset_exist(last) and ASSETS.get_metadata_tag(unreal.load_asset(last), 'StrandArms') == mark: return
    unreal.log('Gullmarch Strand: importing the weapons, shields and banners.'); E, S = unreal, unreal.MaterialSamplerType; tex = import_textures(); groups = [json.load(open(f)) for f in sorted(glob.glob(folder() + '/*.json'))]
    first = next(g['group'] for g in groups if g['group'] != 'Banners')

    arms = material('M_Arms'); out(picture(arms, 'BaseColor', tex[f'T_{first}_BaseColor'], S.SAMPLERTYPE_COLOR, 0), P.MP_BASE_COLOR, 'RGB'); out(picture(arms, 'Normal', tex[f'T_{first}_Normal'], S.SAMPLERTYPE_NORMAL, 300), P.MP_NORMAL, 'RGB')
    pack = picture(arms, 'ORM', tex[f'T_{first}_ORM'], S.SAMPLERTYPE_MASKS, 600); [out(pack, p, c) for p, c in ((P.MP_AMBIENT_OCCLUSION, 'R'), (P.MP_ROUGHNESS, 'G'), (P.MP_METALLIC, 'B'))]; finish(arms)

    cloth = material('M_BannerCloth', two_sided=True, blend_mode=E.BlendMode.BLEND_MASKED, shading_model=E.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE); some = next(n for n in tex if n.endswith('_cloth_BaseColor')); base = picture(cloth, 'BaseColor', tex[some], S.SAMPLERTYPE_COLOR, 0); out(base, P.MP_BASE_COLOR, 'RGB'); out(base, P.MP_OPACITY_MASK, 'A')
    out(picture(cloth, 'Normal', tex[some.replace('BaseColor', 'Normal')], S.SAMPLERTYPE_NORMAL, 300), P.MP_NORMAL, 'RGB'); out(node(cloth, E.MaterialExpressionConstant, -300, 550, r=0.88), P.MP_ROUGHNESS); thin = node(cloth, E.MaterialExpressionMultiply, -300, 150, const_b=0.35); LIB.connect_material_expressions(base, 'RGB', thin, 'A'); out(thin, P.MP_SUBSURFACE_COLOR)
    axis = node(cloth, E.MaterialExpressionTransform, -700, 900, transform_source_type=E.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL, transform_type=E.MaterialVectorCoordTransform.TRANSFORM_WORLD); LIB.connect_material_expressions(node(cloth, E.MaterialExpressionConstant3Vector, -900, 900, constant=E.LinearColor(0, 1, 0, 0)), '', axis, '')
    feed = {'UV': node(cloth, E.MaterialExpressionTextureCoordinate, -900, 800), 'Time': node(cloth, E.MaterialExpressionTime, -900, 1000), 'Side': axis, 'Where': node(cloth, E.MaterialExpressionObjectPositionWS, -900, 1100), 'Hang': node(cloth, E.MaterialExpressionScalarParameter, -900, 1200, parameter_name='Hang', default_value=0.0), 'Gust': node(cloth, E.MaterialExpressionScalarParameter, -900, 1300, parameter_name='Gust', default_value=1.0)}; slots = []
    for n in feed: s = E.CustomInput(); s.set_editor_property('input_name', n); slots.append(s)
    wave = node(cloth, E.MaterialExpressionCustom, -300, 900, code=WAVE, output_type=FLOAT3, inputs=slots); [LIB.connect_material_expressions(e, '', wave, n) for n, e in feed.items()]; out(wave, P.MP_WORLD_POSITION_OFFSET); finish(cloth)

    def dress(name, parent, sheet, maps, hang=None):
        if ASSETS.does_asset_exist(f'{ROOT}/{name}'): ASSETS.delete_asset(f'{ROOT}/{name}')
        i = E.AssetToolsHelpers.get_asset_tools().create_asset(name, ROOT, E.MaterialInstanceConstant, E.MaterialInstanceConstantFactoryNew()); LIB.set_material_instance_parent(i, parent); [LIB.set_material_instance_texture_parameter_value(i, k, tex[f'T_{sheet}_{k}']) for k in maps]
        if hang is not None: LIB.set_material_instance_scalar_parameter_value(i, 'Hang', hang)
        LIB.update_material_instance(i); ASSETS.save_loaded_asset(i); return i
    made = 0
    for g in groups:
        shared = None if g['group'] == 'Banners' else dress('MI_' + g['group'], arms, g['group'], ('BaseColor', 'Normal', 'ORM'))
        for name, levels in g['items'].items():
            skin = shared or dress('MI_' + name, cloth, name, ('BaseColor', 'Normal'), 1.0 if name.startswith('warden') else 0.0); mesh = import_mesh(name, len(levels)); [mesh.set_material(k, skin) for k in range(len(mesh.get_editor_property('static_materials')))]; ASSETS.save_loaded_asset(mesh); made += 1
    ASSETS.set_metadata_tag(arms, 'StrandArms', mark); ASSETS.save_loaded_asset(arms); unreal.log(f'Gullmarch Strand: {made} arms ready.')
