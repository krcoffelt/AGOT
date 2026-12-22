"""What makes each of the eight themselves above the neck. Shape recipes live in battlekit/cast.py; these add surface."""
from cast import CAST

def recipe(name, **over):
    r = dict(CAST[name]); f = dict(r.get('face', {})); f.update(over.pop('face', {})); r.update(over); r['face'] = f; return r

LOOK = dict(
    marr=dict(recipe=recipe('marr', old=.40, weight=.46, muscle=.72, girth=1.04, mood=dict(brow=.45, squint=.30, press=.22),
                            face={'head/head-square': .05, 'chin/chin-width-incr': .10, 'chin/chin-bones-incr': .15, 'chin/chin-prominent-incr': .25, 'head/head-age-incr': 0, 'mouth/mouth-lowerlip-volume-incr': .2, 'cheek/cheek-volume-decr': .12, 'cheek/cheek-inner-decr': .22, 'cheek/cheek-bones-incr': .75, 'head/head-fat-decr': .20, 'nose/nose-hump-incr': .75, 'nose/nose-width2-decr': .25, 'mouth/mouth-angles-down': .20, 'eyes/eye-bag-incr': .25, 'mouth/mouth-upperlip-height-decr': .15}),
              skin='middleage_caucasian_female_bare', skin2=('old_caucasian_female_bare', .22), tone=(.645, .565, .505), lines=.42, seed=3, lopsided=.8, iris='grey', flush=.62, veins=.35, agespots=.40, freckles=.25, dirt=1.1, lip=(.43, .20, .17), lip_amount=.42, scar_tint=(.62, .40, .34),
              hair_color=(.20, .185, .17), brow=dict(thick=.95, density=1.9, frown=.0015), scars=[[(-.047, 1.655), (-.040, 1.640), (-.031, 1.622), (-.027, 1.612)], [(.036, 1.702), (.040, 1.690), (.041, 1.681)]]),
)
