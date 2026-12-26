"""Turn the bronze sculpt (vermithor_head.py, vermithor_body.py) into the body the enemy dragon Cindermaw wears in the game.

    python3 tools/dragonkit/vermithor_head.py HEAD.npz .013 1
    python3 tools/dragonkit/vermithor_body.py BODY.npz .027
    python3 tools/dragonkit/game.py HEAD.npz BODY.npz FOLDER

FOLDER is a staging project (Art/Textures, Content/StrandData) that already holds dragon_rust.sbone and .sanim. Only the skin changes: the mesh is
bent to lie on the skeleton that is there, so the clips, the moves of Core/StrandBeast.cpp, the saddle, the harness and the reins go on working.
Written: dragon_rust{,_lod1,_lod2}_{hide,wingskin}.smesh and T_Rust_{Hide,WingSkin}_{BaseColor,Normal,ORM}.jpg.
hide is the head as far back as the middle of the neck, wingskin is everything else, as before.
"""
import sys, struct, time
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from scipy.interpolate import PchipInterpolator
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from sculpt import A, nrm, sat, sstep, mix, noise
import rig, vermithor_body as bb, vermithor_head as bh
T0 = time.time(); say = lambda *a: print(f'[{time.time() - T0:6.1f}s]', *a, flush=True)
BIG = 1.6; H, S = bb.H0, bb.HS


# ---------------------------------------------------------------- the skeleton it has to fit
class Bones:
    def __init__(s, path):
        s.names, s.at, s.kind = [], [], []
        for line in open(path):
            q = line.split()
            if q[0] in ('mouth', 'saddle', 'stand', 'long'): setattr(s, q[0], np.array(q[1:], float)); continue
            s.names.append(q[0]); s.at.append([float(x) for x in q[2:5]]); s.kind.append((q[5], int(q[6])))
        s.at = np.array(s.at); s.n = len(s.names); s.ix = {n: i for i, n in enumerate(s.names)}
    def __getitem__(s, n): return s.ix['Bip002-' + n if 'Bip002-' + n in s.ix else n]
    def p(s, n): return s.at[s[n]]


def turn(a, b):
    """The smallest turn that carries direction a to b."""
    a, b = nrm(a), nrm(b); v = np.cross(a, b); c = a @ b; k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]]); return np.eye(3) + k + k @ k / (1 + c)
def segment(a, c, a2, c2, big=BIG):
    """The map that carries the bone a-c on to a2-c2: turned, enlarged, and stretched only along itself."""
    d = nrm(c - a); k = np.linalg.norm(c2 - a2) / np.linalg.norm(c - a) / big; M = turn(c - a, c2 - a2) @ (np.eye(3) + (k - 1) * np.outer(d, d)) * big; return M, a2 - M @ a


class Fit:
    """Where every point of the sculpt goes on the skeleton, and which joints carry it."""
    def __init__(s, B):
        s.B = B; p = B.p; sp = np.array(bb.SPINE)[::-1]; s.cy = lambda z: np.interp(z, sp[:, 0], sp[:, 1])
        # the middle line: sculpt z -> place on the skeleton
        jaw_s = H + S * A(0, bh.JAW[0], bh.JAW[1]); jaw_t = p('Ponytail1'); pitch = np.radians(-13.); R = np.array([[1, 0, 0], [0, np.cos(pitch), np.sin(pitch)], [0, -np.sin(pitch), np.cos(pitch)]]); s.head = (R * BIG, jaw_t - R @ jaw_s * BIG)
        neck = s.head[0] @ A(0, s.cy(5.3), 5.3) + s.head[1]
        keys = [(-16.4, 5.95, -26.2), (-13.2, *p('Tail7')[1:]), (-10.6, *p('Tail5')[1:]), (-7.5, *p('Tail3')[1:]), (-5.6, *p('Tail2')[1:]), (-4.1, *p('Tail1')[1:]), (-2.4, 6.05, -3.75), (-1.2, 6.25, -1.9), (.0, 6.45, .0), (.95, 6.75, 1.55), (1.9, 6.98, 3.1), (3.1, 6.72, 4.9), (4.3, 6.18, 6.45), (5.3, neck[1], neck[2])]
        k = np.array(keys); s.mid = PchipInterpolator(k[:, 0], k[:, 1:]); s.k = k; e = 1e-3; g = s.mid(k[-1, 0] - e); s.ends = k[0, 0], k[-1, 0]
        s.limb = {}
        for q, side in (('_l', 'L'), ('_r', 'R')):
            m = A(1 if side == 'L' else -1, 1, 1); b = rig.BONES; j = lambda n: p(f'{side}-{n}') * m      # everything is worked out on the left
            sh = mix(j('Clavicle'), j('UpperArm'), .52); L = [np.array(x[0], float) for x in bb.LEG]
            s.limb['clavicle' + q] = segment(*[np.asarray(x) * A(1, 1, 1) for x in b['clavicle_l'][1:3]], j('Clavicle') + A(-.1, .1, -.1), sh)
            s.limb['upperarm' + q] = segment(bb.SH, bb.EL, sh, j('Forearm')); s.limb['lowerarm' + q] = segment(bb.EL, bb.WR, j('Forearm'), j('Hand')); s.limb['hand' + q] = (s.limb['lowerarm' + q][0] / 1., s.limb['lowerarm' + q][1])
            th = b['thumb_l'] if 'thumb_l' in b else None
            if th is not None: s.limb['thumb' + q] = segment(th[1], th[2], j('Hand') + A(.05, -.35, .7), j('Finger52') + A(.1, -.3, .4))
            s.limb['thigh' + q] = segment(L[0], L[1], j('Thigh'), j('Calf')); s.limb['calf' + q] = segment(L[1], L[2], j('Calf'), j('Foot')); toes = np.mean([j(f'Toe{i}') for i in range(3)], 0); s.limb['foot' + q] = segment(L[2], L[3], j('Foot'), toes + A(0, .1, -.05))
            order = {1: 2, 2: 1, 3: 0}      # the sculpt counts its toes from the inside
            for i, t in enumerate(bb.TOES):
                a, c = np.array(t[0]), np.array(t[2])
                if i < 3: k = order[i + 1]; s.limb[f'toe_0{i + 1}' + q] = segment(a, c, mix(j(f'Toe{k}'), toes, .3), j(f'Toe{k}2') + .55 * (j(f'Toe{k}2') - j(f'Toe{k}1')))
                else: M, o = s.limb['foot' + q]; s.limb['toe_04' + q] = (M, o)
        s.fing = [s.curve(k) for k in range(bb.NF)]
    def curve(s, k):
        q = [s.B.p(n) for n in ('L-Hand', f'L-Finger{k}1', f'L-Finger{k}2')]; q[0] = q[0] + .35 * (s.B.p(f'L-Finger{k}') - q[0]); tip = q[2] + (q[2] - q[1]) * (.92, .82, .95, .85, .9)[k]; q = np.array(q + [tip]); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
        f = PchipInterpolator(L / L[-1], q); u = np.linspace(0, 1, 400); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(f(u), axis=0), axis=1))]; return f(np.interp(np.linspace(0, 1, 400), d / d[-1], u)), L[1:3] / L[-1]
    def along(s, k, t): c = s.fing[k][0]; return np.stack([np.interp(t, np.linspace(0, 1, 400), c[:, i]) for i in range(3)], -1)
    def core(s, p):
        """Trunk, neck and tail follow a bent middle line; the head goes on as one solid piece."""
        z = p[:, 2]; zc = z.clip(*s.ends); e = .05; c = s.mid(zc); a, b = s.mid((zc - e).clip(*s.ends)), s.mid((zc + e).clip(*s.ends)); d = nrm(b - a)      # y, z
        w0 = np.stack([s.cy(zc - e), zc - e], 1); w1 = np.stack([s.cy(zc + e), zc + e], 1); d0 = nrm(w1 - w0); ca = (d * d0).sum(1); sa = d0[:, 0] * d[:, 1] - d0[:, 1] * d[:, 0]
        ry, rz = p[:, 1] - s.cy(zc), z - zc; o = np.stack([p[:, 0] * BIG, c[:, 0] + BIG * (ca * ry - sa * rz), c[:, 1] + BIG * (sa * ry + ca * rz)], 1)
        h = p @ s.head[0].T + s.head[1]; return mix(o, h, sstep(4.7, 5.5, z)[:, None])
    def __call__(s, p, W):
        """p in the sculpt's body space, W the weights of its own bones."""
        core = [i for i, n in enumerate(rig.NAMES) if n + '' not in s.limb]; out = W[:, core].sum(1)[:, None] * s.core(p)
        for n, (M, o) in s.limb.items():
            if n not in rig.IX: continue
            w = W[:, rig.IX[n]]; i = np.flatnonzero(w)
            if len(i): m = A(1 if n.endswith('_l') else -1, 1, 1); out[i] += w[i, None] * ((p[i] * m) @ M.T + o) * m
        # the withers rise to meet the saddle, which was made for a higher back: a narrow ridge, so that the flaps of rider_saddle.smesh hang clear of it
        out[:, 1] += .60 * np.exp(-((out[:, 2] - 2.4) / 1.20) ** 2 - (out[:, 0] / .60) ** 2) * sstep(6.4, 8.0, out[:, 1])
        return out
    def chain(s, x, names, t, soft):
        """Weights along a chain of joints: x runs along it and joint i begins at t[i]. soft is how far each hands over, as a part of the bone."""
        W = np.zeros((len(x), s.B.n)); left = np.ones(len(x))
        for i in range(len(names) - 1, 0, -1): L = (t[i] - t[i - 1]) * soft; w = sstep(t[i] - L, t[i] + L * .8, x) * left; W[:, s.B[names[i]]] += w; left = left - w
        W[:, s.B[names[0]]] += left; return W
    def joints(s, p, q, W):
        """p on the sculpt, q the same points on the skeleton. Each bone of the sculpt hands its share to the joints that lie there."""
        B = s.B; out = np.zeros((len(p), B.n)); core = [i for i, n in enumerate(rig.NAMES) if n not in s.limb and n != 'jaw']; ch = [f'Tail{i}' for i in range(8, 0, -1)] + ['Tail', 'Spine', 'Spine1', 'Spine2', 'chest', 'Neck', 'Neck1', 'Neck2', 'head']
        t = np.array([B.p(n)[2] for n in ch]); t[8:10] = -4.3, -3.2; w = W[:, core].sum(1); i = np.flatnonzero(w); out[i] += w[i, None] * s.chain(q[i, 2], ch, t, .42); out[:, B['Ponytail1']] += W[:, rig.IX['jaw']]
        out_ = {}
        for n in s.limb:
            if n not in rig.IX: continue
            w = W[:, rig.IX[n]]; i = np.flatnonzero(w)
            if not len(i): continue
            side = 'L' if n.endswith('_l') else 'R'; x = np.abs(q[i, 0]); j = n[:-2]; one = lambda k: s.chain(x, [k], [0], .3)
            if j in ('clavicle', 'upperarm'): k = s.chain(x, [f'{side}-Clavicle', f'{side}-UpperArm'], [1.6, abs(B.p(f'{side}-UpperArm')[0]) - .25], .55)
            elif j == 'lowerarm': k = one(f'{side}-Forearm')
            elif j == 'hand': k = one(f'{side}-Hand')
            elif j == 'thumb': a = B.p(f'{side}-Hand'); k = s.chain(np.linalg.norm(q[i] - a, axis=1), [f'{side}-Hand', f'{side}-Finger5', f'{side}-Finger51', f'{side}-Finger52'], [0, .75, 1.7, 2.5], .4)
            elif j == 'thigh': k = one(f'{side}-Thigh')
            elif j == 'calf': k = one(f'{side}-Calf')
            elif j == 'foot' or j == 'toe_04': k = one(f'{side}-Foot')
            else: m = {'1': 2, '2': 1, '3': 0}[j[-1]]; a = [B.p(f'{side}-Toe{m}{e}') for e in ('', '1', '2')]; L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(a, axis=0), axis=1))]; d = nrm(a[2] - a[0]); k = s.chain((q[i] - a[0]) @ d, [f'{side}-Foot'] + [f'{side}-Toe{m}{e}' for e in ('', '1', '2')], [-.8, L[0], L[1], L[2]], .4)
            out[i] += w[i, None] * k
        return out


