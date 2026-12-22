from scene import *
from cast import CAST
s=reset(); r=dict(CAST['oster']); P=pe.person(r); keep=pe.skin_faces(); fv=P['fv'][keep]; fuv=P['fuv'][keep]
sel=(P['p'][fv][:,:,1].mean(1)>1.36); v,f,uv,W=pe.subdivide(P['p'],fv[sel],fuv[sel],P['w'],2); print(len(v))
g=NT('g'); b=g.n('BsdfPrincipled',i={'Base Color':(.5,.5,.5),'Roughness':.5}); g.put(g.out.inputs[0],b)
im=bpy.data.images.load(os.environ['D']+'/textures/skin_middleage_caucasian_male_bare.jpg') if 0 else None
import glob
fn=glob.glob('/tmp/w/dl/ara3d-data/package/assets/textures/**/skin_middleage_caucasian_male_bare.jpg',recursive=True)[0]
k=NT('k'); tx=k.n('TexImage',image=bpy.data.images.load(fn)); b=k.n('BsdfPrincipled',i={'Base Color':tx,'Roughness':.45,'Subsurface Weight':1.,'Subsurface Radius':(1,.35,.2),'Subsurface Scale':.004}); k.put(k.out.inputs[0],b)
print('uv face', uv.reshape(-1,3,2)[(v[f][:,:,2].mean(1)>.09)&(v[f][:,:,1].mean(1)>1.6)].reshape(-1,2).min(0), uv.reshape(-1,3,2)[(v[f][:,:,2].mean(1)>.09)&(v[f][:,:,1].mean(1)>1.6)].reshape(-1,2).max(0))
a=mesh('a',B(v),f,uv,g.m); b=mesh('b',B(v),f,uv,k.m); a.location.x=-.13; b.location.x=.13
world('sunset.exr',.8,0); area((-1,-1.2,2.4),(0,0,1.65),.6,40,(1,.85,.7)); camera((0,-1.6,1.66),(0,0,1.64),70); shoot('/tmp/w/at/o/t1.jpg',1200,900,32)
