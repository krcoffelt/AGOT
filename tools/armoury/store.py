"""Which surface each part of each item wears, with a few variations so that no two look stamped from one mould."""
import os
import finish as f
import houses
import paint
OUT = os.environ.get('ARMOURY_OUT', '/tmp/armoury')
# each shield's own box and middle, and the house its versions show unless told otherwise
FACES = dict(warden_round=((.796, .796), 0., ('hightower', 'hightower_pale', 'grey', 'green_band')), warden_kite=((.61, 1.05), -.11, ('hightower', 'hightower_pale', 'green_band', 'white')), dustin_shield=((.81, .81), 0., ('dustin',)),
             levy_round=((.736, .736), 0., ('dustin', 'river_red', 'river_halves', 'river_black')), levy_board=((.516, .796), 0., ('river_red', 'river_band', 'river_black', 'dustin')))
CLOTHS = dict(warden_banner=((1.10, 2.10), ('hightower', 'aegon')), levy_banner=((1.75, 1.20), ('dustin', 'rhaenyra')))
LEVY = ('levy', 'dust', 'hugh')

def face(item, v, house=None):
    """a shield's painted face and its damage, drawn once and kept"""
    os.makedirs(OUT + '/paint', exist_ok=True); (w, h), mid, usual = FACES[item]; house = house or usual[v]; a, b = f'{OUT}/paint/{item}{v}_{house}.png', f'{OUT}/paint/{item}{v}_cuts.png'; seed = 100 * list(FACES).index(item) + v; levy = item[:4] in LEVY
    if not os.path.exists(a): paint.save(houses.painting(house, w, h, 1700, seed), a)
    if not os.path.exists(b): paint.save(paint.damage(w, h, 1600, seed, 34 if levy else 24, 4 if levy else 2), b)
    return a, b, w, h, mid
def flag(item, house):
    """a banner's painted cloth, the height of its sewn pieces, and where it is torn"""
    os.makedirs(OUT + '/paint', exist_ok=True); p = [f'{OUT}/paint/{item}_{house}_{k}.png' for k in ('face', 'sewn', 'torn')]; levy = item[:4] in LEVY; w, h = CLOTHS[item][0]; seed = 700 + list(houses.HOUSES).index(house)
    if not os.path.exists(p[2]): S = houses.Sheet(w, h, 1000, houses.BLACK); houses.HOUSES[house](S); paint.save(paint.hand_painted(S, seed, .0012, .05), p[0]); paint.save(paint.sewn(S, seed), p[1]); paint.save(paint.tatters(w, h, 900, seed + 40, .10 if levy else .035, not levy, levy), p[2])
    return *p, w, h
def surfaces(item, v, blank=False, house=None):
    """blank leaves the arms off shields"""
    levy = item[:4] in LEVY; made = {}
    make = dict(
        steel=lambda: f.steel('steel', rough=.25 + .03 * v, rust=.07 + .06 * v, grime=.22 + .08 * v, dents=.16), iron=lambda: f.steel('iron', (.30, .295, .285), .38, .55 if levy else .35, .5, 1.0, .5, .7), brass=lambda: f.steel('brass', (.42, .26, .10), .33, .06, 0., 1.2),
        forged=lambda: f.steel('forged', (.44, .435, .42), .30, .50 + .1 * v, .92, .8, .8, .55), boss_iron=lambda: f.steel('boss_iron', (.36, .355, .345), .31, .35, .35, .8, .7, .8), boss_black=lambda: f.steel('boss_black', (.30, .295, .285), .38, .75, .8, .9, 1., 1.),
        haft=lambda: f.wood('haft', *(((.070, .042, .024), (.215, .145, .088)) if levy else ((.080, .042, .021), (.245, .148, .080))), grey=.45 if levy else .2, dirt=.7 if levy else .45), grip_wood=lambda: f.wood('grip_wood', (.060, .032, .017), (.17, .10, .055), .15), wood_strip=lambda: f.wood('wood_strip', (.080, .048, .026), (.24, .16, .092), .5),
        leather=lambda: f.leather('leather', *(((.060, .032, .019), (.20, .125, .070)) if levy else ((.050, .026, .015), (.17, .10, .055)))), rag=lambda: f.cord('rag', (.33, .27, .19) if levy else (.25, .24, .22), 2400, .9), cord=lambda: f.cord('cord'), cord_flat=lambda: f.cord('cord_flat', (.26, .20, .125)), thread=lambda: f.cord('thread', (.50, .42, .29), 3000, .5),
        yew=lambda: f.wood('yew', (.115, .050, .020), (.38, .225, .11), 0., .03, .25), hill_ash=lambda: f.wood('hill_ash', (.055, .034, .020), (.20, .135, .080), .4, .04, .6), arrow_wood=lambda: f.wood('arrow_wood', (.13, .085, .048), (.36, .26, .165), .1, .03, .2), horn=lambda: f.horn('horn', *(((.024, .017, .012), (.27, .19, .11)) if levy else ((.045, .034, .024), (.44, .35, .235)))), string=lambda: f.cord('string', (.34, .29, .20), 3000), feather=lambda: f.feather('feather', (.13, .10, .078) if levy else (.50, .48, .44)),
        green_cord=lambda: f.cord('green_cord', (.052, .135, .070), 1200, .5), scarlet_cord=lambda: f.cord('scarlet_cord', (.34, .030, .022), 1200, .5), red_cord=lambda: f.cord('red_cord', (.17, .022, .018), 1200, .5), plume=lambda: f.feather('plume', (.020, .020, .026)),
        smoky=lambda: f.steel('smoky', (.155, .160, .172), .21, .02, 0., .16, dents=.10, ripple=.75), silvered=lambda: f.steel('silvered', (.60, .59, .56), .27, .0, 0., .6, dents=.2), copper=lambda: f.steel('copper', (.62, .28, .15), .30, .03, 0., .8), ash_dark=lambda: f.wood('ash_dark', (.034, .024, .017), (.125, .085, .055), .15, .05, .4, .4),
        grey_leather=lambda: f.leather('grey_leather', (.050, .050, .051), (.17, .165, .16)), blue_leather=lambda: f.leather('blue_leather', (.016, .022, .036), (.085, .105, .135)),
        canvas=lambda: f.cord('canvas', (.23, .165, .095), 1500, 1.), cloth=lambda: f.banner('cloth', *flag(item, house or CLOTHS[item][1][v]), dirty=.75 if levy else .5), cloth_plain=lambda: f.plain('cloth_plain', (.13, .13, .13), .9, .3, 200, .2),
        face=lambda: (lambda a, b, w, h, m: f.painted('face', None if blank else a, b, w, h, (.62, .50, .72, .56)[v] if levy else (.42, .30, .52, .38)[v], mud=.75 if levy else .55, mid_y=m))(*face(item, v, house)))
    return lambda name: made.setdefault(name, None) or made.__setitem__(name, make[name]()) or made[name]
