"""Turn the full models into game models: one shared texture set per group, four detail levels per item.

  python bake.py <group> <size> <out folder> [only the layout: --layout]

Writes T_<group>_BaseColor / _Normal (DirectX) / _ORM, for shields _Paint (where a house's arms show), and <item>_<version>_lod<0-3>.fbx plus a .json describing them.
"""
import json, os, re, sys, time
import bpy
from PIL import Image
from scipy.ndimage import gaussian_filter
from forge import *
import arms, store

GROUPS = dict(
    HeroArms=[(q, 0) for q in ('dustin_sword', 'dustin_shield', 'vigilance', 'bryndon_axe', 'rivers_bow', 'hugh_hammer', 'daeron_sword', 'pate_spear', 'vyne_bow', 'orphan_maker')],
    WardenArms=[('warden_sword', 0), ('warden_sword', 1), ('warden_sword', 2), ('warden_spear', 0), ('warden_spear', 1), ('warden_bow', 0), ('warden_bow', 1), ('warden_quiver', 0), ('warden_horn', 0), ('arrow', 0), ('arrow', 1), ('warden_banner', 0), ('warden_banner', 1)],
    LevyArms=[('levy_blade', 0), ('levy_blade', 1), ('levy_blade', 2), ('levy_axe', 0), ('levy_axe', 1), ('levy_axe', 2), ('levy_maul', 0), ('levy_mace', 0), ('levy_mace', 1), ('levy_spear', 0), ('levy_spear', 1), ('levy_spear', 2), ('levy_bow', 0), ('levy_bow', 1), ('levy_quiver', 0), ('levy_horn', 0), ('levy_banner', 0), ('levy_banner', 1)],
    WardenShields=[('warden_round', q) for q in range(4)] + [('warden_kite', q) for q in range(4)],
    LevyShields=[('levy_round', q) for q in range(4)] + [('levy_board', q) for q in range(4)])

TALL = ('warden_kite', 'levy_board')

def tile(name): return re.sub(r'^a\d+_', 'a_', re.sub(r'_under$|(?<=boss_nail)\d+|(?<=loop)\d+|(?<=tie)\d+|(?<=spike)\d+|(?<=vane)\d+', '', name))     # small repeated parts share one place in the texture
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
        x, y, w, h, up = place[key]; u = p['uv']; u = np.c_[u[:, 1], 1 - u[:, 0]] if up else u; more = dict(uv2=p['uv'] * .996 + .002 + [item in TALL, 0]) if p['name'] == 'front' else {}; out.append(dict(p, uv=u * [w, h] + [x, y], **more))      # a shield's face also carries where the arms go: 0..1 across, and 1..2 on the tall shapes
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
    wide = dict(N=size, C=size, AO=size // 2, RM=size // 2); images = {n: bpy.data.images.new(n, q, q, float_buffer=False) for n, q in wide.items()}      # shade, roughness and metal are soft enough for half size
    for n in images: images[n].colorspace_settings.name = 'sRGB' if n == 'C' else 'Non-Color'; images[n].generated_color = (.5, .5, 1, 1) if n == 'N' else (1, 1, 1, 1) if n == 'AO' else (.05, .04, .03, 1) if n == 'C' else (.7, 0, 0, 1)
    export(group, todo, place, out, info)
    if '--layout' in sys.argv: return
    target = bpy.data.materials.new('bake'); target.use_nodes = True; node = target.node_tree.nodes.new('ShaderNodeTexImage'); target.node_tree.nodes.active = node
    clay = bpy.data.materials.new('clay'); clay.use_nodes = True; hi, once = [], []
    for spot, q in enumerate(todo):                                     # every item stands in its own place, so that one pass can cover the whole group
        F = Forge(-1); arms.ITEMS[q[0]][0](F, q[1]); F.parts = [p for p in F.parts if p['name'] != 'cloth']; objects = F.objects(store.surfaces(*q, blank=True)); by = A(spot * 4., 0, 0); seen = set()
        for h in objects: h.location = to_blender(by); hi.append(h)
        for p in placed(low[q], *q, place):
            if tile(p['name']) not in seen: seen.add(tile(p['name'])); once.append(dict(p, v=p['v'] + by))
    lo = game_mesh(once, 'low'); lo.data.materials.append(target); lo.visible_shadow = lo.visible_diffuse = lo.visible_glossy = lo.visible_transmission = False
    bpy.ops.object.select_all(action='DESELECT'); [h.select_set(True) for h in hi]; lo.select_set(True); bpy.context.view_layer.objects.active = lo
    def run(n, kind, spp): node.image = images[n]; s.cycles.samples = spp; t1 = time.time(); bpy.ops.object.bake(type=kind, use_selected_to_active=True, cage_extrusion=.006, max_ray_distance=.014, margin=4 if wide[n] == size else 2, use_clear=False); print('baked', n, round(time.time() - t1), 'seconds', flush=True)
    own = [h.data.materials[0] for h in hi]; mats = set(own); wear = lambda n: [setattr(x, 'samples', n) for m in mats for x in m.node_tree.nodes if x.type in ('BEVEL', 'AMBIENT_OCCLUSION')]
    cut = without_wear(mats); run('N', 'NORMAL', 2); [k.links.new(x, y) for k, x, y in cut]; [h.data.materials.__setitem__(0, clay) for h in hi]; run('AO', 'AO', 20); [h.data.materials.__setitem__(0, m) for h, m in zip(hi, own)]; wear(3)      # shade needs only the shapes, so plain clay saves most of the time
    for n in ('C', 'RM'):                                               # roughness, metal and where the paint survives share one pass, as red, green and blue
        undo = []
        for m in mats:
            k = m.node_tree; b = next((x for x in k.nodes if x.type == 'BSDF_PRINCIPLED'), None); o = next(x for x in k.nodes if x.type == 'OUTPUT_MATERIAL')
            if b is None: continue
            e = k.nodes.new('ShaderNodeEmission'); new = [e]; was = o.inputs[0].links[0].from_socket
            def feed(i, to):
                if i.is_linked: k.links.new(i.links[0].from_socket, to)
                else: to.default_value = tuple(i.default_value) if to.type == 'RGBA' else i.default_value
            if n == 'C': feed(b.inputs['Base Color'], e.inputs[0])
            else: c = k.nodes.new('ShaderNodeCombineColor'); new.append(c); feed(b.inputs['Roughness'], c.inputs[0]); feed(b.inputs['Metallic'], c.inputs[1]); [k.links.new(x.outputs[0], c.inputs[2]) for x in k.nodes if x.label == 'paint']; k.links.new(c.outputs[0], e.inputs[0])
            k.links.new(e.outputs[0], o.inputs[0]); undo.append((k, was, o, new))
        run(n, 'EMIT', 2 if n == 'C' else 3)
        for k, was, o, new in undo: k.links.new(was, o.inputs[0]); [k.nodes.remove(e) for e in new]
    px = {}
    for n, im in images.items(): q = wide[n]; a = np.empty(q * q * 4, np.float32); im.pixels.foreach_get(a); px[n] = a.reshape(q, q, 4)[::-1, :, :3]
    save = lambda a, n: Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).save(f'{out}/Textures/T_{group}_{n}.png')
    save(px['C'], 'BaseColor'); save(np.stack([px['N'][..., 0], 1 - px['N'][..., 1], px['N'][..., 2]], -1), 'Normal'); save(np.stack([gaussian_filter(px['AO'][..., 0], .7), px['RM'][..., 0], px['RM'][..., 1]], -1), 'ORM')
    if group.endswith('Shields') or group == 'HeroArms': save(px['RM'][..., [2, 2, 2]], 'Paint')
