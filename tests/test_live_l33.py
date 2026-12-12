"""Dec 12 (L33): the gate job's own clock, committed act tables for the new-topic reels, props planned with the current planner, acts with real repeating hand work."""
import inspect
import json
import os
from pathlib import Path

from pipeline import act_motion, quality_gates as qg

ROOT = Path(__file__).resolve().parent.parent
REELS = ("osaka", "dolly", "kelly")


def _props(name: str) -> dict:
    return json.loads((ROOT / "ci" / "gate_props" / f"{name}.json").read_text(encoding="utf-8"))


def test_new_topic_reels_start_calibrated():
    """run 48982310001: osaka's ensure() took 686 s (4 acts) and starved the search / plan check / verify: every act of the three reels is in the committed tables, so the job measures nothing"""
    for r in REELS:
        assert act_motion.missing(_props(r)["ah"]["shots"]) == [], r


def test_space_acts_are_in_the_kelly_props():
    """the gate props of the Kelly reel were planned BEFORE the space acts existed (the cloud never drew one): they come from the current planner"""
    kinds = {(s.get("act") or {}).get("kind") for s in _props("kelly")["ah"]["shots"]}
    assert kinds & {"space_float", "space_experiment", "spacewalk", "launch_rocket"}


def test_gate_loop_knows_the_job_clock():
    assert "deadline" in inspect.signature(qg.verify_repeat_fixes).parameters
    src = inspect.getsource(qg.run_loop)
    assert "QG_DEADLINE" in src and "not more" in src
    assert "QG_DEADLINE" in (ROOT / "ci" / "run_gate.py").read_text(encoding="utf-8")


def test_calibration_runs_on_all_render_slots():
    assert "stills_par" in inspect.getsource(act_motion.calibrate)
    os.environ.pop("RENDER_SLOTS", None)
    assert act_motion.CAL_S_PER_ACT >= 100      # one process: ~15 s a still, 9 stills an act


def test_every_calibrated_act_has_moving_time():
    """an act idle from EVERY calibrated camera at some act time cannot be planned clean there: the L32 / L33 acts keep a camera that sees hand work at (nearly) every act time"""
    c = act_motion.cams()
    for k in ("sign_contract", "code_screens", "tennis_serve", "tennis_forehand", "tennis_backhand", "space_float", "space_experiment", "spacewalk", "launch_rocket"):
        rows = c.get(k)
        assert rows, k
        ts = sorted(rows[0]["row"], key=float)
        both = [int(all(int(r["row"][t]) & 1 for r in rows)) for t in ts]
        assert sum(both) / len(both) <= 0.12, (k, "".join(map(str, both)))
