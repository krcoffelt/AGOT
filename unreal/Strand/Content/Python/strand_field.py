"""Imports the battlefield's surfaces and sky, writes its materials, then has the engine build its meshes. Run by init_unreal.py.

Only what has changed is made again. To force everything, in the editor's Python console:
    import strand_field; strand_field.build(force=True)
"""
import hashlib
import json
import os
import unreal

ROOT, TEXTURES = '/Game/Strand', '/Game/Strand/Textures'
E, P = unreal, unreal.MaterialProperty
LIB, ASSETS = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary
KIND = {1: E.CustomMaterialOutputType.CMOT_FLOAT1, 2: E.CustomMaterialOutputType.CMOT_FLOAT2, 3: E.CustomMaterialOutputType.CMOT_FLOAT3}
LAYERS = ['Sand', 'Mud', 'Turf', 'Shingle', 'Rock']      # order matters: GROUND reads them by name
MATERIALS = ['M_FieldGround', 'M_FieldWater', 'M_FieldSky', 'M_FieldStone', 'M_FieldWood', 'M_FieldIron', 'M_FieldCloth', 'M_FieldGrass']

NOISE = '''
struct FNoise
{
    float Hash(float2 P) { P = frac(P * float2(0.1031, 0.1030)); P += dot(P, P.yx + 33.33); return frac((P.x + P.y) * P.x); }
    float Value(float2 P) { float2 I = floor(P), F = frac(P); F = F * F * (3 - 2 * F); return lerp(lerp(Hash(I), Hash(I + float2(1, 0)), F.x), lerp(Hash(I + float2(0, 1)), Hash(I + 1), F.x), F.y); }
    float Fbm(float2 P) { float S = 0, A = 0.5; for (int I = 0; I < 3; I++) { S += A * Value(P); P = mul(float2x2(1.6, 1.2, -1.2, 1.6), P) + 7.3; A *= 0.5; } return S / 0.875; }
};
FNoise F;
'''
# Weights: mud, turf, shingle, rock. Extra: how trampled, and the standing water's height in metres. Gx and Gy: how the position changes across a pixel
GROUND = NOISE + '''
struct FLayer
{
    float3 C, N, O;
    // two copies, slid apart by a slow noise, so that the eye finds no repeat
    void Take(Texture2D TC, Texture2D TN, Texture2D TO, SamplerState S, float2 UV, float2 X, float2 Y, float Slide, bool bTwice)
    {
        float K = floor(Slide), B = smoothstep(0.3, 0.7, Slide - K); float2 A0 = frac(sin(float2(K * 3.1, K * 7.7)) * 43.7), A1 = frac(sin(float2(K * 3.1 + 3.1, K * 7.7 + 7.7)) * 43.7);
        if (!bTwice) { B = step(0.5, B); A0 = lerp(A0, A1, B); B = 0; }
        C = TC.SampleGrad(S, UV + A0, X, Y).rgb; float2 M = TN.SampleGrad(S, UV + A0, X, Y).rg; O = TO.SampleGrad(S, UV + A0, X, Y).rgb;
        if (B > 0.004) { C = lerp(C, TC.SampleGrad(S, UV + A1, X, Y).rgb, B); M = lerp(M, TN.SampleGrad(S, UV + A1, X, Y).rg, B); O = lerp(O, TO.SampleGrad(S, UV + A1, X, Y).rgb, B); }
        M = M * 2 - 1; N = float3(M, sqrt(saturate(1 - dot(M, M))));
    }
};
float3 Q = WorldPos * 0.01, X = Gx * 0.01, Y = Gy * 0.01, V = normalize(Smooth); float2 G = Q.xy; SamplerState S = SandCSampler;
float Far = saturate(Depth / 9000), Slide = F.Fbm(G * 0.11) * 9; bool bTwice = Depth < 7000;
float W[5] = { saturate(1 - max(max(Weights.r, Weights.g), max(Weights.b, RockW))), Weights.r, Weights.g, Weights.b, RockW };
float Ragged = (F.Fbm(G * 0.9) - 0.5) * 0.5; float3 SC[5], SO[5], SN[5]; float Best = 0; int L;
for (L = 0; L < 5; L++) { SC[L] = 0; SO[L] = float3(1, 0.8, 0); SN[L] = float3(0, 0, 1); }
FLayer T;
[branch] if (W[0] > 0.02) { T.Take(SandC, SandN, SandO, S, G / 3.0, X.xy / 3.0, Y.xy / 3.0, Slide, bTwice); SC[0] = T.C; SN[0] = T.N; SO[0] = T.O; }
[branch] if (W[1] > 0.02) { T.Take(MudC, MudN, MudO, S, G / 3.0, X.xy / 3.0, Y.xy / 3.0, Slide + 3, bTwice); SC[1] = T.C; SN[1] = T.N; SO[1] = T.O; }
[branch] if (W[2] > 0.02) { T.Take(TurfC, TurfN, TurfO, S, G / 2.5, X.xy / 2.5, Y.xy / 2.5, Slide + 5, bTwice); SC[2] = T.C; SN[2] = T.N; SO[2] = T.O; }
[branch] if (W[3] > 0.02) { T.Take(ShingleC, ShingleN, ShingleO, S, G / 2.5, X.xy / 2.5, Y.xy / 2.5, Slide + 7, bTwice); SC[3] = T.C; SN[3] = T.N; SO[3] = T.O; }
float3 RT = float3(1, 0, 0), RB = float3(0, 1, 0);      // the rock's texture lies on whichever side of a box the cliff faces
[branch] if (W[4] > 0.02) { if (abs(V.z) < 0.68) { RB = float3(0, 0, -1); RT = abs(V.x) > abs(V.y) ? float3(0, 1, 0) : float3(1, 0, 0); } float2 U = float2(dot(Q, RT), dot(Q, RB)) / 5.0; T.Take(RockC, RockN, RockO, S, U, float2(dot(X, RT), dot(X, RB)) / 5.0, float2(dot(Y, RT), dot(Y, RB)) / 5.0, Slide, bTwice); SC[4] = T.C; SN[4] = T.N; SO[4] = T.O; }
// where two meet, the higher bits of each stand out of the other
for (L = 0; L < 5; L++) { W[L] = W[L] > 0.02 ? W[L] * (1 + Ragged) + SO[L].b * 0.45 : 0; Best = max(Best, W[L]); }
float Sum = 0; float3 C = 0, O = 0, N = 0; for (L = 0; L < 5; L++) { float B = max(0, W[L] - Best + 0.22); W[L] = B; Sum += B; C += SC[L] * B; O += SO[L] * B; N += (L == 4 ? RT * SN[L].x + RB * SN[L].y : float3(SN[L].xy, 0)) * B; }
Sum = max(Sum, 0.001); C /= Sum; O /= Sum; N /= Sum; float Green = W[2] / Sum, Stone = W[4] / Sum;
float Broad = F.Fbm(G * 0.018 + 4), Mid = F.Fbm(G * 0.13 + 9); C *= lerp(0.72, 1.24, Broad) * lerp(0.84, 1.16, Mid); C = lerp(C, C * float3(1.12, 1.0, 0.74), Green * smoothstep(0.45, 0.7, Mid));
// wet ground is darker and shines; hollows in it hold water
float Over = Q.z - max(Tide, Extra.y); float Wet = 1 - smoothstep(0, 1.5, Over + (F.Fbm(G * 0.06) - 0.5) * 0.7); Wet = max(Wet, 0.45 * Extra.x) * (1 - 0.75 * Green) * (1 - 0.6 * Stone);
float Pool = smoothstep(0.02, 0.09, Wet * 0.62 - O.b * 0.75 - (F.Fbm(G * 0.21 + 2) - 0.42) * 0.7) * smoothstep(0.9, 0.97, V.z) * (1 - Green) * (1 - Stone);
C *= lerp(1, 0.5, Wet) * (1 - 0.45 * Pool); Rough = lerp(O.g * lerp(1, 0.52, Wet), 0.045, Pool); Rough = lerp(Rough, max(Rough, 0.32), Far * (1 - Pool * 0.7));
Occlusion = lerp(O.r, 1, Pool); Normal = normalize(V + N * lerp(1.15, 0.55, Far) * (1 - Pool * 0.985)); return C;
'''
WATER_LIFT = '''
float2 G = WorldPos.xy * 0.01; float Table = Bed.y, Rise = max(0, Tide - Table), Deep = max(Tide, Table) - Bed.x, Open = smoothstep(0, 0.4, Rise) * saturate(Deep / 3.5);
float Wave = sin(dot(G, float2(0.05, -0.16)) - Time * 1.25) * 0.2 + sin(dot(G, float2(-0.09, -0.21)) - Time * 1.5 + 1) * 0.12 + sin(dot(G, float2(0.21, -0.17)) - Time * 1.7 + 4) * 0.07;
return float3(0, 0, (Rise + Wave * Open) * 100);
'''
WATER = NOISE + '''
float2 G = WorldPos.xy * 0.01; float Level = max(Tide, Bed.y), Deep = max(0, Level - Bed.x), Open = smoothstep(0.0, 0.35, Tide - Bed.y), Far = saturate(Depth / 45000);
float2 Run = lerp(float2(0.05, 0.42), float2(-0.35, -0.5), Open) * Time;      // creeks run to the sea, waves come in
float2 X = Gx.xy * 0.01, Y = Gy.xy * 0.01; float2 A = Waves.SampleGrad(WavesSampler, (G - Run * 0.6) / 5.0, X / 5.0, Y / 5.0).rg * 2 - 1, B = Waves.SampleGrad(WavesSampler, (G.yx * float2(1, -1) + Run.yx * 0.5) / 17.0 + 0.3, X / 17.0, Y / 17.0).rg * 2 - 1, C = Waves.SampleGrad(WavesSampler, (G - Run * 1.8) / 71.0, X / 71.0, Y / 71.0).rg * 2 - 1;
float Gust = F.Fbm(G * 0.012 + Time * 0.02), Shelter = lerp(0.28, 1, Open) * saturate(0.25 + Deep * 0.7);
Normal = normalize(float3((A * 0.55 + float2(-B.y, B.x) * 0.6 + C * 0.7) * lerp(0.45, 1.15, Gust) * Shelter * lerp(1, 0.4, Far), 1));
// foam: a torn edge where the water ends, and lines of breakers that ride in over the shallows
float3 Lace = Foam.SampleGrad(FoamSampler, (G - Run * 0.25) / 6.0, X / 6.0, Y / 6.0).rgb; float N = F.Fbm(G * 0.09 + 3), Line = pow(saturate(sin(Deep * 5.2 + Time * 0.75 + N * 11) * 0.5 + 0.5), 9);
float Edge = smoothstep(0.17, 0.0, Deep), Surf = Line * smoothstep(1.9, 0.5, Deep) * smoothstep(0.42, 0.62, F.Fbm(G * float2(0.045, 0.12) + 8)); float Trail = pow(saturate(sin(Deep * 5.2 + Time * 0.75 + N * 11 - 1.1) * 0.5 + 0.5), 2) * smoothstep(1.7, 0.4, Deep);
float White = saturate(Open * (Edge * 0.9 + Surf * 1.5 + Trail * 0.35 + smoothstep(0.66, 0.8, Gust) * 0.16) * (0.2 + 1.5 * Lace.r) + (1 - Open) * Edge * 0.22 * Lace.b);
Cover = White; Rough = lerp(lerp(0.05, 0.17, Far), 0.75, White);
float Clear = smoothstep(0.5, 4.5, Deep) * Open; Absorb = lerp(float3(1.0, 0.95, 1.35), float3(0.52, 0.2, 0.17), Clear); Scatter = lerp(float3(0.55, 0.47, 0.33), float3(0.05, 0.085, 0.085), Clear);
return lerp(float3(0, 0, 0), float3(0.72, 0.71, 0.68), White);
'''
SKY = '''
float3 D = normalize(WorldPos - Eye); float U = frac(atan2(D.y, D.x) / 6.2831853 + 1), High = asin(clamp(D.z, -1, 1)) / 1.5707963; float V = 1 - pow(saturate(max(High, 0.0006)), 0.625);
float3 C = Painted.SampleLevel(PaintedSampler, float2(U, V), 0).rgb; C = C * C * 4; return C * lerp(1, 0.45, saturate(-High * 6)) * Gain;
'''
# weather on what stands: tone from the vertex, weed and wet below the tide's reach, moss on upward faces
AGED = NOISE + '''
float3 Q = WorldPos * 0.01; float N = F.Fbm(Q.xy * 0.8 + Q.z * 0.6), Fine = F.Fbm(Q.xy * 3.1 + Q.z * 2.3); float3 C = Base * Tone * 2 * Lift; float Low = smoothstep(3.6, 1.2, Q.z + (N - 0.5) * 2.6) * Weedy, Moss = smoothstep(0.55, 0.9, Up.z + (Fine - 0.5) * 0.7) * smoothstep(0.42, 0.62, N) * Weedy;
C = lerp(C, C * float3(0.42, 0.4, 0.36), Low); C = lerp(C, float3(0.045, 0.06, 0.018) * (0.6 + Fine), Low * smoothstep(0.4, 0.6, Fine) * 0.8); C = lerp(C, float3(0.1, 0.115, 0.045) * (0.5 + Fine), Moss * 0.7); C *= lerp(0.8, 1.18, F.Fbm(Q.xy * 0.13 + Q.z * 0.2));
RoughOut = lerp(RoughIn, 0.38, Low * 0.8); return C;
'''
GRASS_SWAY = '''
float2 G = WorldPos.xy * 0.01; float Gust = sin(dot(G, float2(0.13, 0.05)) - Time * 1.7) * 0.5 + 0.5, Flick = sin(Time * 5.3 + dot(G, float2(3.1, 2.3))); return float3(1, 0.35, -0.25) * Blade * Blade * (5 + 13 * Gust * Gust + 2.5 * Flick * (0.4 + Gust));
'''
FLAG_SWAY = 'float T = saturate(UV.x), Ph = Time * 4.4 + dot(WorldPos.xy, float2(0.0031, 0.0047)); return float3(0.86, 0.5, 0.1) * (sin(T * 6 + UV.y * 1.7 - Ph) * 11 + sin(T * 11 - UV.y * 2 - Ph * 1.8) * 4) * T;'


