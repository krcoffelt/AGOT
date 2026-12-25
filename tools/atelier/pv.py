"""contact sheet of a clip on the game model: pv.py out.jpg clip t0,t1,.. [cam angle deg]"""
from moves3 import *; SET=os.environ.get('SET','sword')
import glob
COL=dict(eyes=(.7,.7,.7,1),head=(.6,.36,.25,1),helm=(.45,.45,.45,1),coif=(.3,.3,.32,1),gamb=(.3,.25,.17,1),coat=(.24,.12,.06,1),arms=(.35,.2,.1,1),mail=(.34,.35,.37,1),legs=(.2,.13,.08,1),cloth=(.05,.28,.27,1),arm2=(.6,.55,.42,1))
def load():
    M=[]
    for f in sorted([x for x in glob.glob('/tmp/w/at/low/*.npz') if os.path.basename(x)[:-4] in COL]): g=os.path.basename(f)[:-4]; d=dict(np.load(f)); v=G(d['v']); M.append((g,v,d['f'],d['n'],d['uv'],weights(g,v,d['names'][d['part']])))
    return M
def skin(v,W,R,P): return np.einsum('ij,jkl,il->ik',W,R,v)+W@(P-np.einsum('ijk,ik->ij',R,POS)) if 0 else np.einsum('ik->ik',sum((W[:,j:j+1]*((v-POS[j])@R[j].T+P[j])) for j in range(len(B_)) if W[:,j].any()))
if __name__=='__main__':
    a=sys.argv[1:]; ang_=[float(x) for x in (a[2] if len(a)>2 else '35').split(',')]; nf=int(os.environ.get('NF',8)); reset(); world('sunset.exr',.6,2.2); area((-2.4,-2.2,3),(0,0,1),.5,260,(1,.9,.75)); sc=bpy.context.scene; sc.cycles.max_bounces=2; M=load(); obs=[]
    for g,v,f,n,uv,W in M:
        k=NT(g); fnm=f'/tmp/w/at/game/T_{g}_BC.png'; im=None; b=k.n('BsdfPrincipled',i={'Base Color':COL[g],'Roughness':.55}); k.put(k.out.inputs[0],b); st=np.r_[0,np.cumsum(n)]; obs.append(mesh(g,B(v),[f[st[i]:st[i+1]].tolist() for i in range(len(n))],uv,k.m))
    if SET!='sword':
        k=NT('pole'); k.put(k.out.inputs[0],k.n('BsdfDiffuse',i={'Color':(.35,.2,.1,1)})); wp,wa=POS[IX['weapon_r']],nrm(AXR*[-1,1,1]); lo,hi_=(-.95,1.55) if SET=='spear' else (0,.76); z=np.linspace(lo,hi_,12)[:,None]; o=sweep('pole',wp+wa*z,np.tile(nrm(np.cross(wa,A(0,1,.3))),(12,1)),circ(.016 if SET=='spear' else .006,8),k.m); vv=G(np.array([x.co[:] for x in o.data.vertices])); ww=np.zeros((len(vv),len(B_))); ww[:,IX['weapon_r']]=1; obs.append(o); M.append(('pole',vv,0,0,0,ww))
        for q,m in zip(obs,M):
            if m[0]=='arm2' and SET=='bow': q.hide_render=True
        if SET=='bow':
            c=POS[IX['shield_l']]; N=nrm(A(.80,.02,.60)); U=nrm(A(0,1.,0)-N*N[1]); z=np.linspace(-.9,.9,31); o=sweep('bow',c+U*z[:,None]-N*(z**2*.22)[:,None],np.tile(np.cross(U,N),(31,1)),circ(.014,8),k.m); vv=G(np.array([x.co[:] for x in o.data.vertices])); ww=np.zeros((len(vv),len(B_))); ww[:,IX['shield_l']]=1; obs.append(o); M.append(('bow',vv,0,0,0,ww))
            for q,(m) in zip(obs,M):
                if m[0]=='arm2': q.hide_render=True
    k=NT('fl'); k.put(k.out.inputs[0],k.n('BsdfDiffuse',i={'Color':(.2,.18,.15)})); gridmesh('floor',np.array([[A(x,0,z) for x in(-6,6)] for z in(-6,6)]),k.m,flip=True)
    from PIL import Image
    for name in a[1].split(','):
        Rs,Ps=make2(SETS[SET],name if name in LIB else 'Ready'); rows=[]
        if name=='BIND': Rs=np.tile(np.eye(3),(1,len(B_),1,1)); Ps=POS[None]
        for an in ang_:
            r=[]
            for i in np.linspace(0,len(Rs)-1,nf).round().astype(int):
                for o,(g,v,f,n,uv,W) in zip(obs,M): o.data.vertices.foreach_set('co',B(skin(v,W,Rs[i],Ps[i])).astype(np.float32).ravel()); o.data.update()
                t=an*D2; camera(B(A(math.sin(t)*6.2,1.5,math.cos(t)*6.2)),B(A(0,.92,.05)),85); sc.render.resolution_x=200; sc.render.resolution_y=290; sc.cycles.samples=3; sc.render.image_settings.file_format='JPEG'; p=f'/tmp/w/at/anim/_{os.getpid()}.jpg'; sc.render.filepath=p; bpy.ops.render.render(write_still=True); r.append(Image.open(p).convert('RGB').copy())
            rows.append(r)
        S=Image.new('RGB',(200*nf,290*len(rows))); [S.paste(x,(200*i,290*j)) for j,r in enumerate(rows) for i,x in enumerate(r)]; S.save(a[0].replace('%',name),quality=88)
