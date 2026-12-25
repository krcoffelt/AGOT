"""Faces of the eight playable characters: shaped skull, lived-in skin, eyes, and hair laid strand by strand.

Each person is a recipe from battlekit/cast.py plus a LOOK entry in looks.py. All measures are metres in game space
(x = their left, y = up, z = forward), and every head has its eyes at y 1.668, so features are placed from there.
"""
import os, sys, glob
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, HERE + '/../atelier', HERE + '/../battlekit']
from body import *
import head as H0
from head import attr, curves, eyeball, grow, hair_mat, scatter, stroke
from scipy.spatial import cKDTree

EYE = 1.668
bell = lambda x, s: np.exp(-(x / s) ** 2)


class Face:
    """Skin mesh with everything placed relative to this person's own eyes, nose and mouth."""

    def __init__(s, recipe, look, level=3, hair=1.0, collar=1.40, seed=4, mask=None):
        s.r, s.look, s.hair, s.rng = recipe, look, hair, np.random.default_rng(seed)
        s.P = P = pe.person(recipe); keep = pe.skin_faces(); fv, fuv = P['fv'][keep], P['fuv'][keep]; c = P['p'][fv].mean(1)
        sel = (c[:, 1] > collar) & (np.abs(c[:, 0]) < .17) if mask is None else mask
        s.v, s.f, s.uv, _ = pe.subdivide(P['p'], fv[sel], fuv[sel], P['w'], level); s.n = smooth_normals(s.v, s.f)
        J = lambda k: P['X']['head'](P['J'][k + '____head'][None])[0]
        s.mouth = (J('oris05')[1] + J('oris01')[1]) / 2; s.lipz = J('oris01')[2]; mid = s.v[(np.abs(s.v[:, 0]) < .004) & (s.v[:, 1] > s.mouth) & (s.v[:, 1] < EYE)]; s.nose = mid[mid[:, 2].argmax()]
        low = s.v[(np.abs(s.v[:, 0]) < .012) & (s.v[:, 2] > .055) & (s.v[:, 1] < s.mouth)]; s.chin = low[low[:, 2] > low[:, 2].max() - .022][:, 1].min(); s.top = s.v[:, 1].max(); s.eye = {}
        ev = pe.proxy(P, 'eyes_high-poly')[0]
        for k in (1, -1): q = ev[ev[:, 0] * k > 0]; c = (q.min(0) + q.max(0)) / 2; R = (np.ptp(q[:, 0])) / 2; c[2] = q[:, 2].max() - R - .0006; s.eye[k] = (c, R)
        s.crease = np.zeros(len(s.v)); s.scar = np.zeros(len(s.v))

    # ---- sculpting
    def press(s, pts, depth, width, both=True, ridge=.45, seed=0):
        for k in ((1, -1) if both else (1,)): s.crease += stroke(s.v, s.n, [(x * k, y) for x, y in pts], depth * (1 if k > 0 else .85), width, seed + k, ridge)

    def lines(s, amount):
        """The creases an outdoor life leaves; amount 0 (nineteen) to 1 (past fifty)."""
        a, e, m, J, rng = amount, EYE, s.mouth, s.press, s.rng
        J([(.017, e - .011), (.028, e - .018), (.040, e - .0165), (.047, e - .010)], .0003 + .0004 * a, .0013)           # under the eye
        J([(s.nose[0] + .0195, s.nose[1] - .002), (.027, mix(s.nose[1], m, .40)), (.033, mix(s.nose[1], m, .75)), (.035, m - .004)], .0003 + .0010 * a, .0023)      # nose to mouth
        J([(s.look.get('mouth_w', .025), m + .001), (.029, m - .004), (.030, m - .010)], .0004 + .0004 * a, .0014)
        J([(-.012, m - .0165), (0, m - .0185), (.012, m - .0165)], .0005, .0028, False)
        if a < .25: return
        for y0, y1, d in ((.004, .013, .8), (-.001, .001, .9), (-.006, -.014, .85)): J([(.0475, e + y0), (.057, e + mix(y0, y1, .6)), (.066, e + y1)], .0009 * a * d, .0011)      # crow's feet
        J([(.046, e - .012), (.054, e - .020), (.061, e - .027)], .0005 * a, .0011); J([(.019, e - .017), (.030, e - .025), (.043, e - .0235)], .0006 * a, .0015); J([(.0205, e - .012), (.030, e - .0142), (.040, e - .012)], .0004 * a, .0009)
        J([(.0065, e + .012), (.0055, e + .022), (.008, e + .034)], .0008 * a, .0015); J([(-.010, e + .004), (0, e + .002), (.010, e + .004)], .0006 * a, .0013, False)
        for q, (y, x0, x1, d) in enumerate(((.043, -.036, -.004, .6), (.046, .004, .040, .5), (.053, -.042, .030, .7), (.0605, -.020, .044, .5), (.066, -.034, .006, .4))):
            J([(x, e + y + .0022 * np.cos(x * 140 + q) + rng.normal(0, .0006)) for x in np.linspace(x0, x1, 6)], .0010 * d * a, .0012, False, seed=q * 5)
        J([(.040, e - .050), (.046, e - .066), (.047, e - .080)], .0006 * a, .0022); J([(.030, m - .013), (.031, m - .024), (.028, m - .034)], .0007 * a, .0022)                     # cheek, jowl
        for x in (.004, .009, .015, .020): J([(x, m + .0055), (x * 1.08, m + .0105), (x * 1.12, m + .0150)], .0003 * a, .0006)
        for y, w in ((1.522, .045), (1.503, .05)): J([(-w, y + .010), (-w * .5, y + .002), (0, y), (w * .5, y + .002), (w, y + .010)], .0005 * a, .0018, False)

    def settle(s):
        """Break the mirror symmetry of the base, then apply what was pressed."""
        v = s.v; fr = sstep(.02, .06, v[:, 2]); d = noise(v + 7 + s.look.get('seed', 0), 14, 2) * .0013 * fr + noise(v + 3, 60, 3) * .00035 * fr; f = s.look.get('lopsided', 0.); off = v[:, 0]
        s.v = v + s.n * (d + s.crease + s.scar)[:, None]; s.v[:, 1] += f * .0016 * np.sign(off) * sstep(.008, .035, np.abs(off)) * fr * bell(v[:, 1] - EYE - .02, .016); s.v[:, 1] += -f * .0013 * np.sign(off) * bell(np.abs(off) - .024, .010) * fr * bell(v[:, 1] - s.mouth, .008); s.n = smooth_normals(s.v, s.f)

    # ---- where things are, painted per vertex for the skin material
    def paint(s, o):
        X, Y, Z = s.v.T; ax = np.abs(X); m, e, L = s.mouth, EYE, s.look; fr = sstep(.02, .06, Z); nz = s.nose; g = bell
        s.lip = g(Y - m, .0085) * sstep(.031, .022, ax) * sstep(s.lipz - .022, s.lipz - .010, Z); s.socket = g(ax - .031, .021) * g(Y - e + .003, .017)
        cheek = g(ax - .046, .017) * g(Y - (nz[1] + .008), .019); tip = g(X, .014) * g(Y - nz[1], .013) * sstep(nz[2] - .035, nz[2] - .010, Z); ear = sstep(.062, .072, ax) * sstep(.01, -.02, Z - .02) * g(Y - 1.645, .032)
        red = np.clip(1.1 * tip + .8 * cheek + .3 * ear + .35 * g(X, .012) * g(Y - s.chin - .012, .012) + .3 * g(Y - 1.725, .02) * fr, 0, 1)
        jaw = sstep(m + .030, m - .010, Y - sstep(.045, .066, ax) * .055) * sstep(.0, .02, Z + .035)
        a = dict(red=red, lip=s.lip, shade=np.clip(.5 * s.socket + s.beard_mask() * L.get('stubble', 0), 0, 1), crease=np.clip(-(s.crease + s.scar) * 650, 0, .8), pore=np.clip(1.3 * g(ax - .025, .026) * g(Y - nz[1] - .005, .03) + g(X, .02) * g(Y - nz[1] - .005, .03) + .35 * g(Y - 1.72, .03), 0, 1) * fr,
                 dirt=np.clip(L.get('dirt', .5) * (.30 + .9 * sstep(1.56, 1.50, Y) + .7 * g(ax - .052, .020) * g(Y - nz[1] + .005, .030) + .6 * sstep(1.70, 1.74, Y)), 0, 1),
                 oil=np.clip(g(X, .012) * g(Y - nz[1] - .008, .032) + .3 * g(Y - 1.715, .022) * fr * g(X, .05) + .8 * g(ax - .044, .013) * g(Y - e + .022, .012) + .6 * s.lip, 0, 1),
                 jaw=jaw, brow_=sstep(1.688, 1.71, Y) * fr, scar=np.clip(np.abs(s.scar) * 1400, 0, 1), scalp=s.scalp_mask())
        for k, x in a.items(): attr(o, k, x)

    def beard_mask(s):
        X, Y, Z = s.v.T; ax = np.abs(X); m = s.mouth; jaw = sstep(m + .035, m - .005, Y - sstep(.045, .066, ax) * .055) * sstep(.0, .02, Z + .035)
        return np.clip(np.maximum(jaw * sstep(1.525, 1.55, Y), bell(X, .034) * sstep(m + .008, m + .012, Y) * sstep(m + .027, m + .019, Y) * sstep(.08, .09, Z)) * (1 - s.lip), 0, 1)

    def hairline(s):
        """Signed height above the hairline, in metres, positive in the hair."""
        X, Y, Z = s.v.T; ax = np.abs(X); L = s.look.get('line', {}); a = np.arctan2(ax, Z + .012)      # 0 front, pi back
        h = np.interp(a, [0, .35, .62, .84, 1.02, 1.22, 1.42, 1.62, 1.85, 2.2, 3.15], [1.736, 1.738, 1.735, 1.704, 1.674, 1.650, 1.628, 1.662, 1.630, 1.578, 1.556]); h = h + L.get('up', 0) * sstep(1.2, .5, a) + L.get('peak', 0) * -bell(X, .016)
        return Y - h + noise(s.v + 11, 90, 3) * .006 + noise(s.v + 2, 28, 2) * .005 - (np.abs(ax - .078) < .012) * (np.abs(Z + .002) < .022) * (Y < 1.680) * .05

    def scalp_mask(s): return sstep(-.002, .010, s.hairline())

    def mesh(s, mat):
        o = mesh('head', B(s.v), s.f, s.uv, mat); s.paint(o); return o


