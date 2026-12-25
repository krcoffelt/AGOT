"""Writes the cloud's two materials. Called at the end of init_unreal.py; they are made again only when this file changes.

M_CloudLayer looks along each line of sight and lays the cloud over the picture, before depth of field, so that the engine's own smoothing cleans up its grain.
M_CloudShade lets broad pools of sunlight through to the ground.
The shape is CloudAt in Core/StrandCloud.cpp, word for word: change both together. tools/clouds/preview.py draws this same code without Unreal and compares the two.
"""
import hashlib

ROOT = '/Game/Strand'
NAMES = ('M_CloudLayer', 'M_CloudShade')
# Metres, y up. NOISE3(P) reads the noise from Core/StrandCloud: billows in r, fine billows in g.
SHAPE = '''
struct FCloud
{
    float Base, Top, Now;
    float At(float3 P, float Extra, bool bFine)
    {
        float High = (P.y - Base) / (Top - Base); if (High <= 0.0 || High >= 1.0) return 0.0;
        float X = P.x - Now * 4.0, Z = P.z - Now * 1.2;
        float Cover = min(1.0, 0.66 + Extra + 0.34 * sin(X * 0.0061 + 1.3 * sin(Z * 0.0043)) * sin(Z * 0.0071 + 1.1 * sin(X * 0.0037)));
        float Head = 0.5 + 0.5 * saturate(Cover), Shape = smoothstep(0.0, 0.14, High) * (1.0 - smoothstep(Head * 0.6, Head, High));
        float3 W = float3(X, P.y, Z); float Body = saturate((NOISE3(W / 420.0).r * Shape - (1.0 - Cover) * 0.72) / 0.34); if (Body <= 0.0) return 0.0;
        float Fine = bFine ? NOISE3(W / 95.0).g : 0.6; return saturate((Body - (1.0 - Fine) * 0.5 * (1.0 - 0.5 * Body)) * 1.5) * (1.0 - 0.75 * (1.0 - smoothstep(0.35, 0.85, Fine)) * (1.0 - smoothstep(0.4, 0.7, High)));
    }
};
'''
# In: Eye, Dir, Far (metres to what stands there), Sun (towards it), Above, Grain (0 to 1, different at each pixel and frame), Count, Time, Thick, Wake0 to 2 (dragons: place and half length).
# Out: x sunlight scattered this way, y how much is covered, z daylight scattered this way.
MARCH = '''
FCloud C; C.Base = Layer.x; C.Top = Layer.y; C.Now = Time;
float2 Span = float2(0.0, 0.0); float Up = abs(Dir.y) < 0.0005 ? 0.0005 : Dir.y; float A = (C.Base - Eye.y) / Up, B = (C.Top - Eye.y) / Up; Span = float2(max(0.0, min(A, B)), min(max(A, B), Far)); if (Span.x >= Span.y || Span.x > 24000.0) return float3(0.0, 0.0, 0.0);
float Long = min(Span.y - Span.x, 2600.0 + Span.x * 0.5), K = log(1.0 + Long / (Span.x + 45.0)), Q = max(exp(K) - 1.0, 0.00001);      // short steps near the eye, long ones far off
float Clear = 1.0, Lit = 0.0, Day = 0.0, Cos = dot(Dir, Sun), Last = 0.0; float Glow = lerp(0.8, (1.0 - 0.42) / pow(1.0 + 0.42 - 1.3 * Cos, 1.5), 0.6);
for (int I = 0; I < int(Count); I++)
{
    float T = Long * (exp(K * (float(I) + Grain) / Count) - 1.0) / Q, Next = Long * (exp(K * (float(I) + 1.0) / Count) - 1.0) / Q, Step = Next - Last; Last = Next; T += Span.x; float3 P = Eye + Dir * T;
    // from the ground the cloud thins out far away, so that the sky and the low sun still show; from above it is a sea to the horizon
    float D = C.At(P, lerp(-1.1, 0.45, Above) * smoothstep(1300.0, 3600.0, T), T < 1500.0); if (D <= 0.0) continue;
    float3 W0 = P - Wake0.xyz, W1 = P - Wake1.xyz, W2 = P - Wake2.xyz; D *= saturate(min(min(dot(W0, W0) / (Wake0.w * Wake0.w), dot(W1, W1) / (Wake1.w * Wake1.w)), dot(W2, W2) / (Wake2.w * Wake2.w)) * 0.8 + 0.12);      // wings beat a hollow in it
    float Shade = C.At(P + Sun * 22.0, 0.0, false) * 34.0 + C.At(P + Sun * 75.0, 0.0, false) * 70.0, High = saturate((P.y - C.Base) / (C.Top - C.Base)), Took = 1.0 - exp(-D * Thick * Step);
    // thin wisps are brighter than thick ones, and the way up brighter than the way down
    Lit += Clear * Took * (exp(-Shade * Thick) + 0.32 * exp(-Shade * Thick * 0.22)) * Glow; Day += Clear * Took * (0.3 + 0.7 * High * High) * lerp(0.55, 1.2, exp(-Shade * Thick * 0.3)) * (1.45 - 0.85 * D) * (1.0 + 0.35 * Dir.y); Clear *= 1.0 - Took; if (Clear < 0.015) { Clear = 0.0; break; }
}
return float3(Lit, 1.0 - Clear, Day);
'''
# In: Back (the picture), Cloud (from MARCH), Lamp0 to 2 (a dragon's mouth and how bright), LampTint0 to 2, SunTint, DayTint, HorizonTint (the far air), IsSky (1 where nothing stands).
OVER = '''
float3 C = Back; float Sunny = max(0.0, dot(Dir, Sun));
float Up = abs(Dir.y) < 0.0005 ? 0.0005 : Dir.y, Start = max(0.0, min((Layer.x - Eye.y) / Up, (Layer.y - Eye.y) / Up)); float3 Air = lerp(HorizonTint, SunTint * 0.55, 0.45 * pow(Sunny, 3.0));
float3 In = SunTint * Cloud.x * 0.42 + DayTint * Cloud.z * 1.15;
float4 Lamps[3]; Lamps[0] = Lamp0; Lamps[1] = Lamp1; Lamps[2] = Lamp2; float3 Tints[3]; Tints[0] = LampTint0; Tints[1] = LampTint1; Tints[2] = LampTint2;
for (int I = 0; I < 3; I++)
{   // a flame seen through cloud: the light that reaches this line of sight from beside it
    if (Lamps[I].w <= 0.0) continue; float3 To = Lamps[I].xyz - Eye; float Near = clamp(dot(To, Dir), 0.0, Far), Off = length(To - Dir * Near) + 5.0; In += Tints[I] * Lamps[I].w * Cloud.y * exp(-Off * 0.05 - Near * 0.009) * 9.0 / Off;
}
In = lerp(In, Air * Cloud.y, 1.0 - exp(-Start / 9000.0)); C = C * (1.0 - Cloud.y) + In;
// the far edge of the sea of cloud, too distant to look through step by step
float Sea = Above * max(IsSky, smoothstep(6000.0, 12000.0, Far)) * (1.0 - smoothstep(-0.001, 0.003, Dir.y)) * (1.0 - Cloud.y); return max(lerp(C, Air, Sea), 0.0);
'''

