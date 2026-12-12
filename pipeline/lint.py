"""Script linter: the checks a human editor would do before a Short is rendered.

  python -m pipeline.lint                 # all ready scripts
  python -m pipeline.lint content/scripts/031-x.json ...

Errors (exit 1) block a script; warnings are advice. The weekly writer runs this before pushing.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# kid-safe + monetization-safe: no hype, no money promises, no shock words, no engagement bait
# image prompts must never ask for a real person's likeness or brand marks
LIKENESS = re.compile(r"(?<!not )(?<!no )\b(look(s|ing)? like|resembl\w*|lookalike|look-alike|portrait of|face of|in the style of|"
                      r"jersey|team uniform|logo of)\b", re.I)
FAKE_QUOTE = re.compile(r"\b(said|says|told|tweeted|thinks)\b[^.]*[\"“]", re.I)
BANNED = ["guaranteed", "get rich", "invest now", "you should buy", "buy the stock", "financial advice",
          "click the link", "link in bio", "smash that like", "follow for more", "insane", "crazy",
          "kill", "dead", "die ", "hate", "stupid", "scam", "damn", "hell", "sexy", "drunk", "gambl"]
LOWPOLY_LIVE = True  # Sam approved the low-poly look (Oct 29 2026)
WPS = 2.55        # spoken words per second at KOKORO_SPEED 1.25 (measured: 009 ≈ 34 s for 88 words)
LEN_MIN, LEN_MAX = 20, 55  # Oct 31: Sam's liked reels run 45-69 s; story/what-if Shorts may run longer
LEN_STD = 30      # Nov 11: Shorts under 30 s got a median 26 views at 48 h vs 3 for 30-38 s; only real stories may run longer
TITLE_MAX = 50    # Shorts titles get cut on mobile beyond ~50 chars
PEOPLE = re.compile(r"\b(person|people|man|woman|couple|family|shopper|worker|cashier|driver|owner|"
                    r"customer|customers|crowd|fan|player|gamer|chef|pilot|student|friend|parent|teenager|kid|traveler|barista|technician|engineer|runner|clerk|singer|crew|rider|employee|adult)s?\b", re.I)


POV_THINGS = ("bathtub", "lightbulb", "house", "coin", "cup", "phone", "truck", "ticket")
POV_OPS = ("", "+", "−", "×", "÷", "=")


def pov_unspoken_numbers(s: dict) -> list[str]:
    """pov (Nov 24, Sam: the mint video "voice hits" were off): a big card shows the number the voice says AT THAT
    MOMENT. When a scene has as many toon beats as sentences, a card's number must be spoken in its own sentence
    (a number said one sentence earlier, or never said, makes the card hit on the wrong words)."""
    out = []
    num = re.compile(r"\d[\d,]*(?:\.\d+)?")
    for si, sc in enumerate(s.get("scenes", [])):
        sents = [x for x in re.split(r"(?<=[.!?])\s+(?=[A-Z])", sc.get("narration", "").strip()) if x]
        beats = sc.get("toon") or []
        if len(sents) != len(beats):
            continue
        for bi, (sent, b) in enumerate(zip(sents, beats)):
            card = (b.get("card") or {}).get("text", "")
            said = {n.replace(",", "") for n in num.findall(sent)}
            said |= {f"{d}.{c.zfill(2)}" for d, c in re.findall(r"(\d+) dollars? and (\d+) cents?", sent)}  # "12 dollars and 99 cents" = 12.99
            said |= {str(i) for i, w in enumerate(("zero one two three four five six seven eight nine ten").split())
                     if re.search(rf"\b{w}\b", sent, re.I)}
            for n in num.findall(card):
                if n.replace(",", "") not in said:
                    out.append(f"scene {si + 1} beat {bi + 1}: card {card!r} shows {n} but that sentence never says it")
    return out


def lint_pov(s: dict) -> list[str]:
    """pov format (Nov 23): top-level "pov" line plus optional per-sentence math / units / journey."""
    err = []
    pov = s.get("pov")
    if s.get("format") == "pov":
        if not isinstance(pov, str) or not pov.strip():
            err.append('pov format needs a top-level "pov": "POV: you ..."')
    if pov is not None:
        if not isinstance(pov, str) or not pov.startswith("POV: you "):
            err.append(f'"pov" must start with "POV: you " (got {pov!r})')
        elif len(pov) > 40:
            err.append(f'"pov" is {len(pov)} chars (max 40)')
    for i, sc in enumerate(s.get("scenes", [])):
        for j, t in enumerate(sc.get("toon") or []):
            if not isinstance(t, dict):
                continue
            w = f"scene {i + 1} sentence {j + 1}"
            m = t.get("math")
            if m is not None:
                if not isinstance(m, list):
                    err.append(f"{w}: math must be a list")
                else:
                    for k, it in enumerate(m):
                        if not isinstance(it, dict) or it.get("op", "") not in POV_OPS:
                            err.append(f"{w}: math[{k}] op must be one of '', +, −, ×, ÷, = (got {it.get('op') if isinstance(it, dict) else it!r})")
                            continue
                        if not isinstance(it.get("value"), str) or not it["value"] or len(it["value"]) > 14:
                            err.append(f"{w}: math[{k}] value must be a non-empty string of 14 chars or fewer")
                        lab = it.get("label", "")
                        if not isinstance(lab, str) or len(lab) > 22:
                            err.append(f"{w}: math[{k}] label must be a string of 22 chars or fewer")
                        if "result" in it and not isinstance(it["result"], bool):
                            err.append(f"{w}: math[{k}] result must be true/false")
            u = t.get("units")
            if u is not None:
                if not isinstance(u, dict) or u.get("thing") not in POV_THINGS:
                    err.append(f"{w}: units.thing must be one of {' / '.join(POV_THINGS)}")
                else:
                    c = u.get("count")
                    if not isinstance(c, int) or isinstance(c, bool) or not 1 <= c <= 20:
                        err.append(f"{w}: units.count must be an integer 1-20 (got {c!r})")
                    if "fill" in u and not isinstance(u["fill"], bool):
                        err.append(f"{w}: units.fill must be true/false")
                    lab = u.get("label")
                    if lab is not None and (not isinstance(lab, str) or not lab.strip() or len(lab) > 24):
                        err.append(f"{w}: units.label must be a non-empty string of 24 chars or fewer (exact words from the narration)")
                    elif isinstance(lab, str):
                        nums = re.findall(r"\d[\d,]*(?:\.\d+)?", lab)
                        spoken = " ".join(x.get("narration", "") for x in s.get("scenes", [])).replace(",", "")
                        for n in nums:
                            if n.replace(",", "") not in spoken:
                                err.append(f'{w}: units.label number "{n}" is not in the narration (never invent numbers)')
            if "journey" in t and not isinstance(t["journey"], str):
                err.append(f"{w}: journey must be a string")
            if "react" in t:
                from .toon_director import POV_EXPRS, POV_POSES
                r = t["react"]
                if not isinstance(r, list) or not r or not all(isinstance(x, list) and len(x) == 2 and x[0] in POV_POSES and x[1] in POV_EXPRS for x in r):
                    err.append(f"{w}: react must be a list of [pose, face] pairs (poses {'/'.join(POV_POSES)}; faces {'/'.join(POV_EXPRS)})")
    return err


BUILD_HANDS_ON = ("type_code", "point_map", "mocap_suit", "watch_counter", "carry_box", "hand_disc", "high_five", "push_button", "cut_ribbon", "cash_cart", "sand_wood", "mould_bricks", "staff_in", "eat_bite", "hang_sign", "place_model", "show_product", "play_game", "open_door")


_NUMW = {"1": "one", "2": "two", "3": "three", "4": "four", "5": "five", "6": "six", "7": "seven", "8": "eight", "9": "nine", "10": "ten", "11": "eleven", "12": "twelve", "20": "twenty", "100": "hundred"}


def card_in_line(card: dict, sentence: str) -> bool:
    """A number / year card's figure must be spoken in the sentence it is attached to (digits or the number word)."""
    txt = str(card.get("text", ""))
    nums = re.findall(r"\d[\d,\.]*", txt)
    if not nums:
        return True
    low = sentence.lower()
    for nmb in nums:
        k = nmb.rstrip(".,")
        if k in sentence or k.replace(",", "") in sentence.replace(",", "") or (_NUMW.get(k) and re.search(r"\b" + _NUMW[k] + r"\b", low)):
            return True
    return False


