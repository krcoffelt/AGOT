"""Check the moves: planted hooves must not slide or sink, loops must close, joints must not jump. python check.py SKIN.npz"""
import sys, numpy as np, moves, hair
from rig import *

d = np.load(sys.argv[1]); v, (j, w) = d['body1_v'], hair.four(d['body1_w']); j = j.astype(int); h = np.c_[v, np.ones(len(v))]; bad = 0
skin = lambda M: np.einsum('vk,vkab,vb->va', w, M[j], h)
def say(ok, *a):
    global bad; bad += not ok; print('ok  ' if ok else 'BAD ', *a)
for name in moves.LOOPS + moves.SINGLES:
    M, slack = moves.clip(name); assert np.isfinite(M).all(); step = 1 / moves.FPS
    if name in moves.LOOPS: say(np.abs(M[0] - M[-1]).max() < 1e-6, name, 'loop closes')
    low = min(skin(m)[:, 1].min() for m in M[::3]); say(low > (-.10 if name in ('Death', 'Fall') else -.01), name, 'lowest point %.3f m' % low)
    turn = np.einsum('fjab,fjcb->fjac', M[1:, :, :, :3], M[:-1, :, :, :3]); a = np.degrees(np.arccos(np.clip((np.trace(turn, axis1=2, axis2=3) - 1) / 2, -1, 1)))
    f, k = np.unravel_index(a.argmax(), a.shape); say(a.max() < (34 if name == "Gallop" else 24), name, 'fastest joint %s %.0f degrees in a frame' % (NAMES[k], a.max()))
    if name in moves.GAITS:
        g = moves.GAITS[name]; spin = moves.SPIN.get(name, 0); n = len(M) - 1; worst = 0
        for leg in LEGS:
            H = ID[('hoof_' if leg[0] == 'f' else 'hhoof_') + leg[1]]; s = SOLE[leg]; q = M[:, H, :, :3] @ s + M[:, H, :, 3]; on = g.on[leg[0] == 'f']; was = None
            for i in range(n):
                u = (i / n - g.order[leg]) % 1
                if not .10 * on < u < .62 * on: was = None; continue
                a, t = spin * i / n * g.time, i / n * g.time; p = ry(a) @ (q[i] - [0, 0, -.25]) + [0, 0, g.speed * t]      # back in the world
                if was is not None: worst = max(worst, np.hypot(*(p - was)[[0, 2]]))
                was = p
        say(worst < .004, name, 'hoof slides %.1f mm a frame at worst' % (worst * 1000)); say(slack < .03, name, 'leg falls %.3f m short' % slack)
print(bad, 'problems'); sys.exit(bad > 0)
