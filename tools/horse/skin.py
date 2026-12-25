"""Turn the sculpture into the game's meshes. python skin.py OUT.npz (needs Blender's Python module, bpy)

Remeshes it into quads (denser on the head and lower legs), unwraps it, and gives it heat weights. The left half is
made and mirrored; its texture fills u 0 to .5 and the right side's the rest, so markings can differ from side to side.
"""
import sys, time
import bpy, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import sculpt
from rig import *

B = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0.]])      # game to Blender: z up
FACES, BIG = 11000, 400.      # quads in the left half; Blender's remesher refuses edges under a tenth of a millimetre


def ramp(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def obj(name, v, f): m = bpy.data.meshes.new(name); m.from_pydata((np.asarray(v) @ B.T).tolist(), [], np.asarray(f).tolist()); o = bpy.data.objects.new(name, m); bpy.context.scene.collection.objects.link(o); return o
def pick(o): bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
def modify(o, kind, **k):
    pick(o); m = o.modifiers.new('m', kind)
    for a, b in k.items(): setattr(m, a, b)
    bpy.ops.object.modifier_apply(modifier='m')
def verts(o): v = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get('co', v); return v.reshape(-1, 3).astype(float) @ B
def gradient(p, e=.0015): return np.stack([(sculpt.field(*(p + d).T) - sculpt.field(*(p - d).T)) / (2 * e) for d in np.eye(3) * e], 1)


def snap(p, times=4, keep=None):
    """Pull points back onto the sculpture. Points on the middle line stay on it."""
    for _ in range(times):
        g = gradient(p); q = p - np.clip(sculpt.field(*p.T), -.006, .006)[:, None] * g / np.maximum((g ** 2).sum(1, keepdims=True), .3)
        if keep is not None: q[keep, 0] = 0
        p = q
    return p


def swell(p):
    """Enlarge the parts that deserve more polygons before remeshing."""
    q = p.copy()      # a lens: k times larger within r of c, pushed straight outwards beyond, so nothing ever folds
    for c, r, k in ((sculpt.EYE, .034, 2.2), (sculpt.H(.052, .580, .053), .036, 2.), ((0, 1.80, 1.12), .33, 1.7)):
        for side in (1, -1) if c[0] else (1,): d = p - np.array(c) * [side, 1, 1]; far = np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9); q += d * (k - 1) * np.minimum(1, r / far)      # both sides, so the middle line stays put
    low = ramp(.80, .50, p[:, 1]); mid = np.where(p[:, 2] > 0, .46, -.78); q[:, 0] += (p[:, 0] - .145) * .6 * low; q[:, 2] += (p[:, 2] - mid) * .6 * low; return q


