"""BUILD B20 (cloud 48958038325 = 4: nintendo repeated 14, ikea same_framing 22 + repeated 2, spotify repeated 9): a hand_disc shot has 1 lens of ~100 (its clerk stays whole), so the autofix had no candidate and verify never ran; the verify step now re-solves
repeated_shot / same_framing / same_zone with the whole lens pool + another act on a REAL render and the verdict is re-judged with what it proved. Also: aisle size classes stay distinct, place_model works the piece with both hands."""
import json
import time
from pathlib import Path

from pipeline import act_motion, framing, quality_gates as qg, toon

ROOT = Path(__file__).resolve().parent.parent


def _shot(kind, alt, **kw):
    s = {"a": 0, "n": 48, "t0": 0, "set": "buildroom", "view": "ms", "build": {"pieces": []}, "act": {"kind": kind}, "chars": [{"at": [0, 0, 0], "pose": "stand"}], "alt": alt, "slots": [dict(alt)]}
    s.update(kw)
    return s


def test_verify_covers_same_framing_and_a_shot_the_autofix_did_not_move(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(qg, "_judge_candidate", lambda *a, **k: seen.append(a[2]) or (True, [], 20.0))
    monkeypatch.setattr(qg, "check_repeat", lambda *a, **k: [])
    monkeypatch.setattr(qg, "check_framing", lambda *a, **k: [])
    monkeypatch.setattr(qg, "check_zone", lambda *a, **k: [])
    al = {"k": 1.4, "yaw": -0.6, "dy": 0.0, "dx": 0.5, "fr": 0.3}
    shots = [_shot("hand_disc", al) for _ in range(3)]
    pre = json.loads(json.dumps(shots))      # the autofix changed nothing (one-lens slot list)
    verdict = {"fails": [{"rule": "same_framing", "shot": 2, "detail": "his head sits where it did in shot 0 (centre ...)"}], "heads": {}}
    monkeypatch.setenv("QG_DEADLINE", str(int(time.time()) + 3000))
    notes = qg.verify_repeat_fixes({"ah": {"shots": shots}, "plan": None}, pre, [], str(tmp_path / "g_"), "0.4", verdict, tmp_path, {})
    assert seen and verdict["verified_fixed"] == [2]      # (the autofix changed nothing, the shot is verified all the same: framing.retake offers it a lens of the ranked pool; the judge here is mocked clean)
    assert any("verified on a real render" in n for n in notes)


def test_rejudge_drops_only_the_fails_of_shots_verified_clean(tmp_path):
    pre = str(tmp_path / "g_")
    Path(pre + "probe.json").write_text(json.dumps([{"f": 10, "shot": 1}, {"f": 20, "shot": 2}]), encoding="utf-8")
    v = {"ok": False, "fails": [{"rule": "same_framing", "shot": 2}, {"rule": "repeated_shot", "shot": 1}, {"rule": "occlusion", "shot": 2}], "verified_fixed": [2, 5]}
    qg._GOOD[2] = [{"f": 20, "shot": 2, "new": True}]
    qg._rejudge_verified(v, [], pre)
    assert [x["rule"] for x in v["fails"]] == ["repeated_shot", "occlusion"] and not v["ok"]      # shot 2's repeat / framing fail goes, its other rule and shot 1 stay
    assert len(v["fails_before_verify"]) == 3 and v["verified_fixed"] == [2]
    assert any(p.get("new") for p in json.loads(Path(pre + "probe.json").read_text(encoding="utf-8")))
    assert json.loads(Path(pre + "gates.json").read_text(encoding="utf-8"))["fails_before_verify"]


def test_nothing_is_dropped_when_no_candidate_came_out_clean(tmp_path):
    v = {"ok": False, "fails": [{"rule": "repeated_shot", "shot": 9}], "verified_fixed": []}
    qg._rejudge_verified(v, [], str(tmp_path / "g_"))
    assert len(v["fails"]) == 1 and not v["ok"]


def test_the_verify_rules_are_the_repeat_family_and_the_gate_thresholds_are_untouched():
    assert qg.VERIFY_RULES == ("repeated_shot", "same_framing", "same_zone")
    from pipeline import repeat_check as rc
    assert rc.SSIM_MAX == 0.45 and rc.ZONE_BG == 0.70


def test_balance_aisle_gives_the_aisle_shots_distinct_size_classes():
    shots = [_shot("type_code", {"k": 1.0, "yaw": 0.5, "dy": -0.35, "dx": 0.0}, aisle=True) for _ in range(4)]
    for i, s in enumerate(shots):
        s["a"] = 100 * i
        s["alt"] = {"k": 1.0, "yaw": 0.5 if i % 2 else -0.5, "dy": -0.35, "dx": 0.0}
    toon.balance_aisle(shots)
    assert len({s["alt"].get("fr") for s in shots}) >= 2 or all(not framing.face_ok(s) for s in shots)      # (a lens that breaks a hard fit is never taken for variety: the synthetic shots may allow only some classes)


def test_an_act_swap_may_take_a_lens_from_the_whole_pool():
    assert "wide_lens" in toon.act_swap_candidates.__code__.co_varnames and hasattr(toon, "_lens_for_act") and hasattr(toon, "clash_acts")


def test_place_model_motion_is_measured_for_the_hands_on_act():
    tab = act_motion.load().get("place_model") or {}
    assert tab and min(tab.values()) >= 0.3      # both hands work the piece in front of his chest at every act time (the old stretched-arm act had 2 quiet ones, min 0.11)


def test_place_model_source_holds_the_piece_in_both_hands():
    src = (ROOT / "toon/src/videos/afterhour/acts/build.ts").read_text(encoding="utf-8")
    body = src[src.index("const place_model: ActDef"):src.index("/** a warm key light")]
    assert "heldness" in body and "reach(hs(\"r\"), tgtR); reach(hs(\"l\"), tgtL)" in body
