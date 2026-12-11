"""Dec 10 WORLD idle_unjudged (ported from build-room e1821db): the probe judges a hero's work only more than 0.65 s into a shot; the later gate frame of a short cut sat before that, so a hero standing still passed."""
import json
import os

from pipeline import quality_gates as qg
from pipeline import toon, world_format as wf
from tests.test_world_gates import probe


def rules(*ps):
    return {x["rule"] for x in qg.check(list(ps))["fails"]}


def test_gate_fracs_put_the_later_frame_past_the_judged_time():
    for n in range(24, 130):
        a, b = qg.gate_fracs(n)
        f1, f2 = int(n * a), int(n * b)
        assert f2 / 30 > qg.JUDGE_TL and f1 < f2 <= n - 1, n
    for n in (45, 48, 60):      # a long cut keeps the old 25% / 60%
        a, b = qg.gate_fracs(n)
        assert (int(n * a), int(n * b)) == (int(n * 0.25), int(n * 0.6)) or n == 45


def test_auto_frames_world_and_other_shots():
    w = {"a": 100, "n": 30, "world": {"line": 0}}
    o = {"a": 200, "n": 30}
    fr = qg.auto_frames([w, o])
    assert fr[0] < fr[1] and (fr[1] - 100) / 30 > qg.JUDGE_TL
    assert fr[2:] == [200 + int(30 * 0.25), 200 + int(30 * 0.6)]


def test_unjudged_hero_shot_fails_but_a_cut_under_the_floor_is_exempt():
    early = [probe(f=5, tl=0.3, sn=36), probe(f=15, tl=0.6, sn=36)]
    assert "idle_unjudged" in rules(*early)
    assert "idle_unjudged" not in rules(probe(f=5, tl=0.2, sn=17), probe(f=10, tl=0.4, sn=17))      # 0.57 s cut: no frame can be judged
    assert "idle_unjudged" not in rules(probe(f=5, tl=0.3, sn=36), probe(f=25, tl=0.8, sn=36))      # a judged frame
    assert "idle_unjudged" not in rules(probe(f=5, tl=0.3), probe(f=15, tl=0.6))      # no shot length in the probe (old file): not judged by this rule


def test_world_parts_never_cut_a_line_below_the_judged_length():
    sc = [{"a": 0, "n": 41}, {"a": 41, "n": 17}, {"a": 58, "n": 60}, {"a": 118, "n": 100}]
    parts = wf.world_parts(sc)
    for q in parts:
        assert q["n"] >= wf.MIN_PART or q["n"] == sc[q["line"]]["n"], q
    assert [q["kind"] for q in parts if q["line"] == 0] == ["wide"]      # the opening line stays a wide
    assert [q["kind"] for q in parts if q["line"] == 1] == ["act"]
    assert len([q for q in parts if q["line"] == 3]) >= 2


def test_real_world_scripts_have_no_judgeable_cut_under_the_floor():
    os.environ["WORLD_PLAN"] = "0"
    for stem in ("223-world-red-bull-cans", "230-world-switch-stack"):
        d = json.load(open(f"content/scripts/{stem}.json", encoding="utf-8"))
        shots = toon.ah_shots(toon.make_plan(d))
        parts = {}
        for s in shots:
            parts.setdefault(s["world"]["line"], []).append(s["n"])
        for ln, ns in parts.items():
            assert len(ns) == 1 or min(ns) >= wf.MIN_PART - 1, (stem, ln, ns)
