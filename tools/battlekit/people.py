"""Real human proportions, faces and hands for the playable characters.

Built on the MakeHuman base mesh, its shape targets, skins, eyes and hair, released to the public domain (CC0 1.0) by
Data Collection AB, Joel Palmius and Jonas Hauquier. Repackaged by the CC0 npm package ara3d-data:

  npm pack ara3d-data@1.4.0 && tar xzf ara3d-data-1.4.0.tgz && export PEOPLE_DATA=$PWD/package/assets

person(recipe) shapes one individual and settles them into the 17-bone game skeleton, fists closed for a weapon.
"""
import os, gzip, json, struct, glob
from kit import *
import soldiers as sol

DATA = os.environ.get('PEOPLE_DATA', '/tmp/w/dl/ara3d-data/package/assets') + '/'
_T = dict(Float32Array='f4', Uint32Array='u4', Uint16Array='u2', Int16Array='i2', Uint8Array='u1'); _cache = {}
def pack(f):
    if f not in _cache:
        b = gzip.open(DATA + f).read(); n = struct.unpack('<I', b[4:8])[0]; h = json.loads(b[8:8 + n]); a = b[8 + n:]
        _cache[f] = h['meta'], {x['name']: np.frombuffer(a, _T[x['type']], x['length'], x['offset']) for x in h['arrays']}
    return _cache[f]

def target(name):
    m, a = pack('targets.pack'); s, n, _ = m['targets'][name]; ax = lambda k: np.cumsum((a[k + 'lo'][s:s + n].astype(int) | a[k + 'hi'][s:s + n].astype(int) << 8)).astype(np.int64).astype(np.uint16).astype(np.int16)
    return np.cumsum(a['idx'][s:s + n].astype(int)), np.stack([ax(k) for k in 'xyz'], 1) * .001

def picture(name):
    """Largest copy of a texture, as linear-ready float RGB(A)."""
    from PIL import Image
    im = max((Image.open(f) for f in glob.glob(DATA + 'textures/**/' + name, recursive=True)), key=lambda i: i.size[0]); return np.asarray(im.convert('RGBA' if name.endswith('png') else 'RGB'), np.float32) / 255

def shape(r):
    """Base mesh vertices (decimetres) for a recipe: male, old, muscle, weight in 0..1, race weights, and named face targets."""
    m, a = pack('base.pack'); p = a['positions'].reshape(-1, 3).astype(float).copy(); names = pack('targets.pack')[0]['targets']
    def add(n, w):
        if abs(w) > 1e-4: i, d = target(n); p[i] += d * w
    tri = lambda v, lo, mid, hi: {lo: max(0, 1 - 2 * v), mid: 1 - abs(2 * v - 1), hi: max(0, 2 * v - 1)}
    for g, gw in (('male', r['male']), ('female', 1 - r['male'])):
        for age, aw in (('young', 1 - r['old']), ('old', r['old'])):
            for rc, rw in r.get('race', {'caucasian': 1}).items(): add(f'macrodetails/{rc}-{g}-{age}', gw * aw * rw)
            for mu, mw in tri(r['muscle'], 'minmuscle', 'averagemuscle', 'maxmuscle').items():
                for we, ww in tri(r['weight'], 'minweight', 'averageweight', 'maxweight').items(): add(f'macrodetails/universal-{g}-{age}-{mu}-{we}', gw * aw * mw * ww)
    for n, w in r.get('face', {}).items():
        hit = [t for t in names if t == n or ('/' in n and t in (n.replace('/', '/l-', 1), n.replace('/', '/r-', 1)))]
        assert hit, n; [add(t, w) for t in hit]
    e = r.get('mood', {}); U = 'expression/units/caucasian/'; b = e.get('brow', 0); fair = max(r.get('race', {'caucasian': 1}), key=lambda k: r.get('race', {'caucasian': 1})[k]); U = f'expression/units/{fair}/'
    for S in ('left', 'right'): add(U + f'eyebrows-{S}-' + ('down' if b > 0 else 'inner-up'), abs(b)); add(U + f'eye-{S}-slit', .6 * e.get('squint', 0))
    add(U + 'mouth-compression', e.get('press', 0)); return p

