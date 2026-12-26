# The First Battle of Tumbleton (Unreal Engine 5.9)

This playable version of the Dance of the Dragons opens before the betrayal at Tumbleton. The market is intact. Two armies field 21,000 soldiers, eight playable fighters and two mounts adapted from the supplied Drogon rig. The Mander rises during the battle. The chronicle separates the game’s alternate outcome from the history of the sack.

**Windows playtest.** After the first build, launch [Play-4K.cmd](Play-4K.cmd) for a fullscreen 3840 × 2160 chase view on Ashwing, 95 seconds into the open battle. Press **Cross** or **Enter** to take control. The default profile targets 60 fps with adaptive TSR. [Play-Melee.cmd](Play-Melee.cmd) opens a 1080p window on foot. See the [4K measurements and captures](../../outputs/Tumbleton/UHD/Results.md) and [five-second flight clip](../../outputs/Tumbleton/Dragons/Ashwing-UHD60.mp4).

## First run (Windows)

1. Install Unreal Engine 5.9 and Visual Studio 2026 with "Desktop development with C++", "Game development with C++", and the MSVC v14.50 build tools and Windows 11 SDK 10.0.26100 under Individual components. Unreal 5.9 does not support the 14.51 tools.
2. Right-click `Strand.uproject`, choose "Generate Visual Studio project files", then open it and accept the offer to build.
3. The first time, the editor imports the textures and makes the materials (`Content/Python/init_unreal.py`). Wait for "ready" in the Output Log.
4. Press Play. The map is empty on purpose: the game builds the battlefield itself.

Press **V** to switch between first and third person, or click the view button on the fighter selection or pause screen. The view stays selected between battles until you close the game. Choose **Gaemon Waters** for Ashwing or **Aethan Flowers** for Cindermaw. On foot, the first-person arms and weapons share the soldier's animation clips. Run `tools/battle/bake_unreal.py` after changing the source soldier meshes to refresh them.

While flying, **hold right mouse** to orbit the dragon. Move the mouse to look around and scroll to zoom. The battle continues and the HUD hides until you release the button. Steering resumes in the view you selected.

### Landing, walking, biting and clawing

| On a dragon | Keyboard and mouse | DualSense |
| --- | --- | --- |
| Bite: another dragon in the air, or whatever stands in front on the ground | E or middle mouse | R1 |
| Claws: snatch a soldier off the ground and drop him with a second press, tear at another dragon in passing, or swipe at whatever stands in front on the ground | Q | L1 |
| Land, take off again | F or Space | Circle |
| Walk, run | WASD, Shift | Left stick, L3 |
| Breathe fire, in the air and on the ground | Left mouse | R2 |

You can land from 90 m or lower, where there is room, on ground that is not too steep, and in shallow water. In the air, get within about 60 m of the other dragon, look at it and bite: yours throws itself forward, and if its jaws reach, both dragons tumble together until they tear apart. The heavier dragon throws the lighter one about. The claws do less harm than the jaws but are ready again sooner and never hold, so they suit a quick pass; aim from the same distance. For a soldier, fly below about 48 m, look at him and press: your dragon goes down over him and takes one man in each hind foot if it can. Whoever you let go from high up dies, and so may those he lands on. A dragon lets go by itself when it lands, is bitten or is beaten off. Men flee the feet and the jaws, but a crowd around a dragon that stands still wears it down.

The dragon's body is worked out every frame in `Core/StrandBeast.cpp`: clips give the wingbeat, and on top of them the tail is a hanging chain, the neck and wings follow with weight, and each foot stays where it was put. `Core/StrandClaws.cpp` decides landing, walking and biting, for the enemy's dragon too. All numbers to tune are in `FClawTuning` at the top of `Core/StrandClaws.h`. Both read the skeleton from `Content/StrandData/dragon_*.sbone`. After changing the dragons' models run `python3 tools/dragonkit/beast_rig.py` from the repository root; `rebuild_mounts.py` does it by itself. Without a fitting `.sbone` the log says so and the dragons only fly. `Tests/beast_test.cpp` checks it all without Unreal.

