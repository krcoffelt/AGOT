"""Move a fully detailed character out of the rest pose, using the shared skeleton and the solver in tools/atelier/moves.py."""
import moves as mv
from rig import B_, IX, POS, soft, TOR, limb_q, skirt, _cut
from body import *
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as Ro

LOOSE = ('buckle', 'bar', 'prong', 'loop', 'rv_', 'stitch', 'fuzz')       # small parts follow whatever they are fixed to
HAIR = ('comb', 'baby', 'stray', 'fly', 'brow_', 'browh', 'brow', 'lash', 'down', 'beard', 'moust', 'stub', 'tear', 'eye_', 'tie')


def weights(name, p):
    """(n, bones) for the vertices p of the part called name, in the rest pose."""
    n = len(p); W = np.zeros((n, len(B_))); y = p[:, 1]; st = lambda *a: name.startswith(a); S = 'l' if p[:, 0].mean() > 0 else 'r'; m = 1 if S == 'l' else -1; q = p * [m, 1, 1]; I = lambda b: IX[f'{b}_{S}']; tl = limb_q(q, sol.EL, sol.WR); tu = limb_q(q, sol.SH, sol.EL)
    def put(**k):
        for b, w in k.items(): W[:, IX[b] if b in IX else I(b)] += w
        return W
    if st('braid', 'tuft', 'tie'): return soft(y, [(1.36, 'spine_05'), (1.47, 'spine_05'), (1.535, 'head')])
    if st('head'): return soft(y, [(1.45, 'spine_05'), (1.51, 'neck_01'), (1.555, 'neck_02'), (1.60, 'head')])
    if st(*HAIR): return soft(y, [(1.45, 'spine_05'), (1.51, 'neck_01'), (1.55, 'head')])
    if st('blade', 'guard', 'grip', 'pommel', 'ferr', 'bow', 'spear'): return put(weapon_r=1)
    if st('board', 'rim', 'boss', 'grbar'): return put(shield_l=1)
    if st('collar'): return soft(y, [(1.47, 'spine_05'), (1.56, 'neck_01')])
    if st('gorget', 'chain', 'should'): return put(spine_05=1)
    if st('plate', 'side', 'badge', 'lan'): return put(spine_05=1) if y.mean() > 1.40 else put(spine_04=1)
    if st('tasset', 'tas', 'tst'): return put(pelvis=.45, thigh=.55) if not st('tst') else put(pelvis=.8, thigh=.2)
    if st('hoop', 'belt', 'lamp', 'scab', 'horn', 'pouch', 'quiver'): return put(pelvis=1)
    if st('helm', 'leaf', 'band', 'bead', 'brow_', 'browb', 'finial', 'nasal', 'lining', 'horn_s') and not st('horn'): return put(head=1)
    if st('haute'): return put(clavicle=.75, upperarm=.25)
    if st('cop', 'spst'): return put(clavicle=.5, upperarm=.5)
    if st('lame', 'lrim'): u = min(.97, .60 + .10 * int(name[5])); return put(upperarm=u, clavicle=1 - u)
    if st('elbow', 'couter'): return put(upperarm=.5, lowerarm=.5)
    if st('vamb', 'brs', 'brac', 'bre', 'spl'): return put(lowerarm=1)
    if st('gcuff', 'glove'): h = sstep(-.02, .05, limb_q(q, sol.WR, sol.HA) * np.linalg.norm(sol.HA - sol.WR)); W[:, I('hand')] = h; W[:, I('lowerarm')] = 1 - h; return W
    if st('gamb_sl', 'sleeve', 'cuff'): f = sstep(-.13, .15, tl); c = (1 - sstep(-.15, .30, tu)) * .5; W[:, I('lowerarm')] = f; W[:, I('upperarm')] = (1 - f) * (1 - c); W[:, I('clavicle')] = (1 - f) * c; return W
    if st('knee', 'krim'): return put(calf=.55, thigh=.45)
    if st('greave', 'grim', 'gst', 'bootcuff'): return put(calf=1)
    if st('hose'): return soft(y, [(.40, 'calf_' + S), (.47, 'calf_' + S), (.575, 'thigh_' + S), (.86, 'thigh_' + S), (.99, 'pelvis')])
    if st('boot', 'sole', 'heel', 'bst'): W = soft(y, [(.02, 'foot_' + S), (.095, 'foot_' + S), (.175, 'calf_' + S), (.3, 'calf_' + S)]); f = sstep(.07, .135, p[:, 2]) * (y < .12); W *= (1 - f)[:, None]; W[:, I('ball')] += f; return W
    if st('pelt', 'fur', 'paw'):                                                            # a skin over the shoulders gives with the arms and hangs like a cloak
        T = soft(y, TOR); f = sstep(1.36, 1.22, y) * (p[:, 2] < -.02); T *= (1 - f)[:, None]
        for i, k in enumerate('rml'): T += soft(y, [(.70, f'cape_{k}_03'), (1.02, f'cape_{k}_02'), (1.36, f'cape_{k}_01'), (1.47, 'spine_05')]) * (f * np.clip(1 - np.abs(np.interp(p[:, 0] / .17, [-1, 0, 1], [0, 1, 2]) - i), 0, 1))[:, None]
        for k, s in (('l', 1), ('r', -1)): x = p[:, 0] * s; sh = sstep(.10, .22, x) * sstep(1.12, 1.30, y); T *= (1 - sh * .85)[:, None]; T[:, IX['clavicle_' + k]] += sh * .45; T[:, IX['upperarm_' + k]] += sh * .40
        return _cut(T)
    if st('cloak'):
        t = np.interp(p[:, 0] / (.15 * (1 + .35 * (1.5 - y))), [-1, 0, 1], [0, 1, 2])
        for i, k in enumerate('rml'): W += soft(y, [(.45, f'cape_{k}_04'), (.70, f'cape_{k}_03'), (1.02, f'cape_{k}_02'), (1.36, f'cape_{k}_01'), (1.47, 'spine_05')]) * np.clip(1 - np.abs(t - i), 0, 1)[:, None]
        return _cut(W)
    T = soft(y, TOR)                                                                        # mail, coat, mantle, skirts
    for k, s in (('l', 1), ('r', -1)): x = p[:, 0] * s; sh = sstep(.11, .20, x) * sstep(1.30, 1.40, y); T *= (1 - sh * .8)[:, None]; T[:, IX['clavicle_' + k]] += sh * .5; T[:, IX['upperarm_' + k]] += sh * .3
    return _cut(skirt(T, p, y))


