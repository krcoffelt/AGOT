# read a clip back and compare every joint with the authored motion
from export import *
bad=0
for st,d,n in (('sword','','Attack1'),('sword','','DownB'),('spear','Spear','Attack3'),('spear','Spear','RiseF'),('bow','Bow','Attack2'),('bow','Bow','DeathL')):
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.context.scene.render.fps=30; bpy.ops.import_scene.fbx(filepath=f'out/Clips{d}/A_{n}.fbx',automatic_bone_orientation=False); ao=[o for o in bpy.data.objects if o.type=='ARMATURE'][0]; Rs,Ps=make2(SETS[st],n); e=0; f0=int(ao.animation_data.action.frame_range[0])
    for f in range(0,len(Rs),4):
        bpy.context.scene.frame_set(f0+f); 
        for i,b in enumerate(NAME): e=max(e,np.linalg.norm(np.array((ao.matrix_world@ao.pose.bones[b].matrix).translation)-B(Ps[f][i][None])[0]))
    print('RT',st,n,ao.name,tuple(ao.scale),ao.animation_data.action.frame_range[:],'max error m',round(e,5))
