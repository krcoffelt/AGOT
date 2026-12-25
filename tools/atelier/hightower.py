"""A Hightower man-at-arms: clean mail, smoke grey surcoat with the white tower, tall one-piece helm, bright plate on arms and shins."""
from armor2 import *
GREY=(.115,.122,.130); CHALK=(.62,.61,.57); GREEN=(.020,.070,.034)
def device(mat,png,col,cx,cy,size,side=1):
    """sew an emblem on a cloth material: chest centre cx,cy (metres), size its height; side -1 for the back"""
    t=mat.node_tree; k=NT.__new__(NT); k.m=mat; k.t=t; b=[n for n in t.nodes if n.type=='BSDF_PRINCIPLED'][0]; L=t.links; N=t.nodes.new
    z=N('ShaderNodeSeparateXYZ'); L.new(N('ShaderNodeTexCoord').outputs['Object'],z.inputs[0]); q=N('ShaderNodeCombineXYZ')
    def M_(op,a,b_,c=None):
        n=N('ShaderNodeMath'); n.operation=op
        for i,v in enumerate((a,b_)): L.new(v,n.inputs[i]) if hasattr(v,'links') else setattr(n.inputs[i],'default_value',v)
        return n.outputs[0]
    L.new(M_('ADD',M_('DIVIDE',M_('SUBTRACT',z.outputs[0],cx),size),.5),q.inputs[0]); L.new(M_('ADD',M_('DIVIDE',M_('SUBTRACT',z.outputs[2],cy),size),.5),q.inputs[1])
    im=N('ShaderNodeTexImage'); im.image=bpy.data.images.load(png,check_existing=True); im.image.colorspace_settings.name='Non-Color'; im.extension='CLIP'; L.new(q.outputs[0],im.inputs[0]); front=M_('LESS_THAN' if side>0 else 'GREATER_THAN',z.outputs[1],0.); m=M_('MULTIPLY',im.outputs[0],front)
    bc=b.inputs['Base Color'].links[0].from_socket; mx=N('ShaderNodeMix'); mx.data_type='RGBA'; mx.blend_type='MIX'; lum=N('ShaderNodeRGBToBW'); L.new(bc,lum.inputs[0]); g=M_('MINIMUM',M_('ADD',M_('MULTIPLY',lum.outputs[0],3.2),.50),1.12); tint=N('ShaderNodeMix'); tint.data_type='RGBA'; tint.blend_type='MULTIPLY'; tint.inputs[0].default_value=1; tint.inputs[6].default_value=(*col,1); cb=N('ShaderNodeCombineColor'); [L.new(g,cb.inputs[i]) for i in range(3)]; L.new(cb.outputs[0],tint.inputs[7])
    L.new(m,mx.inputs[0]); L.new(bc,mx.inputs[6]); L.new(tint.outputs[2],mx.inputs[7]); L.new(mx.outputs[2],b.inputs['Base Color'])
    bp=N('ShaderNodeBump'); bp.inputs['Distance'].default_value=.0016; bp.inputs['Strength'].default_value=.9; L.new(m,bp.inputs['Height']); nl=b.inputs['Normal'].links; L.new(nl[0].from_socket,bp.inputs['Normal']) if nl else 0; L.new(bp.outputs[0],b.inputs['Normal'])
