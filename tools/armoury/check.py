"""Pictures of the finished game models with their baked textures: check.py <folder> <out.jpg> <group> <item> [<item> ...]
Each item is shown at every detail level, heaviest first."""
import sys
import bpy
from show import *

ARMS = __file__.rsplit('/', 1)[0] + '/../../unreal/Strand/Art/Arms/Textures/T_HouseArms.jpg'

def look(folder, group, house=None):
    m = bpy.data.materials.new(group); m.use_nodes = True; t = m.node_tree; b = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED')
    def im(n, colour): x = t.nodes.new('ShaderNodeTexImage'); x.image = bpy.data.images.load(f'{folder}/Textures/T_{group}_{n}.png', check_existing=True); x.image.colorspace_settings.name = 'sRGB' if colour else 'Non-Color'; return x
    c, n, o = im('BaseColor', True), im('Normal', False), im('ORM', False) if group[-5:] != 'cloth' else None; s = t.nodes.new('ShaderNodeSeparateColor'); g = t.nodes.new('ShaderNodeInvert'); j = t.nodes.new('ShaderNodeCombineColor'); q = t.nodes.new('ShaderNodeNormalMap'); t.links.new(n.outputs[0], s.inputs[0]); t.links.new(s.outputs[1], g.inputs[1]); [t.links.new(a, j.inputs[k]) for k, a in enumerate((s.outputs[0], g.outputs[0], s.outputs[2]))]; t.links.new(j.outputs[0], q.inputs[1]); t.links.new(q.outputs[0], b.inputs['Normal']); t.links.new(c.outputs[0], b.inputs['Base Color'])
    if o: p = t.nodes.new('ShaderNodeSeparateColor'); t.links.new(o.outputs[0], p.inputs[0]); t.links.new(p.outputs[1], b.inputs['Roughness']); t.links.new(p.outputs[2], b.inputs['Metallic'])
    else: t.links.new(c.outputs[1], b.inputs['Alpha'])
    if house: bear(m, folder, group, house, b, c)
    return m
def bear(m, folder, group, house, b, base):
    """lay a house's arms over the pale paint, the way M_Shields does in the game"""
    import houses; t = m.node_tree; i = list(houses.HOUSES).index(house); new = lambda k, **q: [n := t.nodes.new('ShaderNode' + k), [setattr(n, a, v) for a, v in q.items()]][0]; link = t.links.new
    uv = new('UVMap', uv_map='Arms'); x = new('SeparateXYZ'); link(uv.outputs[0], x.inputs[0]); tall = new('Math', operation='GREATER_THAN'); link(x.outputs[0], tall.inputs[0]); tall.inputs[1].default_value = 1.
    def math(op, a, c): n = new('Math', operation=op); [link(q, n.inputs[k]) if hasattr(q, 'links') else setattr(n.inputs[k], 'default_value', q) for k, q in enumerate((a, c))]; return n.outputs[0]
    u = math('DIVIDE', math('ADD', math('SUBTRACT', x.outputs[0], tall.outputs[0]), i % 8), 8.); v = math('DIVIDE', math('ADD', math('SUBTRACT', x.outputs[1], tall.outputs[0]), 3. - i // 8 * 2), 4.); p = new('CombineXYZ'); link(u, p.inputs[0]); link(v, p.inputs[1])
    arms_ = new('TexImage', image=bpy.data.images.load(ARMS, check_existing=True)); link(p.outputs[0], arms_.inputs[0]); mask = new('TexImage', image=bpy.data.images.load(f'{folder}/Textures/T_{group}_Paint.png', check_existing=True)); mask.image.colorspace_settings.name = 'Non-Color'
    gain = new('VectorMath', operation='SCALE'); gain.inputs['Scale'].default_value = 1.25; link(arms_.outputs[0], gain.inputs[0]); mix = new('Mix', data_type='RGBA', blend_type='MULTIPLY', clamp_result=False); link(mask.outputs[0], mix.inputs[0]); link(base.outputs[0], mix.inputs[6]); link(gain.outputs[0], mix.inputs[7]); link(mix.outputs[2], b.inputs['Base Color'])
if __name__ == '__main__':
    folder, path, group, *items = sys.argv[1:]; scene(); KEY(); wall(10, 4, z=-.3); step = .45 if not any(q in items[0] for q in ('round', 'shield', 'kite')) else .9; x = -(len(items) * 4 - 1) * step / 2
    for name in items:                                                  # name or name=house
        name, _, house = name.partition('='); m = look(folder, group, house)
        for level in range(4):
            bpy.ops.import_scene.fbx(filepath=f'{folder}/{name}_lod{level}.fbx'); o = bpy.context.selected_objects[0]; o.data.materials.clear(); o.data.materials.append(m); print(name, level, [round(q, 3) for q in o.dimensions], flush=True); shield = any(q in name for q in ('round', 'board', 'kite', 'shield', 'banner')); o.matrix_world = Matrix.Translation(to_blender((x, 1., 0))) @ Matrix.Rotation(math.radians(0 if shield else -80), 4, 'Z') @ o.matrix_world; x += step
    camera((0, 1.15, max(1.6, len(items) * 4 * step * 1.15)), (0, 1.1 if step > .5 else 1.25, 0), 38); shoot(path, 1500, 560, 16)
