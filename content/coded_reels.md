# Coded reels log (one entry per daily fire; newest at the bottom)

| Date (UTC) | Topic | Script id / branch | Result | Renders | Problems found | Lesson |
|---|---|---|---|---|---|---|
| 2026-12-18 | How UPS makes money | 300 / claude/coded-reel-ups | posted https://youtube.com/shorts/MdAfJPH-lYY (Sam: best reel yet) | 3 CI | box-carry pose in ~12 of 16 shots; dead loan stretch 6-12 s; tags instead of 3D things; numbers shown twice; same skin tone; captions across sentences | see CODED_REEL_GUIDE.md and reports/coded-reel-review.md |
| 2026-12-18 (fire 1, 13:08 UTC) | "Dunesday": Avengers: Doomsday and Dune: Part Three open the same day; why a $270M movie needs ~$700M | 301 / claude/coded-reel-dunesday | **posted PUBLIC https://youtube.com/shorts/ebhwZlQ7viI** (render 4, ~15:25 UTC, after Sam said to finish it himself in-session): render 3 had been blocked by `dead_stretch` (1.6 s at 3.5-5.1 s, Kofi's podium shot), fixed with press flashbulbs + tower rows landing through the shot; then every gate passed, clarity 0.98, eyes 8/10 (notes: captions "DOLLARS IS" / "WHAT AVENGERS" read awkwardly) | 4 CI (3 + 1 Sam-approved; +16 local stills-gate passes, 2 local sweeps) | r1: marquee/sign names wider than the portrait frame were hidden, America map never grew, $700M goal and ticket tear out of frame, Whisper "Dune's day" in captions; r2: blank wall in line 2, neon letters showed box edges, kiosk/truck labels cut, passer-by over the lens; r3: one dead stretch | see CODED_REEL_GUIDE.md section 4 (Dunesday) |
| 2026-12-18 (fire 2, 19:04 UTC) | "Harry Potter's $25 Million Episodes": HBO's Harry Potter series (premieres Dec 25) costs ~$25M an episode vs ~$15M for Game of Thrones' last season | 302 / claude/coded-reel-pottercost | **posted PUBLIC https://youtube.com/shorts/6gc_GKzmMhE** (render 4, 20:53 UTC): every blocking gate passed, clarity 0.96, eyes 9/10, problems 3 (< 4: scene-scan badge exit at 29.1 s, eyes 'CHRISTMAS label redundant', known: line-1 caption chunks break mid-phrase) | 4 CI (render 2 re-ran its failed jobs once after a GitHub outage at checkout; ~17 local stills-gate passes, 1 local 10 fps sweep) | r1: Bo's skin -32 luma (beard + dark hex), Lu's face under the caption, a falling bill 1.3 m from the lens, 12/16 heroes centred; r2: HARRY POTTER sign never came back after hideCut hid it in the first 0.4 s, heroes visible 1 frame into the next shot, captions lingering into the next world, a cash brick / stone block over the hero's mouth, 'WORTH 25 / MILLION EACH' caption split; r3: Kai skin -34 at his first frame, Pia->Jo cut too similar (counted as a teleport) | see CODED_REEL_GUIDE.md section 4 (Potter cost) |
| 2026-12-19 (fire 1, 13:04 UTC) | "174 Million Shoppers in One Day": Super Saturday (Dec 19, the last Saturday before Christmas), NRF expects a record 173.8M shoppers | 303 / claude/coded-reel-supersat | **posted PUBLIC https://youtube.com/shorts/q7jkziLYq1Y** (render 4, 14:18 UTC): every blocking gate passed, clarity 0.96, eyes 9/10, voice check 91, problems 2 (< 4: eyes "cover image generic", known: LAST YEAR pile overlaps the bag tower) | 4 CI (~12 local stills-gate passes, 3 local key-word still checks) | r1: walkers and a van crossing in front of the lenses (Tess face covered, Ivy shot white for 0.6 s), named things placed in the world out of frame at their words (day boxes, LAST YEAR pile, forecast board), HAPPY SHOPPING hidden by hideCut, Christmas not shown on its word; r2: look ledger 0.454 vs 301 (line 3 first act pickup = 301 line 3); r3: clean (eyes false caption notes), Rae ran in place, a passer-by behind Ben | see CODED_REEL_GUIDE.md section 4 (Super Saturday) |

