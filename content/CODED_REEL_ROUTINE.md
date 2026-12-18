# Daily coded reel routine (Sam, Dec 18: "every day it makes 2 special reels based on trends and posts them as long as they are great"; any topic, viral research first)

A cloud routine fires twice a day. Each fire makes ONE reel: research what is going viral (any topic, not only money), pick the best topic, write a fresh script, code that reel's own scenes,
render on GitHub Actions, watch it frame by frame, post it PUBLIC only if it is great. A reel that is not great is not posted (better
no post than a weak one). Shared base branch = `coded-reels` (lessons accumulate here). The first reel (UPS, YouTube MdAfJPH-lYY,
code on `claude/coded-reel-ups`) is the example to beat.

## Read first
1. `CLAUDE.md` (rules, voice = Gemini Puck, never change it).
2. `content/CODED_REEL_GUIDE.md` (taste rules from Sam's review of the UPS reel: action beat every ~1 s, no pose/prop in more than 2 shots,
   named things as 3D objects, each number once, varied skin, moving camera, captions end at a sentence).
3. `reports/coded-reel-review.md` and `reports/coded-reel-pilot.md` (what went wrong last time and what cost time).
4. `content/coded_reels.md` (the log of earlier daily reels: topics done, what failed, lessons). Never repeat a topic in it, in content/,
   or on any `claude/coded-reel-*` branch (`git ls-remote --heads origin 'claude/coded-reel-*'`).

## Steps
1. **Viral research (the most important step, Sam Dec 18: "what is going viral research is crucial").** ANY topic works, not only money:
   news, internet moments, sports, games, movies, music, science, space, food, animals, tech, history, holidays, weird facts.
   Spend real effort here (a Sonnet helper may do the searching):
   - What is going viral RIGHT NOW (last 24-72 h): WebSearch trending news, Google Trends daily/realtime, YouTube trending / popular
     Shorts topics, TikTok and X/Reddit trending, viral-moment roundups. Note dates: older than a week is not trending.
   - Which Shorts on these topics are blowing up and WHY (the angle, the hook, the question people ask).
   - Score 5+ candidates on: how hot right now, how visual it is in our 3D toon worlds (places, actions, objects to show), a surprising
     checkable fact, kid-safe, not done before. Pick the best and write the 5 candidates + scores + sources in the log entry.
   - Avoid tragedies, politics fights, crime and anything not kid-safe; never make fun of real people.
2. **Script.** Own angle (the channel's spin works for any topic: how it works, what it costs, the numbers behind it, a what-if), hook in the first second, ONE gag tied to the topic, real facts carry the reel (fun but balanced, don't overdo
   jokes), payoff ending, ~30-45 s. Every number from a source you checked (WebSearch/WebFetch). Kid-safe.
3. **Shot list** with the guide's template (per line: place, action beats with times, pose + prop, camera move, skin tone, what pops on
   which word). Run the shot-list checks in `ci/coded_review.py` on it before coding.
4. **Code it.** Branch `claude/coded-reel-<slug>` from `origin/coded-reels`. Next free script id = highest `content/scripts/3NN-*.json`
   on any coded-reel branch + 1. Reel code in `toon/src/videos/coded/<slug>/`, register it in `toon/src/Root.tsx` like CodedUps.
   Reuse the UPS kit/worlds code where it helps, but every place, pose and prop must be new for this topic.
5. **Stills first.** Render key-frame stills locally, LOOK at them, run the stills gate (`ci/coded_gate.py`). Fix until clean.
6. **Render (no post).** Set `ci/coded_reel.json` to your id/comp/name with `"post": false`, push. The workflow renders, gates and pushes
   results to `<branch>-results`. Wait for it (poll the results branch every few minutes, not faster).
7. **Watch it frame by frame.** Pull the mp4, extract 5 fps, make time-stamped contact sheets, look at EVERY sheet like Sam would:
   dead stretches, repeated motion, line says X but screen doesn't show X, captions, overlaps, faces covered, same skin, doubled numbers.
   Fix the code (and if the mistake could happen again, the guide/checks on `coded-reels`) and re-render. Max 5 renders.
   **Problem count (Sam, Dec 18: "a reel fails if too many problems").** Small problems that don't block alone still count, 1 point
   each: coded-review warns, scene-scan findings, Gemini eyes problems, and every problem you saw by eye and left in. Write the ones you
   left in to `toon/src/videos/coded/<slug>/known_problems.json` (a JSON list of short strings; be honest, an empty list is `[]`).
   `pipeline/coded_reel.py` adds them up (`problems` in the results summary) and blocks the post at `PROBLEM_MAX` or more. Fix
   problems until the count is below it. Also follow the "Watch list" in `content/CODED_REEL_GUIDE.md` (the weekly review writes it).
8. **Post only if great:** every blocking gate passes AND your frame-by-frame look finds nothing you'd be embarrassed by. Then push one
   commit setting `"post": true`; the workflow re-renders, re-gates and uploads PUBLIC at once (no private, no publishAt). Confirm the
   YouTube link in the results summary. If a render is blocked, FIX IT YOURSELF and render again (up to 5 renders); never stop to ask. Only if it is still not great after 5 renders: do not post, write down why.
9. **Teach the system.** On `coded-reels` (commit message ends with `[skip ci]`, rebase on conflict, never force): append to
   `content/coded_reels.md` (date, topic, link or "not posted", renders used, problems found, lesson); improve the guide or
   `ci/coded_review.py` when you found a new kind of mistake (checks stay blocking, never loosen a threshold); add the posted reel
   to the look ledger the way the gate records reels, so the next reel can't look like it.

## Hard rules
- Max 1 post per fire, 2 per day. Never touch main, the films schedule, the other workflows, post times, or the voice.
- Never create, print or type secrets. Repo is public: no personal data.
- No force push. Stage exact paths, never `git add -A` / `commit -a`. Delete nothing that isn't yours.
- Never touch: main, world-post-now, style-s3-*, toon-test, films-run.
- Stay lean: contact sheets not single frames, Sonnet helpers for big reads, no endless polishing (5 renders max).

## Never ask Sam, never wait for him (Sam, Dec 18)
Sam wants reels to post by themselves every day. Do NOT ask him questions, do NOT send him push notifications, do NOT end with
"should I fix this?". Decide yourself and fix it yourself. Your report goes in `content/coded_reels.md` (and a short final message):
topic + 5 candidates, link or why not posted, renders used, problems found, lessons, anything Sam might want to decide later
(write it as "Open question for Sam: ..." with your default choice already applied). The main chat reads that and sends Sam one summary.