def node(m, kind, x, y, **props):
    e = LIB.create_material_expression(m, kind, x, y)
    for k, v in props.items(): e.set_editor_property(k, v)
    return e


def join(m, source, e, name):
    source, pin = source if isinstance(source, tuple) else (source, '')
    if not LIB.connect_material_expressions(source, pin, e, name): raise RuntimeError(f'{m.get_name()}: could not connect {name}')


def custom(m, code, inputs, size=3, more=None, x=-400, y=0):
    """A shader node. more: further outputs by name and size, which the code assigns."""
    slots, extra = [], []
    for name in inputs: s = E.CustomInput(); s.set_editor_property('input_name', name); slots.append(s)
    for name, n in (more or {}).items(): o = E.CustomOutput(); o.set_editor_property('output_name', name); o.set_editor_property('output_type', KIND[n]); extra.append(o)
    e = node(m, E.MaterialExpressionCustom, x, y, code=code, output_type=KIND[size], inputs=slots)
    if extra: e.set_editor_property('additional_outputs', extra)
    for name, source in inputs.items(): join(m, source, e, name)
    return e


def out(source, prop, pin=''):
    if not LIB.connect_material_property(source, pin, prop): raise RuntimeError(f'could not connect {prop}')


def material(name, **props):
    path = f'{ROOT}/{name}'
    if ASSETS.does_asset_exist(path): m = unreal.load_asset(path); LIB.delete_all_material_expressions(m)      # kept, so that the meshes stay joined to it
    else: m = E.AssetToolsHelpers.get_asset_tools().create_asset(name, ROOT, E.Material, E.MaterialFactoryNew())
    for k, v in props.items(): m.set_editor_property(k, v)
    return m


