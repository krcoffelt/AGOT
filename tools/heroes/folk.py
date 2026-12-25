"""The ordinary people of both armies: twenty-four different faces for one body.

  python folk.py OUT name,name [level] [hair]      photograph them
All heads share one mesh layout, so one set of game triangles, one UV layout and one skeleton serve every face.
"""
import functools
from hair import *
from heads import VIEWS

HAIR_COLOR = dict(black=[(.7, .97, .1), (.3, .85, .2)], dark=[(.6, .88, .3), (.4, .74, .4)], brown=[(.5, .70, .45), (.35, .56, .5), (.15, .84, .3)], light=[(.5, .42, .42), (.35, .30, .4), (.15, .60, .5)], fair=[(.55, .20, .28), (.30, .12, .25), (.15, .34, .4)],
                  red=[(.6, .42, 1.), (.4, .55, .95)], grey=[(.38, (.26, .245, .225)), (.36, (.085, .076, .066)), (.26, (.020, .016, .013))], white=[(.42, (.46, .43, .38)), (.38, (.22, .20, .17)), (.20, (.06, .05, .04))])
SCALP = dict(black=(.03, .024, .02), dark=(.06, .04, .028), brown=(.12, .075, .045), light=(.22, .15, .09), fair=(.36, .27, .17), red=(.24, .10, .045), grey=(.20, .185, .17), white=(.38, .36, .33))

# bone structure, in broad strokes; several are mixed for one person
BONES = dict(
    square={'head/head-square': .55, 'chin/chin-width-incr': .55, 'chin/chin-bones-incr': .5}, round={'head/head-round': .7, 'cheek/cheek-volume-incr': .45, 'head/head-fat-incr': .35}, long={'head/head-rectangular': .6, 'head/head-scale-vert-incr': .30, 'chin/chin-height-incr': .4},
    narrow={'head/head-invertedtriangular': .5, 'head/head-scale-horiz-decr': .35, 'chin/chin-width-decr': .5}, gaunt={'cheek/cheek-inner-decr': .9, 'cheek/cheek-volume-decr': .6, 'cheek/cheek-bones-incr': .8, 'head/head-fat-decr': .6, 'eyes/eye-bag-incr': .4}, wedge={'head/head-diamond': .6, 'cheek/cheek-bones-incr': .7}, pear={'head/head-triangular': .5, 'neck/neck-double-incr': .5, 'cheek/cheek-volume-incr': .3}, oval={'head/head-oval': .6},
    hawk={'nose/nose-hump-incr': 1., 'nose/nose-scale-vert-incr': .4, 'nose/nose-scale-depth-incr': .4, 'nose/nose-point-down': .45}, broad={'nose/nose-width2-incr': .8, 'nose/nose-width3-incr': .6, 'nose/nose-volume-incr': .5, 'nose/nose-point-width-incr': .5}, snub={'nose/nose-point-up': .55, 'nose/nose-scale-vert-decr': .4, 'nose/nose-curve-concave': .5}, broken={'nose/nose-trans-in': .22, 'nose/nose-hump-incr': .6, 'nose/nose-width1-incr': .8, 'nose/nose-compression-compress': .3}, fine={'nose/nose-width2-decr': .5, 'nose/nose-width3-decr': .45, 'nose/nose-greek-incr': .4}, big={'nose/nose-scale-depth-incr': .8, 'nose/nose-scale-vert-incr': .5, 'nose/nose-volume-incr': .7},
    heavybrow={'eyebrows/eyebrows-trans-forward': .8, 'eyebrows/eyebrows-trans-down': .5}, deepset={'eyes/eye-push1-in': .5, 'eyes/eye-push2-in': .4, 'eyebrows/eyebrows-trans-forward': .4}, wide={'eyes/eye-trans-out': .5, 'eyes/eye-scale-incr': .2}, close={'eyes/eye-trans-in': .5, 'eyes/eye-scale-decr': .2}, droop={'eyes/eye-corner2-down': .7, 'eyes/eye-eyefold-angle-down': .6}, hooded={'eyes/eye-eyefold-convex': .7, 'eyes/eye-height2-decr': .35},
    fulllip={'mouth/mouth-lowerlip-volume-incr': .5, 'mouth/mouth-upperlip-volume-incr': .4}, thinlip={'mouth/mouth-upperlip-height-decr': .6, 'mouth/mouth-lowerlip-height-decr': .4}, widemouth={'mouth/mouth-scale-horiz-incr': .6}, smallmouth={'mouth/mouth-scale-horiz-decr': .5}, sour={'mouth/mouth-angles-down': .7}, wry={'mouth/mouth-angles-up': .5, 'mouth/mouth-laugh-lines-in': .4},
    jut={'chin/chin-prominent-incr': .8, 'chin/chin-prognathism-incr': .4}, weak={'chin/chin-prominent-decr': .7, 'chin/chin-height-decr': .3}, cleft={'chin/chin-cleft-incr': .9}, jug={'ears/ear-wing-incr': .9, 'ears/ear-scale-incr': .5}, bull={'neck/neck-scale-horiz-incr': .8, 'neck/neck-scale-depth-incr': .5}, highbrow={'forehead/forehead-scale-vert-incr': .6}, slope={'forehead/forehead-trans-backward': .6})

