# Film guide: lessons for our own Film2D films (structure, camera, text, sound)

## 0. Our film signature: "the money you don't see" (Sam, Dec 10: "make my scripts not like everybody else's")
Our first two films (101, 102) are the generic silent "discipline film" every channel makes: Day 1 -> Day 100 counter, red inner-critic words,
a big white "ONE COIN." card, a long silent progress montage, a gentle win. Well made, interchangeable. From film 103 on every film has this signature
(this section wins over sections 1-7 where they disagree; sections 2-12 stay for look, camera, sound and thumbnails):

**Signature in three lines**
1. Each film follows ONE concrete money mechanism kids can understand (where a coin really goes, why a busy stall can be empty, who pays when it is "free") through a specific character with a want AND a flaw.
2. The twist lands in the last third as a PICTURE (the audience sees something the character did not): a coin comes back, an empty slot in a row of coins, a hand behind the screen. Not a card, not a speech.
3. The last picture changes how the viewer sees something they do every day (paying, a busy shop, a free app). Silent stays: pictures, music, few words.

**What a film must have** (written into the json, checked by `pipeline/film_check.py`, blocking before "ready" and again in films.yml):
- `"angle"`: one or two sentences: what this film shows that the typical self-improvement / money film does not. Must differ from the last 6 films.
- `"reveal"`: the twist in one sentence; `"reveal_beat"`: the beat index where it lands, in the last 45 % of the running time.
- A hero with a WANT (a thing he wants this week) and a FLAW (the habit or blind spot that is the reason he does not get it). The flaw is not "weak willpower": it is something he cannot see (he never looks behind the counter, he counts sales not what is left).
- A mechanism shown in pictures: rows of coins side by side, a coin handed from person to person across sets, a lamp that is on while the till is empty. One idea per shot.
- A setup that the reveal re-reads: the first third plants a picture (a queue, a coin, a tap), the last third shows what it really was.
- An ending beat that is a picture of the new way of seeing, then at most one short quiet line.
- Numbers: none, unless a well-known sourced fact; then `"sources": [...]` in the json (the check blocks digits without it). Never invent statistics. Coins drawn in a row are not statistics.

**Banned or limited template moves** (blocking in `pipeline/film_check.py`):
- Day counter: at most ONE run of consecutive beats with `day` labels, on at most 25 % of the beats, and never the spine. No Day 1 -> Day 100 -> Day 365 ladder.
- Inner critic: no red-word monster sequence as the main device. At most 3 red lines in the whole film and at most 1 in 5 of all lines. The antagonist is a real thing in the world (a price, a cost, a person with their own reason), not a voice in his head.
- No "ONE X." / "TEN X." big white turning-point card or line (ONE COIN., TEN MINUTES.). Turn the story with a picture.
- No motivational poster ending: no end card command with "today", "tomorrow", "believe", "never give up", "keep going", "start now". End on the picture.
- Titles: no "X: He Never Y. He Just Z." pattern, no "Nobody is waiting for..." line, no day numbers; a subtitle must not start with the same two words as one of the last 6 films. Prefer a plain noun title or a title that names the mechanism ("Where The Bread Coin Went").
- No long silent progress montage as the middle: if there is a montage it is short (under 20 s) and each picture shows a different part of the mechanism, not the same effort again.

**Examples that fit** (ideas to start from, always check the last 6 films first): a coin's journey through a bakery; a lemonade stand that is busy and empty (margins); a "free" game and who really pays; the hidden person behind a delivery; a rental, a repair, a subscription: where does the monthly coin go; a market haggle where both sides win.
Existing films 101 and 102 carry `"legacy_template": true` (the one waiver, only ids 101 and 102, hard-coded): they stay queued, nothing new may use it.

All numbers measured on a 1280x720, 30 fps, 158 s test film. Use them as defaults, not laws.

