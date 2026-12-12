# Build queue

Objects and sets a script needs that the 3D library does not have yet (content/ROUTINE.md step 6).
One line each: `- [ ] set|object NAME: what it must show (script ids that need it)`. Routines build these FIRST; tick and move to Done when merged.

## To build
- [x] PRIORITY renderer (DONE Nov 28 part 3: renderfix/20261128-p2 merged after toon-test run 46180565659 looked clean: hero in every outro shot (one whip-blur frame without him in 144/145/125, a bystander-centred frame ~860 in 140), no beige run in 145, dunk/lift/shoot/cookie acts move; 1-frame flash count unchanged ~31-39 per Short, still worth a look later; 124 125 135 140 144 145 set back to ready): hero-less shots in the ending. toon-test Nov 28 (135, 145, 183 on release toon-test) shows, mostly in the loop line + comment ask: shots with no hero (empty floor, blurred crowd close-ups, bare set walls), a blank beige run in 145 (~f770-785), and many 1-frame whip/flash shots (scenesheet: 135=35, 145=31, 183=13). Suspect the Nov 26 camera rounds (9f4132c/036314b: foreground prop, blocker hiding, varied framings). Fix in toon/ (keep the hero in every shot of the outro, no blank wall framing), re-run toon-test 135 145, then set both back to ready. PART 2 (Nov 28): fix written on branch renderfix/20261128-p2 (HEAD 8a2c80c), NOT merged, NOT verified: cause = ah_dedupe pops `_outro` before ah_frame (Nov 26) reads it, so outro shots got thirdL/worm/ots framings and an invented bystander glued to the lens; fix sets `_outro_f`, ah_frame skips it, ots only for named people, shots under 12 frames merged; scenesheet counts a whip-pan run as one cut (most '1-frame shots' were whip blur frames); 144 cookie: fatter cream turned to camera (acts/food.ts). toon-test run 46180565659 (ids 135 145 124 140 144 125) hung in its plan step for 70+ min. NEXT: re-run toon-test from that branch, check scenesheets (hero in every outro shot, no beige run in 145 ~f770-785 (cause not found yet), dunk/shoot/lift acts move in 124/125/140, cookie cream visible in 144), then merge and set 135 145 124 125 140 144 back to ready.
- [x] object slinky: built + tested on things-test/20261128-p2 and -p2merge, swapped into 199 (Nov 28 part 2)
- [x] object watergun (generic neon toy water blaster): built + tested on things-test/20261128-p2 and -p2merge, swapped into 198 (Nov 28 part 2)
- [x] object fountain (generic stone fountain, blue water, coins; no statues): built + tested on things-test/20261128-p2fountain, swapped into 201 (Nov 28 part 2)
- [x] object puzzlecube (built + tested on things-test/20261128-p3cube, swapped into 204, Nov 28 part 3) (a 3x3 twisting puzzle cube, six bright face colours, generic, no logo; a twist tick): 204 Rubik's Cube shows box/crate stand-ins in every line; swap in once built (Nov 28 part 3)
- [x] object tumbler (built + tested on things-test/20261128-p3tumbler, swapped into 205, Nov 28 part 3) (a big 40 oz insulated tumbler with a handle, lid and straw, pastel colour, plain, no logo): 205 Stanley plan shows 'coffee' in every line; also a giant one for the space line (scale up); swap into 205's toon things (Nov 28 part 3)
- [ ] object rocketshoes (a rocket packed with sneakers): 197 Anthony Edwards plan line 'You launch a rocket full of shoes' shows rocket + shoe today; low priority (Nov 28 part 2). Nov 28 part 4: built on branch things-test/20261128-p4rocket (runs 48, 50), NOT merged: run 48 the hatch shoes were specks and a loose shoe hid it; run 50 the bigger hatch reads in the grid but in 197's real shot (fit 2.1 at [-1.5,0,-1.0]) the rocket is out of frame, hero alone. NEXT: place it in frame beside the hero, re-test, then merge; 197 keeps rocket + shoe until then.
- [x] set rink (Nov 21, things-test/20261121-p4rink; puck + plain stick are set dressing): an ice hockey rink (white ice, red/blue lines, boards, goal net, stands) for "hockey"/"NHL"/"rink"/"Stanley Cup" lines (169 McDavid is a draft until this exists; it uses stage/throne now)
- [x] object puck + hockeystick (Nov 28 part 1, things-test/20261128-p1): a black puck and a plain hockey stick as `things` for off-rink lines (the rink set already shows both)
- [x] object icepop (Nov 21, things-test/20261121-p4obj2): a popsicle on a stick (173 uses box + an ICE POPS card)
- [x] object noodlecup (Nov 21, things-test/20261121-p4obj): a foam cup of instant noodles with a peeled lid and steam (165 uses coffee)
- [x] object legobrick (Nov 21, things-test/20261121-p4obj): a chunky 2x4 toy brick with studs, bright colours, plain (no logo) (166 uses crate)
- [x] object eiffeltower (Nov 21, things-test/20261121-p4obj): a small Eiffel Tower model built from bricks (166 uses house)
- [x] set factory (Nov 21, things-test/20261121-p4sets): a factory floor (conveyor belts, robot arms, crates, big chimney windows) for "factory" lines (164)
- [x] set mountain (Nov 21, things-test/20261121-p4sets): a rocky mountain with a mine entrance, cart tracks and gold veins for "mountain"/"mine" lines (164)
- [x] object giantshovel (Nov 21, things-test/20261121-p4obj2): stands beside the hero, 2x+ taller; 164 uses it
- [x] act guitar (approved Nov 28 part 1, things-test/20261128-p1guitar): review a "plays guitar" act (not in approved.json yet; object guitar is built) (162)
- [x] set gridiron + tennis (checked built in sets.ts Nov 21)