def remesh():
    v, t, _ = sculpt.mesh(.0045, (0, -.02, -1.06)); o = obj('raw', v, t)      # the grid starts on the middle line, so the half is open exactly there
    import bmesh; b = bmesh.new(); b.from_mesh(o.data)
    seen, islands = set(), []      # keep only the body, not specks
    for x in b.verts:
        if x in seen: continue
        stack, part = [x], []; seen.add(x)
        while stack:
            a = stack.pop(); part.append(a)
            for e in a.link_edges:
                c = e.other_vert(a)
                if c not in seen: seen.add(c); stack.append(c)
        islands.append(part)
    islands.sort(key=len); [bmesh.ops.delete(b, geom=i, context='VERTS') for i in islands[:-1]]; print('islands', [len(i) for i in islands][-4:]); bmesh.ops.dissolve_degenerate(b, dist=1e-5, edges=b.edges); bmesh.ops.recalc_face_normals(b, faces=b.faces); print('bad edges', sum(1 for e in b.edges if len(e.link_faces) > 2 or (len(e.link_faces) == 1 and e.verts[0].co.x > 1e-4))); b.to_mesh(o.data); b.free()
    v0 = verts(o); T = np.array([p.vertices[:] for p in o.data.polygons if len(p.vertices) == 3]); big = swell(v0); o.data.vertices.foreach_set('co', (big @ B.T * BIG).astype(np.float32).ravel()); o.data.update(); pick(o); at = time.time()
    print(bpy.ops.object.quadriflow_remesh(use_mesh_symmetry=False, use_preserve_sharp=False, use_preserve_boundary=True, preserve_attributes=False, smooth_normals=False, mode='FACES', target_faces=FACES, seed=3), len(o.data.polygons), 'quads', round(time.time() - at, 1), 's')
    b = bmesh.new(); b.from_mesh(o.data); hole = [e for e in b.edges if len(e.link_faces) == 1 and min(x.co.x for x in e.verts) > .004 * BIG]
    if hole: print('holes closed', len(bmesh.ops.holes_fill(b, edges=hole, sides=0)['faces'])); bmesh.ops.recalc_face_normals(b, faces=b.faces); b.to_mesh(o.data)
    b.free(); tree = BVHTree.FromPolygons(big.tolist(), T.tolist()); out = []
    for p in verts(o) / BIG:      # back to the real shape through the triangle each point landed on
        q, _, i, _ = tree.find_nearest(Vector(p)); a, b_, c = big[T[i]]; e, f, g = b_ - a, c - a, np.array(q) - a; ee, ef, ff, ge, gf = e @ e, e @ f, f @ f, g @ e, g @ f; D = ee * ff - ef * ef or 1e-12; s, r = (ff * ge - ef * gf) / D, (ee * gf - ef * ge) / D; out.append(v0[T[i][0]] * (1 - s - r) + v0[T[i][1]] * s + v0[T[i][2]] * r)
    p = np.array(out); edge = {}
    for f in o.data.polygons:
        for k in f.edge_keys: edge[k] = edge.get(k, 0) + 1
    rim = np.array(sorted({i for k, c in edge.items() if c == 1 for i in k if p[i, 0] < .01})); print('rim', len(rim), 'furthest from the middle', p[rim, 0].max()); p[rim, 0] = 0; F = [list(f.vertices) for f in o.data.polygons]; p = snap(p, 3, rim); E = np.array(list(edge)); near = np.bincount(E.ravel(), minlength=len(p))[:, None]
    for _ in range(3):      # even the quads out along the skin
        q = np.zeros_like(p); np.add.at(q, E[:, 0], p[E[:, 1]]); np.add.at(q, E[:, 1], p[E[:, 0]]); q = p + .5 * (q / near - p); q[rim] = p[rim]; p = snap(q, 2, rim)
    e, G, _ = sculpt.ear(); a = len(p)
    return np.r_[p, e], F + [[a + i for i in f] for f in G]


# ---- texture layout
def label(c, n):
    """Which island a face belongs to."""
    out = np.zeros(len(c), int); s = (c - sculpt.POLL) @ sculpt.S; out[(c[:, 2] - .93 - .10 * (c[:, 1] - 1.85) > 0) & (c[:, 1] > 1.35)] = 1
    inside = sculpt.ear()[2]; out[len(out) - len(inside):] = 2 + inside
    for front, cut, a, b in ((True, .93, 4, 5), (False, .88, 6, 7)):
        leg = (c[:, 1] < cut) & ((c[:, 2] > 0) == front); y = np.clip(c[:, 1], 0, 1); mid = np.interp(y, [0, .5, 1], [.150, .153, .160] if front else [.135, .139, .160]); out[leg & (c[:, 0] > mid)] = a; out[leg & (c[:, 0] <= mid)] = b
    out[(n[:, 1] < -.8) & (c[:, 1] < .012)] = 8; out[(c[:, 1] < 1.02) & (n[:, 0] < -.25) & (out == 0)] = 9; return out


