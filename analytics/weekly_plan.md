# This week's mix (2026-12-14)

Made by `python -m pipeline.weekly_mix` from analytics/stats.json + retention.json (Shorts posted in the last 21 days, at least 48 h old). Saturday parts follow the **counts per part** below instead of a fixed mix.

## Lanes

| lane | Shorts | median views 48 h | median watched | |
|---|---|---|---|---|
| famous-athlete | 7 | 1004 | 72% |  |
| famous-other | 6 | 1060.5 | 74% |  |
| story-plan | 9 | 1010 | 63% |  |
| story-history | 2 | 133.0 | 74% | EXPERIMENT |
| whatif | 6 | 1100.5 | 79% | FOCUS |
| pov | 5 | 1151 | 68% |  |
| how | 0 | – | – | paused |
| careers | 0 | – | – | paused |

## Going viral (top 5, last 21 days)

- 1216 views, pov, 3d look, 70% watched: **Spotify Hands Almost 70% of Your Bill Away** — "Spotify hands almost 70 cents of every dollar away. Who gets it?"
- 1191 views, famous-athlete, 3d look, 72% watched: **Aaron Judge Turned Down $213.5 Million** — "Aaron Judge turned down 213.5 million dollars. Then he bet on one season."
- 1165 views, pov, 3d look, 68% watched: **A $70 Game Hands $21 to the Store** — "A 70 dollar game gives the store 21 dollars. But the studio that built it never sees those"
- 1164 views, famous-athlete, 3d look: **From Zero Scholarship Offers to $330 Million** — "Josh Allen got zero college scholarship offers. Now the Bills pay him 330 million dollars."
- 1152 views, famous-other, 3d look, 89% watched: **His Parents Put $245,573 Into Amazon** — "Jeff Bezos's parents put 245,573 dollars into Amazon."

## Not working (bottom 5)

- 1 views, pov: Your 1 Coin Joins 1.5 Million Euros a Year — "Tourists toss 1.5 million euros into one fountain. But you only throw one coin."
- 1 views, famous-other: From Bagging Groceries to $232.5 Million — "A former grocery bagger's tour made 232.5 million dollars."
- 6 views, story-plan: Nike's Plan: Own Every Dunk, Even on the Moon — "Nike wants to own every dunk, even on the Moon. So step one: sign the best young athletes "
- 10 views, story-history: He Lost His Rabbit. The Mouse Made $94.4 Billion. — "You're Walt Disney, and you make 94.4 billion dollars."
- 70 views, whatif: One Viewer Watching 95 Billion Hours of Netflix — "Netflix streamed over 95 billion hours in six months. Now picture one viewer."

Look: old 0 Shorts (median None), 3D 35 Shorts (median 1015).

Length test: short 6 Shorts (median 1003.0 views, 71% watched), long 1 Shorts (median 479 views, 63% watched) — too few yet to call.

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
