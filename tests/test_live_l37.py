"""Dec 12 LIVE IT round 37 (cloud 49014146016, messi 4): a travel act's repeated cut with no other act to play becomes a mid picture on the side the hero faces."""
import json
from pathlib import Path

from pipeline import toon

ROOT = Path(__file__).resolve().parent.parent


def test_travel_repeat_becomes_mid():
    d = json.loads((ROOT / "ci" / "gate_props" / "messi.json").read_text(encoding="utf-8"))
    shots = d["ah"]["shots"]
    for s in shots:
        s["_k"] = s["a"] // 1000      # (line key: shots 3 and 4 are two cuts of one line)
    shots[3]["_k"] = shots[4]["_k"] = 7
    shots[3]["_txt"] = shots[4]["_txt"] = "You score nine goals in your first six games."
    for s in shots:
        s.pop("pic", None) if s is shots[4] else None
    toon.live_travel_once(shots, "pitch", "soccer")
    s = shots[4]
    assert s.get("pic") == "mid" or (s.get("act") or {}).get("kind") != "soccer_dribble"
    if s.get("pic") == "mid":
        assert s["wr"]["a"] > 0 and s["t0"] == 0


def test_autofix_retypes_act_type_repeat():
    from pipeline import quality_gates as qg
    d = json.loads((ROOT / "ci" / "gate_props" / "kelly.json").read_text(encoding="utf-8"))
    sh = d["ah"]["shots"]
    plan = dict(d["plan"], live=True)
    v = {"ok": False, "fails": [{"rule": "act_type_repeat", "shot": 1, "frame": 42, "detail": "x"}]}
    done = qg.autofix_guarded(sh, v, plan)
    assert not [f for f in qg.check_plan(sh, True, len(plan.get("live_zones") or [])) if f["rule"] == "act_type_repeat" and f["shot"] == 1], done