## 1. Story arc (shape; the OLD template, kept for pacing numbers: use section 0 for the story itself)
- Cold open on one quiet, relatable moment (bed, alarm). First 4 s are nearly silent: that quiet is the hook.
- Act 1, "the loop" (about 0-72 s, 45%): the same small failure repeated with a counter ticking up (alarm, snooze, skip, tomorrow). Each repeat is shorter than the last, so it feels like it speeds up.
- Act 2, "the turn" (72-122 s, 30%): the character finally moves (crawl, stairs, punches, gym). Montage of short effort shots, one idea per shot, a day counter jumping in big steps.
- Beat of silence/breath (122-125 s), then payoff (125-145 s): a hill, the summit, arms up, the inner voice is smaller or gone.
- Ending (145-158 s): black cards with the moral in two short lines, slow fade. Last frame is text only.
- The antagonist is the character's own inner voice (a tall dark monster copy). It only appears when he is weak (desk, couch, mirror) and gets smaller or absent in the effort shots.

## 2. Pacing and cut lengths
- Act 1: 3-5 s holds for the main scenes, then a fast burst of 0.35-1.25 s cuts for repeats (e.g. 11.5, 12.1, 12.5, 12.85 s).
- Montage: a new picture every 1.25 s (about 38 frames) with a day label per picture; never reuse a picture inside a short stretch.
- Payoff: back to 2-4 s holds so it reads as calm.
- Cuts land on exact frames. Our renderer put .0 and .5 cuts one frame late, so the generator pulls those one frame earlier (the `_sh` helper). Always check the 3 or 4 cuts you care most about against the planned frame count, and move the one that is off.
- Every shot has a slow push in or out (zoom 1.0 to 1.1 over the shot, ease linear). A fully locked camera reads as a slideshow.

## 3. Shot types and camera
- Wide establishing (room, street, stairs) 1.0-1.15 zoom; medium on the character 1.25-1.45; close-up 2.3-3.0 on face or bed for emotional beats.
- Bedroom shots: side/top-down on the bed, camera pushing from 1.25 to 2.3 on "snooze".
- Desk/couch/mirror: camera slightly high, character off-centre, the monster fills the empty half of the frame.
- Camera fields in the film JSON: `cam {from:[x,y,zoom], to:[x,y,zoom], ease}`; `SET_CAMS` in sets.tsx are the per-set defaults. Use `from`/`to` on every beat that is held longer than 1 s.
- Fade to black between acts (`fadeOut` frames), flash frames (`flash`) on punches and big events.

## 4. Character drawing and poses
- Flat colour, thick dark outline, round head, big simple eyes. Eyes: two dots on a front view, one shifted dot per side on profile.
- Round frontal face for lying in bed (head on a pillow): eyes at +/-12 px, no neck or body showing beyond the head, rotation cancelled so the face stays upright.
- Expressions we used: sleep, tired, shock, determined, sad. Switch expression at the beat where the story turns, not before.
- Pose library worth reusing: lie, bedge, slump, sofaphone, deskslump, desk, reach, crawl (prone, dragging one forearm, 80-87 s), pushup, run/walk/trudge, climb/stairs, punch (wind-up 10 f, extension 3 f, hold 4 f, return 12 f), raise (one arm up), point/summit, sad.
- Monster voice: same character in black, taller, with poses lurk (behind chair), peek (over couch), loom (leaning over), monster (standing, slight sway). Rises into frame from below the floor line over 0.6-1.0 s with an eased `to` move; never pops.
- Walk cycles: 20 frames with 2 % bob. Run: 12 frame stride.

## 5. Colours and lighting
- Each act has its own palette: cold blue-grey for the loop (bedroom night, desk lamp), warm orange overlay and glow for effort (gym), saturated sky and green hill for the payoff, pure black for cards.
- Light sources are drawn: fridge open = pale blue-grey inside glow with wide slanted door; alarm clock glows red; gym has a yellow spark and glow on every punch hit.
- Silhouette layers (city, hills) in two or three darker tones behind the character give depth cheaply.
- A warm overlay (`warm` in Film2D) rises with the montage; use it as the visual "things are getting better" meter.

