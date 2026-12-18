# Coded reel pilot: "How UPS Makes Money (416,000 Packages an Hour)"

**Posted PUBLIC:** https://youtube.com/shorts/MdAfJPH-lYY (video id `MdAfJPH-lYY`, uploaded 2026-12-18 00:06 UTC through `pipeline/yt_upload.upload_short(..., public=True)`: no publishAt, AI disclosure and tags from the uploader).
Run that posted it: GitHub Actions run 50187742322 on branch `claude/coded-reel-ups` (workflow `.github/workflows/coded-reel.yml`).
Results (mp4, sheets, probe, summary) for every run: branch `claude/coded-reel-ups-results`. Nothing was merged into main. No other workflow, post time or branch was touched.

## Topic and angle
- **Why UPS:** mid-December is peak parcel season, and "how X makes money" fits the channel's niche. The channel had never covered UPS or FedEx (checked `content/scripts`).
- **Angle:** the reel follows the money from one box to a $88.7B pile. It opens on a hook number: one building sorts 416,000 packages an hour. It then goes back to a basement and a $100 loan in 1907 and explains the pricing (size, weight, speed, plus a December fee). The gag is "Santa works for free. UPS does not." The payoff is "every knock on your door is a tiny piece of that pile", and the last shot shows the coin flying from the kid's box to the pile on the skyline.
- **Script:** `content/scripts/300-coded-ups.json`, 9 lines, 119 words. The final cut runs 46.6 s, slightly over the 45 s target (Gemini's free daily quota ran out before a tighter retake).
- **Sources** were found with WebSearch. WebFetch was blocked by this sandbox's network policy for about.ups.com and wikipedia.org. Each fact and where it came from:
  - Worldport sorts 416,000 packages per hour: UPS Air Operations fact sheet.
  - UPS was founded in Seattle in 1907 with a $100 loan by Jim Casey, age 19, as a bicycle messenger service: HistoryLink, UPS history.
  - Worldport has about 155 miles of belts and its last planes leave around 5 a.m.: Marketplace and other reporting.
  - The 2025 demand surcharge was $0.40 to $2.05 per package: Supply Chain Dive and carrier tables.
  - 2025 revenue was $88.7B: UPS 4Q25 release.
  - Average daily volume was 23,522k pieces: UPS 2025 financial exhibit.
  - All of these are listed in the script's `sources`.

## Shot list (one hand-coded world per line; 2 shots per line, 3 on the Louisville line)
| # | Line | World (own place, own colours) | Hero action | Pops on its word |
|---|---|---|---|---|
| 1 | 416,000 an hour | Worldport hall: blue-grey walls, gold belts, moving parcels | Sorter Dee carries a parcel, then lifts the next one off a dolly (low lens up at the belts) | "416,000 PACKAGES AN HOUR" board |
| 2 | Seattle basement, 1907, $100 loan | Brick basement, oil lamp, parcel shelves | Jim, 19, counts the bills | UPS badge, 1907 calendar, $100 |
| 3 | Jim Casey, bicycles | 1907 street: wooden fronts, rails, hills, water | Jim loads a parcel into a bike basket; a messenger rides past | "JIM CASEY, 19" |
| 4 | Size, weight, speed | Kraft-and-brown UPS store | Clerk sets a box on a floor scale; a tape ring measures it | SIZE / WEIGHT / SPEED tags |
| 5 | Louisville, 155 miles, take-off | Dawn apron: parked brown cargo plane, belt towers | Ramp worker carries and loads parcels; one plane lands, another climbs | LOUISVILLE, "155 MILES OF BELTS" |
| 6 | December fee | Snowy street, navy house, wreath, string lights | Driver walks from the van and sets the box at the door | DECEMBER, +$2.05 |
| 7 | Gag | North Pole yard: red workshop, candy pole, sleigh, UPS kiosk | Santa loads gifts; then a UPS clerk hustles a parcel as coins fly | FREE $0, CHA-CHING |
| 8 | 23 million/day, $88.7B | Head-office roof: solar panels, skyline, money mound | Exec hustles cash bricks, then lifts one off a pallet | 23 MILLION A DAY, $88.7 BILLION |
| 9 | Payoff | Front porch at golden hour | Kid picks up the box at the door and carries it off; a coin flies to the pile on the skyline | KNOCK KNOCK |

**Code:**
- The worlds, kit and composition are in `toon/src/videos/coded/ups/` (`worlds.ts`, `kit.ts`, `Reel.tsx`), registered as `CodedUps` in `toon/src/Root.tsx`.
- Characters come from the existing `afterhour/char.ts`. The probe (`afterhour/probe.ts`), ink effect and label pill (`worldcap.tsx`) are reused as-is.
- The shard renderer is `toon/scripts/coded_render.mjs`. Timing, audio mix, make, gates and post are in `pipeline/coded_reel.py`. The stills gate runner is `ci/coded_gate.py`.
- License check: mromidev/claude-animated-shorts is MIT. Only ideas were taken (a plan per shot, stills before the full render, contact-sheet QA). No code was copied.

## Gates (all blocking; no threshold changed)
| Gate | Result on the posted render |
|---|---|
| Stills gate (`quality_gates.full_verdict` on the shared render probe, 38 frames = 2 per shot) | **0 fails** (max SSIM 0.44 < 0.45) |
| like_other_short vs every reel in `content/look_ledger.json` | 0 |
| run.gate | clarity **1.0** (Whisper), no long breath, no clipping, captions timed, no blank frames |
| run.guards (guard_frames) | clean |
| eyes.py (Gemini, every frame) | **9/10**. Notes, not holds: "bottom caption slightly cut off at frames 894 / 1340" |
| Frame-count check (added) | 1398 / 1398 frames |
| Clarity actually measured (added) | yes |

Gate-path decisions you should know about:
1. `check_face` ran with the strict 40-luma floor for every hero. The WORLD path relaxes that floor using the hero's own skin tone, but this reel has 9 heroes, so I kept the stricter version.
2. Stills are rendered without the burned-in word captions (`noWords`). The WORLD stills gate also judges pictures before captions are added, and the label pill stays in the stills.
3. The ledger check compares this reel against every reel in the ledger (stricter than "the same style only"). The reel was **not** added to `look_ledger.json`, because that file lives on main and I could not commit there.
4. The scene scan reported one note: "shot 12 @1002: jump inside shot". It is the cut from the December world to the North Pole two frames before the line starts. It is a warning, not a block, the same as in `world_post`.
5. The voice-step audio notes (three very short word timings and "Santa" heard at low confidence) are warnings, as `AUDIO_CHECK=warn` makes them in the world path.

## Wall-clock time (UTC, 17 to 18 Dec)
| Step | Time |
|---|---|
| Read the repo, the pipeline and the gate code | 21:52–22:00 (~10 min) |
| Topic research and fact checking | ~22:00–22:05 |
| Script and shot list | ~5 min |
| Code the 9 worlds, the composition, the renderer and the gate runner | ~22:05–22:15 |
| Local still and gate loop (about 55 local gate passes of 38 stills, ~1 min each) | 22:15–22:37, then 22:51–23:39, 23:49–23:56 |
| CI run 1 (dry) | 22:37–22:51. Voice 7 min; render 8 shards in ~4–5 min; make crashed |
| CI run 2 (dry) | 23:39–23:49. 2 stills fails |
| CI run 3 (post) | 23:56–00:06. Voice 2 min (cached read), render about 4–6 min, make and post 2 min |
| **Total** | **about 2 h 15 min** |

## Work done
- About 150 tool calls.
- 10 new files and 1 edit (Root.tsx), about 1,500 lines.
- About 55 local stills-gate renders.
- 3 CI renders: 1 crashed in the make step, 1 was blocked by the gates, 1 passed and posted.
- Cost: the free Gemini TTS quota (1 take, then the daily quota ran out) and about 25 runner jobs on a public repo, so free.

## What went wrong
1. **Network blocks.** WebFetch could not reach about.ups.com or Wikipedia, so facts come from WebSearch result pages. GitHub artifact downloads are also blocked in this sandbox, so I added a step that pushes results to a `-results` branch.
2. **Dark faces.** Faces rendered near-black at first. Most of the cause was the ink and tone-mapping passes plus three.js's physical light units. The fix is a strong camera-side fill light. It makes some white sets (Worldport, store) look washed out.
3. **The SSIM repeat gate (0.45, 32x57 grayscale) ate most of the time.** Nine bright cartoon worlds with a centred hero all score 0.45–0.6 against each other. It took about 40 local passes of moving heroes left or right, changing lens height, adding a slight per-shot Dutch tilt (±6°) and recolouring walls and skies.
4. **Run 1 crashed in make.** `run.gate` reads `scenes[].visual`. I fixed this in code instead of editing the script, because editing the script would have changed the voice cache key and forced a re-voice on an exhausted quota.
5. **Captions.** Gemini/Whisper split "$2.05" and "19-year-old" into pieces, and 3-word chunks crossed line boundaries ("FREE UPS DOES"). Eyes flagged this; it is fixed in run 3.
6. **Voice quality.** Gemini scored 83 (below the 85 retake target) with an "uneven pace" note. A retake was impossible because the quota was used up.

## Honest verdict per taste rule
1. **Nobody idle: mostly met.** Every hero does a real action: carry, lift, place, count or ride. This is enforced by the probe's idle, presenting and pose rules. Background extras carry, shovel or ride. Weak spots: the bike rider uses a static "sit" pose with spinning wheels but no pedalling, and the "type"/"count" poses needed a head-lift fix.
2. **Every line shown, pops on the word: mostly met.** Every named number, place and brand pops beside the hero on its word. Weak spots: the pops are small (about 35–45% of the width), and the $100 appears late in its line.
3. **Own place, real colours: met.** There are 9 distinct places. UPS brown and gold appear as a plain-letter badge with a generic box symbol (no shield look-alike), and the North Pole is red and white.
4. **Natural cuts, moving camera, view every 1.5–2 s: partly met.** The camera always moves and orbits the hero. The cuts are hard cuts on the shot table, so they do not follow the action. Average shot length is 2.45 s (19 shots in 46.6 s), longer than the target.
5. **No glitches: met by the gates.** Zero probe fails: no clipping, occlusion, covered faces or text cut by the frame edge. Eyes noted that the bottom caption sits a bit low on two frames.
6. **Varied skin tones: met.** Heroes and extras span light to dark (Jim, Mei, the kid, Dee, Sam, Ruth). The darkest tones needed the fill light so faces could read.
7. **Kid-safe, sourced facts: met.** Every figure comes from a source; see above.
8. **Own angle, hook, gag, payoff: met.** The 1-second hook is the number, the Santa line is the gag, and the payoff calls back to the pile. It runs about 2 s too long.
9. **Not like earlier Shorts: met by the gate.** like_other_short found 0 matches, and none of the sets or props come from the old engine.

Overall: it is a solid first hand-coded reel and clearly different from the WORLD/afterhour reels. It is not yet at Ricks Clips or afterhour polish. The lighting is flat and too bright, the sets are simple primitives, and there are no transitions, motion blur or sound effects.

## For the daily version (faster, cheaper, better)
1. **Build the SSIM repeat check into the planner, not the render loop.** Render 32x57 grayscale thumbnails of every candidate camera in one browser pass (the PLANPIX trick in Ah.tsx) and pick cameras with SSIM < 0.40. That alone would have saved about an hour.
2. **Make the camera and pop systems a shared library.** The hero-relative orbit (`rel`: az/d/h/sx), the pop beside the hero, the clipped-sign hide and the dutch tilt are generic. Per reel, the work would then be about 300 lines of world-building, with no camera code.
3. **Write the shot plan as data.** Each shot as JSON with world, act, side, lens height and pops, generated from the script. Claude then only writes the new set pieces.
4. **Write scripts at 110 words or less** so the Gemini read lands in 38–42 s. Voice early in the day, since one take uses a large share of the free quota.
5. **Fix lighting properly.** Add a skin-only face light (a rim plus a key, or a separate character light), then lower the world fill so sets regain contrast and colour.
6. **Fix the timing tools.** Set cuts from word timings: about 1.7 s per shot, cut on verbs. Merge split tokens ("$2" + ".05") at the voice step.
7. **Results branch.** Keep pushing results to a `-results` branch, because sandboxes cannot download artifacts. Old results can be pruned weekly.