def skin_faces():
    """Quads of the body itself, mouth lining included, without the helper geometry."""
    import scipy.sparse as sp
    a = pack('base.pack')[1]; f = a['faceVerts'].reshape(-1, 4).astype(int); n = len(a['regions']); _, l = sp.csgraph.connected_components(sp.coo_matrix((np.ones(f.size - len(f)), (f[:, :3].ravel(), f[:, 1:].ravel())), shape=(n, n)), directed=False); return l[f[:, 0]] == np.bincount(l[a['regions'] < 255]).argmax()

MAP = [('root pelvis spine05', 'hips'), ('spine04 spine03', 'spine'), ('spine02 spine01 breast clavicle shoulder01', 'chest'), ('neck01 neck02 neck03', 'neck'), ('upperarm01 upperarm02', 'armA'), ('lowerarm01', 'armB'), ('lowerarm02', 'armB2'), ('wrist metacarpal finger', 'hand'), ('upperleg01 upperleg02', 'legA'), ('lowerleg01 lowerleg02', 'legB'), ('foot toe', 'foot')]
def _bone(n):
    side = n[-1] if n[-2:] in ('.L', '.R') else ''
    for ks, t in MAP:
        if any(n.startswith(k) for k in ks.split()): return t + (side if t[:3] in ('arm', 'han', 'leg', 'foo') else '')
    return 'head'

def frame(d, a):
    """Orthonormal frame with first axis along d and second near a."""
    d = nrm(d); a = nrm(a - d * (a @ d)); return np.stack([d, a, np.cross(d, a)], 1)

