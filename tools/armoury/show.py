"""Pictures of the armoury: show.py <picture> <file> [width height samples]"""
import sys
import bpy
from mathutils import Euler, Matrix, Vector
from forge import *
import arms, store, finish

def scene(sky='/tmp/hdr/sunset.exr', strength=.28):
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; s.render.engine = 'CYCLES'; c = s.cycles; c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'; c.use_adaptive_sampling = True; c.adaptive_threshold = .02; c.max_bounces = 6; c.sample_clamp_indirect = 6; s.view_settings.view_transform = 'AgX'; s.view_settings.look = 'AgX - Medium High Contrast'
    w = bpy.data.worlds.new('w'); s.world = w; w.use_nodes = True; n, l = w.node_tree.nodes, w.node_tree.links; e = n.new('ShaderNodeTexEnvironment'); e.image = bpy.data.images.load(sky); bg = n.get('Background') or n.new('ShaderNodeBackground'); l.new(e.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = strength; o = n.get('World Output') or n.new('ShaderNodeOutputWorld'); l.new(bg.outputs[0], o.inputs[0]); return s
def dusk():
    """what the camera sees behind things: a dim evening sky over the sea. The light still comes from the sky picture"""
    t = bpy.context.scene.world.node_tree; n, l = t.nodes, t.links; out = next(q for q in n if q.type == 'OUTPUT_WORLD'); lit = out.inputs[0].links[0].from_socket; tc = n.new('ShaderNodeTexCoord'); m = n.new('ShaderNodeMapping'); m.inputs['Scale'].default_value = (1.2, 1.2, 6); nz = n.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 2.2; nz.inputs['Detail'].default_value = 8; sp = n.new('ShaderNodeSeparateXYZ'); a = n.new('ShaderNodeMath'); a.operation = 'MULTIPLY_ADD'; a.inputs[1].default_value = .24; r = n.new('ShaderNodeValToRGB')
    l.new(tc.outputs['Generated'], m.inputs[0]); l.new(m.outputs[0], nz.inputs[0]); l.new(tc.outputs['Generated'], sp.inputs[0]); l.new(nz.outputs[0], a.inputs[0]); l.new(sp.outputs[2], a.inputs[2]); l.new(a.outputs[0], r.inputs[0]); e = r.color_ramp.elements; [e.new(.5) for _ in range(3)]
    for q, (p, c) in zip(e, ((0, (.20, .18, .16)), (.13, (.46, .36, .27)), (.24, (.34, .32, .31)), (.40, (.17, .20, .235)), (.8, (.06, .085, .115)))): q.position = p; q.color = (*c, 1)
    b = n.new('ShaderNodeBackground'); l.new(r.outputs[0], b.inputs[0]); b.inputs[1].default_value = .8; lp = n.new('ShaderNodeLightPath'); mx = n.new('ShaderNodeMixShader'); l.new(lp.outputs['Is Camera Ray'], mx.inputs[0]); l.new(lit, mx.inputs[1]); l.new(b.outputs[0], mx.inputs[2]); l.new(mx.outputs[0], out.inputs[0])
def light(at, to, size, power, colour):
    d = bpy.data.lights.new('l', 'AREA'); d.size, d.energy, d.color = size, power, colour; o = bpy.data.objects.new('l', d); o.location = to_blender(at); o.rotation_euler = (Vector(to_blender(to)) - o.location).to_track_quat('-Z', 'Y').to_euler(); bpy.context.scene.collection.objects.link(o)
def camera(at, to, lens, fstop=None):
    d = bpy.data.cameras.new('c'); d.lens = lens; d.clip_start = .01; o = bpy.data.objects.new('c', d); o.location = to_blender(at); o.rotation_euler = (Vector(to_blender(to)) - o.location).to_track_quat('-Z', 'Y').to_euler(); bpy.context.scene.collection.objects.link(o); bpy.context.scene.camera = o
    if fstop: d.dof.use_dof = True; d.dof.focus_distance = (Vector(to_blender(to)) - o.location).length; d.dof.aperture_fstop = fstop
def shoot(path, w, h, samples):
    s = bpy.context.scene; s.render.resolution_x, s.render.resolution_y = w, h; s.cycles.samples = samples; s.render.image_settings.file_format = 'JPEG'; s.render.image_settings.quality = 93; s.render.filepath = path; bpy.ops.render.render(write_still=True)
def put(item, v=0, at=(0, 0, 0), turn=(0, 0, 0), level=-1, house=None):
    """stand an item in the scene; turn is degrees about x, y and z of item space, applied in that order"""
    F = Forge(level); arms.ITEMS[item][0](F, v); M = [Matrix.Rotation(math.radians(a), 3, Vector(to_blender(q))) for a, q in zip(turn, np.eye(3))]; R = (M[2] @ M[1] @ M[0]).to_4x4(); R.translation = Vector(to_blender(at))
    for o in F.objects(store.surfaces(item, v, house=house)): o.matrix_world = R
    print(item, v, triangles(F.parts), flush=True)
def wall(w=3.4, h=2.2, z=-.02, seed=4):
    """the weathered side of a store shed"""
    F = Forge(); rng = np.random.default_rng(seed); y = -.05
    while y < h:
        d = rng.uniform(.17, .25); x = np.linspace(-w / 2, w / 2, 60); F.sweep(f'b{y}', np.c_[x, 0 * x + y + d / 2 + .004 * np.sin(x * 2 + y * 9), 0 * x + z - .018 + rng.normal(0, .005)], A(0, 0, 1), bar_section(d - .006, .036, 40), 'wall', plank=rng.random()); y += d
    F.sheet('behind', np.array([[(-w, -1, z - .06), (w, -1, z - .06)], [(-w, h + 1, z - .06), (w, h + 1, z - .06)]], float), 'wall')
    m = finish.wood('wall', (.030, .023, .018), (.115, .092, .072), .8, .05, .9)
    for q in m.node_tree.nodes:                                         # lie the grain along the boards
        if q.type in ('AMBIENT_OCCLUSION', 'BEVEL'):                     # a backdrop doesn't need the slow touches
            for w in [w for g in q.outputs for w in g.links]: sink = w.to_socket; m.node_tree.links.remove(w); setattr(sink, 'default_value', 1. if sink.type == 'VALUE' else (0, 0, 0))
        if q.type == 'MAPPING': s = q.inputs['Scale'].default_value; q.inputs['Scale'].default_value = (s[2], s[1], s[0])
    F.objects(lambda _: m)
KEY = lambda: (light((-2.6, 2.7, 2.3), (0, .9, 0), .30, 230, (1, .82, .62)), light((2.4, 1.5, 2.6), (0, .9, 0), 1.4, 20, (.72, .84, 1)))
def rack(n):
    scene(); wall(); KEY()
    if n == 'blacks':
        put('levy_round', 0, (-.86, .98, .05)); put('levy_board', 1, (-.10, .97, .04)); put('levy_axe', 0, (.38, .82, .03), (0, -90, 0)); put('levy_mace', 0, (.66, .82, .05), (0, -90, 0)); put('levy_blade', 0, (.93, .72, .03), (0, -90, 0)); put('levy_blade', 2, (1.17, .72, .03), (0, -90, 0)); [put('levy_spear', q, (.85, 1.52 + .13 * q, .03), (0, 90, 90)) for q in range(3)]
    if n == 'greens':
        put('warden_kite', 0, (-.92, 1.06, .04)); put('warden_round', 1, (-.12, .98, .03)); [put('warden_sword', q, (.48 + .29 * q, .62, .03), (0, 90, 0)) for q in range(3)]; [put('warden_spear', q, (.98, 1.60 + .13 * q, .03), (0, 90, 90)) for q in range(2)]
    camera((.12, 1.22, 4.1), (.06, 1.16, 0), 52)
def close(item, v, turn=(0, 0, 0), y=0., dist=1.6, lens=70): scene(); wall(z=-.25); KEY(); put(item, v, (0, 1 - y, 0), turn); camera((-.35 * dist, 1.12, dist), (0, 1, 0), lens)
def field_of_banners(which):
    """both armies' colours against an evening sky"""
    scene(strength=.5); dusk(); light((-6, 5, 5), (0, 2, 0), .8, 1500, (1, .80, .58)); light((3, 3, -6), (0, 2, 0), 2., 500, (1, .72, .45)); F = Forge(); x = np.linspace(-14, 14, 90); X, Z = np.meshgrid(x, x); F.sheet('ground', np.stack([X, -1.0 + .05 * np.sin(X * 1.7) * np.sin(Z * 1.3), Z], -1), 'g', flip=True); F.objects(lambda _: finish.plain('g', (.075, .058, .042), .8, .5, 3.))
    for n, v, x, z, t, who in dict(blacks=(('levy_banner', 0, -3.4, -.4, 12, 'dustin'), ('levy_banner', 0, -1.75, .2, 4, 'blackwood'), ('levy_banner', 1, .1, -.8, -6, 'rhaenyra'), ('levy_banner', 0, 2.05, .1, 2, 'footly')), greens=(('warden_banner', 0, -2.2, .2, 14, 'roxton'), ('warden_banner', 1, -.75, -.7, -4, 'hightower'), ('warden_banner', 1, .95, -.7, 4, 'aegon'), ('warden_banner', 0, 2.35, .2, -10, 'peake')))[which]: put(n, v, (x, 0, z), (0, t, 0), house=who)
    camera((-.35 if which == 'blacks' else .1, .35, 8.4), (-.35 if which == 'blacks' else .1, 1.62, 0), 42)
def tools():
    scene(); wall(); KEY(); put('warden_bow', 0, (-1.05, 1.15, .05), (0, 90, 0)); put('levy_bow', 0, (-.70, 1.15, .05), (0, 90, 0)); put('warden_quiver', 0, (-.18, 1.35, .06), (0, 90, 0)); put('levy_quiver', 0, (.12, 1.35, .06), (0, 90, 0)); [put('arrow', q % 2, (.30 + .055 * q, .80, .03)) for q in range(4)]; put('warden_horn', 0, (.62, 1.35, .05), (0, 90, 0)); put('levy_horn', 0, (.72, .75, .05), (0, 90, 0)); put('levy_maul', 0, (1.22, .85, .06), (0, -90, 0)); camera((.12, 1.22, 3.9), (.08, 1.16, 0), 54)
def heroes():
    scene(); wall(4.8, 3.2); KEY(); put('dustin_shield', 0, (-1.55, 1.05, .04)); put('dustin_sword', 0, (-.96, .68, .03), (0, 90, 0)); put('vigilance', 0, (-.70, .66, .03), (0, 90, 0)); put('orphan_maker', 0, (-.44, .66, .03), (0, 90, 0)); put('daeron_sword', 0, (-.18, .68, .03), (0, 90, 0)); put('hugh_hammer', 0, (.10, .86, .06), (0, 90, 0)); put('rivers_bow', 0, (.50, 1.15, .05), (0, 90, 0)); put('vyne_bow', 0, (.78, 1.15, .05), (0, 90, 0)); put('warden_kite', 0, (1.48, 1.12, .04))
    put('bryndon_axe', 0, (-.55, 2.16, .06), (0, 68, 90)); put('pate_spear', 0, (.15, 2.42, .03), (0, 90, 90)); camera((-.05, 1.50, 5.9), (-.05, 1.42, 0), 50)
VIEWS = dict(heroes=heroes, banners_blacks=lambda: field_of_banners('blacks'), banners_greens=lambda: field_of_banners('greens'), tools=tools, blacks=lambda: rack('blacks'), greens=lambda: rack('greens'))
if __name__ == '__main__':
    a = sys.argv; W, H, S = (int(q) for q in a[3:6]) if len(a) > 5 else (1600, 1000, 40)
    VIEWS[a[1]]() if a[1] in VIEWS else close(a[1], int(a[6]) if len(a) > 6 else 0, eval(a[7]) if len(a) > 7 else (0, 0, 0), float(a[8]) if len(a) > 8 else 0., float(a[9]) if len(a) > 9 else 1.6)
    shoot(a[2], W, H, S)