def unwrap(p, F):
    o = obj('uv', p, F); m = o.data; m.uv_layers.new(name='UV'); c = np.array([p[f].mean(0) for f in F]); n = np.array([x.normal[:] for x in m.polygons]) @ B; L = label(c, n)
    edges = {}
    for i, x in enumerate(m.polygons):
        for k in x.edge_keys: edges.setdefault(k, []).append(i)
    for _ in range(4):      # straighten the seams
        near = [[] for _ in F]
        for f in edges.values():
            if len(f) == 2: near[f[0]].append(f[1]); near[f[1]].append(f[0])
        new = L.copy()
        for i, q in enumerate(near):
            if q: k, g = np.unique(L[q], return_counts=True); new[i] = k[g.argmax()] if g.max() >= 3 else L[i]
        L = new
    for e in m.edges: f = edges[tuple(sorted(e.vertices))]; e.use_seam = bool(len(f) == 2 and L[f[0]] != L[f[1]])
    pick(o); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.unwrap(method='MINIMUM_STRETCH', iterations=60, margin=0); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.average_islands_scale(); bpy.ops.object.mode_set(mode='OBJECT')
    nl = len(m.loops); uv = np.empty(nl * 2, np.float32); m.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2); of = np.concatenate([np.full(len(f), L[i]) for i, f in enumerate(F)]); gain = {1: 1.7, 2: 1.0, 3: 1.0, 8: .7, 9: .8}
    for k, g in gain.items(): q = of == k; uv[q] = uv[q].mean(0) + (uv[q] - uv[q].mean(0)) * g
    uv[:, 0] *= 1.0; m.uv_layers[0].data.foreach_set('uv', uv.ravel()); pick(o); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.select_all(action='SELECT')
    # pack into a tall half page: squeeze, pack with quarter turns off, and stretch back
    bpy.ops.object.mode_set(mode='OBJECT'); m.uv_layers[0].data.foreach_get('uv', uv.ravel()); best = None
    uv2 = pack(uv, of, F, m); print('packed; covers', round(cover(uv2, F), 3)); return uv2, L


