from base import *; from scene import *
who,out=sys.argv[1:3]; reset(); T=f'/tmp/w/at/out/crowd/T_Crowd_{who}_'
k=NT('cr'); f=lambda n,cs:(lambda x:(setattr(x.image.colorspace_settings,'name',cs),x)[1])(k.n('TexImage',image=bpy.data.images.load(T+n+'.png'))); o=k.n('SeparateColor',f('ORM','Non-Color')); b=k.n('BsdfPrincipled',i={'Base Color':f('BaseColor','sRGB'),'Roughness':o.outputs[1],'Metallic':o.outputs[2]}); k.put(k.out.inputs[0],b)
for i in range(4):
    q=set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=f'/tmp/w/at/out/crowd/SK_Crowd_{who}_LOD{i}.fbx')
    for x in [x for x in bpy.data.objects if x not in q]:
        if x.type=='ARMATURE': e=bpy.data.objects.new('e',None); bpy.context.scene.collection.objects.link(e); x.parent=e; e.location=((i%4)*1.25-1.9,0,0); e.rotation_euler=(0,0,.5)
        else: x.data.materials.clear(); x.data.materials.append(k.m)
world('sunset.exr',.8,2.2); area((-2.4,-3.2,3),(0,0,1),.5,330,(1,.9,.75)); camera((0,-7,1.35),(0,0,.92),50); shoot(out,1400,560,8)
