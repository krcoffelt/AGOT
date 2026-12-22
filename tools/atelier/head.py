from scene import *
from scipy.spatial import cKDTree
import glob
FACE=dict(male=1,old=.40,muscle=.80,weight=.45,race=dict(caucasian=1),girth=.95,broad=1.01,limb=1.08,mood=dict(brow=.45,squint=.35,press=.12),
  face={'head/head-rectangular':.35,'head/head-square':.2,'nose/nose-hump-incr':.45,'nose/nose-width1-incr':.25,'nose/nose-point-width-incr':.2,'nose/nose-trans-out':0,'cheek/cheek-bones-incr':.55,'cheek/cheek-inner-decr':.35,'eyebrows/eyebrows-trans-forward':.35,'eyes/eye-bag-incr':.35,'chin/chin-width-incr':.3,'head/head-fat-decr':.25,'mouth/mouth-angles-down':.15})
def arr(o,name,n,k='value',d=1): a=np.empty(n*d,np.float32); o.data.attributes[name].data.foreach_get(k,a); return a.reshape(-1,d) if d>1 else a
def stroke(p,n,pts,depth,width,seed=0,ridge=.45,zmin=.03):
    """pressed crease along a front-view polyline (metres): returns displacement along the normal"""
    c=catmull([np.r_[q,0.] for q in pts],10)[:,:2]; T=cKDTree(c); near=np.where((p[:,2]>zmin)&(p[:,0]>c[:,0].min()-.02)&(p[:,0]<c[:,0].max()+.02)&(p[:,1]>c[:,1].min()-.02)&(p[:,1]<c[:,1].max()+.02))[0]; d=np.zeros(len(p))
    if not len(near): return d
    ds=np.linspace(0,1,40); fine=np.stack([np.interp(np.linspace(0,1,len(c)*12),np.linspace(0,1,len(c)),c[:,k]) for k in(0,1)],1); T=cKDTree(fine); dd,i=T.query(p[near][:,:2]); t=i/(len(fine)-1); tap=np.sin(np.pi*np.clip(t*.94+.03,0,1))**.6; w=width*(.75+.5*noise(p[near]*[1,1,0]+seed,160,2)); x=dd/w; d[near]=depth*tap*(-np.exp(-x*x*1.3)+ridge*np.exp(-(x-1.9)**2*1.1)); return d
def curves(name,roots,pts,r0,r1,mat,root_u=None):
    """pts (n,k,3) blender space"""
    n,k=pts.shape[:2]; h=bpy.data.hair_curves.new(name); h.add_curves([k]*n); h.attributes['position'].data.foreach_set('vector',pts.astype(np.float32).ravel()); t=np.linspace(0,1,k)[None]; r0=np.broadcast_to(np.asarray(r0,float).reshape(-1,1),(n,1)); rad=r0*(1-t)**.6+r1*t; a=h.attributes.get('radius') or h.attributes.new('radius','FLOAT','POINT'); a.data.foreach_set('value',rad.astype(np.float32).ravel())
    o=bpy.data.objects.new(name,h); bpy.context.scene.collection.objects.link(o); h.materials.append(mat); return o