# How much sunlight reaches a place: one look at the middle of the layer towards the sun. The low sun would really cross most of a kilometre of cloud; this keeps the field in broad light and shade.
SHADE = '''
FCloud C; C.Base = Layer.x; C.Top = Layer.y; C.Now = Time; if (P.y >= C.Top || Strength <= 0.0) return 1.0;
float Mid = max(lerp(C.Base, C.Top, 0.42), P.y), D = C.At(P + Sun * ((Mid - P.y) / max(Sun.y, 0.12)), -0.16, false); float Under = 1.0 - smoothstep(C.Top - 90.0, C.Top, P.y);
return 1.0 - Strength * smoothstep(0.02, 0.6, D) * Under;
'''
# What the engine calls things, turned into the names above.
SETUP = '''
#define NOISE3(P) Noise.SampleLevel(View.SharedTrilinearWrappedSampler, (P), 0).rgb
float2 Layer = float2(Base, Top); float Time = Now;
'''
SIGHT = SETUP + '''
float3 Eye = EyeAt.xzy * 0.01, Dir = normalize(-Toward.xzy); float Far = Depth.r * 0.01 / max(dot(-Toward, View.ViewForward), 0.05), IsSky = Far > 60000.0 ? 1.0 : 0.0;
float4 Lamp0 = float4(LampAt0, Glow0), Lamp1 = float4(LampAt1, Glow1), Lamp2 = float4(LampAt2, Glow2), Wake0 = float4(WakeAt0, Half0), Wake1 = float4(WakeAt1, Half1), Wake2 = float4(WakeAt2, Half2);
'''
GRAIN = 'float Grain = frac(52.9829189 * frac(dot(floor(Parameters.SvPosition.xy) + 5.588238 * float(View.StateFrameIndexMod8), float2(0.06711056, 0.00583715))));'


