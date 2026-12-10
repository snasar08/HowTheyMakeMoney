"""Script craft checker: scores how a script READS and SOUNDS (0-100), separate from pipeline.lint (schema/safety).

  python -m pipeline.script_check                      # every ready script, weakest first
  python -m pipeline.script_check content/scripts/119-plan-nike.json ...
  python -m pipeline.script_check --min 75 --all       # exit 1 if any script scores under 75 (any status)

Checks (what analytics/retention.md says costs viewers, see content/WRITER_GUIDE.md section 2):
  hook words (<= 9), banned openers, long lines (> 14 words), runs of tiny fragments, abstract lines with nothing
  to draw, a missing open loop / `loop` line, title <= 50 chars, numbers said but not in description / sources.
Dec 10 story rules (story_problems, blocking for "story_rules": "dec10"; `--story` audits any script): angle field, no template
hook/title, open-loop hook that keeps the title's number back, <= 1 'Then', exactly one `"twist": true` scene, loop-back ending.
The weekly routine runs this and rewrites anything under SCORE_BAR.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOOK_MAX = 9
LINE_MAX = 14
FRAG_MAX = 4          # a sentence of 1-4 words is a fragment
TITLE_MAX = 50
SCORE_BAR = 75
TITLE_WORDS = 8       # Nov 28: the hook title sits in 2 big lines on frame 0 (fx.hook); 8+ words drop to 3 small lines
WPS = 2.55            # spoken words per second (pipeline/lint.py)
BRIDGE_GAP = 9.0      # Nov 28: long Shorts need an escalating bridge about every 7 s; flag gaps over 9 s
# Nov 28 (Sam's reference tutorial): stock AI phrasing reads as a template; YouTube sees thousands of scripts with it.
AI_FINGERPRINT = re.compile(
    r"\b(here'?s the (thing|kicker|twist|catch)|but here'?s the (thing|kicker|twist|catch)|let that sink in|buckle up|"
    r"game[- ]changer|little did (he|she|they|you) know|in a world where|the rest is history|fast forward to|"
    r"what happened next|you won'?t believe|plot twist|spoiler alert|and that'?s not all|it'?s not just|"
    r"isn'?t just .{1,30}, it'?s|changed the game|took the world by storm|a testament to|delve|unlock(ed|ing)? the|"
    r"secret sauce|stands as|navigat(e|ed|ing) the|revolutioniz\w+|ever-?changing|landscape of)\b", re.I)

BANNED_OPENERS = re.compile(
    r"^\s*(guess (how|what|who)|how (did|do|does|is|are|come|can|could|would)\b|why (did|do|does|is|are)\b|"
    r"what if\b.*\b(isn'?t|is not|aren'?t)\b|did you know|have you ever|ever wonder|let'?s talk|today we|in this (video|short))", re.I)
TURN_START = re.compile(r"^\s*(but|now|then|so|yet|still|until|and|except|instead|because|turns out|that)\b", re.I)
SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"'$0-9])")
NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")

# Concrete, drawable nouns (the 3D library draws these). A line with none of these, no number, no name,
# and no toon thing/card/brand has nothing to show.
DRAW = set("""shoe sneaker chip gpu cash coin gold trophy medal crown ring car bus truck rocket phone laptop tv monitor clock book
letter newspaper briefcase shovel box crate basketball football soccer ball hoop mic headset controller burger pizza coffee
plant robot drone satellite globe house factory stadium plane yacht chart lightbulb lock key heart bomb fire camera chatbot
glasses dumbbell dome console golf horse baseball guitar rollercoaster noodle ramen lego eiffel store shop restaurant court
field pitch rink gym garage office mansion bank studio stage school classroom team game player coach fan crowd kid teenager
teen dad mom mother father brother sister contract deal check cheque card jersey shirt hoodie hat cap watch bag home
apartment room desk door wall street road track race goal shot dunk basket net bench locker video channel stream streamer
screen app website server worker cashier customer fries soda drink cake bread cream donut candy chocolate sandwich dog bike
board skateboard mountain beach pool island city town money dollar million billion trillion euro pound percent salary
paycheck bill price tag sign song album concert piano drum movie film episode pen paper bed pillow boot sock pant dress tie
suit helmet bat glove racket racquet club puck stick skate bottle can cup glass plate train boat ship airport flight seat
ticket arena league season draft pick rookie tournament final wall sun moon star rock river bridge tower ad poster
photo picture mask cap tooth hair""".split())
ABSTRACT_ONLY = re.compile(r"\b(success|legacy|dream|dreams|journey|believe|belief|mindset|future|vision|passion|hustle|"
                           r"growth|innovation|value|strategy|potential|opportunity|everything changes|changes everything|"
                           r"never the same|the rest is history|big things)\b", re.I)


def sentences(text: str) -> list[str]:
    return [x.strip() for x in SENT.split(text.strip()) if x.strip()]


def wc(s: str) -> int:
    return len(re.findall(r"[A-Za-z0-9$%][\w'.,$%-]*", s))


def all_sentences(s: dict) -> list[tuple[int, int, str, dict]]:
    """(scene idx, sentence idx, text, toon dict or {}) using the same split the toon list is counted with."""
    out = []
    for i, sc in enumerate(s.get("scenes", [])):
        ss = sentences(sc.get("narration", ""))
        toon = sc.get("toon") or []
        for j, t in enumerate(ss):
            d = toon[j] if len(toon) == len(ss) and isinstance(toon[j], dict) else {}
            out.append((i, j, t, d))
    return out


def _stem(w: str) -> str:
    w = w.lower().strip("'")
    for suf in ("'s", "es", "s"):
        if w.endswith(suf) and w[: -len(suf)] in DRAW:
            return w[: -len(suf)]
    return w


def drawable(sent: str, toon: dict) -> bool:
    if toon and (toon.get("things") or toon.get("card") or toon.get("brand") or toon.get("who")):
        return True
    if NUM.search(sent):
        return True
    words = re.findall(r"[A-Za-z']+", sent)
    if any(_stem(w) in DRAW for w in words):
        return True
    # a proper name in the middle of the line (Nike, Jordan, Wembanyama) can be drawn as a person or a sign
    return any(w[0].isupper() and k > 0 and w not in ("I", "I'm", "I'll") for k, w in enumerate(words))


def numbers_of(text: str) -> set[str]:
    return {n.replace(",", "").rstrip(".") for n in NUM.findall(text)}


# Dec 1 (best-shorts #7): the end of a Short must fit its story. New scripts (id >= 207 or "story_rules": "dec1") lose points; older ones only get a note (no score change).
_GENERIC_ANSWERS = {"yes", "no", "worth", "it", "agree", "disagree", "true", "false", "real", "fake", "fair", "unfair", "good", "bad", "smart", "dumb", "more", "less", "same", "other"}
_LEAD_ONLY = re.compile(r"(remember|know|think|listen|imagine|watch|look|ask yourself|keep in mind|never forget)\s*[:,-]\s*$", re.I)


def story_rules_new(s: dict) -> bool:
    try:
        return int(re.sub(r"\D", "", str(s.get("id", "0"))) or 0) >= 207 or s.get("story_rules") == "dec1"
    except ValueError:
        return False


def _words(text: str) -> set[str]:
    return {_stem(w) for w in re.findall(r"[a-z']+", text.lower()) if len(w) > 2}


def story_rules(s: dict) -> list[tuple[int, str]]:
    """(penalty if strict, message): cta_question fits the story, the loop line is not a bare 'remember:', the loop line's things are shown."""
    out: list[tuple[int, str]] = []
    story_txt = " ".join([s.get("title", ""), s.get("description", ""), s.get("name_card", ""), s.get("name_sub", ""), s.get("loop", "")]
                         + [sc.get("narration", "") for sc in s.get("scenes", [])] + [" ".join(str(x) for x in (sc.get("toon") or [])) for sc in s.get("scenes", [])])
    story = _words(story_txt)
    q = re.sub(r"[?!.]", "", s.get("cta_question", "") or "")
    q = re.sub(r"^.*?:\s*", "", q)                      # "Worth it: yes or no" -> "yes or no"
    opts = [o.strip() for o in re.split(r"\s+or\s+|/|,", q) if o.strip()]
    if len(opts) >= 2:
        for o in opts:
            keys = [w for w in re.findall(r"[a-z']+", o.lower()) if len(w) > 3 and w not in _GENERIC_ANSWERS and w not in ("would", "which", "pick", "your")]
            if keys and not any(_stem(k) in story or k in story for k in keys):
                out.append((5, f"cta_question option '{o}' is not in the story (nothing in the lines, title or description mentions it): ask about what the Short showed"))
                break
    loop = (s.get("loop") or "").strip()
    if loop and _LEAD_ONLY.search(loop):
        out.append((4, f"`loop` ends on a bare lead-in ('{loop[-22:]}') with no payoff: end it on a concrete image that runs into line 1"))
    if loop:
        last = " ".join(sc.get("narration", "") for sc in s.get("scenes", [])[-2:]) + " " + " ".join(str(sc.get("toon")) for sc in s.get("scenes", [])[-2:])
        shown = _words(last)
        miss = sorted({_stem(w) for w in re.findall(r"[a-z']+", loop.lower()) if _stem(w) in DRAW and _stem(w) not in shown and _stem(w) not in story - _words(loop)})
        if miss and not s.get("loop_visual"):
            out.append((3, f"`loop` names {', '.join(miss)} but no story scene shows it: add `loop_visual` or name something the Short showed"))
    return out


