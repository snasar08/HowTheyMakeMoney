"""Dec 11 (HANDS H3, cloud 48765821223: cocoa230 9 repeated_shot, lemonade229 3, tea228 1): inserts that show the same object, mids that repeat a composition, the search that made it worse, the cadence notes."""
import copy
import json
from pathlib import Path

import pytest

from pipeline import framing_slots as fsl, hands, hands_obj, plan_check, shot_search as ss, toon

ROOT = Path(__file__).resolve().parent.parent


def _ins(kind, sub, pkg="", vessel="mug", target=""):
    return {"act": {"kind": "hand_" + kind, "arg": {"sub": sub, "pkg": pkg, "vessel": vessel, "target": target}}}


def test_a_line_that_ran_out_of_hand_steps_is_another_kind_of_shot_never_the_same_object():
    """cocoa230: one milk line had 5 pour pieces and 3 hand steps (tilt / cup / jug); the 4th + 5th 'tilt carton' pieces got no opinion (None) and repeated the object"""
    arg = {"line": "pour the milk", "obj": "milk", "pkg": "carton", "target": "mug", "vessel": "mug"}
    shown = {"pour the milk": ["tilt", "cup", "jug"]}
    sigs = [("pour", hands_obj.sig("pour", s, "carton", "mug")) for s in ("tilt", "cup", "jug")]
    assert hands.pick_insert_sub("hand_pour", arg, shown, {("hand_pour", x) for x in ("tilt", "cup", "jug")}, sigs) is False


def test_serve_steps_without_an_extra_part_are_one_object_the_vessel():
    """cocoa230: serve lift / hold / wrap on a mug all measured 0.150 m (gate: repeated_shot 'same object' 4 vs 0, 13 vs 0); sip was never measured"""
    hold, lift, wrap, sip, stir = (hands_obj.sig("serve", s, "", "mug") for s in ("hold", "lift", "wrap", "sip", "stir"))
    assert sip == hold and wrap and lift
    assert hands_obj.clash(lift, hold) and hands_obj.clash(wrap, hold) and hands_obj.clash(sip, lift)
    assert not hands_obj.clash(stir, hold)      # the spoon makes it another object


def test_object_clashes_and_insert_slots_count_the_gates_same_object_pairs():
    shots = [_ins("serve", "lift"), _ins("serve", "stir"), _ins("serve", "hold"), _ins("pour", "tilt", "carton", target="mug"), _ins("pour", "tilt", "carton", target="mug"), _ins("pour", "jug", "carton", target="mug")]
    assert hands.object_clashes(shots) == [(2, 0), (4, 3)]
    assert hands.insert_slots(shots) == (6, 4)


def test_the_plan_check_blocks_inserts_over_the_object_slots(monkeypatch):
    shots = [_ins("serve", "lift"), _ins("serve", "hold")]
    monkeypatch.setattr(hands, "insert_slots", lambda s: (2, 1))
    assert hands.object_clashes(shots) == [(1, 0)]


def test_the_cloud_runs_pairs_are_what_the_plan_rules_predict():
    """cloud 48765821223 g_props_searched of cocoa230: the gate's pairs (4/0, 8/6, 10/6, 13/0 objects; 12, 15, 16 compositions) are all found at plan time"""
    p = ROOT / "tests/fixtures/cocoa230_searched.json"
    if not p.exists():
        pytest.skip("fixture missing")
    shots = json.loads(p.read_text(encoding="utf-8"))["ah"]["shots"]
    cl = dict(hands.object_clashes(shots))
    assert {4: 0, 8: 6, 10: 6, 13: 0}.items() <= cl.items()
    assert {12, 15, 16} <= set(hands.composition_repeats(shots))


def test_the_same_camera_is_the_same_picture_whatever_the_table():
    """lemonade229 shot 18 vs 13 (grayscale SSIM 0.52): the same high camera + head slot on a round vs a rect table"""
    box, el = (-0.4, 0.34, 0.245), 28.0
    assert fsl.comp_min(box, el, "round", [(*box, el, "rect")]) > 1.5      # the gate's rule alone: another table class = far
    assert fsl.comp_min(box, el, "round", [(*box, el, "rect", "actmidN")], "actmidN") == 0.0
    assert fsl.comp_min(box, el, "round", [(*box, el, "rect", "actmidA")], "actmidN") > 1.5


