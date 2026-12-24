"""Runs when the editor opens the project: imports the textures and writes the materials the battle needs, once.

To rebuild them, delete the Strand folder in the Content Browser and reopen the project, or run in the editor's Python console:
    import init_unreal; init_unreal.build(force=True)
"""
import os
import unreal

ROOT = '/Game/Strand'
LIB = unreal.MaterialEditingLibrary
ASSETS = unreal.EditorAssetLibrary
P = unreal.MaterialProperty
FLOAT1, FLOAT3 = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT3

# ---- shader code. Rest pose, joints and weights arrive in UV channels 1 to 7 in the battle's own axes (y up, metres); see StrandAssets.cpp.
SKIN = '''
struct FSkin
{
    float4 Fetch(Texture2D T, SamplerState S, float Column, float Row, float2 Size) { return T.SampleLevel(S, float2((Column + 0.5) / Size.x, (Row + 0.5) / Size.y), 0); }
    float3 Apply(Texture2D T, SamplerState S, float Joint, float Row, float2 Size, float4 V) { float C = Joint * 3.0; return float3(dot(Fetch(T, S, C, Row, Size), V), dot(Fetch(T, S, C + 1.0, Row, Size), V), dot(Fetch(T, S, C + 2.0, Row, Size), V)); }
    float3 Pose(Texture2D T, SamplerState S, float Row, float2 Size, float4 V, float4 J, float4 W)
    {
        float3 R = Apply(T, S, J.x, Row, Size, V) * W.x;
        if (W.y > 0.004) R += Apply(T, S, J.y, Row, Size, V) * W.y;
        if (W.z > 0.004) R += Apply(T, S, J.z, Row, Size, V) * W.z;
        if (W.w > 0.004) R += Apply(T, S, J.w, Row, Size, V) * W.w;
        return R;
    }
    float3 Turn(float3 V, float A) { float S = sin(A), C = cos(A); return float3(V.x * C + V.z * S, V.y, -V.x * S + V.z * C); }
};
FSkin K; float2 Size = float2(BoneColumns, BoneRows);
float4 J = float4(UV4.xy, UV5.xy), W = float4(UV6.xy, UV7.xy); float3 Rest = float3(UV1.xy, UV2.x), N = float3(UV2.y, UV3.xy);
'''
SKIN_POSITION = SKIN + '''
float3 Q = lerp(K.Pose(Bones, BonesSampler, Clip.x, Size, float4(Rest, 1), J, W), K.Pose(Bones, BonesSampler, Clip.y, Size, float4(Rest, 1), J, W), Clip.z);
float Tall = Extra.y > 1.5 ? 1.05 : 0.95 + 0.1 * frac(Extra.y * 13.7); if (Extra.y == 0.0) Tall = 1.0;
float3 D = (K.Turn(Q * Tall, Extra.x) - Rest) * 100.0; return float3(D.x, D.z, D.y);
'''
SKIN_NORMAL = SKIN + '''
float3 Q = lerp(K.Pose(Bones, BonesSampler, Clip.x, Size, float4(N, 0), J, W), K.Pose(Bones, BonesSampler, Clip.y, Size, float4(N, 0), J, W), Clip.z);
Q = K.Turn(Q, Extra.x); return normalize(float3(Q.x, Q.z, Q.y) + 1e-5);
'''
# a normal map without stored tangents: the frame comes from how position and UV change across the pixel
BUMP = '''
float3 N = normalize(Smooth); float3 Px = ddx(WorldPos), Py = ddy(WorldPos); float2 Ux = ddx(UV), Uy = ddy(UV);
float3 A = cross(Py, N), B = cross(N, Px); float3 T = A * Ux.x + B * Uy.x, S = A * Ux.y + B * Uy.y; float M = rsqrt(max(max(dot(T, T), dot(S, S)), 1e-12));
return normalize(T * M * Map.x + S * M * Map.y + N * max(Map.z, 0.05));
'''
NOISE = '''
struct FNoise
{
    float Hash(float2 P) { P = frac(P * float2(0.1031, 0.1030)); P += dot(P, P.yx + 33.33); return frac((P.x + P.y) * P.x); }
    float Value(float2 P) { float2 I = floor(P), F = frac(P); F = F * F * (3 - 2 * F); return lerp(lerp(Hash(I), Hash(I + float2(1, 0)), F.x), lerp(Hash(I + float2(0, 1)), Hash(I + 1), F.x), F.y); }
    float Fbm(float2 P) { float S = 0, A = 0.5; for (int I = 0; I < 4; I++) { S += A * Value(P); P = mul(float2x2(1.6, 1.2, -1.2, 1.6), P) + 7.3; A *= 0.5; } return S / 0.9375; }
    float Ripple(float2 P) { float2 W = float2(Fbm(P * 0.09), Fbm(P * 0.09 + 31)); return sin((P.y * 0.8 + P.x * 0.35 + W.x * 5 + W.y * 3) * 7.5) * smoothstep(0.35, 0.65, Fbm(P * 0.03)); }
};
FNoise F; float2 G = WorldPos.xy * 0.01; float H = WorldPos.z * 0.01;
'''
WET = NOISE + 'float Grass = smoothstep(7.2, 10.5, H + (F.Fbm(G * 0.05) - 0.5) * 3); float Wet = smoothstep(Tide + 2.6, Tide + 0.25, H + (F.Fbm(G * 0.06) - 0.5) * 2) * (1 - Grass); float Pool = smoothstep(0.52, 0.62, F.Fbm(G * 0.035 + 9)) * Wet;'
GROUND_COLOUR = WET + '''
float N1 = F.Fbm(G * 0.35), N2 = F.Fbm(G * 6), N3 = F.Fbm(G * 0.02 + 5);
float3 Sand = lerp(float3(0.40, 0.315, 0.215), float3(0.27, 0.215, 0.155), N3) * (0.72 + 0.56 * N1) * (0.75 + 0.5 * N2);
float Trodden = smoothstep(330, 120, abs(G.x)) * smoothstep(420, 300, abs(G.y)) * smoothstep(0.38, 0.62, N1 * 0.5 + N3 * 0.5); Sand = lerp(Sand, float3(0.15, 0.115, 0.08) * (0.7 + 0.6 * N2), Trodden);
Sand = lerp(Sand, lerp(float3(0.085, 0.095, 0.03), float3(0.21, 0.175, 0.07), N1) * (0.6 + 0.8 * N2), Grass);
return Sand * lerp(1, 0.42, Wet) * (1 - 0.4 * Pool);
'''
GROUND_ROUGH = WET + 'return lerp(lerp(0.95, 0.5, Wet), 0.05, Pool);'
GROUND_NORMAL = WET + '''
float E = 0.02, Near = saturate(1 - Depth / 9000) * (1 - Pool);
#define HGT(P) (F.Ripple(P) * 0.016 + F.Fbm((P) * 1.3) * 0.09 + F.Fbm((P) * 9.0) * 0.012)
float A = HGT(G), Bx = HGT(G + float2(E, 0)), By = HGT(G + float2(0, E)); return normalize(normalize(Smooth) + float3(A - Bx, A - By, 0) / E * Near);
'''
WATER_NORMAL = NOISE + '''
float E = 0.12, Far = saturate(1 - Depth / 120000);
#define WAV(P) (F.Fbm((P) * 0.10 + float2(Time * 0.10, -Time * 0.16)) * 1.1 + F.Fbm((P) * 0.45 + float2(-Time * 0.25, -Time * 0.4)) * 0.28 + F.Fbm((P) * 1.9 + float2(Time * 0.5, -Time * 0.7)) * 0.05)
float A = WAV(G), Bx = WAV(G + float2(E, 0)), By = WAV(G + float2(0, E)); return normalize(float3((A - Bx) / E * 0.55 * Far, (A - By) / E * 0.55 * Far, 1));
'''
FOAM = NOISE + 'float D = max(0, Behind - Depth) * 0.01; float N = F.Fbm(G * 1.4 + Time * 0.05); return saturate(smoothstep(0.35, 0, D) * smoothstep(0.4, 0.62, N) + smoothstep(0.82, 1, sin(D * 7 - Time * 0.9 + F.Fbm(G * 0.1) * 9)) * smoothstep(1.7, 0.2, D) * smoothstep(0.46, 0.64, N) * 0.8);'
PUFF = '''
struct FNoise { float Hash(float2 P) { P = frac(P * float2(0.1031, 0.1030)); P += dot(P, P.yx + 33.33); return frac((P.x + P.y) * P.x); } float Value(float2 P) { float2 I = floor(P), F = frac(P); F = F * F * (3 - 2 * F); return lerp(lerp(Hash(I), Hash(I + float2(1, 0)), F.x), lerp(Hash(I + float2(0, 1)), Hash(I + 1), F.x), F.y); } };
FNoise F; float2 P = UV * 2 - 1; float2 Q = P * 2.2 + Late.z * 91; float N = F.Value(Q) * 0.55 + F.Value(Q * 2.3 - Late.y) * 0.3 + F.Value(Q * 5.1) * 0.15; float R = length(P);
float Alpha = smoothstep(1, 0.15, R + (N - 0.5) * 1.3) * min(1, Late.y * 9) * (1 - Late.y * Late.y);
'''
PUFF_COLOUR = PUFF + 'if (Late.x <= 0) return Early * (0.7 + 0.6 * N) * 1.2; float Hot = smoothstep(0.3, 0.8, N + (1 - R) * 0.45 - Late.y * 0.5); return lerp(Early * 0.5, float3(1.3, 1.15, 0.85) * 0.5 + Early * 0.5, Hot) * Late.x * (0.3 + 1.7 * Hot * Hot);'
PUFF_ALPHA = PUFF + 'return Alpha * (Late.x > 0 ? 0.55 : 0.32);'
FLAG_WAVE = 'float T = UV.x, Ph = Time * 4.2 + Side.y * 9; return float3(0, 1, 0) * (sin(T * 5 - Ph) * 24 + sin(T * 9 - Ph * 1.7) * 8) * T + float3(0, 0, -18) * T * T;'
FLAG_COLOUR = '''
float2 P = UV * 2 - 1; P.y *= -1.4; float2 Q = P - float2(-0.1, -0.1); float3 C;
if (Side.x < 0.5)
{   // the queen's black, quartered with dark red
    C = P.x * P.y > 0 ? float3(0.16, 0.012, 0.01) : float3(0.012, 0.011, 0.012); if (abs(P.x) < 0.05 || abs(P.y) < 0.05) C = float3(0.34, 0.25, 0.05);
}
else
{   // Hightower: a white tower crowned with flame on smoke grey
    C = float3(0.17, 0.18, 0.18); float W = 0.2 + 0.1 * saturate(-Q.y - 0.35) + (Q.y > 0.35 && Q.y < 0.55 ? 0.09 : 0);
    if (abs(Q.x) < W && Q.y > -0.95 && Q.y < 0.55) C = float3(0.62, 0.61, 0.57); if (Q.y >= 0.55 && abs(Q.x) < 0.2 * (1 - (Q.y - 0.55) / 0.5) * (0.8 + 0.2 * sin(Q.y * 30))) C = float3(0.72, 0.16, 0.02);
}
return C;
'''