def grow(p,n,dirs,L,k,rng,curl=.0,grav=.3,clump=0,clumpn=60,wob=.12):
    """strands from game-space roots: start along dirs, bend with gravity"""
    m=len(p); d=nrm(dirs+rng.normal(0,.12,(m,3))); out=np.zeros((m,k,3)); q=p.copy(); st=(L/(k-1))[:,None]; w=rng.normal(0,1,(m,3)); w2=rng.normal(0,1,(m,3)); ph=rng.uniform(0,6.28,(m,1)); out[:,0]=q
    for i in range(1,k): d=nrm(d+A(0,-1,0)*grav/k+(w*np.sin(ph+i*1.1)+w2*np.cos(ph+i*.7))*wob/k*2); q=q+d*st; out[:,i]=q
    if clump:
        c=rng.choice(m,max(1,m//clumpn),False); own=c[cKDTree(p[c]).query(p)[1]]; t=np.linspace(0,1,k)[None,:,None]**1.5*clump*rng.uniform(.5,1,(m,1,1)); rel=out-out[:,:1]; tgt=out[own]; sc=(L/L[own])[:,None,None]; tgt=p[own][:,None]+(tgt-p[own][:,None])*sc; out=out*(1-t)+tgt*t
    return out
def scatter(v,f,mask,n,rng):
    tri=v[f]; a=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1)*mask[f].mean(1); i=rng.choice(len(f),n,p=a/a.sum()); u=rng.uniform(0,1,(n,2)); fl=u.sum(1)>1; u[fl]=1-u[fl]; b=np.c_[1-u.sum(1),u]; nn=np.cross(tri[i,1]-tri[i,0],tri[i,2]-tri[i,0]); return (tri[i]*b[...,None]).sum(1),nrm(nn),mask[f][i].mean(1)
def hair_mat(name,melanin,red=.35,rough=.32,rnd=.45,tint=None):
    k=NT(name); info=k.n('HairInfo'); b=k.t.nodes.new('ShaderNodeBsdfHairPrincipled'); b.parametrization='MELANIN'
    for q,x in (('Melanin',melanin),('Melanin Redness',red),('Roughness',rough),('Radial Roughness',.4),('Random Color',rnd),('Random Roughness',.3),('Coat',.05)):
        if q in b.inputs: b.inputs[q].default_value=x
    k.put(k.out.inputs[0],b); return k.m
def skin_mat(tex,tone):
    k=NT('skin'); im=bpy.data.images.load(tex); tx=k.n('TexImage',image=im); P=k.n('TexCoord').outputs['Object']; A_=lambda n:k.attr(n).outputs['Fac']
    c=k.mix(1.,tx,tone,'MULTIPLY'); blot=k.noise(45,4,.6,P); c=k.mix(k.math('MULTIPLY',k.step(.42,.72,blot),.35),c,k.mix(1.,c,(1.06,.82,.78),'MULTIPLY'))
    c=k.mix(k.math('MULTIPLY',A_('red'),.42),c,k.mix(1.,c,(1.08,.62,.55),'MULTIPLY'))                         # blood under the nose, cheeks, ears
    cap=k.n('TexNoise',i={'Vector':P,'Scale':420,'Detail':4,'Distortion':2.5}).outputs[0]; cap=k.step(.035,.0,k.math('ABSOLUTE',k.math('SUBTRACT',cap,.5))); c=k.mix(k.math('MULTIPLY',k.math('MULTIPLY',cap,A_('red')),.35),c,(.38,.09,.07))
    spots=k.n('TexVoronoi',i={'Vector':P,'Scale':190}); sp=k.step(.30,.12,spots.outputs['Distance']); sel=k.step(.72,.8,k.n('SeparateColor',spots.outputs['Color']).outputs[0]); c=k.mix(k.math('MULTIPLY',k.math('MULTIPLY',sp,sel),.32),c,k.mix(1.,c,(.62,.45,.36),'MULTIPLY'))
    c=k.mix(k.math('MULTIPLY',A_('shade'),.6),c,k.mix(1.,c,(.42,.38,.38),'MULTIPLY'))                         # beard shadow, tired sockets
    c=k.mix(k.math('MULTIPLY',A_('lip'),.55),c,(.40,.155,.125)); 
    grime=k.math('MULTIPLY',k.math('ADD',A_('crease'),k.math('MULTIPLY',k.step(.50,.75,k.noise(26,8,.68,P)),A_('dirt'))),.62,clamp=True); c=k.mix(grime,c,(.075,.048,.032))
    # pores and fine crossing lines
    por=k.n('TexVoronoi',i={'Vector':P,'Scale':900,'Randomness':1.}).outputs['Distance']; por=k.math('MULTIPLY',k.step(.0,.42,por),1); fine=k.n('TexVoronoi',i={'Vector':P,'Scale':2300},feature='DISTANCE_TO_EDGE').outputs['Distance']; fine=k.step(0,.12,fine); lump=k.noise(620,5,.6,P)
    h=k.math('ADD',k.math('MULTIPLY',por,k.math('ADD',k.math('MULTIPLY',A_('pore'),.85),.25)),k.math('ADD',k.math('MULTIPLY',fine,.22),k.math('MULTIPLY',lump,.9))); mid=k.noise(230,4,.6,P); nb=k.bump(mid,.0022,.55); nb=k.bump(h,.0011,1.,nb)
    c=k.mix(k.math('MULTIPLY',k.math('SUBTRACT',1.,por),k.math('ADD',.16,k.math('MULTIPLY',A_('pore'),.30))),c,k.mix(1.,c,(.45,.30,.24),'MULTIPLY')); c=k.mix(k.math('MULTIPLY',k.step(.40,.66,lump),.22),c,k.mix(1.,c,(1.18,1.08,1.02),'MULTIPLY'))
    ro=k.math('ADD',k.math('ADD',.40,k.math('MULTIPLY',k.noise(300,3,.5,P),.16)),k.math('MULTIPLY',grime,.25)); ro=k.math('SUBTRACT',ro,k.math('MULTIPLY',A_('oil'),.13))
    b=k.n('BsdfPrincipled',i={'Base Color':c,'Roughness':ro,'Normal':nb,'Subsurface Weight':1.,'Subsurface Radius':(1.,.36,.22),'Subsurface Scale':.0022,'IOR':1.42,'Coat Weight':k.math('MULTIPLY',A_('oil'),.12),'Coat Roughness':.22}); k.put(k.out.inputs[0],b); return k.m
def eye_mats():
    k=NT('eyeball'); a=k.attr('ang').outputs['Fac']; th=k.attr('th').outputs['Fac']; r=a      # metres from the pupil's middle
    vec=k.n('CombineXYZ',k.math('MULTIPLY',k.math('COSINE',th),2.2),k.math('MULTIPLY',k.math('SINE',th),2.2),k.math('MULTIPLY',r,130)); fib=k.n('TexNoise',i={'Vector':vec,'Scale':9,'Detail':6,'Roughness':.7}).outputs[0]
    ir=k.ramp(k.math('ADD',k.math('DIVIDE',r,.0061),k.math('MULTIPLY',k.math('SUBTRACT',fib,.5),.25)),[(.30,(.10,.055,.025)),(.45,(.16,.15,.10)),(.72,(.13,.19,.20)),(.93,(.030,.045,.055)),(1.,(.02,.025,.03))]); ir=k.mix(.8,ir,k.ramp(fib,[(.3,.25),(.7,1.6)]),'MULTIPLY'); ir=k.mix(k.step(.0021,.0018,r),ir,(.002,.002,.002))
    P=k.n('TexCoord').outputs['Object']; ve=k.n('TexNoise',i={'Vector':P,'Scale':330,'Detail':5,'Distortion':3.}).outputs[0]; ve=k.step(.03,0,k.math('ABSOLUTE',k.math('SUBTRACT',ve,.5))); sc=k.mix(k.step(.006,.0125,r),(.40,.355,.315),(.36,.20,.16)); sc=k.mix(k.math('MULTIPLY',ve,k.math('MULTIPLY',k.step(.0068,.012,r),.6)),sc,(.42,.07,.05)); c=k.mix(k.step(.0055,.0064,r),ir,sc)
    b=k.n('BsdfPrincipled',i={'Base Color':c,'Roughness':.5,'Subsurface Weight':k.step(.0058,.0068,r),'Subsurface Radius':(1,.4,.25),'Subsurface Scale':.0015}); k.put(k.out.inputs[0],b)
    g=NT('cornea'); f=g.n('Fresnel',1.38); m=g.n('MixShader',f,g.n('BsdfTransparent'),g.n('BsdfGlossy',i={'Color':(1,1,1),'Roughness':.03})); g.put(g.out.inputs[0],m); return k.m,g.m
def eyeball(c,R,gaze,mats):
    """c, gaze in game space"""
    na,nt=90,96; th=np.arange(nt)/nt*2*np.pi; fr=frame_(gaze)
    def surf(kind):
        a=np.r_[np.linspace(0,.55,46),np.linspace(.56,np.pi*.75,na-46)]; s=np.sin(a)*R; z=np.cos(a)*R
        if kind=='in': z=np.where(s<.0061,np.cos(np.arcsin(.0061/R))*R-.0011*(1-(s/.0061)**2),z); z=np.where((s<.0020)&(a<1),z-.0012,z)
        else: z=z+.00008+.0011*np.clip(1-(s/.0068)**2,0,1)**1.3*(a<1); s=s*1.004
        p=np.stack([s[:,None]*np.cos(th),s[:,None]*np.sin(th),np.repeat(z[:,None],nt,1)],-1).reshape(-1,3)@fr.T+c; i=np.arange(na-1)[:,None]*nt; j=np.arange(nt); q=np.stack([i+j,i+nt+j,i+nt+(j+1)%nt,i+(j+1)%nt],-1).reshape(-1,4); return p,q,np.repeat(s,nt),np.tile(th,na)
    for kind,m in zip(('in','out'),mats): p,q,s,t=surf(kind); o=mesh('eye_'+kind,B(p),q,None,m); attr(o,'ang',s); attr(o,'th',t); 
def frame_(d): d=nrm(np.asarray(d,float)); x=nrm(np.cross(A(0,1,0),d)); return np.stack([x,np.cross(d,x),d],1)
def build(level=3,hair=1.,gaze=A(.10,-.02,1.),recipe=FACE,collar=1.40):
    rng=np.random.default_rng(4); P=pe.person(recipe); keep=pe.skin_faces(); fv=P['fv'][keep]; fuv=P['fuv'][keep]; sel=P['p'][fv][:,:,1].mean(1)>collar; sel&=np.abs(P['p'][fv][:,:,0].mean(1))<.17
    v,f,uv,W=pe.subdivide(P['p'],fv[sel],fuv[sel],P['w'],level); n=smooth_normals(v,f); g=lambda x,s:np.exp(-(x/s)**2)
    X,Y,Z=v.T; ax=np.abs(X); fr=sstep(.02,.06,Z)
    # settle the face off perfect symmetry, then press the lines a life outdoors leaves
    d=(noise(v+7,14,2)-.0)*.0011*fr+(noise(v+3,60,3))*.00035*fr
    S=[]; J=lambda pts,dep,w,both=1,sd=0:S.extend([stroke(v,n,[(x*s,y) for x,y in pts],dep*(1 if s>0 else .85),w,sd+s) for s in((1,-1) if both else (1,))])
    ey=1.668
    J([(.0465,ey+.004),(.056,ey+.010),(.064,ey+.013)],.00075,.0011); J([(.0475,ey-.001),(.058,ey+.001),(.066,ey+.001)],.0009,.0011); J([(.0465,ey-.006),(.056,ey-.010),(.064,ey-.014)],.0008,.0011); J([(.044,ey-.011),(.053,ey-.019),(.060,ey-.026)],.0006,.0011)
    J([(.017,ey-.011),(.028,ey-.018),(.040,ey-.0165),(.047,ey-.010)],.0007,.0013); J([(.019,ey-.017),(.030,ey-.025),(.043,ey-.0235)],.0006,.0015); J([(.0205,ey-.012),(.030,ey-.0142),(.040,ey-.012)],.0004,.0009)
    J([(.0065,ey+.012),(.0055,ey+.022),(.008,ey+.034)],.0008,.0015); J([(.012,ey+.016),(.0135,ey+.026)],.0006,.0013); J([(-.010,ey+.004),(0,ey+.002),(.010,ey+.004)],.0007,.0013,0)
    for q,(y,a,b,dp) in enumerate(((.043,-.036,-.004,.0006),(.0455,.004,.040,.0005),(.053,-.042,.030,.0007),(.0605,-.020,.044,.0005),(.066,-.034,.006,.0004))): xs=np.linspace(a,b,6); J([(x,ey+y+.0022*np.cos(x*140+q)+rng.normal(0,.0006)) for x in xs],dp,.0012,0,q*5)
    J([(.0195,ey-.044),(.028,ey-.056),(.034,ey-.070),(.036,ey-.082)],.0014,.0024); J([(.040,ey-.050),(.046,ey-.066),(.047,ey-.080)],.0006,.0022); J([(.050,ey-.030),(.056,ey-.050),(.056,ey-.070)],.0005,.002)
    st=np.sum(S,0); d+=st
    # a healed cut through brow and cheek
    scar=stroke(v,n,[(-.041,ey+.030),(-.037,ey+.016),(-.035,ey+.009)],.0009,.0016,3,.5)+stroke(v,n,[(-.036,ey-.013),(-.040,ey-.030),(-.047,ey-.046)],.0010,.0017,4,.6); d+=scar; v=v+n*d[:,None]; n=smooth_normals(v,f)
    mouth=1.590; o=mesh('head',B(v),f,uv)
    lip=g((Y-mouth),.0085)*sstep(.031,.024,ax)*sstep(.085,.095,Z)
    red=np.clip(g(X,.017)*g(Y-1.622,.020)*sstep(.10,.12,Z)*1.1+g(ax-.047,.018)*g(Y-1.632,.020)*.75+sstep(.062,.072,ax)*sstep(.0,-.02,Z-.03)*g(Y-1.65,.03)*.8,0,1)
    jaw=sstep(1.625,1.585,Y-sstep(.045,.066,ax)*.055)*sstep(.0,.02,Z+.035); must=g(X,.034)*sstep(1.5985,1.602,Y)*sstep(1.617,1.609,Y)*sstep(.08,.09,Z)*sstep(.0025,.006,ax)
    beard=np.clip(jaw*sstep(1.525,1.55,Y)*(1-sstep(.75,.2,np.abs(Y-mouth)/.0115)*sstep(.034,.027,ax)*(Z>.07)),0,1); soul=1-g(X,.0)*0; beard*=1-g(ax-.017,.006)*g(Y-1.578,.006)*.6
    socket=g(ax-.031,.021)*g(Y-1.664,.017)
    for k_,a in dict(red=red,lip=lip,shade=np.clip(.55*socket+1.0*np.maximum(beard,must),0,1),crease=np.clip(-(st+scar)*650,0,.8),dirt=np.clip(.28+.5*sstep(1.56,1.50,Y)+.45*g(ax-.05,.02)*g(Y-1.62,.03)+.35*sstep(1.70,1.73,Y),0,1),pore=np.clip(g(ax-.025,.026)*g(Y-1.63,.03)*1.3+g(X,.02)*g(Y-1.63,.03),0,1)*fr,oil=np.clip(g(X,.014)*g(Y-1.635,.035)+g(Y-1.71,.022)*.7*fr+g(ax-.044,.013)*g(Y-1.645,.012)*.7,0,1)).items(): attr(o,k_,a)
    tex=glob.glob('/tmp/w/dl/ara3d-data/package/assets/textures/**/skin_middleage_caucasian_male_bare.jpg',recursive=True)[0]; o.data.materials.append(skin_mat(tex,(.62,.60,.585)))
    ev=pe.proxy(P,'eyes_high-poly')[0]; mats=eye_mats(); C={}
    for s in(1,-1):
        q=ev[ev[:,0]*s>0]; c=(q.min(0)+q.max(0))/2; R=(q[:,0].max()-q[:,0].min())/2; c[2]=q[:,2].max()-R-.0006; C[s]=(c,R); eyeball(c+A(0,0,.0002),R*1.0,nrm(gaze+A(-.03*s,0,0)),mats)
    print('eyes',{s:(np.round(c,4).tolist(),round(R,4)) for s,(c,R) in C.items()})
    # hair, strand by strand
    H=[]; hm=hair_mat('beard',.93,.30); gm=hair_mat('grey',.32,.05); lm=hair_mat('lash',.95,.2); vm=hair_mat('vellus',.18,.3)
    N=lambda k:int(k*hair)
    fall=lambda p,n:nrm(n*.42+A(0,-.75,0)+np.c_[p[:,0]*3,0*p[:,0],0*p[:,0]+.18])
    thick=beard*(.55+.45*sstep(-.25,.35,noise(v,55,3)))
    p,nn,m=scatter(v,f,thick,N(34000),rng); chin=g(p[:,0],.035)*sstep(1.575,1.545,p[:,1]); L=(.007+.008*m+.012*chin)*rng.uniform(.55,1.15,len(p)); q=grow(p-nn*.0006,nn,fall(p,nn),L,9,rng,grav=1.3,clump=.55,clumpn=22,wob=.5); gr=rng.uniform(0,1,len(p))<.10+.35*chin*g(p[:,0]-.0,.02); curves('beard',p,B(q[~gr]),rng.uniform(.000055,.000085,(~gr).sum()),.00001,hm); curves('beardg',p,B(q[gr]),rng.uniform(.000055,.00008,gr.sum()),.00001,gm)
    p,nn,m=scatter(v,f,must,N(3600),rng); dr=nrm(nn*.40+np.c_[np.sign(p[:,0])*(.25+ np.abs(p[:,0])*22),-.75*np.ones(len(p)),0*p[:,0]]); q=grow(p-nn*.0006,nn,dr,rng.uniform(.009,.017,len(p)),8,rng,grav=1.0,clump=.5,clumpn=16,wob=.4); curves('moust',p,B(q),rng.uniform(.000055,.00008,len(p)),.00001,hm)
    ch=np.clip(sstep(1.655,1.60,Y-sstep(.05,.066,ax)*.05)*fr*(1-lip)-beard-must,0,1)*sstep(.026,.045,ax); p,nn,m=scatter(v,f,ch,N(3500),rng); q=grow(p,nn,nrm(nn*.8+A(0,-.6,0)),rng.uniform(.0006,.0022,len(p)),4,rng); curves('stub',p,B(q),.00004,.00002,hm)
    bx=(ax-.0315)/.0215; arch=ey+.0185+.0045*(1-(bx-.25)**2)-.0025*sstep(.4,1,bx); th_=.0052*(1-.55*sstep(-.2,1,bx)); br=np.clip(g(Y-arch,th_)*sstep(1.05,.85,np.abs(bx)),0,1)*sstep(.05,.07,Z)*(np.abs(scar)<.0002); p,nn,m=scatter(v,f,br**1.5,N(1500),rng); s_=np.sign(p[:,0]); bb=(np.abs(p[:,0])-.0315)/.0215; dr=nrm(nn*.35+np.c_[s_*(.35+.55*sstep(-1,-.3,bb)),.9-1.1*sstep(-1.,.1,bb)-.25*np.sign(p[:,1]-(ey+.0225))*sstep(-.6,0,bb),0*bb]); q=grow(p-nn*.0004,nn,dr,rng.uniform(.006,.0125,len(p))*(1-.3*sstep(.3,1,bb)),7,rng,grav=.15,wob=.35,clump=.3,clumpn=9); curves('brow',p,B(q),rng.uniform(.000055,.00008,len(p)),.00001,hm)
    p,nn,m=scatter(v,f,fr*(1-lip)*(1-socket*.8)*(Y>1.5),N(22000),rng); q=grow(p,nn,nrm(nn*.6+A(0,-.7,0)+np.c_[p[:,0]*8,0*p[:,0],0*p[:,0]]),rng.uniform(.0008,.0022,len(p)),4,rng); curves('vellus',p,B(q),.0000085,.000004,vm)
    lv,lf,luv,_=pe.proxy(P,'eyelashes_eyelashes01'); lt=cKDTree(v); dd,ii=lt.query(lv); 
    for s in(1,-1):
        c,R=C[s]; near=np.where((np.linalg.norm(v-c,axis=1)<R+.0022)&(Z>c[2]+.002))[0]; 
        for up in(1,-1):
            b=near[(v[near,1]-c[1])*up>-.0035]; xs=np.linspace(c[0]-R*.82,c[0]+R*.82,46); root=[]
            for x in xs:
                h=b[np.abs(v[b,0]-x)<.0007]
                if len(h)<3: continue
                r=np.linalg.norm(v[h]-c,axis=1); h=h[r<r.min()+.0011]; root.append(v[h[np.argmin(v[h,1]*up)]])
            if len(root)<5: continue
            root=np.array(root); m=170 if up>0 else 90; t=np.sort(rng.uniform(0,len(root)-1.01,m)); i=t.astype(int); q0=root[i]*(1-(t-i))[:,None]+root[i+1]*(t-i)[:,None]; e=(q0[:,0]-c[0])/R; d0=nrm(np.c_[e*.75+.25*s*(up>0),np.full(m,-.05*up),np.full(m,1.)]); L=(rng.uniform(.0062,.0095,m) if up>0 else rng.uniform(.0035,.0055,m)); q=np.zeros((m,7,3)); q[:,0]=q0; dcur=d0
            for z in range(1,7): dcur=nrm(dcur+A(0,.24*up,0)+rng.normal(0,.03,(m,3))); q[:,z]=q[:,z-1]+dcur*(L/6)[:,None]
            curves('lash',q0,B(q),.00005,.000006,lm)
    return P,v,f,C
if __name__=='__main__':
    a=sys.argv[1:]; s=reset(); build(int(a[1]) if len(a)>1 else 3); world('sunset.exr',.45,2.2); area((-1.0,-.7,2.1),(0,0,1.64),.25,24,(1,.86,.70)); area((.9,.7,1.9),(0,0,1.64),.35,14,(.75,.86,1))
    camera((.12,-.75,1.655),(0,-.05,1.625),85,8); shoot(a[0],720,860,48)
