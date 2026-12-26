# First Tumbleton

## One continuous battle

Choose a side and a fighter. Both armies fight for the same town. The northern ladder teams and western ram operate at the same time. A breach changes which roads are open, the fighting moves to the market, and the survivors need a way out. Your side changes your duties. Reaching the castle is no longer a separate victory condition on the normal launch.

The public roster contains 4,200 attackers and 3,150 defenders. This is a play balance choice. The old simulation with five capture points came from an earlier field prototype. Its command-line tests still run on the same site.

## Playing on Windows

Run **Play-Tumbleton.cmd** to choose a side and a fighter in the First Battle of Tumbleton. The same battle runs continuously from muster through the siege and evacuation. Play-Melee and Play-Field start directly on opposite sides. Play-4K starts mounted. All use the local UE 5.9 Development Editor build and respect UE_5_9_ROOT. The town walk is an inspection camera on the same site. The old five-objective simulation remains available to developers through the StrandField, StrandDemo and StrandMelee test flags.

From this folder in PowerShell, rebuild if needed.

```powershell
& "$HOME/Epic Games/UE_5.9/Engine/Build/BatchFiles/Build.bat" StrandEditor Win64 Development "-Project=$((Resolve-Path Strand.uproject).Path)" -WaitMutex -NoHotReloadFromIDE
./Play-Tumbleton.cmd -SiegeHero=0 -SiegeDuty=0 -StrandFirstPerson
./Play-Tumbleton.cmd -SiegeHero=4 -SiegeDuty=1 -SiegePhase=2
./Play-Tumbleton.cmd -SiegeHero=3 -SiegePhase=5
```

Run one launch command at a time. Leave out `-SiegePhase` for continuous play. Phase numbers 1 to 9 advance a seeded battle from muster using AI until the requested phase. Loading a late start can take several seconds. These starts include losses, fires, access and crew progress. Picking a different fighter in the pause menu restarts the scenario. A death in combat respawns the same role after five seconds and preserves the battle.

| Hero | Blacks | Hero | Greens |
|---|---|---|---|
| 0 | Jeyne, shield and blade | 4 | Alys, shield and blade |
| 1 | Pate, spear | 5 | Wat, spear |
| 2 | Ellyn, bow | 6 | Meg, bow |
| 3 | Gaemon on Ashwing | 7 | Aethan, grounded rider on foot |

| Duty | Attackers | Defenders |
|---|---|---|
| 0 | West ladder | West stair |
| 1 | Archer line | Wall engine |
| 2 | Ram escort | Western postern |
| 3 | Mounted centre | Market square |

The first eleven seconds are deployment. Cycling duty relocates the fighter to the selected muster station. A signal shortens deployment. The two bow roles start at duty 1. The flying rider keeps the reins throughout play.

## Controls

| Action | Keyboard and mouse | DualSense |
|---|---|---|
| Walk, steer, fly | WASD, mouse | Left and right sticks |
| Run or surge | Shift | L3 |
| Strike, draw and release bow, fire engine or breathe fire | Left mouse | R2 |
| Guard, aim bow, orbit mount | Right mouse | L2 |
| Dodge | Space | Circle |
| Change view | V | R3 |
| Charge, follow, hold | Q, F, E | D-pad up, left, down |
| Cycle muster station or engine target | Tab | Triangle |
| Use or work nearby objective | Hold R | Hold Cross |
| Alternate action, oil or halt column | Ctrl with R | R1 with Cross |
| Stop work, leave engine, back down ladder | X | Square |
| Pause | Esc | Options |

Release use between actions. Mount and dismount with a fresh press. Engine targeting cycles west ladder, east ladder, ram and dragon. The engine has a reload delay and a shared store of bolts. The D-pad also selects fighters in menus.

## Fighting along the route

1. **Muster**. Look for the standards above the camp. A scout explains the delay. Cycle duty first. Signal from the selected station or wait for the advance.
2. **Charge**. Keep a shield up as volleys arrive. Stay alongside the ladder to help it move. The ram travels along the western approach. Mounted troops wait until the main doors fail.
3. **Trap**. Watch the ditch behind the first wave. Quench a section from close range. A west crossing lets the rear ranks catch up. Defenders can spend oil or stones over the front.
4. **Battlements**. At the foot, help raise the ladder. Once upright press use within two metres. Wait for space between climbers. Back down with S or Square. Cross the walk behind the gate towers to the beam. Stairs descend at the two breaks either side of the gate. Opening the wicket admits infantry.
5. **Breach**. Ashwing's rider must burn the hoardings above the ladder heads, then hit the doors below the arch after the yard clears. Approach from the field and release fire to try again. Other roles leave these passes to the AI.
6. **Apparent victory**. Ride the main road or take the side lanes past the carts. Help the rider near the inn, work the square standard, build a barricade or open the shelter. The shelter entrance faces the gate.
7. **Betrayal**. Sound a warning while the reserve still has time to scatter. The betrayal always comes from an AI rider.
8. **Inferno**. Watch the call for the direction of each pass. Use near survivors or burning districts. Clear collapsed beams on the west side of the square. Ashwing can interrupt a pass by aiming at the rogue within range.
9. **Retreat**. Return down the market road and through the arch, or follow the west road to the postern. Get beyond the approaches or work the rearguard for twelve seconds. The rider can cover the column for ten seconds or fly north past the gate. The results wait for civilian resolution or the evacuation cutoff. Missing people are counted separately from confirmed deaths.

