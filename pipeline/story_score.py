"""Free story score (0-100): does a script hook fast, turn, and pay off?

  python -m pipeline.story_score                 # all ready scripts, weakest first
  python -m pipeline.story_score content/scripts/025-x.json ...

This checks structure against content/REELS.md and the shorts-craft guides. It can't predict views;
analytics/insights.md is the real test. 80+ is the bar for a rewritten script.
"""
from __future__ import annotations

import os

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WPS = 2.55
TURN = re.compile(r"\b(but|until|except|instead|actually|not even|sounds|turns out|then|yet|still|just|only)\b", re.I)
HOOK = re.compile(r"\b(you|your|why|guess|what if|still|just|only|even)\b", re.I)
NUM = re.compile(r"\d[\d,.]*")


def score(s: dict) -> tuple[int, dict]:
    scenes = s.get("scenes", [])
    lines = [sc.get("narration", "") for sc in scenes]
    text = " ".join(lines)
    sents = [x for x in re.split(r"(?<=[.!?])\s+", text) if x.strip()]
    lens = [len(x.split()) for x in sents] or [99]
    first = lines[0] if lines else ""
    first_q = re.split(r"(?<=[.!?])\s+", first.strip())[0]   # the opening sentence (a statement or a question, Nov 11)

    hook = 0  # 25: short, personal, with a concrete number or a contradiction
    hook += 10 if len(first_q.split()) <= 12 else 5 if len(first_q.split()) <= 15 else 0
    hook += 8 if HOOK.search(first) or NUM.search(first_q) else 0   # personal, or the number comes first
    hook += 7 if NUM.search(first) or re.search(r"\b(still|already|free|only|just|even|but)\b", first, re.I) else 0
    if s.get("story_rules") == "dec10":   # Dec 10: the hook opens a loop (question or contradiction) and keeps the title's number back, so no number credit
        from .script_check import LOOP_MARK
        loop_open = "?" in first_q or bool(LOOP_MARK.search(first_q))
        hook = (10 if len(first_q.split()) <= 12 else 5 if len(first_q.split()) <= 15 else 0) + (8 if loop_open or HOOK.search(first_q) else 0) + (7 if loop_open else 0)

    turns = sum(bool(TURN.search(x)) for x in lines[1:])  # 20: flips after the hook
    turn = min(20, turns * 7)

    nums = len({n.rstrip(".,") for n in NUM.findall(text)})  # 15: a few numbers that land
    load = 15 if nums <= 4 else 10 if nums <= 5 else 5 if nums <= 6 else 0

    avg = sum(lens) / len(lens)  # 15: fragments
    pace = (9 if avg <= 7 else 6 if avg <= 9 else 3 if avg <= 11 else 0) + (6 if max(lens) <= 11 else 3 if max(lens) <= 14 else 0)

    spoken = text + " " + s.get("loop", "") + ("" if os.environ.get("CTA_MODE", "silent") == "silent"   # Dec 2: the end ask is not spoken (render.py CTA_MODE)
                                                 else " " + s.get("cta", "Comment which brand we should do next, and subscribe."))
    sec = len(spoken.split()) / WPS + 0.4 * len(scenes)  # 15: about 25 s
    length = 15 if 20 <= sec <= 28 else 10 if sec <= 32 else 5 if sec <= 38 else 0
    if s.get("length_test") == "long" and s.get("format") not in ("story", "pov"):   # Dec 5: the Nov 28 length test makes half of
        # ALL formats long (38-55 s with a bridge every ~7 s), so a long famous/whatif is judged on that band, not 20-28 s
        length = 15 if 38 <= sec <= 55 else 8 if sec <= 62 else 0
        load = 15 if nums <= 8 else 10 if nums <= 10 else 5 if nums <= 12 else 0
    if s.get("format") == "story":   # Nov 16: story Shorts run a length test (25-35 s short / 45-62 s long, read 1.2x
        # faster) and history is dated by nature (the reference Short lands ~8 dated numbers), so judge them on that
        sec = round(sec / 1.2, 1)
        length = 15 if 22 <= sec <= 35 or 42 <= sec <= 62 else 8 if sec <= 70 else 0
        load = 15 if nums <= 10 else 8 if nums <= 13 else 0

    if s.get("format") == "pov":   # Nov 24: pov Shorts show the math on cards, so the narration carries more figures (up to ~14 land
        # fine, each one is also on screen) and they run story length; hook, turns, pace and ending are judged as for any Short
        sec = round(sec / 1.2, 1)
        length = 15 if 22 <= sec <= 35 or 42 <= sec <= 62 else 8 if sec <= 70 else 0
        load = 15 if nums <= 14 else 8 if nums <= 17 else 0

    end = (5 if s.get("loop") else 0) + (5 if s.get("cta_question") else 0)  # 10: loop + this-or-that
    parts = {"hook": hook, "turn": turn, "numbers": load, "pace": pace, "length": length, "ending": end}
    return sum(parts.values()), {**parts, "sec": round(sec, 1), "nums": nums}


def main(argv: list[str]) -> int:
    paths = [Path(a) for a in argv] or sorted((ROOT / "content" / "scripts").glob("*.json"))
    rows = []
    for p in paths:
        s = json.loads(p.read_text(encoding="utf-8"))
        if argv or s.get("status") == "ready":
            total, parts = score(s)
            rows.append((total, p.stem, parts))
    for total, name, parts in sorted(rows, key=lambda r: r[0]):
        print(total, name, parts)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
