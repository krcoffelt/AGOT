"""Three kinds of horse from one sculpture. python builds.py TACK.npz OUTDIR

They share a skeleton, a skin map and every move; what changes is the flesh on the bones, the hair, and with them the tack,
which follows the body it was built on. Writes OUTDIR/Courser.npz, Lean.npz and Draft.npz.
"""
import sys
import numpy as np
from scipy.spatial import cKDTree
import hair
from rig import *

# upper and lower leg thickness, hoof; barrel width and depth; rump; neck thickness and height of its crest; head size; hair
BUILDS = dict(Courser=None,
              Lean=dict(upper=.94, lower=.95, hoof=.97, wide=.93, deep=.94, rump=.95, neck=.88, crest=-.012, head=.975, style='Short', feather=False),
              Draft=dict(upper=1.26, lower=1.36, hoof=1.30, wide=1.175, deep=1.10, rump=1.16, neck=1.32, crest=.045, head=1.10, style='Wild', feather=True))


def swell(v, w, o):
    """Where each point of the body goes in another build."""
    out = np.zeros_like(v); P = lambda n: REST[ID[n]]
    def round_(a, b, k, grow=None):      # away from the line between two joints
        d = b - a; h = np.clip(((v - a) @ d) / (d @ d), -.15, 1.15)[:, None]; c = a + h * d; return (v - c) * (k - 1)
    for s in 'lr':
        chains = [('scapula_', 'humerus_', 1 + (o['upper'] - 1) * .35), ('humerus_', 'radius_', 1 + (o['upper'] - 1) * .6), ('radius_', 'cannon_', o['upper']), ('cannon_', 'pastern_', o['lower']), ('pastern_', 'hoof_', o['lower']),
                  ('femur_', 'tibia_', 1 + (o['upper'] - 1) * .55), ('tibia_', 'hock_', o['upper']), ('hock_', 'hpastern_', o['lower']), ('hpastern_', 'hhoof_', o['lower'])]
        for a, b, k in chains: out += w[:, ID[a + s], None] * round_(P(a + s), P(b + s), k)
        for h, leg in (('hoof_', 'f'), ('hhoof_', 'h')): c = SOLE[leg + s] * 1.; out += w[:, ID[h + s], None] * (v - c) * [o['hoof'] - 1, (o['hoof'] - 1) * .35, o['hoof'] - 1]
    trunk = w[:, [ID[n] for n in ('loin', 'chest', 'withers')]].sum(1); top = 1.50; out += trunk[:, None] * (v - [0, top, 0]) * [o['wide'] - 1, o['deep'] - 1, 0] * (np.array([1, 0, 0]) + np.array([0, 1, 0]) * (v[:, 1:2] < top))
    out += w[:, ID['pelvis'], None] * (v - [0, 1.42, 0]) * [o['rump'] - 1, (o['rump'] - 1) * .6, 0]
    for a, b in (('neck1', 'neck2'), ('neck2', 'neck3'), ('neck3', 'head')):
        k = w[:, ID[a], None]; out += k * round_(P(a), P(b), o['neck']); up = np.array([0, .72, -.69]); high = np.clip(((v - P(a)) @ up) / .16, 0, 1.2)[:, None]; out += k * high ** 2 * up * o['crest']
    face = w[:, [ID[n] for n in ('head', 'jaw', 'ear_l', 'ear_r')]].sum(1)[:, None]; out += face * (v - P('head')) * (o['head'] - 1); return out


def settle(v, t, move, rounds=10):      # ease the joins between one part and the next
    from scipy.sparse import coo_matrix
    key = np.unique(np.round(v * 2e4).astype(int), axis=0, return_inverse=True)[1].ravel(); n = key.max() + 1; M = np.zeros((n, 3)); M[key] = move; e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]); a, b = key[e[:, 0]], key[e[:, 1]]
    G = coo_matrix((np.ones(2 * len(a)), (np.r_[a, b], np.r_[b, a])), (n, n)).tocsr(); G.data[:] = 1; deg = np.asarray(G.sum(1)); G = G.multiply(1 / np.maximum(deg, 1)).tocsr()
    for _ in range(rounds): M = .4 * M + .6 * (G @ M)
    return M[key]


def normals(v, t, old):
    key = np.unique(np.round(v * 2e4).astype(int), axis=0, return_inverse=True)[1].ravel(); f = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]); n = np.zeros((key.max() + 1, 3)); [np.add.at(n, key[t[:, k]], f) for k in range(3)]; n = n[key]; L = np.linalg.norm(n, axis=1, keepdims=True); return np.where(L > 1e-12, n / np.maximum(L, 1e-12), old)


def build(d, name):
    o = BUILDS[name]; d = dict(d)
    if o is None: hair.dress(d, 'Long'); return d
    d = {k: v for k, v in d.items() if not k.startswith(('mane', 'tail'))}; v, t = d['body0_v'].astype(float), d['body0_t']; nv = int(d['skin0'][0]); move = np.zeros_like(v); w = d['body0_w']; skin = np.arange(len(v)) < nv
    move[skin] = swell(v[skin], w[skin], o); keep = (t < nv).all(1); move[:nv] = settle(v[:nv], t[keep], move[:nv]); tree = cKDTree(v[:nv]); lo = np.minimum(v[:nv, 1] + move[:nv, 1], 0); move[:nv, 1] -= lo
    eye = np.array(__import__('sculpt').EYE); head = REST[ID['head']]
    for k in [k[:-2] for k in d if k.endswith('_v')]:
        p = d[k + '_v'].astype(float); q, i = tree.query(p, 8 if not k.startswith('body') else 3); a = 1 / (q + 1e-5) ** 2; a /= a.sum(1, keepdims=True); m = (move[i] * a[..., None]).sum(1)
        if k.startswith('body'):      # eyeballs keep their shape and go with the head
            for s in (1, -1): e = eye * [s, 1, 1]; near = np.linalg.norm(p - e, axis=1) < .030; near &= np.arange(len(p)) >= (nv if k == 'body0' else 0); g = tree.query(e, 12)[1]; m[near] = np.where(near[near][:, None], move[g].mean(0), 0)
        new = p + m; n = d[k + '_n']; d[k + '_v'] = new.astype(np.float32)
        if k.startswith('body'): old = normals(p, d[k + '_t'], n); fresh = normals(new, d[k + '_t'], n); d[k + '_n'] = hair.unit(n + fresh - old).astype(np.float32)
    hair.dress(d, o['style'], o['feather']); return d


if __name__ == '__main__':
    d = dict(np.load(sys.argv[1]))
    for name in BUILDS: np.savez_compressed(f'{sys.argv[2]}/{name}.npz', **build(d, name)); print(name)