def node(m, kind, x, y, **props):
    e = LIB.create_material_expression(m, kind, x, y)
    for k, v in props.items(): e.set_editor_property(k, v)
    return e


def custom(m, code, inputs, kind=FLOAT3, x=-400, y=0):
    slots = []
    for name in inputs:
        s = unreal.CustomInput(); s.set_editor_property('input_name', name); slots.append(s)
    e = node(m, unreal.MaterialExpressionCustom, x, y, code=code, output_type=kind, inputs=slots)
    for name, source in inputs.items():
        source, pin = source if isinstance(source, tuple) else (source, '')
        if not LIB.connect_material_expressions(source, pin, e, name): raise RuntimeError(f'{m.get_name()}: could not connect {name}')
    return e


def out(source, prop, pin=''):
    if not LIB.connect_material_property(source, pin, prop): raise RuntimeError(f'could not connect {prop}')


def material(name, **props):
    m = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, ROOT, unreal.Material, unreal.MaterialFactoryNew())
    for k, v in props.items(): m.set_editor_property(k, v)
    return m


def finish(m, *usages):
    for u in usages: LIB.set_material_usage(m, u)
    LIB.recompile_material(m); ASSETS.save_loaded_asset(m)


def per_instance(m, first, y): return node(m, unreal.MaterialExpressionPerInstanceCustomData3Vector, -900, y, data_index=first)
def uv(m, i, y): return node(m, unreal.MaterialExpressionTextureCoordinate, -900, y, coordinate_index=i)
def texture(m, name, default, kind, y): return node(m, unreal.MaterialExpressionTextureSampleParameter2D, -900, y, parameter_name=name, texture=default, sampler_type=kind)