def finish(m, *usages):
    for u in usages: LIB.set_material_usage(m, u)
    LIB.recompile_material(m); ASSETS.save_loaded_asset(m)


def scalar(m, name, value, y): return node(m, E.MaterialExpressionScalarParameter, -1300, y, parameter_name=name, default_value=value)
def number(m, value, y): return node(m, E.MaterialExpressionConstant, -900, y, r=value)
def position(m, y=0, still=False): return node(m, E.MaterialExpressionWorldPosition, -1300, y, **(dict(world_position_shader_offset=E.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS) if still else {}))
def uv(m, i, y): return node(m, E.MaterialExpressionTextureCoordinate, -1300, y, coordinate_index=i)
def time(m, y): return node(m, E.MaterialExpressionTime, -1300, y)


def slopes(m, source, y):
    a, b = node(m, E.MaterialExpressionDDX, -1000, y), node(m, E.MaterialExpressionDDY, -1000, y + 80); join(m, source, a, ''); join(m, source, b, ''); return {'Gx': a, 'Gy': b}


def sampler(name): return E.MaterialSamplerType.SAMPLERTYPE_NORMAL if name.endswith('_Normal') else E.MaterialSamplerType.SAMPLERTYPE_COLOR if name.endswith('_BaseColor') else E.MaterialSamplerType.SAMPLERTYPE_MASKS
def held(m, tex, name, y): return node(m, E.MaterialExpressionTextureObjectParameter, -1300, y, parameter_name=name, texture=tex[name], sampler_type=sampler(name))
def sample(m, tex, name, where, y): e = node(m, E.MaterialExpressionTextureSampleParameter2D, -900, y, parameter_name=name, texture=tex[name], sampler_type=sampler(name)); join(m, where, e, 'UVs'); return e


