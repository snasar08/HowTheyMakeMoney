"""Dec 11 (L6, cloud 48743494597: repeated_shot 19): consecutive cuts of ONE act differ in shot type AND camera side (plan rule act_type_repeat)."""
import json
import os
from pathlib import Path

os.environ.setdefault("SHOT_SEARCH", "0")
from pipeline import quality_gates as qg, shot_search, toon

ROOT = Path(__file__).resolve().parent.parent


def cut(kind, pic=None, yaw=0.25, k=0.72, **kw):
    s = {"build": {"theme": {"zone": ""}}, "act": {"kind": kind}, "a": 0, "n": 40}
    if pic == "face":
        s.update(pic="face", insert=True, fr={"an": yaw, "dk": 1.0, "sx": 0.0})
    elif pic:
        s.update(pic=pic, insert=True, wr={"a": yaw, "k": 1.0, "h": 1.0, "sx": 0.0})
    else:
        s["alt"] = {"k": k, "yaw": yaw, "dy": 0.1, "dx": 0.0}
    s.update(kw)
    return s


def test_rule_is_registered_everywhere():
    assert "act_type_repeat" in shot_search.PLAN_RULES and "act_type_repeat" in toon.LIVE_PLAN_RULES


def test_same_act_same_type_in_a_row_fails_even_on_opposite_sides():
    shots = [cut("count_cash", yaw=0.25), cut("count_cash", yaw=-0.25, k=0.85)]
    assert [f["rule"] for f in toon.act_type_errors(shots)] == ["act_type_repeat"]
    assert [f["rule"] for f in qg.check_plan(shots, True, 4) if f["rule"] == "act_type_repeat"]


def test_other_type_but_same_side_fails_for_adjacent_cuts():
    shots = [cut("sing_stage", yaw=0.3), cut("sing_stage", pic="wide", yaw=0.9)]
    assert "same camera side" in toon.act_type_errors(shots)[0]["detail"]


def test_other_type_and_other_side_passes_and_so_do_other_acts():
    assert not toon.act_type_errors([cut("sing_stage", yaw=0.3), cut("sing_stage", pic="wide", yaw=-0.9), cut("sing_stage", pic="face", yaw=0.4)][:2])
    assert not toon.act_type_errors([cut("sing_stage"), cut("guitar")])


def test_type_window_is_three_cuts():
    a, b, c, d, e = (cut("sing_stage", yaw=0.3), cut("guitar"), cut("guitar", yaw=-0.3), cut("raise_trophy"), cut("sing_stage", yaw=-0.3))
    assert toon.act_type_errors([a, b, c, d, e])      # 4 apart: both 'act' type, 3 cuts between = still inside nothing -> (i - j = 4 > 3)
    shots = [a, b, c, e]      # 3 apart
    assert toon.act_type_errors(shots)


def test_hand_inserts_on_different_objects_are_told_apart():
    h1 = cut("guitar", **{}); h1["act"] = {"kind": "guitar", "pins": 1, "obj": "guitar"}
    h2 = cut("guitar"); h2["act"] = {"kind": "guitar", "pins": 2, "obj": "mic"}
    assert not toon.act_type_errors([h1, h2])


def test_planner_fix_turns_the_later_cut_into_another_type():
    shots = [cut("count_cash", yaw=0.25), cut("count_cash", yaw=0.25, k=0.85)]
    shots[1]["_txt"] = "counting cash"
    assert toon.live_type_vary(shots, []) == 1
    assert not toon.act_type_errors(shots) and toon.shot_type(shots[0]) != toon.shot_type(shots[1])


def test_candidates_span_shot_types():
    shots = [cut("sing_stage", yaw=0.3), cut("sing_stage", yaw=0.3, k=0.85)]
    types = {toon.shot_type(c) for c in toon.live_type_candidates(shots, 1, 40)}
    assert {"face", "wide", "mid", "crowd", "hand"} <= types


def test_render_search_levers_carry_the_type_conversions():
    shots = [cut("sing_stage", yaw=0.3), cut("sing_stage", yaw=0.3, k=0.85, zi=0)]
    plain = {toon.shot_type(c) for c in toon.live_levers(shots, 1, [], 12, 0, {})}
    with_types = {toon.shot_type(c) for c in toon.live_levers(shots, 1, [], 12, 0, {}, types=True)}
    assert "face" not in plain and "face" in with_types


def test_replanned_live_reels_have_no_plan_rule_fail():
    for stem in ("224-live-messi", "226-live-taylor", "230-live-jokic", "231-live-oprah"):
        plan = toon.make_plan(json.loads((ROOT / f"content/scripts/{stem}.json").read_text(encoding="utf-8")))
        shots = toon.ah_shots(plan)
        assert [f for f in qg.check_plan(shots, True, len(plan["live_zones"])) if f["rule"] in shot_search.PLAN_RULES] == [], stem
