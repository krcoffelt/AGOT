"""Run one cloth simulation and cache it: python sim.py who part"""
from hero import *
reset(); k = CAST[sys.argv[1]](); drape = k.drape
def once(name, P, *a, **q):
    t = time.time(); r = drape(name, P, *a, **q); f = f'/tmp/w/at/sim_{name}.npz'; np.savez_compressed(f, P=r); print('sim', name, round(time.time() - t, 1), flush=True); raise SystemExit
k.drape = once; getattr(k, sys.argv[2])()
