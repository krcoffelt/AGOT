"""Render clips to look at. python show.py SKIN.npz TEXTURES OUT.jpg CLIP:frame,frame... [view]"""
import sys, bpy, numpy as np
from mathutils import Vector
from rig import *
import hair

G = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0.]])


class Stage:
    def __init__(s, skin, tex, w=640, h=520, samples=12, lod='body0'):
        bpy.ops.wm.read_factory_settings(use_empty=True); s.d = d = np.load(skin); s.tex = tex; S = s.S = bpy.context.scene; s.parts = {}
        for k in (lod, 'mane', 'tail'):
            W = d[k + '_w'] if k == lod else hair.weigh(d[k + '_v'], d['body1_v'], d['body1_w'], k); s.add(k, d[k + '_v'], d[k + '_uv'], d[k + '_t'], *hair.four(W), s.coat() if k == lod else s.hair())
        for i, c in enumerate(d['eyes']):
            bpy.ops.mesh.primitive_uv_sphere_add(radius=.0345); o = bpy.context.object; bpy.ops.object.shade_smooth(); v = np.array([x.co for x in o.data.vertices]) @ G + c; m = bpy.data.materials.get('eye') or s.plain('eye', (.012, .006, .003), .04); o.data.materials.append(m)
            j = np.zeros((len(v), 4)); j[:, 0] = ID['head']; q = np.zeros((len(v), 4)); q[:, 0] = 1; s.parts['eye%d' % i] = (o, v, j.astype(int), q)
        bpy.ops.mesh.primitive_plane_add(size=60); s.plane = bpy.context.object; s.plane.data.materials.append(s.plain('ground', (.17, .15, .10), .95))
        w_ = bpy.data.worlds.new('w'); S.world = w_; w_.use_nodes = True; b = w_.node_tree.nodes['Background']; b.inputs[0].default_value = (.55, .65, .8, 1); b.inputs[1].default_value = .75
        l = bpy.data.lights.new('s', 'SUN'); l.energy = 3.6; l.angle = .02; o = bpy.data.objects.new('s', l); o.rotation_euler = (.75, .25, .7); S.collection.objects.link(o)
        c = bpy.data.cameras.new('c'); s.cam = bpy.data.objects.new('c', c); S.collection.objects.link(s.cam); S.camera = s.cam
        S.render.engine = 'CYCLES'; S.cycles.samples = samples; S.cycles.use_denoising = True; S.cycles.max_bounces = 4; S.render.resolution_x = w; S.render.resolution_y = h; S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Medium High Contrast'; S.render.use_persistent_data = True; S.render.image_settings.file_format = 'JPEG'; S.render.image_settings.quality = 92

    def plain(s, n, col, rough, metal=0.):
        m = bpy.data.materials.new(n); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal; return m

    def image(s, m, f, raw=False):
        i = m.node_tree.nodes.new('ShaderNodeTexImage'); i.image = bpy.data.images.load(s.tex + '/' + f)
        if raw: i.image.colorspace_settings.name = 'Non-Color'
        return i

    def coat(s): return s.textured('coat', 'HorseMain4k00.img', 'HorseMain4k00Norm00.img')
    def hair(s): return s.textured('hair', 'Hair12Main2k.img', None, True)

    def textured(s, n, col, nor=None, alpha=False, rough=.48):
        m = bpy.data.materials.new(n); m.use_nodes = True; t = m.node_tree; b = t.nodes['Principled BSDF']; b.inputs['Roughness'].default_value = rough; i = s.image(m, col); t.links.new(i.outputs[0], b.inputs['Base Color'])
        if alpha: t.links.new(i.outputs[1], b.inputs['Alpha'])
        if nor: k = s.image(m, nor, True); q = t.nodes.new('ShaderNodeNormalMap'); t.links.new(k.outputs[0], q.inputs[1]); t.links.new(q.outputs[0], b.inputs['Normal'])
        return m

    def add(s, name, v, uv, tri, j, w, mat):
        m = bpy.data.meshes.new(name); m.from_pydata((v @ G.T).tolist(), [], tri.tolist()); u = m.uv_layers.new(); u.data.foreach_set('uv', uv[np.array(tri).ravel()].astype(np.float32).ravel()); m.materials.append(mat); m.shade_smooth()
        o = bpy.data.objects.new(name, m); s.S.collection.objects.link(o); s.parts[name] = (o, v, j.astype(int), w)

    def pose(s, M):
        for o, v, j, w in s.parts.values():
            h = np.c_[v, np.ones(len(v))]; p = np.einsum('vk,vkab,vb->va', w, M[j], h) @ G.T; o.data.vertices.foreach_set('co', p.astype(np.float32).ravel()); o.data.update()

    def shot(s, f, frm, at, lens=50):
        s.cam.location = G @ np.array(frm, float); s.cam.data.lens = lens; s.cam.rotation_euler = (Vector(G @ np.array(at, float)) - s.cam.location).to_track_quat('-Z', 'Y').to_euler(); s.S.render.filepath = f; bpy.ops.render.render(write_still=True)


VIEWS = {'side': ((7.2, 1.5, .1), (0, 1.0, .1), 60), 'q': ((4.2, 1.7, 5.4), (0, 1.05, .2), 58), 'front': ((0, 1.5, 8), (0, 1.0, 0), 62), 'back': ((-3.6, 1.9, -5.6), (0, 1.0, 0), 55), 'close': ((1.7, 1.75, 2.9), (0, 1.75, 1.05), 60)}
if __name__ == '__main__':
    from PIL import Image
    import moves
    skin, tex, out = sys.argv[1:4]; view = sys.argv[5] if len(sys.argv) > 5 else 'side'; st = Stage(skin, tex, samples=8); pics = []
    for spec in sys.argv[4].split(' '):
        name, fr = spec.split(':'); M, slack = moves.clip(name); print(name, len(M), 'worst overreach m', round(slack, 3))
        for f in fr.split(','):
            k = int(float(f) * (len(M) - 1)); st.pose(M[k]); st.shot('/tmp/h/_f.jpg', *VIEWS[view]); pics.append(Image.open('/tmp/h/_f.jpg').convert('RGB'))
    col = len(sys.argv[4].split(' ')[0].split(':')[1].split(',')); a, b = pics[0].size; S = Image.new('RGB', (a * col, b * -(-len(pics) // col)))
    for i, p in enumerate(pics): S.paste(p, ((i % col) * a, (i // col) * b))
    S.save(out, quality=88)
