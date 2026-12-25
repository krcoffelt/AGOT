# Playtest checklist

Reports from playing on 24 December 2026, kept from the AGOT-strand folder. Tick a line only after it was seen to work in the running game.

**Planned work from the playtest.** Older models appeared during play. Start by confirming which build each contributor ran. The issues below still need verification on the shared build.

### Establish a shared build
- [ ] Compare revisions, local changes, baked assets and launchers. Preserve both contributors' work and flag competing versions for review before merging.
- [ ] Record the agreed revision, asset sources, build steps and starting scene. Have both contributors launch the same scenario and compare the models.
- [ ] Reproduce each report. Record the launcher, role, camera, input device and trigger, including anything that only happens in one build.

### 1. Controls, visibility and collisions
- [ ] Reproduce the PS5 controller losing input until the mouse moves. Check focus, menus, pause and device switching. Trace unexpected interruptions to the game, editor, saves or background activity.
- [ ] Verify the documented Circle binding on a grounded dragon and show the active takeoff control in the game.
- [ ] Check camera angles where the player disappears. Keep the rider's gear attached and clear of the dragon, and prevent wings from crossing, vanishing or folding incorrectly in flight.
- [ ] Investigate dragons getting trapped inside buildings and fallen soldiers popping upward when the player runs past.
- [ ] Fix the archer's arm passing through the chest at the start of a draw. Align the bow, arrow path, reticle and impact in first and third person.

### 2. Dragon flight and combat
- [ ] Ease into fire breath and tune its shape, intensity and duration. Check how flames spread and smoke dissipates on the ground from both ground and flight views.
- [ ] Check that AI dragons aim at enemies and structures. Keep deliberate attacks on terrain available to the player.
- [ ] Give wingbeats a sense of air resistance. Check the rig and animation blends in flight and on land before changing leg proportions.
- [ ] Aim bites toward the player's target. Test biting down at nearby soldiers and timing a pass at another dragon's neck. Match hits and misses to visible contact.

### 3. Battle start and soldier behavior
- [ ] Check the wait for input on each launcher. Once play begins, have attackers advance on the castle automatically and make the start clear to the player.
- [ ] Break up square formations and thin out crowded areas. Place soldiers by role and terrain, including defenders on walls and towers. Reuse existing equipment variants, including soldiers without shields.
- [ ] Test enemy reactions up close, within sight and outside awareness. Have allies make room for a player moving through the ranks on foot.
- [ ] Vary running strides, smooth limb transitions and center ladders over their carriers' hands.

### 4. Scenery and movement
- [ ] Soften distant scenery with fog, vary grass and city surfaces, and review ridge tree density and shadows in the latest captures.
- [ ] Preserve first-person movement and archer zoom. If testing sprint blur, keep it subtle and let players reduce or disable it.

### 5. Optional ideas to evaluate after fixes
- [ ] Improve first-person arrow visibility without enlarging hitboxes. Try gradual sway after a prolonged full draw and check accessibility.
- [ ] Explore stronger arrows for consecutive accurate shots or headshots, plus flame arrows. Define the trigger, feedback and limits for each.
  - Made on 25 December, not yet seen in the running game. The rules are in `Source/Strand/Core/StrandArchery.h`, the test is `Tests/bow_test.cpp`.
  - Sway: starts after 2 seconds at full draw, whole after 6, at most about one degree. Settings, Controls and HUD, "Bow sway on a long draw" goes down to Off.
  - Streak: a hit is one point, a head two. At 3, arrows are 25% stronger and go through shields. At 6, the most, they are 50% stronger and go through the first man they kill. A miss, a fall or 15 seconds without a hit end it. Marks under the reticle count the points.
  - Fire arrows: G or R1 lights the next one (in the siege R1 while aiming or drawing), again puts it out. Six are carried, one more comes every 20 seconds. Where one sticks it burns for 7 seconds, and it can light a roof or timber works. Water puts it out.
  - The player's own arrows are drawn thicker and longer with distance. What they hit is unchanged.
- [ ] Assess claw grabs against soldiers and claw attacks against dragons. Check controls, animation, collision, release and balance.

### Next playtest
- [ ] Switch between PS5 and keyboard/mouse during menus, pause, role changes, movement, aiming, flight and attacks. Verify control returns without a mouse click.
- [ ] Replay the castle advance, crowd reactions, building collisions, dragon combat and archery in both camera views. Measure frame rate with large armies, foliage and fire on screen.
- [ ] Record confirmed causes, changes, test results and open decisions. Add repeatable tests where practical and flag anything still needing an in-game check.

