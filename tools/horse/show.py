"""Render clips to look at. python show.py SKIN.npz TEXTURES OUT.jpg CLIP:frame,frame... [view]"""
import os, sys, bpy, numpy as np
from mathutils import Vector
from rig import *
import hair

G = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0.]])


class Stage:
    def __init__(s, skin, tex, w=int(os.environ.get('W', 640)), h=int(os.environ.get('H', 520)), samples=12, lod='body0'):
        bpy.ops.wm.read_factory_settings(use_empty=True); s.d = d = np.load(skin); s.tex = tex; S = s.S = bpy.context.scene; s.parts = {}
        for k in (lod, *([] if os.environ.get('BALD') else ['mane' + lod[-1]]), 'tail' + lod[-1]): s.add(k, d[k + '_v'], d[k + '_uv'], d[k + '_t'], *hair.four(d[k + '_w']), s.coat() if k == lod else s.hair(), d[k + '_n'])
        for k in filter(None, os.environ.get('WEAR', '').split(',')): s.add(k, d[k + '_v'], d[k + '_uv'], d[k + '_t'], *hair.four(d[k + '_w']), s.tack(), d[k + '_n'])
        bpy.ops.mesh.primitive_plane_add(size=60); s.plane = bpy.context.object; s.plane.data.materials.append(s.plain('ground', (.17, .15, .10), .95))
        w_ = bpy.data.worlds.new('w'); S.world = w_; w_.use_nodes = True; b = w_.node_tree.nodes['Background']; b.inputs[0].default_value = (.55, .65, .8, 1); b.inputs[1].default_value = .75
        l = bpy.data.lights.new('s', 'SUN'); l.energy = 3.6; l.angle = .02; o = bpy.data.objects.new('s', l); o.rotation_euler = (.75, .25, .7); S.collection.objects.link(o)
        if os.environ.get('STUDIO'):      # a dark room with a soft key and light from behind
            b.inputs[0].default_value = (.30, .33, .38, 1); b.inputs[1].default_value = .45; g = s.plane.data.materials[0].node_tree.nodes['Principled BSDF']; g.inputs['Base Color'].default_value = (.055, .058, .062, 1); bpy.data.objects.remove(o)
            s.plane.is_shadow_catcher = True; S.render.film_transparent = True
            for at, power, size, tone in (((4.5, -5.5, 5.5), 620, 2.2, (1, .95, .88)), ((-5, 3.5, 4.2), 330, 1.6, (.80, .89, 1)), ((5, 4.5, 3.5), 260, 1.2, (1, .92, .80)), ((-4, -6, 2), 90, 4, (.85, .9, 1))):
                l = bpy.data.lights.new('a', 'AREA'); l.energy = power; l.size = size; l.color = tone; q = bpy.data.objects.new('a', l); q.location = at; q.rotation_euler = (Vector((0, 0, 1.1)) - q.location).to_track_quat('-Z', 'Y').to_euler(); S.collection.objects.link(q)
        c = bpy.data.cameras.new('c'); s.cam = bpy.data.objects.new('c', c); S.collection.objects.link(s.cam); S.camera = s.cam
        S.render.engine = 'CYCLES'; S.cycles.samples = samples; S.cycles.use_denoising = True; S.cycles.max_bounces = 4; S.render.resolution_x = w; S.render.resolution_y = h; S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Medium High Contrast'; S.render.use_persistent_data = True; S.render.image_settings.file_format = 'JPEG'; S.render.image_settings.quality = 92

    def plain(s, n, col, rough, metal=0.):
        m = bpy.data.materials.new(n); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal; return m

    def image(s, m, f, raw=False):
        i = m.node_tree.nodes.new('ShaderNodeTexImage'); i.image = bpy.data.images.load(s.tex + '/' + f)
        if raw: i.image.colorspace_settings.name = 'Non-Color'
        return i

    def tack(s): return bpy.data.materials.get('tack') or s.textured('tack', *(f'T_Horse{os.environ.get("SET", "Blacks")}_{k}.jpg' for k in ('BaseColor', 'Normal', 'ORM')))
    def coat(s): return s.textured('coat', 'T_Horse%s_BaseColor.jpg' % os.environ.get('COAT', 'Bay'), 'T_Horse_Normal.jpg', 'T_Horse_ORM.png')
    def hair(s):
        if m := bpy.data.materials.get('hair'): return m
        m = s.textured('hair', 'T_HorseHair.png', None, None, True); t = m.node_tree; b = t.nodes['Principled BSDF']; i = next(n for n in t.nodes if n.type == 'TEX_IMAGE'); mix = t.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'; mix.inputs[0].default_value = 1
        mix.inputs[7].default_value = (*hair.TINTS[os.environ.get('COAT', 'Bay')], 1); t.links.new(i.outputs[0], mix.inputs[6]); t.links.new(mix.outputs[2], b.inputs['Base Color']); b.inputs['Roughness'].default_value = .52; b.inputs['Specular IOR Level'].default_value = .25; return m

    def textured(s, n, col, nor=None, orm=None, alpha=False, rough=.48):
        m = bpy.data.materials.new(n); m.use_nodes = True; t = m.node_tree; b = t.nodes['Principled BSDF']; b.inputs['Roughness'].default_value = rough; i = s.image(m, col); t.links.new(i.outputs[0], b.inputs['Base Color'])
        if orm: o = s.image(m, orm, True); q = t.nodes.new('ShaderNodeSeparateColor'); t.links.new(o.outputs[0], q.inputs[0]); t.links.new(q.outputs[1], b.inputs['Roughness']); t.links.new(q.outputs[2], b.inputs['Metallic'])
        if alpha: t.links.new(i.outputs[1], b.inputs['Alpha'])
        if nor: k = s.image(m, nor, True); q = t.nodes.new('ShaderNodeNormalMap'); v = t.nodes.new('ShaderNodeRGBCurve'); v.mapping.curves[1].points[0].location = (0, 1); v.mapping.curves[1].points[1].location = (1, 0); v.mapping.update(); t.links.new(k.outputs[0], v.inputs[1]); t.links.new(v.outputs[0], q.inputs[1]); t.links.new(q.outputs[0], b.inputs['Normal'])
        return m

    def add(s, name, v, uv, tri, j, w, mat, n):
        m = bpy.data.meshes.new(name); m.from_pydata((v @ G.T).tolist(), [], tri.tolist()); u = m.uv_layers.new(); u.data.foreach_set('uv', uv[np.array(tri).ravel()].astype(np.float32).ravel()); m.materials.append(mat); m.shade_smooth()
        m.normals_split_custom_set_from_vertices((n @ G.T).tolist())
        o = bpy.data.objects.new(name, m); s.S.collection.objects.link(o); s.parts[name] = (o, v, j.astype(int), w)

    def pose(s, M):
        for o, v, j, w in s.parts.values():
            h = np.c_[v, np.ones(len(v))]; p = np.einsum('vk,vkab,vb->va', w, M[j], h) @ G.T; o.data.vertices.foreach_set('co', p.astype(np.float32).ravel()); o.data.update()

    def shot(s, f, frm, at, lens=50):
        s.cam.location = G @ np.array(frm, float); s.cam.data.lens = lens; s.cam.rotation_euler = (Vector(G @ np.array(at, float)) - s.cam.location).to_track_quat('-Z', 'Y').to_euler(); s.S.render.filepath = f
        if not s.S.render.film_transparent: bpy.ops.render.render(write_still=True); return
        from PIL import Image
        s.S.render.image_settings.file_format = 'PNG'; s.S.render.image_settings.color_mode = 'RGBA'; s.S.render.filepath = f + '.png'; bpy.ops.render.render(write_still=True); p = Image.open(f + '.png'); h = p.height; y = np.linspace(0, 1, h)[:, None, None]; g = np.array([74, 78, 82]) * (.62 + .55 * np.exp(-((y - .72) / .30) ** 2)); b = Image.fromarray(np.broadcast_to(g, (h, p.width, 3)).astype(np.uint8)).convert('RGBA'); b.alpha_composite(p); b.convert('RGB').save(f, quality=93); os.remove(f + '.png')


