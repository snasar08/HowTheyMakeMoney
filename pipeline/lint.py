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


def lint_hands(s: dict) -> list[str]:
    """hands format (Dec 3, style 4): a brand block, a step + hands tag on EVERY sentence, and every number on a card must appear verbatim in the script's own text (sources / narration)."""
    if s.get("format") != "hands":
        return []
    err = []
    b = s.get("brand")
    if not isinstance(b, dict) or not str(b.get("name") or "").strip():
        err.append('hands format needs a top-level "brand": {"name", "colors": ["#hex", ...], "props": [...], "wall_text": [...], "hq": "<place kind>"}')
    else:
        cols = [c for c in (b.get("colors") or []) if re.fullmatch(r"#[0-9a-fA-F]{6}", str(c))]
        if not cols:
            err.append("hands brand block needs colors: at least one #rrggbb")
        if not str(b.get("hq") or "").strip():
            err.append('hands brand block needs "hq" (the place kind: bank, shop, cafe, cinema, studio, lab ...)')
    cited = re.split(r"Our math", s.get("description") or "")[0]   # only what the sources say; derived "Our math" figures and made-up examples stay in the narration
    flat = cited.replace(",", "")
    for i, sc in enumerate(s.get("scenes", [])):
        from . import tts as _tts
        sents = [x for x, _q, bq in _tts.sentences(_tts.speakable(sc.get("narration", ""))) if not bq] or [sc.get("narration", "")]
        tl = sc.get("toon") or []
        if len(tl) != len(sents):          # Dec 8 (tea 228: 8 tags on 5 lines made the planner read the first five and show a box for "pour milk"): ONE tag per sentence, in order
            err.append(f"scene {i + 1}: {len(tl)} toon tags for {len(sents)} sentence(s): the planner pairs them in order, so write exactly one {{step, hands}} per sentence")
        for j, t in enumerate(tl):
            w = f"scene {i + 1} sentence {j + 1}"
            if int(re.sub(r"\D", "", str(s.get("id") or "0")) or 0) >= 228 and isinstance(t, dict) and j < len(sents) and str(t.get("hands") or "").strip():      # scripts 224-227 predate this rule (their tags are re-checked when they are next touched)
                from . import hands as _h
                if not _h.object_named(t.get("hands"), sents[j]):      # Dec 8: an insert shows the object its OWN line names
                    err.append(f"{w}: the hands object {t.get('hands')!r} is not named in the line {sents[j]!r}: every insert shows what its own line says")
            if not isinstance(t, dict) or not str(t.get("step") or "").strip() or not str(t.get("hands") or "").strip():
                err.append(f"{w}: hands format needs both a step verb and a hands object (e.g. \"step\": \"tap\", \"hands\": \"card\")")
                continue
            from . import hands as _hands
            miss = _hands.hands_missing(t.get("step"), t.get("hands"))
            if miss:
                err.append(f"{w}: MISSING PART (no generic stand-in is drawn): {miss}")
            num = re.search(r"\d[\d.,]*", str((t.get("card") or {}).get("text") or ""))
            if num and not re.search(r"(?<![\d])" + re.escape(num.group(0).strip(".,").replace(",", "")) + r"(?![\d])", flat):
                err.append(f"{w}: card number {t['card']['text']!r} is not in the script's cited source text (the part of the description before 'Our math'): drop it")
    if int(re.sub(r"\D", "", str(s.get("id") or "0")) or 0) >= 232:      # Dec 12 (H23, paperplane226 / grilledcheese227: 7-8 tagged sentences of ONE object = 28-30 shots, 15 repeated pictures the planner cannot cure: a reel only has so many distinct pictures of one object)
        steps = [str(t.get("step") or "").strip().lower() for sc in s.get("scenes", []) for t in (sc.get("toon") or []) if isinstance(t, dict)]
        if len(steps) > HANDS_MAX_LINES:
            err.append(f"hands reel has {len(steps)} tagged sentences (max {HANDS_MAX_LINES}): every sentence is 3-4 shots, and a reel about ONE object has only so many distinct pictures; cut lines or split the topic")
        for st, cap in HANDS_STEP_CAP.items():
            if steps.count(st) > cap:
                err.append(f"hands reel has {steps.count(st)} sentences with step {st!r} (max {cap}): the same act over and over repeats its pictures (a throw is one wind-up + wides of the same flight)")
    return err


HANDS_MAX_LINES = 6
HANDS_STEP_CAP = {"throw": 2, "fold": 3, "cook": 3}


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


def lint_build(s: dict) -> list[str]:
    """build format (Dec 3): nobody idles (every toon direction has an add or an act), opens outside, ends 'you've built'."""
    if s.get("format") != "build":
        return []
    err, scenes = [], s.get("scenes", [])
    for i, sc in enumerate(scenes):
        dirs = sc.get("toon") or []
        if not dirs:
            err.append(f"build scene {i + 1} has no toon direction")
        for j, t in enumerate(dirs):
            if not t.get("add") and not t.get("act"):
                err.append(f"build scene {i + 1} direction {j + 1} is idle: give it an add or an act")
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
            from .room_kits import LIVE_MOVING_ACTS
            if t.get("act") and t.get("act") != "none" and t["act"] not in LIVE_MOVING_ACTS:
                err.append(f"live scene {i + 1} direction {j + 1}: act {t['act']!r} is a stand / emote, use a moving act ({', '.join(LIVE_MOVING_ACTS[:8])} ...)")
    from . import room_kits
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
    return err


def lint(s: dict) -> tuple[list[str], list[str]]:
    err, warn = [], []
    scenes = s.get("scenes", [])
    narr = re.sub(r"(?<![A-Za-z])B:\s*", "", " ".join(sc.get("narration", "") for sc in scenes))
    spoken = narr + " " + s.get("loop", "") + " Comment which brand we should do next, and subscribe."
    first = scenes[0]["narration"] if scenes else ""
    if s.get("format") not in ("how", "whatif", "careers", "famous", "story", "pov", "build", "live", "hands"):
        err.append(f"format must be how / whatif / careers / famous / story / pov / build / live / hands (got {s.get('format')!r})")
    err += lint_pov(s)
    err += lint_hands(s)
    err += lint_build(s)
    err += lint_live(s)
    if s.get("visual_style", "charts3d") not in ("charts3d", "lowpoly", "editorial"):
        err.append(f"visual_style must be charts3d, lowpoly or editorial (got {s.get('visual_style')!r})")
    if s.get("visual_style") == "lowpoly" and s.get("status") == "ready" and not LOWPOLY_LIVE:
        err.append("low-poly style isn't approved for the daily pipeline yet (Sam)")
    story = s.get("format") == "story"   # Nov 15: "You're X..." stories, one beat per sentence, up to ~65 s
    if not (5 <= len(scenes) <= (9 if story else 6)):
        err.append(f"{len(scenes)} scenes (want 5–{9 if story else 6})")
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
    if not LEN_MIN <= est <= (70 if story else LEN_MAX):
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
