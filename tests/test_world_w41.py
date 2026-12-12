"""WORLD w41: a work cycle with a longer work part (CYC_X) for lines whose judged shots span more than a plain 3.5 s cycle's work, Oreo source readable."""
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pipeline import world_plan  # noqa: E402

TS = Path("toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")


def _align(tg, te, X, TC=3.5):
    """python twin of worldpic.ts alignCycle (no end tie-breaks): the smallest margin of the best phase"""
    TX = TC + X
    best = -1e9
    for c in range(math.ceil(TX / 0.05)):
        s0 = c * 0.05
        v = 1e9
        for t in tg:
            u = (s0 + t) % TX
            v = min(v, u - 0.8, 2.85 + X - u)
        for t in te:
            u = (s0 + t) % TX
            v = min(v, u - 0.4, 2.95 + X - u)
        best = max(best, v)
    return best


def test_plain_cycle_cannot_hold_a_long_last_line_but_a_stretched_one_can():
    # converse / hotwheels last line: judged moments 1.1, 2.93 (later gate frames) and 1.8, 3.67 (end windows)
    tg, te = [1.1, 2.93], [1.8, 3.67]
    assert _align(tg, te, 0.0) < 0
    assert _align(tg, te, 1.0) >= 0.15
    # oreo last line: three shots
    tg, te = [1.03, 2.77, 4.53], [1.7, 3.47, 5.2]
    assert _align(tg, te, 0.0) < 0
    assert max(_align(tg, te, x / 4) for x in range(1, 11)) >= 0.15


def test_renderer_has_the_stretched_cycle_for_the_last_line_and_for_marked_lines():
    assert "let CYC_X = 0;" in TS and "const alignCycle = " in TS
    assert re.search(r"const X = CYC_X, Xc = 0, TT = T \+ X;", TS)
    assert "phx < 10" in TS      # a line with a plain phase is untouched
    assert "CYC_X = 0; }" in TS      # reset after every call


def test_planner_tries_the_stretched_phases_after_two_plain_phases():
    assert world_plan.STRETCH_PH == (11.5, 12.5)
    assert all(p >= 10 for p in world_plan.STRETCH_PH)
    src = Path("pipeline/world_plan.py").read_text(encoding="utf-8")
    assert "pidx[ln_i] >= 1 and sx.get(ln_i, 0) < len(STRETCH_PH)" in src


def test_oreo_figure_is_sourced_from_a_page_that_was_read():
    d = json.load(open("content/scripts/272-world-oreo-cookies.json", encoding="utf-8"))
    urls = [s["url"] for s in d["sources"]]
    assert urls == ["https://www.mondelezinternational.com/news/oreo_new_guinness_world_record/index.html"]
    assert "January 30, 2020" in d["description"] and urls[0] in d["description"]
