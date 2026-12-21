# The Battle of Gullmarch Strand (Unreal Engine 5.8)

An original battle: 21,000 soldiers simulated one by one, two armies, eight playable people, two dragons and a rising tide.

**Not yet built or opened in Unreal.** Only the rules in `Source/Strand/Core` and the baked model data have been tested.

## First run (Windows)

1. Install Unreal Engine 5.8 and Visual Studio 2022 with "Game development with C++".
2. Right-click `Strand.uproject`, choose "Generate Visual Studio project files", then open it and accept the offer to build.
3. The first time, the editor imports the textures and makes the materials (`Content/Python/init_unreal.py`). Wait for "ready" in the Output Log.
4. Press Play. The map is empty on purpose: the game builds the battlefield itself.

## Where things are

- `Source/Strand/Core`: the battle, fighters and dragons in plain C++, with no engine types.
- `Source/Strand/StrandBattle.*`: draws it all, reads the controls and moves the camera.
- `Source/Strand/StrandGameMode.*`: menu, battle display, pause and result.
- `Art`: source models. After changing them, run `python3 tools/battle/bake_unreal.py` from the repository root (needs numpy).
- `Tests/sim_test.cpp`: run the rules without Unreal; the command is at the top of the file.

## Known gaps

No sound. Playable people use their army's soldier model. Fire and dust are simple cards.
Fallen soldiers stay on the field. The browser prototype (`battle.html`) is the reference for how it should play.