# ---- Dec 10 story-first rules (Sam: "my scripts are like everybody else's"; stayed median 58%, 1 share in 24 Shorts) ----
# Blocking for every script tagged "story_rules": "dec10" (the nightly run moves a failing one to needs_fix before rendering).
STORY_TAG = "dec10"
ANGLE_MIN = 40        # chars: one real sentence saying what this video shows that a typical money channel would not
FILLER_END = re.compile(
    r"(not bad for|pretty good for|not a bad|and the rest|that'?s how|just like that|who knew|talk about|go figure|"
    r"just getting started|all in a day|so yeah|makes you think|and that'?s|what a (ride|story|journey)|the end\b|"
    r"proof that|goes to show|you never know|anything is possible)", re.I)
# Generic money-channel templates, banned in hook AND title (Sam, Dec 10): "From X to $Y", "How X makes money" ...
BANNED_TEMPLATES = [
    (re.compile(r"^\s*from\b[^.:?!]{1,60}\bto\b", re.I), "'From X to Y'"),
    (re.compile(r"\bhow\b[^.?!]{0,40}\b(makes?|made|earns?|earned)\b[^.?!]{0,20}\b(money|millions?|billions?|cash)\b", re.I), "'How X makes money'"),
    (re.compile(r"\b(is|are)\s+worth\s+(\$|\d|about|over|around|more)", re.I), "'X is worth $Y'"),
    (re.compile(r"\bnet\s+worth\b", re.I), "'X's net worth'"),
    (re.compile(r"did you know|here'?s why|this is how|^\s*meet\b|you won'?t believe|the (untold )?story of\b", re.I), "'Did you know / Here's why / This is how / Meet X'"),
    (re.compile(r"rags[- ]to[- ]riches|from (nothing|zero|rags|broke)|humble (start|beginnings?)|started (with )?(from )?nothing|from (a |an )?(poor|broke)", re.I), "rags-to-riches opening"),
]
LOOP_MARK = re.compile(
    r"\b(but|yet|without|nobody|no one|never|didn'?t|wasn'?t|isn'?t|aren'?t|couldn'?t|can'?t|won'?t|hid|hidden|hide|secret|secretly|rival|"
    r"only|still|instead|even|despite|not|less|nothing|except|until)\b", re.I)
