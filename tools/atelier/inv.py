import numpy as np,glob,sys,re
for f in sorted(glob.glob('/tmp/w/at/low/*.npz')):
    d=dict(np.load(f)); v=d['v']; st=np.r_[0,np.cumsum(d['n'])]; nm=d['names'][d['part']]; T=np.concatenate([np.stack([np.stack([d['f'][st[:-1]],d['f'][np.minimum(st[:-1]+i,len(d['f'])-1)],d['f'][np.minimum(st[:-1]+i+1,len(d['f'])-1)]],1)[d['n']>i+1]]).reshape(-1,3) for i in range(1,int(d['n'].max())-1)]); pt=nm[T[:,0]]; bad={}
    for u in np.unique(pt):
        t=v[T[pt==u]]; t=t-t.reshape(-1,3).mean(0); vol=np.einsum('ij,ij->i',t[:,0],np.cross(t[:,1],t[:,2])).sum()/6
        k=re.sub(r'[-\d.LR]+$','',str(u)); b=bad.setdefault(k,[0,0]); b[int(vol<0)]+=1
    print(f.split('/')[-1],{k:tuple(x) for k,x in bad.items() if x[1]})
