"""Draws the game's cloud without Unreal: the very shader code of Content/Python/strand_clouds.py, over a stand-in field with three stand-in dragons.

  python preview.py OUT_FOLDER [view ...]      needs a C++ compiler, node and Playwright's Chromium. Views: see VIEWS. "check" compares the shader with Core/StrandCloud.cpp
"""
import base64, ctypes, json, os, re, subprocess, sys, tempfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); GAME = os.path.join(HERE, '..', '..', 'unreal', 'Strand'); CORE = os.path.join(GAME, 'Source', 'Strand', 'Core')
sys.path.insert(0, os.path.join(GAME, 'Content', 'Python')); sys.dont_write_bytecode = True
import strand_clouds as S

# eye, look at, field of view, seconds, then each dragon: place, half length, heading, how brightly it breathes
# what StrandClouds.cpp works out for the shared version's sun and sky
TINTS = dict(SunTint=[3.6, 3.15, 2.5], DayTint=[0.55, 0.65, 0.80], HorizonTint=[1.0, 1.08, 1.2], ZenithTint=[0.12, 0.27, 0.58])
VIEWS = {
    'ground': ((-40, 14, -330), (10, 95, 0), 75, 20, [((40, 95, -190), 14, .5, 0), ((-60, 200, 60), 14, 2, 0), ((60, 270, -120), 7, 1, 0)]),
    'horizon': ((-40, 22, -330), (60, 60, 400), 75, 20, [((40, 95, -190), 14, .5, 0), ((-60, 200, 60), 14, 2, 0), ((60, 270, -120), 7, 1, 0)]),
    'armies': ((0, 150, -420), (0, 110, 0), 85, 20, [((50, 160, -250), 14, .5, 0), ((-60, 200, 60), 14, 2, 0), ((60, 270, -120), 7, 1, 0)]),
    'tosun': ((-60, 150, 420), (240, 215, 60), 85, 20, [((50, 190, 330), 14, .5, 0), ((-60, 200, 60), 14, 2, 0), ((60, 270, -120), 7, 1, 0)]),
    'rise': ((60, 205, -260), (0, 300, 0), 80, 20, [((30, 235, -180), 14, 1.2, 0), ((-60, 262, -20), 14, 2, 0), ((400, 270, -120), 7, 1, 0)]),
    'inside': ((-20, 318, 10), (30, 326, 110), 80, 34, [((8, 316, 55), 14, .7, 0), ((30, 336, 118), 14, 2.2, 0), ((110, 330, -60), 7, 1, 0)]),
    'insun': ((-20, 350, 10), (60, 362, -70), 80, 50, [((12, 350, -28), 14, .7, 0), ((60, 366, -80), 14, 2.2, 0), ((110, 330, -60), 7, 1, 0)]),
    'fire': ((-20, 318, 10), (30, 326, 110), 80, 34, [((8, 316, 55), 14, .7, 0), ((30, 336, 118), 14, 2.2, 1), ((110, 330, -60), 7, 1, 0)]),
    'above': ((-300, 520, -200), (200, 440, 300), 80, 34, [((-240, 508, -140), 14, .9, 0), ((-90, 452, 60), 14, 2, 0), ((60, 470, -70), 7, 1, 1)]),
    'abovesun': ((-300, 540, 200), (200, 480, -200), 80, 34, [((-240, 525, 150), 14, .9, 0), ((-90, 452, 60), 14, 2, 0), ((60, 470, -70), 7, 1, 0)]),
    'high': ((-500, 860, -300), (200, 300, 200), 75, 60, [((-430, 820, -255), 14, .9, 0), ((-90, 452, 60), 14, 2, 0), ((60, 470, -70), 7, 1, 0)]),
}
def glsl(code):
    """The engine's shader language to the browser's: the helper struct becomes plain functions."""
    code = re.sub(r'struct FCloud\n\{(.*)\n\};', r'\1', code, flags=re.S).replace('FCloud C;', '')
    return re.sub(r'\bC\.(Base|Top|Now|At)\b', r'\1', code)