## 6. Text on screen
- Two kinds: (a) spoken-thought lines typed in white at about 17 characters per second, size 34-60, centred upper third; (b) big red bold lines at size >= 60 (up to 118) that appear whole for the harsh voice.
- The line starts after the cut, not on it: delay 0.3-0.5 s so the picture registers first. Do not let text show at the exact frame the picture is still empty; if in doubt delay it.
- A text lasts 0.8-3 s and ends on or just before the next cut.
- Cards: black background, 1 or 2 white lines per card, 2-4 s each, fade in/out. The last card is a command.
- Fields: `say:[R(text, start, end, at=[x,y], size, cps)]`; W for white; red = bold voice.

## 7. Day counters
- A small label at the lower-left of every montage picture ("DAY 12"). Values jump in uneven steps (1, 47, 121, 260, 365) so time feels like it flies.
- Keep the same font and position all film; only the number changes. Ending on a full year at wide zoom 1.8 is the strongest version.
- Field: `day:"DAY 260"` per beat; `dayLabel` in Film2D draws it.

## 8. Music structure (score2d sections)
- drone 0-72 s: low pad plus sub, slow tick (clock). Level quiet at 0-4 s (almost nothing), growing slightly. Brighter upper chord voices (audio_hi) come in at 4.5 s and are held until 38 s, then fade to 0.35 and lower.
- tick/pulse 96 bpm: appears as the loop speeds up (about 60-72 s).
- montage 72-122 s: kick plus bass sub, chord pad, hats; this is the loudest part. The mid band (250-1000 Hz) must stay about 12-15 dB below the lowest band or it sounds muddy: keep the upper-register chord voices almost off (audio_hi near 0.01) here.
- brief drone breath 122-124.5 s, then finale 124.5-145.2 s: pad plus melody, no sub, hi voices at about 0.7.
- title 145-158 s: warm pad, quiet events, fade to black over the last 2.5 s (cubed cosine).
- Sync to cuts: hits land on the cut or on the punch frame; give the extra bright clicks through `audio_onsets` so each important cut has a transient.

## 9. Sound effects
- Alarm: repeating two-tone beep, hand slap with a thump when snoozed. Heartbeat/tick under tension. Punch: thud plus a short bright click at the impact frame. Footsteps in the run/stairs sections. Short whoosh on camera pushes.
- Keep SFX lower than the music pad except on punches and slaps; those are the accents the ear tracks.

