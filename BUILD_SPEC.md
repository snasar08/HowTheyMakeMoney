# BUILD format spec (Dec 3) — shared contract for the 3 helpers

Goal (Sam): one room that keeps getting built as the story goes (Montra Explains "How Do Buffets Work"), nobody ever stands idle, cuts follow the action. First Short: "You're Rockstar, build the biggest game ever" (new id, NOT 142).
Full style notes: C:/yt/style-plan-dec3.md.

## Script (content/scripts/<id>-build-<slug>.json)
Same schema as other story scripts (look at content/scripts/142-plan-rockstar-line.json for every key) but:
- "format": "build", "story_mode": "build".
- Every line's toon direction(s) may carry:
  - "place": "buildroom" (the home room) or any existing place for a short trip out (store, street, ...). Trips always come back to buildroom on the next line.
  - "add": [{"name": <thing or kit model name>, "at": "p1".."p12" | "wall1".."wall4"}]  pieces this line adds to the room (they stay for the rest of the Short).
  - "act": <act kind> the hero (or a worker) USES the newest piece (typing at a desk, wearing a mocap suit, pointing at a map wall, cheering at a counter). Every line must have an act or a card/count pop on the newest piece: no idle standing, no random emotes.
- First line opens OUTSIDE the studio building (place "street", view wide, the studio front) then goes in; the last line is "Congratulations, you've built <X>." with a pull-back from the full room to outside.

## Plan (pipeline/toon.py, helper B)
- make_plan, for format "build": keep a running list `room` of all pieces added so far (in order). Every shot whose set is "buildroom" gets `build: {"pieces": room_so_far, "add": <index of first piece added by THIS line or -1>}`.
- Cuts: inside buildroom, consecutive shots of the same line only change camera framing toward the newest piece/act (no whip blur between them; whip only when changing place). Never repeat a picture (existing rule).
- Tests in tests/test_build_format.py.

## Render (toon/src/videos/afterhour, helper A)
- New SetName "buildroom": a clean, empty, warm studio room (about 16 x 12 m, back wall + two side walls + floor, big front door in the back wall, a few windows), lit well. Spots p1..p12 on the floor in a grid that never blocks the door or the hero spot "hero" (centre-front), wall1..wall4 on the back/side walls (for maps, screens, posters). Also "door".
- AhShot gets `build?: { pieces: { name: string; at: string; scale?: number; rot?: number; text?: string }[]; add?: number }`. Ah.tsx places every piece (same loader as `things` / kit models, preload via MODEL_NAMES) at its spot; pieces with index >= add pop in during the first ~0.4 s (scale 0 -> 1.1 -> 1 with a little dust puff); older pieces are simply there.
- The camera views for buildroom must see the hero AND the newest piece (frame the newest piece's spot).

## Acts (helper C) — acts/build.ts, registered the same way the other act files are (acts/index.ts) and listed in pipeline/ah_actions.py
Use-the-piece acts, each a pure function of t: "type_code" (sit at desk, hands typing, screen glows), "point_map" (point at a wall map with a marker), "mocap_suit" (hero in a dotted suit doing a move), "watch_counter" (a big number counter on a screen ticking up, hero cheers), "carry_box" (carry a box in through the door), "hand_disc" (hand a game box over a counter). Plus the Rockstar BUILD script itself (facts only from real sources, kid-safe, no logos, name only as text, Puck voice unchanged, 30-45 s, ~10-12 lines, "you're Rockstar" second person, ends "Congratulations, you've built Rockstar.").

Rules for everyone: free tiers only; never print/see API keys; never `git commit -a` (stage exact paths); do not commit (the lead commits); do not touch post times / voice / upload mode; kid-safe; no copied logos or characters; real varied skin tones.
