# Working on the Unreal game together

The battle thread owns this project, merges everyone's branches and runs all tests on the PC. Branch from `claude/project-thread-w8szrw`, push to your own branch only, and merge from it often. This file wins over earlier messages.

## The battle: First Tumbleton

Kyle chose this one: the First Battle of Tumbleton, 130 AC, from *Fire & Blood*. It replaces Gullmarch Strand everywhere. File and class names that say Strand stay as they are.

Marks: **[B]** in the book according to A Wiki of Ice and Fire, checked 22 December 2026; the book itself was not. **[S]** the wiki calls it semi-canon. **[M]** from memory, unchecked. **[O]** ours, because no source we read says. Do not present [O] or [M] as fact in anything the player reads.

### What we do not copy

No actor's face or voice, nothing designed for the shows (armour, crowns, dragons, castles, banners as drawn there), none of their music or lines, no passages from the book, no logos or official titles. Write captions in our own words. It is an unofficial fan game and says so on the title screen. The sack after the battle is not shown and nobody attacks townspeople: the game ends when the gates open. Prince Daeron was 15 or 16 [B]; we show a grown man of about 20 [O].

### The armies

| | Blacks, for Queen Rhaenyra (side 0, x below 0, was the Wardens) | Greens, for King Aegon II (side 1, x above 0, was the Levy) |
|---|---|---|
| Men | 9,000. One account says nearly 9,000, others 6,000 to 12,000 [B] | 12,000 [O]. The source says only significantly more than 9,000 [B] |
| Who | rivermen under Ser Garibald Grey, about 6,000 [B]; Lord Dustin's Winter Wolves, 600 here [O], the rest of 2,000 who marched [B]; Robb Rivers's bowmen [B]; Tumbleton's garrison, 40 at most [B] | Lord Ormund Hightower's host. In the whole war it had 1,000 knights, 1,000 archers, 3,000 men-at-arms and thousands of looser foot [B] |
| Look | mended, mismatched: dented plate and mail on rivermen [B for Grey], old mail and ragged skins on the northmen, with axes, mauls, spiked maces and old iron swords [B] | richer and more alike: clean mail, smoke grey surcoats, white tower shields [O] |
| Colours to read at a distance [O] | black and deep red, with Dustin yellow and Blackwood scarlet as accents | smoke grey and white, with green cloaks and pennons |

Banners:

- Blacks: House Dustin, two rusted longaxes with black shafts crossed on yellow, a black crown between the points [B]. House Blackwood, a flock of black ravens on scarlet around a dead white weirwood on a black shield [B]. House Footly, silver caltrops scattered on black [S]. Queen Rhaenyra, quarterly: the red three-headed dragon on black twice, the Arryn moon and falcon, the Velaryon seahorse [M]. House Grey and Pate have no recorded arms: plain dark red [O].
- Greens: House Hightower, a white tower topped with flames on smoke grey [B]. House Roxton, a saltire of interlocked gold rings on sky blue [S]. House Peake, three black castles on orange [B]. King Aegon II, a golden three-headed dragon on black [M].

### The eight playable people

| Slot | Person | Fights with | Known | Ours [O] |
|---|---|---|---|---|
| 0 black | Lord Roderick Dustin, "Roddy the Ruin", of the Winter Wolves | sword and shield | old, hoary and scarred, savage in a fight, carries a warhorn, shield, helm [B]; sword [B from his own words] | about 65, broad, long white beard, pale grey eyes, old mail under wolfskin, yellow on the shield |
| 1 black | Ser Pate of Longleaf, "the Lionslayer" | spear | a knight of the riverlands [B] | about 35, lean, cropped brown hair, brown eyes, broken nose, plain mail, dark red surcoat |
| 2 black | Red Robb Rivers, "the Bowman of Raventree" | longbow | a bastard of House Blackwood, said to be the best archer in Westeros [B] | about 30, long-limbed, dark red hair and short beard, green eyes, brigandine, raven feathers, scarlet hood |
| 3 black | Hugh Hammer | rides Vermithor | very big and tall, hands that twist steel bars, a blacksmith's bastard, warhammer [B] | about 30, white-blond cropped hair, violet eyes, burn scars on the forearms, blacksmith's leather under heavy plate |
| 4 green | Lord Ormund Hightower | sword and shield, the Valyrian steel sword Vigilance [B] | commander of the host [B] | about 45, tall, grey-brown hair, trimmed beard, grey eyes, fine plate, white tower on grey |
| 5 green | Ser Bryndon Hightower | longaxe [B], in the spear slot | Ormund's cousin, foremost knight of Oldtown [B] | about 35, heavy shoulders, fair hair, blue eyes, full plate, no shield |
| 6 green | Harlon Vyne, captain of the Hightower archers | longbow | not in the book: we found no named green archer | about 40, dark skin, shaved head, brown eyes, padded coat, kettle hat, green scarf |
| 7 green | Prince Daeron Targaryen, "the Daring" | rides Tessarion | handsome, gentle, with his family's coloring, knighted with Vigilance [B] | about 20, silver-gold hair to the jaw, violet eyes, light blue-black plate with copper trim |

