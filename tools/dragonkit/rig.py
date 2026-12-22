"""Vermithor's skeleton, skin weights and posing. Bones rest unrotated in model space; a pose is a set of x, y, z turns in degrees."""
from sculpt import *; import vermithor_body as bb, vermithor_head as bh; from scipy.spatial.transform import Rotation as Ro
H, S = bb.H0, bb.HS; F = [bb.finger(k, 200) for k in range(bb.NF)]; JT = (0, .40, .73, 1.)
def _bones():
    b = {}; add = lambda n, p, h, t, r: b.__setitem__(n, (p, A(*h), A(*t), r)); sp = np.array(bb.SPINE)[::-1]; at = lambda z: (0, np.interp(z, sp[:, 0], sp[:, 1]), z); rad = lambda z: np.interp(z, sp[:, 0], sp[:, 2])
    add('root', None, (0, 0, 0), (0, .5, 0), .01); add('pelvis', 'root', at(-1.9), at(-3.0), .85); p = 'pelvis'
    for n, a, c in (('spine_01', -1.9, -.7), ('spine_02', -.7, .4), ('chest', .4, 1.6), ('neck_01', 1.6, 2.85), ('neck_02', 2.85, 4.1), ('neck_03', 4.1, 5.3)): add(n, p, at(a), at(c), rad((a + c) / 2)); p = n
    add('head', p, at(5.3), tuple(H + S * A(0, .4, 2.6)), .5); add('jaw', 'head', tuple(H + S * A(0, bh.JAW[0], bh.JAW[1])), tuple(H + S * bh.jaw(A(0, -.3, 2.9))), .5); add('mouth', 'head', tuple(H + S * A(0, -.25, 2.9)), tuple(H + S * A(0, -.3, 3.3)), .01); add('saddle', 'chest', (0, 5.86, 1.15), (0, 6.2, 1.15), .01); p = 'pelvis'; z = np.r_[-3.0, -4.6, -6.2, -7.8, -9.4, -11.0, -12.6, -14.2, -16.4]
    for i in range(8): add(f'tail_0{i + 1}', p, at(z[i]), at(z[i + 1]), rad((z[i] + z[i + 1]) / 2)); p = f'tail_0{i + 1}'
    for s, k in ((1, '_l'), (-1, '_r')):
        m = lambda q: tuple(A(*q) * [s, 1, 1]); L = [q for q, _ in bb.LEG]; add('thigh' + k, 'pelvis', m(L[0]), m(L[1]), .72); add('calf' + k, 'thigh' + k, m(L[1]), m(L[2]), .42); add('foot' + k, 'calf' + k, m(L[2]), m(L[3]), .30)
        for i, t in enumerate(bb.TOES): add(f'toe_0{i + 1}' + k, 'foot' + k, m(t[0]), m(t[2]), .2)
        add('clavicle' + k, 'chest', m((.4, 5.1, .9)), m(bb.SH), .6); add('upperarm' + k, 'clavicle' + k, m(bb.SH), m(bb.EL), .42); add('lowerarm' + k, 'upperarm' + k, m(bb.EL), m(bb.WR), .32); add('hand' + k, 'lowerarm' + k, m(bb.WR), m(bb.WR + A(.3, 0, .1)), .28); add('thumb' + k, 'hand' + k, m(bb.WR + A(0, .05, .15)), m(bb.WR + A(-.05, -.1, 1.2)), .17)
        for f in range(bb.NF):
            p = 'hand' + k
            for j in range(3): a, c = F[f][int(JT[j] * 199)], F[f][int(JT[j + 1] * 199)]; add(f'finger_{f + 1}{j + 1}' + k, p, m(a), m(c), .14); p = f'finger_{f + 1}{j + 1}' + k
    return b
BONES = _bones(); NAMES = list(BONES); IX = {n: i for i, n in enumerate(NAMES)}; N = len(NAMES); HEADS = np.stack([BONES[n][1] for n in NAMES]); PAR = [IX.get(BONES[n][0], -1) for n in NAMES]
CORE = ['pelvis', 'spine_01', 'spine_02', 'chest', 'neck_01', 'neck_02', 'neck_03', 'head'] + [f'tail_0{i}' for i in range(1, 9)]
def _seg(p, n): _, a, b, r = BONES[n]; e = b - a; t = sat(((p - a) @ e) / (e @ e)); return np.linalg.norm(p - a - t[:, None] * e, axis=1) / r
def body_weights(p, sharp=4.):
    """Distance-based weights for hide, plates and claws; arms and legs only pull on their own side."""
    W = np.full((len(p), N), 99.); x = p[:, 0]; W[:, IX['head']] = np.where(p[:, 2] > 4.7, _seg(p, 'head'), 99)
    for n in CORE[:-1]: W[:, IX[n]] = _seg(p, n) + (np.abs(x) > 1.8) * 50.
    for k, s in (('_l', 1), ('_r', -1)):
        for n in ('clavicle', 'upperarm', 'lowerarm', 'hand', 'thumb'): W[:, IX[n + k]] = _seg(p, n + k) + np.where((x * s > .35) & (p[:, 1] > 4.3 + .0 * x), 0, 50)
        for n in ('thigh', 'calf', 'foot', 'toe_01', 'toe_02', 'toe_03', 'toe_04'): W[:, IX[n + k]] = _seg(p, n + k) + np.where((x * s > .15) & (p[:, 1] < 4.9), 0, 50) + .25 * (n == 'thigh')
    D = W - W.min(1, keepdims=True); W = np.exp(-sharp * D); W[W < .01] = 0; return W / W.sum(1, keepdims=True)