# Dec 4 (LEGO r23): point_map is not a filler. Only a line about PLACES / EXPANSION may point at the map board.
PLACE_RX = re.compile(r"\b(countr\w+|cit(?:y|ies)|world\w*|abroad|expan\w+|opens?|opened|headquarters|states?|continents?|locations?|warehouses?|stores?|shops?|branch\w*|across|map|towns?|regions?|global\w*)\b", re.I)
_PLACE_NAME = re.compile(r"\b(?:in|to|from|across) [A-Z][a-z]{2,}")
_FIGW = {"two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10", "eleven": "11", "twelve": "12", "twenty": "20", "thirty": "30", "forty": "40", "fifty": "50", "hundred": "100"}


def spoken_figures(sentence: str) -> list[str]:
    """The numbers a sentence SPEAKS (digits, or number words two..hundred) as digit strings: each needs a card in that line."""
    out = [m.replace(",", "").rstrip(".") for m in re.findall(r"\d[\d,\.]*", sentence)]
    out += [_FIGW[w] for w in re.findall(r"\b(" + "|".join(_FIGW) + r")\b", sentence.lower())]
    return out


# Dec 4 (Costco r4 review): a counted number is shown by WHAT it counts, never by a board next to a number: people walk in, places become mini buildings, money fills a cart, things made pile up
_COUNT_KINDS = [
    ("people", re.compile(r"\b(members?|fans?|employees?|customers?|shoppers?|people|players|users|visitors|workers|staff|designers|engineers|subscribers|students|followers)\b", re.I), {"staff_in"}),
    ("places", re.compile(r"\b(warehouses?|stores?|shops?|parks?|locations?|countries|cities|restaurants|branches|factories|offices|hotels|resorts?)\b", re.I), {"place_model"}),
    ("things", re.compile(r"\b(bricks?|units?|games?|products?|cars?|toys?|items?|copies|pieces|burgers?|sold|made|makes?|produce[sd]?)\b", re.I), {"mould_bricks", "carry_box", "eat_bite", "show_product"}),
    ("money", re.compile(r"[$]|\b(dollars?|euros?|revenue|sales|profit)\b", re.I), {"cash_cart", "eat_bite"}),
]
_YEAR = re.compile(r"^(1[5-9]\d\d|20\d\d)$")


