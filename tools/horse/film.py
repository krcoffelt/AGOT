"""Film a gait over ground that passes at the right speed. python film.py SKIN.npz TEXTURES FOLDER MOVE COAT VIEW [part/of]"""
import os, sys
name, coat, view = sys.argv[4:7]; os.environ['COAT'] = coat
import bpy, numpy as np, moves
from show import Stage, VIEWS

st = Stage(sys.argv[1], sys.argv[2], 1280, 720, samples=10); r = np.random.default_rng(2); n = 512; k = np.fft.fftfreq(n)[:, None] ** 2 + np.fft.fftfreq(n)[None] ** 2
def fog(p): a = np.fft.ifft2(np.fft.fft2(r.normal(size=(n, n))) / np.maximum(k, 1e-5) ** p).real; return (a - a.mean()) / a.std()
g = np.clip(.5 + .12 * fog(.55) + .16 * fog(.12), 0, 1)[..., None]; c = np.array([.10, .085, .045]) * (1 - g) + np.array([.24, .21, .12]) * g; im = bpy.data.images.new('g', n, n, float_buffer=True); im.pixels = np.concatenate([c, np.ones((n, n, 1))], -1).astype(np.float32).ravel().tolist()
speed, time = (moves.GAITS[name].speed, moves.GAITS[name].time) if name in moves.GAITS else (0, 1); stride = max(speed * time, 0); tile = stride / max(1, round(stride / 2.2)) if stride > .1 else 2.2
m = bpy.data.materials['ground']; t = m.node_tree; i = t.nodes.new('ShaderNodeTexImage'); i.image = im; co = t.nodes.new('ShaderNodeTexCoord'); mp = t.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1 / tile,) * 3; t.links.new(co.outputs['Object'], mp.inputs[0]); t.links.new(mp.outputs[0], i.inputs[0]); t.links.new(i.outputs[0], t.nodes['Principled BSDF'].inputs['Base Color'])
M, _ = moves.clip(name); loop = name in moves.LOOPS; seconds = (len(M) - 1) / moves.FPS; frames = round(seconds * 30); part, of = map(int, (sys.argv[7] if len(sys.argv) > 7 else '0/1').split('/')); os.makedirs(sys.argv[3], exist_ok=True)
for f in range(frames + (not loop)):
    if f % of != part: continue
    u = f / frames; q = u * (len(M) - 1); a = int(q); b = min(a + 1, len(M) - 1); st.pose(M[a] * (1 - q + a) + M[b] * (q - a)); mp.inputs['Location'].default_value = (0, -speed * u * seconds / tile, 0); st.shot(f'{sys.argv[3]}/{f:04d}.jpg', *VIEWS[view])
