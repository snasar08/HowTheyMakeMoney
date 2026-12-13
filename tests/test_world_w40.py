"""WORLD w40: number honesty lint, hard job clock, partner-shot search, kiss prop, new scripts 272 / 273."""
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pipeline import lint, world_format as wf  # noqa: E402


def _errs(stem):
    d = json.load(open(f"content/scripts/{stem}.json", encoding="utf-8"))
    return [e for e in lint.lint(d)[0] if "number_honesty" in e], d


def test_assumed_size_distances_are_honest_in_the_reel_scripts():
    for stem in ("234-world-hersheys-kisses", "235-world-crayola-crayons", "236-world-heinz-ketchup", "270-world-converse-chuck-taylor", "271-world-hot-wheels-cars", "272-world-oreo-cookies", "273-world-krispy-kreme-doughnuts"):
        errs, _ = _errs(stem)
        assert not errs, (stem, errs)


def test_unhedged_distance_without_size_fails():
    _, d = _errs("270-world-converse-chuck-taylor")
    d["scenes"][3]["narration"] = "Lay them toe to heel, and the line is 600,000 kilometers long."
    d["scenes"][3]["toon"][0]["card"]["text"] = "600,000 KM"
    d["scenes"][3]["toon"][0]["card"]["sub"] = "TOE TO HEEL"
    errs = [e for e in lint.lint(d)[0] if "number_honesty" in e]
    assert len(errs) >= 3, errs


def test_dist_metres_accepts_about():
    assert wf.dist_metres("ABOUT 600,000 KM") == wf.dist_metres("600,000 KM") == 6.0e8
    assert wf.dist_metres("~53,000 km") == 5.3e7


def test_kiss_prop_registered():
    assert "kiss" in wf.PROP_NAMES and wf.named_prop("pile of kisses") == "kiss" and wf.PROP_CM["kiss"] < wf.INSERT_MAX_CM
    assert "kiss:" in Path("toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")


def test_job_has_hard_clock_and_five_reels():
    job = json.load(open("ci/gate_job.json"))
    assert [r["name"] for r in job["reels"]] == ["converse", "hotwheels", "crayola", "oreo", "krispykreme"]
    assert job["hard_min"] > job["budget_min"] and job["hard_min"] <= 104
    src = Path("ci/run_gate.py").read_text(encoding="utf-8")
    assert "_hard_stop" in src and "out_of_time" in src


def test_hard_stop_writes_failing_verdict(tmp_path, monkeypatch):
    sys.path.insert(0, "ci")
    import run_gate
    for f in (10, 24):
        from PIL import Image
        Image.new("RGB", (216, 384), (50, 50, 50)).save(tmp_path / f"g_{f}.jpg")
    monkeypatch.setattr(run_gate.qg, "auto_frames", lambda shots: [10, 24])
    monkeypatch.setattr(run_gate.os, "_exit", lambda c: (_ for _ in ()).throw(SystemExit(c)))
    try:
        run_gate._hard_stop(str(tmp_path / "g_"), [], "test")
    except SystemExit as e:
        assert e.code == 0
    v = json.loads((tmp_path / "g_gates.json").read_text())
    assert v["ok"] is False and v["fails"][0]["rule"] == "out_of_time"
    assert (tmp_path / "g_sheet.jpg").exists()


def test_search_moves_the_earlier_partner_after_round_two():
    src = Path("pipeline/shot_search.py").read_text(encoding="utf-8")
    assert "rnd >= 2" in src and "j not in by" in src
