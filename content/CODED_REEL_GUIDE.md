# Coded reel guide (read BEFORE writing a shot list)

Written Dec 18 2026 from the frame-by-frame review of the first coded reel, "How UPS Makes Money" (YouTube MdAfJPH-lYY,
full review in `reports/coded-reel-review.md`). Sam called it the channel's best reel. He also saw repeated motion and a dead loan
stretch (6-12 s). Every rule below comes from a mistake that is in that video. The checks that enforce the rules are in `ci/coded_review.py`.
They block in `ci/coded_gate.py` (before the full render) and in `pipeline/coded_reel.py make` (on the finished mp4).

## 1. Rules for the picture

**Action**
- **A new action beat at least every ~1 s.** Each line needs a visible ACTION BEAT that changes the picture: a handover, things flying in,
  a door opening, belts moving, a plane taking off, a pile growing. If a man only stands and counts money, the stretch is dead
  (UPS 9.0-11.9 s). A slow camera drift does not count as a beat, and neither does a hero walking or bobbing in place.
  Checks: `shot_beats` (shot list, max 1.2 s between beats) and `dead_stretch` (pixels: no change in a 1.5 s span once the camera move is taken out).
- **The line's verb happens on screen.** "Sort 416,000" needs a flood of packages. "Across town" needs the rider to cross the frame.
  "Messengers" needs several of them. "Ride 155 miles of belts" needs the belts and the boxes moving. "Before sunrise" needs the sun
  coming up. "Knock" needs a hand knocking and the door opening.