def person(r, grip=(1, 1)):
    """Returns dict(p, w17, faces, fuv, joints...) in game space at the bind pose."""
    m, a = pack('base.pack'); src = shape(r) * .1; J = {k: src[v].mean(0) for k, v in m['joints'].items()}; hd = lambda n: J[n + '____head']; n = len(src)
    # pose bookkeeping: every body bone gets an affine map from the shaped mesh to the game skeleton
    names = [b['name'] for b in m['bones']]; X = {}; eye = (hd('eye.L') + hd('eye.R')) / 2; ipd = hd('eye.L')[0] - hd('eye.R')[0]; k = r.get('head', 1.0) * .0635 / ipd * (1 if r['male'] > .5 else .97); k = np.clip(k, .96, 1.08)
    H = lambda M, s, t: (lambda q: (q - s) @ M.T + t); X['head'] = H(np.eye(3) * k, eye, A(0, 1.668, .078))
    base, top = hd('upperleg01.L') * A(0, 1, 1), hd('neck01'); tb, tt = A(0, .95, -.005), A(0, 1.49, -.022); sy = (tt - tb)[1] / (top - base)[1]; sx = .195 / hd('upperarm01.L')[0] * r.get('broad', 1); wide = r.get('girth', 1.0)
    def torso(q): y = (q[:, 1] - base[1]) * sy + tb[1]; t = sstep(1.18, 1.40, y); sc = mix(wide * mix(1, sx, .5), sx, t); zc = mix(base[2], top[2], sat((q[:, 1] - base[1]) / (top - base)[1])); zt = mix(tb[2], tt[2], sat((y - .95) / .54)); return np.stack([q[:, 0] * sc, y, (q[:, 2] - zc) * mix(wide, 1.04, t) + zt], 1)
    X['hips'] = X['spine'] = X['chest'] = torso; nk = hd('neck01'); hj = X['head'](hd('head')[None])[0]
    def neck(q): t = sat((q[:, 1] - nk[1]) / (hd('head') - nk)[1])[:, None]; return mix(torso(q), X['head'](q), t)
    X['neck'] = neck
    for s, S in ((1, 'L'), (-1, 'R')):
        mir = A(s, 1, 1); sh, el, wr = hd('upperarm01.' + S), hd('lowerarm01.' + S), hd('wrist.' + S); hp, kn, an = hd('upperleg01.' + S), hd('lowerleg01.' + S), hd('foot.' + S); T = lambda v: v * mir; kn1 = hd('finger3-1.' + S); acr = hd('finger2-1.' + S) - hd('finger5-1.' + S)
        def seg(a0, b0, a1, b1, up0, up1, girth=1.): F0, F1 = frame(b0 - a0, up0), frame(b1 - a1, up1); g = np.diag([np.linalg.norm(b1 - a1) / np.linalg.norm(b0 - a0), girth, girth]); return F1 @ g @ F0.T
        limb = r.get('limb', 1.0); fwd = A(0, 0, 1.); hand_d = nrm(T(sol.HA) - T(sol.WR)); Mh = frame(hand_d, fwd) @ np.diag([1, 1, 1.]) @ frame(kn1 - wr, acr).T * k * r.get('hand', 1.0)
        grip_c = kn1 + nrm(np.cross(kn1 - wr, acr)) * 0 ; pn = nrm(np.cross(kn1 - wr, acr)) * s; c0 = kn1 + pn * .030 - nrm(kn1 - wr) * .004; shift = T(sol.HA) - ((c0 - wr) @ Mh.T + T(sol.WR)); wr1 = T(sol.WR) + shift
        up0 = np.cross(el - sh, acr); X['armA' + S] = H(seg(sh, el, T(sol.SH), T(sol.EL), A(0, 0, 1), A(0, 0, 1), limb), sh, T(sol.SH)); Mb = seg(el, wr, T(sol.EL), wr1, A(0, 0, 1), A(0, 0, 1), limb); X['armB' + S] = H(Mb, el, T(sol.EL)); X['hand' + S] = H(Mh, wr, wr1)
        X['armB2' + S] = (lambda A_, B_: lambda q: mix(A_(q), B_(q), .5))(X['armB' + S], X['hand' + S]); X['legA' + S] = H(seg(hp, kn, T(sol.HI), T(sol.KN), fwd, fwd, limb), hp, T(sol.HI)); X['legB' + S] = H(seg(kn, an, T(sol.KN), T(sol.AN), fwd, fwd, limb), kn, T(sol.KN)); X['foot' + S] = H(np.eye(3) * 1.02, an, T(sol.AN))
        # curl the fingers round a shaft, in the unposed mesh, before the limb maps
        g = grip[0 if s > 0 else 1]; fd = nrm(kn1 - wr); ax_ = nrm(acr - fd * (acr @ fd))
        for f in range(1, 6):
            ch = [hd(f'finger{f}-{i}.{S}') for i in (1, 2, 3)]; ang = {1: (.35, .5, .75), 2: (1.15, 1.35, .75), 3: (1.2, 1.45, .8), 4: (1.25, 1.45, .8), 5: (1.3, 1.4, .8)}[f]; acc_ = (np.eye(3), np.zeros(3)); axis = -ax_ * s if f > 1 else nrm(-.35 * ax_ + -.75 * pn + .35 * fd) * s * float(os.environ.get("TH", 1))
            fwd_ = []
            for i in range(3):
                q = rot_axis(axis, ang[i] * g); c = ch[i]; M = (q, c - q @ c); acc_ = (acc_[0] @ M[0], acc_[0] @ M[1] + acc_[1]); fwd_.append(acc_)
            for i in range(3): X[f'finger{f}-{i + 1}.{S}'] = (lambda M_, B_: lambda q: B_(q @ M_[0].T + M_[1]))(fwd_[i], X['hand' + S])
    wo, wb, wv = a['wOff'], a['wBone'], a['wVal']; vi = np.repeat(np.arange(n), np.diff(wo)); tot = np.bincount(vi, wv, n); P = np.zeros((n, 3)); rn = [j[0] for j in sol.JOINTS]; W = np.zeros((n, len(rn)))
    for b in np.unique(wb): h = wb == b; nm = names[b]; tn = nm if nm in X else _bone(nm); q = X[tn](src[vi[h]]); np.add.at(P, vi[h], q * wv[h][:, None]); np.add.at(W[:, rn.index(tn if tn in rn else _bone(nm).replace('B2', 'B'))], vi[h], wv[h])
    ok = tot > 1e-6; P[ok] /= tot[ok][:, None]; W[ok] /= tot[ok][:, None]
    # helper geometry (eyes, lashes, hair helper) rides with the head
    P[~ok] = X['head'](src[~ok]); W[~ok] = 0; W[~ok, rn.index('head')] = 1
    fv = a['faceVerts'].reshape(-1, 4).astype(int); fu = a['uvs'].reshape(-1, 2)[a['faceUVs'].reshape(-1, 4)]
    return dict(p=P, w=W, fv=fv, fuv=fu, reg=a['regions'], src=src, k=k, X=X, J=J)

