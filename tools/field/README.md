# Tumbleton landscape and market town

The first battle opens with the town intact. See the [scene status](../../unreal/Strand/TUMBLETON_STATUS.md) and [technical handoff](HANDOFF.md) for the paused checkpoint.

The field uses ten natural models at three levels of detail, a two-level fern, a single-level shrub and twelve town modules. These give 45 baked meshes in `unreal/Strand/Content/StrandData/field_*.smesh`. The Unreal editor imports 35 maps from `Art/Field` and builds fifteen `M_Field*` materials on project startup. The mesh and map generators are independent of the character bake.

The three `T_Quarry_*` maps are [Rock Surface by Amal Kumar](https://polyhaven.com/a/rock_surface) from Poly Haven (CC0). The original 2K JPEG diffuse, DirectX normal and ARM maps correspond to BaseColor, Normal and ORM. Keep these source maps when rebaking. `strand_crossing.py` uses them for the close bridge piers and layers them over the four-metre masonry tile for the spans, distant piers and rubble. `StrandField.cpp` builds the bevels, recessed joints and hanging ivy in metres at startup.

## Rebuild from the repository root

For a complete rebake, first confirm that the [scan source cache](HANDOFF.md#scan-sources) is available. Use Python 3.10 or newer with NumPy, SciPy and Pillow. Run `scans.py` after `models.py` because it replaces the two close rock meshes. The baked files can be used directly without rebaking.

```sh
python tools/field/models.py
python tools/field/town.py
python tools/field/surfaces.py
python tools/field/scans.py
python tools/field/export_glb.py Tumbleton.glb
```

Reopen the editor after changing surface maps. The optional GLB is a metre-scale lineup of 24 highest-detail models with embedded field textures, masonry, roof tiles and town vertex colours for editing in Blender. The runtime uses the baked SMSH files directly. The GLB omits Unreal's procedural weathering, wind, random tint, tide, placement and distance effects.

## Art direction and placement

- At Bell Mound, face inland toward the grove near x = −77 m, z = −256 m. The leaning pine, upright pine and broken snag form a small group above two outcrops. Denser groves follow the rear dunes and outer ridges.
- `Core/StrandGround.cpp` places trunks and stone outcrops and indexes their footprints for movement. Keep large objects outside the muster areas and the bridge corridor. Run the simulation tests with seeds 1 through 4 after changing landmarks.
- `StrandField.cpp` plants grass, gorse, heather and shingle in groups, aligns their bases to the local slope and sets their draw ranges. The small plants and pebbles are decorative.
- `MarketTown` in the same file lays out houses, stalls and stonework on the far bank. The gate at (0, 633) meets the 11 m bridge deck and the keep sits above it at (83, 751). The town is scenery beyond the foot player boundary with no collision or interiors. The existing Gullmarch armies, damaged crossing and tide remain in play.
- `StrandRanges.cpp` builds the distant valley and ridges at startup. These are scenery outside the simulation. `M_FieldRiver` computes fog per pixel to avoid a white veil over the water.
- `models.py` writes the spray mask and bend weight in UV channel 4 of the runtime mesh. Keep each blade's base anchored and its tip flexible. `strand_field.py` applies wind in world space and blends gravel, litter and meadow textures over the tide-aware ground.
