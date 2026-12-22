"""Imports the effect sheets (Art/Textures/T_Fx_*.png) and writes the materials that StrandEffects.cpp draws with. Run by init_unreal.py.

They are made again by themselves whenever this file or a sheet changes. To force it, in the editor's Python console:
    import strand_effects; strand_effects.build(force=True)

For things placed by hand, such as standing fires and smoke columns, use M_FxStandingFire on an upright
plane, and M_FxSmokeColumn (thick, dark) or M_FxSmokeWisp (thin, grey) on one twice as tall as wide. These loop and lean to the picture's right. See standing().
"""
import hashlib
import os
import unreal

ROOT, TEXTURES = '/Game/Strand', '/Game/Strand/Textures'
LIB, ASSETS, P = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, unreal.MaterialProperty
KIND = {1: unreal.CustomMaterialOutputType.CMOT_FLOAT1, 3: unreal.CustomMaterialOutputType.CMOT_FLOAT3, 4: unreal.CustomMaterialOutputType.CMOT_FLOAT4}
SHEETS = ['T_Fx_Burst', 'T_Fx_Flame', 'T_Fx_Smoke', 'T_Fx_Drops', 'T_Fx_Column', 'T_Fx_Wisp']
MATERIALS = ['M_FxSmoke', 'M_FxFire', 'M_FxDrop', 'M_FxSpark', 'M_FxScorch', 'M_FxArrow', 'M_FxStandingFire', 'M_FxSmokeColumn', 'M_FxSmokeWisp', 'M_FxStandingSmoke']

