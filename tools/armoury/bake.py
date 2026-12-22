"""Turn the full models into game models: one shared texture set per group, four detail levels per item.

  python bake.py <group> <size> <out folder> [only the layout: --layout]

Writes T_<group>_BaseColor / _Normal (DirectX) / _ORM, and <item>_<version>_lod<0-3>.fbx plus a .json describing them.
"""
import json, os, re, sys, time
import bpy
from PIL import Image
from forge import *
import arms, store

GROUPS = dict(
    WardenArms=[('warden_sword', 0), ('warden_sword', 1), ('warden_sword', 2), ('warden_spear', 0), ('warden_spear', 1), ('warden_bow', 0), ('warden_bow', 1), ('warden_quiver', 0), ('warden_horn', 0), ('arrow', 0), ('arrow', 1), ('warden_banner', 0), ('warden_banner', 1)],
    LevyArms=[('levy_blade', 0), ('levy_blade', 1), ('levy_blade', 2), ('levy_axe', 0), ('levy_axe', 1), ('levy_axe', 2), ('levy_maul', 0), ('levy_spear', 0), ('levy_spear', 1), ('levy_spear', 2), ('levy_bow', 0), ('levy_bow', 1), ('levy_quiver', 0), ('levy_horn', 0), ('levy_banner', 0), ('levy_banner', 1)],
    WardenShields=[('warden_round', q) for q in range(4)] + [('warden_kite', q) for q in range(4)],
    LevyShields=[('levy_round', q) for q in range(4)] + [('levy_board', q) for q in range(4)])


def tile(name): return re.sub(r'^a\d+_', 'a_', re.sub(r'(?<=boss_nail)\d+|(?<=straw)\d+(?=$|_)|(?<=loop)\d+|(?<=tie)\d+|(?<=vane)\d+', '', name))     # small repeated parts share one place in the texture
def built(item, v, level): F = Forge(level); arms.ITEMS[item][0](F, v); return [p for p in F.parts if p['name'] != 'cloth']
def pack(rects, size, gap=5):
    """largest common density at which every rectangle fits, on shelves, long sides lying down"""
    def attempt(d):
        R = sorted(((min(size - 2 * gap, max(4, max(w, h) * f * d)), max(4, min(w, h) * f * d), key, h > w) for key, (w, h, f) in rects.items()), key=lambda r: (-r[1], -r[0])); shelves = []; y = 0; out = {}
        for L, T, key, up in R:
            s = next((s for s in shelves if s[1] + L + gap <= size and T <= s[2]), None)
            if s is None:
                if y + T + gap > size: return None
                s = [y, 0, T]; shelves.append(s); y += T + gap
            out[key] = ((s[1] + gap / 2) / size, (s[0] + gap / 2) / size, L / size, T / size, up); s[1] += L + gap
        return out
    lo, hi = 50., 12000.
    for _ in range(22): m = (lo + hi) / 2; lo, hi = (m, hi) if attempt(m) else (lo, m)
    return attempt(lo), lo
def placed(parts, item, v, place):
    out = []
    for p in parts:
        key = (item, v, tile(p['name']))
        if key not in place: raise SystemExit(f'{key} exists only at a lighter level')
        x, y, w, h, up = place[key]; u = p['uv']; u = np.c_[u[:, 1], 1 - u[:, 0]] if up else u; out.append(dict(p, uv=u * [w, h] + [x, y]))
    return out
def game_mesh(parts, name):
    """joined and cut into triangles, so that baking and Unreal agree on every normal"""
    import bmesh
    o = join(parts, name); b = bmesh.new(); b.from_mesh(o.data); bmesh.ops.triangulate(b, faces=b.faces[:], quad_method='FIXED'); b.to_mesh(o.data); b.free(); return o

