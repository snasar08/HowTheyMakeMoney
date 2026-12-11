"""Dec 11 (tea24 / hands2j / hands3j): near-identical hero shots the pixel rules missed, and serve inserts that showed the same object."""
import json
from pathlib import Path

import pytest

from pipeline import framing_slots as fsl, hands, hands_obj, quality_gates as qg, toon
from pipeline.repeat_check import comp_dist, repeated_compositions

ROOT = Path(__file__).resolve().parent.parent


def test_mirrored_counter_shots_are_the_same_composition():
    a = (0.137, 0.2, 0.269, 4.0, "rect")
    assert comp_dist(a, (-0.137, 0.2, 0.269, 4.0, "rect")) <= 1.0      # the other side of the table draws the same picture mirrored
    assert comp_dist(a, (0.137, 0.2, 0.24, 3.0, "rect")) <= 1.0      # a size tier apart + one degree: still the same picture
    assert comp_dist(a, (0.137, 0.2, 0.269, 19.0, "rect")) > 1.0      # another camera height
    assert comp_dist(a, (0.137, 0.2, 0.269, 4.0, "round")) > 1.0      # another table
    assert comp_dist(a, (0.40, 0.2, 0.269, 4.0, "rect")) <= 1.0 and comp_dist(a, (0.50, 0.2, 0.269, 4.0, "rect")) > 1.0      # 0.26 apart is still the same picture (dx window 0.30); a head far to the side is not


def test_gate_compares_with_every_earlier_shot_not_three():
    rows = [(1, (0.137, 0.2, 0.27, 4.0, "rect"))] + [(i, (0.4, 0.08 + 0.1 * i, 0.215, 20.0 + 10 * i, "L")) for i in range(2, 9)] + [(9, (-0.137, 0.2, 0.27, 4.0, "rect"))]
    f = repeated_compositions(rows)
    assert [x["shot"] for x in f] == [9] and "shot 1" in f[0]["detail"] and f[0]["rule"] == "repeated_shot"


def test_tea24_repeats_are_caught_by_the_gate():
    pf, pj = Path("C:/tt26/tea24_probe.json"), Path("C:/tt26/tea24.json")
    if not (pf.exists() and pj.exists()):
        pytest.skip("tea24 probe not on this machine")
    shots = json.loads(pj.read_text(encoding="utf-8"))["ah"]["shots"]
    f = repeated_compositions(qg.hero_compositions(json.loads(pf.read_text(encoding="utf-8")), shots))
    assert {5, 9, 15} <= {x["shot"] for x in f}      # counter shots 5, 9, 15 repeat shot 3 (same height + size, mirrored or not; dx window 0.30)


def test_planner_gives_every_mid_its_own_composition():
    f = next((ROOT / "content/scripts").glob("229-*.json"))
    plan = toon.make_plan(json.loads(f.read_text(encoding="utf-8")))
    shots = toon.ah_shots(plan, search=False)
    rows = []
    for i in fsl.mids_of(shots):
        a = shots[i]["act"]["arg"]
        rows.append((i, (*a["slot"][:3], hands.cam_elev(a["view"]), hands.LAY_CLASS.get(a.get("lay"), "rect"))))
    assert len(rows) >= 6
    assert len(repeated_compositions(rows)) <= 1      # (a reel with fewer free cameras than mids may keep one unavoidable twin; the gate's autofix handles it)


def test_serve_steps_follow_the_vessel_and_every_drink_may_stir_or_sip():
    assert "straw" in hands.subs_for("serve", "a glass of lemonade", "glass") and "wrap" not in hands.subs_for("serve", "a glass of lemonade", "glass")
    assert "wrap" in hands.subs_for("serve", "hot chocolate", "mug") and "straw" not in hands.subs_for("serve", "hot chocolate", "mug")
    s = hands.subs_for("serve", "serve the hot chocolate", "mug")
    assert {"lift", "stir", "sip", "hold", "wrap"} <= set(s) and "dunk" not in s      # no tea bag in hot chocolate


def test_object_table_is_keyed_by_vessel():
    assert hands_obj.cell_key("hand_serve", "lift", "", "glass") != hands_obj.cell_key("hand_serve", "lift", "", "mug")
    assert hands_obj.key_of_arg("hand_serve", {"sub": "hold", "vessel": "mug"}) == "serve|hold||mug"
    assert hands.sig_target("serve", {"vessel": "glass"}) == "glass" and hands.sig_target("pour", {"target": "mug", "vessel": "glass"}) == "mug"
    g, m = hands_obj.sig("serve", "lift", "", "glass"), hands_obj.sig("serve", "lift", "", "mug")
    assert g and m and g[0] > m[0] * 1.3      # the glass (with its straw) is not the mug


def test_a_serve_step_is_shown_once_per_reel():
    arg = {"line": "Serve the lemonade.", "obj": "glass of lemonade", "vessel": "glass"}
    seen = set()
    for _ in range(len(hands.subs_for("serve", "serve the lemonade glass of lemonade", "glass"))):
        sub = hands.pick_insert_sub("hand_serve", arg, {}, seen, [])
        assert sub and ("hand_serve", sub) not in seen
        seen.add(("hand_serve", sub))
    assert hands.pick_insert_sub("hand_serve", arg, {}, seen, []) is False      # every step shown: a result shot, not a 3rd lift


def test_planned_reels_show_no_serve_insert_step_twice():
    for stem in ("229-", "230-"):
        f = next((ROOT / "content/scripts").glob(stem + "*.json"))
        shots = toon.ah_shots(toon.make_plan(json.loads(f.read_text(encoding="utf-8"))), search=False)
        subs = [s["act"]["arg"]["sub"] for s in shots if s["act"]["kind"] == "hand_serve"]
        assert len(subs) == len(set(subs)) and len(subs) >= 2, subs


def test_planner_never_plans_more_mids_than_free_slots():
    from pipeline import plan_check
    for stem in ("228-", "229-", "230-"):
        f = next((ROOT / "content/scripts").glob(stem + "*.json"))
        shots = toon.ah_shots(toon.make_plan(json.loads(f.read_text(encoding="utf-8"))), search=False)
        n, free = hands.free_slots(shots)
        assert n == free >= 6 and not hands.composition_repeats(shots)
        assert not [m for m in plan_check.run(str(f), "hands")["missing"] if m["kind"] == "mids_over_slots"]
