"""How a person who stands in the soldiers' rest pose comes to sit on a dragon, and the saddle under him.

  python tools/battle/rider_seat.py

A dragon's clips move a seated rider's joints: Saddle, Rider, Visor and three for each arm and leg (src/dragon/knight.js).
The people the player can be are made standing, on the seventeen joints of the soldiers. This writes, for each of those
joints, which of the dragon's rider joints carries it and the matrix that first brings it from the standing pose to the seat:

  Content/StrandData/rider_seat.txt      a line a joint: joint, carrier, second carrier, its share, twelve numbers by rows
  Content/StrandData/rider_saddle.smesh  the saddle, in the saddle's own space (material: the weapons' atlas T_Close)

StrandMounts.cpp multiplies the two every frame. Joints 17 to 63 belong to faces and hair and go with the head; 64 to 67 are a
cloak in the wind and 68 its shoulders, both made one metre above the saddle (see cape in hero_armour.py).
"""
import os
import sys
from math import pi, tau

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "faces")]
import smesh
import soldier_armour as SA
from soldier_armour import X, Y, Z, unit, rivet, strip, HIDE, IRON, BRASS, BUFF, POLISHED, Weapon

REST = np.array([(0, 1, 0), (0, 1.12, 0), (0, 1.28, 0), (0, 1.5, 0), (0, 1.59, .01),
                 (.195, 1.445, -.005), (.35929313, 1.2184327, -.02), (.49083725, 1.0131373, .015),
                 (.1, .95, 0), (.115, .52, .015), (.12, .095, -.02)])
FIST = np.array([.535, .940, .030])      # the middle of the closed left hand, standing
HOLD = np.array([.32, .52, .44])         # where FRein::Held has the reins of a rider seen from outside
# the dragon's joints, from its Saddle on
SADDLE, RIDER, VISOR, SLEEVE, THIGH, WIND = 0, 1, 2, {1: 9, -1: 3}, {1: 12, -1: 6}, 15


def about(pivot, R, to):
    """Turns about a point that ends up somewhere else."""
    return np.c_[R, to - R @ pivot]


def turn(axis, a):
    k = unit(np.asarray(axis, float))
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K


def frame(along, pole):
    a = unit(along)
    p = unit(pole - a * (pole @ a))
    return np.stack([a, p, np.cross(a, p)], 1)


def limb(rest, root, end, pole):
    """Two bones from root to end, bent towards the pole. rest is (root, joint, end) standing. Gives both turns and the joint."""
    a, b = (np.linalg.norm(rest[k + 1] - rest[k]) for k in (0, 1))
    way = end - root
    r = min(np.linalg.norm(way), (a + b) * .995)
    way = unit(way)
    along = (a * a - b * b + r * r) / (2 * r)
    joint = root + way * along + unit(pole - way * (pole @ way)) * np.sqrt(max(0, a * a - along ** 2))
    end = root + way * r
    return joint, end


def seat():
    """The standing-to-seated matrix of each of the seventeen joints."""
    M = np.zeros((17, 3, 4))
    hips = np.array([0, .262, -.02])      # a hand above the leather
    lean, back = turn(X, .06), turn(X, .13)
    M[0] = about(REST[8] * (0, 1, 1), lean, hips)
    waist = M[0][:, :3] @ REST[1] + M[0][:, 3]
    M[1] = about(REST[1], turn(X, .10), waist)
    chest = M[1][:, :3] @ REST[2] + M[1][:, 3]
    M[2] = about(REST[2], back, chest)
    neck = M[2][:, :3] @ REST[3] + M[2][:, 3]
    M[3] = about(REST[3], turn(X, .10), neck)
    M[4] = about(REST[4], turn(X, .04), M[3][:, :3] @ REST[4] + M[3][:, 3])
    for s, arm, leg in ((1, 5, 8), (-1, 11, 14)):
        flip = np.array([s, 1, 1])
        A, L = REST[5:8] * flip, REST[8:11] * flip
        root = M[2][:, :3] @ A[0] + M[2][:, 3]
        wrist = HOLD * flip - (0, 0, .085)
        for _ in range(12):
            elbow, wrist = limb(A, root, wrist, np.array([.55 * s, -.70, -.45]))
            bend = unit(unit(elbow - root) - unit(wrist - elbow))
            up = frame(elbow - root, bend) @ frame(A[1] - A[0], -Z).T
            fore = frame(wrist - elbow, bend) @ frame(A[2] - A[1], -Z).T
            wrist = wrist + (HOLD * flip - (fore @ (FIST * flip - A[2]) + wrist))
        elbow, wrist = limb(A, root, wrist, np.array([.55 * s, -.70, -.45]))
        M[arm], M[arm + 1], M[arm + 2] = about(A[0], up, root), about(A[1], fore, elbow), about(A[2], fore, wrist)
        hip = M[0][:, :3] @ L[0] + M[0][:, 3]
        knee, ankle = limb(L, hip, np.array([.50 * s, -.06, .42]), np.array([.35 * s, .35, .85]))
        bend = unit(unit(knee - hip) - unit(ankle - knee))
        M[leg] = about(L[0], frame(knee - hip, bend) @ frame(L[1] - L[0], Z).T, hip)
        M[leg + 1] = about(L[1], frame(ankle - knee, bend) @ frame(L[2] - L[1], Z).T, knee)
        M[leg + 2] = about(L[2], turn(Y, .30 * s) @ turn(X, -.10), ankle)
    return M


