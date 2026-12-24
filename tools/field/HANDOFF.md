# Tumbleton technical handoff

**Paused 21 December 2026.** See the [scene status and captures](../../unreal/Strand/TUMBLETON_STATUS.md) for the intended appearance and the [field README](README.md) for the bake order. This checkpoint lives in the working directory on `claude/project-thread-j2ohdw` at base `d075a04`. It has no checkpoint commit. Some files are untracked and the shared checkout has unrelated changes. A fresh checkout at that hash will lack this work.

## Files to preserve

| Location from repository root | Role |
| --- | --- |
| `unreal/Strand/Source/Strand/Core/StrandGround.cpp` and `.h` | Far bank, foothills, landmarks and grid for trunk and rock collision. The new plant kinds were appended to the enum. |
| `unreal/Strand/Source/Strand/StrandField.cpp` and `.h` | Market layout, instancing, draw ranges, vegetation, lighting and post-process settings. |
| `unreal/Strand/Source/Strand/StrandRanges.cpp` and `.h` | Outer terrain, twenty-two summit definitions and the new instanced ridge forest. |
| `unreal/Strand/Content/Python/strand_field.py` | Material generation and texture imports. The footpath formula here and in `StrandField.cpp` must stay aligned. |
| `unreal/Strand/Art/Field/` and `unreal/Strand/Content/StrandData/field_*.smesh` | 32 source maps and 45 baked runtime meshes. Preserve both directories. |
| `tools/field/` | Python model, surface, scan and GLB tools. |
| `outputs/Tumbleton/Detail/` | Latest editable kit and checkpoint images. Earlier exports remain in the parent folder. |

Shared integration points are `StrandBattle.cpp` for field initialization and materials, `Core/StrandSim.cpp` for height and collision hooks, and `Content/Python/init_unreal.py` for the field material builder. Review individual changes against [TEAM.md](../../unreal/Strand/TEAM.md). Avoid replacing entire shared files from the test copy.

## Local-only dependencies

- `.shots/ridgecheck/` is a **temporary copy** with a fixed camera sequence and hidden HUD. Its current `build.log`, `renderimport.log` and `game.log` cover the last editor build, material import and interrupted capture. The final render process was stopped. The screenshot directory mixes multiple runs. Only frames 004 and 008 came from the run with distant conifers. Those are preserved as `Town-checkpoint.png` and `Gate-checkpoint.png`.
- The previous complete run is in `.shots/ridgecheck/game-backup-2026.12.22-03.14.17.log`. Its 36-second interval averaged 45.6 fps at 1920×1080 with screenshot overhead. This is a warning to profile, not a release benchmark. The 60 fps target at 2560×1440 remains unverified.
- `.shots/detail_blender.log` records the 24-mesh Blender import. `.shots/sim_river.log`, `.shots/sim_river_5.log` and `.shots/sim_river_7.log` are the earlier simulation results. The compiled test executable predates the latest source changes.
- `.shots/haven/` holds source data required by `scans.py`. Keep it through the next bake. `.shots/field-libs/` holds local SciPy and Pillow packages used with Blender 5.3's bundled Python. These caches are outside the portable kit. There is no automated fetch step.

## Scan sources

The following [Poly Haven CC0 assets](https://polyhaven.com/license) supply mesh or texture data. The official Fatekeeper screenshots served as visual references only.

| Material | Source |
| --- | --- |
| Ashlar and roof tiles | [Castle Wall Slates](https://polyhaven.com/a/castle_wall_slates) and [Roof Slates 02](https://polyhaven.com/a/roof_slates_02) |
| Track and woodland floor | [Brown Mud Rocks 01](https://polyhaven.com/a/brown_mud_rocks_01) and [Forest Ground 01](https://polyhaven.com/a/forrest_ground_01) |
| Meadow and bark | [Aerial Grass Rock](https://polyhaven.com/a/aerial_grass_rock) and [Tree Bark 03](https://polyhaven.com/a/tree_bark_03) |
| Understory and outcrops | [Fern 02](https://polyhaven.com/a/fern_02), [Shrub 02](https://polyhaven.com/a/shrub_02) and [Rock Moss Set 01](https://polyhaven.com/a/rock_moss_set_01) |

For a cache rebuild, use each asset ID in the `SETS` dictionary in [scans.py](scans.py). Save the Poly Haven files API response as `<id>.json`. Store the listed 2K JPEG maps as `<id>_Diffuse.jpg`, `<id>_nor_dx.jpg` and, where the script requests them, `<id>_Alpha.jpg` or `<id>_arm.jpg`. The three mesh sources also need the 1K glTF description and paired binary as `<id>.gltf` and `<id>.bin`. The already baked game assets and GLB can be used without this cache.

## Resume sequence

1. Review the two checkpoint images. Check hill coverage, tree silhouettes, roof shading, tower banners and the gate opening. Compare the grove pair at full resolution. The planned interactive slider is unfinished.
2. Check the shared working tree and current Unreal processes. Build `unreal/Strand/Strand.uproject` with the UE 5.9 `StrandEditor Win64 Development` target. The isolated build used MSVC 14.50.35717, `-WaitMutex -NoHotReloadFromIDE -MaxParallelActions=3`. The main project was last built before this detail pass.
3. Allow the main editor's startup material builder to run. Confirm all eleven field materials load. Check shader errors and missing textures. The isolated import reported one Unreal reference-gathering fallback warning.
4. Profile gameplay without automatic screenshots at the target resolution. Inspect the 66,384 distant instances and the close fern and shrub passes first. Verify LOD transitions on the moss rocks and check the gate and hillside from a moving camera.
5. Rebuild the simulation test if validating the current source. Run seeds 1–4 after any gameplay ground change. Keep the temporary camera overrides out of the main project.
