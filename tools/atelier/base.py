import sys,os; sys.path.insert(0,'/home/user/AGOT/tools/battlekit')
import bpy, numpy as np, math
from kit import *; import people as pe
def B(v): v=np.asarray(v,float); return np.stack([v[...,0],-v[...,2],v[...,1]],-1)
def G(v): v=np.asarray(v,float); return np.stack([v[...,0],v[...,2],-v[...,1]],-1)