def table():
    """(joint, carrier, second carrier, its share, matrix) for all 69 joints."""
    M = seat()
    carry = {0: (SADDLE, RIDER, .3), 1: (RIDER, SADDLE, .2), 2: (RIDER,), 3: (RIDER, VISOR, .4), 4: (VISOR,)}
    for s, arm, leg in ((1, 5, 8), (-1, 11, 14)):
        for k in range(3): carry[arm + k], carry[leg + k] = (SLEEVE[s] + k,), (THIGH[s] + k,)
    rows = [(j, *(c if len(c) == 3 else (c[0], c[0], 0.)), M[j]) for j, c in sorted(carry.items())]
    rows += [(j, VISOR, VISOR, 0., M[4]) for j in range(17, 64)]
    down = np.c_[np.eye(3), (0, -1, 0)]
    rows += [(64 + k, WIND + k, WIND + k, 0., down) for k in range(4)] + [(68, RIDER, RIDER, 0., down)]
    return rows


# ------------------------------------------------------------------ the saddle
def saddle():
    m = Weapon(0)
    M = seat()
    x, z = np.linspace(-1, 1, 41), np.linspace(-.47, .43, 40)

    def top(x_, z_):
        """The leather: a dip to sit in, a high back, a pommel in front, and long flaps down both sides."""
        side = np.abs(x_)
        crown = .115 + .235 * np.exp(-((z_ + .345) / .085) ** 2) * np.sqrt(np.clip(1 - (side / .30) ** 2, 0, 1)) + .125 * np.exp(-((z_ - .315) / .070) ** 2) * np.exp(-(side / .10) ** 2)
        pad = .030 * np.exp(-((side - .17) / .07) ** 2) * np.exp(-((z_ - .12) / .16) ** 2)
        fall = np.maximum(side - .15, 0)
        return crown + pad - 1.15 * fall ** 1.35 - .5 * np.maximum(side - .40, 0)

    def sheet(wide, front, rear, lift, tile, repeat, off=0.):
        q = np.linspace(-1, 1, 49)
        t = np.linspace(0, 1, 44)
        px, pz = np.meshgrid(q * wide, rear + (front - rear) * t)
        # rounded corners
        pz = (pz - (front + rear) / 2) * (1 - .22 * np.abs(px / wide) ** 4) + (front + rear) / 2
        p = np.stack([px, top(px, pz) + lift - off, pz], -1)
        dy, dx = np.gradient(p, axis=(0, 1))
        n = unit(np.cross(dy, dx))
        n *= np.sign(n[..., 1:2])
        u = np.abs((np.stack([np.broadcast_to(q * repeat[0], px.shape), np.broadcast_to(t[:, None] * repeat[1], px.shape)], -1) % 2) - 1)
        m.panel(p, Y, tile, u)
        m.vertices[-1][:, 16] = .9
        edge = lambda e, d: np.concatenate([e[0], e[:, -1][1:], e[-1][::-1][1:], e[:, 0][::-1][1:]]) + d
        rim, rn = edge(p, 0), edge(n, 0)
        out = unit((rim - rim.mean(0)) * (1, 0, 1))
        m.panel(np.stack([rim, rim + .006 * out - .008 * rn, rim - .022 * rn]), out, tile)
        # a sewn roll along the edge
        a = np.linspace(0, tau, 7)
        m.panel(np.stack([rim + (np.cos(k) * out + np.sin(k) * rn) * .0085 for k in a]), out + rn, HIDE)
    sheet(.60, .47, -.50, -.014, BUFF, (3.3, 3.1))
    sheet(.44, .40, -.44, .004, HIDE, (2.3, 2.7))
    # stuffed leather under both ends, down to the dragon's back
    for pz, s, tile in ((.440, 1, BUFF), (-.470, -1, BUFF)):
        q = np.linspace(-.50, .50, 41)
        rim = np.stack([q, top(q, np.full(41, pz * .92)) - .016, np.full(41, pz) - s * .20 * np.abs(q) ** 2.2], 1)
        rows = [rim + (0, -d, 0) + s * Z * (.030 * np.sin(pi * min(1, d / .22)) - .10 * max(0, d - .10)) for d in np.linspace(0, .52, 14)]
        n = np.broadcast_to(s * Z + .2 * Y, rim.shape)
        m.panel(np.stack(rows), n, tile, np.stack(np.broadcast_arrays(np.abs((q * 3) % 2 - 1)[None], np.linspace(0, 1, 14)[:, None]), -1))
        m.vertices[-1][:, 16] = np.repeat(np.linspace(.9, .35, 14), 41)
    # quilting stitches on the seat, nails along the back
    for s in (-1, 1):
        for k in np.linspace(-.30, .30, 13):
            q = np.array([k * .82, 0, -.345 + .05 * abs(k)])
            q[1] = top(q[0], q[2] - .050) + .008
            q[2] -= .050
            if s > 0: rivet(m, q, unit(np.array([0, .55, -1.])), .0068, BRASS)
        for k in np.linspace(-.28, .28, 9):
            q = np.array([.405 * s, 0, k])
            q[1] = top(q[0], k) + .006
            rivet(m, q, unit(np.array([.8 * s, 1, 0])), .0068, BRASS)
    # straps that hold it on, front and rear, down out of sight round the body
    for pz in (-.24, .22):
        for s in (-1, 1):
            q = np.linspace(.36, .86, 14)
            path = np.stack([q * s, top(q, pz) + .010 - .55 * np.maximum(q - .55, 0), np.full(14, pz)], 1)
            n = unit(np.cross(np.gradient(path, axis=0), Z))
            n *= np.sign(n[:, 1:2])
            strip(m, path, .055, n, HIDE, .006)
            c = path[3] + .008 * n[3]
            d = unit(path[4] - path[2])
            for e in (-1, 1):
                m.lathe(c + e * .036 * Z, d, [(-.032, .0055), (.032, .0055)], BRASS, 8)
                m.lathe(c + e * .030 * d, Z, [(-.040, .0055), (.040, .0055)], BRASS, 8)
    # stirrups under the balls of the feet, on leathers from the seat
    for s, leg in ((1, 8), (-1, 14)):
        foot = M[leg + 2]
        sole = foot[:, :3] @ (REST[10] * (s, 0, 1) + (0, .012, .105)) + foot[:, 3]
        up, fwd = foot[:, :3] @ Y, foot[:, :3] @ Z
        across = foot[:, :3] @ X
        m.panel(np.stack([sole + across * a * .062 + fwd * b * .030 for b in (-1, 1) for a in (-1, 1)]).reshape(2, 2, 3) - .004 * up, up, IRON)
        m.panel(np.stack([sole + across * a * .062 + fwd * b * .030 for b in (-1, 1) for a in (-1, 1)]).reshape(2, 2, 3) - .012 * up, -up, IRON)
        a = np.linspace(-.08, pi + .08, 25)
        c = sole + up * .010 + across * (np.cos(a) * .070)[:, None] + up * (np.sin(a) * .135)[:, None]
        nn = np.broadcast_to(fwd, c.shape)
        strip(m, c, .024, unit(np.cross(np.gradient(c, axis=0), nn)) * -1, IRON, .005)
        head = sole + up * .148
        root = np.array([.24 * s, top(.24, .10) + .012, .10])
        t = np.linspace(0, 1, 16)[:, None]
        path = root * (1 - t) + head * t + np.array([.07 * s, .035, .0]) * np.sin(pi * t) * (1 - .3 * t)
        n = unit(np.cross(np.gradient(path, axis=0), Z))
        n *= np.sign(n[:, :1] * s)
        strip(m, path, .030, n, HIDE, .005)
    v, f = SA.data(m)
    v[:, 8], v[:, 12] = 0, 1
    smesh.write('rider_saddle', v, np.asarray(f).reshape(-1, 3))
    print('saddle', len(v), 'points', len(f), 'indices')


if __name__ == '__main__':
    with open(os.path.join(smesh.DATA, 'rider_seat.txt'), 'w', newline='\n') as out:
        for j, a, b, share, M in table(): out.write(f'{j} {a} {b} {share:g} ' + ' '.join(f'{x:.6f}' for x in M.ravel()) + '\n')
    saddle()
