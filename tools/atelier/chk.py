from pv import *
for g,v,f,n,uv,W in load():
    if g in('mail',): 
        d=np.load(f'low/{g}.npz'); pt=d['names'][d['part']]
        for u in np.unique(pt): m=pt==u; print(u,m.sum(),v[m].min(0).round(2),v[m].max(0).round(2))
