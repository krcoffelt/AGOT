from armor2 import *; from head import FACE
reset(); pose(); b=Body(FACE); g=NT('g'); g.put(g.out.inputs[0],g.n('BsdfPrincipled',i={'Base Color':(.5,.4,.35),'Roughness':.5})); q=b.f[(b.p[:,0]<-.2)[b.f].all(1)&(b.p[:,1]<1.15)[b.f].all(1)]; o=mesh('h',B(b.p),q,None,g.m); m=o.modifiers.new('s','SUBSURF'); m.render_levels=1
sh,el,wr,ha=arm_frame('R'); print(wr,ha); world('sunset.exr',1,2); 
sweep("g",ha+nrm(np.cross(nrm(np.cross(A(0,0,1.),nrm(ha-wr))),nrm(ha-wr)))*-1*np.linspace(-.08,.08,5)[:,None],np.tile(A(1,0,0),(5,1)),circ(.014),g.m)
for i,d in enumerate([(-.5,0,.5),(.5,.1,.4),(0,-.6,.2),(0,.6,.1)]): camera(B(ha+A(*d)),B(ha),60); shoot(f'o/hd{i}.jpg',380,380,8)