KEY_STOP = set("""that this with from have were they them what when where which will just then than about into over more your yours
you'?re every each some their there here after before again while also only very been being would could should does done made make
like back down away still even much most many such than because the and for are was not you his her but our its has had how why who can may now new one two""".split())
MULT = {"thousand": 1e3, "k": 1e3, "million": 1e6, "m": 1e6, "billion": 1e9, "b": 1e9, "trillion": 1e12}
NUM_UNIT = re.compile(r"\$?(\d[\d,]*(?:\.\d+)?)\s*(thousand|million|billion|trillion|[kmb]\b)?", re.I)


def story_tagged(s: dict) -> bool:
    return s.get("story_rules") == STORY_TAG


def num_values(text: str) -> list[tuple[float, str]]:
    """(value with million/billion applied, raw digits) for every number in text."""
    out = []
    for m in NUM_UNIT.finditer(text):
        raw = m.group(1).replace(",", "")
        try:
            v = float(raw)
        except ValueError:
            continue
        out.append((v * MULT.get((m.group(2) or "").lower(), 1), raw))
    return out


def headline_number(title: str) -> float | None:
    """The title's answer number: the largest figure (years only count when there is nothing else)."""
    vals = [(v, r) for v, r in num_values(title)]
    nonyear = [v for v, r in vals if not (len(r) == 4 and 1900 <= float(r) <= 2100)]
    pool = nonyear or [v for v, _ in vals]
    return max(pool) if pool else None


