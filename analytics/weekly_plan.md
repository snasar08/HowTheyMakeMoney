# This week's mix (2026-11-29)

Made by `python -m pipeline.weekly_mix` from analytics/stats.json + retention.json (Shorts posted in the last 21 days, at least 48 h old). Saturday parts follow the **counts per part** below instead of a fixed mix.

## Lanes

| lane | Shorts | median views 48 h | median watched | |
|---|---|---|---|---|
| famous-athlete | 22 | 1043.0 | 74% |  |
| famous-other | 9 | 1023 | 80% |  |
| story-plan | 2 | 249.0 | 46% |  |
| story-history | 1 | 256 | 58% | EXPERIMENT |
| whatif | 3 | 1094 | 70% | FOCUS |
| pov | 1 | 1151 | 74% |  |
| how | 14 | 97.5 | 68% | paused |
| careers | 10 | 37.5 | 72% | paused |

## Going viral (top 5, last 21 days)

- 1302 views, famous-athlete, old look, 71% watched: **The 180 Million Euro Teenager** — "A club paid 180 million euros for a teenager. The most expensive teen ever."
- 1255 views, famous-athlete, old look: **From a Napkin Contract to $1.1 Billion** — "Why was a soccer star's first contract written on a napkin?"
- 1208 views, how, old look, 76% watched: **From $2.46 Billion to $4 Trillion** — "In 1997, all of Apple was worth 2.46 billion dollars. Today? Over 4 trillion."
- 1166 views, famous-athlete, old look: **From a $2.5M Shoe Deal to $4.7 Billion** — "Why is a retired player still getting richer?"
- 1164 views, famous-athlete, 3d look, 126% watched: **From Zero Scholarship Offers to $330 Million** — "Josh Allen got zero college scholarship offers. Now the Bills pay him 330 million dollars."

## Not working (bottom 5)

- 2 views, how: Visa Kept $20 Billion Without Lending a Dime — "How does Visa make billions without ever lending you a dollar?"
- 6 views, story-plan: Nike's Plan: Own Every Dunk, Even on the Moon — "Nike wants to own every dunk, even on the Moon. So step one: sign the best young athletes "
- 8 views, careers: 54% of US Firefighters Are Volunteers — "Who fights the fires in your town? Maybe a volunteer."
- 12 views, careers: Vets Earn $130,100. Getting In Is the Hard Part — "The typical vet earns 130,100 dollars a year. Getting there is the hard part."
- 13 views, how: Planet Fitness Made $310 Million on Machines — "Who do you think buys all the treadmills at Planet Fitness?"

Look: old 44 Shorts (median 708.5), 3D 18 Shorts (median 1052.5).

Length test: short 1 Shorts (median 256 views, 58% watched), long 0 Shorts (median None views, – watched) — too few yet to call.

## Plan for each Saturday part (10 scripts)

- famous-athlete: **3**
- famous-other: **2**
- story-plan: **1**
- story-history: **2** (EXPERIMENT: least known; twist: make half of them short (25-32 s, length_test short) and half long (38-55 s with a bridge every ~7 s, length_test long))
- whatif: **1** (FOCUS: best views, x1.5)
- pov: **1**
- how / careers: 0 (paused by Sam)

Fewer than 10 needed? Keep the ratio, but every active lane still gets at least 1 and the experiment 2.
Write the focus lane like the top 5 above (same hook shape, same kind of person); never copy their lines.

## Last week's bet

- Bet of 2026-11-28: focus **famous-athlete**, experiment **story-history** (length).
  - famous-athlete: too early (0 Shorts with 48 h stats since then).
  - story-history: too early (0 Shorts with 48 h stats since then).
