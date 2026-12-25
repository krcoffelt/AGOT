"""Render the delivered files themselves: film.py <outdir> <lod> <frames a:b:s> <scene>"""
from armor2 import *
import glob,json
from mathutils import Matrix
OUT='/tmp/w/at/out'; MET=json.load(open(OUT+'/clips.json'))
def body(lod,tag,tint=None,who='WardenSword'):
    before=set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=f'{OUT}/SK_{who}_LOD{lod}.fbx'); new=[o for o in bpy.data.objects if o not in before]; ao=[o for o in new if o.type=='ARMATURE'][0]; me=[o for o in new if o.type=='MESH'][0]
    for i,sl in enumerate(me.material_slots):
        g=sl.material.name.split('MI_')[1].split('.')[0]; k=NT(tag+g); f=lambda n:f'/tmp/w/at/game/T_{g}_{n}.png'
        if g.endswith('hair'):
            im=k.n('TexImage',image=bpy.data.images.load(f('BCA'),check_existing=True)); b=k.n('BsdfPrincipled',i={'Base Color':im.outputs[0],'Roughness':.62,'Alpha':im.outputs[1],'Specular IOR Level':.12})
        elif all(os.path.exists(f(n)) for n in('N','AO','BC','R','M')):
            t=lambda n,cs:(lambda x:(setattr(x.image.colorspace_settings,'name',cs),x)[1])(k.n('TexImage',image=bpy.data.images.load(f(n),check_existing=True))); bc=k.mix(1.,t('BC','sRGB'),k.mix(.6,(1,1,1),t('AO','Non-Color')),'MULTIPLY')
            if tint and g in tint: bc_=bc; h=k.n('HueSaturation',i={'Hue':tint[g][0],'Saturation':tint[g][1],'Value':tint[g][2],'Color':bc}); sr=k.n('SeparateColor',bc_); mk=k.step(1.02,1.18,k.math('DIVIDE',sr.outputs[1],k.math('ADD',sr.outputs[0],.0005))); bc=k.mix(mk,bc_,h)
            b=k.n('BsdfPrincipled',i={'Base Color':bc,'Roughness':t('R','Non-Color'),'Metallic':t('M','Non-Color'),'Normal':k.n('NormalMap',i={'Color':t('N','Non-Color')})})
            if g.endswith('head'): b.inputs['Subsurface Weight'].default_value=1; b.inputs['Subsurface Scale'].default_value=.0022; b.inputs['Subsurface Radius'].default_value=(1,.36,.22)
            if g.endswith('eyes'): b.inputs['Roughness'].default_value=.05; [k.t.links.remove(l) for l in list(b.inputs['Roughness'].links)]
        else: b=k.n('BsdfPrincipled',i={'Base Color':(.3,.3,.3,1),'Roughness':.6}); print('no maps',g)
        k.put(k.out.inputs[0],b); sl.material=k.m
    return ao,me
CL={}
def poses(n):
    """sample a delivered clip bone by bone"""
    if n not in CL:
        before=set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=f'{OUT}/Clips/A_{n}.fbx'); new=[o for o in bpy.data.objects if o not in before]; ao=[o for o in new if o.type=='ARMATURE'][0]; sc=bpy.context.scene; CL[n]=[]
        for f in range(MET[n]['frames']): sc.frame_set(f+1); CL[n].append({b.name:((b.parent.matrix.inverted()@b.matrix) if b.parent else ao.matrix_world.normalized()@b.matrix) for b in ao.pose.bones})
        [bpy.data.objects.remove(o) for o in new]
    return CL[n]
class Actor:
    def __init__(s,lod,tag,pos,yaw,seq,tint=None,who='WardenSword'):
        s.ao,s.me=body(lod,tag,tint,who); s.seq=[]; t=0; s.pos=pos; s.base=s.ao.matrix_world.copy(); s.yaw=yaw
        for it in seq: n,hold=(it if isinstance(it,tuple) else (it,0)); s.seq.append((t,n,MET[n]['frames']-1)); t+=MET[n]['frames']-1+hold
        s.len=t; s.ao.animation_data_create()
        for t0,n,last in s.seq:
            for k,ps in enumerate(poses(n)):
                for b,rel in ps.items():
                    pb=s.ao.pose.bones[b]; r=pb.bone.matrix_local if not pb.parent else pb.parent.bone.matrix_local.inverted()@pb.bone.matrix_local; lo,q,_=(r.inverted()@(rel if pb.parent else r)).decompose(); old=pb.rotation_quaternion; q=-q if old.dot(q)<0 else q; pb.rotation_mode='QUATERNION'; pb.location=lo; pb.rotation_quaternion=q; pb.keyframe_insert('rotation_quaternion',frame=t0+k)
                    if b in('pelvis','root'): pb.keyframe_insert('location',frame=t0+k)
def duel():
    a=[('Ready',0),'Attack1','Parry2','Attack2',('Dodge',5+2),'Attack3','Attack1',('Ready',0)]; b=[('Ready',0),'Parry1','Attack2','Parry2',('Attack3',11),('StaggerB',6),('DeathB',99)]
    return [Actor(LOD,'a_',A(0,0,-.88),0,a),Actor(LOD,'b_',A(0,0,.88),180,b,dict(arm2=(.085,1.0,.95)),'LevySword')]
if __name__=='__main__':
    od,LOD,fr,scn=sys.argv[1],int(sys.argv[2]),sys.argv[3],sys.argv[4]; os.makedirs(od,exist_ok=True); s=reset(); s.render.fps=30; from head import FACE; pose(); Full(FACE).ground(); acts=duel(); hs,st,rt_,L=LOOK['day']; world(hs,st,rt_); [area(A(*q[0])*1.7,q[1],q[2]*1.8,q[3]*3.2,q[4]) for q in L]; strand()
    # the floor starts level under the hero only: rest the ground a touch lower for two pairs of feet
    for o in bpy.data.objects:
        if o.name.startswith(('mud','ground')): o.location.z-=.02
    from mathutils import Euler
    for x in acts: e=bpy.data.objects.new('mover',None); s.collection.objects.link(e); e.location=B(x.pos[None])[0]; e.rotation_euler=Euler((0,0,math.radians(x.yaw))); x.ao.parent=e
    W,H=[int(q) for q in os.environ.get('RES','960x540').split('x')]; s.render.use_motion_blur=bool(int(os.environ.get('MB','1'))); s.render.motion_blur_shutter=.4; s.render.use_persistent_data=False
    f0,f1,fs=[int(q) for q in fr.split(':')]
    for f in range(f0,f1,fs):
        p=f'{od}/{f:04d}.jpg'
        if os.path.exists(p): continue
        s.frame_set(f)
        u=(f-36)/200; an=math.radians(-78+34*u); r=4.4-.5*math.sin(math.pi*min(u,1)); camera(B(A(math.sin(an)*r,1.25+.1*u,math.cos(an)*r)[None])[0],B(A(0,.95,.0)[None])[0],38); shoot(p,W,H,int(os.environ.get('SPP',10)))
