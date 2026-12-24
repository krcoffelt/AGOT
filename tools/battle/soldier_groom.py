"""Weight individual locks, with the cap and roots held against the skin.

The 24 joints after the expression palette are populated by StrandGroom.h.
A ring shares weights around its circumference so that the strand keeps
its volume even when the tip and the collar move in opposite directions.
"""
import numpy as np


def ease(x):
    t = np.clip(x, 0., 1.)
    return t*t*(3.-2.*t)


def skin(panel, bones, weights):
    # The vertex shader discards weights <= .004 other than slot zero.
    # Avoid tiny influences that would then pull a lock towards the feet.
    w = np.column_stack(weights)
    w[w <= .0041] = 0.
    w /= w.sum(axis=1, keepdims=True)
    panel[:,8:12] = bones
    panel[:,12:16] = np.repeat(w, len(panel)//len(w), axis=0)


def bind(locks, whiskers, idx):
    # locks[0] is the fitted scalp. Leave it rigid under the helmet.
    for panel in locks[1:]:
        path = panel[:,:3].reshape(8,-1,3).mean(1)
        x, _, z = path[4]
        # Six sectors, right temple to left temple around the back.
        angle = np.arctan2(x, z+.012) % (2*np.pi)
        sector = int(np.clip(np.floor((angle-1.04)*6/(2*np.pi-2.08)), 0, 5))
        j = 40+2*sector
        y = path[:,1]
        free = ease((1.681-y)/.052)
        tip = ease((1.620-y)/.063)
        # Short locks have a smaller free length below the brim.
        free *= np.clip((1.665-y[-1])/.106, .24, 1.)
        skin(panel, [4,j,j+1,0], [1-free, free*(1-tip), free*tip, np.zeros(8)])

    t = np.linspace(0,1,6)
    for i,panel in enumerate(whiskers):
        path = panel[:,:3].reshape(6,-1,3).mean(1)
        x,y,z = path[0]
        if i % (len(whiskers)//2) < 19:
            # Moustache: follow upper lip, not the opening jaw.
            free = ease((t-.10)/.84)
            skin(panel,[20,62+int(x>0),0,0],[1-free,free,0*t,0*t])
            continue
        # Five groups wrap the jawline. Blend the anchored points by the
        # same jaw falloff as the skin, including the fixed sideburns.
        jaw = ease((1.618-y)/.022)*ease((z+.025)/.059)
        sector = int(np.clip(np.floor((np.arctan2(x,z*.66)+1.46)*5/2.92),0,4))
        j = 52+2*sector
        free = ease((t-.07)/.55)*np.clip((y-path[-1,1])/.055,.25,1.)
        tip = ease((t-.45)/.48)
        skin(panel,[4,19,j,j+1],[(1-free)*(1-jaw), (1-free)*jaw, free*(1-tip), free*tip])
