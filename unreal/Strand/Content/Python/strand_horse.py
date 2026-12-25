"""The horses' hide, hair and tack. The models and textures come from tools/horse; init_unreal.py calls build() when the editor opens.

Extra is (heading, the horse's own number from 0 to 1, how hot it has run; for hair the last one is its speed instead).
"""
import os
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
import unreal

NAMES = ('M_StrandHorse', 'M_StrandHorseHair', 'M_StrandHorseTack')
TAG = 'StrandHorse'

# The soldiers' own position code reads a man's height out of Extra.y, so the horses need theirs without it.
POSITION = '''
float3 Q = K.Turn(K.Pose(Bones, BonesSampler, Clip.x, Size, float4(Rest, 1), J, W), Extra.x);
'''
STAY = 'float3 D = (Q - Rest) * 100.0; return float3(D.x, D.z, D.y);'
# Locks stream and flutter towards their tips, more so the faster it goes; a breeze moves them at a stand.
STREAM = '''
float Tip = ST.y * ST.y, Beat = Time * (2.2 + 9.0 * Extra.z) + Extra.y * 40.0 - ST.y * 3.5, Lock = Rest.z * 9.0 + Rest.y * 5.0 + floor(ST.x * 8.0) * 1.7;
float3 Sway = float3(sin(Beat + Lock), 0.45 * sin(Beat * 1.37 + Lock * 1.3), 0.35 * sin(Beat * 0.83 + Lock * 0.7)) * Tip * (0.007 + 0.022 * Extra.z);
Q += K.Turn(Sway, Extra.x);
'''
NORMAL = '''
float3 Q = K.Turn(K.Pose(Bones, BonesSampler, Clip.x, Size, float4(N, 0), J, W), Extra.x); return normalize(float3(Q.x, Q.z, Q.y) + 1e-5);
'''
# What the road and the work leave on a horse, in metres on the standing animal: 0 dust, 1 mud, 2 sweat, 3 lather
STATE = '''
float3 Rest = float3(UV1.xy, UV2.x); float2 Side = float2(Rest.z, Rest.y);
float Patch = F.Fbm(Side * 5.0 + Extra.y * 57.0), Fine = F.Fbm(Side * 34.0 + Rest.x * 21.0 + Extra.y * 13.0);
float Dust = smoothstep(0.95, 0.10, Rest.y + (Patch - 0.5) * 0.5) * (0.30 + 0.45 * frac(Extra.y * 17.3));
float Mud = smoothstep(0.50, 0.62, Fine + 0.35 * (0.42 - Rest.y)) * smoothstep(0.75, 0.25, Rest.y) * step(0.35, frac(Extra.y * 7.7));
'''
WORK = '''
float Trunk = smoothstep(0.85, 1.10, Rest.y), Heat = saturate(Extra.z);
float Wet = saturate(Heat * 1.7 - 0.9 * Patch) * Trunk;
float Lather = saturate(Heat * 1.6 - 1.0) * smoothstep(0.56, 0.72, Fine) * Trunk * smoothstep(1.75, 1.35, Rest.y);
'''
HIDE = STATE + WORK + '''
float3 Coat = Base * (0.88 + 0.24 * frac(Extra.y * 91.7)) * lerp(float3(1.03, 1.0, 0.95), float3(0.98, 1.0, 1.03), frac(Extra.y * 37.3));
float2 Lie = float2(Rest.z * 0.85 - Rest.y * 0.5 + Rest.x * 0.3, (Rest.z * 0.5 + Rest.y * 0.85) * 0.12) * 800.0;
Coat *= 1.0 + (F.Value(Lie) - 0.5) * 0.30 * saturate(1.6 - Depth * 0.005);
Coat = lerp(Coat, Coat * float3(0.50, 0.47, 0.45), Wet);
Coat = lerp(Coat, float3(0.30, 0.235, 0.155), Dust * 0.55 * (0.6 + 0.8 * Fine));
Coat = lerp(Coat, float3(0.095, 0.070, 0.045), Mud * 0.85);
return lerp(Coat, float3(0.62, 0.60, 0.55), Lather * 0.55);
'''
HIDE_ROUGH = STATE + WORK + 'return clamp(lerp(lerp(Pack.g, 0.30, Wet * 0.75), 0.88, max(Dust * 0.5, max(Mud * 0.7, Lather * 0.5))), 0.06, 1.0);'
GEAR = STATE + '''
float3 Work = Base * (0.86 + 0.28 * frac(Extra.y * 53.1));
Work = lerp(Work, float3(0.30, 0.235, 0.155), Dust * 0.45 * (0.5 + Fine)); return lerp(Work, float3(0.095, 0.070, 0.045), Mud * 0.6);
'''
GEAR_ROUGH = STATE + 'return clamp(lerp(Pack.g, 0.9, max(Dust * 0.45, Mud * 0.6)), 0.08, 1.0);'
GEAR_METAL = STATE + 'return Pack.b * (1.0 - 0.8 * max(Dust * 0.45, Mud * 0.6));'
LOCKS = '''
float Root = lerp(0.62, 1.0, smoothstep(0.0, 0.35, ST.y));
return Map.rgb * Tint.rgb * Root * (0.88 + 0.24 * frac(Extra.y * 91.7)) * lerp(float3(1, 1, 1), float3(1.12, 1.03, 0.92), ST.y);
'''


