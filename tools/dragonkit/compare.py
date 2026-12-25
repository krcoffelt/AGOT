"""The owner's Drogon and our dragon from the same angles in the same light. python compare.py HEAD.npz BODY.npz OUTDIR [ours|drogon|both] [scale] [samples]"""
import sys; from look import *; from sculpt import A, nrm
REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
def drogon(length=24.):
    """Loads the model from the repository at rest, standing it at our dragon's scale. Returns its head joint and snout in our space."""
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=REPO + '/public/models/drogon_rig.glb'); new = set(bpy.data.objects) - before; arm = [o for o in new if o.type == 'ARMATURE'][0]; arm.data.pose_position = 'REST'; k = length / 40.3
    for o in list(new):
        if o.type == 'MESH' and len(o.data.vertices) < 100: new.discard(o); bpy.data.objects.remove(o); continue
        if o.type != 'MESH': continue
        for m in o.data.materials:
            n, l = m.node_tree.nodes, m.node_tree.links; b = [x for x in n if x.type == 'BSDF_PRINCIPLED'][0]; [l.remove(q) for q in list(l) if q.to_socket == b.inputs['Alpha']]; b.inputs['Alpha'].default_value = 1; b.inputs['Roughness'].default_value = .55
            t = n.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(REPO + '/public/models/drogon_rig_%s_n.jpg' % ('head' if 'Head' in m.name else 'body')); t.image.colorspace_settings.name = 'Non-Color'; q = n.new('ShaderNodeNormalMap'); q.inputs[0].default_value = .8; l.new(t.outputs[0], q.inputs[1]); l.new(q.outputs[0], b.inputs['Normal'])
    bpy.context.view_layer.update(); w = lambda n: arm.matrix_world @ arm.data.bones[n].head_local; h, s, c = w('Bip002-Head'), w('Dummy001'), w('Bip002-Spine2'); e = bpy.data.objects.new('hold', None); bpy.context.scene.collection.objects.link(e)
    for o in new:
        if o.parent is None: o.parent = e
    e.scale = (k,) * 3; back = lambda q: A(q[0], q[2], -q[1]) * k; e.location = (0, 0, 0); return back(h), back(s), back(c)
VIEWS = ['side', 'front', 'top', 'three', 'headside', 'headthree', 'headtop', 'neck', 'skin', 'wing']
def views(h, s, c):
    """Cameras placed from the head joint, the snout tip and the chest, so both animals are framed alike."""
    f = nrm(s - h); L = np.linalg.norm(s - h); up = nrm(A(0, 1, 0) - f * f[1]); x = np.cross(up, f); H = lambda a, b, d: h + (x * a + up * b + f * d) * L; m = A(0, c[1], c[2] - 4.5)
    return dict(side=(m + A(46, 1, 0), m, 58), front=(m + A(0, 0, 42), m + A(0, .5, 0), 34), top=(m + A(0, 44, .1), m, 40), three=(m + A(19, 5, 24), m + A(1.5, .5, 2), 38), headside=(H(3.6, .15, .35), H(0, .12, .30), 62), headthree=(H(2.2, .55, 2.5), H(0, .10, .30), 62), headtop=(H(.02, 4., .5), H(0, 0, .3), 62), neck=(c + A(9, 3, 9), c + A(0, .5, 2.5), 50), skin=(H(1.5, .3, -1.6), H(.2, 0, -1.6), 50), wing=(c + A(9, 13, 7), c + A(7.5, 0, -2), 32))
if __name__ == '__main__':
    out, who = sys.argv[3], sys.argv[4]; sc, sp = float(sys.argv[5]), int(sys.argv[6]); names = sys.argv[7].split(',') if len(sys.argv) > 7 else VIEWS; import show
    for w in (['drogon', 'ours'] if who == 'both' else [who]):
        reset(sp); show.sky(16.); sun(A(4, 4.2, 3.4), 4.2, (1, .86, .70), .012); light((-16, 14, -10), (0, 4, 0), 14, 4000, (.7, .8, 1.))
        if w == 'drogon': p = drogon()
        else: import rig, vermithor_body as bb; show.dragon(dict(np.load(sys.argv[1])), dict(np.load(sys.argv[2])), dict(t={}, move=(0, 0, 0))); p = (rig.HEADS[rig.IX['head']], bb.H0 + bb.HS * A(0, .15, 3.2), rig.HEADS[rig.IX['chest']])
        print(w, [np.round(q, 2).tolist() for q in p])
        for n in names: cam(*[A(*q) if np.ndim(q) else q for q in views(*p)[n]]); shoot(f'{out}/c_{w}_{n}.jpg', int(1000 * sc), int(660 * sc))
