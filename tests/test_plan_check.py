"""pipeline.plan_check: plan-only, flags what the library lacks, exit code non-zero when anything is missing."""
import copy
import json
from pathlib import Path

import pytest

from pipeline import plan_check

ROOT = Path(__file__).resolve().parent.parent
NINTENDO = ROOT / "content" / "scripts" / "229-build-nintendo.json"
WORLD = ROOT / "content" / "scripts" / "233-world-lego-bricks.json"
needs_build = pytest.mark.skipif(not NINTENDO.exists(), reason="the BUILD test script lives on build-room only")


def _write(tmp_path, d):
    p = tmp_path / "s.json"
    p.write_text(json.dumps(d), encoding="utf-8")
    return str(p)


def _base():
    return json.loads(NINTENDO.read_text(encoding="utf-8"))


@needs_build
def test_clean_script_exit_0(tmp_path, capsys):
    assert plan_check.main([str(NINTENDO), "--style", "build"]) == 0
    out = capsys.readouterr().out
    assert "RESULT: ok" in out and "act=" in out and "place=" in out


@needs_build
def test_unknown_object_place_act_exit_1(tmp_path, capsys):
    d = _base()
    e = d["scenes"][1]["toon"][0]
    e["things"], e["place"], e["act"] = ["zzz_no_such_thing"], "zzz_no_place", "zzz_no_act"
    assert plan_check.main([_write(tmp_path, d), "--style", "live"]) == 1
    out = capsys.readouterr().out
    for k in ("unknown_object", "unknown_place", "unknown_act"):
        assert f"MISSING {k}" in out


@needs_build
def test_no_colours_flagged(tmp_path):
    d = _base()
    d["brand"] = {"name": "Nobody", "hq": "a shop"}
    res = plan_check.run(_write(tmp_path, d), "build")
    assert any(m["kind"] == "no_colours" for m in res["missing"]) and not res["ok"]


@pytest.mark.skipif(not (ROOT / "content" / "scripts" / "119-plan-nike.json").exists(), reason="no nike script")
def test_strict_flags_lines_without_act():
    nike = str(ROOT / "content" / "scripts" / "119-plan-nike.json")
    loose, strict = plan_check.run(nike, "live"), plan_check.run(nike, "live", strict=True)
    assert loose["notes"] and len(strict["missing"]) == len(loose["missing"]) + len(loose["notes"])


@needs_build
def test_planner_refusal_is_reported(tmp_path):
    d = _base()
    d["scenes"][3]["toon"][0]["act"] = "gaming"      # an idle act in a build room: toon.ah_shots raises
    res = plan_check.run(_write(tmp_path, d), "build")
    assert not res["ok"] and res["missing"][0]["kind"] in ("planner_error", "act_not_approved", "unknown_act")


@needs_build
def test_missing_planner_skipped_gracefully(tmp_path, monkeypatch):
    monkeypatch.setattr(plan_check, "_optional", lambda name: None)
    for style in ("hands", "world"):
        res = plan_check.run(str(NINTENDO), style)
        assert res["skipped"] and "not on this branch" in res["skipped"][0]


@needs_build
def test_hands_checker_used_when_present(tmp_path, monkeypatch):
    class H:
        @staticmethod
        def hands_missing(step, obj):
            return f"no act for the step {step!r}"
    monkeypatch.setattr(plan_check, "_optional", lambda name: H if name == "hands" else None)
    d = _base()
    d["scenes"][0]["toon"][0]["step"] = "levitate"
    res = plan_check.run(_write(tmp_path, d), "hands")
    assert any(m["kind"] == "no_hand_act" and "levitate" in m["name"] for m in res["missing"])


def test_bad_input_exit_2(tmp_path):
    assert plan_check.main([str(tmp_path / "nope.json")]) == 2


def test_world_script_clean_and_missing_picture_flagged(tmp_path):
    """WORLD (style-s3): a world script with picture tags passes, a line whose picture tag is removed is flagged"""
    ok = plan_check.run(str(WORLD), "world")
    assert ok["ok"] and not ok["missing"], ok["missing"]
    d = json.loads(WORLD.read_text(encoding="utf-8"))
    d["scenes"][0]["toon"][0].pop("picture", None)
    bad = plan_check.run(_write(tmp_path, d), "world")
    assert not bad["ok"] and any(m["kind"] == "missing_picture" for m in bad["missing"])