def stale(path, file):
    return not unreal.EditorAssetLibrary.does_asset_exist(path) or unreal.EditorAssetLibrary.get_metadata_tag(unreal.load_asset(path), TAG) != stamp(file)


def stamp(file): s = os.stat(file); return f'{s.st_size}-{int(s.st_mtime)}'


def textures(a, force):
    """Brings in the horse textures that are new or have changed since the last time."""
    folder = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), 'Art', 'Textures'); todo = {}
    for f in sorted(os.listdir(folder)):
        path = f'{a.ROOT}/Textures/{os.path.splitext(f)[0]}'
        if f.startswith('T_Horse') and (force or stale(path, os.path.join(folder, f))): todo[path] = os.path.join(folder, f)
    if not todo: return
    unreal.log(f'Tumbleton: importing {len(todo)} horse textures.'); jobs = []
    for file in todo.values():
        t = unreal.AssetImportTask(); t.filename = file; t.destination_path = a.ROOT + '/Textures'; t.automated = True; t.replace_existing = True; t.save = False; jobs.append(t)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(jobs)
    for path, file in todo.items():
        t = unreal.load_asset(path)
        if t is None: raise RuntimeError(f'{path} did not import')
        if path.endswith('_Normal'): t.set_editor_property('srgb', False); t.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_NORMALMAP)
        elif path.endswith('_ORM'): t.set_editor_property('srgb', False); t.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_MASKS)
        a.ASSETS.set_metadata_tag(t, TAG, stamp(file)); a.ASSETS.save_loaded_asset(t)


def build(context, force=False):
    a = SimpleNamespace(**context); textures(a, force); version = sha256(Path(__file__).read_bytes()).hexdigest()
    for name in NAMES:
        path = f'{a.ROOT}/{name}'
        if a.ASSETS.does_asset_exist(path):
            if not force and a.ASSETS.get_metadata_tag(unreal.load_asset(path), TAG) == version: continue
            a.ASSETS.delete_asset(path)
        make(a, name); m = unreal.load_asset(path); a.ASSETS.set_metadata_tag(m, TAG, version); a.ASSETS.save_loaded_asset(m)


