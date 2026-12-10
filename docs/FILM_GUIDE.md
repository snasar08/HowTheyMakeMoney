# Film guide: lessons for our own Film2D films (structure, camera, text, sound)

All numbers measured on a 1280x720, 30 fps, 158 s test film. Use them as defaults, not laws.

## 1. Story arc (shape)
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
Our own look only: our characters, no copied logos / brands / characters, kid-safe, a face that does not look white (use the film's own cast look), nothing covers a face.

**The three candidates** (film json `"thumbs": [ {...}, {...}, {...} ]`, same shape as before: `words`, `red`, `pos`, `beat`):
- 3 DIFFERENT pictures: a different moment of the story, a different set / colour, a different story object and different words. Never three crops of one scene (the check drops a copy: distance < 0.06).
- Moments that work: A the loss / the problem (sad or cry, the empty object), B the promise / the key object (determined, the one coin, the clock), C the payoff or the twist (grin or shock, the full jar, the sign). Do not repeat the picture of a Short cover or another film's thumbnail.
- Rules learned: hero face BIG (head >= 150 px, aim 220-260) on ONE side, left preferred; ONE strong emotion (cry, sad, angry, shock, scared, determined, grin; never sleep / neutral / tired); at most 3 BIG words (1-2 is best), red on the key word, `size` 120-170, on the side away from the face (`pos` tl / tr / bl / br); ONE clear story object (1, at most 2) next to the face, big (`s` 1.5-4); high contrast; the scene is brightened automatically (`bright` 1.3, vignette lighter): pick sets that are not black (hill, street, desk; the `store` set has an OPEN sign behind the words corner), never push `bright` above 1.6 (it washes the skin tone to cream: the hero keeps the film's own tone, set `cast.hero.skin` in the film json, e.g. `#8c5a3a`), use `lift` 0.1-0.2 (a grey screened over the picture) to raise a dark set instead; red words need a dark or neutral ground (red on an orange hill fails contrast: leave `red` empty there); a hero pose with a raised arm covers the face: use `stand`; nothing (words, object, monster) on the face.
- Camera `cam.from [cx, cy, zoom]` frames it: screen = 640 + (x - cx) * zoom. A standing hero at x = 500 with `[630, 270, 2.4]` puts the head on the left third. Words are drawn in the corner by `pos`; keep the monster out unless it is the point (then small, far side).
- Words: a verb or a feeling or a number the film earns ("GONE", "ONE COIN", "10 MIN", "365 DAYS"), never the film title, never a question the film does not answer.

**Make them** (the Saturday routine does this for every film before it is "ready"):
1. `python -m pipeline.film2d thumbs content/films2d/NNN-slug.json toon/thumbsNNN.json` writes `toon/thumbsNNN.json`, `thumbsNNN_face.json`, `thumbsNNN_heads.json` and prints the three `toon/stills.txt` lines (normal, face, heads: the face / heads passes are masks of the same picture that the check measures).
2. Put those three lines in `toon/stills.txt`, push branch `toon-stills` (never force), take the stills from `toon-stills-results-<run>` (files `r/v1_0.jpg`, `v1_30.jpg`, `v1_60.jpg`, then `v2_*` face, `v3_*` heads).
3. `python -m pipeline.thumb_check pick content/films2d/NNN-slug.json --normal R/v1_ --face R/v2_ --heads R/v3_ --sheet /tmp/thumbs.jpg` scores each candidate, writes the thumbnails and `content/films2d/thumbs/NNN-slug.json`, exit 1 when none passes. Look at the sheet: the check cannot judge taste (is the face readable, is it a good story picture, is the emotion right?). If none passes or the picks look weak, fix the candidates (the fails are named) and run again. Commit the three jpgs + the report with the film.

**The blocking check** (fails block a candidate, details in the docstring of `pipeline/thumb_check.py`): 1-3 words; capital height >= 80 px (= 10.5 px at 168x94) and contrast >= 3 at 168x94; hero head >= 150 px, on one side, not cut by the frame, >= 85 % visible; 0 px of words on the face and a 10 px gap; strong emotion; 1-2 story objects; mean luma >= 0.25 and range >= 0.45 (bright, high contrast); not a near-duplicate of another film's thumbnail or of a Short cover (`analytics/covers`); not the same words as another film; JPEG < 1.9 MB.
`films.yml` runs `thumb_check verify` before rendering: no passing report, or a thumbnail changed after the check, stops the run (the film stays queued). Editing the jpg by hand needs a new `pick`.

**Upload**: with FILM_UPLOAD=youtube the thumbnail is set by `thumbnails.set` right after the video. If YouTube refuses, the film json gets `"thumb_set": false` and `python -m pipeline.films thumbfix` (stats.yml, daily) retries until it works.