def skin_material(look):
    """Three zones of colour (sallow brow, flushed middle, cool jaw), blood, freckles, grime, pores and fine crossing lines."""
    k = NT('skin'); P = k.n('TexCoord').outputs['Object']; at = lambda n: k.attr(n).outputs['Fac']; mul = lambda f, c, t: k.mix(f, c, k.mix(1., c, t, 'MULTIPLY')); M = k.math
    tex = lambda n: k.n('TexImage', image=bpy.data.images.load(pe.DATA + f'textures/skin_{n}.jpg')); c = tex(look['skin'])
    if look.get('skin2'): c = k.mix(look['skin2'][1], c, tex(look['skin2'][0]))
    c = k.mix(1., c, look['tone'], 'MULTIPLY'); dk = look.get('dark', 0.); fl = lambda warm: tuple(1 - (1 - x) * (1 - .45 * dk) for x in warm)
    c = mul(M('MULTIPLY', k.step(.40, .70, k.noise(38, 5, .62, P)), .40), c, fl((1.05, .80, .74))); c = mul(M('MULTIPLY', k.step(.45, .75, k.noise(21, 4, .6, k.n('Mapping', i={'Vector': P, 'Location': (3, 1, 7)}))), .35), c, (.93, .95, .80))
    c = mul(M('MULTIPLY', at('brow_'), .55), c, fl((1.02, .93, .78))); c = mul(M('MULTIPLY', at('jaw'), .50), c, fl((.90, .93, .95))); c = mul(M('MULTIPLY', at('red'), look.get('flush', .5)), c, fl((1.10, .60, .53)))
    cap = k.n('TexNoise', i={'Vector': P, 'Scale': 420, 'Detail': 4, 'Distortion': 2.5}).outputs[0]; cap = k.step(.035, 0., M('ABSOLUTE', M('SUBTRACT', cap, .5))); c = k.mix(M('MULTIPLY', M('MULTIPLY', cap, at('red')), look.get('veins', .3)), c, (.38, .09, .07))
    def spots(scale, size, some, amount, tint, where=None):
        nonlocal c
        v = k.n('TexVoronoi', i={'Vector': P, 'Scale': scale}); f = M('MULTIPLY', M('MULTIPLY', k.step(size, size * .35, v.outputs['Distance']), k.step(some, some + .08, k.n('SeparateColor', v.outputs['Color']).outputs[0])), amount); c = mul(M('MULTIPLY', f, where) if where is not None else f, c, tint)
    spots(190, .30, .72, .30, (.62, .45, .36)); spots(62, .26, .80, look.get('agespots', 0.), (.60, .44, .34))
    if look.get('freckles'): fw = M('ADD', M('MULTIPLY', at('red'), .9), .25); spots(330, .42, .35, look['freckles'], (.66, .42, .28), fw); spots(210, .36, .45, look['freckles'], (.62, .38, .25), fw)
    c = mul(M('MULTIPLY', at('shade'), .62), c, fl((.52, .43, .44))); c = k.mix(M('MULTIPLY', at('lip'), look.get('lip_amount', .55)), c, look.get('lip', (.40, .165, .135))); c = k.mix(M('MULTIPLY', at('scar'), .5), c, look.get('scar_tint', (.58, .33, .27)))
    c = k.mix(M('MULTIPLY', at('scalp'), .72), c, tuple(x * .55 for x in look['hair_color']))
    grime = M('MULTIPLY', M('ADD', at('crease'), M('MULTIPLY', k.step(.48, .74, k.noise(26, 8, .68, P)), at('dirt'))), .60, clamp=True); c = k.mix(grime, c, (.070, .046, .032))
    por = k.step(0., .42, k.n('TexVoronoi', i={'Vector': P, 'Scale': 900}).outputs['Distance']); fine = k.step(0, .12, k.n('TexVoronoi', i={'Vector': P, 'Scale': 2300}, feature='DISTANCE_TO_EDGE').outputs['Distance']); lump = k.noise(620, 5, .6, P)
    h = M('ADD', M('MULTIPLY', por, M('ADD', M('MULTIPLY', at('pore'), .85), .25)), M('ADD', M('MULTIPLY', fine, .22), M('MULTIPLY', lump, .9))); rg = look.get('rough_skin', 1.); nb = k.bump(k.noise(230, 4, .6, P), .0022, .50 * rg); nb = k.bump(h, .0011, .95 * min(1, .55 + .45 * rg), nb)
    c = mul(M('MULTIPLY', M('SUBTRACT', 1., por), M('ADD', .12, M('MULTIPLY', at('pore'), .28))), c, (.45, .30, .24)); c = mul(M('MULTIPLY', k.step(.40, .66, lump), .20), c, (1.18, 1.08, 1.02))
    ro = M('ADD', M('ADD', .41, M('MULTIPLY', k.noise(300, 3, .5, P), .16)), M('MULTIPLY', grime, .25)); ro = M('SUBTRACT', ro, M('MULTIPLY', at('oil'), .14))
    b = k.n('BsdfPrincipled', i={'Base Color': c, 'Roughness': ro, 'Normal': nb, 'Subsurface Weight': 1., 'Subsurface Radius': (1., .36, .22), 'Subsurface Scale': .0021, 'IOR': 1.42, 'Coat Weight': M('MULTIPLY', at('oil'), .12), 'Coat Roughness': .22}); k.put(k.out.inputs[0], b); return k.m