Cindermaw (`dragon_rust`) has a body of his own, sculpted in code: `tools/dragonkit/vermithor_head.py HEAD.npz .013 1` and `vermithor_body.py BODY.npz .027` make the sculpt, and `game.py HEAD.npz BODY.npz FOLDER` bends it onto his skeleton and writes the three detail levels and the 4K textures (about ten minutes in all; needs numpy, scipy, numba, scikit-image, xatlas, fast-simplification and Pillow). FOLDER is a staging project with the full 310-joint `dragon_rust.sbone` in it, which `rebuild_mounts.py` makes on the PC. The skeleton, clips, saddle, harness and reins are not touched. `rebuild_mounts.py` writes the old body again, so run `game.py` after it. The files it writes stay out of the repository: they do not fit the small stand-in skeleton that is tracked.

### The castle's scorpions

Six great mounted crossbows stand on the castle's four corner towers and on the two open wall towers beside the north gate. The Greens hold the castle, so they shoot only at the Blacks' dragon. **Fly as Gaemon Waters** and come within 260 m of the towers to meet them.

- Four corners close on a scorpion while its crew aims, for about two seconds. When they turn red and you hear two knocks of iron, it is about to loose. Turn hard, climb or dive: the bolt goes to where you would have been. An arrow at the edge of the view points to one you cannot see.
- The first bolt after you come into reach passes in front of you as a warning. A bolt in the body takes 34 of Ashwing's 100 health, one through a wing 20. Never more than two aim at once, and they never loose together.
- The crew needs eight seconds to wind and load again, and cannot shoot at a dragon that is steeply above. About a second of dragonfire burns a scorpion down for good.

`Core/StrandScorpion.cpp` holds the rules and every number, and `FScorpions::Mounts` takes the places from `Town::Pieces()`, so they move with the castle and the wall. The great hall stops bolts and hides a dragon behind it: `HallBetween` has its measurements. `StrandScorpions.cpp` draws them. The models, the winding and the crew's moves are made by `tools/battle/scorpion.py` and `scorpion_crew.py`, the sounds by `tools/sound/scorpions.py`, and `Tests/scorpion_test.cpp` checks that straight flight is punished and a turn at the warning always saves you.

## PS5 controller and settings

Connect a DualSense or DualSense Edge to Windows via USB or Bluetooth and focus the game window. For a virtual controller through a remapper, pass `-NoDualSense` to disable the game's direct Windows input. Controller support covers input only. Adaptive trigger effects and haptics are not implemented.

| Action | DualSense |
| --- | --- |
| Join or accept, back | Cross, Circle |
| Move or change flight speed, look or steer | Left stick, right stick |
| Run or surge, switch camera | L3, R3 |
| Strike, draw and release a bow, breathe fire | R2 |
| Guard, aim, orbit the dragon | L2 |
| Dodge, inspect on foot | Circle, L1 |
| Zoom during orbit | L1 / R1 |
| On a dragon: bite, claws, land or take off | R1, L1, Circle |
| Charge, follow, hold | D-pad up, left, down |
| In the siege on foot: act, let go, next choice, other choice, power | Cross, Square, Triangle, R1, Create |
| Siege or open battle, in the menu | R2 |
| Restart with a different fighter in the north field | D-pad right, then choose a fighter and press Cross |
| Pause or resume | Options |
| Fighter selection | D-pad to choose, L1 / R1 for faction, Triangle for settings, Square for the chronicle |

Open **Settings** from pause (Options or Esc) or fighter selection (Triangle or G). L1 / R1 or Tab switches pages. Adjust with the D-pad or arrow keys. Triangle or R selects the 4K preset on the graphics page and resets controls on the controls page. Square or Space applies changes. Circle or Esc cancels. Confirm a display change within 15 seconds or it reverts.

Choose Adaptive TSR, Native TAA at 100%, or fixed 75% TSR. Adjust the output size, window mode, frame limit, VSync, shadows, lighting, reflections and effects. The other page controls stick and mouse sensitivity, inverted look, the tactical map and subtitles. Applied preferences persist under `[Strand.Preferences]` in `GameUserSettings.ini`.

