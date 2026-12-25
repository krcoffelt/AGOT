# Tumbleton map preview

Run [Play-Town-Test.cmd](Play-Town-Test.cmd) for a first-person walk from High Street or [Explore-Tumbleton.cmd](Explore-Tumbleton.cmd) for the valley view in the shared AGOT-test checkout. [Play-Tumbleton.cmd](Play-Tumbleton.cmd) starts the nine-phase battle on its existing terrain. The preview reuses the same town kit but has no armies, battle triggers or simulated civilians.

[Layout16 and Layout17 comparison](Saved/Scenery/Layout17/Review.html) · [Roadside timings](Saved/Scenery/Layout17/Timing.csv)

[Layout13 and Layout16 comparison](Saved/Scenery/Layout16/Review.html) · [Timings](Saved/Scenery/Layout16/Timing.csv) · [Layout geometry](Source/Strand/StrandPlan.cpp) · [Walking tests](Tests/plan_test.cpp)

## Controls

Use WASD to move, the mouse or arrow keys to look, and Shift for speed. F switches between walking and flying when the position below is clear. E climbs and Q descends in flight. Escape closes the preview. Press H for High Street, M for the market, L for a muddy side street or C for the castle climb. Tab cycles through the additional viewpoints. With a controller use the sticks to move and look, L3 to run, the lower face button to toggle flight, shoulders for height and the upper face button to cycle. The D-pad shortcuts are up for High Street, down for market, left for the lane and right for the castle road.

| Key | View | What to check |
|---|---|---|
| 1 | Town | Open land around the full wall circuit |
| 2 | Market | View east up Castle Street |
| 3 | Mill | Waterwheel on the pond side |
| 4 | North Gate | Camp road and gallery |
| 5 | Keep | Hill, wall and approach |
| 6 | West ford | Shallow crossing below the bend |
| 7 | Northern camp | Sightline to the town |
| 8 | River Gate | Missing central bridge span |
| 9 | South | Open fields toward Bitterbridge |
| 0 | Overhead | North at the top, as on page 5 |

## What the locations mean

The layout follows the *Tumbleton battle map research and layout plan*, especially pages 1 and 3–5. Coordinates are in metres east and north from the market. North in the preview is negative Unreal Y. The siege uses its own coordinates and navigation.

