"""Writes the cloud's two materials. Called at the end of init_unreal.py; they are made again only when this file changes.

M_CloudLayer looks along each line of sight and lays the cloud over the picture, before depth of field, so that the engine's own smoothing cleans up its grain.
M_CloudShade lets broad pools of sunlight through to the ground.
The shape is CloudAt in Core/StrandCloud.cpp, word for word: change both together. tools/clouds/preview.py draws this same code without Unreal and compares the two.
"""
import hashlib

ROOT = '/Game/Strand'
NAMES = ('M_FarAir', 'M_CloudLayer', 'M_CloudShade')
# Metres, y up. NOISE3(P) reads the noise from Core/StrandCloud: billows in r, fine billows in g.
SHAPE = '''
struct FCloud
{
    float Base, Top, Now;
    float At(float3 P, float Extra, bool bFine)
    {
        float High = (P.y - Base) / (Top - Base); if (High <= 0.0 || High >= 1.0) return 0.0;
        float X = P.x - Now * 4.0, Z = P.z - Now * 1.2;
        float Cover = min(1.0, 0.62 + Extra + 0.36 * sin(X * 0.0061 + 1.3 * sin(Z * 0.0043)) * sin(Z * 0.0071 + 1.1 * sin(X * 0.0037)));
        float Head = 0.5 + 0.5 * saturate(Cover), Shape = smoothstep(0.0, 0.14, High) * (1.0 - smoothstep(Head * 0.6, Head, High));
        float3 W = float3(X, P.y, Z); float Body = saturate((NOISE3(W / 420.0).r * Shape - (1.0 - Cover) * 0.72) / 0.34); if (Body <= 0.0) return 0.0;
        float Fine = bFine ? NOISE3(W / 95.0).g : 0.6; return saturate((Body - (1.0 - Fine) * 0.5 * (1.0 - 0.5 * Body)) * 1.5) * (1.0 - 0.9 * (1.0 - smoothstep(0.4, 0.8, Fine)) * (1.0 - smoothstep(0.45, 0.75, High)));
    }
};
'''
# In: Eye, Dir, Far (metres to what stands there), Sun (towards it), Above, Grain (0 to 1, different at each pixel and frame), Count, Time, Thick, Wake0 to 2 (dragons: place and half length).
# Out: x sunlight scattered this way, y how much is covered, z daylight scattered this way, w how far off the cloud is.
# Long steps through clear air; at the first cloud it steps back and goes on in short ones, so that edges stay sharp however far off they are.
MARCH = '''
FCloud C; C.Base = Layer.x; C.Top = Layer.y; C.Now = Time;
float Up = abs(Dir.y) < 0.0005 ? 0.0005 : Dir.y, A = (C.Base - Eye.y) / Up, B = (C.Top - Eye.y) / Up, T = max(0.0, min(A, B)), End = min(max(A, B), Far); if (T >= End || T > 24000.0) return float4(0.0, 0.0, 0.0, 0.0);
End = min(End, min(T * 1.5 + 5000.0, lerp(4700.0, 30000.0, Above)));      // seen from the ground, everything farther off melts away below
float First = T, Clear = 1.0, Lit = 0.0, Day = 0.0, Deep = 0.0, Cos = dot(Dir, Sun), Close = 26.0 / Count; int Empty = 99;
float3 Key = normalize(Sun + float3(0.0, 0.42, 0.0));      // the billows are modelled by a light somewhat higher than the low sun, or each would stand in the next one's shade
float Silver = 0.9 * pow(saturate(Cos * 0.5 + 0.5), 14.0) + 2.6 * pow(saturate(Cos), 60.0);
float Inner = 0.16 * pow(saturate(Cos * 0.6 + 0.4), 5.0);      // deep inside, one still sees which way the sun is
T += (6.0 + T * 0.02) * Grain;
for (int I = 0; I < int(Count * 2.6); I++)
{
    if (T >= End) break;
    float Long = 16.0 + T * 0.05, Short = min((3.2 + T * 0.016) * Close, Long), Step = min(Short, End - T); float3 P = Eye + Dir * (T + Step * 0.5);
    // from above it is a sea to the horizon
    float D = C.At(P, lerp(-0.1, 0.45, Above) * smoothstep(1500.0, 4200.0, T), T < lerp(2600.0, 5000.0, Above));
    if (Empty > 5) { if (D <= 0.0) { T += Long; continue; } Empty = 0; T = max(T - Long + Short * (1.0 + Grain), First); continue; }
    if (D <= 0.0) { Empty++; T += Short; continue; }
    Empty = 0; float Wisp = 1.0; if (T < 420.0) { Wisp = smoothstep(0.22, 0.82, NOISE3((P + float3(-Time * 4.0, 0.0, -Time * 1.2)) / 34.0).g); D *= lerp(0.25 + 1.35 * Wisp, 1.0, smoothstep(160.0, 420.0, T)); }
    float3 W0 = P - Wake0.xyz, W1 = P - Wake1.xyz, W2 = P - Wake2.xyz; D *= saturate(min(min(dot(W0, W0) / (Wake0.w * Wake0.w), dot(W1, W1) / (Wake1.w * Wake1.w)), dot(W2, W2) / (Wake2.w * Wake2.w)) * 0.8 + 0.12);      // wings beat a hollow in it
    float Shade = (C.At(P + Key * 15.0, 0.0, T < 1200.0) * 34.0 + C.At(P + Key * 58.0, 0.0, false) * 90.0) * Thick, High = saturate((P.y - C.Base) / (C.Top - C.Base)), Took = 1.0 - exp(-D * Thick * Step), Body = saturate(D * 1.4);
    // light that has bounced once, a few times, and many times: each goes deeper and is dimmer. The last factor keeps thin fringes from glaring
    float Reach = exp(-Shade) * 0.52 + exp(-Shade * 0.3) * 0.13; Reach *= lerp(0.3, 1.0, High) * (0.45 + 0.55 * Body) * lerp(0.75, 1.0, Wisp);
    Lit += Clear * Took * (Reach + Silver * exp(-Shade * 1.3) * (1.0 - 0.75 * Body) + Inner * exp(-Shade * 0.12) * lerp(0.6, 1.0, Wisp)); Day += Clear * Took * lerp(0.5, 0.95, High) * lerp(0.5, 1.1, exp(-Shade * 0.35)) * (1.25 - 0.5 * Body) * lerp(0.7, 1.1, Wisp) * (1.0 + 0.3 * Dir.y);
    Deep += Clear * Took * T; Clear *= 1.0 - Took; if (Clear < 0.015) { Clear = 0.0; break; } T += Short;
}
// From the ground the cloud melts into the far air, whole banks at a time. Thinning its shape instead would tear the last of it into level strips above the horizon.
float Away = Deep / max(1.0 - Clear, 0.001), Melt = lerp(1.0 - smoothstep(1300.0, 4600.0, Away), 1.0, Above);
return float4(Lit * Melt, (1.0 - Clear) * Melt, Day * Melt, Away);
'''
# In: Back (the picture), Cloud (from MARCH), Lamp0 to 2 (a dragon's mouth and how bright), LampTint0 to 2, SunTint, DayTint, HorizonTint (the far air), IsSky (1 where nothing stands).
OVER = '''
float3 C = Back; float Sunny = max(0.0, dot(Dir, Sun)); float3 Air = HorizonTint + SunTint * 0.22 * pow(Sunny, 4.0);
// At grazing angles subpixel cloud samples shimmer against the hills.
 // Fade the distant march into warm aerial haze below the cloud deck.
float lowSky = (1.0-smoothstep(115.0,222.0,Eye.y))*smoothstep(880.0,1650.0,Far);
float rim = lowSky*(1.0-smoothstep(.036,.145,Dir.y));
float distant = smoothstep(1200.0,2900.0,Cloud.w);
float haze = rim * distant;
C = lerp(C,Air*float3(1.0,.968,.921),.57*rim);
float3 In = SunTint * Cloud.x + DayTint * Cloud.z;
float4 Lamps[3]; Lamps[0] = Lamp0; Lamps[1] = Lamp1; Lamps[2] = Lamp2; float3 Tints[3]; Tints[0] = LampTint0; Tints[1] = LampTint1; Tints[2] = LampTint2;
for (int I = 0; I < 3; I++)
{   // a flame seen through cloud: the light that reaches this line of sight from beside it
    if (Lamps[I].w <= 0.0) continue; float3 To = Lamps[I].xyz - Eye; float Near = clamp(dot(To, Dir), 0.0, Far), Off = length(To - Dir * Near) + 5.0; In += Tints[I] * Lamps[I].w * Cloud.y * exp(-Off * 0.05 - Near * 0.009) * 9.0 / Off;
}
In = lerp(In, Air * Cloud.y, 1.0 - exp(-Cloud.w / lerp(4200.0, 9000.0, Above))); C = lerp(C * (1.0 - Cloud.y) + In, C, haze);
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
# Along points from the eye to what stands there. In the open sky it is some 1e19 cm long, and its square no longer fits a float beyond 57 degrees
# from the middle of the view: the engine's own camera vector is nought there, and the corners of the rider's wide view went black. So it is made shorter first.
SIGHT = SETUP + '''
float3 Eye = EyeAt.xzy * 0.01, Dir = normalize(Along.xzy * 1e-16); float Far = Depth.r * 0.01 / max(dot(Dir.xzy, View.ViewForward), 0.05), IsSky = Far > 60000.0 ? 1.0 : 0.0;
float4 Lamp0 = float4(LampAt0, Glow0), Lamp1 = float4(LampAt1, Glow1), Lamp2 = float4(LampAt2, Glow2), Wake0 = float4(WakeAt0, Half0), Wake1 = float4(WakeAt1, Half1), Wake2 = float4(WakeAt2, Half2);
'''
# The far air: what stands a long way off is softer, dimmer and mistier. It is laid on before the cloud.
# Eight looks round the pixel, and only at things that are far off themselves, so that a near man keeps his edge against a far hill. Near pixels leave at once.
FAR = '''
float Off = Depth.r * 0.01; float3 C = Picture.rgb;
if (Off < 140.0 || Off > 60000.0) return C;
float2 UV = GetViewportUV(Parameters), Pixel = View.ViewSizeAndInvSize.zw * (View.ViewSizeAndInvSize.y / 2160.0);
float Wide = Soft * smoothstep(140.0, 1100.0, Off); float4 Sum = float4(C, 1.0);
static const float2 Ring[8] = {float2(1.0, 0.0), float2(-1.0, 0.0), float2(0.0, 1.0), float2(0.0, -1.0), float2(0.46, 0.46), float2(-0.46, 0.46), float2(0.46, -0.46), float2(-0.46, -0.46)};
LOOP for (int I = 0; I < 8; I++)
{
    float2 At = UV + Ring[I] * Wide * Pixel;
    float There = SceneTextureLookup(ClampSceneTextureUV(ViewportUVToSceneTextureUV(At, 1), 1), 1, false).r * 0.01;
    float Weight = smoothstep(0.45, 0.8, There / Off);
    Sum += float4(min(SceneTextureLookup(ClampSceneTextureUV(ViewportUVToSceneTextureUV(At, 14), 14), 14, false).rgb * View.OneOverPreExposure, C * 4.0 + 1.0), 1.0) * Weight;
}
C = Sum.rgb / Sum.w;
float Mist = Deep * (1.0 - exp(-pow((Off - 140.0) / 900.0, 1.25)));
return lerp(C * lerp(1.0, 0.84, saturate(Mist * 2.0)), HorizonTint * float3(0.70, 0.73, 0.78), Mist);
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

    def picture(kind, y): return (a.node(m, E.MaterialExpressionSceneTexture, -1300, y, scene_texture_id=kind), 'Color')
    m = a.material(NAMES[0], material_domain=E.MaterialDomain.MD_POST_PROCESS, blendable_location=E.BlendableLocation.BL_SCENE_COLOR_BEFORE_DOF, blendable_priority=-10)
    a.out(a.custom(m, FAR.replace('LOOP', '[unroll]'), {'Picture': picture(E.SceneTextureId.PPI_POST_PROCESS_INPUT0, 0), 'Depth': picture(E.SceneTextureId.PPI_SCENE_DEPTH, 200), 'HorizonTint': triple(m, 'HorizonTint', (1, 1, 1), 400),
        'Soft': number(m, 'Soft', 2.4, 500), 'Deep': number(m, 'Deep', 0.42, 600)}), a.P.MP_EMISSIVE_COLOR); a.finish(m)

    m = a.material(NAMES[1], material_domain=E.MaterialDomain.MD_POST_PROCESS, blendable_location=E.BlendableLocation.BL_SCENE_COLOR_BEFORE_DOF)
    feed = {**shared(m), 'Thick': number(m, 'Thick', 0.042, 320), 'Above': number(m, 'Above', 0, 400), 'EyeAt': a.node(m, E.MaterialExpressionCameraPositionWS, -1300, 480), 'Along': a.node(m, E.MaterialExpressionWorldPosition, -1300, 560, world_position_shader_offset=E.WorldPositionIncludedOffsets.WPT_CAMERA_RELATIVE), 'Depth': picture(E.SceneTextureId.PPI_SCENE_DEPTH, 640)}
    for i in range(3): feed.update({f'LampAt{i}': triple(m, f'LampAt{i}', (0, -9000, 0), 800 + i * 400), f'Glow{i}': number(m, f'Glow{i}', 0, 880 + i * 400), f'WakeAt{i}': triple(m, f'WakeAt{i}', (0, -9000, 0), 960 + i * 400), f'Half{i}': number(m, f'Half{i}', 1, 1040 + i * 400)})
    cloud = a.custom(m, hlsl(SIGHT + GRAIN + SHAPE + MARCH), {**feed, 'Count': number(m, 'Count', 26, 720)}, E.CustomMaterialOutputType.CMOT_FLOAT4)
    over = {**feed, **{n: triple(m, n, (1, 1, 1), 2100 + i * 90) for i, n in enumerate(('SunTint', 'DayTint', 'HorizonTint', 'LampTint0', 'LampTint1', 'LampTint2'))}, 'Cloud': cloud, 'Picture': picture(E.SceneTextureId.PPI_POST_PROCESS_INPUT0, 2700)}
    a.out(a.custom(m, SIGHT + 'float3 Back = Picture.rgb;' + OVER, over, y=500), a.P.MP_EMISSIVE_COLOR); a.finish(m)

    m = a.material(NAMES[2], material_domain=E.MaterialDomain.MD_LIGHT_FUNCTION)
    a.out(a.custom(m, hlsl(SETUP + 'float3 P = WorldPos.xzy * 0.01;' + SHAPE + SHADE), {**shared(m), 'Strength': number(m, 'Strength', 0.5, 320), 'WorldPos': a.node(m, E.MaterialExpressionWorldPosition, -1300, 400)}, a.FLOAT1), a.P.MP_EMISSIVE_COLOR); a.finish(m)
    a.ASSETS.set_metadata_tag(m, 'StrandClouds', stamp); a.ASSETS.save_loaded_asset(m)
