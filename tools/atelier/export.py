"""Unreal delivery: export.py <outdir> <low|game> [lod ratios...]; centimetres, 30 fps, one FBX per clip."""
from pv import *
import json
def setup():
    reset(); sc=bpy.context.scene; sc.unit_settings.system='METRIC'; sc.unit_settings.scale_length=.01; sc.render.fps=30
    ad=bpy.data.armatures.new('Armature'); ao=bpy.data.objects.new('Armature',ad); sc.collection.objects.link(ao); bpy.context.view_layer.objects.active=ao; ao.select_set(True); bpy.ops.object.mode_set(mode='EDIT'); H=B(POS)*100
    for i,n in enumerate(NAME): e=ad.edit_bones.new(n); e.head=H[i]; e.tail=H[i]+np.array([0,5.,0]); e.roll=0; e.use_deform=True; e.parent=ad.edit_bones[PAR[i]] if PAR[i]>=0 else None
    bpy.ops.object.mode_set(mode='OBJECT'); return sc,ao
M3=np.array([B(A(1.,0,0)),B(A(0,1.,0)),B(A(0,0,1.))]).T                    # game -> blender axes
def key(ao,sc,Rs,Ps):
    from mathutils import Matrix
    act=bpy.data.actions.new('a'); ao.animation_data_create(); ao.animation_data.action=act; sc.frame_start=0; sc.frame_end=len(Rs)-1; rest=[np.array(ao.data.bones[n].matrix_local) for n in NAME]; prev={}
    for f in range(len(Rs)):
        G4=[]
        for i,n in enumerate(NAME):
            g=np.eye(4); g[:3,:3]=M3@Rs[f][i]@M3.T@rest[i][:3,:3]; g[:3,3]=B(Ps[f][i][None])[0]*100; G4.append(g); p=PAR[i]; l=np.linalg.inv(rest[i])@g if p<0 else np.linalg.inv(np.linalg.inv(rest[p])@rest[i])@(np.linalg.inv(G4[p])@g); lo,q,s=Matrix(l.tolist()).decompose(); b=ao.pose.bones[n]; b.rotation_mode='QUATERNION'
            if n in prev and prev[n].dot(q)<0: q.negate()
            prev[n]=q.copy(); b.rotation_quaternion=q; b.keyframe_insert('rotation_quaternion',frame=f)
            if n in('root','pelvis') or f==0: b.location=lo; b.keyframe_insert('location',frame=f)
            elif np.linalg.norm(lo)>.05: raise SystemExit(f'{n} stretches {lo}')
def fbx(path,types,anim): bpy.ops.export_scene.fbx(filepath=path,use_selection=False,object_types=types,global_scale=1.,apply_unit_scale=True,apply_scale_options='FBX_SCALE_NONE',axis_forward='-Z',axis_up='Y',add_leaf_bones=False,primary_bone_axis='Y',secondary_bone_axis='X',bake_anim=anim,bake_anim_use_all_actions=False,bake_anim_use_nla_strips=False,bake_anim_force_startend_keying=True,bake_anim_simplify_factor=0.,mesh_smooth_type='FACE',use_tspace=False,path_mode='STRIP')
def clips(out,lib=None):
    os.makedirs(out,exist_ok=True); meta={}
    lib=LIB if lib is None else lib
    for n in ORDER:
        if n not in lib: continue
        Rs,Ps=make2(lib,n); sc,ao=setup(); key(ao,sc,Rs,Ps); fbx(f'{out}/A_{n}.fbx',{'ARMATURE'},True); c=lib[n]; meta[n]=dict(file=f'A_{n}.fbx',seconds=round((len(Rs)-1)/30,4),frames=len(Rs),loop=bool(c['loop']),contact_seconds=None if c.get('contact') is None else round(c['contact']*(len(Rs)-1)/30,4),metres_per_loop=METRES.get(n)); print(n,len(Rs),flush=True)
    return meta
if __name__=='__main__':
    for k,d in(('sword',''),('spear','Spear'),('bow','Bow')):
        if len(sys.argv)>2 and k not in sys.argv[2:]: continue
        json.dump(clips(f'{sys.argv[1]}/Clips{d}',SETS[k]),open(f'{sys.argv[1]}/clips{d}.json','w'),indent=1)
