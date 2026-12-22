"""the baked game model, lit as the pictures were"""
from armor2 import *
import glob
a=sys.argv[1:]; s=reset(); pose(); tot=0
from who import source,PEOPLE
want=os.environ.get('G','RiverSword'); want,DROP=(PEOPLE[want].groups,PEOPLE[want].drop) if want in PEOPLE else (want.split(','),())
for g in [g for g in want if os.path.exists(f'/tmp/w/at/game/{source(g)}.npz')]:
    d=dict(np.load(f'/tmp/w/at/game/{source(g)}.npz')); st=np.r_[0,np.cumsum(d['n'])]; ok=[not (DROP and str(d['names'][d['part'][d['f'][a]]]).startswith(DROP)) for a in st[:-1]]; F=[d['f'][st[i]:st[i+1]].tolist() for i in range(len(d['n'])) if ok[i]]; d['uv']=d['uv'][np.repeat(ok,d['n'])]; k=NT('g_'+g)
    if g.endswith('hair'):
        im=k.n('TexImage',image=bpy.data.images.load(f'/tmp/w/at/game/T_{g}_BCA.png')); b=k.n('BsdfPrincipled',i={'Base Color':im.outputs[0],'Roughness':.62,'Alpha':im.outputs[1],'Specular IOR Level':.12}); k.put(k.out.inputs[0],b); mesh('SK_'+g,d['v'],F,d['uv'],k.m).data.normals_split_custom_set_from_vertices(d['hn'].tolist()); continue
    t=lambda n,cs:(lambda x:(setattr(x.image.colorspace_settings,'name',cs),x)[1])(k.n('TexImage',image=bpy.data.images.load(f'/tmp/w/at/game/T_{g}_{n}.png')))
    ao=t('AO','Non-Color'); bc=k.mix(1.,t('BC','sRGB'),k.mix(.45,(1,1,1),ao),'MULTIPLY'); nm=k.n('NormalMap',i={'Color':t('N','Non-Color')}); b=k.n('BsdfPrincipled',i={'Base Color':bc,'Roughness':t('R','Non-Color'),'Metallic':t('M','Non-Color'),'Normal':nm})
    if g=='head': b.inputs['Subsurface Weight'].default_value=1; b.inputs['Subsurface Scale'].default_value=.0022; b.inputs['Subsurface Radius'].default_value=(1,.36,.22)
    k.put(k.out.inputs[0],b); o_=mesh('SK_'+g,d['v'],F,d['uv'],k.m); o_.data.set_sharp_from_angle(angle=math.radians(180 if g in('head','eyes','coif') else 50)); n=int((d['n']-2).sum()); tot+=n; print(g,n)
print('triangles',tot); from head import FACE; [setattr(o,'hide_render',True) for o in bpy.data.objects if o.name=='head' or o.name.startswith('eye_')]
Full(FACE).ground(); h,st,rt,L=LOOK['hero']; world(h,st,rt); [area(*q) for q in L]; strand(); W,H=[int(x) for x in os.environ.get('RES','520x650').split('x')]
for v in a[1].split(','): c=V[v]; camera(c[0],c[1],c[2]); shoot(f'{a[0]}_{v}.jpg',W,H,int(os.environ.get('SPP',16)))