### 2026-12-18 fire 1: viral research (5+ candidates, last 72 h; WebFetch was blocked for most hosts, facts from WebSearch result pages)
| Candidate | Hot | Visual | Checkable number | Kid-safe | Total | Note |
|---|---|---|---|---|---|---|
| Avengers: Doomsday vs Dune: Part Three, both open Dec 18 ("Dunesday") | 10 | 8 | 9 | 8 | **35** | picked: forecasts $400M+ (Box Office Pro), record $360M (Spider-Man: Brand New Day, Aug 2026), Dune cost $270M / ~$700M break-even (Variety via World of Reel), Dune holds US IMAX |
| NORAD Santa Tracker (Dec 24) | 7 | 9 | 6 | 10 | 32 | 1955 misprint story; year count conflicts (70th vs 72nd); good for Dec 22-23 |
| GTA VI sales ($3.79B day one, Nov 20; Game of the Year Dec 10) | 8 | 7 | 10 | 5 | 30 | M-rated game: money-only angle |
| Hunger Games: Sunrise on the Reaping (3rd weekend) | 5 | 6 | 6 | 6 | 23 | older |
| Zero A.D. topped last weekend ($14.0M) | 4 | 5 | 5 | 8 | 22 | small |
| Google Year in Search 2026 | 6 | 4 | 5 | 7 | 22 | list includes deaths: skipped |
Angle: the money behind the opening weekend (theater keeps ~half of every ticket, ads on top), not the films' content; popcorn
economics was already script 008, so it was left out. Finished and posted the same day (render 4). Lesson: eyes flagged caption chunks that split a clause oddly ("DOLLARS IS",
"WHAT AVENGERS"): end line 1's first clause early ("400 million dollars. That's what Avengers: Doomsday could make...").

### 2026-12-18 fire 2: viral research (Dec 15-18; a Sonnet helper + my own searches; WebFetch blocked for most hosts, facts from search-result pages)
| Candidate | Hot | Visual | Checkable number | Kid-safe | Total | Note |
|---|---|---|---|---|---|---|
| HBO's Harry Potter series, first 2 episodes Dec 25 (8 episodes) | 9 | 9 | 8 | 10 | **36** | picked: ~$25.2M (GBP 18.8M) per episode, Deadline estimate from UK filings first reported by The Times (HBO did not comment); Game of Thrones' last season ~$15M/episode; TheWrap "over $200 million"; Leavesden sets built for all 7 seasons; season 2 ordered May 2026 before season 1 aired |
| The Hunt for Gollum teaser (No. 2 on YouTube worldwide trending, kworb, Dec 17) | 9 | 8 | 3 | 9 | 29 | no budget or view count found: nothing to build the reel on |
| NORAD Tracks Santa (Dec 24) | 7 | 9 | 6 | 10 | 32 | 1,000+ volunteers, ~380,000 calls in 2025 (ABC, Fox); still best for Dec 22-23 |
| Polly the Shih Tzu with long eyelashes (Tag24 viral video of the day, Dec 17) | 6 | 7 | 2 | 10 | 25 | no number |
| Google Year in Search 2026 (Dec 9) | 5 | 6 | 5 | 7 | 23 | older, list includes deaths |
| GTA VI | 5 | 6 | 4 | 3 | 18 | M-rated |
Angle: what one episode costs and why (sets built once for 7 seasons), gag "On screen, it's magic. Off screen, it's wood, paint and paychecks"
(the cut lands on "Off"), payoff "Christmas Day... Worth it at $25M each?" with a price tag. No book/film characters, logos or costumes:
generic castle, wizard hat, plain-letter names only. Render 4 frame by frame: the sign shows from 0.8 s, every hero's face clear, every named
thing pops on its word, captions end at each cut, skin bands light/tan/medium/dark/deep. Left in (1 known point): line-1 caption chunks
("THAT'S WHAT ONE / EPISODE OF HBO'S") from the shared 3-word chunker.
Open question for Sam: Gemini eyes flagged the line badge pill ("CHRISTMAS", "ON SCREEN") as redundant in 3 of 4 renders; default kept (the
badge is the channel's per-line label). Say if the coded reels should drop or shorten the badge.
Teach: `ci/coded_review.py` captions never split a number from its unit (`_num_unit`); the guide's Potter-cost section (hideCut kept signs
hidden for the rest of a CI render, frame-exact hero cuts, sx >= 0.3 for off-centre, props below the hand in `place`, beard darkens the skin
sample, cuts between similar backdrops are missed by the scan).

