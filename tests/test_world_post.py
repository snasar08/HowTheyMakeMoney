"""WORLD post path (pipeline/world_post.py): which script is due, the stills-gate verdict, and the post / no-post decision (render, upload and clock stubbed)."""
import datetime as dt
import json
import sys
import types

import pytest
from pathlib import Path

from pipeline import look_ledger as ll
from pipeline import world_post as wp


def _scripts(tmp_path):
    d = tmp_path / "scripts"
    d.mkdir()
    for name, s in {"001-a.json": {"format": "how", "status": "ready"}, "270-world-b.json": {"format": "world", "status": "draft"}, "271-world-c.json": {"format": "world", "status": "ready"},
                    "272-world-d.json": {"format": "world", "status": "needs_fix"}, "273-world-e.json": {"format": "world", "status": "ready", "delivered": {"post_at": "x"}}}.items():
        (d / name).write_text(json.dumps({"id": name[:3], "slug": name[4:-5], **s}), encoding="utf-8")
    return d


def test_due_is_world_only_ready_first_never_delivered(tmp_path, monkeypatch):
    import pipeline.lint as L
    monkeypatch.setattr(L, "lint", lambda s: ([], []))
    d = _scripts(tmp_path)
    cl = {"270", "271", "272", "273"}
    assert [p.name for p in wp.due(scripts_dir=d, clean=cl)] == ["271-world-c.json", "270-world-b.json"]
    assert [p.name for p in wp.due(("ready",), scripts_dir=d, clean=cl)] == ["271-world-c.json"]


def test_due_skips_lint_failing_and_not_gate_clean_without_touching_status(tmp_path, monkeypatch):
    import pipeline.lint as L
    monkeypatch.setattr(L, "lint", lambda s: (["old skeleton"], []) if s["id"] == "270" else ([], []))
    d = _scripts(tmp_path)
    assert wp.due(scripts_dir=d, clean={"270"}) == []                        # 270 fails the lint; 271 not gate-clean
    assert [p.name for p in wp.due(scripts_dir=d, clean={"270", "271"})] == ["271-world-c.json"]
    assert json.loads((d / "270-world-b.json").read_text())["status"] == "draft"


def test_first_pick_is_ikea_billy():
    assert [p.name for p in wp.due()][:1] == ["281-world-ikea-billy.json"]


def test_stills_verdict_blocks_missing_failing_and_unchecked(tmp_path):
    assert wp.stills_verdict(None)[0] and wp.stills_verdict(tmp_path)[0]
    (tmp_path / "g_gates.json").write_text(json.dumps({"ok": True, "fails": [], "summary": {}}))
    assert "like_other_short" in wp.stills_verdict(tmp_path)[0][0]      # passing gates but no ledger check = blocked
    (tmp_path / "g_look.json").write_text("{}")
    assert wp.stills_verdict(tmp_path) == ([], {"ok": True, "summary": {}, "fails": []})
    (tmp_path / "g_gates.json").write_text(json.dumps({"ok": False, "fails": [{"rule": "like_other_short", "other": "x", "detail": "looks like x"}, {"rule": "face_cut"}], "summary": {}}))
    b, s = wp.stills_verdict(tmp_path)
    assert len(b) == 2 and s["ok"] is False and any("looks like x" in x for x in b)


def _setup(tmp_path, monkeypatch, gate_ok=True, mode="youtube", blockers=()):
    d = _scripts(tmp_path)
    monkeypatch.setattr(wp, "SCRIPTS", d)
    monkeypatch.setattr(wp, "OUT", tmp_path / "out")
    (tmp_path / "out").mkdir()
    monkeypatch.setattr(ll, "LEDGER_PATH", tmp_path / "ledger.json")
    gd = tmp_path / "gd"
    gd.mkdir()
    (gd / "g_gates.json").write_text(json.dumps({"ok": gate_ok, "fails": [] if gate_ok else [{"rule": "face_cut"}], "summary": {}}))
    (gd / "g_look.json").write_text(json.dumps({"name": "271-world-c", "style": "world", "stage": {}}))
    monkeypatch.setenv("WORLD_GATE_DIR", str(gd))
    monkeypatch.setenv("WORLD_RESULT_DIR", str(tmp_path / "res"))
    monkeypatch.setenv("UPLOAD_MODE", mode)
    pin = tmp_path / "pin.json"
    pin.write_text(json.dumps({"ok": True, "run": "1"}))
    monkeypatch.setenv("WORLD_PIN_REPORT", str(pin))

    def fake_render(path, video):
        video.write_bytes(b"x" * 10)
        return {"seconds": 33.0}
    import pipeline.render as r
    monkeypatch.setattr(r, "render_script", fake_render)
    import pipeline.run as old
    monkeypatch.setattr(old, "gate", lambda s, i: list(blockers))
    monkeypatch.setattr(old, "guards", lambda s, v: [])
    monkeypatch.setattr(old, "save_cover", lambda *a, **k: None)
    monkeypatch.setitem(sys.modules, "pipeline.scenesheet", types.SimpleNamespace(scan_report=lambda *a: None))
    monkeypatch.setitem(sys.modules, "pipeline.eyes", types.SimpleNamespace(look=lambda v, s: None, report=lambda *a: []))
    monkeypatch.setattr(wp, "open_slot", lambda now=None, dry=False: dt.datetime(2026, 12, 15, 12, 0, tzinfo=wp.TZ))
    monkeypatch.setattr(wp, "_ffprobe_seconds", lambda v: 31.5)
    up = []
    import pipeline.yt_upload as y
    monkeypatch.setattr(y, "upload_short", lambda v, s, w: up.append(w) or {"video_id": "abc", "url": "https://youtube.com/shorts/abc"})
    return d, up