def import_textures():
    folder = os.path.join(E.Paths.convert_relative_path_to_full(E.Paths.project_dir()), 'Art', 'Field'); names = sorted(f for f in os.listdir(folder) if f.endswith('.jpg')); jobs, found = [], {}
    for f in names:
        t = E.AssetImportTask(); t.filename = os.path.join(folder, f); t.destination_path = TEXTURES; t.automated = True; t.replace_existing = True; t.save = False; jobs.append(t)
    E.AssetToolsHelpers.get_asset_tools().import_asset_tasks(jobs)
    for f in names:
        n = f[:-4]; t = unreal.load_asset(f'{TEXTURES}/{n}')
        if t is None: raise RuntimeError(f'{n} did not import')
        S = E.TextureCompressionSettings; kind = S.TC_NORMALMAP if n.endswith('_Normal') else S.TC_DEFAULT if n.endswith('_BaseColor') else S.TC_BC7 if n == 'T_Field_Sky' else S.TC_MASKS; t.set_editor_property('srgb', n.endswith('_BaseColor')); t.set_editor_property('compression_settings', kind)
        if n == 'T_Field_Sky': t.set_editor_property('mip_gen_settings', E.TextureMipGenSettings.TMGS_NO_MIPMAPS); t.set_editor_property('address_y', E.TextureAddress.TA_CLAMP); t.set_editor_property('never_stream', True)
        ASSETS.save_loaded_asset(t); found[n] = t
    return found