def eye_materials(iris):
    """The soldier's eye with another iris: inner ring, body, outer body and dark rim colours."""
    a, g = H0.eye_mats()
    ramp = next(n for n in a.node_tree.nodes if n.type == 'VALTORGB' and len(n.color_ramp.elements) == 5)
    for e, c in zip(ramp.color_ramp.elements, iris + [(.02, .02, .022)]): e.color = (*c, 1)
    return a, g
IRIS = dict(pale=[(.17, .16, .13), (.26, .28, .28), (.22, .27, .30), (.05, .06, .07)], violet=[(.15, .10, .13), (.19, .13, .26), (.15, .09, .24), (.04, .02, .07)], grey=[(.13, .10, .06), (.17, .18, .17), (.15, .19, .21), (.035, .045, .055)], blue=[(.12, .10, .07), (.15, .20, .24), (.10, .20, .30), (.02, .04, .07)], bluegreen=[(.14, .10, .04), (.14, .19, .13), (.08, .18, .17), (.02, .045, .05)],
            green=[(.17, .09, .02), (.15, .16, .05), (.09, .15, .07), (.02, .04, .025)], hazel=[(.16, .07, .02), (.17, .10, .03), (.10, .10, .04), (.03, .03, .02)], brown=[(.09, .035, .012), (.10, .042, .015), (.065, .026, .010), (.018, .009, .005)], dark=[(.045, .018, .008), (.045, .019, .009), (.028, .012, .007), (.010, .006, .004)])


