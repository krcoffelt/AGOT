"""Build the horse's meshes and skin weights with Blender's heat weights. python skin.py OUT.npz (needs bpy)"""
import sys
import bpy, numpy as np
from rig import *

raw = np.load(sys.argv[2] if len(sys.argv) > 2 else __file__.replace('skin.py', 'source/horse_ld.npz'))
B = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0.]])      # game to Blender: z up


def obj(name, v, sizes, loops, uv):
    m = bpy.data.meshes.new(name); at = np.r_[0, np.cumsum(sizes)]
    m.from_pydata((v @ B.T).tolist(), [], [loops[at[i]:at[i + 1]].tolist() for i in range(len(sizes))]); u = m.uv_layers.new(name='UV'); u.data.foreach_set('uv', uv.astype(np.float32).ravel())
    o = bpy.data.objects.new(name, m); bpy.context.scene.collection.objects.link(o); return o


def pick(o):
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o


def modify(o, kind, **k):
    pick(o); m = o.modifiers.new('m', kind)
    for a, b in k.items(): setattr(m, a, b)
    bpy.ops.object.modifier_apply(modifier='m')


def dump(o, out, key):
    m = o.data; m.calc_loop_triangles(); m.corner_normals
    nl = len(m.loops); vi = np.empty(nl, int); m.loops.foreach_get('vertex_index', vi); uv = np.empty(nl * 2, np.float32); m.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
    nr = np.empty(nl * 3, np.float32); m.corner_normals.foreach_get('vector', nr); nr = nr.reshape(-1, 3)
    v = np.empty(len(m.vertices) * 3, np.float32); m.vertices.foreach_get('co', v); v = v.reshape(-1, 3)
    W = np.zeros((len(v), N), np.float32); names = {g.index: ID.get(g.name, -1) for g in o.vertex_groups}
    for i, x in enumerate(m.vertices):
        for g in x.groups:
            if names[g.group] >= 0: W[i, names[g.group]] = g.weight
    keyed = np.c_[vi, np.round(uv * 8192)]; _, first, inv = np.unique(keyed, axis=0, return_index=True, return_inverse=True); inv = inv.ravel()
    tri = np.array([t.loops for t in m.loop_triangles]); w = W[vi[first]]
    out[key + '_v'] = v[vi[first]] @ B; out[key + '_n'] = nr[first] @ B; out[key + '_uv'] = uv[first]; out[key + '_t'] = inv[tri].astype(np.uint32); out[key + '_w'] = w
    print(key, len(first), 'vertices', len(tri), 'triangles', 'unweighted', int((w.sum(1) < 1e-4).sum()))


bpy.ops.wm.read_factory_settings(use_empty=True)
body = obj('body', fit(raw['body']), raw['body_sizes'], raw['body_loops'], raw['body_uv'])
for p in body.data.polygons: p.use_smooth = True
modifyless = body
arm = bpy.data.objects.new('rig', bpy.data.armatures.new('rig')); bpy.context.scene.collection.objects.link(arm); pick(arm); bpy.ops.object.mode_set(mode='EDIT')
TIP = {'head': fit([0, -7.75, 1.7]), 'jaw': fit([0, -7.45, 1.25]), 'ear_l': fit([.52, -7.3, 4.5]), 'ear_r': fit([-.52, -7.3, 4.5]), 'tail1': None}
NEXT = {'pelvis': fit([0, 4.2, 2.2]), 'loin': REST[ID['pelvis']], 'chest': REST[ID['loin']], 'withers': REST[ID['chest']]}
skip = {'root', 'tail2', 'tail3', 'tail4', 'mane1', 'mane2', 'mane3', 'forelock'}
for i, n in enumerate(NAMES):
    if n in skip: continue
    kids = [j for j in range(N) if PARENT[j] == i and NAMES[j] not in skip]
    tip = NEXT.get(n) if n in NEXT else TIP.get(n)
    if tip is None: tip = fit([0, 4.75, 1.7]) if n == 'tail1' else TOE[{'hoof_l': 'fl', 'hoof_r': 'fr', 'hhoof_l': 'hl', 'hhoof_r': 'hr'}[n]] + [0, .02, 0] if 'hoof' in n else REST[kids[0]]
    b = arm.data.edit_bones.new(n); b.head = B @ REST[i]; b.tail = B @ tip
bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='DESELECT'); body.select_set(True); arm.select_set(True); bpy.context.view_layer.objects.active = arm
print(bpy.ops.object.parent_set(type='ARMATURE_AUTO')); body.modifiers.clear(); body.parent = None
out = {}
dump(body, out, 'body1')
half = body.copy(); half.data = body.data.copy(); bpy.context.scene.collection.objects.link(half); modify(half, 'DECIMATE', ratio=.36); dump(half, out, 'body2')
last = body.copy(); last.data = body.data.copy(); bpy.context.scene.collection.objects.link(last); modify(last, 'DECIMATE', ratio=.10); dump(last, out, 'body3')
modify(body, 'SUBSURF', levels=1); dump(body, out, 'body0')
for k in ('mane', 'tail'):      # the names in the source are the wrong way round
    o = obj(k, fit(raw['tail' if k == 'mane' else 'mane']), raw[('tail' if k == 'mane' else 'mane') + '_sizes'], raw[('tail' if k == 'mane' else 'mane') + '_loops'], raw[('tail' if k == 'mane' else 'mane') + '_uv'])
    for p in o.data.polygons: p.use_smooth = True
    dump(o, out, k)
for s in 'LR':
    pass
out['eyes'] = np.stack([fit(raw['eye' + s]).mean(0) for s in 'LR'])
np.savez_compressed(sys.argv[1], **out)
