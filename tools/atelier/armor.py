from body import *; import mats as M
TEAL=(.018,.075,.080); BONE=(.36,.30,.215); ang=lambda t:(t+np.pi)%(2*np.pi)-np.pi
class Kit:
    def __init__(s,recipe,fast=False):
        s.fast=fast; s.b=Body(recipe); s.steel=M.metal('steel'); s.dark=M.metal('dark',(.27,.265,.26),.36,.45,1.2,hammer=.5); s.brass=M.metal('brass',(.42,.26,.10),.34,.10,.7,1.,1.3); s.lea=M.leather('leather',(.058,.027,.013),(.19,.105,.052),.7,.46); s.lea2=M.leather('leather2',(.045,.026,.016),(.17,.10,.055),.7,.46); s.canvas=M.cloth('canvas',TEAL,1150,dirty=.85,wear=.75,wearc=(.20,.19,.15),cuts=1.); s.linen=M.cloth('linen',BONE,1300,(1.15,1.12,1.05),dirty=.75); s.wool=M.cloth('wool',(.020,.066,.072),620,(1.35,1.3,1.2),dirty=.55,twill=True,hem=.55,rough=.95,sheen=.35); s.mail=M.ring_mat(); s.thr=M.thread('thread',(.50,.42,.29)); s.dthr=M.thread('dthread',(.12,.085,.05))
        s.ys,s.th,s.R=s.b.ring(s.b.torso_t,.80,1.46,60,144); s.rb=dome('riv_brass',.0042,.0030,s.brass); s.rs=dome('riv_steel',.0040,.0028,s.steel); s.st=None; s.stitches={}
        s.arm={}
        for S in 'LR': J=arm_frame(S); l=Limb(s.b,s.b.arm_t[S],J[:3],A(1 if S=='L' else -1,.12,0)); q=np.linspace(0,l.len,len(l.R)); l.R=np.minimum(l.R,np.interp(q,[0,.08,.16,.3,.54],[.085,.078,.068,.060,.05])[:,None]); s.arm[S]=l
    def tor(s,t,y,off):
        """torso cloth surface: convex over the body, falling straight below the hips"""
        t=np.asarray(t,float); y=np.asarray(y,float); r=bil(s.ys,s.R,np.maximum(y,.93),t%(2*np.pi)); d=np.maximum(.93-y,0); r=r+off+d*.17-.016*np.exp(-((y-1.10)/.10)**2); return np.stack([np.sin(t)*r,np.broadcast_to(y,r.shape),np.cos(t)*r],-1)
    def stitch(s,pts,nor,mat,step=.0045,ln=.0032,r=.00042,sink=.0001,key='s'):
        """a row of sewn thread along a polyline"""
        pts=np.asarray(pts); L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]; q=np.arange(step/2,L[-1],step); p=np.stack([np.interp(q,L,pts[:,k]) for k in range(3)],1); n=nrm(np.stack([np.interp(q,L,np.asarray(nor)[:,k]) for k in range(3)],1)); t=nrm(np.gradient(pts,axis=0)); t=nrm(np.stack([np.interp(q,L,t[:,k]) for k in range(3)],1)); t=nrm(t-n*(t*n).sum(1,keepdims=True)); s.stitches.setdefault((mat.name,ln,r),[mat,[],[]]); e=s.stitches[(mat.name,ln,r)]; e[1].append(p+n*(r*.6-sink)); e[2].append(np.stack([np.cross(n,t),n,t],-1))
    def flush(s):
        for (nm,ln,r),(mat,P,F) in s.stitches.items():
            z=np.linspace(-1,1,9); pr=[(r*np.sqrt(max(0,1-abs(q)**5))+1e-6,r*1.1*(1-(q*q)**1.2)-r*.9,q*ln/2) for q in z]; a=np.arange(6)/6*2*np.pi; V=np.array([(R*np.cos(t),R*np.sin(t)*.8+h,zz) for R,h,zz in pr for t in a]); f=[[q*6+j,q*6+(j+1)%6,(q+1)*6+(j+1)%6,(q+1)*6+j] for q in range(8) for j in range(6)]; pt=proto(f'st_{nm}_{ln}',V,f,mat); instances(f'stitch_{nm}_{ln}',pt,np.concatenate(P),np.concatenate(F))
        s.stitches={}
    def rivets(s,p,n,which=None,scale=1.,key='r'):
        p=np.asarray(p); n=nrm(np.asarray(n)); x=nrm(np.cross(n,A(.2,1,.31))); instances('rv_'+key,which or s.rb,p,np.stack([x,np.cross(n,x),n],-1),scale)
    def strap(s,name,pts,nor,w=.022,h=.0032,mat=None,sew=True,n=60,base=0.,thr=None,tip=True):
        pts=catmull(np.asarray(pts,float),14); nor=catmull(np.asarray(nor,float),14); L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]; q=np.linspace(0,L[-1],n); pts=np.stack([np.interp(q,L,pts[:,k]) for k in range(3)],1); nor=nrm(np.stack([np.interp(q,L,nor[:,k]) for k in range(3)],1)); pr=np.repeat(rrect(w,h,base=base)[None],n,0)
        if tip: e=np.sqrt(np.clip(1-(1-np.clip((L[-1]-q)/(w*.5),0,1))**2,.02,1)); pr[:,:,0]*=e[:,None]
        o=sweep(name,pts,nor,pr,mat or s.lea,sub=0)
        if sew:
            t=nrm(np.gradient(pts,axis=0)); sd=nrm(np.cross(t,nor)); nn=np.cross(sd,t); m=(q<L[-1]-w*.5)
            for k in(-1,1): s.stitch((pts+sd*k*(w/2-.0033)+nn*(h+base))[m],nn[m],thr or s.thr)
        return pts,nor,L[-1]
    def buckle(s,c,along,n,w=.022,mat=None,sz=1.,lift=.002):
        """D frame, bar and prong; strap runs through it along `along`"""
        mat=mat or s.brass; n=nrm(n); a=nrm(along-n*(along@n)); sd=np.cross(a,n); W=w/2+.0045; H=.0125*sz; T=lambda x,y,z=0:c+sd*x+a*y+n*(z+lift)
        q=[]; k=7
        for cx,cy,g in((W-.005,H-.005,0),(-W+.005,H-.005,90),(-W+.004,-H+.004,180),(W-.004,-H+.004,270)): q+=[T(cx+.005*math.cos(math.radians(g+i*90/k)),cy+.005*math.sin(math.radians(g+i*90/k)),.0022) for i in range(k+1)]
        q=np.array(q); q=q[np.r_[True,np.linalg.norm(np.diff(q,axis=0),axis=1)>1e-6]]; sweep('buckle',q,np.tile(n,(len(q),1)),circ(.0023,12,.85),mat,closed=True)
        sweep('bar',np.array([T(-W,-H*.15,.0015),T(0,-H*.15,.0018),T(W,-H*.15,.0015)]),np.tile(n,(3,1)),circ(.0014,10),mat); y=np.linspace(-H*.15,H*1.12,9); sweep('prong',np.array([T(0,v,.0036+.0016*math.sin((v+H*.15)/(H*1.27)*np.pi)) for v in y]),np.tile(n,(9,1)),np.array([circ(.0015*(1-.45*i/8),9) for i in range(9)]),mat); sweep('loop',np.array([T(.0026*math.cos(t)*0+x,-H*.15,.0020) for t,x in((0,-.0024),(0,0),(0,.0024))]),np.tile(n,(3,1)),circ(.0026,12),mat)
    # ---- layers, inside out
    def gambeson(s):
        """padded linen coat: vertical channels, stitched; shows as sleeves, skirt and collar"""
        nch=34; ny=int(170); nu=nch*14; t=np.arange(nu)/nu*2*np.pi; y=np.linspace(1.02,.565,ny); T,Y=np.meshgrid(t,y); ph=T*nch/(2*np.pi)%1; puff=np.abs(np.sin(np.pi*ph))**.55
        fold=(np.sin(T*7+Y*9)*.5+np.sin(T*13-Y*7+1.3)*.35+np.sin(T*3+2)*.6)*sstep(1.0,.62,Y); wr=noise(np.stack([np.cos(T)*.2,Y*1.3,np.sin(T)*.2],-1).reshape(-1,3),26,3).reshape(T.shape); gap=(np.exp(-(ang(T)/.10)**2)+np.exp(-(ang(T-np.pi)/.10)**2)+.8*np.exp(-(np.abs(ang(T))-1.6)**2/.01))*sstep(.95,.66,Y)
        P=s.tor(T,Y,.015)+0; d=np.stack([np.sin(T),0*T,np.cos(T)],-1); P=P+d*(puff*.0050+fold*.017+wr*.0045-gap*.02)[...,None]; gridmesh('gamb_skirt',P,M.cloth('skirt',(.30,.245,.17),1300,(1.15,1.12,1.05),dirty=.9,hem=.50),thick=.006,wrap=True,offset=-1,flip=True)
        # hem binding and stitch lines
        for c in range(nch): i=c*14; s.stitch(P[4:-3,i],d[4:-3,i],s.thr,.006,.0042,.0005)
        sweep('gamb_hem',P[-1,::2],d[-1,::2],rrect(.016,.011,base=-.007),s.linen,closed=True)
        for S,l in s.arm.items():
            nch2=15; nu=nch2*14; q=np.linspace(getattr(s,'sl0',.16),l.len+.002,230); t=np.arange(nu)/nu*2*np.pi; T,Q=np.meshgrid(t,q); ph=T*nch2/(2*np.pi)%1; puff=np.abs(np.sin(np.pi*ph))**.55; el=np.exp(-((Q-.285)/.055)**2); inn=.5+.5*np.cos(T-(-np.pi/2 if S=='L' else np.pi/2))
            wr=np.sin(Q*210+np.sin(T*2+Q*31)*1.6+noise(np.stack([np.cos(T),Q*9,np.sin(T)],-1).reshape(-1,3),1.6,2).reshape(T.shape)*2.5); n2=noise(np.stack([np.cos(T)*.06,Q,np.sin(T)*.06],-1).reshape(-1,3)+3,34,3).reshape(T.shape)
            off=.013+puff*.0055+wr*(.0014+.0028*el*inn+.0012*sstep(l.len-.10,l.len,Q))+n2*.0045-.006*sstep(l.len-.045,l.len,Q)
            P=l.pt(T,Q,off); d=l.dirs(T,Q)[0]; gridmesh('gamb_sl'+S,P,s.linen,thick=.004,wrap=True,offset=-1,flip=(S=='R')); [s.stitch(P[3:-3,c*14],d[3:-3,c*14],s.thr,.006,.0042,.0005) for c in range(nch2)]; sweep('cuff'+S,P[-1,::2],d[-1,::2],rrect(.014,.008,base=-.005),s.linen,closed=True)
    def hauberk(s):
        top,bot=1.44,.70
        def fn(u,v): t=u*2*np.pi; y=top-v; f=(np.sin(t*5+y*6)*.6+np.sin(t*9-y*8+1)*.4)*sstep(1.0,.72,y)*.010+.010*np.exp(-((y-1.075)/.035)**2)*(1+.3*np.sin(t*7)); return s.tor(t,y+.0*t,.025+.016*sstep(1.0,.90,y)+f)
        s.sheets=getattr(s,'sheets',{}); s.sheets['hauberk']=(fn,top-bot); mail('hauberk',fn,top-bot,s.mail)
        for S,l in s.arm.items():
            def fs(u,v,l=l): t=u*2*np.pi; return l.pt(t,.0+v,.022+.004*np.sin(t*3+v*30)+.0045*np.sin(v*90+t*2)*np.exp(-((v-.20)/.06)**2)+.003*sstep(.2,.27,v))
            s.sheets['sleeve'+S]=(fs,.275); mail('sleeve'+S,fs,.275,s.mail,seed=2)
    def coif(s):
        """mail hood over a padded cap, open at the face"""
        ys,th,R=s.b.ring(s.b.head_t,1.44,1.795,60,120,axis=lambda y:(0,np.interp(y,[1.44,1.52,1.62,1.8],[-.030,-.012,.0,.0])),hull=True,sm=(2.5,2.5)); s.hy,s.hR=ys,R; axz=lambda y:np.interp(y,[1.44,1.52,1.62,1.8],[-.030,-.012,.0,.0])
        def hd(t,y,off): r=bil(ys,R,y,t%(2*np.pi)); r=np.minimum(r,np.interp(y,[1.44,1.47,1.50,1.54],[.15,.125,.112,.13]))+off; return np.stack([np.sin(t)*r,y+0*r,np.cos(t)*r+axz(y)],-1)
        s.hd=hd; face=lambda P:~((P[:,2]>.0)&((P[:,0]/.0695)**2+((P[:,1]-1.640)/np.where(P[:,1]>1.64,.095,.105))**2<1))
        fl=lambda y:.030*sstep(1.52,1.455,y)
        cf=lambda u,v:hd(u*2*np.pi,1.765-v,.0105+fl(1.765-v)+.0022*np.sin(u*2*np.pi*6+v*40)*sstep(1.60,1.5,1.765-v)); s.sheets=getattr(s,'sheets',{}); s.sheets['coif']=(cf,.32); mail('coif',cf,.32,s.mail,keep=face,seed=5,px=.0066,py=.0039,R=.00425,r=.00064)
        cap=M.cloth('cap',(.10,.080,.055),1100,dirty=.8)
        for t0,t1,y0,y1 in((1.05,2*np.pi-1.05,1.745,1.45),(-1.2,1.2,1.528,1.45)): T,Y=np.meshgrid(np.linspace(t0,t1,120),np.linspace(y0,y1,60)); gridmesh('cap',hd(T,Y,.0035+fl(Y)*.92),cap)
        # padded cap edge framing the face, bound in leather
        a=np.linspace(0,2*np.pi,150,endpoint=False); x=.0685*np.sin(a); y=1.640+np.where(np.cos(a)>0,.094,.104)*np.cos(a); y=np.minimum(y,1.72); 
        def onhead(x,y,off): t=np.arctan2(x,.09+0*x); 
        t=np.arcsin(np.clip(x/.112,-1,1)); 
        for _ in range(6): p=hd(t,y,.0045); t=t+(x-p[:,0])/np.maximum(p[:,2],.05)*.9
        p=hd(t,y,.0045); n=nrm(np.stack([x*.9,(y-1.64)*.3,.09+0*x],-1)); sweep('face_edge',p,n,rrect(.0085,.0062,.0028,base=-.001),s.lea2,closed=True)
    def helm(s):
        """riveted helm: steel leaves under brass-edged bands, brow band and nasal"""
        a0,b0,cz,y0=.1085,.1345,.002,1.700; H=.152; prof=lambda q:(np.clip(1-np.clip(q,0,1)**2.25,0,1)**.62*(1-.05*q)); 
        def D(t,q,off=0.): r=prof(q); a,b=a0*r+off*(.35+.65*r),b0*r+off*(.35+.65*r); return np.stack([np.sin(t)*a,y0+q*H+off*(1-r)*.9,cz+np.cos(t)*b],-1)
        s.D=D; nl=6; e=.0005
        def N(t,q): du=D(t+1e-3,q)-D(t-1e-3,q); dv=D(t,np.minimum(q+1e-3,.999))-D(t,q-1e-3); return nrm(np.cross(du,dv))
        for i in range(nl):
            t=np.linspace(i-.02,i+1.02,46)/nl*2*np.pi+np.pi/nl*0; q=1-(1-np.linspace(0,1,50))**1.5; q=q*.985; T,Q=np.meshgrid(t,q); x=(T/(2*np.pi)*nl)%1; puff=.0032*np.clip(np.sin(np.pi*np.clip((T/(2*np.pi)*nl-i),0,1)),0,1)**.7*np.clip(np.sin(np.pi*np.clip(Q*.95+.06,0,1)),0,1)**.6; gridmesh(f'leaf{i}',D(T,Q)+N(T,Q)*puff[...,None],s.steel,thick=.0022,flip=False)
            q=np.linspace(.015,.965,60); tt=0*q+i/nl*2*np.pi; p=D(tt,q); n=N(tt,q); w=np.interp(q,[0,1],[.036,.013]); base=rrect(1,.0030,.0011,base=.0012); pr=np.repeat(base[None],60,0); pr[:,:,0]*=w[:,None]; pr[:,:,1]+=0.0010*(1-(2*np.abs(base[:,0]))**2)[None]; sweep(f'band{i}',p,n,pr,s.brass)
            sd=nrm(np.cross(nrm(np.gradient(p,axis=0)),n))
            for k in(-1,1): j=np.arange(4,58,6); s.rivets((p+sd*k*(w*.5-.0062)[:,None]+n*.0041)[j],n[j],s.rs,.80,f'h{i}{k}')
            for k in(-1,1): j=np.arange(2,58); c=(p+sd*k*(w*.5-.0125)[:,None]*np.clip((w[:,None]-.02)*200,0,1)+n*.0048)[j]; sweep(f'bead{i}{k}',c,n[j],circ(.0008,8),s.brass) if 1 else 0
        t=np.arange(200)/200*2*np.pi; q=0*t; p=D(t,q+.045); n=N(t,q+.045); n[:,1]*=.3; n=nrm(n); sweep('brow',p,n,rrect(.034,.0034,.0013,base=.0030),s.steel,closed=True)
        for y in(-.0145,.0145): sweep('browb',p+A(0,y,0),n,np.array(rrect(.0052,.0030,.0013,base=.0058)),s.brass,closed=True)
        j=np.arange(0,200,8); s.rivets(p[j]+n[j]*.0064,n[j],s.rb,1.15,'brow')
        # finial
        c=D(np.zeros(1),np.array([.985]))[0]; c=A(0,c[1]-.004,cz); pr=[(.0165,0),(.0172,.003),(.0135,.0055),(.0075,.0075),(.0055,.013),(.0078,.0165),(.0078,.0205),(.0045,.025),(.0015,.034),(.0003,.036)]; a=np.arange(28)/28*2*np.pi; P=np.array([[c+A(np.sin(x)*r,h,np.cos(x)*r) for x in a] for r,h in pr]); gridmesh('finial',P,s.brass,wrap=True)
        # nasal: a ridged bar, spreading into eyebrows on the band
        v=np.linspace(0,1,40); y=1.722-v*.094; z=np.interp(v,[0,.22,.5,1],[.1425,.1445,.1455,.1475]); w=np.interp(v,[0,.18,.35,.55,.8,.93,1],[.048,.038,.0185,.0175,.0245,.0205,.006]); u=np.linspace(-1,1,17); P=np.array([[A(x*wi/2,yi+.0*x,zi+.0050*(1-abs(x))**1.0-.010*(x*wi/2/.024)**2*1.0) for x in u] for vi,yi,zi,wi in zip(v,y,z,w)]); gridmesh('nasal',P,s.steel,thick=.0030,flip=True,bevel=.0007)
        for S in(1,-1): sweep('nasal_rim',P[:,0 if S<0 else -1]+A(0,0,.0004),np.tile(A(0,0,1.),(40,1)),circ(.0017,10),s.brass)
        s.rivets([P[4,3]+A(0,0,.0004),P[4,13]+A(0,0,.0004),P[1,8],P[35,8]-A(0,0,.0002)],np.tile(A(0,0,1.),(4,1)),s.rb,1.,'nas')
        # leather lining peeping below the band
        sweep('lining',D(t,q+.0)+A(0,-.0125,0)-n*.004,n,rrect(.020,.0045,base=-.004),s.lea2,closed=True)
    def cuirass(s):
        """coat of plates: teal canvas over steel, rows of brass rivets, bound edges, buckled at the sides"""
        off=.034; W=lambda y:np.interp(y,[1.00,1.24,1.30,1.36,1.42,1.455],[1.50,1.48,1.30,.98,.80,.72]); 
        for sd,c0 in((1,0.),(-1,np.pi)):
            nu,ny=200,190; u=np.linspace(-1,1,nu); y=np.linspace(1.445 if sd>0 else 1.455,1.035,ny); U,Y=np.meshgrid(u,y); w=W(Y); T=c0+U*w; neck=.028*np.exp(-(U/.42)**2)*sstep(1.36,1.445,Y)*(1.3 if sd>0 else .5); Y2=Y-neck
            rows=.0435; v=(1.445-Y)/rows; fr=v%1; rowi=np.floor(v); npl=8; uu=(U*w/1.5*npl/2+.5*(rowi%2)); fx=uu%1; lip=.0024*sstep(0,.12,fr)*(1-sstep(.86,1.,fr))+.0012*sstep(0,.05,fx)*sstep(1,.95,fx); wav=noise(np.stack([np.sin(T)*.2,Y,np.cos(T)*.2],-1).reshape(-1,3)+5,40,4).reshape(T.shape)*.0016+noise(np.stack([np.sin(T)*.2,Y,np.cos(T)*.2],-1).reshape(-1,3),9,2).reshape(T.shape)*.004
            belly=.006*np.exp(-((Y-1.29)/.09)**2)*(sd>0); flare=.012*sstep(1.09,1.03,Y); P=s.tor(T,Y2,off+lip+wav+belly+flare); n=-sheet_n(P)*1; n=n*np.sign((n*np.stack([np.sin(T),0*T,np.cos(T)],-1)).sum(-1,keepdims=True)); o=gridmesh(f'coat{sd}',P,s.canvas,thick=.0045,offset=-1,flip=(sd>0) ,bevel=0)
            # rivets: threes along the top of every plate row
            rp,rn=[],[]
            for r in range(int(v.max())+1):
                i=int(np.argmin(abs((1.445-y)/rows-(r+.20)))); 
                if i>=ny-3: continue
                wi=W(y[i]); xs=[]; k0=np.arange(-npl,npl+1)
                for k in k0:
                    for dx in(-.17,0,.17): q=(k+.5-.5*(r%2)+dx)/(wi/1.5*npl/2); xs.append(q) if abs(q)<.93 else 0
                for q in xs: j=int(round((q+1)/2*(nu-1))); rp.append(P[i,j]); rn.append(n[i,j])
            s.rivets(rp,rn,s.rb,.95,f'coat{sd}')
            loop=np.r_[P[0,:],P[1:,-1],P[-1,::-1][1:],P[::-1,0][1:-1]]; ln=np.r_[n[0,:],n[1:,-1],n[-1,::-1][1:],n[::-1,0][1:-1]]; loop=np.stack([gaussian_filter1d(loop[:,k],2.5,mode='wrap') for k in range(3)],1); ln=nrm(np.stack([gaussian_filter1d(ln[:,k],4,mode='wrap') for k in range(3)],1)); sweep(f'bind{sd}',loop[::2],ln[::2],rrect(.0145,.0085,.0036,base=-.0060),s.lea,closed=True)
            ins=nrm(loop.mean(0)-loop); q=loop+0; t_=nrm(np.roll(loop,-1,0)-np.roll(loop,1,0)); sdv=nrm(np.cross(t_,ln)); sgn=np.sign((sdv*ins).sum(1).mean()); s.stitch(loop+sdv*sgn*.0050+ln*.0026,ln,s.thr,.0052,.0036)
            s.cp=getattr(s,'cp',{}); s.cp[sd]=(P,n,u,y)
        # skirt of three hinged hoops
        for h in range(3):
            y0=1.050-h*.050; t=np.linspace(-1.42,1.42,150)
            for sd,c0 in((1,0.),(-1,np.pi)):
                T,Y=np.meshgrid(t+c0,np.linspace(y0,y0-.062,26)); f=(y0-Y)/.062; P=s.tor(T,Y,off+.004+.006*h+.007*f+.0016*np.sin(np.pi*f)); n=np.stack([np.sin(T),0*T+.1,np.cos(T)],-1); gridmesh(f'hoop{h}{sd}',P,s.canvas,thick=.0045,offset=1,flip=(sd>0)); i=20; j=np.arange(6,148,11); s.rivets(P[5,j]+n[5,j]*.0046,n[5,j],s.rb,.9,f'hp{h}{sd}'); sweep(f'hoopb{h}{sd}',P[-1,::2],n[-1,::2],rrect(.013,.0095,.0036,base=-.0022),s.lea); s.stitch(P[-3]+n[-3]*.0060,n[-3],s.thr,.0052,.0036)
        # side straps
        for S in(1,-1):
            for y in(1.10,1.165,1.23): t=S*np.linspace(1.22,1.92,16); p=s.tor(t,0*t+y,off+.0075); n=np.stack([np.sin(t),0*t,np.cos(t)],-1); s.strap(f'side{S}{y}',p,n,.021,.0030); c=s.tor(np.array([S*1.50]),np.array([y]),off+.0095)[0]; s.buckle(c,A(np.cos(1.5)*S,0,-np.sin(1.5)),A(np.sin(1.5)*S,0,np.cos(1.5)),.021)
            # shoulder straps, front to back over the collar bone
            F,fn=s.cp[1][0],s.cp[1][1]; K,kn=s.cp[-1][0],s.cp[-1][1]; j=int(100+S*62); a=F[14,j]+fn[14,j]*.001; jb=int(100+S*62) if 0 else int(100-S*62)*1; b=K[14,jb]+kn[14,jb]*.001; b=K[14,int(100+S*62)] if np.sign(K[14,int(100+S*62)][0])==np.sign(a[0]) else K[14,int(100-S*62)]; mid=A(.5*(a[0]+b[0])*1.0,1.520,-.030); s.strap(f'should{S}',[F[30,j]+fn[30,j]*.002,a+fn[14,j]*.003,mix(a,mid,.55)+A(0,.012,.022),mid,mix(b,mid,.55)+A(0,.012,-.022),b+A(0,0,-.004)],[fn[30,j],fn[14,j],A(0,.75,.65),A(0,1,0),A(0,.75,-.65),A(0,.1,-1)],.040,.0045,thr=s.thr); s.buckle(F[20,j]+fn[20,j]*.0065,A(0,-1,0),fn[20,j],.040,sz=1.35)
    def belt(s):
        y=lambda t:1.052+.010*np.cos(t)-.012*np.sin(t); t=np.linspace(.12,2*np.pi+.02,160); p=s.tor(t,y(t),.0555); n=np.stack([np.sin(t),0*t,np.cos(t)],-1); s.strap('belt',p[::4],n[::4],.038,.0045,s.lea2,n=300,tip=False); c=s.tor(np.array([.02]),np.array([y(0)]),.060)[0]; s.buckle(c,A(1,0,0),A(0,0,1.),.038,sz=1.6); tt=np.linspace(-.02,-.22,6); q=s.tor(tt,y(tt),.0605); s.strap('belt_t',np.r_[q,[q[-1]+A(-.012,-.035,.004),q[-1]+A(-.013,-.11,.006),q[-1]+A(-.010,-.19,.004)]],np.r_[np.stack([np.sin(tt),0*tt,np.cos(tt)],-1),[A(-.15,.1,1),A(-.15,0,1),A(-.15,0,1)]],.036,.0040,s.lea2)
        j=np.arange(12,156,9); s.rivets(p[j]+n[j]*.0047,n[j],s.rb,1.1,'belt')
    def spaulders(s):
        for S,l in s.arm.items():
            sx=1 if S=='L' else -1; O=l.O[8]; 
            # frame: down the arm (T), out (O), forward (F)
            T0=nrm(l.c[22]-l.c[0]); O0=nrm(A(sx,.85,0)-T0*(A(sx,.85,0)@T0)); F0=np.cross(T0,O0)*sx; F0=F0 if F0[2]>0 else -F0; C=l.c[0]+T0*.004
            def pl(th,q,r,cap=False): return C+T0*q[...,None]+(O0*np.cos(th)[...,None]+F0*np.sin(th)[...,None])*r[...,None]
            # shoulder cop: a low dome
            nu,nv=110,60; ph=np.linspace(-.92,1.10,nv); th=np.linspace(-1.75,1.75,nu); TH,PH=np.meshgrid(th,ph); 
            wv=np.interp(PH,[-.92,-.3,.4,1.1],[.62,.95,1.,.96]); TT=TH*wv; r=.0925*np.cos(np.clip(PH,-1.4,.62)*1.0)**.70; q=.086*np.sin(PH)-.004; ridge=.0045*np.exp(-(TT/.10)**2)+sum(.0030*np.exp(-((TT-c)/.055)**2) for c in(-.62,-.38,.38,.62))*sstep(-.8,-.2,PH)*sstep(1.05,.7,PH); P=pl(TT,q,r+ridge); sg=S=='L'; n=nrm(P-(C-T0*.02)); gridmesh('cop'+S,P,s.steel,thick=.0022,flip=sg,offset=1)
            rim=np.r_[P[0],P[1:,-1],P[-1,::-1][1:],P[::-1,0][1:-1]]; rn=np.r_[n[0],n[1:,-1],n[-1,::-1][1:],n[::-1,0][1:-1]]; sweep('coprim'+S,rim,rn,circ(.0031,12),s.brass,closed=True)
            i=np.array([5]*9+[-6]*9); j=np.r_[np.linspace(10,99,9),np.linspace(8,101,9)].astype(int); s.rivets(P[i,j]+n[i,j]*.0022,n[i,j],s.rb,.95,'cop'+S)
            for m in range(4):
                q0=.052+m*.034; TH,Qq=np.meshgrid(np.linspace(-1.62+.07*m,1.62-.07*m,64),np.linspace(0,1,20)); r=.0945-.0052*m+.0062*Qq+.0025*np.sin(np.pi*Qq); P=pl(TH,q0+Qq*.044,r+.0045*np.exp(-(TH/.10)**2)*(1-.15*m)); n=nrm(P-pl(TH*0,q0+Qq*.044,r*0)); gridmesh(f'lame{S}{m}',P,s.steel,thick=.0019,flip=sg,offset=1); sweep(f'lrim{S}{m}',P[-1],n[-1],circ(.0024,10),s.brass if m==3 else s.steel); s.rivets(P[6,[4,-5]]+n[6,[4,-5]]*.002,n[6,[4,-5]],s.rb,.9,f'lm{S}{m}')
            # strap holding it to the arm
            q=np.full(40,.17); t=np.linspace(1.35,2*np.pi-1.35,40); p=l.pt(t if sx>0 else -t,q,.0285); s.strap('spst'+S,p[::3],l.dirs(t if sx>0 else -t,q)[0][::3],.018,.0028,tip=False)
    def bracers(s):
        """leather sleeves with steel splints, laced under two buckled straps; glove cuffs below"""
        for S,l in s.arm.items():
            a,b=l.len-.215,l.len-.022; nu=90; t=np.arange(nu)/nu*2*np.pi; Q=np.linspace(a,b,60); T,Q=np.meshgrid(t,Q); f=(Q-a)/(b-a); r=np.maximum(l.rad(T,Q),0)+.0262+.004*(1-f)+.004*np.exp(-((f-1)/.06)**2)+.003*np.exp(-(f/.06)**2); r=gaussian_filter(r,(3,4),mode=('nearest','wrap')); P=l.pt(T,Q,r=r); d=l.dirs(T,Q)[0]; gridmesh('brac'+S,P,s.lea,thick=.0035,wrap=True,flip=(S=='R'),offset=-1)
            for e in(0,-1): sweep('bre'+S,P[e],d[e],rrect(.010,.0072,.003,base=-.0045),s.lea2,closed=True)
            for k in range(7):
                c=(k-3)*.40; th=c+0*f[4:-4,0]; q=Q[4:-4,0]; p=l.pt(th,q,r=bil(np.linspace(a,b,60),r,q,th%(2*np.pi))); n=l.dirs(th,q)[0]; w=.0150-.0035*f[4:-4,0]; pr=np.repeat(rrect(1,.0030,.0012)[None],len(q),0); pr[:,:,0]*=w[:,None]; pr[:,:,1]+=.0034+(.0016*(1-(2*np.abs(pr[0][:,0]/w[0]))**2))[None]; tip=np.clip(np.minimum(np.arange(len(q)),np.arange(len(q))[::-1])/3.,.35,1)**.5; pr[:,:,0]*=tip[:,None]; sweep(f'spl{S}{k}',p,n,pr,s.steel); s.rivets(p[[3,-4]]+n[[3,-4]]*.0078,n[[3,-4]],s.rb,.82,f'sp{S}{k}')
            for g in(.22,.74): q=np.full(70,a+(b-a)*g); th=np.linspace(-2.1,2*np.pi-2.2,70); rr=bil(np.linspace(a,b,60),r,q,th%(2*np.pi))+.0082; p=l.pt(th,q,r=rr); s.strap(f'brs{S}{g}',p[::3],l.dirs(th,q)[0][::3],.017,.0026,s.lea2,tip=False,n=140); i=22; s.buckle(p[i]+l.dirs(th,q)[0][i]*.002,p[i+1]-p[i-1],l.dirs(th,q)[0][i],.017,sz=.85)
    def collider(s,off,cops=True):
        """everything stiff the loose cloth rests on, as one mesh"""
        V,F=[],[]; k=0
        def add(P,wrap=False):
            nonlocal k
            nv,nu=P.shape[:2]; i=np.arange(nv-1)[:,None]; j=np.arange(nu if wrap else nu-1); q=np.stack([i*nu+j,i*nu+(j+1)%nu,(i+1)*nu+(j+1)%nu,(i+1)*nu+j],-1).reshape(-1,4)+k; V.append(P.reshape(-1,3)); F.append(q); k+=nv*nu
        t=np.arange(72)/72*2*np.pi; T,Y=np.meshgrid(t,np.linspace(1.44,.35,60)); add(s.tor(T,Y,off+.014),True)
        b=s.b; sel=np.isin(b.dom,['chest','neck','head','armAL','armAR','spine']); q=b.f[sel[b.f].all(1)]; tri=np.r_[q[:,:3],q[:,[0,2,3]]]; n=smooth_normals(b.p,tri); u,inv=np.unique(q,return_inverse=True); V.append(b.p[u]+n[u]*.036); F.append(inv.reshape(-1,4)+k); k+=len(u)
        if cops:
            for S,l in s.arm.items():
                th=np.arange(28)/28*2*np.pi; ph=np.linspace(-1.5,1.5,16); c=l.c[0]+A((1 if S=='L' else -1)*.004,.0,0); add(np.array([[c+A(np.cos(p)*np.cos(x),np.sin(p),np.cos(p)*np.sin(x))*.100 for x in th] for p in ph]),True)
        o=mesh('collider',B(np.concatenate(V)),np.concatenate(F)); o.hide_render=True; m=o.modifiers.new('c','COLLISION'); o.collision.thickness_outer=.004; o.collision.cloth_friction=18; return o
    def drape(s,name,P,wrap,pin,frames,mass=.35,bend=.6,stretch=18,selfc=True,shrink=0.,col=None,quality=5,wind=None):
        fn=f'/tmp/w/at/sim_{name}.npz'
        if os.path.exists(fn): return np.load(fn)['P']
        nv,nu=P.shape[:2]; i=np.arange(nv-1)[:,None]; j=np.arange(nu if wrap else nu-1); f=np.stack([i*nu+j,i*nu+(j+1)%nu,(i+1)*nu+(j+1)%nu,(i+1)*nu+j],-1).reshape(-1,4); o=mesh(name,B(P.reshape(-1,3)),f); sc=bpy.context.scene; sc.frame_start=1; sc.frame_end=frames
        if pin is not None: g=o.vertex_groups.new(name='pin'); [g.add([int(a)],float(w),'REPLACE') for a,w in zip(*pin)]
        m=o.modifiers.new('cl','CLOTH'); st=m.settings; st.quality=quality; st.mass=mass; st.tension_stiffness=st.compression_stiffness=stretch; st.shear_stiffness=stretch*.4; st.bending_stiffness=bend; st.tension_damping=st.compression_damping=6; st.bending_damping=.6; st.air_damping=1.2; st.shrink_min=shrink
        if pin is not None: st.vertex_group_mass='pin'; st.pin_stiffness=3
        c=m.collision_settings; c.collision_quality=2; c.distance_min=.003; c.use_self_collision=selfc; c.self_distance_min=.0035; c.self_friction=6; m.point_cache.frame_end=frames
        for fr in range(1,frames+1): sc.frame_set(fr)
        dg=bpy.context.evaluated_depsgraph_get(); e=o.evaluated_get(dg); v=np.empty(len(o.data.vertices)*3,np.float32); e.data.vertices.foreach_get('co',v); bpy.data.objects.remove(o); sc.frame_set(1); return G(v.reshape(-1,3).astype(float)).reshape(P.shape)
    def fuzz(s,P,n,mat,count,L=(.0015,.0045),r=.000016,seed=0,wrap=False):
        """loose fibres standing off a cloth"""
        from head import curves
        rng=np.random.default_rng(seed); nv,nu=P.shape[:2]; i=rng.integers(0,nv-1,count); j=rng.integers(0,nu-1,count); a,b=rng.uniform(0,1,(2,count,1)); p=(P[i,j]*(1-a)+P[i,j+1]*a)*(1-b)+(P[i+1,j]*(1-a)+P[i+1,j+1]*a)*b; m=n[i,j]; d=nrm(m*.6+rng.normal(0,.7,(count,3))); LL=rng.uniform(*L,count); q=np.zeros((count,5,3)); q[:,0]=p; w=rng.normal(0,1,(count,3))
        for k in range(1,5): d=nrm(d+np.cross(d,w)*.45); q[:,k]=q[:,k-1]+d*(LL/4)[:,None]
        curves('fuzz',p,B(q),r,r*.4,mat)
    def cowl(s):
        """a wool scarf-hood pushed down round the neck"""
        nu,nv=(150,46); t=np.arange(nu)/nu*2*np.pi; a=np.linspace(-.2,2*np.pi-1.6,nv); T,Q=np.meshgrid(t,a); n1=noise(np.stack([np.cos(T),np.sin(T),Q*.55],-1).reshape(-1,3),1.7,3).reshape(T.shape); wav=.014*np.sin(T*6+Q*1.3+n1*4)+.010*np.sin(T*11-Q*2)
        r=.180+.050*np.cos(Q)+wav*.8; y=1.528+.046*np.sin(Q)-.020*np.cos(T)+.012*n1; P=np.stack([np.sin(T)*r*1.0,y,np.cos(T)*r-.018],-1)
        s.collider(.030,False); P=s.drape('cowl',P,True,None,52,mass=.3,bend=.3,stretch=12,shrink=-.02); n=sheet_n(P,True); c=A(0,1.5,-.018); s.bone=M.cloth('wool_bone',(.34,.27,.18),1000,(1.15,1.1,1.0),dirty=.75,twill=True,rough=.95,sheen=.35)
        o=gridmesh('cowl',P,s.bone,even=False,thick=.0042,wrap=True,offset=0,sub=1); s.fuzz(P,n,M.thread('fz',(.45,.37,.26)),26000,wrap=True); s.fuzz(P,-n,bpy.data.materials['fz'],26000,seed=2)
        return P
    def cloak(s):
        """heavy twill hung from both shoulders"""
        nu,nv=100,110; u=np.linspace(-1,1,nu); top=np.stack([.205*np.sin(u*1.45),1.525-.030*u**2,-.055-.142*np.cos(u*1.45)],-1); v=np.linspace(0,1,nv)**1.1; L=1.30; T,Q=np.meshgrid(u,v); fl=1+Q*1.05; g=np.sin(T*11+1.2*np.sin(T*3))*(.003+.034*Q)*sstep(0,.12,Q)
        P=np.stack([top[None,:,0]*fl,top[None,:,1]-Q*L,top[None,:,2]-.020-Q*.16+g-.115*sstep(0,.10,Q)],-1); idx=np.arange(nu); sw=np.r_[1.,np.full(nv-1,.10)]; s.collider(.062,False); P=s.drape('cloak',P,False,(np.r_[idx,np.arange(1,nv)*nu,np.arange(1,nv)*nu+nu-1,np.arange(1,nv)*nu+nu//4,np.arange(1,nv)*nu+3*nu//4],np.r_[np.ones(nu),np.full((nv-1)*2,.12),np.full((nv-1)*2,.05)]),70,mass=.42,bend=3.,stretch=25,quality=6); n=sheet_n(P)
        gridmesh('cloak',P,s.wool,even=False,thick=.0045,offset=0,sub=1); s.fuzz(P,n,M.thread('fzt',(.035,.085,.09)),30000); s.fuzz(P,-n,bpy.data.materials['fzt'],30000,seed=3)
        for e,c in((P[-1],0),(P[:,0],0),(P[:,-1],0)): d=nrm(np.gradient(e,axis=0)); s.stitch(e+A(0,.0,0),np.tile(A(0,0,-1.),(len(e),1)),s.dthr,.007,.005,.0007)
        for S in(1,-1): s.brooch(P[0,0 if S<0 else -1]+A(-.004*S,-.006,.016),A(.25*S,.45,1.))
    def brooch(s,c,n,R=.026):
        """cast lantern badge"""
        n=nrm(n); up=nrm(A(0,1.,0)-n*n[1]); sd=np.cross(up,n); T=lambda x,y,z:c+sd*np.asarray(x)[...,None]+up*np.asarray(y)[...,None]+n*np.asarray(z)[...,None]; a=np.arange(64)/64*2*np.pi; r=np.linspace(1e-4,1,20); A_,Rr=np.meshgrid(a,r); h=.0035+.0022*np.exp(-((Rr-.86)/.055)**2)+.0010*np.exp(-((Rr-.72)/.03)**2); h=np.where(Rr>.97,.001,h); gridmesh('badge',T(np.sin(A_)*Rr*R,np.cos(A_)*Rr*R,h),s.brass,wrap=True)
        k=R/.026; bar=lambda pts,w=.0012: sweep('lan',T(*[np.array(q)*k for q in np.array(pts).T],0*np.arange(len(pts))+.0043*1),np.tile(n,(len(pts),1)),circ(w*k,8),s.brass)
        bar([(-.0065,-.010),(-.0065,.004)]); bar([(.0065,-.010),(.0065,.004)]); bar([(-.009,-.0105),(.009,-.0105)],.0016); bar([(-.009,.004),(0,.0105),(.009,.004)],.0014); bar([(-.009,.004),(.009,.004)],.0013); bar([(0,-.009),(0,.0035)],.0009); f=np.linspace(0,1,12); bar(np.c_[.0022*np.sin(f*6.28)*(1-f),-.006+.008*f],.0014)
        th=np.linspace(0,2*np.pi,20,endpoint=False); bar(np.c_[.0028*np.sin(th),.0135+.0028*np.cos(th)],.0008)
def dress(recipe,parts,fast=False):
    import time; k=Kit(recipe,fast)
    for p in parts: t=time.time(); getattr(k,p)(); print(p,round(time.time()-t,1),flush=True)
    k.flush(); return k
if __name__=='__main__':
    from head import FACE,build
    a=sys.argv[1:]; s=reset(); s.cycles.samples=24; pose(); k=dress(FACE,(a[2] if len(a)>2 else 'gambeson,hauberk,coif,helm,cuirass,belt,spaulders,bracers').split(','))
    if 'head' in a: build(2,.5,collar=1.50)
    world('sunset.exr',.5,2.2); area((-1.6,-1.6,2.6),(0,0,1.4),.4,110,(1,.86,.70)); area((1.5,1.2,2.4),(0,0,1.4),.5,60,(.75,.86,1))
    V=dict(front=((.25,-2.6,1.45),(0,0,1.32),70),bust=((.35,-1.35,1.62),(0,0,1.58),75),side=((2.4,-1.2,1.5),(0,0,1.32),70),back=((-.8,2.5,1.55),(0,0,1.32),70),macro=((.25,-.65,1.50),(.10,-.12,1.40),75))
    for v in a[1].split(','): camera(*V[v]); shoot(f'{a[0]}_{v}.jpg',800,1000,int(os.environ.get('SPP',24)))
