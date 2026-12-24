"""The horse's skeleton and its leg solver. Metres, Y up, facing +Z; every rest orientation is identity.

The mesh is Lyndon Daniels' CC0 "Realtime Ranchers" horse. `fit` puts it in game space and gives the
draught horse the longer cannon and neater hoof of a riding destrier. The same map places the joints.
"""
import numpy as np

SCALE, GROUND, CENTRE = .184, -5.01, -.75      # source units to metres; source z of the ground; source y that becomes z = 0
STRETCH, FROM = 1.14, -.6


def fit(v):
    v = np.array(v, float); x, y, z = v[..., 0].copy(), v[..., 1].copy(), v[..., 2].copy()
    low = np.clip((-3.95 - z) / .5, 0, 1); low = low * low * (3 - 2 * low)
    front = y < .6
    cx = np.where(front, 1.31, .97) * np.sign(x); cy = np.where(front, -1.9, 2.3)
    leg = (z < -3.4)
    k = np.where(leg, 1 - .16 * low, 1.)
    x = cx + (x - cx) * k; y = cy + (y - cy) * k
    z = np.where(z < FROM, FROM + (z - FROM) * STRETCH, z)
    base = FROM + (GROUND - FROM) * STRETCH
    return np.stack([x, z - base, -(y - CENTRE)], -1) * SCALE


# name, parent, source x, y, z
_J = [
    ('root', None, 0, CENTRE, GROUND), ('pelvis', 'root', 0, 2.6, 2.2), ('loin', 'pelvis', 0, 1.0, 1.9), ('chest', 'loin', 0, -1.0, 1.7),
    ('withers', 'chest', 0, -2.5, 1.9), ('neck1', 'withers', 0, -3.5, 2.05), ('neck2', 'neck1', 0, -4.55, 2.7), ('neck3', 'neck2', 0, -5.55, 3.25),
    ('head', 'neck3', 0, -6.35, 3.45), ('jaw', 'head', 0, -6.25, 2.75), ('ear_l', 'head', .35, -6.75, 3.95), ('ear_r', 'head', -.35, -6.75, 3.95),
    ('tail1', 'pelvis', 0, 4.45, 2.2), ('tail2', 'tail1', 0, 5.15, 1.1), ('tail3', 'tail2', 0, 5.45, -.4), ('tail4', 'tail3', 0, 5.5, -1.8),
]
for _s, _k in (('l', 1), ('r', -1)):
    _J += [('scapula_' + _s, 'withers', .7 * _k, -2.45, 2.55), ('humerus_' + _s, 'scapula_' + _s, 1.25 * _k, -3.4, .8), ('radius_' + _s, 'humerus_' + _s, 1.22 * _k, -2.5, -.4),
           ('cannon_' + _s, 'radius_' + _s, 1.27 * _k, -2.08, -2.35), ('pastern_' + _s, 'cannon_' + _s, 1.32 * _k, -1.72, -3.8), ('hoof_' + _s, 'pastern_' + _s, 1.31 * _k, -1.92, -4.5)]
for _s, _k in (('l', 1), ('r', -1)):
    _J += [('femur_' + _s, 'pelvis', .95 * _k, 3.1, 1.5), ('tibia_' + _s, 'femur_' + _s, 1.12 * _k, 2.45, -.1), ('hock_' + _s, 'tibia_' + _s, .96 * _k, 3.3, -2.05),
           ('hpastern_' + _s, 'hock_' + _s, .98 * _k, 2.85, -3.8), ('hhoof_' + _s, 'hpastern_' + _s, .96 * _k, 2.35, -4.45)]
_J += [('mane1', 'neck1', 0, -3.6, 3.3), ('mane2', 'neck2', 0, -4.7, 3.7), ('mane3', 'neck3', 0, -5.7, 3.9), ('forelock', 'head', 0, -7.0, 3.9)]
NAMES = [j[0] for j in _J]; ID = {n: i for i, n in enumerate(NAMES)}; PARENT = [ID[j[1]] if j[1] else -1 for j in _J]
REST = fit([j[2:] for j in _J]); REST[0] = 0
N = len(NAMES)
# where a hoof meets the ground: the centre of the sole and the toe, under each leg
LEGS = ('hl', 'hr', 'fl', 'fr')
SOLE, TOE = {}, {}
for _l, _x, _c, _t in (('fl', 1.31, -1.9, -2.42), ('fr', -1.31, -1.9, -2.42), ('hl', .96, 2.3, 1.52), ('hr', -.96, 2.3, 1.52)):
    SOLE[_l] = fit([_x, _c, GROUND]); TOE[_l] = fit([_x, _t, GROUND])


def rx(a): c, s = np.cos(a), np.sin(a); return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
def ry(a): c, s = np.cos(a), np.sin(a); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
def rz(a): c, s = np.cos(a), np.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
def bend(v, a):      # rx for a (y, z) pair
    c, s = np.cos(a), np.sin(a); return np.array([c * v[0] - s * v[1], s * v[0] + c * v[1]])
