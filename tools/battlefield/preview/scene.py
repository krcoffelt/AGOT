GM=bpy.data.materials.new('G'); GM.use_nodes=True; nt=GM.node_tree; Nn=nt.nodes; Lk=nt.links; b=[x for x in Nn if x.type=='BSDF_PRINCIPLED'][0]
at=Nn.new('ShaderNodeVertexColor'); at.layer_name='Col'; ss=Nn.new('ShaderNodeSeparateColor'); Lk.new(at.outputs[0],ss.inputs[0]); ex=Nn.new('ShaderNodeAttribute'); ex.attribute_name='Ex'; se=Nn.new('ShaderNodeSeparateXYZ'); Lk.new(ex.outputs['Vector'],se.inputs[0])
def tx(n,k,cs): t=Nn.new('ShaderNodeTexImage'); t.image=img(f'T_Ground_{n}_{k}.jpg',cs); return t.outputs[0]
def mixc(a,bb,f): q=Nn.new('ShaderNodeMix'); q.data_type='RGBA'; Lk.new(f,q.inputs[0]); Lk.new(a,q.inputs[6]); Lk.new(bb,q.inputs[7]); return q.outputs[2]
def math(op,a,bb): q=Nn.new('ShaderNodeMath'); q.operation=op; q.use_clamp=True; [Lk.new(v,q.inputs[i]) if not isinstance(v,(int,float)) else setattr(q.inputs[i],'default_value',v) for i,v in enumerate((a,bb))]; return q.outputs[0]
C=tx('Soil','BaseColor','sRGB'); O=tx('Soil','ORH','Non-Color')
for n,f in (('Stubble',se.outputs[1]),('Meadow',ss.outputs[1]),('Mud',ss.outputs[0]),('Shingle',ss.outputs[2])): C=mixc(C,tx(n,'BaseColor','sRGB'),f); O=mixc(O,tx(n,'ORH','Non-Color'),f)
so=Nn.new('ShaderNodeSeparateColor'); Lk.new(O,so.inputs[0]); nz=Nn.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value=.35; gm=Nn.new('ShaderNodeNewGeometry'); Lk.new(gm.outputs[0],nz.inputs['Vector'])
nb=Nn.new('ShaderNodeTexNoise'); nb.inputs['Scale'].default_value=.02; Lk.new(gm.outputs[0],nb.inputs['Vector'])
wet=math('MAXIMUM',se.outputs[0],math('MULTIPLY',se.outputs[2],.62)); dry=math('SUBTRACT',1,ss.outputs[1]); wet=math('MULTIPLY',wet,dry)
pool=math('MULTIPLY',math('SUBTRACT',math('SUBTRACT',math('MULTIPLY',wet,.62),math('MULTIPLY',so.outputs[2],.75)),math('MULTIPLY',math('SUBTRACT',nz.outputs[0],.42),.7)),14.)
dk=Nn.new('ShaderNodeVectorMath'); dk.operation='SCALE'; Lk.new(C,dk.inputs[0]); q=Nn.new('ShaderNodeMath'); q.operation='MULTIPLY'; Lk.new(math('SUBTRACT',1,math('MULTIPLY',wet,.5)),q.inputs[0]); q2=Nn.new('ShaderNodeMapRange'); q2.inputs[1].default_value=.3; q2.inputs[2].default_value=.7; q2.inputs[3].default_value=.7; q2.inputs[4].default_value=1.25; Lk.new(nb.outputs[0],q2.inputs[0]); Lk.new(q2.outputs[0],q.inputs[1]); Lk.new(q.outputs[0],dk.inputs['Scale']); Lk.new(dk.outputs[0],b.inputs['Base Color'])
r=math('MULTIPLY',so.outputs[1],math('SUBTRACT',1,math('MULTIPLY',wet,.48))); Lk.new(math('MAXIMUM',math('MULTIPLY',r,math('SUBTRACT',1,pool)),.05),b.inputs['Roughness'])
bp=Nn.new('ShaderNodeBump'); bp.inputs['Distance'].default_value=.05; Lk.new(so.outputs[2],bp.inputs['Height']); Lk.new(math('SUBTRACT',1,pool),bp.inputs['Strength']); Lk.new(bp.outputs[0],b.inputs['Normal'])
def land(x0,x1,z0,z1,s,name,hole=None,drawn=1):
    nx,nz=int((x1-x0)/s)+1,int((z1-z0)/s)+1; h,m=grid(x0,z0,s,nx,nz,drawn); x=x0+np.arange(nx)*s; z=z0+np.arange(nz)*s; X,Z=np.meshgrid(x,z); P=np.stack([X,h,Z],-1).reshape(-1,3); gz,gx=np.gradient(h,s); N=np.stack([-gx,np.ones_like(h),-gz],-1); N/=np.linalg.norm(N,axis=-1,keepdims=True); i=(np.arange(nz-1)[:,None]*nx+np.arange(nx-1))
    if hole: cx,cz=X[:-1,:-1]+s/2,Z[:-1,:-1]+s/2; i=i[~((cx>hole[0])&(cx<hole[1])&(cz>hole[2])&(cz<hole[3]))]
    i=i.ravel(); F=np.r_[np.c_[i,i+nx,i+1],np.c_[i+1,i+nx,i+nx+1]]
    me=mesh(name,P,N.reshape(-1,3),P[:,[0,2]]/3,np.c_[m[...,0].ravel(),m[...,1].ravel(),m[...,2].ravel()],F,np.zeros(len(F)),[GM]); a=me.attributes.new('Ex','FLOAT_VECTOR','POINT'); wet=np.clip(1-(P[:,1]-np.maximum(0,m[...,5].ravel()))/1.5,0,1); a.data.foreach_set('vector',np.c_[wet,m[...,3].ravel(),m[...,4].ravel()].astype('f4').ravel()); put(me,0,0,0)