### 2026-12-19 fire 1: viral research (Dec 16-19; a Sonnet helper + my own searches; the search index had almost nothing dated Dec 17-19, WebFetch blocked for nrf.com / virlo)
| Candidate | Hot | Visual | Checkable number | Kid-safe | Total | Note |
|---|---|---|---|---|---|---|
| Super Saturday TODAY (Dec 19): NRF record 173.8M shoppers vs 158.9M last year | 9 | 9 | 9 | 10 | **37** | picked: NRF / Retail Dive / Chain Store Age / Vision Monday agree on 173.8M (NRF rounds to 174M), 46% stores + online, 29% stores only, 25% online only; MediaPost: ~51% of shopping done in early December; NRF Nov-Dec forecast $1.013T (+4.2%) |
| Starship Flight 16 (targeted Sun Dec 20, double catch attempt) | 8 | 9 | 6 | 9 | 32 | outcome unknown until tomorrow; good for fire 2 on Dec 20/21 if it flies |
| Narnia: The Magician's Nephew 2nd trailer (~Dec 15), 1st trailer 481.3M views in 7 days vs Barbie 240M | 7 | 8 | 7 | 10 | 32 | the record is from October; budget sources disagree ($200M vs $280M) |
| KPop Demon Hunters toys taking over Christmas (Detroit News Dec 11) | 6 | 8 | 4 | 10 | 28 | no sales figures |
| Avengers: Doomsday opening weekend actuals | 9 | 7 | 3 | 8 | 27 | no actuals indexed yet; topic done Dec 18 (Dunesday) |
| Golden retriever snow walk (Tag24 viral video of the day, Dec 18) | 6 | 7 | 1 | 10 | 24 | no number |
| NORAD Santa tracker | 6 | 9 | 6 | 10 | 31 | still reserved for Dec 22-23 |
Angle: "today is the day" money story: who shops, why today (Christmas six days away, shoppers only half done), stores vs phones, gag "Santa's elves get
a whole year. You get one Saturday." (cut from the North Pole workshop to a packed parking lot), payoff "1 trillion dollars. That's the holiday forecast. Happy shopping!".
script 226 (whatif) already used the $1.013T fact in a different angle (weight of the money); this reel uses it once as the payoff. 75 words, 30.7 s.
Render 4 frame by frame (5 fps sheets + scenesheet scan clean): every named thing pops on its word (TODAY page, trophy + confetti on "record", LAST YEAR 159M pile,
? and Christmas tree, six day boxes SUN..XMAS, GIFT LIST ticks on "Half", EARLY DECEMBER page, STORE, SHOP/BUY page + 25% pie, giant phone, months JAN..DEC, ONE SAT,
money mountain, HOLIDAY FORECAST board, HAPPY SHOPPING!), 16 heroes in 16 shots, no pose in more than 2 shots, skin bands light 6 / tan 3 / medium 3 / dark 3,
captions end at each cut. Left in (1 known point): the grey LAST YEAR pile overlaps the colourful bag tower in Tess's shot.
Open question for Sam: the reel is 30.7 s (75 words), at the short end of the 30-45 s target; default kept (Super Saturday is a today-only topic and the read scored 91).
Teach: guide section 4 (Super Saturday): the look ledger compares each line's FIRST act (check `ll.compare` locally), the last line's shot table must end at
props.frames (Reel.tsx bug: last hero hidden ~0.4 s), extras/vehicles behind the hero, late-named things as screen pops (not in `w.signs`), a word just before a cut
pops in the next shot, SSIM fixes; the look ledger now holds 303-coded.
