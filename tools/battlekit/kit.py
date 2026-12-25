"""Shared modelling tools for the battle models (dragons, soldiers, props).

Run with a Python that has Blender as a module:  pip install bpy scikit-image scipy pillow
Everything is modelled in game space: metres, x = left, y = up, z = forward.
Shapes are signed-distance volumes fused with smooth unions, meshed, reduced and unwrapped by Blender, then painted
texel by texel from the volume itself. The .glb writer keeps every joint unrotated at bind, so animation is plain
rotations about the world axes.
"""
import io, json, math, struct
import numpy as np
from scipy.ndimage import map_coordinates
from scipy.spatial import cKDTree

A = lambda *v: np.array(v, float)
nrm = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
sat = lambda x: np.clip(x, 0, 1)
def sstep(a, b, x): t = sat((x - a) / (b - a)); return t * t * (3 - 2 * t)
mix = lambda a, b, t: a + (b - a) * t


# ------------------------------------------------------------------ volumes
class Volume:
    """A distance grid. Each shape touches only the cells near it, so large sparse models stay quick."""
    def __init__(self, lo, hi, vox):
        self.lo, self.vox = A(*lo), vox
        self.n = np.ceil((A(*hi) - self.lo) / vox).astype(int) + 1
        self.d = np.full(self.n, 9.0, np.float32)

    def _box(self, lo, hi):
        a = np.clip(np.floor((lo - self.lo) / self.vox).astype(int), 0, self.n)
        b = np.clip(np.ceil((hi - self.lo) / self.vox).astype(int) + 1, 0, self.n)
        if (b <= a).any(): return None, None
        ax = [(self.lo[i] + self.vox * np.arange(a[i], b[i])).astype(np.float32) for i in range(3)]
        return tuple(slice(a[i], b[i]) for i in range(3)), np.meshgrid(*ax, indexing='ij', sparse=True)

    def _merge(self, sl, d, k, op):
        a = self.d[sl]
        if op == 'cut': d, a = -d, a; h = np.maximum(k - np.abs(a - d), 0) / k; self.d[sl] = np.maximum(a, d) + h * h * k * .25
        else: h = np.maximum(k - np.abs(a - d), 0) / k; self.d[sl] = np.minimum(a, d) - h * h * k * .25

    def cone(self, a, b, ra, rb, k=.15, op='add'):
        a, b = A(*a), A(*b); m = max(ra, rb) + k + .25
        sl, g = self._box(np.minimum(a, b) - m, np.maximum(a, b) + m)
        if sl is None: return
        ab = b - a; L2 = max(ab @ ab, 1e-9); p = [g[i] - np.float32(a[i]) for i in range(3)]
        t = np.clip((p[0] * ab[0] + p[1] * ab[1] + p[2] * ab[2]) / L2, 0, 1).astype(np.float32)
        d = np.sqrt(sum((p[i] - t * np.float32(ab[i])) ** 2 for i in range(3))) - (ra + (rb - ra) * t)
        self._merge(sl, d.astype(np.float32), k, op)

    def ell(self, c, r, k=.15, rot=None, op='add'):
        c, r = A(*c), A(*r); m = r.max() + k + .25; sl, g = self._box(c - m, c + m)
        if sl is None: return
        p = [g[i] - np.float32(c[i]) for i in range(3)]
        if rot is not None: p = [sum(p[j] * np.float32(rot[j][i]) for j in range(3)) for i in range(3)]
        k0 = np.sqrt(sum((p[i] / np.float32(r[i])) ** 2 for i in range(3))); k1 = np.sqrt(sum((p[i] / np.float32(r[i] ** 2)) ** 2 for i in range(3)))
        self._merge(sl, (k0 * (k0 - 1) / np.maximum(k1, 1e-6)).astype(np.float32), k, op)

    def box(self, c, h, r=.03, k=.05, rot=None, op='add'):
        c, h = A(*c), A(*h); m = np.linalg.norm(h) + r + k + .1; sl, g = self._box(c - m, c + m)
        if sl is None: return
        p = [g[i] - np.float32(c[i]) for i in range(3)]
        if rot is not None: p = [sum(p[j] * np.float32(rot[j][i]) for j in range(3)) for i in range(3)]
        q = [np.abs(p[i]) - np.float32(h[i] - r) for i in range(3)]
        d = np.sqrt(sum(np.maximum(x, 0) ** 2 for x in q)) + np.minimum(np.maximum(np.maximum(q[0], q[1]), q[2]), 0) - r
        self._merge(sl, d.astype(np.float32), k, op)

    def path(self, pts, k=.15):
        for (a, ra), (b, rb) in zip(pts[:-1], pts[1:]): self.cone(a, b, ra, rb, k)

    def at(self, p):
        return map_coordinates(self.d, ((p - self.lo) / self.vox).T, order=1, mode='nearest')

    def grad(self, p, e=None):
        e = e or self.vox; return nrm(np.stack([self.at(p + e * a) - self.at(p - e * a) for a in np.eye(3)], -1))

    def mesh(self):
        from skimage.measure import marching_cubes
        v, f, _, _ = marching_cubes(self.d, 0); return v * self.vox + self.lo, f[:, ::-1] if self._flip(v, f) else f

    def _flip(self, v, f):
        t = v[f]; return np.einsum('ij,ij->i', t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() < 0


def catmull(ctrl, per=6):
    c = np.array(ctrl, float); c = np.vstack([2 * c[0] - c[1], c, 2 * c[-1] - c[-2]]); out = []
    for i in range(1, len(c) - 2):
        for t in np.arange(per) / per:
            p0, p1, p2, p3 = c[i - 1:i + 3]
            out.append(.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    return np.array(out + [c[-2]])


# ------------------------------------------------------------------ Blender: reduce, halve, unwrap
def _obj(v, f):
    import bpy
    me = bpy.data.meshes.new('m'); me.from_pydata([(p[0], -p[2], p[1]) for p in v], [], f.tolist()); me.update()
    o = bpy.data.objects.new('m', me); bpy.context.scene.collection.objects.link(o)
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
    return o

def _read(o, uv=True):
    me = o.data; me.calc_loop_triangles(); n = len(me.vertices)
    v = np.empty(n * 3); me.vertices.foreach_get('co', v); v = v.reshape(-1, 3)[:, [0, 2, 1]] * [1, 1, -1]
    m = len(me.loop_triangles); f = np.empty(m * 3, int); me.loop_triangles.foreach_get('vertices', f); f = f.reshape(-1, 3)
    if not uv: return v, f
    li = np.empty(m * 3, int); me.loop_triangles.foreach_get('loops', li)
    u = np.empty(len(me.loops) * 2); me.uv_layers.active.data.foreach_get('uv', u); return v, f, u.reshape(-1, 2)[li].reshape(-1, 3, 2)

def reduce(v, f, tris, half=False):
    """Collapse to about `tris` triangles; with half, keep only x >= 0 with a clean edge on the mirror plane."""
    import bpy
    o = _obj(v, f); m = o.modifiers.new('d', 'DECIMATE'); m.ratio = min(1, tris / len(f)); m.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier='d')
    if half:
        bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.bisect(plane_co=(0, 0, 0), plane_no=(1, 0, 0), clear_inner=True); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.quads_convert_to_tris()
        bpy.ops.object.mode_set(mode='OBJECT')
    r = _read(o, False); bpy.data.objects.remove(o); return r

def unwrap(v, f, boost=None, margin=.004, angle=62):
    """Unwrap into the unit square. boost: per-face texel density multiplier. Returns per-corner uv (F, 3, 2)."""
    import bpy
    o = _obj(v, f); bpy.ops.object.mode_set(mode='EDIT'); groups = [np.ones(len(f), bool)] if boost is None else [boost == b for b in np.unique(boost)]
    for g in groups:
        bpy.ops.object.mode_set(mode='OBJECT'); o.data.polygons.foreach_set('select', g); o.data.update(); bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=0, scale_to_bounds=False)
    bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.average_islands_scale(); bpy.ops.object.mode_set(mode='OBJECT')
    if boost is not None:
        u = np.empty(len(o.data.loops) * 2); L = o.data.uv_layers.active.data; L.foreach_get('uv', u); u = u.reshape(-1, 3, 2) * boost[:, None, None]; L.foreach_set('uv', u.ravel())
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.pack_islands(rotate=True, margin=margin, margin_method='FRACTION', shape_method='CONCAVE'); bpy.ops.object.mode_set(mode='OBJECT')
    v2, f2, uv = _read(o); assert (f2 == f).all(); bpy.data.objects.remove(o); return uv


