# Gullmarch Strand art

Original models made with `tools/battlekit` (Blender as a Python module). `manifest.json` lists every file, its detail
levels, clips and textures. Not yet opened in Unreal.

- Units are metres, Y up, facing +Z. Soldiers and dragons stand on the origin.
- Normal maps in `Textures/` are DirectX style. ORM packs occlusion, roughness and metallic.
- The six soldiers share one 17-bone skeleton; each army shares one 4K atlas. Clips play in place.
- `dragon_*_lod1.glb` and `_lod2.glb` use the same skeleton and textures as the full dragon.
- Props carry shade and algae in vertex colour: multiply it into base colour.

Rebuild (Python 3.13, `pip install bpy scikit-image scipy pillow`), from `tools/battlekit`:

    python props.py OUT --hero
    python dragons.py OUT --hero --size 4096 --tris 110000
    python soldiers.py OUT --hero
    python unreal_set.py OUT ../../unreal/Strand/Art
