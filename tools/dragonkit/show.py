"""Posed, lit pictures of the finished brute. python show.py HEAD.npz BODY.npz OUTDIR pose:cam,pose:cam [scale] [samples] [--clay]"""
import sys; from look import *; import mats, rig, brute_head as bh, brute_body as bb; from kit import nrm, A, noise
from show_head import eyeball
POSES = dict(
    threat=dict(t={'pelvis': (-12, 0, 0), 'spine_01': (-5, 3, 0), 'spine_02': (-6, 3, 0), 'chest': (-6, 3, 0), 'neck_01': (-14, 6, 0), 'neck_02': (-2, 8, 0), 'neck_03': (20, 9, 0), 'head': (43, 10, 7), 'jaw': (3, 0, 0), 'tail_01': (10, -5, 0), 'tail_02': (8, -9, 0), 'tail_03': (5, -12, 0), 'tail_04': (0, -14, 0), 'tail_05': (-5, -14, 0), 'tail_06': (-7, -12, 0), 'tail_07': (-8, -8, 0), 'thigh_r': (10, -6, 0), 'calf_r': (4, 0, 0), 'foot_r': (-2, 0, 0), 'thigh_l': (2, 8, 0), 'calf_l': (10, 0, 0), 'foot_l': (0, 0, 0),
        'clavicle_': (0, 0, 12), 'upperarm_': (-14, 0, 34), 'lowerarm_': (-6, 6, -8), 'hand_': (0, 2, -14), 'finger_12_': (0, 4, -7), 'finger_13_': (0, 4, -9), 'finger_22_': (0, 3, -7), 'finger_23_': (4, 0, -8), 'finger_32_': (8, 0, -5), 'finger_33_': (8, 0, 0), 'finger_42_': (9, 0, 0), 'finger_43_': (8, 0, 0)}, move=(0, -.12, 0)),
    flight=dict(t={'root': (3, 0, -20), 'spine_01': (2, 0, 0), 'neck_01': (3, 5, 0), 'neck_02': (3, 6, 0), 'neck_03': (1, 7, 0), 'head': (0, 8, 10), 'jaw': (-6, 0, 0), 'tail_01': (-4, -2, 0), 'tail_02': (-3, -5, 0), 'tail_03': (0, -7, 0), 'tail_04': (3, -8, 0), 'tail_05': (4, -6, 0), 'thigh_': (58, 0, 0), 'calf_': (20, 0, 0), 'foot_': (50, 0, 0), 'toe_01_': (32, 0, 0), 'toe_02_': (32, 0, 0), 'toe_03_': (32, 0, 0), 'toe_04_': (-22, 0, 0),
        'clavicle_': (0, 0, 7), 'upperarm_': (0, 0, 17), 'lowerarm_': (0, -4, -10), 'hand_': (0, 0, -8), 'finger_12_': (0, 0, 7), 'finger_13_': (0, 0, 9), 'finger_22_': (0, 0, 6), 'finger_23_': (0, 0, 8), 'finger_32_': (-4, 0, 4), 'finger_42_': (-6, 0, 0)}, move=(0, 42, 0)))
