"""YouTube description + tags for every upload (Shorts and long-form films), built from the script / film json.

One place, used by pipeline/yt_upload.py (Data API), pipeline/publish.py (Buffer fallback + release notes) and
pipeline/films.py. Titles are NOT touched here. Nothing is invented: every sentence in a description is a sentence the
script already has (narration, cta question, writer's own notes paragraphs); the code only orders, trims and labels.

Shorts description:  keyword-first hook (first ~100 chars show in search) / "In this Short" lines (2-4, from the
  narration) / the question / writer's notes (facts, "Our math:", made-up-plan disclosure, Not financial advice) /
  Sources (cited links) / Photos credits / AI line / subscribe line / 3-5 hashtags (#shorts first).
Film description:    logline with keywords / story / CHAPTERS (from the beat timings: first 0:00, at least 3, each
  at least 10 s) / the lesson (closing card) / AI line / subscribe line / hashtags.
Tags: subject, the script's own tags, names the video really mentions, format tags, broad tags; deduped; at most
  TAG_BUDGET characters (YouTube's cap is 500 for all tags together, a tag with a space counts 2 extra for its quotes).

Optional json fields (writers never have to set them): "keywords": [..] extra tags first; film "chapters":
  [{"beat": 11, "title": "..."}] replaces the automatic chapters.

  python -m pipeline.metadata show 118            a Short (script id or file)
  python -m pipeline.metadata show 101 --film     a film (content/films2d/101-*.json)
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "content" / "scripts"
FILMS = ROOT / "content" / "films2d"

CHANNEL = "@HowTheyMakeMoneyDaily"          # the channel's own handle (already in pipeline/films.py before)
BRAND_TAG = "howtheymakemoney"
DESC_MAX = 4900                              # YouTube: 5000 bytes
TAG_BUDGET = 480                             # YouTube: 500 characters for all tags together
MIN_CHAPTER = 10                             # seconds (YouTube)
SUBSCRIBE = f"Subscribe for more short money stories every day: {CHANNEL}"
FILM_SUBSCRIBE = (f"A new silent story every Monday, Wednesday and Friday. Subscribe so you don't miss the next one.\n"
                  f"Short money stories every day: {CHANNEL}")


def synthetic(doc: dict) -> bool:
    """containsSyntheticMedia for the upload AND the AI line in the description: one rule, so they never disagree.
    Every Short has an AI voice and animated images, every film has computer-made music: always true today."""
    return True


AI_SHORT = "Made with AI: the voice and the animation are computer-made. Facts come from the sources listed."
AI_FILM = "Made with AI help: the animation and the music are computer-made."


# ------------------------------------------------------------------ text helpers
def clean(t: str) -> str:
    return str(t).replace("<", "").replace(">", "")


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", (text or "").strip()) if s.strip()]


def norm_numbers(text: str) -> set[str]:
    """Numbers in a text, normalised ('1,000' -> '1000', '4.7' stays, trailing dots dropped)."""
    out = set()
    for m in re.findall(r"\d[\d,]*(?:\.\d+)?", text or ""):
        out.add(m.replace(",", ""))
    return out


def _hashtag(s: str) -> str:
    return "".join(ch for ch in s.lower() if ch.isalnum())


def _fit(parts: list[str], flex: int | None = None) -> str:
    """Join blocks with blank lines; if over DESC_MAX bytes shorten block `flex` (the notes) first."""
    def build(ps):
        return "\n\n".join(p for p in ps if p)
    text = build(parts)
    if len(text.encode("utf-8")) <= DESC_MAX:
        return text
    if flex is not None and parts[flex]:
        for s in range(len(sentences(parts[flex])) - 1, 0, -1):
            parts = parts[:flex] + [" ".join(sentences(parts[flex])[:s])] + parts[flex + 1:]
            text = build(parts)
            if len(text.encode("utf-8")) <= DESC_MAX:
                return text
        parts = parts[:flex] + [""] + parts[flex + 1:]
        text = build(parts)
    while len(text.encode("utf-8")) > DESC_MAX:
        text = text[:-50]
    return text


# ------------------------------------------------------------------ subject, names, tags
GENERIC_TAGS = {"shorts", "famous", "story", "business", "money", "what if", "how they make money",
                "how companies make money", "business explained", "careers", "master plan", "net worth"}
STOP = {w.lower() for w in (
    "The A An And But So Then It Its He She They We You Your I In On At If What Why How When Now Next This That "
    "These Those There Here For From With Without By Of To As Is Are Was Were Be Not No Yes One Two Three Every Each "
    "Most Some Many More Still Just Even Also Only Today Tonight Yesterday Tomorrow After Before While Because Say "
    "Imagine Picture Let Maybe First Second Third Last Meanwhile Suddenly Finally Eventually Otherwise Instead "
    "Monday Tuesday Wednesday Thursday Friday Saturday Sunday January February March April May June July August "
    "September October November December Dollars Million Billion Trillion Percent").split()}


def _texts(doc: dict) -> list[str]:
    return [s.get("narration", "") for s in doc.get("scenes", [])]


def subject(doc: dict) -> str:
    """The thing the video is about: the person (famous / story / plan) else the company or topic."""
    fmt = doc.get("format")
    nc = (doc.get("name_card") or "").strip()
    if nc and fmt in ("famous", "story") and not nc.lower().startswith(("pov", "you ")):
        return nc
    return (doc.get("company") or nc or "").strip()


def names(doc: dict, limit: int = 6) -> list[str]:
    """Proper names the video really talks about: named on a person card, or capitalised in the voice text at least
    twice and never seen lower-case. Never from the title alone (title case would make every word a name)."""
    text = " ".join(_texts(doc))
    lower_words = {w for w in re.findall(r"\b[a-z][a-z'\-]+\b", text)}
    cnt: dict[str, int] = {}
    for m in re.finditer(r"\b[A-Z][A-Za-z&.\-]+(?:\s+[A-Z][A-Za-z&.\-]+)*(?:'s)?", text):
        before = text[: m.start()].rstrip()
        if not before or before[-1] in '.!?:"':  # sentence start: any word is capitalised there
            continue
        n = re.sub(r"'s$", "", m.group(0)).strip(" .-")
        if len(n) < 3 or len(n) > 30:
            continue
        words = n.split()
        if all(w.lower() in STOP for w in words):
            continue
        while words and words[0].lower() in STOP:
            words = words[1:]
        n = " ".join(words)
        if len(n) < 3 or (len(words) == 1 and n.lower() in lower_words):
            continue
        cnt[n] = cnt.get(n, 0) + 1
    out = [n for n, c in sorted(cnt.items(), key=lambda kv: -kv[1]) if c >= 2]
    for sc in doc.get("scenes", []):
        for p in sc.get("visual", {}).get("people", []) or []:
            if p.get("name"):
                out.append(p["name"])
    return out[: limit + 3]


FORMAT_TAGS = {
    "how": ["how companies make money", "how they make money", "business explained"],
    "famous": ["how they make money", "money facts", "famous people money"],
    "story": ["business story", "how they make money", "money story"],
    "whatif": ["what if", "money facts", "hypothetical"],
    "careers": ["careers", "salary", "how much do they make"],
    "pov": ["money explained", "how money works", "pov"],
}


def tag_list(doc: dict, kind: str = "short") -> list[str]:
    subj = subject(doc)
    cand: list[str] = []
    cand += [str(k) for k in doc.get("keywords", [])]
    if kind == "short":
        cand += [subj]
        cand += ["shorts"]
        cand += [str(t) for t in doc.get("tags", [])]
        cand += names(doc)
        fmt = doc.get("format")
        if fmt == "story" and doc.get("story_mode") == "plan":
            fmt_tags = FORMAT_TAGS["whatif"]
        else:
            fmt_tags = FORMAT_TAGS.get(fmt, FORMAT_TAGS["how"])
        cand += fmt_tags
        cand += ["money", "animation", "youtube shorts"]
    else:
        cand += [str(t) for t in doc.get("tags", [])]
        cand += ["animated short film", "short film", "silent film", "animation", "money", "how they make money"]
    out, seen, used = [], set(), 0
    for t in cand:
        t = re.sub(r"\s+", " ", clean(t).replace(",", " ")).strip()
        key = re.sub(r"[^a-z0-9]", "", t.lower())
        if not t or key in seen or len(t) > 60:
            continue
        cost = len(t) + (2 if " " in t else 0) + 1
        if used + cost > TAG_BUDGET:
            continue  # a later, shorter tag may still fit
        seen.add(key)
        out.append(t)
        used += cost
    return out


def hashtags(doc: dict, kind: str = "short") -> list[str]:
    tags = [_hashtag(t) for t in doc.get("tags", []) if len(str(t).split()) <= 2]
    tags = [t for t in tags if t]
    subj = _hashtag(subject(doc))
    topic = [t for t in tags if t != subj and t not in ("shorts", "famous", "story", "business", "money")]
    if kind == "short":
        pick = ["shorts", subj] + topic[:1]
        fmt = doc.get("format")
        pick.append({"whatif": "whatif", "careers": "careers"}.get(fmt, "money"))
        pick.append(BRAND_TAG)
    else:
        pick = ["animation", "shortfilm"] + topic[:1] + ["money"]
    out = []
    for p in pick:
        if p and p not in out:
            out.append(p)
    return ["#" + p for p in out[:5]]


# ------------------------------------------------------------------ Shorts
def _credits(doc: dict) -> list[str]:
    try:  # free-license photos of real people need their credit line (pipeline/photos.py)
        from .photos import credits
        return credits(doc)
    except Exception:
        return []


def hook_line(doc: dict) -> str:
    subj = subject(doc)
    ss = sentences((doc.get("scenes") or [{}])[0].get("narration", "")) or [doc.get("title", "")]
    hook = ss[0]
    if len(hook) < 60 and len(ss) > 1:
        hook += " " + ss[1]
    hook = hook[:170]
    low = hook[:100].lower()
    probe = subj.lower()
    last = probe.split()[-1] if probe.split() else probe
    if probe and probe not in low and not (len(probe.split()) > 1 and len(last) >= 4 and last in low):
        hook = f"{subj}: {hook}"
    return hook


def cover_lines(doc: dict, hook: str, n: int = 4) -> list[str]:
    """2-4 short lines on what the video covers: one narration sentence per scene, spread over the video."""
    scenes = doc.get("scenes", [])
    picks = []
    for sc in scenes[1:]:
        ok = [s for s in sentences(sc.get("narration", "")) if 25 <= len(s) <= 130 and s not in hook and s not in picks]
        if ok:
            picks.append(max(ok, key=len))
    if len(picks) > n:
        idx = sorted({round(i * (len(picks) - 1) / (n - 1)) for i in range(n)})
        picks = [picks[i] for i in idx]
    return picks[:n]


def notes_blocks(doc: dict) -> list[str]:
    """The writer's own paragraphs worth keeping: facts, 'Our math:', made-up plan notice, Not financial advice.
    Dropped: the first line (the hook is rebuilt), the Sources list (titles only below), the hashtag line."""
    paras = [p.strip() for p in re.split(r"\n\s*\n", doc.get("description", "")) if p.strip()]
    out = []
    for p in paras[1:]:
        if p.lower().startswith("sources:"):
            continue
        if all(w.startswith("#") for w in p.split()):
            continue
        out.append(clean(p))
    return out


def sources_line(doc: dict) -> str:
    """Sources as cited links (Sam, Dec 10: keep the citations people can check), one per line, max 6."""
    rows = []
    for s in doc.get("sources", []) or []:
        if isinstance(s, dict):
            title, url = s.get("title") or "", s.get("url") or ""
        else:
            m = re.search(r"https?://\S+", str(s))
            url = m.group(0) if m else ""
            title = str(s)
        title = clean(re.sub(r"https?://\S+", "", title)).strip(" :-")
        row = f"- {title[:110]}: {url}" if title and url else (f"- {title[:110]}" if title else (f"- {url}" if url else ""))
        if row and row not in rows:
            rows.append(row)
    return ("Sources:\n" + "\n".join(rows[:6])) if rows else ""


def short_description(doc: dict) -> str:
    hook = hook_line(doc)
    lines = cover_lines(doc, hook)
    cover = ("In this Short:\n" + "\n".join("- " + s for s in lines)) if lines else ""
    q = (doc.get("cta") or doc.get("cta_question") or "").strip()
    notes = "\n\n".join(notes_blocks(doc))
    cr = [c for c in _credits(doc) if c not in notes]
    photos = ("Photos: " + "; ".join(cr)) if cr else ""
    ai = AI_SHORT if synthetic(doc) else ""
    parts = [clean(hook), cover, clean(q), notes, sources_line(doc), clean(photos), ai, SUBSCRIBE,
             " ".join(hashtags(doc))]
    return _fit(parts, flex=3)


# ------------------------------------------------------------------ Films
def _fmt_time(t: float) -> str:
    t = int(t)
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def _say_text(b: dict) -> str:
    say = b.get("say")
    if isinstance(say, str):
        return say
    if isinstance(say, list):
        for x in say:  # the first line of the beat names it
            t = str(x.get("t", "")) if isinstance(x, dict) else str(x)
            if t.strip():
                return t
    return ""


def _day_no(b: dict):
    m = re.search(r"\d+", str(b.get("day") or ""))
    return int(m.group(0)) if m else None


def _label(text: str) -> str:
    t = re.sub(r"\s+", " ", clean(text)).strip().rstrip(".!")
    if not t:
        return ""
    if t.isupper() or t.islower():
        t = t.lower()
    t = t[0].upper() + t[1:]
    return t[:50]


def chapters(film: dict) -> list[tuple[float, str]]:
    """[(seconds, title)] from the beat timings. Valid for YouTube or [] (first 0:00, 3 or more, each 10 s or more)."""
    beats = film.get("beats", [])
    if not beats:
        return []
    starts, t = [], 0.0
    for b in beats:
        starts.append(t)
        t += float(b.get("s", 0))
    total = t
    if total < 3 * MIN_CHAPTER:
        return []
    custom = film.get("chapters")
    if custom:
        cand = sorted({int(c["beat"]): c.get("title", "") for c in custom if "beat" in c}.items())
        cand = [(i, ttl) for i, ttl in cand if 0 <= i < len(beats)]
        idxs = [0] + [i for i, _ in cand if i != 0]
    else:
        idxs, quiet, prev_day = [0], 0, _day_no(beats[0])
        for i, b in enumerate(beats):
            if i == 0:
                continue
            d = _day_no(b)
            reset = d is not None and prev_day is not None and d < prev_day
            if d is not None:
                prev_day = d
            music = b.get("music") in ("tick", "pulse96", "finale")
            talk = bool(_say_text(b).strip())
            after_montage = talk and quiet >= 5
            quiet = 0 if talk else quiet + 1
            if reset or music or after_montage:
                idxs.append(i)
    # enforce the 10 s rule: drop a boundary too close to the one before, and a last chapter that is too short
    kept = []
    for i in idxs:
        if not kept or starts[i] - starts[kept[-1]] >= MIN_CHAPTER:
            kept.append(i)
    while len(kept) > 1 and total - starts[kept[-1]] < MIN_CHAPTER:
        kept.pop()
    if len(kept) < 3:  # too few natural marks: cut into equal parts at beat boundaries
        want = max(3, min(5, int(total // 30)))
        kept = [0]
        for k in range(1, want):
            target = total * k / want
            j = min(range(len(starts)), key=lambda x: abs(starts[x] - target))
            if starts[j] - starts[kept[-1]] >= MIN_CHAPTER and total - starts[j] >= MIN_CHAPTER:
                kept.append(j)
    if len(kept) < 3:
        return []
    custom_titles = dict(cand) if custom else {}
    out = []
    for n, i in enumerate(kept):
        end = kept[n + 1] if n + 1 < len(kept) else len(beats)
        ttl = _label(custom_titles.get(i, ""))
        if not ttl:
            for b in beats[i:end]:
                ttl = _label(_say_text(b))
                if ttl:
                    break
        if not ttl:
            for b in beats[i:end]:
                ttl = _label((b.get("card") or {}).get("big", ""))
                if ttl:
                    break
        if not ttl:
            d = _day_no(beats[i])
            ttl = f"Day {d}" if d else f"Part {n + 1}"
        out.append((0.0 if n == 0 else starts[i], ttl))
    return out


def lesson(film: dict) -> str:
    for b in reversed(film.get("beats", [])):
        c = b.get("card")
        if c:
            ls = [clean(str(c.get(k, ""))).strip() for k in ("line", "cmd")]
            return " ".join(x for x in ls if x)
    return ""


def film_logline(film: dict) -> str:
    title = clean(film.get("title", "")).strip()
    head = title.split(":")[0].strip() or title
    kw = [str(t) for t in film.get("tags", [])
          if str(t).lower() not in ("animated short film", "2d animation", "silent film", "how they make money", "short film")]
    kw = kw[:3]
    about = (", ".join(kw[:-1]) + " and " + kw[-1]) if len(kw) > 1 else (kw[0] if kw else "money")
    return f"{head}: a silent animated short film about {about}."


def film_description(film: dict) -> str:
    story = clean(film.get("description", "")).strip()
    ch = chapters(film)
    ch_txt = ("Chapters:\n" + "\n".join(f"{_fmt_time(t)} {ttl}" for t, ttl in ch)) if ch else ""
    ls = lesson(film)
    parts = [film_logline(film), story, ch_txt, ("The lesson: " + ls) if ls else "",
             "No talking: the story is told with pictures, music and the words on screen.",
             AI_FILM if synthetic(film) else "", FILM_SUBSCRIBE, " ".join(hashtags(film, "film"))]
    return _fit(parts, flex=None)


# ------------------------------------------------------------------ one entry point
def description(doc: dict, kind: str = "short") -> str:
    return film_description(doc) if kind == "film" else short_description(doc)


def tags(doc: dict, kind: str = "short") -> list[str]:
    return tag_list(doc, kind)


def title(doc: dict) -> str:
    return clean(doc.get("title", ""))[:100]


# ------------------------------------------------------------------ dry tool
def _load(arg: str, film: bool) -> tuple[dict, str]:
    p = Path(arg)
    if p.suffix == ".json" and p.exists():
        d = json.loads(p.read_text(encoding="utf-8"))
        return d, "film" if "beats" in d else "short"
    folder, kind = (FILMS, "film") if film else (SCRIPTS, "short")
    found = sorted(folder.glob(f"{arg}-*.json")) or sorted(folder.glob(f"{arg}*.json"))
    if not found:
        raise SystemExit(f"no {kind} {arg}")
    return json.loads(found[0].read_text(encoding="utf-8")), kind


def main(argv: list[str]) -> int:
    if argv and argv[0] == "show" and len(argv) >= 2:
        doc, kind = _load(argv[1], "--film" in argv)
        desc, tg = description(doc, kind), tags(doc, kind)
        print(f"TITLE ({len(title(doc))}): {title(doc)}\n")
        print(f"DESCRIPTION ({len(desc)} chars, {len(desc.encode('utf-8'))} bytes):\n{desc}\n")
        print(f"TAGS ({len(tg)}, {sum(len(t) + (2 if ' ' in t else 0) + 1 for t in tg)} of 500): {', '.join(tg)}")
        return 0
    print(__doc__)
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
