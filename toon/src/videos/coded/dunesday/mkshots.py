"""build toon/src/videos/coded/dunesday/shots.json from props.json (real or fake word timings). usage: mkshots.py props.json out.json"""
import json, re, sys
pr = json.load(open(sys.argv[1])); L = pr["lines"]; FPS = 30
COUNTS = [3, 2, 2, 3, 2, 2, 2]
def norm(s): return re.sub(r"[^a-z0-9]", "", s.lower())
def at(li, key):
    ln = L[li]; k = norm(key)
    for w in ln["words"]:
        if norm(w["w"]).startswith(k): return ln["a"] / FPS + w["t"]
    toks = ln["text"].split(); i = next(i for i, t in enumerate(toks) if norm(t).startswith(k))
    return (ln["a"] + len(" ".join(toks[:i])) / len(ln["text"]) * ln["n"]) / FPS
S = [
 dict(line=0, scene="Premiere night: purple cinema, AVENGERS: DOOMSDAY marquee with chasing bulbs, red carpet, searchlights", who="ava", skin="#ffe0cc", pose="carry", prop="crate of film reels", cam="low push in down the carpet, tilt up to the marquee",
      beats=[(0.0, "Ava carries the reel crate down the carpet toward the doors"), (0.6, "searchlights swing across the sky"), (1.2, "fans from both sides step into the doors"), ("word:400", "cash bricks start stacking into a tower by the door")],
      named=[("Avengers: Doomsday", "3d")], texts=["AVENGERS: DOOMSDAY"]),
 dict(line=0, scene="Ticket podium beside the doors", who="kofi", skin="#8d5524", pose="count", prop="ticket cash", cam="arc round the podium, push in",
      beats=[(0.0, "Kofi counts ticket cash at the podium"), (0.4, "tickets shoot out of the printer and fly"), (0.9, "cash tower climbs row by row"), ("word:weekend", "next tickets fly out")],
      named=[("400 million dollars", "badge"), ("weekend", "3d")], texts=["AVENGERS: DOOMSDAY"]),
 dict(line=0, scene="Red carpet, low lens", who="lena", skin="#e0ac69", pose="jump", prop="ticket", cam="low lens orbit, push in",
      beats=[(0.0, "Lena jumps with her ticket"), ("word:biggest", "gold RECORD trophy pops in, confetti bursts"), (0.9, "she jumps again, confetti falls"), (1.5, "fans keep walking in behind her")],
      named=[("biggest opening", "3d")], texts=["RECORD"]),
 dict(line=1, scene="Sunset plaza: sand-coloured Dune cinema pouring sand, purple Doomsday cinema, a giant calendar between", who="max", skin="#c68642", pose="run", prop="two tickets", cam="track the runner across the plaza",
      beats=[(0.0, "Max runs out of the Dune doors toward the lens"), ("word:same", "the calendar page by the doors flips to DEC 18"), (0.9, "sand pours off the Dune sign"), ("word:Dune", "a puff of sand bursts out of the doors"), (1.5, "fans walk in behind him"), ("word:opens", "the Dune doors slide open")],
      named=[("same day", "3d"), ("Dune Part Three", "3d")], texts=["DUNE: PART THREE", "AVENGERS: DOOMSDAY", "DEC 18"]),
 dict(line=1, scene="Under the DUNESDAY neon", who="zoe", skin="#f9d7c0", pose="jump", prop="pennant", cam="low arc, push in",
      beats=[(0.0, "Zoe jumps for joy with her pennant"), (0.6, "fans keep walking into both doors"), ("word:fans", "a fan crosses behind her"), ("word:Dunesday", "the DUNESDAY neon sign flickers on")],
      named=[("fans", "3d"), ("Dunesday", "3d")], texts=["DUNESDAY"]),
 dict(line=2, scene="Dark IMAX hall: giant curved screen showing the desert, projector beam, blue seats", who="raj", skin="#94582f", pose="pickup", prop="DUNE film reel", cam="arc from the projector side, push in",
      beats=[(0.0, "Raj lifts the spinning DUNE reel off the cart"), ("word:every", "screens pop up across the map of America, one after another"), (0.9, "more map screens light with sand"), (1.6, "Raj lifts the reel again")],
      named=[("IMAX screen", "3d"), ("America", "3d")], texts=["IMAX"]),
 dict(line=2, scene="IMAX door, 'IMAX: DUNE ONLY'", who="kim", skin="#f6d3b3", pose="walk", prop="DOOMSDAY film case", cam="follow her walk to the door, swing round",
      beats=[(0.0, "Kim walks the DOOMSDAY case to the IMAX door"), (0.6, "an usher sweeps past in the back"), ("word:none", "the shutter slams down, a red X pops")],
      named=[("Doomsday", "3d"), ("none", "3d")], texts=["IMAX: DUNE ONLY"]),
 dict(line=3, scene="Desert film set: dunes, film camera, big light, director's chair", who="omar", skin="#6a3b25", pose="pickup", prop="sack of coins", cam="arc in from the left",
      beats=[(0.0, "Omar heaves a sack of coins"), (0.5, "coins arc onto the pile"), ("word:270", "the money pile grows big"), (1.5, "more coins fly")],
      named=[("Dune", "3d"), ("make", "3d")], texts=[]),
 dict(line=3, scene="Cash tower beside the goal pole", who="ines", skin="#e8bf94", pose="place", prop="cash brick", cam="low arc, tilt up the pole",
      beats=[(0.0, "Ines stacks cash bricks"), ("word:needs", "the tower climbs row by row"), (0.9, "another row lands")],
      named=[("break even", "3d")], texts=["$700M", "BREAK EVEN"]),
 dict(line=3, scene="Producer by the film camera", who="ben", skin="#ffe0cc", pose="count", prop="bills", cam="push in past the camera",
      beats=[(0.0, "Ben counts bills, the camera reel spins"), ("word:700", "the $700M BREAK EVEN goal pole pops in beside him"), (0.9, "a crew member walks the set behind")],
      named=[("700 million", "3d")], texts=["$700M", "BREAK EVEN"]),
 dict(line=4, scene="Street kiosk THEATER and a STUDIO truck", who="sofia", skin="#d9a066", pose="walk", prop="ticket stub", cam="arc round her throw",
      beats=[(0.0, "Sofia walks under the giant ticket"), ("word:half", "the ticket tears: one half drops into the theater till"), (0.5, "the other half flies into the studio truck"), (1.3, "the next half flies")],
      named=[("ticket", "3d"), ("theater", "3d"), ("half", "3d")], texts=["THEATER", "STUDIO", "TICKET"]),
 dict(line=4, scene="City street with billboards and a bus", who="leo", skin="#8d5524", pose="run", prop="poster roll", cam="arc round the billboard, push in",
      beats=[(0.0, "Leo runs down the street with a poster roll"), (0.6, "a bus with an ad drives past"), ("word:ads", "billboards pop up across town one by one"), (1.2, "the studio truck drives off")],
      named=[("ads", "3d")], texts=["DUNE: PART THREE", "AVENGERS: DOOMSDAY", "NOW SHOWING"]),
 dict(line=5, scene="Cinema lobby: DUNE door left, DOOMSDAY door right, two crowds", who="mia", skin="#a8683a", pose="carry", prop="cash box", cam="track her across the lobby",
      beats=[(0.0, "Mia carries the cash box across the lobby"), (0.5, "two crowds stream to the two doors"), (1.1, "bills fly in from both doors"), ("word:fight", "the two crowds cross behind her"), (1.8, "she reaches the far side")],
      named=[("two giant movies", "3d"), ("fight", "3d")], texts=["DUNE", "DOOMSDAY"]),
 dict(line=5, scene="Concession register", who="theo", skin="#f9d7c0", pose="place", prop="bills into the till", cam="arc round the counter",
      beats=[(0.0, "Theo stacks bills into the till"), (0.6, "bills fly in from both doors"), (1.2, "another bill lands on the stack"), ("word:wins", "a gold crown drops onto his cap"), (1.8, "more bills fly in")],
      named=[("theater", "3d"), ("wins", "3d")], texts=["$$$"]),
 dict(line=6, scene="Sunday plaza: scoreboard DUNE vs DOOMSDAY with spinning ? drums, sun rising", who="noah", skin="#f1c9a5", pose="walk_up", prop="two tickets", cam="walk with him, swing round",
      beats=[(0.0, "Noah walks in looking up at the scoreboard"), (0.5, "the ? panels flip on the scoreboard"), (1.1, "a family walks past"), (1.6, "the scoreboard bulbs chase")],
      named=[("Sunday", "badge"), ("winner", "3d")], texts=["DOOMSDAY"]),
 dict(line=6, scene="Sunday plaza, closer", who="noah", skin="#f1c9a5", pose="fistpump", prop="ticket pair (held up)", cam="push out as the giant tickets pop",
      beats=[(0.0, "Noah fist-pumps with both tickets"), ("word:Dune", "a giant DUNE ticket pops on the left"), ("word:Doomsday", "a giant DOOMSDAY ticket pops on the right"), (1.0, "the bulbs chase, the drums spin")],
      named=[("Dune", "3d"), ("Doomsday", "3d")], texts=["DUNE", "DOOMSDAY", "SUNDAY"]),
]
# shot times: the same table as Reel.tsx shotTable
out = []; k = 0
for i, ln in enumerate(L):
    c = COUNTS[i]; end = L[i + 1]["a"] if i + 1 < len(L) else pr["frames"]; a0 = 0 if i == 0 else ln["a"]; span = end - a0
    for j in range(c):
        a = a0 + span * j // c; b = a0 + span * (j + 1) // c
        if i == len(L) - 1 and j == c - 1: b = pr["frames"]
        s = S[k]; k += 1; t0, t1 = a / FPS, b / FPS
        beats = []
        for when, what in s["beats"]:
            t = at(i, when[5:]) if isinstance(when, str) else t0 + when
            if t0 - 0.01 <= t <= t1 + 0.01: beats.append({"t": round(t, 2), "what": what})
        beats.sort(key=lambda x: x["t"])
        out.append({"line": i, "from": round(t0, 2), "to": round(t1, 2), "scene": s["scene"], "who": s["who"], "skin": s["skin"], "pose": s["pose"], "prop": s["prop"],
                    "beats": beats, "named": [{"word": w, "as": a_} for w, a_ in s["named"]], "cam": s["cam"], "texts": s["texts"]})
json.dump({"note": "Dunesday reel (301): the shot list written before the code (content/CODED_REEL_GUIDE.md template). Times come from the voice's word timings (regenerated after the voice).",
           "worlds": ["premiere", "twin", "imax", "desert", "split", "lobby", "sunday"], "shots": out}, open(sys.argv[2], "w"), indent=1)
for o in out: print(o["line"], o["from"], o["to"], o["who"], [b["t"] for b in o["beats"]])