def pack(uv, of, F, m, margin=.004):
    """Shelf by shelf on a bitmap, trying quarter and small turns, into a page .5 wide and 1 high."""
    parts = []; at = np.r_[0, np.cumsum([len(f) for f in F])]; face = np.repeat(np.arange(len(F)), [len(f) for f in F]); key = {}
    par = list(range(len(F)))      # islands: faces that share a uv edge
    def find(a):
        while par[a] != a: par[a] = par[par[a]]; a = par[a]
        return a
    vi = np.empty(len(uv), int); m.loops.foreach_get('vertex_index', vi)
    for l in range(len(uv)):
        k = (vi[l], round(float(uv[l, 0]), 5), round(float(uv[l, 1]), 5))
        if k in key: par[find(face[l])] = find(key[k])
        else: key[k] = face[l]
    isl = np.array([find(f) for f in range(len(F))]); G = 256; from scipy import ndimage as nd; import cv2
    ids = [np.where(isl == i)[0] for i in np.unique(isl)]; ids.sort(key=lambda f: -len(f)); print('islands', [len(i) for i in ids]); loops = [np.concatenate([np.arange(at[f], at[f + 1]) for f in i]) for i in ids]
    def mask(q, i, s, M):
        img = np.zeros((int(np.ceil(q[:, 1].max() * s * M)) + 5, int(np.ceil(q[:, 0].max() * s * M)) + 5), np.uint8); k = 0
        for f in i: r = len(F[f]); cv2.fillPoly(img, [np.round(q[k:k + r] * s * M + 2).astype(np.int32)], 1); k += r
        return cv2.dilate(img, np.ones((3, 3), np.uint8))
    def attempt(s, M=512):
        page = np.zeros((M, M // 2), np.float32); place = []
        for i, l in zip(ids, loops):
            best = None
            for a in np.radians([0, 90, 45, 135, 20, 70, 110, 160, 180, 270]):
                q = uv[l] @ np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]]); q -= q.min(0); k = mask(q, i, s, M)
                if k.shape[0] > M or k.shape[1] > M // 2: continue
                hit = cv2.filter2D(page, -1, k.astype(np.float32), anchor=(0, 0), borderType=cv2.BORDER_CONSTANT)[:M - k.shape[0] + 1, :M // 2 - k.shape[1] + 1]; y, x = np.where(hit < .5)
                if len(y) and (best is None or (y + x * .3).min() + k.shape[0] * .5 < best[0]): j = (y + x * .3).argmin(); best = ((y + x * .3).min() + k.shape[0] * .5, y[j], x[j], q, k)
            if best is None: return None
            _, y, x, q, k = best; page[y:y + k.shape[0], x:x + k.shape[1]] += k; place.append((q * s + (np.array([x, y]) + 2) / M))
        return place
    lo, hi, good = .05, 3., None; area = cover(uv, F) * .5; hi = np.sqrt(.5 / max(area, 1e-9)); lo = hi * .3
    for _ in range(9):
        s = (lo + hi) / 2; r = attempt(s)
        if r is None: hi = s
        else: lo, good = s, r
    out = np.zeros_like(uv)
    for l, q in zip(loops, good): out[l] = q
    return out


def cover(uv, F): at = np.r_[0, np.cumsum([len(f) for f in F])]; q = [uv[at[i]:at[i + 1]] for i in range(len(F))]; return sum(.5 * abs(np.dot(a[:, 0], np.roll(a[:, 1], 1)) - np.dot(a[:, 1], np.roll(a[:, 0], 1))) for a in q) / .5


def mirror(p, F, uv):
    mid = np.abs(p[:, 0]) < 1e-6; idx = np.full(len(p), -1); idx[mid] = np.where(mid)[0]; idx[~mid] = len(p) + np.arange((~mid).sum()); q = np.r_[p, p[~mid] * [-1, 1, 1]]; G = list(F) + [[int(idx[i]) for i in f[::-1]] for f in F]; at = np.r_[0, np.cumsum([len(f) for f in F])]
    other = np.concatenate([uv[at[i]:at[i + 1]][::-1] * [-1, 1] + [1, 0] for i in range(len(F))]); return q, G, np.r_[uv, other]


def dump(o, out, key, W=None):
    m = o.data; m.calc_loop_triangles(); nl = len(m.loops); vi = np.empty(nl, int); m.loops.foreach_get('vertex_index', vi); uv = np.empty(nl * 2, np.float32); m.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2); v = verts(o)
    if W is None:
        W = np.zeros((len(v), N), np.float32); names = {g.index: ID.get(g.name, -1) for g in o.vertex_groups}
        for i, x in enumerate(m.vertices):
            for g in x.groups:
                if names[g.group] >= 0: W[i, names[g.group]] = g.weight
    limb = np.array([a.split('_')[0] in ('scapula', 'humerus', 'radius', 'femur', 'tibia', 'cannon', 'hock') for a in NAMES]); x = np.abs(v[:, 0]); trunk_ = ramp(.80, .92, v[:, 1]) * (1 - ramp(.05, .15, x)) * ramp(-.78, -.60, v[:, 2]); barrel = ramp(.86, .96, v[:, 1]) * (1 - ramp(.13, .30, v[:, 2])) * ramp(-.42, -.27, v[:, 2]); trunk_ = np.maximum(trunk_, barrel)      # breastbone and belly go with the ribs, not with the legs
    for a in ('radius', 'tibia'):
        for b in 'lr': W[:, ID[a + '_' + b]] *= 1 - ramp(.98, 1.10, v[:, 1])
    lost = (W[:, limb] * trunk_[:, None]).sum(1); W[:, limb] *= 1 - trunk_[:, None]; back = ramp(-.38, -.10, v[:, 2]); W[:, ID['chest']] += lost * back; W[:, ID['pelvis']] += lost * (1 - back) * (1 - ramp(-.38, .0, v[:, 2])); W[:, ID['loin']] += lost * (1 - back) * (1 - (1 - ramp(-.38, .0, v[:, 2]))); W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
    E = np.array([e.vertices[:] for e in m.edges]); near = np.maximum(np.bincount(E.ravel(), minlength=len(v)), 1)[:, None]; soft = (.7 * ramp(.80, .95, v[:, 1]) * (1 - ramp(1.62, 1.75, v[:, 1])))[:, None]
    for _ in range(max(1, round(14 * (len(v) / 21000) ** .5))): q = np.zeros_like(W); np.add.at(q, E[:, 0], W[E[:, 1]]); np.add.at(q, E[:, 1], W[E[:, 0]]); W = W + soft * (q / near - W)      # skin slides over elbow and stifle, it does not crease
    n = gradient(v); low = v[:, 1] < .13; n[low] = np.mean([gradient(v[low], e) for e in (.004, .008)], 0); n[:, 0] = np.where(np.abs(v[:, 0]) < 1e-5, 0, n[:, 0]); n /= np.linalg.norm(n, axis=1, keepdims=True); flat = np.empty(len(v) * 3, np.float32); m.vertices.foreach_get('normal', flat); flat = flat.reshape(-1, 3) @ B; odd = ((n * flat).sum(1) < .3) | (np.abs(sculpt.field(*v.T)) > .0015); n[odd] = flat[odd]
    keyed = np.c_[vi, np.round(uv * 16384)]; _, first, inv = np.unique(keyed, axis=0, return_index=True, return_inverse=True); inv = inv.ravel(); tri = np.array([t.loops for t in m.loop_triangles])
    out[key + '_v'], out[key + '_n'], out[key + '_uv'], out[key + '_t'], out[key + '_w'] = v[vi[first]], n[vi[first]], uv[first], inv[tri].astype(np.uint32), W[vi[first]]; print(key, len(first), 'vertices', len(tri), 'triangles', 'unweighted', int((out[key + '_w'].sum(1) < 1e-4).sum()))