CUTS = dict(cheek=[(.037, 1.650), (.042, 1.630), (.050, 1.610), (.053, 1.598)], brow=[(-.030, 1.705), (-.034, 1.690), (-.036, 1.681)], eye=[(.024, 1.712), (.030, 1.692), (.034, 1.660), (.040, 1.640)], lip=[(-.008, 1.618), (-.011, 1.606), (-.013, 1.590)], nose=[(.012, 1.655), (.002, 1.648), (-.010, 1.644)], temple=[(-.060, 1.700), (-.055, 1.684), (-.048, 1.672)], jaw=[(-.052, 1.606), (-.040, 1.592), (-.026, 1.584)], long=[(-.022, 1.725), (-.034, 1.695), (-.045, 1.652), (-.052, 1.615)])

C, F, S, E = dict(caucasian=1), dict(caucasian=.7, african=.3), dict(caucasian=.75, asian=.25), dict(african=.8, caucasian=.2)
def P(age, muscle, weight, bones, hair, color, beard, iris, scars='', race=C, male=1, **k): return dict(age=age, muscle=muscle, weight=weight, bones=bones.split(), hair=hair, color=color, beard=beard, iris=iris, scars=scars.split(), race=race, male=male, **k)

FOLK = dict(
    aldric=P(.30, .70, .50, 'square heavybrow broken', 'short', 'brown', 'short', 'grey', 'cheek'),
    benfry=P(.02, .50, .35, 'oval snub weak wide', 'crop', 'fair', 'none', 'blue', freckles=.7),
    corm=P(.55, .85, .80, 'round broad bull', 'bald', 'red', 'full', 'green', 'brow'),
    dunstan=P(.80, .55, .30, 'long gaunt hawk droop', 'long', 'grey', 'full', 'pale', 'temple'),
    edric=P(.12, .65, .40, 'narrow fine highbrow', 'short', 'dark', 'stubble', 'hazel'),
    fenn=P(.40, .60, .25, 'gaunt wedge deepset thinlip', 'swept', 'black', 'goatee', 'dark', 'long', race=S),
    garth=P(.65, .75, .70, 'square big jug sour', 'crop', 'grey', 'moustache', 'blue', 'nose'),
    harl=P(.22, .80, .60, 'square jut cleft bull', 'swept', 'light', 'short', 'bluegreen'),
    ivo=P(.35, .55, .45, 'oval broad fulllip', 'crop', 'black', 'short', 'brown', 'lip', race=F),
    jory=P(.05, .45, .30, 'long jug close smallmouth', 'mop', 'red', 'none', 'green', freckles=1.),
    kell=P(.48, .70, .35, 'wedge hawk thinlip slope', 'long', 'dark', 'stubble', 'grey', 'eye'),
    lomas=P(.90, .45, .55, 'pear big hooded droop', 'bald', 'white', 'short', 'blue'),
    mott=P(.28, .60, .75, 'round snub wide widemouth', 'mop', 'brown', 'stubble', 'brown'),
    ned=P(.60, .80, .45, 'long heavybrow broken jut', 'swept', 'grey', 'full', 'hazel', 'cheek brow'),
    osric=P(.18, .70, .50, 'oval hawk cleft', 'long', 'fair', 'short', 'blue'),
    pask=P(.42, .50, .30, 'narrow close big weak', 'crop', 'light', 'moustache', 'hazel', 'jaw'),
    quint=P(.32, .75, .55, 'square broad fulllip deepset', 'shaved', 'black', 'short', 'dark', 'temple', race=E),
    rolf=P(.50, .90, .65, 'square jut heavybrow bull', 'swept', 'red', 'long', 'bluegreen', 'long'),
    symond=P(.70, .60, .40, 'gaunt highbrow fine sour', 'bald', 'grey', 'stubble', 'grey'),
    tam=P(.10, .60, .45, 'round fine wry', 'mop', 'dark', 'none', 'brown', 'brow', race=S),
    alys=P(.15, .60, .42, 'oval highbrow fine', 'tied', 'black', 'none', 'grey', male=0),
    bess=P(.40, .75, .60, 'square broken wide', 'tied', 'light', 'none', 'blue', 'cheek', male=0),
    joan=P(.55, .60, .35, 'gaunt hawk thinlip', 'tied', 'grey', 'none', 'hazel', 'lip', male=0),
    wren=P(.02, .50, .30, 'narrow snub fulllip', 'tied', 'red', 'none', 'green', male=0, freckles=1.))