## 10. Feature and JSON map
| Need | Where |
|---|---|
| Beats / cuts | `add(t, set=..., chars=[...], cam=..., say=[...], day=...)` in the generator, written to content/films2d/*.json, converted by `python -m pipeline.film2d plan` |
| Set (room) | `set`: bedroom, desk, couch, street, gym, fridge, mirror, stairs, hill; `arg` for per-set state (clock time, fridge open, mirror crack) |
| Character | `{look, x, y, pose, expr, dir, scale, to, ease}` |
| Props | `things:[{name:"phone", hand:0}]` |
| Camera | `cam`, `SET_CAMS` |
| Transitions | `fade`, `fadeOut`, `flash` |
| Text | `say` with R/W helpers; cards as `black` beats |
| Level curve | `audio_trim [[t,dB],...]` (freeze it as JSON, never derive it from a file that gets overwritten) |
| Brightness | `audio_bright`, `audio_hi`, `audio_air`, `audio_onsets` |
| Music section map | score2d tags drone/tick/pulse96/montage/slam/finale/title and `LEVEL` dict |

## 11. Workflow lessons
- Compare against a target per second (RMS, spectral centroid, octave bands), not only by ear: the mud was found by ablating one component at a time, not by guessing.
- Keep stills quick (about 2-3 min) for picture changes, the full render (6-8 min) only once per round.
- Before blaming "wrong content" at a cut, check for a one-frame lag.
- Freeze any derived curve in a JSON file; do not rebuild it from a moving measurement.

## 12. Thumbnails (Sam, Dec 10: "maybe the most important thing")
A film is clicked or skipped on its thumbnail at 168x94 in the suggested list. Every film gets THREE designed candidates, a blocking check
(`pipeline/thumb_check.py`) and the best passing one becomes `content/films2d/NNN-slug-thumb.jpg` (the others `-thumb-b.jpg`, `-thumb-c.jpg`).
Our own look only: our characters, no copied logos / brands / characters, kid-safe, a face that keeps the film's own (real, varied) skin tone, nothing covers a face.
The check cannot judge taste: always LOOK at the sheet at 168x94 and ask "do I know what this is, what the person feels, and do I want to know more?".

**What a thumbnail is (Sam's Dec 10 eye check, every point is a rule)**
1. BIG readable emotion. The tiny grin / "determined" teeth grimace / small cry do not read at 168x94. Use only the three BIG faces: `wow` (joy: huge eyes with a shine, wide open smile with tongue), `despair` (huge eyes looking up, tears, wide open wailing mouth, brows slanting up in the middle), `gasp` (huge round eyes, tiny pupils, high arched brows, open "O" mouth). The check allows only these (`emotion`).
2. Figure / ground. The hero must never melt into the background. Put a COMPLEMENTARY backdrop behind him: the skin is brown-orange (hue 20-30), so the ground is blue / teal / violet (`back: [centre, edge]`, `backO` 0.9, `blur` 4 so the set behind stays a quiet hint, set `bright` 1.0), plus a light rim and halo around the hero (`rim`, default warm white; use a cool white on warm-ish grounds). Never an orange sky behind an orange-brown hero. Checked: skin vs the ring around the head `fig_ground` (dE >= 28 at 10-30 px and 30-90 px) and `hue_clash` (hue distance >= 35 degrees when both are saturated).
3. Real skin. The set is brightened, the hero is NOT (the thumbnail filter only touches the set), so the tone of `cast.hero.skin` shows (`skin_tone`: median skin within dE 30 of the film's hex). Far arm and leg follow the same hex, a shade darker.
4. Frame head + shoulders + ONE clear hand gesture. Camera `[603, 395, 3.6]` puts the head on the left third (flip the hero with `dir: -1` and `[397, 395, 3.6]` for the right side); pose `point` (arm straight out at the story object) or `reach`. Never the `stand` / `sad` poses (the near arm hangs in a loop in front of the body and the figure reads as a blob). The body is cut at the thighs by the frame, the head stays whole.
5. The story object reads instantly. One object, 2 at most, BIG (>= 130 px on its long side, area >= 9000 px, = 17 px at 168x94: `obj_size`), fully in the frame (`obj_edge`), colour clearly apart from the ground (`obj_contrast`). Use the thumbnail things: `coinbig` (a coin with an edge, ring, $ and shine), `jarglass` (clear glass, separate coins at the bottom: `v` 0..1 = 0..9 coins; never a yellow block), `cashbig` (banknote), `page` (a blank sheet and a pen), `crumpled` (pile of crumpled paper), `clockface` (analog clock, red pie of `v` minutes). Hold it in the hand with `"hand": 0, "dx": 62, "dy": -4` or put it at world x / y beside the hand.
6. Curiosity gap. The picture and words raise a question, they do not tell the ending: no full jar, no finished sign, no "RICH". List the end-state props and words in the film json `"spoilers": {"things": [{"name": "jar", "v_min": 0.5}, {"name": "sign"}], "words": ["FULL"]}`; a candidate that shows one fails (`spoiler`). Show the moment BEFORE the answer: an empty jar and a shocked face, one coin about to drop, a blank page and a despairing face, a pile of failed tries.
7. Words: 1-3, <= 14 letters, a verb / feeling / number the film earns, at most ONE highlighted word (`red: ["WORD"]`, colour `hl`, default yellow `#ffe21f`; `hl_count`). The highlight must stand out from the ground around the words (dE >= 40, and never red on an orange / red ground: `hl_clash`). Words sit on the side away from the face (`pos`), capital height >= 80 px, contrast >= 3 at 168x94.

**The three candidates** (film json `"thumbs": [ {...}, {...}, {...} ]`: `words`, `red`, `pos`, `beat`, plus `back`, `backO`, `blur`, `rim`, `hl`, `bright`):
- 3 DIFFERENT pictures: a different moment of the story, a different backdrop colour, a different story object, a different pose side (one with the hero on the right), a different BIG emotion, different words. Never three crops of one scene (the check drops a copy: distance < 0.06).
- Moments that work: the loss / the question (despair or gasp at the empty object), the promise (wow, the one coin, the clock), the cost (despair, the pile of failures). Do not repeat the picture of a Short cover or another film's thumbnail.
- Hero face BIG (head >= 150 px, aim 220-260) on ONE side, not cut by the frame; nothing (words, object, monster) on the face (>= 85 % visible, 10 px gap to the words).
- Camera `cam.from [cx, cy, zoom]`: screen = 640 + (x - cx) * zoom. A hero at x = 500 with `[603, 395, 3.6]` puts the head at x ~ 290, y ~ 300.
- Words: never the film title, never a question the film does not answer.

**Make them** (the Saturday routine does this for every film before it is "ready"):
1. `python -m pipeline.film2d thumbs content/films2d/NNN-slug.json toon/thumbsNNN.json` writes `toon/thumbsNNN.json`, `_face`, `_heads`, `_obj` and prints the four `toon/stills.txt` lines (normal, face, heads, obj: the other three are mask passes of the same picture that the check measures).
2. Put those four lines in `toon/stills.txt`, push branch `toon-stills` (never force), take the stills from `toon-stills-results-<run>` (files `r/v1_0.jpg`, `v1_30.jpg`, `v1_60.jpg`, then `v2_*` face, `v3_*` heads, `v4_*` obj).
3. `python -m pipeline.thumb_check pick content/films2d/NNN-slug.json --normal R/v1_ --face R/v2_ --heads R/v3_ --obj R/v4_ --sheet /tmp/thumbs.jpg` scores each candidate, writes the thumbnails and `content/films2d/thumbs/NNN-slug.json`, exit 1 when none passes. Look at the sheet. If none passes or the picks look weak, fix the candidates (the fails are named) and run again. Commit the three jpgs + the report with the film. To compare with an earlier thumbnail: `python -m pipeline.thumb_check sheet out.jpg film.json --old old-thumb.jpg`.

**The blocking check** (fails block a candidate, details in the docstring of `pipeline/thumb_check.py`): 1-3 words; capital height >= 80 px and contrast >= 3 at 168x94; hero head >= 150 px, on one side, not cut, >= 85 % visible; 0 px of words on the face and a 10 px gap; a BIG expression (wow / despair / gasp); skin tone kept; figure / ground dE >= 28 and hue distance >= 35; story object >= 130 px long, inside the frame, dE >= 22 from the ground; 1-2 story objects; no spoiler prop / word; at most one highlighted word, dE >= 40 from its ground; mean luma >= 0.25 and range >= 0.45; not a near-duplicate of another film's thumbnail or of a Short cover (`analytics/covers`); not the same words as another film; JPEG < 1.9 MB.
`films.yml` runs `thumb_check verify` before rendering: no passing report, or a thumbnail changed after the check, stops the run (the film stays queued). Editing the jpg by hand needs a new `pick`.

**Upload**: with FILM_UPLOAD=youtube the thumbnail is set by `thumbnails.set` right after the video. If YouTube refuses, the film json gets `"thumb_set": false` and `python -m pipeline.films thumbfix` (stats.yml, daily) retries until it works.