def head_weights(p):
    """p in head space. The jaw takes everything on its own side of the bite; the neck fades in behind the skull."""
    W = np.zeros((len(p), N)); z = p[:, 2]; ang = np.arctan2(p[:, 1] - bh.JAW[0], z - bh.JAW[1]); mid = -bh.JAW[2] * .5; w = sstep(mid + .10, mid - .10, ang) * sstep(-.25, .5, z); low = sstep(.0, -.5, p[:, 1]) * sstep(-.3, .4, z); w = np.maximum(w, low * (ang < mid) * 1.); w = w * sstep(-.3, .3, z)
    b = body_weights(p * S + H, 3.); f = sstep(-.3, -1.2, z); b[:, [IX['jaw']]] = 0; W = b * f[:, None]; W[:, IX['jaw']] += w * (1 - f); W[:, IX['head']] += (1 - w) * (1 - f); return W / W.sum(1, keepdims=True)
def _chain(f, s, k): j = np.stack([1 - sstep(.34, .46, s), sstep(.34, .46, s) * (1 - sstep(.68, .78, s)), sstep(.68, .78, s)], 1); W = np.zeros((len(s), N)); W[:, [IX[f'finger_{f + 1}{q}' + k] for q in (1, 2, 3)]] = j; h = 1 - sstep(0, .05, s); W *= (1 - h)[:, None]; W[:, IX['hand' + k]] += h; return W
def finger_weights(kf, s, side): k = '_l' if side > 0 else '_r'; return sum(_chain(f, s, k) * (kf == f)[:, None] for f in range(bb.NF))
def wing_weights(ms, mt, mk, side):
    k = '_l' if side > 0 else '_r'; W = np.zeros((len(ms), N)); fl = bb.flank(); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(fl, axis=0), axis=1))]; g = np.linspace(0, 1, 400); fp = np.stack([np.interp(g * L[-1], L, fl[:, i]) for i in range(3)], 1) * [side, 1, 1]; fw = body_weights(fp, 3.)
    for n in [x for x in NAMES if x.startswith(('thigh', 'calf', 'foot', 'toe'))]: fw[:, IX[n]] = 0
    for _ in range(30): fw[1:-1] = (fw[:-2] + fw[1:-1] + fw[2:]) / 3
    fw /= fw.sum(1, keepdims=True)
    for q in range(bb.NF):
        i = np.flatnonzero(mk == q); s, t = ms[i], mt[i][:, None]; a = _chain(q, s, k); b = _chain(q + 1, s, k) if q < bb.NF - 1 else fw[(s * 399).astype(int)]; W[i] = a * (1 - t) + b * t
    i = np.flatnonzero(mk == bb.NF); s, t = ms[i], mt[i][:, None]; arm = np.zeros((len(i), N)); w = sstep(.38, .62, s); arm[:, IX['upperarm' + k]] = 1 - w; arm[:, IX['lowerarm' + k]] = w; ld = np.zeros((len(i), N)); ld[:, IX['chest']] = 1 - sstep(0, .5, s); ld[:, IX['hand' + k]] = sstep(.5, 1, s); ld[:, IX['upperarm' + k]] = 1 - ld.sum(1); W[i] = arm * (1 - t) + ld * t; return W
def pose(turns={}, move=(0, 0, 0)):
    """turns: bone → (x, y, z) degrees about the model's axes, applied on top of the parent. '_' names mean both sides, mirrored."""
    T = {}
    for n, r in turns.items():
        if n.endswith('_'): T[n + 'l'] = r; T[n + 'r'] = (r[0], -r[1], -r[2])
        else: T[n] = r
    M = np.tile(np.eye(4), (N, 1, 1))
    for i, n in enumerate(NAMES):
        R = np.eye(4); R[:3, :3] = Ro.from_euler('xyz', T.get(n, (0, 0, 0)), degrees=True).as_matrix(); R[:3, 3] = HEADS[i] - R[:3, :3] @ HEADS[i]
        if PAR[i] >= 0: R = M[PAR[i]] @ R
        else: R[:3, 3] += move
        M[i] = R
    return M
def skin(v, W, M):
    out = np.zeros((len(v), 3))
    for i in np.flatnonzero(W.any(0)): w = W[:, i]; j = np.flatnonzero(w); out[j] += (v[j] @ M[i][:3, :3].T + M[i][:3, 3]) * w[j, None]
    return out
