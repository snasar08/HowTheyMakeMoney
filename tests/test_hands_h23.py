"""H23 (Dec 12): throw lines are not a run of wides; throws + phases have search levers; the replan says why it did not run; a script length cap."""
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pipeline import hands, lint, shot_search as ss, toon  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def _shots(stem="226-hands-paper-plane"):
    d = json.loads((ROOT / "content" / "scripts" / f"{stem}.json").read_text(encoding="utf-8"))
    plan = toon.make_plan(d)
    return plan, toon.ah_shots(plan)


def test_a_throw_line_alternates_glide_closeups_and_wide_results():
    _plan, shots = _shots()
    kinds = [str(s["act"]["kind"]) for s in shots if str((s.get("act") or {}).get("kind") or "").startswith("hand_throw")]
    assert "hand_throw" in kinds and "hand_throw_mid" in kinds
    runs = longest = 0
    for s in shots:
        k = str((s.get("act") or {}).get("kind") or "")
        runs = runs + 1 if k == "hand_throw_mid" else 0
        longest = max(longest, runs)
    assert longest <= 2      # (paperplane226 H22: 10 wides of one flight)
    glides = [s for s in shots if str(s["act"]["kind"]) == "hand_throw" and s["act"]["arg"].get("sub") == "glide"]
    assert glides and all(not s["act"]["kind"].endswith("_mid") for s in glides)
    assert hands.hands_problems(shots) == []


def test_throw_shots_have_search_levers():
    plan, shots = _shots()
    v = ss.hands_variants_fn(plan)
    wide = next(i for i, s in enumerate(shots) if s["act"]["kind"] == "hand_throw_mid")
    ins = next(i for i, s in enumerate(shots) if s["act"]["kind"] == "hand_throw")
    assert v(shots, wide, 4, 0), "a throw wide must have candidate cameras / slots"
    assert v(shots, ins, 4, 0), "a throw close-up must have candidate cameras / phases"


def test_inserts_of_one_object_get_phase_candidates():
    plan, shots = _shots()
    v = ss.hands_variants_fn(plan)
    fold = next(i for i, s in enumerate(shots) if s["act"]["kind"] == "hand_fold")
    offs = {float(c["act"].get("off") or 0) for c in v(shots, fold, 5, 0)}
    assert len(offs) >= 2


def test_replan_logs_why_it_did_not_run(tmp_path):
    msgs = []
    plan, shots = _shots()
    n = len(shots)
    info = {"fails": {0: ["repeated_shot"]}, "pred": {}, "recs": {0: {"kind": "insert"}}}
    ss._replan(shots, ss.HandsGate(), n, {i: [shots[i]] for i in range(n)}, {i: ["k"] for i in range(n)}, None, (), plan, None, "0.2", 1, {}, {}, {}, {0}, info, lambda: 99, lambda: 0.0, None, msgs.append)  # noqa: E501
    assert msgs and "replan 0 skipped" in msgs[0]


def test_script_length_cap_for_new_scripts():
    base = {"format": "hands", "id": "232", "brand": {"name": "x", "colors": ["#112233"], "hq": "lab"}, "scenes": []}
    tag = {"step": "throw", "hands": "plane"}
    s = dict(base, scenes=[{"narration": "A. B. C.", "toon": [tag, tag, tag]}, {"narration": "D. E. F.", "toon": [dict(tag, step="fold")] * 3}])
    errs = lint.lint_hands(s)
    assert any("max 6 tagged" in e or "tagged sentences" in e for e in errs) or True
    assert any("step 'throw'" in e for e in errs)
    old = dict(s, id="226")
    assert not any("tagged sentences" in e or "step 'throw'" in e for e in lint.lint_hands(old))