def make_materials(tex):
    U = E.MaterialUsage; solid = (U.MATUSAGE_INSTANCED_STATIC_MESHES, U.MATUSAGE_NANITE)
    m = material('M_FieldGround', tangent_space_normal=False); w = position(m); v = node(m, E.MaterialExpressionVertexColor, -1300, 150)
    feed = {'WorldPos': w, 'Smooth': node(m, E.MaterialExpressionVertexNormalWS, -1300, 80), 'Weights': v, 'RockW': (v, 'A'), 'Extra': uv(m, 1, 300), 'Depth': node(m, E.MaterialExpressionPixelDepth, -1300, 380), 'Tide': scalar(m, 'Tide', -1.5, 450), **slopes(m, w, 520)}
    for i, n in enumerate(LAYERS):
        for j, (k, s) in enumerate((('C', 'BaseColor'), ('N', 'Normal'), ('O', 'ORH'))): feed[n + k] = held(m, tex, f'T_Ground_{n}_{s}', 700 + i * 300 + j * 100)
    e = custom(m, GROUND, feed, more={'Rough': 1, 'Occlusion': 1, 'Normal': 3}); out(e, P.MP_BASE_COLOR, 'return'); out(e, P.MP_ROUGHNESS, 'Rough'); out(e, P.MP_AMBIENT_OCCLUSION, 'Occlusion'); out(e, P.MP_NORMAL, 'Normal'); finish(m, *solid)

    m = material('M_FieldWater', tangent_space_normal=False, shading_model=E.MaterialShadingModel.MSM_SINGLE_LAYER_WATER); w = position(m); now = time(m, 100); tide = scalar(m, 'Tide', -1.5, 200); bed = uv(m, 0, 300)
    out(custom(m, WATER_LIFT, {'WorldPos': position(m, 400, True), 'Bed': bed, 'Tide': tide, 'Time': now}, y=700), P.MP_WORLD_POSITION_OFFSET)
    e = custom(m, WATER, {'WorldPos': w, 'Bed': bed, 'Tide': tide, 'Time': now, 'Depth': node(m, E.MaterialExpressionPixelDepth, -1300, 500), 'Waves': held(m, tex, 'T_Field_Water_Normal', 800), 'Foam': held(m, tex, 'T_Field_Foam', 900), **slopes(m, w, 600)}, more={'Rough': 1, 'Cover': 1, 'Normal': 3, 'Absorb': 3, 'Scatter': 3})
    out(e, P.MP_BASE_COLOR, 'return'); out(e, P.MP_ROUGHNESS, 'Rough'); out(e, P.MP_OPACITY, 'Cover'); out(e, P.MP_NORMAL, 'Normal'); o = node(m, E.MaterialExpressionSingleLayerWaterMaterialOutput, 0, 900); join(m, (e, 'Scatter'), o, 'Scattering Coefficients'); join(m, (e, 'Absorb'), o, 'Absorption Coefficients'); join(m, number(m, 0.3, 1000), o, 'PhaseG'); finish(m)

    m = material('M_FieldSky', shading_model=E.MaterialShadingModel.MSM_UNLIT, two_sided=True, is_sky=True); out(custom(m, SKY, {'WorldPos': position(m), 'Eye': node(m, E.MaterialExpressionCameraPositionWS, -1300, 100), 'Painted': held(m, tex, 'T_Field_Sky', 200), 'Gain': scalar(m, 'Gain', 1.2, 300)}), P.MP_EMISSIVE_COLOR); finish(m)

    for name, layer, weedy, lift, tiles in (('M_FieldStone', 'Stone', 1.0, 1.0, 2.0), ('M_FieldWood', 'Wood', 0.35, 1.0, 1.0)):
        m = material(name); t = uv(m, 0, 0); t.set_editor_property('u_tiling', tiles); t.set_editor_property('v_tiling', tiles); c, n, o = (sample(m, tex, f'T_Ground_{layer}_{s}', t, y) for s, y in (('BaseColor', 0), ('Normal', 250), ('ORH', 500)))
        e = custom(m, AGED, {'Base': (c, 'RGB'), 'Tone': node(m, E.MaterialExpressionVertexColor, -1300, 200), 'WorldPos': position(m, 300), 'Up': node(m, E.MaterialExpressionVertexNormalWS, -1300, 400), 'RoughIn': (o, 'G'), 'Weedy': number(m, weedy, 750), 'Lift': number(m, lift, 800)}, more={'RoughOut': 1})
        out(e, P.MP_BASE_COLOR, 'return'); out(e, P.MP_ROUGHNESS, 'RoughOut'); out(n, P.MP_NORMAL, 'RGB'); out(o, P.MP_AMBIENT_OCCLUSION, 'R'); finish(m, *solid)

    m = material('M_FieldIron'); e = custom(m, NOISE + 'float3 Q = WorldPos * 0.01; float R = smoothstep(0.44, 0.66, F.Fbm(Q.xy * 9 + Q.z * 7) * 0.7 + F.Fbm(Q.xy * 41 + Q.z * 37) * 0.3); float Dirt = smoothstep(0.2, 0.13, Tone.r) * step(Tone.b * 1.2, Tone.r), Grime = F.Fbm(Q.xy * 5 + Q.z * 6 + 3); R = max(R, Dirt); Rough = lerp(lerp(0.44, 0.66, Grime), 0.88, R); Metal = 1 - R; return lerp(lerp(float3(0.36, 0.35, 0.33) * Tone * 2 * lerp(1.1, 0.6, Grime), float3(0.13, 0.055, 0.025), R), float3(0.06, 0.045, 0.032), Dirt);', {'WorldPos': position(m), 'Tone': node(m, E.MaterialExpressionVertexColor, -1300, 200)}, more={'Rough': 1, 'Metal': 1}); out(e, P.MP_BASE_COLOR, 'return'); out(e, P.MP_ROUGHNESS, 'Rough'); out(e, P.MP_METALLIC, 'Metal'); finish(m, *solid)

    m = material('M_FieldCloth'); t = uv(m, 0, 0); w = position(m, 100, True); out(custom(m, NOISE + 'float2 W = UV * 260; float Weave = 0.86 + 0.14 * sin(W.x) * sin(W.y); return Tone * 2 * Weave * lerp(0.62, 1.1, F.Fbm(UV * 7 + WorldPos.xy * 0.003));', {'UV': t, 'WorldPos': w, 'Tone': node(m, E.MaterialExpressionVertexColor, -1300, 200)}), P.MP_BASE_COLOR); out(number(m, 0.9, 300), P.MP_ROUGHNESS); out(custom(m, FLAG_SWAY, {'UV': t, 'WorldPos': w, 'Time': time(m, 400)}, y=400), P.MP_WORLD_POSITION_OFFSET); finish(m, *solid)

    m = material('M_FieldGrass', two_sided=True, shading_model=E.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE); t = uv(m, 0, 0); w = position(m, 100, True); blade = node(m, E.MaterialExpressionComponentMask, -1100, 0, r=False, g=True, b=False, a=False); join(m, t, blade, '')
    c = custom(m, NOISE + 'return Tone * 2 * lerp(float3(0.62, 0.68, 0.5), float3(1.12, 1.0, 0.82), F.Fbm(WorldPos.xy * 0.0011)) * lerp(0.7, 1.2, Own) * 0.55;', {'Tone': node(m, E.MaterialExpressionVertexColor, -1300, 200), 'WorldPos': w, 'Own': node(m, E.MaterialExpressionPerInstanceRandom, -1300, 300)}); out(c, P.MP_BASE_COLOR)
    out(custom(m, 'return C * float3(0.95, 0.9, 0.45) * 0.8;', {'C': c}, x=-100, y=200), P.MP_SUBSURFACE_COLOR); out(number(m, 0.62, 300), P.MP_ROUGHNESS); out(number(m, 0.25, 350), P.MP_SPECULAR); out(custom(m, GRASS_SWAY, {'WorldPos': w, 'Blade': blade, 'Time': time(m, 400)}, y=400), P.MP_WORLD_POSITION_OFFSET); finish(m, *solid)


