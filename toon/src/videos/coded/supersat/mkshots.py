"""build toon/src/videos/coded/supersat/shots.json from props.json (real or fake word timings). usage: mkshots.py props.json out.json"""
import json, re, sys
pr = json.load(open(sys.argv[1])); L = pr["lines"]; FPS = 30
COUNTS = [3, 2, 2, 2, 3, 2, 2]
WORLDS = ["mall", "record", "countdown", "wrap", "shop", "pole", "trillion"]
def norm(s): return re.sub(r"[^a-z0-9]", "", s.lower())
def at(li, key):
    ln = L[li]; k = norm(key)
    for w in ln["words"]:
        if norm(w["w"]).startswith(k): return ln["a"] / FPS + w["t"]
    toks = ln["text"].split(); i = next(i for i, t in enumerate(toks) if norm(t).startswith(k))
    return (ln["a"] + len(" ".join(toks[:i])) / len(ln["text"]) * ln["n"]) / FPS
S = [
 dict(line=0, scene="Mall entrance, morning: SUPER SATURDAY banner over sliding glass doors, TOYS and GIFTS shops, a crowd streaming in (low lens)", who="kit", skin="#e0ac69", pose="jump", prop="small gift bag", cam="low arc, push in",
      beats=[(0.0, "Kit jumps with a gift bag"), (0.4, "the glass doors slide open"), (0.8, "shoppers stream to the doors"), (1.2, "lights blink along the banner")],
      named=[("174 million", "badge"), ("Americans", "3d")], texts=["SUPER SATURDAY", "TOYS", "GIFTS"]),
 dict(line=0, scene="Mall shop fronts", who="june", skin="#ffe0cc", pose="walk", prop="long shopping list", cam="arc with her walk past the shops",
      beats=[(0.0, "June walks past the TOYS shop"), ("word:plan", "her shopping list unrolls"), (0.9, "shoppers cross behind"), (1.3, "doors slide")],
      named=[("plan to shop", "3d")], texts=["TOYS", "SUPER SATURDAY"]),
 dict(line=0, scene="Mall entrance: Rio runs out of the sliding doors under the SUPER SATURDAY banner", who="rio", skin="#8d5524", pose="run", prop="shopping bag", cam="track him running toward the lens out of the doors, push in",
      beats=[(0.0, "Rio runs out of the doors with a bag"), ("word:Super", "confetti bursts under the banner"), (0.6, "shoppers stream past"), ("word:today", "a SAT TODAY calendar page pops"), (1.3, "doors slide")],
      named=[("Super Saturday", "3d"), ("today", "3d")], texts=["SUPER SATURDAY", "SAT TODAY"]),
 dict(line=1, scene="Winners' stage at night: podium, spotlights sweeping, light string", who="ade", skin="#a8683a", pose="walk_up", prop="gold trophy", cam="walk with him toward the lens, push in",
      beats=[(0.0, "Ade walks up lifting a gold trophy"), ("word:record", "confetti bursts"), (0.8, "spotlights sweep"), (1.2, "crowd crosses behind")],
      named=[("record", "3d")], texts=[]),
 dict(line=1, scene="Stage side: this year's tower of bags vs LAST YEAR's small pile", who="tess", skin="#f6d3b3", pose="count", prop="tally counter", cam="arc past the piles, push in",
      beats=[(0.0, "Tess clicks her tally counter; the small grey LAST YEAR 159M pile pops beside her"), (0.3, "a bag drops onto the tall tower"), (0.9, "more bags land"), (1.4, "a second confetti burst")],
      named=[("last year", "3d"), ("159 million", "3d")], texts=["LAST YEAR 159M"]),
 dict(line=2, scene="Snowy town square: a giant tear-off calendar on a red building sheds pages", who="omar", skin="#c68642", pose="place", prop="calendar page", cam="arc round him, push in",
      beats=[("word:Why", "a giant ? pops"), (0.3, "calendar pages flutter down"), (0.8, "Omar holds out a fallen page"), ("word:Christmas", "a lit Christmas tree pops"), (1.5, "pages keep falling")],
      named=[("why today", "3d"), ("Christmas", "3d")], texts=["DEC 19"]),
 dict(line=2, scene="Town square: six day boxes in a row to the Christmas tree", who="lena", skin="#f9d7c0", pose="pickup", prop="wrapped box", cam="arc past the row, push in",
      beats=[(0.0, "Lena picks up a wrapped box under the lit tree"), (0.5, "townsfolk cross, snow falls"), ("word:six", "six day boxes pop one by one, SUN to XMAS"), (1.4, "the boxes bob")],
      named=[("six days", "3d")], texts=["SUN", "MON", "TUE", "WED", "THU", "XMAS"]),
 dict(line=3, scene="Wrapping room: a giant GIFT LIST board, a table of half-wrapped gifts", who="nico", skin="#94582f", pose="carry", prop="half-wrapped box", cam="walk with him toward the lens",
      beats=[("word:Half", "three of six boxes tick on the list"), (0.5, "paper rolls spin, bows fly"), (0.9, "a helper carries a gift across"), (1.3, "Nico keeps walking")],
      named=[("half done", "3d")], texts=["GIFT LIST"]),
 dict(line=3, scene="Wrapping room, across the floor", who="ava", skin="#e8bf94", pose="walk", prop="wrapping-paper roll", cam="arc with her walk",
      beats=[(0.0, "Ava walks, the paper unrolls behind her"), (0.6, "bows fly over the table"), ("word:December", "an EARLY DECEMBER calendar page pops"), (1.4, "a helper crosses")],
      named=[("shoppers", "3d"), ("early December", "3d")], texts=["EARLY DECEMBER", "GIFT LIST"]),
 dict(line=4, scene="A store: shelves of colourful boxes, STORE sign, shoppers pushing carts", who="mo", skin="#d9a066", pose="carry", prop="TV box", cam="walk with him toward the lens",
      beats=[(0.0, "Mo carries a TV box down the aisle"), (0.5, "shoppers push carts past"), ("word:stores", "the STORE sign bounces"), (1.3, "carts roll on")],
      named=[("46 percent", "badge"), ("stores", "3d")], texts=["STORE", "TV"]),
 dict(line=4, scene="A doorstep: house with a wreath, a delivery van passes, parcels hop onto the step", who="ivy", skin="#ffe0cc", pose="pickup", prop="parcel", cam="arc round the doorstep",
      beats=[(0.0, "Ivy bends to her doorstep"), (0.3, "parcels hop onto the step"), ("word:online", "a giant SHOP page with a BUY button pops"), ("word:25", "a 25% pie pops"), (1.5, "Ivy lifts her parcel")],
      named=[("online", "3d"), ("25 percent", "3d")], texts=["SHOP", "BUY", "25%"]),
 dict(line=4, scene="A living room: sofa, lamp, purple wall, parcels fly out of a giant phone", who="sol", skin="#8d5524", pose="count", prop="phone", cam="arc past the sofa, push in",
      beats=[(0.0, "Sol taps his phone"), ("word:tap", "a giant phone pops"), (0.5, "parcels fly out and stack up"), (1.0, "the stack grows"), (1.5, "more parcels land")],
      named=[("phones", "3d")], texts=["SHOP", "BUY"]),
 dict(line=5, scene="Santa's workshop in the snow: red barn, SANTA'S WORKSHOP sign, toy belt, month calendar flipping", who="pip", skin="#f1c9a5", pose="place", prop="toy gift", cam="arc round the belt, push in",
      beats=[(0.0, "elf Pip places a toy on the belt"), (0.4, "toys ride the belt, elves carry gifts past"), ("word:whole", "the calendar flips JAN to DEC"), (1.4, "snow falls")],
      named=[("Santa's elves", "3d"), ("whole year", "3d")], texts=["SANTA'S WORKSHOP", "JAN", "DEC"]),
 dict(line=5, scene="A packed parking lot: rows of cars, a car backs out, shoppers squeeze through", who="rae", skin="#c68642", pose="run", prop="car keys", cam="track him running toward the lens between the cars",
      beats=[(0.0, "Rae runs between the cars"), (0.3, "a car backs out"), ("word:Saturday", "a ONE SAT page pops"), (1.0, "cars bounce, shoppers cross")],
      named=[("one Saturday", "3d")], texts=["ONE SAT"]),
 dict(line=6, scene="Downtown at dusk: lit towers, a money mountain grows, bills rain", who="ben", skin="#e0ac69", pose="jump", prop="fan of bills", cam="low arc, push in",
      beats=[("word:trillion", "the money mountain swells, bills rain"), (0.6, "Ben jumps with a fan of bills"), (1.2, "bills keep raining on the pile"), (1.8, "a shopper crosses behind"), (2.2, "Ben jumps again")],
      named=[("1 trillion dollars", "badge"), ("dollars", "3d")], texts=[]),
 dict(line=6, scene="Downtown plaza: HAPPY SHOPPING sign, confetti", who="zoe", skin="#f6d3b3", pose="walk_up", prop="gift bag", cam="walk with her toward the lens as the sign pops",
      beats=[(0.0, "Zoe strides toward the lens with her gift bag; a HOLIDAY FORECAST board (sun + $$$) pops"), (0.6, "lights blink, shoppers cross"), ("word:Happy", "HAPPY SHOPPING! pops, confetti bursts"), (0.9, "second confetti burst"), (1.4, "shoppers cross with bags")],
      named=[("holiday forecast", "3d"), ("happy shopping", "3d")], texts=["HOLIDAY FORECAST", "HAPPY SHOPPING!"]),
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
json.dump({"note": "Super Saturday reel (303): the shot list written before the code (content/CODED_REEL_GUIDE.md template). Times come from the voice's word timings (regenerated after the voice).",
           "worlds": WORLDS, "shots": out}, open(sys.argv[2], "w"), indent=1)
for o in out: print(o["line"], o["from"], o["to"], o["who"], o["mid"], [b["t"] for b in o["beats"]])
