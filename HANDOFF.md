# Handoff: unfinished work on First Tumbleton

Written 25 December 2026, updated 18:25 UTC (12:25 PM Central), for an agent that has seen none of the earlier work. Read this file, then [AGENTS.md](AGENTS.md), then only the section for the job you take.

`<Code>` stands for the folder on the owner's PC that holds `AGOT`, `AGOT-test` and `AGOT-strand`. Other paths are relative to the root of the repository, `krcoffelt/AGOT`. `Core/` means `unreal/Strand/Source/Strand/Core/`.

## Read this first: there are two versions of the game

| | Shared version | PC version |
|---|---|---|
| Where | GitHub branch `claude/project-thread-w8szrw`, commit `5015ef7`, draft pull request 1 | `<Code>\AGOT-test`, local branch `main` |
| What only it has | Both armies fighting in the siege, carried ladders and ram in the open battle, house arms, soldiers without shields, recorded sound, opening and endings, newer screens and fire, Jeyne's own model, rebuilt siege pieces and woods | The new Tumbleton map with 481 houses, its walking preview, many new town pieces, the full local dragon and rider models |
| Built in Unreal | **No.** Nothing after the version of 25 December, 08:48 UTC, has been compiled in Unreal | Yes |

- **Both started from commit `73f6862`.** The PC version was compared file by file: of its 25 already existing C++ files that were checked, 11 are identical to that commit apart from line endings. The shared version is 50 commits further on.
- **The new map appears to exist only on the PC.** Its commit `b79220b`, named in `<Code>\AGOT-strand\MAIN-BUILD.md`, is not on GitHub, and neither are the map's files. Back it up before anything else.
- **The rules disagree.** `AGENTS.md` calls the shared branch the one version. `MAIN-BUILD.md` and the briefs on the PC call `AGOT-test` the main build and forbid commits there. Until the owner says otherwise, leave `AGOT-test` as it is and do the join in a separate folder, as in job 1.

## The jobs

| # | Job | State | Start here |
|---|---|---|---|
| 1 | Join the two versions | Not started | `StrandPlan.cpp` on the PC, `5015ef7` on GitHub |
| 2 | First Unreal build of the shared version | Not started, needs the PC | `unreal/Strand/Strand.uproject` |
| 3 | Seven playable characters | 1 of 8 done | `tools/faces/hero.py`, `tools/battle/hero_armour.py` |
| 4 | Cindermaw's own body | Files finished, not yet in the game | `tools/dragonkit/game.py` on `claude/project-thread-cwelnf` |
| 5 | Two inns and a stable | Finished, waiting to be placed (job 7) | `HANDOFF.md` in the staging folder, see below |
| 6 | Grass banks, hedges, muddy edges | No files found | Brief `02-Environment-Verges.md` on the PC |
| 7 | Map integration | Belongs to the agent working on the PC | Brief `03-Map-Integration.md` on the PC |
| 8 | Move the battle onto the new map | Waiting for the owner's decisions | `<Code>\AGOT-test\unreal\Strand\TUMBLETON-MAP.md` |
| 9 | Playtest list | Mostly coded, nothing ticked | `unreal/Strand/PLAYTEST.md` |

Job 7 may still have an agent on it. Check recent commits and file times before you take one over. Suggested order: back up the map, 2, 1, then the rest. Doing 2 before 1 keeps compile errors apart from join errors.

---

## 1. Join the two versions

**Goal:** one version with the PC's map and everything on the shared branch.

**Files that exist only on the PC**, under `<Code>\AGOT-test`:

- Map code: `unreal/Strand/Source/Strand/StrandPlan.cpp` and `.h`, and `Core/StrandPlanGround.h`, `StrandPlanPlots.h`, `StrandPlanSites.h`, `StrandPlanStreets.h`, `StrandPlanWalk.h`
- Tests: `unreal/Strand/Tests/plan_test.cpp`, `scenery_test.cpp`
- Launchers and notes: `unreal/Strand/Play-Town-Test.cmd`, `Explore-Tumbleton.cmd`, `TUMBLETON-MAP.md`
- Generators in `tools/battlefield/`: `dooryard`, `footly`, `gallery_roof`, `hawthorn`, `inn_signs`, `limestone_setts`, `market`, `market_bay`, `market_well`, `mill`, `olive`, `refuge`, `shade_tree`, `steps`, `terrace`, `town_homes`, `town_landmarks`, `trail_grit`, `valley_trees`, `wind_tree`, `works`, `yard` (all `.py`)
- Their baked pieces in `unreal/Strand/Art/Town/*.sprop`

