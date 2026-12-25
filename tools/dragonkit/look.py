"""Quick clay or shaded pictures of saved parts, for checking work in progress."""
import sys, os, time, math, bpy, numpy as np
from mathutils import Vector
B = lambda v: np.stack([v[..., 0], -v[..., 2], v[..., 1]], -1)
HDR = os.path.join(os.path.dirname(bpy.__file__) if 'dist-packages/bpy/5' in bpy.__file__ else '/usr/local/lib/python3.13/dist-packages/bpy', '5.3/datafiles/studiolights/world/')
if not os.path.isdir(HDR): HDR = bpy.utils.resource_path('LOCAL') + '/datafiles/studiolights/world/'
def reset(samples=16, hdr='sunset.exr', strength=.5, rot=0., bg=None):
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; s.render.engine = 'CYCLES'; c = s.cycles; c.samples = samples; c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'; c.use_adaptive_sampling = True; c.adaptive_threshold = .02; c.max_bounces = 6; c.sample_clamp_indirect = 6; c.transparent_max_bounces = 16
    s.view_settings.view_transform = 'AgX'; s.view_settings.look = 'AgX - Medium High Contrast'; s.render.use_persistent_data = True; w = bpy.data.worlds.new('w'); s.world = w; w.use_nodes = True; n, l = w.node_tree.nodes, w.node_tree.links; e = n.new('ShaderNodeTexEnvironment'); e.image = bpy.data.images.load(HDR + hdr); m = n.new('ShaderNodeMapping'); t = n.new('ShaderNodeTexCoord'); m.inputs['Rotation'].default_value[2] = rot; l.new(t.outputs['Generated'], m.inputs[0]); l.new(m.outputs[0], e.inputs[0]); b = n['Background']; l.new(e.outputs[0], b.inputs[0]); b.inputs[1].default_value = strength
    if bg is not None:
        b2 = n.new('ShaderNodeBackground'); b2.inputs[0].default_value = (*bg, 1); lp = n.new('ShaderNodeLightPath'); mx = n.new('ShaderNodeMixShader'); l.new(lp.outputs['Is Camera Ray'], mx.inputs[0]); l.new(b.outputs[0], mx.inputs[1]); l.new(b2.outputs[0], mx.inputs[2]); l.new(mx.outputs[0], n['World Output'].inputs[0])
    return s
def mesh(name, v, f, mat=None, attrs={}, uv=None, smooth=True):
    v = np.asarray(v); f = np.asarray(f); me = bpy.data.meshes.new(name); me.vertices.add(len(v)); me.vertices.foreach_set('co', B(v).astype(np.float32).ravel()); k = f.shape[1]; me.loops.add(f.size); me.loops.foreach_set('vertex_index', f.astype(np.int32).ravel()); me.polygons.add(len(f)); me.polygons.foreach_set('loop_start', np.arange(len(f), dtype=np.int32) * k)
    me.polygons.foreach_set('use_smooth', np.full(len(f), smooth)); me.update(calc_edges=True)
    for n, a in attrs.items():
        a = np.asarray(a, np.float32)
        if a.ndim == 1: me.attributes.new(n, 'FLOAT', 'POINT').data.foreach_set('value', a)
        else: me.attributes.new(n, 'FLOAT_COLOR', 'POINT').data.foreach_set('color', np.c_[a, np.ones(len(a))].astype(np.float32).ravel())
    if uv is not None: me.uv_layers.new(name='UVMap').data.foreach_set('uv', np.asarray(uv, np.float32).ravel())
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    if mat: me.materials.append(mat)
    return o
def aim(o, at): o.rotation_euler = (Vector(at) - o.location).to_track_quat('-Z', 'Y').to_euler()
def light(p, at, size, power, col=(1, 1, 1)): d = bpy.data.lights.new('a', 'AREA'); d.size = size; d.energy = power; d.color = col; o = bpy.data.objects.new('a', d); o.location = B(np.array(p, float)); aim(o, B(np.array(at, float))); bpy.context.scene.collection.objects.link(o); return o
def sun(direction, power, col=(1, 1, 1), soft=.02): d = bpy.data.lights.new('s', 'SUN'); d.energy = power; d.color = col; d.angle = soft; o = bpy.data.objects.new('s', d); o.location = B(np.array(direction, float)); aim(o, (0, 0, 0)); bpy.context.scene.collection.objects.link(o); return o
def cam(p, at, lens=70, fstop=None, focus=None):
    s = bpy.context.scene; d = bpy.data.cameras.new('c'); d.lens = lens; d.clip_start = .01; d.clip_end = 1e5; o = bpy.data.objects.new('c', d); o.location = B(np.array(p, float)); aim(o, B(np.array(at, float))); s.collection.objects.link(o); s.camera = o
    if fstop: d.dof.use_dof = True; d.dof.focus_distance = float(np.linalg.norm(np.array(focus if focus is not None else at, float) - np.array(p, float))); d.dof.aperture_fstop = fstop
    return o
def shoot(path, w=800, h=600, samples=None):
    t = time.time(); s = bpy.context.scene; s.render.resolution_x, s.render.resolution_y = w, h; s.render.image_settings.file_format = 'JPEG'; s.render.image_settings.quality = 93; s.render.filepath = path
    if samples: s.cycles.samples = samples
    bpy.ops.render.render(write_still=True); print('shot', path, round(time.time() - t, 1), flush=True)
def clay(col=(.42, .38, .34), rough=.55):
    m = bpy.data.materials.new('clay'); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough; return m
def sheet(files, out, cols=2):
    from PIL import Image
    im = [Image.open(f) for f in files]; w, h = im[0].size; S = Image.new('RGB', (w * cols, h * -(-len(im) // cols))); [S.paste(m, (i % cols * w, i // cols * h)) for i, m in enumerate(im)]; S.save(out, quality=90)