def count_kind_errors(sentence: str, act: str | None) -> list[str]:
    """A line that speaks a COUNT (not a year) must show what it counts: people -> staff_in, places -> place_model, things made -> mould_bricks / carry_box, money -> cash_cart."""
    figs = [f for f in spoken_figures(sentence) if not _YEAR.match(f)]
    if not figs:
        return []
    for kind, rx, ok in _COUNT_KINDS:
        m = rx.search(sentence)
        if m:
            return [] if act in ok else [f"the line counts {kind} ({m.group(0)!r}) but the act is {act!r}: show what it counts with {sorted(ok)} (never a board beside a number)"]
    return []


def card_figure_errors(sentence: str, card: dict | None) -> list[str]:
    figs = spoken_figures(sentence)
    if not figs:
        return []
    ctext = (str((card or {}).get("text", "")) + " " + str((card or {}).get("sub", ""))).replace(",", "")
    miss = [f for f in figs if f not in ctext]
    return [f"the line speaks {miss} but its card is {(card or {}).get('text')!r}: every spoken figure gets its own card in ITS line (one figure per sentence: split the sentence)"] if miss else []


FOOD_BRAND_RX = re.compile(r"caf[eé]|coffee|restaurant|diner|pizzeria|burger|bakery|eatery|donut|taco|ice ?cream|sandwich", re.I)


_LABEL_STOP = {"the", "and", "for", "per", "a", "an", "of", "in", "to", "on", "at", "is", "are", "was"}


