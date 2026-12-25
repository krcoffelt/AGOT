"""Write each dragon's skeleton as a small text file that Core/StrandBeast.cpp reads beside the dragon's .sanim.

    python3 tools/dragonkit/beast_rig.py [folder]

Run it again whenever the dragons' models change. The folder is unreal/Strand by default, or the staging folder of rebuild_mounts.py.
A .sbone made from the supplied Drogon model is as private as the model: leave it out of the repository, like the .sanim beside it.

The .sanim files hold only finished skinning matrices, so the parents, the rest positions, the mouth and the saddle come from the .glb files.
One line a joint: name, parent's number or -1, rest x y z in metres, part, number. The parts are:
  root hips chest head jaw   one each               tail neck       numbered from the body outward
  hip knee foot              legs: 0 and 1 the front pair, 2 and 3 the hind pair, even on the left (+x). A dragon with two legs has only 2 and 3
  arm fore hand              wings: 0 left, 1 right. A dragon without front legs walks on its folded wings
  finger tip                 wing fingers: number is wing * 10 + finger, 0 the leading one; every joint after a finger's first is a tip
  spine                      between hips and chest
  toe                        joints of a foot: number is the leg's
  rider                      the saddle and everything on it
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
    # the supplied Drogon skeleton, as tools/battle/rebuild_mounts.py renames it
    if name == 'Root': return 'root', 0
    if name == 'Bip002-Spine': return 'hips', 0
    if name in ('Bip002-Spine1', 'Bip002-Spine2'): return 'spine', 0
    if name == 'Bip002-Ponytail1': return 'jaw', 0
    if m := re.fullmatch(r'Bip002-(Tail|Neck)(\d*)', name): return m[1].lower(), int(m[2] or 0)
    if m := re.fullmatch(r'Bip002-([LR])-(Thigh|Calf|Foot|Toe\d+|UpperArm|Forearm|Hand|Finger\d+)', name):
        wing = 'LR'.index(m[1])
        if m[2] in ('Thigh', 'Calf', 'Foot'): return {'Thigh': 'hip', 'Calf': 'knee', 'Foot': 'foot'}[m[2]], 2 + wing
        if m[2].startswith('Toe'): return 'toe', 2 + wing
        if m[2] in ('UpperArm', 'Forearm', 'Hand'): return {'UpperArm': 'arm', 'Forearm': 'fore', 'Hand': 'hand'}[m[2]], wing
        digits = m[2][6:]; return ('finger' if len(digits) == 1 else 'tip'), wing * 10 + int(digits[0])
    if name == 'Saddle': return 'rider', 0
    return 'none', 0


def main(root=ROOT):
    models = {m['file']: m for m in json.loads((root / 'Art/manifest.json').read_text())['models']}
    for name in ('dragon_pale', 'dragon_rust'):
        g = Glb(root / f'Art/{name}.glb'); skin = g.j['skins'][0]; joints = skin['joints']; bind = np.linalg.inv(g.get(skin['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1).astype(float))
        parent = {c: i for i, x in enumerate(g.j['nodes']) for c in x.get('children', [])}; p = models[f'{name}.glb']['points']; v = lambda q: ' '.join(f'{float(a):.4f}' for a in q); lines = []
        if models[f'{name}.glb'].get('joints', len(joints)) != len(joints): print(f'{name}: the manifest describes another model, left alone'); continue
        names = [g.j['nodes'][n]['name'] for n in joints]; parts = [part(q) for q in names]
        for i, n in enumerate(joints):
            up = joints.index(parent[n]) if parent.get(n) in joints else -1; assert up < i, 'a parent must come before its children'; label = names[i]; kind, number = parts[i]
            if kind == 'none' and up >= 0 and parts[up][0] in ('finger', 'tip'): kind = 'finger' if parts[up][0] == 'finger' and names[up].startswith('Bip002') else 'tip'; number = parts[up][1]; parts[i] = kind, number      # the membrane's own bones run beside the fingers
            if re.fullmatch(r'Bip002-[LR]-Clavicle', label): up = names.index('chest')      # so that the shoulders stay when the neck bends
            lines.append(f'{label} {up} {v(bind[i, :3, 3])} {kind} {number}')
        skins = [g.j['accessors'][q['attributes']['POSITION']] for x in g.j['nodes'] if 'mesh' in x for q in g.j['meshes'][x['mesh']]['primitives']]; z = min(float(a['min'][2]) for a in skins), max(float(a['max'][2]) for a in skins)
        lines += [f'mouth {v(p["mouth"])}', f'saddle {v(p["saddle"])}', f'stand {STAND}', f'long {z[1] - z[0]:.2f}']
        (root / f'Content/StrandData/{name}.sbone').write_text('\n'.join(lines) + '\n'); print(name, len(joints), lines[-1])


if __name__ == '__main__':
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT)