# ---- where a card is now. The same sum as FCard::Where in Core/StrandFx.cpp: change both together. Metres until the last line.
# Spot; Vel; When: birth, life, seed; Span: size at the start, at the end, floor; Force: lift, drag, strength; Kind: tint, look
CARD = '''
float Raw = (Now - When.x) / max(When.y, 0.001), T = saturate(Raw), A = max(0, Now - When.x), Look = round(Kind.y);
float Size = lerp(Span.x, Span.y, sqrt(T)); float K = Force.y > 0.01 ? (1 - exp(-Force.y * A)) / Force.y : A;
float3 Q = Spot + Vel * K; Q.z = max(Q.z + 0.5 * Force.x * A * A, Span.z + (Look == 3 ? Size * 0.22 : 0)); if (Look == 4) Q.z += Size * 0.44;
float3 Ahead = ResolvedView.ViewForward; float Z = dot(Q * 100 - Eye, Ahead) * 0.01; bool bGone = Raw < 0 || Raw >= 1;
'''
CARD_POSITION = CARD + '''
if (bGone || Z < (Look == 3 ? 1.0 : 0.7) * max(Size, 0.4)) return -WorldPos;      // over, or so close that it would cover the screen: folded away to nothing
float3 R = ResolvedView.ViewRight, U = ResolvedView.ViewUp; float2 C = float2(UV.x * 2 - 1, 1 - UV.y * 2);
if (Look == 4 || Look >= 5) { R = normalize(float3(R.xy, 0) + 1e-5); U = normalize(float3(0, 0, 1) + U * abs(Ahead.z) * 1.2); }      // stands on the ground, leaning towards a view from above
if (frac(When.z * 37) > 0.5) C.x = -C.x; float Spin = Look == 3 ? When.z * 6.283 : Look < 3 ? (When.z - 0.5) * 1.2 : 0; C = float2(C.x * cos(Spin) - C.y * sin(Spin), C.x * sin(Spin) + C.y * cos(Spin));
return (Q + (R * C.x + U * C.y) * Size * 0.5) * 100 - WorldPos;
'''
SPARK_POSITION = CARD + '''
if (bGone || Z < 0.3) return -WorldPos; float3 V = Vel * exp(-Force.y * A) + float3(0, 0, Force.x * A); float3 Way = normalize(V + 1e-4), Side = normalize(cross(Way, Q * 100 - Eye) + 1e-4);
return (Q - V * 0.03 * UV.x + Side * (UV.y - 0.5) * max(Size, Z * 0.0018)) * 100 - WorldPos;
'''
# what the pixels need to know, worked out once for each corner
CARD_SHOW = CARD + '''
float F = Look == 3 ? 2 + T * (When.y < 0.2 ? 12 : 50) : Look == 4 ? frac(When.z + A * 0.594) * 64 : Look >= 5 ? floor(When.z * 3.99) * 16 + T * 15 : 6 + T * 57;
float In = Look == 3 ? min(1, (1 - T) * 5) : Look == 4 ? min(1, T * 6) * min(1, (1 - T) * 4) : Look >= 5 ? 1 : min(1, T * 7) * (1 - T) * (1 - T * 0.3);
return float3(F, In * (Look == 3 ? smoothstep(1.0, 2.8, Z / max(Size, 0.4)) : smoothstep(0.7, 2.2, Z / max(Size, 0.4))), Size);
'''
CARD_KIND = 'return float3(Force.z, Kind.x, Kind.y + (frac(When.z * 37) > 0.5 ? 100 : 0));'
SHEET = '''
struct FTap { float4 At(Texture2D T, SamplerState S, float2 UV, float N) { float2 G = float2(fmod(N, 8), floor(N / 8)); return T.Sample(S, (G + clamp(UV, 0.004, 0.996)) / 8); } }; FTap Tap;
float F0 = floor(Show.x + 0.001) , Mix = saturate(Show.x - F0); F0 = clamp(F0, 0, 63);
'''
SOFT = 'float Soft = saturate((Behind - Depth) / max(15, Show.z * 22) + Bias) * Show.y;'
# heat to light. The tints are EFire in Core/StrandFx.h, with the same colours: change both together. 0 cobalt (Tessarion), 1 burning wood, 2 silver-blue (Silverwing), 3 red and gold (Vermithor)
FLAME = '''
struct FFlame { float3 Of(float E, float Tint) { float A = max(0, E - 0.25), B = max(0, E - 0.7); float3 L = float3(0.02, 0.11, 1), M = float3(0.08, 0.36, 1), H = float3(0.42, 0.70, 1);
if (Tint > 2.5) { L = float3(1, 0.09, 0.012); M = float3(1, 0.40, 0.04); H = float3(1, 0.80, 0.24); } else if (Tint > 1.5) { L = float3(0.17, 0.34, 0.72); M = float3(0.52, 0.74, 1); H = float3(0.88, 0.95, 1); } else if (Tint > 0.5) { L = float3(1, 0.20, 0.025); M = float3(1, 0.50, 0.08); H = float3(1, 0.72, 0.28); }
return L * E * 1.9 + M * A * 2.4 + H * B * 1.8; } }; FFlame Flame;
'''
FIRE = SHEET + FLAME + SOFT.replace('Bias', '(Look > 3.5 ? 0.6 : 0.15)').join(['float Look = round(fmod(Kind.z + 0.25, 100) - 0.25);', '''
bool bStanding = Look > 3.5; float F1 = bStanding ? fmod(F0 + 1, 64) : min(F0 + 1, 63); float4 S;
if (bStanding) S = lerp(Tap.At(Stand, StandSampler, UV, F0), Tap.At(Stand, StandSampler, UV, F1), Mix); else S = lerp(Tap.At(Roll, RollSampler, UV, F0), Tap.At(Roll, RollSampler, UV, F1), Mix);
float E = S.r * S.r * Kind.x * Soft, Cover = saturate(S.g * (bStanding ? 0.25 : 0.7) * Soft + E * 0.8);
return float4((float3(0.05, 0.045, 0.04) * S.b * S.g * 0.6 * Soft + Flame.Of(min(1.3, E * 1.25), Kind.y) * 0.85) * Glow, Cover);
'''])
SMOKE = SHEET + 'float Look = round(fmod(Kind.z + 0.25, 100) - 0.25);' + SOFT.replace('Bias', '0.1') + '''
float4 S = lerp(Tap.At(Sheet, SheetSampler, UV, F0), Tap.At(Sheet, SheetSampler, UV, min(F0 + 1, 63)), Mix); if (Kind.z > 99) S.rb = S.br;
float Side = lerp(S.b, S.r, dot(Sun, ResolvedView.ViewRight) * 0.5 + 0.5), Cover = S.a * Kind.x * Soft;
float3 Colour = Look < 0.5 ? float3(0.05, 0.047, 0.045) : Look < 1.5 ? float3(0.38, 0.30, 0.21) : float3(0.70, 0.72, 0.74); return float4(Colour * (0.3 + 0.35 * S.g + 0.6 * Side) * Cover, Cover);
'''
COLUMN = SHEET + 'float Look = 0;' + SOFT.replace('Bias', '0.5') + '''
float4 S = lerp(Tap.At(Sheet, SheetSampler, UV, F0), Tap.At(Sheet, SheetSampler, UV, fmod(F0 + 1, 64)), Mix); float Side = lerp(S.b, S.r, dot(Sun, ResolvedView.ViewRight) * 0.5 + 0.5), Cover = S.a * Kind.x * Soft; return float4(Colour * (0.3 + 0.35 * S.g + 0.6 * Side) * Cover, Cover);
'''
DROP = SHEET + 'float Look = round(fmod(Kind.z + 0.25, 100) - 0.25);' + SOFT.replace('Bias', '0.3') + '''
float4 S = lerp(Tap.At(Sheet, SheetSampler, UV, F0), Tap.At(Sheet, SheetSampler, UV, min(F0 + 1, 63)), Mix); float Cover = S.a * Kind.x * Soft, Shine = pow(saturate(S.g * 1.25), 6);
float3 Colour = Look < 5.5 ? float3(0.085, 0.065, 0.045) : Look < 6.5 ? float3(0.42, 0.45, 0.46) : float3(0.23, 0.012, 0.008); return float4((Colour * (0.55 + (S.g - 0.5) * 0.9) * 1.4 + Shine * (Look > 5.5 ? 0.22 : 0.1)) * Cover, Cover);
'''
SPARK = FLAME + 'float X = 1 - UV.x, W = 1 - abs(UV.y * 2 - 1); return Flame.Of(0.75, Kind.y) * Glow * X * X * W * Fade;'
NOISE = '''
struct FNoise { float Hash(float2 P) { P = frac(P * float2(0.1031, 0.1030)); P += dot(P, P.yx + 33.33); return frac((P.x + P.y) * P.x); } float Value(float2 P) { float2 I = floor(P), F = frac(P); F = F * F * (3 - 2 * F); return lerp(lerp(Hash(I), Hash(I + float2(1, 0)), F.x), lerp(Hash(I + float2(0, 1)), Hash(I + 1), F.x), F.y); } float Fbm(float2 P) { return Value(P) * 0.5 + Value(P * 2.1 + 7) * 0.28 + Value(P * 4.3 + 3) * 0.14 + Value(P * 8.7) * 0.08; } };
FNoise N; float2 G = WorldPos.xy * 0.01, D = UV * 2 - 1; float A = max(0, Now - Birth), Rough = N.Fbm(G * 1.7), Fine = N.Fbm(G * 9);
float Edge = length(D) + (Rough - 0.5) * 1.1; float Last = 1 - smoothstep(Stay * 0.8, Stay, A);
'''
SCORCH_COVER = NOISE + 'if (Blood > 0.5) return smoothstep(0.62, 0.5, Edge + (Fine - 0.5) * 0.9) * min(1, A * 2) * Last * 0.88; return smoothstep(0.95, 0.3, Edge) * min(1, A * 1.6) * Last * (0.72 + 0.28 * Fine);'
SCORCH_GLOW = NOISE + FLAME + 'float Crack = smoothstep(0.09, 0.0, abs(N.Fbm(G * 3.1 + 11) - 0.5)) * smoothstep(0.8, 0.2, Edge), Heat = exp(-A * 0.28) * (0.75 + 0.25 * sin(Now * 5 + Rough * 30)); return Blood > 0.5 ? 0 : Flame.Of(0.34, Tint) * Crack * Heat * Glow * 0.5 * smoothstep(0.35, 0.7, Fine);'
STANDING_SHOW = 'return float3(frac(Offset + Now * Speed) * 64, 1, Depth0);'