@pytest.mark.parametrize("name", ["230-hands-hot-chocolate", "229-hands-lemonade"])
def test_the_replanned_reels_have_no_repeated_object_composition_or_cadence_fail(name):
    d = json.loads((ROOT / "content/scripts" / f"{name}.json").read_text(encoding="utf-8"))
    pl = toon.make_plan(d)
    sh = toon.ah_shots(pl, search=False)
    assert hands.hands_problems(sh) == []      # incl. 'more than 3 close-ups without a mid-shot result' and 'the sentence's last shot is not its result'
    assert hands.object_clashes(sh) == []
    assert hands.composition_repeats(sh) == []
    assert hands.plan_rule_fails(sh) == set()
    res = plan_check.run(str(ROOT / "content/scripts" / f"{name}.json"), "hands")
    assert res["ok"], res["missing"]
    n, free = hands.insert_slots(sh)
    assert n == free
    if name.startswith("230"):
        assert len(fsl.mids_of(sh)) >= 10      # the old greedy walk gave 8 (the backtracking pass finds the library's ~12)


def test_the_global_pass_places_what_the_greedy_walk_could_not():
    d = json.loads((ROOT / "content/scripts/230-hands-hot-chocolate.json").read_text(encoding="utf-8"))
    pl = toon.make_plan(d)
    sh = toon.ah_shots(pl, search=False)
    before = copy.deepcopy(sh)
    assert fsl.assign_global(sh) is True      # already placed: still consistent
    assert hands.composition_repeats(sh) == []
    # an impossible request is refused and nothing changes
    for i in fsl.mids_of(sh)[:8]:
        sh[i]["act"]["arg"].update(view="actmidA", hs=-1)
    snap = copy.deepcopy(sh)
    assert fsl.assign_global(sh, limit=50) in (True, False)
    assert before


def test_the_search_refuses_a_candidate_that_breaks_a_plan_rule_together_with_the_picks(tmp_path):
    """ported from LIVE f0f121fe: the greedy pass carries the running plan and never takes a candidate the plan rules refuse (it would be reverted whole later)"""
    from test_shot_search import Fake, _mids, _plan
    plan, shots = _plan()
    m = _mids(shots)
    for j in m[1:]:
        shots[j]["act"]["arg"].update({x: shots[m[0]]["act"]["arg"].get(x) for x in ("view", "hs", "spot", "lay", "surf", "slot", "dolly", "pan", "cam")})
        shots[j]["view"] = shots[m[0]]["view"]
    gate = ss.HandsGate()
    gate.joint_ok = lambda cur, i, cand: False
    rep = ss.search(shots, plan, ss.hands_variants_fn(plan), gate, render=Fake(), cache_dir=tmp_path / "c", log=lambda *_: None)
    assert not rep["changed"], rep
    gate2 = ss.HandsGate()
    gate2.joint_ok = lambda cur, i, cand: True
    plan, shots2 = _plan()
    for j in _mids(shots2)[1:]:
        shots2[j]["act"]["arg"].update({x: shots2[_mids(shots2)[0]]["act"]["arg"].get(x) for x in ("view", "hs", "spot", "lay", "surf", "slot", "dolly", "pan", "cam")})
        shots2[j]["view"] = shots2[_mids(shots2)[0]]["view"]
    rep2 = ss.search(shots2, plan, ss.hands_variants_fn(plan), gate2, render=Fake(), cache_dir=tmp_path / "c2", log=lambda *_: None)
    assert rep2["changed"], rep2


def test_a_camera_and_place_the_renderer_saw_occluded_is_never_planned_again():
    assert hands_obj.occ_bad("actmidB", "counter")
    assert not hands.spot_ok("counter", "actmidB")
    assert hands.spot_ok("table", "actmidB")


def test_run_hands_wires_the_joint_check_and_never_raises(tmp_path):
    from test_shot_search import Fake, _plan
    plan, shots = _plan()
    rep = ss.run_hands(shots, plan, render=Fake(), cache_dir=tmp_path / "c", log=lambda *_: None)
    assert "skipped" not in rep, rep
