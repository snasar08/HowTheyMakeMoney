"""H27: the folded sheet is one thing whatever a line calls it, so its insert phases are budgeted per reel (fortune232: 8 fold inserts, 5 repeated_shot, cloud 48994899952); an autofix that must reuse a mid camera moves the place too."""
import json
from pathlib import Path

from pipeline import hands, toon

ROOT = Path(__file__).resolve().parent.parent


def _plan(stem):
    d = json.loads((ROOT / "content/scripts" / f"{stem}.json").read_text(encoding="utf-8"))
    return toon.ah_shots(toon.make_plan(d), search=False)


def test_fold_inserts_share_one_phase_budget_per_reel():
    shots = _plan("232-hands-fortune-teller")
    ins = [s for s in shots if s["act"]["kind"] == "hand_fold"]
    assert 2 <= len(ins) <= hands.INS_PHASE["fold"][1]
    t0s = [float(s["act"]["arg"].get("t0") or 0) for s in ins]
    assert len(set(t0s)) == len(t0s)      # no two fold inserts start at the same phase of the act
    assert not hands.hands_problems(shots)


def test_phase_key_is_per_act_for_fold_per_object_otherwise():
    assert hands.phase_key("fold", "paper") == hands.phase_key("fold", "flaps")
    assert hands.phase_key("stack", "bread") != hands.phase_key("stack", "cheese")
