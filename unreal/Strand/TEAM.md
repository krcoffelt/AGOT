# Working on the Unreal game together

The battle thread owns this project, merges everyone's branches and runs all tests on the PC. Branch from `claude/project-thread-w8szrw`, push to your own branch only, and merge from it often. The rules for one shared version are in [AGENTS.md](../../AGENTS.md), which wins over this file.

## Who owns what

| Area | Files | Calls you add to `StrandBattle` |
|---|---|---|
| Battle rules, heroes, camera, controls, crowd, close-up characters | `Core/StrandSim.*`, `Core/StrandHeroes.*`, `StrandBattle.*`, `StrandTroupe.*`, `StrandAnim.*`, `StrandCast.h`, `StrandCrowdBake.cpp`, `StrandAssets.*` | battle thread only |
| Battlefield | new `StrandField.*`, new `Core/StrandGround.*`, `Content/Python/strand_field.py` | `Field.Open`, `Field.Frame` |
| Effects | new `StrandEffects.*`, `Content/Python/strand_effects.py` | `Effects.Open`, `Effects.Event`, `Effects.Frame` |
| Sound | new `StrandSound.*`, `Content/Python/strand_sound.py`, `Art/Sound` | `Sound.Open`, `Sound.Tick` before `ReadEvents` |
| Screens | new `StrandScreens.*` (take `AStrandHUD` out of `StrandGameMode.*`) | the additions listed below |
| People | `Art/People`, `tools/battlekit` | none |
| Dragons | `Art/Dragons` | none |
| Arms of the houses on banners and shields | `Core/StrandHouses.h`, `Art/Textures/T_HouseArms.jpg`, `SHIELD_ARMS` in `strand_surfaces.py`, `FLAG_COLOUR` in `init_unreal.py`, `tools/armoury` | none |

In files you do not own, change only the lines that hook you in. Each Python file is called by one line at the end of `build()` in `init_unreal.py`. Never commit the editor's own changes to `DefaultEngine.ini` or `DefaultInput.ini`, and never commit bought or downloaded packs.

## Units

The rules use metres: x between the armies, z from dunes to sea, y up. Yaw 0 looks along +z, and heading is (sin yaw, cos yaw). `ToUnreal(x, y, z)` gives Unreal centimetres. In Unreal, models face +Y when `Turn` is 0.

## Events

`Sim->Events` is filled by `Sim->Step` and cleared at the end of `ReadEvents`. The list and its meaning are at the top of `Core/StrandSim.h`:

- `Blow`: a weapon arrives. `Met` says at what: `Air`, `Weapon`, `Shield`, `Armour` or `Flesh`. `Strength` is 0 to 1, `Side` is the striker's, `Index` is the man struck (or the striker, for `Air`; the player is `Sim->Count`), `bKilled` says whether it killed. X, Y, Z is the contact point at weapon height and VX, VZ the way the force went.
- `Fall`: a body lands, `bKilled` false if he will get up. `Loose`: an archer shoots. `ArrowHit`: an arrow in a man.
- `ArrowStuck`, `PlayerArrow`, `Charge`, `Rout`, `PointTaken`.
- The first four are sent only within 90 m of the camera. Everything farther is a crowd layer.

Read any array in `FBattle`; change none. `Act` and `ActT` say what each man is doing and how far through it he is. A blow lands at `ActT` 0.5. `Phase` turns once every two steps (2.51 m).

## Rules for the ground

- `HeightAt` is the only ground for soldiers, arrows, dragons and cameras. Change `RawHeight` and keep the field size, the 4 m grid, the tide, the shore line, the hold points, the bridge line and the muster areas (x from 150 to 260 on both sides) fairly level.
- Climbing slows men by about half per metre of rise over 1.5 m, and blows from higher ground carry more. Keep fighting ground under 25 degrees.
- Water deeper than 0.5 m drowns men who are knocked down, and deeper than 1.55 m anyone. Creeks on the way to the enemy must stay under 1 m at the opening tide.
- Obstacles: put fixed circles and boxes in `Core/StrandGround.*` with a `bool Clear(float& X, float& Z, float Radius)` that uses a grid, and call it from inside `PierPush` so that everything respects it. It runs for up to 21,000 people a frame: 0.2 ms at most.
- The visible ground must collide (`WorldStatic`), because people near the camera fall as ragdolls.
- Run `Tests/sim_test.cpp` on seeds 1 to 4 after any change to the ground. Each side should be able to win.

## Models

- People: one skeleton with Unreal's names, FBX, clips in place, contact at 50%. Close characters up to 60,000 triangles at the first detail level, then 20,000 and 6,000; crowd levels 6,000, 2,000, 600 and 150.
- Dragons: FBX, centimetres, Z up, facing +X is fine (`Turn` 90). Keep today's size, mouth and saddle points in `Art/manifest.json`, or tell the battle thread the new ones. Four detail levels: 150,000, 60,000, 20,000 and 6,000. No Nanite on skeletal meshes for now. Bones or sockets named `saddle` and `mouth`, and a first neck bone that can be named as `Waist`, so that `Breathe` can play over any wing beat. Loops: `Fly`, `Glide`, `Dive`, `Breathe`, `Idle`. Single clips: `Bite`, `Roar`, `Land`, `Death`.

## Frame time at 2560x1440 on a Radeon RX 9070 XT

The whole frame has 16.6 ms on the game thread, draw thread and graphics card alike.

| | Game thread | Graphics card |
|---|---|---|
| Battle rules, crowd, close-up people | 6.0 ms | 4.5 ms with their shadows |
| Battlefield, water, sky, light, clouds, fog | 0.3 ms | 6.0 ms |
| Effects | 0.3 ms | 2.0 ms, never above 3.0 |
| Dragons | 0.2 ms | 0.8 ms |
| Sound | 0.3 ms | none |
| Screens | 0.2 ms | 0.3 ms |

Each saving has a switch, so that it can be measured alone. Those read when a battle opens go on the command line as `-dpcvars=Strand.FarWoods=0`.

| Switch | On | Off | Read |
|---|---|---|---|
| `Strand.CrowdDetail` | 1: lighter soldiers from 26 to 46 m and beyond 260 m, simpler shadows from 26 to 38 m | 0 | every frame |
| `Strand.GrassTiles` | 1: grass and bushes in squares of 72 m, far squares left out whole | 0 | when a battle opens |
| `Strand.FarWoods` | 1: fewer, broader trees on hills more than 400 m outside the field | 0 | when a battle opens |
| `Strand.SmallThings` | 450: small town pieces drawn out to 450 times their radius, at least 140 m | 0 | when a battle opens |
| `Strand.VillageDetail` | 1: lighter townspeople from 9 m on, none behind the camera, birds without shadows, standing workers sent once | 0 | every frame; the birds when a battle opens |
| `Strand.FarAir` | 1: softer, mistier distance | 0 | when a battle opens |
| `gc.TimeBetweenPurgingPendingKillObjects` | 900: tidying up waits for the pause page or the menu | 61.1 | always |

Anything that moves in large numbers needs `SetAffectDynamicIndirectLighting(false)`: without it Lumen cost 5.6 ms.

## Asking for a test run

Push to your branch, then message the battle thread with the commit, what to look at, which person to play (`-StrandDemo=0` to `7`, or `-1` for the menu) and any camera positions. Tests run one at a time, in the order asked. You get back build errors, frame times and a description of the pictures. Merge the newest battle branch before you ask.