The [book account](https://awoiaf.westeros.org/index.php/Tumbleton) supports a prosperous market town at the headwaters of the Mander, with a small castle overlooking it. The side of the river, individual roads, millpond and gate positions are design decisions. The [production team](https://transcripts.foreverdreaming.org/viewtopic.php?p=372895) describes the inspiration for the conical roofs. The layout keeps those roofs alongside the tiled houses.

The PDF puts the Wolves' postern on the west for the [book sortie](https://awoiaf.westeros.org/index.php/First_Tumbleton). The [television siege](https://transcripts.foreverdreaming.org/viewtopic.php?p=372793) specifies a northeast postern and incomplete southeast works. The existing siege keeps that arrangement. Decide which approach the ram and evacuation use before moving the battle to the new map.

The preview oval measures 480 × 385 m. The keep stands 15 m above the market, which is 6 m above water. The earlier 25 m rise produced a 37.5% slope. The new approach peaks at 15.2% with a parallel stone footway. The curtain wall gained 17% in height and the gatehouses gained 12%. The town has 481 houses. The 92 × 24 m market reservation opens off High Street. Five shapes of pale limestone form the individually bedded courses on the principal routes. Narrower cart streets have wheel grooves and damp soil. The smallest paths link the doorsteps with nearby lanes. The street layout and materials are interpretations. The two inns use different signs. The 25 cultivated parcels and their hedges share the same boundaries. The western and northern fords have 44 cm of water at their centers. The two inns and stable have unique preview meshes. The combat map retains its inn and warehouse. The millpond has no built weir. Walking checks approximate building footprints, entrances, deep water and the bridge deck. The market booths, carts, well, tree trunks and retaining walls have walking bounds. Decorative props, the outer wall towers and garden enclosures still need detailed collision. The preview does not simulate the other battles.

## Street and walking pass

The street hierarchy and wear are design choices. The centre and the two working edges of High Street and Castle Street stay clear at 1.8 m either side, cart streets at 1.36 m and foot lanes at 0.62 m. The square narrows around the loading bays. Broken courses at the well and cart stops give way to gravel. The western approaches meet a tapered edge. The lane behind the Badger bends at (−76, −41) to clear the corner and sign. The smithy moved to (147.5, 79) and the wagon to (135, 71) to keep the approach open. The last turn reaches the smithy door at (148.1, 72.7).

The surface blends level foundations into the slope at both inns, the sept, stable and forge. The river road has low interrupted earth banks with clear breaks for paths. The preview fits the paving and bank tufts to the triangles underfoot. The stair margin stays clear of new weeds, grit and frontage piles. The walker takes short steps against the signposts, terrace walls and the rotated gatehouse. Walk through the keep arch to reach the closed hall door.

## Landmark integration

The Landmarks handoff supplies three new models. Their positions, styles and materials are proposed. The Badger's thatch follows the plan text. E21 shows tiled and conical roofs. The stable fits the assigned 12 m lot, shorter than the roughly 35 m stable drawn on the plan. The inns use timber and stone amid the existing conical roofs. These are differences between design references. The postern choice above remains unresolved.

| Preview mesh | East, north in m | Yaw | Scale | Walkable approach |
|---|---|---|---|---|
| badger_house | −70, −48 | 180° | 1 | Front door and the lane around its west corner |
| caltrops_house | 80, −35 | 105° | 0.92 | Under the vault to the recessed red door |
| south_stable | 0, −146 | 180° | 1 | North entrance between tie rails, aisle to the back wall |

The two signs remain separate. The stable uses the 13 local boxes from south_stable_plan.json with 21 cm clearance for the walker. The 3.86 m aisle leaves 3.44 m between the padded stalls. The two inns are closed at the doors.

## Layout16 verification

The editor imported all three Landmarks meshes. The Verges package had no handoff at capture time. The 45 riverbank sites use the existing meadow tufts. No Verges meshes are referenced. The streets have 34,641 limestone setts. All 481 house links, 21 streets, nine court paths, four gates, five main walks and ten stair sections passed. The launch and H, L, M, C checks landed clear. All 11 in-game route checks finished with zero blocked samples, including the keep arch, stable interior, forge and inn lanes.

Saved/Scenery/Layout16 has the 30 matched 4K views. The local comparison includes 30 paired walking views and 17 additional approach shots. Across the 30 fixed cameras, the median of per-view medians rose from 15.89 to 16.10 ms. The median of per-view 95th percentiles rose from 18.84 to 19.56 ms. Turf still has a large 95th-percentile spike, 177.86 to 187.68 ms. These are short samples, with no attribution to a specific mesh. The town and market also show occasional slow frames.

## Layout17 roadside vegetation

[Verges PR 1](https://github.com/krcoffelt/AGOT-strand/pull/1) supplied the six baked assets at commit 306e4da938a583a35d82e9f96538b3e0c73a7da9. The local [handoff](Saved/Scenery/VergesPR1/Package/HANDOFF.md) and [validation report](Saved/Scenery/Verges-validation.txt) are separate from the art folder. The preview uses the provided Cloth material slot for soil. The package uses vertex colour for the brown earth.

The river road has 25 long banks, 24 short banks and 16 wet tufts. A slope check rejected five of the 54 bank candidates. The garden returns at the sept, inns and stable use eight thorn pieces with walking bounds. Thirty tree collars and 76 patches of weeds fit the existing trunks and side walls. The placement code samples each footprint and thins the old grass only where the new plants grow. The low pieces are walkable. The in-game check adds four short approaches for inspecting the bank, tree, hedge and wall at walking height.

StrandEditor built all six meshes with zero failures. [Walking checks](Saved/Scenery/Layout17/PlanTest.txt) passed for all 179 placements and [15 in-game routes](Saved/Scenery/Route17/Walk.log) finished without blocks. Across the same 30 fixed 4K views the median of per-view medians went from 16.10 to 15.85 ms. The median of per-view 95th percentiles went from 19.56 to 17.95 ms. Individual views vary. Turf still spikes at 173.90 ms for its 95th percentile. This pass used the standard renderer and did not isolate Nanite fallback costs.

## Reproduce the checks

Run Tests/CheckSiegeCore.ps1 from a Visual Studio developer shell. The plan test checks door links, 21 street widths, nine connecting paths, walks from the gates, the street leading to the keep, plot separation, the shallow crossings and the break in the bridge.

For the route check run `Play-Town-Test.cmd -TownWalkCheck -RenderOffscreen -unattended -nosound -benchmark -fps=30 -benchmarkseconds=112` in a separate game process. Check the five WALK_KEY entries for the start and H, L, M, C. After the keyboard checks the camera uses the walking collision step on each polyline segment. Inspect the Route_*.png screenshots and look for WALK_DONE with zero blocks in the log. This mode exits its own process. Normal launches stay interactive.

Use the Development Editor build with -game -TumbletonPlan -PlanPhotos -RenderOffscreen -unattended -nosound -ForceRes -ResX=3840 -ResY=2160 for thirty stills. For repeatable timing add -benchmark -fps=30 -benchmarkseconds=70 and -ExecCmds="r.DynamicRes.OperationMode 0,r.ScreenPercentage 100". The captures go to Saved/Screenshots/WindowsEditor. PLAN_TIMING lines in the log sample 36 wall-clock frame intervals per view after a camera cut, excluding the screenshot. These are short static samples on an empty map. Use -game -SiegeHero=0 -SiegeScenery to capture the separate live siege views.

The source meshes are in Art/Town. The house and canvas generators run through tools/battlefield/siege_town.py. The additional generators are footly.py, gallery_roof.py, market.py, mill.py, olive.py, refuge.py, works.py, terrace.py, yard.py, market_bay.py, valley_trees.py, hawthorn.py, steps.py, dooryard.py, market_well.py, inn_signs.py, town_landmarks.py, wind_tree.py, shade_tree.py, trail_grit.py and limestone_setts.py in that folder. Each takes Art/Town as its output directory. Use tumbleton.py with the output directory and names willow, rick, fence and barn for the remaining country pieces. Use Blender Python with NumPy, SciPy and scikit-image installed. Normal editor startup handles import. The optional -StrandSceneryOnly editor flag restricts startup generation to the terrain, sky and town.