def without_wear(mats):
    """unplug the slow edge and crevice finders while the bumps are baked: they hardly touch them. Returns what to plug back"""
    cut = []
    for m in mats:
        k = m.node_tree
        for x in [x for x in k.nodes if x.type in ('BEVEL', 'AMBIENT_OCCLUSION')]:
            still = k.nodes.new('ShaderNodeNewGeometry').outputs['Normal'] if x.type == 'BEVEL' else k.nodes.new('ShaderNodeValue').outputs[0]
            if x.type != 'BEVEL': still.default_value = 1.
            for l in [l for g in x.outputs for l in g.links]: a, b = l.from_socket, l.to_socket; cut.append((k, a, b)); k.links.new(still, b)
    return cut
def banners(size, out):
    """a cloth texture for every house, cut out by its alpha: hanging for the greens, flying for the blacks. Then the light meshes. size is the longer side"""
    os.makedirs(out + '/Textures', exist_ok=True); info = {}
    for item, house in [('levy_banner', q) for q in ('dustin', 'blackwood', 'footly', 'rhaenyra', 'river_red')] + [('warden_banner', q) for q in ('hightower', 'roxton', 'peake', 'aegon')]:
        bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; s.render.engine = 'CYCLES'; s.cycles.use_denoising = False; look = store.surfaces(item, 0, house=house)('cloth'); torn, w, h = store.flag(item, house)[2:]; W, H = (size, round(size * h / w)) if w > h else (round(size * w / h), size)
        F = Forge(0); F.sheet('cloth', np.array([[(-w / 2, h / 2, 0), (w / 2, h / 2, 0)], [(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0)]]), 'cloth', (w, h), plan=np.array([[(0, 1), (1, 1)], [(0, 0), (1, 0)]], float), flip=True); o = join(F.parts, 'flat'); o.data.materials.append(look); bpy.context.view_layer.objects.active = o; o.select_set(True); k = look.node_tree; out_ = next(x for x in k.nodes if x.type == 'OUTPUT_MATERIAL'); p = next(x for x in k.nodes if x.type == 'BSDF_PRINCIPLED'); im = k.nodes.new('ShaderNodeTexImage'); k.nodes.active = im; px = {}
        for n in ('N', 'C'):
            i = bpy.data.images.new(n, W, H); i.colorspace_settings.name = 'sRGB' if n == 'C' else 'Non-Color'; im.image = i; s.cycles.samples = 6
            if n == 'C': e = k.nodes.new('ShaderNodeEmission'); k.links.new(p.inputs['Base Color'].links[0].from_socket, e.inputs[0]); k.links.new(e.outputs[0], out_.inputs[0])
            else: k.links.new(p.outputs[0], out_.inputs[0])
            bpy.ops.object.bake(type='EMIT' if n == 'C' else 'NORMAL', margin=0); a = np.empty(W * H * 4, np.float32); i.pixels.foreach_get(a); px[n] = a.reshape(H, W, 4)[::-1, :, :3]
        mask = np.asarray(Image.open(torn).convert('L').resize((W, H), Image.LANCZOS), np.float32) / 255; N = px['N']; put = lambda a, n: Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).save(f'{out}/Textures/T_{house}_cloth_{n}.png'); put(np.dstack([px['C'], mask]), 'BaseColor'); put(np.stack([N[..., 0], 1 - N[..., 1], N[..., 2]], -1), 'Normal'); print(house, flush=True)
    for item in store.CLOTHS:
        for v, house in enumerate(store.CLOTHS[item][1]):
            tris = []; name = f'{item}_{v}_cloth'
            for level in range(4):
                F = Forge(level); arms.ITEMS[item][0](F, v); o = game_mesh([q for q in F.parts if q['name'] == 'cloth'], name); o.data.materials.append(bpy.data.materials.get('M_Cloth') or bpy.data.materials.new('M_Cloth')); tris.append(len(o.data.polygons)); write(o, f'{out}/{name}_lod{level}.fbx')
            info[name] = tris
    json.dump(dict(group='Banners', items=info, usual={f'{i}_{v}_cloth': h for i, (_, u) in store.CLOTHS.items() for v, h in enumerate(u)}), open(f'{out}/Banners.json', 'w'), indent=1); print(info)