def hlsl(code):
    """A function inside a custom node cannot see the node's inputs, so the noise is handed on by name."""
    return code.replace('float At(float3 P', 'float At(Texture3D Noise, float3 P').replace('C.At(', 'C.At(Noise, ')


def build(context, force=False):
    import unreal as E
    from types import SimpleNamespace
    a = SimpleNamespace(**context); stamp = hashlib.md5(open(__file__, 'rb').read()).hexdigest()
    if not force and all(a.ASSETS.does_asset_exist(f'{ROOT}/{n}') for n in NAMES) and a.ASSETS.get_metadata_tag(E.load_asset(f'{ROOT}/{NAMES[-1]}'), 'StrandClouds') == stamp: return
    for n in NAMES:
        if a.ASSETS.does_asset_exist(f'{ROOT}/{n}') and not a.ASSETS.delete_asset(f'{ROOT}/{n}'): raise RuntimeError(f'Could not refresh {n}. Is a game still using it?')
    blank = E.load_asset('/Engine/EngineResources/DefaultVolumeTexture')      # only holds the place: StrandClouds.cpp puts the real noise in

    def number(m, name, value, y): return a.node(m, E.MaterialExpressionScalarParameter, -1300, y, parameter_name=name, default_value=value)
    def triple(m, name, value, y): return a.node(m, E.MaterialExpressionVectorParameter, -1300, y, parameter_name=name, default_value=E.LinearColor(*value, 0))
    def noise(m): return a.node(m, E.MaterialExpressionTextureObjectParameter, -1300, -200, parameter_name='Noise', texture=blank, sampler_type=E.MaterialSamplerType.SAMPLERTYPE_COLOR if blank.get_editor_property('srgb') else E.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    def shared(m): return {'Noise': noise(m), 'Base': number(m, 'Base', 240, 0), 'Top': number(m, 'Top', 470, 80), 'Now': number(m, 'Now', 0, 160), 'Sun': triple(m, 'Sun', (0.73, 0.27, -0.63), 240)}

    m = a.material(NAMES[0], material_domain=E.MaterialDomain.MD_POST_PROCESS, blendable_location=E.BlendableLocation.BL_SCENE_COLOR_BEFORE_DOF)
    def picture(kind, y): return (a.node(m, E.MaterialExpressionSceneTexture, -1300, y, scene_texture_id=kind), 'Color')
    feed = {**shared(m), 'Thick': number(m, 'Thick', 0.042, 320), 'Above': number(m, 'Above', 0, 400), 'EyeAt': a.node(m, E.MaterialExpressionCameraPositionWS, -1300, 480), 'Toward': a.node(m, E.MaterialExpressionCameraVectorWS, -1300, 560), 'Depth': picture(E.SceneTextureId.PPI_SCENE_DEPTH, 640)}
    for i in range(3): feed.update({f'LampAt{i}': triple(m, f'LampAt{i}', (0, -9000, 0), 800 + i * 400), f'Glow{i}': number(m, f'Glow{i}', 0, 880 + i * 400), f'WakeAt{i}': triple(m, f'WakeAt{i}', (0, -9000, 0), 960 + i * 400), f'Half{i}': number(m, f'Half{i}', 1, 1040 + i * 400)})
    cloud = a.custom(m, hlsl(SIGHT + GRAIN + SHAPE + MARCH), {**feed, 'Count': number(m, 'Count', 26, 720)})
    over = {**feed, **{n: triple(m, n, (1, 1, 1), 2100 + i * 90) for i, n in enumerate(('SunTint', 'DayTint', 'HorizonTint', 'LampTint0', 'LampTint1', 'LampTint2'))}, 'Cloud': cloud, 'Picture': picture(E.SceneTextureId.PPI_POST_PROCESS_INPUT0, 2700)}
    a.out(a.custom(m, SIGHT + 'float3 Back = Picture.rgb;' + OVER, over, y=500), a.P.MP_EMISSIVE_COLOR); a.finish(m)

    m = a.material(NAMES[1], material_domain=E.MaterialDomain.MD_LIGHT_FUNCTION)
    a.out(a.custom(m, hlsl(SETUP + 'float3 P = WorldPos.xzy * 0.01;' + SHAPE + SHADE), {**shared(m), 'Strength': number(m, 'Strength', 0.5, 320), 'WorldPos': a.node(m, E.MaterialExpressionWorldPosition, -1300, 400)}, a.FLOAT1), a.P.MP_EMISSIVE_COLOR); a.finish(m)
    a.ASSETS.set_metadata_tag(m, 'StrandClouds', stamp); a.ASSETS.save_loaded_asset(m)