## Rendering and material checks

[Compare daylight, armor, terrain and flight at 1080p](../../outputs/Tumbleton/Rendering/Daylight/Compare.html). Both builds use seed 948. The first pair of cameras starts 95 seconds into the battle. The two moving shots show the state after another 20 seconds of real-time play. Camera framing and troop positions can vary. The [previous comparison](../../outputs/Tumbleton/Rendering/SecondPass/Compare.html) and [first Stone Bridge comparison](../../outputs/Tumbleton/Rendering/Compare.html) are also available.

The [4K profile](Config/Battle4K.txt) gives each frame 16.667 ms, with a 15 ms dynamic resolution budget and 17% GPU headroom. Adaptive TSR varies internal width and height between 58% and 100%. The 1,536-square ground mask updates 15 times per second. It projects the ranks beyond the 38 m infantry shadow cutoff, leaving the close formations to virtual shadow maps.

Run `& .\unreal\Strand\Tests\MeasureRendering.ps1` from PowerShell at the repository root with other game sessions closed. Each view runs offscreen with the HUD on and audio disabled at 3840 × 2160, with eight seconds of warmup followed by 40 seconds of real-time sampling. The script uncaps the frame rate to measure headroom. Use `-Capped` to keep the game limit, `-Native` for full-resolution TAA, or `-Saddle` for first person. Check the 99th percentile and share of frames above 16.667 ms alongside averages in `Saved/Rendering`.

The editor builds the field, standards and close character materials under `/Game/Strand/Surfaces/Materials` and keeps the shared field textures in `/Game/Strand/Surfaces/Field`. After pulling shader or C++ changes, build the editor target and open the project once to refresh generated assets before launching directly into the game. Standalone launches wait for any pending shader compilation before the first frame. `strand_surfaces.py` contains the near material functions. `strand_field.py` builds terrain, masonry, vegetation and water graphs. `strand_crossing.py` builds the bridge piers, spans, ivy and company dust materials using the [field source maps](../../tools/field/README.md).

The town, castle, bridge, camp, siege works, field stones and the woods on the ridges are Nanite meshes that the editor makes on its first start from the `.sprop` files in `Art/Town`, which takes several minutes. `Strand.BuildTown` in the console makes them again, or only the pieces named after it. [siege_town.py](../../tools/battlefield/siege_town.py) writes those files, `strand_town.py` their materials, and `StrandTownKit.cpp` sets the pieces out. Until the pieces exist, the older town and bridge stand in.

The shared texture `Art/Textures/T_SurfaceDetail.png` stores height, scratches and grain in linear RGB. Regenerate it from the repository root with `python tools/battle/surface_detail.py` and NumPy. The editor imports the map with BC7 compression. Equipment samples it using the original vertex positions so the marks follow the pose.

For an offscreen check, append `-game -RenderOffscreen -windowed -ResX=1920 -ResY=1080 -StrandSeed=1041 -StrandMelee=4 -StrandEntryShot -benchmark -benchmarkseconds=3 -fps=30 -ExecCmds="r.DynamicRes.OperationMode 0,showhud"` to the editor command. The image goes to `Saved/Screenshots/WindowsEditor/BridgeEntry.png`. Use role 3 and seed 948 for the saddle view. The fixed time step makes this a visual check only.

## Rebuilding the supplied mounts

The Unreal mounts come from `public/models/drogon_rig.glb` and `public/models/rider_knight.glb`. The web game's flight controller supplies the pose of each of the 291 original bones. Each mount has 310 joints in total, including the saddle, rider and four cloak joints. The rider braces through the hips, knees and ankles as the wings beat. The arms bend to reach the reins while the torso pitches. The web game and the Unreal baker use the same knight rig in `src/dragon/knight.js`. The Unreal clips are sampled at 60 Hz. A damped controller carries wing speed through banking and diving, and the saddle and reins use the same stroke phase. The wrist leads the outer digits on recovery. Thirty membrane helper joints follow the moving spars and flex under load. Banking and flap phase affect the space needed for low passes. The two mounts share the skeleton and have different proportions, colours, flight speed and camera offsets.