- [x] objects slingshot + angrybird (built + tested on things-test/20261128-p1 as a generic yellow bird; puck + hockeystick too; swapped into 189)  (round red bird, no copied character art: a generic cartoon bird) + greenpig: for 189 Angry Birds (lines 1, 3, 7 now use rocket/bomb stand-ins); swap them into 189's toon `things` once built (Nov 28 part 1)

- [x] set kitchen (built + tested on things-test/20261128-p1kitchen, Nov 28 part 1; restaurant kitchen: stoves, pans, flames, steel counters, hanging pans, chef pass): lines with 'cooking'/'chef'/'kitchen' fall back today (186 Gordon Ramsay reworded to 'frying pan' to avoid it) (Nov 28 part 1)
- [ ] set forest / tree farm (rows of evergreen Christmas trees, snow patches, a tree-lot sign): 241-whatif-christmas-tree-age uses the farm set + `tree` object today; scene_check flags 'forest' on the word 'tree' (Dec 12 part 3, low priority: seasonal)

## Done
- [x] set pool (drained pool as a tennis court) + objects guitar, rollercoaster, tested on things-test/20261121-p3, stills checked, Nov 21 part 3
- [x] objects horse + baseball (and no basketball on diamond throw lines), tested on things-test/20261121-p2obj, Nov 21 part 2
- [x] act qb_throw fixed (ball clear of the face, panel after the catch) and approved, things-test/20261121-p2qb, Nov 21 part 2
- [x] act tennis_serve fixed (contact frame + ball over the net) and approved, things-test/20261121-p2acts, Nov 21 part 2
- [x] acts race_car + touchdown reviewed and approved (things-test/20261121-acts), Nov 21
- [x] set golf (fairway, green + flag, bunkers, tee box, cart) + golf_swing act approved, tested on things-test/20261121-golf, Nov 21
- [x] objects console (box + controller), golfball (on a tee), golfclub (driver), tested on things-test/20261121-p1, Nov 21
- [x] set gym (weights rack, bench press, mats, mirrors, kettlebells, treadmill; lift_weights act allows it), Nov 18
- [x] set studio (1920s animation studio: light-board desks, pinned sketches, film camera on tripod, reels, warm lamps), Nov 18
- [x] set farm (barn, silo, ploughed rows, fence, dirt road, hay), Nov 18
- [x] set store (grocery store: aisles, fruit stand, checkout conveyor, bags), Nov 18
- [x] set diamond (baseball field), Nov 18
- [x] objects soccerball, chatbot, glasses, dumbbell, hanger, dome, Nov 18
- [x] object fort_fence: every library model (index*.json) is now drawable from `things` (toon.AH_ALL_THINGS), Nov 18
- [x] object bubblewrap (Dec 5 p4: rebuilt as a cyan roll + unrolled sheet of big domed bubbles, tested on things-test/20261205-p4 run 47584315812, still checked, wired + swapped into 211) (a clear sheet / roll of round air bubbles, a few popping), for 211-story-bubble-wrap (now white cards + box), Dec 5 p1 (Dec 5 p3: tried twice on things-test/20261205-p3, still reads as a pale panel/dumplings; builder kept in things3d.ts but NOT wired or used: needs bolder cyan, fewer bigger bubbles, a clear roll)
- [x] object wallpaper_roll (patterned paper roll, half unrolled), for 211 (now a paper card), Dec 5 p1 -> BUILT, tested on things-test/20261205-p3, stills checked, swapped in, Dec 5 p3
- [x] object shower_curtain (curtain on a rail with rings), for 211 (now `hanger`), Dec 5 p1 -> BUILT, tested on things-test/20261205-p3, stills checked, swapped in, Dec 5 p3
- [x] object mailbox (US curbside mailbox, flag up), for 208-famous-bobby-bonilla (now `letter`), Dec 5 p1 -> BUILT, tested on things-test/20261205-p3, stills checked, swapped in, Dec 5 p3
- [x] object cart (shopping cart), for 212-whatif-black-friday (now box), Dec 5 p1 -> BUILT, tested on things-test/20261205-p3, stills checked, swapped in, Dec 5 p3
- [ ] object backpack (a school backpack, zipper + straps), for 218-pov-amazon-100 (now `box`/phone + a $100 card), Dec 5 p4: built on things-test/20261205-p4b (e9e18e6, blue body, navy pocket, red straps), still was cropped at the frame edge so NOT verified or merged; re-test with the object at x -0.4 (218 is a draft, low priority) Dec 12 p1: re-ported onto main on things-test/20261212-p1backpack (run 48996578593): close shot (scale 1.6, x -0.4) still cropped top; ms shot reads half-hidden behind the office chair and looks like a mailbox (red top). NOT merged. NEXT: smaller close scale (~1.0), visible shoulder straps + front zipper, place in front of furniture.
- [x] object frisbee (Dec 5 p4: orange disc with rim + rings, tested on things-test/20261205-p4, still checked, wired + swapped into 216) (a plastic flying disc, slight spin/tilt), for 216-story-frisbee (now `box` + a Frisbee brand sign), Dec 5 p3
