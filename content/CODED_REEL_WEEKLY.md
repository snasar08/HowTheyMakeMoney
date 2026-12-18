# Weekly coded-reel review (Sam, Dec 18)

Sam: "Once a week ... watch a reel and fix everything, or add a feature that checks for problems and fixes them in the next reel,
and a system where a reel fails if too many problems." The daily routine (`content/CODED_REEL_ROUTINE.md`) makes and posts the
reels; this weekly run watches what went out, finds what the daily checks missed, and fixes the SYSTEM so the next reels are better.
You never post, never render a new reel, never ask Sam anything and never send notifications. Base branch: `coded-reels`.

## Steps
1. **Collect the week.** `git fetch origin 'refs/heads/claude/coded-reel-*:refs/remotes/origin/claude/coded-reel-*' coded-reels`.
   For every coded reel from the last 7 days (`content/coded_reels.md` + the `*-results` branches): take the LAST run folder
   (its `summary.json`, `review.json`, mp4). Posted reels first; also the ones that were not posted.
2. **Watch each posted reel frame by frame.** `python ci/coded_review.py <mp4> <run>/props.json <run>/g_probe.json --sheets <dir>`
   gives 5 fps time-stamped contact sheets; look at EVERY sheet like Sam would. Read the script line for each second. List every
   problem with its time: dead or slow stretches, the line says X but the screen doesn't show X, repeated motion or poses, captions
   (broken across sentences, wrong grammar, cut off, covering faces), overlaps, glitches, heads cut off, same skin, doubled numbers,
   look-alike reels, unfunny or confusing beats. Also read each run's `problems` list and the eyes/scene-scan notes.
3. **Sort each problem:** (a) already caught by a check -> why did the daily run still post it? fix the routine doc;
   (b) a new kind -> add or sharpen a check in `ci/coded_review.py` (blocking if it is clearly wrong, a warn that counts toward the
   problem limit if it is a judgement call) and prove it: run the check on that reel's mp4 and show it now fires, and on a clean
   stretch to show it doesn't fire falsely; (c) needs judgement, not code -> add a line to the "## Watch list" section at the end
   of `content/CODED_REEL_GUIDE.md` (create it if missing; keep it at most 12 lines, drop lines the checks now cover).
   If a fix belongs in the renderer/kit (e.g. captions chunked badly), fix it there so the next reel can't have it.
4. **Problem limit.** `PROBLEM_MAX` in `pipeline/coded_reel.py` (fail at that many small problems or more). If every reel this
   week scored at most `PROBLEM_MAX - 2`, lower it by 1 (never below 2). Never raise it, never loosen any other threshold.
5. **Commit and report.** One commit on `coded-reels`, message ending `[skip ci]`, stage exact paths, rebase on conflict, never force.
   Append a "Weekly review <date>" section to `content/coded_reels.md`: reels watched, problems found (with times), what you
   changed (check / guide / renderer / limit), and "Open question for Sam: ..." lines with the default you applied.

## Hard rules
Never touch main, world-post-now, style-s3-*, toon-test, films-run, post times, the films schedule, other workflows or the voice.
Never set `"post": true`, never push to a `claude/coded-reel-*` branch (that triggers renders). No secrets, no personal data
(public repo). Checks stay blocking. Keep it lean: contact sheets, not single frames; stop after the week's reels.
