import json
import time
from pathlib import Path

from pipeline import hands, plan_pix, quality_gates as qg, shot_search as ss

ROOT = Path(__file__).resolve().parent.parent


def _probe(buried):
    return {"shot": 0, "f": 1, "hands": True, "rig": True, "obj": {"share": 0.3, "full": True, "box": [-0.5, -0.5, 0.5, 0.5], "buried": buried, "handsIn": 2, "colours": 4}}


def _shots():
    return [{"act": {"kind": "hand_write", "arg": {"sub": "write"}}}]


def test_object_buried_fails_a_note_sunk_into_its_tray():
    """H12, tea228 shot 16: the tray slab (2 cm) was thicker than the note (1.4 cm): an empty tray and a pen in the picture"""
    assert any(f["rule"] == "object_buried" for f in qg.check_hands([_probe(0.95)], _shots()))
    assert not any(f["rule"] == "object_buried" for f in qg.check_hands([_probe(0.07)], _shots()))
    assert qg.BURIED_MAX <= 0.5      # (a tightening only)


def test_object_buried_is_a_hand_rule_and_a_plan_repair_rule():
    assert "object_buried" in plan_pix.OBJ_RULES
    assert "object_buried" in Path(qg.__file__).read_text(encoding="utf-8").split("hand_rules = (")[1].split(")")[0]


def test_note_rests_on_top_of_a_tray_or_board():
    src = (ROOT / "toon/src/videos/afterhour/acts/hands.ts").read_text(encoding="utf-8")
    assert 'const TYW = TY + (th.surf === "tray" || th.surf === "board" ? 0.016 : 0);' in src
    assert "buried" in (ROOT / "toon/src/videos/afterhour/probe.ts").read_text(encoding="utf-8")


def _setup(monkeypatch):
    shots = [{"view": f"v{i}", "a": i * 10, "n": 10, "act": {"kind": "hand_pour", "arg": {}}} for i in range(4)]
    monkeypatch.setattr(ss, "hands_variants_fn", lambda plan: (lambda sh, i, k, rnd: []))
    monkeypatch.setattr(hands, "plan_rule_fails", lambda sh: set())
    monkeypatch.setattr(plan_pix, "render", lambda plan, sh, items, **kw: {j: {"imgs": [], "probes": [{}]} for j in range(len(items))})
    monkeypatch.setattr(plan_pix, "record", lambda i, sh, pv: {"kind": "insert"})
    monkeypatch.setattr(plan_pix, "verdicts", lambda plan, sh, pics, gate=None, only=None: {2: ["forearm_long"]})
    monkeypatch.setattr(plan_pix, "check", lambda plan, sh, **kw: {"fails": [{"rule": "forearm_long", "shot": 2}]})
    return shots, {"fails": [{"rule": "forearm_long", "shot": 2}]}


def test_first_repair_pass_leaves_time_for_the_second(monkeypatch):
    """H12, cloud 48847150039 tea228: pass 0 used 1000 s of 1120 s, pass 1 had no time: a pass that is not the last plans for PASS_SHARE of the time left"""
    shots, rep = _setup(monkeypatch)
    logs: list = []
    plan_pix.repair(shots, {}, rep, passes=2, deadline=time.time() + 600, slots=1, log=logs.append)
    first = [m for m in logs if "repair pass 0" in m and "targets" in m][0]
    assert "(8 a shot" not in first      # (planned for 60% of the time left: fewer candidates)
    logs2: list = []
    shots, rep = _setup(monkeypatch)
    plan_pix.repair(shots, {}, rep, passes=1, deadline=time.time() + 600, slots=1, log=logs2.append)
    assert "(8 a shot" in [m for m in logs2 if "targets" in m][0]


def test_cloud_job_has_time_for_an_autofix_round():
    job = json.loads((ROOT / "ci/gate_job.json").read_text(encoding="utf-8"))
    assert job["budget_min"] >= 60
    wf = (ROOT / ".github/workflows/style-gate.yml").read_text(encoding="utf-8")
    assert "timeout-minutes: 80" in wf
    rg = (ROOT / "ci/run_gate.py").read_text(encoding="utf-8")
    assert "autofix_reserve_s" in rg
