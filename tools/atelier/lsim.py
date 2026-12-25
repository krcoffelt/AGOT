from levy import *
reset(); pose(); k=Levy(FARMER); o_=k.drape
def d(name,P,*a,**q): r=o_(name,P,*a,**q); np.savez_compressed(f'/tmp/w/at/sim_{name}.npz',P=r); print('sim ok',r.min((0,1)),r.max((0,1)),flush=True); os._exit(0)
k.drape=d; k.mantle()