**Files changed on both sides.** A trial three-way merge of the 14 changed files that were checked, with `73f6862` as the base, gave 17 conflicts in 11 of them:

| File | Conflicts | File | Conflicts |
|---|---|---|---|
| `StrandBattle.cpp` | 4 | `StrandTownKit.cpp` | 1 |
| `StrandAssault.inl` | 2 | `StrandRanges.cpp` | 1 |
| `StrandScreens.cpp` | 2 | `StrandField.cpp` | 1 |
| `Core/StrandGround.h` | 2 | `StrandBattle.h` | 1 |
| `Core/StrandTown.cpp` | 1 | `tools/battlefield/siege_town.py` | 1 |
| `Core/StrandSiege.cpp` | 1 | | |

`Core/StrandGround.cpp`, `Core/StrandTown.h` and `tools/battlefield/tumbleton.py` merged cleanly. Not every file was checked: the Python in `unreal/Strand/Content/Python`, among others, was not.

**Steps**

1. Copy `AGOT-test` to a backup folder. Do not run git in it.
2. Make a separate worktree at `73f6862` on a new branch. Copy the PC's changed and new source files, generators and our own `.sprop` files into it. Commit, so that the map is saved. Check the list under "Never put on GitHub" below before you push.
3. Merge `origin/claude/project-thread-w8szrw` into that branch and settle the conflicts.
4. Settle the doubles by looking at both. The siege's market buildings exist twice: `market_inn`, `market_forge`, `market_sept`, `market_refuge` on the PC, and `siege_inn`, `siege_forge`, `siege_sept`, `siege_shelter` (from `siege_works.py`) on the shared branch. Trees exist twice too: the PC's `valley_trees.py` and others, and the shared `woods.py`.
5. Run the engine-free tests, including the PC's `plan_test`. Then build and look at both the siege and the map preview.

**Done when** one build plays the siege, the open battle and the map walk, and the tests pass.

## 2. First Unreal build of the shared version

**State:** all finished work is joined at `5015ef7`. Twelve engine-free tests were run on exactly that commit while writing this, and passed: `siege` (seed 948), `siege_armies`, `siege_ladders`, `siege_roles`, `storm`, `houses`, `grasp`, `beast`, `pad`, `press`, `archery`, `townfire`. Unreal itself has not compiled it.

**Steps**

1. Close no program you did not start. Run one copy of the game at a time.
2. In a checkout of the branch that is not `AGOT-test`, from `unreal/Strand` in PowerShell:

   ```powershell
   & "$HOME/Epic Games/UE_5.9/Engine/Build/BatchFiles/Build.bat" StrandEditor Win64 Development "-Project=$((Resolve-Path Strand.uproject).Path)" -WaitMutex -NoHotReloadFromIDE
   ```

3. Open the project once and wait for "ready" in the Output Log. The first start makes the materials and town pieces and takes several minutes.
4. A clean checkout has only small stand-ins for the dragons. The full ones are local files in `AGOT-test`.
5. Fix build errors, then work through this list.

**Likely build errors**

- `SetPositiveBoundsExtension`, `SetNegativeBoundsExtension` and `CalculateExtendedBounds` on `UStaticMesh`. They could not be confirmed for 5.9. Used in `StrandAssets.cpp` (`Contain`) and in `BuildHeroLooks` in `StrandBattle.cpp`.
- `StrandPad.cpp`, `StrandGameMode.cpp`, `StrandModule.cpp`, `StrandBattle.cpp`, `StrandAssault.inl`, `StrandCloseCombat.h`, `StrandStory.cpp`: changed a lot, never compiled.

**What to look at.** Source branches are all `claude/project-thread-…` and are already joined.