def eyes(s, gaze):
    mats = eye_materials(IRIS[s.look['iris']])
    for k, (c, R) in s.eye.items():
        eyeball(c + A(0, 0, .0002), R, nrm(gaze - c), mats)
        # the wet line where lid meets eye
        near = np.where((np.linalg.norm(s.v - c, axis=1) < R + .0016) & (s.v[:, 2] > c[2] + .002) & (s.v[:, 1] < c[1] - .002))[0]; row = []
        for x in np.linspace(c[0] - R * .74, c[0] + R * .74, 26):
            h = near[np.abs(s.v[near, 0] - x) < .0009]
            if len(h): row.append(s.v[h[np.argmax(s.v[h, 1])]])
        if len(row) > 8:
            row = np.array(row); row = np.stack([gaussian_filter1d(row[:, j], 2) for j in range(3)], 1); d = nrm(row - c); t = NT('tear'); t.put(t.out.inputs[0], t.n('BsdfPrincipled', i={'Base Color': (1, 1, 1), 'Roughness': .04, 'Transmission Weight': 1., 'IOR': 1.33})); w = np.sin(np.linspace(.12, np.pi - .12, len(row))) ** .5
            sweep('tear', c + d * (R + .00025), d, np.array([circ(.00042 * q + .00005, 8) for q in w]), t.m)
