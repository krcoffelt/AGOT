"""Which surface each part of each item wears, with a few variations so that no two look stamped from one mould."""
import os
import finish as f
import paint
OUT = os.environ.get('ARMOURY_OUT', '/tmp/armoury')
FACES = dict(warden_round=(paint.warden_round, 0.), warden_kite=(paint.warden_kite, -.11), levy_round=(paint.levy_round, 0.), levy_board=(paint.levy_board, 0.), marr_shield=(paint.marr_face, 0.), roe_shield=(paint.roe_face, 0.))
LEVY = ('levy', 'roe_', 'that', 'ames', 'oste')

def face(item, v):
    """the painted face and its damage, drawn once and kept"""
    os.makedirs(OUT + '/paint', exist_ok=True); fn, mid = FACES[item]; a, b = (f'{OUT}/paint/{item}{v}_{k}.png' for k in ('face', 'cuts')); S = fn(v); levy = item[:4] in LEVY
    if not os.path.exists(b): seed = 100 * list(FACES).index(item) + v; paint.save(paint.hand_painted(S, seed, .0030 if levy else .0013, .16 if levy else .09), a); paint.save(paint.damage(S.w, S.h, 1600, seed, 34 if levy else 24, 4 if levy else 2), b)
    return a, b, S.w, S.h, mid
def flag(item, v):
    os.makedirs(OUT + '/paint', exist_ok=True); p = [f'{OUT}/paint/{item}{v}_{k}.png' for k in ('face', 'sewn', 'torn')]; levy = item[:4] in LEVY; S = (paint.levy_cloth if levy else paint.warden_cloth)(v)
    if not os.path.exists(p[2]): paint.save(paint.hand_painted(S, 700 + v, .0012, .05), p[0]); paint.save(paint.sewn(S, v), p[1]); paint.save(paint.tatters(S.w, S.h, 900, 720 + v + 9 * levy, .10 if levy else .035, not levy, levy), p[2])
    return *p, S.w, S.h
def surfaces(item, v, blank=False):
    """blank leaves the arms off shields"""
    levy = item[:4] in LEVY; made = {}
    make = dict(
        steel=lambda: f.steel('steel', rough=.25 + .03 * v, rust=.07 + .06 * v, grime=.22 + .08 * v, dents=.16), iron=lambda: f.steel('iron', (.30, .295, .285), .38, .55 if levy else .35, .5, 1.0, .5, .7), brass=lambda: f.steel('brass', (.42, .26, .10), .33, .06, 0., 1.2),
        forged=lambda: f.steel('forged', (.44, .435, .42), .30, .50 + .1 * v, .92, .8, .8, .55), boss_iron=lambda: f.steel('boss_iron', (.36, .355, .345), .31, .35, .35, .8, .7, .8), boss_black=lambda: f.steel('boss_black', (.30, .295, .285), .38, .75, .8, .9, 1., 1.),
        haft=lambda: f.wood('haft', *(((.070, .042, .024), (.215, .145, .088)) if levy else ((.080, .042, .021), (.245, .148, .080))), grey=.45 if levy else .2, dirt=.7 if levy else .45), grip_wood=lambda: f.wood('grip_wood', (.060, .032, .017), (.17, .10, .055), .15), wood_strip=lambda: f.wood('wood_strip', (.080, .048, .026), (.24, .16, .092), .5),
        leather=lambda: f.leather('leather', *(((.060, .032, .019), (.20, .125, .070)) if levy else ((.050, .026, .015), (.17, .10, .055)))), rag=lambda: f.cord('rag', (.33, .27, .19) if levy else (.10, .20, .20), 2400, .9), cord=lambda: f.cord('cord'), cord_flat=lambda: f.cord('cord_flat', (.26, .20, .125)), thread=lambda: f.cord('thread', (.50, .42, .29), 3000, .5),
        yew=lambda: f.wood('yew', (.115, .050, .020), (.38, .225, .11), 0., .03, .25), hill_ash=lambda: f.wood('hill_ash', (.055, .034, .020), (.20, .135, .080), .4, .04, .6), arrow_wood=lambda: f.wood('arrow_wood', (.13, .085, .048), (.36, .26, .165), .1, .03, .2), horn=lambda: f.horn('horn', *(((.024, .017, .012), (.27, .19, .11)) if levy else ((.045, .034, .024), (.44, .35, .235)))), string=lambda: f.cord('string', (.34, .29, .20), 3000), feather=lambda: f.feather('feather', (.13, .10, .078) if levy else (.50, .48, .44)),
        teal_cord=lambda: f.cord('teal_cord', (.050, .155, .165), 1200, .5), rust_cord=lambda: f.cord('rust_cord', (.26, .060, .028), 1200, .5), blackthorn=lambda: f.wood('blackthorn', (.020, .012, .009), (.095, .052, .034), .15, .05, .4, .35), plume=lambda: f.feather('plume', (.030, .030, .036) if levy else (.40, .43, .45)),
        canvas=lambda: f.cord('canvas', (.23, .165, .095), 1500, 1.), straw=lambda: f.plain('straw', (.38, .265, .105)), glow=lambda: f.glow('glow'), cloth=lambda: f.banner('cloth', *flag(item, v), dirty=.75 if levy else .5), cloth_plain=lambda: f.plain('cloth_plain', (.018, .062, .068), .9, .3, 200, .2),
        face=lambda: (lambda a, b, w, h, m: f.painted('face', None if blank else a, b, w, h, (.62, .50, .72, .56)[v] if levy else (.42, .30, .52, .38)[v], mud=.75 if levy else .55, mid_y=m))(*face(item, v)))
    return lambda name: made.setdefault(name, None) or made.__setitem__(name, make[name]()) or made[name]