def node(m, kind, x, y, **props):
    e = LIB.create_material_expression(m, kind, x, y)
    for k, v in props.items(): e.set_editor_property(k, v)
    return e


def custom(m, code, inputs, size=3, x=-400, y=0):
    slots = []
    for name in inputs:
        s = unreal.CustomInput(); s.set_editor_property('input_name', name); slots.append(s)
    e = node(m, unreal.MaterialExpressionCustom, x, y, code=code, output_type=KIND[size], inputs=slots)
    for name, source in inputs.items():
        if not LIB.connect_material_expressions(source, '', e, name): raise RuntimeError(f'{m.get_name()}: could not connect {name}')
    return e


def out(source, prop):
    if not LIB.connect_material_property(source, '', prop): raise RuntimeError(f'could not connect {prop}')


def part(m, source, rgb, y):
    e = node(m, unreal.MaterialExpressionComponentMask, 100, y, r=rgb, g=rgb, b=rgb, a=not rgb); LIB.connect_material_expressions(source, '', e, ''); return e


def material(name, **props):
    path = f'{ROOT}/{name}'
    if ASSETS.does_asset_exist(path): m = unreal.load_asset(path); LIB.delete_all_material_expressions(m)      # kept, so that whatever uses it stays joined to it
    else: m = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, ROOT, unreal.Material, unreal.MaterialFactoryNew())
    for k, v in props.items(): m.set_editor_property(k, v)
    return m


