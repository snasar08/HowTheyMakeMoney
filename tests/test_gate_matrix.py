"""ci/run_gate.py: one job file -> one reel (old format) or several reels (matrix), names unique and safe."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ci"))
import run_gate  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def test_single_reel_format_is_one_reel():
    job = json.loads((ROOT / "ci" / "gate_job.json").read_text(encoding="utf-8"))
    job = {k: v for k, v in job.items() if k != "reels"}
    job.update(props="ci/gate_props/nintendo.json", prefix="gate_out/g_", frames="auto")
    r = run_gate.reels(job)
    assert len(r) == 1 and r[0]["name"] == "nintendo" and r[0]["prefix"] == "gate_out/g_" and r[0]["frames"] == "auto"
    assert run_gate.matrix(job) == {"include": [{"idx": 0, "name": "nintendo"}]}


def test_reels_inherit_defaults_and_override():
    job = {"prefix": "gate_out/g_", "frames": "auto", "rounds": 1, "quick": False,
           "reels": [{"props": "ci/gate_props/a.json"}, {"name": "b x/y", "props": "ci/gate_props/b.json", "frames": "1,2", "quick": True}]}
    r = run_gate.reels(job)
    assert [x["name"] for x in r] == ["a", "b-x-y"]
    assert r[0]["frames"] == "auto" and r[1]["frames"] == "1,2" and r[1]["quick"] is True and r[1]["rounds"] == 1
    assert [m["idx"] for m in run_gate.matrix(job)["include"]] == [0, 1]


def test_duplicate_names_rejected():
    with pytest.raises(ValueError):
        run_gate.reels({"reels": [{"props": "x/a.json"}, {"props": "y/a.json"}]})


def test_cli_matrix_and_bad_job(tmp_path):
    j = tmp_path / "j.json"
    j.write_text(json.dumps({"prefix": "o/g_", "reels": [{"props": "a.json"}, {"props": "b.json"}]}))
    out = subprocess.run([sys.executable, str(ROOT / "ci" / "run_gate.py"), str(j), "--matrix"], capture_output=True, text=True, cwd=ROOT)
    assert json.loads(out.stdout) == {"include": [{"idx": 0, "name": "a"}, {"idx": 1, "name": "b"}]}
    j.write_text(json.dumps({"reels": [{"props": "nope.json"}], "prefix": "o/g_"}))
    bad = subprocess.run([sys.executable, str(ROOT / "ci" / "run_gate.py"), str(j)], capture_output=True, text=True, cwd=ROOT)
    assert bad.returncode == 2


def test_hands_job_plans_searches_and_lists_the_current_scripts():
    job = json.loads((ROOT / "ci" / "gate_job.json").read_text(encoding="utf-8"))
    r = run_gate.reels(job)
    assert r and len({x["name"] for x in r}) == len(r)      # H36: the job's topics change every round (repeat-fix reels, brand-new topics); the premise is only that it lists reels with a script + props that exist
    for x in r:
        assert x["plan"] and x["search"] and 0 < x["budget_min"] <= 50 and (ROOT / x["script"]).is_file() and (ROOT / x["props"]).is_file()
        pj = json.loads((ROOT / x["props"]).read_text(encoding="utf-8"))
        assert pj["plan"].get("hands") and pj["ah"]["shots"]


def test_workflow_gives_the_job_render_slots_and_collects_search_files():
    y = (ROOT / ".github" / "workflows" / "style-gate.yml").read_text(encoding="utf-8")
    assert "RENDER_SLOTS: 3" in y and "gate_out/*search.json" in y and "gate_out/*props_searched.json" in y and "gate_out/*plan.json" in y


def test_current_planner_has_no_blocking_plan_fails_for_the_job_scripts():
    """the cloud job's plan stage: plan_check (hands) + the wrong_* lines of hands_problems on the props the job writes: 0 blocking fails"""
    import re

    from pipeline import hands, plan_check
    job = json.loads((ROOT / "ci" / "gate_job.json").read_text(encoding="utf-8"))
    for x in run_gate.reels(job):
        res = plan_check.run(str(ROOT / x["script"]), "hands")
        assert res["missing"] == [], (x["name"], res["missing"])
        pj = json.loads((ROOT / x["props"]).read_text(encoding="utf-8"))
        assert [p for p in hands.hands_problems(pj["ah"]["shots"]) if re.search(r"wrong_\w+", p)] == [], x["name"]


def test_auto_frames_two_per_shot():
    from pipeline import quality_gates as qg
    assert qg.auto_frames([{"a": 0, "n": 40}, {"a": 40, "n": 20}]) == [10, 24, 45, 52]