# ------------------------------------------------------------------ explicit pieces
class Mesh:
    """Triangles with per-vertex normal, uv, and either joints + weights or a single joint."""
    def __init__(self): self.p, self.n, self.uv, self.j, self.w, self.f, self.c, self.color = [], [], [], [], [], [], 0, None
    def add(self, p, n, uv, f, j, w=None):
        k = len(p); j = np.asarray(j)
        if j.ndim == 0: J = np.zeros((k, 4), int); J[:, 0] = j; W = np.zeros((k, 4)); W[:, 0] = 1
        else: J, W = j, w
        for l, x in ((self.p, p), (self.n, n), (self.uv, uv), (self.j, J), (self.w, W)): l.append(np.asarray(x))
        self.f.append(np.asarray(f) + self.c); self.c += k
    def arrays(self): return [np.concatenate(x) for x in (self.p, self.n, self.uv, self.j, self.w, self.f)]
    def tris(self): return sum(len(f) for f in self.f)

def smooth_normals(p, f):
    n = np.zeros_like(p); t = p[f]; fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    for i in range(3): np.add.at(n, f[:, i], fn)
    return nrm(n)

def tube(pts, radii, sides=6, uv=(0, 0, 1, 1), flat=1.0, up=(0, 1, 0), cap=True, wrap=1):
    """Swept tube. flat squashes it across its side axis; uv is the atlas rectangle it fills (u round, v along)."""
    pts = np.array(pts, float); radii = np.array(radii, float); T = nrm(np.gradient(pts, axis=0)); up = A(*up)
    S = nrm(np.cross(T, up) + 1e-6); U = np.cross(S, T); a = np.arange(sides + 1) / sides * 2 * np.pi; m = len(pts)
    ring = S[:, None] * np.cos(a)[None, :, None] * flat + U[:, None] * np.sin(a)[None, :, None]
    p = pts[:, None] + ring * radii[:, None, None]; n = nrm(S[:, None] * np.cos(a)[None, :, None] / flat + U[:, None] * np.sin(a)[None, :, None])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]; s /= s[-1]
    uvs = np.stack(np.broadcast_arrays(uv[0] + (uv[2] - uv[0]) * (a / (2 * np.pi) * wrap % 1.0001)[None], uv[1] + (uv[3] - uv[1]) * s[:, None]), -1)
    i, j = np.meshgrid(np.arange(m - 1), np.arange(sides), indexing='ij'); q = (i * (sides + 1) + j).ravel(); r = q + sides + 1
    f = np.concatenate([np.stack([q, q + 1, r], 1), np.stack([q + 1, r + 1, r], 1)]); p = p.reshape(-1, 3); n = n.reshape(-1, 3)
    if np.einsum('ij,ij->i', np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]]), n[f[:, 0]]).sum() < 0: f = f[:, ::-1]
    return p, n, uvs.reshape(-1, 2), f, np.repeat(np.arange(m), sides + 1)