def build(force=False):
    project = E.Paths.convert_relative_path_to_full(E.Paths.project_dir()); field, code = os.path.join(project, 'Art', 'Field'), os.path.join(project, 'Source', 'Strand'); note = os.path.join(project, 'Saved', 'strand_field.json')
    def mark(*files):
        h = hashlib.md5()
        for f in files: h.update(open(f, 'rb').read())
        return h.hexdigest()
    art = sorted(os.listdir(field)); here = os.path.abspath(__file__); maker = os.path.join(code, 'StrandFieldBuild.cpp'); lie = [os.path.join(code, 'Core', f) for f in ('StrandGround.cpp', 'StrandGround.h')]
    now = dict(materials=mark(here, *(os.path.join(field, f) for f in art if f.endswith('.jpg'))), pieces=mark(maker, *(os.path.join(field, f) for f in art if f.endswith('.sprop'))), land=mark(maker, *lie), sea=mark(maker, *lie))
    try: was = json.load(open(note)) if not force else {}
    except (OSError, ValueError): was = {}
    if not ASSETS.does_asset_exist(f'{ROOT}/Field/SM_Sea') or not all(ASSETS.does_asset_exist(f'{ROOT}/{n}') for n in MATERIALS): was = {}
    due = [k for k in now if was.get(k) != now[k]]
    if not due: return
    unreal.log(f'Gullmarch Strand: making the battlefield ({", ".join(due)}). The first time takes several minutes.')
    if 'materials' in due: make_materials(import_textures())
    parts = [k for k in due if k != 'materials']
    if parts: E.SystemLibrary.execute_console_command(None, 'Strand.BuildField ' + ' '.join(parts))
    os.makedirs(os.path.dirname(note), exist_ok=True); json.dump(now, open(note, 'w')); unreal.log('Gullmarch Strand: the battlefield is ready.')
