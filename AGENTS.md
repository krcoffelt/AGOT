# Rules for every agent that works on this game

There is **one version of the game**: the Unreal project in `unreal/Strand`, on the branch `claude/project-thread-w8szrw`. Its owner asked for this. A folder on a PC is only a copy of that branch, whatever a note in the folder says. Codex, Claude and anyone else build on that version, and never on a copy of their own.

The rules for units, events, ground, models and frame time are in [TEAM.md](unreal/Strand/TEAM.md). If the two files disagree, this one wins.

## Before you start

1. Run `git fetch origin claude/project-thread-w8szrw` and start from its newest commit. If your folder is behind, bring it up to date before you change anything.
2. Look at `git status` and at recent file times. Files that you didn't write are somebody else's work in progress: leave them alone, and don't overwrite, reset, stash or clean them.
3. Find out whether the part you want to make already exists (see the table below). If it does, improve it.

## While you work

- Work on a branch of your own, in small steps. Commit after each step that works, and push it the same day. Work that exists only in a folder on one PC can't be joined.
- One system for each job. Don't add a second one beside the first. If yours is better, replace the old one, delete it and say so in the commit.
- Bring in the newest shared version at least every two hours, and always before you ask for your work to be joined.
- Only one copy of the game runs on the PC at a time. Two at once spoil each other's frame times. Close only the copies that you started.

## Joining

- One agent joins everything into `claude/project-thread-w8szrw`: the Claude session that owns the battle. Everyone else pushes to their own branch and asks. Never force-push the shared branch.
- When two versions of one thing exist, the better one stays. Judge by, in this order: it runs without a crash, it looks closer to a AAA game in pictures of the same scene, it holds 60 fps at 3840 × 2160, and it is easier to change. Take good ideas from the other one, then delete it.
- Before joining: the engine-free tests in `unreal/Strand/Tests` that touch the change pass, the Unreal project compiles, and new things have been looked at in the running game.
- The PC's "Play Tumbleton" shortcut opens only a version that a play check has passed.

## Which part does which job

| Job | The one place for it |
|---|---|
| Battle rules, company sizes, morale | `Core/StrandSim`, `Core/StrandHost`, `Core/StrandCaptain` |
| The nine-phase siege: its phases, wall engine, ditch, families | `Core/StrandSiege`, `Core/StrandSiegeArmies`, `StrandAssault.inl`, `tools/battlefield/siege_works.py` |
| Climbing and carrying ladders in both battles; ladders and ram in the open one | `Core/StrandClimb.h`, `Core/StrandStorm` |
| Playable people and dragons | `Core/StrandHeroes`, `Core/StrandDeeds` |
| Dragon bodies, landing, biting | `Core/StrandBeast`, `Core/StrandClaws` |
| Whose arms a company bears, on banner and shields | `Core/StrandHouses.h`, `tools/armoury/houses.py` |
| The player's bow: sway, hit streak, fire arrows | `Core/StrandArchery.h`, `HoldBow` and `LooseBow` in `Core/StrandHeroes` |
| Horses and riders | `Core/StrandHorse`, `Core/StrandSaddle`, `StrandCavalry` |
| Dragonfire, smoke, dust, sparks, fires | `Core/StrandFx`, `StrandEffects` |
| Clouds | `Core/StrandCloud`, `StrandClouds` |
| Ground, grass, trees, water | `Core/StrandGround`, `StrandField`, `StrandMeadow.h` |
| Town, castle, bridge, camp | `Core/StrandTown`, `StrandTownKit`, `StrandPieces`, `Art/Town` |
| Castle scorpions | `Core/StrandScorpion`, `StrandScorpions` |
| Soldiers up close, faces, armour | `StrandTroupe`, `StrandCast.h`, `Core/StrandFigure.h`, `Core/StrandFaces.h` |
| The playable people's own heads, armour and clothes | `tools/faces/hero.py`, `tools/battle/hero_armour.py`, `BuildHeroLooks` in `StrandBattle`; in the saddle `tools/battle/rider_seat.py`, `BuildRiders` in `StrandMounts` |
| The scene before a battle, the big moments in it and the scene after it, in both battles | `Core/StrandDirector`, `StrandStory`, `AStrandHUD::Scene`, `Content/StrandData/story.csv` |
| Screens and settings | `StrandScreens`, `StrandSettings` |
| Sound and voices | `Core/StrandSoundscape`, `Core/StrandDialogue`, `StrandSound` |

Paths are under `unreal/Strand/Source/Strand`, except `Art/Town`, which is under `unreal/Strand`.

## What the game is

- The First Battle of Tumbleton, at true scale. The Greens (side 1) defend the town and castle. The Blacks (side 0) attack.
- Two ways to play it, chosen in the menu: the siege, in nine phases, and the open battle, in which both armies fight freely from the camp to the castle. They share one town, one set of models, one set of effects. `Town::IsSiege()` and `Sim->Story` tell them apart.
- Everything stands where the town plan says: `Core/StrandPlan*.h` holds the plan, `Core/StrandPlace.h` turns it into the battle's own coordinates.
- Unreal Engine only. The older browser game in `src` is not developed further.
- 60 frames per second at 3840 × 2160 on a Radeon RX 9070 XT.
- Keyboard and mouse, and a DualSense, for everything the player can do.

## Never commit

This repository is public.

- Keys, tokens, passwords, personal paths or names. That includes the security token that the Unreal editor writes into `Config/DefaultEngine.ini` and `Config/DefaultInput.ini`.
- Asset packs, and models whose licence isn't known, such as the full-detail dragons and riders built from supplied models. They stay on the PC. The small stand-ins that are tracked keep the project working without them.
- Pictures of the game, builds, and the folders `Saved`, `Intermediate`, `Binaries` and `DerivedDataCache`.

New files from elsewhere need a line beside them that says where they came from and under which licence.
