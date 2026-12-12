"""Toon look (Nov 15, Sam: "these videos look infinitely better than ours ... it should look close to the repo"):
flat cartoon people in an ink-outlined, painted 3D world, rendered with three.js inside Remotion (toon/, built on
the MIT-licensed source of mromidev/claude-animated-shorts). This module turns one of OUR scripts into the plan that
renderer reads, and names the rendered frames like the Blender plates so render.py picks them up (LP_PLATES).

  python -m pipeline.toon plan <script.json> <out_plan.json> [recorded_lp_plan.json]
  python -m pipeline.toon plates <plan.json> <frames_dir> <plates_dir>     # element-00042.jpeg -> <slug>/<scene>_<frame>.jpg

Without a recorded plan the scene lengths are estimated from the words (for look stills only).
"""
from __future__ import annotations

from . import act_judge
from . import act_motion
from . import ah_actions
from . import brand_hq
from . import framing_rules
import json
import copy
import math
import os
import re
import unicodedata
import shutil
import sys
from pathlib import Path

from . import lp_hero
from .room_kits import mix, LIVE_REPEAT_WINDOW, LIVE_ACTION_ACTS, LIVE_PASSIVE_ACTS, LIVE_EMOTE_ACTS, LIVE_LINE_ACTS, INDOOR_ACTS, OUTDOOR_ZONE_KINDS, OUTDOOR_SETS

FPS = 30
SKIN = {"light": "#f5c9a0", "tan": "#d9a577", "brown": "#a8744a", "dark": "#6b4630"}


def _hex(c, default):
    c = str(c or default)
    c = SKIN.get(c, c)
    return c if c.startswith("#") else "#" + c


# shirt numbers people know (used when the script's hero has no "number")
NUMBERS = {"stephen curry": "30", "lebron james": "23", "michael jordan": "23", "lionel messi": "10", "cristiano ronaldo": "7",
           "kylian mbappé": "10", "kylian mbappe": "10", "giannis antetokounmpo": "34", "patrick mahomes": "15", "shohei ohtani": "17",
           "kevin durant": "35", "tom brady": "12", "neymar": "10", "neymar jr": "10", "caitlin clark": "22", "juan soto": "22",
           "erling haaland": "9", "lamine yamal": "19", "mohamed salah": "11", "magic johnson": "32", "victor wembanyama": "1",
           "luka doncic": "77", "anthony edwards": "5", "shai gilgeous-alexander": "2", "kobe bryant": "24", "jayson tatum": "0"}


def _lum(h: str) -> float:
    h = h.lstrip("#")
    return (0.299 * int(h[0:2], 16) + 0.587 * int(h[2:4], 16) + 0.114 * int(h[4:6], 16)) / 255


def kit_of_script(script: dict | None) -> str | None:
    """Dec 1 (best-shorts #4): the hero's sport kit from the script's own places and words: baseball (diamond) / football (gridiron) / bball / soccer (None = unknown)"""
    if not script:
        return None
    sets = [(sc.get("visual") or {}).get("set") for sc in script.get("scenes", [])]
    txt = " ".join([str(script.get("title", "")), str(script.get("name_sub", "")), str(script.get("loop", ""))] + [str(sc.get("narration", "")) for sc in script.get("scenes", [])])
    score = {"baseball": 3 * sets.count("diamond") + len(AH_BASEBALL_RX.findall(txt)), "football": 3 * sets.count("gridiron") + len(AH_GRID_STRONG_RX.findall(txt)),
             "bball": 3 * sets.count("court"), "soccer": 3 * sets.count("pitch") + len(AH_SOCCER_RX.findall(txt))}
    best = max(score, key=lambda k: score[k])
    return best if score[best] > 0 else None


def outfit(hero: dict | None, slug: str = "", sport: str = "", name: str = "", script: dict | None = None) -> dict:
    """Our hero fields -> the reference character model (jacket / pants / boots / skin / hat / hair / moustache)."""
    s = lp_hero.spec(hero) if hero else lp_hero.spec(lp_hero.auto(slug))
    o = {"jacket": _hex(s.get("shirt"), "e63946"), "pants": _hex(s.get("pants"), "263247"),
         "boots": _hex(s.get("shoes"), "f4f4f4"), "skin": _hex(s.get("skin"), "light") if hero else ""}   # Nov 26: no hero in the script = no skin, the renderer spreads tones over all 8 evenly
    extras = s.get("extras") or []
    hair = s.get("hair") or "short"
    if "cap" in extras:
        o.update(hat="cap", cap=_hex(s.get("cap_color") or s.get("shirt"), "e63946"))
    elif hair == "bald":
        o["hat"] = None
    else:
        style = {"short": "short", "buzz": "buzz", "quiff": "quiff", "long": "long", "bangs": "short", "ponytail": "ponytail",
                 "bun": "bun", "afro": "afro", "curly": "curly", "mohawk": "mohawk", "spiky": "spiky"}.get(hair, "short")
        if (s.get("family") == "w" or s.get("outfit") == "dress") and hair in ("bangs", "short", "long", "ponytail"):
            style = "long"          # women's bangs / long hair: hair down past the shoulders
        o.update(hat="hair", hair=_hex(s.get("hair_color"), "3a2a1c"), style=style)
    bc = _hex(s.get("beard_color") or s.get("hair_color"), "3a2a1c")
    if s.get("beard") in ("full", "goatee", "stubble"):
        o.update(beard=s["beard"], beardCol=bc)
    if s.get("beard") in ("full", "mustache"):
        o["moustache"] = bc
    if "glasses" in extras:
        o["glasses"] = True
    if "headband" in extras:
        o["band"] = _hex(s.get("band_color") or s.get("extra_color"), "f4f4f4")
    kind = s.get("outfit")
    if kind == "kit":
        o["kit"] = "bball" if sport == "court" else "soccer" if sport == "pitch" else kit_of_script(script) or "soccer"
        num = str(((script or {}).get("brand") if isinstance((script or {}).get("brand"), dict) else {}).get("number") or s.get("number") or NUMBERS.get(name.lower(), ""))        # Dec 3 LIVE: the number comes from the brand block first
        if num:
            o["num"] = num
        cands = [_hex(c, "ffffff") for c in (s.get("trim"), s.get("pants"), s.get("shoes"), s.get("socks"), "ffffff") if c]
        o["trim"] = next((c for c in cands if abs(_lum(c) - _lum(o["jacket"])) > 0.3), "#ffffff")
    elif kind in ("suit", "hoodie", "tee"):
        o["kit"] = kind
        o["trim"] = _hex(s.get("tie") or s.get("trim"), "c0353a" if kind == "suit" else "ffffff")
    if s.get("chest"):
        o["chest"] = chest_text(s["chest"])
    if s.get("outfit") == "dress":
        o["dress"] = o["jacket"]
    if float((hero or {}).get("height") or 1) >= 1.15:
        o["build"] = "tall"                               # e.g. Wembanyama (height 1.3)
    o["height"] = float((hero or {}).get("height") or 1)
    if (hero or {}).get("jacket") == "leather":           # e.g. Jensen Huang's signature black leather jacket
        o["leather"] = True
    return o


def lights(n: int) -> list[str]:
    """Bright while the story sets up, golden for the payoff. Night only comes from a place (stage, space): the
    Nov 15 Uber test went navy for its whole second half and the scenery got hard to read."""
    if n <= 2:
        return ["day"] * n
    out = []
    for i in range(n):
        p = i / (n - 1)
        out.append("day" if p < 0.6 else "golden")
    return out


# Scene library (Nov 15, Sam: "make scenes based on what we are posting ... the script goes with the background").
# A scene's `visual.beat` wins; otherwise the line's words pick one, never the same beat twice in a row.
BEATS = {
    "drive": r"\b(drive|drives|driver|drivers|driving|ride|rides|trip|trips|car|cars|taxi|uber|lyft|deliver\w*|road|commute)\b",
    "clock": r"\b(years?|minutes?|hours?|seconds?|days?|weeks?|months?|forever|time|nonstop|decades?|centur\w+)\b",
    "money": r"(\$|\b(dollars?|paid|pays?|earn\w*|money|cash|revenue|profit\w*|salary|rich|fortune|net worth|cents?)\b)",
    "phone": r"\b(app|apps|phone|tap|taps|order\w*|download\w*|online|scroll\w*|swipe\w*|stream\w*)\b",
    "queue": r"\b(people|customers?|riders?|users?|fans|everyone|everybody|line|crowd|members|players)\b",
}
PRIORITY = ["drive", "money", "clock", "phone", "queue", "sign"]
# brand colours for names on screen (lettering only, Sam Nov 15); scripts may set brand_color / brand_text_color
BRAND_COLORS = {"uber": ("#000000", "#ffffff"), "nike": ("#111111", "#ffffff"), "mcdonald's": ("#da291c", "#ffc72c"),
                "netflix": ("#141414", "#e50914"), "amazon": ("#232f3e", "#ff9900"), "doordash": ("#ff3008", "#ffffff"),
                "starbucks": ("#00704a", "#ffffff"), "chick-fil-a": ("#e51636", "#ffffff"), "roblox": ("#232527", "#ffffff"),
                "youtube": ("#ff0000", "#ffffff"), "visa": ("#1a1f71", "#ffffff"), "airbnb": ("#ff5a5f", "#ffffff")}


# Things a line mentions -> the drawing that shows it (toon/src/videos/htmm/things.ts). Sam, Nov 15: "if it's mentioned
# in the video, it should make the video and the scenery" (spring shoes, a sneaker bus, glasses, a chip factory...).
THING_WORDS = [
    ("sneakerbus", r"\b(sneaker|shoe)[- ]?(bus|buses)\b|\bbuses shaped like sneakers\b"),
    ("springshoe", r"\b(springs?|motors?|robotic shoes?|dunk shoes?)\b"),
    ("tradingcard", r"\bpok[eé]mon\b|\b(?:rare|trading|collectible|collector|rookie|holo|graded|baseball|sports) cards?\b|\bthat same card\b|\bcards? packs?\b"),
    ("shoe", r"\b(shoes?|sneakers?|kicks|footwear|air jordans?)\b"),
    ("bus", r"\bbus(es)?\b"),
    ("glasses", r"\bglasses\b"),
    ("robot", r"\brobots?\b|\bai helper\b"),
    ("chip", r"\bchips?\b(?! (bag|snack))|\bgpus?\b|\bprocessors?\b"),
    ("drone", r"\bdrones?\b|\bflying robots?\b|\bfly your package\b"),
    ("plant", r"\bpower plants?\b|\belectricity\b"),
    ("satellite", r"\bsatellites?\b|\binto space\b|\bin space\b|\bin orbit\b"),
    ("chatbot", r"\bchatbots?\b|\bchat ?gpt\b"),
    ("ring", r"\brings?\b(?! (out|up))|\bchampionships?\b|\btitles?\b"),
    ("stadium", r"\bstadiums?\b|\barenas?\b"),
    ("factory", r"\bfactor(y|ies)\b|\bdata cent(er|re)s?\b|\bbuilds?\b.*\bplants?\b"),
    ("snack", r"\bsnacks?\b|\bchips bag\b"),
    ("hanger", r"\bfashion\b|\bclothes\b|\btunnel fits?\b|\bclothing\b|\bapparel\b"),
    ("dome", r"\bdomes?\b"),
    ("dumbbell", r"\btrain(ing)?\b|\bgym\b|\bworks? out\b|\bbest shape\b"),
    ("tv", r"\bcartoons?\b|\btv\b|\bstream\w*\b|\bvideos?\b"),
    ("books", r"\bbooks?\b|\bbookstore\b|\bdream board\b|\bnotebook\b"),
    ("ereader", r"\be-?readers?\b|\bkindle\b|\btablets?\b"),
    ("letter", r"\bsigns? (them|him|her|a deal)\b|\bmemo\b|\bletters?\b|\bemails?\b|\bresign\w*\b|\bbids?\b|\boffers?\b|\bannounce\w*\b|\bcontracts?\b"),
    ("idea", r"not enough\?|\bnext idea|\bideas?\b"),
    ("shot", r"\bshoot\w*\b|\bshots?\b|\bhalf court\b|\bfree throw\b"),
    ("poster", r"\bposters?\b|\bhighlights?\b|\bbillboards?\b"),
    ("medal", r"\bmedals?\b|\bolympic gold\b|\bgold medal\b|\bolympics?\b"),
    ("crown", r"\bworld record\b|\ball-time\b|\bbest ever\b|\bking\b|\bgreatest\b|\bface of\b|\bdynasty\b"),
]


def things_for(line: str, given: list, prev: list | None = None) -> list:
    """The script's/director's `things` first, then whatever the line mentions, at most 2, no near-duplicates, and
    nothing the previous sentence already showed (one AI bubble per line got repetitive in the Nov 15 test)."""
    out = [t for t in given if isinstance(t, str)]
    prev = prev or []
    low = line.lower()
    card_rx = next((rx for nm, rx in THING_WORDS if nm == "tradingcard"), None)
    if card_rx and "tradingcard" not in out and "tradingcard" not in prev and re.search(card_rx, low):
        out.insert(0, "tradingcard")        # Nov 26 look audit (094): the card the line names is on screen even when the script listed two other things
    for name, rx in THING_WORDS:
        if len(out) >= 2:
            break
        if name not in out and name not in prev and re.search(rx, low):
            if name == "shoe" and ("springshoe" in out or "sneakerbus" in out):
                continue
            if name == "bus" and "sneakerbus" in out:
                continue
            out.append(name)
    return out[:2]


def beats_for(lines: list[str], given: list[str | None], company: str = "") -> list[str]:
    out, prev = [], None
    for text, g in zip(lines, given):
        if g:
            out.append(g); prev = g; continue
        t = text.lower()
        score = {b: len(re.findall(rx, t)) for b, rx in BEATS.items()}
        score["sign"] = 1 if company and company.lower() in t else 0
        ranked = sorted((b for b in PRIORITY if score[b]), key=lambda b: (-score[b], PRIORITY.index(b)))
        pick = next((b for b in ranked if b != prev), "walk")
        out.append(pick); prev = pick
    return out


def _brand(b) -> dict:
    """visual.brand: "SpaceX" or {"name", "bg", "fg", "icon"} (icon: rocket bolt chip globe car brain bird sun play cart robot burger)"""
    if isinstance(b, str):
        b = {"name": b}
    bg, fg = BRAND_COLORS.get(b["name"].lower(), ("#241726", "#ffffff"))
    return {"name": b["name"], "bg": b.get("bg", bg), "fg": b.get("fg", fg), **({"icon": b["icon"]} if b.get("icon") else {})}


def make_plan(script: dict, recorded: dict | None = None) -> dict:
    scenes = [(i, sc) for i, sc in enumerate(script["scenes"]) if sc.get("visual", {}).get("type") == "lowpoly"]
    ranges = {}
    if recorded:
        for key in recorded["frames"]:
            si, fr = (int(x) for x in key.split("_"))
            lo, hi = ranges.get(si, (fr, fr))
            ranges[si] = (min(lo, fr), max(hi, fr))
    lt, out, a = lights(len(scenes)), [], 0
    # one shot per SENTENCE (Nov 15): the director picks each sentence's place / beat / props / mood / brand
    from . import prosody, toon_director, tts
    sents = {i: [x for x, _q, b in tts.sentences(tts.speakable(sc.get("narration", ""))) if not b] or [sc.get("narration", "")]
             for i, sc in scenes}
    flat = [x for i, _ in scenes for x in sents[i]]
    direction, how = toon_director.direct(script, flat)
    print(f"[toon] director: {how}, {len(flat)} sentences", flush=True)
    # Nov 15 frame checks (Neymar, Clark): the AI director added objects the line never names (a medal for a
    # transfer fee, books for "sounds safe") and put a basketball player on a soccer pitch. So: objects only from
    # the line's own words unless a script spells them out, and athletes stay in their sport's place.
    sport_place = next((sc["visual"].get("set") for _, sc in scenes if sc["visual"].get("set") in ("court", "pitch")), "")
    for d in direction:
        if how != "script":
            d["things"] = []
        if sport_place and d.get("place") in ("court", "pitch") and d["place"] != sport_place:
            d["place"] = sport_place
    live = script.get("format") == "live"            # Dec 3 style 2 LIVE IT: a famous person's home room (dressed for HIM) + literal-picture trips, same engine as build
    build = script.get("format") in ("build", "live")          # Dec 3: one room that keeps getting built (place "buildroom"); no other room rule may move its lines
    for d, line in zip(direction, flat):
        if live and d.get("place") == "buildroom":      # Dec 4 Sam's rule: a place-sized noun (ocean, forest, village ...) is somewhere to GO: a short trip to a real set; small things still come into the room
            trip = next((st for rx, st in LIVE_TRIPS if re.search(rx, line, re.I)), None)
            if trip:
                d["place"] = trip
                d["_trip"] = True
        if build and d.get("place") in ("buildroom", "street", "town"):      # Dec 4 (Costco: "warehouse store" turned the opening street into a store front whose sign the door clipped): the outside bookends stay a plain street
            continue
        # Dec 2 (r13 095 Federer: "Then a clothing brand signed him" played in the car showroom): the showroom is a CAR room,
        # so a line that names no car / luxury buy goes to the boardroom (a deal / brand) instead
        if d.get("place") == "showroom" and not re.search(r"\b(" + AH_ALT_FIT["showroom"] + r")\b", line, re.I):
            d["place"] = "boardroom"
        # Dec 3 (r18 160: "bought a 515 acre amusement park" played in the castle throne room): a line that names a kit-built place
        # (theme park, port, station, arcade, suburb, old town) is played there, whatever room the director picked
        kit = ah_kit_place(line)
        if kit and kit != "throne" and d.get("place") != kit and d.get("place") not in AH_SPORT_SETS:
            d["place"] = kit
    # Dec 3 (201 Trevi: Rome shots in a modern street with cars): when the story itself is set in an old city
    # (company / title / tags name Rome, Trevi, a piazza...), its generic outdoor streets become the old town
    topic = " ".join(str(script.get(k) or "") for k in ("company", "title", "name_sub")) + " " + " ".join(script.get("tags") or [])
    if ah_kit_place(topic) == "oldtown" and not build:
        for d in direction:
            if d.get("place") in ("town", "street"):
                d["place"] = "oldtown"
    di = 0
    prev_things: list = []
    room: list = []          # build format: every piece added so far, in order
    hq = brand_hq.hq_for(script) if build and not live else None     # Dec 3 round 3: the company's own HQ (colours, shape, furniture family, centerpiece, badge); LIVE rooms use the person's own theme
    theme, live_rep = None, 0
    if live:
        from . import room_kits
        home = room_kits.live_home(script)
        room, theme, live_rep = [dict(x) for x in home["base"]], home["theme"], int(home.get("rep") or 0)      # his own props are in the room from the first shot
    shown = len(room)        # pieces already on screen in an earlier buildroom shot
    # an athlete's sport (Nov 15 frame check: Gemini put Caitlin Clark on a soccer pitch): their home place wins
    vsets = [sc["visual"].get("set") for _, sc in scenes]
    sport = "court" if "court" in vsets else "pitch" if "pitch" in vsets else None
    # frames per syllable over the whole Short, so the last scene (which also holds the CTA and the loop line) can be
    # split into "narration" + an outro montage instead of one shot held for ~10 s (Nov 15 Jensen frame check)
    rate = None
    if recorded and len(scenes) > 1:
        fr = sum(ranges[i][1] - ranges[i][0] + 1 for i, _ in scenes[:-1] if i in ranges)
        sy = sum(max(1, prosody.syllables(x)) for i, _ in scenes[:-1] for x in sents[i])
        rate = fr / sy if sy else None
    for k, (i, sc) in enumerate(scenes):
        v = sc["visual"]
        if recorded:
            if i not in ranges:
                continue
            lo, hi = ranges[i]
            lo, hi = max(0, lo - 2), hi + 2          # render.py may ask one frame off either end
        else:
            lo, hi = 0, int((len(sc.get("narration", "").split()) / float(os.environ.get("TOON_WPS", "2.6")) + 0.6) * FPS)
        n = hi - lo + 1
        ss = sents[i]
        w = [max(1, prosody.syllables(x)) for x in ss]
        tail = 0
        if k == len(scenes) - 1 and rate and not build:       # a build Short ends in its room (pull-back), never the montage outro
            need = int(sum(w) * rate * 1.1) + 6
            if n - need > FPS * 1.5:
                tail, n = n - need, need
        cuts = [0]
        for j in range(len(ss) - 1):
            cuts.append(round(n * sum(w[:j + 1]) / sum(w)))
        cuts.append(n)
        for j in range(len(ss)):
            d = direction[di] if di < len(direction) else {}
            di += 1
            m = cuts[j + 1] - cuts[j]
            if m <= 0:
                continue
            place = d.get("place", "street")
            if sport and place in ("court", "pitch") and place != sport:
                place = sport
            for pc in (d.get("add") or []) if build else []:
                room.append({q: pc[q] for q in ("name", "at", "scale", "rot", "text") if q in pc})
            bld = None
            if build and place == "buildroom":
                bld = {"pieces": [dict(x) for x in room], "add": shown if len(room) > shown else -1, **({"theme": theme} if theme else {})}
                if hq:
                    bld["hq"] = hq
                shown = len(room)
            given = d.get("things") or []
            if how != "script":   # the AI's things only when the line names them (it drew a power plant for "stayed in Brazil")
                given = [t for t in given if any(nm == t and re.search(rx, ss[j].lower()) for nm, rx in THING_WORDS)]
            out.append({"si": i, "a": a, "n": m, "frLo": lo + cuts[j], "light": lt[k], "set": v.get("set", "city"),
                        "action": d.get("action", v.get("action", "idle")), "crowd": int(d.get("crowd", v.get("crowd", 0)) or 0),
                        "props": d.get("props") or [], "beat": d.get("beat", "walk"), "mood": d.get("mood", "happy"),
                        **({"place": place} if place in PLACE_NAMES or place in AH_ALL_SETS or place in AH_SET else {}),
                        **({"loc": {"bridge": 0, "street": 1, "quay": 2}[place]} if place in ("bridge", "street", "quay") else {}),
                        **({"brand": _brand(d["brand"])} if d.get("brand") else {"brand": _brand(v["brand"])} if v.get("brand") else {}),
                        # Nov 15 (afterhour style): a text card in the scene (date sign, money screen that flips, headline,
                        # tombstone...), a fixed view ("face" close-up etc.), a different character for this line, hide the hero
                        **{k: d[k] for k in ("card", "view", "who", "hide", "crowdO", "act") if d.get(k)},
                        **({"act": d["use"]} if build and d.get("use") and not d.get("act") else {}),
                        **({"build": bld} if bld else {}),
                        **{k: d[k] for k in ("math", "units", "journey", "react") if k in d},      # POV format (Nov 24)
                        "things": (prev_things := things_for(ss[j], given, prev_things)), "line": ss[j][:80], "text": ss[j]})
            a += m
        if tail:
            # outro: quick callbacks to the Short's best moments (logos, things, signs), a new view every ~1.5 s
            picks = [e for e in out if e.get("things") or e["beat"] in ("logo", "sign", "money", "drive", "queue")] or out[:]
            seen, uniq = set(), []
            for e in picks:
                key = (e.get("place"), e["beat"], tuple(e.get("things") or []))
                if key not in seen:
                    seen.add(key); uniq.append(e)
            uniq = [e for e in uniq if e.get("si") != scenes[0][0]][::-1] or uniq    # latest, biggest steps first; not the opener
            pos, kk = lo + n, 0
            while tail > 0:
                m = min(tail, 45) if tail - 45 >= 20 else tail
                src = uniq[kk % len(uniq)] if uniq else out[-1]
                out.append({**{q: v for q, v in src.items() if q not in ("math", "units", "journey", "react") and (q != "card" or not re.search(r"\d", str((src.get("card") or {}).get("text", ""))))}, "a": a, "n": m, "frLo": pos, "si": i, "line": "(outro) " + src.get("line", "")[:60]})
                a += m; pos += m; tail -= m; kk += 1
    slug = f"{script.get('id', '')}-{script.get('slug', '')}"
    co = script.get("company", "")
    bg, fg = BRAND_COLORS.get(co.lower(), ("#241726", "#ffffff"))
    brand = {"name": co, "bg": script.get("brand_color", bg), "fg": script.get("brand_text_color", fg)} if co and script.get("format") not in ("famous", "live") else None
    sport = next((sc["visual"].get("set") for _, sc in scenes if sc["visual"].get("set") in ("court", "pitch")), "")
    hero = outfit(script.get("hero"), script.get("slug", ""), sport, script.get("name_card", ""), script)
    if hq:   # Dec 3 round 3: the hero wears the company colours (shirt = accent, trim = dark) with the name as plain text on the chest
        hero = {**hero, "jacket": hq["colors"]["accent"], "trim": hq["colors"]["dark"], "pants": hq["colors"]["dark"], "chest": chest_text(hq["text"])}
    plan = {"slug": slug, "fps": FPS, "total": a, "scenes": out, "brand": brand, "hero": hero,
            "seed": int(re.sub(r"\D", "", str(script.get("id", "1"))) or 1)}
    if build:
        plan["build"] = True
    if live:
        plan["live"] = True
        plan["live_field"] = home["field"]
        plan["live_zones"] = room_kits.live_zones(script, home["field"], home["theme"], skin=hero.get("skin"), sport=zone_sport(script, hero))      # Dec 9: his place track (3-4 zones of his world); ah_build / live_place_track moves each line to the zone it talks about
        if live_rep:
            plan["live_rep"] = live_rep       # the same brand's room again right after itself: ah_build swaps the camera side
    if script.get("format") == "pov":
        plan["pov"] = str(script.get("pov") or "")[:60]     # the opening pill text ("POV: you tap your card for coffee")
    return plan


# ---- afterhour look (Nov 16): the same per-sentence plan as real-3D shots for the AhShort composition ----
AH_SET = {"buildroom": "buildroom", "throne": "throne", "office": "office", "servers": "lab", "garage": "garage", "stall": "stall", "mine": "field",
          "court": "court", "pitch": "pitch", "diamond": "diamond", "gridiron": "gridiron", "tennis": "tennis", "golf": "golf", "pool": "pool", "gym": "gym", "studio": "studio", "farm": "farm", "store": "store", "stage": "stage", "space": "space", "street": "street", "bridge": "street",
          "quay": "beach", "road": "track",
          # Dec 2: kit-built places (kits.ts) and their aliases
          "port": "port", "harbor": "port", "harbour": "port", "dock": "port", "station": "station", "train": "station", "railway": "station",
          "arcade": "arcade", "themepark": "themepark", "theme_park": "themepark", "coaster": "themepark", "suburb": "suburb", "suburbs": "suburb", "oldtown": "oldtown", "old_town": "oldtown", "piazza": "oldtown", "castle": "throne", "palace": "throne"}
AH_EXPR = {"happy": "smile", "laugh": "laugh", "shock": "shock", "nervous": "shock", "proud": "smug", "stern": "angry",
           "scheme": "smug", "relief": "smile", "dazed": "sad", "sad": "sad", "calm": "neutral", "excited": "grin"}
AH_POSE = {"cheer": "cheer", "walk": "walk", "run": "walk", "work": "point", "interact": "point", "wave": "wave", "idle": "stand"}
AH_THING = {"shoe": "shoe", "springshoe": "springshoe", "sneakerbus": "bus", "bus": "bus", "robot": "robot", "chip": "chip", "drone": "drone",
            "satellite": "satellite", "ring": "ring", "crown": "crown", "tv": "tv", "books": "books", "letter": "letter", "medal": "medal",
            "idea": "lightbulb", "factory": "factory", "stadium": "stadium", "plant": "factory", "car": "car", "truck": "truck",
            "trophy": "trophy", "cash": "cashstack", "boxes": "box", "check": "letter", "rocket": "rocket", "ball": "basketball", "mic": "mic",
            "laptop": "laptop", "burger": "burger", "controller": "controller", "ereader": "phone", "snack": "burger", "poster": "newspaper", "horse": "horse", "baseball": "baseball", "guitar": "guitar", "rollercoaster": "rollercoaster",
            "noodlecup": "noodlecup", "legobrick": "legobrick", "eiffeltower": "eiffeltower", "giantshovel": "giantshovel", "icepop": "icepop"}
def _ts_union(path: str, typ: str) -> set:
    """the names a TS union type lists (SetName / ThingName), so a script may ask for any set or object directly"""
    try:
        src = (Path(__file__).resolve().parent.parent / path).read_text(encoding="utf-8")
        m = re.search(r"export type " + typ + r" =(.*?);", src, re.S)
        return set(re.findall(r'"([a-z0-9_]+)"', m.group(1))) if m else set()
    except OSError:
        return set()


AH_ALL_SETS = _ts_union("toon/src/videos/afterhour/sets.ts", "SetName")        # Nov 18: a toon "place" may name any 3D set
AH_ALL_THINGS = _ts_union("toon/src/videos/afterhour/things3d.ts", "ThingName")  # and "things" any 3D object
def _lib_model_names() -> set:
    """Nov 18: every CC0 library model (index*.json) may be named in a script's `things` too, e.g. "fort_fence" """
    out: set = set()
    d = Path(__file__).resolve().parent.parent / "toon" / "public" / "models"
    for f in [d / "index.json", *sorted(d.glob("index.*.json"))]:
        try:
            out |= set(json.loads(f.read_text(encoding="utf8")))
        except Exception:
            pass
    return out


AH_ALL_THINGS = AH_ALL_THINGS | _lib_model_names()
AH_LANDMARK = {"fountain", "dome"}
AH_BIG = {"car", "truck", "bus", "rocket", "factory", "stadium", "plane", "yacht", "house", "dome", "giantshovel", "fountain"}
AH_CROWD = [{"body": c, "hat": "hair", "hair": h, "skin": sk} for c, h, sk in (("#e86a6a", "#3a2a20", "#e8bf94"), ("#5ad0d8", "#8a5a2a", "#84492a"), ("#8bc34a", "#1a1a1a", "#f3cfbf"),
            ("#b48ae0", "#3a2a20", "#c28a46"), ("#f2a33a", "#5a3b2a", "#32180e"), ("#4a7bd0", "#1a1a1a", "#a8683a"))]   # Nov 26: palette tones, no white heads


_AH_MODELS: dict | None = None
_AH_STOP = {"fires", "sign", "signs", "signed", "signing", "deal", "deals", "the", "a", "an", "and", "or", "of", "to", "in", "on", "it", "is", "was", "he", "she", "they", "his", "her", "this", "that", "with", "for", "at", "by", "as", "be", "so", "but",
           # Nov 18 (overnight scene pass): words that mean something else in a story line ("fans" -> ceiling fan, "can" -> tin can,
           # "cold" -> fridge, "Mickey Mouse" -> computer mouse, "defense", "steps", "stack", "power" ...), and no weapons ever
           "woods", "console", "consoles", "can", "cold", "fan", "fans", "trash", "waste", "mouse", "bar", "base", "bay", "bend", "catch", "chest", "chop", "counter",
           "deck", "direction", "display", "fair", "frame", "hole", "hooks", "light", "loot", "pad", "peel", "pot", "power", "present",
           "ride", "round", "seat", "shed", "signal", "stack", "steps", "storage", "tank", "tube", "wall", "wheel", "wings", "trading",
           "finance", "business", "corporate", "commercial", "retail", "healthy", "compact", "emergency", "defense", "entrance",
           "outdoor", "reading", "cooling", "module", "portal", "booster", "logistics", "drawer", "drawers", "remains", "skeleton",
           "pistol", "rifle", "gunturret", "twinguns", "lasergun", "raygun", "cannon", "knife", "hatchet", "arrest"}


def ah_models() -> dict:
    """word -> model name from toon/public/models/index.json (names first, then tags; first name alphabetically wins)"""
    global _AH_MODELS
    if _AH_MODELS is None:
        _AH_MODELS = {}
        d = Path(__file__).resolve().parent.parent / "toon" / "public" / "models"
        idx = {}
        for f in [d / "index.json", *sorted(d.glob("index.*.json"))]:     # index.json + any per-pack index.<pack>.json
            try:
                idx.update(json.loads(f.read_text(encoding="utf8")))
            except Exception:
                pass
        for nm in sorted(idx):                       # names: "vending_machine" is matched by its last word too ("machine" would
            _AH_MODELS.setdefault(nm.replace("_", ""), nm)   # be too vague, so only the full name, spaces removed, and the name itself)
            _AH_MODELS.setdefault(nm, nm)
        for nm in sorted(idx):
            for t in idx[nm].get("tags", []):
                _AH_MODELS.setdefault(t.lower().replace(" ", ""), nm)
    return _AH_MODELS


AH_CODE_WORDS = [("tumbler", r"\btumblers?\b|\bquenchers?\b"),
                 ("puzzlecube", r"\brubik'?s? cubes?\b|\bpuzzle cubes?\b|\bmagic cubes?\b"),
                 ("slinky", r"\bslinkys?\b|\bspring toys?\b|\bcoil springs?\b"),
                 ("watergun", r"\bwater (?:guns?|blasters?)\b|\bsuper soakers?\b|\bsoakers?\b"),
                 ("slingshot", r"\bslingshots?\b|\bcatapults?\b"),
                 ("angrybird", r"\bangry birds?\b"),
                 ("greenpig", r"\bgreen pigs?\b"),
                 ("hockeystick", r"\bhockey sticks?\b"),
                 ("puck", r"\bpucks?\b"),
                 ("giantshovel", r"\b(?:giant|huge|enormous|house-tall|massive) shovels?\b|\bshovels? (?:as tall as|taller than|the size of) (?:a|the) (?:house|building)"),
                 ("icepop", r"\bice[- ]?pops?\b|\bpopsicles?\b|\bpaletas?\b"),
                 ("eiffeltower", r"\beiffel\b"),
                 ("legobrick", r"\blegos?\b|\b(?:toy|lego|plastic) bricks?\b"),
                 ("noodlecup", r"\bcup noodles?\b|\binstant noodles?\b|\bnoodles?\b|\bramen\b"),
                 ("guitar", r"\bguitars?\b|\bguitarists?\b"),
                 ("rollercoaster", r"\broller ?coasters?\b|\bamusement parks?\b|\btheme parks?\b"),
                 ("horse", r"\bhorses?\b|\bhorse racing\b|\bjockeys?\b|\bracehorses?\b|\bthoroughbreds?\b"),
                 ("baseball", r"\bbaseballs?\b|\bfastballs?\b|\bcurveballs?\b|\bsliders?\b(?=.*\b(?:pitch\w*|baseball)\b)"),
                 ("console", r"\bconsoles?\b|\bplaystations?\b|\bswitch 2\b|\bxbox\b"),
                 ("golfball", r"\bgolf ?balls?\b"),
                 ("golfclub", r"\bgolf clubs?\b|\bputters?\b|\bclubs?\b(?=.*\bgolf)|\bgolf\b.*\b(?:clubs?|drivers?)\b"),
                 ("fountain", r"\bfountains?\b|\btrevi\b")]


def ah_words_to_models(text: str) -> list:
    """model names for the words (and two-word runs like "vending machine") of a sentence, in order, plurals ok"""
    m, out = ah_models(), []
    low = text.lower()
    for nm, rx in AH_CODE_WORDS:        # Nov 21: words that name a code-built object (console, golf ball, golf club) come first
        if re.search(rx, low) and nm not in out:
            out.append(nm)
    ws = [w for w in re.findall(r"[a-z]+", low)]
    def look(w: str):
        if w in _AH_STOP:                 # the word itself is stopped, so its stem is too ("woods" (Tiger Woods) is not a log)
            return None
        for c in (w, w[:-1] if w.endswith("s") else "", w[:-2] if w.endswith("es") else "", w[:-3] + "y" if w.endswith("ies") else ""):
            if c and c in m and c not in _AH_STOP:
                return m[c]
    for i, w in enumerate(ws):
        hit = (i + 1 < len(ws) and look(w + ws[i + 1])) or look(w)
        if hit and hit not in out:
            out.append(hit)
    return out


AH_SKIN_TONES = {"light": "#f1c9a0", "medium": "#c68a5a", "tan": "#d09a6a", "brown": "#94603a", "dark": "#5f3d29"}


def ah_look(o: dict) -> dict:
    """our Outfit dict -> the afterhour Look (white round heads for everyone, like the reference)"""
    hat = o.get("hat")
    lk = {"body": o.get("jacket", "#1b1b22"), "legs": o.get("pants", "#141418")}
    if hat in ("crown", "hardhat", "fedora", "cap"):
        lk.update(hat=hat, hatColor=o.get("cap") or "#f2c230", **({"hatText": o["chest"]} if hat == "hardhat" and o.get("chest") else {}))
    elif hat == "hair":
        lk.update(hat="hair", hair=o.get("hair", "#2a1d16"))
    if o.get("glasses"):
        lk["glasses"] = "shades" if o.get("hat") == "crown" else "round"
    if o.get("beard"):   # Nov 17 (Sam on Shaq: "doesn't really look like him"): his goatee
        lk.update(beard=o["beard"], beardCol=o.get("beardCol", "#2a1d16"))
    sk = (o.get("skin") or "").lower()               # Nov 17 (Sam: "Shaq should be black"): the hero's skin tone
    sk = AH_SKIN_TONES.get(sk.lstrip("#"), sk)      # names (light/medium/tan/brown/dark) or hex
    if sk.startswith("#"):   # Nov 26: realistic tones; an unset skin stays unset (the renderer picks a stable varied tone), "light" is a real light tone
        lk["skin"] = "#f1c9a0" if sk in ("#f5c9a0", "#ffd19f") else sk
    if o.get("num"):
        lk["text"] = str(o["num"])
    elif o.get("chest") and hat != "hardhat":
        lk["text"] = chest_text(o["chest"])
    h = float(o.get("height") or 1)
    if abs(h - 1) > 0.03:
        lk["height"] = round(max(0.85, min(1.35, h)), 2)
    if o.get("kit") in ("baseball", "football"):       # Dec 1: a sleeved team shirt + long pants (baseball) / shoulder pads (football), not a basketball tank
        lk.update(outfit=o["kit"], trim=o.get("trim", "#ffffff"))
    elif o.get("kit") in ("bball", "soccer"):            # athletes in a sleeveless jersey with their number, not a jacket
        lk.update(outfit="jersey", trim=o.get("trim", "#ffffff"))
    elif o.get("leather"):
        lk.update(outfit="leather", body="#141414")
    return lk


# ---- Nov 17 (Ninja review: a streamer on a soccer pitch, Drake / LeBron / his mom named but never shown, a clock on
# "followers", an outro of repeats): who the Short is about, who a sentence names, and "no two shots look alike" ----
AH_SPORT_SETS = ("court", "pitch", "diamond", "gridiron", "tennis", "golf", "pool", "rink", "ring", "track")
# Nov 18: a baseball line stands on the baseball field (diamond), not a purple park
AH_BASEBALL_RX = re.compile(r"\b(?:baseball|mlb|major leagues?|the majors|ballparks?|home runs?|homers?|grand slams?|pitchers?|fastballs?|curveballs?|strikeouts?|"
                            r"innings?|shortstops?|outfield\w*|dugouts?|batters?|world series|yankees|dodgers|mets|red sox|cubs|braves|astros|padres|phillies|"
                            r"blue jays|orioles|white sox|nationals|mariners|brewers|rockies|marlins|diamondbacks|first base|home plate)\b", re.I)
# Nov 18: American football lines stand on the gridiron, tennis lines on the tennis court. Soccer / Premier League / World Cup / FIFA lines stay on the pitch.
AH_SOCCER_RX = re.compile(r"\b(?:soccer|premier league|world cup|fifa|uefa|champions league|la liga|bundesliga|serie a|mls|striker|midfielder|goalkeeper|penalty kicks?|"
                          r"messi|ronaldo|mbappe|neymar|haaland|beckham|real madrid|barcelona|manchester|liverpool|chelsea|arsenal)\b", re.I)
AH_GRID_STRONG_RX = re.compile(r"\b(?:nfl|n\.f\.l\.?|quarterbacks?|touchdowns?|super bowl|linebackers?|wide receivers?|running backs?|tight ends?|end zone|gridiron|american football|"
                               r"pro bowl|hail mary|field goals?|offensive lines?|cornerbacks?|punters?|kickoffs?)\b", re.I)
AH_GRID_WEAK_RX = re.compile(r"\bfootball (?:teams?|players?|fields?|games?|coach\w*|season|stars?|careers?|scholarships?|stadiums?|leagues?)\b|\b(?:college|high school|pro|play(?:ed|ing)?|cut from|made) football\b", re.I)
AH_TENNIS_NAMES = ("serena", "federer", "djokovic", "nadal", "alcaraz", "sinner", "osaka", "sharapova", "gauff", "sabalenka", "venus", "agassi", "sampras", "murray", "swiatek")
AH_TENNIS_STRONG_RX = re.compile(r"\b(?:tennis|open era|wimbledon|us open|australian open|french open|roland garros|atp|wta|rackets?|racquets?|forehands?|backhands?|match point|double faults?)\b", re.I)
def chest_text(t) -> str:
    """Dec 4 (Chipotle: the shirt read "CHIPOT"): shirt text is WHOLE or absent. The texture shrinks to fit, so any name up to 12 characters is shown in full; a longer one is dropped."""
    t = str(t or "").upper().strip()
    return t if 0 < len(t) <= 12 else ""


AH_TENNIS_WEAK_RX = re.compile(r"\b(?:grand slams?|serves?|served|serving|aces?)\b(?! (?:the |our |his |her )?(?:customers?|food|burgers?|coffee|drinks?|meals?|tables?|guests?|clients?|users?|ads?|ad\b))", re.I)


# Nov 21: golf lines stand on the golf course (golf, golfer, the Masters, putt, fairway, PGA, tee off, birdie, hole in one)
AH_GOLF_RX = re.compile(r"\b(?:golf\w*|the masters|masters (?:tournament|champion\w*)|putt\w*|fairways?|pga|tee(?:s|d|ing)? off|birdies?|bogeys?|holes? in one|tiger woods|caddies|caddie|putting greens?|golf courses?)\b", re.I)


# Nov 21: an empty swimming pool used as a practice court. "pool" alone counts, but not carpool / pool of money / prize pool / pool table
AH_POOL_RX = re.compile(r"\bswimming pools?\b|\b(?:empty|drained|dry|disused|abandoned|backyard|hotel|public|old) pools?\b|(?<![\w-])(?<!prize )(?<!talent )(?<!gene )(?<!money )(?<!betting )(?<!car)(?<!liquidity )(?<!the )pools?\b(?! (?:of|table|hall|party|money|funds?|cash|cue|shark)\b)|\bthe pool\b(?! (?:of|table|hall|money|funds?|cash)\b)", re.I)


def ah_sport_set(txt: str, ctx: dict | None = None) -> str | None:
    """the American football / tennis / golf set a line belongs on (None: not a gridiron / tennis line). Soccer lines are never taken."""
    ctx = ctx or {}
    if AH_POOL_RX.search(txt):
        return "pool"
    if AH_GOLF_RX.search(txt):
        return "golf"
    if AH_TENNIS_STRONG_RX.search(txt) or (ctx.get("tennis") and AH_TENNIS_WEAK_RX.search(txt)):
        return "tennis"
    if AH_SOCCER_RX.search(txt) or ctx.get("soccer") and not AH_GRID_STRONG_RX.search(txt):
        return None
    if AH_GRID_STRONG_RX.search(txt) or AH_GRID_WEAK_RX.search(txt):
        return "gridiron"
    return None
# Nov 18: farm lines (barn, tractor, crops) stand on the farm; grocery / cashier lines in the grocery store
AH_FARM_STRONG_RX = re.compile(r"\b(?:farms?|farmers?|farming|farmland|barns?|crops?|harvest\w*|ranch\w*|vineyards?|grow(?:s|ing)? (?:grapes|corn|wheat|crops))\b", re.I)
AH_FARM_RX = re.compile(AH_FARM_STRONG_RX.pattern + r"|\btractors?\b", re.I)
AH_STORE_RX = re.compile(r"\b(?:grocer(?:y|ies)|supermarkets?|store clerks?|baggers?|cashiers?|check-?outs?|checkout counters?)\b", re.I)
# Nov 29 everyday acts: "Stores like Walmart...", shop, the mall, shelves lines also stand in the (brand-free) store set, never the car showroom
AH_SHOP_RX = re.compile(r"\b(?:stores?|shops?|shopping|shoppers?|malls?|retail\w*|shelves|aisles?|registers?)\b", re.I)
AH_SHOP_NEG_RX = re.compile(r"\b(?:app stores?|play stores?|online stores?|web ?stores?|data stores?|store of value|apple store|stores? (?:data|files|energy|memor\w*))\b", re.I)


# Nov 21: factory floor and mountain / mine sets (164 Nvidia shovels). "mine" alone is a pronoun, so only mine phrases count
AH_FACTORY_RX = re.compile(r"\b(?:factor(?:y|ies)|assembly lines?|conveyor belts?|production lines?|robot arms?|manufactur\w+)\b", re.I)
# Nov 28: restaurant kitchen set (186 Gordon Ramsay): chef / cooking / kitchen / Michelin lines stand in the kitchen
AH_KITCHEN_RX = re.compile(r"\b(?:kitchens?|chefs?|cook(?:s|ed|ing)?|cooks'?|michelin|line cooks?|sous[- ]chefs?|frying pans?|stoves?|restaurant kitchens?)\b", re.I)
AH_MOUNTAIN_RX = re.compile(r"\b(?:mountains?|(?:gold|coal|silver|copper|salt|diamond) mines?|the mines?|mine (?:shafts?|carts?|entrances?)|mining|(?<!bitcoin )(?<!crypto )(?<!coin )miners?|gold rush|gold veins?)\b", re.I)


# Nov 21: ice hockey lines stand on the rink set
AH_RINK_RX = re.compile(r"\b(?:hockey|nhl|rinks?|pucks?|stanley cups?|oilers|goalies?|slap ?shots?|on the ice|ice rinks?|power plays?|hat tricks?)\b", re.I)


def ah_scene_set(txt: str) -> str | None:
    """rink / factory / kitchen / mountain: the place a factory-floor or mine line stands in (None: neither)"""
    if AH_RINK_RX.search(txt):
        return "rink"
    if AH_FACTORY_RX.search(txt):
        return "factory"
    if AH_KITCHEN_RX.search(txt):
        return "kitchen"
    if AH_MOUNTAIN_RX.search(txt):
        return "mountain"
    return None


# Dec 1 world look round 1: a line about a city / street / neighbourhood / business stands in the real 3D town (toon/src/videos/afterhour/town.ts),
# by day or (night / neon / club words) as the neon street; the planner almost never picked it before
AH_CITY_RX = re.compile(r"\b(?:streets?|city|cities|downtown|town|towns|neighbou?rhoods?|main street|avenues?|businesses|business owners?|local shops?|sidewalks?|storefronts?|landlords?|rent|customers?|small business|open(?:ed)? (?:a|his|her|their) (?:shop|store|bar|cafe|restaurant|business))\b", re.I)
AH_NIGHT_RX = re.compile(r"\b(?:night|nights|neon|club|clubs|bars?|midnight|tonight|late|dark|after dark)\b", re.I)


# Dec 2 (Sam): places built from the Kenney kits (toon/src/videos/afterhour/kits.ts): a line that names one stands in that real 3D place
AH_KIT_PLACES = [
    ("themepark", re.compile(r"\b(?:theme parks?|amusement parks?|roller ?coasters?|disney ?(?:land|world)|six flags|ferris wheels?|water parks?|fun ?fairs?)\b", re.I)),
    ("arcade", re.compile(r"\b(?:arcades?|claw machines?|pinball|skee-?ball|prize tickets?|arcade cabinets?)\b", re.I)),
    ("port", re.compile(r"\b(?:(?<!air)ports? of|(?:sea|shipping|container|cargo) ?ports?|harbou?rs?|the docks\b|at the dock\b|shipyards?|shipping containers?|cargo ships?|container ships?|ferr(?:y|ies)|tugboats?)\b", re.I)),
    ("station", re.compile(r"\b(?:train stations?|railway(?: stations?)?(?! of)|railroads?\b(?! of)|subway (?:stations?|platforms?|trains?)|metro stations?|bullet trains?|freight trains?|steam trains?|(?:on|off|the|a) trains?(?! (?:hard|daily|every|tracks? of))|train (?:tracks?\b(?! of)|rides?|tickets?|platforms?))\b", re.I)),
    ("throne", re.compile(r"\b(?:castles?|royal palaces?|the palace\b(?!\s(?-i:[A-Z]))|medieval|throne rooms?|royal courts?)\b", re.I)),
    ("oldtown", re.compile(r"\b(?:rome|italy|prague|trevi|colosseum|piazzas?|town squares?|old towns?(?! road)|cobble-?stones?|cobbled (?:streets?|roads?|lanes?|alleys?)|venice(?! beach)|athens(?!,? (?:georgia|ga|ohio|alabama|tennessee|texas)\b)"
                           r"|roman (?:empire|emperors?|ruins?|forum|republic|legions?|gladiators?|holiday|piazzas?|streets?)|italian (?:piazzas?|towns?|streets?|cit(?:y|ies)|villages?)|paris (?:streets?|caf[eé]s?)|streets of paris"
                           r"|(?:in|to|visit(?:s|ed|ing)?|streets of|city of|from) florence(?! (?:nightingale|pugh|welch|griffith|henderson|foster)))\b", re.I)),
    ("suburb", re.compile(r"\b(?:suburbs?|suburban|front (?:yards?|lawns?|porch(?:es)?)|backyards?|driveways?|cul-de-sacs?|picket fences?|(?:bought|buys|buy) (?:a|his|her|their|your) (?:first |new |dream )?(?:house|home)\b(?! (?:loans?|runs?|equity|insurance|depot|alone))|neighbou?rs?'? (?:houses?|yards?))\b", re.I)),
]


def ah_kit_place(txt: str) -> str | None:
    """the kit-built place (theme park, arcade, port, station, castle, suburb, old town) a line names (None: none)"""
    for st, rx in AH_KIT_PLACES:
        if rx.search(txt):
            return st
    return None


def ah_place_set(txt: str, light: str = "day") -> str | None:
    """the farm / grocery store / town set a line's words name (None: none)"""
    kit = ah_kit_place(txt)
    if kit and kit != "throne":    # castle lines go through the throne rule below (it is excluded from moves away from space/stage/throne)
        return kit
    if AH_STORE_RX.search(txt) or (AH_SHOP_RX.search(txt) and not AH_SHOP_NEG_RX.search(txt)):   # Nov 29 everyday acts
        return "store"
    if AH_FARM_RX.search(txt):
        return "farm"
    if AH_CITY_RX.search(txt):
        return "street" if (AH_NIGHT_RX.search(txt) or light != "day") else "town"
    if kit == "throne":
        return "throne"
    return None
# Nov 18: a gym line stands in the gym, an animation / film studio line in the animation studio (a RECORDING / music studio stays on the stage)
AH_GYM_RX = re.compile(r"\b(?:gyms?|training (?:centre|center)s?|weight rooms?|workouts?|work(?:s|ed)? out|weightlifting|bodybuild\w*|fitness (?:centre|center|club)s?|treadmills?)\b", re.I)
AH_STUDIO_RX = re.compile(r"\b(?:animation|animated|cartoons?|animators?|film studios?|movie studios?)\b|(?<!recording )(?<!music )(?<!podcast )(?<!sound )(?<!radio )(?<!photo )(?<!dance )(?<!yoga )(?<!tv )(?<!television )\bstudios?\b(?! album)", re.I)


def ah_room_set(txt: str) -> str | None:
    """gym / studio: the room a training or animation-studio line belongs in (None: neither)."""
    if AH_STUDIO_RX.search(txt) and not re.search(r"\b(?:recording|music|podcast) studios?\b", txt, re.I):
        return "studio"
    if AH_GYM_RX.search(txt):
        return "gym"
    return None


AH_SCRIPT_SET = {"gaming": "office", "office": "office", "studio": "stage", "stage": "stage", "store": "stall", "warehouse": "garage",
                 "launch": "space", "city": "street"}
AH_GAMER_GROUP = ["office", "lab", "garage", "stage"]
AH_ROOM_GROUP = ["office", "boardroom", "lab"]
AH_MONTHS = "january|february|march|april|may|june|july|august|september|october|november|december"
AH_TIME_RX = re.compile(r"\b(?:1[5-9]|20)\d\d\b|\b\d{1,2}(?::\d\d)?\s?(?:a\.?m\.?|p\.?m\.?)|o'clock|\bmidnight\b|\bnoon\b|"
                        r"\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|twelve|twenty|thirty|a few|several|many)\s+(?:seconds?|minutes?|hours?|days?|weeks?|months?|years?|decades?)\b|"
                        r"\b(?:" + AH_MONTHS + r")\b|\byears? (?:ago|later|earlier)\b|\bovernight\b|\bdeadline\b|\bcountdown\b|\bby (?:friday|monday|tuesday|wednesday|thursday|saturday|sunday)\b", re.I)
AH_TIME_THINGS = {"clock", "alarmclock", "stopwatch", "hourglass", "calendar", "watch", "wristwatch", "timer"}
# capitalised words that are never a person (brands, games, teams, places, calendar words)
AH_NOT_PERSON = set("""converse puma reebok under armour jordan_brand coca cola pepsi nvidia openai spotify disney walmart target costco chipotle visa robinhood delta marriott duolingo uber january february march april may june july august september october november december monday tuesday wednesday thursday
friday saturday sunday fortnite apex legends twitch youtube tiktok instagram google nike adidas netflix amazon apple tesla microsoft meta
facebook xbox playstation nintendo roblox minecraft valorant league warzone call duty five guys mcdonald mcdonalds starbucks uber lyft
lakers bulls warriors celtics heat knicks spurs nets magic suns clippers cavaliers cavs mavericks rockets nba nfl mlb fifa uefa ufc wnba
olympics olympic world cup super bowl finals real madrid barcelona united city chelsea arsenal liverpool psg bayern juventus milan
america american usa us uk canada france brazil china japan korea europe asia africa london paris new york los angeles miami chicago texas
california orlando boston ai ceo cfo ipo wikipedia internet monster energy red bull coca cola pepsi disney spotify hbo hulu espn tnt
christmas thanksgiving easter god""".split())
AH_PERSON_CTX = re.compile(r"(?:\bwith|\bagainst|\bvs\.?|\bversus|\balongside|\bnamed|\bcalled|\bmet|\bmeets|\bbeat|\bbeats|\bbeating|\bfacing|\bfaced|\bthan|\bbehind|\bsigns?|\bsigned|\bhires?|\bhired|\bfires?|\bfired)\s+$")
# people the voice names that everyone knows: (number, body, trim) for athletes; plain tones for the rest
AH_PEOPLE_ATH = {"lebron": ("23", "#fdb927", "#552583", "#7a4a30"), "jordan": ("23", "#ce1141", "#111111", "#6b4428"), "kobe": ("24", "#fdb927", "#552583", "#8a5a3c"),
                 "curry": ("30", "#1d428a", "#ffc72c", "#a8744a"), "shaq": ("34", "#552583", "#fdb927", "#5a3825"), "shaquille": ("34", "#552583", "#fdb927", "#5a3825"),
                 "durant": ("35", "#1d1160", "#e56020", "#8a5a3c"), "giannis": ("34", "#00471b", "#eee1c6", "#6b4428"), "wembanyama": ("1", "#222222", "#c4ced4", "#6b4428"),
                 "wemby": ("1", "#222222", "#c4ced4", "#6b4428"), "messi": ("10", "#75aadb", "#ffffff", "#e3b184"), "ronaldo": ("7", "#c8102e", "#ffffff", "#e3b184"),
                 "mbappe": ("10", "#1a2a6c", "#ffffff", "#6b4428"), "mbappé": ("10", "#1a2a6c", "#ffffff", "#6b4428"), "neymar": ("10", "#f7d117", "#1a8a3a", "#c68a5a"),
                 "haaland": ("9", "#6cabdd", "#ffffff", "#f6d7c3"), "mahomes": ("15", "#e31837", "#ffb81c", "#a8744a"), "brady": ("12", "#d50a0a", "#ffffff", "#e8b890"),
                 "ohtani": ("17", "#005a9c", "#ffffff", "#e0ac7e"), "bolt": ("9", "#2a8f3a", "#f7d117", "#6b4428"), "doncic": ("77", "#00538c", "#ffffff", "#e8b890"),
                 "tatum": ("0", "#007a33", "#ffffff", "#8a5a3c"), "salah": ("11", "#c8102e", "#ffffff", "#b97d4f"), "yamal": ("19", "#a50044", "#004d98", "#b97d4f")}
AH_PEOPLE_PLAIN = {"drake": ("#2a2a36", "#1a1a1a", "#a8744a"), "rihanna": ("#7a2a4a", "#2a1a1a", "#8a5a3c"), "beyonce": ("#c9a227", "#2a1a1a", "#a8744a"),
                   "beyoncé": ("#c9a227", "#2a1a1a", "#a8744a"), "kanye": ("#3a3a3a", "#1a1a1a", "#a8744a"), "eminem": ("#555555", "#d8c27a", "#f6d7c3"),
                   "snoop": ("#4a6aa8", "#1a1a1a", "#6b4428"), "bieber": ("#7a7a8a", "#6a4a2a", "#f6d7c3"), "swift": ("#e8d8a8", "#c9a227", "#f6d7c3"),
                   "bezos": ("#2a3a4a", "#4a4a4a", "#e8b890"), "musk": ("#1a1a24", "#2a1a1a", "#f1c9a0"), "zuckerberg": ("#6a6a72", "#4a2f1c", "#f1c9a0"),
                   "obama": ("#1f2f4f", "#6a6a6a", "#8a5a3c"), "trump": ("#1f2f4f", "#d8b84a", "#e8b890"), "oprah": ("#8a3a5a", "#1a1a1a", "#6b4428"),
                   "mrbeast": ("#2a8fd8", "#2a1a10", "#e8b890"), "pewdiepie": ("#c43a3a", "#d8b84a", "#f6d7c3"), "shroud": ("#3a4a3a", "#2a2a2a", "#e8b890"),
                   "tfue": ("#1a1a24", "#2a1a10", "#e8b890"), "faker": ("#7a1a1a", "#1a1a1a", "#e0ac7e"), "serena": ("#f4f4f4", "#1a1a1a", "#6b4428"), "clark": ("#fdb927", "#1a1a1a", "#f1c9a0")}
# "his mom", "a coach", "the boss": (body, hair, chest text, expression) so the viewer sees the relation
AH_REL = {"mom": ("#d96a8a", "#4a2f1c", "", "smile"), "mother": ("#d96a8a", "#4a2f1c", "", "smile"), "mum": ("#d96a8a", "#4a2f1c", "", "smile"),
          "mama": ("#d96a8a", "#4a2f1c", "", "smile"), "grandma": ("#b48ae0", "#c8c8c8", "", "smile"), "grandmother": ("#b48ae0", "#c8c8c8", "", "smile"),
          "dad": ("#6b7a8f", "#8a8a8a", "", "smile"), "father": ("#6b7a8f", "#8a8a8a", "", "smile"), "grandpa": ("#6a8a6a", "#d8d8d8", "", "smile"),
          "brother": ("#2a8f6a", "#3a2a1c", "", "grin"), "sister": ("#e0a030", "#3a2a1c", "", "grin"), "wife": ("#c0533a", "#2a1a10", "", "smile"),
          "husband": ("#3a4a8a", "#2a1a10", "", "smile"), "girlfriend": ("#c0533a", "#2a1a10", "", "smile"), "boyfriend": ("#3a4a8a", "#2a1a10", "", "smile"),
          "son": ("#4a8ad8", "#3a2a1c", "", "grin"), "daughter": ("#e86a9a", "#3a2a1c", "", "grin"), "friend": ("#2a8f6a", "#5a3a20", "", "grin"),
          "coach": ("#1b3a6b", "#2a2a2a", "COACH", "neutral"), "teacher": ("#6a4a8a", "#5a5a5a", "", "neutral"),
          "boss": ("#2a2f3f", "#2a2a2a", "BOSS", "angry"), "manager": ("#2a2f3f", "#3a2a1c", "", "neutral"), "agent": ("#2a2f3f", "#3a2a1c", "", "smug"),
          "investor": ("#1f3a2f", "#4a4a4a", "", "smug"), "teammate": ("#3a6ad8", "#2a1a10", "", "grin"),
          "opponent": ("#b02a2a", "#2a1a10", "", "angry"), "referee": ("#222222", "#2a2a2a", "REF", "angry"),
          "co-founder": ("#d8a02a", "#3a2a1c", "", "smile"), "cofounder": ("#d8a02a", "#3a2a1c", "", "smile"),
          "judge": ("#222222", "#9a9a9a", "", "angry"), "doctor": ("#e8e8f0", "#2a2a2a", "", "neutral"),
          # Dec 1 world look round 3: the other person of a line (customer, rival, fan, landlord, cop ...) stands in the shot facing the hero
          "customer": ("#3a7bd5", "#3a2a1c", "", "smile"), "shopper": ("#d9803a", "#2a1a10", "", "smile"), "buyer": ("#3a7bd5", "#4a4a4a", "", "smile"),
          "fan": ("#e0343a", "#2a1a10", "", "grin"), "landlord": ("#6a4a2a", "#9a9a9a", "", "smug"), "cop": ("#1b2a5a", "#2a2a2a", "", "angry"),
          "officer": ("#1b2a5a", "#2a2a2a", "", "angry"), "clerk": ("#2a8f6a", "#3a2a1c", "", "neutral"), "cashier": ("#2a8f6a", "#3a2a1c", "", "smile"),
          "worker": ("#d98a1f", "#3a2a1c", "", "neutral"), "employee": ("#4a7bd0", "#3a2a1c", "", "neutral"), "lawyer": ("#2a2f3f", "#2a2a2a", "", "smug"),
          "neighbor": ("#8bc34a", "#5a3b2a", "", "smile"), "neighbour": ("#8bc34a", "#5a3b2a", "", "smile"), "kid": ("#f2a33a", "#3a2a1c", "", "grin"),
          "competitor": ("#b02a2a", "#2a1a10", "", "angry"), "inventor": ("#e8e8f0", "#c8c8c8", "", "smile"), "engineer": ("#4a7bd0", "#3a2a1c", "", "neutral"),
          "reporter": ("#6a4a8a", "#2a1a10", "", "neutral"), "partner": ("#d8a02a", "#3a2a1c", "", "smile"), "client": ("#1f3a2f", "#4a4a4a", "", "smug")}
AH_REL_ALT = {"friends": "friend", "investors": "investor", "teammates": "teammate", "coaches": "coach", "brothers": "brother", "sisters": "sister",
              "rival": "opponent", "doctors": "doctor", "customers": "customer", "shoppers": "shopper", "buyers": "buyer", "fans": "fan", "cops": "cop",
              "workers": "worker", "employees": "employee", "kids": "kid", "neighbors": "neighbor", "neighbours": "neighbour", "competitors": "competitor",
              "rivals": "opponent", "clients": "client", "partners": "partner", "engineers": "engineer", "inventors": "inventor", "reporters": "reporter",
              "lawyers": "lawyer", "landlords": "landlord", "police": "cop"}
AH_REL_RX = re.compile(r"\b(?:his|her|their|a|an|the|my|your|our)\s+(?:(?:old|new|young|best|first|former|own|famous|big|high school)\s+)*("
                       + "|".join(sorted((re.escape(k) for k in [*AH_REL, *AH_REL_ALT]), key=len, reverse=True))
                       + r")(?:'s)?\b(?!\s+(?:game|company|brand|app|team|product|show|league|rating|ranking|model|idea))", re.I)
AH_REL_BARE_RX = re.compile(r"\b(customers|shoppers|buyers|fans|workers|employees|kids|neighbou?rs|competitors|rivals|clients|cops|landlords?|lawyers|reporters)\b", re.I)
AH_PAL = ["#e86a6a", "#5ad0d8", "#8bc34a", "#b48ae0", "#f2a33a", "#4a7bd0", "#d96ab8", "#6ad89a"]
AH_VIEWS = ["ms", "face", "cu", "low", "ws", "wide"]
AH_NO_LOW = {"stage", "throne", "ring"}   # raised floors: the low camera ends up inside them
AH_SKIP_FIRST = {"i", "it", "its", "he", "she", "they", "we", "you", "the", "a", "an", "this", "that", "but", "and", "then", "now", "so", "still",
                 "just", "back", "by", "in", "at", "on", "of", "to", "for", "with", "from", "when", "while", "after", "before", "one", "two",
                 "three", "every", "each", "all", "no", "not", "if", "yes", "his", "her", "their", "our", "my", "your", "today", "later", "next",
                 "some", "many", "most", "what", "who", "why", "how", "here", "there", "even", "only", "once", "soon", "first", "last"}


AH_FOOD_RX = re.compile(r"\b(?:restaurants?|burgers?|cheeseburgers?|diners?|fast[- ]?food|eateries|franchises?|fries|pizzerias?|cafes?|food chain|drive[- ]?thru)\b", re.I)
AH_COUNT_RX = re.compile(r"\b\d[\d,]*\s+(?:\w+\s+)?(?:restaurants?|stores?|shops?|locations?|branches|outlets?|cafes?|franchises?)\b", re.I)
AH_RATIO_RX = re.compile(r"\b(?:one|1)\s+(?:in|out of)\s+(?:every\s+)?(?:ten|10|five|5|four|4|three|3|twenty|20|hundred|100)\b|\b(?:ten|10) (?:percent|per ?cent)\b|\b10\s?%", re.I)
AH_DARK_SETS = {"street", "graveyard", "field", "space", "throne"}   # night / dim rooms: two people do not read there
AH_FACE_VIEWS = ("face", "cu")                                       # close views crop cards and held things


def ah_fits_props(view: str | None, has_props: bool) -> str | None:
    """a close view (face / cu) crops a card or a held thing: use the medium shot instead"""
    return "ms" if (has_props and view in AH_FACE_VIEWS) else view


def ah_ratio_row(k: int, n: int = 10) -> list:
    """"one in every ten": ten small figures in a row, one lit up (gold, halo, bigger)"""
    hot = 2 + (k * 3) % max(1, n - 3)
    row = []
    for i in range(n):
        x = (i - (n - 1) / 2) * 0.21
        if i == hot:
            row.append({"look": {"body": "#f2b630", "legs": "#2c3550", "hat": "crown", "hatColor": "#f2b630", "halo": True}, "at": [x, 0, 1.5],
                        "pose": "cheer", "expr": "grin", "scale": 0.36})
        else:
            row.append({"look": {"body": "#8c93a6", "legs": "#2c3550", "hat": "none"}, "at": [x, 0, 1.5], "pose": "stand", "expr": "neutral", "scale": 0.27})
    return row


def ah_hero_tokens(script: dict | None, plan: dict) -> set:
    toks = set()
    for v in ((script or {}).get("name_card"), (script or {}).get("company"), (script or {}).get("hero_name")):
        toks |= {t for t in re.findall(r"[a-z0-9]+", str(v or "").lower()) if len(t) >= 3}
    for t in re.split(r"[-_ ]", str(plan.get("slug") or "").lower()):
        if len(t) >= 3 and not t.isdigit() and t not in ("famous", "plan", "whatif", "story", "best", "ever", "careers", "how", "pov"):
            toks.add(t)
    return toks


def ah_context(plan: dict) -> dict:
    """who the Short is about: the script (name card + role line) and a world: gamer / athlete / other"""
    script = None
    try:
        from . import aivideo
        script = aivideo.script_for(str(plan.get("slug") or ""))
    except Exception:  # noqa: BLE001
        script = None
    sets = {sc.get("set") for sc in plan["scenes"]} | {sc.get("visual", {}).get("set") for sc in (script or {}).get("scenes", [])}
    sub = str((script or {}).get("name_sub") or "").lower()
    gamer = bool(re.search(r"streamer|gamer|esports|twitch", sub)) or "gaming" in sets
    sportish = bool(re.search(r"player|sprinter|driver|boxer|fighter|racer|athlete|golfer|swimmer|skater|champion|quarterback|runner", sub))
    athlete = bool(sets & {"court", "pitch", "field", "diamond", "gridiron", "tennis", "golf", "pool", "rink"}) or (plan.get("hero") or {}).get("kit") in ("bball", "soccer", "baseball", "football") or (sportish and not gamer)
    alltxt = " ".join(str(sc.get("text") or sc.get("line") or "") for sc in plan["scenes"])
    role_line = " ".join(str((script or {}).get(k) or "") for k in ("name_card", "name_sub"))
    tennis = bool(AH_TENNIS_STRONG_RX.search(alltxt)) or any(t in AH_TENNIS_NAMES for t in ah_hero_tokens(script, plan))
    soccer = bool(AH_SOCCER_RX.search(alltxt)) and not AH_GRID_STRONG_RX.search(alltxt)
    # Nov 28: the hero's sport (every format, round 2): an athlete plays it in every scene that has no better picture (ah_shots)
    sport = ah_actions.detect_sport(role_line, ah_hero_tokens(script, plan), alltxt, {x for x in sets if x}, athlete, {"tennis": tennis, "soccer": soccer}) \
        if True else None
    role = None if sport else (ah_actions.detect_role(sub) if (script or {}).get("format") in ("famous", "live") else None)
    return {"script": script, "hero": ah_hero_tokens(script, plan), "gamer": gamer, "athlete": athlete, "sport": sport, "role": role,
            "tennis": bool(AH_TENNIS_STRONG_RX.search(alltxt)) or any(t in AH_TENNIS_NAMES for t in ah_hero_tokens(script, plan)), "soccer": bool(AH_SOCCER_RX.search(alltxt)) and not AH_GRID_STRONG_RX.search(alltxt),
            "famous": (script or {}).get("format") in ("famous", "live"), "company": str((script or {}).get("company") or "").lower(),
            "brand": str((plan.get("brand") or {}).get("name") or "").lower()}


def ah_person_look(key: str, rel: str | None = None) -> tuple[dict, str]:
    """(Look, expression) for a person the voice names"""
    k = key.lower()
    if rel:
        body, hair, text, expr = AH_REL[rel]
        lk = {"body": body, "legs": "#2c3550", "hat": "hair", "hair": hair}
        if text:
            lk["text"] = text
        if rel in ("investor", "agent", "manager", "boss"):
            lk["tie"] = "#c0353a"
        if rel == "teacher":
            lk["glasses"] = "round"
        if rel == "coach":
            lk.update(hat="cap", hatColor="#1b3a6b")
        return lk, expr
    toks = re.findall(r"[a-zé]+", k)
    for tok in toks:
        if tok in AH_PEOPLE_ATH:
            num, body, trim, skin = AH_PEOPLE_ATH[tok]
            return {"body": body, "legs": trim, "hat": "hair", "hair": "#1a1410", "text": num, "outfit": "jersey", "trim": trim, "skin": skin}, "grin"
    for tok in toks:
        if tok in AH_PEOPLE_PLAIN:
            body, hair, skin = AH_PEOPLE_PLAIN[tok]
            return {"body": body, "legs": "#1a1a22", "hat": "hair", "hair": hair, "skin": skin, **({"glasses": "shades"} if tok in ("drake", "kanye", "snoop") else {})}, "smug"
    h = sum(ord(c) for c in k)
    return {"body": AH_PAL[h % len(AH_PAL)], "legs": "#2c3550", "hat": "hair", "hair": ["#3a2a20", "#1a1a1a", "#8a5a2a", "#5a3b2a"][h % 4]}, "smile"


def ah_people(text: str, ctx: dict) -> list:
    """the people a sentence names (a famous name, "his mom", "a coach"), in order, as [(key, look, expr)], at most 2"""
    t = (text or "").replace("’", "'")
    cands = []                                                    # (position, key, rel)
    for m in AH_REL_RX.finditer(t):
        r = m.group(1).lower()
        cands.append((m.start(1), r, AH_REL_ALT.get(r, r)))
    for m in AH_REL_BARE_RX.finditer(t):
        r = m.group(1).lower()
        cands.append((m.start(1), r, AH_REL_ALT.get(r, r)))
    comp = {w for c in (ctx.get("company"), ctx.get("brand")) for w in re.findall(r"[a-z0-9]+", c or "") if len(w) >= 3}
    for m in re.finditer(r"\b[A-ZÉ][A-Za-zé']+(?:\s+[A-ZÉ][A-Za-zé'.]+)*", t):
        name = m.group(0)
        toks = [w.lower().strip(".'") for w in name.split()]
        known = any(w in AH_PEOPLE_ATH or w in AH_PEOPLE_PLAIN for w in toks)
        if any(w in AH_NOT_PERSON or w in comp or (w in ctx["hero"] and len(w) >= 3) for w in toks):
            continue
        if toks[0] in AH_SKIP_FIRST and not known:
            continue
        if known or (m.start() > 0 and AH_PERSON_CTX.search(t[:m.start()] + " ") and not re.search(r"\d", name)
                     and not any(ah_models().get(w) for w in toks)):
            cands.append((m.start(), name, None))
    out, seen = [], set()
    for pos, key, rel in sorted(cands):
        sig = rel or key.lower().split()[-1]
        if sig in seen:
            continue
        seen.add(sig)
        lk, ex = ah_person_look(key, rel)
        out.append((key, lk, ex))
        if len(out) >= 2:
            break
    return out


# ---- Nov 29 mention pops (Sam: "when something is mentioned it should pop up"): see toon/src/videos/afterhour/pops.ts ----
AH_POP_COLORS = {"walmart": ("#0071ce", "#ffc220"), "target": ("#cc0000", "#ffffff"), "costco": ("#e31837", "#ffffff"), "apple": ("#2b2b2e", "#ffffff"),
                 "google": ("#ffffff", "#2a6fdb"), "tesla": ("#1b1b1f", "#e31937"), "microsoft": ("#2f2f33", "#7fba00"), "spotify": ("#121212", "#1ed760"),
                 "disney": ("#16206b", "#ffffff"), "pepsi": ("#0b3d91", "#ffffff"), "coca-cola": ("#e41e2b", "#ffffff"), "instagram": ("#c13584", "#ffffff"),
                 "tiktok": ("#111111", "#25f4ee"), "twitch": ("#6441a5", "#ffffff"), "fortnite": ("#3b2a8c", "#fff200"), "minecraft": ("#3f7d20", "#ffffff")}
AH_POP_PALETTE = [("#ff5a5f", "#ffffff"), ("#2d6cdf", "#ffffff"), ("#ffc83d", "#1b1b22"), ("#18a999", "#ffffff"), ("#8e44ad", "#ffffff"), ("#ff8a3d", "#1b1b22")]
AH_POP_SKIP = set("i i'm i'll i've i'd mr mrs ms dr the a an it its he she they we you his her this that these those there here yes no ok okay today tomorrow yesterday now then but and so if when while after before".split()) \
    | set(AH_MONTHS.split("|")) | {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday", "dollars", "percent"}
AH_POP_GEN = set("""earth moon sun black white red blue green yellow orange purple pink brown gray grey gold silver major minor north south east west northern southern eastern western
    every one two three four five six seven eight nine ten big small new old most first last next second third best worst great good bad young high low top all some many few more less
    each both either another other such only just even still also well really very much part half full real true total double single final late early later again always never maybe
    people man men woman women kid kids boy girl world american americans asian european african global national public private official general former""".split())     # plain words that start a run never pop alone, but may sit inside a name ("Formula One")
AH_POP_LIST_RX = re.compile(r"((?:[\w'-]+ ){0,1}[\w'-]+)((?:, (?:[\w'-]+ )?[\w'-]+)+),? (?:and|or) ((?:[\w'-]+ )?[\w'-]+)")
AH_POP_LIST_BAD = re.compile(r"^(?:\d|.*(?:ed|ing|ly)$)")
AH_POP_LIST_STOP = set("the a an and or of to in on it is was he she they his her this that with for at by as be so but not just also then than more most some any all one two three four five six seven eight nine ten many much very too own other another each every".split())


def ah_pops(text: str, a: int, n: int, ctx: dict, thing_names: list, taken: list, own: set, first: bool = False) -> list:
    """What a sentence mentions, as pops for the renderer: [{kind sign|model, text|model, bg, fg, f}] (f = absolute frame of the word, <= 4 per shot).
    (a) library models the words name, (b) proper names / brands (capitalised, not at a sentence start; known brands even there), (c) list items.
    Skips what the shot already shows (`taken` = card / brand texts, `thing_names`), the hero, anyone drawn as a person, pronouns.
    Only sentence timing exists, so the words are spread over the sentence by position (about WPS 2.55)."""
    toks = text.replace("’", "'").split()
    if not toks:
        return []
    clean = [re.sub(r"^[^\w$]+|[^\w]+$", "", t) if not re.match(r"^(?:[A-Za-z]\.){2,}[,;:]?$", t) else t.rstrip(",;:") for t in toks]   # "N.B.A." keeps its dots
    low = [c.lower() for c in clean]
    start = [i == 0 or toks[i - 1][-1:] in ".!?" for i in range(len(toks))]
    on_screen = {w for k_, _l, _e in ah_people(text, ctx) for w in re.findall(r"[a-zé]+", str(k_).lower())}
    hero = set(ctx.get("hero") or ())
    seen = {str(x).lower() for x in taken if x}
    shown = " ".join(seen)
    cand: list = []                                                  # (prio, idx, spec)

    def add(prio, idx, spec, key):
        key = key.lower()
        if key in seen or (len(key) >= 3 and key in shown):
            return
        seen.add(key); cand.append((prio, idx, spec))

    def sign(name, idx, prio):
        bg, fg = BRAND_COLORS.get(name.lower()) or AH_POP_COLORS.get(name.lower()) or AH_POP_PALETTE[sum(map(ord, name)) % len(AH_POP_PALETTE)]
        add(prio, idx, {"kind": "sign", "text": name.upper(), "bg": bg, "fg": fg}, name)
    i = 0
    while i < len(toks):                                              # (b) proper names: runs of capitalised words
        w = clean[i]
        if not w or not w[0].isupper() or low[i] in AH_POP_SKIP or low[i] in AH_POP_GEN or w.isdigit():
            i += 1
            continue
        j = i
        while True:
            if toks[j][-1:] in ",!?;:" or (toks[j][-1:] == "." and not re.match(r"^(?:[A-Za-z]\.){2,}$", toks[j])):
                break
            if j + 1 < len(toks) and clean[j + 1] and clean[j + 1][0].isupper() and low[j + 1] not in AH_POP_SKIP:
                j += 1
            elif j + 2 < len(toks) and low[j + 1] == "of" and clean[j + 2][:1].isupper():
                j += 2
            elif j + 3 < len(toks) and low[j + 1] == "of" and low[j + 2] == "the" and clean[j + 3][:1].isupper():
                j += 3
            else:
                break
        if start[i] and j > i and not (low[i] in BRAND_COLORS or low[i] in AH_POP_COLORS):
            i += 1                                                    # a sentence-start word is never part of a name ("One N.B.A. team"), the rest may be
            continue
        words = [re.sub(r"'s$", "", c) for c in clean[i:j + 1]]
        name = " ".join(words)
        wl = [w2 for x in words for w2 in re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKD", x.lower()).encode("ascii", "ignore").decode())]   # "Jokić" -> jokic, "Gilgeous-Alexander" -> two tokens
        known = name.lower() in BRAND_COLORS or name.lower() in AH_POP_COLORS or any(x in BRAND_COLORS or x in AH_POP_COLORS for x in wl)
        if (start[i] and j == i and not known) or any(x in hero or x in on_screen for x in wl) or len(name) < 3 or len(name) > 24:
            i = j + 1
            continue
        sign(name, i, 0)
        i = j + 1
    for i, w in enumerate(low):                                       # known brands written in lower case
        if w in BRAND_COLORS or w in AH_POP_COLORS:
            sign(clean[i].capitalize(), i, 0)
    flat = " ".join(clean)
    for mt in AH_POP_LIST_RX.finditer(flat):                          # (c) "A, B and C": every item on its own word
        items = [mt.group(1)] + [x.strip(" ,") for x in mt.group(2).split(",") if x.strip()] + [mt.group(3)]
        wi = len(flat[:mt.start()].split())
        for it in items:
            ws = it.split(); wi += len(ws)
            last = ws[-1]
            if last.lower() in AH_POP_LIST_STOP or AH_POP_LIST_BAD.match(last.lower()) or len(last) < 3 or last.lower() in hero or last.lower() in on_screen:
                continue
            mdl = ah_words_to_models(last)
            if mdl and mdl[0] not in AH_BIG and mdl[0] not in thing_names and mdl[0] not in own:
                add(1, wi - 1, {"kind": "model", "model": mdl[0]}, mdl[0])
            elif last[0].isupper():
                sign(last, wi - 1, 0)
            elif len(items) >= 3:
                sign(last, wi - 1, 1)
    for i in range(len(low)):                                         # (a) things with a 3D model
        for chunk in (low[i] + (low[i + 1] if i + 1 < len(low) else ""), low[i]):
            if not chunk:
                continue
            hit = ah_words_to_models(chunk)
            if not hit:
                continue
            t3 = hit[0]
            if t3 in AH_BIG or t3 in own or t3 in thing_names or (t3 in AH_TIME_THINGS and not AH_TIME_RX.search(text)) or any(t3 in q or q in t3 for q in thing_names):
                break
            if clean[i][:1].isupper() and not start[i]:
                break                                                 # a capitalised word is a name (sign), not the object
            add(2, i, {"kind": "model", "model": t3}, t3)
            break
    cand.sort(key=lambda c: (c[0], c[1]))
    multi = {w for _p, _i, sp in cand if sp.get("text") and " " in sp["text"] for w in sp["text"].split()}
    cand = [c for c in cand if not (c[2].get("text") and " " not in c[2]["text"] and c[2]["text"] in multi)]     # "BURROW" next to "JOE BURROW"
    pick = sorted(cand[:4], key=lambda c: c[1])
    out = []
    for _p, idx, spec in pick:
        f = a + 6 + round(max(0, n - 16) * idx / max(1, len(toks)))
        out.append({**spec, "f": max(f, 56) if first else f})
    return out


def ah_sig(s: dict) -> tuple:
    return (s["set"], s.get("view"), tuple(sorted(t["name"] for t in s.get("things") or [])), (s.get("act") or {}).get("kind"),
            tuple(sorted(str(c["look"].get("body")) + str(c["look"].get("text", "")) for c in s["chars"][1:] if c.get("who"))))


def ah_dedupe(shots: list, ctx: dict) -> list:
    """No two shots look the same (same set + view + things + people). A repeat first changes the camera, then the room
    (a gaming room has an office, a lab, a garage and a stage); the outro takes the least-used room and camera."""
    seen: dict = {}
    use: dict = {}
    for s in shots:
        use[s["set"]] = use.get(s["set"], 0) + 1
    for i, s in enumerate(shots):
        outro = s.pop("_outro", False)
        if outro:
            s["_outro_f"] = True                                      # Nov 28: ah_frame must still see the outro (it lost the flag here: bystander / third framings emptied the ending)
        if s.get("act") or "cam" in s or s.get("build"):
            seen.setdefault(ah_sig(s), i)
            continue
        group = AH_GAMER_GROUP if (ctx.get("gamer") and s["set"] in AH_GAMER_GROUP) else \
            AH_ROOM_GROUP if (s["set"] in AH_ROOM_GROUP and not ctx.get("athlete")) else [s["set"]]
        views = ["wide", "ws"] if any(c.get("who") for c in s["chars"][1:]) else             ["wide", "ws"] if s.get("cards") else ["ms", "ws", "wide"] if s.get("things") else AH_VIEWS
        if outro:
            # Dec 2 (r14 201 POV): the outro took the never-used purple concert stage; stage / throne go last
            cands = sorted(((st, v) for st in group for v in views), key=lambda sv: (sv[0] in ("stage", "throne"), use.get(sv[0], 0), AH_VIEWS.index(sv[1])))
        else:
            cands = [(s["set"], v) for v in views] + [(st, v) for st in group if st != s["set"] for v in views]
        want = [(st, v) for st, v in cands if ah_sig({**s, "set": st, "view": v}) not in seen]
        prev = shots[i - 1] if i else None
        want = [c for c in want if not (prev and (prev["set"], prev.get("view")) == c)] or want
        if want and (outro or ah_sig(s) in seen):
            st, v = want[0]
            use[s["set"]] -= 1
            use[st] = use.get(st, 0) + 1
            s["set"], s["view"] = st, v
        seen.setdefault(ah_sig(s), i)
    return shots


# Nov 18 (Sam: "no picture twice in a Short"): the same set came back 4x in a long Short (131 Flagg: court x5, 085 The Rock: stage x3).
# ah_spread runs after ah_dedupe: a set already used by 2 other sentences goes to a different lit room when the line does not NAME
# the place and does not need it (hoop / ball / sport act); otherwise the repeat gets a clearly different camera (side / high / low).
AH_PLACE_WORDS = {"court": r"court|arena|hardwood|gym\b|garden", "pitch": r"pitch|stadium|field|grass|turf", "stage": r"stage|podium|ceremony|draft|award|concert|spotlight|trophy|champion",
                  "ring": r"ring|wrestl|boxing|fight", "track": r"track|race|sprint", "throne": r"throne|king|crown", "space": r"space|moon|rocket|orbit|mars",
                  "beach": r"beach|sea|ocean|island|yacht", "street": r"street|city|town|road|from [A-Z]", "diner": r"diner|burger|restaurant|food",
                  "field": r"field|mine|farm", "graveyard": r"grave|dead|died"}
AH_SPORT_BOUND = {"basketball", "hoop", "soccerball", "football", "goal", "ball", "net", "whistle", "helmet", "boxing", "gloves", "bat", "baseball"}
AH_ALT_SETS = ["showroom", "office", "boardroom", "mansion", "stall", "stage", "lab"]
# Nov 18 (085: "The crowd loved him" went to the mansion, "A world record" to a market stall): a repeat moves only to a room
# whose meaning fits the line; no fitting room -> it stays and gets a new camera instead
AH_ALT_FIT = {"showroom": r"car|cars|luxury|rich|billion|buy|bought|spend|collect|watch|jet",
              "office": r"orders?|cancel|cancelled|job|work|worked|company|career|salary|paid|pay|contract|deal|signed|boss|hired|fired|employee",
              "boardroom": r"deal|company|business|ceo|board|investor|invest|shares|stake|owner|owns|brand|partner|empire",
              "mansion": r"home|house|mansion|family|mom|dad|kids|lives|lived|rich|luxury|retire",
              "stall": r"sell|sold|selling|shop|market|price|cheap|card|cards|merch|stand|ticket",
              "stage": r"crowd|fans?|famous|award|record|star|show|cheer|loved|movie|actor|film|hollywood|celebrity|viral|views",
              "lab": r"idea|tech|ai|invent|built|build|science|robot|app|code|game|design|smart|future|data",
              "garage": r"garage|car|built|start|started|first|tinker|fix"}
AH_SPREAD_CAMS = [   # side / high / low views: every card stays above the head, far enough back to keep hero + things + card in frame
    {"from": [3.9, 2.1, 7.9], "to": [3.2, 2.0, 7.1], "look": [0, 1.5, 0]},
    {"from": [-3.9, 2.1, 7.9], "to": [-3.2, 2.0, 7.1], "look": [0, 1.5, 0]},
    {"from": [0, 4.6, 8.2], "to": [0, 4.2, 7.6], "look": [0, 1.1, 0]},
    {"from": [-2.6, 0.7, 8.2], "to": [-1.9, 0.85, 7.5], "look": [0, 1.7, 0]},
    {"from": [2.6, 0.7, 8.2], "to": [1.9, 0.85, 7.5], "look": [0, 1.7, 0]},
    {"from": [6.2, 2.8, 10.0], "to": [5.4, 2.6, 9.2], "look": [0, 1.3, 0]},
]


def ah_spread(shots: list, ctx: dict) -> list:
    use: dict = {}         # set -> distinct sentence ids that showed it
    looks: dict = {}       # set -> views / cams already shown there
    moved: dict = {}       # sentence id -> (new set)
    ncam = 0
    for i, s in enumerate(shots):
        k, st = s.get("_k", i), s["set"]
        outro = s.get("_outro_seen") or s.get("_outro_f")   # Dec 2 (r14 201): an outro callback keeps its story room (ah_spread sent "a record of 1.6 million" to the concert stage)
        txt = s.get("_txt", "")
        bound = bool(s.get("act") or "cam" in s or outro or s.get("build") or any(str(t["name"]) in AH_SPORT_BOUND for t in s.get("things") or [])
                     or s["chars"][0].get("pose") in ("shoot", "dunk", "jump", "run")
                     or (st == "diamond" and AH_BASEBALL_RX.search(txt))   # a baseball line stays on the field
                     or (st in ("gym", "studio") and ah_room_set(txt) == st)
                     or (st in ("gridiron", "tennis", "golf", "pool") and ah_sport_set(txt, ctx) == st)
                     or (st in ("rink", "factory", "mountain", "kitchen") and ah_scene_set(txt) == st)
                     or (st in ("port", "station", "arcade", "themepark", "suburb", "oldtown") and ah_kit_place(txt) == st)
                     or (st == "store" and (AH_STORE_RX.search(txt) or (AH_SHOP_RX.search(txt) and not AH_SHOP_NEG_RX.search(txt)))) or (st == "farm" and AH_FARM_STRONG_RX.search(txt)))   # a football / tennis line stays on its field (Nov 29 everyday acts: shop lines keep the store set)
        named = bool(re.search(AH_PLACE_WORDS.get(st, r"\b" + re.escape(st) + r"\b"), txt, re.I)) if st in AH_PLACE_WORDS else bool(re.search(r"\b" + re.escape(st) + r"\b", txt, re.I))
        if k in moved:
            s["set"] = st = moved[k]
        elif not bound and not named and len(use.get(st, set()) - {k}) >= 1 and k not in use.get(st, set()):
            alts = list(AH_GAMER_GROUP + ["showroom"]) if ctx.get("gamer") else AH_ALT_SETS
            nxt = shots[i + 1]["set"] if i + 1 < len(shots) else None
            prv = shots[i - 1]["set"] if i else None
            alts = [a for a in alts if a != st and a not in AH_DARK_SETS and (a not in AH_SPORT_SETS or ctx.get("athlete"))]
            alts = [a for a in alts if re.search(r"\b(" + AH_ALT_FIT.get(a, "$^") + r")\b", txt, re.I)]
            alts.sort(key=lambda a: (len(use.get(a, ())), a in (prv, nxt)))
            if alts and len(use.get(alts[0], ())) < len(use.get(st, ())):
                moved[k] = s["set"] = st = alts[0]
        key = s.get("view") if "cam" not in s else json.dumps(s["cam"]["from"])
        seen_here = looks.setdefault(st, [])
        if k not in use.get(st, set()) and use.get(st) and not s.get("act") and "cam" not in s and (key in seen_here):
            # a repeat of the same set from a view we already showed: a different camera
            for j in range(len(AH_SPREAD_CAMS)):
                c = AH_SPREAD_CAMS[(ncam + j) % len(AH_SPREAD_CAMS)]
                if c["from"][1] < 1 and st in AH_NO_LOW:
                    continue
                if json.dumps(c["from"]) not in seen_here:
                    s["cam"] = c; ncam += j + 1; key = json.dumps(c["from"])
                    break
        use.setdefault(st, set()).add(k)
        seen_here.append(key)
    return shots


# ---- Nov 26 camera round: framing director (angles, second character, foreground prop) + "show only what the line says"
AH_THING_ALIAS = {"sandwichcookie": "oreo cookie biscuit", "cookie": "oreo cookie biscuit", "cashstack": "cash money dollar dollars bucks paid pay earn salary rich",
                  "cash": "cash money dollar dollars bucks paid pay earn salary rich", "coins": "coin coins money", "goldbar": "gold", "lightbulb": "idea bulb",
                  "milk_carton": "milk", "tradingcard": "card cards pokemon", "burger": "burger burgers hamburger food snack", "box": "box boxes package parcel shipped",
                  "newspaper": "news poster newspaper headline"}
AH_PRONOUN_RX = re.compile(r"\b(it|one|them|each|those|that|this|these)\b", re.I)


def ah_thing_said(name: str, line: str, carry: set) -> bool:
    """a prop is on screen only when the sentence names it (Nov 26: a pie in a cookie line, a cookie in "Sounds easy ...");
    a prop shown in the line before stays when this one points back at it ("twist it first")"""
    low = line.lower(); ws = re.findall(r"[a-z]+", low)
    toks = set(AH_THING_ALIAS.get(name, "").split()) | {name.lower(), *re.split(r"[_ ]", name.lower())}
    toks |= {k.lower() for k, v in AH_THING.items() if v == name}
    toks |= {w for w, v in ah_models().items() if v == name and len(w) > 2}
    for w in ws:
        for t in toks:
            if len(t) >= 3 and (w == t or w.rstrip("s") == t.rstrip("s") or (len(t) >= 5 and len(w) >= 5 and w[:5] == t[:5])):
                return True
    return name in carry and bool(AH_PRONOUN_RX.search(line))


AH_FRAME_FAR = ["wide", "wideLow", "ws", "wideR", "wideL"]           # a card sits above the head: far views only
AH_FRAME_PLAIN = ["thirdL", "worm", "hi2", "thirdR", "ms", "wideLow", "ots"]
AH_FRAME_PROPS = ["thirdR", "thirdL", "hi2", "ms", "wide"]
AH_FRAME_OTS_RX = re.compile(r"\b(laugh\w*|doubt\w*|everyone|everybody|people|friends?|they|nobody|no one|crowd|stare\w*|mock\w*|told|said|asked|think|thought|judge\w*|family|mom|dad|teacher|coach|neighbou?rs?)\b", re.I)
AH_TOP_SETS = {"port", "station", "themepark", "suburb", "oldtown", "street", "town", "beach", "stall", "pitch", "diamond", "gridiron", "tennis", "golf", "pool", "farm", "mountain", "rink", "graveyard", "space", "field", "track"}   # open sky: no ceiling between the lens and the floor
AH_TOP_RX = re.compile(r"(table|desk|count\w*|deal\w*|stack\w*|pile\w*|cards?|coins?|cash|bills?|pay|paid|spread|sort\w*|shuffl\w*|pack\w*|open\w*)", re.I)
AH_BYSTANDER = {"laugh": ("laugh", "talk"), "sad": ("smug", "talk"), "shock": ("smile", "stand"), "dazed": ("smug", "stand"), "nervous": ("smug", "talk")}


def ah_frame(shots: list, plan: dict, ctx: dict) -> list:
    """Shot director, camera side: a varied sequence of framings (worm / third / high / over-the-shoulder / low wide / foreground prop),
    never the same framing twice in a row, least-used first. A close view never meets a card (the head would sit on it); a foreground
    prop or bystander is glued to the lens at a screen corner, away from the face (see Ah.tsx `fg`). Deterministic."""
    used: dict = {}; hist: list = []; ots_n = 0; top_done = False
    scenes = plan.get("scenes") or []

    def mood_at(sh: dict) -> str:
        return next((c.get("mood", "happy") for c in scenes if c.get("a") is not None and c["a"] <= sh["a"] < c["a"] + c["n"]), "happy")
    for i, s in enumerate(shots):
        if s.get("act") or "cam" in s or s.get("units") or s.get("journey") or s.get("hud") or s.get("view") == "hook" or s.get("_outro") or s.get("_outro_f"):
            hist.append(s.get("view")); continue
        people = [c for c in s["chars"][1:] if c.get("who")]
        txt = s.get("_txt") or ""
        if s.get("cards") or s.get("pops"):
            cands = list(AH_FRAME_FAR)
        elif people:
            cands = ["ots", "wide", "wideLow", "ws"]
        elif s.get("things"):
            cands = list(AH_FRAME_PROPS)
        else:
            cands = list(AH_FRAME_PLAIN)
        if s["set"] in AH_NO_LOW:
            cands = [("hi2" if v in ("worm", "wideLow") else v) for v in cands]
        can_ots = bool(people)   # Nov 28: an invented bystander (blurred crowd close-up, hero hidden) is gone; only a named person gets the over-the-shoulder view
        if "ots" in cands and not can_ots:
            cands.remove("ots")
        # a bystander shot needs somebody to react: someone is named, or the line is a reaction line, and at most two per Short
        want_ots = bool(people) or (can_ots and not s.get("things") and ots_n < 2 and (AH_FRAME_OTS_RX.search(txt) or (i >= 3 and i < len(shots) - 2 and mood_at(s) in AH_BYSTANDER)))
        if not want_ots and "ots" in cands and not people:
            cands.remove("ots")
        # overhead shot (reference style) for table / desk / counting lines: at most once per Short, never twice in a row, never over a card or bystander
        if not top_done and s.get("things") and not s.get("cards") and not people and not s["chars"][1:] and txt and AH_TOP_RX.search(txt)                 and "top" not in hist[-1:] and s["set"] in AH_TOP_SETS and i >= 1:
            s["view"] = "top"; top_done = True; used["top"] = 1; hist.append("top"); continue
        recent = hist[-2:]
        order = sorted(dict.fromkeys(cands), key=lambda v: (v in recent, v == "ots" and not want_ots, -(v == "ots" and want_ots), used.get(v, 0), cands.index(v)))
        pick = next((v for v in order if v != (hist[-1] if hist else None) and (s["set"], v) not in used.get("_sv", set())), order[0])
        s["view"] = pick
        used[pick] = used.get(pick, 0) + 1
        used.setdefault("_sv", set()).add((s["set"], pick))
        hist.append(pick)
        if pick == "ots":
            ots_n += 1
            spot = {"x": -0.7, "y": 0.0, "d": 3.3}   # x=-1.2 left only a sliver of him in frame: his body centre stays inside the edge
            if people:
                people[0]["fg"] = spot; people[0]["at"] = [0, 0, 0]; people[0]["scale"] = 0.85; people[0]["pose"] = "stand"
            else:
                ex, ps = AH_BYSTANDER.get(mood_at(s), ("smile", "stand"))
                s["chars"] = s["chars"][:1] + [{"look": AH_CROWD[(i + ots_n) % len(AH_CROWD)], "at": [0, 0, 0], "pose": ps, "expr": ex, "scale": 0.85, "fg": spot}]
        elif pick in ("thirdL", "thirdR") and s.get("things"):
            # the line's prop in the foreground, on the side away from him, low and soft (never in front of the face)
            t0 = s["things"][0]
            if t0["name"] not in AH_BIG:
                x = 0.62 if pick == "thirdL" else -0.62
                s["things"] = [dict(t0, fg={"x": x, "y": -0.62, "d": 1.7}, fit=0.15, at=[0, 0, 0], pop=False)] + s["things"][1:]
    return shots



# Nov 28 ("play your sport by default"): a scene whose own line names a different picture keeps that picture
AH_DEFAULT_SPORT_THINGS = {"ball", "basketball", "soccerball", "football", "baseball", "tennisball", "golfball", "golfclub", "puck", "trophy",
                           "medal", "ring", "rings", "racket", "club", "net", "goal", "hoop", "helmet", "gloves", "glove", "bat", "whistle", "stick", "crown",
                           "gold_coin", "cup", "coin", "coins", "cash", "cashstack", "money", "goldbar", "calendar", "clock", "sign", "stopwatch", "scoreboard", "timer"}   # + money: a prize-money line is still a sport line
AH_DEFAULT_FAMILY_RX = re.compile(r"\b(?:mom|mum|mama|mother|dad|father|parents?|family|grand(?:ma|pa|mother|father)|wife|husband|brother|sister|girlfriend|boyfriend)\b", re.I)
AH_DEFAULT_PICTURE_RX = re.compile(r"\b(?:contracts?|sign(?:s|ed|ing)? (?:a |the |with |his |her |their )?(?:deal|contract|extension|papers?|letter|with)|extensions?|endorse\w*|sponsor\w*|compan(?:y|ies)|brands?|business\w*|startups?|invest\w*|banks?|stocks?|shares|"
                                   r"nike|adidas|forbes|dazn|houses?|mansions?|apartments?|villas?|yachts?|jets?|cars?|buy\w*|bought|purchas\w+|stores?|shops?|sell\w*|sold|"
                                   r"restaurants?|bus|buses|tv|television|movies?|films?|songs?|albums?|school|classroom|day-?care|teacher|ice pops?|food)\b", re.I)
# round 2: only a real loss / failure / sad line keeps its own picture ("zero from prizes", "never", "nobody can score on you" are not sad)
AH_DEFAULT_NEG_RX = re.compile(r"\b(?:lose|lost|nothing|fail\w*|broke|dead|gone|sued?|scam\w*|worst|quit|resign\w*|fired|cheat\w*|hate\w*|can't|won't|crash\w*|bankrupt\w*|ruin\w*|alone|sad)\b")
AH_DEFAULT_MONEY_ACTS = {"count_cash", "throw_cash", "stack_gold", "vault"}   # round 2: a money line is still a sport line (the sign shows the figure)
AH_DEFAULT_ACTS = {a for fam in ah_actions.SPORT_FAMILY.values() for a in fam} | {"trophy_lift"}


def ah_default_blocked(line: str, thing_names: list, want: str | None, sc: dict, sport: str | None = None) -> str | None:
    """Why a scene must keep its own picture instead of the hero playing his sport (None = the hero may play).
    want = the act the line itself names if it was switched off (approved.json) or not a sport act."""
    low = (line or "").lower().replace("\u2019", "'")
    if sc.get("who") or sc.get("hide") or sc.get("act") == "none":
        return "script"
    if AH_DEFAULT_NEG_RX.search(low) or ah_actions._HYPO_RX.search(low):
        return "negative/hypothetical"
    if want and want not in AH_DEFAULT_ACTS and want not in AH_DEFAULT_MONEY_ACTS:
        return f"line names {want}"
    if AH_DEFAULT_FAMILY_RX.search(low):
        return "family member"
    if AH_DEFAULT_PICTURE_RX.search(low) or AH_FOOD_RX.search(low) or AH_KITCHEN_RX.search(low) or AH_STORE_RX.search(low) or AH_FARM_RX.search(low):
        return "deal / company / purchase / place the line names"
    if sc.get("brand") and sc.get("beat") in ("logo", "sign"):
        return "brand sign"
    if ah_scene_set(low) in ("factory", "kitchen", "mountain") or ah_place_set(low) or ah_room_set(low) == "studio":
        return "place the line names"
    if any(str(t) not in AH_DEFAULT_SPORT_THINGS for t in thing_names):
        return "thing the line shows"
    if any(m not in AH_DEFAULT_SPORT_THINGS for m in ah_words_to_models(line or "")):
        return "model the line names"
    return None


# ---- Nov 29 edit style: ONE emphasis effect per beat (toon/src/videos/afterhour/editfx.ts draws it) ----
AH_FX_WIN = re.compile(r"\b(?:records?|won|wins?|winning|champions?|championships?|titles?|gold|first (?:ever|player|person|team)|greatest|history|historic|trophy|crowned|legends?|number one|breaks? the|broke the record|smash\w*|billions?|jackpot|rich\w*)\b", re.I)
AH_FX_LOSS = re.compile(r"\b(?:lost|lose|loses|losing|loss|losses|crash\w*|collaps\w*|bankrupt\w*|debts?|fired|broke|wasted|ruin\w*|disaster|worst|fell|falls|dropp?\w*|plung\w*|scam\w*|banned|injur\w*|tears|fail\w*|cancel\w*|shut\w*|never again|gone)\b", re.I)
AH_FX_WINMOOD, AH_FX_LOSSMOOD = ("excited", "proud", "laugh", "relief"), ("shock", "sad", "nervous", "dazed")


def ah_fx(shots: list, plan: dict) -> None:
    """Pick at most ONE effect per line (on its first shot), from the line's words + mood: confetti on wins / records, a slam-in
    (scale punch + small camera shake) on bad news, a glow on any other card pop-in. Spaced out so they stay special."""
    last = {"confetti": -9, "slam": -9}
    seen = set()
    for i, sh in enumerate(shots):
        k = sh.get("_k")
        if k in seen or k is None or sh.get("act") or sh.get("units") or sh.get("journey") or sh.get("hud") or k >= len(plan["scenes"]):
            continue
        seen.add(k)
        sc = plan["scenes"][k]
        txt, mood = str(sc.get("line") or sh.get("_txt") or ""), sc.get("mood", "happy")
        if txt.startswith("(outro)"):
            continue
        win, loss = AH_FX_WIN.search(txt), AH_FX_LOSS.search(txt)
        fx = None
        if loss and not win and mood in AH_FX_LOSSMOOD + ("stern", "scheme") and k - last["slam"] >= 3:
            fx = "slam"
        elif win and mood in AH_FX_WINMOOD + ("happy",) and k - last["confetti"] >= 4 and k >= 1:
            fx = "confetti"
        elif sh.get("cards"):
            fx = "bloom"
        if fx:
            sh["fx"] = fx
            if fx in last:
                last[fx] = k


AH_STATIC_MAX = 66          # Dec 1 (best-shorts #2): no ordinary shot holds one picture longer than ~2.2 s; a longer one is cut into new VIEWS (never a repeat)
AH_ACT_MAX = 70             # Dec 1 R3: an act shot longer than ~2.3 s is cut into angles of ~1.5-1.8 s (was 100: a 3 s act take stayed one picture)
AH_STATIC_PIECE = 54       # ~1.8 s


def ah_cap_static(shots: list) -> list:
    """Cut every long still shot (no act, no math hud) into pieces of ~1.5-2 s, each from a clearly different view of the same place
    (distance / side / height differ from the piece before and the shot after). Cards and things keep a far view (head room above the hero)."""
    out: list = []
    for i, s in enumerate(shots):
        if s.get("act") and not (s.get("units") or s.get("journey")) and s["n"] > AH_ACT_MAX:
            # a long act is ONE continuing action: the pieces keep playing it (act.off = seconds already played) from a new angle (closer / the other side)
            parts = -(-s["n"] // AH_STATIC_PIECE)
            for j in range(parts):
                a0, a1 = s["a"] + round(j * s["n"] / parts), s["a"] + round((j + 1) * s["n"] / parts)
                sub = {**s, "a": a0, "n": a1 - a0}
                if j:
                    # R3: clearly different angles (a piece with a bit more zoom was still "the same picture"); under the POV math cards the camera must not move closer (head under the cards): sideways only
                    zoom, side = ([(1.0, 1.3), (1.0, -1.4), (1.0, 0.7)] if s.get("hud") else [(0.7, 1.3), (0.95, -1.5), (0.78, 0.8)])[(j - 1) % 3]
                    sub["act"] = {**s["act"], "off": round((s["act"].get("off") or 0) + (a0 - s["a"]) / FPS, 3), "zoom": zoom, "side": side}
                    for kk in ("fx", "hit", "alt", "coins"):
                        sub.pop(kk, None)
                    if sub.get("things"):
                        sub["things"] = [dict(t, pop=False) for t in sub["things"]]
                    sub.pop("pops", None)
                out.append(sub)
            continue
        if s["n"] <= AH_STATIC_MAX or s.get("act") or s.get("hud") or s.get("pov3"):
            out.append(s); continue
        parts = -(-s["n"] // AH_STATIC_PIECE)
        far = bool(s.get("things") or s.get("cards") or s.get("pops"))
        pool = ["wide", "wideL", "wideR", "hi", "ws"] if far else ["ms", "msL", "wide", "face", "msR", "low", "wideR", "hi", "ws", "cu"]
        prev_view = s.get("view") if "cam" not in s else None
        nxt = shots[i + 1].get("view") if i + 1 < len(shots) and "cam" not in shots[i + 1] else None
        for j in range(parts):
            a0, a1 = s["a"] + round(j * s["n"] / parts), s["a"] + round((j + 1) * s["n"] / parts)
            sub = {**s, "a": a0, "n": a1 - a0}
            if j:
                sub.pop("cam", None)
                for kk in ("fx", "hit", "alt", "coins"):
                    sub.pop(kk, None)
                if "t0" in sub:
                    sub["t0"] = s["t0"] + (a0 - s["a"])
                cands = [v for v in pool if _pov_apart(v, prev_view) and not (v == "low" and s["set"] in AH_NO_LOW)]
                if j == parts - 1 and nxt:
                    cands = [v for v in cands if _pov_apart(v, nxt)] or cands
                sub["view"] = cands[0] if cands else pool[0]
                prev_view = sub["view"]
                if sub.get("things"):
                    sub["things"] = [dict(t, pop=False) for t in sub["things"]]
                sub.pop("pops", None)      # the pop already played in the first piece
            out.append(sub)
    # R3: two neighbouring ACT shots (two sentences) of the same act from the same view and angle are one long still picture (202: two "shoot" takes = 3.3 s): the later one gets a new angle
    for p, s in zip(out, out[1:]):
        pa, sa = p.get("act") or {}, s.get("act") or {}
        if (pa and sa and pa.get("kind") == sa.get("kind") and s["set"] == p["set"] and s["a"] == p["a"] + p["n"] and "cam" not in s and not (s.get("units") or s.get("journey"))
                and s.get("view") == p.get("view") and (pa.get("zoom"), pa.get("side")) == (sa.get("zoom"), sa.get("side")) and s.get("alt") == p.get("alt")):
            zoom, side = ([(1.0, 1.3), (1.0, -1.4)] if s.get("hud") else [(0.7, 1.3), (0.95, -1.5)])[0 if (sa.get("side") or 0) <= 0 else 1]
            s["act"] = {**sa, "zoom": zoom, "side": side}
    # two neighbouring plain shots of one place from the same kind of view are one long static picture: the later one gets a clearly different view
    for p, s in zip(out, out[1:]):
        if (s["set"] == p["set"] and not s.get("act") and not p.get("act") and "cam" not in s and not s.get("hud") and s["a"] == p["a"] + p["n"]
                and s.get("view") and p.get("view") and not _pov_apart(s["view"], p["view"])):
            far = bool(s.get("things") or s.get("cards") or s.get("pops"))
            pool = ["wide", "wideL", "wideR", "hi", "ws"] if far else ["ms", "msL", "wide", "face", "msR", "low", "wideR", "hi", "ws", "cu"]
            s["view"] = next((v for v in pool if _pov_apart(v, p["view"]) and not (v == "low" and s["set"] in AH_NO_LOW)), s["view"])
    return out


# ---- Dec 1 "first second" (goal-dec1.md change 1): frame 0 is already ACTION, the first cut lands within ~1.4 s, the hook title leaves
# with a whip into a NEW picture, and nothing holds one picture through the 4 s mark (46 Shorts stalled at ~1,000 views, biggest drop ~4 s)
AH_OPEN_CUT = 42                  # frames: the first cut (~1.4 s); the hook title (render.py _hook_dur = first shot - 0.05 s) leaves with it
AH_OPEN_STEP = 48                 # frames between the next cuts of the opening take (~1.6 s)
AH_OPEN_END = 140                 # no new opening cut after ~4.7 s: the line's own shot change takes over
AH_OPEN_PRE = 10                  # frames the clock runs ahead: frame 0 is mid-swing / mid-throw, never the rest pose
AH_OPEN_ALT = [None, {"k": 0.92, "yaw": 0.3, "dy": -0.05}, {"k": 1.0, "yaw": -0.35, "dy": 0.5}]   # camera moves on top of an act view (closer + from the side / higher from the other side)
AH_OPEN_ALT_CARDS = [None, {"k": 1.0, "yaw": 0.26, "dy": 0.15}, {"k": 1.0, "yaw": -0.28, "dy": 0.4}]   # R3: slightly wider first swing than R1 (0.2); -0.36 hid the stat card; moving in ("k" < 1) lost the stat card   # a card / sign / pop above the head must stay in frame: swing, never move in
AH_OPEN_MONEY_RX = re.compile(r"[$£€]|\b(?:million|billion|trillion|thousand|dollars?|cash|paid|pays?|salary|worth)\b", re.I)
AH_OPEN_CENTRE = {"qb_throw": 0.55}   # Dec 1 round 2: acts whose hero stands right of centre at frame 0: the camera slides sideways (world x) so he is in the middle
AH_TAKE_MAX = 66                  # frames: an act take that starts inside the first ~5 s is cut into angles of at most ~2.2 s (no dead picture at the 4 s mark)
AH_SLIVER = 20                    # Dec 1 R3: frames; a shot shorter than this inside the first 6 s is merged into the one before it
AH_TAKE_PLAIN = 84                # Dec 1 R3: a plain (no act) take that starts in the first 5 s and runs >= 2.8 s is cut into new views too (139 / 067 / 177 / 198 held one picture for 2.4+ s)
AH_TAKE_UNTIL = 150               # only takes that start before this frame (5 s)


def _ah_take_parts(s0: dict, edges: list, pre: int, money: bool) -> list:
    """The parts of one take [edges[i], edges[i+1]): the same moment (the clock `t0` continues, the act keeps running) seen from a new angle."""
    import copy
    parts = []
    for i in range(len(edges) - 1):
        p = copy.deepcopy(s0)
        p["a"], p["n"] = s0["a"] + edges[i], edges[i + 1] - edges[i]
        p["t0"] = pre + edges[i]
        p.pop("pops", None)
        if money:
            p["coins"] = True
        if i:
            p["things"] = [dict(t, pop=False) for t in p.get("things") or []]
            p.pop("fx", None)
        if p.get("act"):
            alts = AH_OPEN_ALT_CARDS if (p.get("cards") or s0.get("pops") or p.get("things") or p["act"].get("kind") in ("count_cash", "throw_cash")) else AH_OPEN_ALT
            alt = alts[0 if i == 0 else (1 if i % 2 else 2)]
            if i == 0 and p["act"].get("kind") in AH_OPEN_CENTRE:
                alt = {"k": 1.0, "yaw": 0.0, "dy": 0.0, "dx": AH_OPEN_CENTRE[p["act"]["kind"]]}
            if alt:
                p["alt"] = dict(alt)
        elif i:
            prev = parts[-1]["view"]
            cand = ["wide", "wideL", "wideR", "ws"] if (p.get("things") or p.get("cards")) else ["ms", "face", "msL", "msR", "wide"]
            cand = [v for v in cand if v != prev and not (v == "low" and p.get("set") in AH_NO_LOW)]
            p["view"] = cand[(i - 1) % len(cand)]
        parts.append(p)
    return parts


def ah_open(shots: list, plan: dict, ctx: dict) -> list:
    """Cut the opening take into ~1.4 s / ~1.6 s pictures of the SAME moment (the act or pose keeps running: `t0` continues the clock, `alt` / the view
    changes the angle), start it mid-action, rain coins on a money hook, and whip between the parts. Later act takes that start inside the first
    5 s are cut into angles too (a 3-4 s act take was one picture through the 4 s mark)."""
    if not shots:
        return shots
    out = []
    for si, s0 in enumerate(shots):
        free = not (s0.get("units") or s0.get("journey") or s0.get("hud") or (s0.get("cam") and not s0.get("act")) or s0.get("_outro"))
        n, a0 = s0["n"], s0["a"]
        if not free or (si and not (a0 < AH_TAKE_UNTIL and n >= (96 if s0.get("act") else AH_TAKE_PLAIN))):
            out.append(s0)
            continue
        if si == 0:
            cut = AH_OPEN_CUT if n >= AH_OPEN_CUT + 24 else (n - 24 if n >= 54 else 0)
            bounds = [cut] if cut else []
            while bounds and bounds[-1] + AH_OPEN_STEP <= AH_OPEN_END and n - (bounds[-1] + AH_OPEN_STEP) >= 28:
                bounds.append(bounds[-1] + AH_OPEN_STEP)
            edges = [0] + bounds + [n]
            pre = AH_OPEN_PRE
        else:
            k = -(-n // AH_TAKE_MAX)
            edges = [round(n * i / k) for i in range(k + 1)]
            pre = 0
        money = si == 0 and bool(AH_OPEN_MONEY_RX.search(s0.get("_txt") or ""))
        parts = _ah_take_parts(s0, edges, pre, money)
        for p in parts[1:]:
            p["hit"] = True                                         # the cut between parts is a whip
        if si == 0:
            if not parts[0].get("act") and parts[0]["chars"] and parts[0]["chars"][0].get("pose") in ("stand", "talk"):
                parts[0]["chars"][0]["pose"] = "point"             # the opener is never a standing host: he points at the claim
            pops = list(s0.get("pops") or [])
            for q in pops:                                          # the title owns the first picture: a pop lands in the part that holds its (late enough) frame
                f = max(int(q.get("f", 0)), a0 + (bounds[0] if bounds else 0) + 4)
                tgt = next((p for p in parts[1:] if p["a"] <= f < p["a"] + p["n"]), parts[-1])
                tgt.setdefault("pops", []).append(dict(q, f=max(f, tgt["a"] + 4)))
        else:
            parts[0]["pops"] = s0.get("pops") or []
            if not parts[0]["pops"]:
                parts[0].pop("pops", None)
        out.extend(parts)
    if len(out) > 1 and shots[0]["n"] < AH_OPEN_CUT + 24 and out[0] is shots[0] and out[1]["a"] == out[0]["a"] + out[0]["n"] and not (out[1].get("units") or out[1].get("journey") or out[1].get("hud")):
        out[1]["hit"] = True                                        # a short opener already ends at ~1.5 s: the next picture is still a whip
    # Dec 1 R3: a sliver of a shot (< 20 frames = 0.65 s) in the first 6 s (101: a 15-frame dribble act, hero tiny at the left edge, empty board above) is not a picture:
    # the previous shot simply runs on for those frames
    i = 1
    while i < len(out):
        q, pv = out[i], out[i - 1]
        if (q["a"] < 180 and q["n"] < AH_SLIVER and pv["a"] + pv["n"] == q["a"] and i + 1 < len(out)
                and not any(x.get(k) for x in (q, pv) for k in ("units", "journey", "hud", "_outro", "cam"))):
            pv["n"] += q["n"]
            del out[i]
            continue
        i += 1
    return out


# Dec 1 (best-shorts #1): the loop line ("So next time ... remember:") replayed OLD rooms and views and the last picture was a dangling
# "remember:" over one of them. The outro pieces now get a room + camera nobody in the Short used before (rooms the Short never visited first),
# the hero cheers / waves with a crowd behind him, and no piece repeats another (set, view) pair.
AH_OUTRO_SETS = ["stage", "mansion", "beach", "street", "showroom", "boardroom", "lab", "office", "space"]
AH_OUTRO_VIEWS = ["thirdL", "thirdR", "hi2", "wideL", "wideR", "ms", "worm", "wideLow", "ws", "wide"]


# Dec 2 (r13 review): the ending went to an unrelated purple concert stage in most Shorts ("So next time you see Josh Allen..."
# on a stage). The outro now picks, in order: a room the words fit, then a room from the story seen from a NEW camera (callback),
# then a fresh room; stage / throne only when the words ask for them. The (set, view) pair still never repeats.
def _ah_outro_fits(st: str, txt: str) -> bool:
    if st in ("stage", "throne"):   # r14 201: an outro piece carries its SOURCE line ("a record of 1.6 million"), not the loop words: "record" is no reason for a concert stage
        return False
    if txt and st in dict(AH_KIT_PLACES) and ah_kit_place(txt) == st:   # r16 160: "next time you ride a roller coaster" -> the theme park, not the office
        return True
    rx = AH_PLACE_WORDS.get(st) or AH_ALT_FIT.get(st)
    return bool(txt and rx and re.search(r"\b(" + rx + r")\b", txt, re.I))


def ah_outro(shots: list, ctx: dict) -> list:
    outs = [s for s in shots if s.get("_outro_f")]
    if not outs:
        return shots
    body = [s for s in shots if not s.get("_outro_f")]
    sets_used: dict = {}
    pairs: set = set()
    for s in body:
        sets_used[s["set"]] = sets_used.get(s["set"], 0) + 1
        pairs.add((s["set"], s.get("view")))
    story = [x for x in dict.fromkeys(b["set"] for b in body) if x in AH_ALL_SETS and x != "space" and x not in AH_DARK_SETS]
    pool = story + [x for x in AH_OUTRO_SETS if x not in story and x in AH_ALL_SETS and (x != "space" or sets_used.get("space"))]   # Dec 1 (091): the moon set floats a big Earth beside the head; the ending only goes there if the story did
    kit = ah_kit_place(str(((ctx or {}).get("script") or {}).get("loop") or ""))
    if kit and kit in AH_ALL_SETS and kit not in pool and kit not in ("throne",):
        pool.append(kit)   # the loop names a place ("ride a roller coaster"): it may end there even if the story never went
    prev = None
    for s in shots:
        if not s.get("_outro_f"):
            prev = s
            continue
        # r17 160: the outro pieces carry their source text, not the loop line, so "next time you ride a roller coaster" never
        # reached the fit check (ending in the office); the script's loop line is read here too
        txt = (s.get("_txt", "") + " " + str(((ctx or {}).get("script") or {}).get("loop") or "")).strip()
        order = sorted(pool, key=lambda st: (not _ah_outro_fits(st, txt), not sets_used.get(st), st in ("stage", "throne"),
                                             sets_used.get(st, 0), bool(prev and prev["set"] == st), pool.index(st)))
        opening = body[0]["set"] if body else None
        if s is outs[-1] and opening and opening in AH_ALL_SETS and opening != "space" and not (prev and prev["set"] == opening):
            order = [opening] + [x for x in order if x != opening]   # Dec 1 world look: the ending returns to the opening place (Ricks' alley), from a new angle
        pick = None
        for st in order:
            views = [v for v in AH_OUTRO_VIEWS if not (v in ("worm", "wideLow", "low") and st in AH_NO_LOW)]
            v = next((v for v in views if (st, v) not in pairs and v != (prev or {}).get("view")), None)
            if v:
                pick = (st, v)
                break
        if not pick:
            continue
        st, v = pick
        s["set"], s["view"] = st, v
        for k in ("cam", "act", "alt", "hit", "fx", "t0", "pops"):
            s.pop(k, None)
        s["cards"], s["things"] = [], []
        s["outro"] = True
        sets_used[st] = sets_used.get(st, 0) + 1
        pairs.add((st, v))
        prev = s
    # Dec 2 (r14 139): the last outro piece was 18 frames (guard "short shot"); a piece under ~0.8 s joins the one before it
    if len(outs) > 1 and outs[-1].get("n", 99) < 24 and outs[-2] in shots and shots.index(outs[-1]) == shots.index(outs[-2]) + 1:
        outs[-2]["n"] += outs[-1]["n"]
        shots = [x for x in shots if x is not outs[-1]]
    return shots



AH_VAR_ALT = [{"k": 1.0, "yaw": 0.0, "dy": 0.0}, {"k": 0.8, "yaw": 0.45, "dy": -0.15}, {"k": 1.35, "yaw": -0.4, "dy": 0.6}, {"k": 0.7, "yaw": -0.5, "dy": -0.25},
              {"k": 1.2, "yaw": 0.55, "dy": 0.35}, {"k": 0.9, "yaw": 0.0, "dy": 0.7}]
AH_VAR_ALT_CARDS = [{"k": 1.0, "yaw": 0.3, "dy": 0.15}, {"k": 1.0, "yaw": -0.3, "dy": 0.45}, {"k": 1.15, "yaw": 0.5, "dy": 0.6}, {"k": 1.15, "yaw": -0.5, "dy": 0.1}, {"k": 1.3, "yaw": 0.0, "dy": 0.7}]
AH_VAR_VIEWS = ["ms", "wide", "msL", "ws", "msR", "face"]


def _ah_altkey(a: dict | None) -> tuple:
    a = a or {}
    return (round(float(a.get("k", 1.0)), 1), round(float(a.get("yaw", 0.0)), 1), round(float(a.get("dy", 0.0)), 1))


def ah_variety(shots: list) -> None:
    """Dec 1 world look round 1 (Sam: no picture twice; 170 farm had 4-5 near-identical shots, the contract close-up 6x): a shot whose set + act (or plain
    pose) already showed in the last 4 shots gets a camera that clearly differs from those (distance k / swing yaw / height dy, and the view when it is
    a plain shot). Cards / pops above the head keep k >= 1 (they must stay in frame). Mirrored by facemap through the `alt` field."""
    def kind(s: dict) -> str:
        return str((s.get("act") or {}).get("kind") or ("plain:" + str((s.get("chars") or [{}])[0].get("pose"))))
    for i in range(1, len(shots)):
        s = shots[i]
        if s.get("cam") or s.get("hud") or s.get("units") or s.get("journey") or int(s.get("n", 0)) < 24:
            continue
        near = [q for q in shots[max(0, i - 4):i] if q.get("set") == s.get("set") and kind(q) == kind(s) and not q.get("cam")]
        if not near:
            continue
        used = {_ah_altkey(q.get("alt")) for q in near}
        has_cards = bool(s.get("cards") or s.get("pops") or s.get("things"))
        pool = AH_VAR_ALT_CARDS if has_cards else AH_VAR_ALT
        same_view = any(q.get("view") == s.get("view") for q in near)
        if _ah_altkey(s.get("alt")) in used or same_view and _ah_altkey(s.get("alt")) == (1.0, 0.0, 0.0):
            def _safe(alt: dict, view: str | None = None) -> bool:
                try:
                    from . import guard_layout
                    t = dict(s, alt=dict(alt), view=view or s.get("view"))
                    return not guard_layout.check([t])
                except Exception:  # noqa: BLE001
                    return True
            cands = [a for a in pool if _ah_altkey(a) not in used] + [pool[len(near) % len(pool)]]
            pick = next((a for a in cands if _safe(a)), None)
            if pick is not None:
                s["alt"] = dict(pick)
        if not s.get("act") and any(q.get("view") == s.get("view") for q in near):
            nv = [v for v in AH_VAR_VIEWS if v not in {q.get("view") for q in near} and not (v == "low" and s.get("set") in AH_NO_LOW)]
            if nv:
                s["view"] = nv[0] if not has_cards else (next((v for v in nv if v in ("wide", "ws", "msL", "msR")), s["view"]))


# Dec 1 world look round 3 (coordinator gap 1 + 2): the place is the picture. The hero is ~25-40% of the frame height, on a third, the room / hall / people
# visible around him; a close view is only an occasional reaction beat (2 of every 8 views, never two in a row, never 5 close ones in a run).
# Each recipe = (role, k, yaw, dy, dx): k = camera distance x (alt.k), yaw = swing round him, dy = lift, dx = world metres the look point slides sideways
# (the hero then stands on a third on the OTHER side). The sign of yaw / dx alternates per view (or follows the side the other person stands on).
AH_WORLD_CYCLE = [("wide", 1.5, 0.30, 0.35, 0.95), ("mid", 1.3, -0.30, 0.15, 0.7), ("wide", 1.65, -0.42, 0.55, 1.05), ("close", 1.0, 0.18, 0.0, 0.0),
                  ("mid", 1.35, 0.40, 0.25, 0.75), ("wide", 1.55, -0.22, 0.45, 0.9), ("mid", 1.25, 0.24, 0.1, 0.6), ("close", 0.9, -0.2, 0.0, 0.0)]
AH_WORLD_NARROW = {"bathroom": 0.15, "garage": 0.5, "stall": 0.6, "lab": 0.8}
AH_WORLD_FAR_VIEWS = {"ws", "wide", "wideL", "wideR", "wideLow", "hi", "hi2"}      # already far: only a mild pull
AH_WORLD_CLOSE_VIEWS = {"face", "cu"}                                              # these ARE the reaction beats
AH_WORLD_SKIP_VIEWS = {"hook", "top", "ots"}
AH_FG_SETS = {"store", "office", "diner", "lab", "kitchen", "classroom", "gym", "studio", "mansion", "boardroom", "garage", "showroom", "factory", "stage", "stall",
              "street", "town", "gridiron", "tennis", "court", "pitch", "diamond", "boardroom", "farm", "beach", "track", "golf"}


def ah_world(shots: list) -> None:
    """Dec 1 world look round 3: frame every eligible shot as a place shot (see AH_WORLD_CYCLE); every other wide one gets a foreground bystander
    (back to the lens, partly out of frame at the side away from the hero, never over a face). Cards / pops keep k >= 1. guard_layout-checked."""
    j = 0
    close_run = 0
    last_fg = -9
    try:
        from . import guard_layout
    except Exception:  # noqa: BLE001
        guard_layout = None

    def safe(t: dict) -> bool:
        if guard_layout is None:
            return True
        try:
            return not guard_layout.check([t])
        except Exception:  # noqa: BLE001
            return True
    for i, s in enumerate(shots):
        if s.get("cam") or s.get("hud") or s.get("units") or s.get("journey") or s.get("hit") or int(s.get("n", 0)) < 18 or s.get("view") in AH_WORLD_SKIP_VIEWS:
            continue
        if int(s.get("a", 0)) == 0:
            continue                                                  # frame 0 stays the clear hook picture
        if any(c.get("fg") for c in s["chars"]):
            continue                                                  # an over-the-shoulder shot is already staged
        view = s.get("view") or "ms"
        if view in AH_WORLD_CLOSE_VIEWS and not s.get("act"):
            close_run += 1
            if close_run <= 1:
                j += 1
                continue                                              # a reaction beat: keep it close (the next one is forced wide)
        has_cards = bool(s.get("cards") or s.get("pops") or s.get("things"))
        other = next((c for c in s["chars"][1:] if c.get("who") and c.get("at")), None)
        flip = 1 if (i % 2 == 0) else -1
        if other is not None:
            flip = 1 if other["at"][0] > 0 else -1                    # the hero stands on the side away from the other person
        picked = None
        for step in range(len(AH_WORLD_CYCLE)):
            role, k, yaw, dy, dx = AH_WORLD_CYCLE[(j + step) % len(AH_WORLD_CYCLE)]
            if role == "close" and (close_run >= 1 or step):
                continue
            if view in AH_WORLD_FAR_VIEWS:
                k = min(k, 1.2)
            if role == "close" and has_cards:
                k = max(k, 1.0)
            sg = flip if (step == 0 or role != "close") else 1
            nar = AH_WORLD_NARROW.get(s.get("set"), 1.0)                # small rooms: the swung camera would end up behind the side wall
            yaw, dx = yaw * nar, dx * nar
            alt = {"k": round(k, 2), "yaw": round(sg * abs(yaw), 2), "dy": dy, "dx": round(sg * dx, 2)}
            tries = [alt]
            if role != "close":
                tries += [dict(alt, k=round(max(1.0, k - 0.2), 2), dx=round(alt["dx"] * 0.6, 2)), dict(alt, k=1.0, dx=round(alt["dx"] * 0.4, 2), yaw=round(alt["yaw"] * 0.5, 2))]
            hit = next((a for a in tries if safe(dict(s, alt=dict(a)))), None)
            if hit is not None:
                picked = (role, hit, j + step)
                break
        if picked is None:
            continue
        role, hit, jj = picked
        s["alt"] = dict(hit)
        j = jj + 1
        close_run = close_run + 1 if role == "close" else 0
        # a foreground person at the frame edge (the reference pachinko aisle): wide views of populated sets, never more than every 3rd shot
        if role == "wide" and not other and len(s["chars"]) <= 2 and i - last_fg >= 3 and s.get("set") in AH_FG_SETS and not (s.get("act") or {}).get("kind") in ("touchdown",):
            x = -0.84 * (1 if hit["dx"] > 0 else -1)                    # hero is on the opposite side of the look point
            s["chars"] = s["chars"][:1] + [{"look": AH_CROWD[(i + 2) % len(AH_CROWD)], "at": [0, 0, 0], "pose": "stand", "expr": "smile", "scale": 0.85, "fg": {"x": -x, "y": 0.0, "d": 4.6}}]
            if not safe(s):
                s["chars"] = s["chars"][:1]
            else:
                last_fg = i


AH_DIST_VIEWS = ["wide", "ms", "msL", "msR", "wideL", "wideR", "hi", "low", "face", "ws", "thirdL", "thirdR", "hi2", "wideLow"]
AH_DIST_ALTS = [(k, yaw, dy) for k in (1.0, 1.35, 1.8, 0.75, 0.55, 2.3) for yaw in (0.0, 0.45, -0.45, 0.8, -0.8, 0.2, -0.2) for dy in (0.0, 0.45, 0.9, 1.6, 2.4, -0.3)]


def ah_distinct(shots: list) -> None:
    """Dec 1 world look round 5 (Sam: no picture twice): every view change inside one place looks clearly different from the last two views of that
    place (facemap.pic_distinct: hero size x1.3, or 30 deg round the hero, or 12 deg camera pitch). A shot that repeats gets the cheapest change
    that is clearly different: another angle (swing yaw either side, up to ~60 deg), another height, another size, or (non-act shots) another view
    preset. Cards / pops / hero guards (guard_layout) must still pass; reaction close-ups never two in a row. Best effort: no candidate = unchanged."""
    try:
        from . import facemap, guard_layout
    except Exception:  # noqa: BLE001
        return
    sigs: list = [None] * len(shots)

    def ok_shot(s: dict) -> bool:
        return not (s.get("cam") or s.get("units") or s.get("journey")) and bool(s.get("chars"))      # round 6: POV math-card (hud) shots are re-framed too

    def sig(s: dict):
        return facemap.pic_sig(s, allow_hud=True) if ok_shot(s) else None

    def hud_clear(s: dict) -> bool:
        """round 6: under a math-card stack the hero's head box stays below the stack, inside the frame, body fully in frame, not tiny (start / middle / end)"""
        h = s.get("hud")
        if not h:
            return True
        n = max(1, int(s.get("n") or 1))
        for fr in sorted({int(s.get("a", 0)), int(s.get("a", 0)) + n // 2, int(s.get("a", 0)) + n - 1}):
            try:
                hv = facemap.hero_view(s, fr, allow_hud=True)
            except Exception:  # noqa: BLE001
                return False
            if hv is None or not hv.get("vis") or not hv.get("head_in") or not hv.get("head"):
                return False
            if hv["head"][1] < (1 - float(h.get("ndc", 1))) * 960.0 + 14 or (hv["frac"] < 0.6 and not hv["in"]) or hv["frac"] < 0.17:
                return False
        return True
    for i, s in enumerate(shots):
        sigs[i] = sig(s)
        if i == 0 or not ok_shot(s) or sigs[i] is None:
            continue
        prev = []
        for j in range(i - 1, max(-1, i - 3), -1):
            if shots[j].get("set") != s.get("set"):
                break
            prev.append(j)
        if not prev or all(facemap.pic_distinct(sigs[i], sigs[j]) for j in prev if sigs[j] is not None):
            continue
        base = s.get("alt") or {"k": 1.0, "yaw": 0.0, "dy": 0.0}
        views = ([s.get("view")] if s.get("act") else [s.get("view")] + [v for v in (_pov_views(s) if s.get("hud") else AH_DIST_VIEWS) if v != s.get("view") and not (v == "low" and s.get("set") in AH_NO_LOW)])
        cands = []
        for vi, v in enumerate(views):
            for (k, yaw, dy) in AH_DIST_ALTS:
                if abs(yaw) > 0.5 and s.get("set") in ("street", "town"):
                    continue                                   # a wide swing in a street ends up inside a building (177 @964: wall only)
                cost = vi * 1.2 + abs(k - base.get("k", 1.0)) + abs(dy - base.get("dy", 0.0)) * 0.5 + abs(yaw) * 0.6 + (0.4 if k < 1.0 else 0.0)
                cands.append((cost, vi, v, {"k": k, "yaw": yaw, "dy": dy, "dx": float(base.get("dx", 0.0)) * (1 if yaw >= 0 else -1) * 0.5}))
        cands.sort(key=lambda c: c[0])
        prev_close = any((sigs[j] or (0,))[0] >= 0.6 for j in prev)
        for cost, vi, v, alt in cands:
            t = dict(s, view=v, alt=dict(alt))
            g = sig(t)
            if g is None or not all(facemap.pic_distinct(g, sigs[j]) for j in prev if sigs[j] is not None):
                continue
            if g[0] >= 0.6 and prev_close:
                continue
            try:
                if guard_layout.check([t]) or not hud_clear(t):
                    continue
            except Exception:  # noqa: BLE001
                continue
            s["view"], s["alt"] = v, dict(alt)
            sigs[i] = g
            break


# Dec 1 world look round 6 (coordinator item 3): CUTAWAY INSERTS. When a sentence names an object (a held product, a sign / board, money, a phone) an
# occasional short insert view frames that object close (the hero is out of frame or only his body below the face, never a cropped face). At most
# 1 view in 6, never two inserts within 5 views, never on the first / last two views, an arrival, a running sports act or a POV rig. The insert is an
# explicit `cam` shot flagged `insert` (Ah.tsx skips the hero-in-frame guards for it, guard_layout skips the hero checks): a gentle push in on the object.
AH_INSERT_EVERY = 6
AH_INSERT_NO_SETS = {"stall"}                 # a post / counter stands between the lens and the object in the stall (198 @1124)


def _insert_targets(s: dict) -> list:
    """[(world point, size m, label)] of the named objects of a shot: held things / props and sign cards, nearest-to-hand first"""
    out: list = []
    for t in s.get("things") or []:
        at = t.get("at")
        if isinstance(at, (list, tuple)) and len(at) == 3 and not t.get("fg"):
            out.append((tuple(float(x) for x in at), max(0.3, float(t.get("fit") or 0.5)), "thing:" + str(t.get("name"))))
    for c in s.get("cards") or []:
        at = c.get("at")
        if isinstance(at, (list, tuple)) and len(at) == 3 and c.get("kind") not in ("paper", "tomb"):
            out.append((tuple(float(x) for x in at), max(0.8, float(c.get("w") or 1.6)), "card:" + str(c.get("text", ""))[:12]))
    return out


def _insert_cam(s: dict, tgt: tuple, size: float):
    """a close camera on `tgt` whose picture keeps the whole object inside the frame (upper-middle, above the caption band) and the hero's head either
    fully out of the frame or fully in it above the caption band and clear of the object. Returns {"from","to","look"} or None."""
    try:
        from . import facemap
    except Exception:  # noqa: BLE001
        return None
    fov = 44.0 if s.get("act") else 40.0
    tf = math.tan(math.radians(fov) / 2)
    d0 = max(1.25, size / (2 * tf * facemap._ASP * 0.6))
    rh = facemap.ROOM_HALF.get(s.get("set") or "")
    n = max(1, int(s.get("n") or 1))
    flip = 1 if (int(s.get("a", 0)) >> 1) & 1 else -1
    for fk in (1.0, 1.25, 0.85):
        for sgn in (flip, -flip):
            for yaw in (0.5, 0.3, 0.7):
                for dyl in (0.0, -0.3, -0.6, -0.9, -1.2):
                    d = d0 * fk
                    p = 0.1
                    to = (tgt[0] + sgn * d * math.sin(yaw) * math.cos(p), tgt[1] + d * math.sin(p), tgt[2] + d * math.cos(yaw) * math.cos(p))
                    fr = (tgt[0] + (to[0] - tgt[0]) * 1.12, tgt[1] + (to[1] - tgt[1]) * 1.12, tgt[2] + (to[2] - tgt[2]) * 1.12)
                    if rh and max(abs(fr[0]), abs(to[0])) > rh - 0.3:
                        continue
                    look = (tgt[0], tgt[1] + dyl, tgt[2])
                    t = dict(s, cam={"from": list(fr), "to": list(to), "look": list(look)}, insert=True)
                    t.pop("alt", None)
                    ok = True
                    for fi in sorted({int(s.get("a", 0)), int(s.get("a", 0)) + n // 2, int(s.get("a", 0)) + n - 1}):
                        u = facemap._ease((fi - int(s.get("a", 0))) / max(1, n - 1))
                        pos, lk, fv = facemap._camof(t, u)
                        cam = facemap.Cam(pos, lk, fv)
                        hs = size / 2
                        pts = [cam.project((tgt[0] + sx * hs * 0.8, tgt[1] + sy * hs * 0.5, tgt[2])) for sx in (-1, 1) for sy in (-1, 1)]
                        if any(q is None for q in pts):
                            ok = False
                            break
                        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
                        if min(xs) < 0.06 * facemap.W or max(xs) > 0.94 * facemap.W or min(ys) < 0.14 * facemap.H or max(ys) > 0.6 * facemap.H:
                            ok = False
                            break
                        hv = facemap.hero_view(t, fi)
                        hb = (hv or {}).get("head")
                        if hv and hv.get("vis") and hb:
                            out = hb[2] < 0 or hb[0] > facemap.W or hb[3] < 0 or hb[1] > facemap.H
                            bb = hv.get("body")
                            if out and bb:   # Dec 2 (r6 201 "one fountain"): the head left the frame but a giant headless torso filled the top: the body must leave too
                                ix = max(0.0, min(bb[2], facemap.W) - max(bb[0], 0.0))
                                iy = max(0.0, min(bb[3], facemap.H) - max(bb[1], 0.0))
                                out = ix * iy < 0.04 * facemap.W * facemap.H
                            inside = hb[0] >= 0.04 * facemap.W and hb[2] <= 0.96 * facemap.W and hb[1] >= 0.03 * facemap.H and hb[3] <= 0.64 * facemap.H
                            clear = hb[2] < min(xs) or hb[0] > max(xs) or hb[3] < min(ys) or hb[1] > max(ys)
                            if not (out or (inside and clear)):
                                ok = False
                                break
                    if ok:
                        return {"from": [round(x, 3) for x in fr], "to": [round(x, 3) for x in to], "look": [round(x, 3) for x in look]}
    return None


def ah_cutaway(shots: list) -> None:
    last = -99
    done = 0
    cap = len(shots) // AH_INSERT_EVERY
    for i, s in enumerate(shots):
        if done >= cap or i < 2 or i >= len(shots) - 2 or i - last <= AH_INSERT_EVERY - 1:
            continue
        if (s.get("cam") or s.get("hud") or s.get("units") or s.get("journey") or s.get("arr") or s.get("hit") or s.get("_outro") or s.get("_outro_f")
                or s.get("view") in ("hook", "top") or int(s.get("n", 0)) < 26 or not s.get("chars") or shots[i - 1].get("insert") or shots[i - 1].get("cam")):
            continue
        k = (s.get("act") or {}).get("kind")
        if k and facemap_has_popup(k):
            continue
        if s.get("build"):
            continue                                               # Dec 4 (222 LEGO box shot: an object close-up put the hero's huge back in the lens): the buildroom frames its own shots
        if shots[i - 1].get("set") != s.get("set") or s.get("set") in AH_INSERT_NO_SETS:
            continue                                               # an insert belongs inside a place, not on the arrival
        pref = "card" if done % 2 else "thing"                  # alternate the subject: a sign close-up, then a product close-up
        for tgt, size, _lab in sorted(_insert_targets(s), key=lambda q: 0 if q[2].startswith(pref) else 1):
            cam = _insert_cam(s, tgt, size)
            if cam:
                s["cam"], s["insert"] = cam, True
                s.pop("alt", None)
                last = i
                done += 1
                break


def facemap_has_popup(kind: str) -> bool:
    try:
        from . import facemap
        return facemap.has_popup(kind) and kind not in facemap._STILL_ACTS
    except Exception:  # noqa: BLE001
        return False


def ah_one_plate(shots: list) -> None:
    """Dec 1 world look round 3 (coordinator gap 4: LARAMI + 1989 hung as two plates): a shot has ONE plate. Two cards merge into one sign board
    (name line + number line), a card's small sub-line is drawn on the same plate (cards.ts)."""
    for s in shots:
        cards = s.get("cards") or []
        if len(cards) < 2:
            continue
        name = next((c for c in cards if c.get("kind") == "sign"), cards[0])
        rest = [c for c in cards if c is not name]
        lines = [str(name.get("text", ""))] + [str(c.get("text", "")) for c in rest if c.get("text")]
        merged = {"text": "\n".join(lines), "kind": "sign", "bg": name.get("bg") or "#241726", "fg": name.get("fg") or "#ffffff",
                  "at": list(name.get("at") or [0.0, 3.2, -0.7]), "w": max(float(name.get("w") or 1.0), 1.2)}
        if name.get("sub"):
            merged["sub"] = name["sub"]
        merged["at"][1] = min(float(c["at"][1]) for c in cards if c.get("at")) + 0.25 if any(c.get("at") for c in cards) else merged["at"][1]
        s["cards"] = [merged]


def ah_camera(shots: list) -> None:
    """Dec 1 world look (helper B): a shot that arrives in a NEW place (set differs from the shot before) is flagged `arr`: Ah.tsx opens it on a high
    pulled-back establishing view and cranes down into its own pose (pipeline/facemap.py mirrors it). Only ordinary shots (no act / POV rig / explicit camera)."""
    for i in range(1, len(shots)):
        s, p = shots[i], shots[i - 1]
        if s.get("set") == p.get("set") or s.get("cam") or s.get("hud") or s.get("units") or s.get("journey") or s.get("hit"):
            continue
        if int(s.get("n", 0)) >= 36 and (s.get("view") or "ms") not in ("hook", "top"):
            s["arr"] = True


def ah_name_sign(shots: list, plan: dict) -> None:
    """Dec 1 world look: no yellow name banner at the top; who the Short is about is a sign standing in the world (a billboard that writes
    itself) in the first shot after the hook-title cut. Never when that shot already has 4 pops or already says the name."""
    try:
        from . import aivideo
        nm = str(((aivideo.script_for(str(plan.get("slug") or "")) or {}).get("name_card") or "")).strip()
    except Exception:  # noqa: BLE001
        nm = ""
    if not nm or "pov" in plan or len(shots) < 2 or len(nm) > 24 or len(nm.split()) > 3 or nm.lower().startswith("you") or os.environ.get("NAME_BANNER") == "on":
        return
    sh = shots[1]
    pops = sh.setdefault("pops", [])
    have = " ".join(str(c.get("text", "")) for c in (sh.get("cards") or []) + pops).upper()
    if len(pops) >= 4 or nm.upper() in have:
        return
    pops.insert(0, {"kind": "sign", "text": nm.upper(), "bg": "#f2b630", "fg": "#1b1b22", "f": sh["a"] + 8})


def ah_motif(shots: list, plan: dict) -> None:
    """Dec 1 world look (Stickman's cat, Ricks' sunglasses seller): a small payoff detail planted early and paid off at the end.
    Script: "motif": {"thing": "<library model or word>", "plant": <sentence index, default 1>}. The thing pops in the world on the planted
    sentence (a model pop above the hero) and comes back in the LAST view of the Short, held in the hero's hand (the callback)."""
    try:
        from . import aivideo
        mot = (aivideo.script_for(str(plan.get("slug") or "")) or {}).get("motif")
    except Exception:  # noqa: BLE001
        mot = None
    if not isinstance(mot, dict) or not mot.get("thing") or "pov" in plan or len(shots) < 3:
        return
    word = str(mot["thing"]).lower().replace(" ", "")
    nm = ah_models().get(word) or (ah_words_to_models(word) or [None])[0]
    if not nm:
        return
    want = int(mot.get("plant", 1))
    plant = next((s for s in shots[1:-1] if s.get("_k", 0) >= want and len(s.get("pops") or []) < 4), None)
    if plant is not None:
        plant.setdefault("pops", []).insert(0, {"kind": "model", "model": nm, "f": plant["a"] + 10})
    last = shots[-1]
    if last["set"] != shots[0]["set"] and not last.get("act") and "cam" not in last and shots[0]["set"] not in AH_NO_LOW and shots[0]["set"] != "space":
        last["set"] = shots[0]["set"]                  # the callback happens where the story began
    if not any(t.get("name") == nm for t in last.get("things") or []):
        last["things"] = [{"name": nm, "at": [0.55, 0.85, 0.55], "fit": 0.5}] + [t for t in (last.get("things") or [])][:1]


AH_CURRENCY = [("€", r"€|\beuros?\b"), ("£", r"£|\bpounds? sterling\b|\bquid\b"), ("¥", r"¥|\byen\b"), ("₹", r"₹|\brupees?\b")]


def ah_currency(txt: str) -> str:
    """the money sign a Short talks in: the first currency the words name wins; dollars (or none) stay $"""
    hits = [(m.start(), sym) for sym, rx in AH_CURRENCY for m in [re.search(rx, txt, re.I)] if m]
    usd = re.search(r"\$|\bdollars?\b", txt, re.I)
    if not hits or (usd and usd.start() < min(hits)[0]):
        return "$"
    return min(hits)[1]


# Dec 3 build format round 2: a build Short never has a shot without an action: the hero USES the newest piece of the room
PIECE_ACT = [(r"mini_town", "place_model"), (r"name_sign", "hang_sign"), (r"theme_park", "place_model"), (r"prod_", "show_product"), (r"hot_dog|burger|pizza|ice_cream|coffee|donut|chicken|fries|soda|cake|sandwich|cookie|taco|burrito|bowl", "eat_bite"), (r"workbench|bench|carpent|sawhorse", "sand_wood"), (r"mould|molding|machine", "mould_bricks"), (r"camera", "mocap_suit"), (r"counter|register", "push_button"), (r"cart|trolley|cash|safe", "cash_cart"), (r"ribbon|gate|arch", "cut_ribbon"), (r"\bbox\b|box_|_box|crate", "carry_box"),
             (r"desk|pcmonitor|computer|laptop", "type_code"), (r"worker|team|crew|staff", "high_five"), (r"flatscreen|screen|map|board|poster", "point_map")]
BUILD_USE_ACTS = ("type_code", "point_map", "mocap_suit", "watch_counter", "carry_box", "hand_disc", "open_door", "high_five", "push_button", "cut_ribbon", "cash_cart", "sand_wood", "mould_bricks", "staff_in", "eat_bite", "hang_sign", "place_model", "show_product", "play_game", "home_cheer", "sign_at_desk", "slap_card", "raise_trophy", "bump_screen", "clean_ocean", "pump_well", "plant_tree")
# an act that is only standing / feeling (emote, cheer, pose) is never a build act: every buildroom shot USES the piece with its hands
BUILD_IDLE_ACTS = ("stand", "idle", "none", "cheer", "wave", "talk", "shrug", "think", "arms_wide_big", "fistpump", "dance", "laugh", "shock", "pose", "emote")


def build_idle_errors(shots: list) -> list[str]:
    """Plan check (fails the build): every buildroom shot has a hands-on act from BUILD_USE_ACTS; stand / emote / cheer acts are errors."""
    out = []
    for i, s in enumerate(shots):
        if not s.get("build"):
            continue
        k = (s.get("act") or {}).get("kind") if isinstance(s.get("act"), dict) else s.get("act")
        if not k or k in BUILD_IDLE_ACTS or k not in BUILD_USE_ACTS:
            out.append(f"buildroom shot {i} (frame {s.get('a')}): act {k!r} is idle, give it a hands-on act ({', '.join(BUILD_USE_ACTS)})")
    return out

def shot_signature(s: dict) -> tuple:
    """Dec 4 (Chipotle: near-identical consecutive frames): what a viewer SEES of a room shot = camera preset + framing + main act + main prop (all plan data, no pixels)."""
    alt, act, b = s.get("alt") or {}, s.get("act") if isinstance(s.get("act"), dict) else {"kind": s.get("act")}, s.get("build") or {}
    q = lambda v, st=0.25: round(float(v or 0) / st) * st
    prop = ((b.get("pieces") or [{}])[-1] or {}).get("name")
    return (s.get("view"), q(alt.get("k", 1.0)), q(alt.get("yaw")), q(alt.get("dy")), act.get("kind"), q(act.get("zoom", 1.0)), q(act.get("side"), 0.5), act.get("pins"), prop)


def repeated_shot_errors(shots: list) -> list[str]:
    """Two CONSECUTIVE room shots with the same signature are the same picture twice: the planner varies the camera or the act (ah_build), this reports any that remain."""
    out, prev = [], None
    for i, s in enumerate(shots):
        if not s.get("build"):
            prev = None
            continue
        sig = shot_signature(s)
        if prev is not None and sig == prev:
            out.append(f"repeated_shot: shot {i} (frame {s.get('a')}) has the same camera preset, framing, act and prop as shot {i - 1}")
        prev = sig
    return out + similar_shot_errors(shots)


_VIEW_CLASS = {"ws": 2, "wide": 2, "wideL": 2, "wideR": 2, "hi": 2, "cu": 0, "face": 0, "low": 0}
_VIEW_YAW = {"msL": -0.4, "msR": 0.4, "wideL": -0.45, "wideR": 0.45}
YAW_APART = 0.436      # 25 degrees


def shot_zone(s: dict) -> str:
    """the LIVE place-track zone a room shot is filmed in ("" = his home room / no zone)"""
    return str(((s.get("build") or {}).get("theme") or {}).get("zone") or "")


def shot_look(s: dict) -> tuple[float, int]:
    """(camera angle in rad, size class 0 close / 1 medium / 2 wide) of a shot: what the viewer sees, from plan data (view preset + alt swing / distance)"""
    alt = s.get("alt") or {}
    acted = bool(s.get("act")) and not s.get("cam")      # an act shot is filmed from its OWN act view (the plan's `view` is ignored): only alt moves its camera
    cls = 1 if acted else _VIEW_CLASS.get(s.get("view") or "ms", 1)
    k = float(alt.get("k", 1.0) or 1.0)
    cls = max(0, min(2, cls + (1 if k >= 1.15 else -1 if k <= 0.8 else 0)))
    return float(alt.get("yaw") or 0.0) + (0.0 if acted else _VIEW_YAW.get(s.get("view") or "", 0.0)), cls


def _similar(a: dict, b: dict) -> bool:
    """Dec 7 (Sam: no picture twice): two shots look alike unless the camera angle differs >= 25 deg, OR the size class differs, OR one of them is a product insert"""
    if (a.get("act") or {}).get("pins") or (b.get("act") or {}).get("pins") or a.get("cam") or b.get("cam") or a.get("pic") or b.get("pic"):
        return False
    if a.get("set") != b.get("set"):      # a different place is a different picture (the street door shot after the room shots)
        return False
    if shot_zone(a) != shot_zone(b):      # Dec 9: another zone of his world (backstage / studio / bus ...) is another place
        return False
    ya, ca = shot_look(a)
    yb, cb = shot_look(b)
    return ca == cb and abs(ya - yb) < YAW_APART


def similar_shot_errors(shots: list) -> list[str]:
    out = []
    for i, s in enumerate(shots):
        for j in (i - 1, i - 2):
            if j >= 0 and _similar(s, shots[j]):
                out.append(f"similar_shot: shot {i} (frame {s.get('a')}) looks like shot {j}: same size class and camera angle within 25 deg (and neither is an insert)")
                break
    return out


def vary_similar_shots(shots: list, kmax: float = 1.2, lookback: int = 2) -> int:
    """planner fix for similar_shot: change the size class first (wide <-> medium <-> close), else swing the camera >= 25 deg; the closing door shot keeps its own framing; returns how many shots changed"""
    n = 0
    for i, s in enumerate(shots):
        if s.get("cam") or (s.get("act") or {}).get("pins") or not (s.get("act") or s.get("build")):
            continue
        prevs = [shots[j] for j in range(max(0, i - lookback), i)]      # Dec 8: a LIVE reel compares each shot with ALL earlier ones (lookback = the whole reel); the previous TWO stay a hard rule
        prev2 = [shots[j] for j in (i - 1, i - 2) if j >= 0]
        if not any(_similar(s, q) for q in prevs):
            continue
        alt0 = dict(s.get("alt") or {"k": 1.0, "yaw": 0.0, "dy": 0.0, "dx": 0.0})
        fallback = None
        kmin, door = (0.6 if i == len(shots) - 1 else 0.7), (s.get("act") or {}).get("kind") == "open_door"      # a door shot keeps its camera on the street side: size changes only
        for k, yaw in ([(kmin, None), (kmax, None)] if i == len(shots) - 1 else [(kmax, None), (kmin, None)]) + ([] if door else [(None, 0.5), (None, -0.5), (kmax, 0.5), (kmax, -0.5), (kmin, 0.5), (kmin, -0.5)]):
            alt = {**alt0, "k": k if k is not None else alt0.get("k", 1.0), "yaw": yaw if yaw is not None else alt0.get("yaw", 0.0)}
            trial = {**s, "alt": alt}
            if not any(_similar(trial, q) for q in prevs):
                s["alt"] = alt
                n += 1
                break
            if fallback is None and not any(_similar(trial, q) for q in prev2):
                fallback = alt
        else:
            if fallback is not None and any(_similar(s, q) for q in prev2):
                s["alt"] = fallback
                n += 1
    return n


PIC_PERFORM = ("sing_stage", "guitar")                       # acts played FOR an audience: the crowd pictures apply
PIC_ORDER = {True: ["wide", "face", "hand", "crowd", "prop"], False: ["wide", "face", "prop"]}      # (a hand insert exists only for the performance acts: guitar strumming, mic held; Dec 7)
PIC_POPUP_ACTS = ("count_cash", "throw_cash")             # acts with a floating popup word ("CHA-CHING!"): a close picture would cut it, so only the opening wide applies
PIC_AWARD_RX = re.compile(r"\b(awards?|trophy|trophies|grammys?|oscars?|won|wins?|winner|prizes?|champions?|medals?|titles?|album of the year)\b", re.I)
PIC_PROP_OWN = [(re.compile(r"\b(guitar|acoustic|strum\w*|chords?)\b", re.I), "guitar"), (re.compile(r"\b(sing\w*|songs?|mic|vocals?|albums?|perform\w*|concerts?|shows?|tours?)\b", re.I), "mic")]
PROP_NAMED = [(re.compile(r"\b(guitars?|acoustic)\b", re.I), "guitar"), (re.compile(r"\b(mics?|microphones?)\b", re.I), "mic")]      # Dec 8: the line must NAME the object for a prop picture (an empty mic stand on "149 shows" was a shot with nobody in it)

# Dec 8 (Sam, Taylor 5: five wides of one stage, the same mic close-up twice): the reel keeps a LEDGER. Every wide / crowd picture takes the next UNUSED variant of these tables
# (camera azimuth a round him, distance k, height h, where he stands in the frame sx), so no two wides share (side, size, background zone, hero position); the gate (quality_gates.wide_combo) checks the same key
WIDE_VARIANTS = [{"a": 0.42, "k": 1.0, "h": 1.0, "sx": 0.0}, {"a": -0.42, "k": 1.0, "h": 1.0, "sx": 0.0}, {"a": 0.9, "k": 0.85, "h": 1.0, "sx": -0.5}, {"a": -0.9, "k": 0.85, "h": 1.0, "sx": 0.5}, {"a": 0.15, "k": 0.8, "h": 0.9, "sx": 0.5}, {"a": -0.1, "k": 0.7, "h": 0.8, "sx": -0.5}]      # Dec 11 (L7: the two k 1.0 entries stay so the variety ledger sees the same wide combos; framing_rules.fix at the end of the plan brings them to k 0.88 = hero >= 40% predicted, see tests) (LIVE round 4): no variant is far (k <= 1.0: the old 1.3 left him 28% tall) or steep (lens elevation <= 33 deg: framing_rules.PIC_EL_MAX)
CROWD_VARIANTS = [{"a": 0.05, "k": 1.0, "h": 1.0, "sx": 0.0}, {"a": 0.45, "k": 0.9, "h": 0.95, "sx": -0.5}, {"a": -0.45, "k": 1.1, "h": 1.05, "sx": 0.5}, {"a": -0.8, "k": 1.0, "h": 1.0, "sx": 0.0}]
FACE_VARIANTS = [{"an": 0.3, "dk": 1.0, "sx": 0.0}, {"an": -0.6, "dk": 1.3, "sx": 0.6}, {"an": 0.9, "dk": 1.25, "sx": -0.6}, {"an": -1.0, "dk": 1.0, "sx": 0.0}]


def face_next(start: int, kind) -> int | None:
    """Dec 11 (L9, oprah 4 / 13): the next ledger face variant (index >= start, below FACE_MAX) whose camera side is clear of the act's big prop / partner (framing_rules.FACE_AN_MIN); None = no face picture left for this act"""
    return next((k for k in range(start, min(FACE_MAX, len(FACE_VARIANTS))) if framing_rules.face_ok(kind, FACE_VARIANTS[k])), None)

# Dec 8: "mid" pictures = the act's cut filmed from a really different place (side-on, low, high, close side) when a line has no wide / face / insert left in stock; they are not capped like wides (key: azimuth / height / size)
MID_VARIANTS = [{"a": 0.8, "k": 0.5, "h": 0.5, "sx": 1.0}, {"a": -0.8, "k": 0.5, "h": 0.4, "sx": -1.0}, {"a": 0.0, "k": 0.4, "h": 0.25, "sx": 0.0}, {"a": 0.5, "k": 0.58, "h": 0.7, "sx": -1.0}, {"a": -0.5, "k": 0.58, "h": 0.7, "sx": 1.0}, {"a": 0.0, "k": 0.45, "h": 0.45, "sx": 0.8}]      # Dec 11 (taylor 8 / 10, messi 10: h 1.3 and k 0.3 / 0.7 put the lens 44-46 deg above him = the top of his head): every mid keeps the lens under 33 deg
FACE_MAX = 2      # face pictures per reel
LIVE_INSERT_OBJS = {"sing_stage": ["mic", "guitar"], "guitar": ["guitar", "mic"], "count_cash": ["cash"]}      # the objects a hand insert of that act can show (renderer: act.obj); each object is filmed ONCE per reel


def live_insert_obj(kind: str, text: str, used: set) -> str | None:
    """the insert object for a hand cut of this act: the one the line names first, else the act's own; an object already shown in this reel is never filmed again (None = no insert left)"""
    own = [w for rx, w in PROP_NAMED if rx.search(text or "") and w in LIVE_INSERT_OBJS.get(kind, [])]
    order = own + [w for w in LIVE_INSERT_OBJS.get(kind, []) if w not in own]
    return next((w for w in order if w not in used), None)


def live_prop_for(kind: str, text: str, pk: int) -> tuple[str, bool]:
    """Dec 7 (Sam, Taylor: a trophy close-up on "It ends in Vancouver"): a prop cut films the LINE'S OWN prop; the trophy only on an award line. Returns (piece name, award line?)
    Dec 8: only an object the line NAMES (guitar / mic / an award word) gets a prop picture: "" = none"""
    if PIC_AWARD_RX.search(text or ""):
        return "trophy", True
    if kind not in PIC_PERFORM:
        return "", False      # the renderer picks the act's own piece (desk, screen, cash ...)
    own = [w for rx, w in PROP_NAMED if rx.search(text or "")]
    return (own[pk % len(own)] if own else ""), False


PIC_NO_CARD = ("face", "hand", "prop")                       # a close picture leaves the figure card to the wide cuts of its line


def live_cards_once(shots: list) -> int:
    """Dec 8 (Sam, Taylor 5: the "149 SHOWS" card on shots 8 and 11): each figure card plays ONCE per reel, on the first cut that shows it; later cuts drop it. Returns how many were dropped."""
    seen, n = set(), 0
    for s in shots:
        keep = []
        for c in s.get("cards") or []:
            k = (str(c.get("text") or "").strip().lower(), str(c.get("sub") or "").strip().lower())
            if k[0] and k in seen:
                n += 1
                continue
            seen.add(k); keep.append(c)
        if len(keep) != len(s.get("cards") or []):
            s["cards"] = keep
    return n


LIVE_HOOK_F = 52      # Ah.tsx HOOK_F: the first shot's card pop waits for the hook title (min(HOOK_F, shot length) frames)
CARD_PLAIN_PICS = (None, "wide", "crowd", "mid")


def live_card_w(card: dict) -> float:
    """Dec 12 (L35, osaka 10 / 17, kelly 10: 'WORLD NO. 1' / '$34 MILLION' / 'ALMOST 400' on the 1.4 m plate = 5.0 - 5.3% of the frame height, the gate wants 6%, and +20% in the last autofix round still left 5.8 - 6.0%): the biggest line of a card is WIDTH-limited,
    so its letters grow with the plate and shrink with the character count (measured: 11 characters at w 1.4 = 5.0%). The plate is sized at plan time for 6.6% (cards.ts fits the letters to the plate), 1.4 m for a short text, never past 1.85 (a plate over the head / out of the frame
    is card_on_face / card_hidden)."""
    t = str(card.get("text") or "").strip()
    lines = [x.strip() for x in t.split(chr(10))]
    if len(lines) == 1 and not card.get("sub") and len(t) >= 13:
        ws = t.split(); lines = [" ".join(ws[:len(ws) // 2 or 1]), " ".join(ws[len(ws) // 2 or 1:])]      # (cards.ts breaks a long plain text in two)
    sn = re.match(r"^([$€£]?\d[\d.,]*[%kKmMbB]?)\s+([^\d\n]+)$", t)
    n0 = max([len(sn.group(1))] if (sn and len(lines) == 1 and card.get("kind") == "screen") else [len(x) for x in lines] or [0])
    return round(min(1.85, max(1.4, 1.4 * 6.6 / 5.0 * n0 / 11.0)), 2)


def live_card_after_hook(shots: list) -> int:
    """Dec 11 (jokic 0 / oprah 0, cloud 48717244822: card_hidden at frames 10 and 25): the renderer holds the first shot's card until the hook title has left (Ah.tsx: the pop starts at min(52, n) frames), the title stays up for the
    whole first cut (<= 1.7 s) and the gate looks at 25% / 60% of the shot: a card planned on shot 0 is NEVER on screen at a gate frame. It moves to the first following cut of the same line that can show it (contiguous, no card, no
    insert / pins / hud, a plain act or wide picture, >= 30 frames). Returns 1 when it moved."""
    if len(shots) < 2 or not shots[0].get("cards") or shots[0].get("hud") or (shots[0].get("act") or {}).get("pins"):
        return 0
    end, txt = shots[0]["a"] + shots[0]["n"], shots[0].get("_txt")
    for q in range(1, min(4, len(shots))):
        t = shots[q]
        if t["a"] != end:
            break
        end = t["a"] + t["n"]
        if txt is not None and t.get("_txt") not in (None, txt):
            break      # a new line: its own card
        same = [c for c in t.get("cards") or [] if (c.get("text"), c.get("sub")) in {(x.get("text"), x.get("sub")) for x in shots[0]["cards"]}]      # the opening take's copy of the same card (ah_open deep-copies it onto every part)
        if (t.get("cards") and not same) or t.get("hud") or (t.get("act") or {}).get("pins") or t.get("cam") or t.get("pic") not in CARD_PLAIN_PICS or (t.get("insert") and not t.get("pic")) or int(t.get("n", 0)) < 30 or not t.get("chars"):
            continue
        t["cards"], shots[0]["cards"] = (t["cards"] if same else shots[0]["cards"]), []
        return 1
    return 0


LIVE_MID_MAX = 3      # Dec 10 (Taylor: 6 mid pictures = 3 repeated_shot, they share one look whatever the zone): the last-resort mid picture is capped, later cuts keep the act's own framing (the place track gives them another zone / side / size)


def live_picture_cycle(shots: list) -> int:
    """Dec 7 (Sam, Taylor: shots 1-4 and 9-11 were the same picture): a LINE cut into 3+ shots of one act cycles through REALLY different pictures, not the same framing nudged:
    a wide of the stage with the crowd / a close-up of the face / an insert of the hand / a crowd POV toward the stage / the prop (renderer: Ah.tsx camOf `pic`, solved from the real hero
    + piece positions). The first cut of a line keeps the act's own framing; the order rotates per line, so two lines of the same act do not open the same way.
    Dec 8 (Sam, Taylor 5): the cycle is ONE LEDGER for the whole reel: wides + crowd POVs are capped (a reel is not five shots of one stage) and each takes a new unused camera variant; a face picture takes the
    next unused face variant; a hand insert takes an object not filmed yet (mic / guitar / cash fan: a different OBJECT each time, never the same close-up twice); a prop picture only for an object the line names;
    a figure card plays once. When a picture type has run out the cut keeps the act's own framing (the camera then varies by angle / size, vary_similar_shots). Returns how many cuts changed."""
    n, i, gi, npk = 0, 0, 0, {}
    led = {"wide": 0, "crowd": 0, "face": 0, "mid": 0, "objs": set(), "props": set()}
    n_lines = sum(1 for k, s in enumerate(shots) if s.get("cards") and (k == 0 or not shots[k - 1].get("cards") or shots[k - 1]["cards"][0].get("text") != s["cards"][0].get("text")))
    gc = [0]      # carded lines seen so far
    wide_cap = max(3, n_lines + 1)      # wides + crowd POVs together (every carded line opens on one wide)
    while i < len(shots):
        s = shots[i]
        kind = (s.get("act") or {}).get("kind")
        j = i
        while j + 1 < len(shots) and shots[j + 1].get("build") and (shots[j + 1].get("act") or {}).get("kind") == kind and shots[j + 1].get("set") == s.get("set"):
            j += 1
        if s.get("build") and kind and kind != "open_door" and j - i >= 2 and not any(shots[q].get("cam") or (shots[q].get("act") or {}).get("pins") for q in range(i, j + 1)):
            crowd = kind in PIC_PERFORM
            order = list(PIC_ORDER[crowd])
            if kind in PIC_POPUP_ACTS:
                order = ["face", "hand", "wide"]      # counting cash: his face / the cash fan insert / a wide of the stage (the popup word shows on the wide cuts only)
            carded = bool(s.get("cards"))      # a line with a figure card OPENS on the wide: the face is small there, so the big card has a free top band
            if carded:
                gc[0] += 1
            if carded and kind not in PIC_POPUP_ACTS:
                order = [t for t in order if t != "wide"]
            if kind in PIC_POPUP_ACTS:
                for q in range(i + 1, j + 1):      # the card stays on the opening cut only: the later cuts are close pictures
                    shots[q]["cards"] = []
            r = (gi * 2) % len(order) if order else 0      # each line of the same act starts one step further round the cycle
            order = order[r:] + order[:r]

            solo_wide = kind not in PIC_PERFORM and all(framing_rules.pic_banned(x, kind) for x in ("face", "mid"))      # Dec 11 (L25, serena 10-12: a 3-cut paint_banner line had no picture left, its face + mid are banned and the reel's wides were spent): an act whose ONLY legal picture is the wide may take wides past the reel's cap (each still a new camera variant)

            def wide_ok(t):      # (the wides still owed to the carded lines to come are kept back)
                return led[t] < len(WIDE_VARIANTS if t == "wide" else CROWD_VARIANTS) and (solo_wide or led["wide"] + led["crowd"] + max(0, n_lines - gc[0]) < wide_cap)

            if carded:
                if led["wide"] + led["crowd"] < wide_cap and led["wide"] < len(WIDE_VARIANTS):
                    s["pic"], s["insert"] = "wide", True
                    s["wr"] = dict(WIDE_VARIANTS[led["wide"]]); led["wide"] += 1
                    s["pk"] = npk.get("wide", 0); npk["wide"] = s["pk"] + 1
                    s.pop("alt", None); s.pop("cam", None)
                    if crowd:
                        s["crowd"] = True
                    n += 1
            for q in range(i + 1, j + 1 if order else i + 1):
                x = shots[q]
                txt = str(x.get("_txt") or "")
                x["cards"] = []      # (Dec 8) a figure card stays on the line's opening cut only
                ptype, obj, pw, award = None, None, "", False
                for step in range(len(order)):      # the first picture type of the rotation that this reel still has in stock
                    t = order[(q - i - 1 + step) % len(order)]
                    if t in ("wide", "crowd", "face", "mid", "prop") and framing_rules.pic_banned(t, kind):      # Dec 11 (L13): a seated work act is filmed by its own cut
                        continue
                    if t in ("wide", "crowd"):
                        if wide_ok(t):
                            ptype = t
                    elif t == "face":
                        if face_next(led["face"], kind) is not None and kind not in framing_rules.PIC_NO_FACE:      # Dec 10 (jokic 6): never for an act whose prop passes in front of his face
                            ptype = t
                    elif t == "hand":
                        obj = live_insert_obj(kind, txt, led["objs"])
                        if obj:
                            ptype = t
                    elif t == "prop":
                        pw, award = live_prop_for(kind, txt, npk.get("prop", 0))
                        if pw in led["props"]:
                            pw = ""      # Dec 9 (Messi: three close-ups of the same trophy = repeated_shot): each prop is filmed ONCE per reel
                        if pw:
                            ptype = t
                    if ptype:
                        break
                if not ptype and led["mid"] < min(LIVE_MID_MAX, len(MID_VARIANTS)) and not framing_rules.pic_banned("mid", kind) and not any(shots[q2].get("pic") == "mid" and q2 != q for q2 in range(i, j + 1)) and not (q > i and shots[q - 1].get("pic") in HERO_TYPES):      # (and never right after a face / mid cut: a face and a mid are alike unless the camera sides are opposite = act_type_repeat taylor 9)      # Dec 11 (L16, taylor 9 / 10): a line takes ONE mid (two mids of one act are the same shot type = act_type_repeat)
                    ptype = "mid"      # nothing else in stock: the act's cut from a really different place (side-on / low / high)
                if not ptype:
                    continue      # nothing left in stock: this cut keeps the act's own framing (a new angle / size from vary_similar_shots)
                x["pic"], x["insert"] = ptype, True
                x.pop("alt", None); x.pop("cam", None)
                x["pk"] = npk.get(ptype, 0)      # the nth cut of this picture type: a different piece / the other hand / the other side
                npk[ptype] = x["pk"] + 1
                if ptype == "mid":
                    x["wr"] = dict(MID_VARIANTS[led["mid"]]); led["mid"] += 1
                elif ptype in ("wide", "crowd"):
                    tab = WIDE_VARIANTS if ptype == "wide" else CROWD_VARIANTS
                    x["wr"] = dict(tab[led[ptype]]); led[ptype] += 1
                    if crowd:
                        x["crowd"] = True
                elif ptype == "face":
                    fi = face_next(led["face"], kind); x["fr"] = dict(FACE_VARIANTS[fi]); led["face"] = fi + 1
                elif ptype == "hand":      # Dec 7 (Sam, Taylor: a giant guitar body filled the frame): a hand cut is the shared INSERT RIG (act.pins): forearms from the bottom doing the act, the object >= 15% of the frame
                    x.pop("pic", None)      # Dec 8: the object (mic / guitar / cash fan) is a NEW one for this reel
                    led["objs"].add(obj)
                    x["act"] = {**(x.get("act") or {}), "pins": 1 + (len(led["objs"]) % 2), "obj": obj}
                elif ptype == "prop":
                    x["pw"], x["award"] = pw, award
                    led["props"].add(pw)
                    x["obj_line"] = True      # the line names this object as its subject: a picture of it with nobody in it is allowed
                if ptype in PIC_NO_CARD:
                    x["things"] = []
                n += 1
            gi += 1
        i = j + 1
    return n


from .room_kits import ZONE_LIGHT as ZONE_DIM, FACE_LIGHT_K, FACE_ZONE_MIN, skin_luma, zone_face_luma      # noqa: E402  (the zone light strengths + the face-luma model live in room_kits: live_zones needs them)


def zone_sport(script: dict | None, hero: dict | None) -> str | None:
    """Dec 10 (Jokic: his field zone was a green football pitch): the hero's sport for the field zone's floor (ah_actions.detect_sport on the script's role line, name, words and sets; None for a non-athlete)"""
    script = script or {}
    sets = {sc.get("visual", {}).get("set") for sc in script.get("scenes", []) if isinstance(sc, dict)}
    athlete = bool(sets & {"court", "pitch", "field", "diamond", "gridiron", "tennis", "golf", "pool", "rink"}) or (hero or {}).get("kit") in ("bball", "soccer", "baseball", "football")
    alltxt = " ".join(str(sc.get("text") or sc.get("line") or "") for sc in script.get("scenes", []) if isinstance(sc, dict))
    role_line = " ".join(str(script.get(k) or "") for k in ("name_card", "name_sub"))
    try:
        return ah_actions.detect_sport(role_line, ah_hero_tokens(script, {"slug": script.get("slug")}), alltxt, {x for x in sets if x}, athlete, {})
    except Exception:  # noqa: BLE001
        return None


ZONE_AUDIENCE = ("field", "press")      # zones where a crowd of fans can stand behind the picture (the home room keeps its own)
LIVE_PARTNER_ACTS = ("handshake_deal", "hire", "staff_in", "ring_bell")      # = quality_gates.PARTNER_ACTS
LIVE_ZONE_RUN = 2        # never more than this many non-insert shots in a row in one zone
LIVE_SIDES, LIVE_SIZES, LIVE_BG, LIVE_POS = (1, -1), (0.6, 0.72, 0.85), (0.25, 0.6), (-0.4, 0.0, 0.4)      # camera side (yaw sign), size class (dolly k), background zone (|yaw|: front wall / side wall), hero position in the frame (camera pan dx)
LIVE_DY = {0.6: 0.3, 0.72: 0.2, 0.85: 0.1}


def live_cam_pool(kind: str | None) -> list:
    """the (camera side, size class, background, hero position) combinations an acted cut may use (a partner act stays centred and not the closest size)"""
    import itertools
    pool = list(itertools.product(LIVE_SIDES, LIVE_SIZES, LIVE_BG, LIVE_POS))
    if kind in LIVE_PARTNER_ACTS:
        return [c for c in pool if c[3] == 0.0 and c[1] >= 0.72]
    return pool


def zone_insert(s: dict) -> bool:
    """a shot whose picture has no room behind it (the hand insert rig draws forearms + the object only): it does not count in a zone run"""
    return bool((s.get("act") or {}).get("pins"))


def hue_shift(hex_colour: str, d: float) -> str:
    """the colour with its hue turned by d (0-1 round the wheel), saturation kept at >= 0.45 and lightness lifted to >= 0.8 so a recoloured wall is never dark (the face on it stays lit)"""
    import colorsys
    r, g, b = (int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    r, g, b = colorsys.hsv_to_rgb((h + d) % 1.0, max(s, 0.45), max(v, 0.8))
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))


def EXTRA_TONE_MIX(main: str, n: int) -> tuple:
    """Dec 11 (L14) the FAR tones, only for the plan check's repair (live_far_levers): 4 / 5 = the zone in a hue a quarter turn either side of his colour, 6 = dusk (walls toward dark navy), 7 = pastel (walls well toward white).
    Far from tones 0-3 in the blurred picture (colour AND brightness), so a repair finds a background no other shot of the reel has."""
    if n >= 8:      # (L14 pass 2) a SATURATED wall: the blurred picture is mostly wall + floor colour, 19 shots of one reel crowd the pastel / muted part of the colour cube, a strong red / teal / amber ... is the one place still free
        return FAR_PALETTE[(n - 8) % len(FAR_PALETTE)], 0.66
    return (hue_shift(main, 0.25), 0.5) if n == 4 else (hue_shift(main, -0.25), 0.5) if n == 5 else ("#1d2540", 0.6) if n == 6 else ("#fff6e4", 0.75)


FAR_PALETTE = ["#d8362c", "#12a58c", "#f0aa14", "#2a5bd0", "#8a3fb0", "#2e8a3a", "#e8579a", "#e8e0d0"]      # (a list: the plan check's repair replaces it with the colours the reel does not have yet, shot_search.px_check free_colours)
FAR_TONES = tuple(x for x in range(4, 8 + len(FAR_PALETTE)) if x != 6)      # (Dec 12 L26, cloud 48927339625 messi 7: tone 6 = DUSK, walls toward dark navy: the hero's head read violet (hue 287), head_grey; the dusk tone is never planned. A far tone >= 8 that tints the kit / skin is undone by quality_gates.autofix: tone_hero_safe)
LIVE_TONES = 4      # tone 0 = the zone's own colours, 1 = daylight, 2 = his colour, 3 = the opposite hue


def live_tone(th: dict, n: int) -> dict:
    """Dec 10 (repeated_shot: 4 zones for 16 room shots = every zone 4 times): the same place at another time. Tone 1 = daylight (walls / floors a third toward white), tone 2 = his colour (walls / floors halfway to his main colour).
    Both keep the zone's own decor and never darker than tone 0 by more than a little: a revisit differs in COLOUR, not only in layout (zone_colour reads the result)"""
    th = dict(th)
    if n <= 0:
        return th
    main = th.get("main") if isinstance(th.get("main"), str) and re.fullmatch(r"#[0-9a-fA-F]{6}", th.get("main")) else "#7a4ab0"
    tgt, k = ("#ffffff", 0.32) if n == 1 else (main, 0.5) if n == 2 else (hue_shift(main, 0.5), 0.45) if n == 3 else EXTRA_TONE_MIX(main, n)      # tone 3 (Dec 11): the same place in the OPPOSITE hue of his colour (a 4th colour per zone); 4-7 (L14) = the far-lever tones
    for key in ("wall", "floorA", "floorB", "rug", "ceil"):
        c = th.get(key)
        if isinstance(c, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", c):
            th[key] = mix(c, tgt, k)
    th["tone"] = n
    return th


def live_set_zone(s: dict, z: dict, home: dict | None = None, visit: int = 0, tone: int | None = None) -> None:
    """put a room shot into zone `z` (a room_kits.live_zones row): the zone's theme (decor + palette in his colours), and in a zone away from home the wall-mounted pieces are not drawn (the zone has its own walls)"""
    b = s.get("build")
    if not b:
        return
    th = dict(z.get("theme") or {})
    if home and not z.get("kind") and not z.get("corner"):
        th = dict(home)
    if visit:      # the zone is entered AGAIN later in the reel: another real layout variant of the same place (other back wall / floor pattern / ceiling / decor side), never the same background twice
        th["variant"] = (int(th.get("variant") or 0) + 2 * visit) % 5
    t = min(visit, 2) if tone is None else tone
    if t:
        th = live_tone(th, t)
    b["theme"] = th
    away = bool(z.get("kind"))
    if z.get("kind") and z["kind"] not in ZONE_AUDIENCE:
        s.pop("crowd", None)      # no stage audience in a dressing room / studio / bus (also when the gate autofix moves a shot there)
    a = s.get("act")
    if isinstance(a, dict) and a.get("kind") and not a.get("pins"):      # the act's light + rig follow the zone it is in NOW (also when the gate autofix moves a shot to another zone)
        dim = ZONE_DIM.get(str(z.get("kind") or ""))
        s["act"] = {k: v for k, v in a.items() if k not in ("dim", "zoned")} | ({"dim": dim} if dim else {}) | ({"zoned": True} if away else {})
    b["pieces"] = [({**pc, "skip": True} if away and str(pc.get("at", "")).startswith("wall") else {k: v for k, v in pc.items() if k != "skip"}) for pc in b.get("pieces") or []]


LIVE_FACE_SIDE = {"soccer_dribble": 1}      # acts whose hero runs / faces to one side of the room (act rig heading): the camera sits on THAT side (alt yaw > 0 = camera towards +x), else the face turns 80+ deg off the lens (Messi shot 4: face_hidden 79 / 88 deg at yaw -0.45)


def live_face_side(shots: list) -> int:
    """Dec 10 (plan-time face_hidden): a shot of a heading act filmed from the wrong side flips its camera to the side the hero faces. Returns how many shots changed"""
    n = 0
    for s in shots:
        side = LIVE_FACE_SIDE.get((s.get("act") or {}).get("kind")) if isinstance(s.get("act"), dict) else None
        a = s.get("alt")
        if side and not s.get("cam") and not s.get("pic") and isinstance(a, dict):
            y = float(a.get("yaw") or 0.0)
            if y * side <= 0.0 or abs(y) < 0.25:
                s["alt"] = {**a, "yaw": side * max(0.35, abs(y))}; n += 1
    return n


LIVE_TRAVEL_ACTS = ("soccer_dribble",)      # the hero RUNS along the act's heading: a later cut of the same act films him further along / side-on to the camera


def live_travel_once(shots: list, field: str, sport: str | None) -> int:
    """Dec 10 (Messi shot 4 = the 2nd cut of a soccer_dribble line, t0 61: face 79 / 88 deg off the lens in every camera, face_hidden): a travelling act plays in ONE cut of its line;
    the later cuts play another act of his sport that no other shot plays (hero on the spot, face to the lens), restarting at t0 0. Returns how many cuts changed"""
    n = 0
    kinds = [(x.get("act") or {}).get("kind") if isinstance(x.get("act"), dict) else None for x in shots]      # (the kinds BEFORE any change: a line of 3 cuts changes cuts 2 and 3)
    for i, s in enumerate(shots):
        a = s.get("act") if isinstance(s.get("act"), dict) else {}
        k = kinds[i]
        if k in LIVE_TRAVEL_ACTS and i and kinds[i - 1] == k and s.get("_k") == shots[i - 1].get("_k") and not a.get("pins"):
            others = {(x.get("act") or {}).get("kind") for x in shots if isinstance(x.get("act"), dict)}
            near = {(x.get("act") or {}).get("kind") for x in shots[max(0, i - 3):i + 4] if isinstance(x.get("act"), dict)}
            pool = [c for c in live_sport_acts(sport) + live_alt_pool(field, sport) if c != k and c not in LIVE_TRAVEL_ACTS and c not in INDOOR_ACTS]      # a pitch has no desk; the hero stays on the spot
            near1 = {kinds[q] for q in (i - 1, i + 1) if 0 <= q < len(kinds)} | {(shots[i - 1].get('act') or {}).get('kind')}
            line = str(s.get("_txt") or s.get("text") or "")      # Dec 11 (L16, messi 4: "you score nine goals" played count_cash): only an act that answers the line; none -> the same act restarts at t0 0 (he is back at the start of the run, face to the lens)
            pool = [c for c in pool if live_act_fits_line(c, line)]
            cand = [c for c in pool if c not in others] or [c for c in pool if c not in near] or [c for c in pool if c not in near1]
            if cand:
                s["act"] = {kk: v for kk, v in a.items() if kk not in ("kind", "obj", "sway")} | {"kind": cand[0]}
                s["t0"] = 0; s.pop("hit", None); n += 1
            else:
                n += live_travel_mid(shots, i, k)      # Dec 12 (L37, messi 4: the only act of the sport = two near-identical dribble cuts, repeated_shot 29.6): the 2nd cut becomes a MID picture from the side the hero faces
                if not s.get("pic") and int(s.get("t0") or 0) > 0:
                    s["t0"] = 0; s.pop("hit", None); n += 1
    return n


def live_travel_mid(shots: list, i: int, kind: str) -> int:
    """a travel act's repeated cut with no other act to play: a mid picture (an unused MID_VARIANTS camera on the side the hero faces) in place of the act camera. 1 when changed"""
    s = shots[i]
    side = LIVE_FACE_SIDE.get(kind) or 0
    if s.get("pic") or s.get("cam") or framing_rules.pic_banned("mid", kind) or any(shots[q].get("pic") in HERO_TYPES for q in (i - 1, i + 1) if 0 <= q < len(shots)):
        return 0
    if sum(1 for x in shots if x.get("pic") == "mid") >= LIVE_MID_MAX:
        return 0
    used = [x.get("wr") for x in shots if x.get("wr")]
    for v in MID_VARIANTS:
        if (side and v["a"] * side <= 0) or v in used:
            continue
        s["pic"], s["insert"] = "mid", True
        s["wr"] = dict(v); s["pk"] = sum(1 for x in shots if x.get("pic") == "mid") - 1
        s.pop("alt", None); s.pop("cam", None); s["t0"] = 0; s.pop("hit", None)
        return 1
    return 0


def live_zone_hits(zones: list, text: str) -> list[int]:
    """how many words of each zone the line says"""
    return [len(re.findall(z.get("rx") or r"\b$^", text or "", re.I)) for z in zones]


def live_zone_pick(hits: list, used: dict, run: list, n: int, zones: list | None = None, act: str | None = None) -> int:
    """the zone for one cut: the one the line talks about most, but a zone that already has many shots of the reel loses 1 point per shot (the reel visits ALL its zones), and a zone is never the 3rd shot in a row"""
    ok = [i for i in range(len(hits)) if not (len(run) >= LIVE_ZONE_RUN and all(r == i for r in run[-LIVE_ZONE_RUN:]))]
    if zones:      # Dec 10 (Messi: a desk on the pitch): an indoor-only act never goes to an outdoor zone
        ok = [i for i in ok if live_zone_allows(act, zones[i])] or [i for i in range(len(hits)) if live_zone_allows(act, zones[i])] or ok
    return max(ok, key=lambda i: (4 * hits[i] - used.get(i, 0), -i))


def live_place_track(shots: list, zones: list) -> int:
    """Dec 9 (Sam, Taylor 6: the whole reel stayed on ONE purple stage, so every medium / mid / face had the same background): the PLACE TRACK. His world has 3-4 zones in his real colours
    (room_kits.LIVE_ZONES: a singer = stage, backstage mirror room, recording studio, tour bus; an athlete = locker room, field, gym, press room; generic: any field / script brand.zones).
    Each room line moves to the zone its words are about (live_zone_hits / live_zone_pick: words x4 minus the shots the zone already has); a zone is never used for more than LIVE_ZONE_RUN non-insert shots in a row, so a long line hops to its next-best zone on its 3rd cut.
    INSIDE a zone, every acted cut takes a (camera side, size class, background zone, hero position) combination not used yet in that zone (BUILD's product-medium ledger), picture cuts (wide / crowd / face / mid)
    keep their own variant tables. Returns how many shots changed zone."""
    if len(zones) < 2:
        return 0
    import itertools
    home = dict(zones[0].get("theme") or {})
    used_z: dict = {}                # zone index -> shots in it (so far)
    pool = list(itertools.product(LIVE_SIDES, LIVE_SIZES, LIVE_BG, LIVE_POS))
    cams: dict = {}                  # zone index -> combinations used
    run: list = []                   # zone indexes of the last non-insert room shots
    cur_k, hits, n, prev_zi = None, [], 0, None
    visits: dict = {}                # zone index -> how many separate visits so far
    for s in shots:
        if not s.get("build"):
            run, prev_zi = [], None      # an outside shot / trip breaks the run
            continue
        if s.get("_k") != cur_k:
            cur_k = s.get("_k")
            hits = live_zone_hits(zones, str(s.get("_txt") or s.get("text") or ""))
        akind = (s.get("act") or {}).get("kind") if isinstance(s.get("act"), dict) else None
        if zone_insert(s):
            zi = prev_zi if prev_zi is not None else live_zone_pick(hits, used_z, run, n, zones, akind)      # (an insert has no room behind it: it keeps the zone of the shot before)
        else:
            zi = live_zone_pick(hits, used_z, run, n, zones, akind)
            run.append(zi)
            used_z[zi] = used_z.get(zi, 0) + 1
        if zi != prev_zi and not zone_insert(s):
            visits[zi] = visits.get(zi, 0) + 1
        prev_zi = zi
        if shot_zone(s) != str(zones[zi].get("kind") or ""):
            n += 1
        live_set_zone(s, zones[zi], home, visits.get(zi, 1) - 1)
        s["zi"] = zi
        if zones[zi].get("kind") and zones[zi]["kind"] not in ZONE_AUDIENCE:
            s.pop("crowd", None)      # no stage audience in a dressing room / studio / bus
        a = s.get("act") if isinstance(s.get("act"), dict) else {}
        dim = ZONE_DIM.get(str(zones[zi].get("kind") or ""))
        if a.get("kind") and not a.get("pins"):
            zoned = bool(zones[zi].get("kind"))      # away from home: the act rig brings no stage / floor / audience of its own (renderer: acts with arg.zoned use the zone's floor, walls and light)
            s["act"] = a = {k: v for k, v in a.items() if k not in ("dim", "zoned")} | ({"dim": dim} if dim else {}) | ({"zoned": True} if zoned else {})
        if s.get("cam") or s.get("pic") or a.get("pins") or not a.get("kind") or a.get("kind") == "open_door":
            continue
        used = cams.setdefault(zi, [])
        fresh = [c for c in pool if c not in used] or [c for c in pool if c != used[-1]]
        if a.get("kind") in LIVE_PARTNER_ACTS:      # Dec 10 (Messi shot 5: the deal partner cut by the frame edge, 3 camera backs-off did not help): a second person stands beside him, so he stays centred (pan 0) and the camera is not the closest size
            fresh = [c for c in fresh if c[3] == 0.0 and c[1] >= 0.72] or [c for c in pool if c[3] == 0.0 and c[1] >= 0.72 and c != used[-1]] or fresh
        desk = a.get("kind") in ("sign_at_desk", "slap_card", "type_code")      # the camera stays on the side where the desk / board is visible

        def score(c):
            sc = sum(w * sum(1 for x, y in zip(c, q) if x != y) for w, q in zip((6, 3, 1), reversed(used[-3:])))
            if used and c[0] == used[-1][0]:
                sc -= 100      # the side flips every shot of the zone
            return sc
        best = max(fresh, key=score)
        used.append(best)
        side, k, bg, pos = best
        alt = dict(s.get("alt") or {"k": 1.0, "yaw": 0.0, "dy": 0.0, "dx": 0.0})
        alt["yaw"], alt["k"], alt["dy"], alt["dx"] = (max(-0.28, min(0.28, side * bg)) if desk else side * bg), k, LIVE_DY[k], pos
        s["alt"] = alt
    return n


ZONE_SIMILAR = 0.22       # colour distance (0-1, RGB euclid / 441) below which two zones read as "the same background" behind a close-up
CLOSE_WINDOW = 4          # two close-ups of the hero within this many shots must sit in zones of different colour


def zone_colour(z: dict) -> tuple:
    """the dominant colour of a zone's background: walls x2, floor x2, rug (home room: its main colour) as an RGB mean"""
    th = (z or {}).get("theme") or {}
    cols = [th.get(k) for k in ("wall", "wall", "floorA", "floorB", "rug")]
    cols = [c for c in cols if isinstance(c, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", c)] or [th.get("main") if isinstance(th.get("main"), str) and re.fullmatch(r"#[0-9a-fA-F]{6}", th.get("main")) else "#7a4ab0"]
    rgb = [tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in cols]
    lit = ZONE_DIM.get(str((z or {}).get("kind") or ""), 1.0)      # a dimmed zone (studio 0.25, bus 0.4 ...) is dark in the picture: its walls count at that light, so two dark zones read as one background
    return tuple(lit * sum(c[i] for c in rgb) / len(rgb) for i in range(3))


def zone_distance(a: dict, b: dict) -> float:
    ca, cb = zone_colour(a), zone_colour(b)
    return (sum((x - y) ** 2 for x, y in zip(ca, cb)) ** 0.5) / 441.7


def is_closeup(s: dict) -> bool:
    """a face / mid picture or an acted cut filmed close (dolly k <= 0.6): the hero fills the frame, so the background decides whether two of them look alike"""
    if not s.get("build") or zone_insert(s):
        return False
    if s.get("pic") in ("face", "mid"):
        return True
    return not s.get("pic") and not s.get("cam") and bool((s.get("act") or {}).get("kind")) and float((s.get("alt") or {}).get("k", 1.0)) <= 0.6


def live_spread_closeups(shots: list, zones: list) -> int:
    """Dec 9 (Sam, Taylor 8: four repeated_shot fails = close-ups of the same hero on similar colours): no two close-ups of the hero within CLOSE_WINDOW shots sit in zones of similar dominant colour
    (zone_distance < ZONE_SIMILAR). The later one moves to a zone far from every close-up near it (never a 3rd shot in a row in one zone); with no such zone, it takes another SIZE CLASS (a face picture
    steps back / forward, a mid picture a wider variant, an acted cut a wider dolly). Returns how many shots changed."""
    if len(zones) < 2:
        return 0
    n, home = 0, dict(zones[0].get("theme") or {})
    idx = [k for k, s in enumerate(shots) if s.get("build") and s.get("zi") is not None]
    for pos, i in enumerate(idx):
        s = shots[i]
        if not is_closeup(s) or pos == 0:      # (Dec 11: the reel's FIRST room shot stays in his own home room - his name / number / team on the wall - the later close-up moves instead)
            continue
        near = [shots[j] for j in idx[max(0, pos - CLOSE_WINDOW):pos] if is_closeup(shots[j])]
        near += [shots[j] for j in idx[pos + 1:pos + 1 + CLOSE_WINDOW] if is_closeup(shots[j]) and j > i]
        bad = lambda c: any(zone_distance(zones[c], zones[x["zi"]]) < ZONE_SIMILAR for x in near)      # noqa: E731
        if not bad(s["zi"]):
            continue
        seq = [shots[j]["zi"] for j in idx if not zone_insert(shots[j])]
        me = [j for j in idx if not zone_insert(shots[j])].index(i) if not zone_insert(s) else -1

        def run_ok(c):
            zs = [c if q == me else z for q, z in enumerate(seq)]
            return all(not (zs[q] == zs[q + 1] == zs[q + 2]) for q in range(len(zs) - 2))
        cand = [c for c in range(len(zones)) if c != s["zi"] and not bad(c) and run_ok(c) and live_zone_allows((s.get("act") or {}).get("kind"), zones[c])]
        if cand:
            c = max(cand, key=lambda c: (not zones[c].get("spare"), min([zone_distance(zones[c], zones[x["zi"]]) for x in near] or [1.0])))      # (his own zones first, a spare zone only when none of them is far enough)
            visit = sum(1 for j in idx if j < i and shots[j]["zi"] == c)
            live_set_zone(s, zones[c], home, min(visit, 2))
            s["zi"] = c
            n += 1
            continue
        def size_of(x):      # the size class a close-up is filmed at (smaller = closer)
            return float((x.get("fr") or {}).get("dk", 1.0)) if x.get("pic") == "face" else float((x.get("wr") or {}).get("k", 1.0)) if x.get("pic") == "mid" else float((x.get("alt") or {}).get("k", 1.0))
        if s.get("pic") == "face":
            fr = dict(s.get("fr") or {}); fr["dk"] = next((d for d in (1.3, 1.0, 1.15) if all(abs(d - size_of(x)) > 0.12 for x in near)), 1.3); s["fr"] = fr
        elif s.get("pic") == "mid":
            wr = dict(s.get("wr") or {}); wr["k"] = next((d for d in (0.6, 0.45, 0.5) if all(abs(d - size_of(x)) > 0.12 for x in near)), 0.6); wr["h"] = min(0.7, wr.get("h", 0.5))      # Dec 11 (L7): a mid is a CLOSE picture (hero >= 58% predicted, framing_rules.PIC_PRED_MIN); k 0.9 / 1.2 at h 1.0 was a wide (40%, hero_tiny messi 13 / 16); s["wr"] = wr
        else:
            alt = dict(s.get("alt") or {"k": 1.0, "yaw": 0.0, "dy": 0.0, "dx": 0.0}); alt["k"] = 0.85; alt["dy"] = LIVE_DY[0.85]; s["alt"] = alt
        n += 1
    return n


def vary_repeated_shots(shots: list) -> int:
    """planner fix for repeated_shot: swing the camera the other way, change its distance, slide the act camera; returns how many shots were changed"""
    n, prev = 0, None
    for s in shots:
        if not s.get("build"):
            prev = None
            continue
        for _try in range(3):
            if prev is None or shot_signature(s) != prev:
                break
            alt = dict(s.get("alt") or {"k": 1.0, "yaw": 0.0, "dy": 0.0, "dx": 0.0})
            k = float(alt.get("k", 1.0))
            alt["k"] = k + 0.3 if k <= 1.2 else k - 0.3
            alt["yaw"] = max(-0.45, min(0.45, -float(alt.get("yaw") or 0.0) if _try == 0 and alt.get("yaw") else 0.3 * (1 if _try % 2 else -1)))
            s["alt"] = alt
            if isinstance(s.get("act"), dict) and _try >= 1:
                s["act"] = {**s["act"], "side": -float(s["act"].get("side") or 1.0)}
            n += 1
        prev = shot_signature(s)
    return n

BUILD_VIEW_CYCLE = ["ms", "wide", "msL", "wideL"]
BUILD_NOUN_ACTS = ("sand_wood", "mould_bricks", "staff_in", "eat_bite", "show_product", "play_game", "hang_sign", "place_model", "open_door", "mocap_suit")        # chosen by what the line names: never swapped for variety
BUILD_VARIETY = ["push_button", "cash_cart", "hand_disc", "cut_ribbon", "high_five", "watch_counter"]      # point_map is NOT a filler: only a line about places / expansion may use it (lint.PLACE_RX)


def piece_act(piece: dict | None) -> str:
    """The act that USES this piece (desk -> type_code, map / screen -> point_map, a screen with a number -> watch_counter ...); carry_box otherwise."""
    if not piece:
        return "hand_disc"
    nm = str(piece.get("name") or "").lower()
    for rx, act in PIECE_ACT:
        if re.search(rx, nm):
            if act == "point_map" and re.search(r"\d", str(piece.get("text") or "")):
                return "watch_counter"
            return act
    return "hand_disc"          # Dec 4: a piece with no known use is never answered with a cardboard box (carry_box only when the line names boxes)


LIVE_PIECE_ACT = [(r"trophy|medal|cup|crown", "raise_trophy"), (r"desk|table", "sign_at_desk"), (r"chart|board|screen|map|poster|banner", "point_map"),
                  (r"basketball|ball|hoop", "dribble"), (r"cash|coin|gold", "count_cash"), (r"box|crate", "carry_box")]
FIG_RX = re.compile(r"(\$|€|£)?\s?(\d[\d,]*(?:\.\d+)?)\s*(billion|million|thousand|percent|%|b\b|m\b|k\b)?", re.I)


# Dec 4: place-sized noun -> the real set the trip happens in
LIVE_TRIPS = [(r"\b(ocean|oceans|sea|seas|beach|shore|trash|plastic)\b", "quay"), (r"\b(trees?|forest|forests|hillside)\b", "farm"), (r"\b(villages?|wells?|town square|water)\b", "oldtown")]
LIVE_SOUVENIR = {"clean_ocean": "TEAM SEAS", "plant_tree": "TEAM TREES", "pump_well": "TEAM WATER"}
LIVE_SOUVENIR_PIECE = {"clean_ocean": ("souv_trash_trophy", "p7"), "plant_tree": ("souv_sapling_pot", "p6"), "pump_well": ("souv_water_jug", "p8")}      # + a real 3D souvenir piece on the floor (buildroom.ts), not only the banner      # act -> the banner he brings home to his room


def live_figure(line: str) -> str:
    """the first figure the LINE says, as the counter / paper shows it: "156.5 million dollars" -> "$156.5M", "4,711 employees" -> "4,711" """
    m = next((x for x in FIG_RX.finditer(line or "") if not re.fullmatch(r"(19|20)\d\d", x.group(2))), None)
    if not m:
        return ""
    unit = {"billion": "B", "b": "B", "million": "M", "m": "M", "thousand": "K", "k": "K", "percent": "%", "%": "%"}.get((m.group(3) or "").lower(), "")
    money = bool(m.group(1)) or bool(re.search(r"\b(dollars?|euros?|pounds?)\b", line[m.end():m.end() + 24], re.I))
    return ("$" if money else "") + m.group(2) + unit


# Dec 7 (Sam, Taylor Swift: a counter stare on "149 shows", a trophy stand on "the tour ends"): the act must be what the LINE says. watch_counter is for a number on a SCREEN
# (subscribers, views ...), raise_trophy for an award line; any other line is answered with HIS OWN work (a singer sings on the stage with the crowd, a coder codes ...)
LIVE_SCREEN_RX = re.compile(r"\b(subscri\w+|followers?|views?|viewers?|likes?|downloads?|users?|streams?|listeners?|members?|ratings?|sales)\b", re.I)
LIVE_TROPHY_RX = re.compile(r"\b(trophy|trophies|award|awards|medal|medals|cup|cups|champion\w*|titles?|won|wins?|winning|records?|grammys?|oscars?|mvp|crown\w*|slams?)\b", re.I)
LIVE_DESK_RX = re.compile(r"\b(sign\w*|contracts?|deals?|agree\w*|join\w*|offers?|offered|draft\w*|writ\w+|wrote|notes?|lyrics?|letters?|desk|papers?|paperwork|ink\w*|hire\w*|hiring|approv\w*|buy|buys|bought|sell|sells|sold|invest\w*|negotiat\w*|found\w*|company|business|launch\w*|plans?|announce\w*|releas\w*|album|schedule\w*)\b", re.I)      # Dec 11 (taylor 15-17: "It ends in Vancouver" played sign_at_desk = she sat at a desk doing nothing the line says): a desk act is for a line about signing / writing / a deal
LIVE_MONEY_RX = re.compile(r"(?:\b(?:paid|pays?|earn\w*|made|makes|million|billion|thousand|dollars?|euros?|cash|money|salary|worth|sales?|price|revenue|profit|fortune|richest|billionaire)\b|[$€£]\s?\d)", re.I)
LIVE_GEO_RX = re.compile(r"\b(cit(?:y|ies)|countr(?:y|ies)|continents?|states|nations?|worldwide|across the (?:world|globe)|around the (?:world|globe)|stadiums?|venues?|towns?|capitals?|map|route)\b", re.I)
LIVE_RANK_RX = re.compile(r"\b(rated|ranked?|rankings?|#1|number one|last[- ]place|top[- ]ranked)\b", re.I)
LIVE_PICK_RX = re.compile(r"\b(?:picks?|drafts?|drafted|\d+(?:st|nd|rd|th))\b", re.I)
LIVE_DEAL_RX = re.compile(r"\b(deals?|agree\w*|join\w*|sign\w*|offers?|offered|buys?|bought|sells?|sold|acqui\w+|partner\w*|merg\w+|found\w*|start(?:s|ed)?|launch\w*|hire\w*|hiring|contracts?|negotiat\w*|takes? over|took over)\b", re.I)
# Dec 11 (L23): six hands-on work acts (acts/live2.ts) that fit many lines. Each answers its own kind of line, never every line: the hands pack a product (a sale / a business / money), type a chart (a number that grows),
# roll a figure onto a banner (a figure / a first / a title), stamp a paper (a deal / an approval / an official step), flip a record crate (a collection / a catalogue / a career / early life), snap a model together (a build / a start / a place that grows).
LIVE_NEW_ACTS = ("laptop_chart", "paint_banner", "stamp_papers")
# Dec 12 (L32): the space station's four hands-on acts (acts/live3.ts), each answering its own kind of line: a launch, weightless life aboard, an experiment on the crew, work outside the hull
LIVE_LAUNCH_RX = re.compile(r"\b(rockets?|launch\w*|lift ?off|blast\w*|spaceships?|shuttles?|satellites?|capsules?|fl(?:y|ew|ies|ight|ights)|takes? off|took off|orbit\w*|liftoff)\b", re.I)
LIVE_FLOAT_RX = re.compile(r"\b(float\w*|weightless\w*|zero[- ]g\w*|gravity|orbit\w*|in space|space station|stations?|aboard|crew|cosmonauts?|astronauts?|days?|months?|year|stay\w*|share\w*|live[sd]?|slee\w+|eats?|ate)\b", re.I)
LIVE_EXPERIMENT_RX = re.compile(r"\b(experiments?|stud(?:y|ies|ied)|science|scientists?|research\w*|bod(?:y|ies)|twins?|compar\w*|test\w*|samples?|blood|bones?|muscles?|dna|plants?|measure\w*|data|health|lab)\b", re.I)
LIVE_WALK_RX = re.compile(r"\b(spacewalks?|space ?walked|outside|repair\w*|fix\w*|solar|panels?|hull|tools?|wrench\w*|install\w*|mission\w*|land\w*|return\w*|back)\b", re.I)
LIVE_SPACE_RX = {"launch_rocket": LIVE_LAUNCH_RX, "space_float": LIVE_FLOAT_RX, "space_experiment": LIVE_EXPERIMENT_RX, "spacewalk": LIVE_WALK_RX}
LIVE_BOX_RX = re.compile(r"\b(sell\w*|sold|sales?|ship\w*|orders?|customers?|buyers?|products?|stores?|shops?|merch\w*|brands?|compan(?:y|ies)|business\w*|firms?|factory|warehouse|retail\w*|launch\w*|million|billion|thousand|copies|pairs|units|earn\w*|paid|pays?|money|cash|revenue|profit\w*|worth|salary|fortune|richest|dollars?|euros?|buy|buys|bought|endorse\w*|sponsor\w*)\b|[$€£]\s?\d", re.I)
LIVE_CHART_RX = re.compile(r"\b(grew|grow\w*|rose|rising|climb\w*|jump\w*|doubl\w*|tripl\w*|followers?|subscri\w+|views?|viewers?|users?|streams?|listeners?|ratings?|rated|sales|revenue|profit\w*|worth|percent|income|salary|earn\w*|market|stocks?|online|app|website|data|ads?|advert\w*|billion\w*|million\w*|richest|highest|grossing|records?)\b|[%$€£]", re.I)
LIVE_BANNER_RX = re.compile(r"\b(records?|champion\w*|titles?|number one|#1|mvp|highest|biggest|best|history|first ever|ever|famous|fame|brand\w*|banner|poster|billboard|campaign|announce\w*|sold out|streak|lowest|richest)\b|[%$€£]|\b\d[\d,]*(?:\.\d+)?\s?(?:st|nd|rd|th|million|billion|thousand|percent|points?|goals?|shows?|wins?|games?)\b", re.I)
LIVE_STAMP_RX = re.compile(r"\b(contracts?|sign\w*|deals?|agree\w*|approv\w*|official\w*|licen[cs]\w*|laws?|rules?|rights?|offers?|offered|draft\w*|join\w*|hire\w*|hiring|found\w*|named|picks?|papers?|paperwork|buy|buys|bought|sell|sells|sold|invest\w*|launch\w*|announce\w*|releas\w*|certified|platinum|trades?|traded|transfers?|acqui\w+|partner\w*|merg\w+|takes? over|took over|extension)\b", re.I)
LIVE_SORT_RX = re.compile(r"\b(albums?|songs?|hits?|records?|collect\w*|catalog\w*|career|tours?|shows?|trophies|awards?|seasons?|titles?|stats?|cards?|charts?|kid|child\w*|grew up|born|teenager|school|started|began|memor\w*|photos?|past|history|every (?:song|album|show|game|title|award|season))\b", re.I)
LIVE_MODEL_RX = re.compile(r"\b(buil[dt]\w*|found\w*|start(?:s|ed)?|began|begin\w*|launch\w*|grow\w*|grew|expand\w*|open\w*|empire|stadiums?|arena|clubs?|compan(?:y|ies)|school|academy|home|house|nothing|early|kid|child\w*|born|teenager|dream\w*|foundation|charity|business|brand|city|cities|continents?|countries|tour begins)\b", re.I)
LIVE_OWN_WORK = {"space": ("space_experiment", "space_float"), "music": ("sing_stage", "guitar"), "creator": ("post_video",), "tech": ("type_code",), "film": ("post_video",)}      # (Dec 11 L16: a film / TV hero films himself; the mocap suit only on a line about acting / animation / scenes, room_kits.LIVE_LINE_ACTS)


LIVE_MOCAP_RX = re.compile(r"\b(mo(?:tion)?[- ]?cap(?:ture)?|mocap|acts?|actors?|actress\w*|acting|acted|movies?|films?|filmed|filming|roles?|cast|casting|scenes?|stunts?|animat\w*|cartoons?|directors?|directed|screen(?:play|writer)?|blockbusters?|sequels?|studios?|oscars?|hollywood|performance capture)\b", re.I)      # Dec 11 (L25, oprah 10 / 16: a polka-dot mocap jumpsuit jumped on "highest-rated talk show" and "first Black woman billionaire"): the mocap suit answers a line about acting / movies / animation, nothing else


def live_act_fits_line(act: str, line: str) -> bool:
    """False when a writer's act answers a line it does not belong to (watch_counter without a screen number, raise_trophy without an award)"""
    if act == "mocap_suit":      # (an empty line = an old props file / a bare plan stub: no opinion)
        return bool(LIVE_MOCAP_RX.search(line or "")) if (line or "").strip() else True
    if act == "watch_counter":
        return bool(LIVE_SCREEN_RX.search(line or ""))
    if act == "raise_trophy":
        return bool(LIVE_TROPHY_RX.search(line or ""))
    if act == "sign_at_desk":
        return bool(LIVE_DESK_RX.search(line or ""))
    if not (line or "").strip() and act in ("count_cash", "point_map", "slap_card", "handshake_deal"):      # (no line known, an old props file / a bare plan stub: the L16 line gates cannot judge, only the Dec 7 ones above do)
        return True
    if act == "count_cash":      # Dec 11 (L16): counting cash answers a money line only (taylor 8: a cash fan on "149 shows in 51 cities")
        return bool(LIVE_MONEY_RX.search(line or ""))
    if act == "point_map":      # pins on a map answer a place line (cities / countries / a route) or a pick line (the draft map)
        return bool(LIVE_GEO_RX.search(line or "") or LIVE_PICK_RX.search(line or ""))
    if act == "slap_card":      # his name card on a ranking board answers a ranking / pick line
        return bool(LIVE_RANK_RX.search(line or "") or LIVE_PICK_RX.search(line or ""))
    if act == "handshake_deal":      # a handshake closes a deal / a hire / a founding (messi 2: "win the club's first trophy" was a handshake)
        return bool(LIVE_DEAL_RX.search(line or ""))
    if act in LIVE_NEW_ACTS:      # Dec 11 (L23): each new hands-on act answers its own kind of line (a line with no such word takes none of them)
        rx = {"stack_boxes": LIVE_BOX_RX, "laptop_chart": LIVE_CHART_RX, "paint_banner": LIVE_BANNER_RX, "stamp_papers": LIVE_STAMP_RX, "sort_records": LIVE_SORT_RX, "build_model": LIVE_MODEL_RX}[act]
        return bool(rx.search(line or "")) if (line or "").strip() else True
    if act in LIVE_SPACE_RX:      # Dec 12 (L32): each space act answers its own kind of line
        return bool(LIVE_SPACE_RX[act].search(line or "")) if (line or "").strip() else True
    if act in LIVE_EMOTE_ACTS:      # a cheer is never the answer to a line
        return False
    return True


LIVE_CHART_LABELS = [(r"\b(followers?|subscri\w+)\b", "FOLLOWERS"), (r"\b(views?|viewers?|streams?|listeners?)\b", "VIEWS"), (r"\b(sales?|sold|revenue|profit\w*|worth|earn\w*|paid|salary|income|dollars?|million|billion)\b", "MONEY"), (r"\b(points?|goals?|scor\w*|stats?|records?)\b", "RECORD")]
LIVE_STAMP_WORDS = [(r"\b(sign\w*|contracts?|extension|deals?|agree\w*)\b", "SIGNED"), (r"\b(named|picks?|draft\w*|join\w*|hire\w*)\b", "OFFICIAL"), (r"\b(licen[cs]\w*|certified|platinum|approv\w*)\b", "APPROVED")]


def live_new_args(kind: str, line: str) -> dict:
    """Dec 11 (L23): the words the new hands-on acts (acts/live2.ts) show, taken from the LINE: the chart's figure + label, the banner's figure, the stamp's word"""
    fig = live_figure(line)
    if kind == "laptop_chart":
        return {**({"text": fig} if fig else {}), "text2": next((w for rx, w in LIVE_CHART_LABELS if re.search(rx, line or "", re.I)), "GROWTH")}
    if kind == "paint_banner":
        return {**({"text": fig} if fig else {}), **({"text2": "RECORD"} if re.search(r"\brecords?\b", line or "", re.I) else {"text2": "NO. 1"} if re.search(r"\b(first|best|champion\w*|titles?|mvp|ever)\b", line or "", re.I) and fig else {})}
    if kind == "stamp_papers":
        return {"text2": next((w for rx, w in LIVE_STAMP_WORDS if re.search(rx, line or "", re.I)), "APPROVED")}
    return {}


def live_own_act(field: str, prev: str | None = None) -> str | None:
    acts = LIVE_OWN_WORK.get(field)
    if not acts:
        return None
    return next((a for a in acts if a != prev), acts[0])


def live_piece_act(piece: dict | None, line: str = "") -> str:
    nm = str((piece or {}).get("name") or "").lower()
    if re.search(r"chart|board|screen|map|poster|banner", nm) and re.search(r"\b(pick|draft|\d+(?:st|nd|rd|th))\b", line or "", re.I):
        return "slap_card"
    return next((a for rx, a in LIVE_PIECE_ACT if re.search(rx, nm)), "carry_box")


def _approved_acts() -> set:
    try:
        return set(json.loads((Path(__file__).resolve().parent.parent / "toon/src/videos/afterhour/acts/approved.json").read_text(encoding="utf-8")).get("approved") or [])
    except Exception:  # noqa: BLE001
        return set()


def live_sport_acts(sport: str | None) -> list[str]:
    """Dec 10: the hero's own sport acts (approved ones only), in the order the planner rotates them"""
    fam = ah_actions.SPORT_FAMILY.get(sport or "", [])
    ok = _approved_acts()
    return [a for a in fam if a in ok and a in LIVE_ACTION_ACTS and a in LIVE_ROOM_ACTS]      # (only acts the room renderer is proven for: kick / header turned his back and drew a goal post blob there)


def live_alt_pool(field: str, sport: str | None) -> list[str]:
    """Dec 10: the acts a hero shot may play, best first: an athlete's own sport acts, then his field's work acts / behind-the-scenes acts (room_kits.LIVE_ALT_ACTS), then the generic action acts"""
    base = list(room_kits_mod().LIVE_ALT_ACTS.get(field) or room_kits_mod().LIVE_ALT_ACTS["default"])
    if field == "locker":
        base = live_sport_acts(sport) + ["raise_trophy", "sign_at_desk", "count_cash"] + list(room_kits_mod().LIVE_NEW_POOL)
    out: list = []
    for a in base:
        if a not in out and a in LIVE_ACTION_ACTS:
            out.append(a)
    return out


def room_kits_mod():
    from . import room_kits
    return room_kits


def live_zone_allows(act_kind: str | None, zone: dict | None) -> bool:
    """Dec 10 (Sam, Messi sheet: a desk and chair on the grass pitch): an indoor-only act (desk, board, screen, counter) never plays in an outdoor zone.
    Dec 10 (Oprah): a zone whose predicted face luma (room_kits.live_zones puts it in zone["face"]) is under the gate's minimum + margin is never chosen"""
    if zone and zone.get("kind") and float(zone.get("face", 255)) < FACE_ZONE_MIN:
        return False
    hd = (zone or {}).get("head")
    if zone and zone.get("kind") and hd and (float(hd[0]) < room_kits_mod().HEAD_SAT_MIN or 65.0 < float(hd[1]) < 335.0):      # Dec 11 (taylor 1 / 4 / 10: grey-violet heads): a zone whose mood + key turn his skin grey / violet is never chosen
        return False
    if act_kind in INDOOR_ACTS and str((zone or {}).get("kind") or "") in OUTDOOR_ZONE_KINDS:
        return False
    if act_kind in LIVE_PARTNER_ACTS and str((zone or {}).get("kind") or "") in ZONE_AUDIENCE:      # Dec 10 (Messi shot 5: a deal partner + the press crowd = 2 faces cut by the edge in every camera): a two-person act never plays in front of an audience zone
        return False
    return True


def live_hero_act(line: str, cur: str | None, field: str, sport: str | None, prev: str | None = None, avoid: tuple = ()) -> str:
    """Dec 10 (Sam, Messi sheet: shots standing and smiling): nobody is ever idle. The act a hero shot plays: his planned act if it is a real action tied to this line;
    else the act the line's verbs / nouns ask for (a signing -> the desk, an award -> the trophy, a goal -> his sport, a song -> his own work); else his sport / field act."""
    pool = live_alt_pool(field, sport)
    good = bool(cur in LIVE_ACTION_ACTS and cur not in LIVE_PASSIVE_ACTS and live_act_fits_line(cur, line))
    own = pool[0] if pool else "sign_at_desk"
    sport_acts = live_sport_acts(sport)
    matched: list = []      # the acts the line's words ask for, best first
    for rx, act in LIVE_LINE_ACTS:
        if not re.search(rx, line or "", re.I):
            continue
        a = (sport_acts[0] if sport_acts else None) if act == "SPORT" else own if act == "OWN" else act
        if a and a in LIVE_ACTION_ACTS and a not in matched and live_act_fits_line(a, line) and (a in pool or act not in ("SPORT", "OWN")):
            matched.append(a)
    if good and cur not in avoid:
        return cur
    for a in matched:
        if a != prev and a not in avoid:
            return a
    alt = next((a for a in pool if a != prev and a not in avoid and live_act_fits_line(a, line)), None)
    if alt:
        return alt
    if good:
        return cur
    # Dec 11 (L16, taylor 8-10 / oprah 8-10: every act was used, so a random cheer filled the line): reuse the act the line asks for or his own work in ANOTHER room (live_act_zone_unique);
    # an emote (room_kits.LIVE_EMOTE_ACTS) is never the answer
    reuse = [a for a in matched + [own] + sport_acts + list(pool) if a in LIVE_ACTION_ACTS and a != prev and live_act_fits_line(a, line)]
    return reuse[0] if reuse else own      # (the zone then differs, live_act_zone_unique)


LIVE_ROOM_ACTS = BUILD_USE_ACTS + ("clean_ocean", "pump_well", "plant_tree", "bump_screen", "sign_at_desk", "slap_card", "raise_trophy", "sign_contract", "trophy_lift", "count_cash", "handshake_deal", "hand_over", "pay_counter", "point_up_sign", "gaming", "stack_boxes", "laptop_chart", "paint_banner", "stamp_papers", "sort_records", "build_model", "launch_rocket", "space_float", "space_experiment", "spacewalk",
                                   "code_screens", "guitar", "sing_stage", "post_video", "dribble", "shoot", "layup", "tennis_forehand", "soccer_dribble", "lift_weights",
                                   "football_catch", "qb_throw", "golf_putt", "hockey_shot", "boxing_combo")


def act_runs(shots: list) -> list[list[int]]:
    """the cuts of ONE line = consecutive room shots (inserts included) playing the same act"""
    runs: list = []
    for i, s in enumerate(shots):
        k = (s.get("act") or {}).get("kind") if isinstance(s.get("act"), dict) else None
        if not s.get("build") or not k:
            continue
        if runs and shots[runs[-1][-1]].get("build") and runs[-1][-1] == i - 1 and (shots[i - 1].get("act") or {}).get("kind") == k:
            runs[-1].append(i)
        else:
            runs.append([i])
    return runs


def live_act_zone_unique(shots: list, zones: list) -> int:
    """Dec 10 (Sam, Taylor: three repeated_shot fails = the same singer pose on the same pink stage): two hero shots of DIFFERENT lines within LIVE_REPEAT_WINDOW shots never share (act, zone).
    The planner already gives every line an act no earlier line has (live_hero_act); where the pool ran out, the later shot moves to another ROOM (a zone whose (act, zone) is free, the act's
    indoor rule kept, never a 3rd shot in a row in one zone), not just another camera. Returns how many shots moved."""
    if len(zones) < 2:
        return 0
    n, home = 0, dict(zones[0].get("theme") or {})
    runs = act_runs(shots)
    run_of = {i: r for r, ids in enumerate(runs) for i in ids}
    for r, ids in enumerate(runs):
        for i in ids:
            s = shots[i]
            if zone_insert(s) or s.get("zi") is None or (s.get("act") or {}).get("kind") == "open_door":
                continue
            kind = s["act"]["kind"]
            taken = lambda c, i=i, r=r, kind=kind: any(run_of.get(j) != r and (shots[j].get("act") or {}).get("kind") == kind and shots[j].get("zi") == c and abs(i - j) <= LIVE_REPEAT_WINDOW   # noqa: E731
                                                       for j in run_of if j != i and shots[j].get("zi") is not None and not zone_insert(shots[j]))
            if not taken(s["zi"]):
                continue
            idx = [k for k, x in enumerate(shots) if x.get("build") and x.get("zi") is not None and not zone_insert(x)]
            seq = [shots[k]["zi"] for k in idx]
            me = idx.index(i)

            def run_ok(c, me=me, seq=seq):
                zs = [c if q == me else z for q, z in enumerate(seq)]
                return all(not (zs[q] == zs[q + 1] == zs[q + 2]) for q in range(len(zs) - 2))
            cand = [c for c in range(len(zones)) if c != s["zi"] and not taken(c) and run_ok(c) and live_zone_allows(kind, zones[c])]
            if cand:
                near = [shots[j]["zi"] for j in idx if j != i and abs(j - i) <= 2 and shots[j].get("zi") is not None]
                c = max(cand, key=lambda c: min([zone_distance(zones[c], zones[z]) for z in near] or [1.0]))
                visit = sum(1 for j in idx if j < i and shots[j]["zi"] == c)
                live_set_zone(s, zones[c], home, min(visit, 2))
                s["zi"] = c
                n += 1
    return n


def run_cut_alike(a: dict, b: dict) -> bool:
    """Dec 10 (Messi sheet: two cuts of one line, same chair, same wall colour): two consecutive cuts of the SAME act read as one picture unless the zone colour differs (zone_distance >= ZONE_SIMILAR)
    or the camera does (opposite side AND a size class >= 0.12 apart). Both are LIVE room shots with an acted rig (no insert, no picture cut)."""
    ta, tb = (a.get("build") or {}).get("theme") or {}, (b.get("build") or {}).get("theme") or {}
    za, zb = {"theme": ta, "kind": ta.get("zone")}, {"theme": tb, "kind": tb.get("zone")}
    if zone_distance(za, zb) >= ZONE_SIMILAR:
        return False
    aa, ab = a.get("alt") or {}, b.get("alt") or {}
    ya, yb = float(aa.get("yaw") or 0.0), float(ab.get("yaw") or 0.0)
    opposite = ya * yb < 0 or (abs(ya - yb) >= 0.4)
    return not (opposite and abs(float(aa.get("k", 1.0)) - float(ab.get("k", 1.0))) >= 0.12)


def live_run_look(shots: list, zones: list) -> int:
    """Dec 10 process fix: no two consecutive cuts of the same act look alike (run_cut_alike). The later cut moves to the zone farthest in colour from its neighbours (the act's indoor rule kept, never a 3rd
    shot in a row in one zone, not a (act, zone) another line already has); with no such zone it takes the opposite camera side and another size class. Returns how many cuts changed."""
    n, home = 0, (dict(zones[0].get("theme") or {}) if zones else {})
    for i in range(1, len(shots)):
        s, p = shots[i], shots[i - 1]
        ok = lambda x: x.get("build") and not zone_insert(x) and not x.get("pic") and not x.get("cam") and isinstance(x.get("act"), dict) and x["act"].get("kind") and x["act"].get("kind") != "open_door"      # noqa: E731
        if not (ok(s) and ok(p)) or s["act"]["kind"] != p["act"]["kind"] or not run_cut_alike(p, s):
            continue
        kind = s["act"]["kind"]
        idx = [k for k, x in enumerate(shots) if x.get("build") and x.get("zi") is not None and not zone_insert(x)]
        if len(zones) >= 2 and s.get("zi") is not None and i in idx:
            seq = [shots[k]["zi"] for k in idx]
            me = idx.index(i)
            run_ok = lambda c: all(not (z[q] == z[q + 1] == z[q + 2]) for z in [[c if m == me else v for m, v in enumerate(seq)]] for q in range(len(z) - 2))      # noqa: E731
            near = [shots[j] for j in (i - 1, i + 1) if 0 <= j < len(shots) and shots[j].get("zi") is not None and shots[j].get("build")]
            taken = lambda c: any(shots[j].get("zi") == c and (shots[j].get("act") or {}).get("kind") == kind and j not in (i - 1, i, i + 1) and abs(i - j) <= LIVE_REPEAT_WINDOW and not zone_insert(shots[j]) for j in idx)      # noqa: E731
            cand = [c for c in range(len(zones)) if c != s["zi"] and run_ok(c) and not taken(c) and live_zone_allows(kind, zones[c]) and all(zone_distance(zones[c], zones[x["zi"]]) >= ZONE_SIMILAR for x in near)]
            if cand:
                c = max(cand, key=lambda c: min([zone_distance(zones[c], zones[x["zi"]]) for x in near] or [1.0]))
                old_ = copy.deepcopy(s)
                live_set_zone(s, zones[c], home, min(sum(1 for j in idx if j < i and shots[j]["zi"] == c), 2))
                s["zi"] = c
                if not run_cut_alike(p, s):      # (Dec 11: the zone row's colour is not always the shot's: a corner of the home room keeps the home colours - judged on the shot itself)
                    n += 1
                    continue
                s.clear(); s.update(old_)
        if len(zones) >= 2 and s.get("zi") is not None and i in idx:      # Dec 10 (Oprah 12/13: a pair act cannot take the opposite camera side, every other zone is taken or too alike): the SAME zone in another TONE (live_set_zone visit) is a colour lever that adds no zone repeat
            old = copy.deepcopy(s)
            zi_ = s["zi"]
            others = [look_key(x) for j, x in enumerate(shots) if j != i and look_key(x) and look_key(x)[0] == zi_]
            v0_ = int(((zones[zi_].get("theme") or {}) if zones[zi_].get("kind") or zones[zi_].get("corner") else home).get("variant") or 0)
            ktry = [k for k in range(5) if (v0_ + 2 * k) % 5 not in {o[2] for o in others}] or [0]      # (Dec 11: a free tone + a free layout of the zone, so the look slots stay unique)
            for tn_ in [x for x in range(1, LIVE_TONES) if x not in {o[1] for o in others}] + [x for x in range(1, LIVE_TONES) if x in {o[1] for o in others}]:      # (free tones first, then any: a pair that looks alike is worse than a repeated tone, look_slots tidies the ledger after)
                live_set_zone(s, zones[zi_], home, ktry[0], tn_)
                if not run_cut_alike(p, s):
                    break
            else:
                s.clear()
                s.update(old)
            if not run_cut_alike(p, s):
                n += 1
                continue

        pa = p.get("alt") or {}
        side = -1.0 if float(pa.get("yaw") or 0.0) > 0 else 1.0
        k0 = float(pa.get("k", 1.0))
        k = next((c for c in LIVE_SIZES if abs(c - k0) >= 0.12), 0.85 if k0 < 0.8 else 0.6)
        alt = dict(s.get("alt") or {"k": 1.0, "yaw": 0.0, "dy": 0.0, "dx": 0.0})
        desk = kind in ("sign_at_desk", "slap_card", "type_code")
        alt["yaw"], alt["k"], alt["dy"] = (side * 0.25 if desk else side * 0.45), k, LIVE_DY.get(k, 0.2)
        if framing_rules.pair_cut(s) or framing_rules.card_room_needed(s):      # Dec 10 (compose with card_framing / pair_framing): these cuts keep k >= 1.0 (a pair: |yaw| <= 0.3, centred), so the size differs upwards
            alt["k"] = round(max(1.15, k0 + 0.15) if k0 < 1.15 else 1.0, 3)
            alt["yaw"] = (framing_rules.PAIR_YAW_MAX if side > 0 else 0.1) if framing_rules.pair_cut(s) else side * 0.45      # (a pair: yaw >= 0 so his face turns to the lens)
            alt["dy"] = 0.1
        s["alt"] = alt
        n += 1
    return n


# ---- Dec 10 round 2: the VARIETY BUDGET. repeated_shot came back 4-9 times a reel because the planner only compared a shot with its neighbours (window 2-4): the 13th shot of a reel looked like the 1st (same home room, same size).
# Every non-insert room / set shot has a LOOK = (background colour, size class, camera yaw, hero position). Two looks are told apart by POINTS (colour 0-2, size 1-2, side 1, position 1); a shot needs LOOK_NEAR points
# against each of the last LOOK_WINDOW shots and LOOK_FAR against EVERY earlier shot, else its levers (zone, tone, camera, picture variant) are tried until it does (live_variety); shot_search.live_variants_fn offers the same levers to the render search.
LOOK_NEAR, LOOK_FAR, LOOK_WINDOW = 3, 2, 4
LIVE_PLAN_RULES = ("zone_run", "zone_track", "act_zone_repeat", "act_run_look", "wide_repeat", "card_repeat", "hero_idle_act", "hero_act_line", "indoor_act_outdoors", "zone_face_dark", "card_framing", "pair_framing", "pic_framing", "act_idle_plan", "sit_window", "act_turn", "look_repeat", "act_type_repeat", "act_adjacent", "act_cap")      # the plan rules a planner move may never newly break (shot_search.PLAN_RULES carries the same + card_text)
PIC_KINDS = ("face", "mid", "wide", "crowd", "prop")      # the picture cuts a plan carries (pic + insert): they take zone / tone / picture-variant levers like a room shot
SET_COLOUR = {"pitch": (70, 160, 80), "court": (200, 150, 90), "town": (150, 150, 160), "street": (140, 140, 150), "stage": (120, 60, 140), "gridiron": (60, 140, 70), "tennis": (70, 120, 170), "golf": (90, 170, 90)}


def look_of(s: dict) -> dict | None:
    """the look of a non-insert room / set shot, None for an insert or a door exit"""
    a = s.get("act") if isinstance(s.get("act"), dict) else {}
    if zone_insert(s) or s.get("cam") or (s.get("insert") and s.get("pic") not in PIC_KINDS) or a.get("kind") == "open_door":      # (Dec 10 round 3: the picture cuts - face / mid / wide / crowd / prop - HAVE a look: they were skipped, so 60% of the repeated_shot fails had no lever at all)
        return None
    th = (s.get("build") or {}).get("theme") if s.get("build") else None
    if s.get("build"):
        col = zone_colour({"theme": th or {}, "kind": (th or {}).get("zone")})
        place = str((th or {}).get("zone") or "home")
    else:
        col, place = SET_COLOUR.get(str(s.get("set") or ""), (128, 128, 128)), "set:" + str(s.get("set") or "")
    alt, pic = s.get("alt") or {}, s.get("pic")
    wr, fr = s.get("wr") or {}, s.get("fr") or {}
    if pic == "face":
        size, yaw, pos = 0.3 * float(fr.get("dk", 1.0)), float(fr.get("an", 0.0)), float(fr.get("sx", 0.0))
    elif pic in ("mid",):
        size, yaw, pos = float(wr.get("k", 0.5)), float(wr.get("a", 0.0)), float(wr.get("sx", 0.0))
    elif pic in ("wide", "crowd"):
        size, yaw, pos = 0.3 + float(wr.get("k", 1.0)), float(wr.get("a", 0.0)), float(wr.get("sx", 0.0))
    elif pic:
        size, yaw, pos = 0.9, 0.0, 0.0
    else:
        size, yaw, pos = float(alt.get("k", 1.0)), float(alt.get("yaw") or 0.0), float(alt.get("dx") or 0.0)
    return {"col": col, "place": place, "size": size, "yaw": yaw, "pos": pos, "pic": pic}


def look_points(a: dict, b: dict) -> int:
    """how many points apart two looks are (>= LOOK_NEAR / LOOK_FAR = told apart by the gate's blurred-picture measure, as far as the proxy knows)"""
    d = (sum((x - y) ** 2 for x, y in zip(a["col"], b["col"])) ** 0.5) / 441.7
    pts = 2 if d >= ZONE_SIMILAR else 1 if d >= 0.10 else 0
    ds = abs(a["size"] - b["size"])
    pts += 2 if ds >= 0.45 else 1 if ds >= 0.2 else 0
    dy = abs(a["yaw"] - b["yaw"])
    pts += 1 if (dy >= 0.4 or (a["yaw"] * b["yaw"] < 0 and dy >= 0.3)) else 0
    pts += 1 if abs(a["pos"] - b["pos"]) >= 0.4 else 0
    pts += 1 if (a["pic"] != b["pic"] and (a["pic"] in ("face", "mid") or b["pic"] in ("face", "mid"))) else 0
    return pts


# Dec 10 round 3 CALIBRATION against the gate's own pixel measure: 497 shot pairs of the four round-2 cloud sheets (messi, taylor, jokic, oprah; the 60% frame of every shot at the gate's 170x302 tile, 8x14 blurred difference) show that
# the point system above (size / yaw / position points) barely predicts the real difference (corr 0.32; size, yaw and position correlate ~0 with it): what tells two shots apart is the ZONE (the same place -> ~13 lower, corr -0.55) and its
# background COLOUR (RGB distance of the zone colour, corr +0.52), a face close-up reads ~6 higher. Least squares on those pairs: difference ~ 46.3 + 43.7 x colour distance + 6.3 x size gap - 13 x same place + 5.7 x face (R2 0.47, residual 9.8).
# Pairs predicted >= 45 failed the gate's 34 in 0.8% of the pairs (>= 35: 4.8%), so every shot must be PREDICTED >= LOOK_PRED_MIN against EVERY earlier shot (+LOOK_PRED_NEAR_BONUS for the last LOOK_WINDOW ones, which cut right next to it).
LOOK_PRED = (46.3, 43.7, 6.3, -13.0, 5.7)
LOOK_PRED_MIN, LOOK_PRED_NEAR_BONUS = 45.0, 5.0


def look_pred(a: dict, b: dict) -> float:
    """the gate's blurred-picture difference predicted for two looks (calibrated on real pixels, see above; 34 = the gate's repeated_shot line)"""
    dc = (sum((x - y) ** 2 for x, y in zip(a["col"], b["col"])) ** 0.5) / 441.7
    w = LOOK_PRED
    return w[0] + w[1] * dc + w[2] * abs(a["size"] - b["size"]) + w[3] * (1.0 if a["place"] == b["place"] else 0.0) + w[4] * (1.0 if "face" in (a["pic"], b["pic"]) else 0.0)


def look_deficit(shots: list, i: int) -> float:
    """difference points still missing for shot i against EVERY shot before it (0 = predicted told apart from all of them); the last LOOK_WINDOW shots need LOOK_PRED_NEAR_BONUS more"""
    me = look_of(shots[i])
    if me is None:
        return 0.0
    idx = [j for j in range(i) if look_of(shots[j]) is not None]
    miss = 0.0
    for r, j in enumerate(reversed(idx)):
        need = LOOK_PRED_MIN + (LOOK_PRED_NEAR_BONUS if r < LOOK_WINDOW else 0.0)
        miss += max(0.0, need - look_pred(me, look_of(shots[j])))
    return round(miss, 2)


def live_levers(shots: list, i: int, zones: list, k: int, rnd: int = 0, seen: dict | None = None, types: bool = False) -> list:
    """up to k NEW copies of shot i with other levers pulled (the act, the line and the cards stay): another zone of his world (far in colour from its neighbours first, the act's indoor rule and the zone run kept),
    another tone of the zone (a revisit in other light / colour), another camera combination (a partner act: further back), another face / mid / wide picture variant, a pitch shot's own camera. Used by live_variety (planner) and shot_search.live_variants_fn (render search)."""
    import random
    s = shots[i]
    a = s.get("act") if isinstance(s.get("act"), dict) else {}
    kind = a.get("kind")
    if s.get("cam") or zone_insert(s) or (s.get("insert") and s.get("pic") not in PIC_KINDS) or kind == "open_door":
        return []
    build = bool(s.get("build") and s.get("zi") is not None and zones)
    if not build and not (s.get("alt") and kind and not s.get("pic")):
        return []
    home = dict(zones[0].get("theme") or {}) if zones else {}
    idx = [q for q, x in enumerate(shots) if x.get("build") and x.get("zi") is not None and not zone_insert(x)]
    zs = [None]
    if build:
        seq = [shots[q]["zi"] for q in idx]
        me = idx.index(i) if i in idx else -1
        run_ok = lambda c: me < 0 or all(not (z[q] == z[q + 1] == z[q + 2]) for z in [[c if m == me else v for m, v in enumerate(seq)]] for q in range(len(z) - 2))      # noqa: E731
        near = [shots[q]["zi"] for q in idx if q != i and abs(q - i) <= 2]
        zc = [c for c in range(len(zones)) if c != s["zi"] and run_ok(c) and (not kind or live_zone_allows(kind, zones[c]))]
        zc.sort(key=lambda c: -min([zone_distance(zones[c], zones[z]) for z in near] or [1.0]))
        zs = [None] + zc
    conv = live_type_candidates(shots, i, max(2, k // 2)) if (kind and types) else []      # Dec 11 (L6, types=True = the render search): a cut with a same-act neighbour also tries ANOTHER SHOT TYPE (face / insert / wide / mid / crowd), not only another camera nudge
    levers: list = [None]
    pic = s.get("pic")
    if not pic and kind and not a.get("pins"):
        pool = live_cam_pool(kind)
        if kind in LIVE_FACE_SIDE:
            pool = [c for c in pool if c[0] == LIVE_FACE_SIDE[kind]] or pool
        if s.get("cards"):
            pool = [c for c in pool if c[3] == 0.0] or pool
        levers += [("alt", c) for c in pool]
    elif pic == "face":
        levers += [("fr", dict(v)) for v in FACE_VARIANTS if framing_rules.face_ok((s.get("act") or {}).get("kind"), v)]
    elif pic == "mid":
        levers += [("wr", dict(v)) for v in MID_VARIANTS]
    elif pic in ("wide", "crowd"):
        levers += [("wr", dict(v)) for v in (WIDE_VARIANTS if pic == "wide" else CROWD_VARIANTS)]
    if build:
        levers += [("tone", tn) for tn in range(1, LIVE_TONES)]
    rng = random.Random(f"{i}:{rnd}:{kind}:{pic}")
    done = (seen if seen is not None else {}).setdefault(i, set())
    out: list = []
    order = [(z, lv) for z in zs for lv in levers if not (z is None and lv is None)]
    rng.shuffle(order)
    if build:
        order.sort(key=lambda zl: (zs.index(zl[0]) // 2) if zl[0] is not None else 99)      # the zones farthest in colour from the neighbours first, the lever varies at random inside
    order += [(z, lv) for z, lv in order[:0]]
    for z, lv in order:
        if len(out) >= k:
            break
        key = json.dumps([z, lv], default=str)
        if key in done:
            continue
        done.add(key)
        c = copy.deepcopy(s)
        tone = lv[1] if (lv and lv[0] == "tone") else None
        def free_visit(zz: int) -> int:      # the layout (visit k -> variant v0 + 2k) no OTHER shot of the zone uses (plan rule look_repeat)
            used_v = {look_key(shots[q])[2] for q in idx if q != i and shots[q]["zi"] == zz and look_key(shots[q])}
            v0 = int(((zones[zz].get("theme") or {}) if zones[zz].get("kind") or zones[zz].get("corner") else home).get("variant") or 0)
            return next((k for k in range(5) if (v0 + 2 * k) % 5 not in used_v), min(sum(1 for q in idx if q < i and shots[q]["zi"] == zz), 4))
        if z is not None and z != s["zi"]:
            live_set_zone(c, zones[z], home, free_visit(z), tone)
            c["zi"] = z
        elif tone is not None:
            live_set_zone(c, zones[s["zi"]], home, free_visit(s["zi"]), tone)
        if lv and lv[0] == "alt":
            side, kk, bg, pos = lv[1]
            desk = kind in ("sign_at_desk", "slap_card", "type_code")
            alt = dict(c.get("alt") or {"k": 1.0, "yaw": 0.0, "dy": 0.0, "dx": 0.0})
            alt["yaw"], alt["k"], alt["dy"], alt["dx"] = (max(-0.28, min(0.28, side * bg)) if desk else side * bg), kk, LIVE_DY.get(kk, 0.1), pos
            c["alt"] = alt
        elif lv and lv[0] == "fr":
            c["fr"] = dict(lv[1])
        elif lv and lv[0] == "wr":
            c["wr"] = dict(lv[1])
        if c != s:
            out.append(c)
    return [c for c in conv if c != s] + [c for c in out if c not in conv][:max(0, k - len(conv))] if conv else out


def look_key(s: dict) -> tuple | None:
    """the BACKGROUND a room shot sits on: (zone index, zone tone, layout variant); None for an insert / a door / a shot with no room. Two shots of one zone never share a tone or a layout variant (plan rule look_repeat)"""
    if not s.get("build") or s.get("zi") is None or look_of(s) is None:
        return None
    th = (s.get("build") or {}).get("theme") or {}
    return (s["zi"], int(th.get("tone") or 0), int(th.get("variant") or 0))


def look_repeat_errors(shots: list) -> list[dict]:
    """Dec 11 (L3, cloud 48730028237: repeated_shot oprah 6 / jokic 3 / messi 2 / taylor 1 - pairs of shots in ONE zone, calibration: the same place is ~13 points nearer than any other pair): the plan rule look_repeat.
    Every room shot of a zone sits on a different (tone, layout variant) of it: a zone is never entered twice in the same colour or with the same layout. A reel with more room shots than a zone has tones needs more zones (room_kits spare zones)."""
    fails, seen = [], {}
    for i, s in enumerate(shots):
        k = look_key(s)
        if k is None:
            continue
        for j, (tj, vj) in seen.get(k[0], []):
            if tj == k[1] or vj == k[2]:
                fails.append({"rule": "look_repeat", "shot": i, "frame": s.get("a"), "detail": f"shot {i} sits in zone #{k[0]} in the same {'colour tone' if tj == k[1] else 'layout variant'} as shot {j}: another zone, or another tone / layout of it"})
                break
        seen.setdefault(k[0], []).append((i, (k[1], k[2])))
    return fails


# ---- Dec 11 (L6, cloud 48743494597: repeated_shot 19): CONSECUTIVE cuts of ONE act (count_cash at the desk twice in a row, sing with the mic 3x) read as the same picture whatever the background colour:
# the pixels are the hero + desk / mic at the same size from the same side. Plan rule act_type_repeat: two cuts of the SAME act within TYPE_WINDOW shots differ in SHOT TYPE (the act's own framing / face close-up /
# mid from another place / wide with the room or crowd / insert on the hands / the prop) AND in camera SIDE. live_type_vary converts the later cut into another picture type; live_levers offers the same conversions to the render search.
TYPE_WINDOW = 3
TYPE_PIC_MAX = {"face": 4, "mid": 4, "wide": 6, "crowd": 3}      # most pictures of a type a reel may hold when the type pass converts a cut
TYPE_SIDE_WINDOW = 1      # cuts this close also need opposite camera sides
HERO_TYPES = ("mid", "face")      # picture types that film the hero himself at his act place at about one size (the act's own framing differs by its alt camera and zone)
TYPE_SIDE_DEAD = 0.12      # |yaw| under this = frontal, no side


def shot_type(s: dict) -> str | None:
    """the SHOT TYPE of a hero act cut: 'hand' (insert rig on the object), 'face' / 'mid' / 'wide' / 'crowd' / 'prop' (picture cuts) or 'act' (the act's own framing, any alt camera); None for no act / a door / a camera spread"""
    a = s.get("act") if isinstance(s.get("act"), dict) else {}
    if not s.get("build") or not a.get("kind") or a.get("kind") == "open_door" or s.get("cam"):
        return None
    if a.get("pins"):
        return "hand"
    return s.get("pic") if s.get("pic") in PIC_KINDS else "act"


def shot_side(s: dict) -> int:
    """which side of him the camera sits on: -1 / +1, 0 = frontal or unknown (a hand insert, a prop picture)"""
    pic = s.get("pic")
    v = float((s.get("fr") or {}).get("an", 0.0)) if pic == "face" else float((s.get("wr") or {}).get("a", 0.0)) if pic in ("mid", "wide", "crowd") else float((s.get("alt") or {}).get("yaw") or 0.0) if not pic and not (s.get("act") or {}).get("pins") else 0.0
    return 0 if abs(v) < TYPE_SIDE_DEAD else (1 if v > 0 else -1)


def type_alike(a: dict, b: dict, dist: int = 1) -> bool:
    """two cuts of one act look like one picture: the same shot type (two hand inserts on DIFFERENT objects are told apart) or, for ADJACENT cuts (dist 1; a 4-cut line has only two sides), the same camera side"""
    ta, tb = shot_type(a), shot_type(b)
    if ta is None or tb is None:
        return False
    if ta == tb == "wide" and dist > TYPE_SIDE_WINDOW and framing_rules.two_type((a.get("act") or {}).get("kind")):
        return False      # Dec 11 (L15, oprah 13): a two-person act has only two legal shot types (its own pair camera, a wide k >= 1.0: no face / mid picture, see framing_rules.pic_banned), so a 3-cut line needs its wide twice; two wides of one pair that are not adjacent differ by side / size / zone (plan rule wide_repeat)
    if ta == tb == "act" and (a.get("act") or {}).get("kind") in framing_rules.ACT_SIDE_TOLD and shot_side(a) * shot_side(b) < 0:
        return False      # Dec 12 (L26): raise_trophy in a 4-cut line (jokic 5 - 8: wide, act, act, wide) has no third type (no face / mid / prop picture): its acted cuts from OPPOSITE sides of him are told apart by side (and by the place track: zone / tone / size)
    if ta == tb and not (ta == "hand" and (a.get("act") or {}).get("obj") != (b.get("act") or {}).get("obj")):
        return True
    if dist <= TYPE_SIDE_WINDOW and shot_side(a) != 0 and shot_side(a) == shot_side(b):
        return True
    # Dec 11 (L13, cloud 48770963313 taylor 13 / 14: a mid and a face close-up of count_cash at the same table, one frontal: types differ, the picture does not): a mid and a face close-up both show the hero at his place at about the same size; ADJACENT cuts of that family are told apart only by opposite, real camera sides
    return dist <= TYPE_SIDE_WINDOW and ta in HERO_TYPES and tb in HERO_TYPES and not (shot_side(a) != 0 and shot_side(b) != 0 and shot_side(a) != shot_side(b))


def act_type_errors(shots: list, window: int = TYPE_WINDOW) -> list[dict]:
    """the plan rule act_type_repeat (see above): reported on the LATER cut of each alike pair"""
    fails = []
    for i, s in enumerate(shots):
        if shot_type(s) is None:
            continue
        for j in range(max(0, i - window), i):
            if (shots[j].get("act") or {}).get("kind") == (s.get("act") or {}).get("kind") and type_alike(shots[j], s, i - j):
                why = f"same shot type {shot_type(s)!r}" if shot_type(shots[j]) == shot_type(s) else f"same camera side ({shot_side(s):+d})"
                fails.append({"rule": "act_type_repeat", "shot": i, "frame": s.get("a"), "detail": f"shot {i} repeats act {(s.get('act') or {}).get('kind')!r} within {window} cuts of shot {j} with the {why}: change the shot type (face / insert / wide / other place) AND the camera side"})
                break
    return fails


def live_type_candidates(shots: list, i: int, k: int = 12, any_type: bool = False) -> list:
    """copies of shot i turned into ANOTHER shot type (a picture of a variant no other shot of the reel uses, or a hand insert on an object not filmed yet), on the opposite camera side of the same-act cuts within TYPE_WINDOW;
    best first (the type no neighbour of the act has, then a variant side opposite to them). Used by live_type_vary and live_levers."""
    s = shots[i]
    a = s.get("act") if isinstance(s.get("act"), dict) else {}
    kind = a.get("kind")
    if shot_type(s) is None or not kind or kind in ("open_door",) or not s.get("build"):
        return []
    near = [shots[j] for j in range(max(0, i - TYPE_WINDOW), min(len(shots), i + TYPE_WINDOW + 1)) if j != i and (shots[j].get("act") or {}).get("kind") == kind and shot_type(shots[j])]
    if not near:
        return []
    ntypes = {shot_type(x) for x in near}
    nsides = {shot_side(shots[j]) for j in (i - 1, i + 1) if 0 <= j < len(shots) and (shots[j].get("act") or {}).get("kind") == kind and shot_type(shots[j])} - {0}
    crowd = kind in PIC_PERFORM and (not shot_zone(s) or shot_zone(s) in ZONE_AUDIENCE)      # (no stage audience in a dressing room / studio / bus)
    cards = bool(s.get("cards"))
    things = any(isinstance(x, dict) and x.get("pop") for x in (s.get("things") or []))      # (a mention that pops on this cut: scenery things without a pop go with the picture cycle)
    used = {"wr": [x.get("wr") for j, x in enumerate(shots) if j != i and x.get("wr")], "fr": [x.get("fr") for j, x in enumerate(shots) if j != i and x.get("fr")]}
    objs = {(x.get("act") or {}).get("obj") for j, x in enumerate(shots) if j != i and (x.get("act") or {}).get("pins")}
    txt = str(s.get("_txt") or "")
    out: list = []
    types = ["act", "face", "wide", "mid"] + (["crowd"] if crowd else []) + (["hand"] if kind in LIVE_INSERT_OBJS else []) + ["prop"]
    for ptype in types:
        pair_wide2 = ptype == "wide" and framing_rules.two_type(kind) and not any(shot_type(shots[j]) == "wide" for j in (i - 1, i + 1) if 0 <= j < len(shots) and (shots[j].get("act") or {}).get("kind") == kind)      # (Dec 11 L15: a pair act's wide may come twice in a line, see type_alike)
        if ptype in ntypes and not any_type and not pair_wide2:      # (the cut's OWN type stays a candidate when no neighbour has it: another variant / side of it; any_type = the joint pass, which changes both cuts of an alike pair)
            continue
        if ptype == "act":      # back to the act's own framing: the camera combination (opposite side first, then size / background / position) of live_cam_pool
            if s.get("cards") or framing_rules.pair_cut(s) or framing_rules.card_room_needed(s):
                continue
            desk = kind in ("sign_at_desk", "slap_card", "type_code")
            pool = list(live_cam_pool(kind))
            if len(nsides) == 2:      # neighbours on BOTH sides: only a frontal camera (|yaw| under TYPE_SIDE_DEAD) is on neither of their sides
                pool += [(1, kk, 0.05, pos) for kk in LIVE_SIZES for pos in LIVE_POS if (kind not in LIVE_PARTNER_ACTS or (pos == 0.0 and kk >= 0.72))]
            for side, kk, bg, pos in pool:
                if (side in {-x for x in nsides} or not nsides or (len(nsides) == 2 and bg < TYPE_SIDE_DEAD)) and (side * bg, kk, pos) != (float((s.get("alt") or {}).get("yaw") or 0.0), (s.get("alt") or {}).get("k"), (s.get("alt") or {}).get("dx")):
                    c = copy.deepcopy(s)
                    for q in ("pic", "wr", "fr", "pk", "pw", "award", "obj_line", "crowd", "cam"):
                        c.pop(q, None)
                    c["insert"] = False
                    c["alt"] = {"k": kk, "yaw": max(-0.28, min(0.28, side * bg)) if desk else side * bg, "dy": LIVE_DY.get(kk, 0.1), "dx": pos}
                    c.pop("insert", None)
                    out.append((1 + abs(pos) + (0.5 if bg < 0.5 else 0.0) - (0.9 if bg < TYPE_SIDE_DEAD else 0.0), c))      # (a frontal camera first: with a neighbour on each side it is the only one told apart from both)
            continue
        if ptype in TYPE_PIC_MAX and sum(1 for j, x in enumerate(shots) if j != i and x.get("pic") == ptype) >= TYPE_PIC_MAX[ptype] and not (ptype == "wide" and framing_rules.two_type(kind)):      # (a reel is not a wall of close-ups; Dec 11 L15: a two-person act has only its wide as a picture type, so its 3rd cut may take one past the cap)
            continue
        if ptype in PIC_NO_CARD and (cards or things):      # a close picture would hide the figure card / the mention that pops on this cut
            continue
        if framing_rules.pic_banned(ptype, kind):
            continue
        tab = {"wide": WIDE_VARIANTS, "crowd": CROWD_VARIANTS, "mid": MID_VARIANTS, "face": FACE_VARIANTS}.get(ptype)
        if ptype == "hand":
            obj = live_insert_obj(kind, txt, objs)
            if obj:
                c = copy.deepcopy(s)
                c.pop("pic", None); c.pop("alt", None); c.pop("cam", None); c.pop("wr", None); c.pop("fr", None)
                c["insert"] = True
                c["act"] = {**(c.get("act") or {}), "pins": 1 + (len(objs) % 2), "obj": obj}
                c["things"] = []
                out.append((0, c))
            continue
        if ptype == "prop":
            pw, award = live_prop_for(kind, txt, 0)
            if pw and not cards:
                c = copy.deepcopy(s)
                c["pic"], c["insert"], c["pw"], c["award"], c["obj_line"], c["things"] = "prop", True, pw, award, True, []
                for q in ("alt", "cam", "wr", "fr"):
                    c.pop(q, None)
                out.append((1, c))
            continue
        for v in tab or []:
            if v in used["wr" if ptype != "face" else "fr"] or v == s.get("wr" if ptype != "face" else "fr"):
                continue
            if ptype == "face" and not framing_rules.face_ok(kind, v):
                continue
            c = copy.deepcopy(s)
            c["pic"], c["insert"] = ptype, True
            c["wr" if ptype != "face" else "fr"] = dict(v)
            for q in ("alt", "cam"):
                c.pop(q, None)
            if ptype in ("wide", "crowd") and crowd:
                c["crowd"] = True
            if ptype in PIC_NO_CARD:
                c["things"] = []
            sd = shot_side(c)
            if sd != 0 and sd in nsides:
                continue
            out.append((2 + (0 if sd else 1), c))
    out.sort(key=lambda x: x[0])
    for _r, c in out:
        framing_rules.fix_shot(c)      # Dec 11 (L13, oprah 13): a candidate of a pair act / a carded cut comes inside the framing rules (a pair wide k >= 1.0) before it is judged, so the rules do not rule out every picture of it
    def _fitted_twin(c: dict) -> bool:      # Dec 11 (L16, taylor 9 / 10: two different mid variants both snapped by fit_pic to k 0.4 h 0.25 = the same picture twice): a picture whose FITTED camera another picture cut of the reel already has is no new picture
        key = "fr" if c.get("pic") == "face" else "wr"
        return c.get("pic") in ("wide", "mid", "face", "crowd") and any(j != i and x.get("pic") == c.get("pic") and x.get(key) == c.get(key) for j, x in enumerate(shots))
    return [c for _r, c in out if not _fitted_twin(c)][:k]


def _far_framings(s: dict, kind: str | None, crowd: bool, txt: str) -> list:
    """Dec 11 (L14) every FRAMING a room shot can take, as (label, copy of s): its own act camera from the whole pool (both sides, three size classes, front / side wall, three hero places = reverse angle, wide <-> close, other wall),
    and the picture types face / mid / wide / crowd / prop in every variant of their table (a close-up, a wide with the room, the thing of the line). Guards as live_type_candidates: a figure card or a pop-up mention keeps the room framings,
    face only for acts that allow it. The shot itself comes first (zone / tone alone)."""
    out: list = [("same", copy.deepcopy(s))]
    cards = bool(s.get("cards"))
    things = any(isinstance(x, dict) and x.get("pop") for x in (s.get("things") or []))
    own = framing_rules.pair_cut(s) or framing_rules.card_room_needed(s)

    def base() -> dict:
        c = copy.deepcopy(s)
        for q in ("pic", "wr", "fr", "pk", "pw", "award", "obj_line", "cam"):
            c.pop(q, None)
        return c
    if not own and not (s.get("act") or {}).get("pins"):
        desk = kind in ("sign_at_desk", "slap_card", "type_code")
        pool = live_cam_pool(kind)
        if cards:
            pool = [x for x in pool if x[3] == 0.0] or pool
        if kind in LIVE_FACE_SIDE:
            pool = [x for x in pool if x[0] == LIVE_FACE_SIDE[kind]] or pool
        for side, kk, bg, pos in pool:
            c = base()
            c["insert"] = False
            c.pop("insert", None)
            c["alt"] = {"k": kk, "yaw": max(-0.28, min(0.28, side * bg)) if desk else side * bg, "dy": LIVE_DY.get(kk, 0.1), "dx": pos}
            out.append((f"cam{side}/{kk}/{bg}/{pos}", c))
    for ptype, tab in (("wide", WIDE_VARIANTS), ("mid", MID_VARIANTS), ("face", FACE_VARIANTS), ("crowd", CROWD_VARIANTS)):
        if ptype in PIC_NO_CARD and (cards or things):
            continue
        if ptype == "face" and kind in framing_rules.PIC_NO_FACE:
            continue
        if ptype == "crowd" and not crowd:
            continue
        for v in tab:
            if ptype == "face" and not framing_rules.face_ok(kind, v):
                continue
            c = base()
            c["pic"], c["insert"] = ptype, True
            c["fr" if ptype == "face" else "wr"] = dict(v)
            for q in ("alt",):
                c.pop(q, None)
            if ptype in ("wide", "crowd") and crowd:
                c["crowd"] = True
            if ptype in PIC_NO_CARD:
                c["things"] = []
            out.append((f"{ptype}/{json.dumps(v, sort_keys=True)}", c))
    if kind and not cards and not framing_rules.pic_banned("prop", kind):      # (Dec 12 L26: no prop picture - nobody in the frame)
        pw, award = live_prop_for(kind, txt, 0)
        if pw:
            c = base()
            c["pic"], c["insert"], c["pw"], c["award"], c["obj_line"], c["things"] = "prop", True, pw, award, True, []
            c.pop("alt", None)
            out.append(("prop", c))
    return out


def live_far_levers(shots: list, i: int, zones: list, k: int, rnd: int = 0, seen: dict | None = None, accept=None) -> list:
    """Dec 11 (L14, cloud 48778111010: the plan check's repair found NO candidate >= 35 from every other shot for jokic 6 / messi 3 / taylor 4 / oprah 2: the alternatives were one lever each - another zone OR a tone OR a camera - so
    they still looked like the same picture). The FAR levers pull ZONE x TONE x FRAMING together and add what no table had: the far tones (4-7: quarter-turn hues, dusk, pastel), every camera combination (reverse angle, other wall, size jump),
    every picture type and variant (close-up <-> wide <-> prop). Candidates are ranked by the calibrated prediction (look_pred) against EVERY other shot of the reel, earlier AND later, the best of each zone first
    (a zone is the lever that moves pixels), `accept(candidate)` = the caller's plan-rule filter, `rnd` shifts the sample so a second pass sees other ones. Plan rules are the caller's filter (shot_search.px_check). Returns up to k copies of shot i."""
    import random
    s = shots[i]
    a = s.get("act") if isinstance(s.get("act"), dict) else {}
    kind = a.get("kind")
    if s.get("cam") or zone_insert(s) or kind == "open_door":
        return []
    room = bool(s.get("build") and s.get("zi") is not None and zones)
    if not room and not (kind and s.get("alt") and not s.get("pic")):      # (a SET shot - pitch / court / town, no room - has no zone or tone: only its camera moves, every combination of the pool)
        return []
    home = dict(zones[0].get("theme") or {}) if zones else {}
    idx = [q for q, x in enumerate(shots) if x.get("build") and x.get("zi") is not None and not zone_insert(x)]
    seq = [shots[q]["zi"] for q in idx]
    me = idx.index(i) if i in idx else -1
    run_ok = lambda c: me < 0 or all(not (z[q] == z[q + 1] == z[q + 2]) for z in [[c if m == me else v for m, v in enumerate(seq)]] for q in range(len(z) - 2))      # noqa: E731
    zc = [c for c in range(len(zones)) if (c == s["zi"] or run_ok(c)) and (not kind or live_zone_allows(kind, zones[c]))] if room else [None]
    crowd = bool(kind in PIC_PERFORM)
    framings = _far_framings(s, kind, crowd, str(s.get("_txt") or ""))
    if not room:
        framings = [f for f in framings if f[1].get("alt") and not f[1].get("pic")]
    others = [(j, look_of(x)) for j, x in enumerate(shots) if j != i and look_of(x)]

    def free_visit(zz: int) -> int:
        used_v = {look_key(shots[q])[2] for q in idx if q != i and shots[q]["zi"] == zz and look_key(shots[q])}
        v0 = int(((zones[zz].get("theme") or {}) if zones[zz].get("kind") or zones[zz].get("corner") else home).get("variant") or 0)
        return next((v for v in range(5) if (v0 + 2 * v) % 5 not in used_v), 0)
    rng = random.Random(f"far:{i}:{rnd}:{kind}")
    combos = [(z, tn, f) for z in zc for tn in ((0,) + tuple(range(1, LIVE_TONES)) + FAR_TONES if room else (0,)) for f in range(len(framings))]
    rng.shuffle(combos)
    done = (seen if seen is not None else {}).setdefault(("far", i), set())
    scored: list = []
    for z, tn, f in combos[:6000]:
        key = (z, tn, framings[f][0])
        if key in done:
            continue
        c = copy.deepcopy(framings[f][1])
        if room:
            if z != s["zi"] or tn:
                live_set_zone(c, zones[z], home, free_visit(z), tn)
            c["zi"] = z
        me_l = look_of(c)
        if not me_l or c == s:
            continue
        pred = min((look_pred(me_l, ol) - (0.0 if j < i else 3.0) for j, ol in others), default=99.0)
        scored.append((pred, key, c))
    scored.sort(key=lambda x: -x[0])
    groups: dict = {}      # (zone, framing family) -> candidates, best first: the pick takes one of each group in turn, so a pass never is 24 close-ups of one colour
    for pred, key, c in scored:
        groups.setdefault((c.get("zi"), re.split(r"[/\d-]", key[2])[0] or "cam", key[1]), []).append((key, c))
    order = sorted(groups, key=lambda g: -next(p for p, _k, c in scored if (c.get("zi"), re.split(r"[/\d-]", _k[2])[0] or "cam", _k[1]) == g))
    out: list = []
    while len(out) < k and any(groups.values()):
        for g in order:
            if groups[g] and len(out) < k:
                key, c = groups[g].pop(0)
                if accept is None or accept(c):      # (the caller's plan-rule filter runs lazily, on the candidates the pick reaches: ~2/3 of a raw sample break act_type_repeat / pic_framing; a REJECTED one is not marked done: after a neighbour changed it may pass)
                    done.add(key)
                    out.append(c)
    return out


def live_act_candidates(shots: list, i: int, zones: list, field: str, sport: str | None, k: int = 3, partner_acts: tuple = (), accept=None) -> list:
    """Dec 12 (L30, ported from BUILD B20 build_variants_fn act swaps; cloud 48961989574: messi 3 / 4 = the same pitch + the same dribble, taylor 9 / 10 the same map, oprah 4 / 11 / 15 the same acts in
    other rooms - every camera / zone lever of live_far_levers moved a few pixels, the ACT is the lever that changes the picture): copies of shot i whose act is another action that answers its line, not the act of
    the shots it looks like (`partner_acts`), not the acts its neighbours play, one its zone allows (a desk never on a pitch). Acts that give the best fit first (the line's own verbs, then the hero's sport / field).
    A cut that keeps its act (nothing else answers) gets another ACT TIME (t0) instead: a different pose of the same work. `accept(candidate)` = the caller's plan-rule filter. Returns up to k copies."""
    s = shots[i]
    a = s.get("act") if isinstance(s.get("act"), dict) else {}
    kind = a.get("kind")
    if s.get("cam") or a.get("pins") or not kind or kind == "open_door":
        return []
    line = str(s.get("_txt") or s.get("text") or s.get("line") or "")
    room = bool(s.get("build"))
    zs = [s["zi"]] if room and s.get("zi") is not None else []
    near = {(shots[j].get("act") or {}).get("kind") for j in (i - 1, i + 1) if 0 <= j < len(shots) and isinstance(shots[j].get("act"), dict)}
    if room:
        asked = [act for rx, act in LIVE_LINE_ACTS if act not in ("SPORT", "OWN") and re.search(rx, line, re.I)]
        pool = [c for c in asked + live_alt_pool(field, sport)]
    else:
        ok_ = _approved_acts()
        pool = [c for c in live_sport_acts(sport) + [a_ for a_ in ah_actions.SPORT_FAMILY.get(sport or "", []) if a_ in ok_ and a_ in LIVE_ACTION_ACTS] if c not in INDOOR_ACTS]      # Dec 12 (L35, messi 3 / 4: a soccer pitch has ONE room-proven act, so the act lever had nothing to offer): a SET shot (pitch / court, not the room) may play any approved act of his sport - verify keeps one only when its real render is clean
    pool = [c for c in dict.fromkeys(pool) if c != kind and c not in partner_acts and c not in near and c in LIVE_ACTION_ACTS and (not line or live_act_fits_line(c, line)) and (not zones or all(live_zone_allows(c, zones[z]) for z in zs))]
    out: list = []
    for c in pool:
        tmp = list(shots)
        tmp[i] = copy.deepcopy(s)
        live_swap_act(tmp, i, c, single=True)
        cand = tmp[i]
        cand["t0"] = 0
        cand.pop("hit", None)
        if accept is None or accept(cand):
            out.append(cand)
        if len(out) >= k:
            return out
    if not out and kind in partner_acts:      # (nothing else answers: the same act at another time of its loop)
        n = int(s.get("n") or 48)
        for t in (int(n * 0.5), int(n * 0.9), int(n * 0.25)):
            if abs(t - int(s.get("t0") or 0)) < 12:
                continue
            cand = copy.deepcopy(s)
            cand["t0"] = t
            cand.pop("hit", None)
            if accept is None or accept(cand):
                out.append(cand)
            if len(out) >= k:
                break
    return out


def live_type_vary(shots: list, zones: list) -> int:
    """plan pass for act_type_repeat: the later cut of every alike pair becomes another shot type (live_type_candidates) when that breaks no other plan rule and does not look more like an earlier shot
    (toon.look_deficit); else the EARLIER cut of the pair is tried. Returns how many cuts changed."""
    from . import quality_gates as qg
    nz = len(zones or [])
    rules = tuple(r for r in LIVE_PLAN_RULES if r != "act_type_repeat")
    n = 0
    for _ in range(3):
        bad = act_type_errors(shots)
        if not bad:
            break
        moved = False
        for f in bad:
            i = f["shot"]
            if not any(x["shot"] == i for x in act_type_errors(shots)):
                continue
            base = {(x["rule"], x["shot"]) for x in qg.check_plan(shots, True, nz) if x["rule"] in rules}
            js = [i] + [j for j in range(max(0, i - TYPE_WINDOW), i) if (shots[j].get("act") or {}).get("kind") == (shots[i].get("act") or {}).get("kind") and type_alike(shots[j], shots[i], i - j)]
            done = False
            for q in js:
                d0 = look_deficit(shots, q)
                best, bd = None, None
                for c in live_type_candidates(shots, q, 24):
                    old = shots[q]
                    act_motion.fix(c)      # Dec 12 (L34, osaka 5: the only legal type, a wide, was refused for act_idle_plan - the candidate kept the OLD picture's act time): the take starts where the NEW picture's measured row moves
                    shots[q] = c
                    try:
                        if any(type_alike(shots[x], c, abs(x - q)) for x in range(max(0, q - TYPE_WINDOW), min(len(shots), q + TYPE_WINDOW + 1)) if x != q and (shots[x].get("act") or {}).get("kind") == (c.get("act") or {}).get("kind")):
                            continue
                        if {(x["rule"], x["shot"]) for x in qg.check_plan(shots, True, nz) if x["rule"] in rules} - base:
                            continue
                        d = look_deficit(shots, q)
                    finally:
                        shots[q] = old
                    if bd is None or d < bd:
                        best, bd = c, d
                    if d <= max(0.0, d0):
                        break
                if best is not None:
                    shots[q] = best
                    n += 1
                    moved = done = True
                    break
            if done:
                continue
            if _live_type_joint(shots, i, nz, rules, base):      # Dec 11 (L13): no single cut can leave the pair (a frontal cut next to a frontal / side cut of the hero family): both change together
                n += 2
                moved = True
        if not moved:
            break
    return n


def _live_type_joint(shots: list, i: int, nz: int, rules: tuple, base: set) -> bool:
    """joint pass of live_type_vary: the later cut i and an earlier alike cut j of the same act take new pictures TOGETHER (neither alike with the other or with any other cut of the act within the window, no new plan-rule fail)"""
    from . import quality_gates as qg
    kind = (shots[i].get("act") or {}).get("kind")
    for j in [j for j in range(max(0, i - TYPE_WINDOW), i) if (shots[j].get("act") or {}).get("kind") == kind and type_alike(shots[j], shots[i], i - j)]:
        oi, oj = shots[i], shots[j]
        best = None
        for cj in live_type_candidates(shots, j, 10, any_type=True):
            for ci in live_type_candidates(shots, i, 10, any_type=True):
                shots[i], shots[j] = ci, cj
                try:
                    if any(type_alike(shots[x], shots[q], abs(x - q)) for q in (i, j) for x in range(max(0, q - TYPE_WINDOW), min(len(shots), q + TYPE_WINDOW + 1)) if x != q and (shots[x].get("act") or {}).get("kind") == kind):
                        continue
                    if {(x["rule"], x["shot"]) for x in qg.check_plan(shots, True, nz) if x["rule"] in rules} - base:
                        continue
                    d = look_deficit(shots, i) + look_deficit(shots, j)
                finally:
                    shots[i], shots[j] = oi, oj
                if best is None or d < best[0]:
                    best = (d, ci, cj)
            if best is not None and best[0] <= 0:
                break
        if best is not None:
            shots[i], shots[j] = best[1], best[2]
            return True
    return False


def cam_combo(s: dict):
    """the (side, size, swing, position) combination of an acted cut's camera (place track ledger: no combination twice in one zone); None for a picture cut / an insert / no camera"""
    a = s.get("alt")
    if s.get("pic") or s.get("cam") or (s.get("act") or {}).get("pins") or not isinstance(a, dict) or "yaw" not in a:
        return None
    return (1 if a["yaw"] >= 0 else -1, a.get("k"), round(abs(a["yaw"]), 2), a.get("dx"))


def live_look_slots(shots: list, zones: list) -> int:
    """Dec 11 (L3): the LOOK SLOT allocator. In playing order every room shot takes a free (zone, tone, layout) slot: it keeps its zone while that zone still has a tone + layout no earlier shot of the zone uses (the free tone farthest in colour from the zone's used ones,
    the next free layout of v0 + 2k), else it moves to the zone with the most free slots that its act / the face-light / the zone run allow (never a plan rule that was not already broken). The planner's rules stay the judge (live_variety's rule list). Returns how many shots changed."""
    if len(zones) < 2:
        return 0
    from . import quality_gates as qg
    nz = len(zones)
    rules = tuple(r for r in LIVE_PLAN_RULES if r != "look_repeat")      # (look_repeat is the ledger's own job here: a move may clash with a LATER shot that has not been placed yet)
    base = {(f["rule"], f["shot"]) for f in qg.check_plan(shots, True, nz) if f["rule"] in rules}
    home = dict(zones[0].get("theme") or {})
    used: dict = {}      # zone -> {"tone": set, "var": set, "n": int}
    n = 0

    def zth(zi: int) -> dict:
        return dict(zones[zi].get("theme") or {}) if zones[zi].get("kind") else dict(home)

    def tone_col(zi: int, tn: int) -> tuple:
        th = zth(zi)
        return zone_colour({"theme": live_tone(th, tn) if tn else th, "kind": zones[zi].get("kind")})

    def free(zi: int):
        u = used.setdefault(zi, {"tone": set(), "var": set(), "n": 0})
        tones = [tn for tn in range(LIVE_TONES) if tn not in u["tone"]]
        v0 = int(zth(zi).get("variant") or 0)
        ks = [k for k in range(5) if (v0 + 2 * k) % 5 not in u["var"]]
        if not tones or not ks:
            return None
        far = lambda tn: min([sum((a - b) ** 2 for a, b in zip(tone_col(zi, tn), tone_col(zi, o))) ** 0.5 for o in u["tone"]] or [1e9])      # noqa: E731
        return max(tones, key=lambda tn: (far(tn), -tn)), ks[0]

    def put(s: dict, zi: int, k: int, tn: int) -> None:
        live_set_zone(s, zones[zi], home, k, tn)
        s["zi"] = zi

    for i, s in enumerate(shots):
        key = look_key(s)
        if key is None:
            continue
        zi, tn, v = key
        u = used.setdefault(zi, {"tone": set(), "var": set(), "n": 0})
        if tn not in u["tone"] and v not in u["var"]:
            u["tone"].add(tn); u["var"].add(v); u["n"] += 1
            continue
        kind = (s.get("act") or {}).get("kind") if isinstance(s.get("act"), dict) else None
        order = [zi] + sorted((c for c in range(nz) if c != zi), key=lambda c: (used.get(c, {"n": 0})["n"], c))
        placed = False
        for strict in (True, False):      # first a zone where no earlier shot has the same camera combination (side, size, swing, position), then any
            for c in order:
                if c != zi and not live_zone_allows(kind, zones[c]):
                    continue
                f = free(c)
                if f is None:
                    continue
                tn2, k = f
                old = copy.deepcopy(s)
                put(s, c, k, tn2)
                cc = cam_combo(s)
                taken = lambda cc: cc is not None and any(j != i and shots[j].get("zi") == c and cam_combo(shots[j]) == cc for j in range(len(shots)))      # noqa: E731
                if taken(cc) and not strict and s.get("alt") and not s.get("pic") and not s.get("cam"):      # the zone already has this camera: slide it to a free position (the place track's ledger), the act's framing stays
                    for dx in LIVE_POS:
                        s["alt"] = {**s["alt"], "dx": dx}
                        if not taken(cam_combo(s)):
                            break
                    cc = cam_combo(s)
                clash = taken(cc)
                if (strict and clash) or {(x["rule"], x["shot"]) for x in qg.check_plan(shots, True, nz) if x["rule"] in rules} - base:
                    s.clear(); s.update(old)
                    continue
                uu = used.setdefault(c, {"tone": set(), "var": set(), "n": 0})
                uu["tone"].add(tn2); uu["var"].add(int(s["build"]["theme"].get("variant") or 0)); uu["n"] += 1
                n += 1
                placed = True
                break
            if placed:
                break
        if not placed:      # nothing free anywhere: it stays (the gate / the search still look); the zone's ledger counts it
            u["tone"].add(tn); u["var"].add(v); u["n"] += 1
    return n


def _repair_cut(shots: list, zones: list, i: int, rule: str, acts: list) -> bool:
    """Dec 11 (L24): one cut that still breaks the plan rule `rule` tries every (act of `acts` (its own first), zone the act allows, layout visit, tone) until the rule is gone at that cut, NO plan rule fails that did not fail before and no cut is idle (a repair that only moves a fail elsewhere is never taken). True when the cut changed."""
    import copy as _copy
    from . import quality_gates as qg
    nz = len(zones)
    home = dict(zones[0].get("theme") or {})
    base = {(x["rule"], x["shot"]) for x in qg.check_plan(shots, True, nz)}
    bad0 = {q for q, x in enumerate(shots) if act_motion.bad(x)}      # Dec 12 (L34, osaka 5 / 9 / 15: every repair candidate was refused because ANOTHER cut (11, a tennis_serve mid) was already idle at the plan: the repair must not ADD an idle cut, it is not answerable for an old one)
    own = (shots[i].get("act") or {}).get("kind") if isinstance(shots[i].get("act"), dict) else None
    best = None
    for kind in acts:
        for z in range(nz):
            if not live_zone_allows(kind, zones[z]):
                continue
            for visit in range(5):
                for tone in range(LIVE_TONES):
                    if kind == own and tone == 0:
                        continue
                    old = shots[i]
                    c = _copy.deepcopy(old)
                    if kind != own:
                        snap = _copy.deepcopy(shots)
                        live_swap_act(shots, i, kind, single=True)
                        c = shots[i]
                        shots[:] = snap
                        old = shots[i]
                    live_set_zone(c, zones[z], home, visit, tone or None)
                    c["zi"] = z
                    shots[i] = c
                    now = {(x["rule"], x["shot"]) for x in qg.check_plan(shots, True, nz)}
                    ok = (rule, i) not in now and not (now - base) and not ({q for q, x in enumerate(shots) if act_motion.bad(x)} - bad0)
                    shots[i] = old
                    if ok and (best is None or len(now - base) < best[0]):
                        best = (len(now - base), c)
                    if best is not None and best[0] == 0:
                        break
                if best is not None and best[0] == 0:
                    break
            if best is not None and best[0] == 0:
                break
        if best is not None and best[0] == 0:
            break
    if best is None:
        return False
    shots[i] = best[1]
    return True


def live_look_repair(shots: list, zones: list, field: str = "", sport: str | None = None) -> int:
    """Dec 11 (L24, messi 13 on the re-measured picture rows): the slot allocator moves a shot only to a zone with a free tone AND layout and keeps the rest of the plan, so one look_repeat could survive every pass. Last resort: the failing cut tries every (zone, layout visit, tone)
    of its own act, then of the acts that answer its line (live_cap_pool): see _repair_cut. Returns how many cuts changed."""
    if len(zones) < 2:
        return 0
    from . import quality_gates as qg
    n = 0
    for f0 in [x for x in qg.check_plan(shots, True, len(zones)) if x["rule"] == "look_repeat"]:
        i = f0["shot"]
        if not any(x["rule"] == "look_repeat" and x["shot"] == i for x in qg.check_plan(shots, True, len(zones))):
            continue
        own = (shots[i].get("act") or {}).get("kind") if isinstance(shots[i].get("act"), dict) else None
        pool = live_cap_pool(shots, i, field, sport, zones, {}, loose=True) if own else []
        n += int(_repair_cut(shots, zones, i, "look_repeat", [own] + [a for a in pool if a != own]))
    return n


def live_idle_pics(shots: list, zones: list) -> int:
    """Dec 12 (L34, osaka 11 tennis_serve mid, dolly 8 sign_contract face: act_idle_plan on the FINAL plan - the measured row of that picture kind has no start where both gate frames move, and live_idle_acts left the act as it is): the cut keeps its ACT and takes ANOTHER picture type (live_type_candidates, any type)
    whose measured row has a clean start (act_motion.fix), when that adds no plan-rule fail and no idle cut elsewhere and is not alike with a same-act neighbour. Returns how many cuts changed."""
    from . import quality_gates as qg
    nz = len(zones or [])
    n = 0
    for i in range(len(shots)):
        if not act_motion.bad(shots[i]) or (shots[i].get("act") or {}).get("pins"):
            continue
        base = {(x["rule"], x["shot"]) for x in qg.check_plan(shots, True, nz)}
        bad0 = {q for q, x in enumerate(shots) if act_motion.bad(x)}
        kind = (shots[i].get("act") or {}).get("kind")
        for c in live_type_candidates(shots, i, 30, any_type=True):
            if shot_type(c) == shot_type(shots[i]):
                continue
            act_motion.fix(c)
            old = shots[i]
            shots[i] = c
            try:
                ok = (not act_motion.bad(c)
                      and not any(type_alike(shots[x], c, abs(x - i)) for x in range(max(0, i - TYPE_WINDOW), min(len(shots), i + TYPE_WINDOW + 1)) if x != i and (shots[x].get("act") or {}).get("kind") == kind)
                      and not ({(x["rule"], x["shot"]) for x in qg.check_plan(shots, True, nz)} - base)
                      and not ({q for q, x in enumerate(shots) if act_motion.bad(x)} - bad0))
            finally:
                shots[i] = old
            if ok:
                shots[i] = c
                n += 1
                break
    return n


def live_type_repair(shots: list, zones: list, field: str = "", sport: str | None = None) -> int:
    """Dec 11 (L24, jokic 8: a 4-cut line of raise_trophy has only 3 legal shot types once its mid / face pictures are banned - act, wide, prop - so the 4th cut repeats one): the later cut of an act_type_repeat that live_type_vary cannot re-type becomes ANOTHER act
    that answers the line, or one of the hands-on acts, in a room that allows it (see _repair_cut). Returns how many cuts changed."""
    if len(zones) < 2:
        return 0
    from . import quality_gates as qg
    n = 0
    for f0 in [x for x in qg.check_plan(shots, True, len(zones)) if x["rule"] == "act_type_repeat"]:
        i = f0["shot"]
        if not any(x["rule"] == "act_type_repeat" and x["shot"] == i for x in qg.check_plan(shots, True, len(zones))):
            continue
        own = (shots[i].get("act") or {}).get("kind") if isinstance(shots[i].get("act"), dict) else None
        pool = live_cap_pool(shots, i, field, sport, zones, {}, loose=True) if own else []
        acts = [a for a in pool if a != own] + [a for a in LIVE_NEW_ACTS + ("sign_at_desk", "slap_card", "count_cash", "post_video", "point_map") if a != own and a not in pool]
        n += int(_repair_cut(shots, zones, i, "act_type_repeat", acts))
    return n


def live_variety(shots: list, zones: list) -> int:
    """Dec 10 round 2 (the variety budget): in order, every shot whose look is not told apart from the shots before it (look_deficit > 0) takes the candidate lever set with the smallest deficit, never one that breaks a plan rule
    (zone run, act / zone repeat, act run look ...). Two passes. Returns how many shots changed."""
    from . import quality_gates as qg
    nz = len(zones)
    rules = LIVE_PLAN_RULES
    base = {(f["rule"], f["shot"]) for f in qg.check_plan(shots, True, nz) if f["rule"] in rules}
    n = 0
    seen: dict = {}
    for rnd in range(2):
        for i in range(len(shots)):
            d0 = look_deficit(shots, i)
            if d0 <= 0:
                continue
            best, bd = None, d0
            for c in live_levers(shots, i, zones, 30, rnd, seen):
                old = shots[i]
                shots[i] = c
                d = look_deficit(shots, i)
                ok = d < bd and not ({(f["rule"], f["shot"]) for f in qg.check_plan(shots, True, nz) if f["rule"] in rules} - base)
                shots[i] = old
                if ok:
                    best, bd = c, d
                if bd == 0:
                    break
            if best is not None:
                shots[i] = best
                n += 1
    return n


def line_id(s: dict):
    """the line a shot plays: the planner's scene index while planning, the line text once the props are written"""
    return s.get("_k") if s.get("_k") is not None else s.get("line")


def line_run(shots: list, i: int) -> list[int]:
    """Dec 11 (L18): the cuts of ONE line around shot i = consecutive room shots with the same act AND the same line (act_runs also joins two neighbouring lines that play the same act)"""
    k, ln = (shots[i].get("act") or {}).get("kind"), line_id(shots[i])
    ok = lambda q: 0 <= q < len(shots) and shots[q].get("build") and (shots[q].get("act") or {}).get("kind") == k and line_id(shots[q]) == ln      # noqa: E731
    a = b = i
    while ok(a - 1):
        a -= 1
    while ok(b + 1):
        b += 1
    return list(range(a, b + 1))


def live_swap_act(shots: list, i: int, kind: str, single: bool = False, line_only: bool = False) -> list[int]:
    """Dec 10: shot i's whole line (its run of cuts with the same act) plays `kind` instead; hand inserts keep their object rig. Returns the shots changed. single=True (Dec 11 L18): only shot i's own cut"""
    run = [i] if single else line_run(shots, i) if line_only else next((r for r in act_runs(shots) if i in r), [i])
    done = []
    for q in run:
        a = shots[q].get("act") or {}
        if a.get("pins"):
            continue
        shots[q]["_ahist"] = list(shots[q].get("_ahist") or []) + [a.get("kind")]      # the acts this cut already played (the autofix never flips back to one)
        a = {k: v for k, v in a.items() if k not in ("kind", "text", "text2", "sway", "obj")}
        a["kind"] = kind
        if kind in ("count_cash", "raise_trophy", "guitar", "sing_stage"):
            a["sway"] = 0.32
        if kind in LIVE_NEW_ACTS:
            a.update(live_new_args(kind, str(shots[q].get("_txt") or shots[q].get("text") or shots[q].get("line") or "")))
        shots[q]["act"] = a
        done.append(q)
    return done


ADJ_SOLO_RUN = 2      # Dec 12 (L27, Sam on oprah 14 / 15 / 16: three 'lift the trophy from the box' cuts in a row, 8 / 9 / 10 the laptop chart): ANY act plays at most this many cuts in a row (a cut whose line has no other act that answers it is stamped `_runok` = this act by live_adjacent_acts, like act_cap's `_capok`)
ADJ_PAIR_RUN = 2      # Dec 11 (L18, oprah 11 / 12 / 13: three "DEAL!" handshakes in a row): a two-person act plays at most this many cuts in a row (the pair stands in the same arrangement, a third cut is the same picture)


def act_adjacent_errors(shots: list) -> list[dict]:
    """plan rule act_adjacent: (1) two consecutive shots never play the same act when their LINES differ (an act repeated right after a line boundary); (2) a two-person act (handshake_deal ...) plays at most ADJ_PAIR_RUN cuts in a row"""
    fails, run = [], 0
    for i, s in enumerate(shots):
        a = s.get("act") if isinstance(s.get("act"), dict) else {}
        k = a.get("kind")
        p = shots[i - 1] if i else {}
        pk = (p.get("act") or {}).get("kind") if isinstance(p.get("act"), dict) else None
        if not s.get("build") or not k or k == "open_door" or a.get("pins"):
            run = 0
            continue
        same = bool(i and p.get("build") and pk == k and not (p.get("act") or {}).get("pins"))
        run = run + 1 if same else 1
        if same and line_id(s) != line_id(p):
            fails.append({"rule": "act_adjacent", "shot": i, "frame": s.get("a"), "detail": f"shot {i} plays act {k!r} right after shot {i - 1} of ANOTHER line: the next line takes another act"})
        elif run > ADJ_PAIR_RUN and k in LIVE_PARTNER_ACTS:
            fails.append({"rule": "act_adjacent", "shot": i, "frame": s.get("a"), "detail": f"cut {run} in a row of the two-person act {k!r}: the same pair in the same arrangement (max {ADJ_PAIR_RUN})"})
        elif run > ADJ_SOLO_RUN and s.get("_runok") != k:
            fails.append({"rule": "act_adjacent", "shot": i, "frame": s.get("a"), "detail": f"cut {run} in a row of the act {k!r} (max {ADJ_SOLO_RUN}): the same act three cuts running reads samey, the third cut plays another act that answers its line"})
    return fails


ACT_CAP = 2      # Dec 11 (L22, oprah: post_video in 6 of 21 shots, messi raise_trophy 8, taylor sing_stage 7): one act plays at most this many hero cuts per reel
LIVE_CAP_FREE = ("open_door", "home_cheer")
LIVE_WIDE_ACTS = {"music": ("sing_stage", "guitar"), "creator": ("post_video", "gaming"), "film": ("post_video", "mocap_suit"), "tech": ("type_code",)}      # + the generic work acts below, each still gated by live_act_fits_line (a line is never answered by an act it does not belong to)
LIVE_WIDE_GENERIC = ("sign_at_desk", "count_cash", "raise_trophy", "slap_card", "point_map", "handshake_deal") + LIVE_NEW_ACTS


def act_cap_errors(shots: list) -> list[dict]:
    """plan rule act_cap: a hero act (not an insert, not the door / home shot) plays at most ACT_CAP cuts per reel. The cuts after the cap fail, unless the planner stamped them `_capok` = this act
    (live_cap_acts found no other act that answers that line: the pool is out, never an act the line does not fit)"""
    seen: dict = {}
    fails = []
    for i, s in enumerate(shots):
        a = s.get("act") if isinstance(s.get("act"), dict) else {}
        k = a.get("kind")
        if not s.get("build") or not k or k in LIVE_CAP_FREE or a.get("pins"):
            continue
        seen[k] = seen.get(k, 0) + 1
        if seen[k] > ACT_CAP and s.get("_capok") != k:
            fails.append({"rule": "act_cap", "shot": i, "frame": s.get("a"), "detail": f"shot {i} is cut {seen[k]} of act {k!r} in this reel (max {ACT_CAP}): another act that answers the line"})
    return fails


CAP_POOL_MIN = 7      # Dec 11 (L23): a cut whose line has at least this many acts that answer it (its own act + CAP_POOL_MIN - 1 others) (measured, in a zone that allows them) has no excuse: act_cap is a HARD rule there (the planner never stamps `_capok`)


def live_cap_pool(shots: list, i: int, field: str, sport: str | None, zones: list | None, counts: dict, loose: bool = False) -> list[str]:
    """acts shot i may take under the cap: what its line asks for, his own work, the sport acts, then the generic work acts - all measured (act_motion table), fitting the line, in a zone that allows them,
    under the cap, and not the act of the cut before / after (a line alternates)"""
    from . import act_motion
    s = shots[i]
    kind = (s.get("act") or {}).get("kind")
    line = str(s.get("_txt") or s.get("text") or s.get("line") or "")
    meas = set(act_motion.load())
    asked = [a for rx, a in LIVE_LINE_ACTS if re.search(rx, line, re.I)]
    asked = [live_sport_acts(sport)[0] if a == "SPORT" and live_sport_acts(sport) else live_alt_pool(field, sport)[0] if a == "OWN" and live_alt_pool(field, sport) else a for a in asked]
    pool: list = []
    for a in asked + list(LIVE_WIDE_ACTS.get(field, ())) + live_sport_acts(sport) + list(live_alt_pool(field, sport)) + list(LIVE_WIDE_GENERIC):
        if a not in pool and a not in ("SPORT", "OWN"):
            pool.append(a)
    near = {(shots[j].get("act") or {}).get("kind") for j in (i - 1, i + 1) if 0 <= j < len(shots) and shots[j].get("build") and not (shots[j].get("act") or {}).get("pins")}
    zi = s.get("zi")
    zs = zones or []
    return [a for a in pool if a != kind and a in LIVE_ACTION_ACTS and a in meas and (loose or counts.get(a, 0) < ACT_CAP) and live_act_fits_line(a, line) and a not in LIVE_PARTNER_ACTS and (loose or a not in near)
            and (not zs or zi is None or live_zone_allows(a, zs[zi]))]


def live_cap_acts(shots: list, zones: list, plan: dict | None = None) -> int:
    """planner pass for act_cap: every cut past an act's cap takes another act that answers its LINE (single cut: a line alternates two acts), never one a plan rule objects to; a cut with no such act is stamped
    (`_capok`) and stays. Returns the cuts changed"""
    from . import quality_gates as qg
    from . import act_motion
    p = plan or {}
    nz = len(zones)
    rules = LIVE_PLAN_RULES
    n = 0
    for s in shots:
        s.pop("_capok", None)
    for _ in range(len(shots) * 2):
        errs = act_cap_errors(shots)
        if not errs:
            break
        done = False
        for e in reversed(errs):
            i = e["shot"]
            counts: dict = {}
            for q, sq in enumerate(shots):
                kq = (sq.get("act") or {}).get("kind") if isinstance(sq.get("act"), dict) else None
                if sq.get("build") and kq and not (sq.get("act") or {}).get("pins"):
                    counts[kq] = counts.get(kq, 0) + 1
            base = {(f["rule"], f["shot"]) for f in qg.check_plan(shots, True, nz) if f["rule"] in rules}
            for kind in live_cap_pool(shots, i, str(p.get("live_field") or ""), p.get("live_sport"), zones, counts):
                old = [dict(x) for x in shots]
                ch = live_swap_act(shots, i, kind, single=True)
                for q in ch:
                    act_motion.fix(shots[q])
                now = {(f["rule"], f["shot"]) for f in qg.check_plan(shots, True, nz) if f["rule"] in rules}
                if now - base or any(act_motion.bad(shots[q]) for q in ch):
                    shots[:] = old
                    continue
                n += len(ch)
                done = True
                break
            if done:
                break
            if len(live_cap_pool(shots, i, str(p.get("live_field") or ""), p.get("live_sport"), zones, counts, loose=True)) >= CAP_POOL_MIN - 1:
                continue      # Dec 11 (L23): the line has enough acts that answer it: no excuse, the cut stays a plan-rule fail (hard cap)
            shots[i]["_capok"] = (shots[i].get("act") or {}).get("kind")
        if not done:
            break
    return n


def live_idle_acts(shots: list, zones: list, plan: dict) -> int:
    """Dec 11 (L19, cloud 48837707892: 22 idle frames over the 4 reels): planner pass for act_idle_plan. act_motion.plan() moved every cut to a window where its act moves at the strict measure; a cut whose act has NO such window
    (open_door after 1.5 s, a face picture of a hand act ...) plays another action act that answers its line and moves at its windows, judged on the whole plan (no plan-rule fail added). Returns the cuts changed"""
    from . import quality_gates as qg
    n = 0
    for i in range(len(shots)):
        if act_motion.bad(shots[i]) and not (shots[i].get("act") or {}).get("pins"):
            base0, old = qg.plan_keys(shots, plan), copy.deepcopy(shots[i])
            if act_motion.fix(shots[i]) and not (qg.plan_keys(shots, plan) - base0):      # (a later pass moved the cut: its start goes back to a moving window; Dec 11 L20: never a camera swing, it made back_view / face_hidden)
                n += 1
                continue
            shots[i].clear(); shots[i].update(old)
            if qg.idle_cure_by_act(shots, i, plan, qg.plan_keys(shots, plan)):
                n += 1
    return n


def live_adjacent_acts(shots: list, zones: list, plan: dict | None = None) -> int:
    """planner pass for act_adjacent: the offending cut (a later line: its whole run; a third pair cut: that cut only) takes another action act that answers its line, never one a plan rule objects to. Returns the shots changed"""
    from . import quality_gates as qg
    from . import act_motion
    p = plan or {}
    nz = len(zones)
    rules = LIVE_PLAN_RULES + ("act_adjacent",)
    n = 0
    for _ in range(len(shots) * 2):
        errs = act_adjacent_errors(shots)
        if not errs:
            break
        done = False
        for e in errs:
            i = e["shot"]
            single = "two-person" in e["detail"] or "in a row of the act" in e["detail"]      # (a third cut of one solo act in a row: that cut only, like a third pair cut)
            base = {(f["rule"], f["shot"]) for f in qg.check_plan(shots, True, nz) if f["rule"] in rules}
            for loose in (False, True, None):
                old = [dict(x) for x in shots]
                if loose is None:      # the line's own next cut plays another act (a line alternates acts): the two cuts trade acts
                    j = i + 1
                    ki, kj = (shots[i].get("act") or {}).get("kind"), (shots[j].get("act") or {}).get("kind") if j < len(shots) else None
                    if single or kj in (None, ki) or line_id(shots[j]) != line_id(shots[i]) or not shots[j].get("build") or (shots[j].get("act") or {}).get("pins") or (shots[i].get("act") or {}).get("pins") or kj in LIVE_PARTNER_ACTS:
                        continue
                    ch = live_swap_act(shots, i, kj, single=True) + live_swap_act(shots, j, ki, single=True)
                else:
                    kind = live_other_act(shots, i, str(p.get("live_field") or ""), p.get("live_sport"), zones, tuple(LIVE_PARTNER_ACTS), bool(loose), line_only=not single)
                    if not kind:
                        continue
                    ch = live_swap_act(shots, i, kind, single=single, line_only=True)
                for q in ch:
                    act_motion.fix(shots[q])
                now = {(f["rule"], f["shot"]) for f in qg.check_plan(shots, True, nz) if f["rule"] in rules}
                new = now - base
                later = ("act_adjacent", "act_type_repeat", "act_zone_repeat", "act_run_look", "look_repeat", "pic_framing", "pair_framing", "card_framing")      # (the passes that run after this one repair these; the others would stay broken)
                if ("act_adjacent", i) in now or any(r not in (later if loose is None else ("act_adjacent",)) for r, _ in new) or (loose is False and new):
                    shots[:] = old
                    continue
                n += len(ch)
                done = True
                break
            if done:
                break
        if not done:
            for e in errs:      # Dec 12 (L27): a third cut of one act in a row that NO other act can replace (the line has no other act that answers it, or every swap breaks a plan rule): it stays, stamped like act_cap's `_capok`
                if "in a row of the act" in e["detail"]:
                    shots[e["shot"]]["_runok"] = (shots[e["shot"]].get("act") or {}).get("kind")
            break
    return n


def live_solo_act(shots: list, i: int, plan: dict | None, exclude: tuple = ()) -> str | None:
    """Dec 11 (L16): a SOLO / standing action act for shot i's line (the autofix used to swap a partner / seated / chest-covering act for the home_cheer emote): an act that answers the line, in his
    pool, outside `exclude`; None = none left (the shot keeps its act and the fail stays visible)"""
    p = plan or {}
    return live_other_act(shots, i, str(p.get("live_field") or ""), p.get("live_sport"), p.get("live_zones") or [], exclude)


def live_hover_things(shots: list) -> int:
    """Dec 11 (L16, Sam, taylor 9-10 "she stands holding a white cylinder doing nothing", messi / oprah the same with a cup / a radio): a hand-height `thing` (y 0.3-1.6, near him) in a hero room shot
    hangs in the air beside his hand with no act using it, so it reads as a prop he holds and does nothing with. A room shot never carries one: the word that named it pops on its beat
    instead (the owner's mention pop, kind model), and the act's own object shows the line. Returns how many things became pops"""
    n = 0
    for s in shots:
        if not s.get("build") or not s.get("things"):
            continue
        keep, hov = [], []
        for t in s["things"]:
            at = t.get("at")
            (hov if isinstance(at, (list, tuple)) and len(at) == 3 and 0.3 <= float(at[1]) <= 1.6 and abs(float(at[0])) <= 1.2 else keep).append(t)
        if not hov:
            continue
        pops = list(s.get("pops") or [])
        for t in hov:
            if len(pops) < 4 and not any(p.get("model") == t.get("name") for p in pops):
                pops.append({"kind": "model", "model": t["name"], "f": int(s["a"]) + int(int(s["n"]) * 0.3)})
            n += 1
        s["things"] = keep
        if pops:
            s["pops"] = pops
    return n


def live_other_act(shots: list, i: int, field: str, sport: str | None, zones: list | None = None, exclude: tuple = (), loose: bool = False, line_only: bool = False) -> str | None:
    """Dec 10: another action act for shot i's line: not the act itself, not an act a shot within LIVE_REPEAT_WINDOW (outside the line) plays in this zone, not an act its neighbours play,
    and one this shot's zone allows (a desk never on a pitch). Performance acts come first, behind-the-scenes acts after (room_kits.LIVE_ALT_ACTS)."""
    s = shots[i]
    kind = (s.get("act") or {}).get("kind")
    run = line_run(shots, i) if line_only else next((r for r in act_runs(shots) if i in r), [i])
    zs = [shots[q].get("zi") for q in run if shots[q].get("zi") is not None]
    near = {(shots[j].get("act") or {}).get("kind") for j in range(max(0, run[0] - 1), min(len(shots), run[-1] + (1 if loose else 2))) if j not in run}      # (loose, Dec 11 L18: only the line BEFORE counts; the line after is re-checked by its own act_adjacent pass)
    used = {(shots[j].get("act") or {}).get("kind") for j in range(len(shots)) if j not in run and abs(j - i) <= LIVE_REPEAT_WINDOW and shots[j].get("zi") in zs}
    hist = {h for q in run for h in (shots[q].get("_ahist") or [])}
    anywhere = {(shots[j].get("act") or {}).get("kind") for j in range(len(shots)) if j not in run}
    line = str(s.get("_txt") or s.get("text") or s.get("line") or "")      # Dec 11 (L16): the swap answers the LINE (a place line -> the map, a ranking line -> the board), never a cheer
    asked = [act for rx, act in LIVE_LINE_ACTS if act not in ("SPORT", "OWN") and re.search(rx, line, re.I)]
    cands = [a for a in asked + live_alt_pool(field, sport) if a != kind and a not in hist and a not in near and a not in used and live_act_fits_line(a, line) and a in LIVE_ACTION_ACTS and a not in exclude
             and (not zones or all(live_zone_allows(a, zones[z]) for z in zs))]
    return next((a for a in cands if a not in anywhere), cands[0] if cands else None)      # an act no other line plays first


def ah_build(shots: list, live: bool = False, plan_rep: int = 0, field: str = "", zones: list | None = None, sport: str | None = None) -> None:
    """Dec 3 build format: whatever the generic passes did, a shot that carries `build` stays in the buildroom, never plays the stage
    outro, and the pieces pop in only on the FIRST shot of the line that adds them (later cuts of the same line: add = -1)."""
    seen: set = set()
    for s in shots:
        b = s.get("build")
        if not b:
            continue
        s["set"] = "buildroom"
        s.pop("outro", None)
        k = s.get("_k")
        if k in seen:
            s["build"] = {**b, "add": -1}
        seen.add(k)
    # every buildroom shot USES the newest piece: no shot without an action, never an emote; a line's cuts keep ONE act and alternate framing
    for s in shots:        # Dec 4 (Costco: the opening street became a store front whose sign the door clipped): outside shots are always the plain street / town
        if not s.get("build") and not live:
            if s.get("set") not in ("street", "town"):
                s["set"] = "street"
            s["things"] = []; s.pop("cam", None); s.pop("insert", None); s.pop("pops", None)      # no mention things (a corner-shop with a clipped sign) and no spread camera behind the street set
            if s.get("alt"):
                s["alt"] = {**s["alt"], "yaw": max(-0.3, min(0.3, s["alt"].get("yaw", 0)))}
    line_act: dict = {}
    last_live_act = None
    prev, j = None, 0
    for s in shots:
        b = s.get("build")
        if not b:
            prev = None
            continue
        k = s.get("_k")
        cur = (s.get("act") or {}).get("kind")
        if cur and cur not in BUILD_USE_ACTS and not live:
            raise ValueError(f"build plan: buildroom shot at frame {s.get('a')} has the idle act {cur!r} (stand / emote / cheer is never allowed): use one of {BUILD_USE_ACTS}")
        if k not in line_act:
            if live:      # the planner rule: a hero shot in his room uses a MOVING act tied to this line's piece (stand / emotes are replaced)
                from .room_kits import LIVE_MOVING_ACTS
                ltxt = str(s.get("_txt") or s.get("text") or "")
                line_act[k] = cur if cur in LIVE_MOVING_ACTS else live_piece_act((b.get("pieces") or [None])[-1], ltxt)
                if not live_act_fits_line(line_act[k], ltxt) and live_own_act(field, last_live_act):      # Dec 7: his own work, not a stare at a counter / a trophy stand
                    line_act[k] = live_own_act(field, last_live_act)
                line_act[k] = live_hero_act(ltxt, line_act[k], field, sport, last_live_act, tuple(v for kk, v in line_act.items() if kk != k))      # Dec 10 (Taylor: three sing_stage lines = the same pink-stage picture 3 times): each line takes an act no earlier line has; Dec 10: a real action tied to the line (never a passive wind-up / counter stare / stand)
                last_live_act = line_act[k]
            else:
                line_act[k] = cur if cur in BUILD_USE_ACTS else piece_act((b.get("pieces") or [None])[-1])
        if cur != line_act[k]:
            s["act"] = {"kind": line_act[k]}
        j = j + 1 if prev is not None and prev.get("_k") == k else 0
        if j and prev.get("view") == s.get("view") and "cam" not in s:
            first = next((x for x in shots if x.get("_k") == k and x.get("build")), s)
            v0 = first.get("view") if first.get("view") in BUILD_VIEW_CYCLE else "ms"
            s["view"] = BUILD_VIEW_CYCLE[(BUILD_VIEW_CYCLE.index(v0) + j) % len(BUILD_VIEW_CYCLE)]
        prev = s
    for s in shots:       # act arguments come from the LINE (a figure on the counter / paper, his surname + the pick number on the board), never from a fixed script
        kind = (s.get("act") or {}).get("kind")
        line = str(s.get("_txt") or s.get("text") or "")
        if live and s.get("build") and kind == "watch_counter" and any((c.get("look") or {}).get("outfit") == "jersey" for c in s.get("chars") or []):
            s["act"] = {**s["act"], "kind": "bump_screen"}      # Dec 4: an athlete DOES something to his number screen: throws / kicks a ball at it and the number bumps up
            kind = "bump_screen"
        if s.get("build") and kind in ("watch_counter", "bump_screen", "sign_at_desk", "slap_card"):
            fig = live_figure(line)
            if kind == "slap_card":
                pick = re.search(r"\b(\d+)(?:st|nd|rd|th)\b", line)
                s["act"] = {**s["act"], "text": str((s["build"].get("theme") or {}).get("name") or "ME"), "text2": pick.group(1) if pick else ("40" if re.search(r"\b(lowest|last[- ]place|worst)\b", line, re.I) else "1" if LIVE_RANK_RX.search(line) else "33")}      # (Dec 11 L16: a ranking line = slot 1 / the last slot, not the draft's 33)
            elif fig:
                s["act"] = {**s["act"], "text": fig, **({"text2": "CONTRACT"} if kind == "sign_at_desk" else {})}
        if live and s.get("build") and kind in LIVE_NEW_ACTS:
            s["act"] = {**s["act"], **live_new_args(kind, line)}
    if live:
        live_hover_things(shots)
        # his room: the hero is BIG (medium / close, never a wide that shrinks him behind a board); trips out: a line's cuts are different pictures
        if plan_rep:     # same brand back to back: a different camera path (mirrored sides), the new trophies / props come from the script's own "add"
            mirror = {"ms": "msL", "msL": "msR", "msR": "ms", "cu": "face", "face": "cu"}
            for s in shots:
                if s.get("build") and "cam" not in s:
                    s["view"] = mirror.get(s.get("view"), s.get("view"))
                    if s.get("alt"):
                        s["alt"] = {**s["alt"], "yaw": -s["alt"].get("yaw", 0)}
        # Dec 4 (Sam): when a trip is the LAST line, the last cut of that line is him back home in his room, with every souvenir on display
        trips = [i for i, s in enumerate(shots) if not s.get("build") and (s.get("act") or {}).get("kind") in LIVE_SOUVENIR]
        rooms = [i for i, s in enumerate(shots) if s.get("build")]
        if trips and rooms and rooms[-1] < trips[-1] == len(shots) - 1 and sum(1 for s in shots if s.get("_k") == shots[-1].get("_k")) >= 2:
            import copy
            lb, last = copy.deepcopy(shots[rooms[-1]]), shots[-1]
            for key in ("set", "build", "chars", "alt", "view", "act"):
                if key in lb:
                    last[key] = lb[key]
            last["build"] = {**last["build"], "add": -1}
            last["act"] = {"kind": "home_cheer"}      # back home: he walks his souvenirs pumping both fists (never a held desk pose)
            last.pop("cam", None)
        souv: list = []        # Dec 4: he comes back from a trip with a souvenir: its banner is on his wall from the next room shot on
        for i, s in enumerate(shots):
            k = (s.get("act") or {}).get("kind")
            if not s.get("build") and k in LIVE_SOUVENIR and LIVE_SOUVENIR[k] not in [x.get("text") for x in souv]:
                souv.append({"name": "k_arena_banner", "at": ("wall2", "wall3", "wall1")[len([x for x in souv if x["name"] == "k_arena_banner"]) % 3], "text": LIVE_SOUVENIR[k]})
                pn, pat = LIVE_SOUVENIR_PIECE[k]
                souv.append({"name": pn, "at": pat})
            elif s.get("build") and souv:
                pcs = s["build"].setdefault("pieces", [])
                have = {(x.get("name"), x.get("text")) for x in pcs}
                pcs.extend(dict(x) for x in souv if (x["name"], x.get("text")) not in have)
        wide_to = {"wide": "ms", "wideL": "msL", "wideR": "msR", "ws": "ms", "hi": "ms", "hi2": "msL", "top": "ms"}
        for s in shots:
            if s.get("build") and s.get("view") in wide_to and "cam" not in s:
                s["view"] = wide_to[s["view"]]
        for s in shots:      # desk / board acts: the camera stays on the side where the desk, the hands and the board are visible (no back-of-the-head shots)
            if s.get("build") and (s.get("act") or {}).get("kind") in ("sign_at_desk", "slap_card", "type_code") and s.get("alt"):
                s["alt"] = {**s["alt"], "yaw": max(-0.28, min(0.28, s["alt"].get("yaw", 0)))}
        for s in shots:      # Dec 4 (measured on the RENDER by probe.ts / quality_gates.py): no foreground bystander heads, kits keep their brand colour, no pulled-back lens that shrinks him
            keep = (s.get("act") or {}).get("kind") in ("handshake_deal", "hand_over", "high_five", "chest_bump")      # a bystander stays only when he DOES something with the hero
            s["chars"] = [c for i, c in enumerate(s.get("chars") or []) if i == 0 or (keep and not c.get("fg"))]
            if (s.get("act") or {}).get("kind") and (s.get("build") or {}).get("theme"):          # every live act can take the brand colour (chair, boat, well roof ...)
                s["act"] = {**s["act"], "color": s["build"]["theme"].get("main") or "#2a6fd6"}
            if (s.get("act") or {}).get("kind") in ("count_cash", "raise_trophy", "guitar", "sing_stage"):
                s["act"] = {**s["act"], "sway": 0.32}      # arm-work acts: the body sways too (the probe's idle rule)
            for c in s["chars"]:
                lk = c.get("look") or {}
                if lk.get("outfit") == "jersey":
                    lk["flat"] = True
            if s.get("alt") and "cam" not in s:
                al = s["alt"]
                s["alt"] = {**al, "k": min(al.get("k", 1.0), 0.75), "dy": min(al.get("dy", 0.0), 0.25), "dx": max(-0.4, min(0.4, al.get("dx", 0.0)))}
            if not s.get("build") and "cam" not in s and s.get("view") in ("wide", "wideL", "wideR", "ws"):
                s["view"] = "ms"
        trip_alts = [None, {"yaw": 0.55, "k": 0.62, "dy": 0.0}, {"yaw": -0.35, "k": 0.78, "dy": -0.9}]
        j = 0
        for i, s in enumerate(shots):
            if s.get("build"):
                j = 0
                continue
            j = j + 1 if i and shots[i - 1].get("_k") == s.get("_k") and not shots[i - 1].get("build") else 0
            alt = trip_alts[j % 3]
            if alt and "cam" not in s:
                s["alt"] = dict(alt)
    # Dec 4 (Costco: hand_disc in 5 of 9 shots): no act in more than 2 lines of one script, never the same act on two lines in a row; acts that the line's noun needs stay
    if not live:      # (LIVE keeps the act its line names: a trip act swapped for a generic one is a wrong picture)
        order = []
        for s in shots:
            if s.get("build") and s.get("_k") not in order:
                order.append(s.get("_k"))
        used: dict = {}
        prev_act = None            # (the outside opening does not count: the first room line may be the "carry in" line itself)
        for k in order:
            a = line_act[k]
            if a not in BUILD_NOUN_ACTS and used.get(a, 0) >= 2:
                pool = [x for x in BUILD_VARIETY if x not in BUILD_NOUN_ACTS and x != prev_act and used.get(x, 0) < 2]
                if pool:
                    a = min(pool, key=lambda x: (used.get(x, 0), BUILD_VARIETY.index(x)))
                    line_act[k] = a
                    for s in shots:
                        if s.get("_k") == k and s.get("build"):
                            s["act"] = {**(s.get("act") or {}), "kind": a}
            used[a] = used.get(a, 0) + 1
            prev_act = a
    # the opening stays open_door (Dec 4: a cardboard box carried down the street read as nothing and is banned in street shots; lint_build refuses carry_box outside the room)
    for s in shots:        # brand outfits are unlit: exactly the brand colour (the warm key light washed the blue shirt to mint)
        for c in s.get("chars") or []:
            if isinstance(c.get("look"), dict):
                c["look"]["flat"] = True
    # Dec 4 render probe (222 LEGO box shot: a push-in act camera on a hero who walks TOWARD the lens filled the frame with his back): acts where he travels or
    # works with a big prop never get a close act camera; every other build act keeps some air around him
    for s in shots:
        a = s.get("act")
        if s.get("build") and isinstance(a, dict) and a.get("zoom") is not None:
            floor = 1.1 if a.get("kind") in ("carry_box", "cash_cart", "high_five") else 0.85   # (zoom < 1 = camera closer)
            s["act"] = {**a, "zoom": max(floor, float(a["zoom"]))}
    for s in shots:        # Dec 4 (Nintendo: the last room shot showed a dark empty wall with a tiny hero): a room camera never pulls back past k 1.1
        if s.get("build") and isinstance(s.get("alt"), dict) and float(s["alt"].get("k", 1.0)) > 1.1:
            s["alt"] = {**s["alt"], "k": 1.1}
    # Dec 4 (Chipotle: burritos were tiny table props): a line about a food shows the product IN HIS HAND close up: every eat_bite shot has a close camera (probe gate: product piece >= 8% of the frame)
    for s in shots:
        a = s.get("act")
        if s.get("build") and isinstance(a, dict) and a.get("kind") in ("eat_bite", "show_product"):
            s["act"] = {**a, "zoom": min(float(a.get("zoom") or 1.0), 0.75 if (s.get("cards") or s.get("card")) else 0.55)}   # a card needs room in the frame: it is never hidden for a close product
            if isinstance(s.get("alt"), dict):
                s["alt"] = {**s["alt"], "k": min(float(s["alt"].get("k", 1.0)), 0.85)}
    # Dec 4 (Nintendo v5: product size, card slot and his face can not all be met in ONE shot): every product line (show_product / play_game) is TWO kinds of shot.
    # (a) a PRODUCT INSERT (act.pins = camera variant): tight on the hands using the product (a real use move), the product >= 15% of the frame, the line's card in the upper
    #     corner, no face needed. (b) ACT shots: his face + the product at normal scale + the display shelf behind him, no card (it showed in the insert).
    i = 0
    while i < len(shots):
        s = shots[i]; a = s.get("act")
        if not (s.get("build") and isinstance(a, dict) and a.get("kind") in ("show_product", "play_game")):
            i += 1
            continue
        k_ = s.get("_k"); j = i
        while j + 1 < len(shots) and shots[j + 1].get("_k") == k_ and shots[j + 1].get("build") and (shots[j + 1].get("act") or {}).get("kind") == a.get("kind"):
            j += 1
        if j == i and int(s["n"]) >= 36:                       # a one-cut line: its first half is the insert, its second half the act shot
            n1 = int(s["n"]) // 2
            t = copy.deepcopy(s); t["a"] = int(s["a"]) + n1; t["n"] = int(s["n"]) - n1; t.pop("hit", None); t["t0"] = int(s.get("t0", 0) or 0) + n1
            s["n"] = n1; shots.insert(i + 1, t); j = i + 1
        nth = sum(1 for q in shots[:i] if (q.get("act") or {}).get("pins")) % 3 + 1      # camera variant 1..3 (a different angle each insert)
        s["act"] = {**{q: v for q, v in a.items() if q not in ("zoom", "side")}, "pins": nth}
        s.pop("alt", None)
        for q in shots[i + 1:j + 1]:
            q["act"] = {x: v for x, v in (q.get("act") or {}).items() if x not in ("zoom", "side", "pins")}      # (the figure card is a 2D overlay: it stays on every cut of its line)
            if isinstance(q.get("alt"), dict):
                q["alt"] = {**q["alt"], "k": max(0.95, min(1.1, float(q["alt"].get("k", 1.0))))}
        i = j + 1
    # Dec 4 (Costco): in a warehouse / factory hall the camera looks DOWN AN AISLE (low, swung ~35 deg so the racks and the painted lines run away) in every 4th room shot
    n_room = 0
    for s in shots:
        b = s.get("build")
        if not b:
            continue
        n_room += 1
        if (b.get("hq") or {}).get("kind") in ("warehouse", "factory") and n_room % 4 == 3 and (s.get("act") or {}).get("kind") not in ("carry_box", "high_five", "cash_cart", "staff_in", "open_door"):
            s["alt"] = {"k": 1.0, "yaw": 0.5, "dy": -0.35, "dx": 0.0}
    # Dec 4 (Starbucks): (1) every cut of ONE line CONTINUES the action (t0 = the frames already played), so a later cut never restarts from the idle first 0.7 s (the probe's idle frames were all
    # the 2nd / 3rd cut of a line); (2) a room camera never swings past ~29 deg (face_hidden: 76-81 deg shots came from alt yaw -0.8)
    prev_room = None
    for s in shots:
        b = s.get("build")
        if not b:
            prev_room = None
            continue
        if s.get("alt"):
            s["alt"] = {**s["alt"], "yaw": max(-0.5, min(0.5, float(s["alt"].get("yaw", 0.0))))}
        k_, kind = s.get("_k"), (s.get("act") or {}).get("kind")
        if prev_room is not None and k_ is not None and prev_room.get("_k") == k_ and (prev_room.get("act") or {}).get("kind") == kind and kind not in ("open_door", "carry_box"):
            s["t0"] = int(prev_room.get("t0", 0) or 0) + int(prev_room["n"])
        prev_room = s
    vary_repeated_shots(shots)      # Dec 4: no two consecutive room shots share camera preset + framing + act + prop
    if shots and shots[-1].get("build") and not shots[-1].get("cam"):      # Dec 4 (Nintendo: the last room shot was a dark wide with him small in the corner): the last room picture is a centred, close-ish medium
        shots[-1]["alt"] = {"k": 0.85, "yaw": 0.0, "dy": 0.1, "dx": 0.0}
    # bookend: the Short ends OUTSIDE where it began (street / town, wide, open_door), the last picture of the room pulling back to the door
    if shots and shots[-1].get("build"):       # Dec 7 (Sam, Taylor): a LIVE Short ends like a BUILD one: the last cut walks out through the door (never standing beside boxes / walking away in the room)
        last = shots[-1]
        out_set = shots[0]["set"] if shots[0].get("set") in ("street", "town") else "town"
        d_act, d_t0 = ({"kind": "open_door", "lookBack": True}, 48) if live else ({"kind": "open_door"}, 70)      # Dec 8 (Sam, Taylor 5: only his back): a LIVE ending steps into the doorway, TURNS BACK to the camera and waves (act.lookBack); it needs >= 36 frames (1.2 s) to show the turn
        h_live = 36      # (the turn back + wave: 1.2 s)
        if live and last["n"] - h_live < 12 and len(shots) >= 2 and shots[-2]["n"] - (h_live - (last["n"] - 12)) >= 24:
            rest = h_live - (last["n"] - 12)      # the room cut keeps >= 12 frames; the rest of the door's frames come off the cut before
            shots[-2]["n"] -= rest; last["a"] -= rest; last["n"] += rest
        if last["n"] >= (h_live + 12 if live else 24):
            h = h_live if live else max(12, min(last["n"] // 2, 40))
            door = {**{q: v for q, v in last.items() if q not in ("build", "pops", "fx", "hit", "cam", "t0", "arr", "alt", "cards", "things", "outro")},
                    "a": last["a"] + last["n"] - h, "n": h, "set": out_set, "view": "ms", "act": d_act,
                    "chars": [dict(shots[0]["chars"][0])] if shots[0].get("chars") else last["chars"][:1], "cards": [], "things": [], "t0": d_t0,
                    "alt": {"k": 0.55, "yaw": 0.0, "dy": -0.05, "dx": 0.25}}      # Dec 5: from just behind him, medium: the back-walk fills >= 30% of the frame, the door closes after
            last["n"] -= h
            shots.append(door)
        else:
            last.pop("build", None); last.pop("pops", None); last.pop("cam", None)
            last.update({"set": out_set, "view": "ms", "act": d_act, "cards": [], "things": [], "t0": d_t0, "alt": {"k": 0.55, "yaw": 0.0, "dy": -0.05, "dx": 0.25},
                         "chars": [dict(shots[0]["chars"][0])] if shots[0].get("chars") else last["chars"][:1]})
    for s_ in shots:        # Dec 4 (Nintendo: the door shot filmed from inside the doorway, a door plane over his face): a door shot's camera stays on the street side, never closer than k 0.9 nor swung more than 0.3 rad
        if (s_.get("act") or {}).get("kind") == "open_door" and isinstance(s_.get("alt"), dict):
            s_["alt"] = {**s_["alt"], "k": max(0.6, float(s_["alt"].get("k", 1.0))), "yaw": max(-0.3, min(0.3, float(s_["alt"].get("yaw", 0.0))))}
    if live:
        live_picture_cycle(shots)      # Dec 7 (Sam, Taylor): a long line cycles wide + crowd / face / hand / crowd POV / prop, never the same picture nudged
        live_card_after_hook(shots)    # Dec 11 (jokic 0 / oprah 0 card_hidden): the first cut's card waits for the hook title and is never on screen at a gate frame: it moves to the next cut of its line
        live_cards_once(shots)         # Dec 8 (Sam, Taylor 5): each figure card plays once per reel
        live_place_track(shots, zones or [])      # Dec 9 (Sam, Taylor 6: one purple stage = backgrounds always alike): each line moves to the zone it talks about; <= 2 shots in a row per zone; new camera combinations inside a zone
        live_spread_closeups(shots, zones or [])      # Dec 9 (Sam, Taylor 8): two close-ups of the hero within 4 shots never sit on similar background colours
        live_travel_once(shots, field, sport)
        act_judge.plan(shots)
        act_motion.plan(shots)      # Dec 10 round 2: every hero act cut starts where the measured act motion is not idle (pipeline/act_motion.json)
        live_idle_acts(shots, zones or [], {"live": True, "live_field": field, "live_sport": sport, "live_zones": zones or []})      # Dec 11 (L19): a cut with no window where its act moves (at its picture kind) plays another action act of the line instead
        live_adjacent_acts(shots, zones or [], {"live_field": field, "live_sport": sport})      # Dec 11 (L18): plan rule act_adjacent - no act twice in a row across a line boundary, a two-person act at most 2 cuts in a row
        live_cap_acts(shots, zones or [], {"live_field": field, "live_sport": sport})      # Dec 11 (L22): plan rule act_cap - one act plays at most 2 cuts per reel (a line alternates acts that answer it)
        # (build-room e1821db idle_unjudged): a short cut whose two gate frames fall inside the act's first 0.65 s is replayed from later (t0), so the idle probe judges it
        live_run_look(shots, zones or [])      # Dec 10: consecutive cuts of one act differ in zone colour or camera (plan rule act_run_look)
        live_act_zone_unique(shots, zones or [])      # Dec 10 (Sam, Taylor): the same act never plays twice in the same zone within LIVE_REPEAT_WINDOW shots (another room, not just another camera)
        live_look_slots(shots, zones or [])      # Dec 11 (L3): every room shot of a zone takes its own (tone, layout) slot; a full zone sends the shot to a free spare zone (plan rule look_repeat)
        live_variety(shots, zones or [])      # Dec 10 round 2: the variety budget: every shot differs from EVERY earlier one (colour / size / side / position points), not only its neighbours
        live_look_slots(shots, zones or [])      # (live_variety's zone / tone levers keep the slots free, this is the belt and braces)
    vary_similar_shots(shots, 0.85 if live else 1.2, len(shots) if live else 2)
    if live:
        live_face_side(shots)      # Dec 7 (Sam: no picture twice): shots differ by angle >= 25 deg OR size class OR one is an insert, checked against the previous TWO shots (Dec 8: LIVE = ALL earlier shots)
        framing_rules.fix(shots)      # Dec 10 (cloud 48673008693: card_hidden / face_covered / face_cut): LAST lever - a carded act cut keeps k >= 1.0, a two-person act (handshake_deal) is centred on the pair with k >= 1.0 and |yaw| <= 0.3, its wides k >= 1.0
        live_run_look(shots, zones or [])      # Dec 10: the framing fix raised some sizes: consecutive cuts of one act must still differ (the fallback keeps card / pair framing)
        framing_rules.fix(shots)
        live_look_slots(shots, zones or [])      # Dec 11 (L3): whatever the later passes moved, every room shot of a zone is still on its own tone + layout
        live_type_vary(shots, zones or [])      # Dec 11 (L6): consecutive cuts of one act differ in SHOT TYPE and camera side (plan rule act_type_repeat; every candidate keeps the framing + look rules)
        live_idle_acts(shots, zones or [], {"live": True, "live_field": field, "live_sport": sport, "live_zones": zones or []})      # Dec 11 (L19): the later passes moved cameras / starts: an act cut that lost its moving window plays another act (guarded; no camera swing)
        live_idle_pics(shots, zones or [])      # Dec 12 (L34): a cut whose picture type has no clean start for its act takes another picture type
        live_type_repair(shots, zones or [], field, sport)      # Dec 11 (L24): an act_type_repeat no shot type can cure (a banned picture left too few types) takes another hands-on act in a room that allows it
        live_look_repair(shots, zones or [], field, sport)      # Dec 11 (L24): a look_repeat no allocator pass could cure is repaired by the exhaustive (zone, layout, tone) search
        live_adjacent_acts(shots, zones or [], {"live_field": field, "live_sport": sport})      # Dec 12 (L27): the idle / type / look repairs above swap acts: a third cut of one act in a row they made is cured (or stamped `_runok` when no other act answers its line) here, last
        if live_card_after_hook(shots):
            framing_rules.fix(shots)      # (the card's new cut gets its framing band, k >= 1.0)
        # Dec 12 (L34, dolly 0 card_small 0.0% at both gate frames: the first take's card could not move at the first pass - its next cut was still a picture / insert - and the later passes made that cut a plain one): once more on the FINAL plan


def ah_shots(plan: dict, search: bool | None = None) -> list:
    hero, shots, views = plan.get("hero") or {}, [], ["ms", "face", "cu", "ms", "low", "face"]
    prev_pose = None
    prev_acts: list = []
    fam_used: dict = {}                                             # Nov 28: act -> times used in this Short (the sport family rotates)
    prev_things: set = set()
    pop_seen: set = set()                                           # Nov 29 mention pops: a name pops once per Short (no picture twice)
    ctx = ah_context(plan)
    side = 0
    for k, sc in enumerate(plan["scenes"]):
        place = sc.get("place") or {0: "bridge", 1: "street", 2: "quay"}.get(sc.get("loc"), "street")
        who = {**hero, **(sc.get("who") or {})}
        outro = str(sc.get("line") or "").startswith("(outro)")
        # the set must fit who the Short is about (Ninja: a streamer stood on a soccer pitch): a gamer lives in a screens room,
        # and a non-athlete never gets a sport pitch; a place the story chose on purpose (space, stage, throne ...) stays
        aset = AH_SET.get(place) or (place if place in AH_ALL_SETS else "street")
        if (ctx["gamer"] and sc.get("set") == "gaming" and aset in ("street", "beach") + AH_SPORT_SETS) or \
                ((ctx["famous"] or ctx["gamer"]) and not ctx["athlete"] and aset in AH_SPORT_SETS):
            aset = AH_SCRIPT_SET.get(sc.get("set"), "office") if sc.get("set") != "city" else "office"
            place = next((pl for pl, st in AH_SET.items() if st == aset), place)
        # Nov 17 (Shaq test: "155 Five Guys restaurants" showed a night street): a restaurant / burger / food-chain line is in the diner
        food_line = bool(AH_FOOD_RX.search(sc.get("text") or sc.get("line") or "")) and place not in ("space", "stage", "throne") and not outro
        if AH_KITCHEN_RX.search(sc.get("text") or sc.get("line") or "") and place not in ("space", "stage", "throne") and not outro:
            aset = "kitchen"                                        # Nov 28: chef / cooking / kitchen lines stand in the restaurant kitchen (before the diner rule)
        elif food_line:
            aset = "diner"
        elif AH_BASEBALL_RX.search(sc.get("text") or sc.get("line") or "") and aset not in ("space", "stage", "throne") and place not in ("space", "stage", "throne") and not outro:
            aset = "diamond"                                        # Nov 18: baseball lines live on the baseball field
        elif ctx.get("tennis") and aset == "court":   # Nov 18 Serena remake: the outro landed on the basketball arena
            aset = "tennis"                                         # a tennis star's "court" is the tennis court, never the basketball arena
        elif ah_sport_set(sc.get("text") or sc.get("line") or "", ctx) and aset not in ("space", "stage", "throne") and place not in ("space", "stage", "throne") and not outro:
            aset = ah_sport_set(sc.get("text") or sc.get("line") or "", ctx)   # Nov 18: American football -> gridiron, tennis -> tennis court
        elif ah_scene_set(sc.get("text") or sc.get("line") or "") and aset not in ("space", "stage", "throne") and place not in ("space", "stage", "throne") and not outro:
            aset = ah_scene_set(sc.get("text") or sc.get("line") or "")   # Nov 21: factory floor / mountain mine lines stand there
        elif ah_place_set(sc.get("text") or sc.get("line") or "", sc.get("light", "day")) and aset not in ("space", "stage", "throne") and place not in ("space", "stage", "throne") and not outro:
            aset = ah_place_set(sc.get("text") or sc.get("line") or "", sc.get("light", "day"))   # Nov 18: farm / grocery store lines stand there
        elif ah_room_set(sc.get("text") or sc.get("line") or "") and aset not in ("space", "throne") and place not in ("space", "throne") and not outro:
            aset = ah_room_set(sc.get("text") or sc.get("line") or "")        # Nov 18: gym lines -> gym, animation-studio lines -> studio
        if aset == "street" and sc.get("light", "day") == "day" and not AH_NIGHT_RX.search(sc.get("text") or sc.get("line") or "") and not outro:
            aset = "town"                                           # Dec 1 world look round 1: a daytime street scene is the saturated low-poly day town (Stickman), the neon street stays for night / evening
        if place == "buildroom":
            aset = "buildroom"                                      # Dec 3 build format: the home room, whatever the words say
        # the hero DOES what the sentence says (Sam, Nov 16: "jump shoes, people should jump"): pipeline/ah_actions
        pose = ah_actions.pick_pose(sc.get("text") or sc.get("line") or "", list(sc.get("things") or []) + list(sc.get("props") or []),
                                    sc.get("mood", "happy"), sc.get("action"), place, prev_pose)
        # Nov 16 (Sam: "he hasn't played basketball"): a line that DOES something gets a real mini-scene (`act`)
        thing_names = list(sc.get("things") or []) + list(sc.get("props") or [])
        line_txt = sc.get("text") or sc.get("line") or ""
        if not AH_TIME_RX.search(line_txt):                         # a clock / calendar only for a real date or time ("in 2019", "3 a.m.")
            thing_names = [t for t in thing_names if str(t).lower() not in AH_TIME_THINGS]
        if not outro and not sc.get("act") and not (sc.get("action") and sc.get("action") != "stand"):   # Nov 26: show only what the line says
            thing_names = [t for t in thing_names if ah_thing_said(str(t), line_txt, prev_things)]
        prev_things = {str(t) for t in thing_names}
        act = ah_actions.pick_act(sc.get("text") or sc.get("line") or "", thing_names, place, sc.get("mood", "happy"),
                                  sc.get("action"), prev_acts[-2:])
        if act and (outro or (not ctx["athlete"] and (ctx["famous"] or ctx["gamer"]) and ah_actions.ACT_SET.get(act, ((), None))[1] in AH_SPORT_SETS + ("field",))):
            act = None                                              # no sport act for a non-athlete, and no repeat act in the outro
        if act and ctx.get("sport") and ah_actions.act_sports(act) and ctx["sport"] not in ah_actions.act_sports(act):
            act = None                                              # Nov 28: a tennis player never dunks, a gymnast never sprints: another sport's act is dropped (the default below plays his own)
        if plan.get("build") and sc.get("act") and sc["act"] != "none":
            act = str(sc["act"])                                    # Dec 3 build format: the hero USES the newest piece (type_code, point_map ...), named by the script
        if sc.get("act") == "none":
            act = None                                              # a script can opt a line out of its auto act (123: "a garage, a laptop" is not hammering a house)
        default_set = None
        if act == "trophy_lift" and ctx.get("sport"):
            default_set = ah_actions.SPORT_SET.get(ctx["sport"])        # a trophy lift plays in the hero's own set too
        if plan.get("build") and not (plan.get("live") and place != "buildroom"):
            pass                                                    # build format: acts come from the script only; a LIVE trip out of the home room plays his sport like a famous Short (no default sport / emote acts)
        elif not act and not outro and (ctx.get("sport") or ctx.get("role")) and sc.get("act") != "none":
            # Nov 28 (owner: "the tennis players should be playing tennis"): the hero plays his sport in every scene that has no act
            # of its own, unless the line names another picture (a deal, a company, food, his mom ...); a gamer / musician / coder
            # does his thing in about every other such scene
            want_all = ah_actions._pick_act_all(line_txt, thing_names, place, sc.get("mood", "happy"), sc.get("action"), prev_acts[-3:-1])
            why = ah_default_blocked(line_txt, thing_names, want_all, sc, ctx.get("sport"))
            # Nov 28 round 3 (Tiger stills: "Nike, 5 years, $40M" had him standing on the golf course): a deal line already
            # staged in the hero's own sport set plays the sport too; the sign card still shows the deal and its props stay
            deal_here = (why or "").startswith("deal") and ctx.get("sport") and aset == ah_actions.SPORT_SET.get(ctx["sport"])
            if not why or deal_here:
                cand = ah_actions.default_act(ctx.get("sport"), ctx.get("role"), prev_acts[-1] if prev_acts else None, fam_used, line_txt)
                if cand and ctx.get("sport"):
                    act, default_set = cand, ah_actions.SPORT_SET.get(ctx["sport"])
                    if not deal_here:
                        thing_names = []                            # a prize-money line plays the sport, no coin floating at his hand
                elif cand and (aset in ah_actions.ACT_SET.get(cand, ((), None))[0] or aset in ("street", "town", "office", "lab", "garage", "studio")):
                    act = cand
        elif act:
            fam_used[act] = fam_used.get(act, 0) + 1
        if (not plan.get("build") and not act and not outro and not sc.get("who") and not sc.get("hide") and sc.get("act") != "none" and not sc.get("units") and not sc.get("journey")
                and not (ctx.get("sport") and pose not in ("stand", "talk"))):     # Nov 29 round 2: a stat line (card or figure) never leaves the host idle
            act = ah_actions.number_reaction(line_txt, bool(sc.get("card")), sc.get("mood"), prev_acts[-3:])
        prev_acts.append(act)
        if act:
            pose = ah_actions.ACT_POSE.get(act, "talk")
        else:
            # Sam, Nov 16: an act that is switched OFF (not in approved.json) must never leave a hole: the line still
            # shows its object (cash stack, contract, camera, ball...) held/next to him and the closest simple pose
            want = ah_actions._pick_act_all(sc.get("text") or sc.get("line") or "", thing_names, place,
                                            sc.get("mood", "happy"), sc.get("action"), prev_acts[-3:-1])
            if want:
                pose = ah_actions.ACT_POSE.get(want, pose)
                key = {"sign_contract": "letter", "count_cash": "cash", "throw_cash": "cash", "stack_gold": "goldbar"}.get(want)
                own = [key] if key else sorted(ah_actions.ACT_OWN_PROPS.get(want) or [])
                if want in ("pitch", "bat_swing"):                  # Nov 21: a baseball act's ball is the baseball, never a basketball
                    own = ["baseball"]
                for nm in own:
                    if AH_THING.get(nm) or nm in AH_THING.values():
                        thing_names = [nm] + [t for t in thing_names if t != nm]
                        break
                if want in ("count_cash", "throw_cash", "stack_gold", "vault"):
                    sc = {**sc, "beat": "money"}                        # coins rain too
        if not act and pose == "stand" and sc["n"] > 60:
            pose = "talk"                                           # never a 2 s+ statue: he explains with his hands
        if not act and ctx.get("sport") and not outro and pose in ("stand", "talk"):
            # Nov 28 round 2: a sport hero in a scene with no act never freezes: talk / point / cheer / fistpump in turn (face stays visible)
            pose = ("talk", "point", "fistpump", "cheer")[k % 4]
            if pose == prev_pose:
                pose = ("point", "fistpump", "cheer", "talk")[k % 4]
        if outro:
            pose = "cheer" if k % 2 else "wave"                     # the sign-off: waves and cheers, never a replay of an earlier picture
        prev_pose = pose
        chars = [{"look": ah_look(who), "at": [0, 0, 0], "pose": pose, "expr": AH_EXPR.get(sc.get("mood", "happy"), "smile")}]
        # every person the sentence names (Drake, LeBron, "his mom", a coach) stands in the shot next to him
        people = [] if (sc.get("who") or sc.get("hide") or outro) else ah_people(line_txt, ctx)
        crowd_n = min(6, int(sc.get("crowd") or 0) // 5) if not people else min(2, int(sc.get("crowd") or 0) // 15)
        if outro:
            crowd_n = max(crowd_n, 3)
        if act == "touchdown":
            crowd_n = 0     # Dec 1 R2: the run-toward-the-lens view is only ~2 m wide: extras at +-1.3 m were cut in half by the frame edge
        for i in range(crowd_n):     # a few extras behind, cheering/reacting
            chars.append({"look": AH_CROWD[i % len(AH_CROWD)], "at": [(-1) ** i * (1.3 + 0.6 * (i // 2)), 0, -1.6 - 0.9 * (i // 2)],
                          "pose": "cheer" if (sc.get("action") == "cheer" or outro or ctx.get("sport")) else ("wave", "cheer", "point")[(i + k) % 3], "expr": "laugh" if i % 2 else "smile"})   # Nov 29 everyday acts: extras react, never idle
        for i, (_nm, plk, pex) in enumerate(people):
            sgn = (1 if (side + i) % 2 == 0 else -1) if len(people) == 1 else (-1 if i == 0 else 1)
            ppose = "talk" if pex in ("smug", "angry") else ("cheer", "wave")[(i + k) % 2]   # Nov 29 everyday acts: the other person reacts with a gesture
            if ctx.get("sport"):                                    # Nov 28 round 2: on a sport set the opponent plays the same sport, a coach points, a fan cheers
                ppose = "point" if "coach" in str(_nm).lower() else (pose if act and pose not in ("stand", "talk") else "cheer")
            chars.append({"look": plk, "at": [sgn * 1.0, 0, -0.25], "rot": -sgn * 0.4, "pose": ppose,
                          "expr": pex, "who": True})
        if people:
            side += 1
        cards = []
        top = 1.97 + (float(chars[0]["look"].get("height") or 1) - 1) * 1.4     # top of the hero's head: cards sit ABOVE it, never behind it
        if sc.get("card") and sc.get("brand"):   # Nov 29 (Sam, gift-card Short): a brand the line names always shows its sign, with the number card under it
            # "155 Five Guys restaurants": the brand sign above the head and the number card under it (Nov 17 Shaq test)
            b = sc["brand"]; c = framing_rules.fit_card_text(dict(sc["card"])); c.pop("sub", None)
            cards.append({"text": b["name"].upper(), "kind": "sign", "bg": b.get("bg"), "fg": b.get("fg"), "at": [0.0, top + 0.95, -0.7], "w": 1.15})
            cards.append({**c, "at": [0.3, top + 0.35, -0.6], "w": 0.62})   # Nov 29: 0.55 cropped at the right edge in close views
        elif sc.get("card"):
            c = framing_rules.fit_card_text(dict(sc["card"])); cards.append({**c, "at": [0.3, top + 0.5, -0.6], "w": live_card_w(c) if act else 0.9})   # above the head, in frame (Dec 1 R1: an act shot is a wide picture: the number card is bigger so it reads on a phone, 170 "$330 MILLION")
        elif sc.get("brand"):
            b = sc["brand"]; cards.append({"text": b["name"].upper(), "kind": "sign", "bg": b.get("bg"), "fg": b.get("fg"), "at": [0.0, top + 0.5, -0.7], "w": 1.0})
        if food_line and not outro and not act and not any(str(t).lower() in ("burger", "snack", "pizza") for t in thing_names) and re.search(r"burger|restaurant|five guys|fast[- ]?food|chain", line_txt, re.I):
            thing_names = ["burger"] + thing_names                  # the burger itself is on screen when the line is about burgers / a burger chain
        if aset == "factory":                       # Nov 21: the factory floor is the factory; no tiny factory model on it
            thing_names = [t for t in thing_names if str(t) not in ("factory", "plant")]
        if aset == "pool":                          # Nov 21: the pool has its own tennis balls
            thing_names = [t for t in thing_names if str(t) not in ("ball", "basketball", "soccerball", "football")]
        if aset == "golf":                          # Nov 21: a golf ball is the set's own; drop generic balls
            thing_names = [t for t in thing_names if str(t) not in ("ball", "basketball", "soccerball", "football")]
        if aset == "diamond":                       # Nov 21: the baseball field has its own ball; a generic ball is a baseball, never a basketball
            thing_names = ["baseball" if str(t) in ("ball", "basketball", "soccerball") else t for t in thing_names]
        if aset in ("gridiron", "tennis"):          # Nov 18: the field has its own ball; a generic "ball" becomes the right one, never a soccer ball
            thing_names = ["football" if str(t) in ("ball", "basketball", "soccerball") and aset == "gridiron" else t for t in thing_names]
            if aset == "tennis":
                thing_names = [t for t in thing_names if str(t) not in ("ball", "basketball", "soccerball")]
        elif aset == "pitch" or ctx.get("soccer"):    # Nov 18: soccer gets a soccer ball, never a basketball / American football
            thing_names = ["soccerball" if str(t) in ("ball", "basketball") else t for t in thing_names]  # an explicit "football" stays (085: The Rock, Canadian football)
        things, seen = [], set()
        own = ah_actions.ACT_OWN_PROPS.get(act, set()) if act else set()   # the act brings this prop itself
        if not thing_names and (ctx["gamer"] or ctx["famous"]) and not (sc.get("card") or act):   # Nov 17: show what the line talks about
            low_l = line_txt.lower()
            if re.search(r"\$|\b(?:dollars?|paid|pays?|earn\w*|worth|cash|salary|bucks)\b", low_l):
                thing_names = ["cash"]
            elif ctx["gamer"] and re.search(r"\b(?:followers?|subscribers?|subs|million)\b", low_l):
                thing_names = ["ereader"]
            elif ctx["gamer"] and re.search(r"\b(?:viewers?|stream\w*|tuned in|watch\w*|crowd|fans|audience)\b", low_l):
                thing_names = ["tv"]
            elif ctx["gamer"] and re.search(r"\b(?:games?|play(?:s|ed|ing)?|fortnite|apex|match(?:es)?|ranked|controller)\b", low_l):
                thing_names = ["controller"]
        for nm in thing_names:          # things + props (+ the object of an act that is switched off)
            t3 = AH_THING.get(nm) or (nm if nm in AH_ALL_THINGS else None)
            if not t3 or t3 in seen or len(things) >= 2 or nm in own or t3 in own:
                continue
            seen.add(t3)
            big = t3 in AH_BIG
            land = t3 in AH_LANDMARK   # Dec 2 (r13 201 Trevi): "one fountain" was a knee-high bowl beside the hero; a landmark stands big BEHIND him
            things.append({"name": t3, "at": ([-0.9, 0, -0.4] if t3 == "giantshovel" else [-0.5, 0, -4.6] if land else [-1.9, 0, -1.6]) if big else ([0.55, 0.85, 0.55] if not things else [-0.55, 0.85, 0.55]),
                           "fit": (3.8 if t3 == "giantshovel" else 4.4 if land else 1.6) if big else (0.7 if t3 == "tradingcard" else 0.42 if not things else 0.34), **({"bg": True} if land else {})})   # held at hand height, in frame (a trading card must be big enough to read)
        for t3 in ([] if (outro or default_set) else ah_words_to_models(line_txt)):   # then library models the sentence's words name
            if len(things) >= 2:
                break
            if t3 in seen or t3 in own or (t3 in AH_TIME_THINGS and not AH_TIME_RX.search(line_txt)):
                continue
            if any(t3 in q or q in t3 for q in seen):               # "burger" + "cheeseburger": one is enough
                continue
            seen.add(t3)
            things.append({"name": t3, "at": [0.55, 0.85, 0.55] if not things else [-0.55, 0.85, 0.55], "fit": 0.42 if not things else 0.34})
        if outro:
            things = []
        pops = [] if outro else ah_pops(line_txt, sc["a"], sc["n"], ctx, [t["name"] for t in things] + [str(x) for x in thing_names], [c.get("text", "") for c in cards] + [c.get("sub", "") for c in cards] + [str((sc.get("brand") or {}).get("name") or "")] + sorted(pop_seen), own, first=(k == 0))   # Nov 29 mention pops
        pop_seen |= {str(q.get("text") or q.get("model")).lower() for q in pops}
        shot = {"a": sc["a"], "n": sc["n"], "set": aset, "view": sc.get("view") or views[k % len(views)],
                "chars": chars, "cards": cards, "things": things, "_k": k, "_txt": line_txt, **({"build": sc["build"]} if sc.get("build") else {}), **({"coins": True} if sc.get("beat") == "money" else {}), **({"pops": pops} if pops else {})}
        # Rule (Nov 17, owner: "the things that are said are not shown"): a ratio ("one in every ten") is a row of small
        # figures with one lit up, seen from a camera that sees the floor, plus the short number card
        rm = AH_RATIO_RX.search(line_txt)
        if rm and not act and not outro and not people and "cam" not in shot:
            W2N = {"ten": 10, "five": 5, "four": 4, "three": 3, "twenty": 20, "hundred": 100}
            nums = re.findall(r"\b(ten|five|four|three|twenty|hundred|\d+)\b", rm.group(0).lower())
            pct = bool(re.search(r"%|percent|per ?cent", rm.group(0), re.I))
            n = W2N.get(nums[-1], None) if nums and not nums[-1].isdigit() else (int(nums[-1]) if nums else 10)
            n = 10 if pct else (n or 10)
            shot["chars"] = chars[:1] + ah_ratio_row(k, min(n, 12))
            shot["cam"] = {"from": [0, 2.1, 8.6], "to": [0, 2.05, 8.1], "look": [0, 1.55, 0.6]}
            shot["cards"] = [{"text": "10%" if pct else f"1 IN {n}", "kind": "sign", "bg": "#f2b630", "fg": "#1b1b22", "at": [0.0, top + 0.5, -0.6], "w": 1.0}]
            shot["things"] = []
            if shot["set"] in AH_DARK_SETS:                          # the row of figures needs light
                prev_set = shots[-1]["set"] if shots else None
                shot["set"] = prev_set if prev_set and prev_set not in AH_DARK_SETS else "office"
        if act:
            shot["act"] = {"kind": act}
            allowed, default = ah_actions.ACT_SET.get(act, ((), None))
            # the act's own world (court / pitch / ring / track / field ...), but never over a place the story CHOSE on
            # purpose: "you dunk from the free throw line ... on the Moon" stays in space (Nov 16 Wemby review)
            if default and shot["set"] != "buildroom" and shot["set"] not in allowed and shot["set"] not in ("space", "stage", "throne", "beach", "farm", "oldtown", "port"):
                shot["set"] = default
            if default_set and shot["set"] != "buildroom" and (shot["set"] not in allowed or not allowed) and shot["set"] != "space":
                shot["set"] = default or default_set                # a default sport act stays in its sport's set, even over the stage / throne (trophy_lift borrows the hero's)
            if "cam" not in shot:
                shot["view"] = ah_actions.ACT_VIEW.get(act, "ms")
                if act in ah_actions.REACT_ACTS:
                    shot["view"] = "actc"                            # Nov 29 round 2: far enough that the number sign above the head stays readable and the arms fit
                    for cd in shot.get("cards") or []:
                        if cd.get("at") and cd["at"][2] <= -0.5:
                            cd["at"] = [cd["at"][0], cd["at"][1] + 0.3, cd["at"][2]]      # the sign clears the head and the raised hand; name pops get the room above it
        # his tempo (30 fps study): a new view about every 1.3 s, so a long sentence becomes several shots of the same
        # moment from different angles (medium -> face -> close -> low ...), each with its slow push-in
        # Sam, Nov 16: re-cutting the same moment every ~1.3 s "is a headache": ONE picture per sentence with a smooth
        # camera push; a cut only when the line changes. A long sentence (> ~3.5 s) gets one extra cut to a clearly
        # different framing (medium -> face), never a cut every second.
        if people and not act and "cam" not in shot:
            shot["view"] = "wide"                                   # both of them fit in frame, big enough to read (Nov 17: the mom was a tiny dark ws)
            if shot["set"] in AH_DARK_SETS and shot["set"] != "buildroom" and not (sc.get("place") in ("space",) or sc.get("set") == "space"):
                shot["set"] = "stall" if re.search(r"\b(?:shoes?|sneakers?|store|shop|sell\w*|buy\w*|price\w*|cost\w*|expensive)\b", line_txt, re.I) else "office"   # a lit room
        if people and act and ah_actions.ACT_VIEW.get(act) != "wide" and not plan.get("live"):      # Dec 12 (L34, dolly 7-10: four cuts of one fixed pull-back camera = repeated_shot x3 + idle that act_motion / scan_fix never planned (they skip explicit cameras); the LIVE buildroom draws no partner, its cameras come from the framing slots)
            shot["cam"] = {"from": [0, 2.1, 7.6], "to": [0, 2.0, 6.9], "look": [0, 1.45, 0]}   # a close act: pull back so the named person is in frame
        parts = (1 if sc["n"] <= 80 else 2) if ("cam" not in shot and not act) else 1   # an act shot is one unbroken take; a still line over ~2.7 s gets a second angle (Nov 16 Nike review: 3 s static holds)
        order = {"ms": ["ms", "face"], "face": ["face", "ms"], "cu": ["cu", "ws"], "low": ["low", "face"],
                 "ws": ["ws", "face"], "wide": ["wide", "face"]}.get(shot["view"], [shot["view"], "face"])
        if people and not act:
            order = ["wide", "ws"]
        if not act and "cam" not in shot and (shot["things"] or shot["cards"] or shot.get("pops")):
            # the thing / card the line names must be in frame: no face / cu on a shot that has one
            shot["view"] = ah_fits_props(shot["view"], True)
            order = [ah_fits_props(o, True) for o in order]
            if (shot["cards"] or shot.get("pops")) and not people:   # (Nov 29: pops sit above the head too) a card needs head room above the hero: the wide view has it, ms does not
                shot["view"] = "wide"; order = ["wide", "ws"]
            if len(set(order)) < 2:
                order = [order[0], "ws" if order[0] != "ws" else "wide"]
        if pose in ("jump", "dunk", "shoot") and "cam" not in shot and not act:
            # Nov 16 Wemby frame check: a close-up on a jump put his head out of the top of the frame for ~2 s;
            # the whole body (and the air above it) must be in shot when he leaves the ground
            shot["view"] = "wide"; order = ["wide", "ws"]
        if k == 0 and not outro and not act and "cam" not in shot and not people and pose not in ("jump", "dunk", "shoot") and sc["n"] >= 54:
            # Nov 23 (retention: the biggest drop is at 4-5 s, the opening held one picture for 4+ s): the hook sentence opens
            # on a BIG hero with a hard push-in ("hook" view), then cuts to a medium and a wide/close within the first ~4 s
            parts = 3 if sc["n"] >= 120 else 2   # Nov 26 look audit: a 3 s hook was cut into three 1 s re-angles of one picture (Sam: ~1.5-2 s)
            order = ["hook", "wide", "ws"] if (shot["things"] or shot["cards"]) else ["hook", "ms", "face"]   # props/card: never a close view that lets them cover the face
        for j in range(parts):
            a0, a1 = sc["a"] + round(j * sc["n"] / parts), sc["a"] + round((j + 1) * sc["n"] / parts)
            sub = {**shot, "a": a0, "n": a1 - a0, "view": order[j % len(order)], **({"_outro": True} if outro else {})}
            if j and sub["things"]:
                sub["things"] = [dict(t, pop=False) for t in sub["things"]]   # already on screen: no second pop
            shots.append(sub)
    # Nov 17 test render: on raised floors the "low" camera sits INSIDE the platform (2 s of flat purple on the stage)
    for s in shots:
        if s.get("view") == "low" and s.get("set") in AH_NO_LOW and "cam" not in s:
            s["view"] = "ms"
    shots = ah_dedupe(shots, ctx)
    shots = ah_spread(shots, ctx)
    for s in shots:   # dedupe may pick "low" again when it moves a shot to a raised set
        if s.get("view") == "low" and s.get("set") in AH_NO_LOW and "cam" not in s:
            s["view"] = "ws"
    for p, s in zip(shots, shots[1:]):   # Nov 18 test 4 (132 @783): dedupe/spread left two halves of a line on the SAME set + view = a jump cut
        if s["set"] == p["set"] and s.get("view") == p.get("view") and "cam" not in s and not s.get("act"):
            alt = ["wide", "ws"] if (s.get("things") or s.get("cards")) else ["face", "ms", "ws"]
            s["view"] = next((v for v in alt if v != p.get("view") and not (v == "low" and s["set"] in AH_NO_LOW)), "wide")
    for p, s in zip(shots, shots[1:]):   # Nov 26 look audit (119 @599): a one-word line ("Nike.") made an 8-frame shot = a flash cut; it borrows frames from the shot before it (>= 12 frames, ~0.4 s)
        short = 12 - s["n"]
        if short > 0 and p["n"] - short >= 30 and not s.get("act") and not p.get("act") and s["a"] == p["a"] + p["n"]:
            p["n"] -= short; s["a"] -= short; s["n"] += short
    if "pov" not in plan:
        shots = ah_frame(shots, plan, ctx)
    # Nov 28: no shot under 12 frames (~0.4 s) is ever emitted: it joins the shot before it (or the one after for the first shot)
    i = 0
    while len(shots) > 1 and i < len(shots):
        s = shots[i]
        if s["n"] < 12:
            if i > 0 and shots[i - 1]["a"] + shots[i - 1]["n"] == s["a"]:
                shots[i - 1]["n"] += s["n"]; del shots[i]; continue
            if i + 1 < len(shots) and s["a"] + s["n"] == shots[i + 1]["a"]:
                shots[i + 1]["a"] = s["a"]; shots[i + 1]["n"] += s["n"]; del shots[i]; continue
        i += 1
    if "pov" in plan:
        shots = pov_shots(plan, shots)
    ah_fx(shots, plan)
    shots = ah_open(shots, plan, ctx)                               # ONE cutting system: ah_open owns the first ~5 s (cut at 1.4 s, the act continues via t0) ...
    shots = ah_cap_static(shots)                                    # ... ah_cap_static then cuts whatever is still longer than ~2.2 s (act pieces continue via act.off)
    if len(shots) > 1 and shots[0].get("fx") and shots[1].get("hit"):
        shots[1]["fx"] = shots[0].pop("fx")                         # the glow / slam lands with the cards, after the hook title
    if "pov" not in plan:
        shots = ah_outro(shots, ctx)
    ah_name_sign(shots, plan)
    ah_motif(shots, plan)
    ah_one_plate(shots)                                             # round 3: one plate per shot (name + number on the same board)
    ah_camera(shots)                                                # last: motif/outro may move the final shot's set
    ah_variety(shots)                                               # Dec 1 round 1: a repeated picture gets a clearly different camera
    if "pov" not in plan and os.environ.get("WORLD_CAM") != "off":
        ah_world(shots)                                             # round 3: place shots (hero small, on a third), reaction close-ups only now and then, foreground bystanders
    ah_distinct(shots)                                              # round 5: no picture twice: every view change in one place looks clearly different
    ah_cutaway(shots)                                               # round 6: an occasional close insert on the named object (max 1 view in 6)
    if plan.get("build"):
        plan["live_sport"] = ctx.get("sport") if plan.get("live") else None
        ah_build(shots, bool(plan.get("live")), int(plan.get("live_rep") or 0), str(plan.get("live_field") or ""), plan.get("live_zones"), ctx.get("sport"))
    # Dec 2 (Sam, r14 201 Trevi: "1.5 million euros" showed $ coins): money things wear the Short's own currency sign
    cur = ah_currency(" ".join(str(e.get("text") or e.get("line") or "") for e in plan.get("scenes", [])))
    for sh in shots:
        if cur != "$":
            for t in sh.get("things") or []:
                if t.get("name") in ("coins", "cashstack") or (t.get("name") == "cash" and not t.get("text")):
                    t["text"] = cur
        if plan.get("live") and sh.get("build") and sh.get("_txt"):
            sh["line"] = str(sh["_txt"])      # Dec 11 (L16): a LIVE room shot keeps the line it plays, for the plan rule hero_act_line (the act must answer the line)
        sh.pop("_k", None); sh.pop("_txt", None); sh.pop("_outro_f", None)
        for c in sh["chars"]:
            c.pop("who", None)
    from pipeline.quality_gates import assert_shot_frames
    assert_shot_frames(shots)
    if search is not False and plan.get("live"):      # Dec 10: the plan-time render search on the gate's own measures (pipeline/shot_search.py); SHOT_SEARCH=0 or search=False (plan_check, guard_cards) skips it
        from . import shot_search as _ss
        if _ss.enabled():
            _ss.run_live(shots, plan)
    return shots


# ---- POV format (Nov 24): "POV: you tap your card for coffee" + stacked math cards + unit rows + journey flythroughs ----
POV_TOP, POV_GAP = 285, 12                    # px: first card's top edge and the gap between cards (toon/src/videos/afterhour/pov.tsx draws the same)
POV_MAX_PIECE = 50                            # frames (~1.7 s): a plain line is cut into views of at most this length
POV_COLLAPSE_AFTER = 60                       # frames the final result card is shown with its rows before they fold away
POV_PILL_FRAMES = 105                         # the "POV: you ..." pill stays up ~3.5 s (the opening views)
_POV_VIEWS = ["ms", "face", "wide", "msL", "wideR", "low", "cu", "hi", "wideL", "msR", "ws"]
_POV_FAR_VIEWS = ["wide", "wideL", "wideR", "hi", "ws"]
_POV_BIG = ("coins", "cash", "cashstack", "arrowup", "box", "pizza", "guitar", "factory")     # held in front of the chest: a close view hides the face behind them
# Nov 24 round 2: what a view looks like = (distance class, side, elevation). Two neighbouring views of one set must differ in at least one
# (wide <-> close, or the other side, or high <-> level): ws and wide are the SAME picture, so are face and cu.
_POV_LOOK = {"wide": ("far", 0, 0), "ws": ("far", 0, 0), "wideL": ("far", -1, 0), "wideR": ("far", 1, 0), "hi": ("far", 0, 1),
             "ms": ("mid", 0, 0), "msL": ("mid", -1, 0), "msR": ("mid", 1, 0), "low": ("mid", 0, -1), "face": ("close", 0, 0), "cu": ("close", 0, 0)}


def _pov_apart(v1: str | None, v2: str | None) -> bool:
    a, b = _POV_LOOK.get(v1 or ""), _POV_LOOK.get(v2 or "")
    return a is None or b is None or a != b


def _pov_views(sh: dict) -> list:
    """Views a plain POV piece may use. A close view puts the head over a card / hides it, crops a crowd or lets a held pile cover
    the face (Nov 24 stills), so those pieces keep to far views; everything else may use any view (a face is never covered)."""
    if len(sh.get("chars") or []) > 3 or any(t["name"] in _POV_BIG for t in sh.get("things") or []):
        out = list(_POV_FAR_VIEWS)
    elif sh.get("cards"):
        out = ["wide", "ms", "wideR", "hi", "msL", "wideL", "ws", "msR"]       # a card seen from an ms view is dropped (the head would cover it) - the far views before it showed it
    elif sh.get("things"):
        out = ["ms", "wide", "wideL", "msR", "wideR", "hi", "msL", "ws", "low"]
    else:
        out = list(_POV_VIEWS)
    return [v for v in out if not (v == "low" and sh.get("set") in AH_NO_LOW)]


def _pov_view_ok(sh: dict, v: str) -> bool:
    return v == "hook" or v in _pov_views(sh)


def pov_card_h(n: int) -> int:
    """Height of one math card when the stack will hold n cards in total (same formula as povCardH in pov.tsx)."""
    return 150 if n <= 2 else 128 if n == 3 else 96


def _pov_num(text: str) -> str:
    """The number a card shows ("$4.79" / "4.79" / "about $34B" -> "4.79" / "34b"), to spot the same figure on a board card and a math card."""
    m = re.search(r"([0-9][0-9,]*)(\.[0-9]+)?\s*([a-zA-Z](?![a-zA-Z]))?", str(text))
    if not m:
        return ""
    frac = (m.group(2) or "").rstrip("0").rstrip(".")
    return m.group(1).replace(",", "") + frac + (m.group(3) or "").lower()


def _pov_shown_nums(hud: dict | None, a: int, n: int) -> set:
    """Numbers the math stack shows at some moment of frames a..a+n."""
    out: set = set()
    for s in (hud or {}).get("stacks", []):
        if s["a"] < a + n and s["b"] > a:
            out |= {_pov_num(c["value"]) for c in s["cards"] if c["at"] < a + n}
    out.discard("")
    return out


def _pov_card_key(c: dict) -> tuple:
    return (c.get("op", ""), c.get("value", ""), c.get("label", ""))


def pov_hud(plan: dict) -> dict | None:
    """The 2D overlay timeline for the Short: the pill and the math-card stacks with the frame each card appears on.
    Cards accumulate over consecutive sentences until a sentence has `math: []` (clears) or a new stack starts (its first
    card differs from the stack's first card and has no operator). Several new cards in one sentence share its time evenly."""
    if "pov" not in plan:
        return None
    total = int(plan.get("total") or 0)
    stacks: list[dict] = []
    cur: dict | None = None

    def close(at: int):
        nonlocal cur
        if cur is not None:
            cur["b"] = max(cur["a"] + 1, at)
            stacks.append(cur)
            cur = None

    for e in plan["scenes"]:
        if str(e.get("line", "")).startswith("(outro)"):
            continue
        if "math" not in e:
            # Nov 26 look audit (178 penny): a finished stack (its last card is the yellow "=" result) used to stay on screen to the
            # end of the Short, over sentences about something else ("$1.14B all of them" above the lucky-penny line and the outro)
            if cur and cur["cards"] and cur["cards"][-1].get("result"):
                close(e["a"] + min(45, int(e["n"])))      # the result card lingers ~1.5 s into the next sentence, then goes
            continue
        m = e["math"]
        if not m:
            close(e["a"])
            continue
        have = list(cur["cards"]) if cur else []
        if cur and not m[0].get("op") and _pov_card_key(m[0]) != _pov_card_key(have[0]):
            close(e["a"])
            have = []
        k = 0          # cards already on the stack (a sentence may repeat the stack so far) are not new
        while k < len(m) and k < len(have) and _pov_card_key(m[k]) == _pov_card_key(have[k]):
            k += 1
        new = m[k:]
        if cur is None and new:
            cur = {"a": e["a"], "b": total, "cards": []}
        for i, c in enumerate(new):
            at = e["a"] + 3 + round(i * max(1, e["n"] - 6) / len(new))
            cur["cards"].append({**c, "at": at})
    close(total)
    for st in stacks:   # the stack has said its last thing: once the final "=" card has been up ~2 s it shrinks to just that yellow card
        last = st["cards"][-1]
        if len(st["cards"]) >= 2 and last.get("result") and st["b"] - (last["at"] + POV_COLLAPSE_AFTER) >= 24:
            st["collapse"] = last["at"] + POV_COLLAPSE_AFTER
    pill = {"text": plan["pov"], "a": 0, "n": min(POV_PILL_FRAMES, max(30, total))} if plan.get("pov") else None
    return {"pill": pill, "stacks": stacks}


def _pov_hud_at(hud: dict | None, a: int, n: int) -> dict | None:
    """Camera shift + the highest NDC y props may reach, for a shot covering frames a..a+n (None = no cards then)."""
    best, h = 0, 0
    for s in (hud or {}).get("stacks", []):
        if s["a"] < a + n and s["b"] > a:
            col = s.get("collapse")
            vis, hh = (1, 150) if col is not None and a >= col + 8 else (sum(1 for c in s["cards"] if c["at"] < a + n), pov_card_h(len(s["cards"])))
            if vis > best:
                best, h = vis, hh
    if not best:
        return None
    bottom = POV_TOP + best * (h + POV_GAP)
    return {"shift": round(min(0.14, 0.05 + 0.03 * best), 3), "ndc": round(1 - 2 * bottom / 1920, 3)}


def pov_shots(plan: dict, shots: list) -> list:
    """Re-cut the normal hero shots for the POV format: a unit-row sentence becomes a row of objects, a journey sentence a
    flythrough, every other line is cut into views of <= ~1.7 s with no picture twice; math-card stacks push the picture down."""
    hud = pov_hud(plan)
    sc = plan["scenes"]
    jc = uc = 0
    out: list = []
    done: set = set()
    old = any(x.get("set") == "oldtown" for x in shots)   # Dec 3: a Rome story's coin flythrough flies over an old town, not modern towers
    for sh in shots:
        k = sh.get("_k", -1)
        e = sc[k] if 0 <= k < len(sc) else {}
        if not (e.get("units") or e.get("journey")):
            if "cam" in sh or "act" in sh:
                # the generic repeat-set cameras (high, far: an empty brown garage) and the word-triggered acts (a 5 s "sign contract" close-up
                # on "tickets", pizza eating on "snacks") are not what a POV line shows: POV cuts its own views
                sh = {q: v for q, v in sh.items() if q not in ("cam", "act") or (q == "act" and (v or {}).get("kind") in ah_actions.EVERYDAY_ACTS + ah_actions.REACT_ACTS)}   # Nov 29 everyday acts: a pay / hand-over / phone / door line keeps its act
            out.append(sh)
            continue
        if k in done:
            continue
        done.add(k)
        a0, n0 = e["a"], e["n"]
        journey = bool(e.get("journey")) and not e.get("units")
        parts = max(1, -(-n0 // POV_MAX_PIECE))
        if journey:
            parts = 2 if n0 < 88 else 3 if n0 < 175 else 4                 # a flythrough: 2-4 views of ~1.2-2 s
            m = re.match(r"\s*(.+?)(?:\s+from\s+(.+?))?\s+to\s+(.+)$", e["journey"], re.I)
            obj, frm, to = (m.group(1), m.group(2), m.group(3)) if m else (e["journey"], None, "the network")
            jc += 1
        else:
            uc += 1
        for j in range(parts):
            x0, x1 = a0 + round(j * n0 / parts), a0 + round((j + 1) * n0 / parts)
            rig = (j + uc) % 4
            if journey:       # departure from the start shop -> low chase / aerial over the streets -> the landmark's facade (it lands, coins burst)
                rig = {2: [4, 5], 3: [4, (1, 2)[jc % 2], 5], 4: [4, 1, 2, 5]}[parts][j]
            u0, u1 = round(j / parts, 4), round((j + 1) / parts, 4)
            spec = ({"journey": {"obj": obj, **({"from": frm} if frm else {}), "to": to, "u0": u0, "u1": u1, "rig": rig, "seed": jc, "dur": n0, **({"old": True} if old else {})}} if journey
                    else {"units": {**e["units"], "u0": u0, "u1": u1, "rig": rig, **({"old": True} if old else {})}})
            out.append({"a": x0, "n": x1 - x0, "set": "street", "view": "ws", "chars": [], "cards": [], "things": [], "_k": k, "_txt": e.get("text", ""), **spec})
    # plain shots: the standard cut (1-3 views per line) is merged back, then cut to <= ~1.7 s pieces; never repeat a picture
    merged: list = []
    for sh in out:
        q = merged[-1] if merged else None
        if (q and sh.get("_k") == q.get("_k") and not (sh.get("units") or sh.get("journey") or q.get("units") or q.get("journey"))
                and not (sh.get("act") or q.get("act") or sh.get("cam") or q.get("cam")) and sh["set"] == q["set"] and len(sh["chars"]) == len(q["chars"])):
            q["n"] += sh["n"]
            continue
        merged.append(dict(sh))
    out = merged
    res: list = []
    for sh in out:
        if sh.get("units") or sh.get("journey"):
            res.append(sh)
            continue
        far = _pov_views(sh)[0] == "wide"
        parts = 1 if (sh.get("act") or sh.get("cam")) else max(1, -(-sh["n"] // (66 if far else POV_MAX_PIECE)))
        if far and len(_pov_views(sh)) == 2:
            parts = min(parts, 2)             # a crowd has only two views that keep every head in frame: never repeat one
        for j in range(parts):
            a0, a1 = sh["a"] + round(j * sh["n"] / parts), sh["a"] + round((j + 1) * sh["n"] / parts)
            piece = {**sh, "a": a0, "n": a1 - a0}
            if j:
                piece["things"] = [dict(t, pop=False) for t in sh.get("things") or []]
                piece["view"] = "?"            # picked below, once the neighbours are known
            res.append(piece)
    seen: set = set()

    def sig(s_: dict) -> tuple:
        return (s_["set"], s_.get("view"), tuple(t["name"] for t in s_.get("things") or []), tuple(c["text"] for c in s_.get("cards") or []),
                json.dumps(s_.get("act") or "", sort_keys=True), s_["chars"][0].get("pose") if s_["chars"] else "")

    for i, sh in enumerate(res):
        if sh.get("units") or sh.get("journey"):
            continue
        if (sh.get("act") or {}).get("kind") in ah_actions.EVERYDAY_ACTS + ah_actions.REACT_ACTS:    # Nov 29 everyday acts: the act keeps its own framing
            seen.add(sig(sh))
            continue
        prev = res[i - 1] if i and res[i - 1]["set"] == sh["set"] and not (res[i - 1].get("units") or res[i - 1].get("journey")) else None
        cur = sh.get("view") or "ms"
        views = _pov_views(sh)
        cands = ([cur] if cur == "hook" or cur in views else []) + [v for v in views if v != cur]
        pick = (next((v for v in cands if sig({**sh, "view": v}) not in seen and (prev is None or _pov_apart(prev.get("view"), v))), None)
                or next((v for v in cands if sig({**sh, "view": v}) not in seen and (prev is None or v != prev.get("view"))), None)
                or next((v for v in cands if prev is None or _pov_apart(prev.get("view"), v)), None) or "ws")
        sh["view"] = pick
        seen.add(sig(sh))
    for i, sh in enumerate(res):
        e = sc[sh["_k"]] if 0 <= sh.get("_k", -1) < len(sc) else {}
        if e.get("react") and sh["chars"]:        # the sign-off: the hero reacts (pose, face) in each view of the last line
            idx = sum(1 for q in res[:i] if q.get("_k") == sh["_k"])
            pose, expr = e["react"][idx % len(e["react"])]
            sh["chars"] = [dict(sh["chars"][0], pose=pose, expr=expr)] + sh["chars"][1:]
        if sh.get("cards") and sh.get("view") in ("ms", "msL", "msR") and "cam" not in sh:
            sh["cards"] = []                  # the close view puts the head over the card; the earlier far views already showed it
        h = _pov_hud_at(hud, sh["a"], sh["n"])
        if h:
            sh["hud"] = h
            shown = _pov_shown_nums(hud, sh["a"], sh["n"])
            if sh.get("cards") and sh["set"] == "stage":
                sh["cards"] = []              # the raised stage puts the board right over the hero's face
            if sh.get("cards") and shown:     # the in-scene board repeating the stack's number is dropped (the stack already says it)
                sh["cards"] = [c for c in sh["cards"] if _pov_num(c.get("text", "")) not in shown]
    return res


PLACE_NAMES = ("court", "pitch", "stage", "office", "servers", "space", "garage", "throne", "mine", "stall")


def plates(plan: dict, frames_dir: Path, plates_dir: Path) -> int:
    """Shard folders from toon/scripts/frames.mjs (<frames_dir>/<shard>/ with range.json + the JPEGs in frame order)
    -> <plates_dir>/<slug>/<scene>_<frame>.jpg, the names render.py looks for (LP_PLATES)."""
    out = plates_dir / plan["slug"]
    out.mkdir(parents=True, exist_ok=True)
    files = {}
    for rj in frames_dir.rglob("range.json"):
        r = json.loads(rj.read_text())
        imgs = sorted(rj.parent.glob("*.jp*g"), key=lambda q: int(re.findall(r"\d+", q.stem)[-1]))
        for k, q in enumerate(imgs):
            files[r["start"] + k] = q
    n, gaps = 0, []
    for sc in plan["scenes"]:
        for j in range(sc["n"]):
            f = files.get(sc["a"] + j)
            if not f and files:   # Nov 18: a missing frame fell back to the old renderer = a BLACK flash (099 @556)
                gaps.append(sc["a"] + j)
                near = min(files, key=lambda k: (abs(k - (sc["a"] + j)), k > sc["a"] + j))
                f = files[near]
            if f:
                shutil.copyfile(f, out / f"{sc['si']}_{sc['frLo'] + j}.jpg")
                n += 1
    if gaps:
        print(f"::warning::{plan['slug']} plates: {len(gaps)} missing frame(s) filled from neighbours: {gaps[:10]}")
    try:   # a frame that RENDERED blank (one black flash) gets the frame before it
        import numpy as np
        from PIL import Image
        seq = [out / f"{sc['si']}_{sc['frLo'] + j}.jpg" for sc in plan["scenes"] for j in range(sc["n"])]
        seq = [q for q in seq if q.exists()]
        prev, fixed = None, []
        for q in seq:
            blank = float(np.asarray(Image.open(q).convert("L").resize((45, 80)), np.float32).std()) < 6
            if blank and prev is not None:
                shutil.copyfile(prev, q)
                fixed.append(q.stem)
            elif not blank:
                prev = q
        if fixed:
            print(f"::warning::{plan['slug']} plates: {len(fixed)} blank frame(s) replaced: {fixed[:10]}")
    except Exception as e:  # noqa: BLE001  never cost a Short
        print(f"[plates] blank check skipped: {e!r}")
    return n


def whips(plan: dict, plates_dir: Path) -> int:
    """Nov 15, Sam's reference (@afterhourtheories, every frame studied): it never hard-cuts; the camera whips to the
    next view in 6-10 frames of motion blur. Every hard cut in the finished plates gets that whip: 3 frames before
    the cut smear out sideways, 3 after smear in, alternating left/right. WHIPS=off skips it."""
    import os

    import numpy as np
    from PIL import Image
    if os.environ.get("WHIPS", "off") == "off":   # Sam, Nov 16: the blur cuts "look horrendous": off unless WHIPS=on
        return 0
    d = plates_dir / plan["slug"]
    items = [(d / f"{sc['si']}_{sc['frLo'] + j}.jpg", sc.get("place")) for sc in plan["scenes"] for j in range(sc["n"])]
    items = [it for it in items if it[0].exists()]
    seq = [q for q, _pl in items]
    inroom = [pl == "buildroom" for _q, pl in items]           # Dec 3 build format: a cut between two shots both in the buildroom is a plain camera cut, never a whip
    small = [np.asarray(Image.open(q).convert("L").resize((54, 96)), np.float32) for q in seq]
    dif = [0.0] + [float(np.abs(small[i] - small[i - 1]).mean()) for i in range(1, len(seq))] + [0.0]
    # a real cut is ONE big jump with calm frames either side (a logo popping in changes over several frames)
    cuts = [i for i in range(1, len(seq)) if dif[i] > 22 and dif[i - 1] < dif[i] / 3 and dif[i + 1] < dif[i] / 3]
    cuts = [c for k, c in enumerate(cuts) if k == 0 or c - cuts[k - 1] > 8]
    cuts = [c for c in cuts if not (inroom[c] and inroom[c - 1])]

    def shift(a, dx: int):                       # slide sideways, repeating the edge column (no wrap-around seam)
        if dx == 0:
            return a
        p = np.pad(a, ((0, 0), (abs(dx), abs(dx)), (0, 0)), mode="edge")
        return p[:, abs(dx) - dx: abs(dx) - dx + a.shape[1]]

    def smear(q: Path, w: int, slide: int, sign: int):
        a = shift(np.asarray(Image.open(q).convert("RGB"), np.float32), sign * slide)
        acc, k = np.zeros_like(a), 0
        for dx in range(0, w + 1, max(2, w // 10)):
            acc += shift(a, sign * dx)
            k += 1
        Image.fromarray((acc / k).clip(0, 255).astype(np.uint8)).save(q, quality=92)

    W = Image.open(seq[0]).width if seq else 720
    for k, c in enumerate(cuts):
        sign = 1 if k % 2 == 0 else -1
        for off, w, slide in ((-2, int(W * .06), int(W * .04)), (-1, int(W * .14), int(W * .09))):   # softer (Nov 16 review)
            if c + off >= 0:
                smear(seq[c + off], w, slide, -sign)
        for off, w, slide in ((0, int(W * .14), int(W * .09)), (1, int(W * .06), int(W * .035))):
            if c + off < len(seq):
                smear(seq[c + off], w, slide, sign)
    return len(cuts)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "plan":
        script = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
        rec = json.loads(Path(sys.argv[4]).read_text(encoding="utf-8")) if len(sys.argv) > 4 else None
        plan = make_plan(script, rec)
        props = {"plan": plan}
        # Nov 16 (Sam: "this is how a video idea could work for the history videos"): story Shorts use the real-3D
        # afterhour look by default; a script can force it with "look": "afterhour" or opt out with "look": "toon"
        # Nov 17 (Sam: "I want almost every script to look like that"): EVERY format now uses the afterhour look;
        # only "look": "toon" in a script or TOON_LOOK=toon keeps the old cartoon path
        if script.get("look") != "toon" and os.environ.get("TOON_LOOK") != "toon":
            props["ah"] = {"shots": ah_shots(plan)}       # frames.mjs renders AhShort when the props carry "ah"
            if script.get("name_card") and script.get("format") != "pov" and os.environ.get("NAME_BANNER") == "on":   # Dec 1 world look: the banner is OFF (the name is a sign in the world, ah_name_sign); Dec 1 R3: right edge (px) of the yellow name banner (render.py _name); cards / popups stay off it for 4.2 s
                nm, sb = str(script["name_card"]), str(script.get("name_sub") or "")
                tg = 70 + max(len(nm) * 47 + 50, len(sb) * 26 + 40) + 20
                try:                                                  # exact width from render.py's own fonts when available
                    from . import render as _r
                    f1 = _r.fit_font(nm.upper(), _r.BLACK, _r.SAFE_X1 - _r.SAFE_X0 - 60, 76, 40)
                    tg = _r.SAFE_X0 + max(f1.getlength(nm.upper()) + 50, (_r.font(_r.BOLD, 36).getlength(sb.upper()) + 40) if sb else 0) + 20
                except Exception:
                    pass
                props["ah"]["tag"] = int(min(980, tg))
            if "pov" in plan:
                props["ah"]["pov"] = pov_hud(plan)        # POV format: the pill + math-card overlay timeline
        Path(sys.argv[3]).write_text(json.dumps(props), encoding="utf-8")
        print(f"[toon] plan {plan['slug']}: {len(plan['scenes'])} scenes, {plan['total']} frames, lights {[s['light'] for s in plan['scenes']]}")
    elif cmd == "plates":
        plan = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))["plan"]
        print(f"[toon] {plates(plan, Path(sys.argv[3]), Path(sys.argv[4]))}/{plan['total']} plates")
        from . import aivideo                      # Higgsfield AI-video Shorts replace the toon frames with their clips
        sc = aivideo.script_for(plan["slug"])
        if sc and sc.get("aivideo"):
            aivideo.override(sc, plan, Path(sys.argv[4]))
        print(f"[toon] whip transitions on {whips(plan, Path(sys.argv[4]))} cuts", flush=True)
