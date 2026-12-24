"""The horse's skeleton and its leg solver. Metres, Y up, facing +Z; every rest orientation is identity.

The joints sit where they do in a living horse, inside the body drawn in sculpt.py. +X is the horse's left.
"""
import numpy as np
from sculpt import shrink, head as at_head, EAR0

_ear = tuple(EAR0 + [0, .015, 0]); _jaw = tuple(at_head(0, .125, .130))
# name, parent, x, y, z as drawn (before the back is closed up)
_J = [
    ('root', None, 0, 0, 0), ('pelvis', 'root', 0, 1.440, -.560), ('loin', 'pelvis', 0, 1.420, -.220), ('chest', 'loin', 0, 1.380, .100),
    ('withers', 'chest', 0, 1.360, .360), ('neck1', 'withers', 0, 1.340, .560), ('neck2', 'neck1', 0, 1.560, .680), ('neck3', 'neck2', 0, 1.760, .790),
    ('head', 'neck3', 0, 1.900, .915), ('jaw', 'head', *_jaw), ('ear_l', 'head', *_ear), ('ear_r', 'head', -_ear[0], *_ear[1:]),
    ('tail1', 'pelvis', 0, 1.480, -.880), ('tail2', 'tail1', 0, 1.240, -1.020), ('tail3', 'tail2', 0, .950, -1.060), ('tail4', 'tail3', 0, .650, -1.070),
]
for _s, _k in (('l', 1), ('r', -1)):
    _J += [('scapula_' + _s, 'withers', .110 * _k, 1.500, .380), ('humerus_' + _s, 'scapula_' + _s, .165 * _k, 1.150, .645), ('radius_' + _s, 'humerus_' + _s, .163 * _k, .955, .418),
           ('cannon_' + _s, 'radius_' + _s, .153 * _k, .515, .462), ('pastern_' + _s, 'cannon_' + _s, .150 * _k, .168, .445), ('hoof_' + _s, 'pastern_' + _s, .150 * _k, .075, .505)]
for _s, _k in (('l', 1), ('r', -1)):
    _J += [('femur_' + _s, 'pelvis', .125 * _k, 1.270, -.600), ('tibia_' + _s, 'femur_' + _s, .165 * _k, 1.010, -.430), ('hock_' + _s, 'tibia_' + _s, .140 * _k, .610, -.845),
           ('hpastern_' + _s, 'hock_' + _s, .135 * _k, .165, -.855), ('hhoof_' + _s, 'hpastern_' + _s, .135 * _k, .070, -.795)]
_J += [('mane1', 'neck1', 0, 1.800, .520), ('mane2', 'neck2', 0, 1.935, .670), ('mane3', 'neck3', 0, 2.005, .820), ('forelock', 'head', 0, 2.020, 1.000)]
NAMES = [j[0] for j in _J]; ID = {n: i for i, n in enumerate(NAMES)}; PARENT = [ID[j[1]] if j[1] else -1 for j in _J]
REST = np.array([[x, y, float(shrink(z))] for *_, x, y, z in _J]); N = len(NAMES)
# where a hoof meets the ground: the centre of the sole and the toe, under each leg
LEGS = ('hl', 'hr', 'fl', 'fr')
SOLE, TOE = {}, {}
for _l, _x, _h, _t in (('fl', .150, .443, .597), ('fr', -.150, .443, .597), ('hl', .135, -.855, -.701), ('hr', -.135, -.855, -.701)):
    _h, _t = float(shrink(_h)), float(shrink(_t)); SOLE[_l] = np.array([_x, 0, (_h + _t) / 2]); TOE[_l] = np.array([_x, 0, _t])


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
