# Writer guide (read this INSTEAD of CLAUDE.md, STYLE.md, REELS.md and the skills)

You write Shorts scripts for the channel How They Make Money: `content/scripts/NNN-slug.json`. Next id = highest
existing NNN + 1. The nightly job renders and posts `status: "ready"` scripts. Quality beats count: if ideas or time
run short, push fewer good scripts. Never pad.

## 1. What to write now
Formats allowed: `famous`, `whatif`, `story`. Do NOT write `how` or `careers` (paused by Sam: no views).
- Every format starts from an ANGLE (rules below); a topic with no angle that differs from the obvious take is dropped.
- Mix per part: about 2 in 3 `famous` athletes / big names, about 1 in 3 `story`, the odd `whatif`.
- `famous`: one real person's sourced, dated money or record story, second person or plain narration, a `hero`.
- `whatif`: an absurd scenario on ONE real number ("one cashier serves every McDonald's customer in a day").
- `story`, `story_mode` `history`: the real story of a big company or person, second person, every fact sourced.
- `story`, `story_mode` `plan`: a HYPOTHETICAL escalating plan ("You're Victor Wembanyama. You want to be the
  best ever. So you ... which leads to ... still not enough?"). Most `plan` Shorts: athletes, or big companies in a
  race (Meta, Amazon, Nvidia). Step one is real and sourced; every later step is clearly imagined with NO made-up
  statistics; the description says in plain words it is a made-up plan, not company news.
- Length test (Nov 28, all formats): every Short so far stalls near 1000 views, the pattern a reference tutorial Sam
  shared blames on Shorts that are too short (YouTube rewards total seconds watched, not just %). So half of ALL new
  Shorts are SHORT (25-32 s, 4-5 scenes, `"length_test": "short"`) and half LONG (38-55 s, 7-10 scenes,
  `"length_test": "long"`). A long Short needs an escalating bridge about every 7 s ("But it gets worse." / "Still not
  enough?" / "Then ...") so no second is dead; script_check flags 9+ s with no bridge. weekly_mix compares the arms.
- TOPICS FROM REAL OUTLIERS, never from a blank prompt (Nov 28): an AI asked for "viral ideas" gives everyone the same
  10 ideas, and YouTube sees a saturated topic and stops testing it. Every new topic starts from a real video in our
  niche or a next-door one (sports money, creators, brands, gaming, food) posted in the last 7 days whose views are
  10x+ its channel's subscribers (YouTube / TikTok / Reddit search). Store it: `"outlier": {"url": ..., "views": ...,
  "subs": ..., "seen": "YYYY-MM-DD"}`. Take the subject or the surprising fact, never their script, title or lines.
  Skip a topic if a search shows many faceless/AI channels posted the same story this week. Copy a style, never a topic.
- NO STOCK AI PHRASING (Nov 28): "here's the kicker", "let that sink in", "little did he know", "the rest is history",
  "game-changer", "it's not just X, it's Y", "fast forward to" and friends read as a template. Write the way a friend
  tells the story: plain words, real quotes from the sources, concrete nouns. script_check flags them.
- HOOK TITLE (Nov 28): the `title` is drawn on frame 0 as the hook in 2 big lines with the number and one trigger word
  in yellow, so keep it to 7 words or fewer; the title carries the number, line 1 of the script must not repeat it (Dec 10 rules below). Optional `"hook_highlight": ["BEAT"]` picks the
  yellow words yourself. No dead air: line 1 starts on the first frame.
- Pick topics with idea `score` 85+ (would a 13-18-year-old stop scrolling?). Sports, games, phones, food, sneakers,
  YouTubers rank high; hotels, B2B, office software rank low. Store it in `score`.
- Before writing: read `analytics/insights.md`, `content/angles.md` (a repeat company needs a clearly different
  angle, new figures, new hook), and the best examples: `119-plan-nike.json` (the owner's favourite), 118, 120, 123,
  124. After writing, add one line per script to `content/angles.md`: `NNN | company | angle | key figures`.

## 2. Narration: fast, pulling, drawable (read this twice)
Target sound: fast @afterhourtheories-style narration, but a STORY, not a fact list (rules below). Short full sentences, every line pulls into
the next, every noun is something the 3D video can show, one twist, and an ending that closes line 1.

What the data say (analytics/retention.md + insights.md, Nov 26, 90 Shorts): every Short stalls near 1000 views; the
biggest drop (-13 to -17 pts) is at 4-5 s, right as line 1 ends. Surprise/number hooks median 1020 / 270 views at 48 h,
question hooks 15. Number titles 1007, statement 33, question 18. Under 30 s: 781 views, 30-38 s: 15 (stories may run
longer, but only if every line pulls). Best 25%-watched: "His dad worked up to 4 jobs at once. Now he earns 100
million dollars a year." (118%), "A game company paid him 1 million dollars. To play its game." (112%). Worst: "Guess
how much ..." (69-83%), "What if Nike's best store isn't even a Nike store?" (63%), "How did [company] ...?" (39-85%).

STORY-FIRST RULES (Dec 10, Sam: "my scripts are like everybody else's"; stayed median 58% vs goal 70%, biggest drop at 4-6 s, 1 share in
24 Shorts). A fact list ("X made $N. Then ... Then ... Not bad for ...") is what every money channel posts. Write a STORY. Tag every new
script `"story_rules": "dec10"`; pipeline.script_check.story_problems is BLOCKING for tagged scripts (the nightly run sends a failing one to
needs_fix before rendering; run `python -m pipeline.script_check --story file.json` to see why). All formats (famous, whatif, story history/plan, pov) follow it.
1. ANGLE (new field `"angle"`, one sentence, 40+ chars): what this video shows that a typical money channel's video on the same subject would
   NOT: a hidden money flow, a "you"-scale reframe, an unexpected comparison, the overlooked person or side. The hook comes from the angle,
   never from the subject's headline number. If you cannot write an angle that differs from the obvious take, drop the topic.
2. HOOK = OPEN LOOP: line 1 (9 words or fewer) is a contradiction or a question that is only paid off at the END ("A Taco Bell ad hid a future
   MVP."). It must NOT contain the title's headline number (the largest figure in the title) and must NOT open with the subject's name plus
   a number ("Nikola Jokic went 41st ..."). Stakes for a person or for "you". Old data: bare quiz questions did worst, so prefer a contradiction statement; use a question only when it names a concrete gap ("Where did tennis's all-time money leader learn to hit?"). No setup, no date talk before second 6.
3. BANNED TEMPLATES in hook AND title (checker enforces): "From X to $Y", "How X makes money", "X is worth $Y", "X's net worth", "Did you
   know", "Here's why", "This is how", "Meet X", "rags to riches" / "from nothing" / "humble beginnings" openings. Also still banned: "Guess
   how much", "How did / Why did ...". Title: the number plus the contradiction, 8 words or fewer, 50 chars or fewer (the number lives in the
   title, the hook keeps it back).
4. SPINE: line 1 loop -> stakes for a person -> ONE struggle or turn -> ONE twist -> a payoff that closes line 1. Turn words are But / Yet / Now / So;
   at most ONE sentence per script starts with "Then".
5. ONE TWIST: exactly one scene carries `"twist": true` (not the first scene): the single most surprising fact, placed so it lands, not buried
   mid-list. Give its toon a `view: "face"` line.
6. ENDING: the last line shares a key noun or idea with line 1 (the loop closes) or the last scene is the twist. No filler endings ("Not
   bad for ...", "And the rest is history", "That's how ...", "Pretty good for ...").
7. LINES: 14 words or fewer, spoken-natural (read it aloud), one drawable picture per sentence, no hype words, never two fragments of 4 words
   or fewer in a row, no chains of "He did X. He did Y." Numbers only from your sources (never invent; keep 2-4 numbers; spelled for speech:
   "46.3 billion dollars"). Say names plainly. Never "A former grocery bagger's tour made ...": subject, verb, object.
`loop` is the last spoken line and ends in a lead-in (colon or comma) that runs word for word into line 1 ("So next time someone says you
can't, remember:" + "A Taco Bell ad hid a future MVP."). A question hook takes "ask:" ("So next time you choose less, ask:").

Bad -> better (real queue lines, facts unchanged):
| Bad (why) | Better |
|---|---|
| "Nikola Jokic went 41st, during a Taco Bell ad." then "But now he has a 264 million dollar deal." (answer first, no loop) | "A Taco Bell ad hid a future MVP." ... last: "The Taco Bell ad is forgotten. The MVP is not." |
| "Not bad for an Air Force cadet." (filler end) | "The record bonus went to a cadet, and 17 fastballs explain why." |
| "Novak Djokovic has won 197 million dollars. But he started in a swimming pool." (rags-to-riches, name + number) | "Where did tennis's all-time money leader learn to hit?" ... "But he learned to hit in an empty swimming pool." |
| "Mark Cuban says he made about 4.3 billion dollars." (the title's number as the hook) | "The Mavericks cost 285 million, yet paid billions." |
| "From a Swimming Pool to $197 Million" (template title) | "Tennis's $197M Man Learned in an Empty Pool" |
| "Then ... Then ... Then ..." chain | "But ...", "Yet ...", "So ...", at most one "Then" |

Other fields:
- `cta` + `cta_question`: a this-or-that comment question ("Nike or Adidas?"). The last scene never says "Follow for
  more" (the CTA is added automatically).
- END QUESTION (Dec 1, goal COMMENTS; comments were ~0): `cta_question` is ALWAYS two easy answers tied to this Short's
  own number or story ("Nacua or Chase?", "Pick 41 or the max contract?"; a yes/no like "Was it worth it?" also works), never
  vague ("Worst trade ever?": write "Luka's trade: worst ever, yes or no?"). The bubble stays up >= 2 s.
- SILENT END ASK (Dec 2, 1000-view jail: in 18 of 27 Shorts the biggest drop sat in the last 20% = the spoken "comment and
  subscribe" ending, so viewers left before the loop line): render.py CTA_MODE=silent (default) no longer SPEAKS `cta` and has
  no subscribe click. The `cta_question` bubble pops over the LAST STORY LINE's final 2 s, then the `loop` line plays at once.
  So: the last story line must still be strong while the bubble is up (the payoff, not a summary), and `cta_question` is the
  only ask (keep `cta` filled for CTA_MODE=spoken). An argument people can pick a side in beats a quiz question.
- `first_comment` (Nov 22, pipeline/first_comment.py; Dec 1: PICKS A SIDE): sounds like a real fan, one line, max 120
  characters, kid-safe, only numbers that are in the script, never rude. Pick one answer: "Nacua for me: Puka Nacua was
  the 177th pick. Nacua or Chase? 👇", "My vote: wish. Wish or keep the coin?" (an action option: "My vote: x", "I'd say x", "X, no question"), "Yes for me. ...yes or no?". A fact is
  allowed only if it is about the pick itself. If it does not pick a side, the bot builds one the same way from
  cta_question. Not a copy of `cta_question` alone: add a twist. No links, @, # or new facts; at most one emoji.
- Title: the number + the contradiction, 50 characters or fewer, 8 words or fewer, no banned template, at most 1 in 6 questions.
- Vary `hook_style` (question / number / whatif / challenge / surprise) and `title_style` (question / number /
  statement / whatif). No two Shorts in a row share format + theme + hook style.

## 2a. Interesting topics (Dec 2, Sam: "make the topics more interesting")
The two reference Shorts (16.5M and 478k views on 3k subs) won on the IDEA before the look. Their titles: "The Window That Breaks
Japan's Gambling Law", "Why the Best Mechanic in Town Went Broke". Every topic must pass at least 2 of these, or it is dropped:
- PARADOX: something that sounds impossible or backwards ("the best mechanic went broke", "the free app that made $10B",
  "the team that lost and got paid more"). The title states the paradox; the Short resolves it.
- HIDDEN MECHANISM / LOOPHOLE: a real rule, trick or system most people never noticed (the prize window, the "free" check-up,
  why stadium water costs $8, how a card company earns when you pay with it). The viewer learns how money actually moves.
- A PLACE YOU CAN PICTURE: it happens somewhere concrete (a counter, a garage, a casino aisle, a locker room), so the world look has
  something to show; abstract topics ("inflation explained") fail this.
- A TWIST AT THE END: the last line flips what the viewer thought (the rival had to copy him; the loophole was legal all along).
Title = the paradox or the mystery in under 8 words, never a plain fact ("Josh Allen's contract" -> "Why the Bills Paid More Than
the Contract Says"). Famous-athlete money stories still lead the mix: find the paradox or the hidden mechanism inside them.
Write the 2 tests it passes into the angles.md line (e.g. "paradox+mechanism").

## 2b. World look: place, cast, payoff (Dec 1, Sam: copy Ricks Clips + ThatStickmanExplains)
The picture is a real little 3D world and the camera travels through it. Write so the planner can do that:
- EACH SENTENCE MOVES TO A NEW LITERAL PLACE that shows the thing it names (keys on a wall, a rent notice on a door, a calendar,
  a queue at a cafe, cobwebbed tools in a garage, a stadium, a boardroom). Name the place or the object in the sentence
  ("at the cash register", "in the garage", "on the front door") so the set follows; never two sentences in a row in one room.
  Never use a sentence only to talk: if nothing can be drawn there, give it a place word and an object.
- SET UP THE CAST ONCE, VISUALLY. When a second or third character first appears, say who they are by what they wear or where they
  stand ("the baker in the red apron", "the landlord upstairs"); they keep that costume colour and that place in every later
  line (the renderer colour-codes the person; do not rename them mid-story).
- PLANT AND PAY OFF. Plant one small, drawable detail early (a cat on the wall, sunglasses on a stall, a coin in a shoe, an umbrella)
  and pay it off in the LAST line. Script field `"motif": {"thing": "umbrella", "plant": 1}` (thing = a model in toon/public/models;
  plant = the sentence index it appears on): it pops in the world on that sentence and comes back, in the hero's hand, in the final view,
  which is moved back to the opening place. The payoff line must mention it ("and the umbrella? still in his hand.").
- ENDING = RETURN TO THE OPENING PLACE or SHOW THE PAYOFF. The last view is where the story began, seen from a new angle (the ending
  of an explainer is the payoff number on its in-world board, never a "like and subscribe").
- STORY SHAPES TO FAVOUR (all still about how people / companies make money):
  1. SECOND-PERSON LOOPHOLE EXPLAINER: "You win the contract. But the counter won't move. ..." You do the thing, the catch shows
     up as an object (a counter, a fee, a notice), you find the loophole, the number flips. 5-8 sentences, one place each.
  2. SHORT FABLE WITH A CAST AND A CALLBACK: a small town, 2-3 colour-coded characters (the baker, the banker, the kid with the
     lemonade stand), a rule or price that changes, a cost nobody planned for, and a last line that calls back the planted
     detail. Real number(s) sourced as usual; the fable stands for a real mechanism, and the description says so.
- TEXT LIVES IN THE WORLD (renderer, no work for you): names, years, numbers, brands are signs / billboards / boards standing in the
  scene, written letter by letter on their word; numbers count up on the board. There is no top title, no name banner and no label
  card after frame 0, so do not rely on them: say the name and the number in the sentence. Captions are 1-3 big white words.


## 2c. WORLD format (`"format": "world"`, what-if Shorts; `python -m pipeline.lint` = lint_world is the judge)
- One sentence = one toon entry with `"picture"` (what the shot literally shows) + `"move"` (push / orbit / pullout / fly). No picture twice: every sentence needs a DIFFERENT picture.
- Picture word -> piece: ring/lap/orbit = a ring round the Earth; globe/earth/planet/tape = the Earth; pile/mountain/heap/billion = a pile of the story prop; row/line/road/queue = a row;
  stack/tower/tall = a tower; or one library THING (rocket, moon, mountain, clock, factory, truck, plane, tv, trophy ...). Name the story prop in the word ("row of crayons").
  A question line ("what if ...") shows a pile. Unknown word = FAIL "MISSING library parts" (it lists the nearest parts: pick one or build it, ROUTINE 6b).
- Props: `brand.props` / `centerpiece` must be library props (can, donut, brick, candy, cookie, coin, card, box, gpu, crayon, bottle, or a thing). Colours + plain text only, never a logo.
- The label is the number the sentence SAYS (verbatim, <= 22 chars, "1,100 KM"), and the picture must show what it counts: distance -> row / tower / Earth / ring / Moon / rocket / plane / mountain;
  money -> pile / chart / goldbar; count (million, billion) -> pile / row / tower / factory. A distance after another distance needs a picture that can draw both in proportion (row / tower / Earth / mountain).
- A distance >= 100 km is drawn from orbit (the Earth with your row on it): lint WARNS what it replaced and what it shows. Move `fly` / `orbit` etc. are free; moon / rocket lines are always `push`.
- NUMBER HONESTY (Dec 12, channel rule: never invent numbers): a distance or lap count drawn from a row / ring / tower of the story prop is COUNT x ONE ITEM'S SIZE, an estimate. Say it: (1) the sentence has "about" / "roughly" / "nearly", (2) the card says ABOUT (or ~, or OUR MATH) in its text or sub, (3) the ONE item's size is said in the narration on or before that line, with its assumption ("If each shoe is about 30 centimeters long, two billion shoes toe to heel make about 600,000 kilometers."), (4) the description says where the size comes from ("assumed ... our estimate, not a <brand> figure", or a size source). Earth / Moon / Everest distances are facts and need none of this. `lint_world` -> number_honesty errors.
- `first_comment` must pick a side: "Going with Coke. Coke or Pepsi? 👇" (or "<A> for me: <fact from the script>.").
- Good (Crayola): `{"picture": "row of crayons stretching away", "move": "fly"}` on "End to end, one day of crayons is about 1,100 kilometers." (label 1,100 KM, row of the real crayons on the globe).

## 2e. WORLD skeletons (Dec 13 w59, Sam: no Short may look like another; own angle, not one template)
Every WORLD script has `"skeleton": "<id>"` (lint: id >= 280; it must differ from the last 3 world scripts that carry one: look at the newest `content/scripts/*-world-*`). Do NOT write "N a year -> per day -> per second -> a row -> times round the Earth" unless the skeleton is eat_year. Real sourced numbers only; assumptions said out loud (NUMBER HONESTY); kid-safe; one number per line.
- eat_year: you try to eat / use a year's worth. Lines: the yearly count; what ONE day of it is for you (a pile on the table); how many years / lifetimes it would take you; the body or the bill; the payoff. Pictures: pile, clock, chart, factory.
- journey: follow ONE item from the first step to your hand. Lines: where it starts (factory), each leg with a distance or time (truck, plane, ship, shelf), the day count, the price at the end. Pictures: factory, truck / plane / yacht (distance), line, pile. Needs a sourced route or an honest "about".
- compare_huge: measure it against something you know (a stadium, a house, the Eiffel Tower, an ocean). Lines: one item's size, how many fill the big thing, then a bigger thing, the surprise. Name the big thing in the narration and the picture word (stadium, house, eiffeltower, mountain).
- your_town: it all happens in your town / house / street. Lines: the street outside, how many per house, what your kitchen / garage holds, the school bus, the town hall. Pictures: house, pile, stack, truck.
- timeline: since the start. Lines: the year it began and the first batch, a middle milestone, the total so far, today's rate, the next milestone. Pictures: chart, clock, stack, pile; every year from a real dated source.
- race: you race a famous thing (a rocket, a plane, a horse, a record). Lines: their number, yours, the gap, who is ahead after a day, a week, the finish. Pictures: rocket / plane / horse / car (distance), line, clock, chart.
A skeleton twice within 3 world scripts is a lint ERROR. The opening line differs too (not always "In <year>, <brand> said ...").

## 2f. WORLD Shorts must be FUN (Dec 13 w61, Sam: fun, not just facts). Lint ERROR for world ids >= 283 without all three beats
Mark them on the toon entries (`"arc"`), then the GAG line also names its act (`"gag"`):
- `"arc": "hook"` on line 1: a vivid what-if or picture ("Picture every Barbie ever sold stacked head to toe"), NOT a bare number.
- `"arc": "gag"` + `"gag": "topple" | "buried" | "overflow"` on at least one MIDDLE line, a joke that comes FROM the line: topple = the tower / pile topples onto him, buried = the copies rain into a heap behind him (he gives up), overflow = the vehicle is far too small and the copies spill over its sides. The renderer draws it (worldpic.ts gagFx, copies fall behind / beside him, his work is untouched); the look planner keeps the picture you wrote on a gag line (use a `tower of ... stacked up` / `pile of ...` / `truck` word that fits the gag).
- `"arc": "payoff"` on the LAST line: a punchline (the joke lands, a callback), not just the final number.
5-6 lines in all. Kid-safe jokes, numbers real with a source, estimates hedged (2c / NUMBER HONESTY).

## 3. How to WRITE a story Short (the moves)
- Second person, present tense, the whole way: "You are X, the [role], and you are the king of [world]." Identity and
  status in the first 2 sentences. No setup before it.
- ONE metaphor frames the story and pays off in the last line. Plant it in line 2-3, call back at the end.
- Short sentences: median 10 words, two in three under 12. Each sentence is ONE picture (the scenes are drawn from
  it). The splitter also breaks long sentences at commas, so keep them short.
- Turn words set the pace; every few lines starts with one: "Then," "But" "Suddenly," "Now," "Yet" "And if that
  wasn't enough," and the big pivot "But every king has a weakness." Plan Shorts end each step with "Still not
  enough?" then the next idea.
- Lists of names get one beat each, each drawn as its own character.
- Human quirks and concrete details right after the crown (sourced, specific, visual).
- History arc (45-60 s): crown (now) -> quirks -> humble start -> near-death -> a bet everyone mocked (year) -> the
  moment it paid off (year) -> total dominance -> a quip back to the humble start -> a surprising real connection
  -> the turn -> the fall, each line worse, ending on one hard number -> the last line closes the metaphor.
- Plan arc: real step one (sourced) -> each next step is CAUSED by the last and bigger -> a twist ending.
- Numbers are concrete and dated. One real, sourced quote at most. No made-up quotes, ever.

## 4. Per-sentence scenes (`toon`)
Every story scene (`visual.type: "lowpoly"`) carries `toon`: a list with exactly ONE dict per sentence of its
narration. Count with:
`python -c "from pipeline import tts; print(len(tts.sentences(tts.speakable('NARRATION'))))"`.
The picture must SHOW what the sentence says. Fields (all optional; use only these values):
- `place` (Nov 18: any 3D set by name): throne office diner lab stall field ring track graveyard boardroom street
  beach court pitch diamond gridiron tennis golf pool rink factory kitchen mountain forest farm store gym studio stage space garage classroom bathroom mansion showroom (old names still work: servers=lab,
  road=track, quay=beach, bridge=street). court = basketball; pitch = soccer; diamond = baseball; gridiron = American
  football (NFL, quarterback, touchdown, Super Bowl; sentence words pick it automatically); tennis = tennis court (Wimbledon, US Open, racket); forest = Christmas tree farm / woods (forest, woods, tree farm, Christmas trees, pine, evergreen; snow, rows of trees, tree-lot sign, stumps; sentence words pick it automatically); golf = golf course (golf, the Masters, putt, fairway, PGA, birdie); rink = ice hockey rink (hockey, NHL, puck, Stanley Cup, Oilers, on the ice; red centre line, goal, boards and glass, crowd); pool = an empty swimming pool ("swimming pool", "pool"; tennis net, ladder, tiled walls); kitchen = restaurant kitchen (kitchen, chef, cooking, Michelin; steel counters, stoves with flames, hanging pans, chef pass with order tickets); factory = factory floor (factory, assembly line, conveyor belt, robot arms; the `factory` OBJECT is a separate small model); mountain = rocky mountain with a mine entrance, cart tracks and gold veins (mountain, mine, miners, gold rush); farm = barn, tractor, crops, harvest; store = grocery store, cashier, bagger; gym = weights, workout, training centre; studio = animation / film studio, cartoons, animators (a RECORDING studio stays on stage); track = sprinting; ring =
  boxing/wrestling; garage = a humble start; throne = the crown moment; lab = AI / data centre; diner = food;
  boardroom/office = deals; mansion = wealth; stall/showroom = shops and products; classroom = school/childhood;
  stage = music/shows; graveyard ONLY for a real ending/death line. Check: `python -m pipeline.ah_table <file>`.
- `beat`: walk drive queue phone clock money logo sign. money = coin burst (use for dollars); logo / sign need
  `brand`; drive puts the hero on the road.
- `props` (max 2): car truck trophy cash boxes check rocket ball mic flag laptop burger controller.
- `things` (0-2 objects the sentence MENTIONS, shown big; Nov 18: any 3D object by name): shoe springshoe chip gpu
  cash cashstack coins goldbar trophy medal crown ring car sportscar bus truck rocket phone laptop tv monitor clock
  books letter newspaper briefcase shovel pickaxe box crate basketball football soccerball hoop mic headset controller burger
  pizza coffee plant robot drone satellite globe house factory stadium plane yacht chart arrowup arrowdown lightbulb
  lock key heart bomb fire camera chatbot glasses dumbbell hanger dome console golfball golfclub horse baseball guitar rollercoaster noodlecup (noodles, ramen, cup noodles) legobrick (lego, brick) eiffeltower (eiffel) giantshovel (a house-tall shovel; plain `shovel` stays the normal one) icepop (ice pop, popsicle, paleta) slingshot (catapult) angrybird (angry bird) greenpig (green pig) puck (hockey puck) hockeystick (hockey stick) slinky (spring toy, coil spring) tumbler (tumbler, quencher, 40 oz cup) puzzlecube (rubik's cube, puzzle cube, magic cube) watergun (water gun, water blaster, super soaker, soaker) fountain (fountain, Trevi) wallpaper_roll (wallpaper) shower_curtain (shower curtain) mailbox (mailbox) cart (shopping cart, cart) (roller coaster, amusement park, theme park) (+ old names sneakerbus idea poster). The renderer also adds models from the line's
  words (max 2). Use `things` not `props` for a football (props "ball" draws a basketball); "football" is the American ball, soccer = "soccerball" (balls on the pitch set become one automatically).
- `mood`: happy laugh shock nervous proud stern scheme relief dazed sad calm excited. Match the line (shock at a
  big number, sad at a setback, laugh at a win).
- `action` (the pose; otherwise picked from the line's verbs): stand sit cheer wave point walk dig shrug jump dunk
  run dribble shoot throw type eat talk phone count dance fistpump fall facepalm think sleep.
- `crowd` 0-300 (fans, customers). `view`: ms (default), face, cu, ws, wide, low. Use `face` on punchlines (a face
  filling the frame).
- `brand`: `{name, bg, fg, icon}` (icon: swoosh star rocket bolt chip globe car brain bird sun play cart robot burger
  letter). Real brand colours, plain lettering.
- `card`: `{text, kind, sub, fg, bg}` kind = sign (a big sign, slogans) | screen (money that changes) | flip (years)
  | paper (headline) | tomb (an ending) | white (plain word). `hide: true` shows only the card.
- `who`: a different character for that line (e.g. Michael Jordan in a kit with number 23). Set the hero in
  `hero` (below).

- Acts (Nov 16, Sam: "he hasn't played basketball"): when a line DOES something, the renderer plays a real mini-scene
  around the hero (the ball goes through the hoop, a shot gets swatted, the burger gets eaten, the contract gets signed)
  and picks it from the line's verbs (`pipeline/ah_actions.pick_act`); nothing to set. So write action lines in concrete
  verbs ("you shoot from half court", "you block everything", "you sign Jordan", "you count the cash", "you code the
  app") and put the related object in `things` (pizza fries icecream donut soda coffee burger pick the food act) (burger, car, chart / arrowup, box / shoe, laptop, cash, trophy) so the
  act fires and has its prop. Do not force `action` on such a line: the act's own pose wins. Kinds: sports = dribble
  shoot dunk block pass layup kick punch sprint trophy_lift, plus qb_throw touchdown bat_swing pitch (baseball only)
  tennis_serve golf_swing goal_celebrate race_car sprint_finish lift_weights; daily = eat (burger, sandwich, any food) eat_pizza eat_fries eat_icecream eat_donut drink (coffee, tea) drink_soda (soda, cola, milkshake) phone_call type_laptop
  count_cash sign_contract drive_car throw_cash present_chart unbox; business = handshake_deal ("strike a deal",
  "partner with", "merge") ring_bell (IPO, "goes public") ribbon_cut ("opens its first store") stack_gold card_swipe
  cash_register stock_up stock_crash vault hire; creator = gaming streaming sing_stage guitar film_camera rocket_launch
  build_tools ("builds a shoe", "in a garage") code_screens ("you code the app") robot_build post_video ("goes viral").
  Each act moves the shot to its own place (court / pitch / ring / track / field / boardroom / stage / stall / lab ...) and
  uses a wide view for sports, driving, charts, stock moves and rockets. Buying something big ("you buy it for 309 million")
  is shown as signing the paper. Vague lines
  ("it grows", "you win") get no act on purpose; "Nobody can score on you" = block, "your teammates get wide open" = pass.

Rules of thumb (the checker enforces most of them):
- A year or a money figure said in the line is SHOWN: a `card` (flip for years, screen for money) or a money beat.
- A company or brand named for the first time pops its `brand` sign or a `card`.
- Every sentence looks different from the one before: change place, view, beat or pose. Same beat twice in a row,
  more than 2 clocks or 1 phone per Short, money in space, an empty place, a sign the line does not mention are BAD.
- Give at least 30% of sentences a `thing` or `card`; never 4 sentences in a row with nothing to look at.
- A twist or punchline scene (but / suddenly / still / yet / until / ends in ? or !) has a `view: "face"` line.
- Athletes play in their sport's place (court, pitch). Mood follows the line.
- Invented things (a plan step's new product: robotic dunk shoes, sneaker bus, an AI referee) must exist as 3D
  objects. If there is no object, name the closest one in `things` and list the invention in your report.
  Do not use an object name that does not exist: the checker prints "missing object".

## 5. Facts and sources
- Every number comes from a page you opened (company filings and investor pages first, then Wikipedia or reputable
  news). List each in `sources` ({title, url}) and in the description. Say the year ("in 2025"). Say "about" for
  estimates. Never invent a number. No stock predictions or investment advice. Not financial advice line in the
  description.
- Your sandbox can search but cannot open pages: use the GitHub fetcher. Copy this block:
```bash
B=research/$(date -u +%Y%m%d-%H%M)        # if that push is refused, use claude/research-<same>
git switch -c "$B" origin/main
mkdir -p research && printf '%s\n' URL1 URL2 ... > research/requests.txt   # up to ~60 URLs
git add research/requests.txt && git commit -m "Source request" && git push -u origin "$B"
# wait ~2 min, then poll until research/index.json appears (it lists ok/error per URL)
for i in $(seq 1 20); do git pull -q origin "$B"; [ -f research/index.json ] && break; sleep 30; done
```
  Read `research/pages/*.txt` (first lines give URL/FINAL_URL). Need more URLs? Append to requests.txt, push again,
  poll again (already-fetched URLs are skipped). Then `git switch main` and write scripts there. Never merge the
  research branch into main.
- Works from GitHub: company investor-relations sites and their PDFs (investor.apple.com, stock.walmart.com ...),
  Wikipedia, `api.bls.gov`. Blocked: sec.gov, data.sec.gov, bls.gov pages, some IR sites, nasdaq.com. Use the
  company's own press release or annual report PDF instead of EDGAR.
- Big current news about a famous company is allowed when sourced from a page you opened, framed carefully: no
  unproven accusations, no private people.

## 6. Real people and brands
- Names are fine in the voiceover, captions and titles with sourced facts. No rumours, no private life, no fake
  quotes, no imagined thoughts for real people.
- In toon Shorts the cartoon may look like the person through `hero` (hair style and colour, beard, glasses,
  headband, skin, height). Athletes get `number` (jersey in team colours with the real number). Everyone else gets a
  signature outfit (`outfit` tee/suit/hoodie/kit/dress, `chest` text, `tie`).
- Brand names and code-drawn signs in real brand colours with plain lettering are OK. NEVER copied logo art, crests,
  team badges, sponsor marks or real jersey designs.
- Kid-safe: viewers skew 13-18. No mocking people who failed, nothing violent or adult.
- Do not copy another creator's lines, characters or concepts.

## 7. JSON shape
Top level (all required unless noted): `id` (string "NNN"), `slug`, `company`, `format`, `story_mode`
(`history`|`plan`, story only), `visual_style: "lowpoly"`, `hook_style`, `title_style`, `theme` (dark_neon /
bold_bright / clean_navy; rotate), `status: "ready"`, `score`, `title`, `name_card`, `name_sub`, `description`
(story + "Sources:" list + the cited facts + "#shorts #topic #howtheymakemoney"; a `plan` says it is made up),
`tags`, `images: {}`, `loop`, `cta`, `cta_question`, `first_comment`, `hero`, `scenes` (5-9; at most 6 for the lint, 8 for story), `sources`, `angle`, `story_rules: "dec10"`, one scene with `twist: true`, `length_test` (story only),
`look: "afterhour"` (story only).
Upload text is automatic (pipeline/metadata.py): the YouTube description (keyword hook from the first narration line, what the
Short covers, then YOUR description paragraphs after the first one: facts, "Our math:", made-up-plan notice, Not financial
advice; Sources as titles only, no links; photo credits; AI line; hashtags) and the tags (company / person, your `tags`,
names the voice text repeats, format tags) are built from the script. Write nothing extra; an optional `keywords` list adds tags.
`hero`: `{skin hex, hair short|buzz|bald|quiff|long|bangs|ponytail|bun|afro|curly|mohawk, hair_color, beard
none|stubble|full|goatee|mustache, outfit tee|kit|suit|hoodie|dress, shirt, pants, shoes, chest, trim, number,
extras [glasses|cap|headband], height}` (hex colours without #).
Each scene: `narration`, `visual` (`type: "lowpoly"`, `set` city|court|pitch|office|stage|..., `action`, `crowd`,
`props`), `toon` (one dict per sentence).

Worked example: read `content/scripts/119-plan-nike.json` (the owner's favourite). What it does right: scene 1 has three
sentences and three toon dicts; the first has the big number as a `screen` card plus the brand sign, the year is a
`flip` card, the twist is a `face` close-up. Every year said has a flip card, every money line a screen card or money
beat. A repeated `thing` changes mood and `view` so the picture still changes. `who` swaps the character for the Jordan
lines (kit + real number 23, no logo art). `brand` appears when Nike is named or renamed.

## 8. Quality gate (run in this order, fix, then commit and push after EVERY finished script)
```bash
python -m pipeline.lint content/scripts/NNN-slug.json          # 0 errors, fix most warnings
python -m pipeline.story_score content/scripts/NNN-slug.json   # 80+ (rewrite anything under)
python -m pipeline.scene_check content/scripts/NNN-slug.json   # 0 errors, scene score 85+
python -m pipeline.script_check content/scripts/NNN-slug.json  # craft score 75+; add --story for the blocking dec10 story rules
python -m pipeline.toon_director content/scripts/NNN-slug.json # prints the scene it will draw for each sentence: read it
```
- scene_check ERRORs must be fixed (wrong toon count, unknown value, missing object, a number or brand not shown).
  WARNs: fix the ones that name a real problem (repeat, mention not shown, empty run); "objects to build" lists what
  to hand to the object builder.
- A script passes only with sources opened, lint 0 errors, story score 80+, script_check 75+ (rewrite the flagged lines, never the facts), scene_check 0 errors, one `toon` dict
  per sentence. Then set `status: "ready"` and push to `main`. Otherwise leave `status: "draft"`.
- Start each part by reading `git log` and finishing anything half done (an open research branch, a draft missing a
  check). Fix any `status: "needs_fix"` script first (its reasons are in `needs_fix`), then set it back to `ready`.
- Count `ready` scripts first: if 75 or more are ready, write nothing. A part writes `min(10, 75 - ready)`.

## 9. Never
- Never invent numbers, quotes or facts. Never state a made-up step as news.
- Never copy logo art, crests or real jersey designs; never put a real person's face or look-alike in an image
  prompt (toon Shorts need no images at all).
- Never leave `status: "ready"` on a script that fails a check.
- Never change posting schedule, upload mode, voice, or a paused format without Sam.
- Keep everything inside free tiers; never add a paid service.

## 10. `pov` Shorts ("POV: you do an everyday money thing")
Format `pov` (Nov 23): follow what happens to ONE ordinary money action, step by step through a cartoon town, with the math built up on screen. 45-60 s, 5-6 scenes; the toon rules of section 4 apply (one dict per sentence, no commas inside long sentences, no "U.S." with periods: the splitter breaks on both).
- Beats: hook (line 1 <= 9 words, a contradiction about the action that keeps the title's number back; Dec 10 rules) -> the action (you tap / pick up / pay) -> journey (the money or data travels to whoever gets paid) -> math stack (2-3 operations) -> scale up (per day / year / country) -> relatable units -> a light kid-safe joke that loops back to line 1 (`loop` leads word for word into it). Line 2 starts with But / Then.
- Top level: `"format": "pov"`, `"pov": "POV: you ..."` (<= 40 chars), `"hook_rules": "nov23"`, `visual_style: "lowpoly"`, `look: "afterhour"`.
- Per sentence (all optional): `"math": [{"op": "", "value": "$5.00", "label": "your coffee"}, {"op": "x", "value": "2.5%", "label": "swipe fee"}, {"op": "=", "value": "12.5c", "label": "to the card network", "result": true}]` (cards ADD to those already shown; `"math": []` clears, so put the clear on the sentence before a fresh stack; labels <= 22 chars); `"units": {"thing": "bathtub|lightbulb|house|coin|cup|phone|truck|ticket", "count": N, "fill": true, "label": "114 billion pennies"}` (`count` = how many objects are DRAWN: an integer 1-20, it is never the real number; the optional `label` (<= 24 chars) is the real figure in the narration's exact words, shown as a yellow card above the row; every number in a label must also be in the narration and the sources, never invented); `"journey": "<object> to <place>"`.
- Sourcing: every number on screen and in the voice comes from a page you opened and lists in `sources`; the math must be right and written out in the description under "Our math:"; say "about" for rounded results; a made-up example amount ("say your coffee costs 5 dollars") is fine only if the description says it is made up and the math uses the real rule (a fee formula), not an average that would not fit it.
- Companies follow section 6 (names and colour signs only); a repeat company needs a new angle in `content/angles.md`.
- Gate: lint, scene_check, toon_director as in section 8. story_score has a pov branch (story length 42-62 s read 1.2x faster, up to 14 numbers); it still judges hook, turn, pace and ending like any Short.

Mix (Dec 1): about half of every part is athlete-money stories (famous-athlete + sport story-plan, outfit kit): the best of them watch 100%+ and loop (the lane median is lower, about 76%). The other lanes keep their floor of 1 per part, never 0. weekly_plan.md has the exact counts; the queue (pipeline/run.py ATHLETE_SHARE) posts the same ~50/50 split.

## 11. `build` Shorts ("You're X, build Y": one room that keeps getting built)
Format `build` (Dec 3), 30-45 s, 10-12 lines, "you're X" second person. Same schema as `story`, plus `"format": "build"`, `"story_mode": "build"`, `visual_style: "lowpoly"`, `look: "afterhour"`.
- Every scene has at least one toon direction and EVERY direction has an `add` or an `act` (nobody idles). `"place": "buildroom"` is the home room; a trip out (`store`, `street`) comes back on the next line.
- Line 1 opens OUTSIDE (`"place": "street"`, view wide, the building front). The last line is "Congratulations, you've built <X>." (pull-back to outside).
- `add` = `[{"name": <word>, "at": "p1".."p12" | "wall1".."wall4"}]` and `act` = how the hero uses the newest piece. Use `python -c "from pipeline.room_kits import resolve; print(resolve('soda machine','restaurant'))"` to turn a plain word into a real piece + act. Kits: game_studio, restaurant, store, factory, sports_team, tech_company; unknown words fall back, never fail.
- Acts: type_code, point_map, mocap_suit, watch_counter, carry_box, hand_disc (+ everyday: hand_over, pay_counter, shop_browse, open_door). Floor pieces `p1..p12`, screens/maps `wall1..wall4`.
- Facts only from real sources, kid-safe, names as text only. Gate: lint (checks idles, outside opening, ending), scene_check, toon_director.
Example scene: `{"narration": "You need a place where games get made, so you carry in the first desk.", "toon": [{"place": "buildroom", "mood": "happy", "add": [{"name": "desk", "at": "p1"}], "act": "type_code", "view": "wide"}]}`

## 2d. Look variety (Dec 13 w58, Sam: no Short may look like another)
The planner (pipeline/world_vary.py, scripts with id >= 274 or `"vary": true`; `"picture_lock": true` opts out) chooses each line's picture (heap / tower / row / factory / clock / chart among the ones that still show what the line counts), camera move, backdrop step, scene set and the stage (building shape, time of day, landmarks, scenery) away from the look ledger and the earlier world scripts. Your `picture` / `move` words are only the fallback. The rest is yours: do NOT reuse the same sentence skeleton (N a year -> per day -> per second -> row -> times round the Earth) for every topic; a different story shape is the strongest variety.
