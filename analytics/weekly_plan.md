# This week's mix (2026-12-15)

Made by `python -m pipeline.weekly_mix` from analytics/stats.json + retention.json (Shorts posted in the last 21 days, at least 48 h old). Saturday parts follow the **counts per part** below instead of a fixed mix.

## Lanes

| lane | Shorts | median views 48 h | median watched | |
|---|---|---|---|---|
| famous-athlete | 7 | 999 | 74% |  |
| famous-other | 6 | 1060.5 | 74% |  |
| story-plan | 11 | 996 | 63% |  |
| story-history | 2 | 133.0 | 81% | EXPERIMENT |
| whatif | 6 | 1100.5 | 75% | FOCUS |
| pov | 5 | 1151 | 68% |  |
| how | 0 | – | – | paused |
| careers | 0 | – | – | paused |

## Going viral (top 5, last 21 days)

- 1216 views, pov, 3d look, 70% watched: **Spotify Hands Almost 70% of Your Bill Away** — "Spotify hands almost 70 cents of every dollar away. Who gets it?"
- 1191 views, famous-athlete, 3d look: **Aaron Judge Turned Down $213.5 Million** — "Aaron Judge turned down 213.5 million dollars. Then he bet on one season."
- 1165 views, pov, 3d look, 68% watched: **A $70 Game Hands $21 to the Store** — "A 70 dollar game gives the store 21 dollars. But the studio that built it never sees those"
- 1164 views, famous-athlete, 3d look: **From Zero Scholarship Offers to $330 Million** — "Josh Allen got zero college scholarship offers. Now the Bills pay him 330 million dollars."
- 1152 views, famous-other, 3d look, 89% watched: **His Parents Put $245,573 Into Amazon** — "Jeff Bezos's parents put 245,573 dollars into Amazon."

## Not working (bottom 5)

- 1 views, story-plan: The Quiet Jar: Where Did Every Coin Go? — "You passed Kobe, yet something is still missing."
- 1 views, story-plan: Harden Passed Kobe, So We Gave Him a Plan — "You passed Kobe, yet something is still missing."
- 1 views, pov: Your 1 Coin Joins 1.5 Million Euros a Year — "Tourists toss 1.5 million euros into one fountain. But you only throw one coin."
- 1 views, famous-other: From Bagging Groceries to $232.5 Million — "A former grocery bagger's tour made 232.5 million dollars."
- 4 views, famous-athlete: 17 Fastballs Earned a Cadet $9.2 Million — "A cadet, not a pro, got baseball's record bonus. Now, his name is Paul Skenes, and he star"

Look: old 0 Shorts (median None), 3D 37 Shorts (median 1015).

Length test: short 8 Shorts (median 626.0 views, 81% watched), long 2 Shorts (median 241.5 views, 70% watched) — too few yet to call.

## Plan for each Saturday part (10 scripts)

- famous-athlete: **4**
- famous-other: **1**
- story-plan: **1**
- story-history: **2** (EXPERIMENT: least known; twist: make half of them short (25-32 s, length_test short) and half long (38-55 s with a bridge every ~7 s, length_test long))
- whatif: **1** (FOCUS: best views x watched, x1.5)
- pov: **1**
- Athlete-money stories (famous-athlete + story-plan): **5** of 10 (about half, Dec 1: the best ones watch 100%+ and loop; write story-plan as a sport hero in a kit so the queue's athlete lane fills).
- how / careers: 0 (paused by Sam)

Fewer than 10 needed? Keep the ratio, but every active lane still gets at least 1 and the experiment 2.
Write the focus lane like the top 5 above (same hook shape, same kind of person); never copy their lines.

## Last week's bet

- Bet of 2026-12-12: focus **whatif**, experiment **story-history** (angle).
  - whatif: too early (0 Shorts with 48 h stats since then).
  - story-history: too early (0 Shorts with 48 h stats since then).