def angle(a, b): return np.arctan2(a[0] * b[1] - a[1] * b[0], a @ b)      # the bend that turns a towards b
def off(a, b): return REST[ID[b]] - REST[ID[a]]


class Pose:
    """World rotation and position of each joint. Set the trunk, then plant the legs."""
    def __init__(self):
        self.R = [np.eye(3)] * N; self.P = [r.copy() for r in REST]; self.slack = 0.

    def put(self, name, R=np.eye(3), shift=None):
        i, p = ID[name], PARENT[ID[name]]
        self.R[i] = self.R[p] @ R; self.P[i] = self.P[p] + self.R[p] @ (REST[i] - REST[p] + (0 if shift is None else shift))

    def leg(self, leg, at, pitch=0., pastern=None, knee=0., shoulder=0., turn=0.):
        """at: the sole's centre in the world. pitch: heel up is positive. pastern: its own angle. knee: how far it is folded. turn: the hoof's heading."""
        s, front = leg[1], leg[0] == 'f'
        top = 'scapula_' if front else 'femur_'; fet = 'pastern_' if front else 'hpastern_'; hoof = 'hoof_' if front else 'hhoof_'
        body = self.R[ID['withers' if front else 'pelvis']]; pi = ID['withers' if front else 'pelvis']
        yaw = turn if np.ndim(turn) else ry(turn); sole, toe = SOLE[leg], TOE[leg]; h0, f0 = REST[ID[hoof + s]], REST[ID[fet + s]]
        pastern = pitch if pastern is None else pastern
        pivot = toe if pitch > 0 else 2 * sole - toe
        P = np.asarray(at, float) + yaw @ (pivot - sole + rx(pitch) @ (h0 - pivot))
        F = P + yaw @ rx(pastern) @ (f0 - h0)
        # the fetlock, seen from the trunk at rest
        q = body.T @ (F - self.P[pi]) + REST[pi]
        if front:
            sc, sh = REST[ID[top + s]], REST[ID['humerus_' + s]]
            S = sc + rx(shoulder) @ (sh - sc); u = off('humerus_' + s, 'radius_' + s); r = off('radius_' + s, 'cannon_' + s); c = off('cannon_' + s, 'pastern_' + s)
            low = r[1:] + bend(c[1:], knee); up = u[1:]
            side, D = self._side(q - S, (u + r + c)[0]); a, b = np.hypot(*up), np.hypot(*low); d = np.hypot(*D)
            self.slack = max(self.slack, d - (a + b) * .9995); d = np.clip(d, abs(a - b) * 1.001, (a + b) * .9995)
            inner = np.arccos(np.clip((a * a + d * d - b * b) / (2 * a * d), -1, 1))
            hum = angle(up, bend(D / np.hypot(*D), inner))      # the elbow stays behind the line from shoulder to fetlock
            elbow = bend(up, hum); rad = angle(low, D / np.hypot(*D) * d - elbow)
            chain = [('scapula_', rx(shoulder)), ('humerus_', side @ rx(hum)), ('radius_', side @ rx(rad)), ('cannon_', side @ rx(rad + knee))]
        else:
            H = REST[ID[top + s]]; a, b, c = (off(m + s, n + s) for m, n in (('femur_', 'tibia_'), ('tibia_', 'hock_'), ('hock_', 'hpastern_')))
            side, D = self._side(q - H, (a + b + c)[0]); d = np.hypot(*D)
            reach = lambda f: a[1:] + bend(b[1:] + bend(c[1:], -f * self.HOCK), f)      # stifle and hock fold together, as the tendons make them
            lo, hi = -.46, 1.75; self.slack = max(self.slack, d - np.hypot(*reach(lo)))
            for _ in range(26):
                m = (lo + hi) / 2
                if np.hypot(*reach(m)) > d: lo = m
                else: hi = m
            f = (lo + hi) / 2; hip = angle(reach(f), D)
            chain = [('femur_', side @ rx(hip)), ('tibia_', side @ rx(hip + f)), ('hock_', side @ rx(hip + f - f * self.HOCK))]
        for n, R in chain:
            i, p = ID[n + s], PARENT[ID[n + s]]
            self.R[i] = body @ R; self.P[i] = self.P[p] + self.R[p] @ (REST[i] - REST[p])
        for n, R in ((fet, yaw @ rx(pastern)), (hoof, yaw @ rx(pitch))):
            i, p = ID[n + s], PARENT[ID[n + s]]; self.R[i] = R; self.P[i] = self.P[p] + self.R[p] @ (REST[i] - REST[p])
    HOCK = 1.04

    @staticmethod
    def _side(v, rest):      # swing the leg out of its plane so that it reaches sideways too
        drop = max(.05, -v[1]); a = np.arctan2(v[0] - rest, drop); side = rz(a); w = side.T @ v
        return side, w[1:]

    def matrices(self):
        out = np.zeros((N, 3, 4))
        for i in range(N): out[i, :, :3] = self.R[i]; out[i, :, 3] = self.P[i] - self.R[i] @ REST[i]
        return out
