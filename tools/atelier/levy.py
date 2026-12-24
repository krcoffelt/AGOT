"""The Harrow Levy: farmers in quilted ochre coats and rust tabards, broad iron hats, wrapped shins. No mail, no plate."""
from armor2 import *
RUST=(.165,.036,.014); OCHRE=(.27,.155,.045); SACK=(.20,.155,.10)
import head as HD
FARMER={**HD.FACE,'old':.62,'muscle':.62,'weight':.52,'girth':.97,'face':{'head/head-oval':.35,'nose/nose-hump-incr':.15,'nose/nose-width2-incr':.35,'nose/nose-point-width-incr':.45,'cheek/cheek-bones-incr':.35,'cheek/cheek-inner-decr':.6,'eyes/eye-bag-incr':.55,'chin/chin-width-decr':.25,'mouth/mouth-angles-down':.3}}
class Levy(Full):
    def __init__(s,recipe,fast=False):
        super().__init__(recipe,fast); s.quilt=M.cloth('quilt',OCHRE,900,(1.2,1.15,1.05),dirty=.95,hem=.60,wear=.6,wearc=(.38,.33,.24)); s.tab=M.cloth('tabard',RUST,760,(1.4,1.3,1.2),dirty=.7,twill=True,hem=.62,rough=.93,sheen=.3,wear=.35,wearc=(.25,.15,.09)); s.wrap=M.cloth('wraps',SACK,700,dirty=.95,hem=.3,rough=.95); s.hoodm=M.cloth('hood',(.12,.075,.042),700,dirty=.6,twill=True,rough=.95,sheen=.35); s.iron=M.metal('iron',(.30,.285,.265),.46,.75,1.5,hammer=.9); s.och=M.cloth('furrow',(.40,.25,.075),900,dirty=.6)
        s.linen=s.quilt; s.sl0=-.035
    def coat(s):
        """a quilted coat to the knee, worn as armour"""
        nch=30; nu=nch*12; t=np.arange(nu)/nu*2*np.pi; y=np.linspace(1.468,.60,300); T,Y=np.meshgrid(t,y); ph=T*nch/(2*np.pi)%1; rows=.052; pv=(Y/rows+.5*(np.floor(T*nch/(2*np.pi))%2))%1; puff=np.abs(np.sin(np.pi*ph))**.55*(.72+.28*np.abs(np.sin(np.pi*pv))**.5)
        sk=sstep(1.0,.65,Y); fold=(np.sin(T*6+Y*8+.7)*.5+np.sin(T*11-Y*6)*.4+np.sin(T*3+1)*.6)*sk; wr=noise(np.stack([np.cos(T)*.2,Y*1.3,np.sin(T)*.2],-1).reshape(-1,3)+7,22,3).reshape(T.shape); cr=np.sin(Y*120+np.sin(T*3)*2+wr*3)*np.exp(-((Y-1.09)/.05)**2); gap=np.exp(-(ang(T)/.08)**2)*sstep(.98,.66,Y)+np.exp(-(ang(T-np.pi)/.08)**2)*sstep(.95,.66,Y)
        neck=.030*np.exp(-(ang(T)/.55)**2)*sstep(1.38,1.468,Y); P=s.tor(T,Y-neck,.022); d=np.stack([np.sin(T),0*T,np.cos(T)],-1); P=P+d*(puff*.0085+fold*.020+wr*.006+cr*.003-gap*.018)[...,None]; gridmesh('coat',P,s.quilt,thick=.008,wrap=True,offset=-1,flip=True)
        for c in range(nch): i=c*12; s.stitch(P[3:-3,i],d[3:-3,i],s.thr,.007,.005,.0006)
        sweep('coat_hem',P[-1,::2],d[-1,::2],rrect(.018,.013,base=-.009),s.quilt,closed=True); sweep('coat_neck',P[0,::2],nrm(d[0,::2]+A(0,.8,0)),rrect(.016,.012,base=-.008),s.quilt,closed=True); s.CP=(P,d)
        Full.gambeson(s); [bpy.data.objects.remove(o) for o in list(bpy.data.objects) if o.name.startswith(('gamb_skirt','gamb_hem'))]
    def tabard(s):
        """two hanging panels in rust wool, three ochre furrows ploughed across the chest"""
        for sd,c0 in((1,0.),(-1,np.pi)):
            nu,nv=120,190; u=np.linspace(-1,1,nu); y=np.linspace(1.440 if sd>0 else 1.460,.665,nv); U,Y=np.meshgrid(u,y); w=np.interp(Y,[.66,.95,1.08,1.25,1.44],[.86,.80,.74,.78,.62]); T=c0+U*w; ends=.012*np.sin(U*9+sd)+.008*np.sin(U*23); Y2=Y+ends*sstep(.80,.665,Y)-.034*np.exp(-(U/.45)**2)*sstep(1.37,1.44,Y)*(1 if sd>0 else .3)
            fold=(np.sin(U*7+Y*5+sd)*.55+np.sin(U*13-Y*9)*.35)*(.10+1.*sstep(1.02,.72,Y))+.5*np.sin(U*10+Y*22)*np.exp(-((Y-1.10)/.06)**2); wr=noise(np.stack([U*.3,Y*1.2,0*U+sd],-1).reshape(-1,3),14,4).reshape(U.shape); P=s.tor(T,Y2,.046+.004*sstep(1.0,.8,Y)+fold*.013+wr*.006-.006*np.exp(-((Y-1.055)/.03)**2)); n=np.stack([np.sin(T),0*T,np.cos(T)],-1); gridmesh(f'tab{sd}',P,s.tab,even=False,thick=.0042,offset=0,flip=(sd>0),sub=1); s.fuzz(P,n,M.thread('fzr'+str(sd),(.20,.07,.035)),14000,seed=5+sd)
            loop=np.r_[P[0,:],P[1:,-1],P[-1,::-1][1:],P[::-1,0][1:-1]]; ln=np.r_[n[0,:],n[1:,-1],n[-1,::-1][1:],n[::-1,0][1:-1]]; t_=nrm(np.roll(loop,-1,0)-np.roll(loop,1,0)); sv=nrm(np.cross(t_,ln)); sg=np.sign((sv*nrm(loop.mean(0)-loop)).sum(1).mean()); s.stitch(loop+sv*sg*.010+ln*.0024,ln,s.thr,.008,.0055,.0006)
            for k in range(3):                                                               # furrows, sewn on
                yc=1.335-k*.052; uu=np.linspace(-.80,.80,130); yy=yc+.011*np.sin(uu*9.0+.4); Q=np.array([bil(y[::-1],P[::-1,:,q],yy,np.clip((uu+1)/2,0,1)*1.) if 0 else np.array([P[int(np.argmin(abs(y-b))),int(round((a+1)/2*(nu-1))),q] for a,b in zip(uu,yy)]) for q in range(3)]).T; Q=np.stack([gaussian_filter1d(Q[:,q],1.5,mode='nearest') for q in range(3)],1); nn=nrm(np.stack([np.interp(uu,u,n[60,:,q]) for q in range(3)],1)); sweep(f'furrow{sd}{k}',Q,nn,rrect(.019,.0028,.0010,base=.0018),s.och); td=nrm(np.gradient(Q,axis=0)); sv=np.cross(td,nn)
                for e in(-1,1): s.stitch(Q+sv*e*.0072+nn*.0046,nn,s.dthr,.0055,.0038,.0005)
    def girdle(s):
        """a broad belt, knife and purse"""
        y=lambda t:1.058+.008*np.cos(t)-.010*np.sin(t); t=np.linspace(.12,2*np.pi+.02,160); p=s.tor(t,y(t),.0585); n=np.stack([np.sin(t),0*t,np.cos(t)],-1); s.strap('belt',p[::4],n[::4],.044,.0050,s.lea2,n=300,tip=False); c=s.tor(np.array([.02]),np.array([y(0)]),.063)[0]; s.buckle(c,A(1,0,0),A(0,0,1.),.044,mat=s.iron,sz=1.7); tt=np.linspace(-.02,-.22,6); q=s.tor(tt,y(tt),.0635); s.strap('belt_t',np.r_[q,[q[-1]+A(-.012,-.035,.004),q[-1]+A(-.013,-.11,.006),q[-1]+A(-.010,-.17,.004)]],np.r_[np.stack([np.sin(tt),0*tt,np.cos(tt)],-1),[A(-.15,.1,1),A(-.15,0,1),A(-.15,0,1)]],.040,.0042,s.lea2)
        c=s.tor(np.array([.95]),np.array([.985]),.085)[0]; o=nrm(c*[1,0,1]); x=np.cross(A(0,1.,0),o); a=np.linspace(0,2*np.pi,60,endpoint=False); v=np.linspace(-1,1,36); P=np.array([[c+A(0,-.050*q,0)+(x*math.cos(b)*.050+o*math.sin(b)*.026)*(1-abs(q)**3.2)**.45*(1+.16*q)*(1+.05*math.sin(b*7+q*3)) for b in a] for q in np.clip(v,-.997,.997)]); gridmesh('purse',P,s.lea,wrap=True); s.strap('purse_s',[c+A(0,.075,0)+o*-.018,c+A(0,.055,0)+o*.018,c+A(0,.01,0)+o*.030,c+A(0,-.03,0)+o*.029],[o+A(0,.8,0),o,o,o],.026,.003,s.lea2)
        c=s.tor(np.array([-1.15]),np.array([1.02]),.075)[0]; o=nrm(c*[1,0,1]); ax=nrm(A(0,-1.,0)+o*.10+A(0,0,-.22)); z=np.linspace(0,1,40); sweep('knife_s',c+ax*(z*.20)[:,None],np.tile(o,(40,1)),np.array([circ(.0185*(1-.62*q**1.6),18,.42) for q in z]),s.lea2); sweep('knife_g',c-ax*(z*.105)[:,None],np.tile(o,(40,1)),np.array([circ(.0125*(1+.15*math.sin(q*9)),16,.72) for q in z]),M.leather('horn',(.10,.075,.045),(.30,.24,.16),.8,.35,.3))
    def hood(s):
        """close wool hood under the hat"""
        cp=s.hd if hasattr(s,'hd') else None
        if cp is None:
            Full.coif(s); [bpy.data.objects.remove(o) for o in list(bpy.data.objects) if o.name.startswith(('coif','cap','face_edge'))]
        t=np.arange(260)/260*2*np.pi; y=np.linspace(1.765,1.45,150); T,Y=np.meshgrid(t,y); wr=noise(np.stack([np.cos(T)*.1,Y,np.sin(T)*.1],-1).reshape(-1,3),30,4).reshape(T.shape); fl=.030*sstep(1.55,1.455,Y); P=s.hd(T,Y,.0075+fl+wr*.0035+.003*np.sin(Y*130+wr*4+T*2)*sstep(1.63,1.55,Y)); f=(P[:,:,2]>0)&((P[...,0]/.066)**2+((P[...,1]-1.640)/np.where(P[...,1]>1.64,.095,.098))**2<1); o=gridmesh('hood',P,s.hoodm,wrap=True,even=False)
        import bmesh; bm=bmesh.new(); bm.from_mesh(o.data); q=[(e,G(np.array([e.calc_center_median()[:]]))[0]) for e in bm.faces]; bmesh.ops.delete(bm,geom=[e for e,c in q if c[2]>0 and (c[0]/.066)**2+((c[1]-1.640)/(.095 if c[1]>1.64 else .098))**2<1],context='FACES'); bm.to_mesh(o.data); bm.free(); m=o.modifiers.new('t','SOLIDIFY'); m.thickness=.004; m.offset=-1
        a=np.linspace(0,2*np.pi,150,endpoint=False); x=.0655*np.sin(a); yy=1.640+np.where(np.cos(a)>0,.094,.097)*np.cos(a); yy=np.minimum(yy,1.72); th=np.arcsin(np.clip(x/.112,-1,1))
        for _ in range(6): p=s.hd(th,yy,.0045); th=th+(x-p[:,0])/np.maximum(p[:,2],.05)*.9
        p=s.hd(th,yy,.0060); n=nrm(np.stack([x*.9,(yy-1.64)*.3,.09+0*x],-1)); sweep('hood_edge',p,n,rrect(.013,.0082,.0036,base=-.002),s.hoodm,closed=True); s.stitch(np.r_[p,p[:1]]+np.r_[n,n[:1]]*.0062,np.r_[n,n[:1]],s.thr,.007,.0045,.0005)
    def cap(s):
        """boiled leather skullcap over the hood, four gores and a band"""
        t=np.arange(200)/200*2*np.pi; q=np.linspace(0,.995,70); T,Q=np.meshgrid(t,q); r=np.clip(1-Q**2.4,0,1)**.55; seam=np.abs(np.sin(T*2)); wr=noise(np.stack([np.sin(T)*r,Q,np.cos(T)*r],-1).reshape(-1,3),5,4).reshape(T.shape); o=.0030*seam**.5*r+.0028*wr*(.3+r); P=np.stack([np.sin(T)*(.1075*r+o),1.712+Q*.132+.003*wr,-.002+np.cos(T)*(.1340*r+o)],-1); gridmesh('lcap',P,s.lea,wrap=True,thick=.0028,offset=-1); n=sheet_n(P,True); n=n*np.sign((n*np.stack([np.sin(T),0*T+.4,np.cos(T)],-1)).sum(-1))[...,None]
        for c in range(4):
            i=c*50
            for d in(-3,3): s.stitch(P[3:-4,(i+d)%200],n[3:-4,(i+d)%200],s.thr,.0065,.0042,.0006)
        m=nrm(np.stack([np.sin(t),0*t+.1,np.cos(t)],-1)); sweep('lcapb',P[4],m,rrect(.026,.0042,.0014,base=-.0006),s.lea2,closed=True); [s.stitch(np.r_[P[4],P[4][:1]]+A(0,y,0)+np.r_[m,m[:1]]*.0036,np.r_[m,m[:1]],s.thr,.0065,.0042,.0006) for y in(-.0095,.0095)]
    def mantle(s):
        """the hood's short cape, let fall over the shoulders"""
        nu,nv=150,44; t=np.arange(nu)/nu*2*np.pi; v=np.linspace(0,1,nv); T,V_=np.meshgrid(t,v); r=.088+.235*V_; wav=(np.sin(T*7+V_*2)*.6+np.sin(T*12-V_*3)*.4)*.020*V_; P=np.stack([np.sin(T)*(r*1.12+wav),1.600-.135*V_-.02*V_**2,-.012+np.cos(T)*(r*.93+wav)],-1)
        s.collider(.050,False); P=s.drape('mantle',P,True,(np.arange(nu),np.ones(nu)),46,mass=.35,bend=.8,stretch=16); n=sheet_n(P,True); n=n*np.sign((n*A(0,1.,0)).sum(-1).mean()); gridmesh('mantle',P,s.hoodm,even=False,thick=.0042,wrap=True,offset=0,sub=1); s.stitch(np.r_[P[-3],P[-3][:1]]+np.r_[n[-3],n[-3][:1]]*.0024,np.r_[n[-3],n[-3][:1]],s.thr,.008,.0055,.0006); s.fuzz(P,n,M.thread('fzh',(.20,.14,.09)),16000,wrap=True)
    def hat(s):
        """broad-brimmed iron hat, raised from one sheet, riveted band and chin strap"""
        cz,y0=.000,1.722; a=np.arange(180)/180*2*np.pi; prof=[(.004,.112),(.030,.110),(.060,.100),(.084,.080),(.101,.052),(.109,.024),(.1125,.004),(.1165,-.0015),(.128,-.006),(.150,-.0165),(.172,-.030),(.186,-.0405)]; pr=catmull(np.array([(r,h,0.) for r,h in prof]),12); L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pr,axis=0),axis=1))]; q=np.linspace(0,L[-1],150); R=np.interp(q,L,pr[:,0]); H=np.interp(q,L,pr[:,1]); A_,RR=np.meshgrid(a,R); HH=np.repeat(H[:,None],180,1); st=1+.20*np.clip(np.interp(RR,[0,.11,.19],[1.,1.,.55]),0,1); dent=noise(np.stack([np.sin(A_)*RR,HH,np.cos(A_)*RR],-1).reshape(-1,3),14,3).reshape(RR.shape)*.0030; crease=.004*np.exp(-(np.sin(A_)*RR/.010)**2)*sstep(.115,.09,RR)
        P=np.stack([np.sin(A_)*(RR+dent),y0+HH+dent+crease+.006*np.cos(A_*2)*sstep(.12,.19,RR),cz+np.cos(A_)*(RR+dent)*st],-1); gridmesh('hat',P,s.iron,wrap=True,thick=.0022,offset=-1,flip=True); n=nrm(np.stack([np.sin(a),0*a+.12,np.cos(a)],-1)); i=int(np.argmin(abs(R-.1118)+(H<.002)*9)); sweep('hatband',P[i]+A(0,.008,0),n,rrect(.022,.0028,.001,base=.0008),s.iron,closed=True); j=np.arange(0,180,15); s.rivets(P[i][j]+A(0,.008,0)+n[j]*.0036,n[j],s.rs,1.5,'hat'); sweep('hatrim',P[-2],nrm(n+A(0,1.2,0)),circ(.0034,10),s.iron,closed=True)
        s.strap('chin',[s.hd(np.array([S*1.28]),np.array([yy]),.0125)[0] for S,yy in((1,1.725),(1,1.66),(1,1.60))]+[A(.034,1.541,.093),A(0,1.533,.106),A(-.034,1.541,.093)]+[s.hd(np.array([S*1.28]),np.array([yy]),.0125)[0] for S,yy in((-1,1.60),(-1,1.66),(-1,1.725))],[A(1,0,.1)]*3+[A(.5,-.8,.5),A(0,-.9,.5),A(-.5,-.8,.5)]+[A(-1,0,.1)]*3,.014,.0026,s.lea2,tip=False,sew=False,n=120)
    def wraps(s):
        """hose and winding bands"""
        hose=M.cloth('hose',(.085,.062,.040),900,dirty=.9,twill=True,hem=.25); s.leg={}
        for S,sx in(('L',1),('R',-1)):
            m=A(sx,1,1); l=Limb(s.b,s.b.leg_t[S],[sol.HI*m,sol.KN*m,sol.AN*m],A(sx,0,0)); s.leg[S]=l; l.R=np.minimum(l.R,.105); t=np.arange(80)/80*2*np.pi; T,Q=np.meshgrid(t,np.linspace(.10,l.len-.03,200)); kn=np.exp(-((Q-.45)/.07)**2); w=np.sin(Q*140+np.sin(T*2+Q*25)*2+noise(np.stack([np.cos(T),Q*8,np.sin(T)],-1).reshape(-1,3),1.5,2).reshape(T.shape)*3)*(.0018+.0045*kn); gridmesh('hose'+S,l.pt(T,Q,.012+w+.006*kn),hose,thick=.003,wrap=True,flip=(S=='R'))
            a0,b0=.500,l.len-.055; turns=8.5; n=900; f=np.linspace(0,1,n); th=f*turns*2*np.pi*sx; q=a0+(b0-a0)*f; rng=np.random.default_rng(3+(sx>0)); jit=np.interp(f,np.linspace(0,1,40),rng.normal(0,.0035,40)); p=l.pt(th,q+jit,.0165+.0022*np.sin(f*90)); d=l.dirs(th,q)[0]; T0=nrm(l.pt(th,np.minimum(q+.004,l.len),.016)-l.pt(th,q-.004,.016)); tilt=nrm(d+T0*.10); sweep('band'+S,p,tilt,np.stack([np.linspace(-.029,.029,9),.0012*np.sin(np.linspace(-1,1,9)*7)],1) if 0 else rrect(.056,.0032,.0012,base=0),s.wrap); 
            for e in(-1,1): s.stitch(p[::2]+np.cross(nrm(np.gradient(p[::2],axis=0)),tilt[::2])*e*.0255+tilt[::2]*.0032,tilt[::2],s.thr,.008,.005,.0005) if e>0 else 0
            for q0 in(a0-.004,b0+.004): h=np.linspace(0,2*np.pi,44); s.strap(f'garter{S}{q0:.2f}',l.pt(h,0*h+q0,.0215)[::3],l.dirs(h,0*h+q0)[0][::3],.014,.003,s.lea2,tip=False,sew=False)
LALL='coat,tabard,girdle,hood,mantle,hat,gloves,sword,shield,wraps,boots'
if __name__=='__main__':
    import time
    a=sys.argv[1:]; sc=reset(); pose(); k=Levy(FARMER)
    for p in (LALL if a[2]=='all' else a[2]).split(','): t=time.time(); getattr(k,p)(); print(p,round(time.time()-t,1),flush=True)
    k.flush()
    if 'head' in a: HD.build(2,float(os.environ.get('HAIR',.3)),recipe=FARMER,collar=1.50)
    h,st,rt,L=LOOK['day']; world(h,st,rt); [area(*q) for q in L]; W,H=[int(x) for x in os.environ.get('RES','560x760').split('x')]
    for v in a[1].split(','): c=V[v]; camera(c[0],c[1],c[2]); shoot(f'{a[0]}_{v}.jpg',W,H,int(os.environ.get('SPP',10)))