def bones():
    arm = bpy.data.objects.new('rig', bpy.data.armatures.new('rig')); bpy.context.scene.collection.objects.link(arm); pick(arm); bpy.ops.object.mode_set(mode='EDIT'); at = sculpt.head
    tip = {'head': at(0, .60, .06), 'jaw': at(0, .56, .135), 'tail1': np.array([0, 1.38, shrink(-.985)])}; low = {'pelvis': np.array([0, 1.47, shrink(-.80)]), 'loin': REST[ID['pelvis']], 'chest': REST[ID['loin']], 'withers': REST[ID['chest']]}
    for s, k in (('l', 1), ('r', -1)): tip['ear_' + s] = (sculpt.EAR0 + sculpt.EARD * .17) * [k, 1, 1]
    skip = {'root', 'tail2', 'tail3', 'tail4', 'mane1', 'mane2', 'mane3', 'forelock'}
    for i, n in enumerate(NAMES):
        if n in skip: continue
        kids = [j for j in range(N) if PARENT[j] == i and NAMES[j] not in skip]; end = low.get(n, tip.get(n))
        if end is None: end = TOE[{'hoof_l': 'fl', 'hoof_r': 'fr', 'hhoof_l': 'hl', 'hhoof_r': 'hr'}[n]] + [0, .02, 0] if 'hoof' in n else REST[kids[0]]
        b = arm.data.edit_bones.new(n); b.head = B @ REST[i]; b.tail = B @ end
    bpy.ops.object.mode_set(mode='OBJECT'); return arm


def shade(v, n, t, rays=40, reach=.28):
    """How much sky each corner sees: the hollows between muscles, under the belly, inside the ears."""
    g = np.random.default_rng(3).normal(size=(rays, 3)); g /= np.linalg.norm(g, axis=1, keepdims=True); tree = BVHTree.FromPolygons(v.tolist(), t.tolist()); r = np.zeros(len(v), np.float32)
    for i, (p, a) in enumerate(zip(v, n)): q = g * np.sign(g @ a)[:, None]; at = Vector(p + a * .004); c = q @ a; h = np.array([1. if (k := tree.ray_cast(at, Vector(d), reach)[3]) is None else k / reach for d in q]); r[i] = (h * c).sum() / c.sum()
    return r