def write(o, path):
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', add_leaf_bones=False, bake_anim=False, use_tspace=True, colors_type='NONE', apply_scale_options='FBX_SCALE_NONE', axis_forward='-Z', axis_up='Y'); d = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(d)
def bow_rig(name, item, v, place, out):
    """the bow again as a skinned mesh in centimetres, with one bone and a shape named Draw: 0 at rest, 1 with the nock 0.70 m behind the grip"""
    s = bpy.context.scene.unit_settings; s.scale_length = .01
    for level in range(3):
        F = Forge(level); arms.ITEMS[item][0](F, v); G = Forge(level); arms.ITEMS[item][0](G, v); arms.drawn(G); o, d = (game_mesh(placed(q.parts, item, v, place), n) for q, n in ((F, name + '_rig'), (G, 'd'))); rest, far = (np.array([x.co for x in q.data.vertices]) * 100 for q in (o, d)); o.data.vertices.foreach_set('co', rest.astype(np.float32).ravel()); o.shape_key_add(name='Basis'); o.shape_key_add(name='Draw').data.foreach_set('co', far.astype(np.float32).ravel()); bpy.data.objects.remove(d)
        o.data.materials.append(bpy.data.materials.get('M_Bow') or bpy.data.materials.new('M_Bow')); r = bpy.data.objects.new('Armature', bpy.data.armatures.new('bow')); bpy.context.scene.collection.objects.link(r); bpy.context.view_layer.objects.active = r; bpy.ops.object.mode_set(mode='EDIT'); b = r.data.edit_bones.new('bow'); b.head, b.tail = (0, 0, 0), (0, 0, 10); bpy.ops.object.mode_set(mode='OBJECT')
        g = o.vertex_groups.new(name='bow'); g.add(list(range(len(rest))), 1., 'REPLACE'); o.parent = r; o.modifiers.new('a', 'ARMATURE').object = r; bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); r.select_set(True)
        bpy.ops.export_scene.fbx(filepath=f'{out}/{name}_rig_lod{level}.fbx', use_selection=True, object_types={'MESH', 'ARMATURE'}, mesh_smooth_type='FACE', add_leaf_bones=False, bake_anim=False, axis_forward='-Z', axis_up='Y'); bpy.data.objects.remove(o); bpy.data.objects.remove(r)
    s.scale_length = 1.
def export(group, todo, place, out, info):
    for item, v in todo:
        tris = []; name = f'{item}_{v}'
        for level in range(4):
            parts = built(item, v, level); parts = [p for p in parts if (item, v, tile(p['name'])) in place]; o = game_mesh(placed(parts, item, v, place), name); m = bpy.data.materials.get('M_' + group) or bpy.data.materials.new('M_' + group); o.data.materials.append(m)
            tris.append(len(o.data.polygons)); write(o, f'{out}/{name}_lod{level}.fbx')
        info['items'][name] = tris
        if 'bow' in item: bow_rig(name, item, v, place, out); info.setdefault('drawn', []).append(name)
    json.dump(info, open(f'{out}/{group}.json', 'w'), indent=1); print(info, flush=True)
if __name__ == '__main__': banners(int(sys.argv[2]), sys.argv[3]) if sys.argv[1] == 'Banners' else bake(sys.argv[1], int(sys.argv[2]), sys.argv[3])
