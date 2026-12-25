"""Write the horse into the Unreal project. python bake.py SKIN.npz [TEXTURES]

Content/StrandData gets horse_<part><lod>.smesh and horse.sanim (the formats are described in tools/battle/bake_unreal.py),
Art/Textures the coats, the hair and the tack.
"""
import shutil, struct, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
import hair, moves
from rig import *

ROOT = Path(__file__).resolve().parents[2] / 'unreal/Strand'; DATA = ROOT / 'Content/StrandData'
CLIPS = ('Idle', 'Walk', 'Trot', 'Canter', 'Gallop', 'Back', 'TurnL', 'TurnR', 'Rear', 'Jump', 'Stop', 'Hit', 'Death', 'Fall')      # EHorseMove's order


def mesh(d, k):
    v = d[k + '_v']; j, w = hair.four(d[k + '_w']); uv = d[k + '_uv'] * [1, -1] + [0, 1]; shade = np.ones(len(v)); t = d[k + '_t'].astype('<u4')
    a = v[t]; size = np.einsum('ij,ij->', np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]), d[k + '_n'][t].mean(1)); assert size > 0, k      # counter-clockwise from outside, like the soldiers
    rows = np.concatenate([v, d[k + '_n'], uv, j, w, shade.reshape(-1, 1)], 1).astype('<f4'); assert rows.shape[1] == 17 and np.isfinite(rows).all()
    (DATA / f'horse_{k}.smesh').write_bytes(b'SMSH' + struct.pack('<II', len(rows), t.size) + rows.tobytes() + t.tobytes()); return len(t)


def rows(name):
    M = moves.clip(name)[0]; seconds = (len(M) - 1) / moves.FPS; n = max(int(round(seconds * 30)), 1) + 1; at = np.linspace(0, len(M) - 1, n); i = np.minimum(at.astype(int), len(M) - 2); f = (at - i)[:, None, None, None]
    return seconds, (M[i] * (1 - f) + M[i + 1] * f)[:, :, :3].astype('<f4')


if __name__ == '__main__':
    d = np.load(sys.argv[1]); print({k[:-2]: mesh(d, k[:-2]) for k in d if k.endswith('_v')})
    with ProcessPoolExecutor(4) as pool: made = list(pool.map(rows, CLIPS))
    at, head, body = 0, b'', b''
    for name, (seconds, m) in zip(CLIPS, made): head += struct.pack('<16sIIf', name.encode(), at, at + len(m) - 1, seconds); at += len(m); body += m.tobytes(); print(name, len(m), round(seconds, 3))
    (DATA / 'horse.sanim').write_bytes(b'SANM' + struct.pack('<III', N, len(CLIPS), at) + head + body)
    if len(sys.argv) > 2:
        for f in Path(sys.argv[2]).glob('T_Horse*.*'): shutil.copy(f, ROOT / 'Art/Textures' / f.name); print(f.name, f.stat().st_size >> 10, 'KB')