| Part | Branch, commit | Main files | Look at |
|---|---|---|---|
| Soldiers without shields | `lbgpyj`, `0ac54e5` | `Core/StrandGrasp.h`, `FBattle::Bare`, `tools/battle/soldier_*.py` | Both hands on the weapon in a fight; no jump in pose with distance; shadows; ladders; frame time |
| Armies, ladders, ram | `zn9c15`, `c81b63b` | `Core/StrandStorm.*`, `StrandClimb.h`, `StrandSiegeArmies.cpp` | Ladders at the men's hips; hands on rungs at x -38 and 38; first-person view on a ladder; the ram's direction |
| Battlefield and siege pieces | `gajd81`, `75e267c` | `tools/battlefield/siege_works.py`, `woods.py`, `StrandRanges.cpp`, `StrandPieces.cpp` | Log warning "no way to keep the leaves' area"; the ditch; frame time with the woods in view. `Area/70` in `StrandRanges.cpp` sets the number of trees |
| Dragon wings vanishing | `cwelnf`, `170c170` | `StrandAssets::Contain`, `Core/StrandBeast.*` | A dragon half behind a roof with raised wings; one just off screen. The cause was worked out from numbers, not seen fixed |
| Horses | `vs2e77`, `f0db97c` | `StrandCavalry.*`, `Core/StrandSaddle.*`, `strand_horse.py`, `tools/horse/` | `-StrandDemo=0 -StrandRide`; feet in stirrups; hooves on the ground; a rider's face from under 10 m; 120 riders' cost |
| Fire and smoke | `j0a8f2`, `39d10a8` | `Core/StrandFx.*`, `StrandEffects.*`, `strand_effects.py` | The materials must rebuild or flames stay low; start and end of a breath; hard turn; GPU time beside the ditch |
| Menus and controller | `ildwn5`, `0839468` | `StrandScreens.*`, `StrandPad.cpp` | A real DualSense: menu, pause, alt-tab, unplug. Log line "StrandPad: the game had lost the focus to". Does "Land" flicker when flying low? |
| Sound | `7t51ta`, `ab2010e` | `Core/StrandSoundscape.*`, `Art/Sound/SOURCES.md`, `tools/sound/build.py` | Log line "sounds are missing"; cost of `Sound.Tick`; listen to it, which no one has done |
| Shields and banners | `ov5ib9`, `c0699e9` | `Core/StrandHouses.h`, `T_HouseArms.jpg`, `tools/armoury/houses.py` | Same arms on shield and flag at 5, 15, 50 and 200 m; slung shield on a ladder |
| Opening, moments, endings | `i9klz4`, `4aadf40` | `Core/StrandDirector.*`, `StrandStory.*`, `Content/StrandData/story.csv` | `-StrandDemo=0 -StrandStory -StrandEnd=40 -StrandWinner=0`, again with 3 and 4, and `-SiegeTour=0 -StrandStory`; men blocking the shot; skipping without a stray attack |
| Scorpions | `eqzakg`, `8ad8cdd` | `StrandScorpions.*`, `tools/battle/scorpion_crew.py` | A crew at 3, 8, 15 and 25 m; cost beside one scorpion |
| Jeyne Flowers | `biu92o`, `5015ef7` | See job 3 | On foot, on a ladder, on a horse; her shadow; scarf or braid through the shoulder plates |

**Done when** it compiles, every row has been looked at in the running game, and it holds 60 fps at 3840 × 2160 on the RX 9070 XT. Tick `PLAYTEST.md` only for what was seen working. Then point "Play Tumbleton" to it.

## 3. Seven playable characters

**Goal:** each playable person has the face, hair, armor and clothes of their painted portrait. Jeyne Flowers (0) is done and joined. The owner has seen her and has not yet said whether to carry on in the same direction.

| No. | Person | Kind | Reference on the PC |
|---|---|---|---|
| 1 | Pate of Longtable | Spear, Blacks | `H02-Pate-of-Longtable.png` |
| 2 | Ellyn Rivers | Bow, Blacks | `H03-Ellyn-Rivers.png` |
| 3 | Gaemon Waters | Rider of Ashwing | `H04-Gaemon-Waters.png` |
| 4 | Alys of Oldtown | Sword, Greens | `H05-Alys-of-Oldtown.png` |
| 5 | Wat the Pike | Spear, Greens | `H06-Wat-the-Pike.png` |
| 6 | Meg of Ashford | Bow, Greens | None; use the portrait |
| 7 | Aethan Flowers | Rider of Cindermaw | `H08-Aethan-Flowers.png` |

