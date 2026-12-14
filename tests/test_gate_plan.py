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


def test_gate_voice_save_load_hash_checked(tmp_path, monkeypatch):
    from pathlib import Path
    from pipeline import gate_voice as gv
    cache = tmp_path / "cache"
    cache.mkdir()
    (cache / "Labc.wav").write_bytes(b"RIFFaudio")
    (cache / "Labc.json").write_text("[[\"a\",0,1]]")
    script = {"title": "t", "lines": ["x"]}
    monkeypatch.setattr(gv, "_script", lambda sid: (Path("9-world-x.json"), script))
    man = gv.save("9", str(tmp_path / "out" / "g_"), cache)
    assert set(man["files"]) == {"Labc.wav", "Labc.json"} and (tmp_path / "out" / "voice" / "Labc.wav").exists()
    store = {f"b/77/r/voice/{n}": (tmp_path / "out" / "voice" / n).read_bytes() for n in man["files"]}
    mt = json.dumps(man)

    def fake_git(*a, text=True):
        if a[0] == "ls-tree":
            return "b/77/r/g_voice_manifest.json\n"
        k = a[1].split(":", 1)[1]
        return mt if k.endswith("manifest.json") else store[k]
    monkeypatch.setattr(gv, "_git", fake_git)
    dst = tmp_path / "dst"
    ok, why = gv.load("9", "77", dst, fetch=False)
    assert ok and (dst / "Labc.wav").read_bytes() == b"RIFFaudio"
    store["b/77/r/voice/Labc.wav"] = b"tampered"
    assert gv.load("9", "77", tmp_path / "d2", fetch=False)[0] is False
    monkeypatch.setattr(gv, "_script", lambda sid: (Path("9-world-x.json"), {**script, "lines": ["y"]}))
    assert "script changed" in gv.load("9", "77", tmp_path / "d3", fetch=False)[1]
    assert gv.load("9", "78", tmp_path / "d4", fetch=False)[0] is False


def test_post_workflow_loads_gate_voice_before_any_plan_step_and_never_voices():
    import re
    from pathlib import Path
    y = (Path(__file__).resolve().parent.parent / ".github" / "workflows" / "world-post.yml").read_text(encoding="utf-8")
    lp = y[y.index("\n  lpplan:"):y.index("\n  toonplan:")]
    assert lp.index("pipeline.gate_voice load") < lp.index("pipeline.run --id")      # saved gate voice first, then the recorded plan
    assert "download-artifact" not in lp and "continue-on-error" not in lp          # no silent fallback to a fresh voice
    vo = y[y.index("\n  voice:"):y.index("\n  lpplan:")]
    assert "include-hidden-files: true" in vo and "if-no-files-found: error" in vo   # .cache is hidden: the artifact must not be empty
    assert not re.search(r"voice_prepass|pipeline\.tts", vo)


def test_gate_results_fetch_makes_the_remote_ref_in_a_single_branch_checkout():
    from pathlib import Path
    for f in ("gate_plan.py", "gate_voice.py"):   # actions/checkout is single-branch: a bare `fetch origin gate-results` leaves no origin/gate-results
        assert "+gate-results:refs/remotes/origin/gate-results" in (Path(__file__).resolve().parent.parent / "pipeline" / f).read_text(encoding="utf-8")


def test_gate_voice_load_needs_no_heavy_imports():
    import subprocess, sys
    r = subprocess.run([sys.executable, "-c", "import sys; sys.modules['numpy']=None; from pipeline import gate_voice as g; print(g.cache_dir())"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
