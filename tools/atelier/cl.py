from armor import *
import time
reset(); pose(); k=Kit(FACE_:=__import__('head').FACE); 
w=sys.argv[1]; t=time.time()
orig=k.drape
def d(name,P,*a,**q):
    r=orig(name,P,*a,**q); np.savez_compressed(f'/tmp/w/at/sim_{name}.npz',P=r); print('sim',name,time.time()-t,flush=True); raise SystemExit
k.drape=d; k.cuirass() if w=='cloak' else None; getattr(k,w)()