def import_textures():
    folder = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), 'Art', 'Textures'); jobs = []
    for f in sorted(os.listdir(folder)):
        t = unreal.AssetImportTask(); t.filename = os.path.join(folder, f); t.destination_path = ROOT + '/Textures'; t.automated = True; t.replace_existing = True; t.save = False; jobs.append(t)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(jobs); found = {}
    for f in sorted(os.listdir(folder)):
        name = os.path.splitext(f)[0]; t = unreal.load_asset(f'{ROOT}/Textures/{name}')
        if t is None: raise RuntimeError(f'{name} did not import')
        if name.endswith('_Normal'): t.set_editor_property('srgb', False); t.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_NORMALMAP)
        elif name.endswith('_ORM'): t.set_editor_property('srgb', False); t.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_MASKS)
        ASSETS.save_loaded_asset(t); found[name] = t
    return found


def surface(m, tex, smooth, orm=True, tint=None):
    """Base colour, bump and packed occlusion, roughness and metal."""
    S = unreal.MaterialSamplerType; base = texture(m, 'BaseColor', tex['T_Wardens_BaseColor'], S.SAMPLERTYPE_COLOR, 0); bump = texture(m, 'Normal', tex['T_Wardens_Normal'], S.SAMPLERTYPE_NORMAL, 300)
    where = node(m, unreal.MaterialExpressionWorldPosition, -900, 520); out(custom(m, BUMP, {'Smooth': smooth, 'WorldPos': where, 'UV': uv(m, 0, 620), 'Map': (bump, 'RGB')}, y=300), P.MP_NORMAL)
    colour = custom(m, tint[0], {'Base': (base, 'RGB'), **tint[1]}, y=0) if tint else None; out(colour or base, P.MP_BASE_COLOR, '' if colour else 'RGB')
    if orm: pack = texture(m, 'ORM', tex['T_Wardens_ORM'], S.SAMPLERTYPE_MASKS, 900); out(pack, P.MP_AMBIENT_OCCLUSION, 'R'); out(pack, P.MP_ROUGHNESS, 'G'); out(pack, P.MP_METALLIC, 'B')
    else: out(node(m, unreal.MaterialExpressionConstant, -400, 900, r=0.62), P.MP_ROUGHNESS)
    return base