def _key_words(text: str) -> set[str]:
    out = set()
    for w in re.findall(r"[a-z]+(?:'[a-z]+)?", text.lower()):
        w = re.sub(r"'s$", "", w)
        if len(w) >= 3 and w not in KEY_STOP:
            out.add(w[:-1] if w.endswith("s") and len(w) > 4 else w)
    return out


def story_problems(s: dict) -> list[str]:
    """Blocking story rules (WRITER_GUIDE section 2): angle, no template hook/title, open-loop hook that does not give away the title's
    number, <= 1 'Then', exactly one twist scene, an ending that loops back to line 1 (or is the twist), sentences <= 14 words, no filler ending."""
    out: list[str] = []
    sents = all_sentences(s)
    if not sents:
        return ["no narration"]
    first, last = sents[0][2], sents[-1][2]
    title = s.get("title", "")
    if len((s.get("angle") or "").strip()) < ANGLE_MIN:
        out.append(f"`angle` missing: one sentence (40+ chars) on what this video shows that a typical money channel's video on the subject would not")
    for rx, label in BANNED_TEMPLATES:
        if rx.search(first):
            out.append(f"hook uses the banned template {label}: {first[:60]}")
        if rx.search(title):
            out.append(f"title uses the banned template {label}: {title[:60]}")
    # hook = open loop: a question or a contradiction, and it must not hand over the title's answer number
    if "?" not in first and not LOOP_MARK.search(first):
        out.append(f"hook opens no loop (needs a question or a contradiction: but/yet/without/never/hid/secretly ...): {first[:60]}")
    if re.match(r"\s*(what if|what makes|have you ever|imagine)\b", first, re.I):
        out.append(f"hook starts with a quiz template (What if / What makes / Have you ever / Imagine): state the contradiction instead: {first[:60]}")
    head = headline_number(title)
    if head is not None:
        for v, raw in num_values(first):
            if abs(v - head) < 1e-9 * max(1, head):
                out.append(f"hook already says the title's number ({raw}): keep it for the payoff")
                break
    names = {w for w in re.findall(r"[a-z]+", " ".join([s.get("name_card", "") or "", s.get("company", "") or ""]).lower()) if len(w) > 2 and w not in ("you", "the", "are", "made", "plan")}
    head8 = re.findall(r"[A-Za-z0-9$][\w'.,$%-]*", first)[:8]
    first4 = {re.sub(r"'s$", "", w.lower().strip(".,")) for w in head8[:4]}
    if names & first4 and any(re.search(r"\d", w) for w in head8):
        out.append(f"hook opens with the subject's name + a number (the generic fact-list opening): {first[:60]}")
    thens = [t for _, _, t, _ in sents if re.match(r"\s*then\b", t, re.I)]
    if len(thens) > 1:
        out.append(f"{len(thens)} sentences start with 'Then' (max 1): vary the connective")
    tw = [i for i, sc in enumerate(s.get("scenes", [])) if sc.get("twist") is True]
    if len(tw) != 1:
        out.append(f"{len(tw)} scenes marked \"twist\": true (need exactly 1: the most surprising fact)")
    elif tw[0] == 0 and len(s.get("scenes", [])) > 1:
        out.append("the twist scene is the first scene: open the loop first, pay it off later")
    twist_end = bool(tw) and tw[0] == len(s.get("scenes", [])) - 1
    if not twist_end and not (_key_words(first) & _key_words(last)):
        out.append(f"ending shares no key word with line 1 and is not the twist: loop back ('{first[:30]}' ... '{last[:40]}')")
    longs = [t for _, _, t, _ in sents if wc(t) > LINE_MAX]
    if longs:
        out.append(f"{len(longs)} sentence(s) over {LINE_MAX} words, e.g. {longs[0][:60]}")
    if FILLER_END.search(last):
        out.append(f"filler ending: {last[:60]}")
    return out


