import sys,traceback,time; sys.path.insert(0,'/home/user/AGOT/tools/battlefield'); sys.dont_write_bytecode=True
import multiprocessing as mp, importlib
M=importlib.import_module(sys.argv[1])
def f(n):
    t=time.time()
    try: M.MAKE[n]().save('/home/user/work/p',n)
    except Exception: print('FAIL',n,traceback.format_exc()[-420:],flush=True)
    if time.time()-t>20: print(n,int(time.time()-t),'s',flush=True)
with mp.Pool(4) as p: p.map(f,sys.argv[2:] or list(M.MAKE),chunksize=1)