fw=np.array([l[0]-e[0],l[2]-e[2]],float); fw/=np.hypot(*fw); c=(e[0]+fw[0]*28,e[2]+fw[1]*28)
snap=lambda v:float(np.round(v/4)*4)
bx=(snap(c[0]-36),snap(c[0]+36),snap(c[1]-36),snap(c[1]+36)); land(*bx,.2,'near'); land(-1196,1196,-796,796,4,'far',(bx[0]+.1,bx[1]-.1,bx[2]+.1,bx[3]-.1),0)
s=2.; nx,nz_=1101,601; h,mm=grid(-1100,-600,s,nx,nz_); lvl=np.maximum(0,mm[...,5]); x=-1100+np.arange(nx)*s; z=-600+np.arange(nz_)*s; X,Z=np.meshgrid(x,z); P=np.stack([X,lvl,Z],-1).reshape(-1,3); i=(np.arange(nz_-1)[:,None]*nx+np.arange(nx-1)); d=lvl-h; k=(np.maximum.reduce([d[:-1,:-1],d[1:,:-1],d[:-1,1:],d[1:,1:]])>-.05); i=i[k]; F=np.r_[np.c_[i,i+nx,i+1],np.c_[i+1,i+nx,i+nx+1]]
WM=bpy.data.materials.new('Wt'); WM.use_nodes=True; b2=[q for q in WM.node_tree.nodes if q.type=='BSDF_PRINCIPLED'][0]; b2.inputs['Base Color'].default_value=(.032,.034,.02,1); b2.inputs['Roughness'].default_value=.06; b2.inputs['Specular IOR Level'].default_value=.6
t=WM.node_tree.nodes.new('ShaderNodeTexImage'); t.image=img('T_Field_Water_Normal.jpg','Non-Color'); nm=WM.node_tree.nodes.new('ShaderNodeNormalMap'); nm.inputs[0].default_value=.22; WM.node_tree.links.new(t.outputs[0],nm.inputs[1]); WM.node_tree.links.new(nm.outputs[0],b2.inputs['Normal'])
put(mesh('water',P,np.tile([0,1,0],(len(P),1)),P[:,[0,2]]/6,np.ones((len(P),3)),F,np.zeros(len(F)),[WM]),0,0,0)
# everything, as the game lays it out
A_=layout(); far={'meadow_a':90,'meadow_b':80,'meadow_c':120,'pasture':60,'flowers_a':90,'flowers_b':90,'stubble':70,'reeds':150,'docks':90,'clods_a':80,'clods_b':80}; dx,dz=A_[:,1]-e[0],A_[:,3]-e[2]; D=np.hypot(dx,dz); ang=dx*fw[0]+dz*fw[1]; vis=(ang>-14)&((np.abs(dx*fw[1]-dz*fw[0])<ang*1.05+30)); M={}; n_=0
for r_ in A_[vis|(D<16)]:
    nme=NAMES[int(r_[0])]; dd=np.hypot(r_[1]-e[0],r_[3]-e[2]); lim=far.get(nme,130 if nme[:5] in('cobbl','pebbl') else 1500)
    if dd>lim: continue
    if nme not in M: M[nme]=load(nme)
    _,x_,y_,z_,yaw,sz,tip,roll,gx,gz=map(float,r_); N=Vector((gx,-gz,1)).normalized(); Q=Vector((0,0,1)).rotation_difference(N) @ Matrix.Rotation(yaw,3,'Z').to_quaternion() @ Matrix.Rotation(tip,3,'X').to_quaternion() @ Matrix.Rotation(-roll,3,'Y').to_quaternion()
    o=bpy.data.objects.new(nme,M[nme]); o.location=(x_,-z_,y_); o.rotation_mode='QUATERNION'; o.rotation_quaternion=Q; o.scale=(sz,)*3; sc.collection.objects.link(o); n_+=1