HEAD = '''#version 300 es
precision highp float; precision highp sampler3D; precision highp int;
#define float2 vec2
#define float3 vec3
#define float4 vec4
#define lerp mix
#define saturate(x) clamp(x, 0.0, 1.0)
#define NOISE3(P) textureLod(Noise, P, 0.0)
uniform sampler3D Noise; uniform vec3 Eye, Ahead, Side, Lift, Sun, SunTint, DayTint, HorizonTint, ZenithTint, LampTint0, LampTint1, LampTint2; uniform vec4 Lamp0, Lamp1, Lamp2, Wake0, Wake1, Wake2; uniform vec2 Size, Layer; uniform float Time, Above, Count, Thick, Wide; out vec4 Out;
'''
PICTURE = '''
float Grain; float4 March(float3 Dir, float Far) { MARCH_CODE }
float3 Over(float3 Dir, float Far, float IsSky, float3 Back, float4 Cloud) { OVER_CODE }
float Body(vec3 P, vec4 W, float Turn) { vec3 Q = P - W.xyz; float C = cos(Turn), S = sin(Turn); Q = vec3(Q.x * C - Q.z * S, Q.y, Q.x * S + Q.z * C); float L = W.w; vec3 A = Q / vec3(L * .1, L * .11, L * .8); float B = (length(A) - 1.) * L * .1; vec3 F = vec3(abs(Q.x) - L * .55, Q.y - abs(Q.x) * .25, Q.z - L * .1 + abs(Q.x) * .2); return min(B, (length(F / vec3(L * .55, L * .02, L * .22)) - 1.) * L * .02); }
uniform vec3 Turns;
float World(vec3 P) { return min(min(Body(P, Wake0, Turns.x), Body(P, Wake1, Turns.y)), Body(P, Wake2, Turns.z)); }
void main()
{
    vec3 Sum = vec3(0); const int AA = 4;      // stands in for the engine's smoothing over time
    for (int K = 0; K < AA; K++)
    {
        vec2 Px = gl_FragCoord.xy + vec2(float(K & 1), float(K >> 1)) * .5 - .25; vec2 V = (Px * 2. - Size) / Size.x * Wide; vec3 Dir = normalize(Ahead + Side * V.x + Lift * V.y); float T = 1., Far = 1e6;
        for (int I = 0; I < 90; I++) { float D = World(Eye + Dir * T); if (D < .03) { Far = T; break; } T += max(D * .7, .03); if (T > 700.) break; }
        float Down = Dir.y < 0. ? Eye.y / -Dir.y : 1e6; if (Down > 1e5) Down = 1e6; vec3 Back; float IsSky = 0.;
        if (Far < Down) { vec3 P = Eye + Dir * Far; vec2 E = vec2(.05, 0); vec3 N = normalize(vec3(World(P + E.xyy) - World(P - E.xyy), World(P + E.yxy) - World(P - E.yxy), World(P + E.yyx) - World(P - E.yyx))); Back = vec3(.09, .07, .055) * (SunTint * max(0., dot(N, Sun)) * .5 + DayTint * (.6 + .4 * N.y) * 2.); }
        else if (Down < 1e6) { Far = Down; vec3 P = Eye + Dir * Down; vec2 G = mod(floor(P.xz / 60.), 97.); float H = fract(sin(dot(G, vec2(12.9, 78.2))) * 43758.5); Back = mix(vec3(.05, .07, .02), vec3(.16, .12, .06), H) * (SunTint * .25 + DayTint); if (abs(P.z - 330.) < 30.) Back = vec3(.1, .12, .14); Back = mix(Back, HorizonTint, 1. - exp(-Down / 3500.)); }
        else { IsSky = 1.; Back = mix(HorizonTint, ZenithTint, sqrt(saturate(Dir.y))) + SunTint * .3 * pow(max(0., dot(Dir, Sun)), 30.); }
        Grain = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715))) + float(K) * .25); vec4 Cloud = March(Dir, Far); Sum += Over(Dir, Far, IsSky, Back, Cloud);
    }
    Sum /= float(AA); Sum *= .6; Sum = (Sum * (2.51 * Sum + .03)) / (Sum * (2.43 * Sum + .59) + .14); Out = vec4(pow(saturate(Sum), vec3(1. / 2.2)), 1);
}'''
CHECK = '''void main() { vec2 F = floor(gl_FragCoord.xy); Base = Layer.x; Top = Layer.y; Now = Time; Out = vec4(At(vec3(F.x * 13.7 - 800., 245. + F.y * 1.7, F.x * 7.1 - F.y * 5.3), 0., true)); }'''
PAGE = '''const { chromium } = require('playwright'), fs = require('fs'); (async () => { const J = JSON.parse(fs.readFileSync(process.argv[2])), B = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] }), P = await B.newPage(); await P.setContent('<canvas></canvas>');
for (const S of J.shots) { const R = await P.evaluate(async ({ S, Noise, N }) => { const C = document.createElement('canvas'); C.width = S.W; C.height = S.H; const G = C.getContext('webgl2', { preserveDrawingBuffer: true }); const Sh = (T, X) => { const H = G.createShader(T); G.shaderSource(H, X); G.compileShader(H); if (!G.getShaderParameter(H, G.COMPILE_STATUS)) throw Error(G.getShaderInfoLog(H)); return H; };
const Q = G.createProgram(); G.attachShader(Q, Sh(G.VERTEX_SHADER, '#version 300 es\\nvoid main(){vec2 P=vec2(gl_VertexID==1?3:-1,gl_VertexID==2?3:-1);gl_Position=vec4(P,0,1);}')); G.attachShader(Q, Sh(G.FRAGMENT_SHADER, S.Code)); G.linkProgram(Q); G.useProgram(Q); const D = Uint8Array.from(atob(Noise), c => c.charCodeAt(0)); G.bindTexture(G.TEXTURE_3D, G.createTexture()); G.pixelStorei(G.UNPACK_ALIGNMENT, 1); G.texImage3D(G.TEXTURE_3D, 0, G.RG8, N, N, N, 0, G.RG, G.UNSIGNED_BYTE, D); G.texParameteri(G.TEXTURE_3D, G.TEXTURE_MIN_FILTER, G.LINEAR); G.texParameteri(G.TEXTURE_3D, G.TEXTURE_MAG_FILTER, G.LINEAR);
for (const [K, V] of Object.entries(S.Set)) { const L = G.getUniformLocation(Q, K); if (L) Array.isArray(V) ? G['uniform' + V.length + 'fv'](L, V) : G.uniform1f(L, V); } G.viewport(0, 0, S.W, S.H); G.enable(G.SCISSOR_TEST); for (let Y = 0; Y < S.H; Y += 16) { G.scissor(0, Y, S.W, 16); G.drawArrays(G.TRIANGLES, 0, 3); G.finish(); }
if (S.Raw) { const O = new Uint8Array(S.W * S.H * 4); G.readPixels(0, 0, S.W, S.H, G.RGBA, G.UNSIGNED_BYTE, O); return Array.from(O.filter((_, I) => I % 4 == 0)); } return C.toDataURL('image/jpeg', .93).split(',')[1]; }, { S, Noise: J.Noise, N: J.N }); fs.writeFileSync(S.File, S.Raw ? JSON.stringify(R) : Buffer.from(R, 'base64')); } await B.close(); })().catch(E => { console.error(String(E).slice(0, 2500)); process.exit(1); });'''
def core(folder):
    glue = os.path.join(folder, 'glue.cpp'); lib = os.path.join(folder, 'glue.so'); open(glue, 'w').write('#include "StrandCloud.h"\nusing namespace Strand; extern "C" { const uint8_t* noise() { return CloudNoise().data(); } int size() { return CloudNoiseSize; } float at(float x, float y, float z, float t) { return CloudAt({x, y, z}, t); } void layer(float* o) { o[0] = CloudBase; o[1] = CloudTop; o[2] = CloudThick; } float above(float y) { return CloudAbove(y); } }')
    subprocess.run(['c++', '-std=c++17', '-O2', '-shared', '-fPIC', '-I' + CORE, glue, os.path.join(CORE, 'StrandCloud.cpp'), '-o', lib], check=True); L = ctypes.CDLL(lib); L.noise.restype = ctypes.POINTER(ctypes.c_uint8); L.at.argtypes = [ctypes.c_float] * 4; L.at.restype = L.above.restype = ctypes.c_float; L.above.argtypes = [ctypes.c_float]; return L
