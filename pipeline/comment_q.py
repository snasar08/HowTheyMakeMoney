"""End question + first comment helpers (Dec 1 goal "COMMENTS": comments ~0, like rate 0.88%).

Every Short ends on a question with TWO easy answers ("Nacua or Chase?"), spoken in the `cta` line, shown big for at
least MIN_SHOW seconds, and the channel's pinned first comment picks ONE side with a short reason taken from the
script's own lines (never an invented number).
"""
from __future__ import annotations

import re

MIN_SHOW = 2.0   # seconds the question bubble stays on screen (render.py holds the end if the spoken line is shorter)
NEW_RULES_FROM = 207   # scripts with an id from here on (or "comment_rules": "dec1") must follow the rules strictly

_OR = re.compile(r"^(?P<a>[^?]{1,40}?)\s+(?:or|vs\.?)\s+(?P<b>[^?]{1,40}?)\s*\?$", re.I)
_YESNO = re.compile(r"\byes\s+or\s+no\s*\?$", re.I)
_YN = re.compile(r"^(would|could|should|is|are|do|did|will|can|was)\b[^?]{6,70}\?$", re.I)
SIDE = re.compile(r"^\s*(i\s*(pick|say|choose|go|vote|take)|i'd\s|my\s+vote\b|i'?m\s+(team|with|a\s+yes|a\s+no)|team\s|my\s+(pick|vote|money)|going\s+with\b)", re.I)
_SKIP_START = re.compile(r"^(that|it|so|and|then|but|this|he|she|they|his|her|their|now|because|yet)\b", re.I)
_BAD_WORDS = re.compile(r"\b(you|your|bankrupt\w*|dead|died|death|war|injur\w*|cut|fired|lost|fail\w*|broke|smash\w*|sue[sd]?|lawsuit|arrest\w*)\b", re.I)
_DIGIT = re.compile(r"\d")
_YEAR = re.compile(r"\b(1[5-9]|20)\d\d\b")
_VERB = re.compile(r"^(take|wish|own|keep|bet|buy|sell|save|spend|play|stay|go|pick|earn|win|trade|invest|sign|hold|quit|share|build|make|give|get|let|join|watch|eat|drink)\b", re.I)


def choices(q: str) -> tuple[str, str] | None:
    """('Nacua', 'Chase') for "Nacua or Chase?"; ('yes', 'no') for "...: yes or no?" or a yes/no question; None if neither."""
    q = (q or "").strip()
    if _YESNO.search(q):
        return "yes", "no"
    m = _OR.match(q)
    if m:
        return m.group("a").strip(), m.group("b").strip()
    if _YN.search(q):
        return "yes", "no"
    return None


def takes_side(fc: str, ch: tuple[str, str] | None = None) -> bool:
    """True if the comment picks one answer ("I say X", "Going with X", "X for me", "Team X", "Yes for me")."""
    fc = (fc or "").strip()
    if SIDE.search(fc):
        return True
    if ch:
        for w in (ch[0], ch[1]):
            if re.match(rf"^(team\s+)?{re.escape(w)}\b[ ,!.:]*(for me|all day|easy|no question|every time|from me|\bfor sure)", fc, re.I):
                return True
    return False


def strict(s: dict) -> bool:
    try:
        return int(str(s.get("id", "0"))[:3]) >= NEW_RULES_FROM or s.get("comment_rules") == "dec1"
    except ValueError:
        return s.get("comment_rules") == "dec1"


def _sentences(s: dict) -> list[str]:
    out: list[str] = []
    for sc in s.get("scenes", []):
        out += [t.strip() for t in re.split(r"(?<=[.!?])\s+", sc.get("narration", "")) if t.strip()]
    return out


def reason(s: dict, pick: str, other: str, limit: int = 62) -> str | None:
    """A short fact from the script about the PICK itself (it names the pick, holds a number from the script, no 'you', nothing negative)."""
    p, o = pick.lower(), other.lower()
    cands = [t for t in _sentences(s) if _DIGIT.search(_YEAR.sub("", t)) and p in t.lower() and o not in t.lower()
             and not _SKIP_START.match(t) and not _BAD_WORDS.search(t) and not t.endswith("?") and len(t) <= limit]
    return min(cands, key=lambda t: abs(len(t) - 40)).rstrip(".") if cands else None


def story_side(s: dict, a: str, b: str) -> tuple[str, str]:
    """(pick, other): the option the script talks about more (the side the story argues for); it needs 2+ more mentions to beat the first, else the first."""
    text = " ".join(_sentences(s)[:-2]).lower()   # not the closing question lines
    na, nb = text.count(a.lower()), text.count(b.lower())
    return (b, a) if nb >= na + 2 else (a, b)


def side_comment(s: dict) -> str | None:
    """A fan-style first comment that picks the answer the story argues for (the one named most in the script; it needs 2+ more mentions to beat the first, else the first), e.g. 'Nacua for me: Puka Nacua was the 177th pick. Nacua or Chase? 👇'
    (<= 120 chars; the only numbers are ones in the script; the reason is used only if it is about the pick itself)."""
    q = (s.get("cta_question") or "").strip()
    ch = choices(q)
    if not ch:
        return None
    a, b = story_side(s, *ch) if ch[0] != "yes" else ch
    k = sum(ord(c) for c in str(s.get("id", "")))   # stable per script, so the channel does not sound like a template
    yes = a == "yes"
    why = None if yes else reason(s, a, b)
    verb = _VERB.match(a) is not None and not _DIGIT.search(a)   # 'Take the money' is an action, 'Pick 41' is a name
    a = a[0].upper() + a[1:]
    al = a[0].lower() + a[1:]
    openers = ([lambda r: f"Yes for me{r}.", lambda r: f"I'm a yes{r}.", lambda r: f"Yes, all day{r}."] if yes else
               [lambda r: f"My vote: {al}{r}.", lambda r: f"I'd say {al}{r}.", lambda r: f"{a}, no question{r}."] if verb else
               [lambda r: f"{a} for me{r}.", lambda r: f"Going with {a}{r}.", lambda r: f"{a} all day{r}."])
    for r in ([why] if why else []) + [None]:
        for j in range(3):
            op = openers[(k + j) % 3](f": {r}" if r else "")
            for tail in (" 👇", ""):
                txt = f"{op} {q}{tail}"
                if len(txt) <= 120:
                    return txt
    return None
