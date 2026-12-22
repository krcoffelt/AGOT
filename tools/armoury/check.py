"""Pictures of the finished game models with their baked textures: check.py <folder> <out.jpg> <group> <item> [<item> ...]
Each item is shown at every detail level, heaviest first."""
import sys
import bpy
from show import *

def look(folder, group):
    m = bpy.data.materials.new(group); m.use_nodes = True; t = m.node_tree; b = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED')
    def im(n, colour): x = t.nodes.new('ShaderNodeTexImage'); x.image = bpy.data.images.load(f'{folder}/Textures/T_{group}_{n}.png', check_existing=True); x.image.colorspace_settings.name = 'sRGB' if colour else 'Non-Color'; return x
    c, n, o = im('BaseColor', True), im('Normal', False), im('ORM', False) if group[-5:] != 'cloth' else None; s = t.nodes.new('ShaderNodeSeparateColor'); g = t.nodes.new('ShaderNodeInvert'); j = t.nodes.new('ShaderNodeCombineColor'); q = t.nodes.new('ShaderNodeNormalMap'); t.links.new(n.outputs[0], s.inputs[0]); t.links.new(s.outputs[1], g.inputs[1]); [t.links.new(a, j.inputs[k]) for k, a in enumerate((s.outputs[0], g.outputs[0], s.outputs[2]))]; t.links.new(j.outputs[0], q.inputs[1]); t.links.new(q.outputs[0], b.inputs['Normal']); t.links.new(c.outputs[0], b.inputs['Base Color'])
    if o: p = t.nodes.new('ShaderNodeSeparateColor'); t.links.new(o.outputs[0], p.inputs[0]); t.links.new(p.outputs[1], b.inputs['Roughness']); t.links.new(p.outputs[2], b.inputs['Metallic'])
    else: t.links.new(c.outputs[1], b.inputs['Alpha'])
    return m
if __name__ == '__main__':
    folder, path, group, *items = sys.argv[1:]; scene(); KEY(); wall(10, 4, z=-.3); m = look(folder, group); x = -.45 * 4 * len(items) / 2 + .2; step = .45 if 'round' not in items[0] else .9; x = -(len(items) * 4 - 1) * step / 2
    for name in items:
        for level in range(4):
            bpy.ops.import_scene.fbx(filepath=f'{folder}/{name}_lod{level}.fbx'); o = bpy.context.selected_objects[0]; o.data.materials.clear(); o.data.materials.append(m); print(name, level, [round(q, 3) for q in o.dimensions], flush=True); shield = any(q in name for q in ('round', 'board', 'kite', 'shield', 'banner')); o.matrix_world = Matrix.Translation(to_blender((x, 1., 0))) @ Matrix.Rotation(math.radians(0 if shield else -80), 4, 'Z') @ o.matrix_world; x += step
    camera((0, 1.15, max(1.6, len(items) * 4 * step * 1.15)), (0, 1.1 if step > .5 else 1.25, 0), 38); shoot(path, 1500, 560, 16)
