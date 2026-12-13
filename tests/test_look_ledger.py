"""pipeline/look_ledger.py: like_other_short thresholds from the WORLD W55/W56 reels (the committed ledger) + a genuinely different reel."""
import base64
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pipeline import look_ledger as ll  # noqa: E402

LED = {e["name"]: e for e in ll.ledger_load(ROOT / "tests" / "data" / "look_ledger_w56.json")}      # the 6 old W56 reels (moved out of content/look_ledger.json Dec 13 w58: they are being replaced)


def _other():
    """a reel with a different stage, zones, props, acts, cameras and pictures"""
    rng = np.random.default_rng(7)
    th = [base64.b64encode(rng.integers(0, 255, TH_N, dtype=np.uint8).tobytes()).decode() for _ in range(6)]
    return {"name": "other", "style": "world", "stage": {"shape": 0, "hq": "tower", "center": "ball", "body": "moon", "land": ["pyramid"], "deco": ["rain"], "details": ["lamps"], "tod": "night"},
            "zones": ["beach", "roof", "cave", "beach", "desert"], "sets": ["gym", "attic"], "props": ["ball", "net"], "acts": ["juggle", "dribble", "dunk", "pose", "sprint"], "cams": ["ms", "cu", "ms", "cu", "pan", "tilt", "pan", "tilt"], "thumbs": th}


TH_N = ll.TW * ll.TH


def test_world_reels_all_flagged():
    assert len(LED) == 6
    for a in LED:
        for b in LED:
            if a < b:
                s = ll.compare(LED[a], LED[b])
                assert "score" in ll.tripped(s), (a, b, s)


def test_sam_trio_flagged_and_different_passes():
    for a, b in (("skittles", "tabasco"), ("skittles", "poptarts"), ("poptarts", "tabasco")):
        assert ll.like_other_short(LED[a], [LED[b]])
    o = _other()
    assert ll.compare(o, LED["skittles"])["score"] < 0.35
    for n in LED:
        assert ll.like_other_short(o, [LED[n]]) == [] and ll.like_other_short(LED[n], [o]) == []


def test_same_name_skipped_and_identical_flagged():
    assert ll.like_other_short(LED["milano"], [LED["milano"]]) == []
    c = dict(LED["milano"], name="copy")
    f = ll.like_other_short(c, [LED["milano"]])
    assert f and f[0]["rule"] == "like_other_short" and "same_frames" in f[0]["tripped"]


def test_ledger_keeps_last_n_per_style():
    led = []
    for i in range(ll.KEEP + 3):
        led = ll.ledger_add({"name": f"r{i}", "style": "x"}, led)
    led = ll.ledger_add({"name": "w", "style": "world"}, led)
    assert [e["name"] for e in led if e["style"] == "x"] == [f"r{i}" for i in range(3, ll.KEEP + 3)] and any(e["name"] == "w" for e in led)
    assert len(ll.ledger_add({"name": "r5", "style": "x"}, led)) == len(led)      # same name = replaced, not duplicated


def test_check_reel_and_job_cross_check(tmp_path):
    props = {"plan": {"scenes": [{"set": "gym"}]}, "ah": {"shots": [{"view": "ws", "world": {"full": {"theme": {"shape": 2, "hq": "factory"}, "lines": [{"pic": "pile", "move": "push", "bd": "street"}]}}}]}}
    pp = tmp_path / "p.json"; pp.write_text(json.dumps(props))
    for n in ("a", "b"):
        d = tmp_path / n; d.mkdir()
        pre = str(d / "g_")
        Image.fromarray((np.random.default_rng(1).random((60, 34)) * 255).astype("uint8")).save(f"{pre}5.jpg")
        Path(f"{pre}probe.json").write_text(json.dumps([{"f": 5, "line": 0, "act": "tour"}]))
        fp, fails = ll.check_reel(pp, pre, [5], n, "unit", ledger=[])
        assert fails == [] and Path(f"{pre}look.json").exists() and len(fp["thumbs"]) == 1
        Path(f"{pre}gates.json").write_text(json.dumps({"ok": True, "fails": [], "summary": {}}))
    r = subprocess.run([sys.executable, str(ROOT / "ci" / "look_check.py"), str(tmp_path), str(tmp_path / "out")], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    g = json.loads((tmp_path / "a" / "g_gates.json").read_text())
    assert g["ok"] is False and g["fails"][0]["rule"] == "like_other_short" and g["fails"][0]["other"] == "b"
    assert json.loads((tmp_path / "out" / "look_pairs.json").read_text())[0]["tripped"]
