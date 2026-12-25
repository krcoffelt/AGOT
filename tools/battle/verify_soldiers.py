"""Verify the crowd and close infantry share the same poses and fitted equipment."""
from pathlib import Path
import struct
import sys

import numpy as np
from bake_unreal import Glb
from verify_close import animation, mesh


def verify_motion(project,key,generated):
    """Check the extra ~60 Hz poses independently of the original art clips."""
    model=Glb(project/'Art'/(key+'.glb'))
    bind=model.get(model.j['skins'][0]['inverseBindMatrices']).reshape(-1,4,4)
    pivots=np.linalg.inv(bind)[:,3,:,None]
    # Spine, left arm and leg, right arm and leg.
    parents=[0,1,2,3, 2,5,6, 0,8,9, 2,11,12, 0,14,15]
    for name,rows in generated.items():
        p=rows[:,:17]
        if name.startswith(('Attack','Bind','Parry','Dodge','Stagger','Heavy')):
            assert np.allclose(p[[0,-1]],generated['Ready'][0,:17],atol=.0002),(key,name,'guard transition')
        # The child and its parent must agree on the world-space pivot,
        # even if the IK goal is beyond the reach of the hand or foot.
        origins=(p@pivots)[...,0]
        attached=(p[:,parents]@pivots[1:])[...,0]
        assert np.max(np.abs(origins[:,1:]-attached))<.00002,(key,name,'joint separation')
        # Compare relative rotations on successive frames. A single frame
        # at full extension used to kick the elbow back by up to 15 degrees.
        rotations=p[...,:3]
        step=rotations[1:]@rotations[:-1].swapaxes(-1,-2)
        change=(step[1:]*step[:-1]).sum((-1,-2))
        assert change.min()>1.+2.*np.cos(np.deg2rad(7.)),(key,name,'joint snap')
        assert np.abs(np.diff(origins[:,0,1],2)).max()<.013,(key,name,'hip bounce')
        feet=origins[:,[10,16]]
        foot=p[:,[10,16]]
        low=feet[:,:,1]-.095*foot[:,:,1,1]+np.minimum(-.067*foot[:,:,1,2],.178*foot[:,:,1,2])
        assert low.min()>-.004,(key,name,'foot below floor')
        if name.startswith('Rise'):
            # Once the knees extend, both boots must stay on their marks.
            assert np.abs(feet[round(.65*(len(feet)-1)):]-feet[-1]).max()<.001,(key,name,'sliding boots')


def verify(project):
    root=project/'Content/StrandData'
    for army in ('wardens','levy'):
        for kind in ('archer','spearman','swordsman'):
            key=army+'_'+kind
            base,source=animation(root/(key+'.sanim'))
            header,poses=animation(root/(key+'_combat.sanim'))
            assert header.startswith(base) and np.array_equal(source,poses[:len(source),:17]),key
            clips={k.rstrip(b'\0').decode():poses[i:j+1]
                   for k,i,j,s in struct.iter_unpack('<16sIIf',header)}
            originals={k.rstrip(b'\0').decode() for k,*_ in struct.iter_unpack('<16sIIf',base)}
            verify_motion(project,key,{k:v for k,v in clips.items() if k not in originals})
            for name in ('Travel','Charge','March','Ready','Back','StrafeL','StrafeR','Dodge'):
                assert np.allclose(clips[name][0],clips[name][-1],atol=.0002),(key,name)
            for side in 'BF':
                assert np.allclose(clips['Down'+side][-1],clips['Rise'+side][0],atol=.0002)
                assert np.allclose(clips['Rise'+side][-1],clips['Ready'][0],atol=.0002)
            for side in [d+manner for d in 'BFLR' for manner in ('','2','3')]:
                resting = clips['Death'+side][-1]
                height = resting[0] @ [0,1,0,1]
                assert .12 < height[1] < .26, (key,side,height)
            for name,stride,axis,duty in [('Travel',1.5225,2,.53),('Charge',2.73,2,.305),
                                          ('March',.68,2,.52),('Back',-.68,2,.52),
                                          ('StrafeL',.52,0,.52),('StrafeR',-.52,0,.52)]:
                for joint,sign in ((10,1),(16,-1)):
                    foot=clips[name][:,joint]
                    phase=(np.linspace(0.,1.,len(foot))+.5*(sign<0))%1.
                    ankle=foot @ [.12*sign,.095,-.02,1.]
                    low=ankle[:,1]-.095*foot[:,1,1]+np.minimum(-.067*foot[:,1,2],.178*foot[:,1,2])
                    planted=phase<duty
                    assert abs(low[planted]).max()<.001 and low.max()>.06, (key,name,joint)
                    assert np.ptp((ankle[:,axis]+phase*stride)[planted])<.001, (key,name,joint)
            for n in ('1','2','3','5','6','7','8','9','10'):
                hit,check=clips['Attack'+n],clips['Bind'+n]
                assert not np.allclose(hit,check),key
            guards=[clips['Parry'+n][round(.45*(len(clips['Parry'+n])-1))] for n in '1234']
            for i in range(4):
                for j in range(i):
                    assert not np.allclose(guards[i],guards[j],atol=.03),(key,'parry',i+1,j+1)
            assert all(prefix+d in clips for prefix in ('Stagger','Heavy') for d in 'BFLR')
            assert np.allclose(np.linalg.det(poses[:,:17,:,:3]),1.,atol=.001)
            if kind=='archer':
                assert poses.shape[1]==19
                arrow=clips['Attack'][:,18,:,:3]
                assert np.linalg.norm(arrow[round(len(arrow)*.56)])>1.
                assert np.linalg.norm(arrow[round(len(arrow)*.70)])==0
            def part(name):
                return mesh(root/(key+'_'+name+'.smesh'),64 if name.startswith('portraits') else poses.shape[1])
            _,coat=part('coat')
            if kind!='archer':
                _,tunic=part('tunic')
                for variant in range(4):
                    mounts,board=part('board'+str(variant))
                    assert mounts=={6} and tunic+board==coat, (key,variant)
            joints,kit=part('kit')
            assert {6,7,12,13}<=joints
            sizes=[]
            for i in range(3):
                active,head=part('portraits'+str(i))
                assert {4,*range(19,40)} <= active and len(active & set(range(40,64)))>=8, (key,i,active)
                active,suit=part('armour'+str(i))
                assert 4 in active
                sizes.append(coat+kit+head+suit)
            print(f'{key}   {min(sizes):,} to {max(sizes):,} triangles, {len(clips)} clips')


if __name__=='__main__':
    verify(Path(sys.argv[1] if len(sys.argv)>1 else 'unreal/Strand'))

