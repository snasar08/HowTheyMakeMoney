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
_YN = re.compile(r"\b(yes|no)\b.*\b(yes|no)\b|^(would|could|should|is|are|do|did|will|can|was)\b[^?]{6,70}\?$", re.I)
SIDE = re.compile(r"^\s*(i\s*(pick|say|choose|go|vote|take)|i'?m\s+(team|with)|team\s|my\s+(pick|vote|money))", re.I)
_SKIP_START = re.compile(r"^(that|it|so|and|then|but|this|he|she|they|his|her|their|now|because)\b", re.I)
_DIGIT = re.compile(r"\d")


def choices(q: str) -> tuple[str, str] | None:
    """('Nacua', 'Chase') for "Nacua or Chase?"; ('yes', 'no') for a yes/no question; None if neither."""
    q = (q or "").strip()
    m = _OR.match(q)
    if m:
        return m.group("a").strip(), m.group("b").strip()
    if _YN.search(q) and q.endswith("?"):
        return "yes", "no"
    return None


def takes_side(fc: str) -> bool:
    return bool(SIDE.search(fc or ""))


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


def reason(s: dict, limit: int = 62) -> str | None:
    """A short fact from the script's last lines (it holds a number, so it is a real figure from the story)."""
    cands = [t for t in _sentences(s)[-6:] if _DIGIT.search(t) and not _SKIP_START.match(t)
             and not t.endswith("?") and len(t) <= limit]
    return min(cands, key=lambda t: abs(len(t) - 40)).rstrip(".") if cands else None


def side_comment(s: dict) -> str | None:
    """'I pick Nacua: 1,486 yards, more than any rookie ever. Nacua or Chase? Change my mind 👇' (<= 120 chars)."""
    ch = choices(s.get("cta_question", ""))
    if not ch:
        return None
    a, b = ch
    why = reason(s)
    pick = f"I say {a}" if a != "yes" else "I say yes"
    q = s["cta_question"].strip()
    for tail in (" Change my mind 👇", " 👇"):
        for r in ([why] if why else []) + [None]:
            txt = f"{pick}: {r}. {q}{tail}" if r else f"{pick}. {q}{tail}"
            if len(txt) <= 120:
                return txt
    return None
