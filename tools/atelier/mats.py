from scene import *
def _P(k): return k.n('TexCoord').outputs['Object']
def _uv(k,s): x=k.n('Mapping',i={'Vector':k.n('UVMap').outputs[0]}); x.inputs['Scale'].default_value=(s,s,s) if not isinstance(s,tuple) else s; return x.outputs[0]
def _cav(k,d=.006): return k.math('SUBTRACT',1.,k.n('AmbientOcclusion',i={'Distance':d},samples=6).outputs['AO'])
def _edge(k,r=.0012):
    """1 on worn convex edges"""
    b=k.n('Bevel',i={'Radius':r},samples=6).outputs[0]; g=k.n('NewGeometry').outputs['Normal']; x=k.n('VectorMath',b,g,operation='DOT_PRODUCT').outputs['Value']; return k.step(.004,.10,k.math('SUBTRACT',1.,x))
def metal(name,base=(.42,.41,.39),rough=.30,rust=.35,dent=1.,scratch=1.,grime=.8,hammer=0.):
    k=NT(name); P=_P(k); cav=_cav(k); ed=_edge(k); big=k.noise(16,6,.62,P); mid=k.noise(75,6,.65,P); fine=k.noise(600,4,.6,P)
    def scr(rot,sc,w):
        m=k.n('Mapping',i={'Vector':P}); m.inputs['Rotation'].default_value=rot; m.inputs['Scale'].default_value=(sc,sc*.035,sc); x=k.n('TexNoise',i={'Vector':m,'Scale':1.,'Detail':2,'Roughness':.5}).outputs[0]; return k.step(w,0.,k.math('ABSOLUTE',k.math('SUBTRACT',x,.5)))
    s1=scr((.4,.7,.3),420,.012); s2=scr((-.6,.2,1.2),300,.009); s3=scr((1.2,-.5,-.6),500,.010); sc=k.math('MULTIPLY',k.math('MAXIMUM',s1,k.math('MAXIMUM',s2,s3)),k.step(.40,.62,k.noise(38,4,.6,P)))
    ru=k.math('MULTIPLY',k.math('ADD',k.step(.52,.70,k.math('ADD',k.math('MULTIPLY',mid,.6),k.math('MULTIPLY',big,.45))),k.math('MULTIPLY',k.step(.15,.65,cav),.7)),rust,clamp=True); ru=k.math('MULTIPLY',ru,k.math('SUBTRACT',1.,k.math('MULTIPLY',ed,.8)))
    gr=k.math('MULTIPLY',k.math('ADD',k.step(.18,.75,cav),k.math('MULTIPLY',k.math('MULTIPLY',k.step(.48,.72,big),k.step(.35,.65,mid)),.38)),grime,clamp=True)
    c=k.mix(k.step(.25,.75,k.math('ADD',k.math('MULTIPLY',mid,.5),k.math('MULTIPLY',fine,.5))),tuple(x*.72 for x in base),tuple(x*1.08 for x in base)); c=k.mix(k.math('MULTIPLY',ed,.7),c,tuple(min(1,x*1.7) for x in base)); c=k.mix(k.math('MULTIPLY',sc,.35),c,tuple(min(1,x*1.5) for x in base)); rc=k.mix(k.step(.35,.65,fine),(.075,.030,.013),(.20,.080,.028)); c=k.mix(ru,c,rc); c=k.mix(k.math('MULTIPLY',gr,.75),c,(.022,.017,.012))
    met=k.math('SUBTRACT',1.,k.math('MAXIMUM',k.math('MULTIPLY',ru,.92),k.math('MULTIPLY',gr,.55)))
    ro=k.math('ADD',k.math('ADD',rough,k.math('MULTIPLY',k.math('SUBTRACT',mid,.5),.55)),k.math('ADD',k.math('MULTIPLY',ru,.45),k.math('MULTIPLY',gr,.30)),clamp=True); ro=k.math('SUBTRACT',ro,k.math('MULTIPLY',ed,.10)); ro=k.math('MAXIMUM',ro,.14)
    h=k.math('ADD',k.math('MULTIPLY',big,1.0*dent),k.math('MULTIPLY',mid,.09)); 
    if hammer: v=k.n('TexVoronoi',i={'Vector':P,'Scale':95.,'Smoothness':.6},feature='SMOOTH_F1').outputs['Distance']; h=k.math('ADD',h,k.math('MULTIPLY',v,hammer))
    nb=k.bump(h,.0030,.8); nb=k.bump(k.math('SUBTRACT',k.math('MULTIPLY',k.math('MULTIPLY',ru,fine),.55),k.math('MULTIPLY',sc,scratch)),.00012,.9,nb)
    b=k.n('BsdfPrincipled',i={'Base Color':c,'Metallic':met,'Roughness':ro,'Normal':nb,'Anisotropic':.25}); k.put(k.out.inputs[0],b); return k.m
