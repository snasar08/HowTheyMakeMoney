"""WORLD w20: cloud time (44 min budget), strict shot-search acceptance, back_view wides demoted"""
import json
from pathlib import Path

from pipeline import shot_search as ss, world_plan as wp

ROOT = Path(__file__).resolve().parents[1]


def test_job_budget_and_plan_deadline():
    job = json.loads((ROOT / "ci/gate_job.json").read_text(encoding="utf-8"))
    assert job["budget_min"] == 110
    assert "min(budget * 0.50, 1560.0)" in (ROOT / "ci/run_gate.py").read_text(encoding="utf-8")


def test_candidate_adding_any_fail_is_rejected():
    cur = {"fails": [{"shot": 3, "rule": "repeated_shot"}]}
    assert ss._new_fail_keys({"fails": [{"shot": 3, "rule": "repeated_shot"}]}, cur) == set()
    assert ss._new_fail_keys({"fails": [{"shot": 4, "rule": "repeated_shot"}]}, cur) == {(4, "repeated_shot")}
    assert ss._new_fail_keys({"fails": [{"shot": 3, "rule": "back_view"}]}, cur) == {(3, "back_view")}
    assert ss._new_fail_keys({"fails": []}, cur) == set()


def test_back_view_wide_is_demoted():
    assert "back_view" in wp.DEMOTE