The references are in `<Code>\AGOT-test\unreal\Strand\References\Tumbleton\Originals\`. The menu portraits are `unreal/Strand/Content/Interface/Blacks.png` and `Greens.png`.

**How it works**

- `tools/faces/hero.py`: add an entry to `HEROES`, then `python tools/faces/hero.py NAME`. Writes `Content/StrandData/hero_N_head.smesh` and `Art/Textures/T_FaceHeroN_*.jpg`. It builds on `tools/faces/build.py` and `tools/heroes/`.
- `tools/battle/hero_armour.py`: add a function named after the person, like `jeyne()`, then `python tools/battle/hero_armour.py NAME`. Writes `hero_N_armour.smesh` and `hero_N_dress.smesh`. The shared cloth texture comes from `python tools/battle/hero_armour.py cloth`.
- `BuildHeroLooks` in `StrandBattle.cpp` picks the files up by number. Someone without files looks as before.

**Steps**

1. Improve Jeyne: darker hair with looser waves, and a clearer cut on her cheek.
2. Make 1, 2, 4, 5 and 6. The code should need no change.
3. Make 3 and 7. **`BuildHeroLooks` skips riders**, so they need new code as well as models.

Unused earlier work: `tools/heroes/` also holds a draft of Roderick Dustin, who is not playable. `tools/armoury/` keeps designs for named weapons that no current hero carries.

## 4. Cindermaw's own body

**Goal:** the Greens' dragon (`dragon_rust`) stops being a recolored Ashwing.

**State:** the body is finished as game files, in three detail levels of 160,000, 45,000 and 17,000 triangles. Nobody has seen it in Unreal. The tool is on `claude/project-thread-cwelnf` at `ca851ee`, which has the shared `5015ef7` merged in. That branch is **not** joined into the shared version yet.

**Get the files** in one of two ways:

- The owner downloads them from the Claude project's Library: `dragon-study/cindermaw`, with an `INSTALL.md`.
- Or build them on the PC, in about five minutes, from the repository root on that branch. Needs numpy, scipy, numba, scikit-image, xatlas, fast-simplification and Pillow.

  ```sh
  python tools/dragonkit/vermithor_head.py HEAD.npz .013 1
  python tools/dragonkit/vermithor_body.py BODY.npz .027
  python tools/dragonkit/game.py HEAD.npz BODY.npz FOLDER
  ```

  `FOLDER` is a staging project whose `Content/StrandData` holds the full 310-joint `dragon_rust.sbone`. `tools/battle/rebuild_mounts.py` makes that file from the supplied model on the PC. It also writes the old body again, so always run `game.py` after it.

**Install**

1. Use a copy of the game that has the full skeleton. Close the game and the editor if you started them.
2. Keep a copy of the present `dragon_rust*_hide.smesh`, `dragon_rust*_wingskin.smesh`, `T_Rust_Hide_*` and `T_Rust_WingSkin_*`.
3. Copy the six new meshes into `unreal/Strand/Content/StrandData` and the six 4096 textures into `unreal/Strand/Art/Textures`, then open the editor to import them.
4. Do not commit them. They do not fit the 54-joint stand-in that is tracked.

**Look at:** scales that stand out and don't look dented; wing color in sun and shade, and shimmer from far off; eye glow; the rider's seat; the collar on the neck; the view from the saddle; the step between detail levels; frame time.

## 5. Two inns and a stable

**State:** finished and baked. Its agent reports that every geometry and clearance check passed. The previews are Blender renders; nothing has been tried in Unreal. What is left is placing them, which is job 7.

**Read first:** `<Code>\AGOT-test\unreal\Strand\Saved\Scenery\Handoff\Landmarks\HANDOFF.md`. The pieces, previews and checks are in the same folder, with `south_stable_plan.json` and `.svg` showing solid and open ground for the collider.

- Generator: `<Code>\AGOT-test\tools\battlefield\town_landmarks.py`
- Brief: `<Code>\AGOT-test\unreal\Strand\References\Tumbleton\Briefs\01-Claude-Landmarks.md`

To bake and check again, from the root of `AGOT-test`, with the Python named in the folder's `env.sh`:

```sh
python tools/battlefield/town_landmarks.py unreal/Strand/Saved/Scenery/Handoff/Landmarks
python unreal/Strand/Saved/Scenery/Handoff/Landmarks/verify.py
```

## 6. Grass banks, hedgerows and muddy edges

**Brief:** `<Code>\AGOT-test\unreal\Strand\References\Tumbleton\Briefs\02-Environment-Verges.md`, written for another agent.

**State:** neither the generator nor its staging folder existed at 18:03 UTC. It was not one of the Claude tasks.

- To make: `tools/battlefield/town_verges.py`
- Staging: `unreal/Strand/Saved/Scenery/Handoff/Verges/`
- Pieces: `bank_low_a`, `bank_low_b`, `ditch_tuft`, `thorn_gap`, `root_skirt`, `yard_weeds` (all `.sprop`)

## 7. Map integration

**Brief:** `<Code>\AGOT-test\unreal\Strand\References\Tumbleton\Briefs\03-Map-Integration.md`. One agent owns it, along with every Unreal build and import on the PC. `StrandPlan.cpp` and the `StrandPlan*.h` files last changed between 17:11 and 18:01 UTC, so someone was working on them.

**For the landmarks from job 5:** the inns still use `market_inn` and the stable `market_refuge`, at `StrandPlan.cpp` lines 690 to 692. The positions are in `Core/StrandPlanSites.h`.

| Piece | East, north (m) | Turn | Scale |
|---|---|---|---|
| `badger_house` | -70, -48 | 180° | 1 |
| `caltrops_house` | 80, -35 | 105° | 0.92 |
| `south_stable` | 0, -146 | 180° | 1 |

The stable's entry in `StrandPlanSites.h` has turn 0 today, because the old warehouse opens the other way. Change it to 180 with the new piece, and update the collision.

## 8. Move the battle onto the new map

The map preview has no armies. The siege still uses the older ground and its own coordinates. A layout plan by an earlier Claude task is the PDF in `<Code>\AGOT-test\unreal\Strand\References\Tumbleton\`, and the preview already follows it: the town in the middle, open land all round, and a short broken bridge at the River Gate.

**The owner has to decide:**

1. Should the battle move to this map? It means new coordinates for the siege's walls, ladders, ditch, ram road and navigation, not a quick swap.
2. Should the kilometer-long stone bridge of the open battle go? The plan found nothing in the sources to support it.
3. Is the hidden side gate in the west, as in the book, or in the northeast, as in the television siege? The ram's road and the evacuation depend on it.

Settled: the Greens hold the town and the Blacks attack. Measure frame time with armies on a plain version first. 481 houses may be too many for 60 fps at 4K.

## 9. Playtest list

`unreal/Strand/PLAYTEST.md` holds the owner's reports from 24 December. Code for most of sections 1 to 3 is joined. These still seem to have no work done on them:

- Sway after holding a full draw, stronger arrows for consecutive hits, flame arrows
- Claw grabs and claw attacks by dragons

Tick an item only after seeing it work in the game.

---

## Finished with, or set aside

- The browser game in `src/` and the older invented battle are not developed further.
- The dragons Vermithor (as himself), Tessarion and Silverwing are not in the current game. Vermithor's sculpt became Cindermaw's body.
- The storyboard of 22 December no longer matches the game.
- `tools/field/HANDOFF.md`, `unreal/Strand/TUMBLETON_STATUS.md` and the text of pull request 1 describe older states.

## Never put on GitHub

The repository is public.

- The full dragon and rider files (53 at the last count), and anything built from them. The origin of the supplied dragon and knight models is unknown.
- `References/`, game captures, `Saved`, `Intermediate`, `Binaries`, `DerivedDataCache`
- The PC's own `Config/DefaultEngine.ini` and `DefaultInput.ini`, which can hold a security token
- Personal names, email addresses and paths

Never use a bulk `git add` in a folder on the PC.

## Running the engine-free tests

On Windows, from an x64 Visual Studio developer PowerShell in `unreal/Strand`, run `./Tests/CheckSiegeCore.ps1`. Elsewhere:

```sh
C=unreal/Strand/Source/Strand/Core
c++ -std=c++17 -O2 -I$C unreal/Strand/Tests/siege_test.cpp $C/*.cpp -o siege_test && ./siege_test 948
```

`beast`, `archery`, `grasp` and `siege_ladders` need the data folder as an argument, with the slash at the end: `unreal/Strand/Content/StrandData/`. `sim_test` plays whole battles and takes minutes.

## Pictures that are not on the PC or GitHub

Preview pictures are only in the owner's Claude project, in its Library. The owner can download them if you need them. The useful ones are `playable-characters/jeyne-flowers`, `siege-field`, `soldier-study/pictures`, `armoury/pictures`, `effects`, `horses`, `scorpions`, `menus-and-screens`, `tumbleton-map-plan` and `playtest/joined-codex`, plus `sound/tumbleton-siege-sound-sample.mp3`.