def card_label_errors(sent: str, card: dict | None, facts: str = "") -> list[str]:
    """Dec 4 (Starbucks r24: a "FIRST STORE ABROAD" label on a line about the United States): every key word of a card's label (sub) appears in ITS line or in the script's cited facts (description). Never a template guess."""
    if not card:
        return []
    hay = re.sub(r"[^a-z0-9 ]", " ", (sent + " " + facts).lower())
    stems = {w[:4] for w in hay.split() if len(w) >= 3}
    miss = [w for w in re.findall(r"[A-Za-z]+", str(card.get("sub") or "")) if len(w) >= 3 and w.lower() not in _LABEL_STOP and w.lower()[:4] not in stems]
    return [f"card label {card.get('sub')!r} uses {miss} which the line and the cited facts never say: build the label from the line's own words (or the card text), not a template guess"] if miss else []


def core_product_errors(s: dict) -> list[str]:
    """Dec 4 (Starbucks): a cafe / restaurant brand must SAY its core product at least once (coffee for Starbucks); room_kits.product_noun_errors then makes that line show the piece. Never reword a line to dodge the product check: build the missing part."""
    from . import room_kits
    b = s.get("brand") or {}
    txt = " ".join(str(b.get(k) or "") for k in ("name", "hq", "props", "badge", "wall_text", "product"))
    if not FOOD_BRAND_RX.search(txt) or str(s.get("id", "")).isdigit() and int(s["id"]) <= 225:
        return []
    narr = " ".join(sc.get("narration", "") for sc in s.get("scenes", []))
    prod = str(b.get("product") or "").strip().lower()
    part = next((p for rx, p in room_kits.PRODUCT_NOUNS if re.search(rx, prod or txt, re.I)), None)
    if not part and re.search(r"caf[eé]|coffee", txt, re.I):
        part = "coffee"
    if not part:
        return ["build: a cafe / restaurant brand needs brand.product (its core food or drink, e.g. 'coffee') so the script says it and shows it"]
    rx = next(r for r, p in room_kits.PRODUCT_NOUNS if p == part)
    if not re.search(rx, narr, re.I):
        return [f"build: the brand is a cafe / restaurant but no line says its core product ({part!r}): say it at least once (never reword a line to dodge the product check: if the {part!r} piece is missing, build it)"]
    return []


def centerpiece_errors(s: dict) -> list[str]:
    """Dec 4 (Nintendo: a giant red star filled a third of every shot and meant nothing): in new scripts the centerpiece is the brand's PRODUCT (a big model of it on a plinth) or "none"."""
    if not (str(s.get("id", "")).isdigit() and int(s["id"]) > 225) or s.get("lint_v1"):
        return []
    from . import brand_hq
    b = s.get("brand") or {}
    cp = str(b.get("centerpiece") or "").strip().lower()
    if cp == "none":
        return []
    if cp != "product":
        return [f"build: brand.centerpiece {cp!r} means nothing on screen: use \"product\" (a big model of what the brand makes, set brand.product) or \"none\""]
    if not brand_hq.piece_for_product(b.get("product")):
        return [f"build: brand.centerpiece is \"product\" but brand.product {b.get('product')!r} has no library piece: build it (food.ts / products.ts) and add its noun to room_kits"]
    return []


