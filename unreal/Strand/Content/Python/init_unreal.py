"""Runs when the editor opens the project: imports the textures and writes the materials the battle needs, once.

To rebuild them, delete the Strand folder in the Content Browser and reopen the project, or run in the editor's Python console:
    import init_unreal; init_unreal.build(force=True)
"""
import os
from pathlib import Path
from hashlib import sha256
import strand_surfaces as detail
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
// Riders are posed by nineteen joints. A head made for a face and hair that move turns as a whole there: joint 4 is the skull.
J = lerp(J, 4.0, step(BoneColumns, J * 3.0 + 2.5));
'''
# Extra.y holds a man's height and build in sixteen steps each; see StampOf in Core/StrandFigure.h. The build widens him in the rest
# pose, away from the middle of the trunk, leg or arm it belongs to. Things that stick out, like a blade or a shield, only move along.
SKIN_POSITION = SKIN + '''
float Tall = Extra.y > 1.5 ? 1.05 : 1.0; float3 Bulk = 0;
if (Extra.y > 0.0 && Extra.y < 1.0)
{
    float Code = floor(Extra.y * 256.0), Step = floor(Code / 16.0);
    Tall = 0.905 + 0.170 * (Step + 0.5) / 16.0;
    float Wide = lerp(-0.09, 0.15, (Code - Step * 16.0 + 0.5) / 16.0), Side = Rest.x < 0.0 ? -1.0 : 1.0, Out = abs(Rest.x);
    float Arm = smoothstep(0.15, 0.27, Out - max(0.0, 1.2 - Rest.y) * 0.55), Leg = smoothstep(0.98, 0.80, Rest.y);
    float3 Down = float3(0.5652 * Side, -0.8249, 0.0), Root = float3(0.195 * Side, 1.445, 0.0);
    float3 Middle = lerp(float3(0.112 * clamp(Rest.x / 0.09, -1.0, 1.0) * Leg, Rest.y, 0.0), Root + Down * dot(Rest - Root, Down), Arm);
    float3 Off = Rest - Middle; float Belly = 1.0 + 0.7 * step(0.0, Wide) * exp(-pow((Rest.y - 1.08) / 0.13, 2.0)) * (1.0 - Arm);
    float Neck = 1.0 - smoothstep(1.46, 1.56, Rest.y) * (1.0 - Arm);
    Bulk = Off * Wide * Belly * lerp(1.0, 0.6, Arm) * Neck * min(1.0, 0.16 / max(length(Off), 0.001));
}
float4 Shape = float4(Rest + Bulk, 1);
float3 Q = K.Pose(Bones, BonesSampler, Clip.x, Size, Shape, J, W);
if (Clip.z > 0.0) Q = lerp(Q, K.Pose(Bones, BonesSampler, Clip.y, Size, Shape, J, W), Clip.z);
float3 D = (K.Turn(Q * Tall, Extra.x) - Rest) * 100.0; return float3(D.x, D.z, D.y);
'''
# The same a frame ago, for the motion vectors. A palette has last frame's poses TrailRows further down, already brought into this
# frame's place and heading. The distant crowd has no such rows (TrailRows is -1): Back says how far each man has come instead.
SKIN_TRAIL = SKIN_POSITION.replace('K.Pose(Bones, BonesSampler, Clip.x,', 'K.Pose(Bones, BonesSampler, Clip.x + max(TrailRows, 0.0),').replace(
    'return float3(D.x, D.z, D.y);', 'return float3(D.x, D.z, D.y) + (TrailRows < -0.5 ? Back : float3(0, 0, 0));')
SKIN_NORMAL = SKIN + '''
float3 Q = K.Pose(Bones, BonesSampler, Clip.x, Size, float4(N, 0), J, W);
if (Clip.z > 0.0) Q = lerp(Q, K.Pose(Bones, BonesSampler, Clip.y, Size, float4(N, 0), J, W), Clip.z);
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
FLAG_WAVE = '''
if (Part.x > .5) return float3(0,0,0);
float u=UV.x,v=UV.y;
float t=Time*3.2 + Side.y*5.93;
float gust=.76+.24*sin(Time*.93+Side.y);
float a=7.2*u-t+1.16*v;
float b=14.6*u-1.4*t+2.2*v+sin(4*v+t*.25);
float ripple=sin(a)*14+sin(b)*4.7+sin(26*u-2*t+4*v)*1.6;
float crease=sin(18*v+u*(3.1+1.9*sin(t*.3))+Side.y)*exp(-3*u);
float wave=gust*ripple*smoothstep(0,.42,u)+4.8*sin(v*17+u*6-t*.6)*u;
wave += (4.6*crease + 1.7*sin(11*v-u*9+t*.6)*cos(v*7+u*8))*smoothstep(0,.12,u);
float sag=-(11+14*(1-gust))*u*u+sin(a)*4*u;
return float3(-(9+3.8*cos(a))*u,wave,sag);
'''
# Side.z is the house of the company, as in Core/StrandHouses.h; see SHIELD_ARMS in strand_surfaces.py for its texture.
FLAG_COLOUR = '''
float house = max(1, floor(Side.z+.5));
float2 cell = (float2(fmod(house-1,4),step(4.5,house))+clamp(UV,.004,.996))*.25;
float3 C = Texture2DSample(Arms,ArmsSampler,cell).rgb;
float fibre = 1+.64*(Grain.r-.52)+.29*(Grain.b-.5);
if (Part.x > 1.5) return float3(.45,.238,.074)*fibre;
if (Part.x > .5) return float3(.123,.049,.017)*fibre;
float dirt = smoothstep(.58,1.05,UV.y + (Grain.r-.5)*.41);
float hem = min(min(UV.x,1-UV.x),min(UV.y,1-UV.y)*1.4);
float seam = 1-smoothstep(.001,.008,abs(hem-.038));
float fade = .82+.16*frac(Side.y*7.27);
float fold = sin(18*UV.y+3.1*UV.x+Side.y);
float gathered = 1-(.16+.16*fold)*exp(-3.4*UV.x);
float fray = smoothstep(.39,.65,Grain.b)*(1-smoothstep(.008,.074,hem));
C = lerp(C, dot(C,float3(.29,.59,.12))*float3(1.16,1.02,.83), .12+.34*fray+.21*dirt);
return C*fibre*fade*gathered*(1-.52*dirt)*(1-.51*seam);
'''


