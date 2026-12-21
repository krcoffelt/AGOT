"""Turn the .glb art into flat files the Unreal project loads at start-up.

    python3 tools/battle/bake_unreal.py            (needs numpy)

Reads unreal/Strand/Art, writes unreal/Strand/Content/StrandData:
  <model>_<mesh>.smesh   'SMSH', vertex count, index count, then per vertex position 3, normal 3, uv 2, joints 4, weights 4, colour 1
                         (17 floats), then uint32 indices
  <model>.sanim          'SANM', joints, clips, total rows, then per clip name[16], first row, last row, seconds; then every row:
                         one 3x4 skinning matrix per joint, float32, rows sampled at 30 a second
Positions stay in metres, Y up, facing +Z: the engine side swaps axes in one place.
"""
import json, struct, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2] / 'unreal/Strand'
FPS = 30
KIND = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDE = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


class Glb:
    def __init__(self, path):
        raw = path.read_bytes(); size = struct.unpack('<I', raw[12:16])[0]
        self.j = json.loads(raw[20:20 + size]); self.bin = raw[28 + size:]

    def get(self, i):
        a = self.j['accessors'][i]; v = self.j['bufferViews'][a['bufferView']]; t = np.dtype(KIND[a['componentType']]); w = WIDE[a['type']]
        at = v.get('byteOffset', 0) + a.get('byteOffset', 0); step = v.get('byteStride') or t.itemsize * w
        rows = np.lib.stride_tricks.as_strided(np.frombuffer(self.bin, np.uint8, count=step * (a['count'] - 1) + t.itemsize * w, offset=at), (a['count'], t.itemsize * w), (step, 1))
        out = np.frombuffer(rows.tobytes(), t).reshape(a['count'], w)
        return out.astype(np.float32) / np.iinfo(t).max if a.get('normalized') else out


def quat_matrix(q):
    x, y, z, w = (q / np.linalg.norm(q, axis=-1, keepdims=True)).T
    return np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), 2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1).reshape(-1, 3, 3)


def sample(times, keys, at, turn):
    i = np.clip(np.searchsorted(times, at, 'right') - 1, 0, max(0, len(times) - 2)); k = np.minimum(i + 1, len(times) - 1)
    f = np.clip((at - times[i]) / np.maximum(times[k] - times[i], 1e-9), 0, 1)[:, None]; a, b = keys[i].astype(np.float64), keys[k].astype(np.float64)
    if turn: b = np.where((a * b).sum(1, keepdims=True) < 0, -b, b)      # the short way round
    v = a + (b - a) * f; return v / np.linalg.norm(v, axis=1, keepdims=True) if turn else v


def pose(g, anim, at):
    """World matrix of every node at each time in `at`."""
    n = len(g.j['nodes']); part = [dict(translation=np.tile(np.array(x.get('translation', [0, 0, 0]), float), (len(at), 1)), rotation=np.tile(np.array(x.get('rotation', [0, 0, 0, 1]), float), (len(at), 1)), scale=np.tile(np.array(x.get('scale', [1, 1, 1]), float), (len(at), 1))) for x in g.j['nodes']]
    for c in anim['channels'] if anim else []:
        s = anim['samplers'][c['sampler']]; path = c['target']['path']; part[c['target']['node']][path] = sample(g.get(s['input'])[:, 0], g.get(s['output']), at, path == 'rotation')
    local = []
    for p in part:
        m = np.tile(np.eye(4), (len(at), 1, 1)); m[:, :3, :3] = quat_matrix(p['rotation']) * p['scale'][:, None, :]; m[:, :3, 3] = p['translation']; local.append(m)
    parent = [-1] * n
    for i, x in enumerate(g.j['nodes']):
        for c in x.get('children', []): parent[c] = i
    world = [None] * n
    def up(i):
        if world[i] is None: world[i] = local[i] if parent[i] < 0 else up(parent[i]) @ local[i]
        return world[i]
    return [up(i) for i in range(n)]


def main():
    out = ROOT / 'Content/StrandData'; out.mkdir(parents=True, exist_ok=True)
    for model in json.loads((ROOT / 'Art/manifest.json').read_text())['models']:
        name = Path(model['file']).stem; g = Glb(ROOT / 'Art' / model['file']); skin = g.j.get('skins', [None])[0]
        for node in g.j['nodes']:
            if 'mesh' not in node: continue
            verts, faces, base = [], [], 0
            for p in g.j['meshes'][node['mesh']]['primitives']:
                a = p['attributes']; v = g.get(a['POSITION']); n = len(v); j = g.get(a['JOINTS_0']).astype(np.float32) if 'JOINTS_0' in a else np.zeros((n, 4), np.float32)
                w = g.get(a['WEIGHTS_0']) if 'WEIGHTS_0' in a else np.zeros((n, 4), np.float32); w = w / np.maximum(w.sum(1, keepdims=True), 1e-6); c = g.get(a['COLOR_0'])[:, :3].mean(1, keepdims=True) if 'COLOR_0' in a else np.ones((n, 1), np.float32)
                verts.append(np.hstack([v, g.get(a['NORMAL']), g.get(a['TEXCOORD_0']), j, w, c]).astype('<f4')); faces.append(g.get(p['indices'])[:, 0].astype('<u4') + base); base += n
            verts, faces = np.vstack(verts), np.concatenate(faces); assert np.isfinite(verts).all() and faces.max() < len(verts)
            (out / f"{name}_{node['name']}.smesh").write_bytes(b'SMSH' + struct.pack('<II', len(verts), len(faces)) + verts.tobytes() + faces.tobytes())
        if not skin or not g.j.get('animations') or '_lod' in name: continue      # lighter copies of a dragon move with the full one's clips
        joints = skin['joints']; inverse = g.get(skin['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1); head, rows, first = [], [], 0
        for anim in g.j['animations']:
            length = max(float(g.get(s['input']).max()) for s in anim['samplers']); count = max(2, round(length * FPS) + 1); world = pose(g, anim, np.linspace(0, length, count))
            rows.append(np.stack([world[n] @ inverse[i] for i, n in enumerate(joints)], 1)[:, :, :3, :].astype('<f4')); head.append(struct.pack('<16sIIf', anim['name'].encode()[:15], first, first + count - 1, length)); first += count
        data = np.concatenate(rows); assert np.isfinite(data).all()
        (out / f'{name}.sanim').write_bytes(b'SANM' + struct.pack('<III', len(joints), len(head), first) + b''.join(head) + data.tobytes())
        note = ''
        if model['type'] == 'dragon':      # where the mouth and saddle are in flight, for StrandHeroes.cpp and StrandBattle.cpp
            names = [g.j['nodes'][n].get('name') for n in joints]
            for clip in ('Glide', 'Breathe'):
                k = [a['name'] for a in g.j['animations']].index(clip); f = struct.unpack('<16sIIf', head[k])[1]
                note += f" {clip}:" + ''.join(f" {at} {np.round(data[f:f + 2, names.index(b)].mean(0) @ np.array(model['points'][at] + [1]), 2).tolist()}" for at, b in (('mouth', 'head'), ('saddle', 'chest')))
        print(f'{name}: {len(joints)} joints, {len(head)} clips, {first} rows{note}')


if __name__ == '__main__':
    sys.exit(main())