def dragon(h, b, P, clay=None):
    M = rig.pose(P['t'], P['move']); mt = lambda m: clay or m; HW = lambda p: rig.head_weights(p); bw = rig.body_weights
    def low(v, W):      # smooth weights over the hide are found on a sample and spread: quick, and free of seams
        ix = np.arange(0, len(v), max(1, len(v) // 60000)); w = W(v[ix]); from scipy.spatial import cKDTree; d, i = cKDTree(v[ix]).query(v[ix], k=12); 
        for _ in range(5): w = w[i].mean(1)
        d, i = cKDTree(v[ix]).query(v, k=4, workers=-1); a = 1 / (d + .02); a /= a.sum(1, keepdims=True); return sum(w[i[:, j]] * a[:, j:j + 1] for j in range(4))
    S = lambda v, w: rig.skin(v, w, M); at = lambda d, k: dict(s=d[k + '_s'], r=d[k + '_r']); H = bb.H0
    mesh('hide', S(b['v'], low(b['v'], bw)), b['f'], mt(mats.hide('hide2')), dict(col=b['col'], wet=b['wet'], edge=b['edge'])); mesh('skin', S(h['v'] + H, HW(h['v'])), h['f'], mt(mats.hide('hide1')), dict(col=h['col'], wet=h['wet'], edge=h['edge']))
    mesh('bplate', S(b['plate_v'], bw(b['plate_o'])), b['plate_f'], mt(mats.horn('bplate', (.020, .013, .011), (.050, .030, .022), (.34, .255, .17), .46, 1.2)), at(b, 'plate')); mesh('claw', S(b['claw_v'], bw(b['claw_o'])), b['claw_f'], mt(mats.horn('claw', (.045, .035, .028), (.03, .024, .02), (.10, .08, .06), .32, 2)), at(b, 'claw'))
    mesh('plate', S(h['plate_v'] + H, HW(h['plate_o'])), h['plate_f'], mt(mats.horn('plate', (.020, .013, .011), (.050, .030, .022), (.34, .255, .17), .46, 2.)), at(h, 'plate')); mesh('horn', S(h['horn_v'] + H, HW(h['horn_o'])), h['horn_f'], mt(mats.horn('horn')), at(h, 'horn')); mesh('teeth', S(h['teeth_v'] + H, HW(h['teeth_o'])), h['teeth_f'], mt(mats.tooth()), at(h, 'teeth'))
    cl = mt(bpy.data.materials['claw']); tk = np.round(b['tipclaw_r'] * 4).astype(int)
    for s_ in (1, -1): w = np.zeros((len(tk), rig.N)); w[np.arange(len(tk)), [rig.IX[f'finger_{q + 1}3' + ('_l' if s_ > 0 else '_r')] for q in tk]] = 1; mesh('tipclaw', S(b['tipclaw_v'] * [s_, 1, 1], w), b['tipclaw_f'][:, ::s_], cl, at(b, 'tipclaw'))
    tw = np.zeros((len(h['tv']), rig.N)); tw[:, rig.IX['jaw']] = 1; mesh('tongue', S(h['tv'] + H, tw), h['tf'], mt(mats.flesh())); wm, dm = mats.wing(), mats.hide('digits', .5); hm = M[rig.IX['head']]; e = mats.eye()
    for s in (1, -1):
        mesh('wing', S(b['mv'] * [s, 1, 1], rig.wing_weights(b['ms'], b['mt'], b['mk'], s)), b['mf'], mt(wm), dict(u=b['ms'], t=b['mt'], w=b['mw'], rim=b['mr'], k=b['mk'] * 3.7 + s)); mesh('digit', S(b['dv'] * [s, 1, 1], rig.finger_weights(b['dk'], b['ds'], s)), b['df'][:, ::s], mt(dm), dict(col=b['dc'], wet=0 * b['ds'], edge=b['de']))
        eyeball(hm[:3, :3] @ (bh.EYE * [s, 1, 1] + H) + hm[:3, 3], bh.ER, hm[:3, :3] @ (nrm(bh.LOOK + A(-.12, -.04, .15)) * [s, 1, 1]), e)
    return M
def ground(mat):
    n = 900; u = np.linspace(-1, 1, n); u = np.sign(u) * np.abs(u) ** 2.2 * 260; x, z = np.meshgrid(u, u, indexing='ij'); p = np.stack([x.ravel(), 0 * x.ravel(), z.ravel()], 1); fa = np.exp(-(np.hypot(p[:, 0], p[:, 2]) / 60) ** 2); p[:, 1] = ((noise(p, .12, 4) - .5) * .5 + (noise(p + 9, 1.1, 4) - .5) * .10) * fa - .03; i, j = np.meshgrid(np.arange(n - 1), np.arange(n - 1), indexing='ij'); q = (i * n + j).ravel(); return mesh('sand', p, np.stack([q, q + 1, q + n + 1, q + n], 1), mat)
def sand():
    k = mats.NT('sand'); P = k.pos(); a, b, c = k.noise(.18, 5, .6, P), k.noise(2.2, 6, .65, P), k.noise(55, 4, .7, P); wet = k.step(.50, .60, a); col = k.mix(k.step(.3, .7, b), (.105, .082, .060), (.055, .042, .032)); col = k.mix(k.math('MULTIPLY', wet, .6), col, (.022, .018, .015)); h = k.math('ADD', b, k.math('MULTIPLY', c, .12)); return k.bsdf(Base_Color=col, Roughness=k.math('SUBTRACT', .85, k.math('MULTIPLY', wet, .62)), Normal=k.bump(h, .09, .7))
def sea():
    k = mats.NT('sea'); P = k.pos(); g = k.math('ADD', k.noise(.05, 6, .6, P, .6), k.math('MULTIPLY', k.noise(.6, 5, .62, P, .5), .16)); foam = k.math('MULTIPLY', k.step(.63, .70, k.noise(.09, 9, .72, P, 1.)), .7); return k.bsdf(Base_Color=k.mix(foam, (.010, .024, .030), (.45, .47, .48)), Roughness=k.math('ADD', .12, k.math('MULTIPLY', foam, .5)), Normal=k.bump(g, 3.2, .8), IOR=1.33)
def sky(elev=11., rot=50., strength=.095, haze=3.):
    w = bpy.context.scene.world; n, l = w.node_tree.nodes, w.node_tree.links; n.clear(); t = n.new('ShaderNodeTexSky'); 
    t.sky_type = 'MULTIPLE_SCATTERING' if 'MULTIPLE_SCATTERING' in t.bl_rna.properties['sky_type'].enum_items else 'NISHITA'; t.sun_disc = False; t.sun_elevation = math.radians(elev); t.sun_rotation = math.radians(rot); t.altitude = 10
    for q in ('aerosol_density', 'dust_density'):
        if hasattr(t, q): setattr(t, q, haze)
    g = n.new('ShaderNodeTexCoord'); sx, cx, hi = n.new('ShaderNodeSeparateXYZ'), n.new('ShaderNodeCombineXYZ'), n.new('ShaderNodeMath'); hi.operation = 'MAXIMUM'; hi.inputs[1].default_value = .012; l.new(g.outputs['Generated'], sx.inputs[0]); l.new(sx.outputs[0], cx.inputs[0]); l.new(sx.outputs[1], cx.inputs[1]); l.new(sx.outputs[2], hi.inputs[0]); l.new(hi.outputs[0], cx.inputs[2]); l.new(cx.outputs[0], t.inputs[0]); c = n.new('ShaderNodeTexNoise'); m = n.new('ShaderNodeMapping'); m.inputs['Scale'].default_value = (1.4, 1.4, 5.); l.new(g.outputs['Generated'], m.inputs[0]); l.new(m.outputs[0], c.inputs['Vector']); c.inputs['Scale'].default_value = 2.1; c.inputs['Detail'].default_value = 9; c.inputs['Roughness'].default_value = .58; c.inputs['Distortion'].default_value = .4
    r = n.new('ShaderNodeMapRange'); r.interpolation_type = 'SMOOTHSTEP'; l.new(c.outputs[0], r.inputs['Value']); r.inputs['From Min'].default_value = .38; r.inputs['From Max'].default_value = .68; mx = n.new('ShaderNodeMix'); mx.data_type = 'RGBA'; l.new(r.outputs[0], mx.inputs[0]); l.new(t.outputs[0], mx.inputs[6]); gr = n.new('ShaderNodeMix'); gr.data_type = 'RGBA'; gr.blend_type = 'MIX'; gr.inputs[0].default_value = .62; l.new(t.outputs[0], gr.inputs[6]); gr.inputs[7].default_value = (1.7, 1.75, 1.85, 1); l.new(gr.outputs[2], mx.inputs[7]); b = n.new('ShaderNodeBackground'); b.inputs[1].default_value = strength; l.new(mx.outputs[2], b.inputs[0]); o = n.new('ShaderNodeOutputWorld'); l.new(b.outputs[0], o.inputs[0])
SUN = A(5, 2.7, 1.9)
CAMS = dict(full=((9, 1.5, 24), (1.0, 6.0, 0), 34.5, None), hero=((6.4, 7.2, 13.6), (1.2, 7.3, 3.6), 39, None), face=((5.2, .4, 5.4), (.05, .15, .7), 60, 8.), eye=((3.1, 1.15, 2.9), (.62, .60, 1.25), 95, 11.), mouth=((3.0, -.5, 5.4), (.1, -.3, 1.8), 62, 8.), stump=((-4.9, 1.5, 5.2), (-.25, .25, .5), 56, 8.), foot=((5.6, 1.5, 3.2), (1.7, 1.2, -1.3), 42, 8.),
    fly=((15, 43.0, 25), (1.5, 46.6, 0), 28, None), flyunder=((13, 33, 17), (3.5, 47, -1), 26, None), flyside=((30, 47, 12), (0, 46.6, -1.5), 36, None), shoulder=((7.5, 9.6, 8.5), (1.3, 6.8, 1.2), 48, 8.))
if __name__ == '__main__':
    ar = [a for a in sys.argv[1:] if not a.startswith('--')]; h, b = (dict(np.load(a)) for a in ar[:2]); out = ar[2]; jobs = [j.split(':') for j in ar[3].split(',')]; sc = float(ar[4]) if len(ar) > 4 else .5; sp = int(ar[5]) if len(ar) > 5 else 10; files = []
    for ps in dict.fromkeys(p for p, _ in jobs):
        reset(sp); sky(9. if ps == 'threat' else 13.); M = dragon(h, b, POSES[ps], clay() if '--clay' in sys.argv else None); sun(SUN, 4.6, (1, .76, .52), .012); light((-16, 14 + POSES[ps]['move'][1], -16), (0, 6 + POSES[ps]['move'][1], 0), 14, 5000, (.62, .76, 1.))
        y = -.12 if ps == 'threat' else 0
        if ps == 'threat': ground(sand())
        mesh('sea', np.array([(-4e4, y, -4e4), (-4e4, y, 4e4), (4e4, y, 4e4), (4e4, y, -4e4)], float), np.array([[0, 1, 2, 3]]), sea())
        for _, n in [j for j in jobs if j[0] == ps]:
            p, a, l, fs = CAMS[n]; p, a = A(*p), A(*a)
            if n in ('face', 'eye', 'mouth', 'stump'): T = M[rig.IX['head']]; p, a = (T[:3, :3] @ (q + bb.H0) + T[:3, 3] for q in (p, a))
            cam(p, a, l, fs); fn = f'{out}/s_{ps}_{n}.jpg'; shoot(fn, int(1600 * sc), int(1000 * sc)); files.append(fn)
    if len(files) > 1: sheet(files, f'{out}/s.jpg')
