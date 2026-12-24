# The horse

Our own model, made from scratch: no downloaded mesh, picture or animation.

- `sculpt.py`: the horse as anatomy. Profiles for trunk, neck, head and legs, with muscles, bones and tendons on top.
- `skin.py OUT.npz`: remeshes it, unwraps it and weights it to the skeleton. Needs Blender's Python module (`pip install bpy`).
- `rig.py`: joints and the leg solver. `moves.py`: every move.
- `hair.py`: grows mane, forelock and tail. `coat.py`: paints the coats, relief and eyes.
- `tack.py`: saddle, bridle and armor.
- `check.py SKIN.npz`: planted hooves must not slide or sink, loops must close, joints must not jump.
- `show.py`: pictures of any move. `film.py`: a short film of the gaits.
