"""Dress, pose and photograph a playable character.
python hero.py OUT who view,view [parts|all] [head] [ground] [rest]      env RES SPP LV HAIR LOOK F"""
from gear import *
import stand                                                                                # sets the shared rest pose: import before measuring anyone
import heads, time
from looks import LOOK

FUR = float(os.environ.get('HAIR', .5))


class Marr(Gear):
    """Ysolde Marr, Lampwright Captain: fluted harness over mail, a long teal coat, and her lamp at her hip."""
    who = 'marr'; pal = dict(pad=(.020, .066, .070)); parts = 'padded_sleeves,hauberk,mantle,skirt,breastplate,fauld,belt,gorget,pauldrons,vambraces,gloves,greaves,tall_boots,cloak,lamp,scabbard'; right, left = 'marr_sword', 'marr_shield'

    stance = dict(pel=(-.035, -.022, 0), hip=(11, 1, 4), sp=(-7, 1, -5), hr=(-.40, .84, .20), sd=(.16, -.60, .78), hl=(.42, .95, .12), sn=(.62, .06, .78), fl=(.16, 0, .13), fr=(-.12, 0, -.05), yl=(28, 0), yr=(-6, 0), look=(-1.1, 1.56, 3.), lw=(.85,))

    def __init__(s):
        super().__init__(LOOK['marr']['recipe']); s.plate = M.metal('plate', (.50, .50, .49), .24, .04, .55, .8, .40, hammer=.10); s.linen = M.cloth('linen', (.026, .085, .088), 1200, (1.5, 1.45, 1.35), dirty=.6); s.coat = M.cloth('coat', (.016, .058, .064), 760, (1.4, 1.35, 1.25), dirty=.55, twill=True, hem=.40, rough=.95, sheen=.35); s.fz = M.thread('fz', (.04, .10, .10)); s.bootl = M.leather('bootl', (.040, .022, .013), (.15, .085, .045), .85, .46); s.wool = M.cloth('wool', (.020, .066, .072), 620, (1.35, 1.3, 1.2), dirt=(.085, .062, .042), dirty=.45, twill=True, hem=.18, rough=.95, sheen=.35); s.sole = M.leather('sole', (.030, .018, .011), (.10, .06, .035), .9, .62)

    def tall_boots(s): super().tall_boots(top=.44, slim=.80, turn=False)      # close-fitting, so the shin plates sit over them
    def skirt(s): s.coat_skirt(s.coat)
    def cloak(s):
        P = s.draped_cloak(s.wool)
        E = [P[0, 0 if P[0, 0, 0] * S > 0 else -1] + A(-.010 * S, -.012, .018) for S in (1, -1)]; [s.brooch(e, A(.25 * S, .40, 1.), .025) for e, S in zip(E, (1, -1))]; s.chain(E[0] + A(-.022, -.004, .006), E[1] + A(.022, -.004, .006), .045, s.brass); s.chain(E[0] + A(-.020, -.012, .006), E[1] + A(.020, -.012, .006), .078, s.brass)


def wolf_mix(shades):
    """Guard hairs the way a wolf grows them: grey at the root, a pale band, a black tip."""
    from hair import material_mix; out = material_mix('wolf', shades, .38)
    for _, m in out:
        t = m.node_tree; b = next(n for n in t.nodes if n.type == 'BSDF_HAIR_PRINCIPLED'); c = b.inputs['Color'].default_value[:3]; i = t.nodes.new('ShaderNodeHairInfo'); g = t.nodes.new('ShaderNodeValToRGB'); e = g.color_ramp.elements; e.new(.45); e.new(.68)
        for q, (x, f) in zip(e, ((0., .45), (.45, .9), (.68, 1.5), (1., .22))): q.position = x; q.color = (*[min(.8, f * v) for v in c], 1)
        t.links.new(i.outputs['Intercept'], g.inputs[0]); t.links.new(g.outputs[0], b.inputs['Color'])
    return out


def old_rings():
    """Iron rings gone brown, brighter only where they rub."""
    k = NT('old_rings'); p = k.n('TexCoord').outputs['Object']; pos = k.n('NewGeometry').outputs['Position']; rust = k.math('MULTIPLY', k.noise(9, 5, .6, pos), k.noise(160, 3, .6, pos)); b = k.n('BsdfPrincipled', i={'Base Color': k.ramp(rust, [(.17, (.33, .32, .305)), (.27, (.20, .175, .15)), (.38, (.10, .050, .024))]), 'Metallic': k.ramp(rust, [(.20, (1., 1., 1.)), (.40, (.25, .25, .25))]), 'Roughness': k.ramp(rust, [(.16, (.36, .36, .36)), (.36, (.78, .78, .78))])}); k.put(k.out.inputs[0], b); return k.m