def finish(m, *usages):
    for u in usages: LIB.set_material_usage(m, u)
    LIB.recompile_material(m); ASSETS.save_loaded_asset(m)


def scalar(m, name, value, y): return node(m, unreal.MaterialExpressionScalarParameter, -1300, y, parameter_name=name, default_value=value)
def sheet(m, name, tex, y): return node(m, unreal.MaterialExpressionTextureObjectParameter, -1300, y, parameter_name=name, texture=tex, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS if tex.get_name() in SHEETS[:2] else unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
def uv(m): return node(m, unreal.MaterialExpressionTextureCoordinate, -1300, -100)


def carry(m, source, y):
    e = node(m, unreal.MaterialExpressionVertexInterpolator, -600, y); LIB.connect_material_expressions(source, '', e, ''); return e


def card(m, position):
    """Moves the card, and returns what its pixels need."""
    E = unreal; feed = {n: node(m, E.MaterialExpressionPerInstanceCustomData3Vector, -1300, 900 + i * 120, data_index=i * 3) for i, n in enumerate(['Spot', 'Vel', 'When', 'Span', 'Force', 'Kind'])}
    feed['Now'] = scalar(m, 'Now', 0.0, 1650); feed['Eye'] = node(m, E.MaterialExpressionCameraPositionWS, -1300, 1750)
    place = {**feed, 'UV': uv(m), 'WorldPos': node(m, E.MaterialExpressionWorldPosition, -1300, 1850, world_position_shader_offset=E.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)}
    out(custom(m, position, place, y=1200), P.MP_WORLD_POSITION_OFFSET)
    return {'Show': carry(m, custom(m, CARD_SHOW, feed, x=-900, y=900), 900), 'Kind': carry(m, custom(m, CARD_KIND, {k: feed[k] for k in ('Force', 'Kind', 'When')}, x=-900, y=1050), 1050)}


def depths(m): return {'Depth': node(m, unreal.MaterialExpressionPixelDepth, -1300, 500), 'Behind': node(m, unreal.MaterialExpressionSceneDepth, -1300, 600)}


def import_sheets():
    folder = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), 'Art', 'Textures'); jobs, found = [], {}
    for n in SHEETS:
        t = unreal.AssetImportTask(); t.filename = os.path.join(folder, n + '.png'); t.destination_path = TEXTURES; t.automated = True; t.replace_existing = True; t.save = False; jobs.append(t)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(jobs)
    for n in SHEETS:
        t = unreal.load_asset(f'{TEXTURES}/{n}')
        if t is None: raise RuntimeError(f'{n} did not import')
        t.set_editor_property('srgb', False); t.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_MASKS if n in SHEETS[:2] else unreal.TextureCompressionSettings.TC_BC7); t.set_editor_property('address_x', unreal.TextureAddress.TA_CLAMP); t.set_editor_property('address_y', unreal.TextureAddress.TA_CLAMP)
        ASSETS.save_loaded_asset(t); found[n] = t
    return found