def mirror(p, n, uv, f): return p * [-1, 1, 1], n * [-1, 1, 1], uv, f[:, ::-1]


# ------------------------------------------------------------------ painting
_rng = np.random.default_rng(5); _NV = _rng.random((48, 48, 48)).astype(np.float32)
def noise(p, f=1.0, oct=4):
    s = 0; a = .5; t = 0
    for i in range(oct): s = s + a * map_coordinates(_NV, (p * f + i * 7.3).T, order=1, mode='grid-wrap'); t += a; a *= .5; f *= 2.03
    return s / t

def raster(uv, attrs, size):
    """Interpolate per-corner attributes over the atlas. uv (F,3,2) in 0..1, v up from the top as in glTF. Returns (mask, tri id, maps)."""
    tid = np.full((size, size), -1, np.int32); bc = np.zeros((size, size, 3), np.float32); P = uv * size - .5
    for i, t in enumerate(P):
        x0, y0 = np.maximum(np.floor(t.min(0)).astype(int) - 1, 0); x1, y1 = np.minimum(np.ceil(t.max(0)).astype(int) + 2, size)
        if x1 <= x0 or y1 <= y0: continue
        a, b, c = t; den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(den) < 1e-9: continue
        X = np.arange(x0, x1)[None] - c[0]; Y = np.arange(y0, y1)[:, None] - c[1]
        l0 = ((b[1] - c[1]) * X + (c[0] - b[0]) * Y) / den; l1 = ((c[1] - a[1]) * X + (a[0] - c[0]) * Y) / den; l2 = 1 - l0 - l1
        m = (l0 >= -1e-4) & (l1 >= -1e-4) & (l2 >= -1e-4)
        if m.any(): tid[y0:y1, x0:x1][m] = i; bc[y0:y1, x0:x1][m] = np.stack([l0, l1, l2], -1)[m]
    m = tid >= 0; T, B = tid[m], bc[m]
    return m, T, [np.einsum('ij,ijk->ik', B, at[T]) for at in attrs]

