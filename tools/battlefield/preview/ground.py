import ctypes, numpy as np
L=ctypes.CDLL('/home/user/work/g.so'); fp=np.ctypeslib.ndpointer(np.float32)
L.grid.argtypes=[ctypes.c_float]*3+[ctypes.c_int]*2+[fp,fp,ctypes.c_int]; L.solids.argtypes=[fp]; L.layout.argtypes=[fp,ctypes.c_int]; L.pname.restype=ctypes.c_char_p
def grid(x0,z0,s,nx,nz,drawn=0):
    h=np.zeros((nz,nx),np.float32); m=np.zeros((nz,nx,6),np.float32); L.grid(x0,z0,s,nx,nz,h,m,drawn); return h,m
def solids():
    o=np.zeros(7*400,np.float32); n=L.solids(o); return o[:n*7].reshape(n,7)
def layout():
    o=np.zeros(10*900000,np.float32); n=L.layout(o,900000); return o[:n*10].reshape(n,10)
NAMES=[L.pname(k).decode() for k in range(L.kinds())]