def bake(group, size, out):
    os.makedirs(out + '/Textures', exist_ok=True); t0 = time.time(); bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; s.render.engine = 'CYCLES'; s.cycles.use_denoising = False; s.cycles.max_bounces = 2
    todo = GROUPS[group]; low = {q: built(*q, 0) for q in todo}; rects = {}
    for q, parts in low.items():
        for p in parts: key = (*q, tile(p['name'])); w, h = p['size']; old = rects.get(key, (0, 0, 0)); rects[key] = (max(w, old[0]), max(h, old[1]), max(p['fine'], old[2]))
    place, density = pack(rects, size); print(group, len(rects), 'islands,', round(density), 'pixels a metre', flush=True); info = dict(group=group, density=round(density), items={})
    images = {n: bpy.data.images.new(n, size, size, float_buffer=False) for n in ('N', 'AO', 'C', 'R', 'M')}
    for n in images: images[n].colorspace_settings.name = 'sRGB' if n == 'C' else 'Non-Color'; images[n].generated_color = (.5, .5, 1, 1) if n == 'N' else (1, 1, 1, 1) if n == 'AO' else (.05, .04, .03, 1) if n == 'C' else (.7, .7, .7, 1) if n == 'R' else (0, 0, 0, 1)
    export(group, todo, place, out, info)
    if '--layout' in sys.argv: return
    target = bpy.data.materials.new('bake'); target.use_nodes = True; node = target.node_tree.nodes.new('ShaderNodeTexImage'); target.node_tree.nodes.active = node
    for q in todo:
        F = Forge(-1); arms.ITEMS[q[0]][0](F, q[1]); F.parts = [p for p in F.parts if p['name'] != 'cloth']; look = store.surfaces(*q); hi = F.objects(look); seen = set(); once = []
        for p in placed(low[q], *q, place):
            if tile(p['name']) not in seen: seen.add(tile(p['name'])); once.append(p)
        lo = game_mesh(once, 'low'); lo.data.materials.append(target); lo.visible_shadow = lo.visible_diffuse = lo.visible_glossy = lo.visible_transmission = False
        bpy.ops.object.select_all(action='DESELECT'); [h.select_set(True) for h in hi]; lo.select_set(True); bpy.context.view_layer.objects.active = lo
        def run(n, kind, spp): node.image = images[n]; s.cycles.samples = spp; bpy.ops.object.bake(type=kind, use_selected_to_active=True, cage_extrusion=.006, max_ray_distance=.014, margin=4, use_clear=False)
        run('N', 'NORMAL', 4); run('AO', 'AO', 20); mats = {h.data.materials[0] for h in hi}
        for n, sock in (('C', 'Base Color'), ('R', 'Roughness'), ('M', 'Metallic')):
            undo = []
            for m in mats:
                k = m.node_tree; b = next((x for x in k.nodes if x.type == 'BSDF_PRINCIPLED'), None); o = next(x for x in k.nodes if x.type == 'OUTPUT_MATERIAL')
                if b is None: continue
                e = k.nodes.new('ShaderNodeEmission'); i = b.inputs[sock]; was = o.inputs[0].links[0].from_socket
                if i.is_linked: k.links.new(i.links[0].from_socket, e.inputs[0])
                else: x = i.default_value; e.inputs[0].default_value = tuple(x) if hasattr(x, '__len__') else (x, x, x, 1)
                k.links.new(e.outputs[0], o.inputs[0]); undo.append((k, was, o, e))
            run(n, 'EMIT', 6); [(k.links.new(w, o.inputs[0]), k.nodes.remove(e)) for k, w, o, e in undo]
        for o in hi + [lo]: d = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(d)
        for m in mats: bpy.data.materials.remove(m)
        print(q, round(time.time() - t0), 's', flush=True)
    px = {}
    for n, im in images.items(): a = np.empty(size * size * 4, np.float32); im.pixels.foreach_get(a); px[n] = a.reshape(size, size, 4)[::-1, :, :3]
    save = lambda a, n: Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).save(f'{out}/Textures/T_{group}_{n}.png')
    save(px['C'], 'BaseColor'); save(np.stack([px['N'][..., 0], 1 - px['N'][..., 1], px['N'][..., 2]], -1), 'Normal'); save(np.stack([px['AO'][..., 0], px['R'][..., 0], px['M'][..., 0]], -1), 'ORM')
def export(group, todo, place, out, info):
    for item, v in todo:
        tris = []; name = f'{item}_{v}'
        for level in range(4):
            parts = built(item, v, level); parts = [p for p in parts if (item, v, tile(p['name'])) in place]; o = game_mesh(placed(parts, item, v, place), name); m = bpy.data.materials.get('M_' + group) or bpy.data.materials.new('M_' + group); o.data.materials.append(m)
            bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.export_scene.fbx(filepath=f'{out}/{name}_lod{level}.fbx', use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', add_leaf_bones=False, bake_anim=False, use_tspace=True, colors_type='NONE', apply_scale_options='FBX_SCALE_NONE', axis_forward='-Z', axis_up='Y')
            tris.append(sum(len(p.vertices) - 2 for p in o.data.polygons)); d = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(d)
        info['items'][name] = tris
    json.dump(info, open(f'{out}/{group}.json', 'w'), indent=1); print(info, flush=True)
if __name__ == '__main__': bake(sys.argv[1], int(sys.argv[2]), sys.argv[3])
