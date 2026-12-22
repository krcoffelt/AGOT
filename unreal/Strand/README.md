# The First Battle of Tumbleton (Unreal Engine 5.9)

An original battle: 21,000 soldiers simulated one by one, two armies, eight playable people, two dragons and a rising tide.

**Early.** It builds and starts in Unreal 5.9. On a Radeon RX 9070 XT it holds about 59 frames a second at 2560x1440 while the armies meet (measured before the combat rewrite).

## First run (Windows)

1. Install Unreal Engine 5.9 and Visual Studio 2026 with "Desktop development with C++", "Game development with C++", and the MSVC v14.50 build tools and Windows 11 SDK 10.0.26100 under Individual components. Unreal 5.9 does not support the 14.51 tools.
2. Right-click `Strand.uproject`, choose "Generate Visual Studio project files", then open it and accept the offer to build.
3. The first time, the editor imports the textures and makes the materials (`Content/Python/init_unreal.py`). Wait for "ready" in the Output Log.
4. Press Play. The map is empty on purpose: the game builds the battlefield itself.

## Where things are

- `Source/Strand/Core`: the battle, fighters and dragons in plain C++, with no engine types.
- `Source/Strand/StrandBattle.*`: draws it all, reads the controls and moves the camera.
- `Source/Strand/StrandCast.h`: the settings for outside characters. `StrandTroupe.*` hands them out near the camera, `StrandAnim.*` poses them and `StrandCrowdBake.cpp` makes the crowd version.
- `Source/Strand/StrandEffects.*` and `Core/StrandFx.*`: dragonfire, sparks, blood, arrows, mud and dust. The textures are simulated by `tools/effects/make_sheets.py`, the materials written by `Content/Python/strand_effects.py`, and `tools/effects/preview.cpp` shows the result without Unreal. `Core/StrandTownFire.*` decides which houses catch, how fire spreads and when a roof falls; `Tests/townfire_test.cpp` checks it.
- `Source/Strand/StrandStory.*` and `Core/StrandDirector.*`: the opening scene, the big moments and the endings. Their words are in `Content/StrandData/story.csv`; `Tests/director_test.cpp` checks them without Unreal.
- `Source/Strand/StrandScreens.*`: menus, settings, battle display, orders, pause and result, drawn with `StrandPen.*`. Their words, both armies' colours and the lettering are in `Content/StrandData/screens`; the emblems and signs are drawn by `tools/screens/make_signs.py`. `StrandOptions.*` holds what the player chose in the settings.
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

## Unattended test

`UnrealEditor.exe Strand.uproject -game -windowed -ResX=2560 -ResY=1440 -StrandDemo=0` plays the first person by itself, saves a picture every 20 seconds under `Saved/Screenshots` and logs frame times on lines that start with `StrandDemo:`. Use 0 to 7 for each person and -1 for the menu.

The unattended test skips the opening. Add `-StrandStory` to play it and take a picture every 2 seconds of each scene, and `-StrandEnd=100 -StrandWinner=0` to end the battle after 100 seconds with a win for the Wardens (1: the Levy).

Add `-StrandScreens` to photograph every screen: with `-StrandDemo=-1` the menus and settings in the first minute, with `0` to `7` the orders, fallen, question, pause and result screens after 45 seconds of battle.

Working in more than one thread? Read `TEAM.md` first.

## Known gaps

Sound has not been heard in Unreal yet; `python3 tools/sound/render_battle.py` plays back what it should be. Until outside characters are chosen, playable people use their army's soldier model and dragons have no riders.
Fallen soldiers stay on the field.