def standing(m, code, tex, slot, look, speed=0.12):
    """A fire or smoke column that is placed by hand on an upright plane: scale the plane, and set Speed, Offset (0 to 1, so that neighbours differ), Strength, Tint and Glow."""
    show = custom(m, STANDING_SHOW, {'Now': node(m, unreal.MaterialExpressionTime, -1300, 700), 'Speed': scalar(m, 'Speed', speed, 760), 'Offset': scalar(m, 'Offset', 0.0, 820), 'Depth0': scalar(m, 'Softness', 2.0, 880)}, x=-900, y=800)
    kind = custom(m, f'return float3(Strength, Tint, {look});', {'Strength': scalar(m, 'Strength', 1.0, 960), 'Tint': scalar(m, 'Tint', 1.0, 1020)}, x=-900, y=950)
    return custom(m, code, {'UV': uv(m), 'Show': show, 'Kind': kind, **slot, **depths(m)}, 4)


def stamp():
    h = hashlib.md5(open(__file__, 'rb').read()); folder = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), 'Art', 'Textures')
    for n in SHEETS: h.update(open(os.path.join(folder, n + '.png'), 'rb').read())
    return h.hexdigest()


def build(force=False):
    mark = stamp(); last = f'{ROOT}/{MATERIALS[-1]}'
    if not force and all(ASSETS.does_asset_exist(f'{ROOT}/{n}') for n in MATERIALS) and ASSETS.get_metadata_tag(unreal.load_asset(last), 'StrandFx') == mark: return
    unreal.log('Gullmarch Strand: making the effect materials.'); E = unreal; tex = import_sheets(); ISM = E.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES
    glowing = dict(blend_mode=E.BlendMode.BLEND_ALPHA_COMPOSITE, shading_model=E.MaterialShadingModel.MSM_UNLIT, two_sided=True)
    lit = dict(blend_mode=E.BlendMode.BLEND_ALPHA_COMPOSITE, shading_model=E.MaterialShadingModel.MSM_DEFAULT_LIT, two_sided=True, translucency_lighting_mode=E.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)
    sun = lambda m: node(m, E.MaterialExpressionVectorParameter, -1300, 700, parameter_name='Sun', default_value=E.LinearColor(0.463, 0.871, 0.165, 0))
    fires = lambda m: {'Roll': sheet(m, 'Roll', tex['T_Fx_Burst'], 100), 'Stand': sheet(m, 'Stand', tex['T_Fx_Flame'], 250), 'Glow': scalar(m, 'Glow', 2.5, 400)}
    smokes = lambda m: {'Sheet': sheet(m, 'Sheet', tex['T_Fx_Smoke'], 100), 'Sun': sun(m)}

    def split(m, c, to): out(part(m, c, True, 0), to); out(part(m, c, False, 200), P.MP_OPACITY)
    def matt(m): out(node(m, E.MaterialExpressionConstant, 100, 350, r=1.0), P.MP_ROUGHNESS); out(node(m, E.MaterialExpressionConstant, 100, 420, r=0.0), P.MP_SPECULAR)

    m = material('M_FxFire', **glowing); info = card(m, CARD_POSITION); split(m, custom(m, FIRE, {'UV': uv(m), **info, **fires(m), **depths(m)}, 4), P.MP_EMISSIVE_COLOR); finish(m, ISM)
    m = material('M_FxSmoke', **lit); info = card(m, CARD_POSITION); split(m, custom(m, SMOKE, {'UV': uv(m), **info, **smokes(m), **depths(m)}, 4), P.MP_BASE_COLOR); matt(m); finish(m, ISM)
    m = material('M_FxDrop', **lit); info = card(m, CARD_POSITION); split(m, custom(m, DROP, {'UV': uv(m), **info, 'Sheet': sheet(m, 'Sheet', tex['T_Fx_Drops'], 100), **depths(m)}, 4), P.MP_BASE_COLOR); matt(m); finish(m, ISM)
    m = material('M_FxSpark', blend_mode=E.BlendMode.BLEND_ADDITIVE, shading_model=E.MaterialShadingModel.MSM_UNLIT, two_sided=True); info = card(m, SPARK_POSITION); fade = custom(m, 'return Show.y > 0 ? saturate(1.4 - Show.x / 45) : 1;', {'Show': info['Show']}, 1, y=300)
    out(custom(m, SPARK, {'UV': uv(m), 'Kind': info['Kind'], 'Fade': fade, 'Glow': scalar(m, 'Glow', 18.0, 400)}), P.MP_EMISSIVE_COLOR); finish(m, ISM)

    m = material('M_FxScorch', blend_mode=E.BlendMode.BLEND_TRANSLUCENT, material_domain=E.MaterialDomain.MD_DEFERRED_DECAL); feed = {'WorldPos': node(m, E.MaterialExpressionWorldPosition, -1300, 0), 'UV': uv(m), 'Now': scalar(m, 'Now', 0.0, 200), 'Birth': scalar(m, 'Birth', 0.0, 260), 'Stay': scalar(m, 'Stay', 150.0, 320), 'Blood': scalar(m, 'Blood', 0.0, 380)}
    out(custom(m, 'return Blood > 0.5 ? float3(0.075, 0.006, 0.004) : float3(0.012, 0.011, 0.010);', {'Blood': feed['Blood']}), P.MP_BASE_COLOR); out(custom(m, 'return Blood > 0.5 ? 0.25 : 0.92;', {'Blood': feed['Blood']}, 1, y=150), P.MP_ROUGHNESS)
    out(custom(m, SCORCH_COVER, feed, 1, y=300), P.MP_OPACITY); out(custom(m, SCORCH_GLOW, {**feed, 'Tint': scalar(m, 'Tint', 1.0, 440), 'Glow': scalar(m, 'Glow', 7.0, 500)}, y=450), P.MP_EMISSIVE_COLOR); finish(m)

    m = material('M_FxArrow', two_sided=True); out(custom(m, 'float K = floor(UV.x); return K < 0.5 ? float3(0.17, 0.115, 0.065) * (0.8 + 0.4 * frac(UV.y * 7)) : K < 1.5 ? float3(0.16, 0.16, 0.17) : lerp(float3(0.42, 0.39, 0.34), float3(0.1, 0.085, 0.07), step(0.55, frac(UV.y * 3)));', {'UV': uv(m)}), P.MP_BASE_COLOR); out(custom(m, 'return UV.x >= 1 && UV.x < 2 ? 0.45 : 0.85;', {'UV': uv(m)}, 1, y=200), P.MP_ROUGHNESS); out(custom(m, 'return UV.x >= 1 && UV.x < 2 ? 0.9 : 0;', {'UV': uv(m)}, 1, y=350), P.MP_METALLIC); finish(m, ISM)

    m = material('M_FxStandingFire', **glowing); split(m, standing(m, FIRE, tex, fires(m), 4, 0.594), P.MP_EMISSIVE_COLOR); finish(m, ISM)
    for name, picture, colour in (('M_FxSmokeColumn', 'T_Fx_Column', (0.05, 0.047, 0.045)), ('M_FxSmokeWisp', 'T_Fx_Wisp', (0.33, 0.33, 0.34))):
        m = material(name, **lit); split(m, standing(m, COLUMN, tex, {'Sheet': sheet(m, 'Sheet', tex[picture], 100), 'Sun': sun(m), 'Colour': node(m, E.MaterialExpressionVectorParameter, -1300, 1150, parameter_name='Colour', default_value=E.LinearColor(*colour, 0))}, 0, 0.15), P.MP_BASE_COLOR); matt(m); finish(m, ISM)
    m = material('M_FxStandingSmoke', **lit); split(m, standing(m, SMOKE, tex, smokes(m), 0), P.MP_BASE_COLOR); matt(m); ASSETS.set_metadata_tag(m, 'StrandFx', mark); finish(m, ISM)
    unreal.log('Gullmarch Strand: effect materials ready.')