def check(s: dict) -> tuple[int, list[str]]:
    issues: list[str] = []
    pen = 0
    sents = all_sentences(s)
    if not sents:
        return 0, ["no narration"]
    first = sents[0][2]
    fw = wc(first)
    if fw > HOOK_MAX:
        pen += min(25, 5 + 4 * (fw - HOOK_MAX))
        issues.append(f"hook is {fw} words (max {HOOK_MAX}): {first[:70]}")
    if BANNED_OPENERS.search(first):
        pen += 25
        issues.append(f"banned opener: {first[:60]}")
    if "?" in first and not NUM.search(first) and not story_tagged(s):   # dec10: a question is an open loop
        pen += 6
        issues.append("opening question has no number in it")
    # open loop: line 2 turns or asks (or the hook itself asks)
    if len(sents) > 1 and not TURN_START.search(sents[1][2]) and "?" not in sents[1][2] and "?" not in first:
        pen += 8
        issues.append(f"line 2 opens no gap (start it with But/Now/Then or ask): {sents[1][2][:60]}")
    longs = [t for _, _, t, _ in sents if wc(t) > LINE_MAX]
    if longs:
        pen += min(15, 5 * len(longs))
        issues.append(f"{len(longs)} line(s) over {LINE_MAX} words, e.g. {longs[0][:70]}")
    run, runs = 0, 0
    for _, _, t, _ in sents:
        run = run + 1 if wc(t) <= FRAG_MAX else 0
        if run == 2:
            runs += 1
    if runs:
        pen += min(15, 6 * runs)
        issues.append(f"{runs} run(s) of tiny fragments (2+ lines of {FRAG_MAX} words or fewer in a row)")
    dull = [t for _, _, t, d in sents
            if not (t.endswith("?") and wc(t) <= 6)      # "Still not enough?" is a turn line, not a picture
            and (not drawable(t, d) or (ABSTRACT_ONLY.search(t) and not NUM.search(t) and not d.get("things")))]
    if dull:
        pen += min(18, 6 * len(dull))
        issues.append(f"{len(dull)} abstract line(s) with nothing to draw, e.g. {dull[0][:70]}")
    loop = (s.get("loop") or "").strip()
    if not loop:
        pen += 15
        issues.append("no `loop` line")
    elif not re.search(r"[:,-]\s*$", loop):
        pen += 6
        issues.append("`loop` should end on a lead-in (colon or comma) that runs into line 1")
    ai = [m.group(0) for _, _, t, _ in sents for m in AI_FINGERPRINT.finditer(t)]
    if ai:
        pen += min(15, 5 * len(ai))
        issues.append(f"stock AI phrasing (say it in plain words of your own): {', '.join(sorted(set(a.lower() for a in ai)))}")
    secs = sum(wc(t) for _, _, t, _ in sents) / WPS
    if secs >= 36 or s.get("length_test") == "long":
        gap, gaps, t0 = 0.0, 0, True
        for _, _, t, _ in sents:
            if not t0 and (TURN_START.search(t) or t.endswith("?")):
                gap = 0.0
            else:
                gap += wc(t) / WPS
            t0 = False
            if gap > BRIDGE_GAP:
                gaps += 1
                gap = 0.0
        if gaps:
            pen += min(12, 4 * gaps)
            issues.append(f"long Short: {gaps} stretch(es) of {BRIDGE_GAP:.0f}+ s with no bridge (start a line with But/Then/Now/So or ask 'Still not enough?')")
    from .comment_q import choices, strict, takes_side
    if strict(s):   # Dec 1 COMMENTS: end on a two-answer question that is spoken, and the channel's comment picks a side
        ch = choices(s.get("cta_question", ""))
        if not ch:
            pen += 8
            issues.append("end question has no two easy answers (cta_question 'A or B?')")
        elif ch[0] != "yes" and not all(w.lower() in (s.get("cta") or "").lower() for w in ch):
            pen += 5
            issues.append("end question is not spoken (cta must say both answers)")
        if not takes_side(s.get("first_comment") or "", ch):
            pen += 4
            issues.append("first_comment does not pick a side ('X for me: fact. X or Y?')")
    title = s.get("title", "")
    if len(title.split()) > TITLE_WORDS:
        pen += 4
        issues.append(f"title is {len(title.split())} words: the frame-0 hook fits {TITLE_WORDS - 1} or fewer in 2 big lines")
    if len(title) > TITLE_MAX:
        pen += 8
        issues.append(f"title is {len(title)} chars (max {TITLE_MAX})")
    strict_story = story_rules_new(s)
    for sp, msg in story_rules(s):   # old scripts: a note only (score unchanged), new ones: a penalty
        if strict_story:
            pen += sp
            issues.append(msg)
        else:
            issues.append("note (old script, no penalty): " + msg)
    if story_tagged(s):    # Dec 10: blocking story-first rules (any problem pushes the score under the 75 bar)
        sp = story_problems(s)
        if sp:
            pen += 30
            issues += [f"STORY RULE: {m}" for m in sp]
    said = numbers_of(" ".join(t for _, _, t, _ in sents) + " " + loop)
    src = " ".join(f"{x.get('title', '')} {x.get('url', '')}" for x in s.get("sources", []))
    known = numbers_of(" ".join([s.get("description", ""), title, src, json.dumps(s.get("notes", ""))]))
    stray = sorted(n for n in said - known if n not in {"1", "2", "3", "4", "5"})
    if stray:
        pen += min(15, 5 * len(stray))
        issues.append(f"numbers said but not in description/sources: {', '.join(stray)}")
    return max(0, 100 - pen), issues


