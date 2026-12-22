"""Finished heads.  python heads.py OUT who view,view [level] [hair]"""
from hair import *
from looks import LOOK
import mats as M


def base(who, level=3, hair=1., gaze=A(.25, 1.62, 3.), collar=1.40):
    L = LOOK[who]; s = Face(L['recipe'], L, level, hair, collar); s.lines(L['lines'])
    for q in L.get('scars', []): s.scar += stroke(s.v, s.n, q, .0008 * L.get('scar_depth', 1.), .0015 * L.get('scar_depth', 1.) ** .5, len(q) + int(q[0][0] * 1e4), .6)
    s.settle(); s.mesh(skin_material(L)); eyes(s, gaze); return s


def marr(level=3, hair=1., collar=1.40, chest=None, **k):
    """Iron-grey hair combed hard back, one thick braid forward over the left shoulder."""
    s = base('marr', level, hair, collar=collar, **k); rng = s.rng; grey = material_mix('grey', [(.18, (.26, .245, .225)), (.36, (.060, .054, .048)), (.46, (.015, .012, .010))]); s.mats = grey
    brows(s, material_mix('browh', [(.75, (.035, .027, .021)), (.25, (.20, .18, .16))])); lashes(s, hair_mat('lash', .85, .2), 130, .85); down(s, hair_mat('vellus', .12, .2))
    sc = Scalp(s); s.sc = sc; h = s.hairline(); dens = sstep(-.007, .020, h) ** 1.6 * (.62 + .38 * sstep(-.3, .3, noise(s.v, 40, 2))); n = int(36000 * hair); p, nn, _ = scatter(s.v, s.f, dens, n, rng); gather = A(.020, 1.566, -.098)
    def over(d): m = nrm(d * A(1.05, .4, .0) + A(0, .10, -.72)); low = sstep(.25, -.15, d[:, 1])[:, None]; return m * (1 - low) + nrm(d * A(.8, .5, .2) + A(0, .05, -.8)) * low
    q = sc.comb(p, gather, body=.0155, via=over, seed=3, spread=.017); lay('comb', q, grey, rng, (.000052, .000078), key=sat(.5 + 1.1 * noise(p + 5, 24, 2)))
    # short new growth along the hairline, and a few long strands the wind has pulled out
    edge = bell(h - .001, .004) * (s.v[:, 2] > -.03); p, nn, _ = scatter(s.v, s.f, edge, int(1100 * hair), rng); lay('baby', grow(p, nn, nrm(nn * .25 + nrm(gather - p) * .7 + A(0, .3, 0)), rng.uniform(.006, .020, len(p)), 9, rng, grav=.1, wob=.5), grey, rng, (.00002, .00004))
    p, nn, _ = scatter(s.v, s.f, bell(h - .001, .004) * bell(s.v[:, 2] - .012, .014) * (s.v[:, 1] > 1.64), int(34 * hair) + 6, rng); strays(s, sc, p, rng.uniform(.03, .09, len(p)), np.c_[np.sign(p[:, 0]) * .30, -.75 + 0 * p[:, 0], .02 + 0 * p[:, 0]], grey, clump=.6)
    p, nn, _ = scatter(s.v, s.f, dens, int(260 * hair), rng); q = sc.comb(p, gather, body=.020, via=over, seed=8, tight=2.2); lay('fly', q, grey, rng, (.00003, .00005))
    C = catmull(np.array(chest if chest is not None else [gather, (.055, 1.535, -.088), (.088, 1.507, -.040), (.098, 1.480, .030), (.092, 1.430, .095), (.085, 1.360, .128), (.082, 1.280, .150)]), 26); out = nrm(C - A(0, 0, -.03) * 1 - np.c_[0 * C[:, 0], C[:, 1], 0 * C[:, 0]] * 1); out[:, 1] = .15 + .8 * sstep(1.44, 1.50, C[:, 1]) * sstep(-.09, -.02, C[:, 2]) * 1; out = nrm(out)
    L = np.linspace(0, 1, len(C)); core = NT('core'); core.put(core.out.inputs[0], core.n('BsdfPrincipled', i={'Base Color': (.10, .09, .08), 'Roughness': .7})); R = np.interp(L, [0, .08, .3, 1], [.0165, .0195, .0195, .0125]); c, T, N = braid(C, out, R, grey, core.m, rng, int(1700 * hair) + 100); tuft(c, T, N, .0095, .055, grey, rng, int(1500 * hair) + 100); tl, nl, _ = frame_along(C, out); lea = M.leather('cord', (.060, .030, .016), (.18, .10, .05), .6, .5); cord(C[7], tl[7], nl[7], .0185, lea, 6); cord(c - T * .004, T, N, .0118, lea, 5); return s



def dustin(level=3, hair=1., collar=1.40, **k):
    """Hoary and scarred: white hair to the shoulder, a beard down his chest, brows like thatch."""
    s = base('dustin', level, hair, collar=collar, **{q: v for q, v in k.items() if q == 'gaze'}); white = material_mix('white', [(.34, (.44, .41, .36)), (.38, (.20, .18, .15)), (.28, (.050, .042, .034))]); s.mats = white
    brows(s, material_mix('browh', [(.7, (.42, .40, .37)), (.3, (.10, .085, .07))])); lashes(s, hair_mat('lash', .6, .2), 100, .75); down(s, hair_mat('vellus', .10, .2)); s.sc = Scalp(s); long_hair(s, s.sc, white); long_beard(s, white);
    h = s.hairline(); p, nn, _ = scatter(s.v, s.f, bell(h - .004, .012) * (s.v[:, 1] > 1.63), int(420 * hair), s.rng); far = s.rng.uniform(-1, 1, (len(p), 3))
    strays(s, s.sc, p, s.rng.uniform(.05, .17, len(p)), np.c_[np.sign(p[:, 0]) * .55, -.35 + 0 * p[:, 0], .05 + 0 * p[:, 0]] + far * .35, white, clump=.55, wob=.9); return s


VIEWS = dict(front=((.02, -.95, 1.66), (0, 0, 1.635), 85), three=((.52, -.72, 1.68), (0, -.02, 1.635), 85), left=((.95, -.05, 1.67), (0, 0, 1.64), 85), back=((-.45, .85, 1.70), (0, 0, 1.63), 80), right=((-.52, -.72, 1.68), (0, -.02, 1.635), 85), macro=((.22, -.46, 1.67), (.012, -.09, 1.645), 90))
if __name__ == '__main__':
    out, who, views = sys.argv[1:4]; lv = int(sys.argv[4]) if len(sys.argv) > 4 else 2; hr = float(sys.argv[5]) if len(sys.argv) > 5 else .5
    reset(); globals()[who](lv, hr) if who in globals() else base(who, lv, hr); world('sunset.exr', .45, 2.2); area((-1.0, -.7, 2.1), (0, 0, 1.64), .25, 24, (1, .86, .70)); area((.9, .7, 1.9), (0, 0, 1.64), .35, 14, (.75, .86, 1)); area((.6, -1.3, 1.5), (0, 0, 1.62), .9, 5, (.8, .9, 1))
    W, H = [int(x) for x in os.environ.get('RES', '480x560').split('x')]
    for v in views.split(','): camera(*VIEWS[v], fstop=None); shoot(f'{out}_{v}.jpg', W, H, int(os.environ.get('SPP', 16)))