class Dustin(Gear):
    """Lord Roderick Dustin, "Roddy the Ruin": old mail under a wolfskin, a dented iron helm, his horn at his hip."""
    who = 'dustin'; pal = dict(pad=(.075, .058, .040)); parts = 'padded_sleeves,hauberk,mantle,skirt,belt,bracers,gloves,hose,tall_boots,pelt,helm,horn,scabbard'; right, left = 'warden_sword', None

    stance = dict(pel=(-.030, -.030, 0), hip=(8, 0, 3), sp=(-3, 1, -4), hr=(-.40, .86, .22), sd=(.10, -.55, .82), hl=(.42, .98, .16), sn=(.60, .06, .80), fl=(.17, 0, .15), fr=(-.15, 0, -.07), yl=(26, 0), yr=(-10, 0), look=(-1.0, 1.50, 3.), lw=(.85,))

    def __init__(s):
        super().__init__(LOOK['dustin']['recipe']); s.iron = M.metal('iron', (.20, .19, .18), .42, 1.15, 1.6, 1.3, 1.3, hammer=.5); s.linen = M.cloth('linen', (.085, .064, .042), 1100, (1.5, 1.45, 1.35), dirty=1.); s.coat = M.cloth('coat', (.040, .034, .029), 620, (1.4, 1.35, 1.25), dirty=.95, twill=True, hem=.55, rough=.95, sheen=.3); s.fz = M.thread('fz', (.09, .075, .055)); s.bootl = M.leather('bootl', (.034, .021, .013), (.16, .095, .05), 1.1, .5); s.sole = M.leather('sole', (.030, .018, .011), (.10, .06, .035), .9, .62); s.steel = s.iron; s.hideb = M.leather('hideb', (.10, .072, .048), (.22, .16, .11), .8, .7)
        s.wolf = wolf_mix([(.26, (.020, .016, .013)), (.34, (.085, .070, .055)), (.24, (.24, .205, .165)), (.12, (.50, .45, .38))]); s.brass = M.metal('brass_old', (.20, .125, .055), .46, .5, 1.2, 1.3, 1.6); s.rb.data.materials[0] = s.iron; s.mail = old_rings()

    def hauberk(s): super().hauberk(under_plate=False)
    def tall_boots(s): super().tall_boots(top=.45)
    def skirt(s): s.coat_skirt(s.coat, top=.85, bottom=.48, off=.012, folds=11)

    def helm(s):
        """The old riveted helm, all iron, without the finial."""
        brass, s.brass = s.brass, s.iron; super().helm(); s.brass = brass; bpy.data.objects.remove(bpy.data.objects['finial'])

    def pelt(s):
        """A grey wolf: dark along the spine, pale at the throat, forelegs crossed and tied on the chest."""
        side = lambda a: abs(np.sin(a)); back = lambda a: max(0., -np.cos(a)); P = s.hide(lambda a: .250 + .20 * side(a) ** 2 + .52 * back(a) ** .8 * (1 + .05 * np.sin(a * 9)) + .24 * bell(a - np.pi, .13) + .20 * (bell(a - np.pi - .62, .13) + bell(a - np.pi + .62, .13)) + .015 * np.sin(a * 23)); gridmesh('pelt', P, s.hideb, thick=.004, offset=0, even=False)
        spine = lambda p: sat(.62 - .55 * bell(p[:, 0], .055) * (p[:, 2] < 0) - .16 * sstep(1.40, 1.50, p[:, 1]) + .28 * sstep(1.30, .95, p[:, 1]) + .9 * (noise(p + 2, 13, 3) - .5)); long_ = lambda p: .062 + .022 * sstep(1.36, 1.46, p[:, 1]) + .016 * bell(p[:, 0], .06)
        s.fur(P, s.wolf, int(150000 * FUR), long_, nrm(P - P.mean((0, 1))), spine)
        knot = s.tor(np.array([0.]), np.array([1.262]), .062)[0]
        for S in (1, -1):
            e = P[-34, 6 if P[0, 0, 0] * S > 0 else -7]; c = resample([e + A(.004 * S, .01, -.022), mix(e, knot, .5) + A(.012 * S, -.004, .012), knot + A(0, .004 * S, .010 + .010 * (S > 0)), knot + A(-.030 * S, -.050, .010), knot + A(-.042 * S, -.115, .004), knot + A(-.046 * S, -.150, .006)], 60); c = gaussian_filter1d(c, 2, axis=0, mode='nearest'); w = np.interp(np.linspace(0, 1, 60), [0, .3, .52, .62, .85, .93, 1], [.026, .020, .013, .015, .012, .018, .008]); T = nrm(np.gradient(c, axis=0)); N = nrm(A(0, .1, 1.) - T * (T @ A(0, .1, 1.))[:, None]); X = np.cross(T, N); a = np.linspace(0, 2 * np.pi, 25); G_ = c[:, None] + (X[:, None] * np.cos(a)[None, :, None] + N[:, None] * (np.sin(a) * .55)[None, :, None]) * w[:, None, None]; gridmesh('paw', G_, s.hideb); s.fur(G_, s.wolf, int(26000 * FUR), lambda p: .020 + .022 * sstep(1.30, 1.40, p[:, 1]), G_ - c[:, None], lambda p: .45 + .8 * (noise(p + 7, 22, 2) - .5), name=f'furp{S}_', seed=8 + S)
        a = np.linspace(0, 2 * np.pi, 40, endpoint=False)
        for h in (-.006, .0, .006): sweep('paw_cord', knot + A(0, h, .016) + np.stack([.023 * np.sin(a), .006 * np.sin(a), .021 * np.cos(a)], -1), np.stack([np.sin(a), 0 * a, np.cos(a)], -1), rope(.0032, 40), s.lea2, closed=True)