From the repository root, install the locked JavaScript dependencies and use Python with NumPy, SciPy and Pillow.

1. Run `python tools/battle/rebuild_mounts.py .shots/mounts` to build and validate the GLBs, material maps, three mesh detail levels and six flight loops in a staging directory.
2. Add `--install` to that command to rebuild and merge the mount files into the project. Reopen the editor to refresh the materials and texture assets. Other characters keep their manifest records.
3. Run `python tools/battle/rebuild_mounts.py unreal/Strand --verify-only` to check the installed animation loops, rig indices, mesh bounds and weights without writing files.

## Start in the fighting

After building, double-click [Play-Melee.cmd](Play-Melee.cmd) to enter the open battle as Alys. It opens a windowed Unreal game and runs the first 95 seconds of combat before showing the field. Click or use WASD to take control. Until then the simulation waits. Use left mouse to attack, right mouse to guard or aim, **V** to switch views, and **Esc** to pause. Hold **C** in first person on foot for a closer view with slower mouse movement. The fight continues while you look.

| Start a fresh battle at the crossing | Sword | Spear | Bow | Dragon |
| --- | --- | --- | --- | --- |
| Blacks | 1 | 2 | 3 | 4 |
| Greens | 5 | 6 | 7 | 8 |

Each number key starts a new simulation and discards the current fight. Leave the field from the pause menu to restore normal deployment. To select the initial role from the command line, add `-game -StrandMelee=4` to the Unreal launch command. The argument is zero-based, one less than the keyboard number. The optional `-StrandEntryShot` saves one local screenshot after the view settles.

## Countering a strike

Face an incoming blow and raise the shield or spear within 0.19 seconds of contact. A successful parry opens a 0.46-second counterattack window. Strike again after each cut to reach the stronger third hit. A dodge entered late in an attack can carry into recovery. Enemies try to flank around occupied lanes, so use the directional warning to turn toward a new attacker. Arrows check their path across each simulation step, including the bridge piers.

## Nearby infantry

Up to 36 soldiers within eight metres receive individual heads, outfits and close equipment. Distance and field of view determine priority. Each soldier retains a consistent appearance across camera changes. The close model shares a pose with a simpler shadow caster. Crowd meshes beyond the first two detail levels do not cast individual shadows.

The helmet, face and shield design are selected independently. Five helmet shapes, six haircuts, seven facial hair styles and four shield paint patterns vary the visible ranks. Greaves and leather boots follow the knees and ankles. Twenty-four different heads, made by `tools/faces/build.py`, share a 64-joint palette with the near equipment; `Core/StrandFaces.h` decides who wears which face, and at what age and build. Each soldier keeps his face independently of the helmet and armor. From about 8 to 20 m (`Strand.FaceDistance`) up to 200 soldiers are drawn from lighter copies of the same head, armor, clothes, weapon and shield, which dither in over the crowd's mesh across 3 m. `tools/faces/lighter.py` makes those copies again after the originals change. Beyond that, `tools/faces/crowd.py` builds the crowd from the same parts: three suits of armor per kind of soldier at three levels of detail, and one texture per army that also holds all twenty-four faces. Run it after `lighter.py`. The armies' dyes and arms come from `tools/armoury/colours.py`: deep green, dull gold and the beacon of Oldtown for the Greens (the `Levy` files), black, dark red and the Footly caltrop for the Blacks (the `Wardens` files). Without its `*_crowd*.smesh` files the game falls back to the older `*_lod*.smesh` crowd. The renderer samples the base combat poses before applying contact, 21 facial joints and 24 hair joints. The jaw, upper lip and scalp carry the roots of the beard, moustache and hair. The free ends respond to movement, wind and impact.