def lint_build(s: dict) -> list[str]:
    """build format (Dec 3): nobody idles (every toon direction has an add or an act), opens outside, ends 'you've built'."""
    if s.get("format") != "build":
        return []
    err, scenes = [], s.get("scenes", [])
    from . import brand_hq
    err += brand_hq.errors(s.get("brand"))
    for i, sc in enumerate(scenes):
        dirs = sc.get("toon") or []
        if not dirs:
            err.append(f"build scene {i + 1} has no toon direction")
        for j, t in enumerate(dirs):
            if t.get("place") == "buildroom" and t.get("act") and t["act"] not in BUILD_HANDS_ON:
                err.append(f"build scene {i + 1} direction {j + 1}: act {t['act']!r} is idle (stand / emote / cheer): use a hands-on act ({', '.join(BUILD_HANDS_ON)})")
            if not t.get("add") and not t.get("act"):
                err.append(f"build scene {i + 1} direction {j + 1} is idle: give it an add or an act")
            if t.get("act") == "carry_box" and t.get("place") in ("street", "outside"):
                err.append(f"build scene {i + 1} direction {j + 1}: carry_box in the street (a cardboard box walked down a road) is banned: open the door and walk in (open_door)")
    from . import room_kits, toon_director, framing_rules
    for i, sc in enumerate(scenes):      # Dec 4 (222 LEGO: every card one line late): ONE toon beat per spoken sentence, and a card belongs to ITS sentence
        dirs = sc.get("toon") or []
        if not dirs:
            continue
        n = toon_director.scene_sentences(sc)
        if len(dirs) != n:
            err.append(f"build scene {i + 1}: {len(dirs)} toon directions for {n} spoken sentence(s): write exactly one direction per sentence (extra ones shift every later card)")
            continue
        from . import tts
        sents = [x for x, _q, b in tts.sentences(tts.speakable(sc.get("narration", ""))) if not b] or [sc.get("narration", "")]
        for j, (t, sent) in enumerate(zip(dirs, sents)):
            if t.get("card") and not card_in_line(t["card"], sent):
                err.append(f"build scene {i + 1} direction {j + 1}: card {t['card'].get('text')!r} is not in its own sentence {sent!r}")
            v2 = not s.get("lint_v1")      # Dec 4 rules (every figure has its card, point_map only for places): scripts written before them carry "lint_v1": true until they are re-planned
            for e in room_kits.line_noun_errors(sent, t.get("add") or [], t.get("act"), strict=v2 and str(s.get("id", "")).isdigit() and int(s["id"]) > 225) + (card_figure_errors(sent, t.get("card")) if v2 else []):
                if not v2 and re.search(r"name sign|theme park", e):
                    continue
                err.append(f"build scene {i + 1} direction {j + 1}: {e}")
            if v2:
                err += [f"build scene {i + 1} direction {j + 1}: {e}" for e in count_kind_errors(sent, t.get("act"))]
            if v2 and str(s.get("id", "")).isdigit() and int(s["id"]) > 225:
                err += [f"build scene {i + 1} direction {j + 1}: {e}" for e in card_label_errors(sent, t.get("card"), str(s.get("description") or ""))]
            if v2 and str(s.get("id", "")).isdigit() and int(s["id"]) > 225:
                err += [f"build scene {i + 1} direction {j + 1}: {e}" for e in framing_rules.card_text_errors(t.get("card"))]
            if v2 and t.get("act") == "point_map" and not (PLACE_RX.search(sent) or _PLACE_NAME.search(sent)):
                err.append(f"build scene {i + 1} direction {j + 1}: act point_map on {sent!r}: the map board is only for lines about places / expansion; use the piece the line names (room_kits.resolve) or a sign / counter")
    err += core_product_errors(s) + centerpiece_errors(s)
    ch, wt = str((s.get("hero") or {}).get("chest") or "").strip(), str((s.get("brand") or {}).get("wall_text") or "").strip()
    if ch and wt and len(wt) <= 12 and ch.upper() != wt.upper():
        err.append(f"build: hero.chest {ch!r} is a cut-off name: shirt text is the WHOLE brand name {wt.upper()!r} (it shrinks to fit) or absent")
    boards = sum(1 for sc in scenes for t in sc.get("toon") or [] if t.get("act") in ("push_button", "watch_counter"))
    if boards > 1 and not s.get("lint_v1"):
        err.append(f"build: push_button / watch_counter (a board beside a number) is allowed at most once per script, this one has {boards}: map each number by what it counts (people -> staff_in, places -> place_model, money -> cash_cart, things made -> mould_bricks)")
    if s.get("lint_v1") and str(s.get("id", "")).isdigit() and int(s["id"]) > 222:
        err.append("build: lint_v1 is only for scripts up to id 222; new scripts follow every rule")
    if scenes and (scenes[0].get("toon") or [{}])[0].get("place", "buildroom") == "buildroom":
        err.append("build: the first scene must open outside (place street, not buildroom)")
    if scenes and not re.search(r"you[\'\u2019]ve built", scenes[-1].get("narration", ""), re.I):
        err.append("build: the last scene must say \"you've built <X>\"")
    return err


