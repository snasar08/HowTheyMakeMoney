import json
from pathlib import Path

from pipeline import hands, quality_gates as qg, shot_search as ss

ROOT = Path(__file__).resolve().parent.parent


def test_camera_height_follows_the_slot_pan_and_dolly():
    """H18 (cocoa230, cloud 48921495710): the gate measured actmidY at 5 and 13 deg, actmidVr at -6 and +3, for the same nominal height; CELL_EL / comp_dist read the nominal one and judged cameras 12 deg apart that the gate saw 1 deg apart."""
    a = hands.cam_elev_at("actmidY", -1, 1.0062, [-0.3013, -0.3347, -0.0907])
    b = hands.cam_elev_at("actmidY", -1, 1.0062, [-0.2691, 0.1799, -0.1578])
    assert abs(a - 5) < 2.5 and abs(b - 13) < 2.5 and b - a > 5
    c = hands.cam_elev_at("actmidVr", 1, 1.006, [0.5623, -0.2444, -0.2703])
    d = hands.cam_elev_at("actmidVr", 1, 1.006, [0.5752, 0.2095, -0.2415])
    assert abs(c + 6) < 2.5 and abs(d - 3) < 2.5
    assert abs(hands.cam_elev_at("actmidY", -1) - hands.cam_elev("actmidY")) < 12      # no pan, no dolly: near the nominal camera


def test_committed_props_hold_the_gates_composition_rule_on_the_measured_height():
    from pipeline import framing_slots as fsl
    for name in ("tea228", "lemonade229", "cocoa230"):
        shots = json.loads((ROOT / "ci/gate_props" / f"{name}.json").read_text(encoding="utf-8"))["ah"]["shots"]
        mids = fsl.mids_of(shots)
        assert len(mids) >= {"tea228": 9, "lemonade229": 11, "cocoa230": 11}[name]      # the shot count / pace stays (19 / 17 / 17 shots)
        assert len(shots) >= {"tea228": 19, "lemonade229": 17, "cocoa230": 17}[name]
        assert hands.composition_repeats(shots) == [] and not hands.hands_problems(shots)


def test_unresolved_shot_prefers_the_candidate_without_a_repeat():
    assert ss._repeats(["idle_hands", "object_cut"]) == 0
    assert ss._repeats(["repeated_shot"]) == 1
    assert ss._repeats(["repeated_composition", "same_framing", "idle_hands"]) == 2
    evs = [(0, False, 1, 0.5, {"fails": ["repeated_shot"]}), (1, False, 2, 0.3, {"fails": ["idle_hands", "object_cut"]})]
    assert min(evs, key=lambda e: (ss._repeats(e[4]["fails"]), e[2], e[3], e[0]))[0] == 1


def test_verify_repeat_fixes_keeps_the_first_candidate_that_repeats_nothing(monkeypatch, tmp_path):
    """the autofix's own candidate repeats; the next swap is clean: that one stays. A candidate that breaks a plan rule is refused WITHOUT a render."""
    from pipeline import hands_gate
    shots = [{"act": {"kind": "hands_pour_mid", "arg": {"tag": "orig"}}} for _ in range(3)]
    pre = json.loads(json.dumps(shots))
    shots[1]["act"]["arg"]["tag"] = "blind"
    seq = iter(["swapA", "swapB", "swapC"])

    def fake_swap(sh, i, tried, rules=frozenset()):
        sh[i]["act"]["arg"]["tag"] = next(seq)
        return "x"

    judged = []

    def fake_judge(props, sh, i, probes, prefix, tag, scale, base_bad, tooldir, env):
        judged.append(sh[i]["act"]["arg"]["tag"])
        return sh[i]["act"]["arg"]["tag"] == "swapB", ([] if sh[i]["act"]["arg"]["tag"] == "swapB" else ["repeated_shot"]), 1.0

    monkeypatch.setattr(hands_gate, "swap", fake_swap)
    monkeypatch.setattr(qg, "_judge_candidate", fake_judge)
    monkeypatch.setattr(qg, "check_repeat_hands", lambda *a, **k: [])
    monkeypatch.setattr(hands, "plan_rule_fails", lambda sh: {("composition", 1)} if sh[1]["act"]["arg"]["tag"] == "swapA" else set())
    props = {"ah": {"shots": shots}}
    verdict = {"fails": [{"rule": "repeated_shot", "shot": 1, "detail": "looks like shot 0: SSIM 0.5"}]}
    notes = qg.verify_repeat_fixes(props, pre, [], str(tmp_path / "g_"), "0.4", verdict, None, tmp_path, {})
    assert judged == ["blind", "swapB"]      # swapA broke a plan rule: refused, never rendered
    assert shots[1]["act"]["arg"]["tag"] == "swapB"
    assert any("candidate 2 kept" in n and "repeats nothing" in n for n in notes)


def test_plan_pix_repairs_a_repeated_insert_setup():
    from pipeline import plan_pix
    assert "repeated_setup" in plan_pix.OBJ_RULES and "idle_hands" not in plan_pix.OBJ_RULES