VIEWS = {'port': ((4.7, 1.7, 5.6), (0, 1.10, .02), 74), 'flank': ((-4.9, 1.7, 5.2), (0, 1.10, .02), 74), 'mounted': ((4.7, 1.9, 5.6), (0, 1.32, .02), 66), 'seat': ((-.02, 2.42, -.30), (0, 1.98, 1.6), 26), 'tall': ((7.4, 1.7, 5.2), (0, 1.55, -.25), 46), 'film': ((5.0, 1.55, 5.6), (-.05, 1.02, .12), 50), 'pass': ((8.4, 1.4, 1.2), (0, 1.02, .12), 58), 'side': ((8.4, 1.5, .1), (0, 1.08, .12), 62), 'q': ((4.7, 1.8, 5.6), (0, 1.12, .15), 60), 'front': ((0, 1.6, 8.6), (0, 1.1, 0), 62), 'back': ((-4.0, 1.9, -5.9), (0, 1.08, 0), 58), 'close': ((1.9, 1.95, 2.7), (.02, 1.78, 1.05), 72), 'head': ((2.3, 1.85, 1.75), (0, 1.77, 1.08), 72), 'eye': ((.85, 1.9, 1.62), (.05, 1.80, 1.08), 72), 'legs': ((3.0, .55, 1.6), (0, .42, .30), 50), 'right': ((-4.7, 1.8, 5.0), (0, 1.12, .1), 60)}
if __name__ == '__main__':
    from PIL import Image
    import moves
    tmp = '/tmp/_f%d.jpg' % os.getpid()
    skin, tex, out = sys.argv[1:4]; view = sys.argv[5] if len(sys.argv) > 5 else 'side'; st = Stage(skin, tex, samples=8); pics = []
    for spec in sys.argv[4].split(' '):
        name, fr = spec.split(':'); M, slack = moves.clip(name); print(name, len(M), 'worst overreach m', round(slack, 3))
        for f in fr.split(','):
            k = int(float(f) * (len(M) - 1)); st.pose(M[k]); st.shot(tmp, *VIEWS[view]); pics.append(Image.open(tmp).convert('RGB'))
    col = len(sys.argv[4].split(' ')[0].split(':')[1].split(',')); a, b = pics[0].size; S = Image.new('RGB', (a * col, b * -(-len(pics) // col)))
    for i, p in enumerate(pics): S.paste(p, ((i % col) * a, (i // col) * b))
    S.save(out, quality=88)