def ring_mat():
    """mail: cheap, varied ring by ring"""
    k=NT('mail'); r=k.n('ObjectInfo').outputs['Random']; P=_P(k); big=k.noise(9,5,.65,P); w=k.n('NewGeometry').outputs['Position']; wb=k.n('TexNoise',i={'Vector':w,'Scale':14,'Detail':5,'Roughness':.65}).outputs[0]; ru=k.math('MULTIPLY',k.step(.48,.66,k.math('ADD',k.math('MULTIPLY',wb,.8),k.math('MULTIPLY',r,.16))),.75); cav=k.step(.35,.95,_cav(k,.004)); c=k.mix(r,(.24,.235,.225),(.50,.49,.47)); c=k.mix(ru,c,(.12,.052,.022)); c=k.mix(k.math('MULTIPLY',cav,.7),c,(.02,.015,.011))
    b=k.n('BsdfPrincipled',i={'Base Color':c,'Metallic':k.math('SUBTRACT',1.,k.math('MULTIPLY',ru,.75)),'Roughness':k.math('ADD',.27,k.math('ADD',k.math('MULTIPLY',ru,.4),k.math('MULTIPLY',r,.12)))}); k.put(k.out.inputs[0],b); return k.m
def leather(name,base=(.085,.040,.018),worn=(.26,.145,.07),wear=.8,rough=.50,grain=1.):
    k=NT(name); P=_P(k); cav=_cav(k,.005); ed=_edge(k,.0018); big=k.noise(13,6,.65,P); mid=k.noise(90,5,.6,P); v=k.n('TexVoronoi',i={'Vector':P,'Scale':780.},feature='DISTANCE_TO_EDGE').outputs['Distance']; gr=k.step(0,.16,v); cr=k.n('TexVoronoi',i={'Vector':k.n('VectorMath',P,k.n('VectorMath',k.n('TexNoise',i={'Vector':P,'Scale':60,'Detail':4}).outputs[1],(.02,.02,.02),operation='MULTIPLY').outputs[0]).outputs[0],'Scale':130.},feature='DISTANCE_TO_EDGE').outputs['Distance']; cr=k.math('MULTIPLY',k.math('MULTIPLY',k.step(.022,.0,cr),k.step(.50,.66,big)),.45)
    c=k.mix(k.step(.3,.7,big),tuple(x*.55 for x in base),tuple(x*1.25 for x in base)); we=k.math('MULTIPLY',k.math('MAXIMUM',ed,k.math('MULTIPLY',k.step(.56,.72,k.math('ADD',k.math('MULTIPLY',mid,.45),k.math('MULTIPLY',big,.6))),.65)),wear); c=k.mix(we,c,worn); c=k.mix(cr,c,tuple(x*.3 for x in base)); c=k.mix(k.math('MULTIPLY',k.step(.2,.8,cav),.85),c,(.012,.008,.005))
    h=k.math('ADD',k.math('MULTIPLY',gr,.35*grain),k.math('SUBTRACT',k.math('MULTIPLY',mid,.8),k.math('MULTIPLY',cr,1.3))); nb=k.bump(big,.004,.5); nb=k.bump(h,.00035,.9,nb); ro=k.math('ADD',k.math('ADD',rough,k.math('MULTIPLY',k.math('SUBTRACT',mid,.5),.4)),k.math('MULTIPLY',we,.12))
    b=k.n('BsdfPrincipled',i={'Base Color':c,'Roughness':ro,'Normal':nb,'IOR':1.48,'Sheen Weight':.05}); k.put(k.out.inputs[0],b); return k.m