def test_all_gates_pass_posts_marks_delivered_and_adds_ledger(tmp_path, monkeypatch):
    d, up = _setup(tmp_path, monkeypatch)
    assert wp.main(["run", "--id", "271"]) == 0
    s = json.loads((d / "271-world-c.json").read_text())
    assert len(up) == 1 and s["status"] == "delivered" and s["delivered"]["video_id"] == "abc" and s["delivered"]["style"] == "world"
    assert [e["name"] for e in ll.ledger_load(tmp_path / "ledger.json")] == ["271-world-c"]
    assert json.loads((tmp_path / "res" / "summary.json").read_text())["posted"] is True


@pytest.mark.parametrize("kw", [{"gate_ok": False}, {"blockers": ["blank frames"]}])
def test_failing_gate_or_mp4_blocker_posts_nothing_and_marks_needs_fix(tmp_path, monkeypatch, kw):
    d, up = _setup(tmp_path, monkeypatch, **kw)
    assert wp.main(["run", "--id", "271"]) == 0
    s = json.loads((d / "271-world-c.json").read_text())
    assert not up and s["status"] == "needs_fix" and s["needs_fix"] and "delivered" not in s
    assert not (tmp_path / "ledger.json").exists()


def test_dry_run_never_uploads_or_changes_anything(tmp_path, monkeypatch):
    d, up = _setup(tmp_path, monkeypatch)
    before = (d / "271-world-c.json").read_text()
    assert wp.main(["run", "--id", "271", "--dry"]) == 0
    sm = json.loads((tmp_path / "res" / "summary.json").read_text())
    assert not up and (d / "271-world-c.json").read_text() == before and not (tmp_path / "ledger.json").exists()
    assert sm["posted"] is False and sm["mp4_seconds"] == 31.5 and sm["stills_gate"]["ok"] is True and "dry run" in sm["note"]


def test_upload_mode_other_than_youtube_does_not_upload(tmp_path, monkeypatch):
    d, up = _setup(tmp_path, monkeypatch, mode="buffer_dry")
    assert wp.main(["run", "--id", "271"]) == 0 and not up
    assert json.loads((d / "271-world-c.json").read_text())["status"] == "ready"


def test_plan_writes_one_id(tmp_path, monkeypatch):
    import pipeline.lint as L
    monkeypatch.setattr(L, "lint", lambda s: ([], []))
    d = _scripts(tmp_path)
    monkeypatch.setattr(wp, "SCRIPTS", d)
    monkeypatch.setattr(wp, "gate_clean_ids", lambda path=None: {"270", "271"})
    out = tmp_path / "ids.txt"
    assert wp.main(["plan", "--dry", "--out", str(out)]) == 0 and out.read_text().split() == ["271"]


def test_no_pin_or_failed_pin_renders_and_posts_nothing_and_keeps_status(tmp_path, monkeypatch):
    d, up = _setup(tmp_path, monkeypatch)
    (tmp_path / "pin.json").write_text(json.dumps({"ok": False, "why": "the script changed since the gate run"}))
    assert wp.main(["run", "--id", "271"]) == 0
    sm = json.loads((tmp_path / "res" / "summary.json").read_text())
    assert not up and sm["posted"] is False and sm["rendered"] is False and "script changed" in sm["blockers"][0]
    assert json.loads((d / "271-world-c.json").read_text())["status"] != "needs_fix"
    monkeypatch.delenv("WORLD_PIN_REPORT")
    assert wp.main(["run", "--id", "271"]) == 0
    assert not up and "no pin report" in json.loads((tmp_path / "res" / "summary.json").read_text())["blockers"][0]