## Reference and implementation notes

The opening follows the supplied brief and stills. The [linked clip](https://www.youtube.com/watch?v=ywRElRSmbRo) was unavailable for direct review. The [Sky episode account](https://www.sky.com/watch/house-of-the-dragon/season-3-episode-8-explained) sets the occupation, attack, missing rider, betrayal of the reserve and subsequent attacks on both armies. The [production account of the opening](https://screenrealm.com/house-of-the-dragon-season-3-finale-behind-the-scenes/) also describes the ladder attack and concealed burning ditch. The fighters, rescue tasks, routes, encounters and staging here are game adaptations. The visual references informed low viewpoints, broken ranks, smoke, standards and contrasts between daylight and fire.

[English Heritage on medieval siege warfare](https://www.english-heritage.org.uk/learn/story-of-england/medieval/siege-warfare/) informed the ram, covering fire, fighting platforms and wall defense. The [Met's visored bascinet](https://www.metmuseum.org/art/collection/search/21986) provides a reference for the pointed helmet and mail silhouette. The modular meshes are authored locally. Run `python tools/battlefield/siege_town.py unreal/Strand/Art/Town` from the repository root with NumPy installed to rebuild the siege works and houses, and `python tools/field/siege.py` for the horse and the townsfolk.

## Files for maintainers

- **Source/Strand/Core/StrandSiege.h and .cpp** hold phase progression, companies, climbing, jobs, access, pilots, signals and evacuees.
- **Core/StrandSim.h and .cpp, StrandHeroes.cpp, StrandGround.cpp, StrandTown.h and .cpp, StrandFx.cpp** integrate siege movement, collision, attacks, terrain, fire and the field fallback.
- **Source/Strand/StrandBattle.h and .cpp, StrandAssault.inl, StrandScreens.cpp, StrandPad.cpp** bind the simulation to Unreal, rendering, cameras, menus, fixtures and capture.
- **tools/battlefield/siege_works.py** builds the ladders, ram, wall engine, walkways, screens, ditch and houses as Nanite pieces in **Art/Town**. **tools/field/siege.py** builds the three **Content/StrandData/field_siege_*_lod0.smesh** assets for the horse and the townsfolk. The existing town generator and material remain in use.
- **Play-Melee.cmd, Play-Tumbleton.cmd, Play-Field.cmd**, the existing 4K wrapper, **Tests/CheckSiege.ps1, Tests/CheckSiegeCore.ps1, Tests/siege_test.cpp, Tests/siege_columns_test.cpp, Tests/siege_flight_test.cpp and Tests/siege_roles_test.cpp** provide start and test paths. **Tests/CheckDualSense.ps1** and **Tests/MeasureRendering.ps1** explicitly select the legacy field.
- The pre-siege source snapshot and original working tree status are in **Saved/BeforeSiege**. Existing unrelated local changes were retained.

## Repeating checks

From an x64 Visual Studio developer PowerShell run `./Tests/CheckSiegeCore.ps1`. It compiles the simulation, role, column, flight and gamepad tests into Saved/SiegeChecks and runs the scenario matrix. The siege test takes a numeric seed followed by an optional mode.

| Mode | Intervention |
|---|---|
| no mode | Ordinary AI run |
| g | Quenched west trench |
| d | Garrison assigned to postern |
| b | Leave barricade standing |
| c | Remove barricade twelve seconds into the inferno |
| k | Destroy ram crew, knock down occupied ladder |
| f | Knock down both occupied ladders |
| n | No intervention, for an optional third argument of 30 or 60 steps per second |
| a | Miss a breach run, warn camp, protect crossing and shelter civilians |

In PowerShell run `./Tests/CheckSiege.ps1` for both uninterrupted Unreal tours and the control fixtures. Use `-Runs Field` for the reference scenario. Use `-Runs Black -Film` for the frame sequence. Film files go to Saved/SiegeReel. Normal tours write phase captures to Saved/Screenshots/WindowsEditor. The test driver uses scripted fighter input and observer cameras. It never runs on an ordinary launch.
