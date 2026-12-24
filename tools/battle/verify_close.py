"""Check the runtime first-person equipment, skin weights and hand motion.

Run python tools/battle/verify_close.py [unreal/Strand] after bake_unreal.py.
"""
from pathlib import Path
import struct
import sys
import numpy as np


def animation(path):
    raw = path.read_bytes()
    magic, joints, clips, frames = struct.unpack_from('<4sIII', raw)
    assert magic == b'SANM'
    end = 16 + 28*clips
    data = np.frombuffer(raw, '<f4', offset=end).reshape(frames, joints, 3, 4)
    assert np.isfinite(data).all(), path
    return raw[16:end], data


def mesh(path, joints):
    raw = path.read_bytes()
    magic, n, count = struct.unpack_from('<4sII', raw)
    assert magic == b'SMSH' and count%3 == 0
    assert len(raw) == 12 + n*68 + count*4
    v = np.frombuffer(raw, '<f4', offset=12, count=n*17).reshape(n, 17)
    f = np.frombuffer(raw, '<u4', offset=12+n*68)
    assert f.max() < n and np.isfinite(v).all(), path
    assert np.all((0 <= v[:,6:8]) & (v[:,6:8] <= 1)), path
    ids, weights = v[:,8:12], v[:,12:16]
    assert np.allclose(ids, ids.round()) and ids.max() < joints and ids.min() >= 0, path
    assert weights.min() >= 0 and np.allclose(weights.sum(1), 1., atol=.0001), path
    return set(ids[weights > 0].astype(int)), count//3


def verify(project):
    folder = project/'Content/StrandData'
    for side in ('wardens','levy'):
        for role in ('archer','spearman','swordsman'):
            key = side+'_'+role
            src, body = animation(folder/(key+'.sanim'))
            clips, detail = animation(folder/(key+'_close.sanim'))
            assert clips == src and len(body) == len(detail), key
            # 62 visible joints plus 30 alternate loaded finger transforms.
            assert detail.shape[1] == 92, key
            count = 62
            active, arms = mesh(folder/(key+'_arms.smesh'), count)
            gear, weapon = mesh(folder/(key+'_weapon.smesh'), count)
            assert set(range(32,62)) <= active
            for name, start, end, seconds in struct.iter_unpack('<16sIIf', clips):
                name = name.rstrip(b'\0').decode()
                assert seconds > 0
                fingers = detail[start:end+1,32:92,:,:3]
                assert np.allclose(np.linalg.det(fingers),1,atol=.0001), key
                if name in ('Idle','Walk','Run'):
                    assert np.allclose(fingers[0],fingers[-1],atol=.0001), (key,name)
                if name == 'Attack':
                    # Compare each distal joint to its middle joint, eliminating
                    # apparent motion that came from the wrist or weapon.
                    relative = fingers[:,1::3].transpose(0,1,3,2) @ fingers[:,2::3]
                    loose, tight = np.split(relative, 2, axis=1)
                    # Every digit, including the offhand thumb, must change
                    # under load at the same frame independent of wrist motion.
                    assert np.all(np.abs(tight-loose).max(axis=(0,2,3)) > .005), key
                    pressure = np.sin(np.linspace(0, np.pi, len(loose)))[:,None,None,None]
                    action = loose + pressure*(tight-loose)
                    assert np.all(np.ptp(action, axis=0).max(axis=(1,2)) > .001), key
                    assert np.linalg.det(.5*(fingers[:,:30]+fingers[:,30:])).min() > .94, key
            print(f'{key}: {arms+weapon:,} triangles, {count} joints, {len(detail)} rows')
    for side in ('pale','rust'):
        active,_ = mesh(folder/f'dragon_{side}_reins.smesh',54)
        assert active == set(range(54))
    for key,first in [('left',32),('right',47)]:
        _,pull = animation(folder/f'rider_{key}.sanim')
        active,_ = mesh(folder/f'rider_{key}.smesh',pull.shape[1])
        assert set(range(first,first+15)) <= active
        assert len(pull)==17 and not np.allclose(pull[0],pull[-1])
    print('Both rein chains and rider grips passed.')


if __name__ == '__main__':
    verify(Path(sys.argv[1] if len(sys.argv)>1 else 'unreal/Strand'))