def make(a, name):
    E, P, S = unreal, unreal.MaterialProperty, unreal.MaterialSamplerType; hair, gear = name.endswith('Hair'), name.endswith('Tack')
    m = a.material(name, tangent_space_normal=False, two_sided=hair or gear)
    if hair: m.set_editor_property('blend_mode', E.BlendMode.BLEND_MASKED); m.set_editor_property('shading_model', E.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    load = lambda n: E.load_asset(f'{a.ROOT}/Textures/{n}'); number = lambda n, d, y: a.node(m, E.MaterialExpressionScalarParameter, -900, y, parameter_name=n, default_value=d)
    extra, st, uvs = a.per_instance(m, 3, 1650), a.uv(m, 0, 60), {f'UV{i}': a.uv(m, i, 1900 + i * 100) for i in range(1, 8)}
    feed = {'Bones': a.node(m, E.MaterialExpressionTextureObjectParameter, -900, 1300, parameter_name='Bones', texture=load('T_Wardens_ORM'), sampler_type=S.SAMPLERTYPE_MASKS), 'Clip': a.per_instance(m, 0, 1500), 'Extra': extra,
            'BoneColumns': number('BoneColumns', 126., 1800), 'BoneRows': number('BoneRows', 150., 1900), **uvs}
    move = {**feed, 'ST': st, 'Time': a.node(m, E.MaterialExpressionTime, -900, 1220)} if hair else feed
    # The palette keeps last frame's poses TrailRows further down, already brought into this frame's place and heading.
    body = a.SKIN + POSITION + (STREAM if hair else '') + STAY; was = body.replace('BonesSampler, Clip.x,', 'BonesSampler, Clip.x + TrailRows,')
    trail = {**move, 'TrailRows': number('TrailRows', 0., 2700)}
    # Time needs no such care: in this branch Unreal gives the hair last frame's clock by itself.
    a.out(a.moving(m, a._to_world(m, a.custom(m, body, move, y=1300)), a._to_world(m, a.custom(m, was, trail, y=1450))), P.MP_WORLD_POSITION_OFFSET)
    smooth = a.node(m, E.MaterialExpressionVertexInterpolator, 0, 1600); a.LIB.connect_material_expressions(a._to_world(m, a.custom(m, a.SKIN + NORMAL, feed, y=1600)), '', smooth, '')

    if hair:
        lock = a.texture(m, 'BaseColor', load('T_HorseHair'), S.SAMPLERTYPE_COLOR, 0); tint = a.node(m, E.MaterialExpressionVectorParameter, -900, 260, parameter_name='Tint', default_value=E.LinearColor(.03, .02, .015, 1))
        colour = a.custom(m, LOCKS, {'Map': (lock, 'RGB'), 'Tint': tint, 'ST': st, 'Extra': extra}); a.out(colour, P.MP_BASE_COLOR); a.out(smooth, P.MP_NORMAL)
        a.out(a.custom(m, 'return C * 0.45;', {'C': colour}, x=-100, y=150), P.MP_SUBSURFACE_COLOR); a.out(a.node(m, E.MaterialExpressionConstant, -400, 420, r=.46), P.MP_ROUGHNESS)
        # Far away the thin strands average out below the cut, so the cut comes down with distance.
        a.out(a.custom(m, a.detail.DITHER + 'float Cut = lerp(0.40, 0.16, saturate(Depth / 3500.0)); return saturate((Alpha - Cut) * 2.2 + 0.5) - dither * 0.8 + 0.23;',
                       {'Alpha': (lock, 'A'), 'Depth': a.node(m, E.MaterialExpressionPixelDepth, -900, 560)}, a.FLOAT1, y=560), P.MP_OPACITY_MASK)
    else:
        kind = 'T_HorseBlacks' if gear else 'T_Horse'
        base = a.texture(m, 'BaseColor', load(kind + '_BaseColor' if gear else 'T_HorseBay_BaseColor'), S.SAMPLERTYPE_COLOR, 0); bump = a.texture(m, 'Normal', load(kind + '_Normal'), S.SAMPLERTYPE_NORMAL, 300); pack = a.texture(m, 'ORM', load(kind + '_ORM'), S.SAMPLERTYPE_MASKS, 900)
        where = a.node(m, E.MaterialExpressionWorldPosition, -900, 520); state = {'WorldPos': where, 'UV1': uvs['UV1'], 'UV2': uvs['UV2'], 'Extra': extra}
        a.out(a.custom(m, a.NOISE + (GEAR if gear else HIDE), {**state, 'Base': (base, 'RGB'), 'Depth': a.node(m, E.MaterialExpressionPixelDepth, -900, 160)}), P.MP_BASE_COLOR)
        a.out(a.custom(m, a.NOISE + (GEAR_ROUGH if gear else HIDE_ROUGH), {**state, 'Pack': (pack, 'RGB')}, a.FLOAT1, y=900), P.MP_ROUGHNESS); a.out(pack, P.MP_AMBIENT_OCCLUSION, 'R')
        if gear:      # straps and cloth are seen from both sides
            a.out(a.custom(m, a.NOISE + GEAR_METAL, {**state, 'Pack': (pack, 'RGB')}, a.FLOAT1, y=1050), P.MP_METALLIC); turned = a.custom(m, 'return N * Face;', {'N': smooth, 'Face': a.node(m, E.MaterialExpressionTwoSidedSign, 0, 1750)}, x=150, y=1650)
        a.out(a.custom(m, a.BUMP, {'Smooth': turned if gear else smooth, 'WorldPos': where, 'UV': st, 'Map': (bump, 'RGB')}, x=300 if gear else -400, y=300), P.MP_NORMAL)
    a.finish(m, E.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