A near fighter's shield, blade or haft can deflect another weapon. The player uses the actual view pose, including pitch. The grip and fingers follow the same correction. Physical damage still uses the battle simulation's reach and timing. The geometric checks use approximate surfaces and skip falling bodies.

Fighters turn their heads toward their targets, lean with lateral movement and adjust their guard as an opponent winds up. Spearmen raise the haft behind an ally and lower the point to attack. If a soldier blocks the line of attack, the next fighter tries to move around that shoulder. An ordinary player sword swing can reach up to two exposed targets with a weaker second hit. A spear thrust stops at the first target. The normal reach limits are 1.95 metres for a sword and 3.02 metres for a spear.

Each of the six infantry banks retains the eight original clips and adds 39 for movement, fighting, falls and recovery. The walk and run cycles cover 1.5225 and 2.73 metres. Fighters take shorter steps when circling a target. Nearby fighters and the third-person player adjust each boot to the terrain, bend the knees and lower the hips to keep their footing. Contact moves the weapon and glove together, then solves the arm from the shoulder to the wrist. The arrow leaves the string at 64 percent of the draw clip.

The renderer prioritizes the first 20 nearby fighters and gives additional close slots to fighters within 4.5 metres. Detailed soldiers and the third-person player carry their previous pose and joint velocities through interrupted moves. They keep walking while the upper body strikes, parries or draws a bow. When a turn exceeds the reach of a planted leg, one boot takes a short step while the other supports the body. The more distant ranks sample two animation rows on the GPU. They share the revised clips and stride timing and omit the per-joint history and ground solver.

The first-person sword follows three paths through the hit window. Camera recoil, guard pressure, turn lag and the bow zoom settle over time. The camera and glove origins move together on impact. To check these paths, compile `Tests/motion_test.cpp` and `Tests/view_motion_test.cpp` as separate C++17 executables with `StrandHeroes.cpp`, `StrandGround.cpp` and `StrandSim.cpp` from `Source/Strand/Core`. Add that directory to the include path and pass the view test a path to `Content/StrandData/` with the trailing slash.

Run `tools/battle/verify_soldiers.py` after rebuilding the banks to check stance travel, sole clearance, recovery poses and equipment. The C++17 movement test checks planted feet while the body moves and turns at 24, 60 and 144 Hz. Run `Tests/contact_test.cpp` with assertions enabled and the path to `Content/StrandData/` including the trailing slash to test arm lengths and contact with real weapon poses.

For repeatable testing, append `-StrandSeed=917` to the game command. Use `-StrandMelee=0` to start as Jeyne in the open battle. Omit the seed to vary the deployment.

## First-person detail

Press **V** to switch views. The six first-person foot fighters each use 62 joints. The last 30 drive the fingers. Each animation sample stores 30 additional loaded finger transforms for blending. The baker fits glove pads to the grip profile or bowstring. During play, each hand responds to the attack, guard, draw, release and impact state. The crowd retains the original 17 body joints. Close archers add a bow and arrow. The facial and hair motions run at render time.

| Role | What to try |
| --- | --- |
| Jeyne Flowers or Alys of Oldtown | Hold right mouse to brace the shield, then release it and strike with the left. Watch the fingers adjust on the grip. |
| Pate of Longtable or Wat the Pike | Block and thrust. The head of the spear travels toward the reticle. Melee reach and damage still use the battle rules. |
| Ellyn Rivers or Meg of Ashford | Hold left mouse to draw, then release. Try a shorter draw and hold right mouse to aim. The bow bends against a fixed string length. The projectile takes over from the nocked arrow. |
| Gaemon Waters or Aethan Flowers | Turn, dive and surge. Each hand pulls independently. The reins have 26 segments each and integrate inertia, gravity and bend resistance at 120 Hz. A collision grid follows the animated neck and spines. It checks the entire span between each pair of points. Pull and measured stretch control the fingers around each loop. |

The rider camera and hands follow the saddle, from 2.8 metres behind it, so that both wings are in view. Scale relief follows the skin and fades from 4.9 to 17.5 metres of view depth. Tack drops out at 68 metres. The third-person knight is hidden in first person. The new gloves are attached separately in the saddle view.