def lint_live(s: dict) -> list[str]:
    """live format (Dec 3): "You're <person>": every direction has a place and an act (nobody idles), a home room trip comes back, no emotes-only lines."""
    if s.get("format") != "live":
        return []
    err = []
    for i, sc in enumerate(s.get("scenes", [])):
        for j, t in enumerate(sc.get("toon") or [{}]):
            if not t.get("act") or t.get("act") == "none":
                err.append(f"live scene {i + 1} direction {j + 1} has no act: he must DO the line's verb")
            if not t.get("place"):
                err.append(f"live scene {i + 1} direction {j + 1} has no place")
            from .room_kits import LIVE_ACTION_ACTS, LIVE_MOVING_ACTS
            if t.get("act") and t.get("act") != "none" and t["act"] not in LIVE_MOVING_ACTS:      # Dec 12 (L32): the ONE act list (approved + moving, room_kits.live_usable_acts; the planner picks LIVE_ACTION_ACTS = the same list without the passive board acts)
                err.append(f"live scene {i + 1} direction {j + 1}: act {t['act']!r} is a stand / emote / unapproved act, use an act of the live list ({', '.join(LIVE_ACTION_ACTS)})")
    from . import room_kits
    for i, sc in enumerate(s.get("scenes", [])):       # Dec 4: never fall back to a generic box; name the missing library part
        txt = str(sc.get("narration") or "")
        for t in sc.get("toon") or [{}]:
            act = t.get("act")
            for rx, part in room_kits.LIVE_NEEDS:
                if re.search(rx, txt, re.I):
                    if part not in room_kits.LIVE_PARTS:
                        err.append(f"live scene {i + 1}: the line names something that needs library part {part!r}, which does not exist yet (add it as a procedural piece + act, see content/ROUTINE.md 'missing parts')")
                    elif act != room_kits.LIVE_PARTS[part]:
                        err.append(f"live scene {i + 1}: the line needs the {part!r} part: use act {room_kits.LIVE_PARTS[part]!r}, not {act!r}")
                    break
            if act == "carry_box" and not re.search(room_kits.LIVE_BOXY, txt, re.I):
                err.append(f"live scene {i + 1}: carry_box (a generic box) but the line names no box / delivery: a missing library part, not a box")
    led = room_kits.ledger_load()
    err += room_kits.ledger_check(led)
    own = [e for e in led if str(e.get("script_id")) == str(s.get("id"))]
    if not own:
        err.append(f'live: script {s.get("id")} is not in content/kit_ledger.json: room_kits.ledger_save(room_kits.ledger_record(kit, brand, id))')
    b = s.get("brand")
    if not isinstance(b, dict) or not b.get("name") or len([c for c in (b.get("colors") or []) if c]) < 2:
        err.append('live: the script needs a "brand" block: {"name", "colors": [main, accent], "props", "wall_text", "hq", "centerpiece", "hq_details"} (+ "number" for an athlete)')
    elif (s.get("hero") or {}).get("outfit") == "kit" and not b.get("number"):
        err.append("live: an athlete's brand block needs his jersey number")
    if not re.match(r"\s*you['’]re",(s.get("scenes") or [{}])[0].get("narration", ""), re.I):
        err.append("live: the first line must start with \"You're <person>\"")
    sym = str((b or {}).get("symbol") or "") if isinstance(b, dict) else ""
    if sym:      # Dec 7 (Taylor Swift's badge showed a basketball): the badge symbol must come from the subject's category
        try:
            home = room_kits.live_home(s)
            if sym not in (room_kits.BADGE_SYMBOLS.get(home["field"]) or room_kits.BADGE_SYMBOLS["default"]):
                err.append(f'live: brand.symbol {sym!r} does not fit a {home["field"]} subject (allowed: {", ".join(room_kits.BADGE_SYMBOLS.get(home["field"]) or room_kits.BADGE_SYMBOLS["default"])}); drop it to take the default')
        except Exception:      # noqa: BLE001
            pass
    return err


