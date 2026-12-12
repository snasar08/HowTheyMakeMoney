"""BUILD B16: one clock for the cloud gate (plan stages reserve the confirm render + verify), verify never renders past QG_DEADLINE, swaps and repairs never hide a face."""
import json
import time
from pathlib import Path

from pipeline import framing, quality_gates as qg, shot_search as ss, toon

ROOT = Path(__file__).resolve().parent.parent


def _spotify_shot(act, yaw):
    return {"a": 518, "n": 52, "t0": 0, "set": "buildroom", "view": "ms", "build": {"pieces": []}, "act": act, "chars": [{"at": [0, 0, 0], "pose": "stand"}],
            "alt": {"k": 1.0, "yaw": yaw, "dy": 0.1, "dx": 0.0, "fr": 0.42}, "slots": [{"k": 1.0, "yaw": yaw, "dy": 0.1, "dx": 0.0, "fr": 0.42}]}


def test_run_gate_reserves_the_gate_render_before_the_plan_stages():
    src = (ROOT / "ci/run_gate.py").read_text(encoding="utf-8")
    assert "gate_s" in src and "QG_DEADLINE" in src
    assert "px_reserve - gate_s" in src and "T0 + budget - 60 - gate_s" in src


def test_verify_stops_at_the_job_deadline(monkeypatch, tmp_path):
    called = []
    monkeypatch.setattr(qg, "_judge_candidate", lambda *a, **k: called.append(1) or (False, ["repeated_shot"], 30.0))
    monkeypatch.setenv("QG_DEADLINE", str(int(time.time()) + 5))      # 5 s left: a 35 s candidate does not fit
    shots = [_spotify_shot({"kind": "hand_disc"}, -0.6) for _ in range(3)]
    pre = json.loads(json.dumps(shots))
    shots[1]["alt"] = {"k": 1.4, "yaw": 0.4, "dy": 0.0, "dx": 0.5, "fr": 0.3}
    verdict = {"fails": [{"rule": "repeated_shot", "shot": 1}], "heads": {}}
    notes = qg.verify_repeat_fixes({"ah": {"shots": shots}}, pre, [], str(tmp_path / "g_"), "0.4", verdict, tmp_path, {})
    assert not called
    assert any("no time" in n for n in notes)


def test_partner_swap_never_hides_a_face():
    s = _spotify_shot({"kind": "hand_disc"}, -0.6)
    t = dict(s, act={"kind": "push_button"})
    ok = toon._face_safe_lens(t)
    assert ok == (framing.face_ok(t) is not False)      # a lens is only kept (or found) when the planner's face model passes
    if ok:
        assert framing.face_ok(t)


def test_repair_candidate_that_hides_a_face_is_the_model_face_fail():
    s = _spotify_shot({"kind": "hand_disc", "zoom": 0.95, "side": -1.5}, -0.6)
    assert framing.face_ok(s) is False      # spotify231 shot 10: 70 deg in the model, 73 deg measured
    assert hasattr(ss, "_COST_SCALE")