def skinned(name, tex, wing):
    m = material(name, tangent_space_normal=False, two_sided=wing)
    if wing: m.set_editor_property('shading_model', unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    bones = node(m, unreal.MaterialExpressionTextureObjectParameter, -900, 1300, parameter_name='Bones', texture=tex['T_Wardens_ORM'], sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    clip, extra = per_instance(m, 0, 1500), per_instance(m, 3, 1650)
    feed = {'Bones': bones, 'Clip': clip, 'Extra': extra, 'BoneColumns': node(m, unreal.MaterialExpressionScalarParameter, -900, 1800, parameter_name='BoneColumns', default_value=51.0), 'BoneRows': node(m, unreal.MaterialExpressionScalarParameter, -900, 1900, parameter_name='BoneRows', default_value=300.0)}
    for i in range(1, 8): feed[f'UV{i}'] = uv(m, i, 1900 + i * 100)
    world = lambda e: _to_world(m, e)
    out(world(custom(m, SKIN_POSITION, feed, y=1300)), P.MP_WORLD_POSITION_OFFSET)
    smooth = node(m, unreal.MaterialExpressionVertexInterpolator, 0, 1600); LIB.connect_material_expressions(world(custom(m, SKIN_NORMAL, feed, y=1600)), '', smooth, '')
    # Extra.y is the soldier's seed (2 for the player), Extra.z how badly they have just been hurt
    base = surface(m, tex, smooth, orm=not wing, tint=('float V = Extra.y == 0.0 ? 1.0 : Extra.y > 1.5 ? 1.18 : 0.78 + 0.4 * frac(Extra.y * 91.7); return Base * V * lerp(float3(1, 1, 1), float3(1.06, 1, 0.92), frac(Extra.y * 37.3)) + Extra.z * float3(0.25, 0.02, 0.01);', {'Extra': extra}))
    if wing: out(custom(m, 'return Base * float3(1.0, 0.62, 0.4) * 0.8;', {'Base': (base, 'RGB')}, y=1100), P.MP_SUBSURFACE_COLOR)
    finish(m, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)


def _to_world(m, source):
    t = node(m, unreal.MaterialExpressionTransform, -100, 1400, transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE, transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    LIB.connect_material_expressions(source, '', t, ''); return t


def build(force=False):
    names = ['M_StrandSkinned', 'M_StrandWing', 'M_StrandProp', 'M_StrandGround', 'M_StrandWater', 'M_StrandPuff', 'M_StrandFlag', 'M_StrandShaft']
    if not force and all(ASSETS.does_asset_exist(f'{ROOT}/{n}') for n in names): return
    for n in names:
        if ASSETS.does_asset_exist(f'{ROOT}/{n}'): ASSETS.delete_asset(f'{ROOT}/{n}')
    unreal.log('Tumbleton: making textures and materials. This takes a few minutes the first time.')
    tex = import_textures(); ISM = unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES; E = unreal
    skinned('M_StrandSkinned', tex, False); skinned('M_StrandWing', tex, True)

    m = material('M_StrandProp', tangent_space_normal=False); surface(m, tex, node(m, E.MaterialExpressionVertexNormalWS, -900, 420), tint=('return Base * Shade;', {'Shade': (node(m, E.MaterialExpressionVertexColor, -900, 180), '')})); finish(m)

    tide = lambda m: node(m, E.MaterialExpressionScalarParameter, -900, 700, parameter_name='Tide', default_value=-1.5)
    m = material('M_StrandGround', tangent_space_normal=False); w = node(m, E.MaterialExpressionWorldPosition, -900, 0); t = tide(m); out(custom(m, GROUND_COLOUR, {'WorldPos': w, 'Tide': t}), P.MP_BASE_COLOR); out(custom(m, GROUND_ROUGH, {'WorldPos': w, 'Tide': t}, FLOAT1, y=200), P.MP_ROUGHNESS)
    out(custom(m, GROUND_NORMAL, {'WorldPos': w, 'Tide': t, 'Smooth': node(m, E.MaterialExpressionVertexNormalWS, -900, 400), 'Depth': node(m, E.MaterialExpressionPixelDepth, -900, 500)}, y=400), P.MP_NORMAL); finish(m)

    m = material('M_StrandWater', tangent_space_normal=False, blend_mode=E.BlendMode.BLEND_TRANSLUCENT, two_sided=True, translucency_lighting_mode=E.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING, screen_space_reflections=True)
    w = node(m, E.MaterialExpressionWorldPosition, -900, 0); d = node(m, E.MaterialExpressionPixelDepth, -900, 100); b = node(m, E.MaterialExpressionSceneDepth, -900, 200); now = node(m, E.MaterialExpressionTime, -900, 300)
    foam = custom(m, FOAM, {'WorldPos': w, 'Depth': d, 'Behind': b, 'Time': now}, FLOAT1, y=200); deep = {'Depth': d, 'Behind': b, 'Foam': foam}
    out(custom(m, 'float D = max(0, Behind - Depth) * 0.01; return lerp(lerp(float3(0.13, 0.115, 0.075), float3(0.01, 0.04, 0.045), smoothstep(0.1, 3.5, D)), float3(0.75, 0.7, 0.62), Foam);', deep, x=-100), P.MP_BASE_COLOR)
    out(custom(m, 'float D = max(0, Behind - Depth) * 0.01; return saturate(smoothstep(0, 1.7, D) * 0.9 + 0.08 + Foam);', deep, FLOAT1, x=-100, y=150), P.MP_OPACITY); out(custom(m, 'return lerp(0.06, 0.8, Foam);', {'Foam': foam}, FLOAT1, x=-100, y=300), P.MP_ROUGHNESS)
    out(custom(m, WATER_NORMAL, {'WorldPos': w, 'Time': now, 'Depth': d}, y=450), P.MP_NORMAL); finish(m)

    m = material('M_StrandPuff', blend_mode=E.BlendMode.BLEND_TRANSLUCENT, shading_model=E.MaterialShadingModel.MSM_UNLIT, two_sided=True); feed = {'UV': uv(m, 0, 0), 'Early': per_instance(m, 0, 100), 'Late': per_instance(m, 3, 250)}
    out(custom(m, PUFF_COLOUR, feed), P.MP_EMISSIVE_COLOR); alpha = custom(m, PUFF_ALPHA, feed, FLOAT1, y=250); fade = node(m, E.MaterialExpressionDepthFade, 0, 250, fade_distance_default=120.0); LIB.connect_material_expressions(alpha, '', fade, 'Opacity'); out(fade, P.MP_OPACITY); finish(m, ISM)

    m = material('M_StrandFlag', two_sided=True); side = per_instance(m, 0, 100); out(custom(m, FLAG_COLOUR, {'UV': uv(m, 0, 0), 'Side': side}), P.MP_BASE_COLOR); out(node(m, E.MaterialExpressionConstant, -400, 200, r=0.85), P.MP_ROUGHNESS)
    out(custom(m, FLAG_WAVE, {'UV': uv(m, 0, 300), 'Side': side, 'Time': node(m, E.MaterialExpressionTime, -900, 400)}, y=300), P.MP_WORLD_POSITION_OFFSET); finish(m, ISM)

    m = material('M_StrandShaft'); out(node(m, E.MaterialExpressionConstant3Vector, -400, 0, constant=E.LinearColor(0.12, 0.08, 0.045, 1)), P.MP_BASE_COLOR); finish(m, ISM)
    unreal.log('Tumbleton: ready. Press Play.')


if unreal.is_editor():      # the running game loads this file too, and has nothing to make
    for part in ('init_unreal', 'strand_effects', 'strand_sound', 'strand_field', 'strand_people', 'strand_story'):
        try: (build if part == 'init_unreal' else __import__(part).build)()
        except Exception as problem:      # the editor must still open, so that the message can be read, and the other parts must still be made
            unreal.log_error(f'Tumbleton set-up failed in {part}: {problem}')