def lint(s: dict) -> tuple[list[str], list[str]]:
    err, warn = [], []
    scenes = s.get("scenes", [])
    narr = re.sub(r"(?<![A-Za-z])B:\s*", "", " ".join(sc.get("narration", "") for sc in scenes))
    spoken = narr + " " + s.get("loop", "") + " Comment which brand we should do next, and subscribe."
    first = scenes[0]["narration"] if scenes else ""
    if s.get("format") not in ("how", "whatif", "careers", "famous", "story", "pov", "build", "live"):
        err.append(f"format must be how / whatif / careers / famous / story / pov / build / live (got {s.get('format')!r})")
    err += lint_pov(s)
    err += lint_build(s)
    err += lint_live(s)
    if s.get("visual_style", "charts3d") not in ("charts3d", "lowpoly", "editorial"):
        err.append(f"visual_style must be charts3d, lowpoly or editorial (got {s.get('visual_style')!r})")
    if s.get("visual_style") == "lowpoly" and s.get("status") == "ready" and not LOWPOLY_LIVE:
        err.append("low-poly style isn't approved for the daily pipeline yet (Sam)")
    story = s.get("format") == "story"   # Nov 15: "You're X..." stories, one beat per sentence, up to ~65 s
    bld = s.get("format") == "build"     # Dec 3: a build Short is 5-12 lines (one piece per line)
    lo, hi = (5, 12) if bld else (5, 9 if story else 6)
    if not (lo <= len(scenes) <= hi):
        err.append(f"{len(scenes)} scenes (want {lo}–{hi})")
    # Nov 11: the opening is the surprising number or fact (question openings were the weakest group
    # and the biggest drop comes right after the opening line); a question is allowed, not required
    first_sent = re.split(r"(?<=[.!?])\s+", first.strip())[0]
    if not first.strip():
        err.append("no opening line")
    elif len(first_sent.split()) > 14:
        warn.append(f"opening sentence is {len(first_sent.split())} words (12 or fewer lands before the 4 s drop)")
    if first.strip() and not re.search(r"\d", first) and "?" in first_sent:
        warn.append("opening is a bare question: lead with the surprising number or fact instead")
    ov = (scenes[0].get("visual", {}) if scenes else {})
    if ov.get("type") == "image" and not (ov.get("overlay") or ov.get("overlay_sub")):
        warn.append("opening image has no on-screen hook text")
    if len(s.get("title", "")) > TITLE_MAX:
        warn.append(f"title {len(s['title'])} chars (> {TITLE_MAX}, gets cut on phones)")
    if not re.search(r"\d|\?", s.get("title", "")):
        warn.append("title has no number or question")
    if not s.get("loop"):
        err.append("no loop line")
    if FAKE_QUOTE.search(narr) and not s.get("quotes_sourced"):
        err.append("narration quotes a person — only real, sourced quotes (set quotes_sourced: true + source)")
    low = " " + spoken.lower() + " " + s.get("title", "").lower()
    for b in BANNED:
        if b in low:
            err.append(f"banned phrase: '{b.strip()}'")
    est = len(spoken.split()) / WPS + 0.4 * len(scenes)
    if s.get("length_test") == "long" and est < 36:
        warn.append(f"estimated length {est:.0f}s but length_test is long (38-55 s)")
    if not LEN_MIN <= est <= (70 if story or bld else LEN_MAX):
        warn.append(f"estimated length {est:.0f}s (sweet spot {LEN_MIN}–{LEN_MAX}s)")
    elif est > LEN_STD and s.get("visual_style", "charts3d") != "editorial" and s.get("format") != "famous" and s.get("length_test") != "long":   # Nov 28: the long arm of the length test runs 38-55 s on purpose
        warn.append(f"estimated length {est:.0f}s: standard Shorts do best at 22–28 s (cut filler, not facts)")
    for sc in scenes:
        for sent in re.split(r"(?<=[.!?])\s+", sc.get("narration", "")):
            if len(sent.split()) > 18:
                warn.append(f"long sentence ({len(sent.split())} words) — add a comma or split it: {sent[:50]}...")
        if len(sc.get("narration", "").split()) > 34:
            warn.append(f"long scene ({len(sc['narration'].split())} words): split it for pacing")
    if len(s.get("sources", [])) < 1 or any(not str(x.get("url", "")).startswith("http") for x in s.get("sources", [])):
        err.append("needs at least one source with a URL")
    if s.get("visual_style") == "editorial":
        pics = {p.get("photo") for sc in scenes for p in sc.get("visual", {}).get("people", []) if p.get("photo")}
        pics |= {p.get("photo") for p in s.get("photos", []) if p.get("photo")}
        need = min(10, int(est / 1.4 / 2))  # photo beats past the pool become slam cards, never repeats
        if len(pics) < need:
            warn.append(f"only {len(pics)} photos for ~{need} photo beats (add to `photos`; no repeats)")
    if s.get("visual_style") == "lowpoly" and s.get("format") not in ("whatif", "famous", "story", "pov", "live"):
        warn.append("low-poly is meant for whatif / famous Shorts")
    if s.get("status") == "ready" and s.get("visual_style") not in ("lowpoly", "editorial"):
        imgs = s.get("images", {})
        missing = [k for k in ("hook", "mid", "broll1", "broll2") if not (imgs.get(k) or {}).get("url")]
        if missing:
            err.append(f"ready but images missing: {', '.join(missing)}")
        prompts = [(imgs.get(k) or {}).get("prompt", "") for k in imgs]
        if sum(bool(PEOPLE.search(p)) and "3d" in p.lower() for p in prompts) < 2:
            warn.append("fewer than 2 images with 3D-rendered characters (STYLE.md: 3D characters)")
        for p in prompts:
            if p and LIKENESS.search(p):
                err.append(f"image prompt asks for a likeness/brand mark: '{LIKENESS.search(p).group(0)}'")
        for p in prompts:
            if p and "no logos" not in p.lower():
                warn.append("image prompt missing 'no logos'")
                break
    if "score" in s and float(s["score"]) < 85 and s.get("status") == "ready" and int(s.get("id", "0")) > 29:
        warn.append(f"score {s['score']} < 85")
    if any(sc.get("visual", {}).get("type") == "image" for sc in s.get("scenes", [])):
        spoken = sum(len(sc.get("narration", "").split()) for sc in s["scenes"])
        need = int(spoken / 2.6 / 3)  # about one new picture every 3 s; word cards fill the rest
        if len(s.get("images", {})) < need:
            warn.append(f"only {len(s.get('images', {}))} images for ~{need} needed (no picture twice in a Short)")
    fc = s.get("first_comment")
    if fc is not None:   # Nov 22, Sam: the channel's own comment under every Short (pipeline/first_comment.py)
        if not isinstance(fc, str) or not fc.strip():
            err.append("first_comment is empty")
        elif len(fc) > 120:
            err.append(f"first_comment is {len(fc)} characters (max 120)")
        elif re.search(r"https?://|www\.|@|#", fc):
            err.append("first_comment has a link, @ or # (not allowed)")
        elif "?" not in fc:
            warn.append("first_comment should ask viewers something (end with a question)")
    if s.get("status") in ("ready", "draft"):   # Dec 1 COMMENTS: two easy answers, spoken, and the channel picks a side
        from .comment_q import choices, strict, takes_side
        ch, q = choices(s.get("cta_question", "")), s.get("cta_question", "")
        msg = []
        if not ch:
            msg.append(f"cta_question {q!r} has no two easy answers (write 'A or B?' tied to this Short's number/story)")
        elif ch[0] != "yes" and not all(w.lower() in (s.get("cta") or "").lower() for w in (ch[0], ch[1])):
            msg.append("cta (the spoken last line) does not say both answers of cta_question")
        if fc and strict(s) and not takes_side(fc, choices(s.get("cta_question", ""))):
            msg.append("first_comment does not pick a side (start 'Nacua for me: <short fact about Nacua from the script>.' or 'Going with Nacua.' or 'Yes for me.')")
        (err if strict(s) and fc is not None else warn).extend(msg)
    if fc is None and s.get("status") == "ready":
        warn.append("no first_comment (the channel's own comment when it posts; see WRITER_GUIDE)")
    return err, warn


def main(argv: list[str]) -> int:
    paths = [Path(a) for a in argv] or sorted((ROOT / "content" / "scripts").glob("*.json"))
    bad = 0
    for p in paths:
        s = json.loads(p.read_text(encoding="utf-8"))
        if not argv and s.get("status") not in ("ready", "draft", "needs_fix"):
            continue
        err, warn = lint(s)
        bad += bool(err)
        for e in err:
            print(f"::error title={p.stem} lint::{e}")
        for w in warn:
            print(f"::warning title={p.stem} lint::{w}")
        if not err and not warn:
            print(f"[lint] {p.stem}: OK")
    print(f"[lint] {len(paths)} checked, {bad} with errors")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
