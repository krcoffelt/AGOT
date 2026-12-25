"""Write the horses into the Unreal project. python bake.py BUILDS [TEXTURES]

BUILDS is the folder builds.py filled. Content/StrandData gets horse_<build>_<part><lod>.smesh and horse.sanim (the formats are
described in tools/battle/bake_unreal.py) and, for the view from the saddle, the soldiers' armour without its helmets.
Art/Textures gets the coats, the hair and the tack.
"""
import shutil, struct, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
import hair, moves
from rig import *

ROOT = Path(__file__).resolve().parents[2] / 'unreal/Strand'; DATA = ROOT / 'Content/StrandData'
CLIPS = ('Idle', 'Walk', 'Trot', 'Canter', 'Gallop', 'Back', 'TurnL', 'TurnR', 'Rear', 'Jump', 'Stop', 'Hit', 'Death', 'Fall')      # EHorseMove's order


def mesh(d, k, build):
    v = d[k + '_v']; j, w = hair.four(d[k + '_w']); uv = d[k + '_uv'] * [1, -1] + [0, 1]; shade = np.ones(len(v)); t = d[k + '_t'].astype('<u4')
    a = v[t]; size = np.einsum('ij,ij->', np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]), d[k + '_n'][t].mean(1)); assert size > 0, k      # counter-clockwise from outside, like the soldiers
    rows = np.concatenate([v, d[k + '_n'], uv, j, w, shade.reshape(-1, 1)], 1).astype('<f4'); assert rows.shape[1] == 17 and np.isfinite(rows).all()
    (DATA / f'horse_{build}_{k}.smesh').write_bytes(b'SMSH' + struct.pack('<II', len(rows), t.size) + rows.tobytes() + t.tobytes()); return len(t)


def bare(name):
    """The rider's own eyes are where his helmet is, so his armour is written once more without what hangs on his head."""
    b = (DATA / f'{name}.smesh').read_bytes(); n, m = struct.unpack('<II', b[4:12]); v = np.frombuffer(b, '<f4', n * 17, 12).reshape(-1, 17); t = np.frombuffer(b, '<u4', m, 12 + n * 68).reshape(-1, 3)
    head = ((v[:, 8:12] == 4) * v[:, 12:16]).sum(1) > .3; t = t[~head[t].any(1)]; used = np.unique(t); new = np.zeros(n, '<u4'); new[used] = np.arange(len(used)); v, t = v[used], new[t]
    (DATA / f'{name}_ride.smesh').write_bytes(b'SMSH' + struct.pack('<II', len(v), t.size) + v.tobytes() + t.astype('<u4').tobytes()); return len(t)


def rows(name):
    M = moves.clip(name)[0]; seconds = (len(M) - 1) / moves.FPS; n = max(int(round(seconds * 30)), 1) + 1; at = np.linspace(0, len(M) - 1, n); i = np.minimum(at.astype(int), len(M) - 2); f = (at - i)[:, None, None, None]
    return seconds, (M[i] * (1 - f) + M[i + 1] * f)[:, :, :3].astype('<f4')


if __name__ == '__main__':
    for f in sorted(Path(sys.argv[1]).glob('*.npz')): d = np.load(f); print(f.stem, {k[:-2]: mesh(d, k[:-2], f.stem.lower()) for k in d if k.endswith('_v')})
    print('armour', [bare(f'{side}_{kind}_armour{i}') for side in ('wardens', 'levy') for kind in ('swordsman', 'spearman', 'archer') for i in range(3)])
    with ProcessPoolExecutor(4) as pool: made = list(pool.map(rows, CLIPS))
    at, head, body = 0, b'', b''
    for name, (seconds, m) in zip(CLIPS, made): head += struct.pack('<16sIIf', name.encode(), at, at + len(m) - 1, seconds); at += len(m); body += m.tobytes(); print(name, len(m), round(seconds, 3))
    (DATA / 'horse.sanim').write_bytes(b'SANM' + struct.pack('<III', N, len(CLIPS), at) + head + body)
    if len(sys.argv) > 2:
        for f in Path(sys.argv[2]).glob('T_Horse*.*'): shutil.copy(f, ROOT / 'Art/Textures' / f.name); print(f.name, f.stat().st_size >> 10, 'KB')