class Tower(Full):
    def __init__(s,recipe,fast=False):
        super().__init__(recipe,fast); s.steel=M.metal('steel',(.50,.495,.48),.24,.06,.5,.8,.45); s.coatm=M.cloth('surcoat',GREY,820,(1.35,1.35,1.35),dirty=.30,twill=True,hem=.42,rough=.92,sheen=.3); device(s.coatm,'/tmp/w/at/emblem/tower.png',CHALK,0,1.262,.330); device(s.coatm,'/tmp/w/at/emblem/tower.png',CHALK,0,1.262,.330,-1); s.edge=M.cloth('edge',CHALK,900,dirty=.35,hem=.42); s.green=M.cloth('greenwool',GREEN,620,(1.35,1.3,1.2),dirty=.35,twill=True,hem=.5,rough=.95,sheen=.35); s.wool=s.green
    def surcoat(s):
        """sleeveless, to the knee, split before and behind for riding, belted at the waist"""
        nu,nv=360,230; t=np.arange(nu)/nu*2*np.pi; y=np.linspace(1.462,.560,nv); T,Y=np.meshgrid(t,y); sk=sstep(1.02,.66,Y); wr=noise(np.stack([np.cos(T)*.2,Y*1.1,np.sin(T)*.2],-1).reshape(-1,3)+5,17,4).reshape(T.shape)
        fold=(np.sin(T*8+Y*5+1.1*np.sin(T*3))*.55+np.sin(T*15-Y*7)*.30+np.sin(T*5+2)*.4)*sk; gather=np.sin(T*34+np.sin(T*5)*2+wr*2)*np.exp(-((Y-1.055)/.055)**2); hang=np.sin(T*9+Y*13+wr*3)*np.exp(-((Y-1.17)/.07)**2)
        P=s.tor(T,Y-.030*np.exp(-(ang(T)/.5)**2)*sstep(1.39,1.462,Y),.046+.030*sk); d=np.stack([np.sin(T),0*T,np.cos(T)],-1); P=P+d*(fold*.038+gather*.0028+hang*.0045+wr*.0055)[...,None]
        sl=np.minimum(np.abs(ang(T)),np.abs(ang(T-np.pi))); wid=.012+.115*sstep(.86,.56,Y); o=gridmesh('surcoat',P,s.coatm,wrap=True,flip=True); s.SP=P
        q=np.abs(np.abs(ang(T))-np.pi/2-.02); hole=((q/.62)**2+((Y-1.462)/.165)**2<1); slit=(sl<wid)&(Y<.86); kill=(hole|slit)
        import bmesh; bm=bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table(); kf=kill.ravel(); bmesh.ops.delete(bm,geom=[f for f in bm.faces if any(kf[v.index] for v in f.verts)],context='FACES'); bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context='VERTS'); bm.to_mesh(o.data); bm.free(); m=o.modifiers.new('t','SOLIDIFY'); m.thickness=.0042; m.offset=-1
        S=lambda tt,yy,off=.0:np.stack([bil(y[::-1],P[::-1,:,k],yy,tt%(2*np.pi)) for k in range(3)],-1)+np.stack([np.sin(tt),0*tt,np.cos(tt)],-1)*off
        pr=rrect(.0115,.0062,.0024,base=-.0036)
        for sg in(1,-1):                                                                     # bound armholes
            a=np.linspace(-np.pi/2,np.pi/2,80); tt=sg*(np.pi/2+.02)+.645*np.sin(a); yy=1.459-.172*np.cos(a); p=S(tt,yy); n=np.stack([np.sin(tt),0*tt,np.cos(tt)],-1); sweep(f'sbind_a{sg}',p,n,pr,s.edge)
        for c in(0,np.pi):
            for sg in(1,-1): yy=np.linspace(.870,.562,60); tt=c+sg*(.012+.115*sstep(.86,.56,yy)+.010); sweep(f'sbind_s{c:.0f}{sg}',S(tt,yy),np.stack([np.sin(tt),0*tt,np.cos(tt)],-1),pr,s.edge)
        for c in(np.pi/2,-np.pi/2): tt=np.linspace(c-np.pi/2+.137,c+np.pi/2-.137,150); n=np.stack([np.sin(tt),0*tt,np.cos(tt)],-1); sweep(f'sbind_h{c:.0f}',S(tt,0*tt+.5625),n,pr,s.edge); s.stitch(S(tt,0*tt+.574,.001),n,s.thr,.007,.005,.0006)
        for c in(0,np.pi): tt=np.linspace(c-.92,c+.92,90); n=nrm(np.stack([np.sin(tt),0*tt+.8,np.cos(tt)],-1)); sweep(f'sbind_n{c:.0f}',S(tt,0*tt+1.459),n,pr,s.edge)
    def sbelt(s):
        y=lambda t:1.052+.010*np.cos(t)-.012*np.sin(t); t=np.linspace(.12,2*np.pi+.02,160); p=s.tor(t,y(t),.0535); n=np.stack([np.sin(t),0*t,np.cos(t)],-1); s.strap('belt',p[::4],n[::4],.040,.0048,s.lea2,n=300,tip=False); c=s.tor(np.array([.02]),np.array([y(0)]),.058)[0]; s.buckle(c,A(1,0,0),A(0,0,1.),.040,mat=s.steel,sz=1.6); tt=np.linspace(-.02,-.22,6); q=s.tor(tt,y(tt),.0585); s.strap('belt_t',np.r_[q,[q[-1]+A(-.012,-.035,.006),q[-1]+A(-.013,-.11,.014),q[-1]+A(-.010,-.19,.022)]],np.r_[np.stack([np.sin(tt),0*tt,np.cos(tt)],-1),[A(-.15,.1,1),A(-.15,0,1),A(-.15,0,1)]],.036,.0040,s.lea2)
        j=np.arange(12,156,9); s.rivets(p[j]+n[j]*.0050,n[j],s.rs,1.3,'belt')
    def tallhelm(s):
        """raised from one sheet, keeled, drawn up to a point; the sides come down over the cheeks and neck"""
        cz=.002; a0,b0=.1095,.1355; nu,nv=240,170; t=np.arange(nu)/nu*2*np.pi; v=np.linspace(0,1,nv); y=np.where(v<.42,1.578+(v/.42)*(1.722-1.578),1.722+((v-.42)/.58)*.182); h=np.clip((y-1.722)/.182,0,1); k=np.where(y<=1.722,1.,np.clip(1-h**1.55,0,1)**.80); T,_=np.meshgrid(t,v); Y=np.repeat(y[:,None],nu,1); K=np.repeat(k[:,None],nu,1)
        ea,eb=a0*K,b0*K; low=sstep(1.70,1.60,Y); base=np.stack([np.sin(T)*ea,Y,cz-.004*(Y>1.72)*np.clip((Y-1.722)/.18,0,1)*4+np.cos(T)*eb],-1); hd=s.hd(T,np.minimum(Y,1.74),.0175); rb=np.hypot(base[...,0],base[...,2]-cz); rh=np.hypot(hd[...,0],hd[...,2]-cz); r=np.where(Y<1.735,np.maximum(rb,rh),rb); r=gaussian_filter(r,(5,3),mode=('nearest','wrap')); r=np.where(Y>1.75,rb,r)+.020*sstep(1.625,1.578,Y)*sstep(.2,-.6,np.cos(T))
        keel=.0052*np.exp(-(np.sin(T)*r/.0085)**2)*sstep(1.70,1.74,Y)*np.clip(1.15-h[:,None],0,1); dn=noise(np.stack([np.sin(T)*.12,Y,np.cos(T)*.12],-1).reshape(-1,3),18,3).reshape(T.shape)*.0012; R=r+keel+dn; P=np.stack([np.sin(T)*R,Y+keel*.6*(Y>1.72),base[...,2]*0+cz-.016*np.clip((Y-1.722)/.182,0,1)**1.4+np.cos(T)*R],-1)
        W_,Yc,Yt=.0665,1.668,1.716; inside=lambda x,yy,z:(z>0)&(np.where(yy>Yc,(x/W_)**2+((yy-Yc)/(Yt-Yc))**2,(x/W_)**2)<1)
        o=gridmesh('tallhelm',P,s.steel,wrap=True); import bmesh; bm=bmesh.new(); bm.from_mesh(o.data); kf=inside(P[...,0],P[...,1],P[...,2]).ravel(); bm.verts.ensure_lookup_table(); bmesh.ops.delete(bm,geom=[f for f in bm.faces if sum(kf[q.index] for q in f.verts)>=2],context='FACES'); bmesh.ops.delete(bm,geom=[q for q in bm.verts if not q.link_faces],context='VERTS'); bm.to_mesh(o.data); bm.free(); m=o.modifiers.new('t','SOLIDIFY'); m.thickness=.0026; m.offset=1; s.TH=P
        rr=lambda tt,yy:np.stack([bil(y,P[...,k],yy,tt%(2*np.pi)) for k in range(3)],-1)
        e=np.linspace(0,1,36); a=np.linspace(-np.pi/2,np.pi/2,70); x=np.r_[0*e-W_,W_*np.sin(a)[1:-1],0*e+W_]; yy=np.r_[1.580+e*(Yc-1.580),Yc+(Yt-Yc)*np.cos(a)[1:-1],Yc+(1.580-Yc)*e]; th=np.arcsin(np.clip(x/.115,-1,1))
        for _ in range(12): p=rr(th,yy); th=th+(x-p[:,0])/np.maximum(p[:,2],.05)*.8
        p=rr(th,yy); n=nrm(np.stack([p[:,0]*1.2,0*x+.1*(yy>1.7),p[:,2]],-1)); sweep('hrim',p+n*.0012,n,rrect(.0125,.0052,.0022,base=-.001),s.steel); j=np.arange(5,len(p)-4,7); s.rivets((p+n*.0036+np.stack([np.sign(x)*.0150*(np.abs(x)>W_*.6),.0155*sstep(1.69,1.715,yy),0*x],-1))[j],n[j],s.rb,.95,'hrim')
        q=np.linspace(th[-1],2*np.pi+th[0],170); yb=0*q+1.580; p=rr(q,yb); n=nrm(np.stack([np.sin(q),0*q,np.cos(q)],-1)); sweep('hrim_b',p,n,circ(.0036,12),s.steel)
        tt=np.arange(200)/200*2*np.pi; p=rr(tt,0*tt+1.7345); n=nrm(np.stack([np.sin(tt),0*tt+.18,np.cos(tt)],-1)); sweep('hband',p,n,rrect(.0165,.0030,.0011,base=.0016),s.brass,closed=True); j=np.arange(0,200,10); s.rivets(p[j]+n[j]*.0046,n[j],s.rs,1.1,'hband')
        c=P[-1].mean(0); z=np.linspace(0,1,40); r=.0088*np.sin(np.pi*np.clip(z*.86+.14,0,1))**1.1*(1-z)**.35+.0004; sweep('hflame',np.stack([.0045*np.sin(z*6.5)*z,c[1]-.010+z*.052,c[2]+.004*np.sin(z*5)*z],1),np.tile(A(0,0,1.),(40,1)),np.array([circ(q,18,.8) for q in r]),s.brass)
TALL='gambeson,hauberk,coif,tallhelm,surcoat,sbelt,spaulders,bracers,gloves,sword,legs,boots'
if __name__=='__main__':
    import time; from head import FACE
    a=sys.argv[1:]; sc=reset(); pose(); k=Tower(FACE)
    for p in (TALL if a[2]=='all' else a[2]).split(','): t=time.time(); getattr(k,p)(); print(p,round(time.time()-t,1),flush=True)
    k.flush()
    if 'head' in a: __import__('head').build(2,.15,recipe=FACE,collar=1.50)
    h,st,rt,L=LOOK['day']; world(h,st,rt); [area(*q) for q in L]; W,H=[int(x) for x in os.environ.get('RES','440x600').split('x')]
    for v in a[1].split(','): c=V[v]; camera(c[0],c[1],c[2]); shoot(f'{a[0]}_{v}.jpg',W,H,int(os.environ.get('SPP',8)))
