# The horse

A public domain (CC0) sculpted horse by Lyndon Daniels, "Realtime Ranchers", from
https://opengameart.org/content/realtime-ranchers-3d-model-pack. `source/horse_ld.npz` holds its mesh.
The skeleton, skin weights and every move are ours.

- `rig.py`: joints and the leg solver. `moves.py`: the moves. `hair.py`: weights for mane and tail.
- `skin.py OUT.npz`: meshes and weights, needs Blender's Python module (`pip install bpy`).
- `check.py SKIN.npz`: planted hooves must not slide or sink, loops must close, joints must not jump.
- `show.py`: pictures of any move.
