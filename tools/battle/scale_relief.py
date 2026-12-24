"""Tileable height, occlusion and albedo detail for the saddle view.
Generates material data directly from an overlapping, jittered scale field.
"""
import numpy as np
from pathlib import Path
from PIL import Image
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

def field(n=1536):
    rng=np.random.default_rng(941)
    y,x=np.indices((n,n),dtype=np.float32)/n
    def noise(radius):
        t=gaussian_filter(rng.standard_normal((n,n),dtype=np.float32),radius,mode='wrap')
        return t/t.std()
    fine,grain,warp=noise(.75),noise(3.2),noise(15)
    k,l=22,18
    j,i=np.indices((l,k))
    seeds=np.stack([i+.5*(j%2),j],2).reshape(-1,2)+rng.uniform(-.205,.205,(k*l,2))
    tree=cKDTree(seeds%[k,l],boxsize=[k,l])
    u=x*k+.07*warp+.018*grain
    v=y*l+.12*np.sin(x*np.pi*2*k)+.05*noise(9)
    d,ids=tree.query(np.stack([u,v],2),k=2,workers=4)
    dx=(u-seeds[ids[:,:,0],0]+k/2)%k-k/2
    dy=(v-seeds[ids[:,:,0],1]+l/2)%l-l/2
    gap=d[:,:,1]-d[:,:,0]
    rim=np.exp(-((gap-.165)/.08)**2)
    ridge=np.exp(-(dx/.126)**2)*.13
    border=np.exp(-np.square(gap/.093))
    flake=rng.normal(0,.095,k*l)[ids[:,:,0]]
    h=.38*(1-d[:,:,0])+.29*dy+.076*rim-.39*border+ridge+flake+.014*fine+.019*grain
    h=gaussian_filter(h,.94,mode='wrap')
    albedo=.53+flake*.57+.035*fine+.024*grain-.28*border+.058*rim+.03*warp
    rough=.47+border*.38+flake-.064*rim+.023*fine
    return np.uint8(255*np.clip(np.stack([h*.67+.36,albedo,rough],2),0,1))

if __name__=='__main__':
    Image.fromarray(field()).save(Path('unreal/Strand/Art/Textures/T_Pale_Scutes_ORM.png'))

