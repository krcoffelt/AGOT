"""Read and write the game's mesh files (see StrandAssets.cpp): 17 floats a vertex, then triangle indices."""
import os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, '..', '..', 'unreal', 'Strand', 'Content', 'StrandData')
KINDS = ('wardens_swordsman', 'wardens_spearman', 'wardens_archer', 'levy_swordsman', 'levy_spearman', 'levy_archer')
P, N, UV, JOINT, WEIGHT, SHADE = slice(0, 3), slice(3, 6), slice(6, 8), slice(8, 12), slice(12, 16), 16


def read(name):
    raw = open(os.path.join(DATA, name + '.smesh'), 'rb').read()
    assert raw[:4] == b'SMSH', name
    nv, ni = np.frombuffer(raw, '<u4', 2, 4)
    v = np.frombuffer(raw, '<f4', nv * 17, 12).reshape(nv, 17).copy()
    return v, np.frombuffer(raw, '<u4', ni, 12 + nv * 68).reshape(-1, 3).astype(int)


def write(name, v, f):
    with open(os.path.join(DATA, name + '.smesh'), 'wb') as out:
        out.write(b'SMSH' + np.array([len(v), f.size], '<u4').tobytes() + v.astype('<f4').tobytes() + f.astype('<u4').tobytes())


def merge(*parts):
    count = np.cumsum([0] + [len(v) for v, _ in parts])
    return np.concatenate([v for v, _ in parts]), np.concatenate([f + c for (_, f), c in zip(parts, count)])