def smooth_weights(v, f, W, it):
    from scipy.sparse import coo_matrix, diags
    n = len(v); _, u = np.unique(np.round(v, 5), axis=0, return_inverse=True); u = u.ravel(); m = u.max() + 1; g = u[f]; e = np.concatenate([g[:, [0, 1]], g[:, [1, 2]], g[:, [2, 0]]]); e = np.concatenate([e, e[:, ::-1]]); M = coo_matrix((np.ones(len(e)), e.T), (m, m)).tocsr(); M.data[:] = 1; M = diags(1 / np.asarray(M.sum(1)).ravel().clip(1)) @ M
    X = np.zeros((m, W.shape[1])); X[u] = W
    for _ in range(it): X = .4 * X + .6 * (M @ X)
    X = X[u]; return X / X.sum(1, keepdims=True).clip(1e-9)


# ---------------------------------------------------------------- the light meshes
# Where things sit on the two textures, as u0, v0, u1, v1 with v downward.
EYE_AT = (.264, .61)      # the material lights the iris here, on both dragons
HEAD = dict(horn=(.005, .005, .105, .495), spike=[(.115 + .05 * i, .005, .157 + .05 * i, .495) for i in range(4)], teeth=(.005, .515, .105, .72), tongue=(.005, .74, .195, .995), skin=(.335, .004, .996, .996))
BODY = dict(web=(.527, .905, .622, .997), spike=[(.527 + .025 * i, .004, .547 + .025 * i, .40) for i in range(3)], claw=(.602, .004, .622, .40), digit=[(.527 + .0195 * i, .41, .5435 + .0195 * i, .895) for i in range(5)], skin=(.632, .003, .997, .997))
SAIL = [(0.003, a, .517, b) for a, b in ((.003, .195), (.202, .405), (.412, .615), (.622, .765), (.772, .925), (.932, .997))]      # wing skin: along the finger is u


class Shape:
    """A mesh in the making: where each vertex was on the sculpt, and where it is in the game."""
    def __init__(s): s.p, s.n, s.uv, s.f, s.W, s.src, s.c = [], [], [], [], [], [], 0
    def add(s, p, n, uv, f, W, src=None): s.p.append(p); s.n.append(n); s.uv.append(uv); s.f.append(f + s.c); s.W.append(W); s.src.append(p if src is None else src); s.c += len(p)
    def get(s): return [np.concatenate(x) for x in (s.p, s.n, s.uv, s.f, s.W)]
def normals(p, f, weld=True):
    u = np.unique(np.round(p, 4), axis=0, return_inverse=True)[1].ravel() if weld else np.arange(len(p)); t = p[f]; fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); n = np.zeros((u.max() + 1, 3))
    for i in range(3): np.add.at(n, u[f[:, i]], fn)
    return nrm(n[u] + 1e-12)


def halve(v, f, count, rounds):
    """The left half of a skin, its scales smoothed away and its triangles thinned out. The edge lies exactly on the middle plane."""
    import fast_simplification as fs; from sculpt import relax
    x = relax(v, f, rounds, .7); keep = (x[f][:, :, 0] > -2e-3).all(1); g = f[keep]; u, g = np.unique(g, return_inverse=True); g = g.reshape(-1, 3); x = x[u]; mid = np.abs(x[:, 0]) < 4e-3; x[mid, 0] = 0
    p, t, hard = x, g, 4
    while len(t) > count * 1.06 and hard < 12: p, t = fs.simplify(p.astype(np.float32), t.astype(np.uint32), target_count=count, agg=hard); hard += 2
    p, t = p.astype(float), t.astype(np.int64)
    # an open edge drifts a little when it is thinned: put it back
    e = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1); k, c = np.unique(e, axis=0, return_counts=True); rim = np.unique(k[c == 1]); rim = rim[p[rim, 0] < .035]; p[rim, 0] = 0; return p, t