def rot_axis(a, t): x, y, z = nrm(a); c, s = math.cos(t), math.sin(t); C = 1 - c; return np.array([[c + x * x * C, x * y * C - z * s, x * z * C + y * s], [y * x * C + z * s, c + y * y * C, y * z * C - x * s], [z * x * C - y * s, z * y * C + x * s, c + z * z * C]])

def proxy(P, name):
    """Hair, eyes, brows or lashes fitted to a person: (verts, quads, per-corner uv, base vertex each point follows)."""
    m, a = pack(f'proxies/{name}.pack'); q = P['src'] * 10; ref = a['refs'].reshape(-1, 3).astype(int); w = a['weights'].reshape(-1, 3); sc = np.array([abs(q[i, k] - q[j, k]) / d for k, (i, j, d) in enumerate(m['scale'])])
    v = (q[ref] * w[..., None]).sum(1) + a['offsets'].reshape(-1, 3) * sc; v = P['X']['head'](v * .1); fv = a['faceVerts'].reshape(-1, 4).astype(int); return v, fv, a['uvs'].reshape(-1, 2)[a['faceUVs'].reshape(-1, 4)], ref[:, 0]

def subdivide(v, quads, fuv, W, times=1):
    """Catmull-Clark in Blender, keeping corner uvs and weights. Returns v, triangles, corner uv, W."""
    import bpy
    used, q = np.unique(quads, return_inverse=True); q = q.reshape(-1, 4); me = bpy.data.meshes.new('s'); me.from_pydata([(p[0], -p[2], p[1]) for p in v[used]], [], [list(dict.fromkeys(f)) for f in q.tolist()]); me.update()
    L = me.uv_layers.new(name='u').data; keep = [[list(f).index(x) for x in dict.fromkeys(f)] for f in q.tolist()]; L.foreach_set('uv', np.concatenate([fuv[i][k] for i, k in enumerate(keep)]).ravel())
    at = [me.attributes.new(f'w{j}', 'FLOAT', 'POINT') for j in range(W.shape[1])]; [a.data.foreach_set('value', W[used, j].astype(np.float32)) for j, a in enumerate(at)]
    o = bpy.data.objects.new('s', me); bpy.context.scene.collection.objects.link(o); m = o.modifiers.new('s', 'SUBSURF'); m.levels = m.render_levels = times; m.uv_smooth = 'PRESERVE_CORNERS'
    dg = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(dg); me2 = bpy.data.meshes.new_from_object(e); bpy.data.objects.remove(o); o = bpy.data.objects.new('t', me2); o.data.uv_layers.active_index = 0
    from kit import _read
    v2, f2, uv2 = _read(o); W2 = np.zeros((len(v2), W.shape[1]))
    for j in range(W.shape[1]): b = np.empty(len(v2), np.float32); me2.attributes[f'w{j}'].data.foreach_get('value', b); W2[:, j] = b
    bpy.data.objects.remove(o); return v2, f2, uv2, W2 / W2.sum(1, keepdims=True).clip(1e-6)
