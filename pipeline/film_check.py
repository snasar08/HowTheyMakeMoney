"""Script check for long-form films (Sam, Dec 10: "my scripts are like everybody else's").

A film is clicked on its story, and the generic silent "discipline film" (Day 1 -> Day 100 counter, red inner-critic words, a big white
"ONE COIN." turning-point card, a gentle win, a motivational poster ending) is the one story every channel already tells.
docs/FILM_GUIDE.md section 0 defines our own signature; this module blocks a film that falls back to the template.

  python -m pipeline.film_check FILE [FILE ...]      exit 1 when a film has problems (prints them)
  python -m pipeline.films check [FILE]              same, default = every film with status ready (films.yml runs this before rendering)

Blocking rules (problems(film, others) -> list[str]), applied to films with status ready (draft: warnings only via `python -m pipeline.film_check`):
  angle / reveal   non-empty "angle" (what this film shows that the typical self-improvement / money film does not) and "reveal" (the twist)
  reveal_beat      index of the beat where the twist lands; must be in the last 45 % of the running time (last third, a little lenient)
  day counter      at most ONE run of consecutive beats with a "day" label, covering at most 25 % of the beats (never the spine)
  inner critic     at most 3 red voice lines (say.red) and no more than 1 in 5 of all lines (never the main device)
  turning card     no "ONE X." / "TEN X." big card or line (the white turning-point word); no "just one X"
  poster ending    the end card has no motivational command ("... today.", "Never give up", "Believe", "Start now", "Keep going")
  title            not the "X: He Never Y. He Just Z." pattern, and the subtitle does not start like one of the last 6 films
  numbers          a digit in a line, card or description needs a "sources" entry (never invent statistics)
  distinct angle   angle / reveal not too close (word overlap) to the last 6 films
Films with ids in LEGACY_IDS (101, 102: written before the guide) may carry "legacy_template": true, which waives day counter, inner critic,
turning card, poster ending and reveal_beat only. They still need an angle, a reveal, a fresh title and sources for numbers.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

LEGACY_IDS = (101, 102)   # hard-coded on purpose: no new film may use the waiver
LAST_N = 6
MAX_DAY_SHARE = 0.25
MAX_RED_LINES = 3
MAX_RED_SHARE = 0.20
REVEAL_FROM = 0.55        # the reveal beat starts after this share of the running time
JACCARD_MAX = 0.40

BAD_TITLE = [
    re.compile(r"\b(he|she|they|you|i|we)\s+never\b.*\bjust\b", re.I),   # "He Never Spent Big. He Just Never Noticed."
    re.compile(r"\bnobody\s+is\s+waiting\b", re.I),
    re.compile(r"\b(day|days)\s+\d+\b", re.I),
]
TURN_CARD = re.compile(r"^\s*(just\s+|only\s+)?(one|two|ten|zero|1|10)\s+[a-z' ]{1,16}[.!]?\s*$", re.I)
POSTER = re.compile(r"\btoday\b|\btomorrow\b|never give up|\bbelieve\b|start now|keep going|you can do|\bdream\b|don'?t stop|one step", re.I)
STOP = set("a an the and or of to in on at is was were be been he she it his her they their them with for from that this as by but not no into out up down then than so very just one".split())


def film_no(fid: str) -> int | None:
    m = re.match(r"(\d+)", Path(str(fid)).name)
    return int(m.group(1)) if m else None


def _says(film: dict):
    for i, b in enumerate(film.get("beats", [])):
        s = b.get("say")
        if isinstance(s, str):
            yield i, {"t": s}
        else:
            for e in s or []:
                yield i, e


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]+", (text or "").lower()) if w not in STOP and len(w) > 2}


def jaccard(a: str, b: str) -> float:
    x, y = _words(a), _words(b)
    return len(x & y) / len(x | y) if x and y else 0.0


def day_runs(beats: list[dict]) -> list[list[int]]:
    runs: list[list[int]] = []
    for i, b in enumerate(beats):
        if b.get("day"):
            if runs and runs[-1][-1] == i - 1:
                runs[-1].append(i)
            else:
                runs.append([i])
    return runs


def subtitle(title: str) -> str:
    return title.split(":", 1)[1].strip() if ":" in title else ""


def problems(film: dict, others: list[dict] | None = None, fid: str = "") -> list[str]:
    """others = the films written before this one (any order); only the LAST_N with the highest ids are compared."""
    out: list[str] = []
    no = film_no(fid or film.get("id", ""))
    legacy = bool(film.get("legacy_template")) and no in LEGACY_IDS
    beats = film.get("beats", [])
    total = sum(b.get("s", 0) for b in beats) or 1.0

    angle, reveal = str(film.get("angle", "")).strip(), str(film.get("reveal", "")).strip()
    if len(angle) < 40:
        out.append("angle missing or too short (>= 40 chars: what this film shows that the typical self-improvement / money film does not)")
    if len(reveal) < 30:
        out.append("reveal missing or too short (>= 30 chars: the twist, in the last third)")

    if not legacy:
        rb = film.get("reveal_beat")
        if not isinstance(rb, int) or not 0 <= rb < len(beats):
            out.append("reveal_beat missing (index of the beat where the twist lands)")
        else:
            t0 = sum(b.get("s", 0) for b in beats[:rb])
            if t0 / total < REVEAL_FROM:
                out.append(f"reveal_beat {rb} starts at {t0 / total:.0%} of the film: the twist belongs in the last third (>= {REVEAL_FROM:.0%})")

        runs = day_runs(beats)
        if len(runs) > 1:
            out.append(f"{len(runs)} separate day-counter runs: at most ONE day-counter montage per film")
        share = sum(len(r) for r in runs) / max(1, len(beats))
        if share > MAX_DAY_SHARE:
            out.append(f"day labels on {share:.0%} of the beats (max {MAX_DAY_SHARE:.0%}): a day counter is never the spine")

        says = list(_says(film))
        red = [e for _, e in says if e.get("red")]
        if len(red) > MAX_RED_LINES or (says and len(red) / len(says) > MAX_RED_SHARE):
            out.append(f"{len(red)} red inner-critic lines of {len(says)} (max {MAX_RED_LINES} and {MAX_RED_SHARE:.0%}): not the main device")

        for i, e in says:
            if TURN_CARD.match(e.get("t", "")) and (e.get("white") or e.get("shatter") or e.get("size", 0) >= 60):
                out.append(f"beat {i}: \"{e['t']}\" is the 'ONE X.' turning-point card cliche")
        for i, b in enumerate(beats):
            c = b.get("card") or {}
            if TURN_CARD.match(str(c.get("big", ""))):
                out.append(f"beat {i}: card \"{c['big']}\" is the 'ONE X.' turning-point card cliche")
            for k in ("line", "cmd"):
                if c.get(k) and POSTER.search(str(c[k])):
                    out.append(f"beat {i}: card {k} \"{c[k]}\" is a motivational poster ending")

    title = str(film.get("title", ""))
    for rx in BAD_TITLE:
        if rx.search(title):
            out.append(f"title \"{title}\" matches the banned pattern {rx.pattern}")
    prior = sorted((o for o in (others or []) if o is not film), key=lambda o: film_no(o.get("id", "")) or 0)
    if no is not None:
        prior = [o for o in prior if (film_no(o.get("id", "")) or 0) < no]
    prior = prior[-LAST_N:]
    sub = subtitle(title).lower().split()[:2]
    for o in prior:
        if sub and subtitle(str(o.get("title", ""))).lower().split()[:2] == sub:
            out.append(f"subtitle starts like {o.get('id')} (\"{' '.join(sub)}...\"): titles must not repeat one pattern")
        for key in ("angle", "reveal"):
            if o.get(key) and film.get(key) and jaccard(str(o[key]), str(film[key])) > JACCARD_MAX:
                out.append(f"{key} too close to {o.get('id')}: every film needs its own angle (last {LAST_N} films)")

    texts = [e.get("t", "") for _, e in _says(film)]
    for b in beats:
        c = b.get("card") or {}
        texts += [str(c.get(k, "")) for k in ("big", "line", "cmd")]
    texts.append(str(film.get("description", "")))
    if any(re.search(r"\d", t) for t in texts) and not film.get("sources"):
        out.append("a number appears in the text but there is no \"sources\" entry (never invent statistics; no numbers without a well-known, sourced fact)")
    return out


def check_files(paths: list[Path]) -> int:
    films = []
    for p in sorted(Path(__file__).resolve().parent.parent.joinpath("content", "films2d").glob("[0-9]*.json")):
        n = film_no(p.name)
        if n is not None and n < 900:
            films.append((p, json.loads(p.read_text(encoding="utf-8"))))
    bad = 0
    for p in paths:
        film = json.loads(p.read_text(encoding="utf-8"))
        film.setdefault("id", p.stem)
        errs = problems(film, [f for q, f in films if q.resolve() != p.resolve()], p.stem)
        tag = "ok" if not errs else "PROBLEMS"
        print(f"{p.name} [{film.get('status')}]: {tag}")
        for e in errs:
            print("  -", e)
        bad += bool(errs)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(check_files([Path(a) for a in sys.argv[1:]]))