def tangents(p, uv):
    """Per-face gradients of u and v on the surface: the frame three.js rebuilds from derivatives."""
    e1, e2 = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]; n = np.cross(e1, e2); A2 = np.maximum((n ** 2).sum(-1, keepdims=True), 1e-18)
    d1, d2 = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]; c1, c2 = np.cross(e2, n), np.cross(n, e1)
    return (c1 * d1[:, :1] + c2 * d2[:, :1]) / A2, (c1 * d1[:, 1:] + c2 * d2[:, 1:]) / A2

def to_tangent(world_n, N, T, B):
    """World normal → tangent-space normal, green pointing up (glTF)."""
    T = T - N * (T * N).sum(-1, keepdims=True); B = B - N * (B * N).sum(-1, keepdims=True); s = np.sqrt(np.maximum((T ** 2).sum(-1), (B ** 2).sum(-1))).clip(1e-9)[:, None]; T, B = T / s, B / s
    z = (world_n * N).sum(-1); t = world_n - N * z[:, None]; a, b, c = (T * T).sum(-1), (T * B).sum(-1), (B * B).sum(-1); q, r = (t * T).sum(-1), (t * B).sum(-1); d = np.maximum(a * c - b * b, 1e-6)
    n = nrm(np.stack([(c * q - b * r) / d, (a * r - b * q) / d, np.maximum(z, .05)], -1)); n[:, 1] *= -1; return n

def fill(img, m, it=12):
    """Bleed painted texels over the gaps so mip levels do not pick up seams."""
    from scipy.ndimage import distance_transform_edt
    ix = distance_transform_edt(~m, return_distances=False, return_indices=True); return img[ix[0], ix[1]]

def flake(cand, rad, seed=0):
    """Blue-noise subset of candidate points whose spacing follows rad."""
    rng = np.random.default_rng(seed); n = len(cand); pr = rng.permutation(n); alive = np.ones(n, bool); keep = np.zeros(n, bool)
    for _ in range(12):
        ix = np.flatnonzero(alive)
        if not len(ix): break
        t = cKDTree(cand[ix]); d, nb = t.query(cand[ix], k=min(24, len(ix)), workers=-1); near = d < rad[ix][:, None]
        best = np.where(near, pr[ix][nb % len(ix)], -1).max(1); w = ix[pr[ix] >= best]; keep[w] = True
        tk = cKDTree(cand[w]); dd, ni = tk.query(cand[ix], workers=-1); alive[ix[dd < rad[w][ni]]] = False
    return np.flatnonzero(keep)


# ------------------------------------------------------------------ skinning, clips, file
def rot(rx=0, ry=0, rz=0):
    """Quaternion (xyzw) applying x, then y, then z about the parent axes."""
    q = np.array([0, 0, 0, 1.])
    for ax, a in ((0, rx), (1, ry), (2, rz)): r = np.zeros(4); r[ax] = math.sin(a / 2); r[3] = math.cos(a / 2); q = qmul(r, q)
    return q
def qmul(a, b):
    x, y, z, w = a; X, Y, Z, W = b
    return np.array([w * X + x * W + y * Z - z * Y, w * Y - x * Z + y * W + z * X, w * Z + x * Y - y * X + z * W, w * W - x * X - y * Y - z * Z])

