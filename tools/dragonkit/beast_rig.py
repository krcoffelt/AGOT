"""Write each dragon's skeleton as a small text file that Core/StrandBeast.cpp reads beside the dragon's .sanim.

    python3 tools/dragonkit/beast_rig.py

The .sanim files hold only finished skinning matrices, so the parents, the rest positions, the mouth and the saddle come from the .glb files.
One line a joint: name, parent's number or -1, rest x y z in metres, part, number. The parts are:
  root hips chest head jaw   one each               tail neck       numbered from the body outward
  hip knee foot              legs: 0 and 1 the front pair, 2 and 3 the hind pair, even on the left (+x). A dragon with two legs has only 2 and 3
  arm fore hand              wings: 0 left, 1 right
  finger tip                 wing fingers: number is wing * 10 + finger; a finger's second joint is its tip
  none                       follows its parent
Then `mouth x y z`, `saddle x y z`, `stand h` (the chest's flying point above the soles) and `long l` (nose to tail).
"""
import json, re, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'battle'))
from bake_unreal import Glb, ROOT

STAND = 4.7


def part(name):
    side = lambda q: 0 if q.endswith('L') else 1
    if name in ('root', 'hips', 'chest', 'head', 'jaw'): return name, 0
    if m := re.fullmatch(r'(tail|neck)(\d+)', name): return m[1], int(m[2])
    if m := re.fullmatch(r'([fh])leg([ABC])[LR]', name): return {'A': 'hip', 'B': 'knee', 'C': 'foot'}[m[2]], (0 if m[1] == 'f' else 2) + side(name)
    if m := re.fullmatch(r'(armA|armB|hand)[LR]', name): return {'armA': 'arm', 'armB': 'fore', 'hand': 'hand'}[m[1]], side(name)
    if m := re.fullmatch(r'fin(\d)([ab])[LR]', name): return ('finger', 'tip')[m[2] == 'b'], side(name) * 10 + int(m[1])
    return 'none', 0


def main():
    models = {m['file']: m for m in json.loads((ROOT / 'Art/manifest.json').read_text())['models']}
    for name in ('dragon_pale', 'dragon_rust'):
        g = Glb(ROOT / f'Art/{name}.glb'); skin = g.j['skins'][0]; joints = skin['joints']; bind = np.linalg.inv(g.get(skin['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1).astype(float))
        parent = {c: i for i, x in enumerate(g.j['nodes']) for c in x.get('children', [])}; p = models[f'{name}.glb']['points']; v = lambda q: ' '.join(f'{float(a):.4f}' for a in q); lines = []
        for i, n in enumerate(joints):
            up = joints.index(parent[n]) if parent.get(n) in joints else -1; assert up < i, 'a parent must come before its children'; label = g.j['nodes'][n]['name']; kind, number = part(label); lines.append(f'{label} {up} {v(bind[i, :3, 3])} {kind} {number}')
        z = [float(a) for a in (g.j['accessors'][g.j['meshes'][next(x['mesh'] for x in g.j['nodes'] if x.get('name') == 'hide')]['primitives'][0]['attributes']['POSITION']][k][2] for k in ('min', 'max'))]
        lines += [f'mouth {v(p["mouth"])}', f'saddle {v(p["saddle"])}', f'stand {STAND}', f'long {z[1] - z[0]:.2f}']
        (ROOT / f'Content/StrandData/{name}.sbone').write_text('\n'.join(lines) + '\n'); print(name, len(joints), lines[-1])


if __name__ == '__main__':
    main()