def look(name):
    """The recipe and surface for one person; small features come from a generator seeded by the name."""
    p = FOLK[name]; i = list(FOLK).index(name); rng = np.random.default_rng(100 + i); old, tough = p['age'], .5 + .5 * p['age']; f = {}
    for b in p['bones']:
        for k, w in BONES[b].items(): f[k] = f.get(k, 0) + w
    pairs = (('nose/nose-point', ('-up', '-down')), ('nose/nose-flaring', ('-incr', '-decr')), ('eyes/eye-scale', ('-incr', '-decr')), ('eyes/eye-corner2', ('-up', '-down')), ('eyebrows/eyebrows-angle', ('-up', '-down')), ('mouth/mouth-trans', ('-up', '-down')), ('mouth/mouth-scale-horiz', ('-incr', '-decr')), ('ears/ear-scale', ('-incr', '-decr')), ('ears/ear-lobe', ('-incr', '-decr')), ('chin/chin-width', ('-incr', '-decr')), ('head/head-scale-depth', ('-incr', '-decr')), ('forehead/forehead-temple', ('-incr', '-decr')), ('cheek/cheek-trans', ('-up', '-down')))
    for k, s in pairs: w = rng.uniform(-.45, .45); q = k + s[w < 0]; f[q] = f.get(q, 0) + abs(w)
    if old > .5: f['head/head-age-incr'] = .5 * (old - .4); f['eyes/eye-bag-incr'] = f.get('eyes/eye-bag-incr', 0) + .5 * old
    g = 'male' if p['male'] else 'female'; main = max(p['race'], key=p['race'].get); a, b = ('young', 'middleage') if old < .45 else ('middleage', 'old'); t = old / .45 if old < .45 else (old - .45) / .55; tan = rng.uniform(.60, .74) if main != 'african' else rng.uniform(.95, 1.1); warm = rng.uniform(-.03, .03)
    return dict(recipe=dict(male=p['male'], old=old, muscle=p['muscle'], weight=p['weight'], race=p['race'], mood=dict(brow=rng.uniform(.1, .5), squint=rng.uniform(0, .3), press=rng.uniform(0, .25)), face=f),
                skin=f'{a}_{main}_{g}_bare', skin2=(f'{b}_{main}_{g}_bare', float(sat(t))), tone=(tan, tan * (.86 + warm), tan * (.76 + warm)) if main != 'african' else (tan, tan * .98, tan * .96), lines=max(0., 1.05 * old - .02), seed=int(i * 3 + 1), lopsided=rng.uniform(-1.5, 1.5), iris=p['iris'],
                flush=rng.uniform(.3, .8), veins=.7 * old, agespots=max(0, old - .4), freckles=p.get('freckles', 0), dirt=rng.uniform(.9, 1.9), scar_depth=1.5, lip=(.42, .19, .16) if main != 'african' else (.22, .095, .085), lip_amount=.45, rough_skin=.85 + .4 * tough, scar_tint=(.66, .43, .37) if main != 'african' else (.40, .25, .21), stubble=dict(stubble=.75, short=.35).get(p['beard'], .12) * p['male'] * (.4 if p['color'] in ('fair', 'white', 'red') else 1.), dark=.0 if main != 'african' else .6,
                hair_color=SCALP[p['color']], line=dict(up=(.014 * old + rng.uniform(-.004, .006)) * p['male'], peak=rng.uniform(0, .008)), brow=dict(thick=rng.uniform(.85, 1.5) * (1 if p['male'] else .7), density=rng.uniform(1., 1.7), length=1 + .4 * old, lift=rng.uniform(-.002, .001)), scars=[CUTS[c] for c in p['scars']])