def cloth(name,base,scale=1000.,fade=(1.5,1.45,1.35),dirt=(.055,.038,.025),dirty=.6,twill=False,hem=None,cuts=0.,rough=.86,sheen=.25,wear=None,wearc=(.35,.31,.24)):
    """woven cloth; uv is in metres. scale = threads per metre"""
    k=NT(name); uv=k.n('SeparateXYZ',k.n('UVMap').outputs[0]); P=_P(k); wob=k.math('MULTIPLY',k.noise(170,3,.5,P),1.2); u=k.math('ADD',k.math('MULTIPLY',uv.outputs[0],scale),wob); v=k.math('ADD',k.math('MULTIPLY',uv.outputs[1],scale),k.math('MULTIPLY',wob,-.8)); pi=math.pi
    fu,fv=k.math('FLOOR',u),k.math('FLOOR',v); ch=k.math('FLOORED_MODULO',k.math('ADD',fu,fv),4. if twill else 2.); over=k.math('LESS_THAN',ch,1.9 if twill else .5); a=k.math('ABSOLUTE',k.math('SINE',k.math('MULTIPLY',u,pi))); b_=k.math('ABSOLUTE',k.math('SINE',k.math('MULTIPLY',v,pi))); hu=k.math('MULTIPLY',k.math('POWER',a,.6),k.math('ADD',.45,k.math('MULTIPLY',b_,.55))); hv=k.math('MULTIPLY',k.math('POWER',b_,.6),k.math('ADD',.45,k.math('MULTIPLY',a,.55))); wv=k.t.nodes.new('ShaderNodeMix'); k.put(wv.inputs[0],over); k.put(wv.inputs[2],hv); k.put(wv.inputs[3],hu); wv=wv.outputs[0]
    thr=k.n('TexWhiteNoise',k.n('CombineXYZ',fu,k.math('MULTIPLY',over,7.)),noise_dimensions='3D').outputs[0]; thr2=k.n('TexWhiteNoise',k.n('CombineXYZ',fv,k.math('MULTIPLY',over,3.)),noise_dimensions='3D').outputs[0]; big=k.noise(7,7,.66,P); mid=k.noise(48,6,.65,P); cav=_cav(k,.012); ed=_edge(k,.004)
    c=k.mix(k.math('MULTIPLY',k.math('ADD',thr,thr2),.5),tuple(x*.72 for x in base),tuple(min(1,x*1.28) for x in base)); c=k.mix(k.math('SUBTRACT',1.,wv),c,k.mix(1.,c,(.42,.42,.42),'MULTIPLY')); c=k.mix(k.math('MULTIPLY',k.step(.42,.7,big),.55),c,k.mix(1.,c,fade,'MULTIPLY')); c=k.mix(k.math('MULTIPLY',ed,.35),c,k.mix(1.,c,fade,'MULTIPLY'))
    if cuts:
        cm=0
        for rot,sc_ in(((.2,.1,.7),26.),((.1,-.3,-.9),19.)):
            m=k.n('Mapping',i={'Vector':P}); m.inputs['Rotation'].default_value=rot; m.inputs['Scale'].default_value=(sc_*.05,sc_,sc_); q=k.math('ABSOLUTE',k.math('SUBTRACT',k.n('TexNoise',i={'Vector':m,'Scale':1.,'Detail':0.}).outputs[0],.5)); q=k.math('MULTIPLY',k.step(.006,.001,k.math('ADD',q,k.math('MULTIPLY',k.math('SUBTRACT',mid,.5),.003))),k.step(.56,.62,k.noise(11,2,.5,P))); cm=q if cm==0 else k.math('MAXIMUM',cm,q)
        fr=k.step(.02,.5,cm); c=k.mix(k.math('MULTIPLY',fr,cuts),c,(.17,.155,.12)); c=k.mix(k.math('MULTIPLY',k.step(.6,.95,cm),cuts),c,(.012,.010,.008))
    if wear is not None: w=k.math('MULTIPLY',k.math('MAXIMUM',ed,k.math('MULTIPLY',k.step(.60,.68,mid),k.step(.45,.62,big))),wear); c=k.mix(w,c,wearc)
    d=k.math('MULTIPLY',k.math('ADD',k.step(.46,.74,k.math('ADD',k.math('MULTIPLY',big,.65),k.math('MULTIPLY',mid,.38))),k.math('MULTIPLY',k.step(.06,.55,cav),1.)),dirty,clamp=True)
    if hem is not None: z=k.n('SeparateXYZ',P).outputs[2]; d=k.math('MAXIMUM',d,k.math('MULTIPLY',k.step(hem+.28,hem,k.math('ADD',z,k.math('MULTIPLY',k.math('SUBTRACT',mid,.5),.45))),.9))
    c=k.mix(d,c,dirt); nb=k.bump(mid,.0016,.45); nb=k.bump(k.math('ADD',wv,k.math('MULTIPLY',k.noise(1500,2,.5,P),.35)),.55/scale,.8,nb)
    b=k.n('BsdfPrincipled',i={'Base Color':c,'Roughness':rough,'Normal':nb,'Sheen Weight':sheen,'Sheen Roughness':.4,'Sheen Tint':(.8,.8,.8),'Specular IOR Level':.25}); k.put(k.out.inputs[0],b); return k.m
def thread(name,col): k=NT(name); P=_P(k); b=k.n('BsdfPrincipled',i={'Base Color':k.mix(k.noise(800,3,.6,P),tuple(x*.45 for x in col),col),'Roughness':.8,'Sheen Weight':.3}); k.put(k.out.inputs[0],b); return k.m