Accounts differ on numbers, not on these people. Build order: Roderick Dustin first, then Ormund, Bryndon, Robb, Hugh, Daeron, Pate, Harlon. Others who appear but are not played: Ser Garibald Grey (dented plate and mail [B], leads the first attack), Ser Jon Roxton (longsword Orphan-Maker [B]), Ulf White (white hair, a drinker [B], rides Silverwing).

### The dragons

| | Colours | Size | Fire |
|---|---|---|---|
| Tessarion, green, Daeron | cobalt wings; copper claws, crest and belly [B] | a third of Vermithor [B]; about 13 m long here [O] | cobalt blue [B] |
| Vermithor, black at first, Hugh | bronze, with great tan wings [B] | the largest here, nearly 100 years old [B]; about 38 m long [O] | red and gold: uncertain in the source |
| Silverwing, black at first, Ulf | silver [B] | a little smaller than Vermithor, about 34 m [O] | pale blue, possible in the source; keep it whiter than Tessarion's |

The bronze sculpt becomes Vermithor (`dragon_rust` becomes `dragon_vermithor`) and today's pale one gives way to Tessarion (`dragon_tessarion`). Silverwing (`dragon_silverwing`) comes last. Two legs and two wings. The rules handle three dragons and their new sizes; send mouth, saddle and chest in metres.

### The ground

[B]: a market town at the headwaters of the Mander, with walls, at least one gate and a postern, shops, inns and septs, and a small, sturdy castle overlooking it. Everything else here is [O]. Same axes and field size as before.

- **Town**: the wall runs along x = -330, from z = -260 to the river. Main gate at z = 0, postern at z = -190. Wall about 8 m high with towers. Roofs behind it to x = -620, with the castle on a rise at x = -520, z = -230. Nobody fights inside; it can burn.
- **River**: the Mander replaces the sea. Bank at z = 300, about 60 m wide, far bank of meadow and willows. Deep in the middle, one ford at x = 30. The water level is fixed; there is no tide.
- **Meadows** between: hay stubble and pasture, trampled mud, hedges, ditches, a cart road from the gate to the camp, a few burned farmsteads. The creeks, marsh edge, craters, mud, grass and stones made so far can stay where they suit. Wrecks, sea piers, sand and dunes go; the stone spans can become one broken bridge by the ford.
- **Hills**: low downs along z below -350, where the dunes were.
- **Green camp**: x above 330, tents and wagons, and Lord Ormund's standard on a low rise at x = 300, z = -90.
- **Hold points**, same circles as now: Windmill Rise (-10, -230), the Cart Road (0, 0), the Ford (30, 215).
- Weather: early morning after rain, low sun behind the blacks, storm clouds inland. No season or hour is recorded.

### The order of events

The order is from the source. The times are [O] and fit a battle of about seven minutes.

1. 0:00 Grey's rivermen march out against the host. Hightower archers thin them. About 1:05 the lines meet.
2. 1:20 Lord Dustin and the Winter Wolves run out of the postern toward Ormund, whose household follows his heavy foot. 1:35 the Hightower heavy foot charge. We have no horses yet; riders are a later job.
3. About 3:50 to 4:15 the Wolves reach Ormund. Dustin loses his shield arm to Bryndon, kills Bryndon and Ormund, and dies.
4. When Ormund falls, or at 4:00, Daeron and Tessarion cross the field and burn the blacks outside the walls. Pate is ridden down, and Grey is burned.
5. 45 seconds later Ulf and Hugh change sides. Silverwing and Vermithor set the town alight.
6. About 6:00 to 6:30 the gates are opened from inside. The greens have won.

The times are constants in `Core/StrandTale.h`. If Dustin is the player the Wolves come out at 0:25.

Two ways to play: **As it was written** keeps these events and their outcome. **Your battle** (the default) lets the fight decide who lives and who wins: Dustin or Ormund may survive, and the betrayal still comes unless the player is Hugh, who is asked to choose. The battle thread builds both.