def main(out, names, W=1280, H=720, count=26):
    os.makedirs(out, exist_ok=True); shots = []; unit = lambda v: np.array(v, float) / np.linalg.norm(v)
    with tempfile.TemporaryDirectory() as T:
        L = core(T); n = L.size(); noise = bytes(np.ctypeslib.as_array(L.noise(), (n ** 3 * 2,))); layer = (ctypes.c_float * 3)(); L.layer(layer); az, el = np.radians(-41), np.radians(15.5); sun = [float(np.cos(el) * np.cos(az)), float(np.sin(el)), float(np.cos(el) * np.sin(az))]
        for name in names:
            if name == 'check': shots.append(dict(W=128, H=128, Raw=True, File=os.path.join(T, 'check.json'), Code=HEAD + glsl(S.SHAPE) + CHECK, Set=dict(Layer=list(layer)[:2], Time=77.))); continue
            eye, look, fov, time, beasts = VIEWS[name]; ahead = unit(np.subtract(look, eye)); side = unit(np.cross(ahead, (0, 1, 0))); lift = np.cross(side, ahead); lift = lift * np.sign(lift[1]); put = {}
            for i, (at, half, turn, glow) in enumerate(beasts): put[f'Wake{i}'] = [*map(float, at), float(half)]; put[f'Lamp{i}'] = [at[0] - np.sin(turn) * half, float(at[1]), at[2] - np.cos(turn) * half, float(glow)]; put[f'LampTint{i}'] = [[4., 1.3, .3], [4., 1.3, .3], [.5, 1.2, 4.]][i]
            shots.append(dict(W=W, H=H, File=os.path.join(out, f'{name}.jpg'), Code=HEAD + glsl(S.SHAPE) + PICTURE.replace('MARCH_CODE', glsl(S.MARCH)).replace('OVER_CODE', S.OVER), Set=dict(Eye=list(map(float, eye)), Ahead=ahead.tolist(), Side=side.tolist(), Lift=lift.tolist(), Wide=float(np.tan(np.radians(fov / 2))), Size=[float(W), float(H)], Sun=sun, Layer=list(layer)[:2], Thick=layer[2], Time=float(time), Above=L.above(eye[1]), Count=float(count), Turns=[float(b[2]) for b in beasts], **TINTS, **put)))
        job, page = os.path.join(T, 'job.json'), os.path.join(T, 'page.js'); json.dump(dict(shots=shots, Noise=base64.b64encode(noise).decode(), N=n), open(job, 'w')); open(page, 'w').write(PAGE); subprocess.run(['node', page, job], check=True)
        if 'check' in names:
            got = np.array(json.load(open(os.path.join(T, 'check.json')))).reshape(128, 128) / 255; want = np.array([[L.at(x * 13.7 - 800, 245 + y * 1.7, x * 7.1 - y * 5.3, 77) for x in range(128)] for y in range(128)]); off = np.abs(got - want); print(f'shader against rules: {(want > 0).mean():.0%} of points in cloud, average difference {off.mean():.4f}, 99.9% within {np.percentile(off, 99.9):.3f}, largest {off.max():.3f}'); return off.max() < .05
    return True
if __name__ == '__main__': sys.exit(0 if main(sys.argv[1], sys.argv[2:] or [*VIEWS, 'check']) else 1)
