import cProfile,pstats,signal,sys
sys.argv=['mesh_out.py','out','low']
from mesh_out import *
sc,ao=setup(); p=cProfile.Profile(); p.enable()
def stop(*a): p.disable(); pstats.Stats(p).sort_stats('cumtime').print_stats(14); sys.stdout.flush(); os._exit(0)
signal.signal(signal.SIGALRM,stop); signal.alarm(35)
objs(sc,ao,'low',60000); stop()
