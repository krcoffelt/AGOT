"""What makes each of the eight themselves above the neck. Shape recipes live in battlekit/cast.py; these add surface."""
from cast import CAST

def recipe(name, **over):
    r = dict(CAST[name]); f = dict(r.get('face', {})); f.update(over.pop('face', {})); r.update(over); r['face'] = f; return r

LOOK = dict(
    marr=dict(recipe=recipe('marr', old=.40, weight=.46, muscle=.72, girth=1.04, mood=dict(brow=.45, squint=.30, press=.22),
                            face={'head/head-square': .05, 'chin/chin-width-incr': .10, 'chin/chin-bones-incr': .15, 'chin/chin-prominent-incr': .25, 'head/head-age-incr': 0, 'mouth/mouth-lowerlip-volume-incr': .2, 'cheek/cheek-volume-decr': .12, 'cheek/cheek-inner-decr': .22, 'cheek/cheek-bones-incr': .75, 'head/head-fat-decr': .20, 'nose/nose-hump-incr': .75, 'nose/nose-width2-decr': .25, 'mouth/mouth-angles-down': .20, 'eyes/eye-bag-incr': .25, 'mouth/mouth-upperlip-height-decr': .15}),
              skin='middleage_caucasian_female_bare', skin2=('old_caucasian_female_bare', .22), tone=(.645, .565, .505), lines=.42, seed=3, lopsided=.8, iris='grey', flush=.62, veins=.35, agespots=.40, freckles=.25, dirt=1.1, lip=(.43, .20, .17), lip_amount=.42, scar_tint=(.62, .40, .34),
              hair_color=(.20, .185, .17), brow=dict(thick=.95, density=1.9, frown=.0015), scars=[[(-.047, 1.655), (-.040, 1.640), (-.031, 1.622), (-.027, 1.612)], [(.036, 1.702), (.040, 1.690), (.041, 1.681)]]),
    # Lord Roderick Dustin, "Roddy the Ruin". From the book: old, hoary, scarred. The rest is ours.
    dustin=dict(recipe=dict(male=1, old=.88, muscle=.80, weight=.62, race=dict(caucasian=1), girth=1.10, broad=1.06, limb=1.14, mood=dict(brow=.55, squint=.12, press=.05),
                            face={'head/head-rectangular': .30, 'head/head-square': .25, 'head/head-age-incr': .35, 'forehead/forehead-temple-decr': .3, 'nose/nose-hump-incr': .35, 'nose/nose-width2-incr': .55, 'nose/nose-volume-incr': .45, 'nose/nose-scale-vert-incr': .25, 'nose/nose-point-width-incr': .4, 'cheek/cheek-bones-incr': .7, 'cheek/cheek-inner-decr': .5, 'eyes/eye-bag-incr': .6, 'eyebrows/eyebrows-trans-forward': .6, 'eyebrows/eyebrows-trans-down': .15, 'ears/ear-scale-incr': .4, 'chin/chin-width-incr': .4}),
                skin='old_caucasian_male_bare', skin2=('middleage_caucasian_male_bare', .35), tone=(.55, .48, .425), lines=1.0, seed=11, lopsided=1.3, iris='pale', flush=.6, veins=.8, agespots=.8, dirt=2.1, scar_depth=1.9, lip=(.36, .165, .14), lip_amount=.4, rough_skin=1.25, scar_tint=(.66, .43, .37),
                hair_color=(.40, .385, .36), line=dict(up=.012), brow=dict(thick=1.55, density=1.7, length=1.6, lift=-.002),
                scars=[[(.021, 1.722), (.029, 1.703), (.034, 1.688)], [(.037, 1.650), (.042, 1.630), (.050, 1.610), (.053, 1.598)], [(-.012, 1.733), (-.026, 1.727), (-.042, 1.715)], [(-.056, 1.645), (-.046, 1.634), (-.034, 1.630)], [(.012, 1.655), (.002, 1.648), (-.010, 1.644)]]),
)