class Rig:
    def __init__(self): self.names, self.par, self.pos = [], [], []
    def add(self, name, parent, p): self.names.append(name); self.par.append(-1 if parent is None else self.names.index(parent)); self.pos.append(A(*p)); return len(self.names) - 1
    def __getitem__(self, n): return self.names.index(n)

def seg_weights(p, segs, sharp=5.0, allow=None):
    """Weights from normalised distance to each joint's segment. segs: (joint, a, b, radius). allow: (N, S) mask."""
    D = []
    for j, a, b, r in segs:
        ab = b - a; t = sat(((p - a) @ ab) / max(ab @ ab, 1e-9)); D.append(np.linalg.norm(p - a - t[:, None] * ab, axis=1) / r)
    D = np.stack(D, 1)
    if allow is not None: D = np.where(allow, D, 99.0)
    return np.exp(-sharp * (D - D.min(1, keepdims=True))), [s[0] for s in segs]

def top4(W, joints, nj):
    full = np.zeros((len(W), nj)); np.add.at(full.T, np.array(joints), W.T); J = np.argsort(-full, 1)[:, :4]; w = np.take_along_axis(full, J, 1); w[w < .02] = 0; return J, w / w.sum(1, keepdims=True)

def smooth_w(W, f, n=4):
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]); e = np.concatenate([e, e[:, ::-1]])
    import scipy.sparse as sp
    M = sp.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(len(W),) * 2).tocsr(); M.data[:] = 1; d = np.asarray(M.sum(1)).clip(1)
    for _ in range(n): W = .5 * W + .5 * (M @ W) / d
    return W

def img_bytes(a, q=90, fmt='JPEG'):
    from PIL import Image
    b = io.BytesIO(); Image.fromarray(a).save(b, fmt, quality=q, **({'subsampling': 0} if fmt == 'JPEG' else {})); return b.getvalue()

