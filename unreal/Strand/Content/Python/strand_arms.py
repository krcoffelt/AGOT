"""Imports the weapons, shields, bows and banners (Art/Arms) and makes their materials. Run by init_unreal.py.

Each item becomes one static mesh, /Game/Strand/Arms/SM_<item>_<version>, with four detail levels. Everything in a group shares one
material and one texture set. In Unreal an item's blade, shaft or top points along +Z and its edge or shield face along +Y, with the
origin where the hand closes.

Any shield can carry any house's arms and any banner any house's cloth. HOUSES gives the numbers. On an instanced shield mesh set custom
data 0 to a house's number and use MI_<Group>, which adds it to its own House (0). On a single mesh use MI_<Group>_<house>. Banners use
MI_Cloth_<house>: the greens' cloths hang from a yard (SM_warden_banner_*_cloth) and the blacks' fly from the pole (SM_levy_banner_*_cloth).

Bows also come as SK_<item>_<version>, with a morph target named Draw that bends the limbs and pulls the string.

Items are made again by themselves whenever a file in Art/Arms changes. To force it, in the Python console:
    import strand_arms; strand_arms.build(force=True)
"""
import glob
import hashlib
import json
import os
import unreal

ROOT = '/Game/Strand/Arms'
LIB, ASSETS, P = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, unreal.MaterialProperty
FLOAT3, FLOAT2 = unreal.CustomMaterialOutputType.CMOT_FLOAT3, unreal.CustomMaterialOutputType.CMOT_FLOAT2
SCREEN = [1.0, 0.22, 0.07, 0.02]      # how much of the picture's height an item fills when each detail level takes over
HOUSES = ['dustin', 'blackwood', 'footly', 'rhaenyra', 'river_red', 'river_black', 'river_halves', 'river_band', 'hightower', 'hightower_pale', 'roxton', 'peake', 'aegon', 'grey', 'white', 'green_band']      # as in tools/armoury/houses.py
SHIELDS = dict(warden_round=('hightower', 'hightower_pale', 'grey', 'green_band'), warden_kite=('hightower', 'hightower_pale', 'green_band', 'white'), dustin_shield=('dustin',), levy_round=('dustin', 'river_red', 'river_halves', 'river_black'), levy_board=('river_red', 'river_band', 'river_black', 'dustin'))
# Where a house's arms lie in T_HouseArms: 8 across, a round row above a tall row. The mesh's second UV runs 0 to 1 over a round shield's face and 1 to 2 over a tall one's
CELL = 'float H = floor(House + Man + 0.5), Tall = step(1.0, UV.x); return (float2(fmod(H, 8.0), floor(H / 8.0) * 2.0 + Tall) + float2(UV.x - Tall, UV.y)) / float2(8, 4);'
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
        elif name.endswith(('_ORM', '_Paint')): t.set_editor_property('srgb', False); t.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_MASKS)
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

def import_bow(name, count, skin):
    """SK_<name>: the bow as a skinned mesh whose morph target Draw goes from 0, at rest, to 1, with the nock 70 cm behind the grip"""
    ui = unreal.FbxImportUI(); ui.import_mesh = True; ui.import_as_skeletal = True; ui.import_materials = False; ui.import_textures = False; ui.import_animations = False; ui.create_physics_asset = False; ui.mesh_type_to_import = unreal.FBXImportType.FBXIT_SKELETAL_MESH
    d = ui.skeletal_mesh_import_data; d.set_editor_property('import_morph_targets', True); d.set_editor_property('normal_import_method', unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    t = unreal.AssetImportTask(); t.filename = f'{folder()}/{name}_rig_lod0.fbx'; t.destination_path = ROOT; t.destination_name = 'SK_' + name; t.automated = True; t.replace_existing = True; t.save = False; t.options = ui
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t]); mesh = unreal.load_asset(f'{ROOT}/SK_{name}')
    if mesh is None: raise RuntimeError(f'the bending {name} did not import')
    edit = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
    for level in range(1, count):
        if edit.import_lod(mesh, level, f'{folder()}/{name}_rig_lod{level}.fbx') < 0: raise RuntimeError(f'the bending {name}: level {level} did not import')
    slots = mesh.get_editor_property('materials'); [q.set_editor_property('material_interface', skin) for q in slots]; mesh.set_editor_property('materials', slots); ASSETS.save_loaded_asset(mesh)


