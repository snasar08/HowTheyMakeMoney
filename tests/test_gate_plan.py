import json

from pipeline import gate_plan as gp


def _props(total=100, scenes=((0, 0, 60), (1, 60, 40))):
    return {"plan": {"slug": "9-world-x", "total": total, "scenes": [{"si": a, "a": b, "n": c} for a, b, c in scenes]}, "ah": {"shots": [{"a": 0, "n": 60}, {"a": 60, "n": 40}]}}


def _saved(tmp_path, monkeypatch, script):
    monkeypatch.setattr(gp, "ROOT", tmp_path)
    (tmp_path / "content" / "scripts").mkdir(parents=True)
    (tmp_path / "content" / "scripts" / "9-world-x.json").write_text(json.dumps(script))
    pj = tmp_path / "p.json"
    pj.write_text(json.dumps(_props()))
    return gp.write_meta(pj, str(tmp_path / "g_")), (tmp_path / "g_gate_props.json").read_text()


def test_hash_ignores_status_fields_but_not_text():
    a = {"title": "t", "lines": ["x"], "status": "ready"}
    assert gp.script_hash(a) == gp.script_hash({**a, "status": "needs_fix", "needs_fix": ["z"]})
    assert gp.script_hash(a) != gp.script_hash({**a, "lines": ["y"]})


def test_gate_saves_props_and_meta_and_check_passes_unchanged(tmp_path, monkeypatch):
    script = {"title": "t", "lines": ["x"], "status": "ready"}
    meta, txt = _saved(tmp_path, monkeypatch, script)
    assert meta["shots"] == 2 and meta["timing"] == [[0, 0, 60], [1, 60, 40]]
    assert gp.check(meta, txt, {**script, "status": "delivered"}, _props()) is None


def test_check_refuses_changed_script_retimed_voice_missing_or_tampered(tmp_path, monkeypatch):
    script = {"title": "t", "lines": ["x"]}
    meta, txt = _saved(tmp_path, monkeypatch, script)
    assert "script changed" in gp.check(meta, txt, {**script, "lines": ["y"]}, _props())
    assert "timings" in gp.check(meta, txt, script, _props(110, ((0, 0, 70), (1, 70, 40))))
    assert "hash" in gp.check(meta, txt + " ", script, _props())
    assert "saved no plan" in gp.check(None, "gate run 1 saved no plan for 9-world-x", script, _props())


def test_pin_blocker(tmp_path):
    assert "no pin report" in gp.pin_blocker(tmp_path / "none.json")
    f = tmp_path / "r.json"
    f.write_text(json.dumps({"ok": False, "why": "missing"}))
    assert "missing" in gp.pin_blocker(f)
    f.write_text(json.dumps({"ok": True}))
    assert gp.pin_blocker(f) is None


def test_pin_replaces_fresh_props_or_deletes_them(tmp_path, monkeypatch):
    script = {"title": "t", "lines": ["x"]}
    meta, txt = _saved(tmp_path, monkeypatch, script)
    fresh = tmp_path / "tp.json"
    fresh.write_text(json.dumps(_props()))
    monkeypatch.setattr(gp, "fetch_saved", lambda slug, run: (meta, txt))
    assert gp.pin("9", fresh, tmp_path / "pin" / "pin.json", {"9": "77"}) == 0 and fresh.read_text() == txt
    monkeypatch.setattr(gp, "fetch_saved", lambda slug, run: (None, "gate run 77 saved no plan"))
    assert gp.pin("9", fresh, tmp_path / "pin" / "pin.json", {"9": "77"}) == 1 and not fresh.exists()
    assert json.loads((tmp_path / "pin" / "pin.json").read_text())["ok"] is False