def write_glb(path, meshes, rig=None, clips=(), materials=(), extras=None):
    """meshes: (name, Mesh, material index). materials: dicts of image bytes + factors. clips: (name, times, {joint: quats}, {joint: translations})."""
    g = dict(asset=dict(version='2.0', generator='battlekit'), scene=0, scenes=[dict(nodes=[])], nodes=[], meshes=[], accessors=[], bufferViews=[], buffers=[{}]); B = bytearray()
    if extras: g['asset']['extras'] = extras
    def view(b, target=None):
        while len(B) % 4: B.append(0)
        v = dict(buffer=0, byteOffset=len(B), byteLength=len(b)); B.extend(b)
        if target: v['target'] = target
        g['bufferViews'].append(v); return len(g['bufferViews']) - 1
    def acc(a, ty, ct, target=None, mm=False, norm=False):
        d = dict(bufferView=view(a.tobytes(), target), componentType=ct, count=len(a), type=ty)
        if mm: d['min'], d['max'] = np.atleast_1d(a.min(0)).tolist(), np.atleast_1d(a.max(0)).tolist()
        if norm: d['normalized'] = True
        g['accessors'].append(d); return len(g['accessors']) - 1
    if materials:
        g.update(materials=[], textures=[], images=[], samplers=[dict(magFilter=9729, minFilter=9987, wrapS=10497, wrapT=10497)]); seen = {}
        def tex(b):
            if id(b) not in seen:
                mt = 'image/png' if b[:4] == b'\x89PNG' else 'image/jpeg' if b[:2] == b'\xff\xd8' else 'image/webp'; im = dict(bufferView=view(b), mimeType=mt); g['images'].append(im); t = dict(sampler=0)
                if mt == 'image/webp': t['extensions'] = dict(EXT_texture_webp=dict(source=len(g['images']) - 1)); g['extensionsUsed'] = g['extensionsRequired'] = ['EXT_texture_webp']
                else: t['source'] = len(g['images']) - 1
                g['textures'].append(t); seen[id(b)] = len(g['textures']) - 1
            return dict(index=seen[id(b)])
        for m in materials:
            pbr = dict(metallicFactor=m.get('metal', 0), roughnessFactor=m.get('rough', 1)); o = dict(name=m['name'], pbrMetallicRoughness=pbr, doubleSided=m.get('double', False))
            if 'color' in m: pbr['baseColorTexture'] = tex(m['color'])
            if 'orm' in m: pbr['metallicRoughnessTexture'] = tex(m['orm']); o['occlusionTexture'] = tex(m['orm'])
            if 'normal' in m: o['normalTexture'] = tex(m['normal'])
            if m.get('mask'): o['alphaMode'] = 'MASK'; o['alphaCutoff'] = .5
            g['materials'].append(o)
    if rig:
        n0 = len(g['nodes']); kids = {i: [] for i in range(len(rig.names))}
        for i, p in enumerate(rig.par):
            if p >= 0: kids[p].append(n0 + i)
        for i, nm in enumerate(rig.names):
            t = rig.pos[i] - (rig.pos[rig.par[i]] if rig.par[i] >= 0 else 0); d = dict(name=nm, translation=t.tolist())
            if kids[i]: d['children'] = kids[i]
            g['nodes'].append(d)
        g['scenes'][0]['nodes'].append(n0); ib = np.tile(np.eye(4, dtype=np.float32), (len(rig.names), 1, 1)); ib[:, 3, :3] = -np.array(rig.pos)
        g['skins'] = [dict(joints=list(range(n0, n0 + len(rig.names))), inverseBindMatrices=acc(ib.reshape(-1, 16), 'MAT4', 5126), skeleton=n0)]
    for name, m, mat in meshes:
        p, n, uv, j, w, f = m.arrays(); at = dict(POSITION=acc(p.astype(np.float32), 'VEC3', 5126, 34962, True), NORMAL=acc(nrm(n).astype(np.float32), 'VEC3', 5126, 34962), TEXCOORD_0=acc(uv.astype(np.float32), 'VEC2', 5126, 34962))
        if m.color is not None: at['COLOR_0'] = acc((np.c_[m.color.clip(0, 1), np.ones(len(p))] * 255 + .5).astype(np.uint8), 'VEC4', 5121, 34962, norm=True)
        if rig:
            W = np.round(w * 255).astype(int); W[np.arange(len(W)), W.argmax(1)] += 255 - W.sum(1)
            wide = len(rig.names) > 256
            at['JOINTS_0'] = acc(np.where(W > 0, j, 0).astype(np.uint16 if wide else np.uint8), 'VEC4', 5123 if wide else 5121, 34962)
            at['WEIGHTS_0'] = acc(W.astype(np.uint8), 'VEC4', 5121, 34962, norm=True)
        big = len(p) > 65535; pr = dict(attributes=at, indices=acc(f.astype(np.uint32 if big else np.uint16).ravel(), 'SCALAR', 5125 if big else 5123, 34963)); 
        if materials: pr['material'] = mat
        g['meshes'].append(dict(name=name, primitives=[pr])); nd = dict(name=name, mesh=len(g['meshes']) - 1)
        if rig: nd['skin'] = 0
        g['nodes'].append(nd); g['scenes'][0]['nodes'].append(len(g['nodes']) - 1)
    if clips:
        g['animations'] = []
        for nm, t, R, Tn in clips:
            ta = acc(np.asarray(t, np.float32), 'SCALAR', 5126, mm=True); an = dict(name=nm, samplers=[], channels=[])
            for pth, D, ty in (('rotation', R, 'VEC4'), ('translation', Tn, 'VEC3')):
                for jn, v in D.items():
                    v = np.asarray(v, np.float32)
                    if pth == 'rotation':
                        for i in range(1, len(v)):
                            if v[i] @ v[i - 1] < 0: v[i] *= -1
                    an['samplers'].append(dict(input=ta, output=acc(v, ty, 5126), interpolation='LINEAR')); an['channels'].append(dict(sampler=len(an['samplers']) - 1, target=dict(node=n0 + rig[jn], path=pth)))
            g['animations'].append(an)
    while len(B) % 4: B.append(0)
    g['buffers'][0]['byteLength'] = len(B); js = json.dumps(g, separators=(',', ':')).encode(); js += b' ' * (-len(js) % 4)
    open(path, 'wb').write(struct.pack('<III', 0x46546C67, 2, 28 + len(js) + len(B)) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(B), 0x004E4942) + bytes(B))