In code: `AStrandBattle::Mode` is `EMode::Yours` or `EMode::Written`, set before `Begin` (`-StrandWritten` on the command line). `Tale.Choice` is `Asking` for 15 seconds while Hugh has to choose, `Tale.ChoiceLeft` counts down, and `Tale.Choose(bTurn)` answers; the screens do that through `Ask`. No answer keeps faith. Use `MySide()` and not `Hero().Side`, because Hugh can change sides. `Dragons` is a list of three in the order Tessarion, Vermithor, Silverwing (`EDragon`), and `Breeds` has their names, riders, lengths and strength.

### Who changes what

- Battle: names, slots, three dragons, the sally, the betrayal, river for tide, the two modes, new balance.
- Battlefield: the ground above. Keep `HeightAt`, `Clear` and the hold points' positions; I will replace `TideAt` with a fixed water level.
- Soldiers, heroes and arms: the looks and banners above. Skeleton, clips, file names and limits stay. Today's Warden becomes a black riverman in new colours; then a Hightower man-at-arms, then a Winter Wolf.
- Dragons: the three above. Effects: Tessarion cobalt, Vermithor red and gold, Silverwing whiter blue, burning roofs in the town. Sound: no surf; river, bells, a northern warhorn and a burning town. Screens and story: new title, names, both modes, the choice for Hugh, and captions in our own words.

## Who owns what

| Area | Files | Calls you add to `StrandBattle` |
|---|---|---|
| Battle rules, heroes, camera, controls, crowd, close-up characters | `Core/StrandSim.*`, `Core/StrandHeroes.*`, `Core/StrandTale.*`, `StrandBattle.*`, `StrandTroupe.*`, `StrandAnim.*`, `StrandCast.h`, `StrandCrowdBake.cpp`, `StrandAssets.*` | battle thread only |
| Battlefield | new `StrandField.*`, new `Core/StrandGround.*`, `Content/Python/strand_field.py` | `Field.Open`, `Field.Frame` |
| Effects | new `StrandEffects.*`, `Content/Python/strand_effects.py` | `Effects.Open`, `Effects.Event`, `Effects.Frame` |
| Sound | new `StrandSound.*`, `Content/Python/strand_sound.py`, `Art/Sound` | `Sound.Open`, `Sound.Tick` before `ReadEvents` |
| Screens | new `StrandScreens.*` (take `AStrandHUD` out of `StrandGameMode.*`) | the additions listed below |
| Opening, big moments, endings | new `Core/StrandDirector.*`, new `StrandStory.*`, `Content/Python/strand_story.py`, `Content/StrandData/story.csv` | `Story.Open`, `Story.Begin`, `TellStory`, `Story.Look`, `Story.Draw` |
| People | `Art/People`, `tools/battlekit` | none |
| Dragons | `Art/Dragons` | none |

In files you do not own, change only the lines that hook you in. Each Python file is called by one line at the end of `build()` in `init_unreal.py`. Never commit the editor's own changes to `DefaultEngine.ini` or `DefaultInput.ini`, and never commit bought or downloaded packs.

## Units

The rules use metres: x between the armies, z from dunes to sea, y up. Yaw 0 looks along +z, and heading is (sin yaw, cos yaw). `ToUnreal(x, y, z)` gives Unreal centimetres. In Unreal, models face +Y when `Turn` is 0.

## Events

`Sim->Events` is filled by `Sim->Step` and cleared at the end of `ReadEvents`. The list and its meaning are at the top of `Core/StrandSim.h`:

- `Blow`: a weapon arrives. `Met` says at what: `Air`, `Weapon`, `Shield`, `Armour` or `Flesh`. `Strength` is 0 to 1, `Side` is the striker's, `Index` is the man struck (or the striker, for `Air`; the player is `Sim->Count`), `bKilled` says whether it killed. X, Y, Z is the contact point at weapon height and VX, VZ the way the force went.
- `Fall`: a body lands, `bKilled` false if he will get up. `Loose`: an archer shoots. `ArrowHit`: an arrow in a man.
- `ArrowStuck`, `PlayerArrow`, `Charge`, `Rout`, `PointTaken`.
- `PosternOpens`, `LeaderDown` (`Index` is the `ELeader`, `Side` his), `DragonComes` and `Betrayal` (`Index` is the `EDragon`, `Side` whom it now fights for), `GateOpens`, `CrossingFills` (the ford is choked with men). Sent once each, wherever the camera is.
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

Anything that moves in large numbers needs `SetAffectDynamicIndirectLighting(false)`: without it Lumen cost 5.6 ms.

## Asking for a test run

Push to your branch, then message the battle thread with the commit, what to look at, which person to play (`-StrandDemo=0` to `7`, or `-1` for the menu) and any camera positions. Tests run one at a time, in the order asked. You get back build errors, frame times and a description of the pictures. Merge the newest battle branch before you ask.