def solve(**change):
    p = dict(mv.REST); p.update(change); p.update({q: tuple(p[q]) + (0,) * (3 - len(p[q])) for q in ('yl', 'yr')}); return mv.solve(lambda m: np.array(p[m], float))      # the cloak keeps its simulated hang behind the chest


def apply(R, P):
    """Bend every mesh, instance cloud and strand in the scene to bone rotations R and joints P."""
    todo, V, WW = [], [], []
    for o in list(bpy.context.scene.collection.objects):
        if o.hide_render or o.type not in ('MESH', 'CURVES') or o.name.startswith(('ground', 'pier', 'arch', 'flat')): continue
        d = o.data; at = d.vertices if o.type == 'MESH' else d.attributes['position'].data; v = np.empty(len(at) * 3, np.float32); at.foreach_get('co' if o.type == 'MESH' else 'vector', v); v = G(v.reshape(-1, 3).astype(float)); inst = o.type == 'MESH' and any(m.type == 'NODES' for m in o.modifiers); W = None
        if not o.name.startswith(LOOSE):
            two = o.name.startswith(('sleeve', 'mantle', 'hauberk')) or not o.name.startswith(('hose',)); W = weights(o.name, v)
            if not inst and o.type == 'MESH': k = max(1, len(v) // 6000); V.append(v[::k]); WW.append(W[::k])
            elif inst and o.name.startswith(('sleeve', 'mantle', 'hauberk')): V.append(v[::6]); WW.append(W[::6])
        todo.append((o, v, W, inst))
    tree = cKDTree(np.concatenate(V)); WW = np.concatenate(WW); T = P - np.einsum('ijk,ik->ij', R, POS)
    for o, v, W, inst in todo:
        if W is None:
            if o.type == 'MESH' and not inst: W = np.repeat(WW[tree.query(v.mean(0)[None], k=9)[1][0]].mean(0)[None], len(v), 0)
            else: W = WW[tree.query(v)[1]]
        M = np.einsum('ij,jkl->ikl', W, R); w = np.einsum('ikl,il->ik', M, v) + W @ T; b = B(w).astype(np.float32).ravel()
        if o.type == 'MESH': o.data.vertices.foreach_set('co', b)
        else: o.data.attributes['position'].data.foreach_set('vector', b)
        if inst:
            r = o.data.attributes['rot'].data; e = np.empty(len(v) * 3, np.float32); r.foreach_get('vector', e); C = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0.]]); Q = Ro.from_matrix(C @ M @ C.T) * Ro.from_euler('xyz', e.reshape(-1, 3)); r.foreach_set('vector', Q.as_euler('xyz').astype(np.float32).ravel())
        o.data.update_tag()
    j = IX['pelvis']
    for o in bpy.context.scene.collection.objects:
        if o.name.startswith('lamp_light'): o.location = B(R[j] @ G(np.array(o.location)) + T[j])


def hold(R, P, right=None, left=None):
    """Put finished items from tools/armoury in the hands of a posed character."""
    import sys, os; sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'armoury')); import arms, store
    from forge import Forge
    from mathutils import Matrix
    from rig import AXR, hd_
    C = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0.]]); y = AXR * [-1, 1, 1]; h = hd_ * [-1, 1, 1]; z = nrm(h - y * (h @ y)); sword = np.stack([np.cross(y, z), y, z], 1); n = nrm(A(.80, .02, .60)); u = nrm(A(0, 1, 0) - n * n[1]); shield = np.stack([np.cross(u, n), u, n], 1)
    for item, bone, rest in ((right, 'weapon_r', sword), (left, 'shield_l', shield)):
        if not item: continue
        F = Forge(-1); arms.ITEMS[item][0](F, 0); j = IX[bone]; M = Matrix((C @ R[j] @ rest @ C.T).tolist()).to_4x4(); M.translation = B(P[j]).tolist()
        for o in F.objects(store.surfaces(item, 0)): o.matrix_world = M