def unwrap(p, f, box, size, smooth=3):
    """Lay a skin flat inside a box of the texture. Returns which vertex each new one came from, the triangles and the places."""
    import xatlas; from scipy.signal import fftconvolve; from scipy.ndimage import binary_dilation; from skimage.draw import polygon; from sculpt import relax
    q = relax(p, f, smooth, .6); q[p[:, 0] == 0, 0] = 0; w, h = (box[2] - box[0]) * size, (box[3] - box[1]) * size; at = xatlas.Atlas(); at.add_mesh(q.astype(np.float32), f.astype(np.uint32)); co, po = xatlas.ChartOptions(), xatlas.PackOptions(); co.max_iterations = 3; co.max_cost = 6.; co.normal_deviation_weight = 1.2; co.roundness_weight = .02; co.normal_seam_weight = 1.; po.texels_per_unit = 40.; at.generate(co, po)
    m, g, uv = at[0]; m, g = m.astype(np.int64), g.astype(np.int64); uv = np.asarray(uv, float) * [at.width, at.height] / 40; e = np.concatenate([g[:, [0, 1]], g[:, [1, 2]]]); n, lab = connected_components(coo_matrix((np.ones(len(e)), e.T), (len(m), len(m)))); C = []
    # the library packs into squares only: pack the pieces into the box ourselves, biggest first, as low as each will go
    for c in range(n):
        i = np.flatnonzero(lab == c); t = g[lab[g[:, 0]] == c]; back = np.full(len(m), -1); back[i] = np.arange(len(i)); x = uv[i]; a = min((np.ptp(x @ [[np.cos(o), -np.sin(o)], [np.sin(o), np.cos(o)]], axis=0).prod(), o) for o in np.linspace(0, np.pi / 2, 18, endpoint=False))[1]; x = x @ np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]]); C.append((i, x - x.min(0), back[t]))
    C.sort(key=lambda c: -np.ptp(c[1], axis=0).max()); area = sum(np.abs(np.cross(*(np.c_[c[1][c[2][:, a]] - c[1][c[2][:, 0]], np.zeros(len(c[2]))] for a in (1, 2)))[:, 2]).sum() / 2 for c in C); cell = 6; gw, gh = int(w // cell), int(h // cell); d = np.sqrt(w * h * .86 / area)
    while True:
        full = np.zeros((gh, gw), bool); out = np.zeros_like(uv); ok = True
        for i, x, t in C:
            best = None
            for r in range(4):
                y = [x, np.c_[x[:, 1].max() - x[:, 1], x[:, 0]], x.max(0) - x, np.c_[x[:, 1], x[:, 0].max() - x[:, 0]]][r] * d / cell; sh = np.ceil(y.max(0)).astype(int) + 2; M = np.zeros((sh[1] + 1, sh[0] + 1), bool)
                if M.shape[0] > gh or M.shape[1] > gw: continue
                for a in t: k = polygon(y[a, 1] + 1, y[a, 0] + 1, M.shape); M[k] = True
                k = np.round(y).astype(int) + 1; M[k[:, 1], k[:, 0]] = True; M = binary_dilation(M, np.ones((3, 3))); free = fftconvolve(full.astype(np.float32), M[::-1, ::-1].astype(np.float32), 'valid') < .5; z = np.argwhere(free)
                if len(z):
                    z = z[0]; s = z[0] + M.shape[0]
                    if best is None or s < best[0]: best = (s, z, y, M)
            if best is None: ok = False; break
            _, z, y, M = best; full[z[0]:z[0] + M.shape[0], z[1]:z[1] + M.shape[1]] |= M; out[i] = (y + 1 + z[::-1]) * cell
        if ok: break
        d *= .965
    say('unwrapped', len(p), '->', len(m), 'pieces', n, f'{d / BIG:.0f} texels a metre, {100 * area * d * d / (w * h):.0f}% used'); return m, g, out / size + [box[0], box[1]]


def borrow(p, f, full):
    """Texture places for a lighter skin, taken from the full one: each triangle belongs to the piece it lies on, each corner to the nearest place in it."""
    g, n = full['f'], len(full['p']); lab = connected_components(coo_matrix((np.ones(2 * len(g)), np.concatenate([g[:, [0, 1]], g[:, [1, 2]]]).T), (n, n)))[1]; m = 4; W = np.array([(i, j, m - i - j) for i in range(m + 1) for j in range(m + 1 - i)]) / m
    q = (full['p'][g][:, None] * W[None, ..., None]).sum(2).reshape(-1, 3); t = (full['uv'][g][:, None] * W[None, ..., None]).sum(2).reshape(-1, 2); c = np.repeat(lab[g[:, 0]], len(W)); nn = np.repeat(nrm(np.cross(full['p'][g[:, 1]] - full['p'][g[:, 0]], full['p'][g[:, 2]] - full['p'][g[:, 0]])), len(W), 0); x = p[f]; fn = nrm(np.cross(x[:, 1] - x[:, 0], x[:, 2] - x[:, 0]))
    size = np.bincount(lab); tree = cKDTree(np.c_[q, nn * .12]); near = tree.query(np.c_[x.mean(1), fn * .12], k=12)[1]; own = c[near]; big = own[np.arange(len(f)), np.argmax(size[own] * (np.arange(12) < 12), 1)]
    m_, uv, out = [], [], np.empty_like(f); k = 0
    for a in np.unique(big):
        i = big == a; v, j = np.unique(f[i], return_inverse=True); own = c == a; uv.append(t[own][cKDTree(q[own]).query(p[v])[1]]); m_.append(v); out[i] = j.reshape(-1, 3) + k; k += len(v)
    return np.concatenate(m_), out, np.concatenate(uv)


def mirror(p, uv, f): return np.concatenate([p, p * [-1, 1, 1]]), np.concatenate([uv, uv]), np.concatenate([f, f[:, ::-1] + len(p)])


def pieces(d, k, extra=1):
    """The separate solids of one kind: horns, spikes, teeth. Each is rings of nu points from root to tip and one point at the very tip."""
    v, f, s, r, o = (d[f'{k}_{q}'] for q in 'vfsro'); start = np.flatnonzero(np.r_[True, (np.diff(o, axis=0) != 0).any(1)]); end = np.r_[start[1:], len(v)]; out = []
    for a, b in zip(start, end):
        nu = int((s[a:b] == s[a]).sum()); m = (b - a - 1) // nu
        if nu * m + 1 != b - a: continue
        out.append((v[a:b - 1].reshape(m, nu, 3).astype(float), v[b - 1].astype(float), s[a:b - 1:nu].astype(float), float(r[a]), o[a].astype(float)))
    return out
def solid(piece, at, sides, box, sink=0.):
    """A light copy of one solid: rings at the given parts of its length, and a point."""
    P, tip, s, r, o = piece; m, nu, _ = P.shape; ring = [int(round(x * (m - 1))) for x in at]; col = np.round(np.arange(sides + 1) / sides * nu).astype(int); mid = P.mean(1); q = P[ring][:, col % nu]; n = nrm(q - mid[ring][:, None]); t = np.array([s[i] for i in ring]); k = len(ring)
    u = box[0] + (box[2] - box[0]) * (np.arange(sides + 1) / sides); uv = np.stack(np.broadcast_arrays(u[None], (box[1] + (box[3] - box[1]) * t)[:, None]), -1); i, j = np.meshgrid(np.arange(k - 1), np.arange(sides), indexing='ij'); a = (i * (sides + 1) + j).ravel(); w = sides + 1
    f = [np.stack([a, a + 1, a + w + 1], 1), np.stack([a, a + w + 1, a + w], 1)]; e = (k - 1) * w; c = k * w; j = np.arange(sides); f.append(np.stack([e + j, e + j + 1, c + j], 1)); f = np.concatenate(f)
    # the root goes down into the skin; a horn, which lies along the head, is also drawn in towards the middle of it
    axis = nrm(mid[min(m - 1, max(1, m // 8))] - mid[0]); wide = np.linalg.norm(q[0] - mid[0], axis=1).mean(); q[0] -= axis * wide * min(sink, .4)
    if sink > 1: inward = nrm(A(0, mid[0][1] - .12, mid[0][2]) - mid[0]); q[0] += inward * wide * sink; q[1] += inward * wide * sink * .3
    p = np.concatenate([q.reshape(-1, 3), np.tile(tip, (sides, 1))]); n = np.concatenate([n.reshape(-1, 3), nrm(n[-1, :-1] + n[-1, 1:])]); uv = np.concatenate([uv.reshape(-1, 2), np.stack([(u[1:] + u[:-1]) / 2, np.full(sides, box[3])], 1)])
    x = p[f]; good = (np.cross(x[:, 1] - x[:, 0], x[:, 2] - x[:, 0]) * n[f].sum(1)).sum() >= 0; return p, n, uv, f if good else f[:, ::-1]


class Skins:
    """Skin of head and body, thinned and laid flat once per detail level, and what everything planted in it needs to know."""
    LEVEL = [dict(body=24000, head=9000, horn=((0, .12, .3, .5, .7, .86, .96), 9), spike=((0, .38, .74), 5), teeth=((0, .5, .82), 6), claw=((0, .2, .45, .7, .9), 8), small=0., web=(5, 4), digit=(18, 7), sail=(15, 26), sail0=(6, 14), body_soft=7),
             dict(body=7000, head=2600, horn=((0, .3, .65, .9), 6), spike=((0, .55), 3), teeth=((0, .6), 4), claw=((0, .4, .8), 5), small=.36, web=(3, 2), digit=(10, 5), sail=(9, 16), sail0=(4, 8), body_soft=9),
             dict(body=3000, head=900, horn=((0, .45), 4), spike=((0,), 3), teeth=((0,), 3), claw=((0, .5), 4), small=.72, web=(2, 2), digit=(7, 4), sail=(6, 11), sail0=(3, 5), body_soft=12)]


def build(h, b, B, level, full=None):
    """One detail level: the two shapes with places, normals, texture places and joint weights, and the unwrapped skins the textures are painted on. The lighter levels use the places of the full one."""
    F = Fit(B); L = Skins.LEVEL[level]; hide, wing = Shape(), Shape(); keep = {}; four = B.n; sad = B.at[B['chest']]
    # ---- skin
    say('level', level); bp, bf = halve(b['v'], b['f'], L['body'], L['body_soft']); hp, hf = halve(h['v'] * S + H, h['f'], L['head'], 3); hp0 = (hp - H) / S; inside = h['inside'][cKDTree(h['v']).query(hp0, workers=-1)[1]]
    say('skins', len(bf) * 2, len(hf) * 2)
    def dress(shape, p, f, box, W, tag):
        m, g, uv = borrow(p, f, full[tag]) if full else unwrap(p, f, box, 4096); keep[tag] = dict(p=p[m], f=g, uv=uv, n=normals(p, f, False)[m]); P, U, G = mirror(p[m], uv, g); w = np.concatenate([W, W[:, SWAP]])[np.r_[m, m + len(p)]]; q = F(P, w); J = F.joints(P, q, w); shape.add(q, normals(q, G), U, G, J); return cKDTree(P), w, J, q
    bw = smooth_weights(bp, bf, rig.body_weights(bp), 5); hw = smooth_weights(hp, hf, rig.head_weights(hp0), 1); bt = dress(wing, bp, bf, BODY['skin'], bw, 'body'); ht = dress(hide, hp, hf, HEAD['skin'], hw, 'head')
    # ---- everything planted in the skin goes as one stiff piece with the spot it stands on
    seat = B.saddle + [0, 1.4, 1.05]
    def plant(shape, items, near, at, sides, boxes, scale=None, small=0., head=False, spare=True, sink=.4):
        if small: long = np.array([np.linalg.norm(x[1] - x[0][0].mean(0)) for x in items]); items = [x for x, l in zip(items, long) if l >= np.quantile(long, small)]
        n = 0
        for x in items:
            if scale: x = (x[0] * S + H, x[1] * S + H, x[2], x[3], x[4] * S + H)
            if head: w = rig.head_weights((x[4][None] - H) / S); J = None
            else: i = near[0].query(x[4])[1]; w, J = near[1][i:i + 1], near[2][i:i + 1]
            p, nn, uv, f = solid(x, at, sides, boxes[int(x[3] * 997) % len(boxes)], sink); root = F(x[4][None], w)[0]; e = .02; M = np.stack([(F(x[4][None] + d, w)[0] - root) / e for d in np.eye(3) * e], 1); U_, _, V_ = np.linalg.svd(M); R = U_ @ V_ * BIG; q = (p - x[4]) @ R.T + root
            if spare and q[:, 1].max() > root[1] + .02 and abs(root[0]) < 1.05 and root[1] > seat[1] - 1.6 and (abs(root[2] - seat[2]) < 1.25 or abs(root[2] - 6.1) < .30): continue      # the rider sits here, and the harness lies there
            if J is None: J = F.joints(x[4][None], root[None], w)
            shape.add(q, nrm(nn @ R.T), uv, f, np.tile(J, (len(q), 1))); n += len(f)
        return n
    n = [plant(hide, pieces(h, 'horn'), None, *L['horn'], [HEAD['horn']], True, head=True, sink=1.6), plant(hide, pieces(h, 'teeth'), None, *L['teeth'], [HEAD['teeth']], True, head=True), plant(hide, pieces(h, 'plate'), ht, *L['spike'], HEAD['spike'], True, L['small']),
         plant(wing, pieces(b, 'plate'), bt, *L['spike'], BODY['spike'], None, L['small']), plant(wing, pieces(b, 'claw'), bt, *L['claw'], [BODY['claw']]), plant(wing, pieces(b, 'crest'), bt, *L['spike'], BODY['spike'])]
    say('horns, teeth, head spikes, body spikes, claws, crest:', n)
    # tongue
    import fast_simplification as fs; tp, tf = fs.simplify(h['tv'], h['tf'].astype(np.uint32), target_count=(700, 200, 60)[level]); tp, tf = tp.astype(float), tf.astype(np.int64); lo, hi = tp.min(0), tp.max(0); x0, y0, x1, y1 = HEAD['tongue']; uv = np.stack([x0 + (x1 - x0) * (tp[:, 0] - lo[0]) / (hi[0] - lo[0]), y0 + (y1 - y0) * (tp[:, 2] - lo[2]) / (hi[2] - lo[2])], 1); w = np.zeros((len(tp), rig.N)); w[:, rig.IX['jaw']] = 1; q = F(tp * S + H, w); hide.add(q, normals(q, tf), uv, tf, F.joints(tp, q, w))
    # eyes: the iris fills a small disc round EYE_AT
    nu, nv = ((9, 20), (6, 12), (4, 8))[level]; a, t = np.meshgrid(np.linspace(0, np.pi * .75, nu), np.linspace(0, 2 * np.pi, nv + 1), indexing='ij'); rr = a / .80; ru = np.where(rr < 1, rr * .024, .024 + (rr - 1) * .008)
    for sd in (1, -1):
        z = nrm(bh.LOOK + A(-.12, -.04, .15)); x = nrm(np.cross(A(0, 1, 0), z)); y = np.cross(z, x); n0 = (np.sin(a) * np.cos(t))[..., None] * x + (np.sin(a) * np.sin(t))[..., None] * y + np.cos(a)[..., None] * z; p = (bh.EYE + n0 * bh.ER * (1 + .055 * np.exp(-(a / .5) ** 2))[..., None]).reshape(-1, 3) * [sd, 1, 1]
        i, j = np.meshgrid(np.arange(nu - 1), np.arange(nv), indexing='ij'); c = (i * (nv + 1) + j).ravel(); f = np.concatenate([np.stack([c, c + nv + 1, c + nv + 2], 1), np.stack([c, c + nv + 2, c + 1], 1)]); f = f if sd > 0 else f[:, ::-1]; uv = np.stack([EYE_AT[0] + ru * np.cos(t), EYE_AT[1] - ru * np.sin(t)], -1).reshape(-1, 2)
        w = np.zeros((len(p), rig.N)); w[:, rig.IX['head']] = 1; q = F.core(p * S + H); hide.add(q, normals(q, f), uv, f, F.joints(p, q, w))
    # ---- web between the crest's spines
    g = 416; nt, nu = L['web']; ti, ui = np.round(np.linspace(0, 25, nt)).astype(int), np.round(np.linspace(0, 15, nu)).astype(int); x0, y0, x1, y1 = BODY['web']; i, j = np.meshgrid(np.arange(nt - 1), np.arange(nu - 1), indexing='ij'); c = (i * nu + j).ravel(); wf = np.concatenate([np.stack([c, c + 1, c + nu + 1], 1), np.stack([c, c + nu + 1, c + nu], 1)])
    for k in range(len(b['xv']) // g):
        p = b['xv'][k * g:(k + 1) * g].reshape(26, 16, 3)[ti][:, ui].reshape(-1, 3).astype(float); o = b['xo'][k * g:(k + 1) * g].reshape(26, 16, 3)[ti][:, ui].reshape(-1, 3); near = bt[0].query(o)[1]; w, J = bt[1][near], bt[2][near]; q = F(p, w)
        if abs(q[:, 2].mean() - seat[2]) < 1.5 or abs(q[:, 2].mean() - 6.1) < .5: continue
        uv = np.stack(np.broadcast_arrays(x0 + (x1 - x0) * (ti / 25)[:, None], y1 + (y0 - y1) * (ui / 15)[None]), -1).reshape(-1, 2); two(wing, q, normals(q, wf), uv, wf, J, .006)
    # ---- wing fingers and skin
    for k in range(bb.NF): digit(wing, b, F, k, L['digit'])
    sails = [Sail(b, k) for k in range(6)]
    for k, s in enumerate(sails): s.make(wing, F, bt, *(L['sail'] if k < 5 else L['sail0']))
    keep['sails'] = sails; keep['fit'] = F; return hide, wing, keep


SWAP = np.array([rig.IX[n[:-2] + ('_r' if n.endswith('_l') else '_l')] if n.endswith(('_l', '_r')) else i for i, n in enumerate(rig.NAMES)])
def two(shape, p, n, uv, f, J, thick):
    """A thin skin has two faces, each lit from its own side."""
    shape.add(p + n * thick, n, uv, f, J); shape.add(p - n * thick, -n, uv, f[:, ::-1], J)
def flip_joints(B, J):
    if not hasattr(B, 'swap'):
        B.swap = np.arange(B.n); L = B.ix['Bip002-L-Clavicle']; R = B.ix['Bip002-R-Clavicle']; hand = lambda a, i: B.ix[f'Bip002-{a}-{i}']
        for n in ('Clavicle', 'UpperArm', 'Forearm', 'Hand', 'Finger5', 'Finger51', 'Finger52'): B.swap[hand('L', n)], B.swap[hand('R', n)] = hand('R', n), hand('L', n)
        for k in range(5):
            for a, c in (('L', 'R'), ('R', 'L')):
                for e in ('', '1', '2'): B.swap[hand(a, f'Finger{k}{e}')] = hand(c, f'Finger{k}{e}')
                for e in range(1, 5): B.swap[hand(a, f'Finger{k}2') + 1 + e] = hand(c, f'Finger{k}2') + 1 + e
        for i, n in enumerate(B.names):
            if n.startswith(('Bip002-L-Thigh', 'Bip002-L-Calf', 'Bip002-L-Foot', 'Bip002-L-Toe')): r = B.ix[n.replace('-L-', '-R-')]; B.swap[i], B.swap[r] = r, i
    return J[:, B.swap]
def finger_joints(F, k, s, aux):
    """Weights along finger k, or along the row of joints in the skin beside it."""
    B = F.B; n = B[f'L-Finger{k}2']; c = [B['L-Hand']] + ([n + 2, n + 3, n + 4] if aux else [B[f'L-Finger{k}'], B[f'L-Finger{k}1'], n]); t = F.fing[k][1]; T = [-.05, .035, t[0], t[1]]; W = np.zeros((len(s), B.n)); left = np.ones(len(s))
    for i in (3, 2, 1): L = .05 if i > 1 else .03; w = sstep(T[i] - L, T[i] + L, s) * left; W[:, c[i]] += w; left = left - w
    W[:, c[0]] += left; return W


def digit(shape, b, F, k, size):
    i = np.flatnonzero(b['dk'] == k); v, s = b['dv'][i].astype(float), b['ds'][i]; m = (len(i) - 1) // 72; P = v[:-1].reshape(m, 72, 3); t = s[:-1:72]; n, sides = size; fr = np.linspace(0, .985, n); ring = np.round(fr * (m - 1)).astype(int); col = np.round(np.arange(sides + 1) / sides * 72).astype(int) % 72; c = bb.finger(k, 400); u = np.linspace(0, 1, 400); at = lambda C, x: np.stack([np.interp(x, u, C[:, q]) for q in range(3)], -1); d = lambda C, x: nrm(at(C, np.minimum(x + .01, 1)) - at(C, np.maximum(x - .01, 0)))
    box = BODY['digit'][k]; p, nn, uv, f = solid((P, v[-1], t, 0., v[0]), fr, sides, box); T = np.r_[np.repeat(t[ring], sides + 1), np.full(sides, 1.)]; q = np.empty_like(p); qn = np.empty_like(p); G = F.fing[k][0]
    for x in np.unique(T): j = T == x; R = turn(d(c, x), d(G, x)); q[j] = (p[j] - at(c, x)) @ R.T * BIG + at(G, x); qn[j] = nn[j] @ R.T
    J = finger_joints(F, k, T, False); shape.add(q, qn, uv, f, J); shape.add(q * [-1, 1, 1], qn * [-1, 1, 1], uv, f[:, ::-1], flip_joints(F.B, J))


class Sail:
    """One panel of wing skin. Its torn edge is followed by the last row of points, so the tears are really there."""
    def __init__(s, b, k):
        i = np.flatnonzero(b['mk'] == k); s.k = k; ms = b['ms'][i]; s.n = 260 if k == 5 else int(9.5 / .022); s.m = len(i) // s.n; g = lambda a: a[i].reshape(s.n, s.m, *a.shape[1:]).astype(float); s.p, s.s, s.t, s.w = g(b['mv']), g(b['ms']), g(b['mt']), g(b['mw']); used = np.zeros(len(b['mv']), bool); used[b['mf'].ravel()] = True; u = used[i].reshape(s.n, s.m)
        s.end = np.array([(np.argmin(u[4:, j]) + 3 if not u[4:, j].all() else s.n - 1) for j in range(s.m)]) / (s.n - 1) if k < 5 else np.ones(s.m); s.box = SAIL[k]
    def grid(s, a, y, x):
        """Look a value up at row y and column x, both 0 to 1."""
        from scipy.ndimage import map_coordinates; c = np.stack([y * (s.n - 1), x * (s.m - 1)]); return np.stack([map_coordinates(a[..., q], c, order=1, mode='nearest') for q in range(a.shape[-1])], -1) if a.ndim == 3 else map_coordinates(a, c, order=1, mode='nearest')
    def make(s, shape, F, body, rows, cols):
        # columns crowd where the edge turns, so that notches keep their corners
        d = np.abs(np.gradient(s.end)) * 6 + 1 / s.m * 1.; c = np.r_[0, np.cumsum(d)]; x = np.interp(np.linspace(0, 1, cols), c / c[-1], np.linspace(0, 1, len(c))) if s.k < 5 else np.linspace(0, 1, cols); y = np.linspace(0, 1, rows); Y, X = np.meshgrid(y, x, indexing='ij'); X0 = np.broadcast_to(np.linspace(0, 1, cols), X.shape); X = mix(X0, X, sstep(.2, .9, Y)); Y = Y * s.grid(np.tile(s.end, (s.n, 1)), 0 * X, X)
        Y, X = Y.ravel(), X.ravel(); p = s.grid(s.p, Y, X); S_, T = s.grid(s.s, Y, X), s.grid(s.t, Y, X); k = s.k; b0 = s.box; uv = np.stack([b0[0] + (b0[2] - b0[0]) * Y, b0[1] + (b0[3] - b0[1]) * X], 1); i, j = np.meshgrid(np.arange(rows - 1), np.arange(cols - 1), indexing='ij'); a = (i * cols + j).ravel(); f = np.concatenate([np.stack([a, a + 1, a + cols + 1], 1), np.stack([a, a + cols + 1, a + cols], 1)])
        if k == 5: near = body[0].query(p)[1]; w = rig.wing_weights(S_, T, np.full(len(p), 5), 1); q = F(p, w); J = F.joints(p, q, w); J = J * (1 - sstep(.0, .4, 1 - T) * 0)[:, None]
        else:
            sc = [.13, .15, .16, .17, .30][k]; se = S_ * (1 - sc * np.sin(np.pi * T) ** .72 * S_ ** 1.5); u = np.linspace(0, 1, 400); at = lambda C, x: np.stack([np.interp(x, np.linspace(0, 1, len(C)), C[:, z]) for z in range(3)], -1)
            def even(C): l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]; return at(C, np.interp(u, l / l[-1], np.linspace(0, 1, len(C))))
            A0 = even(bb.finger(k, 400)); A1 = F.fing[k][0]
            if k < 4: B0, B1 = even(bb.finger(k + 1, 400)), F.fing[k + 1][0]; e1 = finger_joints(F, k + 1, se, False)
            else:
                B0 = even(bb.flank()); near = body[0].query(B0)[1]; fw = body[1][near]; r = np.linspace(0, 1, 400)
                for _ in range(60): fw[1:-1] = (fw[:-2] + fw[1:-1] + fw[2:]) / 3
                B1 = F(B0, fw); fj = F.joints(B0, B1, fw); e1 = np.stack([np.interp(se, u, fj[:, z]) for z in range(fj.shape[1])], 1)
            t = T[:, None]; q = mix(at(A1, se), at(B1, se), t) + (p - mix(at(A0, se), at(B0, se), t)) * BIG; m = .42; h0 = sat(1 - T / m); h2 = sat((T - m) / (1 - m)); J = finger_joints(F, k, se, False) * h0[:, None] + e1 * h2[:, None] + finger_joints(F, k, se, True) * (1 - h0 - h2)[:, None]
        n = normals(q, f); up = np.sign(n[:, 1].sum()) or 1; f = f if up > 0 else f[:, ::-1]; n = n * up; two(shape, q, n, uv, f, J, .012); m = [-1, 1, 1]; two(shape, q * m, n * m, uv, f[:, ::-1], flip_joints(F.B, J), .012)


def write(path, shape):
    p, n, uv, f, W = shape.get(); good = np.linalg.norm(n, axis=1) > .5; n[~good] = n[good][cKDTree(p[good]).query(p[~good])[1]]; j = np.argsort(-W, axis=1)[:, :4]; w = np.take_along_axis(W, j, 1); w[w < .004] = 0; w /= w.sum(1, keepdims=True); v = np.hstack([p, n, uv, j, w, np.ones((len(p), 1))]).astype('<f4'); assert np.isfinite(v).all() and f.max() < len(v)
    a = np.linalg.norm(np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]]), axis=1); f = f[a > 1e-8]; path.write_bytes(b'SMSH' + struct.pack('<II', len(v), f.size) + v.tobytes() + f.astype('<u4').tobytes()); say(path.name, len(v), 'points', len(f), 'triangles')


# ---------------------------------------------------------------- painting
# The formulas are those of mats.py, which the pictures of the sculpt were made with, worked out per texel.
from numba import njit, prange
@njit(cache=True)
def _h(x, y, z, k): n = (x * 73856093) ^ (y * 19349663) ^ (z * 83492791) ^ (k * 2654435761); n = (n ^ (n >> 13)) * 1274126177 & 0xffffffff; n = (n ^ (n >> 16)) * 668265263 & 0xffffffff; return ((n ^ (n >> 15)) & 0xffffff) / 16777216.
@njit(cache=True)
def _g(x, y, z, a, b, c): h = int(_h(x, y, z, 0) * 12); u = a if h < 8 else b; v = b if h < 4 else (a if h in (9, 11) else c); return (u if h & 1 == 0 else -u) + (v if h & 2 == 0 else -v)
@njit(parallel=True, cache=True)
def fbm(p, scale, octaves, rough):
    """Smooth noise about .5, like the noise node in Blender."""
    out = np.zeros(len(p), np.float32)
    for i in prange(len(p)):
        x, y, z = p[i, 0] * scale, p[i, 1] * scale, p[i, 2] * scale; s = 0.; amp = 1.; tot = 0.
        for o in range(octaves):
            X, Y, Z = int(np.floor(x)), int(np.floor(y)), int(np.floor(z)); a, b, c = x - X, y - Y, z - Z; u, v, w = a * a * a * (a * (a * 6 - 15) + 10), b * b * b * (b * (b * 6 - 15) + 10), c * c * c * (c * (c * 6 - 15) + 10); r = 0.
            for q in range(8):
                e, f, g = q & 1, (q >> 1) & 1, q >> 2; r += (u if e else 1 - u) * (v if f else 1 - v) * (w if g else 1 - w) * _g(X + e, Y + f, Z + g, a - e, b - f, c - g)
            s += r * amp; tot += amp; amp *= rough; x = x * 2 + 13.7; y = y * 2 + 5.3; z = z * 2 + 9.1
        out[i] = .5 + .5 * s / tot * .982
    return out
@njit(parallel=True, cache=True)
def cells(p, scale, width):
    """1 on the lines between irregular cells, 0 a little way off them."""
    out = np.zeros(len(p), np.float32)
    for i in prange(len(p)):
        x = p[i] * scale; I = np.floor(x); best = 9e9; m0 = m1 = m2 = 0.
        for q in range(27):
            c0, c1, c2 = int(I[0]) + q % 3 - 1, int(I[1]) + q // 3 % 3 - 1, int(I[2]) + q // 9 - 1; a, b, c = c0 + _h(c0, c1, c2, 1) - x[0], c1 + _h(c0, c1, c2, 2) - x[1], c2 + _h(c0, c1, c2, 3) - x[2]; d = a * a + b * b + c * c
            if d < best: best = d; m0, m1, m2 = a, b, c
        e = 9e9
        for q in range(125):
            c0, c1, c2 = int(I[0]) + q % 5 - 2, int(I[1]) + q // 5 % 5 - 2, int(I[2]) + q // 25 - 2; a, b, c = c0 + _h(c0, c1, c2, 1) - x[0], c1 + _h(c0, c1, c2, 2) - x[1], c2 + _h(c0, c1, c2, 3) - x[2]; u, v, w = a - m0, b - m1, c - m2; l = u * u + v * v + w * w
            if l > 1e-9: e = min(e, ((a + m0) * u + (b + m1) * v + (c + m2) * w) * .5 / np.sqrt(l))
        t = min(1., max(0., 1 - e / width)); out[i] = t * t * (3 - 2 * t)
    return out
def ramp(x, stops): at = [q[0] for q in stops]; c = np.array([np.broadcast_to(q[1], 3) for q in stops], float); return np.stack([np.interp(x, at, c[:, i]) for i in range(3)], -1)
def lay(c, f, over): return c + (np.asarray(over) - c) * np.asarray(f)[..., None]
def warped(p, scale, amount): return p + (np.stack([fbm(p + 17.3 * q, scale, 4, .5) for q in range(3)], -1) - .5) * amount * 2
def srgb(c): c = np.clip(c, 0, 1); return np.where(c < .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)


class Sheet:
    """One set of textures: colour (linear), bumps, and shade, roughness, metal."""
    def __init__(s, size): s.n = size; s.col = np.zeros((size, size, 3), np.float32); s.nor = np.zeros((size, size, 3), np.float32); s.nor[..., 2] = 1; s.orm = np.zeros((size, size, 3), np.float32); s.on = np.zeros((size, size), bool)
    def rect(s, box):
        """The texels in a box, and how far each is across and down it."""
        a, b, c, d = (int(round(x * s.n)) for x in box); y, x = np.mgrid[b:d, a:c]; return (y, x), ((x + .5) / s.n - box[0]) / (box[2] - box[0]), ((y + .5) / s.n - box[1]) / (box[3] - box[1])
    def put(s, at, col, orm, nor): s.col[at], s.orm[at], s.nor[at], s.on[at] = col, orm, nor, True
    def save(s, stem, trim=1.):
        from PIL import Image; from scipy.ndimage import distance_transform_edt
        i = distance_transform_edt(~s.on, return_distances=False, return_indices=True); c, n, o = (a[i[0], i[1]] for a in (s.col, s.nor, s.orm)); n = n / np.linalg.norm(n, axis=-1, keepdims=True)
        for a, k in ((srgb(c), 'BaseColor'), (n * .5 + .5, 'Normal'), (np.clip(o, 0, 1), 'ORM')): Image.fromarray((a * 255 + .5).astype(np.uint8)).save(f'{stem}_{k}.jpg', quality=95, subsampling=0)
        say(stem.name, 'mean colour', (srgb(c)[s.on].mean(0) * 255).round())


def slope(h, box, n, size, strength):
    """Bumps from a height map laid over a box: size is how many metres it is across and down."""
    gy, gx = np.gradient(h); return np.stack([-gx * h.shape[1] / size[0] * strength, -gy * h.shape[0] / size[1] * strength, np.ones_like(h)], -1)


def texels(k, n):
    """Every texel an unwrapped skin covers: where it lies, and its triangle and place within that."""
    own = np.full((n, n), -1, np.int32); bar = np.zeros((n, n, 2), np.float32); _raster(k['uv'] * n, k['f'], own, bar); y, x = np.nonzero(own >= 0); t = k['f'][own[y, x]]; b = bar[y, x]; b = np.c_[1 - b.sum(1), b]; return (y, x), t, b
@njit(cache=True)
def _raster(q, f, own, bar):
    n = own.shape[0]
    for t in range(len(f)):
        a, b, c = q[f[t, 0]], q[f[t, 1]], q[f[t, 2]]; d = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(d) < 1e-9: continue
        for y in range(max(0, int(min(a[1], b[1], c[1])) - 1), min(n - 1, int(max(a[1], b[1], c[1])) + 1) + 1):
            for x in range(max(0, int(min(a[0], b[0], c[0])) - 1), min(n - 1, int(max(a[0], b[0], c[0])) + 1) + 1):
                u, v = x + .5 - a[0], y + .5 - a[1]; s = (u * (c[1] - a[1]) - v * (c[0] - a[0])) / d; r = (v * (b[0] - a[0]) - u * (b[1] - a[1])) / d
                if s > -1e-3 and r > -1e-3 and s + r < 1.001: own[y, x] = t; bar[y, x, 0] = s; bar[y, x, 1] = r


def tint(x): return mix(A(1, 1, 1), A(1.36, .75, .57), sstep(1.65, 5.1, np.abs(x))[..., None])      # what the material multiplies the wings by
def paint_skin(sheet, k, v, f, col, wet, metal, edge, scale, net, rough, dark):
    """Skin: colour and scales from the nearest point of the full sculpt, small folds and wear on top. scale is metres on the sculpt per unit of v."""
    from sculpt import relax
    at, t, b = texels(k, sheet.n); say('texels', len(b)); p = np.einsum('nij,ni->nj', k['p'][t], b); n = nrm(np.einsum('nij,ni->nj', k['n'][t], b)); a, c = k['p'][t[:, 1]] - k['p'][t[:, 0]], k['p'][t[:, 2]] - k['p'][t[:, 0]]; u, w = k['uv'][t[:, 1]] - k['uv'][t[:, 0]], k['uv'][t[:, 2]] - k['uv'][t[:, 0]]; d = u[:, 0] * w[:, 1] - u[:, 1] * w[:, 0]; d = np.where(np.abs(d) < 1e-14, 1e-14, d)[:, None]
    du = nrm((a * w[:, 1:] - c * u[:, 1:]) / d); dv = nrm((c * u[:, :1] - a * w[:, :1]) / d); del a, c, u, w, d
    V = v; hn = normals(V, f, False); hollow = np.zeros(len(V), np.float32); x = V
    for r, g in ((6, 9.), (24, 5.)): x = relax(x, f, r, .7); hollow += g * np.einsum('ij,ij->i', x - V, hn) / scale
    tree = cKDTree(V); D, I = tree.query(p.astype(np.float32), k=4, workers=-1); W = 1 / (D ** 2 + (2e-3) ** 2); W /= W.sum(1, keepdims=True); get = lambda a: np.einsum('nk...,nk->n...', a[I].astype(np.float32), W); say('looked up')
    c, we, me, ed, ho, N = get(col), get(wet), get(metal), get(edge), get(hollow), nrm(get(hn)); N = nrm(np.where((np.einsum('ij,ij->i', N, n) < .1)[:, None], n, N)); P = p.astype(np.float64)
    cav = sat(ho * 1.); mid = fbm(P, 16., 6, .62); fine = fbm(P, 90., 4, .65); q = warped(P, 9., .05); n1 = cells(q, net, .13) * (1 - .8 * we); pale = sstep(.50, .64, fbm(P, 1.3, 5, .6))
    c = c * dark * mix(A(1, 1, 1), A(.62, .42, .42), we[:, None]); c = c * mix(1., ramp(mid, [(.28, .66), (.72, 1.32)]), .5); c = lay(c, n1 * (.62 - .62 * pale), c * A(.30, .28, .28)); c = lay(c, n1 * pale * (.40 - .40 * we), A(.075, .055, .035)); c = lay(c, sstep(.56, .74, fine) * .28, c * A(1.8, 1.7, 1.5)); c = lay(c, sstep(.3, .9, cav) * .7, A(.008, .006, .005)); high = sat(-ho * 1.); c = c * (1 + .55 * high * (1 - we))[:, None]
    ro = np.maximum(rough + (mid - .5) * .55 + (1 - ed) * .20 - we * .38 - me * .12, .16); ao = sat(1 - .62 * cav); h = mid + .3 * fine - .55 * n1; e = .006
    # the small folds as bumps: noise once more, a step along each side of the texture
    gu, gv = ((fbm(P + g * e, 16., 6, .62) - mid) + .3 * (fbm(P + g * e, 90., 4, .65) - fine) - .55 * (cells(q + g * e, net, .13) - n1) for g in (du, dv)); lift = .0045
    m = np.stack([np.einsum('ij,ij->i', N, du) - gu / e * lift, np.einsum('ij,ij->i', N, dv) - gv / e * lift, np.maximum(np.einsum('ij,ij->i', N, n), .15)], -1); return at, p, c, np.stack([ao, ro, me * .62], -1), nrm(m)


def paint_horn(sheet, box, size, seed, root, mid, tip, rough, scale=1., soft=1.):
    at, u, v = sheet.rect(box); r = size[0] / 6.283; a = u * 6.283; P = np.stack([np.cos(a) * r + seed * 3.7, v * size[1], np.sin(a) * r], -1).reshape(-1, 3); sh = u.shape; F = P * [1, .22, 1]; big, fib, pit = fbm(P, 5 * scale, 5, .6).reshape(sh), fbm(warped(F, 9., .03), 38 * scale, 5, .7).reshape(sh), fbm(P, 120 * scale, 4, .6).reshape(sh)
    c = ramp(sat(v + (big - .5) * .55), [(.05, root), (.62, mid), (1., tip)]); c = c * mix(1., ramp(fib, [(.3, .45), (.7, 1.6)]), .75); dark = sstep(.14, .0, v); c = lay(c, dark * .6, A(.012, .009, .007)); h = fib + .4 * pit; sheet.put(at, c, np.stack([1 - .55 * dark, np.clip(rough + (fib - .5) * .5, .1, 1), 0 * v], -1), slope(h, box, sheet.n, size, .012 / scale * soft))


def bake(h, b, keep, folder, size=4096, dark=.7):
    F = keep['fit']; folder.mkdir(parents=True, exist_ok=True); X = lambda p: np.abs(p[:, 0]) * 1.0
    # head
    s = Sheet(size); at, p, c, o, n = paint_skin(s, keep['head'], h['v'] * S + H, h['f'], h['col'], h['wet'], h['metal'], h['edge'], 1., 46., .48, dark); s.put(at, c, o, n)
    paint_horn(s, HEAD['horn'], (.5, 1.5), 1, (.022, .017, .013), (.075, .057, .038), (.20, .155, .10), .45)
    for i, q in enumerate(HEAD['spike']): paint_horn(s, q, (.22, .5), 5 + i, (.014, .010, .008), (.036, .026, .017), (.15, .11, .068), .42, 1.6)
    at, u, v = s.rect(HEAD['teeth']); P = np.stack([np.cos(u * 6.283) * .05, v * .3, np.sin(u * 6.283) * .05], -1).reshape(-1, 3); nn, f = fbm(P, 30, 5, .6).reshape(u.shape), fbm(P, 150, 4, .6).reshape(u.shape); c = ramp(v + (nn - .5) * .45, [(.15, (.10, .055, .026)), (.40, (.34, .235, .125)), (.75, (.60, .50, .34)), (1., (.66, .59, .46))]); c = lay(c, sstep(.60, .72, f), c * A(.55, .45, .35)); s.put(at, c, np.stack([.45 + .55 * sstep(0, .3, v), .20 + .22 * nn, 0 * v], -1), slope(nn, None, 0, (.3, .3), .006))
    at, u, v = s.rect(HEAD['tongue']); P = np.stack([u * .5, v * 1.4, 0 * u], -1).reshape(-1, 3); nn, f = fbm(P, 9, 5, .6).reshape(u.shape), cells(P, 60., .2).reshape(u.shape); s.put(at, mix(A(.065, .018, .018), A(.17, .052, .046), sstep(.3, .7, nn)[..., None]) * (1 - .5 * sstep(.35, .5, np.abs(u - .5)))[..., None], np.stack([1 - .4 * f, .20 + .25 * nn, 0 * u], -1), slope(nn - .3 * f, None, 0, (.5, 1.4), .012))
    # eye: the middle is the iris, a copper ring round an upright slit, then dark wet skin
    r = .046; at, u, v = s.rect((EYE_AT[0] - r, EYE_AT[1] - r, EYE_AT[0] + r, EYE_AT[1] + r)); x, y = (u * 2 - 1) * r / .024, -(v * 2 - 1) * r / .024; a = np.hypot(x, y); th = np.arctan2(y, x); V = np.stack([np.cos(th) * 2.4, np.sin(th) * 2.4, a * .8], -1).reshape(-1, 3); fib = fbm(V, 7., 7, .7).reshape(u.shape); inner, outer = A(.86, .42, .07), A(.38, .09, .014)
    c = ramp(a + (fib - .5) * .5, [(.12, inner), (.55, (inner + outer) / 2), (.85, outer), (1., (.05, .012, .006))]); c = c * mix(1., ramp(fib, [(.32, .22), (.68, 1.9)]), .75); c = lay(c, sstep(1.12, .92, np.abs(x / .16) ** 1.5 + np.abs(y / .80) ** 1.5), A(.0015, .001, .001)); c = lay(c, sstep(.98, 1.08, a), A(.030, .013, .010)); flat = np.zeros((*u.shape, 3)) + [0, 0, 1]; s.put(at, c, np.stack([0 * a + 1, .10 + .0 * a, 0 * a], -1), flat); s.save(folder / 'T_Rust_Hide')
    # body
    s = Sheet(size); k = keep['body']; at, p, c, o, n = paint_skin(s, k, b['v'].astype(np.float64), b['f'], b['col'], b['wet'], b['metal'], b['edge'], 1., 30., .50, dark); s.put(at, c / tint(X(p) * BIG), o, n)
    for i, q in enumerate(BODY['spike']): paint_horn(s, q, (.25, .6), 11 + i, (.014, .010, .008), (.038, .027, .018), (.15, .11, .068), .42, 1.2)
    paint_horn(s, BODY['claw'], (.6, 1.), 21, (.030, .024, .019), (.026, .021, .018), (.10, .08, .06), .32)
    at, u, v = s.rect(BODY['web']); up = 1 - v; P = np.stack([u * 2.7, up * .4, 0 * u], -1).reshape(-1, 3); st, m = fbm(P * [3.3, .9, 1], 4., 5, .5).reshape(u.shape), fbm(P, 7., 6, .65).reshape(u.shape); w = sstep(0, .22, u) * sstep(1, .78, u) * sstep(.02, .35, up) * sstep(1.02, .7, up); c = mix(A(.030, .018, .012), A(.085, .034, .016), w[..., None]) * mix(1., ramp(st, [(.3, .4), (.7, 1.5)]), .6); s.put(at, c, np.stack([.6 + .4 * w, 0 * u + .5, 0 * u], -1), slope(st + m, None, 0, (.4, .6), .012))
    for i, q in enumerate(BODY['digit']):
        at, u, v = s.rect(q); P = np.stack([np.cos(u * 6.283) * .1 + i * 3, v * 9., np.sin(u * 6.283) * .1], -1).reshape(-1, 3); m, f = fbm(P, 9., 6, .62).reshape(u.shape), fbm(P, 60., 4, .6).reshape(u.shape); l = cells(warped(P * [1, .8, 1], 6., .06), 16., .16).reshape(u.shape); c = mix(A(.034, .023, .016), A(.105, .068, .038), sat(m * 1.6 - .3)[..., None]) * (1 - .55 * l)[..., None]; s.put(at, c / tint(np.full(u.shape, 9.)), np.stack([1 - .35 * l, .48 + .4 * (m - .5), 0 * u], -1), slope(m + .3 * f - .4 * l, None, 0, (.6, 9.), .02))
    for z in keep['sails']: paint_sail(s, z)
    s.save(folder / 'T_Rust_WingSkin')


def paint_sail(s, z):
    at, Y, X_ = s.rect(z.box); sh = Y.shape; y, x = Y.ravel(), X_.ravel(); P = z.grid(z.p, y, x); u, t, near = z.grid(z.s, y, x), z.grid(z.t, y, x), z.grid(z.w, y, x); vec = lambda a, b: np.stack([u * a, t * b, 0 * u + z.k * 3.1], -1)
    v1 = vec(2.0, 4.4); v1 = v1 + (np.stack([fbm(v1 + 9 * q, 1.2, 5, .5) for q in range(3)], -1) - .5) * [1.8, 1.8, 0]; vein = np.maximum(cells(v1, 1., .022), cells(v1, 2.9, .035) * .5); cr, cr2 = cells(warped(P, 3., .12), 9., .10), cells(warped(P, 7., .06), 27., .13); wr = fbm(warped(P, 1.4, .5), 7., 7, .72); big, mid, fine = fbm(P, .55, 6, .62), fbm(P, 4., 6, .68), fbm(P, 42., 4, .65)
    end = np.interp(x, np.linspace(0, 1, z.m), z.end); near = sstep(.75, .04, near); rim = sstep(.10, .0, end - y) if z.k < 5 else sstep(.94, 1., x); dk = sat(sstep(.40, .60, big) * .7 + near * .85 + rim * .75); dk = np.maximum(dk, sstep(.24, 0, u) * .8) * sstep(.15, .55, mid * .6 + wr * .5)
    # copper where the light comes through, near black by the bones and the torn edge
    c = mix(A(.160, .070, .030), A(.030, .016, .011), dk[:, None]); c = c * mix(1., ramp(wr, [(.36, .28), (.64, 1.7)]), .7); c = c * mix(1., ramp(mid, [(.30, .45), (.70, 1.55)]), .6); c = lay(c, vein * .55, A(.045, .018, .012)); c = lay(c, cr * .35, c * .32); c = lay(c, cr2 * .4, c * .33); c = lay(c, sstep(.60, .74, fine) * .25, A(.27, .16, .09)); c = c / tint(np.abs(P[:, 0]) * BIG)
    h = (wr * 1.6 + vein * .7 + mid * .8 + fine * .08 - cr * .3 - cr2 * .2).reshape(sh); L = np.linalg.norm(P.reshape(*sh, 3)[-1, sh[1] // 2] - P.reshape(*sh, 3)[0, sh[1] // 2]); W = np.linalg.norm(P.reshape(*sh, 3)[sh[0] * 3 // 4, -1] - P.reshape(*sh, 3)[sh[0] * 3 // 4, 0]); L, W = max(L, 1.), max(W, .5)
    hh, sx, sy = h, None, None; n = slope(h, None, 0, (L, W), .010); s.put(at, c.reshape(*sh, 3), np.stack([1 - .35 * cr - .3 * rim * 0, .42 + .30 * mid, 0 * u], -1).reshape(*sh, 3), n)


if __name__ == '__main__':
    head, body, out = dict(np.load(sys.argv[1])), dict(np.load(sys.argv[2])), Path(sys.argv[3]); data = out / 'Content/StrandData'; B = Bones(data / 'dragon_rust.sbone'); full = None
    for level, name in enumerate(('', '_lod1', '_lod2')):
        hide, wing, k = build(head, body, B, level, full); full = full or k; write(data / f'dragon_rust{name}_hide.smesh', hide); write(data / f'dragon_rust{name}_wingskin.smesh', wing)
    bake(head, body, full, out / 'Art/Textures')