def build(force=False):
    if not os.path.isdir(folder()): return
    mark = stamp(); last = f'{ROOT}/M_Arms'
    if not force and ASSETS.does_asset_exist(last) and ASSETS.get_metadata_tag(unreal.load_asset(last), 'StrandArms') == mark: return
    unreal.log('First Tumbleton: importing the weapons, shields and banners.'); E, S = unreal, unreal.MaterialSamplerType; tex = import_textures(); groups = [json.load(open(f)) for f in sorted(glob.glob(folder() + '/*.json'))]
    first = next(g['group'] for g in groups if g['group'] != 'Banners'); painted = next(g['group'] for g in groups if f"T_{g['group']}_Paint" in tex)

    def custom(m, code, kind, x, y, **feed):
        slots = []
        for n in feed: q = E.CustomInput(); q.set_editor_property('input_name', n); slots.append(q)
        e = node(m, E.MaterialExpressionCustom, x, y, code=code, output_type=kind, inputs=slots)
        for n, (source, pin) in feed.items():
            if not LIB.connect_material_expressions(source, pin, e, n): raise RuntimeError(f'could not connect {n}')
        return e
    def solid(m, group):
        out(picture(m, 'Normal', tex[f'T_{group}_Normal'], S.SAMPLERTYPE_NORMAL, 300), P.MP_NORMAL, 'RGB'); pack = picture(m, 'ORM', tex[f'T_{group}_ORM'], S.SAMPLERTYPE_MASKS, 600); [out(pack, p, c) for p, c in ((P.MP_AMBIENT_OCCLUSION, 'R'), (P.MP_ROUGHNESS, 'G'), (P.MP_METALLIC, 'B'))]
        return picture(m, 'BaseColor', tex[f'T_{group}_BaseColor'], S.SAMPLERTYPE_COLOR, 0)
    arms = material('M_Arms'); out(solid(arms, first), P.MP_BASE_COLOR, 'RGB'); finish(arms)
    shields = material('M_Shields'); base = solid(shields, painted); paint = picture(shields, 'Paint', tex[f'T_{painted}_Paint'], S.SAMPLERTYPE_MASKS, 900)      # baked with a pale ground of 0.8, which the arms are multiplied over where paint survives
    cell = custom(shields, CELL, FLOAT2, -1000, -300, UV=(node(shields, E.MaterialExpressionTextureCoordinate, -1300, -300, coordinate_index=1), ''), House=(node(shields, E.MaterialExpressionScalarParameter, -1300, -200, parameter_name='House', default_value=0.0), ''), Man=(node(shields, E.MaterialExpressionPerInstanceCustomData, -1300, -100, data_index=0, const_default_value=0.0), ''))
    shown = picture(shields, 'Arms', tex['T_HouseArms'], S.SAMPLERTYPE_COLOR, -300)
    if not (LIB.connect_material_expressions(cell, '', shown, 'UVs') or LIB.connect_material_expressions(cell, '', shown, 'Coordinates')): raise RuntimeError('could not place the arms')
    out(custom(shields, 'return Base * lerp(float3(1, 1, 1), Arms * 1.25, Paint);', FLOAT3, -300, 0, Base=(base, 'RGB'), Arms=(shown, 'RGB'), Paint=(paint, 'R')), P.MP_BASE_COLOR); finish(shields)

    cloth = material('M_BannerCloth', two_sided=True, blend_mode=E.BlendMode.BLEND_MASKED, shading_model=E.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE); some = next(n for n in tex if n.endswith('_cloth_BaseColor')); base = picture(cloth, 'BaseColor', tex[some], S.SAMPLERTYPE_COLOR, 0); out(base, P.MP_BASE_COLOR, 'RGB'); out(base, P.MP_OPACITY_MASK, 'A')
    out(picture(cloth, 'Normal', tex[some.replace('BaseColor', 'Normal')], S.SAMPLERTYPE_NORMAL, 300), P.MP_NORMAL, 'RGB'); out(node(cloth, E.MaterialExpressionConstant, -300, 550, r=0.88), P.MP_ROUGHNESS); thin = node(cloth, E.MaterialExpressionMultiply, -300, 150, const_b=0.35); LIB.connect_material_expressions(base, 'RGB', thin, 'A'); out(thin, P.MP_SUBSURFACE_COLOR)
    axis = node(cloth, E.MaterialExpressionTransform, -700, 900, transform_source_type=E.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL, transform_type=E.MaterialVectorCoordTransform.TRANSFORM_WORLD); LIB.connect_material_expressions(node(cloth, E.MaterialExpressionConstant3Vector, -900, 900, constant=E.LinearColor(0, 1, 0, 0)), '', axis, '')
    wave = custom(cloth, WAVE, FLOAT3, -300, 900, UV=(node(cloth, E.MaterialExpressionTextureCoordinate, -900, 800), ''), Time=(node(cloth, E.MaterialExpressionTime, -900, 1000), ''), Side=(axis, ''), Where=(node(cloth, E.MaterialExpressionObjectPositionWS, -900, 1100), ''), Hang=(node(cloth, E.MaterialExpressionScalarParameter, -900, 1200, parameter_name='Hang', default_value=0.0), ''), Gust=(node(cloth, E.MaterialExpressionScalarParameter, -900, 1300, parameter_name='Gust', default_value=1.0), '')); out(wave, P.MP_WORLD_POSITION_OFFSET); finish(cloth)

    def dress(name, parent, sheet, maps, **numbers):
        if ASSETS.does_asset_exist(f'{ROOT}/{name}'): ASSETS.delete_asset(f'{ROOT}/{name}')
        i = E.AssetToolsHelpers.get_asset_tools().create_asset(name, ROOT, E.MaterialInstanceConstant, E.MaterialInstanceConstantFactoryNew()); LIB.set_material_instance_parent(i, parent); [LIB.set_material_instance_texture_parameter_value(i, k, tex[f'T_{sheet}_{k}']) for k in maps]; [LIB.set_material_instance_scalar_parameter_value(i, k, v) for k, v in numbers.items()]
        LIB.update_material_instance(i); ASSETS.save_loaded_asset(i); return i
    maps = ('BaseColor', 'Normal', 'ORM'); cloths = {n: dress('MI_Cloth_' + n, cloth, n + '_cloth', maps[:2], Hang=float(HOUSES.index(n) >= 8)) for n in HOUSES if f'T_{n}_cloth_BaseColor' in tex}; made = 0
    for g in groups:
        group = g['group']; plain = None if group == 'Banners' else dress('MI_' + group, arms, group, maps); bears = {}
        if f'T_{group}_Paint' in tex:
            if group.endswith('Shields'): plain = dress('MI_' + group, shields, group, maps + ('Paint',))
            bears = {h: dress(f'MI_{group}_{h}', shields, group, maps + ('Paint',), House=float(i)) for i, h in enumerate(HOUSES)}
        for name, levels in g['items'].items():
            kind, version = name[:-2], int(name[-1]) if name[-1].isdigit() else 0; skin = cloths[g['usual'][name]] if group == 'Banners' else bears[SHIELDS[kind][version]] if kind in SHIELDS and bears else plain
            mesh = import_mesh(name, len(levels)); [mesh.set_material(k, skin) for k in range(len(mesh.get_editor_property('static_materials')))]; ASSETS.save_loaded_asset(mesh); made += 1
        for name in g.get('drawn', []): import_bow(name, 3, plain)
    ASSETS.set_metadata_tag(arms, 'StrandArms', mark); ASSETS.save_loaded_asset(arms); unreal.log(f'First Tumbleton: {made} arms ready.')