EYE_UV, EYE_WIDE = (.4545, .2250), .027      # a gap in the page
GAZE = np.array([.905, .08, .42]) / np.linalg.norm([.905, .08, .42])


def eyes(out, key, rings, sides):
    """Two caps with the iris facing out, added to the body so that they need no draw of their own."""
    right = np.cross([0, 1., 0], GAZE); right /= np.linalg.norm(right); up = np.cross(GAZE, right); a = np.linspace(0, np.radians(100), rings + 1)[1:]; b = np.arange(sides) * 2 * np.pi / sides
    n = np.r_[GAZE[None], (np.cos(a)[:, None, None] * GAZE + np.sin(a)[:, None, None] * (np.cos(b)[None, :, None] * right + np.sin(b)[None, :, None] * up)).reshape(-1, 3)]; r = np.r_[0, np.repeat(a / a[-1], sides)]; q = np.r_[0, np.tile(b, rings)]
    uv = np.stack([EYE_UV[0] - EYE_WIDE * r * np.cos(q), EYE_UV[1] + EYE_WIDE * r * np.sin(q)], -1); f = [[0, 1 + i, 1 + (i + 1) % sides] for i in range(sides)] + [t for j in range(rings - 1) for i in range(sides) for t in ([1 + j * sides + i, 1 + (j + 1) * sides + i, 1 + (j + 1) * sides + (i + 1) % sides], [1 + j * sides + i, 1 + (j + 1) * sides + (i + 1) % sides, 1 + j * sides + (i + 1) % sides])]; f = np.array(f); w = np.zeros((len(n), N), np.float32); w[:, ID['head']] = 1
    for k in (1, -1):
        at = len(out[key + '_v']); m = np.array([k, 1, 1])
        for part, v in (('v', (sculpt.EYE + n * sculpt.EYE_R) * m), ('n', n * m), ('uv', uv if k > 0 else uv * [-1, 1] + [1, 0]), ('t', (f if k > 0 else f[:, ::-1]) + at), ('w', w)): out[key + '_' + part] = np.concatenate([out[key + '_' + part], v.astype(out[key + '_' + part].dtype)])


if __name__ == '__main__':
    import os
    bpy.ops.wm.read_factory_settings(use_empty=True); keep = sys.argv[1] + '.half.npz'
    if len(sys.argv) > 2 and os.path.exists(keep): d = np.load(keep, allow_pickle=True); p, F = d['p'], [list(map(int, f)) for f in d['F']]
    else: p, F = remesh(); np.savez(keep, p=p, F=np.array(F + [None], object)[:-1])
    uv, L = unwrap(p, F); q, G, U = mirror(p, F, uv); body = obj('body', q, G); body.data.uv_layers.new(name='UV').data.foreach_set('uv', U.astype(np.float32).ravel()); body.data.shade_smooth()
    arm = bones(); bpy.ops.object.select_all(action='DESELECT'); body.select_set(True); arm.select_set(True); bpy.context.view_layer.objects.active = arm; print(bpy.ops.object.parent_set(type='ARMATURE_AUTO')); body.modifiers.clear(); body.parent = None; out = {}
    dump(body, out, 'body0')
    for i, r in ((1, .27), (2, .085), (3, .024)): o = body.copy(); o.data = body.data.copy(); bpy.context.scene.collection.objects.link(o); modify(o, 'TRIANGULATE'); modify(o, 'DECIMATE', ratio=r); dump(o, out, 'body%d' % i)
    out['body0_ao'] = shade(out['body0_v'], out['body0_n'], out['body0_t'])
    out['skin0'] = np.array([len(out['body0_v']), len(out['body0_t'])])
    for i, r in enumerate(((7, 24), (4, 12), (2, 8), (1, 5))): eyes(out, 'body%d' % i, *r)
    np.savez_compressed(sys.argv[1], **out)