- **Plural means more than one.** Show 3 or more of them.
- **No pose and no prop in more than 2 shots.** UPS used carry/place/pickup + a parcel in 13 of 19 shots.
  Vary them: hand over, throw, catch, point, ride, push a cart, pull a lever, open a door, sign a paper, climb, wave, count, stamp,
  scan, pour, stack, kick, run. Props should be the thing the line names: a stopwatch, a tape measure, a $100 bill, a calendar, a wreath, a sack.
  Check: `pose_repeat` (probe pose/act + the shot list's pose/prop).

**Named things, numbers, history**
- **Every named thing is a real 3D object** that pops in on its word. A text tag alone is not enough (UPS: SIZE / WEIGHT / SPEED,
  DECEMBER, KNOCK KNOCK, LOUISVILLE were only tags). Size = a tape measure stretching around the box. Weight = a scale needle swinging.
  Speed = a stopwatch, or the box zooming off. December = snow falling and a calendar page. Louisville = a place sign on a real building.
  Check: `named_not_3d`.
- **One number, shown once.** The top badge OR a world tag, never both at once (UPS doubled 416,000 / 1907 / 19 / 155 / $2.05 / $88.7B).
  Check: `dup_number`.
- **A number pops on its word, the badge too.** The top badge used to appear at the start of its line, 2-3.5 s before the voice said the
  number. Either start the badge on the number's word, or write the line so the number comes first.
  Check: `badge_early` (max 0.8 s early).
- **History beats show the period.** Show the place, the people and the object the line names, in that time. UPS 1907 showed a bright
  peach room with one man in a suit. It needed a dim brick basement, a lender handing over a $100 bill, a Seattle street with hills and
  water, and period bikes.

**People**
- **Pick skin tones from a varied list, one per person, and judge the RENDERED tone.** The UPS code gave Jim and Santa light skin
  (#f1c9a5), but the lights, ink and tone map darken every skin by 45-60 luma. On screen, nobody looked light-skinned and everyone read as
  "the same brown". Start from this list, then check the rendered numbers: `ci/coded_review.py` writes each hero's rendered luma (`skin` in its json).

  | band | rendered luma | hex to try (before light compensation) |
  |---|---|---|
  | light | >= 180 | #ffe0cc, #f9d7c0, #f6d3b3 |
  | tan | 140-180 | #f1c9a5, #e8bf94, #e0ac69 |
  | medium | 100-140 | #d9a066, #c68642, #cba56f |
  | dark | 60-100 | #a8683a, #94582f, #8d5524 |
  | deep | < 60 | #6a3b25, #4a2a17, #32180e |

  A reel with 4 or more people needs at least 3 bands, at least one light person, and no band on more than half the people.
  Give each person their own face: hair, glasses, beard, hat or age. Checks: `skin_tones`, `skin_drift` (the render may drift at most 30 luma from the shot list's hex).
- **Famous characters must read at once.** Santa needs the red suit with white trim, a red pointed hat with a white bobble, a big white
  beard and round glasses, and a sleigh or reindeer in view. A red baseball cap does not say Santa.
- **Nobody is idle.** Background people work too.

**Camera and framing**
- **The camera moves in every shot**, and the move follows the action. Track the rider ACROSS town, so he crosses the frame instead of
  staying centred. Tilt up with the plane. Push in on the handover. Whip to the next place. A slow orbit around a centred hero reads as static.
  Check: `static_camera`; `hero_centred` warns.
- **Keep the face clear of the caption band** (y 1450-1650 of 1920). UPS 3.1-6.1 s put the word caption over the hero's chin.
  Check: `face_caption`.
- Cut on action, such as the box leaving one hand and landing in the next shot. Get a new view every ~1.5-2 s.

**Captions**
- **Captions break only inside a sentence.** A chunk never holds the end of one sentence and the start of the next
  (UPS: "FREE UPS DOES"). Avoid running across a comma clause ("DAY UPS MADE") and leaving a lone short word ("NOT").
  Check: `caption_cross` blocks; `caption_clause` and `caption_lone` warn.
- **One row only.** At 82 px Arial Black, a chunk wider than ~1000 px wraps to 2 rows (UPS: "SENT MESSENGERS ACROSS",
  "19-YEAR-OLD JIM CASEY"). Use 2 words when they are long. Check: `caption_wrap`.
- A caption must not linger into the next scene. The UPS caption "$2.05 A BOX" stayed 0.3 s into the North Pole shot.

**Story**
- Fun but balanced. Real facts carry the reel, with 1-2 gags (the Santa gag worked). Each company or person is in their own place, in real colours.
- **Make the ending pay off.** The last beat must be big and readable. The UPS coin flying to the pile was a few pixels and nearly invisible.
  The video also ran 0.9 s past the voice with nothing happening. End on the action of the last word, or loop back to the first shot.

## 2. Shot-list template: `toon/src/videos/coded/<name>/shots.json`

Write this BEFORE the code, one entry per camera shot. The gate reads it, and a reel without it is blocked (`no_shot_list`).
After the render, update it to what is really on screen. Times are seconds in the reel and come from the voice's word times.

```json
{"shots": [
 {"line": 1, "from": 6.1, "to": 8.0,
  "scene": "Seattle basement 1907: dim brick, oil lamp, low beams",
  "who": "jim", "skin": "#f6d3b3",
  "pose": "receive", "prop": "$100 bill",
  "beats": [{"t": 6.1, "what": "lender slides a $100 bill across the desk"},
            {"t": 6.9, "what": "Jim grabs it, lamp swings"},
            {"t": 7.6, "what": "UPS sign is painted on the door"}],
  "named": [{"word": "Seattle", "as": "3d"}, {"word": "basement", "as": "3d"}, {"word": "loan", "as": "3d"}, {"word": "1907", "as": "badge"}],
  "cam": "push in on the handover, then tilt to the door",
  "texts": []}
]}
```

Fields:
- `beats` lists the times when the picture changes, at most 1.2 s apart, including the time from the shot's start and to its end.
- `named` lists every noun the line says, marked `3d`, `badge` (numbers only) or `tag`. A non-number marked `tag` or `none` blocks.
- `texts` lists every world text sign in the shot. A sign repeating the line's badge number blocks.
- `who` / `skin` are one person each. `pose` / `prop` may each appear in at most 2 shots.
- `cam` is the move. `static` blocks.

## 3. Workflow: watch your own reel before it posts

1. Shot list (`shots.json`). Then `python ci/coded_review.py` runs its pre-render rules through `ci/coded_gate.py`.
2. Code the worlds, run the stills gate (`ci/coded_gate.py`), fix and repeat. The coded_review pre-render rules block here too.
3. Full render (push the branch). `pipeline/coded_reel.py make` runs `ci/coded_review.py` on the mp4: `dead_stretch`, `skin_tones`, `skin_drift`.
4. **Frame-by-frame self-review, every reel, before it posts.** Download the mp4 from the `-results` branch. Then:
   ```bash
   python ci/coded_review.py reel.mp4 props.json g_probe.json --out rv/review.json --sheets rv   # rules + 5 fps sheets rv/s0.jpg.. (32 tiles, time on each)
   python ci/coded_review.py reel.mp4 props.json g_probe.json --sheets rv --close 9.0          # every frame of the second at 9.0 s -> rv/close_9.0.jpg
   python -m pipeline.scenesheet reel.mp4 rv                                                  # shot start/mid/end + the automatic scan
   ```
   Look at EVERY sheet. For each line, ask:
   - Does the picture do what the line says?
   - Is anyone idle?
   - Is the same pose shown again?
   - Does each name pop on its word?
   - Is a number shown twice?
   - Is the caption clean?
   - Do the skin tones vary?
   - Does the camera move?
   - Is the ending big?

   Wherever something looks off, extract EVERY frame of that second (`--close T`, 30 tiles) and look closely.
   Write what you saw into the run report, with time stamps. Do not post while `coded_review` blocks or a sheet shows a dead or repeated stretch.
5. Do not loosen a threshold to get a reel through. Change the reel.

## 4. Lessons from the daily reels (newest at the bottom)

**Dec 18, reel 301 "Dunesday"** (code: branch `claude/coded-reel-dunesday`, `toon/src/videos/coded/dunesday/`; start a new reel by copying its
`Reel.tsx` + the helpers at the top of its `worlds.ts`, not the UPS ones).
- **The portrait frame is narrow: ~4-6 m wide at 10-15 m.** The reel HIDES any sign the frame edge cuts (`hideCut`), so a marquee,
  billboard or door sign wider than the frame simply never shows. Render 1 lost the AVENGERS: DOOMSDAY marquee, the DUNE sign, the
  THEATER / STUDIO labels and the billboards this way. Keep every sign <= ~3.5 m wide (2 lines: "AVENGERS:\nDOOMSDAY"), put it on the
  line from the lens through the hero, and check a still AT ITS WORD.
- **Check the named things at their words before CI:** take `props.json` from the first run's `-results` branch (real voice timings),
  render stills at each named word, and do one 5 fps sweep of the whole reel locally before the posting render
  (`node scripts/stills.mjs <Comp> out/f_ 0,6,12,... 0.3 props.json`, ~7 min). The CI render then matched the sweep frame for frame.
- **Captions show the SCRIPT's words** (`pipeline/coded_reel.script_words`): Whisper heard "Doomsday" as "Dune's day" and "cost" as
  "costs". Props keep what was heard in `lines[].heard`.
- **Poses the render probe accepts as work:** carry, count, pickup, place, run, walk, walk_up, jump, fistpump (each in at most 2 shots).
  `dance` fails `arms_out`; `dig` and `type` fail `hero_idle`; `throw` turns the face 80 deg away mid-swing and bows the head
  (`back_view` from either side). stand / wave / cheer / point / shrug / talk / think are `pose_idle`. A walking or carrying hero needs
  >= 1.8 m/s (`hero_idle`); a pickup needs a faster cycle (`t * 1.35`).
- **The lens sees the face only within ~45 deg of where the hero faces** (`back_view` > 50). For a hero walking along +x (yaw 90) use
  `az` 50-75. Best: the hero walks or runs TOWARD the lens with the named place behind him.
- **Hide every hero, prop and passer-by outside its own shot** (`visible = t < bt` at the exact shot boundary, no margin: a big object
  vanishing 0.2 s into the next shot reads as a flash cut in `guard_frames`). Extras walking near another shot's lens fill the frame.
- **Never pop a big object inside a shot right before a cut** (`guard_frames` short shot): start its pop at the cut instead.
- **Held props hang below the hands** (`hold(R, ch, obj, h, 1.0)`), or the hands vanish inside them and the probe calls him idle;
  a prop in the hand (`inHand`) listed in `w.tools` passes `presenting`.
- **A screen pop must be popTo()-ed every tick:** the reel multiplies its scale every frame (the America map stayed tiny / never grew).
- **Skin: raise the skin material's own emissive** (`SKIN_GLOW` in worlds.ts, default 0.45, 0.1-0.35 for very dark tones): faces then
  render within ~20 luma of their hex (UPS drifted -45 to -60). A bright point light near a dark face lifts it +50; a yellow cap or
  yellow tickets next to the face fool the `skin_drift` sampler (it reads skin-hued pixels): use red / navy caps.
- **Badges: say the label's word in the first ~0.8 s of the line** ("Same day, Dune Part Three opens too"), or `badge_early` blocks.
- **Captions are chunked by width + clause** (dunesday `Reel.tsx` = `ci/coded_review.py caption_chunks`): max 3 words, one row, a
  chunk ends at a comma / sentence end, no lone 1-word tail.
- **Shot counts per line come from `shots.json`** (`pipeline/coded_reel.shot_counts`); the stills gate reads the world names from
  `shots.json "worlds"`. Keep `SHOTS_PER_LINE` in worlds.ts equal. `mkshots.py` next to the reel rebuilds shots.json from props.json.
- **Local stills in the sandbox:** `npx remotion browser ensure` cannot download; set
  `CHROME=/opt/pw-browsers/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell`, then
  `python ci/coded_gate.py <Comp> props_gate.json out/g_ <name>-coded` (32 stills in ~1.5 min). Skin check on stills: feed the
  probe frames' stills to `coded_review.skin_tones` (replace its ffmpeg read with the jpg).
- **Run the pixel `dead_stretch` check on the local sweep before the posting render.** Render 3 of Dunesday was blocked only by a
  1.6 s stretch (3.5-5.1 s: Kofi counts at the podium while the cash tower had already finished climbing) that renders 1-2 did not
  flag. Make a 30 fps mp4 from the 5 fps sweep (`ffmpeg -framerate 5 -i f_%d.jpg -r 30 sweep.mp4`, frames renamed 0..N) and run
  `python ci/coded_review.py sweep.mp4 props.json g_probe.json`; give every shot a beat that lands in its last second too.
  Fix that worked (render 4): background beats that run through the whole line (press flashbulbs popping, a tower whose last
  rows land through the shot). The 5 fps-to-30 fps sweep check is `scratchpad`-style: stills every 3rd frame, each shown 3 times
  (ffmpeg `-framerate 10 ... -r 30`), then `coded_review.dead_stretches(gray_frames(mp4), cuts(G))`; 347 stills take ~14 min.

**Dec 18, reel 302 "Potter cost"** (code: branch `claude/coded-reel-pottercost`, `toon/src/videos/coded/pottercost/`; its `worlds.ts` adds `tv()` /
`tvOn()`, `clapper()` / `clap()`, `wizHat()`, `broom()`, `sparkles()`, a camera-facing screen-pop ROW (`bRow`, 7 banners) on top of the Dunesday helpers).
- **Cut ON the gag word: pick the shot count so a shot boundary lands on it.** Shots split each line evenly (half / thirds). "On screen, it's
  magic. Off screen..." with 2 shots cut 0.8 s after "Off"; 3 shots put the cut 0.05 s before it. Check `props.json` word times first.
- **A held prop must hang BELOW the hand in `place` poses** (`inHand(..., dy = -0.3)`, `reachY` ~1.0): at dy -0.06 the cash brick / stone
  block sat on the hero's mouth all shot (render 1 sweep). Same for anything carried at chest height in front of a seated/standing face.
- **`hero_centred` counts |head x| < 0.25 NDC**, and the Reel's `sx` maps ~1:1 to it: sx 0.2-0.24 still counts as centred (render 1: 12/16
  centred = 1 problem point). Use |sx| >= 0.3 (0.34 at d >= 8) in at least 7 of 16 shots; at d < 8 sx 0.34 trips `head_edge`.
- **Falling particles (money rain) must stay >= 3 m from every lens**: one bill 1.3 m from the lens failed `occlusion` (render 1).
- **A deep skin with a beard samples dark**: `skin_drift` reads mouth-level pixels and a dark-brown beard passes its hue filter.
  #6a3b25 rendered 39 (drift -32) with a beard and SKIN_GLOW 0.75; no beard + SKIN_GLOW 1.7 + a soft point light near the face = ~50 (drift -20).
- **fistpump bows the head** (probe pitch -11..-13 = `back_view`): `LOOK_UP.fistpump = 0.28`, and run its cycle faster (`t * 1.8`) or the
  ending fails `hero_idle` + `ending_presenting`. A jumping hero needs a small tool in the hand (a wand) or `presenting` fails.
- **Same-world shots repeat in SSIM when the backdrop is the same bright wall over a dark floor**: give each shot of a line its own backdrop
  colour (turn the lens toward a different building) instead of only moving the hero.
- **Captions end at the next line's start** (pottercost `Reel.tsx`): the line-end + 0.3 s hold put "DOLLARS" / "PAYCHECKS" 0.2-0.3 s over the
  next world (the UPS review saw the same). Copy this Reel.tsx, not the Dunesday one.
- **Viral research**: the Sonnet helper found few Dec 16-18 items (thin index); kworb YouTube trending + virlo daily pages were the best live
  sources. WebFetch was blocked for most hosts again; facts came from search-result pages (several outlets agreeing).
- **`hideCut()` used to hide a sign for the REST of a CI render** (frames render in order; local stills start fresh, so stills and the
  local sweep never showed it): the HARRY POTTER sign was cut by the frame edge in the first 0.4 s and never came back in render 2 (this is
  also how Dunesday render 1 "lost" its marquee). Fixed in pottercost `Reel.tsx` (`userData.cutHidden`, un-hidden before each tick).
  **Always check signs in the CI mp4, not only in stills.**
- **Hide heroes at the frame-exact cut** (`cut(c, j, n)` in pottercost `worlds.ts` = `shotTable`'s floor): `t < c.dur / 2` left the last
  hero on the first frame of the next shot (one-frame "teleport" = `scene_scan` jump inside shot, 1 problem point).
- **Captions never split a number from its unit** ("WORTH 25 | MILLION EACH" -> "WORTH | 25 MILLION EACH?"): `_num_unit` in
  `ci/coded_review.py caption_chunks` and the same rule in pottercost `Reel.tsx`.
- **Bounding-box occlusion**: a diagonal brace (thin tilted box) between lens and hero fails `occlusion` by its box, not its pixels:
  swing the lens so no tilted beam sits between it and the hero.
- **The line badge leaves ~2 frames before the cut**: over a flat backdrop (a plain green screen) that exit alone reads as a `scene_scan`
  "jump inside shot" (posted 302: 1 point). Keep something moving across the last frames of a flat shot, or give it a busier backdrop.
- **A cut between two similar backdrops is not seen as a cut** (`scenesheet` CUT = 28 mean gray diff at 90x160): Pia's plywood -> Jo's
  plywood scored 26 and counted as a "teleport"; a brighter green screen behind Jo made it 32. Check `|gray(f-1) - gray(f)|` at every cut.

**Dec 19, reel 303 "Super Saturday"** (code: branch `claude/coded-reel-supersat`, `toon/src/videos/coded/supersat/`; its `worlds.ts` adds `bag()`, `gift()`, `cart()`, `car()`,
`calPage()` (tear-off calendar page), `trophy()`, `clicker()`, `phone()` / `bigPhone()`, `tvBox()`, `halfGift()`, `snowfall()`, `lightString()`, `shopFront()` on top of the Potter cost helpers).
- **The look ledger compares the FIRST act of each line** (`look_ledger.fingerprint`: the probe's first `act` per line) against every earlier coded reel. Coded reels
  share `stage` 1.0 and `props` 1.0 (no theme in the props), so `score` trips at 0.45 when acts + thumbs are close: render 2 was blocked at 0.454 vs 301 (thumbs 0.435) only because line 3
  opened with `pickup` like 301's line 3. Before CI, compare: `python -c "from pipeline import look_ledger as ll; ..."` (`ll.compare(json.load(open("g_look.json")), o)` for every `o` in `ll.recent(None)` with style coded),
  and pick first-shot poses that neither match another reel's position nor repeat its pose mix (aim acts <= 0.25).
- **Last line's shot table:** the Reel's `shotTable` split the LAST line up to `ln.a + ln.n` while worlds.ts `cut()`, `pipeline/coded_reel.stills` and `mkshots.py` split it
  up to `props.frames`: the last hero was hidden for the first ~0.4 s of the final shot and failed `presenting` (hands on nothing). Fixed in supersat `Reel.tsx`; copy it.
- **Walkers and vehicles pass in front of the lens.** Crowd loops that start near the camera side (z > -2) walk through the frame as giant heads (`face_covered`,
  `occlusion`), and a van driving across at z -2.4 filled Ivy's shot with a white wall for 0.6 s (render 1). Keep every extra and vehicle BEHIND the hero (z < hero z - 1.5).
- **Screen pops over world props for anything the line names late in a shot:** a world object (day boxes, LAST YEAR pile, forecast board) placed by hand was out of
  frame or behind the hero at its word in render 1; as a `w.screen` pop it sits in the empty side of the frame. A screen pop that is also in `w.signs` can be hidden by
  `hideCut()` when its wobble pushes its box past the frame edge (HAPPY SHOPPING never showed): keep pops out of `w.signs`, keep wNdc <= the empty side's span.
- **A named word that lands just before a cut belongs to the next shot:** "forecast" was said 0.1 s before the cut, so its board never showed; pop it at `max(word, cut)` in the next shot.
- **SSIM repeats between worlds come from the same split (bright wall over light floor, hero centred):** fixes that worked: a cobbled, darker ground with snow patches,
  a high lens looking down on a dark floor, a darker barn wall, inverting wall/floor brightness.
- **Eyes flagged captions "cut off at the bottom" that were fully inside the frame** (render 3, frames 300-325, checked at full size): look at the frame before
  fixing an eyes note; a false note still counts as a problem point, so keep the rest of the count low.
- **A hero running at a tracking lens looks like running in place:** close the distance during the shot instead (Rae: `d: [10.5, 6.8]`), so he grows toward the lens.

## Watch list
(Written by the weekly review, content/CODED_REEL_WEEKLY.md. Judgement problems the checks can't catch yet. Max 12 lines.)
- Captions: a chunk must read as a phrase on its own. "DOLLARS IS", "WHAT AVENGERS", "FREE UPS DOES" were all flagged (UPS, Dunesday).
- Captions must stay fully inside the frame and never sit over a face (UPS: "A HOLIDAY FEE" cut off at the bottom).
- Hero centred in most shots reads static: move the hero off centre in at least half the shots (Dunesday: 10/16 centred).
