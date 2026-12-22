from ground import *; from PIL import Image; import time
t=time.time(); grid(0,0,1,1,1); print('height grid s',time.time()-t)
h,m=grid(-1200,-800,2.0,1200,800)
gy,gx=np.gradient(h,2.0); n=np.dstack([-gx*3.5,-gy*3.5,np.ones_like(h)]); n/=np.linalg.norm(n,axis=2,keepdims=True); l=np.clip(n@np.array([-.6,-.35,.72]),0,1)
c=np.array([.62,.52,.38])*np.ones(h.shape+(3,))
for i,k in enumerate([[.3,.24,.18],[.28,.38,.14],[.55,.54,.52],[.7,.6,.3]]): c=c*(1-m[...,i:i+1])+np.array(k)*m[...,i:i+1]
w=np.where(m[...,5]<.02,0,m[...,5])-h; c=np.where(w[...,None]>0,c*np.exp(-w[...,None]*np.array([1.6,1,.8]))*.6+np.array([.05,.1,.13]),c)
im=np.clip(c*(.25+.9*l[...,None]),0,1)**(1/1.6); im=(im*255).astype('u1')
for s in solids():
    x,z=int((s[1]+1200)/2),int((s[2]+800)/2); im[z-1:z+2,x-1:x+2]=[[230,60,40],[90,20,20],[60,20,60],[255,120,0],[255,200,0],[240,60,0],[240,90,30],[20,70,20],[250,220,90],[0,60,0],[120,120,120],[200,0,200],[120,70,20],[60,40,20],[240,240,240],[255,255,255]][int(s[0])]
Image.fromarray(im).save('map.png')
a=(slice(220,542),slice(436,765)); s=np.degrees(np.arctan(np.hypot(gx,gy)))[a]; print('slope',np.percentile(s,[50,95,99,100]).round(1),'wet',(w[a]>0).mean().round(3),'>0.9m',(w[a]>.9).mean().round(3),'>1.4',(w[a]>1.4).mean().round(4),len(solids()))