def main(argv: list[str]) -> int:
    mn = None
    args = []
    it = iter(argv)
    for a in it:
        if a == "--min":
            mn = int(next(it))
        elif not a.startswith("--"):
            args.append(a)
    bar = mn if mn is not None else SCORE_BAR
    paths = [Path(a) for a in args] or sorted((ROOT / "content" / "scripts").glob("*.json"))
    rows = []
    for p in paths:
        s = json.loads(p.read_text(encoding="utf-8"))
        if args or "--all" in argv or s.get("status") in ("ready", "needs_fix"):
            rows.append((*check(s), p.stem))
    if "--story" in argv:   # audit: which scripts break the Dec 10 story rules (tagged or not)
        bad = 0
        for p in paths:
            s = json.loads(p.read_text(encoding="utf-8"))
            if args or s.get("status") in ("ready", "needs_fix"):
                probs = story_problems(s)
                bad += bool(probs)
                print(f"{'FAIL' if probs else 'ok  '} {p.stem}{' [dec10]' if story_tagged(s) else ''}")
                for m in probs:
                    print(f"        - {m}")
        print(f"[story] {bad} script(s) break the story rules")
        return 1 if any(story_tagged(json.loads(p.read_text(encoding='utf-8'))) and story_problems(json.loads(p.read_text(encoding='utf-8'))) for p in paths) else 0
    low = 0
    for sc, issues, name in sorted(rows, key=lambda r: r[0]):
        low += sc < bar
        print(f"{'LOW ' if sc < bar else 'ok  '}{sc:3d} {name}")
        for i in issues:
            print(f"        - {i}")
    print(f"[script_check] {len(rows)} checked, {low} under {bar}")
    return 1 if (mn is not None and low) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
