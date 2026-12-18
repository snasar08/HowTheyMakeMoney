"""build toon/src/videos/coded/pottercost/shots.json from props.json (real or fake word timings). usage: mkshots.py props.json out.json"""
import json, re, sys
pr = json.load(open(sys.argv[1])); L = pr["lines"]; FPS = 30
COUNTS = [3, 2, 2, 3, 2, 3, 2]
WORLDS = ["backlot", "thrones", "vault", "castle", "office", "magic", "christmas"]
def norm(s): return re.sub(r"[^a-z0-9]", "", s.lower())
def at(li, key):
    ln = L[li]; k = norm(key)
    for w in ln["words"]:
        if norm(w["w"]).startswith(k): return ln["a"] / FPS + w["t"]
    toks = ln["text"].split(); i = next(i for i, t in enumerate(toks) if norm(t).startswith(k))
    return (ln["a"] + len(" ".join(toks[:i])) / len(ln["text"]) * ln["n"]) / FPS
S = [
 dict(line=0, scene="Studio backlot at dusk: beige sound stage with the HARRY POTTER sign, roller door, trailer, light bulbs", who="kai", skin="#8d5524", pose="run", prop="megaphone", cam="track him running toward the lens, push in",
      beats=[(0.0, "the stage roller door rolls up, Kai runs out"), ("word:25", "money starts raining, the clapperboard claps"), (0.6, "crew walk across the lot"), (1.2, "bulbs chase over the door")],
      named=[("25 million dollars", "badge")], texts=["HARRY POTTER"]),
 dict(line=0, scene="Backlot, across the lot", who="ana", skin="#ffe0cc", pose="carry", prop="film camera", cam="arc with her walk across the lot",
      beats=[(0.0, "Ana carries the film camera across the lot"), (0.5, "money keeps raining"), ("word:episode", "the clapperboard claps"), (1.0, "a crew member crosses behind"), (1.6, "she reaches the far side")],
      named=[("episode", "3d")], texts=["HARRY POTTER"]),
 dict(line=0, scene="Backlot, low lens by the trailer", who="lu", skin="#e0ac69", pose="jump", prop="script page", cam="low arc, push in",
      beats=[(0.0, "Lu jumps with a script page"), ("word:Harry", "a giant TV pops in and lights up with a castle"), ("word:show", "the clapperboard claps"), (0.9, "money keeps falling")],
      named=[("HBO's new Harry Potter show", "3d")], texts=[]),
 dict(line=1, scene="Stone hall: torches, banners, a giant gold balance scale with POTTER and THRONES pans", who="bo", skin="#6a3b25", pose="place", prop="cash brick", cam="arc round the scale, push in",
      beats=[(0.0, "Bo drops a cash brick on the POTTER pan"), (0.4, "the pan sinks a little"), (0.8, "another brick lands"), (1.1, "torches flicker"), (1.2, "another brick, THRONES pan rises")],
      named=[("Game of Thrones", "3d")], texts=["POTTER", "THRONES", "GAME OF THRONES"]),
 dict(line=1, scene="Golden throne under the GAME OF THRONES sign", who="ida", skin="#f9d7c0", pose="walk", prop="crown on a cushion", cam="walk with her toward the lens",
      beats=[(0.0, "Ida walks from the throne carrying a crown"), (0.6, "guards cross behind"), ("word:15", "a smaller $15M cash stack pops in beside her"), (1.6, "she keeps walking")],
      named=[("final season", "3d"), ("15 million", "3d")], texts=["$15M", "GAME OF THRONES"]),
 dict(line=2, scene="Dark teal edit vault: wall of 8 screens, edit desk", who="raf", skin="#c68642", pose="count", prop="bills", cam="arc past the desk, push in",
      beats=[("word:Eight", "8 screens light up one by one with the castle"), (0.6, "more screens light"), (1.2, "an editor crosses behind"), (1.7, "Raf counts on")],
      named=[("eight episodes", "3d")], texts=[]),
 dict(line=2, scene="Money mountain beside the screens", who="meg", skin="#f6d3b3", pose="pickup", prop="coin sack", cam="arc round her toward the pile",
      beats=[(0.0, "Meg heaves a coin sack, coins arc onto the pile"), ("word:200", "the money mountain swells, $200M+ tag rises"), (0.8, "more coins fly"), (1.4, "the pile keeps growing")],
      named=[("200 million dollars", "3d")], texts=["$200M+"]),
 dict(line=3, scene="Castle film set on the lot: stone wall, three towers, scaffolding, a crane", who="tom", skin="#a8683a", pose="walk_up", prop="blueprint roll", cam="low lens, walk with him, tilt up",
      beats=[("word:Why", "a giant ? pops"), (0.6, "builders cross the lot"), (1.0, "the crane swings the roof")],
      named=[("why", "3d")], texts=[]),
 dict(line=3, scene="Castle set, across the lot", who="zara", skin="#94582f", pose="carry", prop="plank", cam="track her across the lot",
      beats=[(0.0, "Zara carries a plank across"), ("word:castle", "the castle towers loom"), (0.8, "the crane lowers the tower roof"), (1.3, "builders on the scaffold")],
      named=[("giant castle sets", "3d")], texts=[]),
 dict(line=3, scene="Low stone wall in front of the castle", who="ole", skin="#ffe0cc", pose="place", prop="stone block", cam="low arc, pull back to show the wall",
      beats=[(0.0, "Ole sets a stone block on the wall"), ("word:built", "the roof drops onto its tower"), (0.9, "another block"), ("word:seven", "seven banners pop along the wall one by one")],
      named=[("built once", "3d"), ("seven seasons", "3d")], texts=[]),
 dict(line=4, scene="Studio office: empty screening room with red seats and a dark screen, 0 VIEWERS sign", who="nia", skin="#d9a066", pose="walk", prop="season two order", cam="walk with her toward the lens",
      beats=[(0.0, "Nia walks in with the SEASON TWO order"), ("word:ordered", "a big red APPROVED stamp slams"), (1.0, "a staffer crosses behind"), (1.6, "the 0 VIEWERS sign pulses")],
      named=[("season two", "3d"), ("anyone watched", "3d")], texts=["ORDER: SEASON TWO", "APPROVED", "0 VIEWERS"]),
 dict(line=4, scene="Cost chart wall: four falling bars", who="dev", skin="#e8bf94", pose="run", prop="calculator", cam="track him running toward the lens",
      beats=[(0.0, "Dev runs past the chart with a calculator"), (0.3, "the four bars grow in, each lower"), ("word:less", "a red arrow dives down"), (1.4, "he keeps running")],
      named=[("later seasons", "3d"), ("cost less", "3d")], texts=[]),
 dict(line=5, scene="On screen: night sky, castle backdrop, a wizard on a broom with sparkles", who="wren", skin="#f1c9a5", pose="jump", prop="broom", cam="push in on the flyer",
      beats=[(0.0, "Wren jumps on the broom, sparkles trail"), (0.5, "stars twinkle"), ("word:magic", "sparkles swirl"), (1.4, "the broom swoops")],
      named=[("screen", "3d"), ("magic", "3d")], texts=[]),
 dict(line=5, scene="Off screen: behind the castle flat, plywood and wooden braces, paint cans", who="pia", skin="#c68642", pose="walk_up", prop="dripping paint can", cam="swing round behind the flat, walk with her",
      beats=[(0.0, "cut on 'Off': the camera is behind the flat, plywood braces"), (0.4, "Pia walks along the braces, red paint drips from her can"), ("word:wood", "she passes the wooden braces"), (1.2, "crew carry on behind")],
      named=[("off screen", "3d"), ("wood", "3d"), ("paint", "3d")], texts=[]),
 dict(line=5, scene="Off screen: the paymaster by the green-screen wall behind the flat, planks", who="jo", skin="#8d5524", pose="count", prop="paychecks", cam="swing round to the green-screen side, push in",
      beats=[(0.0, "Jo counts paychecks, envelopes fly to the crew"), (0.5, "paint cans spin"), ("word:paychecks", "more envelopes fly"), (1.2, "crew carry on")],
      named=[("paychecks", "3d")], texts=[]),
 dict(line=6, scene="Christmas living room: tree with blinking lights, snow outside, TV, sofa, gifts", who="mila", skin="#e0ac69", pose="pickup", prop="gift", cam="push in past the tree",
      beats=[(0.0, "Mila picks up her gift"), (0.5, "snow falls outside, tree lights blink"), ("word:two", "two clapperboards fly out of the TV"), ("word:drop", "the TV lights up with the castle")],
      named=[("Christmas Day", "3d"), ("two episodes", "3d")], texts=[]),
 dict(line=6, scene="Living room, low lens", who="mila", skin="#e0ac69", pose="fistpump", prop="gift (held up)", cam="low lens, pull out as the ? pops",
      beats=[(0.0, "Mila fist-pumps with her gift"), ("word:Worth", "a giant ? pops"), (1.6, "the tree lights blink, snow keeps falling"), (2.2, "Mila jumps the gift up again"), ("word:25", "confetti bursts"), ("word:each", "a $25M EACH? price tag swings in, a second confetti burst"), (1.1, "the clapperboards clap")],
      named=[("25 million", "3d"), ("each", "3d")], texts=["$25M EACH?"]),
]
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
                    "beats": beats, "named": [{"word": w, "as": a_} for w, a_ in s["named"]], "cam": s["cam"], "texts": s["texts"], "mid": (a + b) // 2})
json.dump({"note": "Potter cost reel (302): the shot list written before the code (content/CODED_REEL_GUIDE.md template). Times come from the voice's word timings (regenerated after the voice).",
           "worlds": WORLDS, "shots": out}, open(sys.argv[2], "w"), indent=1)
for o in out: print(o["line"], o["from"], o["to"], o["who"], o["mid"], [b["t"] for b in o["beats"]])