To rebuild these details from the repository root, run the following with NumPy, Pillow and SciPy installed.

```sh
python tools/battle/weapon_paint.py unreal/Strand/Art/Textures
python tools/battle/scale_relief.py
python tools/battle/bake_unreal.py
python tools/battle/soldier_detail.py
python tools/battle/verify_soldiers.py
python tools/battle/verify_close.py
python tools/battle/rebuild_mounts.py unreal/Strand --verify-only
```

The 4096 × 4096 equipment textures use the local Poly Haven wood and leather scans credited in `public/textures/LICENSE.txt`. Both mounts use the same scale detail map. The mesh baker uses `close_weapons.py`, `close_archer.py`, `close_spear.py`, `finger_rig.py` and `saddle_tack.py`. The standalone C++17 test `Tests/reins_test.cpp` runs with `Source/Strand/Core` on the include path and assertions enabled. Open the editor to import updated textures. After editing the shader generator, run `import init_unreal; init_unreal.build(force=True)` in Unreal's Python console to rebuild the generated materials.

## Where things are

- `Source/Strand/Core`: the battle, fighters and dragons in plain C++, with no engine types.
- `Source/Strand/StrandBattle.*`: draws it all, reads the controls and moves the camera.
- `Source/Strand/StrandCast.h`: the settings for outside characters. `StrandTroupe.*` hands them out near the camera, `StrandAnim.*` poses them and `StrandCrowdBake.cpp` makes the crowd version.
- `Source/Strand/StrandClouds.*` and `Core/StrandCloud.*`: the cloud from 240 to 470 m that dragons fight in, climb through and fly above. Its shaders are in `Content/Python/strand_clouds.py`; `python tools/clouds/preview.py OUT` draws them without Unreal and `Tests/cloud_test.cpp` checks the rules. Console: `Strand.CloudQuality` (-1 follows Effects, 0 off, 1 to 4), `Strand.CloudBright`, `Strand.CloudShade`.
- `Source/Strand/StrandEffects.*` and `Core/StrandFx.*`: dragonfire, sparks, blood, arrows, mud and dust. The textures are simulated by `tools/effects/make_sheets.py`, the materials written by `Content/Python/strand_effects.py`, and `tools/effects/preview.cpp` shows the result without Unreal.
- `Source/Strand/StrandGameMode.*`: menu, battle display, pause and result.
- `Art`: source models. After changing them, run `python3 tools/battle/bake_unreal.py` from the repository root (needs numpy).
- `Tests/sim_test.cpp`: run the rules without Unreal; the command is at the top of the file.

## Using outside characters

Characters, armour, weapons, dragons and animations from Fab, MetaHuman or elsewhere are chosen in **Project Settings > Game > Strand Cast**, with no code.

1. Add the pack to the project. Git ignores everything under `Content` except our own files, so it cannot be committed by accident.
2. Under **Moves**, make one entry for each animation set: idle, walk, run, attacks, deaths, and block and hits if there are any. The clips must be on the character's skeleton. If they are not, select them in the Content Browser and use Retarget Animations first.
3. Under **Looks**, make one entry for each character: a Blueprint (MetaHuman), or a body with its armour parts and weapons. Give it the moves it uses and the roles it plays. The tooltips list the roles. Several looks can share a role, which mixes them through the ranks.
4. For soldiers, also choose the crowd version: one mesh with one material and its textures. Then type `Strand.BakeCrowd` in the editor's console.
5. Press Play. Anything that did not load is named in the Output Log.

People within 25 m of the camera, 60 at most, are drawn in full. Everyone farther away is crowd, drawn from the baked files. Both limits are in Strand Cast; lower **Close Bodies** first if the frame rate falls.
Before packaging the game, add each pack's folder to "Additional Asset Directories to Cook" in Project Settings. The baked `cast_*` files hold licensed shapes in our own format, so check each pack's license before sharing a build.

## Story and voice lines