# The 24 faces lie in the lower left of a crowd's texture, four to a row. His mesh points at the first of them.
CROWD_FACE = '''
if (Atlas < 0.5 || ST.x >= 0.5 || ST.y < 0.5) return ST;
float Face = floor(Extra.z * 0.5 + 0.001);
Face -= 32.0 * floor(Face / 32.0);      // his house comes above that
return ST + float2((Face - 4.0 * floor(Face / 4.0)) * 0.125, floor(Face / 4.0) * 0.0625);
'''
# The same variation from man to man as M_StrandCloth, M_FirstPersonSteel and M_StrandPortrait give him close by.
# His clothes and his shield fill the upper left quarter of the crowd's texture.
CROWD_COLOUR = 'float house = Atlas > 0.5 ? floor(Extra.z / 64.0 + 0.0001) : 0.0; float2 front = ST * 2.0;' + detail.SHIELD_ARMS + '''
float3 Paint = Base;
[branch] if (house > 0.5 && front.x > 0.5 && front.x < 0.75 && front.y > 0.51 && front.y < 0.875)
    Paint = Texture2DSampleGrad(Houses, HousesSampler, arms, armsX, armsY).rgb;
float Hurt = Atlas < 0.5 ? Extra.z : Extra.z - 2.0 * floor(Extra.z * 0.5 + 0.001);
float V = Extra.y == 0.0 ? 1.0 : Extra.y > 1.5 ? 1.18 : 0.78 + 0.4 * frac(Extra.y * 91.7);
float3 Tint = V * lerp(float3(1, 1, 1), float3(1.06, 1, 0.92), frac(Extra.y * 37.3));
if (Atlas > 0.5)
{
    float3 Cloth = lerp(0.71, 1.18, frac(Extra.y * 91.7)) * lerp(float3(0.88, 0.99, 1.13), float3(1.09, 0.97, 0.81), frac(Extra.y * 37.3));
    float3 Metal = lerp(float3(0.74, 0.78, 0.82), float3(1.30, 1.29, 1.24), frac(Extra.y * 27.19 + 0.22));
    float3 Skin = 0.86 * lerp(float3(0.78, 0.77, 0.76), float3(1.07, 1.06, 1.05), frac(Extra.y * 43.9));
    // Haze and shade turn a distant army into one dark mass, so dyed cloth gains some light and strength with distance.
    float Far = smoothstep(3500.0, 11000.0, Depth);
    float Dyed = saturate((max(Paint.r, max(Paint.g, Paint.b)) - min(Paint.r, min(Paint.g, Paint.b))) / (max(Paint.r, max(Paint.g, Paint.b)) + 0.001) * 2.0 - 0.7);
    Cloth *= 1.0 + Far * (0.45 + 0.75 * Dyed);
    Tint = ST.y < 0.5 ? (ST.x < 0.5 ? Cloth : Metal) : (ST.x < 0.5 ? Skin : lerp(Cloth, Metal, 0.5 - 0.4 * Far * Dyed));
}
return Paint * Tint + Hurt * float3(0.25, 0.02, 0.01);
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


SURFACES = ROOT + '/Surfaces/Materials'
FIELD_MAPS = ROOT + '/Surfaces/Field'
NEAR = ('M_SaddleScales', 'M_FirstPersonSteel', 'M_StrandPortrait', 'M_StrandCloth', 'M_FirstPersonSteelFade', 'M_StrandClothFade')


def material(name, **props):
    folder = SURFACES if name in NEAR or name.startswith('M_Field') else ROOT
    m = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())
    if not m:
        raise RuntimeError(f'Could not create {folder}/{name}')
    for k, v in props.items(): m.set_editor_property(k, v)
    return m


def finish(m, *usages):
    for u in usages: LIB.set_material_usage(m, u)
    LIB.recompile_material(m); ASSETS.save_loaded_asset(m)


def per_instance(m, first, y): return node(m, unreal.MaterialExpressionPerInstanceCustomData3Vector, -900, y, data_index=first)
def uv(m, i, y): return node(m, unreal.MaterialExpressionTextureCoordinate, -900, y, coordinate_index=i)
def texture(m, name, default, kind, y): return node(m, unreal.MaterialExpressionTextureSampleParameter2D, -900, y, parameter_name=name, texture=default, sampler_type=kind)


def import_textures(refresh_dragons=False):
    folder = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), 'Art', 'Textures'); jobs = []
    files = sorted(os.listdir(folder))
    if refresh_dragons:
        # Existing projects already have the materials. Refresh just the rebaked dragon maps.
        dest = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()), 'Strand', 'Textures')
        def stale(f):
            asset = os.path.join(dest, os.path.splitext(f)[0] + '.uasset')
            return not os.path.isfile(asset) or os.path.getmtime(asset) < os.path.getmtime(os.path.join(folder, f))
        files = [f for f in files if f.startswith(('T_Pale_', 'T_Rust_', 'T_Close_', 'T_Face', 'T_SurfaceDetail', 'T_Wardens', 'T_Levy', 'T_HouseArms', 'T_Hero')) and stale(f)]
        if not files: return {}
        unreal.log(f'Refreshing {len(files)} mount and close-up textures')
    for f in files:
        t = unreal.AssetImportTask(); t.filename = os.path.join(folder, f); t.destination_path = ROOT + '/Textures'; t.automated = True; t.replace_existing = True; t.save = False; jobs.append(t)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(jobs); found = {}
    for f in files:
        name = os.path.splitext(f)[0]; t = unreal.load_asset(f'{ROOT}/Textures/{name}')
        if t is None: raise RuntimeError(f'{name} did not import')
        if name.endswith('_Normal'): t.set_editor_property('srgb', False); t.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_NORMALMAP)
        elif name.endswith('_ORM'): t.set_editor_property('srgb', False); t.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_MASKS)
        if name == 'T_SurfaceDetail':
            t.set_editor_property('srgb', False)
            t.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_BC7)
        if name.startswith(('T_Close_', 'T_Face', 'T_SurfaceDetail', 'T_HouseArms', 'T_Hero')) or '_Scutes_' in name:
            t.set_editor_property('never_stream', True)
        ASSETS.save_loaded_asset(t); found[name] = t
    return found


def surface(m, tex, smooth, orm=True, tint=None, at=None):
    """Base colour, bump and packed occlusion, roughness and metal."""
    S = unreal.MaterialSamplerType; base = texture(m, 'BaseColor', tex['T_Wardens_BaseColor'], S.SAMPLERTYPE_COLOR, 0); bump = texture(m, 'Normal', tex['T_Wardens_Normal'], S.SAMPLERTYPE_NORMAL, 300); maps = [base, bump]
    where = node(m, unreal.MaterialExpressionWorldPosition, -900, 520); out(custom(m, BUMP, {'Smooth': smooth, 'WorldPos': where, 'UV': uv(m, 0, 620), 'Map': (bump, 'RGB')}, y=300), P.MP_NORMAL)
    colour = custom(m, tint[0], {'Base': (base, 'RGB'), **tint[1]}, y=0) if tint else None; out(colour or base, P.MP_BASE_COLOR, '' if colour else 'RGB')
    if orm: pack = texture(m, 'ORM', tex['T_Wardens_ORM'], S.SAMPLERTYPE_MASKS, 900); maps.append(pack); out(pack, P.MP_AMBIENT_OCCLUSION, 'R'); out(pack, P.MP_ROUGHNESS, 'G'); out(pack, P.MP_METALLIC, 'B')
    else: out(node(m, unreal.MaterialExpressionConstant, -400, 900, r=0.62), P.MP_ROUGHNESS)
    for t in maps if at else (): LIB.connect_material_expressions(at, '', t, 'UVs')
    return base


def material_grain(m):
    return node(m, unreal.MaterialExpressionTextureObjectParameter, -1500, 960,
                parameter_name='SurfaceDetail', texture=unreal.load_asset(ROOT+'/Textures/T_SurfaceDetail'),
                sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)


def house_arms(m, y):
    return node(m, unreal.MaterialExpressionTextureObjectParameter, -1500, y, parameter_name='HouseArms',
                texture=unreal.load_asset(ROOT+'/Textures/T_HouseArms'), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)


def near_surface(m, name, extra, where, normal, channels):
    st, a, b = uv(m,0,400), uv(m,1,480), uv(m,2,560)
    grain = custom(m, detail.GRAIN, {'Grain':material_grain(m), 'Extra':extra, 'A':a, 'B':b,
                   'C':uv(m,3,640), 'Depth':node(m,unreal.MaterialExpressionPixelDepth,-1050,800)}, x=-760)
    view = node(m, unreal.MaterialExpressionCameraVectorWS, -900, 1100)
    inputs = {**channels, 'ST':st, 'G':grain, 'A':a, 'B':b, 'N':normal, 'View':view}
    # the seventh per-soldier number: how far he has faded in, from 0 to 1
    fade = node(m, unreal.MaterialExpressionPerInstanceCustomData, -900, 1750, data_index=6)
    if name == 'M_StrandPortrait':
        # The playable people have no helmet, so no shade of one falls on their faces.
        inputs['Helmet'] = node(m, unreal.MaterialExpressionScalarParameter, -900, 1240, parameter_name='Helmet', default_value=1.0)
        inputs['HeroLook'] = node(m, unreal.MaterialExpressionScalarParameter, -900, 1320, parameter_name='HeroLook', default_value=0.0)
        # The red channel of light travels furthest through skin, so the edge of a shadow on it turns warm.
        out(custom(m,detail.PORTRAIT,inputs),P.MP_BASE_COLOR)
        out(custom(m,detail.PORTRAIT_ROUGH,inputs,FLOAT1,y=730),P.MP_ROUGHNESS)
        out(custom(m,detail.PORTRAIT_SPECULAR,inputs,FLOAT1,y=790),P.MP_SPECULAR)
        out(custom(m,detail.PORTRAIT_WRAP,inputs,y=850),P.MP_EMISSIVE_COLOR)
        out(custom(m,detail.PORTRAIT_SCATTER,inputs,y=1000),P.MP_SUBSURFACE_COLOR)
        out(custom(m,detail.PORTRAIT_THICKNESS,inputs,FLOAT1,y=1060),P.MP_OPACITY)
        pores = custom(m,detail.PORTRAIT_HEIGHT,inputs,FLOAT1,y=470)
        out(custom(m,detail.RELIEF,{'Pos':where,'N':normal,'Height':pores},y=560),P.MP_NORMAL)
        out(custom(m,detail.DITHER+detail.STRANDS,{'Pack':channels['Pack'],'Fade':fade,'ST':st},FLOAT1,y=1120),P.MP_OPACITY_MASK)
        return
    if name.endswith('Fade'):
        out(custom(m,detail.DITHER+'return Fade > dither ? 1 : 0;',{'Fade':fade},FLOAT1,y=1120),P.MP_OPACITY_MASK)
        name = name[:-4]
    if name == 'M_StrandCloth':
        weave = custom(m,detail.WEAVE,{'A':a,'B':b},FLOAT1,x=-720,y=530)
        fabric = {**inputs,'Weave':weave}
        out(custom(m,detail.CLOTH,{**fabric,'Arms':house_arms(m,1240),'Clip':per_instance(m,0,1320)}),P.MP_BASE_COLOR)
        out(custom(m,detail.CLOTH_ROUGH,fabric,FLOAT1,y=730),P.MP_ROUGHNESS)
        height = custom(m,detail.CLOTH_HEIGHT,fabric,FLOAT1,y=470)
    else:
        out(custom(m,detail.COLOUR,inputs),P.MP_BASE_COLOR)
        out(custom(m,detail.BOUNCE,inputs,y=850),P.MP_EMISSIVE_COLOR)
        out(custom(m,detail.ROUGHNESS,inputs,FLOAT1,y=730),P.MP_ROUGHNESS)
        height = custom(m,detail.HEIGHT,inputs,FLOAT1,y=470)
    out(custom(m,detail.RELIEF,{'Pos':where,'N':normal,'Height':height},y=560),P.MP_NORMAL)


def close_surface(m, tex, smooth, extra, mount):
    # World-position derivatives follow the deformed mesh. Lay out fine relief
    # in bind space so the painted scales stay attached through every pose.
    S = unreal.MaterialSamplerType
    base = texture(m, 'BaseColor', tex['T_Wardens_BaseColor'], S.SAMPLERTYPE_COLOR, 0)
    bump = texture(m, 'Normal', tex['T_Wardens_Normal'], S.SAMPLERTYPE_NORMAL, 300)
    pack = texture(m, 'ORM', tex['T_Wardens_ORM'], S.SAMPLERTYPE_MASKS, 900)
    where = node(m, unreal.MaterialExpressionWorldPosition, -900, 520)
    normal = custom(m,BUMP,{'Smooth':smooth,'WorldPos':where,'UV':uv(m,0,620),'Map':(bump,'RGB')},y=300)
    out(pack,P.MP_AMBIENT_OCCLUSION,'R')
    if m.get_name() != 'M_StrandPortrait': out(pack,P.MP_METALLIC,'B')      # heads keep the shape of their hair cards there
    channels = {'Base':(base,'RGB'),'Pack':(pack,'RGB'),'Extra':extra}
    if not mount:
        near_surface(m, m.get_name(), extra, where, normal, channels)
        return
    scales = node(m, unreal.MaterialExpressionTextureObjectParameter,-1440,650,
                  parameter_name='Scutes',texture=unreal.load_asset(ROOT+'/Textures/T_Pale_Scutes_ORM'),
                  sampler_type=S.SAMPLERTYPE_MASKS)
    bind = uv(m,1,1140)
    relief = custom(m, '''
        float3 P = float3(A,B.x);
        float3 W = abs(float3(B.y,C));
        W *= W; W *= W; W /= max(1e-5,dot(W,1));
        float close = 1-smoothstep(490,1750,Depth);
        float neck = 1-smoothstep(1.5,4.0,abs(P.x));
        // The separate head scan already carries fine detail around the eye and teeth.
        float head = smoothstep(5.35,6.35,P.z/(1+.178*Extra.z));
        float socket = smoothstep(.025,.058,length(ST-float2(.264,.61)));
        float mask = close*neck*smoothstep(1.15,2.5,P.z)*lerp(1,.43*socket,head);
        float3 R = Texture2DSample(Scales,ScalesSampler,P.zy*.72).rgb*W.x
                 + Texture2DSample(Scales,ScalesSampler,P.xz*.72).rgb*W.y
                 + Texture2DSample(Scales,ScalesSampler,P.xy*.72).rgb*W.z;
        // Small scales between the scutes, flattened over their crests.
        float2 pores = float2(P.x+.47*P.y,P.z-.73*P.y)*2.54;
        float3 under = Texture2DSample(Scales,ScalesSampler,pores).rgb-float3(.5,.525,.5);
        float3 fine = under*(1-smoothstep(.41,.62,R.x))*(1-smoothstep(310,840,Depth));
        return (R-float3(.5,.525,.5)+fine*float3(.34,.49,.81))*mask;
        ''',{'A':bind,'B':uv(m,2,1180),'C':uv(m,3,1220),'ST':uv(m,0,1280),'Extra':extra,'Scales':scales,
             'Depth':node(m,unreal.MaterialExpressionPixelDepth,-1320,1100)},y=660)
    # A fan of vessels diverges from the carpus. Use bind coordinates for
    # attachment, screen derivatives to filter capillaries in a long shot.
    membrane = custom(m, '''
        float2 p=float2(abs(Bind.x),B.x)/(1+.178*Extra.z);
        float web=smoothstep(2.4,6.,p.x);
        float2 ray=p-float2(9.6,5.65);
        float r=length(ray);
        float a=atan2(ray.x, -ray.y+.001);
        float2 q=p*.42;
        float grain=Texture2DSample(Scales,ScalesSampler,q).g-.5;
        float path=a*5.7 + .064*sin(2.1*r+4*a) + .11*grain;
        float aa=max(.002,fwidth(path));
        float d=abs(frac(path+.5)-.5);
        float trunk=(1-smoothstep(.008,.022+aa,d))*(1-smoothstep(.025,.14,aa));
        float branch=path*3.6 + r*.59 + .38*grain;
        float b=fwidth(branch);
        float fine=(1-smoothstep(.009,.031+b,abs(frac(branch+.5)-.5)))*(1-smoothstep(.03,.2,b));
        float veins=web*smoothstep(.6,2.,r)*saturate(trunk+.43*fine);
        float margin=smoothstep(16.5,22.,p.x+.83*sin(p.y*1.65)+grain);
        float thin=web*smoothstep(1.,6.,r)*(1-.8*margin)*(1-.8*veins);
        return float3(veins,thin,margin);
        ''',{'Bind':bind,'B':uv(m,2,1180),'Scales':scales,'Extra':extra},y=1360)
    height = custom(m, 'return 1.07*R.x+.018*Film.x;', {'R':relief,'Film':membrane}, FLOAT1, y=445)
    out(custom(m,detail.RELIEF,{'Pos':where,'N':normal,'Height':height},y=490),P.MP_NORMAL)
    out(custom(m, '''
        float web = smoothstep(1.65,5.1,abs(Bind.x));
        float3 tint = lerp(float3(.83,.69,.59),float3(1.36,.75,.57),Extra.z);
        float ridge = smoothstep(.01,.19,R.x) * saturate(1-R.z*3);
        float joint = smoothstep(.026,.22,-R.y);
        float3 pigment = lerp(float3(.77,.87,.89),float3(.88,.68,.49),Extra.z);
        float3 skin = Base*lerp(float3(1,1,1),pigment,joint);
        skin += ridge*Base*float3(.17,.13,.08);
        float3 vessels = lerp(float3(1,1,1),float3(.62,.33,.26),Film.x);
        float3 edge = lerp(float3(1,1,1),float3(.37,.31,.29),Film.z);
        return skin*vessels*edge*lerp(float3(1,1,1),tint,web)*clamp(1+R.y*2.53,.28,1.49);
        ''', {**channels,'Bind':bind,'R':relief,'Film':membrane}),P.MP_BASE_COLOR)
    out(custom(m,'return clamp(Pack.g+R.z*.53-.118*smoothstep(.008,.17,R.x),.24,.94);',
               {'R':relief,'Pack':(pack,'RGB')},FLOAT1,y=900),P.MP_ROUGHNESS)
    out(custom(m,'''
        float head = smoothstep(5.35,6.35,B.x/(1+.178*Extra.z));
        float iris = head*(1-smoothstep(.007,.024,length(ST-float2(.264,.61))));
        float3 bounce = (Base*.048+sqrt(max(Base,0))*lerp(.082,.047,head));
        return bounce*clamp(1+R.y*2.65,.36,1.7)*lerp(.42,1.,Pack.r)+iris*Base*float3(1.4,.81,.36);
        ''', {**channels,'R':relief,'B':uv(m,2,1300),'ST':uv(m,0,1410)},y=970),P.MP_EMISSIVE_COLOR)
    out(custom(m, '''
        float web = smoothstep(1.65,5.1,abs(Bind.x));
        float3 glow=lerp(float3(1.65,.86,.46),float3(2.65,.94,.41),Extra.z);
        return saturate(web*Base*glow*(.38+1.16*Film.y));
        ''', {'Base':(base,'RGB'),'Bind':bind,'Extra':extra,'Film':membrane}, y=1150),P.MP_SUBSURFACE_COLOR)


def skinned(name, tex, wing, mount=False, close=False):
    m = material(name, tangent_space_normal=False, two_sided=wing or mount)
    if wing: m.set_editor_property('shading_model', unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    if name.endswith('Fade') or name == 'M_StrandPortrait': m.set_editor_property('blend_mode', unreal.BlendMode.BLEND_MASKED)
    if name == 'M_StrandPortrait':
        m.set_editor_property('two_sided', True)
        m.set_editor_property('shading_model', unreal.MaterialShadingModel.MSM_PREINTEGRATED_SKIN)
    bones = node(m, unreal.MaterialExpressionTextureObjectParameter, -900, 1300, parameter_name='Bones', texture=tex['T_Wardens_ORM'], sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    clip, extra = per_instance(m, 0, 1500), per_instance(m, 3, 1650)
    feed = {'Bones': bones, 'Clip': clip, 'Extra': extra, 'BoneColumns': node(m, unreal.MaterialExpressionScalarParameter, -900, 1800, parameter_name='BoneColumns', default_value=51.0), 'BoneRows': node(m, unreal.MaterialExpressionScalarParameter, -900, 1900, parameter_name='BoneRows', default_value=300.0)}
    for i in range(1, 8): feed[f'UV{i}'] = uv(m, i, 1900 + i * 100)
    world = lambda e: _to_world(m, e)
    if mount:
        m.set_editor_property('shading_model', unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
        # Extra.x is jaw opening, Extra.y is the offset to the matching open-jaw row.
        # The same phase runs through a breath, glide, wingbeat or dive.
        def pose(value, trail=''):
            return SKIN.replace('> 0.004', '> 0.0') + """
float4 V = float4(""" + value + """);
float3 A = K.Pose(Bones, BonesSampler, Clip.x""" + trail + """, Size, V, J, W);
float3 B = K.Pose(Bones, BonesSampler, Clip.y""" + trail + """, Size, V, J, W);
if (Extra.x > .001) {
    A = lerp(A, K.Pose(Bones, BonesSampler, Clip.x + Extra.y, Size, V, J, W), Extra.x);
    B = lerp(B, K.Pose(Bones, BonesSampler, Clip.y + Extra.y, Size, V, J, W), Extra.x);
}
float3 Q = lerp(A,B,Clip.z);
"""
        position = pose('Rest, 1') + 'return (Q.xzy - Rest.xzy) * 100.0;'
        direction = pose('N, 0') + 'return normalize(Q.xzy + 1e-6);'
        # A living dragon's texture holds the last frame's skeleton TrailRows further down. It is turned with the place the whole
        # component had then: each of these meshes is a component of its own, with its one instance at rest inside it.
        before = custom(m, pose('Rest, 1', ' + TrailRows') + 'return (Q.xzy - Rest.xzy) * 100.0;',
                        {**feed, 'TrailRows': node(m, unreal.MaterialExpressionScalarParameter, -900, 2000, parameter_name='TrailRows', default_value=0.0)}, y=1450)
        out(moving(m, world(custom(m, position, feed, y=1300)), _to_world(m, before, unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL)), P.MP_WORLD_POSITION_OFFSET)
        smooth = node(m, unreal.MaterialExpressionVertexInterpolator, 0, 1600)
        LIB.connect_material_expressions(world(custom(m, direction, feed, y=1600)), '', smooth, '')
        close_surface(m,tex,smooth,extra,True)
        finish(m, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
        return
    trail = {**feed, 'Back': per_instance(m, 6, 1350), 'TrailRows': node(m, unreal.MaterialExpressionScalarParameter, -900, 2000, parameter_name='TrailRows', default_value=0.0)}
    out(moving(m, world(custom(m, SKIN_POSITION, feed, y=1300)), world(custom(m, SKIN_TRAIL, trail, y=1450))), P.MP_WORLD_POSITION_OFFSET)
    smooth = node(m, unreal.MaterialExpressionVertexInterpolator, 0, 1600); LIB.connect_material_expressions(world(custom(m, SKIN_NORMAL, feed, y=1600)), '', smooth, '')
    if close:
        close_surface(m,tex,smooth,extra,False)
        finish(m, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
        return
    # Extra.y is the soldier's seed (2 for the player), Extra.z how badly they have just been hurt
    if wing: base = surface(m, tex, smooth, orm=False, tint=('float V = Extra.y == 0.0 ? 1.0 : Extra.y > 1.5 ? 1.18 : 0.78 + 0.4 * frac(Extra.y * 91.7); return Base * V * lerp(float3(1, 1, 1), float3(1.06, 1, 0.92), frac(Extra.y * 37.3)) + Extra.z * float3(0.25, 0.02, 0.01);', {'Extra': extra}))
    else:
        # Atlas is 1 for crowds with a texture from tools/faces/crowd.py; Extra.z then holds twice the number of his face as well.
        atlas, st = node(m, unreal.MaterialExpressionScalarParameter, -1300, 100, parameter_name='Atlas', default_value=0.0), uv(m, 0, 60)
        at = custom(m, CROWD_FACE, {'ST': st, 'Extra': extra, 'Atlas': atlas}, unreal.CustomMaterialOutputType.CMOT_FLOAT2, x=-1150)
        base = surface(m, tex, smooth, tint=(CROWD_COLOUR, {'Extra': extra, 'ST': st, 'Atlas': atlas, 'Houses': house_arms(m, 260), 'Depth': node(m, unreal.MaterialExpressionPixelDepth, -1300, 200)}), at=at)
    if wing: out(custom(m, 'return Base * float3(1.0, 0.62, 0.4) * 0.8;', {'Base': (base, 'RGB')}, y=1100), P.MP_SUBSURFACE_COLOR)
    finish(m, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)


def moving(m, now, before):
    """The offset of this frame, and that of the last one when Unreal asks how fast a thing moves. Skinning by offset is invisible to
    Unreal's own bookkeeping, and temporal upscaling smears whatever it believes to stand still."""
    e = node(m, unreal.MaterialExpressionPreviousFrameSwitch, 100, 1350)
    for source, names in ((now, ('CurrentFrame', 'Current Frame')), (before, ('PreviousFrame', 'Previous Frame'))):
        if not any(LIB.connect_material_expressions(source, '', e, name) for name in names):
            unreal.log_error(f'{m.get_name()}: no motion vectors, could not connect {names[0]}')
            return now
    return e


def _to_world(m, source, space=None):
    # The game loads this module too. Material editing enums exist only in the editor.
    if space is None: space = unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE
    t = node(m, unreal.MaterialExpressionTransform, -100, 1400, transform_source_type=space, transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    LIB.connect_material_expressions(source, '', t, ''); return t


def build_standards(force=False):
    path = SURFACES + '/M_FieldStandard'
    version = sha256((FLAG_WAVE+FLAG_COLOUR).encode()).hexdigest()
    if ASSETS.does_asset_exist(path):
        if not force and ASSETS.get_metadata_tag(unreal.load_asset(path),'StrandStandard') == version:
            return
        ASSETS.delete_asset(path)
    m = material('M_FieldStandard', two_sided=True, tangent_space_normal=False,
                 shading_model=unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    st, side, part = uv(m,0,0), per_instance(m,0,100), uv(m,4,180)
    grain = custom(m,'return Texture2DSample(Tile,TileSampler,ST*float2(2.4,3.2)).rgb;',
                   {'Tile':material_grain(m),'ST':st},x=-680,y=-200)
    dye = custom(m,FLAG_COLOUR,{'UV':st,'Side':side,'Part':part,'Grain':grain,'Arms':house_arms(m,-420)})
    out(dye,P.MP_BASE_COLOR)
    out(custom(m,'return Part.x < .5 ? Dye*.39 : float3(0,0,0);',
               {'Dye':dye,'Part':part},y=230),P.MP_SUBSURFACE_COLOR)
    out(custom(m,'return Part.x > 1.5 ? .34 : .81;',{'Part':part},FLOAT1,y=370),P.MP_ROUGHNESS)
    out(custom(m,'return Part.x > 1.5 ? .8 : 0;',{'Part':part},FLOAT1,y=480),P.MP_METALLIC)
    wave = custom(m,FLAG_WAVE,{'UV':st,'Side':side,'Part':part,
                  'Time':node(m,unreal.MaterialExpressionTime,-900,400)},y=640)
    out(_to_world(m,wave),P.MP_WORLD_POSITION_OFFSET)
    # Orient the fabric to the deformed triangles for highlights on both sides.
    out(custom(m,'''float3 n = normalize(cross(ddy(Pos),ddx(Pos))+1e-8);
        return Part.x > .5 ? Smooth : n*sign(dot(n,Smooth));''',
        {'Pos':node(m,unreal.MaterialExpressionWorldPosition,-900,790),'Part':part,
         'Smooth':node(m,unreal.MaterialExpressionVertexNormalWS,-900,940)},y=870),P.MP_NORMAL)
    ASSETS.set_metadata_tag(m,'StrandStandard',version)
    finish(m,unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)


def build_near(tex, force):
    # Only regenerate the affected graphs when shaders change in an existing checkout.
    version = sha256(Path(__file__).read_bytes()+Path(detail.__file__).read_bytes()).hexdigest()
    for name in NEAR:
        path = SURFACES + '/' + name
        if ASSETS.does_asset_exist(path):
            if not force and ASSETS.get_metadata_tag(unreal.load_asset(path), 'StrandSurface') == version:
                continue
            ASSETS.delete_asset(path)
        mount = name == 'M_SaddleScales'
        skinned(name, tex, False, mount=mount, close=not mount)
        result = unreal.load_asset(path)
        ASSETS.set_metadata_tag(result, 'StrandSurface', version)
        ASSETS.save_loaded_asset(result)


def build_crowd(tex, force):
    # As build_near: an existing checkout picks up a changed shader by itself.
    version = sha256(Path(__file__).read_bytes()).hexdigest()
    for name, wing in (('M_StrandSkinned', False), ('M_StrandWing', True)):
        path = f'{ROOT}/{name}'
        if ASSETS.does_asset_exist(path):
            if not force and ASSETS.get_metadata_tag(unreal.load_asset(path), 'StrandSurface') == version: continue
            ASSETS.delete_asset(path)
        skinned(name, tex, wing)
        result = unreal.load_asset(path)
        ASSETS.set_metadata_tag(result, 'StrandSurface', version)
        ASSETS.save_loaded_asset(result)


def build(force=False):
    names = ['M_StrandSkinned', 'M_StrandWing', 'M_StrandProp', 'M_StrandGround', 'M_StrandWater', 'M_StrandPuff', 'M_StrandShaft']
    if not force and all(ASSETS.does_asset_exist(f'{ROOT}/{n}') for n in names):
        prop = unreal.load_asset(ROOT + '/M_StrandProp')
        if not prop.get_editor_property('used_with_instanced_static_meshes'):
            finish(prop, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
        import_textures(refresh_dragons=True)
        build_standards(force)
        tex = {'T_Wardens_' + suffix: unreal.load_asset(ROOT + '/Textures/T_Wardens_' + suffix)
               for suffix in ('BaseColor','Normal','ORM')}
        build_crowd(tex, force)
        build_near(tex, force)
        return
    for n in names:
        if ASSETS.does_asset_exist(f'{ROOT}/{n}'): ASSETS.delete_asset(f'{ROOT}/{n}')
    unreal.log('Tumbleton: making textures and materials. This takes a few minutes the first time.')
    tex = import_textures(); ISM = unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES; E = unreal
    build_crowd(tex, force)
    build_near(tex, force)

    m = material('M_StrandProp', tangent_space_normal=False); surface(m, tex, node(m, E.MaterialExpressionVertexNormalWS, -900, 420), tint=('return Base * Shade;', {'Shade': (node(m, E.MaterialExpressionVertexColor, -900, 180), '')})); finish(m, ISM)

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

    build_standards(force)

    m = material('M_StrandShaft'); out(node(m, E.MaterialExpressionConstant3Vector, -400, 0, constant=E.LinearColor(0.12, 0.08, 0.045, 1)), P.MP_BASE_COLOR); finish(m, ISM)
    unreal.log('Tumbleton: ready. Press Play.')


try:
    if unreal.is_editor() and 'StrandSceneryOnly' in unreal.SystemLibrary.get_command_line():
        # Unattended environment rebuilds must leave mounts, characters and audio alone.
        import strand_field; strand_field.build(globals())
        import strand_clouds; strand_clouds.build(globals())
        import strand_town; strand_town.build(globals())
    elif unreal.is_editor():      # the running game loads this file too, and has nothing to make
        build()
        import strand_cast_parts; strand_cast_parts.build()
        import strand_field; strand_field.build(globals())
        import strand_crossing; strand_crossing.build(globals())
        import strand_clouds; strand_clouds.build(globals())
        import strand_town; strand_town.build(globals())
        import strand_effects; strand_effects.build()
        import strand_horse; strand_horse.build(globals())
        import strand_sound; strand_sound.build()
except Exception as problem:      # the editor must still open, so that the message can be read
    unreal.log_error(f'Tumbleton set-up failed: {problem}')