@functools.lru_cache(1)
def cut():
    """Which quads of the base body make a head, decided once so that every face has the same mesh."""
    Q = pe.person(dict(male=1, old=.3, muscle=.6, weight=.5, race=dict(caucasian=1))); c = Q['p'][Q['fv'][pe.skin_faces()]].mean(1); return (c[:, 1] > 1.425) & (np.abs(c[:, 0]) < .125)


@functools.lru_cache(2)
def fit(level):
    """The approved soldier's head on the shared mesh. Helms, coifs and hoods are built round it."""
    return Face(H0.FACE, {}, level, 0, mask=cut())


def clamp(s, most=.004):
    """Keep skull, jaw corners and neck from growing through a helm or hood; the face itself stays free."""
    r = fit(s.level); d = s.v - r.v; out = (d * r.n).sum(1); free = sstep(.050, .068, s.v[:, 2]) * sstep(1.715, 1.690, s.v[:, 1]); lim = most * np.tanh(np.maximum(out, 0) / most); s.v = s.v - r.n * ((np.maximum(out, 0) - lim) * (1 - free))[:, None]; s.n = smooth_normals(s.v, s.f)


def cropped(s, mats, length, n, name='comb', forward=.5, stand=.5, clump=.4, thin=0., wob=.4):
    """Short hair standing off the scalp, lying the way it grows from the crown."""
    h = s.hairline(); dens = sstep(-.004, .012, h) ** 1.3 * (1 - thin * sstep(.02, .06, h)); p, nn, _ = scatter(s.v, s.f, dens, int(n * s.hair), s.rng); crown = A(.008, s.top, -.045); away = nrm(p - crown); d = nrm(nn * stand + away * .8 + A(0, 0, forward) * sstep(1.70, 1.76, p[:, 1])[:, None] + A(0, -.4, 0)); side = sstep(1.70, 1.60, p[:, 1])
    L = length * (1 - .55 * side) * s.rng.uniform(.6, 1.1, len(p)) * (.75 + .5 * noise(p + 3, 30, 2)); q = grow(p - nn * .0006, nn, d, L, 9, s.rng, grav=.5 * min(1, length / .03), wob=wob, clump=clump, clumpn=36)
    c = s.sc.C; r = q - c; R = np.linalg.norm(r, axis=2, keepdims=True); u = r / R; need = (s.sc.rad(u) + .0012)[..., None]; q = np.where((q[..., 1:2] > 1.60) & (R < need), c + u * need, q); q[:, 0] = p - nn * .0006; lay(name, q, mats, s.rng, (.00005, .00008), key=sat(.5 + noise(p + 5, 24, 2)))