def field():
    """The hazy sky of the soldier's pictures over open ground, without the ruined bridge."""
    strand(); [bpy.data.objects.remove(o) for o in list(bpy.data.objects) if o.name.startswith(('pier', 'arch', 'flat'))]


CAST = dict(marr=Marr, dustin=Dustin)
V = dict(hero=((-1.05, -2.30, 1.38), (.03, 0, 1.22), 62), front=((.30, -3.0, 1.40), (0, 0, 1.20), 62), bust=((-.28, -1.45, 1.60), (.01, 0, 1.50), 80), full=((-1.25, -4.4, 1.15), (0, 0, .91), 62), side=((2.4, -1.4, 1.5), (0, 0, 1.25), 70), back=((-.9, 3.2, 1.5), (0, 0, 1.10), 60), face=((.16, -.78, 1.655), (.004, -.03, 1.632), 90), three=((-.52, -.62, 1.66), (0, -.02, 1.625), 85), profile=((.80, -.16, 1.65), (0, 0, 1.620), 80), chest=((-.30, -.80, 1.36), (0, -.15, 1.28), 75), shoulder=((.85, -.80, 1.56), (.17, -.03, 1.43), 80), lamp=((-.62, -.95, .98), (-.13, -.18, .93), 80), hand=((-.9, -.95, 1.05), (-.42, -.18, 1.0), 75), feet=((.75, -1.5, .42), (0, -.03, .22), 62), foot=((.62, -.62, .30), (.12, -.05, .13), 70))

if __name__ == '__main__':
    a = sys.argv[1:]; reset(); k = CAST[a[1]](); parts = k.parts if len(a) < 4 or a[3] == 'all' else a[3]
    for p in parts.split(','):
        if p: t = time.time(); getattr(k, p)(); print(p, round(time.time() - t, 1), flush=True)
    k.flush()
    if 'head' in a: heads.__dict__[a[1]](int(os.environ.get('LV', 2)), float(os.environ.get('HAIR', .5)), collar=1.475, **(dict(chest=k.braid_path()) if a[1] == 'marr' else {}))
    turn = lambda p: np.array(p, float)
    if 'rest' not in a:
        R, P = stand.solve(**k.stance); stand.apply(R, P); j = stand.IX['head']; turn = lambda p: R[j] @ (np.array(p, float) - stand.POS[j]) + P[j]
        if 'bare' not in a: stand.hold(R, P, k.right, k.left)
    if 'ground' in a: k.ground()
    h, st, rt, L = LIGHT[os.environ.get('LOOK', 'day')]; world(h, st, rt); [area(*q) for q in L]; field() if 'ground' in a else 0; W, H = [int(x) for x in os.environ.get('RES', '480x600').split('x')]
    for v in a[2].split(','): c = V[v]; at = turn if v in ('face', 'three', 'profile') else (lambda p: p); camera(B(at(G(np.array(c[0], float)))), B(at(G(np.array(c[1], float)))), c[2], float(os.environ['F']) if 'F' in os.environ else None); shoot(f'{a[0]}_{v}.jpg', W, H, int(os.environ.get('SPP', 14)))