print('placed',n_)
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; nt=w.node_tree; Nn=nt.nodes; Lk=nt.links; bg=[n for n in Nn if n.type=='BACKGROUND'][0]
def nd(t,**k): q=Nn.new(t); [setattr(q,a,v) for a,v in k.items()]; return q
def ma(op,*v): q=nd('ShaderNodeMath',operation=op); [Lk.new(x,q.inputs[i]) if not isinstance(x,(int,float)) else setattr(q.inputs[i],'default_value',x) for i,x in enumerate(v)]; return q.outputs[0]
co=nd('ShaderNodeTexCoord'); sp=nd('ShaderNodeSeparateXYZ'); Lk.new(co.outputs['Generated'],sp.inputs[0]); az=ma('FRACT',ma('ADD',ma('DIVIDE',ma('ARCTAN2',ma('MULTIPLY',sp.outputs[1],-1),sp.outputs[0]),6.2831853),1)); hi=ma('POWER',ma('MAXIMUM',ma('DIVIDE',ma('ARCSINE',sp.outputs[2]),1.5707963),.0006),.625)
cb=nd('ShaderNodeCombineXYZ'); Lk.new(az,cb.inputs[0]); Lk.new(hi,cb.inputs[1]); ti=nd('ShaderNodeTexImage'); ti.image=bpy.data.images.load('/home/user/work/s/T_Field_Sky2.jpg'); ti.image.colorspace_settings.name='Non-Color'; Lk.new(cb.outputs[0],ti.inputs[0]); sq=nd('ShaderNodeVectorMath',operation='MULTIPLY'); Lk.new(ti.outputs[0],sq.inputs[0]); Lk.new(ti.outputs[0],sq.inputs[1]); Lk.new(sq.outputs[0],bg.inputs[0]); bg.inputs[1].default_value=4*1.2
L_=bpy.data.lights.new('sun','SUN'); L_.energy=9/3.14159*1.; L_.color=(1,.73,.47); L_.angle=np.radians(1.2); o=bpy.data.objects.new('sun',L_); el,azr=np.radians(9.5),np.radians(285); d=Vector((np.cos(el)*np.cos(azr),-np.cos(el)*np.sin(azr),np.sin(el))); o.rotation_euler=d.to_track_quat('Z','Y').to_euler(); sc.collection.objects.link(o)
gy=float(grid(e[0],e[2],1,1,1)[0][0,0]); cam((e[0],gy+e[1],e[2]),l,fov); sc.view_settings.look='AgX - Medium High Contrast'