def person(name, level=3, hair=1.):
    p = FOLK[name]; L = look(name); s = Face(L['recipe'], L, level, hair, seed=list(FOLK).index(name) + 4, mask=cut()); s.level = level; clamp(s); s.lines(L['lines'])
    for q in L['scars']: s.scar += stroke(s.v, s.n, q, .0008 * L['scar_depth'], .0015 * L['scar_depth'] ** .5, len(q) + int(q[0][0] * 1e4), .6)
    s.settle(); s.mesh(skin_material(L)); eyes(s, A(.25, 1.62, 3.)); m = s.mats = material_mix(name, HAIR_COLOR[p['color']]); dark = HAIR_COLOR['dark' if p['color'] in ('black', 'dark', 'brown') else p['color']]
    brows(s, material_mix('browh', dark)); lashes(s, hair_mat('lash', .85, .2), 120, .85); down(s, hair_mat('vellus', .12, .2), 9000); s.sc = Scalp(s); h, b = p['hair'], p['beard']
    if h == 'shaved': cropped(s, m, .0022, 30000, stand=1., clump=0)
    if h == 'crop': cropped(s, m, .011, 36000, stand=.8)
    if h == 'short': cropped(s, m, .030, 36000, stand=.55, clump=.55)
    if h == 'mop': cropped(s, m, .058, 40000, stand=.65, clump=.7, wob=.8)
    if h == 'bald': cropped(s, m, .016, 26000, thin=1.)
    if h in ('swept', 'long'): long_hair(s, s.sc, m, 30000, fall=.03 if h == 'swept' else .10)
    if h == 'tied': long_hair(s, s.sc, m, 32000, body=.006, fall=.02, part=2.2)
    if b == 'stubble': beard(s, m, .0035, 14000, 1.)
    if b == 'short': beard(s, m, .014, 26000, .6)
    if b == 'goatee': beard(s, m, .020, 9000, .6, chin=1); whiskers(s, m, .020)
    if b == 'moustache': beard(s, m, .003, 9000, 1.); whiskers(s, m, .034)
    if b == 'full': long_beard(s, m, 40000, .055, .022, .030)
    if b == 'long': long_beard(s, m, 48000, .13, .035, .050)
    return s


def beard(s, mats, length, n, stand, chin=0):
    """Stubble to a trimmed beard."""
    k = s.beard_mask() * (bell(s.v[:, 0], .024) if chin else 1) * (.35 + .65 * sstep(-.4, .3, noise(s.v + 6, 60, 2))); p, nn, _ = scatter(s.v, s.f, k, int(n * s.hair), s.rng); q = grow(p - nn * .0005, nn, nrm(nn * stand + A(0, -.8, .12)), length * s.rng.uniform(.5, 1.1, len(p)), 8, s.rng, grav=.6, wob=.45, clump=.45 * min(1, length / .01), clumpn=22); lay('beard', q, mats, s.rng, (.00005, .00008))


if __name__ == '__main__':
    out, who = sys.argv[1:3]; lv = int(sys.argv[3]) if len(sys.argv) > 3 else 2; hr = float(sys.argv[4]) if len(sys.argv) > 4 else .5; W, H = [int(x) for x in os.environ.get('RES', '360x440').split('x')]
    for w in FOLK if who == 'all' else who.split(','):
        reset(); person(w, lv, hr); world('park.exr', .55, 2.2); area((-1.0, -.7, 2.1), (0, 0, 1.64), .35, 17, (1, .95, .88)); area((.9, .7, 1.9), (0, 0, 1.64), .35, 10, (.85, .92, 1)); v = os.environ.get('VIEW', 'right'); camera(*VIEWS[v], fstop=None); shoot(f'{out}_{w}.jpg', W, H, int(os.environ.get('SPP', 12)))
