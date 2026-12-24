"""Weights for the mane and tail: roots ride the skin, lengths hang from the hair joints."""
import numpy as np
from rig import *


def weigh(v, bv, bw, kind):
    W = np.zeros((len(v), N))
    if kind == 'tail':
        k = [ID['tail%d' % i] for i in (1, 2, 3, 4)]; y = REST[k, 1]
        for i, p in enumerate(v):
            j = int(np.clip(np.sum(y > p[1]) - 1, 0, 2)); f = np.clip((y[j] - p[1]) / (y[j] - y[j + 1]), 0, 1); f = f * f * (3 - 2 * f)
            W[i, k[j]], W[i, k[j + 1]] = 1 - f, f
        return W
    crest = bv[np.abs(bv[:, 0]) < .05]; crest = crest[(crest[:, 1] > 1.35) & (crest[:, 2] > .25)]
    kz = np.array([REST[ID[n], 2] for n in ('mane1', 'mane2', 'mane3')])
    for s in range(0, len(v), 512):
        q = v[s:s + 512]; d = ((q[:, None] - bv[None]) ** 2).sum(-1); near = np.argpartition(d, 6, 1)[:, :6]; w = 1 / (np.take_along_axis(d, near, 1) + 1e-4); w /= w.sum(1, keepdims=True)
        W[s:s + 512] = (bw[near] * w[..., None]).sum(1)
    for i, p in enumerate(v):
        c = crest[np.argmin((crest[:, 2] - p[2]) ** 2)][1]; hang = np.clip((c + .02 - p[1]) / .34, 0, 1) ** 1.3 * .9
        if p[2] > REST[ID['head'], 2] + .06: W[i] *= 1 - hang; W[i, ID['forelock']] += hang; continue
        a = np.exp(-((kz - p[2]) / .13) ** 2); a /= a.sum(); W[i] *= 1 - hang
        for j, n in enumerate(('mane1', 'mane2', 'mane3')): W[i, ID[n]] += hang * a[j]
    return W


def four(W):
    j = np.argsort(-W, 1)[:, :4]; w = np.take_along_axis(W, j, 1); return j.astype(np.float32), (w / w.sum(1, keepdims=True)).astype(np.float32)