Choose **Read the chronicle** on the fighter screen for the eight chapters before the outcome. Selecting a fighter shows their backstory. The result screen follows the winning army and ends with the shared epilogue. The voice button on the fighter and pause screens switches between speech with captions and text alone.

The 770 synthetic voice clips in `Art/Sound/vo_tb_*.flac` use the usual editor sound import. They play offline. To replace a performance, keep its clip name, replace the FLAC and reopen the editor. Missing clips still have subtitles. Run with `-LogCmds="LogTemp Verbose"` to see the chosen clip and duration.

`Core/StrandDialogue.cpp` matches events to a speaker and situation, then draws from a shuffled pool. The selected fighter and both riders react to their own damage and kills. Other foot characters call for their army’s matching formations. Each army also has 25 soldier shouts. The game plays one line at a time and discards stale calls. Lines recorded for the old ford and bridge stay in the script but are never drawn (`Elsewhere` in that file).

To refresh the text, run `python tools/battle/tumbleton.py` from the repository root and rebuild. Keep the row order within each situation stable for audio IDs and the landmark and dragon warnings. To regenerate the synthetic tracks, append `--synth kokoro-v1.0.onnx voices-v1.0.bin` using the [Kokoro ONNX v1.0 model files](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0) and the dependencies in the script. This replaces all 770 performances. Generation tools and model weights are unnecessary to play.

Run `Tests/dialogue_test.cpp` as described at the top of that file to check the pools, reactions, rematches and endings.

## Opening, moments and endings

`Core/StrandDirector.cpp` holds every picture, time and trigger, for the siege and for the open battle; it only watches the battle. `StrandStory.cpp` joins it to the game and `AStrandHUD::Scene` writes the words, which are in `Content/StrandData/story.csv` and can be changed without building.

- The opening takes 30 s: over both hosts, the first rank of the Blacks, the Greens' wall, a dragon, and round the player into their own view. The battle stands still until 26 s. A second try with the same person starts at the player, 9 s before the end. Space, Enter, a click or Cross leaves it.
- During the fight the player always keeps the camera and the controls. A moment is a second of slow motion, a wider view or a shake: the lines meet, a company breaks, a gate falls, the ditch burns, dragonfire lands close by, the dragon turns. Riders' time never slows. The captions are the battle's own.
- The ending takes 16 s, and then the result is shown.

`-StrandMelee` and `-SiegeHero` go straight into the fight, without the opening. `-StrandDemo` and `-SiegeTour` play no scenes, so their frame times stay comparable. Add `-StrandStory` to them to play the scenes and save a picture every two seconds, and `-StrandEnd=40 -StrandWinner=1` to end the battle after 40 seconds in favour of the Greens. Without Unreal, `Tests/director_test.cpp` checks all of it; run it once as it is and once with `siege`.

## Unattended test

`UnrealEditor.exe Strand.uproject -game -windowed -ResX=2560 -ResY=1440 -StrandDemo=0` plays the first person by itself, saves a picture every 20 seconds under `Saved/Screenshots` and logs frame times on lines that start with `StrandDemo:`. Use 0 to 7 for each person and -1 for the menu.

Working in more than one thread? Read `TEAM.md` first.

To record a short replay, add `-StrandMelee=4 -StrandSeed=948 -StrandDemo=4 -StrandMotionFrames -benchmark -fps=30 -benchmarkseconds=5` to the game command. Add `-StrandThirdPerson` for the chase camera. The game saves up to 300 frames under `Saved/Motion`. [Watch the silent combat and flight preview](../../outputs/Tumbleton/Dragons/Joint-motion.mp4).

## Known gaps

Distant ranks use baked strides. Close foot placement samples terrain height and cannot account for every rock, fallen body or piece of equipment. The mounted knight uses saddle-relative grip targets and animated boots. Flight clearance samples terrain, water, the bridge and padded canopy bounds. Small props and individual branches can still intersect the wing. Wrist bends and weapon contact remain approximate in a crowded melee. Custom skeletal mounts use the separate rider from Strand Cast.
Fallen soldiers stay on the field.
